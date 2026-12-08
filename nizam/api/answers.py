"""Grounded answers for the app (docs/07 §B2 "answers"; D-334): POST /v1/answers.

    POST /v1/answers   {"q", "as_of"?, "territory"?, "language"?, "reading_level"?}

The trust path end to end: L3 retrieve() -> GroundingContext | Abstention (INV-2: two-valued; an abstention is
returned as an abstention, with the nearest units shown apart from any answer, never handed to a model) -> the sealed
packet -> the writer (the project's Qwen4-35B-A3B behind an OpenAI-compatible server, D-278, D-333) -> T0, the database
renderer, T1, [T2], T4 -> VerifiedAnswer | AnswerIncomplete | GenerationFailure, each recorded (INV-3). Citations are
the records' own (INV-1); provisions are the unit (INV-4); every read is at `as_of` (INV-5).

The writer is configured by NIZAM_WRITER_URL (base URL, no /v1), NIZAM_WRITER_TOKEN (bearer, optional),
NIZAM_WRITER_MODEL (the exact served id; default qwen4-35b-a3b-q4km) and NIZAM_WRITER_DEADLINE_S (default 600).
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


class ResponseCache:
    """D-336: the same question at the same date, place, language and reading level is answered once (docs/05: the
    semantic response cache keyed on intent + jurisdiction + as_of; this is its exact-match first step). Only answers
    and abstentions are kept, never a failure; in memory, bounded, for `ttl_s` (a corpus change or a restart clears it).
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

    return _Writer(url, os.environ.get("NIZAM_WRITER_MODEL", WRITER_MODEL_DEFAULT),
                   api_key=os.environ.get("NIZAM_WRITER_TOKEN") or None, timeout_s=deadline,
                   extra_body={"chat_template_kwargs": {"enable_thinking": False}})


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
                    conflicts=[list(map(str, c)) for c in out.conflicts], escalation=list(out.escalation),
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
        key = ResponseCache.key(body.q, day, body.territory, body.language, body.reading_level,
                                os.environ.get("NIZAM_WRITER_MODEL", WRITER_MODEL_DEFAULT))
        cached = ANSWERS.get(key)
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
            ANSWERS.put(key, out)
            return out
        req = GenerationRequest(request_id=f"answer:{uuid.uuid4().hex}", task="legal_answer",
                                packet=from_grounding(ctx), language=body.language, reading_level=body.reading_level)
        from nizam.generation.generate import generate
        out = answer_out((generate_fn or generate)(req, provider, retrieval=retrieval_of(ctx)), scope, mode)
        if out["outcome"] == "answer":
            ANSWERS.put(key, out)
        return out
