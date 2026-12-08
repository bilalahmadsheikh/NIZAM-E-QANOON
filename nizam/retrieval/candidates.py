"""Hybrid candidates (D-098, D-099; docs/04 §4, §5, R1): the fused lexical units and the dense units, fused by RRF
across generators.

    from nizam.retrieval.candidates import candidates
    r = candidates("Can my husband marry again without my permission?", Filters(as_of=date.today()), k=50)

The two generators run side by side (docs/04 §4: parallel candidate generators). The dense job -- encode the question
with the shared inference worker, then nizam.retrieval.lexical.dense_units on its own connection -- starts first, on a
worker thread; the lexical generator runs meanwhile on the request's thread, and fusion waits for the dense job only
when the lexical windows are done. The encoders and the database driver release the GIL, so the overlap is real
(measured, D-098). The question is encoded in its natural form, not frame-stripped. Everything after the generators
-- citations first, RRF k = 60 across generators, the INV-5 gate on the top units -- is nizam.retrieval.lexical's core.

Two embedding generations can be active at once, one per encoder device (D-099):
  gpu  Qwen3-Embedding-8B; the question is encoded by the GPU host's service (nizam.inference.remote)
  cpu  bge-m3; int8 ONNX in this process (nizam.inference.encoder) -- any host, no GPU
The profile is NIZAM_DENSE_PROFILE = gpu | cpu | auto (default auto: gpu when NIZAM_GPU_ENCODER_URL is set). The
encoder decides which space is searched (unit_search.generation_for), so the two are never mixed.

Degradation (docs/04 §9.2), each MARKED, never passed off as the better path:
  * the gpu profile cannot encode (service down, wrong model, its generation not loaded) -> the cpu generation's
    dense units, `degraded = "dense_cpu"`, reason in the trace;
  * no dense generator at all -> the lexical fusion, `degraded = "lexical_only"`.
Only DenseUnavailable (and an encoder failing to load) degrades; any other error is an error. The gate's threshold
does not move for it.

`dense=False` gives the lexical fusion alone. `encoder=` injects an encoder (evaluation replays GPU-made question
vectors through evals/precomputed_encoder.py); an injected encoder never falls back.
"""
from __future__ import annotations

import logging
import os
import time
from concurrent.futures import ThreadPoolExecutor

from nizam.retrieval.lexical import DenseUnavailable, LexicalResult, dense_units, effective_filters, lexical_candidates
from nizam.retrieval.query import QuerySpec, parse
from nizam.storage.lexical import Filters

log = logging.getLogger(__name__)


def dense_text(spec: QuerySpec, windows: bool | None = None) -> str:
    """what the encoder reads. A question the alias and lay tables glossed (D-105, D-189) also carries the statute's
    words, in brackets after it, where the slate is dense alone (the GPU profile, `windows` False, SLATE_WINDOWS): there
    the glosses reach no other generator. Adopted D-248 after the test was read once (evals/results/
    dense-gloss-rule-2026-12-01.json): glossed dev cases' recall@50 .852 -> .963, test sufficient +1, passes unchanged.
    Elsewhere (the CPU's BM25 windows already read the glosses) the question as asked (D-098). NIZAM_DENSE_GLOSS=on or
    off forces either way, as the measurement's arms did. The question's own words are never changed."""
    mode = os.environ.get("NIZAM_DENSE_GLOSS", "auto").strip().lower()
    if spec.gloss and (mode == "on" or (mode == "auto" and windows is False)):
        return f"{spec.text} ({', '.join(spec.gloss)})"
    return spec.text


# dense jobs of concurrent requests; each holds one database connection while it runs (~0.3 s)
_POOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix="nizam-dense")


def candidates(question, filters: Filters, k: int = 50, dense: bool = True, connect_fn=None,
               encoder=None, windows: bool = True) -> LexicalResult:
    """`windows=False`: the citation fast path and the dense units, no BM25 windows (D-101). If the dense generator
    cannot run, the full lexical fusion is served instead, marked lexical_only -- never citations alone."""
    spec = question if isinstance(question, QuerySpec) else parse(question)
    if not dense:
        return lexical_candidates(spec, filters, k, connect_fn)
    return _with_dense(spec, filters, k, connect_fn, lexical=True, encoder=encoder, windows=windows)


def dense_only(question, filters: Filters, k: int = 50, connect_fn=None, encoder=None) -> LexicalResult:
    """the dense generator alone, collapsed to units and through the same INV-5 gate: the ablation row docs/10 asks
    for (BM25 only -> dense only -> hybrid). Not a serving path."""
    spec = question if isinstance(question, QuerySpec) else parse(question)
    return _with_dense(spec, filters, k, connect_fn, lexical=False, encoder=encoder)


def profile() -> str:
    p = os.environ.get("NIZAM_DENSE_PROFILE", "auto").strip().lower()
    if p == "auto":
        return "gpu" if os.environ.get("NIZAM_GPU_ENCODER_URL") else "cpu"
    if p not in ("gpu", "cpu"):
        raise ValueError(f"NIZAM_DENSE_PROFILE must be gpu, cpu or auto, not {p!r}")
    return p


def _load_encoder(device: str = "cpu"):
    try:
        if device == "gpu":
            from nizam.inference.remote import remote_encoder
            return remote_encoder()          # validated against the corpus run's question vectors on first use
        from nizam.inference.encoder import encoder
        return encoder()                     # loaded once per process; files missing -> OSError, bad json -> ValueError
    except (OSError, ImportError, ValueError) as exc:
        raise DenseUnavailable(f"{device} encoder: {type(exc).__name__}: {exc}") from exc


def _run_dense(text: str, filters: Filters, enc, connect_fn):
    t = time.perf_counter()
    try:
        qvec = enc.embed(text)
    except (OSError, ValueError, ImportError) as exc:
        raise DenseUnavailable(f"{type(exc).__name__}: {exc}") from exc
    encode_ms = round((time.perf_counter() - t) * 1000)
    units, tr = dense_units(qvec, filters, enc.info, connect_fn)
    return units, tr | {"encode": encode_ms, "encoder": {"model": enc.info.model, "revision": enc.info.revision},
                        "_qvec": qvec}


def cpu_models_allowed() -> bool:
    """D-338 (owner, 8 Dec 2026): the laptop's own encoder and reranker serve only when asked for. NIZAM_CPU_MODELS=off
    (set by tools/kaggle/nq_connect.sh) forbids them: a GPU failure degrades to lexical_only / unreranked, marked,
    never to the CPU models. Default on (evaluations and tests that compare profiles)."""
    return os.environ.get("NIZAM_CPU_MODELS", "on").strip().lower() != "off"


def _dense_job(text: str, filters: Filters, enc, connect_fn, fallback=None):
    """the dense generator; `fallback` (a loader of the cpu encoder) runs if the gpu one cannot"""
    try:
        return _run_dense(text, filters, enc, connect_fn)
    except DenseUnavailable as exc:
        if fallback is None:
            raise
        log.warning("gpu dense generator unavailable, using the cpu generation: %s", exc)
        units, tr = _run_dense(text, filters, fallback(), connect_fn)
        return units, tr | {"fell_back": f"{enc.info.model}: {exc}"}


def _with_dense(spec: QuerySpec, filters: Filters, k: int, connect_fn, lexical: bool, encoder=None,
                windows: bool | None = None) -> LexicalResult:
    fell_back = None
    try:
        if encoder is not None:
            enc, fallback = encoder, None
        elif profile() == "gpu":
            if not cpu_models_allowed():          # D-338 (owner): no laptop encoder; a GPU failure serves lexical_only
                enc, fallback = _load_encoder("gpu"), None
            else:
                try:
                    enc, fallback = _load_encoder("gpu"), (lambda: _load_encoder("cpu"))
                except DenseUnavailable as exc:
                    log.warning("gpu encoder unavailable, using the cpu generation: %s", exc)
                    fell_back, enc, fallback = str(exc), _load_encoder("cpu"), None
        else:
            if not cpu_models_allowed():
                raise DenseUnavailable("NIZAM_CPU_MODELS=off: the laptop encoder is not used (D-338)")
            enc, fallback = _load_encoder("cpu"), None
        job = _POOL.submit(_dense_job, dense_text(spec, windows), effective_filters(spec, filters), enc, connect_fn, fallback)
        r = lexical_candidates(spec, filters, k, connect_fn, dense_job=job, lexical=lexical, windows=windows)
    except DenseUnavailable as exc:                    # no model files / no runtime / not the active space
        if not lexical:
            raise                                      # the dense-only ablation has nothing to fall back to
        log.warning("dense generator unavailable, serving lexical_only: %s", exc)
        r = lexical_candidates(spec, filters, k, connect_fn)
        r.degraded = "lexical_only"
        r.trace["degraded"] = {"mode": "lexical_only", "reason": f"{type(exc).__name__}: {exc}"}
        return r
    stage = r.trace["dense_stage_ms"]
    r.trace["encode_ms"] = stage["encode"]
    r.trace["encoder"] = stage.pop("encoder")
    fell_back = fell_back or r.trace.pop("dense_fell_back", None)
    if fell_back:
        r.degraded = "dense_cpu"
        r.trace["degraded"] = {"mode": "dense_cpu", "reason": fell_back}
    return r
