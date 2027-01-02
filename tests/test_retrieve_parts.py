"""D-376: a text asking several questions is searched as a whole and each question on its own; every search passes or
fails its own calibrated gate (INV-2), the evidence is the passing searches' union, and every decision is recorded."""
from __future__ import annotations

from dataclasses import replace
from datetime import date
from types import SimpleNamespace

import pytest

from nizam.retrieval import gate as G
from nizam.retrieval.lexical import LexicalResult, UnitCandidate
from nizam.retrieval.query import parse, search_parts, sub_questions
from tests.test_gate import CAL, CPU, SCOPED

MURDER = "What is the punishment for murder in Pakistan?"
THEFT = "Someone stole my motorbike in Peshawar. What punishment can the thief get?"
BOTH = f"{MURDER} {THEFT}"


def test_each_part_keeps_its_own_statements_and_the_shared_ones():
    assert search_parts(BOTH) == [MURDER, THEFT]
    # the coverage trace keeps its own form (D-110): the second question without its statement
    assert sub_questions(BOTH) == [MURDER, "What punishment can the thief get?"]
    assert search_parts("We divorced last year. Who gets custody? What does the court look at?") == [
        "We divorced last year. Who gets custody?", "We divorced last year. What does the court look at?"]
    assert search_parts("I live in Lahore. Can I keep a pistol? My landlord wants me out. On what grounds?") == [
        "I live in Lahore. Can I keep a pistol?", "I live in Lahore. My landlord wants me out. On what grounds?"]
    assert search_parts("My landlord wants me out. On what grounds can he evict me?") == []
    assert search_parts("Is bail allowed under s. 9 CNSA? Can Art. 184(3) be used?") == [
        "Is bail allowed under s. 9 CNSA?", "Can Art. 184(3) be used?"]


@pytest.fixture(autouse=True)
def no_title_reads(monkeypatch):
    """these units are not in the corpus: the margin's copy test (D-388) reads no titles, as in tests/test_gate.py.
    Without it the gate read the database with ids like "w3" and every search test here failed (found 24 Dec)"""
    monkeypatch.setattr(G, "bundle_titles", lambda r, connect_fn=None: {})


def _cands(tag: str, strong: bool):
    scores = [6.0, 1.0, 0.5] if strong else [-3.0, -3.5, -4.0]
    return [UnitCandidate(f"{tag}{i}", f"v-{tag}{i}", f"I-{tag}", 0.03 - i * 0.001, i, {}, False, s)
            for i, s in enumerate(scores, 1)]


def _ranked(passes: dict, calls: list, degraded_for: str | None = None):
    """a fake search: the units of each text are its own; `passes` says which texts are strong"""
    def fake(spec, filters, k, **kw):
        calls.append(spec.text)
        tag = {BOTH: "w", MURDER: "m", THEFT: "t"}.get(spec.text, "x")
        model, rev = CPU.split("@")
        trace = {"dense_generation": 1, "rerank": {"model": model, "revision": rev}}
        deg = "dense_cpu" if spec.text == degraded_for else None
        return LexicalResult(_cands(tag, passes.get(spec.text, False)), spec, filters, truncated=False, trace=trace,
                             degraded=deg)
    return fake


def _fake_assembly(monkeypatch):
    """assembly stand-in: each passing search's first two bundle units become its evidence"""
    def assembled(ctx, connect_fn):
        ev = tuple(SimpleNamespace(unit_id=i.unit_id) for i in ctx.items[:2])
        return replace(ctx, evidence=ev, coverage={"used_chars": 100})
    monkeypatch.setattr(G, "_assembled", assembled)


def _go(monkeypatch, passes, parts=True, degraded_for=None, given=None):
    import nizam.retrieval.rerank as R
    calls = []
    monkeypatch.setattr(R, "ranked", _ranked(passes, calls, degraded_for))
    _fake_assembly(monkeypatch)
    out = G.retrieve(BOTH, SCOPED, cal=CAL, today=date(2026, 11, 20),
                     parts=given or (search_parts(BOTH) if parts else None))
    return out, calls


def test_the_whole_and_each_part_are_searched_once_and_the_passing_evidence_joins(monkeypatch):
    out, calls = _go(monkeypatch, {BOTH: True, MURDER: True, THEFT: True})
    assert calls == [BOTH, MURDER, THEFT]                       # one search each, no retry
    assert isinstance(out, G.GroundingContext)
    assert [e.unit_id for e in out.evidence] == ["w1", "w2", "m1", "m2", "t1", "t2"]   # the whole's first
    assert out.query.text == BOTH                                # the writer reads the question asked
    rec = {r["search"]: r for r in out.gate["parts"]}            # INV-3: every search's own decision
    assert [r["decision"] for r in out.gate["parts"]] == ["pass", "pass", "pass"]
    assert {r["tau"] for r in out.gate["parts"]} == {CAL["modes"]["cpu"]["tau"]}   # one threshold (INV-2)
    assert rec["part2"]["text"] == THEFT
    assert {s["search"]: s["units"] for s in out.coverage["searches"]}["part2"] == ["t1", "t2"]


def test_a_part_that_fails_its_gate_adds_nothing(monkeypatch):
    out, _ = _go(monkeypatch, {BOTH: True, MURDER: True, THEFT: False})
    assert isinstance(out, G.GroundingContext)
    assert not {e.unit_id for e in out.evidence} & {"t1", "t2", "t3"}
    assert {r["search"]: r["decision"] for r in out.gate["parts"]} == dict(whole="pass", part1="pass",
                                                                          part2="abstain")


def test_a_part_can_pass_where_the_whole_did_not(monkeypatch):
    out, _ = _go(monkeypatch, {BOTH: False, MURDER: False, THEFT: True})
    assert isinstance(out, G.GroundingContext)
    assert [e.unit_id for e in out.evidence] == ["t1", "t2"]
    assert out.gate["lead"] == "part2" and out.query.text == BOTH


def test_no_search_passing_is_one_abstention_with_every_decision(monkeypatch):
    out, calls = _go(monkeypatch, {})
    assert isinstance(out, G.Abstention) and len(calls) == 3
    assert [r["decision"] for r in out.gate["parts"]] == ["abstain"] * 3


def test_a_degraded_part_makes_the_answer_degraded(monkeypatch):
    out, _ = _go(monkeypatch, {BOTH: True, MURDER: True, THEFT: True}, degraded_for=THEFT)
    assert out.degraded == "dense_cpu"                            # the caller refuses it (D-364)


def test_without_parts_the_search_is_the_one_it_was(monkeypatch):
    out, calls = _go(monkeypatch, {BOTH: True, MURDER: True, THEFT: True}, parts=False)
    assert calls == [BOTH] and "parts" not in out.gate
    assert [e.unit_id for e in out.evidence] == ["w1", "w2"]


@pytest.mark.parametrize("parts", [None, []])
def test_no_parts_is_the_single_search(monkeypatch, parts):
    import nizam.retrieval.rerank as R
    calls = []
    monkeypatch.setattr(R, "ranked", _ranked({BOTH: True}, calls))
    _fake_assembly(monkeypatch)
    G.retrieve(BOTH, SCOPED, cal=CAL, today=date(2026, 11, 20), parts=parts)
    assert calls == [BOTH]


def test_one_part_is_searched_beside_the_question(monkeypatch):
    """D-458: a question's English reading is one part, searched and gated on its own"""
    out, calls = _go(monkeypatch, {BOTH: True, MURDER: True}, given=[MURDER])
    assert calls == [BOTH, MURDER] and [r["decision"] for r in out.gate["parts"]] == ["pass", "pass"]
