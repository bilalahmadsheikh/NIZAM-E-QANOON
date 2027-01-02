"""The cross-encoder stage (D-101; docs/04 §5.1, §9): the gated candidates, reordered by relevance to the question.

    from nizam.retrieval.rerank import ranked
    r = ranked("Can my landlord evict me for not paying rent?", Filters(as_of=date.today()), k=50)
    r.candidates -> UnitCandidate(..., rank = reranked position, rerank_score = the model's logit)

What it does, after nizam.retrieval.candidates has produced k gated units:
  1. reads each unit's passage from L2 (Session.unit_passages: the unit's prefix and its OPERATIVE words at the
     request's as_of and territory -- INV-5 holds for what the model reads, not only for what is returned);
  2. scores (question, passage) with the shared inference worker's reranker (nizam.inference.reranker) -- the first
     `depth` units, passages cut at `chars`, both per device (RERANK_INPUT); deeper units keep their fused order;
  3. keeps the units the citation fast path resolved first, in their order (a cited section is the user's own
     identifier, docs/04 §2.2), and orders the rest by score, ties in fused order;
  4. records model, revision, device, every unit's score and the stage times in the trace (INV-3, docs/04 §9.3).

Profiles follow the dense ones (D-099): NIZAM_RERANK_PROFILE = gpu | cpu | auto | off (default auto: gpu when
NIZAM_GPU_RERANKER_URL is set, else cpu). The slate each profile reranks is the bake-off's choice (SLATE_WINDOWS).

Degradation (docs/04 §9.2), each MARKED in `degraded` and the trace, never passed off as the better path:
  * the gpu reranker cannot load or answer -> the cpu reranker, "rerank_cpu";
  * no reranker at all (or profile off) -> the fused order, "unreranked". docs/04: the gate then needs its own
    degraded-mode calibration, and abstains until that has shipped -- the gate reads this mark.
Only a reranker failing to load or answer (OSError, ValueError, ImportError) degrades; any other error is an error.
"""
from __future__ import annotations

import logging
import os
import re
import time
from dataclasses import replace

from nizam.retrieval.candidates import candidates, profile as dense_profile
from nizam.retrieval import aliases as _aliases
from nizam.retrieval.lexical import LexicalResult, court_names_on
from nizam.retrieval.query import QuerySpec, parse
from nizam.retrieval.within_law import WITHIN_LAW, law_candidates
from nizam.storage import unit_search
from nizam.storage.lexical import Filters

log = logging.getLogger(__name__)

# which slate each profile reranks (evals/results/rerank-rule-2026-11-20.json, rule 5): True = the hybrid (citations,
# RRF of the BM25 windows and dense); False = citations then dense, no BM25 windows. Set from the dev bake-off, D-101.
SLATE_WINDOWS = {"gpu": False, "cpu": True}

# what each reranker device reads: passage characters (unit_passages' max_chars) and depth (how many of the fused
# slate's first units are scored; the rest keep their fused order below them). gpu: 800 x 50 (Qwen3-Reranker-8B;
# the bake-off's 1,600 x 50 until D-180: 800 ranks the same, dev -0.1 [-1.7, +1.3], and its gate passed test 168 at
# .941, at about half the tokens; depth 30 failed). cpu: the latency addendum's choice (evals/results/rerank-rule-addendum-cpu-2026-11-20.json;
# int8 mMiniLM at 800 x 10, dev p50 589 ms on the 6-core build host, where 1,600 x 50 took 5 s), D-101.
RERANK_INPUT = {"gpu": (800, 50), "cpu": (800, 10)}


class RerankUnavailable(Exception):
    """no reranker can score: its files, runtime or service are missing, or it is not the pinned model"""


def rerank_profile() -> str:
    p = os.environ.get("NIZAM_RERANK_PROFILE", "auto").strip().lower()
    if p == "auto":
        return "gpu" if os.environ.get("NIZAM_GPU_RERANKER_URL") else "cpu"
    if p not in ("gpu", "cpu", "off"):
        raise ValueError(f"NIZAM_RERANK_PROFILE must be gpu, cpu, auto or off, not {p!r}")
    return p


def _load(device: str):
    try:
        from nizam.inference.reranker import reranker
        return reranker(device)
    except (OSError, ImportError, ValueError) as exc:
        raise RerankUnavailable(f"{device} reranker: {type(exc).__name__}: {exc}") from exc


def _mark(r: LexicalResult, mode: str, reason: str) -> None:
    r.degraded = f"{r.degraded}+{mode}" if r.degraded else mode
    r.trace.setdefault("degraded_stages", []).append({"mode": mode, "reason": reason})


def _late(r: LexicalResult) -> list[tuple[str, ...]]:
    """the words whose line is read past the cut: a lay term's statute words (D-455), and a defined word asked about (D-484)"""
    term = ((r.trace or {}).get("defined_term") or {}).get("term")
    return _aliases.lay_lines(r.spec.text) + ([tuple(re.findall(r"[a-z]+", term))] if term else [])


def rerank(r: LexicalResult, reranker=None, connect_fn=None, within=None) -> LexicalResult:
    """`r` reordered by the reranker (injected, or the profile's), marked if it could not run. `within` overrides
    the device's within-law plan (WITHIN_LAW, D-238): False turns it off, (laws, per_law) sets it."""
    if not r.candidates:
        return r
    t0 = time.perf_counter()
    rr, fell_back = reranker, None
    if rr is None:
        prof = rerank_profile()
        if prof == "off":
            _mark(r, "unreranked", "NIZAM_RERANK_PROFILE=off")
            return r
        from nizam.retrieval.candidates import cpu_models_allowed
        if prof == "cpu" and not cpu_models_allowed():
            _mark(r, "unreranked", "NIZAM_CPU_MODELS=off: the laptop reranker is not used (D-338)")
            return r
        try:
            rr = _load(prof)
        except RerankUnavailable as exc:
            if prof != "gpu" or not cpu_models_allowed():
                _mark(r, "unreranked", str(exc))
                return r
            fell_back = str(exc)
            try:
                rr = _load("cpu")
            except RerankUnavailable as exc2:
                _mark(r, "unreranked", f"{exc}; {exc2}")
                return r
    info = rr.info
    chars, depth = RERANK_INPUT[info.device]
    head, tail = r.candidates[:depth], r.candidates[depth:]
    kwargs = {"connect_fn": connect_fn} if connect_fn else {}
    names = None
    late, shown = _late(r), {}                             # D-455: a lay term's statute words past the cut are read too
    with unit_search.session(r.filters, **kwargs) as s:
        if court_names_on():
            names = s.court_names([c.unit_id for c in head])
        texts = s.unit_passages([(c.unit_id, c.version_id) for c in head], max_chars=chars,
                                **({"names": names} if names is not None else {}),   # off: the call as before
                                **({"late": late, "shown": shown} if late else {}))
    t1 = time.perf_counter()
    try:
        scores = rr.score(r.spec.text, [texts[c.unit_id] for c in head])
    except (OSError, ValueError) as exc:                  # the service went away mid-request, or answered nonsense
        _mark(r, "unreranked", f"{type(exc).__name__}: {exc}")
        return r
    t2 = time.perf_counter()
    scored = [replace(c, rerank_score=round(float(s), 6)) for c, s in zip(head, scores)]
    cited = [c for c in scored if c.via_citation]
    rest = sorted((c for c in scored if not c.via_citation), key=lambda c: (-c.rerank_score, c.rank))
    # units below the depth were not scored: they keep their fused order, after every scored unit, rerank_score None
    r.candidates = [replace(c, rank=i) for i, c in enumerate(cited + rest + tail, 1)]
    r.trace["rerank"] = {"model": info.model, "revision": info.revision, "kind": info.kind, "device": info.device,
                         "precision": getattr(info, "precision", "fp16"),
                         **({"packing": p} if (p := getattr(rr, "packing", None)) else {}),
                         "passage_chars": chars, "depth": depth, "scored": len(head),
                         "passages_ms": round((t1 - t0) * 1000), "score_ms": round((t2 - t1) * 1000),
                         "scores": {c.unit_id: c.rerank_score for c in scored}}
    if names is not None:                                 # INV-3: the names the reranker read, as read (D-420)
        r.trace["rerank"]["court_names"] = names
    if shown:                                             # INV-3: the later lines it read, as read
        r.trace["rerank"]["late_lines"] = shown
    if rows := _aliases.lay_words(r.spec.text):           # D-483: read by the gate's further units, never by a score
        r.trace["rerank"]["lay_units"] = [c.unit_id for c in head if _aliases.holds_lay_words(texts[c.unit_id], rows)]
    plan = WITHIN_LAW.get(info.device) if within is None else (within or None)
    if plan:
        _within_law(r, rr, plan, chars, connect_fn, kwargs)
    if fell_back:
        _mark(r, "rerank_cpu", fell_back)
    return r


def _within_law(r: LexicalResult, rr, plan: tuple, chars: int, connect_fn, kwargs: dict) -> None:
    """D-238: the leading laws searched inside, their new units scored by the same reranker and merged by score.
    A failure to score them leaves the slate as reranked, marked in the trace (the pass only ever adds)."""
    t0 = time.perf_counter()
    extra, tr = law_candidates(r, plan[0], plan[1], connect_fn=connect_fn)
    r.trace["within_law"] = tr
    if not extra:
        return
    with unit_search.session(r.filters, **kwargs) as s:
        names = s.court_names([c.unit_id for c in extra]) if court_names_on() else None
        late, shown = _late(r), {}
        texts = s.unit_passages([(c.unit_id, c.version_id) for c in extra], max_chars=chars,
                                **({"names": names} if names is not None else {}),
                                **({"late": late, "shown": shown} if late else {}))
    if shown:
        tr["late_lines"] = shown
    if names:
        tr["court_names"] = names
    if rows := _aliases.lay_words(r.spec.text):
        tr["lay_units"] = [c.unit_id for c in extra if _aliases.holds_lay_words(texts[c.unit_id], rows)]
    try:
        scores = rr.score(r.spec.text, [texts[c.unit_id] for c in extra])
    except (OSError, ValueError) as exc:
        tr["unscored"] = f"{type(exc).__name__}: {exc}"
        tr["unscored_units"] = [[c.unit_id, c.version_id] for c in extra]
        return
    added = [replace(c, rerank_score=round(float(s), 6)) for c, s in zip(extra, scores)]
    scored = [c for c in r.candidates if c.rerank_score is not None] + added
    tail = [c for c in r.candidates if c.rerank_score is None]
    cited = [c for c in scored if c.via_citation]
    rest = sorted((c for c in scored if not c.via_citation), key=lambda c: (-c.rerank_score, c.rank or 10**6))
    r.candidates = [replace(c, rank=i) for i, c in enumerate(cited + rest + tail, 1)]
    r.trace["rerank"]["scores"].update({c.unit_id: c.rerank_score for c in added})
    tr["scores"] = {c.unit_id: c.rerank_score for c in added}
    tr["ms"] = round((time.perf_counter() - t0) * 1000)


def ranked(question, filters: Filters, k: int = 50, connect_fn=None, encoder=None, reranker=None,
           windows: bool | None = None, within=None) -> LexicalResult:
    """L3's candidates, reranked: the slate the profile's bake-off chose (SLATE_WINDOWS), then the cross-encoder,
    then the within-law pass where the device runs one (`within` overrides it, D-238).
    `encoder` / `reranker` inject replayed GPU outputs for evaluation (evals/precomputed_encoder.py,
    evals/precomputed_reranker.py); `windows` overrides the slate (the bake-off measures both)."""
    spec = question if isinstance(question, QuerySpec) else parse(question)
    if windows is None:
        windows = SLATE_WINDOWS["gpu" if (encoder is not None or dense_profile() == "gpu") else "cpu"]
    r = candidates(spec, filters, k, connect_fn=connect_fn, encoder=encoder, windows=windows)
    if r.degraded == "dense_cpu" and windows != SLATE_WINDOWS["cpu"]:
        # the gpu space could not be searched and bge-m3's was: rebuild the slate the CPU profile chose, still marked
        reason = r.trace.get("degraded")
        r = candidates(spec, filters, k, connect_fn=connect_fn, windows=SLATE_WINDOWS["cpu"])
        r.degraded, r.trace["degraded"] = "dense_cpu", reason
    return rerank(r, reranker=reranker, connect_fn=connect_fn, within=within)
