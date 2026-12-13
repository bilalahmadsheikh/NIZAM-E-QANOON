"""Grounded answers for the app (docs/07 §B2 "answers"; D-334): POST /v1/answers.

    POST /v1/answers   {"q", "as_of"?, "territory"?, "language"?, "reading_level"?}

The trust path end to end: L3 retrieve() -> GroundingContext | Abstention (INV-2: two-valued; an abstention is
returned as an abstention, with the nearest units shown apart from any answer, never handed to a model) -> the sealed
packet -> the writer (the project's Qwen4-35B-A3B behind an OpenAI-compatible server, D-278, D-333) -> T0, the database
renderer, T1, [T2], T4 -> VerifiedAnswer | AnswerIncomplete | GenerationFailure, each recorded (INV-3). Citations are
the records' own (INV-1); provisions are the unit (INV-4); every read is at `as_of` (INV-5).

The writer is configured by NIZAM_WRITER_URL (base URL, no /v1), NIZAM_WRITER_TOKEN (bearer, optional),
NIZAM_WRITER_MODEL (the exact served id; default qwen4-35b-a3b-q4km), NIZAM_WRITER_LORA (the fine-tuned adapter,
nizam.generation.writer_adapter; default the shipped one, D-346) and NIZAM_WRITER_DEADLINE_S (default 600).
Without a writer the route answers 503 WRITER_UNAVAILABLE: there is no fallback to anything else.
"""
from __future__ import annotations

import os
import uuid
from dataclasses import replace
from datetime import date
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, Field

from nizam.api.search import TERRITORY, describe, filters_for

WRITER_MODEL_DEFAULT = "qwen4-35b-a3b-q4km"


# What a cached reply depends on besides the question (docs/05 §9.1, docs/07 §13.2, docs/04 §9.5). Code, calibration
# and configuration change only with a restart, which empties this in-memory cache anyway; they are in the key so the
# key says what produced the reply. The corpus can change under a running API, so its version is read from the
# database (at most CORPUS_TTL_S old) and an unreadable version means nothing is cached or served from the cache.
CORPUS_TTL_S = 15.0
_CORPUS: dict = {"at": float("-inf"), "value": None}
_PIPELINE_ENV = ("NIZAM_DENSE_PROFILE", "NIZAM_RERANK_PROFILE", "NIZAM_CPU_MODELS", "NIZAM_T2", "NIZAM_WRITER_MODEL",
                 "NIZAM_WRITER_LORA",
                 "NIZAM_EVIDENCE_CHARS", "NIZAM_LAY_TERMS", "NIZAM_ALIASES", "NIZAM_DENSE_GLOSS", "NIZAM_ROMAN_FRAME",
                 "NIZAM_CHOOSER_CANDIDATES", "NIZAM_GPU_ENCODER_DIR", "NIZAM_GPU_RERANKER_DIR")


def corpus_version(counter_fn=None):
    """the corpus as the database holds it (nizam.storage.db.corpus_write_counter), or None if it cannot be read"""
    import time
    now = time.monotonic()
    if _CORPUS["value"] is not None and now - _CORPUS["at"] < CORPUS_TTL_S:
        return _CORPUS["value"]
    try:
        if counter_fn is None:
            from nizam.storage.db import corpus_write_counter as counter_fn
        value = counter_fn()
    except Exception:                                   # no database: no cache, never a reply from an unknown corpus
        value = None
    _CORPUS.update(at=now, value=value)
    return value


def pipeline_version() -> str:
    """retrieval, generation and storage code, the gate and T2 calibrations, and the serving configuration, hashed"""
    global _PIPELINE
    if _PIPELINE is None:
        import hashlib
        import json
        from pathlib import Path
        root = Path(__file__).resolve().parents[1]
        h = hashlib.sha256(json.dumps({k: os.environ.get(k, "") for k in _PIPELINE_ENV}, sort_keys=True).encode())
        for sub in ("retrieval", "generation", "storage", "inference"):
            for f in sorted((root / sub).rglob("*")):
                if f.is_file() and f.suffix in (".py", ".json"):
                    h.update(f.relative_to(root).as_posix().encode() + b"\0" + f.read_bytes())
        _PIPELINE = h.hexdigest()[:16]
    return _PIPELINE


_PIPELINE: str | None = None


def serving_key(*parts):
    """the cache key for a reply, or None when the corpus version is unknown (then the cache is not used)"""
    corpus = corpus_version()
    if corpus is None:
        return None
    return ResponseCache.key(*parts, ("corpus", corpus), ("pipeline", pipeline_version()))


def cacheable(out: dict) -> bool:
    """an answer or an abstention, never a failure, and never a degraded one: a reply made while the GPU session was
    down (lexical_only, unreranked) must not outlive the outage"""
    return out.get("outcome", "answer") in ("answer", "abstained") and not (out.get("mode") or {}).get("degraded")


class ResponseCache:
    """D-336: the same question at the same date, place, language and reading level is answered once (docs/05: the
    semantic response cache keyed on intent + jurisdiction + as_of; this is its exact-match first step). Only answers
    and abstentions are kept, never a failure or a degraded reply; in memory, bounded, for `ttl_s`. The key carries
    the corpus and pipeline versions (serving_key), so a release or a pipeline change is never answered from before it.
    The cached reply is the recorded one (INV-3 holds for the run that produced it) and says it was cached."""

    def __init__(self, size: int = 256, ttl_s: float = 6 * 3600):
        import collections
        import threading
        self.size, self.ttl_s = size, ttl_s
        self._d: "collections.OrderedDict" = collections.OrderedDict()
        self._lock = threading.Lock()

    @staticmethod
    def key(*parts) -> tuple:
        return tuple(" ".join(str(p).lower().split()) if isinstance(p, str) else p for p in parts)

    def get(self, key):
        import time
        with self._lock:
            hit = self._d.get(key)
            if not hit or time.time() - hit[0] > self.ttl_s:
                self._d.pop(key, None)
                return None
            self._d.move_to_end(key)
            return hit[1]

    def put(self, key, value) -> None:
        import time
        with self._lock:
            self._d[key] = (time.time(), value)
            self._d.move_to_end(key)
            while len(self._d) > self.size:
                self._d.popitem(last=False)


ANSWERS = ResponseCache()


class AnswerIn(BaseModel):
    q: str = Field(..., min_length=3, max_length=600)
    as_of: date | None = None
    territory: TERRITORY = ''
    language: Literal['en', 'ur'] = 'en'
    reading_level: Literal['citizen', 'lawyer', 'judge', 'student'] = 'citizen'


def writer():
    """the configured writer, or None. The deadline is the deployment's (a 35B model on a T4 pair is not 30 s)."""
    url = os.environ.get("NIZAM_WRITER_URL", "").strip()
    if not url:
        return None
    from nizam.generation.providers.openai_compat import OpenAICompatProvider
    deadline = float(os.environ.get("NIZAM_WRITER_DEADLINE_S", "600"))

    class _Writer(OpenAICompatProvider):
        def complete(self, req):
            return super().complete(replace(req, deadline_s=max(req.deadline_s, deadline)))

    from nizam.generation.writer_adapter import adapter_from_env
    return _Writer(url, os.environ.get("NIZAM_WRITER_MODEL", WRITER_MODEL_DEFAULT),
                   api_key=os.environ.get("NIZAM_WRITER_TOKEN") or None, timeout_s=deadline,
                   extra_body={"chat_template_kwargs": {"enable_thinking": False}},
                   adapter=adapter_from_env())      # D-346: the shipped fine-tune unless NIZAM_WRITER_LORA=off


def citation_out(c) -> dict:
    return dict(handle=c.handle, kind=c.kind, key=c.key, label=c.label, heading=c.heading, unit_id=c.unit_id,
                judgment_id=c.judgment_id, source_url=c.source_url,
                pages=list(c.pages) if c.pages else None)


def answer_out(out, scope: dict, mode: dict) -> dict:
    from nizam.generation.contracts import GenerationFailure
    from nizam.generation.t4 import AnswerIncomplete, VerifiedAnswer
    if isinstance(out, VerifiedAnswer):
        blocks = [dict(kind=b.kind, claims=[dict(text=c.text, citations=list(c.citations),
                                                quotes=[dict(handle=q.handle, text=q.text) for q in c.quotes])
                                           for c in b.claims]) for b in out.blocks]
        return dict(outcome="answer", scope=scope, mode=mode, blocks=blocks,
                    citations={h: citation_out(c) for h, c in out.citations.items()},
                    missing_facts=[dict(id=f[0], question=f[1]) for f in out.missing_facts],
                    # D-350: each statutory precedence among the cited units, rendered from the link record (until
                    # D-350 this listed each conflict's dict keys, never its units)
                    conflicts=[dict(prevails=c.prevails, over=c.over, kind=c.kind, said_by=c.said_by, text=c.text,
                                    by_writer=c.by_writer, words=c.words) for c in out.conflicts],
                    escalation=list(out.escalation),
                    disclaimer=out.disclaimer)
    if isinstance(out, AnswerIncomplete):
        return dict(outcome="incomplete", scope=scope, mode=mode, code=out.code, reasons=list(out.reasons),
                    note="The checks rejected part of the answer, so none of it is shown. The sources below were found.")
    if isinstance(out, GenerationFailure):
        return dict(outcome="failed", scope=scope, mode=mode, code=out.code,
                    note="The writer's reply did not pass the checks, so nothing it wrote is shown.")
    raise TypeError(f"unexpected outcome {type(out).__name__}")


def register(app, resolved, retrieve_fn=None, generate_fn=None, writer_fn=None) -> None:
    """the three seams are injected by tests; serving uses L3's retrieve(), L4's generate() and the configured writer"""

    @app.post('/v1/answers')
    def answer(body: AnswerIn):
        from nizam.generation.contracts import GenerationRequest
        from nizam.generation.packet import from_grounding
        from nizam.generation.record import retrieval_of
        from nizam.retrieval.gate import Abstention, retrieve
        from nizam.storage import unit_search
        day = resolved(body.as_of)
        f = filters_for(day, body.territory)
        scope = dict(as_of=day, territory=body.territory or None, jurisdictions=list(f.jurisdictions or []) or None)
        key = serving_key(body.q, day, body.territory, body.language, body.reading_level,
                          os.environ.get("NIZAM_WRITER_MODEL", WRITER_MODEL_DEFAULT))
        cached = ANSWERS.get(key) if key is not None else None
        if cached is not None:
            return dict(cached, cached=True)
        provider = (writer_fn or writer)()
        if provider is None:
            raise HTTPException(503, detail=dict(code="WRITER_UNAVAILABLE",
                                                 message="The answer writer is not connected. Search still works."))
        # D-337 (owner): with no area chosen, answer from the law of every area found, each rule under its own law
        # and jurisdiction, instead of refusing for want of a province; the calibrated threshold is unchanged (INV-2)
        all_areas = not body.territory
        ctx = (retrieve_fn or retrieve)(body.q.strip(), f, **({"territory_check": False} if all_areas else {}))
        scope["all_areas"] = all_areas
        mode = dict(degraded=getattr(ctx, "degraded", None))
        if isinstance(ctx, Abstention):
            nearest = [n for n in ctx.nearest if getattr(n, "unit_id", None)]
            info = {}
            if nearest:
                with unit_search.session(f) as s:
                    info = describe(s, [(n.unit_id, n.version_id) for n in nearest])
            out = dict(outcome="abstained", scope=scope, mode=mode, code=ctx.code, reason=ctx.public_reason,
                       suggestions=list(ctx.suggestions), refer_to=ctx.gate.get("refer_to"),
                       nearest=[dict(unit_id=n.unit_id, **info[n.unit_id]) for n in nearest if n.unit_id in info])
            if key is not None and cacheable(out):
                ANSWERS.put(key, out)
            return out
        req = GenerationRequest(request_id=f"answer:{uuid.uuid4().hex}", task="legal_answer",
                                packet=from_grounding(ctx), language=body.language, reading_level=body.reading_level)
        from nizam.generation.generate import generate
        out = answer_out((generate_fn or generate)(req, provider, retrieval=retrieval_of(ctx)), scope, mode)
        if key is not None and out["outcome"] == "answer" and cacheable(out):
            ANSWERS.put(key, out)
        return out
