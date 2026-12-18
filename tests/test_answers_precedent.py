"""D-355 (ANSWER-LAYER-PLAN B1): judgments join a live law answer through L5, and the law answer never depends on them.

The route calls precedent_for() after the law context passes: the precedent context seeded by the law's units
(D-173), the situation gate (D-284, the BASE writer as judge, as calibrated) and the packet's judgment items. A
precedent abstention is not an answer abstention; an L5 failure leaves the law answer, marked and not cached.
"""
from __future__ import annotations

import datetime as dt
import json

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from nizam.api import answers  # noqa: E402
from nizam.domain.precedent import PrecedentContext, PrecedentItem  # noqa: E402
from nizam.domain.precedent.context import PrecedentAbstention  # noqa: E402
from nizam.generation.generate import generate  # noqa: E402
from nizam.generation.providers.fake import ScriptedProvider  # noqa: E402

from test_generation_g0 import PARA, _packet  # noqa: E402
from test_generation_g1_render import FakeReader  # noqa: E402
from test_generation_g2_t4 import _d  # noqa: E402

DAY = dt.date(2026, 11, 29)


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    answers.ANSWERS._d.clear()
    monkeypatch.setattr(answers, "corpus_version", lambda: 1)
    monkeypatch.delenv("NIZAM_ANSWER_PRECEDENT", raising=False)
    yield
    answers.ANSWERS._d.clear()


def _item(**over):
    kw = dict(judgment_id="j1", paragraph_id="para9", citation="Lahore High Court, Crl. A. 5 of 2021, decided 4 Mar "
              "2021, para 9", court="Lahore High Court", decided_on=dt.date(2021, 3, 4), decided_no_later_than=None,
              text=PARA, score=0.9, generators=("dense",), authority={"status": "binding"},
              interprets={"u161": "same_text"}, awaiting_review=())
    kw.update(over)
    return PrecedentItem(**kw)


def _ctx(items, gated=False):
    return PrecedentContext(question="q", as_of=DAY, forum=None, items=tuple(items), seed={}, gated=gated,
                            coverage=[{"court_code": "LHC", "judgments": 8063, "undated": 1240, "cases": 9120,
                                       "first_decided": dt.date(2009, 1, 5), "last_decided": dt.date(2026, 11, 24)}])


def _client(monkeypatch, precedent_fn, seen, cards_fn=lambda ids, day: {}):
    monkeypatch.setattr("nizam.generation.record.retrieval_of", lambda ctx: {"gate": {}})

    def fg(ctx, extra_items=(), precedent_coverage=()):
        seen["extra"], seen["coverage"] = extra_items, precedent_coverage
        return _packet()

    monkeypatch.setattr("nizam.generation.packet.from_grounding", fg)

    def gen(req, provider, retrieval):
        seen["retrieval"] = retrieval
        return generate(req, provider, retrieval, reader=FakeReader(), record=False)

    class Ctx:
        degraded = None

    app = FastAPI()
    answers.register(app, lambda d: d or DAY, retrieve_fn=lambda q, f, **kw: Ctx(),
                     writer_fn=lambda: ScriptedProvider(*[json.dumps(_d())] * 3), generate_fn=gen,
                     precedent_fn=precedent_fn, cards_fn=cards_fn, relations_fn=lambda ids, day: [])
    return TestClient(app)


def test_judgments_that_passed_the_gates_enter_the_packet_and_the_record(monkeypatch):
    from nizam.domain.precedent.packet import packet_items
    items = packet_items(_ctx([_item()], gated=True))
    seen = {}

    def prec(q, law, day, territory):
        return items, ("LHC: 8063 judgments released",), dict(outcome="joined", judgments=1, kept=1,
                                                             coverage=["LHC: 8063 judgments released"])

    c = _client(monkeypatch, prec, seen)
    body = c.post('/v1/answers', json={"q": "punishment for bribery", "territory": "punjab"}).json()
    assert body["outcome"] == "answer"
    assert seen["extra"] == items and seen["coverage"] == ("LHC: 8063 judgments released",)
    assert seen["retrieval"]["precedent"]["outcome"] == "joined"            # INV-3: the search's decision is kept
    assert body["precedent"]["outcome"] == "joined" and body["precedent"]["coverage"]


def test_no_judgment_found_is_said_and_the_law_answer_stands(monkeypatch):
    seen = {}
    c = _client(monkeypatch, lambda *a: ((), (), dict(outcome="none", code="INSUFFICIENT_PRECEDENT",
                                                      coverage=["LHC: …"])), seen)
    body = c.post('/v1/answers', json={"q": "punishment for bribery"}).json()
    assert body["outcome"] == "answer" and seen["extra"] == ()
    assert body["precedent"]["outcome"] == "none" and "No judgment" in body["precedent"]["note"]
    assert c.post('/v1/answers', json={"q": "punishment for bribery"}).json().get("cached") is True


def test_an_l5_failure_leaves_the_law_answer_marked_and_never_cached(monkeypatch):
    seen = {}
    c = _client(monkeypatch, lambda *a: ((), (), dict(outcome="unavailable", why="OperationalError")), seen)
    for _ in range(2):
        body = c.post('/v1/answers', json={"q": "punishment for bribery"}).json()
        assert body["outcome"] == "answer" and body["mode"]["precedent"] == "unavailable" and "cached" not in body
    assert body["precedent"]["outcome"] == "unavailable"


def test_precedent_for_judges_with_the_base_writer_and_keeps_only_gated_items():
    asked = {}

    def context_fn(question, **kw):
        asked["kw"] = kw
        return _ctx([_item(), _item(judgment_id="j2", paragraph_id="p2", interprets={})])

    def gate_fn(ctx, judge, judge_model=None, **kw):
        asked["model"] = judge_model
        asked["adapter"] = judge.provider.adapter
        return PrecedentContext(**{**ctx.__dict__, "items": ctx.items[:1], "gated": True,
                                   "trace": {"situation": {"candidates": 1, "kept": 1}}})

    from nizam.generation.providers.openai_compat import OpenAICompatProvider
    judge = lambda: (OpenAICompatProvider("http://127.0.0.1:9", "qwen4-35b-a3b-q4km"), "qwen4-35b-a3b-q4km")  # noqa: E731

    class Law:   # a passed law context's units seed the search
        items = ()

    from nizam.retrieval.gate import GroundingContext
    law = GroundingContext(query=None, filters=None, items=(), confidence=1, threshold=0, gate={}, trace={})
    items, cov, summary = answers.precedent_for("q", law, DAY, "punjab", judge_fn=judge, context_fn=context_fn,
                                                gate_fn=gate_fn)
    assert summary["outcome"] == "joined" and summary["judgments"] == 1 and summary["kept"] == 1
    assert {i.judgment_id for i in items} == {"j1"} and cov
    assert asked["model"] == "qwen4-35b-a3b-q4km" and asked["adapter"] is None     # the calibrated base judge
    assert asked["kw"]["gate"] is False and asked["kw"]["seed_kind"] == "context"
    assert str(asked["kw"]["forum"].territory) == "punjab"


def test_a_precedent_abstention_is_not_an_answer_abstention():
    from nizam.retrieval.gate import GroundingContext
    law = GroundingContext(query=None, filters=None, items=(), confidence=1, threshold=0, gate={}, trace={})
    abst = PrecedentAbstention("INSUFFICIENT_PRECEDENT", "none like yours", [], {"situation": {"candidates": 3,
                                                                                              "kept": 0}})
    items, cov, summary = answers.precedent_for(
        "q", law, DAY, "", judge_fn=lambda: (object(), "qwen4-35b-a3b-q4km"),
        context_fn=lambda q, **kw: _ctx([_item()]), gate_fn=lambda ctx, judge, judge_model=None, **kw: abst)
    assert items == () and summary["outcome"] == "none" and summary["code"] == "INSUFFICIENT_PRECEDENT"


def test_any_error_in_l5_is_unavailable_never_raised():
    def boom(*a, **k):
        raise RuntimeError("judgment index down")
    items, cov, summary = answers.precedent_for("q", None, DAY, "", judge_fn=lambda: (object(), "m"), context_fn=boom)
    assert items == () and summary == dict(outcome="unavailable", why="RuntimeError")


def test_off_by_configuration(monkeypatch):
    monkeypatch.setenv("NIZAM_ANSWER_PRECEDENT", "off")
    assert answers.precedent_for("q", None, DAY, "") == ((), (), dict(outcome="off"))
    assert answers.precedent_out(dict(outcome="off")) is None


def test_a_cited_judgment_carries_its_card_and_its_authority_from_records(monkeypatch):
    """D-356 (A2, A3): the card is read from records beside the record citation; the authority word is the record's"""
    seen, asked = {}, {}

    def cards(ids, day):
        asked["ids"], asked["day"] = ids, day
        return {"j1": dict(court="Lahore High Court", case="Crl. A. 5 of 2021", bench=["Mr. Justice A"],
                           reported_as=["2021 LHC 1"], cites_provisions=[{"citation": "PPC, s. 161"}],
                           cites_cases=[{"as_printed": "PLD 2016 SC 1"}], later_history=[])}

    c = _client(monkeypatch, lambda *a: ((), (), dict(outcome="joined", coverage=[])), seen, cards_fn=cards)
    body = c.post('/v1/answers', json={"q": "punishment for bribery", "territory": "punjab"}).json()
    judged = [x for x in body["citations"].values() if x["kind"] == "judgment_paragraph"]
    assert judged, body["citations"]
    j = judged[0]
    assert j["judgment"]["bench"] == ["Mr. Justice A"] and j["judgment"]["cites_cases"][0]["as_printed"]
    assert j["authority"] == "binding" and j["earlier_text"] is False
    assert asked["ids"] == ["j1"] and asked["day"] == DAY
    provs = [x for x in body["citations"].values() if x["kind"] == "provision"]
    assert provs and all("judgment" not in x and "authority" not in x for x in provs)


def test_a_card_that_cannot_be_read_leaves_the_record_citation(monkeypatch):
    def boom(ids, day):
        raise RuntimeError("db down")
    c = _client(monkeypatch, lambda *a: ((), (), dict(outcome="joined", coverage=[])), {}, cards_fn=boom)
    body = c.post('/v1/answers', json={"q": "punishment for bribery"}).json()
    j = [x for x in body["citations"].values() if x["kind"] == "judgment_paragraph"][0]
    assert body["outcome"] == "answer" and j["judgment"] is None and j["label"]
