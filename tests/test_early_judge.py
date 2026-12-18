"""D-392: the situation judge begins reading the first judgments when the judgment search ends, while the law is still
being searched. The judge reads the question and the judgment, never the law, so an early label is the label the gate
would read; only which judgments are candidates waits for the law. A candidate outside the early reads, or one whose
early label is missing, is read by the gate; a judge that is down is down either way; nothing early when uncalibrated."""
from __future__ import annotations

from concurrent.futures import Future

import pytest

from nizam.domain.precedent import situation as S
from tests.test_situation_gate import CAL, _ctx, _item, _judge, _Repo   # noqa: F401 -- _facts fixture below

MODEL = "qwen4-35b-a3b-q4km"
IDS = ["a", "b", "c", "d", "e", "f", "g"]


@pytest.fixture(autouse=True)
def _facts(monkeypatch):
    monkeypatch.setattr(S, "judge_facts", lambda conn, ids: {i: [f"facts of {i}"] for i in ids})


def _discovery(ids=IDS):
    """what start_discovery returns: unseeded, nothing marked as citing the law yet"""
    return _ctx(*[_item(j, {}) for j in ids], gated=False)


def _seeded(citing, ids=IDS):
    """the same discovery after with_seed: the same judgments in the same order, `interprets` set"""
    return _ctx(*[_item(j, {"u8": "same_text"} if j in citing else {}) for j in ids])


def _done(value=None, exc=None):
    f = Future()
    f.set_exception(exc) if exc is not None else f.set_result(value)
    return f


LABELS = {"a": "same_situation", "b": "related", "c": "same_situation", "d": "unrelated", "e": "related",
          "f": "same_situation", "g": "related"}


def test_early_reads_are_the_first_five_judgments_and_the_gate_takes_them_without_reading_again():
    early = S.early_labels(_discovery(), _judge(LABELS), MODEL, repo=_Repo(), cal=CAL)
    assert early["read"] == 5 and len(early["labels"]) == 5
    gate_judge = _judge(LABELS)
    out = S.situation_gate(_seeded({"a", "b", "c"}), gate_judge, MODEL, repo=_Repo(), cal=CAL, early=_done(early))
    assert gate_judge.seen == []                                     # every candidate was read early
    assert [i.judgment_id for i in out.items] == ["a", "c"]
    e = out.trace["situation"]["early"]
    assert e["taken"] == 3 and e["unused"] == 2 and e["read_after"] == 0 and e["failed"] is None


def test_the_same_labels_as_the_gate_reading_alone():
    seeded = _seeded({"a", "c", "e"})
    alone = S.situation_gate(seeded, _judge(LABELS), MODEL, repo=_Repo(), cal=CAL)
    early = S.early_labels(_discovery(), _judge(LABELS), MODEL, repo=_Repo(), cal=CAL)
    with_early = S.situation_gate(seeded, _judge(LABELS), MODEL, repo=_Repo(), cal=CAL, early=_done(early))
    assert alone.trace["situation"]["labels"] == with_early.trace["situation"]["labels"]
    assert [i.judgment_id for i in alone.items] == [i.judgment_id for i in with_early.items]


def test_a_candidate_beyond_the_early_reads_is_read_by_the_gate():
    early = S.early_labels(_discovery(), _judge(LABELS), MODEL, repo=_Repo(), cal=CAL)
    gate_judge = _judge(LABELS)
    out = S.situation_gate(_seeded({"a", "f"}), gate_judge, MODEL, repo=_Repo(), cal=CAL, early=_done(early))
    assert gate_judge.seen == [["f"]]
    assert [i.judgment_id for i in out.items] == ["a", "f"]
    assert out.trace["situation"]["early"]["read_after"] == 1


def test_an_early_step_that_broke_leaves_the_gate_to_read_itself():
    gate_judge = _judge(LABELS)
    out = S.situation_gate(_seeded({"a", "b"}), gate_judge, MODEL, repo=_Repo(), cal=CAL,
                           early=_done(exc=RuntimeError("database busy")))
    assert gate_judge.seen == [["a", "b"]]
    assert [i.judgment_id for i in out.items] == ["a"]
    assert out.trace["situation"]["early"]["failed"] == "RuntimeError"


def test_an_early_label_missing_for_a_candidate_is_read_by_the_gate():
    gate_judge = _judge(LABELS)
    out = S.situation_gate(_seeded({"a", "b"}), gate_judge, MODEL, repo=_Repo(), cal=CAL,
                           early=_done(dict(labels={}, read=5, seconds=1.0, trace={})))
    assert gate_judge.seen == [["a", "b"]]
    assert [i.judgment_id for i in out.items] == ["a"]


def test_a_judge_down_on_the_early_reads_is_the_models_down_when_a_candidate_needs_them():
    with pytest.raises(S.JudgeUnavailable):
        S.situation_gate(_seeded({"a"}), _judge(LABELS), MODEL, repo=_Repo(), cal=CAL,
                         early=_done(exc=S.JudgeUnavailable("no reply")))


def test_a_judge_down_on_early_reads_no_candidate_needs_is_not_awaited():
    gate_judge = _judge(LABELS)
    out = S.situation_gate(_seeded({"f"}), gate_judge, MODEL, repo=_Repo(), cal=CAL,
                           early=_done(exc=S.JudgeUnavailable("no reply")))
    assert gate_judge.seen == [["f"]] and [i.judgment_id for i in out.items] == ["f"]


def test_nothing_is_read_early_when_the_gate_could_pass_nothing():
    j = _judge(LABELS)
    other = {"version": "t", "profiles": {"gpu": {"judge_alias": "another", "prompt_sha256": S.prompt_sha256()}}}
    assert S.early_labels(_discovery(), j, MODEL, repo=_Repo(), cal=other)["read"] == 0
    assert S.early_labels(_ctx(), j, MODEL, repo=_Repo(), cal=CAL)["read"] == 0
    assert j.seen == []


def test_early_reads_go_through_the_memo():
    from tests.test_situation_label_memo import _memo, _Store
    store = _Store()
    early = S.early_labels(_discovery(), _judge(LABELS), MODEL, memo=_memo(store), repo=_Repo(), cal=CAL)
    assert len(store.rows) == 5
    flipped = _judge({k: "related" for k in LABELS})
    again = S.early_labels(_discovery(), flipped, MODEL, memo=_memo(store), repo=_Repo(), cal=CAL)
    assert flipped.seen == [] and again["labels"] == early["labels"]


def test_the_route_starts_no_early_judge_without_a_discovery_or_when_off(monkeypatch):
    from nizam.api import answers
    monkeypatch.setenv("NIZAM_EARLY_JUDGE", "on")
    assert answers.start_early_judge(None, judge_fn=lambda: ("p", MODEL)) is None
    monkeypatch.setenv("NIZAM_EARLY_JUDGE", "off")
    assert answers.start_early_judge(_done(_discovery()), judge_fn=lambda: ("p", MODEL)) is None


def test_the_early_judge_is_off_by_default(monkeypatch):
    """D-392: measured live it saved nothing, so serving does not start it unless asked"""
    from nizam.api import answers
    monkeypatch.delenv("NIZAM_EARLY_JUDGE", raising=False)
    assert answers.start_early_judge(_done(_discovery()), judge_fn=lambda: ("p", MODEL)) is None
