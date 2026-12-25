"""The GPU host's inference service (D-178): the 8B question encoder and the 8B reranker behind the two HTTP
protocols the clients already speak and verify (nizam.inference.remote.RemoteEncoder, nizam.inference.reranker.
RemoteReranker). Built on the stack the numbers were measured with (transformers + bitsandbytes, D-099, D-101, D-165),
so the served vectors and scores are the measured ones.

    NIZAM_GPU_SERVICE_ENCODER_DIR=/srv/models/encoder-gpu-nf4 NIZAM_GPU_SERVICE_RERANKER_DIR=/srv/models/reranker-gpu-nf4 \
      python -m nizam.inference.gpu_service --host 0.0.0.0 --port 8090

Both 8B models are served in 4-bit NF4 by default (encoder D-169, reranker D-232): each ranks like fp16 on our data
(D-165, D-182). The fp16 bundles (encoder-gpu, reranker-gpu) remain for a host that chooses them; the client checks
the host's /health precision against its bundle, so a mismatch is refused, never served.

Endpoints:
  POST /v1/embeddings  {"model", "input": [text, ...]} -> {"data": [{"index", "embedding": [...]}], "model"}
                       OpenAI form. The text arrives with the query template already applied by the client; the
                       service embeds it as the corpus run did: left-padded, truncated at the bundle's max_tokens,
                       last-token pooling, L2-normalised.
  POST /rerank         {"query", "texts": [...], "raw_scores", "truncate"} -> [{"index", "score"}], best first.
                       TEI form. For a Qwen3 reranker each text is the model card's user turn, which the client
                       builds (qwen_document); the service adds the fixed system prefix and assistant suffix and
                       returns logit("yes") - logit("no") at the last position, as the bake-off did (D-101).
  GET  /health         the loaded models, revisions, precision and device: what the clients' checks will verify.

Precision (encoder.json "precision"): "fp16" or "nf4" (4-bit NF4, fp16 compute, double quantisation: D-165's exact
configuration, which the GPU host serves under D-169). An nf4 host's bundle must carry nf4-made reference vectors:
the client's same-space check (cosine >= 0.99 against the bundle) then proves the host runs that encoder.
Nothing here decides relevance or answers anything; a request it cannot serve is an HTTP error, which the clients
treat as "dense unavailable" or "reranker unavailable" (docs/04 §9.2).
"""
from __future__ import annotations

import argparse
import json
import os
import threading
from pathlib import Path

QWEN_PREFIX = ("<|im_start|>system\nJudge whether the Document meets the requirements based on the Query and the "
               "Instruct provided. Note that the answer can only be \"yes\" or \"no\".<|im_end|>\n<|im_start|>user\n")
QWEN_SUFFIX = "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
EMBED_BATCH = 8
RERANK_TOKENS_PER_BATCH = 16_000


def own_stream(torch, device, priority: int = 0):
    """D-389: a CUDA stream of the backend's own on its card (NIZAM_GPU_SERVICE_STREAMS=off, or no CUDA: None, the
    card's default stream as before). A lower number is a higher priority; out-of-range values map to the nearest."""
    dev = torch.device(device) if not isinstance(device, torch.device) else device
    if os.environ.get("NIZAM_GPU_SERVICE_STREAMS", "on") == "off" or dev.type != "cuda" or not torch.cuda.is_available():
        return None
    return torch.cuda.Stream(device=dev, priority=priority)


def on_stream(torch, stream):
    """run the block on `stream` (None: the current, default one). Results are read back with .cpu(), which waits
    for that stream, so nothing is returned before its work is done"""
    import contextlib
    return torch.cuda.stream(stream) if stream is not None else contextlib.nullcontext()


class EncoderBackend:
    """Qwen3-Embedding-8B (or any last-token embedder) at the bundle's model, revision and precision"""

    def __init__(self, directory: Path):
        import torch
        from transformers import AutoModel, AutoTokenizer
        cfg = json.loads((Path(directory) / "encoder.json").read_text(encoding="utf-8"))
        if cfg.get("pooling") != "lasttoken":
            raise ValueError(f"this service serves last-token pooling only, not {cfg.get('pooling')!r}")
        self.cfg, self.torch = cfg, torch
        self.precision = cfg.get("precision", "fp16")
        self.max_tokens = int(cfg["max_tokens"])
        self.tok = AutoTokenizer.from_pretrained(cfg["model"], revision=cfg["revision"], padding_side="left")
        kwargs = dict(revision=cfg["revision"], torch_dtype=torch.float16, attn_implementation="sdpa")
        if self.precision == "nf4":
            from transformers import BitsAndBytesConfig
            kwargs["quantization_config"] = BitsAndBytesConfig(
                load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.float16,
                bnb_4bit_use_double_quant=True)
        elif self.precision != "fp16":
            raise ValueError(f"unknown encoder precision {self.precision!r} (fp16 | nf4)")
        self.model = AutoModel.from_pretrained(cfg["model"], device_map={"": int(os.environ.get(
            "NIZAM_GPU_SERVICE_ENCODER_DEVICE", "0"))}, **kwargs).eval()
        # D-389: the encoder's work goes down its own CUDA stream at the card's highest priority, so a question's
        # encode is scheduled ahead of a paragraph-chooser batch already queued on the same card (the second reranker
        # copy, D-388), instead of waiting behind it in the card's one default queue (D-388 live: 92 of 1,004 encodes
        # over 3 s, up to 15 s). Same model, same inputs, same kernels: the vectors do not change (measured, D-389).
        self.stream = own_stream(torch, self.model.device, priority=-100)

    def embed(self, texts: list[str], shared_stream: bool = False) -> list[list[float]]:
        torch = self.torch
        out = []
        with torch.inference_mode(), on_stream(torch, None if shared_stream else self.stream):
            for i in range(0, len(texts), EMBED_BATCH):
                t = self.tok(texts[i:i + EMBED_BATCH], truncation=True, max_length=self.max_tokens, padding=True,
                             return_tensors="pt").to(self.model.device)
                h = self.model(**t).last_hidden_state[:, -1, :].float()
                out += torch.nn.functional.normalize(h, dim=-1).cpu().tolist()
        return out

    def info(self) -> dict:
        return {k: self.cfg.get(k) for k in ("model", "revision", "pooling", "max_tokens", "dims")} | {
            "precision": self.precision, "device": str(self.model.device)}


class RerankerBackend:
    """Qwen3-Reranker-8B: logit(yes) - logit(no) of the card's prompt, as the D-101 bake-off scored it"""

    def __init__(self, directory: Path, device: str | None = None, tokens_per_batch: int | None = None):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
        cfg = json.loads((Path(directory) / "reranker.json").read_text(encoding="utf-8"))
        if cfg.get("kind") != "qwen":
            raise ValueError(f"this service serves Qwen3 rerankers only, not kind {cfg.get('kind')!r}")
        self.cfg, self.torch = cfg, torch
        self.max_tokens = int(cfg["max_tokens"])
        self.tokens_per_batch = int(tokens_per_batch or RERANK_TOKENS_PER_BATCH)
        self.tok = AutoTokenizer.from_pretrained(cfg["model"], revision=cfg["revision"], padding_side="left")
        dev = device or os.environ.get("NIZAM_GPU_SERVICE_RERANKER_DEVICE", "auto")
        # NIZAM_GPU_SERVICE_MAX_MEMORY "0:8GiB,1:15GiB": where "auto" may place layers (two smaller cards; unset on one)
        mm = os.environ.get("NIZAM_GPU_SERVICE_MAX_MEMORY")
        max_memory = {int(k): v for k, v in (x.split(":") for x in mm.split(","))} if mm else None
        # reranker.json "precision": fp16 (D-101) or nf4 (D-182: D-165's configuration; one card holds it)
        self.precision = cfg.get("precision", "fp16")
        kwargs = dict(revision=cfg["revision"], torch_dtype=torch.float16, attn_implementation="sdpa")
        if self.precision == "nf4":
            from transformers import BitsAndBytesConfig
            kwargs["quantization_config"] = BitsAndBytesConfig(
                load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.float16,
                bnb_4bit_use_double_quant=True)
            kwargs["device_map"] = {"": 0 if dev == "auto" else int(dev)}
        elif self.precision == "fp16":
            kwargs["device_map"] = "auto" if dev == "auto" else {"": int(dev)}
            if max_memory and dev == "auto":
                kwargs["max_memory"] = max_memory
        else:
            raise ValueError(f"unknown reranker precision {self.precision!r} (fp16 | nf4)")
        self.model = AutoModelForCausalLM.from_pretrained(cfg["model"], **kwargs).eval()
        if self.model.get_output_embeddings().weight.dtype not in (torch.float16, torch.bfloat16, torch.float32):
            raise ValueError("the output head is quantised: the yes/no rows the score reads would be wrong")
        self.pre = self.tok.encode(QWEN_PREFIX, add_special_tokens=False)
        self.suf = self.tok.encode(QWEN_SUFFIX, add_special_tokens=False)
        yes, no = self.tok.convert_tokens_to_ids("yes"), self.tok.convert_tokens_to_ids("no")
        w = self.model.get_output_embeddings().weight
        self.w = w[[no, yes]].detach().float()          # a copy: only these two rows of the head are ever read
        # D-388: the rest of the output head (vocabulary x hidden, fp16, about 1.2 GB) is never used -- score() reads
        # the last hidden state through self.model.model and these two rows -- so it is released, which is what lets
        # a second copy share card 0 with the encoder. The scores cannot change: the head is not on their path.
        if os.environ.get("NIZAM_GPU_SERVICE_KEEP_HEAD", "") != "1":
            self.model.lm_head = None
            del w
            torch.cuda.empty_cache() if torch.cuda.is_available() else None
        # D-389: each copy on its own stream at normal priority, below the encoder's (see EncoderBackend)
        self.stream = own_stream(torch, next(self.model.model.embed_tokens.parameters()).device)

    def lane(self, tokens_per_batch: int | None = None) -> "RerankerBackend":
        """D-420: a second lane on THESE weights -- its own CUDA stream and (in create_app) its own lock, no second
        copy of the model. On one card a second copy buys no compute the card does not already have (both copies'
        kernels share its SMs, D-418 F7: two copies on the L40S, 45.4 of 46.1 GB at peak); it only costs the weights,
        about 4.8 GB in NF4. Two threads may run one module at once under inference_mode: nothing in the forward
        writes to the module, and each request's batches and cache are its own. The lane's scores are the copy's
        scores bit for bit -- the same weights, kernels and batches (tests/test_gpu_service.py; measured live)."""
        import copy
        twin = copy.copy(self)
        # its own tokenizer: a fast tokenizer used from two threads at once can raise "Already borrowed" (its Rust
        # state is not shared-safe); a deep copy is a few MB, as the copy's own tokenizer was before
        twin.tok = copy.deepcopy(self.tok)
        twin.stream = own_stream(self.torch, next(self.model.model.embed_tokens.parameters()).device)
        if tokens_per_batch:
            twin.tokens_per_batch = int(tokens_per_batch)
        twin.shared_weights = True
        return twin

    def _ids(self, text: str) -> list[int]:
        body = self.tok.encode(text, add_special_tokens=False)[: self.max_tokens - len(self.pre) - len(self.suf)]
        return self.pre + body + self.suf

    def score(self, texts: list[str], shared_stream: bool = False) -> list[float]:
        torch = self.torch
        ids = [self._ids(t) for t in texts]
        order = sorted(range(len(ids)), key=lambda i: len(ids[i]))
        scores = [0.0] * len(ids)
        pad = self.tok.pad_token_id
        dev = next(self.model.model.embed_tokens.parameters()).device
        with torch.inference_mode(), on_stream(torch, None if shared_stream else self.stream):
            i = 0
            while i < len(order):
                j, longest = i, 0
                while j < len(order) and max(longest, len(ids[order[j]])) * (j - i + 1) <= self.tokens_per_batch:
                    longest = max(longest, len(ids[order[j]]))
                    j += 1
                j = max(j, i + 1)
                batch = order[i:j]
                n = max(len(ids[k]) for k in batch)
                inp = torch.tensor([[pad] * (n - len(ids[k])) + ids[k] for k in batch], device=dev)
                mask = torch.tensor([[0] * (n - len(ids[k])) + [1] * len(ids[k]) for k in batch], device=dev)
                h = self.model.model(input_ids=inp, attention_mask=mask).last_hidden_state[:, -1, :]
                z = h.float().to(self.w.device) @ self.w.T
                for k, v in zip(batch, (z[:, 1] - z[:, 0]).cpu().tolist()):
                    scores[k] = float(v)
                i = j
        return scores

    def info(self) -> dict:
        dev = next(self.model.parameters()).device
        out = {k: self.cfg.get(k) for k in ("model", "revision", "kind", "max_tokens")} | {
            "precision": self.precision, "device": str(dev), "tokens_per_batch": self.tokens_per_batch,
            "shared_weights": bool(getattr(self, "shared_weights", False))}
        if dev.type == "cuda":                          # D-388: what the card holds, so a second copy is sized by data
            out["card_memory_gib"] = {"allocated": round(self.torch.cuda.memory_allocated(dev) / 2**30, 2),
                                      "peak": round(self.torch.cuda.max_memory_allocated(dev) / 2**30, 2),
                                      # D-419: what PyTorch holds cached (nvidia-smi counts it as used;
                                      # the 45.4 of 46.1 GB peak on 24 Dec, D-418 F7, was read there)
                                      "reserved": round(self.torch.cuda.memory_reserved(dev) / 2**30, 2),
                                      "peak_reserved": round(self.torch.cuda.max_memory_reserved(dev) / 2**30, 2),
                                      "total": round(self.torch.cuda.get_device_properties(dev).total_memory / 2**30, 2)}
        return out


try:                                              # request bodies at module level: FastAPI resolves them here
    from pydantic import BaseModel

    class EmbeddingsIn(BaseModel):
        input: list[str] | str
        model: str | None = None
        stream: str | None = None                 # D-389: "shared" runs on the card's default stream (the old way)

    class RerankIn(BaseModel):
        query: str
        texts: list[str]
        raw_scores: bool = True
        truncate: bool = True
        lane: str | None = None                   # D-388: "second" asks for the second copy when one is loaded
        stream: str | None = None                 # D-389: "shared" runs on the card's default stream (the old way)
except ImportError:                               # the service's own host always has them; a bare import still works
    EmbeddingsIn = RerankIn = None


def _device(backend) -> str:
    try:
        return str((backend.info() or {}).get("device") or "?")
    except Exception:                             # noqa: BLE001 -- a backend that cannot say shares the default lock
        return "?"


def _card(backend) -> int | None:
    """the CUDA card index a backend's weights sit on, or None (CPU, a fake)"""
    try:
        dev = next(backend.model.model.embed_tokens.parameters()).device
        return dev.index if dev.type == "cuda" else None
    except Exception:                             # noqa: BLE001
        return None


def second_mode(second_dev: str, first_card: int | None) -> str:
    """D-420: how the judgment search's lane is served. NIZAM_GPU_SERVICE_SECOND_MODE = auto (default) | shared |
    copy. auto: no second device -> "none"; the same card as the first copy -> "shared" (a lane on its weights);
    another card -> "copy" (D-388's case on Kaggle's two T4s, where the copy brings a second card's compute)."""
    want = os.environ.get("NIZAM_GPU_SERVICE_SECOND_MODE", "auto").strip().lower()
    if want not in ("auto", "shared", "copy"):
        raise ValueError(f"NIZAM_GPU_SERVICE_SECOND_MODE is auto, shared or copy, not {want!r}")
    if not second_dev:
        return "none"
    if want != "auto":
        return want
    return "shared" if first_card is not None and str(first_card) == second_dev else "copy"


def memory_budget() -> float | None:
    """D-420 (D-418 F7): NIZAM_GPU_SERVICE_MEMORY_GIB caps what this process may hold on each card it uses
    (torch.cuda.set_per_process_memory_fraction), so the retrieval models can never take the memory the writer
    beside them on the same card needs. An allocation past the cap raises in the request that made it; the request
    is answered 503 and the reader told the search model is unavailable -- never a writer that dies mid-answer.
    Unset: no cap, as before. Returns the cap applied."""
    raw = os.environ.get("NIZAM_GPU_SERVICE_MEMORY_GIB", "").strip()
    if not raw:
        return None
    gib = float(raw)
    import torch
    if not torch.cuda.is_available():
        return None
    for i in range(torch.cuda.device_count()):
        total = torch.cuda.get_device_properties(i).total_memory / 2**30
        torch.cuda.set_per_process_memory_fraction(min(1.0, gib / total), i)
    return gib


def _over_budget(exc: Exception) -> bool:
    """a CUDA out-of-memory error (the budget or the card), told apart from any other failure"""
    return type(exc).__name__ in ("OutOfMemoryError",) or "CUDA out of memory" in str(exc)


def create_app(encoder=None, reranker=None, second=None):
    """the HTTP surface over injected backends (tests inject fakes); either may be None (that endpoint is 503).

    D-388: one lock per card, not one for the service. A card runs one batch at a time (the batch is the unit of
    parallelism), but the two T4s no longer wait for each other: the encoder (card 0) and the reranker (card 1) each
    have their own. `second` is an optional second copy of the same reranker on another card, used only by requests
    that ask for lane "second" (the judgment search's paragraph chooser); law ranking always runs on the first copy,
    so the gate's scores come from the card and batch they were calibrated on. The second copy has its own lock even
    beside the encoder: an encode (one question, a few hundred tokens) runs between its batches."""
    from fastapi import FastAPI, HTTPException

    app = FastAPI(title="nizam GPU inference service")

    def _release():
        try:
            import torch
            torch.cuda.empty_cache()
        except Exception:                         # noqa: BLE001 -- a host without torch (the tests' fakes)
            pass
    locks: dict[str, threading.Lock] = {}
    for b in (encoder, reranker):
        if b is not None:
            locks.setdefault(_device(b), threading.Lock())
    enc_lock = locks.get(_device(encoder)) if encoder is not None else None
    rr_lock = locks.get(_device(reranker)) if reranker is not None else None
    second_lock = threading.Lock()
    # D-336: behind a public tunnel the service asks for the bearer token whose SHA-256 is set here (the host keeps
    # only the digest); unset (a private network, the tests) it is open as before. The questions it sees are users'.
    want = os.environ.get("NIZAM_GPU_SERVICE_TOKEN_SHA256", "").strip().lower()
    if want:
        import hashlib
        import secrets
        from fastapi import Request
        from fastapi.responses import JSONResponse

        @app.middleware("http")
        async def bearer(request: Request, call_next):
            got = request.headers.get("Authorization", "")
            digest = hashlib.sha256(got.removeprefix("Bearer ").encode()).hexdigest()
            if not got.startswith("Bearer ") or not secrets.compare_digest(digest, want):
                return JSONResponse({"detail": "Unauthorized"}, status_code=401)
            return await call_next(request)

    @app.get("/health")
    def health():
        return {"status": "ok", "encoder": encoder.info() if encoder else None,
                "reranker": reranker.info() if reranker else None,
                "reranker_second": second.info() if second else None}

    @app.post("/v1/embeddings")
    def embeddings(body: EmbeddingsIn):
        if encoder is None:
            raise HTTPException(503, "no encoder on this service")
        texts = [body.input] if isinstance(body.input, str) else body.input
        if not texts or len(texts) > 256:
            raise HTTPException(422, "1 to 256 inputs")
        if body.stream not in (None, "own", "shared"):
            raise HTTPException(422, "stream is own or shared")
        kw = {"shared_stream": True} if body.stream == "shared" else {}
        try:
            with enc_lock:
                vecs = encoder.embed(texts, **kw)
        except Exception as exc:                  # noqa: BLE001
            if not _over_budget(exc):
                raise
            _release()
            raise HTTPException(503, "the card's memory budget was reached; retry later") from None
        return {"object": "list", "model": encoder.info()["model"],
                "data": [{"object": "embedding", "index": i, "embedding": v} for i, v in enumerate(vecs)]}

    @app.post("/rerank")
    def rerank(body: RerankIn):
        if reranker is None:
            raise HTTPException(503, "no reranker on this service")
        if not body.texts or len(body.texts) > 200:
            raise HTTPException(422, "1 to 200 texts")
        if body.lane not in (None, "first", "second"):
            raise HTTPException(422, "lane is first or second")
        if body.stream not in (None, "own", "shared"):
            raise HTTPException(422, "stream is own or shared")
        kw = {"shared_stream": True} if body.stream == "shared" else {}
        try:
            if body.lane == "second" and second is not None:
                with second_lock:
                    s = second.score(body.texts, **kw)
            else:                                 # no second lane: the first serves it, as before D-388
                with rr_lock:
                    s = reranker.score(body.texts, **kw)
        except Exception as exc:                  # noqa: BLE001
            if not _over_budget(exc):
                raise
            _release()
            raise HTTPException(503, "the card's memory budget was reached; retry later") from None
        return sorted(({"index": i, "score": v} for i, v in enumerate(s)), key=lambda r: -r["score"])

    return app


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8090)
    a = ap.parse_args()
    import uvicorn
    enc_dir = os.environ.get("NIZAM_GPU_SERVICE_ENCODER_DIR")
    rr_dir = os.environ.get("NIZAM_GPU_SERVICE_RERANKER_DIR")
    if not (enc_dir or rr_dir):
        raise SystemExit("set NIZAM_GPU_SERVICE_ENCODER_DIR and/or NIZAM_GPU_SERVICE_RERANKER_DIR")
    # D-388: NIZAM_GPU_SERVICE_RERANKER_SECOND_DEVICE=0 loads a second copy of the same bundle on that card (the
    # judgment search's lane); NIZAM_GPU_SERVICE_SECOND_TOKENS sets its batch (default: the first copy's)
    second_dev = os.environ.get("NIZAM_GPU_SERVICE_RERANKER_SECOND_DEVICE", "").strip()
    budget_gib = memory_budget()                  # D-420: before any weights, so the cap covers everything loaded
    encoder = EncoderBackend(Path(enc_dir)) if enc_dir else None
    first = RerankerBackend(Path(rr_dir)) if rr_dir else None
    second = None
    second_tokens = int(os.environ.get("NIZAM_GPU_SERVICE_SECOND_TOKENS") or 0) or None
    mode = second_mode(second_dev, _card(first) if first else None)
    if rr_dir and mode == "shared":           # D-420: one card -- a lane on the first copy's weights
        second = first.lane(second_tokens)
        print(f"NQ_STAGE=second_reranker_lane shared weights on card {second_dev}", flush=True)
    elif rr_dir and mode == "copy":
        try:            # the card may not hold it: then the first copy serves both lanes, exactly as before D-388
            second = RerankerBackend(Path(rr_dir), device=second_dev, tokens_per_batch=second_tokens)
        except Exception as exc:  # noqa: BLE001
            print(f"NQ_STAGE=second_reranker_not_loaded {type(exc).__name__}: {str(exc)[:200]}", flush=True)
            import torch
            torch.cuda.empty_cache()
    if budget_gib:
        print(f"NQ_STAGE=memory_budget {budget_gib} GiB per card", flush=True)
    app = create_app(encoder, first, second)
    uvicorn.run(app, host=a.host, port=a.port, workers=1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
