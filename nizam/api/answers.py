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
import re
import uuid
from dataclasses import replace
from datetime import date
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, Field

from nizam.api.search import TERRITORY, describe, filters_for, laws_held

WRITER_MODEL_DEFAULT = "qwen4-35b-a3b-q4km"


# What a cached reply depends on besides the question (docs/05 §9.1, docs/07 §13.2, docs/04 §9.5). Code, calibration
# and configuration change only with a restart, which empties this in-memory cache anyway; they are in the key so the
# key says what produced the reply. The corpus can change under a running API, so its version is read from the
# database (at most CORPUS_TTL_S old) and an unreadable version means nothing is cached or served from the cache.
CORPUS_TTL_S = 15.0
# D-386: the abstentions a retrieval run reached (the gate, the territory, assembly); a scope finding searched nothing
SEARCHED_CODES = frozenset({"INSUFFICIENT_EVIDENCE", "JURISDICTION_UNRESOLVED"})


def laws_count(f) -> int | None:
    """D-386: how many released laws a decline's scope searched; None when it cannot be read (the line then names the
    places and the date only: a count is information, never a reason to fail the reply)"""
    from nizam.storage import unit_search
    try:
        with unit_search.session(f) as s:
            return laws_held(s, f.jurisdictions, corpus_version())
    except Exception:
        return None
_CORPUS: dict = {"at": float("-inf"), "value": None}
_PIPELINE_ENV = ("NIZAM_DENSE_PROFILE", "NIZAM_RERANK_PROFILE", "NIZAM_CPU_MODELS", "NIZAM_T2", "NIZAM_WRITER_MODEL",
                 "NIZAM_WRITER_LORA", "NIZAM_ANSWER_PRECEDENT",
                 "NIZAM_EVIDENCE_CHARS", "NIZAM_LAY_TERMS", "NIZAM_ALIASES", "NIZAM_DENSE_GLOSS", "NIZAM_ROMAN_FRAME",
                 "NIZAM_CHOOSER_CANDIDATES", "NIZAM_GPU_ENCODER_DIR", "NIZAM_GPU_RERANKER_DIR",
                 "NIZAM_REPLY", "NIZAM_NAMED_BY", "NIZAM_LAW_FRAME",         # D-423
                 "NIZAM_ENGLISH_READING")                                   # D-458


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
        for sub in ("retrieval", "generation", "storage", "inference", "domain"):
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


class Fact(BaseModel):
    """an "It depends on" question of an earlier answer and the reader's own answer to it (D-361, C1)"""
    question: str = Field(..., min_length=3, max_length=300)
    answer: str = Field(..., min_length=1, max_length=300)


class FollowUp(BaseModel):
    """D-361 (C1): the thread a follow-up continues: the question it follows and the facts the reader has given.
    Sent by the client each turn (nothing of a thread is kept on the server)."""
    previous: str | None = Field(None, min_length=3, max_length=600)
    facts: list[Fact] = Field(default_factory=list, max_length=6)


class AnswerIn(BaseModel):
    q: str = Field(..., min_length=3, max_length=600)
    as_of: date | None = None
    territory: TERRITORY = ''
    language: Literal['en', 'ur'] = 'en'
    reading_level: Literal['citizen', 'lawyer', 'judge', 'student'] = 'citizen'
    follow_up: FollowUp | None = None


def asked(body: AnswerIn) -> str:
    """D-361 (C1): the text retrieval and the writer read for this turn. A follow-up carries the facts the reader gave
    and the question it follows, as words added to the question; the turn retrieves afresh and passes its own gate
    (INV-2). The previous ANSWER is never carried: only what the reader asked and said."""
    q = " ".join(body.q.split())
    fu = body.follow_up
    if fu is None or (not fu.previous and not fu.facts):
        return q
    parts = []
    if fu.previous:
        parts.append(f"Earlier question: {' '.join(fu.previous.split())}")
    if fu.facts:
        parts.append("Facts given: " + " ".join(
            f"{' '.join(f.question.split()).rstrip('?')}? {' '.join(f.answer.split()).rstrip('.')}." for f in fu.facts))
    parts.append(f"Question: {q}")
    return "\n".join(parts)


def writer(base: bool = False):
    """the configured writer, or None. The deadline is the deployment's (a 35B model on a T4 pair is not 30 s).
    base: the writer's base model with no adapter, as the Urdu step runs (D-367)."""
    url = os.environ.get("NIZAM_WRITER_URL", "").strip()
    if not url:
        return None
    from nizam.generation.providers.openai_compat import OpenAICompatProvider
    deadline = float(os.environ.get("NIZAM_WRITER_DEADLINE_S", "600"))

    class _Writer(OpenAICompatProvider):
        def complete(self, req, on_stream=None):   # D-399: the stream callback passes through
            return super().complete(replace(req, deadline_s=max(req.deadline_s, deadline)), on_stream=on_stream)

    from nizam.generation.writer_adapter import adapter_from_env
    return _Writer(url, os.environ.get("NIZAM_WRITER_MODEL", WRITER_MODEL_DEFAULT),
                   api_key=os.environ.get("NIZAM_WRITER_TOKEN") or None, timeout_s=deadline,
                   extra_body=writer_extra_body(),
                   adapter=None if base else adapter_from_env())  # D-346: the shipped fine-tune unless off


def writer_extra_body() -> dict:
    """the writer's fixed request settings: thinking off; the server's prompt cache as the server has it. D-389 turned
    the cache off (the writer is a hybrid model, 30 of 40 layers Gated DeltaNet, docs/FINETUNE-QWEN4.md §1, so a new
    question's prompt reuses nothing) on an offline estimate of 2-6 s a call; D-390 timed it live on D-388's golden dev
    batch and found nothing (the writer's step, paired over 11 questions, +0.06 s median), and the judge's fresh reads
    were level too (32 dev questions), while the cache returns an exact repeat at once. So the default is back.
    NIZAM_WRITER_CACHE_PROMPT=off sends "cache_prompt": false."""
    body = {"chat_template_kwargs": {"enable_thinking": False}}
    if os.environ.get("NIZAM_WRITER_CACHE_PROMPT", "on") == "off":
        body["cache_prompt"] = False
    return body


def judge():
    """the situation judge (D-284): the writer's BASE model, no adapter, as the gate was calibrated
    (situation_calibration.json: judge_alias); on the live server a request without the adapter is the base model
    (D-346). Returns (provider, served model id) or None without a writer."""
    url = os.environ.get("NIZAM_WRITER_URL", "").strip()
    if not url:
        return None
    from nizam.generation.providers.openai_compat import OpenAICompatProvider
    model = os.environ.get("NIZAM_WRITER_MODEL", WRITER_MODEL_DEFAULT)
    return (OpenAICompatProvider(url, model, api_key=os.environ.get("NIZAM_WRITER_TOKEN") or None, timeout_s=120.0,
                                 extra_body={"chat_template_kwargs": {"enable_thinking": False}}), model)


# D-364 (owner, 15 Dec 2026): while a GPU model is down nothing stands in for it -- not the laptop's models, not a
# lexical-only or unreranked search, not an answer without the judgments the judge could not read. The reply says the
# models are down, and which, and nothing else.
MODELS_DOWN_MESSAGE = ("The models are down, so no answer can be given now. Nothing else is used in their place. "
                       "Try again when they are back.")
_MODEL_NAMES = {"search": "the search models (the 8B encoder and reranker)", "judge": "the judgment reader",
                "writer": "the answer writer"}


class ModelsDown(Exception):
    """a GPU model of the answer path did not serve: `which` is search | judge | writer"""

    def __init__(self, which: str, reason: str):
        super().__init__(f"{which}: {reason}")
        self.which, self.reason = which, reason

    def detail(self) -> dict:
        return dict(code="MODELS_UNAVAILABLE", which=self.which, model=_MODEL_NAMES.get(self.which, self.which),
                    message=MODELS_DOWN_MESSAGE)


def models_check(kinds, question: str | None = None, f=None) -> None:
    """D-427: raise ModelsDown before any work when a model server does not answer its health route (seconds, not the
    243 s the retries took). A question the scope rules decline needs no model, so it is not checked. Only the GPU
    profile has servers to ask."""
    from nizam.retrieval.candidates import profile
    if profile() != "gpu":
        kinds = tuple(k for k in kinds if k != "search")
    if not kinds:
        return
    if question is not None:
        try:
            from nizam.retrieval import gate as G
            from nizam.retrieval.query import parse
            if G.pre_veto(parse(question), f) is not None:
                return
        except Exception:                               # noqa: BLE001 -- the search itself will say what is wrong
            pass
    from nizam.inference.liveness import down_all
    for which, why in down_all(kinds).items():
        raise ModelsDown(which, why)


def law_path_down(ctx) -> str | None:
    """why the statute retrieval did not run wholly on the 8B GPU models, or None: a degraded context (lexical_only,
    dense_cpu, unreranked) or an abstention made in a degraded mode"""
    from nizam.retrieval.gate import Abstention
    if isinstance(ctx, Abstention):
        tr = getattr(ctx, "trace", None) or {}
        if ctx.code == "RETRIEVAL_DEGRADED" or tr.get("degraded") or tr.get("degraded_stages"):
            return str((tr.get("degraded") or {}).get("mode") or tr.get("degraded_stages") or ctx.code)
        return None
    return getattr(ctx, "degraded", None) or None


def precedent_path_down(trace: dict | None) -> str | None:
    """why the judgment search did not run on the 8B GPU models, or None. A forum veto searched nothing (no model)."""
    s = (trace or {}).get("search")
    if not s:
        return None
    if s.get("dense_space") != "gpu":
        return "judgment search without the 8B encoder" + (f" ({s['dense_unavailable']})" if s.get(
            "dense_unavailable") else "")
    pc = s.get("paragraph_chooser")
    if pc is not None and not pc.get("used"):
        return f"the 8B reranker did not choose the paragraphs ({pc.get('reason', '')[:120]})"
    return None


# what a reader is told about the judgments searched for a law answer (ANSWER-COMPOSITION stage 3): a precedent
# abstention is never an answer abstention; the law answer goes on and says what was searched
PRECEDENT_NOTE = {
    "joined": "Judgments that apply this law to a situation like yours are shown with the law.",
    # D-423 (review R6): a judgment not found is not a judgment that does not exist (docs/10: coverage, never "no
    # precedent")
    "none": ("No judgment was found that applies this law to a situation like yours. That does not mean no court has "
             "decided one."),
    "unavailable": "The judgment search did not complete, so this answer gives the law only.",
    "off": None,
}


_DISCOVERY_POOL = None


def reading_for(question: str, f):
    """D-458 (owner): the English reading of an Urdu or Roman Urdu question, to be searched beside it, or None when the
    question is not one, names the unit it wants (the citation finds it), or is declined by the scope rules before any
    search. NIZAM_ENGLISH_READING=off is the ablation arm."""
    if os.environ.get("NIZAM_ENGLISH_READING", "on") == "off":
        return None
    from nizam.retrieval import aliases
    from nizam.retrieval.gate import pre_veto
    from nizam.retrieval.query import parse
    if not aliases.is_urdu(question):
        return None
    spec = parse(question)
    if spec.citations or pre_veto(spec, f) is not None:
        return None
    w = writer(base=True)
    if w is None:
        return None
    from nizam.generation.reading import english_reading
    return english_reading(question, w)


def law_words_for(question: str, f):
    """D-471: a declined English question said again in a statute's words (nizam.law_reading/1), to be searched once more through
    the same gate, or None. NIZAM_LAW_WORDS=off is the ablation arm."""
    if os.environ.get("NIZAM_LAW_WORDS", "on") == "off":
        return None
    from nizam.retrieval.query import parse
    if parse(question).citations:                        # it names its section: that section was found and did not answer
        return None
    w = writer(base=True)
    if w is None:
        return None
    from nizam.generation.reading import law_reading
    return law_reading(question, w)


def start_discovery(question: str, day, territory: str | None, f):
    """D-388: the judgment search, started beside the law search. With the law join off (D-173) the law's sections never
    choose the judgments (D-387: 24 of 24 golden dev questions found the same judgments and paragraphs with and without
    them), so discovery need not wait for the law; the law's sections are applied afterwards (with_seed) and the
    situation judge still reads only judgments that cite them, after the law gate passes. Not started when the scope
    rules decline the question before any search (nothing would use it), nor when judgments are off. Returns a future,
    or None. NIZAM_PARALLEL_PRECEDENT=off keeps the old order."""
    global _DISCOVERY_POOL
    if (os.environ.get("NIZAM_ANSWER_PRECEDENT", "on") == "off"
            or os.environ.get("NIZAM_PARALLEL_PRECEDENT", "on") == "off"):
        return None
    try:
        from nizam.retrieval import gate as G
        from nizam.retrieval.query import parse
        if G.pre_veto(parse(question), f) is not None:
            return None
    except Exception:                                   # noqa: BLE001 -- the law search will say what is wrong
        return None
    from concurrent.futures import ThreadPoolExecutor
    from nizam.domain.precedent import context_for
    from nizam.storage.authority import Subordinate
    if _DISCOVERY_POOL is None:
        _DISCOVERY_POOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix="judgment-discovery")
    forum = Subordinate(territory) if territory else None
    return _DISCOVERY_POOL.submit(context_for, question, as_of=day, forum=forum, gate=False, seed_units=[],
                                  seed_kind="none")


def label_memo():
    """D-391: a judgment's label, once read for this exact input, is the label every later ask gets (the judge's border
    labels vary run to run, D-390); NIZAM_JUDGE_MEMO=off reads every label fresh (measurement only)"""
    from nizam.domain.precedent.situation import LabelMemo
    return None if os.environ.get("NIZAM_JUDGE_MEMO", "on") == "off" else LabelMemo()


_EARLY_POOL = None


def start_early_judge(discovery, judge_fn=None):
    """D-392: the situation judge begins reading the first judgments the moment the judgment search ends, while the
    law search may still be running: the judge reads the question and the judgment, never the law, and runs on the
    writer's server, which is idle until the law is found. Which judgments are candidates (they cite the answer's law)
    is still decided after the law gate, in situation_gate. Returns a future of early_labels, or None (no discovery,
    no judge, or not turned on). Off unless NIZAM_EARLY_JUDGE=on: measured live (D-392) it saved nothing (precedent
    step +1.0 s paired median, mean +9 s): half its reads were of judgments that did not cite the law found, and they
    took writer slots the gate's own reads then queued behind."""
    global _EARLY_POOL
    if discovery is None or os.environ.get("NIZAM_EARLY_JUDGE", "off") != "on":
        return None
    j = (judge_fn or judge)()
    if j is None:
        return None
    provider, model = j
    from concurrent.futures import ThreadPoolExecutor
    from nizam.domain.precedent.situation import ProviderJudge, early_labels
    if _EARLY_POOL is None:
        _EARLY_POOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix="early-judge")
    memo = label_memo()
    return _EARLY_POOL.submit(lambda: early_labels(discovery.result(), ProviderJudge(provider, model), model, memo))


def precedent_for(question: str, law, day, territory: str, judge_fn=None, context_fn=None, gate_fn=None,
                  discovery=None, early_judge=None):
    """L5 for a passed law context (D-355, ANSWER-LAYER-PLAN B1): judgments join the answer only through the
    precedent context (D-173) seeded by the law's units, the situation gate (D-284: the judgment cites a unit of the
    law context and the base writer labels it same_situation) and, after generation, the applies check (D-282).
    `discovery` (D-388): the judgment search start_discovery began beside the law search; the law's units are applied
    to it here, which is what context_for with the seed returns. Returns (packet items, precedent coverage lines,
    summary for the response and the record)."""
    if os.environ.get("NIZAM_ANSWER_PRECEDENT", "on") == "off":
        return (), (), dict(outcome="off")
    try:
        from nizam.domain.precedent import context_for, seed_from
        from nizam.domain.precedent.context import PrecedentContext
        from nizam.domain.precedent.packet import coverage_of, packet_items
        from nizam.domain.precedent.situation import JudgeUnavailable, ProviderJudge, situation_gate
        from nizam.storage.authority import Subordinate
        j = (judge_fn or judge)()
        if j is None:
            raise ModelsDown("judge", "no judge model is configured")
        provider, model = j
        forum = Subordinate(territory) if territory else None
        if discovery is not None:
            from nizam.domain.precedent import with_seed
            ungated = with_seed(discovery.result(), **seed_from(law))
        else:
            ungated = (context_fn or context_for)(question, as_of=day, forum=forum, gate=False, **seed_from(law))
        down = precedent_path_down(getattr(ungated, "trace", None))
        if down:
            raise ModelsDown("search", down)
        memo = label_memo()                             # D-391
        ekw = {"early": early_judge} if early_judge is not None and discovery is not None else {}   # D-392
        try:
            prec = (gate_fn or situation_gate)(ungated, ProviderJudge(provider, model), judge_model=model, memo=memo,
                                               **ekw)
        except JudgeUnavailable as exc:
            raise ModelsDown("judge", str(exc)) from exc
        tr = (getattr(prec, "trace", None) or {}).get("situation") or {}
        summary = dict(candidates=tr.get("candidates"), labels=tr.get("labels"), kept=tr.get("kept"),
                       calibration=tr.get("calibration"), discovery="parallel" if discovery is not None else "after",
                       memo=tr.get("memo"), remembered=tr.get("remembered"), early=tr.get("early"))
        if not isinstance(prec, PrecedentContext):
            cov = coverage_of(prec) if getattr(prec, "coverage", None) else ()
            return (), (), dict(summary, outcome="none", code=getattr(prec, "code", None), coverage=list(cov))
        items = packet_items(prec)
        cov = coverage_of(prec)
        return items, cov, dict(summary, outcome="joined", judgments=len(prec.items), coverage=list(cov))
    except ModelsDown:
        raise                                           # D-364: said, never answered around
    except Exception as exc:                            # noqa: BLE001 -- the law answer never depends on L5
        return (), (), dict(outcome="unavailable", why=type(exc).__name__)


def gated_precedent(question: str, law, day, territory: str, context_fn=None, discovery=None):
    """D-359 (B3): the precedent route's judgments: the precedent context WITH its gate (D-174, calibrated on the
    precedent dev stratum; the forum veto first), seeded by the law's units when its gate passed (they mark which
    sections each judgment reads; they never choose the judgments, D-173). A precedent abstention keeps its nearest
    judgments as leads, never as authority. Returns (packet items, coverage lines, summary) like precedent_for."""
    if os.environ.get("NIZAM_ANSWER_PRECEDENT", "on") == "off":
        return (), (), dict(outcome="off")
    try:
        from nizam.domain.precedent import context_for, seed_from
        from nizam.domain.precedent.context import PrecedentContext
        from nizam.domain.precedent.packet import coverage_of, packet_items
        from nizam.storage.authority import Subordinate
        forum = Subordinate(territory) if territory else None
        if discovery is not None:                       # D-388: the same context, its gate decided on the same features
            from nizam.domain.precedent import with_seed
            prec = with_seed(discovery.result(), gate=True, **seed_from(law))
        else:
            prec = (context_fn or context_for)(question, as_of=day, forum=forum, gate=True, **seed_from(law))
        down = precedent_path_down(getattr(prec, "trace", None))
        if down:
            raise ModelsDown("search", down)
        g = (getattr(prec, "trace", None) or {}).get("gate")
        cov = coverage_of(prec) if getattr(prec, "coverage", None) else ()
        if isinstance(prec, PrecedentContext):
            return packet_items(prec), cov, dict(outcome="joined", gate=g, judgments=len(prec.items),
                                                 coverage=list(cov))
        return (), (), dict(outcome="none", code=prec.code, reason=prec.public_reason, gate=g, coverage=list(cov),
                            nearest=[dict(judgment_id=str(i.judgment_id), paragraph_id=str(i.paragraph_id),
                                          citation=i.citation, court=i.court, decided_on=i.decided_on)
                                     for i in prec.nearest])
    except ModelsDown:
        raise
    except Exception as exc:                            # noqa: BLE001 -- the law answer never depends on L5
        return (), (), dict(outcome="unavailable", why=type(exc).__name__)


# "Sind Rented Premises Ordinance, 1979, s. 15(2)" -> "s. 15(2)": the record's own label, cut, never composed (INV-1)
_PINPOINT = re.compile(r",\s*((?:ss?|arts?|rr?|regs?|paras?|sch)\.\s.*|(?:Order|Schedule|\w+\s+Schedule|Preamble)\b.*)$", re.I)


def pinpoint(c) -> dict:
    """D-424: the part of a provision's label that says where in the law, so a law named once is not named again"""
    m = _PINPOINT.search(c.label or "") if c.kind == "provision" else None
    return dict(law_title=c.label[:m.start()], pinpoint=m.group(1)) if m else {}


def citation_out(c) -> dict:
    return dict(handle=c.handle, kind=c.kind, key=c.key, label=c.label, **pinpoint(c), heading=c.heading, unit_id=c.unit_id,
                judgment_id=c.judgment_id, source_url=c.source_url,
                pages=list(c.pages) if c.pages else None,
                divisions=list(getattr(c, "divisions", ()) or ()),     # D-354 (A1): the Parts and Chapters
                **(judgment_facts(c) if c.kind == "judgment_paragraph" else law_status(c)))


def law_status(c) -> dict:
    """D-357 (C4): the cited law's standing as the records hold it at the answer's date (INV-5): its status and
    currency with the reason, when it commenced, where it applies and from when its text is known. The reader's
    status line is drawn from these, never from the writer."""
    f = dict(c.facts or ())
    return dict(law=dict(status=f.get("status"), currency=f.get("currency"), currency_reason=f.get("currency_reason"),
                         commenced_on=f.get("commenced_on"), jurisdiction=f.get("jurisdiction"),
                         text_known_from=f.get("text_known_from"), as_of=str(c.as_of)))


def judgment_facts(c) -> dict:
    """D-356 (A2): what the packet's record facts say of a cited judgment for this reader: its authority for the
    reader's courts (the recorded rules, A24; never the writer's word) and whether the court read a text of the law
    since replaced (D-285)"""
    f = dict(c.facts or ())
    return dict(authority=f.get("authority_for_this_forum") or "not_recorded",
                earlier_text=bool(f.get("decided_on_an_earlier_text")))


def judgment_cards(judgment_ids: list, day) -> dict:
    """the cards of the judgments an answer cites (JudgmentRead.cards, records only); {} if they cannot be read"""
    from nizam.storage.judgment_read import JudgmentRead
    repo = JudgmentRead()
    repo.open()
    try:
        return repo.cards(judgment_ids, day)
    finally:
        repo.close()


def attach_cards(out: dict, day, cards_fn=None) -> None:
    """D-356 (A2, A3): each cited judgment's card from records beside its citation. A card that cannot be read
    leaves the record citation alone (the claim was already verified against the paragraph)."""
    ids = [c["judgment_id"] for c in out["citations"].values() if c["kind"] == "judgment_paragraph"
           and c.get("judgment_id")]
    if not ids:
        return
    try:
        cards = (cards_fn or judgment_cards)(ids, day)
    except Exception:                                   # noqa: BLE001
        cards = {}
    for c in out["citations"].values():
        if c["kind"] == "judgment_paragraph":
            c["judgment"] = cards.get(str(c.get("judgment_id")))


def units_changed(unit_ids: list, day, territory: str | None) -> dict:
    """area_changes for the sections an answer cites"""
    from nizam.storage.db import connect
    from nizam.storage.area_changes import area_changes
    with connect() as conn, conn.cursor() as cur:
        return area_changes(cur, unit_ids, day, territory)


def attach_area_changes(out: dict, day, territory: str | None, changes_fn=None) -> None:
    """D-496, D-497: a cited section that one area's own Act has changed, or taken out of the law there, says so beside its
    citation, with that Act. From records only. With an area chosen, that area's alone."""
    cited = [c for c in out["citations"].values() if c["kind"] == "provision" and c.get("unit_id")]
    if not cited:
        return
    try:
        found = (changes_fn or units_changed)([c["unit_id"] for c in cited], day, territory)
    except Exception:                                   # noqa: BLE001
        return
    for c in cited:
        c.update({k: v for k, v in (found.get(str(c["unit_id"])) or {}).items() if v})


def judgment_relations(judgment_ids: list, day) -> list:
    """JudgmentRead.relations for an answer's judgments; [] if they cannot be read"""
    from nizam.storage.judgment_read import JudgmentRead
    repo = JudgmentRead()
    repo.open()
    try:
        return repo.relations(judgment_ids, day)
    finally:
        repo.close()


def attach_relations(out: dict, day, relations_fn=None) -> None:
    """D-360 (B4): where one judgment in the answer treats another, say so from the record. A recorded conflict
    shows both judgments and the answer does not choose between them (ANSWER-COMPOSITION §10); nothing here is the
    writer's."""
    ids = list(dict.fromkeys(c["judgment_id"] for c in out["citations"].values()
                             if c["kind"] == "judgment_paragraph" and c.get("judgment_id")))
    if len(ids) < 2:
        return
    try:
        rel = (relations_fn or judgment_relations)(ids, day)
    except Exception:                                   # noqa: BLE001
        rel = []
    if rel:
        out["judgment_relations"] = rel


def precedent_out(summary: dict | None) -> dict | None:
    """what the reader sees of the judgment search: the outcome, a plain note, the courts and years searched"""
    if not summary or summary.get("outcome") == "off":
        return None
    out = dict(outcome=summary["outcome"], note=summary.get("reason") or PRECEDENT_NOTE.get(summary["outcome"]),
               coverage=list(summary.get("coverage") or []))
    if summary.get("nearest"):                          # D-359: research leads, shown apart, never as authority
        out["nearest"] = list(summary["nearest"])
    return out


# D-365: T4's escalation (docs/05 §8; t4.ESCALATING_TAGS) in the reader's words, shown above the answer. The tags are
# the verified claims' own risk tags and the question's words (t4._ESCALATING_QUESTION); nothing here is the writer's.
ESCALATION_WORDS = {"liberty": "arrest or detention", "deadline": "a time limit", "custody": "custody",
                    "eviction": "eviction", "family_status": "marriage, divorce or family status",
                    "irreversible_transfer": "a transfer that cannot be undone"}
_TOUCHES = "the answer touches "
ESCALATION_NOTE = ("Where liberty, safety, a home, a family or a time limit is at stake, time can matter: an advocate "
                   "can say what applies to your own matter.")


def escalation_out(reasons) -> dict | None:
    """{about: [plain words], question: bool, note} from T4's escalation reasons, or None when there is none"""
    if not reasons:
        return None
    about, question = [], False
    for r in reasons:
        if r.startswith(_TOUCHES):
            about += [ESCALATION_WORDS.get(t.strip(), t.strip().replace("_", " ")) for t in r[len(_TOUCHES):].split(",")]
        else:
            question = True
    return dict(about=list(dict.fromkeys(about)), question=question, note=ESCALATION_NOTE)


URDU_NOTE = ("The law's own words are shown in English, as enacted. The Urdu explains the answer; each statement was "
             "checked to say the same as its English.")
URDU_WITHHELD_NOTE = ("Where a statement's Urdu did not pass the check that it says the same as the English, the "
                      "statement is shown in English only.")


def urdu_out(u) -> dict:
    """D-367: how many statements are in Urdu and how many are shown in English only (docs/13 §9.1)"""
    shown = sum(1 for i in u.items if i.verdict == "pass")
    withheld = len(u.items) - shown
    return dict(shown=shown, withheld=withheld,
                note=URDU_NOTE + (" " + URDU_WITHHELD_NOTE if withheld else ""))


# D-395: when the writer's words about a judgment failed the checks, those words are withheld and the rest of the answer
# stands. The reader is told, so a missing judgment is never read as "no court has said anything".
_REST_PASSED = " The rest of the answer passed them."
WITHHELD_JUDGMENT_NOTE = ("What the writer said about {n} of the judgments found did not pass the checks, so it is not "
                          "shown." + _REST_PASSED)
WITHHELD_STATEMENT_NOTE = ("Part of what the writer said about a judgment shown here did not pass the checks, so that part "
                           "is left out." + _REST_PASSED)

# D-457: the same of a statement about the law. The reader is told to read the section, where the whole rule is
WITHHELD_LAW_NOTE = ("{n} about the law did not pass the checks, so {it} not shown. Everything shown here passed them; open "
                     "the sections cited to read the law in full.")


def withheld_out(withheld, citations: dict) -> dict | None:
    """{judgments, claims, note} for the claims withheld at T0, or None when none was. `judgments` counts the
    withheld judgments the answer no longer cites at all; a judgment still cited by a verified claim keeps its card."""
    from nizam.generation.t0 import REPEATED, STANDS_IN
    law = [w for w in withheld or () if not w[1] and w[2] not in (REPEATED, STANDS_IN)]   # a second copy lost nothing
    about = _withheld_judgments([w for w in withheld or () if w[1]], citations)
    if not law:
        return about
    one = len(law) == 1
    note = WITHHELD_LAW_NOTE.format(n="One statement" if one else f"{len(law)} statements", it="it is" if one else "they are")
    return dict(judgments=about["judgments"] if about else 0, claims=len(law) + (about["claims"] if about else 0),
                note=note + (" " + about["note"].replace(_REST_PASSED, "") if about else ""))


def _withheld_judgments(withheld, citations: dict) -> dict | None:
    if not withheld:
        return None
    cited = {str(c.judgment_id) for c in citations.values() if getattr(c, "judgment_id", None) is not None}
    gone = sorted({j for _, js, _ in withheld for j in js} - cited)
    if not gone:                                          # D-453: the judgment is still shown, with less said about it
        return dict(judgments=0, claims=len(withheld), note=WITHHELD_STATEMENT_NOTE)
    n = len(gone)
    return dict(judgments=len(gone), claims=len(withheld),
                note=WITHHELD_JUDGMENT_NOTE.format(n="one" if n == 1 else str(n)))


def answer_out(out, scope: dict, mode: dict) -> dict:
    from nizam.generation.contracts import GenerationFailure
    from nizam.generation.t4 import AnswerIncomplete, VerifiedAnswer
    if isinstance(out, VerifiedAnswer):
        u = out.urdu                                     # D-367: None unless the reader asked for Urdu

        def ur(item_id: str) -> dict:
            return {} if u is None else dict(ur=u.shown(item_id))

        from nizam.generation import reply as _reply

        # D-423 (review L7): a statement of what was not found cites nothing and is said in the reader's words; the
        # record keeps the claim as the writer made and the checks passed it
        def shown(kind, c):
            if kind == "coverage_limit":
                return dict(text=_reply.plain(c.text), citations=[], quotes=[])
            return dict(text=c.text, citations=list(c.citations),
                        quotes=[dict(handle=q.handle, text=q.text) for q in c.quotes])
        blocks = [dict(kind=b.kind, claims=[dict(**shown(b.kind, c), **ur(f"{b.block_id}.{c.claim_id}"))
                                           for c in b.claims]) for b in out.blocks]
        place = scope.get("territory")
        return dict(outcome="answer", scope=scope, mode=mode, blocks=blocks,
                    citations={h: citation_out(c) for h, c in out.citations.items()},
                    # D-423 (review R8): never ask the place the scope already gives
                    missing_facts=[dict(id=f[0], question=f[1], **({} if u is None else
                                                                   dict(question_ur=u.shown(str(f[0])))))
                                   for f in out.missing_facts if not _reply._asks_known_place(str(f[1]), place)],
                    **({} if out.reply is None else dict(reply=reply_out(out.reply))),
                    **({} if u is None else dict(urdu=urdu_out(u))),
                    # D-350: each statutory precedence among the cited units, rendered from the link record (until
                    # D-350 this listed each conflict's dict keys, never its units)
                    conflicts=[dict(prevails=c.prevails, over=c.over, kind=c.kind, said_by=c.said_by, text=c.text,
                                    by_writer=c.by_writer, words=c.words) for c in out.conflicts],
                    **({} if not (wo := withheld_out(out.withheld, out.citations)) else dict(withheld=wo)),
                    escalation=list(out.escalation),
                    escalate=escalation_out(out.escalation),
                    disclaimer=out.disclaimer)
    if isinstance(out, AnswerIncomplete):
        return dict(outcome="incomplete", scope=scope, mode=mode, code=out.code, reasons=list(out.reasons),
                    note="The checks rejected part of the answer, so none of it is shown. The sources below were found.")
    if isinstance(out, GenerationFailure):
        return dict(outcome="failed", scope=scope, mode=mode, code=out.code,
                    note="The writer's reply did not pass the checks, so nothing it wrote is shown.")
    raise TypeError(f"unexpected outcome {type(out).__name__}")


def reply_out(rep) -> dict:
    """D-423: the reply as the reader sees it. Every line carries the packet handles it rests on, resolved through the
    answer's own citations (INV-1); `by` says whether a line is the reply's checked sentence, a verified claim in its
    own words, or the law's words from the record. Why a sentence was replaced stays in the record (INV-3)."""
    def line(x) -> dict:
        return dict(text=x.text, citations=list(x.citations), by=x.by)
    return dict(version=rep.version, answer_type=rep.answer_type, composed=rep.composed,
                short=[line(x) for x in rep.short],
                sections=[dict(heading=h, lines=[line(x) for x in ls]) for h, ls in rep.sections],
                next_steps=[line(x) for x in rep.next_steps], changes_if=[line(x) for x in rep.changes_if],
                limits=[line(x) for x in rep.limits], times=[line(x) for x in rep.times],      # times: D-425
                # D-424, all from the records: what the cited laws apply to, how an application is heard, every list
                # the answer draws on, whole, and the other laws found on the subject with what they apply to
                applies=[line(x) for x in rep.applies], procedure=[line(x) for x in rep.procedure],
                lists=[dict(citation=x.handle, opener=x.opener, tail=list(x.tail),
                            items=[dict(depth=d, label=lb, text=t) for d, lb, t in x.items]) for x in rep.lists],
                other_laws=[dict(citation=x.handle, applies=[dict(text=t, citations=[h]) for h, t in x.applies])
                            for x in rep.other_laws],
                not_found=list(rep.not_found), question=rep.question)


def found_out(ctx) -> dict:
    """D-358 (C2): what the passed gate found, shown before the writer starts: the governing units in bundle order,
    each with its citation, heading, Parts and Chapters, law and standing, all from the evidence records (INV-1,
    INV-5). Record text only, never the writer's; it is labelled as found, not as an answer."""
    from nizam.generation.packet import _divisions, division_names
    gov = sorted((e for e in getattr(ctx, "evidence", ()) if e.role == "governing"),
                 key=lambda e: (e.rank if e.rank is not None else 10 ** 6))
    items = []
    for e in gov:
        law = dict(e.law or {})
        items.append(dict(unit_id=e.unit_id, citation=e.citation, heading=e.heading,
                          divisions=list(division_names(_divisions(e.divisions))),
                          law=law.get("title"), jurisdiction=law.get("jurisdiction"),
                          status=law.get("status"), currency=law.get("currency"),
                          currency_reason=law.get("currency_reason"),
                          snippet=" ".join(e.text.split())[:FOUND_SNIPPET]))
    return dict(items=items, degraded=getattr(ctx, "degraded", None),
                note="Found by the search and passed the check. The answer is being written from these.")


FOUND_SNIPPET = 280


def time_limits_about(body, english: str | None) -> list:
    """D-474: the time-limit pages the question is plainly about, as links. The rules read the reader's own words, then
    their English reading, then the question a follow-up continues; no period is stated and no case is chosen here."""
    from nizam.domain.limitation.related import related
    return _about(related, body, english)


def places_about(body, english: str | None) -> list:
    """D-477: the where-to-go page the question is plainly about, as a link; no court is named here"""
    from nizam.domain.forum.related import related
    return _about(related, body, english)


def courses_about(body, english: str | None) -> list:
    """D-495: how such a case goes, stage by stage, when that is what was asked"""
    from nizam.domain.course.related import related
    return _about(related, body, english)


def pages_about(out: dict, body, reading) -> None:
    """D-490: the links, on whatever came of the question. They are read in the question, not in the answer, and the pages
    speak from the law's own words; a reader whose question was declined, or whose answer failed a check, needs them most."""
    english = reading.text if reading is not None else None
    out["time_limits"], out["where_to_go"] = time_limits_about(body, english), places_about(body, english)
    out["courses"] = courses_about(body, english)


def _about(related, body, english: str | None) -> list:
    earlier = body.follow_up.previous if body.follow_up else None
    return next((found for said in (body.q, english, earlier) if said and (found := related(said))), [])


def answer_events(body, resolved, retrieve_fn=None, generate_fn=None, writer_fn=None, precedent_fn=None,
                  cards_fn=None, gated_fn=None, relations_fn=None, reading_fn=None, law_words_fn=None):
    """the answer's steps as events, in order: ("scope"), then ("found") once the gate passes, ("precedent") once
    the judgment search ends, and ("answer") last; an abstention, a cached reply or a failure is a single ("answer").
    The JSON route returns the last event; the stream route sends each as it happens (D-358). Nothing the writer
    produced is sent before T0-T4 have passed it: the answer event is the checked outcome or nothing."""
    from nizam.generation.contracts import GenerationRequest
    from nizam.generation.packet import from_grounding, from_precedent
    from nizam.storage.printed_slips import read_note
    from nizam.generation.record import retrieval_of
    from nizam.retrieval.gate import Abstention, retrieve
    from nizam.storage import unit_search
    day = resolved(body.as_of)
    f = filters_for(day, body.territory)
    scope = dict(as_of=day, territory=body.territory or None, jurisdictions=list(f.jurisdictions or []) or None)
    question = asked(body)                               # D-361: the turn's own text, follow-up facts included
    key = serving_key(question, day, body.territory, body.language, body.reading_level,
                      os.environ.get("NIZAM_WRITER_MODEL", WRITER_MODEL_DEFAULT))
    cached = ANSWERS.get(key) if key is not None else None
    if cached is not None:
        yield "answer", dict(cached, cached=True)
        return
    # D-388: a repeat that missed (D-385) is explained by the versions its key carried; logged without the question
    # (the query text never goes to a log, docs/11)
    import logging
    logging.getLogger("nizam.answers").warning(
        "answer cache miss: corpus %s, pipeline %s, %d replies held",
        dict(key[-2:]).get("corpus") if key else "unreadable", dict(key[-2:]).get("pipeline") if key else "-",
        len(ANSWERS._d))
    provider = (writer_fn or writer)()
    if provider is None:
        raise HTTPException(503, detail=dict(code="WRITER_UNAVAILABLE",
                                             message="The answer writer is not connected. Search still works."))
    yield "scope", scope
    models_check((("search",) if retrieve_fn is None else ()) + (("writer",) if writer_fn is None else ()),
                 question, f)                             # D-427: said in seconds, before anything is searched
    import time
    clock = [time.perf_counter()]

    def lap() -> int:                                    # D-366: ms since the last lap
        now = time.perf_counter()
        ms, clock[0] = round((now - clock[0]) * 1000), now
        return ms
    timing = {}
    # D-337 (owner): with no area chosen, answer from the law of every area found, each rule under its own law
    # and jurisdiction, instead of refusing for want of a province; the calibrated threshold is unchanged (INV-2)
    all_areas = not body.territory
    kw = {"territory_check": False} if all_areas else {}
    # D-376: a fresh question that asks several things is also searched one question at a time, each search gated
    # on its own; a composed follow-up never is (its earlier question and facts are context, not questions to answer).
    # On since D-380 (both parts covered 27 -> 39 of 48, verified 45 = 45); NIZAM_PART_SEARCH=off is the ablation arm
    if body.follow_up is None and os.environ.get("NIZAM_PART_SEARCH", "on") != "off":
        from nizam.retrieval.query import search_parts
        if len(parts := search_parts(question)) >= 2:
            kw["parts"] = parts
    # D-388: the judgment search runs beside the law search (it never reads the law's result, D-173, D-387); a test
    # that injects its own search or judgment step keeps the old order
    early = (start_discovery(question, day, body.territory, f)
             if precedent_fn is None and gated_fn is None and retrieve_fn is None else None)
    dkw = {"discovery": early} if early is not None else {}
    early_judge = start_early_judge(early)               # D-392: the judge reads while the law is searched
    jkw = {"early_judge": early_judge} if early_judge is not None else {}
    # D-458: an Urdu or Roman Urdu question is also searched in English, through the same gate at the same threshold
    reading = (reading_fn or reading_for)(question, f) if (reading_fn or retrieve_fn is None) else None
    if reading is not None:
        timing["reading"] = lap()
    search_text = question
    if reading is not None and reading.text:
        from nizam.retrieval.gate import pre_veto
        from nizam.retrieval.query import parse, search_parts
        if pre_veto(parse(reading.text), f) is not None:
            search_text = reading.text                   # its English says another country's law, a court's decision ...: declined as that
            kw.pop("parts", None)
        elif os.environ.get("NIZAM_PART_SEARCH", "on") != "off" and body.follow_up is None:
            kw["parts"] = search_parts(reading.text) or [reading.text]   # its own questions, in English, not both
        else:
            kw["parts"] = [reading.text]
    # D-471: a question every search declined is said once more in a statute's words; the same gate decides
    law_words = []
    if body.follow_up is None and (law_words_fn or retrieve_fn is None):
        said = reading.text if reading is not None and reading.text else question

        def other_words():
            law_words.append((law_words_fn or law_words_for)(said, f))
            return law_words[0].text if law_words[0] is not None else None
        kw["other_words"] = other_words
    ctx = (retrieve_fn or retrieve)(search_text, f, **kw)
    law_words = law_words[0] if law_words else None
    timing["retrieve"] = lap()
    scope["all_areas"] = all_areas
    down = law_path_down(ctx)
    if down:
        raise ModelsDown("search", down)                  # D-364: no lexical-only or unreranked answer, ever
    mode = dict(degraded=getattr(ctx, "degraded", None))
    law_passed = not isinstance(ctx, Abstention)
    # D-359 (B3): the route, from the question's words and the law gate's own finding (never a model)
    from nizam.domain.precedent.route import route_of
    route, why = route_of(question, ctx)
    if law_passed:
        yield "found", found_out(ctx)
    if route == "precedent":
        # the judgments are cited only if the precedent gate (D-174) passes them for the question itself
        extra, prec_cov, prec = (gated_fn or gated_precedent)(question, ctx, day, body.territory, **dkw)
        prec = dict(prec, route=why)
    elif law_passed:
        # D-355 (B1): the judgments that join the answer, from L5; the law answer stands without them
        extra, prec_cov, prec = (precedent_fn or precedent_for)(question, ctx, day, body.territory, **dkw, **jkw)
    else:
        extra, prec_cov, prec = (), (), dict(outcome="off")
    timing["precedent"] = lap()
    if prec.get("outcome") == "unavailable":
        mode["precedent"] = "unavailable"                  # not cached: the outage must not outlive itself
    shown = precedent_out(prec)
    if not law_passed and not extra:
        nearest = [n for n in ctx.nearest if getattr(n, "unit_id", None)]
        info = {}
        if nearest:
            with unit_search.session(f) as s:
                info = describe(s, [(n.unit_id, n.version_id) for n in nearest])
        # D-386 (docs/13 §5): what was searched -- the date, the places, how many laws -- so a decline reads as
        # information, not as absence of law. A scope finding (another country's law, a person's records) searched none
        searched = (dict(as_of=day, territory=body.territory or None, jurisdictions=list(f.jurisdictions or []) or None,
                         laws=laws_count(f)) if ctx.code in SEARCHED_CODES else None)
        out = dict(outcome="abstained", scope=scope, mode=mode, code=ctx.code, reason=ctx.public_reason,
                   suggestions=list(ctx.suggestions), refer_to=ctx.gate.get("refer_to"), searched=searched,
                   nearest=[dict(unit_id=n.unit_id, **info[n.unit_id]) for n in nearest if n.unit_id in info])
        if route == "precedent":
            out.update(route="precedent", precedent=shown)  # what the judgment search found, apart, as leads
        out["trail"] = trail_out(ctx, route, why, prec, follow_up=body.follow_up is not None, reading=reading,
                                 law_words=law_words)
        out["trail"]["timing_ms"] = dict(timing, total=sum(timing.values()))
        if searched is not None:                            # D-490; never for another country's law or a person's records
            pages_about(out, body, reading)
        if key is not None and cacheable(out) and not mode.get("precedent"):
            ANSWERS.put(key, out)
        yield "answer", out
        return
    if shown is not None:
        yield "precedent", dict(shown, judgments=prec.get("judgments") or 0)
    # D-374: a question that names a case by its number ("Supreme Court Civil Appeal No. 415 of 2018") asks about
    # that judgment. When the precedent gate passed it, the answer is written from the judgment alone, as on the
    # judgments-only route (D-359): a law found by the number's words is not the judgment's law, and joined to it
    # every claim on the judgment failed the applies check (golden precedent dev: 1 of 7 such answers verified,
    # against 7 of 7 from the judgment alone). The law gate's own decision is kept in the record.
    case_alone = law_passed and route == "precedent" and why == "case" and bool(extra)
    if law_passed and not case_alone:
        packet = from_grounding(ctx, extra_items=extra, precedent_coverage=prec_cov)
        retrieval = dict(retrieval_of(ctx), precedent=prec)  # INV-3: the judgment search's decisions with the law's
        retrieval["timing_ms"] = dict(timing)               # D-366: retrieval and the judgment search, this request
    else:
        # D-359: the law gate abstained and the precedent gate passed: an answer from the judgments alone
        packet = from_precedent(question, day, body.territory or None, tuple(f.jurisdictions or ()), extra,
                                prec_cov)
        law_rec = (dict(outcome="passed_not_joined", why="case_lookup", gate=ctx.gate) if case_alone
                   else dict(outcome="abstained", code=ctx.code, gate=ctx.gate))
        retrieval = dict(law=law_rec, precedent=prec, timing_ms=dict(timing))
    if reading is not None:
        retrieval["reading"] = reading.record()             # D-458, INV-3: the English searched, or why there was none
    if law_words is not None:
        retrieval["law_words"] = law_words.record()         # D-471, INV-3
    req = GenerationRequest(request_id=f"answer:{uuid.uuid4().hex}", task="legal_answer", packet=packet,
                            language=body.language, reading_level=body.reading_level)
    trail = trail_out(ctx, route, why, prec, follow_up=body.follow_up is not None, request_id=req.request_id,
                      reading=reading, law_words=law_words)
    from nizam.generation.contracts import GenerationFailure
    from nizam.generation.generate import generate
    # D-367: a reader's Urdu is written by the base model (no adapter); a test's writer stands in for both
    more = {} if body.language != "ur" else dict(urdu_provider=provider if writer_fn else writer(base=True))
    # D-423: the reply is written by the base model too (the adapter was trained to write claims, not replies); a
    # test's writer stands in (generate then uses its own provider)
    if body.language == "en" and not writer_fn:
        more["reply_provider"] = writer(base=True)
    # D-398: the writer is being asked, and from how many records; counts from the packet only, never its text.
    # The writer's own time is the whole wait from here (the checks take ~60 ms), and nothing it writes is sent
    # before they pass it (D-358)
    yield "writing", dict(sections=len({i.unit_id for i in packet.items if i.kind == "provision" and i.unit_id}),
                          judgments=len({i.judgment_id for i in packet.items if i.judgment_id}),
                          language=body.language)
    gen = generate_fn or generate
    detail = None
    if writer_streams() and accepts_stream(gen):
        # D-399: the writer streams; its progress is told as counts and the cited sections' records (progress.py),
        # never its words; the answer event is still the checked outcome, once the whole reply has passed
        result, detail = yield from streamed_generation(gen, req, provider, retrieval, more, packet)
    else:
        result = gen(req, provider, retrieval=retrieval, **more)
    if isinstance(result, GenerationFailure) and result.code == "PROVIDER_UNAVAILABLE":
        raise ModelsDown("writer", result.detail)       # D-364: the writer being down is not a failed check
    timing["write_and_check"] = lap()
    out = answer_out(result, scope, mode)
    for h, c in (out.get("citations") or {}).items():       # D-487: a slip of the press is told beside the words quoted
        said = [n for n in packet.item(h).notes if read_note(n)] if h in packet.handles else []
        if said:
            c["print_notes"] = said
    trail["timing_ms"] = dict(timing, total=sum(timing.values()))
    if detail:
        trail["timing_ms"]["writer"] = detail             # D-399: within write_and_check, not added to the total
    out["trail"] = trail
    pages_about(out, body, reading)
    if out["outcome"] == "answer":
        out["route"] = route
        out["precedent"] = shown
        attach_cards(out, day, cards_fn)
        attach_relations(out, day, relations_fn)
        attach_area_changes(out, day, body.territory or None)
    if key is not None and out["outcome"] == "answer" and cacheable(out) and not mode.get("precedent"):
        ANSWERS.put(key, out)
    yield "answer", out


def writer_streams() -> bool:
    """D-399: the writer's reply is streamed for progress; on by default since the live pass (12 of 12 writer texts
    byte-identical to unstreamed, 15 of 15 shown answers the same). NIZAM_WRITER_STREAM=off asks for it whole"""
    return os.environ.get("NIZAM_WRITER_STREAM", "on") != "off"


def accepts_stream(fn) -> bool:
    import inspect
    try:
        return "on_stream" in inspect.signature(fn).parameters
    except (TypeError, ValueError):
        return False


STREAM_EVERY_S = 0.5      # the least time between two progress events that differ only in a count


def streamed_generation(gen, req, provider, retrieval, more, packet):
    """D-399: generate() on a worker thread with the writer streaming; yields ("reading", {processed, total}) while
    the prompt is read and ("drafting", {points, words, sections, current}) as it writes, and returns (the outcome,
    the writer's times in ms: reading from the writing event to the first text, drafting to the last text, after
    that the checks and the record). A section is sent only as the packet's own record (progress.drafted)."""
    import queue
    import time
    from concurrent.futures import ThreadPoolExecutor
    from nizam.generation.progress import drafted
    q: "queue.Queue" = queue.Queue()
    t0 = time.perf_counter()
    marks = {}

    def on_stream(kind, value):
        q.put((kind, value, time.perf_counter()))

    last = dict(reading=None, drafting=None, at=0.0)
    with ThreadPoolExecutor(1, thread_name_prefix="writer") as pool:
        fut = pool.submit(gen, req, provider, retrieval=retrieval, on_stream=on_stream, **more)
        while True:
            try:
                kind, value, at = q.get(timeout=0.2)
            except queue.Empty:
                if fut.done() and q.empty():
                    break
                continue
            now = time.perf_counter()
            if kind == "reading":
                marks.setdefault("first_progress", at)
                total = (value or {}).get("total") or 0
                pct = int(100 * ((value or {}).get("processed") or 0) / total) if total else 0
                ev = dict(processed=(value or {}).get("processed"), total=total, percent=pct)
                if last["reading"] is None or pct - last["reading"]["percent"] >= 5 or now - last["at"] >= 1.0:
                    last.update(reading=ev, at=now)
                    yield "reading", ev
            elif kind == "text":
                marks.setdefault("first_text", at)
                marks["last_text"] = at
                ev = drafted(value, packet)
                prev = last["drafting"]
                changed = prev is None or any(ev[k] != prev[k] for k in ("points", "sections", "current"))
                if changed or (ev["words"] != prev["words"] and now - last["at"] >= STREAM_EVERY_S):
                    last.update(drafting=ev, at=now)
                    yield "drafting", ev
            elif kind == "urdu":
                marks["urdu"] = at
                yield "explaining", dict(language="ur")
            elif kind == "reply":                       # D-423: the checked answer is being written for the reader
                marks["reply"] = at
                yield "replying", {}
        result = fut.result()
    end = time.perf_counter()
    ms = lambda a, b: round((b - a) * 1000) if a is not None and b is not None else None  # noqa: E731
    first, lastt = marks.get("first_text"), marks.get("last_text")
    detail = dict(reading=ms(t0, first), drafting=ms(first, lastt), after=ms(lastt, end),
                  first_progress=ms(t0, marks.get("first_progress")))
    if "urdu" in marks:
        detail["urdu"] = ms(marks["urdu"], end)
    if "reply" in marks:
        detail["reply"] = ms(marks["reply"], marks.get("urdu", end))
    return result, detail


_OMIT_WHY = {"unit cap": "more sections than an answer holds", "budget": "too long to fit with the rest",
             "definition text not in node": "a definition whose text was not found"}


def trail_out(ctx, route: str, why: str | None, prec: dict | None, follow_up: bool = False,
              request_id: str | None = None, reading=None, law_words=None) -> dict:
    """D-362 (C3): how this reply was found, from the same objects the INV-3 record holds: the law gate's decision
    (its mode, p and threshold, or the abstention's code and stage), the sections the answer was written from with
    their roles, what was found but left out and why, the route, and the judgment search's decisions. Every entry is
    a record or a count; no text the writer produced. `request_id` names the INV-3 record of an answer."""
    from collections import Counter
    from nizam.retrieval.gate import Abstention
    g = dict(getattr(ctx, "gate", None) or {})
    law = dict(decision=g.get("decision"), mode=g.get("mode"), p=g.get("p"), threshold=g.get("tau"),
               stage=g.get("stage"), code=getattr(ctx, "code", None) if isinstance(ctx, Abstention) else None,
               exact_citation=g.get("rule") == "exact_citation")
    out = dict(route=route, route_why=why, follow_up=follow_up, law=law, request_id=request_id)
    if reading is not None and reading.text:
        out["searched_in_english"] = reading.text           # D-458: the one line here a model wrote, shown as the search text it was
    if law_words is not None and law_words.text:
        out["searched_in_law_words"] = law_words.text       # D-471: the same, shown as the search text it was
    if not isinstance(ctx, Abstention):
        ev = list(getattr(ctx, "evidence", ()) or ())
        out["used"] = [dict(citation=e.citation, role=e.role) for e in ev]
        cov = dict(getattr(ctx, "coverage", None) or {})
        left = Counter(_OMIT_WHY.get(o.get("reason"), "inside another section shown" if str(o.get("reason", ""))
                                     .startswith("inside") else str(o.get("reason"))) for o in cov.get("omitted") or ())
        out["left_out"] = [dict(why=k, count=v) for k, v in sorted(left.items())]
        if cov.get("not_operative"):
            out["left_out"].append(dict(why="not in force on the date asked", count=len(cov["not_operative"])))
        out["bundle"] = len(getattr(ctx, "items", ()) or ())
    if prec and prec.get("outcome") not in (None, "off"):
        out["precedent"] = dict(outcome=prec.get("outcome"), candidates=prec.get("candidates"),
                                labels=prec.get("labels"), kept=prec.get("kept"), judgments=prec.get("judgments"),
                                gate=prec.get("gate"), code=prec.get("code"),
                                coverage=list(prec.get("coverage") or []))
    return out


def sse(event: str, payload) -> bytes:
    """one server-sent event (the WHATWG event-stream format): an event name and one JSON data line"""
    import json
    from fastapi.encoders import jsonable_encoder
    return f"event: {event}\ndata: {json.dumps(jsonable_encoder(payload), ensure_ascii=False)}\n\n".encode("utf-8")


def register(app, resolved, retrieve_fn=None, generate_fn=None, writer_fn=None, precedent_fn=None,
             cards_fn=None, gated_fn=None, relations_fn=None, reading_fn=None, law_words_fn=None) -> None:
    """the seams are injected by tests; serving uses L3's retrieve(), L5's precedent_for(), L4's generate() and the
    configured writer"""
    seams = dict(retrieve_fn=retrieve_fn, generate_fn=generate_fn, writer_fn=writer_fn, precedent_fn=precedent_fn,
                 cards_fn=cards_fn, gated_fn=gated_fn, relations_fn=relations_fn, reading_fn=reading_fn, law_words_fn=law_words_fn)

    @app.post('/v1/answers')
    def answer(body: AnswerIn):
        last = None
        try:
            for event, payload in answer_events(body, resolved, **seams):
                if event == "answer":
                    last = payload
        except ModelsDown as exc:                         # D-364: 503, and which model, nothing else
            raise HTTPException(503, detail=exc.detail()) from exc
        return last

    @app.post('/v1/answers/stream')
    def answer_stream(body: AnswerIn):
        """D-358 (C2): the same steps as /v1/answers, sent as they happen (text/event-stream). A writer that is not
        connected is a 503 before the stream opens; a fault after it opens is an "error" event, never partial text."""
        from fastapi.responses import StreamingResponse
        events = answer_events(body, resolved, **seams)
        first = next(events)                              # the cache hit or the scope; raises 503 before streaming

        def frames():
            yield sse(*first)
            try:
                for event, payload in events:
                    yield sse(event, payload)
            except ModelsDown as exc:                     # D-364: the models are down: said, nothing in their place
                yield sse("error", exc.detail())
            except Exception as exc:                      # noqa: BLE001 -- the stream has begun; say so, show nothing
                yield sse("error", dict(code="ANSWER_FAILED", kind=type(exc).__name__,
                                        message="The answer could not be completed. Nothing it wrote is shown."))

        return StreamingResponse(frames(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
