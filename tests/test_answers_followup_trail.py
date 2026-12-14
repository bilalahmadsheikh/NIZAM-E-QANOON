"""D-361 (C1) follow-ups and D-362 (C3) the research trail.

C1: a follow-up carries only what the reader asked and said (the earlier question, the facts given), never the
earlier answer; the turn retrieves afresh and passes its own gate (INV-2); the cache keys on the whole turn.
C3: the trail is built from the records the INV-3 record holds: the gate's decision, the sections used with their
roles, what was left out and why, the route and the judgment search; no writer text."""
from __future__ import annotations

import datetime as dt
import json
from types import SimpleNamespace

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from pydantic import ValidationError  # noqa: E402

from nizam.api import answers  # noqa: E402
from nizam.generation.generate import generate  # noqa: E402
from nizam.generation.providers.fake import ScriptedProvider  # noqa: E402
from nizam.retrieval.gate import Abstention  # noqa: E402

from test_generation_g0 import _packet  # noqa: E402
from test_generation_g1_render import FakeReader  # noqa: E402
from test_generation_g2_t4 import _d  # noqa: E402

DAY = dt.date(2026, 11, 29)


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    answers.ANSWERS._d.clear()
    monkeypatch.setattr(answers, "corpus_version", lambda: 1)
    yield
    answers.ANSWERS._d.clear()


def test_a_plain_question_is_asked_as_written():
    assert answers.asked(answers.AnswerIn(q="  Punishment   for bribery? ")) == "Punishment for bribery?"
    assert answers.asked(answers.AnswerIn(q="Punishment for bribery?", follow_up={})) == "Punishment for bribery?"


def test_a_follow_up_carries_the_earlier_question_and_the_facts_given():
    body = answers.AnswerIn(q="What if he is a government officer?", follow_up={
        "previous": "What is the punishment for bribery?",
        "facts": [{"question": "Who received the payment?", "answer": "a revenue officer"}]})
    assert answers.asked(body) == ("Earlier question: What is the punishment for bribery?\n"
                                   "Facts given: Who received the payment? a revenue officer.\n"
                                   "Question: What if he is a government officer?")


def test_a_thread_is_bounded():
    with pytest.raises(ValidationError):
        answers.AnswerIn(q="And then?", follow_up={"facts": [{"question": "Who paid?", "answer": "x"}] * 7})
    with pytest.raises(ValidationError):
        answers.AnswerIn(q="And then?", follow_up={"previous": "x" * 601})


def _ev(unit, role="governing"):
    return SimpleNamespace(unit_id=unit, role=role, rank=1, citation=f"PPC, s. {unit}", heading=None, divisions=(),
                           law={}, text="t")


def _ctx():
    return SimpleNamespace(evidence=(_ev("161"), _ev("21", "definition")), degraded=None, items=(1, 2, 3),
                           gate={"decision": "pass", "mode": "gpu", "p": 0.91, "tau": 0.62},
                           coverage={"omitted": [{"reason": "budget"}, {"reason": "budget"}, {"reason": "inside p1"}],
                                     "not_operative": ["u9"]})


def _client(monkeypatch, seen):
    monkeypatch.setattr("nizam.generation.packet.from_grounding", lambda ctx, **kw: _packet())
    monkeypatch.setattr("nizam.generation.record.retrieval_of", lambda ctx: {"gate": {}})

    def retrieve(q, f, **kw):
        seen.setdefault("asked", []).append(q)
        return _ctx()

    app = FastAPI()
    answers.register(app, lambda d: d or DAY, retrieve_fn=retrieve,
                     writer_fn=lambda: ScriptedProvider(*[json.dumps(_d())] * 4),
                     generate_fn=lambda req, provider, retrieval: generate(req, provider, retrieval,
                                                                           reader=FakeReader(), record=False),
                     precedent_fn=lambda *a: ((), (), {"outcome": "none", "candidates": 4, "labels": {"x": 1},
                                                       "kept": 0, "coverage": ["LHC, 2010-2026"]}),
                     cards_fn=lambda ids, day: {}, relations_fn=lambda ids, day: [])
    return TestClient(app)


def test_each_turn_retrieves_afresh_and_the_follow_up_is_a_different_question(monkeypatch):
    seen = {}
    c = _client(monkeypatch, seen)
    first = c.post('/v1/answers', json={"q": "What is the punishment for bribery?"}).json()
    fu = {"q": "What if he is a government officer?", "follow_up": {"previous": "What is the punishment for bribery?"}}
    second = c.post('/v1/answers', json=fu).json()
    assert first["outcome"] == "answer" and second["outcome"] == "answer" and "cached" not in second
    assert seen["asked"][1].startswith("Earlier question: What is the punishment for bribery?")
    assert second["trail"]["follow_up"] is True and first["trail"]["follow_up"] is False
    plain = c.post('/v1/answers', json={"q": "What if he is a government officer?"}).json()
    assert "cached" not in plain and len(seen["asked"]) == 3        # the bare follow-up is another question


def test_the_trail_is_the_records_decisions(monkeypatch):
    c = _client(monkeypatch, {})
    t = c.post('/v1/answers', json={"q": "What is the punishment for bribery?"}).json()["trail"]
    assert t["law"] == dict(decision="pass", mode="gpu", p=0.91, threshold=0.62, stage=None, code=None,
                            exact_citation=False)
    assert t["used"] == [dict(citation="PPC, s. 161", role="governing"), dict(citation="PPC, s. 21", role="definition")]
    assert dict(why="too long to fit with the rest", count=2) in t["left_out"]
    assert dict(why="inside another section shown", count=1) in t["left_out"]
    assert dict(why="not in force on the date asked", count=1) in t["left_out"]
    assert t["route"] == "law" and t["bundle"] == 3 and t["request_id"].startswith("answer:")
    assert t["precedent"]["outcome"] == "none" and t["precedent"]["candidates"] == 4
    assert t["precedent"]["coverage"] == ["LHC, 2010-2026"]


def test_an_abstention_has_its_trail_too():
    abst = Abstention("INSUFFICIENT_EVIDENCE", "Nothing held answers this.",
                      gate={"decision": "abstain", "mode": "gpu", "p": 0.2, "tau": 0.62, "stage": "threshold"})
    app = FastAPI()
    answers.register(app, lambda d: d or DAY, retrieve_fn=lambda q, f, **kw: abst, writer_fn=lambda: object(),
                     cards_fn=lambda ids, day: {}, relations_fn=lambda ids, day: [])
    t = TestClient(app).post('/v1/answers', json={"q": "speed limit on the moon"}).json()["trail"]
    assert t["law"]["decision"] == "abstain" and t["law"]["code"] == "INSUFFICIENT_EVIDENCE"
    assert t["law"]["stage"] == "threshold" and "used" not in t and t["request_id"] is None
