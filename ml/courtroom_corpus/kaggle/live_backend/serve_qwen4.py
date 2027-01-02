"""Nomosphere's live inference on Kaggle with the project's writer, Qwen4-35B-A3B (D-333).

The same contract as serve_qwen.py (the local courtroom service's KaggleTunnelLLM does not change): bearer-token
`GET /ready`, `POST /v1/generate` {system, payload, schema} -> {content, model, digest}, `POST /shutdown`. Behind it,
instead of transformers + Qwen3-14B, the pinned llama.cpp server holds the writer's 4-bit build (ggml-org
Qwen4-35B-A3B-GGUF Q4_K_M, D-278) across both T4s, thinking off, and the reply is constrained to the JSON Schema by
llama.cpp's grammar (response_format json_schema), as nizam.generation.providers.openai_compat sends it.

Environment: NQ_LLAMA_URL (the llama-server, default http://127.0.0.1:8080), NQ_LLAMA_ALIAS, NQ_KAGGLE_MODEL,
NQ_KAGGLE_TUNNEL_TOKEN_SHA256 (the launcher writes only the digest into Kaggle's stored source).
"""
from __future__ import annotations

import hashlib
import json
import os
import secrets
import threading
import urllib.error
import urllib.request
from typing import Any, Literal

import uvicorn
from fastapi import Body, Depends, FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

LLAMA_URL = os.environ.get("NQ_LLAMA_URL", "http://127.0.0.1:8080").rstrip("/")
ALIAS = os.environ.get("NQ_LLAMA_ALIAS", "qwen4-35b-a3b-q4km")
MODEL_NAME = os.environ.get("NQ_KAGGLE_MODEL", "Qwen/Qwen4-35B-A3B")
HOST = os.environ.get("NQ_HOST", "Kaggle")         # D-419: where this session runs, for the ready text
TOKEN_SHA256 = os.environ.get("NQ_KAGGLE_TUNNEL_TOKEN_SHA256", "")
GGUF_REVISION = os.environ.get("NQ_GGUF_REVISION", "")
MAX_REQUEST_BYTES = 200_000
if len(TOKEN_SHA256) != 64:
    raise RuntimeError("Set NQ_KAGGLE_TUNNEL_TOKEN_SHA256 (the SHA-256 of a 32+ character token).")
MODEL_DIGEST = hashlib.sha256(f"{MODEL_NAME}:{ALIAS}:{GGUF_REVISION}".encode()).hexdigest()[:16]
# D-388: as many requests at once as the server has slots (NQ_SLOTS, set by the launcher); one slot = one at a time
generation_lock = threading.BoundedSemaphore(max(1, int(os.environ.get("NQ_SLOTS", "1") or 1)))
# D-423: the slots share one context (-kvu). On 27 Dec three long answers held 23,401 + 23,778 + 18,358 = 65,537 tokens
# of 65,536 and llama-server stopped all three. So a request also waits until its prompt and its longest reply fit
# beside those already running. NQ_CTX_TOKENS is the server's -c, set by the launcher; 0 keeps the slots alone.
CTX_TOKENS = int(os.environ.get("NQ_CTX_TOKENS", "0") or 0)
TEMPLATE_TOKENS = 256                              # the chat template around the messages


class ContextRoom:
    """tokens of the shared context, given out in the order asked; a request larger than all of it runs alone"""
    def __init__(self, total: int):
        self.total, self.free = total, total
        self.turn, self.next = 0, 0
        self.cond = threading.Condition()

    def take(self, need: int) -> int:
        if not self.total:
            return 0
        need = min(max(1, need), self.total)
        with self.cond:
            mine, self.next = self.next, self.next + 1
            while self.turn != mine or self.free < need:
                self.cond.wait()
            self.free -= need
            self.turn += 1
            self.cond.notify_all()
        return need

    def give(self, held: int) -> None:
        if held:
            with self.cond:
                self.free += held
                self.cond.notify_all()


room = ContextRoom(CTX_TOKENS)


def tokens_needed(body: dict) -> int:
    """the prompt's tokens by the server's own tokenizer (its size in bytes / 2 if it cannot be asked: never fewer for
    this text) + the longest reply the request allows"""
    text = "\n".join(m["content"] if isinstance(m.get("content"), str) else json.dumps(m.get("content"))
                     for m in body.get("messages") or [])
    try:
        n = len(llama("/tokenize", {"content": text}, timeout=30)["tokens"])
    except (urllib.error.URLError, OSError, ValueError, KeyError, TypeError):
        n = len(text.encode()) // 2
    return n + TEMPLATE_TOKENS + int(body.get("max_tokens") or 2000)


class Slot:
    """one of the server's slots and the request's share of the context, given back together, once"""
    def __init__(self, body: dict):
        self.need = tokens_needed(body) if room.total else 0

    def acquire(self) -> "Slot":
        generation_lock.acquire()
        try:
            self.held = room.take(self.need)
        except BaseException:
            generation_lock.release()
            raise
        return self

    def release(self) -> None:
        room.give(self.held)
        generation_lock.release()

    def __enter__(self):
        return self.acquire()

    def __exit__(self, *exc):
        self.release()
# D-401: the courtroom adapter, loaded unapplied beside the writer's (one copy of the model serves both). A courtroom
# request turns it on by name ("adapter": "court"); every other request is unchanged. Set by the launcher only when the
# session holds the adapter, its sha256 checked before the server started.
COURT_LORA_FILE = os.environ.get("NQ_COURT_LORA_FILE", "")
COURT_LORA_SHA256 = os.environ.get("NQ_COURT_LORA_SHA256", "")


class GenerateRequest(BaseModel):
    system: str = Field(min_length=1, max_length=30_000)
    payload: dict[str, Any]
    schema_: dict[str, Any] = Field(alias="schema")
    adapter: Literal["court"] | None = None


def adapter_id(name: str) -> int:
    """the llama-server id of a named adapter, read from its own list; refused (never the base instead) when absent,
    so a comparison or a hearing can never be told it used the adapter when it did not"""
    if name != "court" or not COURT_LORA_FILE:
        raise HTTPException(409, f"the {name} adapter is not loaded in this session")
    try:
        held = llama("/lora-adapters", timeout=30)
    except (urllib.error.URLError, OSError) as exc:
        raise HTTPException(503, f"llama-server unavailable: {exc}")
    ids = [a.get("id") for a in held if str(a.get("path", "")).replace("\\", "/").rsplit("/", 1)[-1] == COURT_LORA_FILE]
    if len(ids) != 1 or not isinstance(ids[0], int):
        raise HTTPException(409, f"the court adapter {COURT_LORA_FILE} is not held by llama-server")
    return ids[0]


# D-404: llama-server gives a request that names no adapter its start-up list, every adapter at its --lora scale (1.0);
# --lora-init-without-apply keeps them off the context, not off such a request (server-context.cpp get_task_lora: an
# empty per-request list means the global one). A request naming some adapters gets the others at 0. So the proxy
# makes every request it forwards name every adapter the server holds: what was asked for at its scale, the rest at 0.
_held_ids: list[int] | None = None


def held_adapter_ids() -> list[int]:
    """the ids of the adapters llama-server holds (fixed for the session; read once, not cached on a failure)"""
    global _held_ids
    if _held_ids is None:
        held = llama("/lora-adapters", timeout=30)
        _held_ids = sorted(a["id"] for a in held if isinstance(a, dict) and isinstance(a.get("id"), int)) \
            if isinstance(held, list) else []
    return _held_ids


def stated_lora(asked: Any) -> list[dict] | None:
    """the request's adapters with every other held adapter stated at 0; None when the server holds none and none
    was asked for (the request is then forwarded unchanged)"""
    scales = {i: 0.0 for i in held_adapter_ids()}
    for item in asked or []:
        if isinstance(item, dict) and isinstance(item.get("id"), int):
            scales[item["id"]] = float(item.get("scale", 1.0))
    return [{"id": i, "scale": s} for i, s in sorted(scales.items())] or None


def with_stated_lora(body: dict) -> dict:
    lora = stated_lora(body.get("lora"))
    return body if lora is None else {**body, "lora": lora}


def require_token(request: Request) -> None:
    value = request.headers.get("Authorization", "")
    presented = hashlib.sha256(value.removeprefix("Bearer ").encode()).hexdigest()
    if not value.startswith("Bearer ") or not secrets.compare_digest(presented, TOKEN_SHA256):
        raise HTTPException(401, "Unauthorized")


def llama(path: str, body: dict | None = None, timeout: float = 900) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(LLAMA_URL + path, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.load(response)


app = FastAPI(title="Nizam-e-Qanoon temporary Kaggle inference (Qwen4)")


@app.middleware("http")
async def request_size_limit(request: Request, call_next):
    length = request.headers.get("content-length")
    if length and int(length) > MAX_REQUEST_BYTES:
        raise HTTPException(413, "Request is too large")
    return await call_next(request)


@app.get("/ready", dependencies=[Depends(require_token)])
def ready() -> dict[str, str | bool]:
    try:
        ids = [m.get("id") for m in llama("/v1/models", timeout=10).get("data", [])]
    except (urllib.error.URLError, OSError, ValueError) as exc:
        return {"ready": False, "model": MODEL_NAME, "digest": f"kaggle:{MODEL_DIGEST}", "detail": f"llama-server: {exc}"}
    ok = ALIAS in ids                              # the server must be this model, or nothing is sent
    return {"ready": ok, "model": MODEL_NAME, "digest": f"kaggle:{MODEL_DIGEST}",
            "detail": f"{HOST} GPU model is ready (Qwen4-35B-A3B, llama.cpp)" if ok else f"server reports {ids}"}


@app.post("/shutdown", dependencies=[Depends(require_token)])
def shutdown() -> dict[str, bool]:
    """Exit so the launcher job ends and stops using GPU quota."""
    threading.Timer(1.0, os._exit, args=(0,)).start()
    return {"stopping": True}


@app.post("/v1/generate", dependencies=[Depends(require_token)])
def generate(body: GenerateRequest) -> dict[str, str]:
    instruction = (
        f"{body.system}\n\nReturn JSON only. It must validate against this JSON Schema:\n"
        f"{json.dumps(body.schema_, ensure_ascii=False)}"
    )
    request = {
        "model": ALIAS,
        "messages": [{"role": "system", "content": instruction},
                     {"role": "user", "content": json.dumps(body.payload, ensure_ascii=False)}],
        "temperature": 0,
        "max_tokens": int(body.payload.get("generation", {}).get("num_predict", 400)),
        "response_format": {"type": "json_schema", "json_schema": {"name": "reply", "schema": body.schema_}},
        "chat_template_kwargs": {"enable_thinking": False},
    }
    digest = f"kaggle:{MODEL_DIGEST}"
    asked = []
    if body.adapter:
        asked = [{"id": adapter_id(body.adapter), "scale": 1.0}]
        digest += f"+court:{COURT_LORA_SHA256[:16]}"
    try:
        lora = stated_lora(asked)                  # D-404: every held adapter named; the base request has all at 0
    except (urllib.error.URLError, OSError) as exc:
        raise HTTPException(503, f"llama-server unavailable: {exc}")
    if lora is not None:
        request["lora"] = lora
    with Slot(request):
        try:
            reply = llama("/v1/chat/completions", request)
        except urllib.error.HTTPError as exc:
            raise HTTPException(503, f"llama-server refused the request: {exc.code} {exc.read()[:300]!r}")
        except (urllib.error.URLError, OSError) as exc:
            raise HTTPException(503, f"llama-server unavailable: {exc}")
    usage = reply.get("usage", {})
    print(f"NQ_PROMPT_TOKENS={usage.get('prompt_tokens')} NQ_COMPLETION_TOKENS={usage.get('completion_tokens')}", flush=True)
    content = (reply["choices"][0]["message"].get("content") or "").strip()
    return {"content": content, "model": MODEL_NAME, "digest": digest}


# The writer's own path (D-333): nizam.generation.providers.openai_compat talks to the same llama-server through the
# same tunnel and the same token, so one Kaggle session serves the courtroom and the grounded answers. Forwarded
# verbatim: the adapter pins the model (GET /v1/models, the reply's `model`) and builds the body itself.
@app.get("/v1/models", dependencies=[Depends(require_token)])
def models() -> dict:
    try:
        return llama("/v1/models", timeout=10)
    except (urllib.error.URLError, OSError) as exc:
        raise HTTPException(503, f"llama-server unavailable: {exc}")


# D-346: the writer's fine-tune is a LoRA the server holds unapplied (--lora-init-without-apply). The writer's adapter
# pins it by file name here and turns it on per request; every other request has it at 0, stated by the proxy (D-404).
@app.get("/lora-adapters", dependencies=[Depends(require_token)])
def lora_adapters() -> list:
    try:
        return llama("/lora-adapters", timeout=30)   # D-470: answered between two batches; a long prompt held it past 10 s
    except (urllib.error.URLError, OSError) as exc:
        raise HTTPException(503, f"llama-server unavailable: {exc}")


LLAMA_LOG = os.environ.get("NQ_LLAMA_LOG", "/kaggle/working/llama.log")
_LOG_WORDS = ("error", "fail", "abort", "cuda", "out of memory", "assert", "exceed", "no free", "kv cache")


def report_failure(code: int, said: str) -> None:
    """D-393: a failed writer request leaves its reason in the session's own log (the kernel output, kept after the
    session is deleted): the status, llama-server's reply, and the llama-server log lines around the failure that name
    an error (never its prompt or slot text: only lines carrying one of _LOG_WORDS, at most 20)."""
    lines = []
    try:
        with open(LLAMA_LOG, encoding="utf-8", errors="replace") as f:
            tail = f.readlines()[-400:]
        lines = [ln.strip()[:300] for ln in tail if any(w in ln.lower() for w in _LOG_WORDS)][-20:]
    except OSError:
        pass
    print("NQ_LLAMA_ERROR=" + json.dumps({"status": code, "said": " ".join(said.split())[:500], "log": lines}),
          flush=True)


def llama_stream(body: dict) -> StreamingResponse:
    """D-399: a streamed request's server-sent events, passed on as llama-server sends them. The slot is held until the
    stream ends or the reader goes away; a refusal before the stream opens is the same error a plain request gets"""
    try:
        body = with_stated_lora(body)              # D-404
    except (urllib.error.URLError, OSError) as exc:
        report_failure(503, f"llama-server unavailable: {exc}")
        raise HTTPException(503, f"llama-server unavailable: {exc}")
    slot = Slot(body).acquire()
    try:
        req = urllib.request.Request(LLAMA_URL + "/v1/chat/completions", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        response = urllib.request.urlopen(req, timeout=900)
    except urllib.error.HTTPError as exc:
        slot.release()
        said = exc.read()[:500].decode("utf-8", "replace")
        report_failure(exc.code, said)
        raise HTTPException(exc.code, said)
    except (urllib.error.URLError, OSError) as exc:
        slot.release()
        report_failure(503, f"llama-server unavailable: {exc}")
        raise HTTPException(503, f"llama-server unavailable: {exc}")
    except BaseException:
        slot.release()
        raise

    def chunks():
        try:
            while True:
                piece = response.read1(65536)
                if not piece:
                    break
                yield piece
        except OSError as exc:                     # the server went away mid-stream: said in the log, the stream cut
            report_failure(503, f"llama-server stream cut: {exc}")
        finally:
            response.close()
            slot.release()

    return StreamingResponse(chunks(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.post("/v1/chat/completions", dependencies=[Depends(require_token)])
def chat_completions(body: dict[str, Any] = Body(...)):
    if body.get("stream") is True:
        return llama_stream(body)
    with Slot(body):                               # a sync route: FastAPI runs it in its thread pool
        try:
            return llama("/v1/chat/completions", with_stated_lora(body))   # D-404
        except urllib.error.HTTPError as exc:
            said = exc.read()[:500].decode("utf-8", "replace")
            report_failure(exc.code, said)
            raise HTTPException(exc.code, said)
        except (urllib.error.URLError, OSError) as exc:
            report_failure(503, f"llama-server unavailable: {exc}")
            raise HTTPException(503, f"llama-server unavailable: {exc}")
        except Exception as exc:                   # anything else was an unexplained 500 (D-392's S4-C17)
            report_failure(500, f"{type(exc).__name__}: {exc}")
            raise HTTPException(500, f"proxy: {type(exc).__name__}")


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
