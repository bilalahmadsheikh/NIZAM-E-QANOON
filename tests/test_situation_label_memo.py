"""D-391: the situation judge's labels are kept once read, so the same judge input always gets the same label (the
judge's border labels vary run to run, D-388, D-390). Only unread inputs reach the judge; the first read wins; a memo
that cannot be read or written leaves the judge's own reads; without a memo every label is read fresh."""
from __future__ import annotations

import pytest

from nizam.domain.precedent import PrecedentContext
from nizam.domain.precedent import situation as S
from tests.test_situation_gate import CAL, _ctx, _item, _judge, _Repo   # noqa: F401 -- _facts fixture below

MODEL = "qwen4-35b-a3b-q4km"


@pytest.fixture(autouse=True)
def _facts(monkeypatch):
    monkeypatch.setattr(S, "judge_facts", lambda conn, ids: {i: [f"facts of {i}"] for i in ids})


class _Store:
    """the table's behaviour: insert on conflict do nothing, read back"""

    def __init__(self):
        self.rows, self.kept_calls = {}, []

    def recall(self, keys):
        return {k: self.rows[k] for k in keys if k in self.rows}

    def keep(self, rows, prompt_sha, model):
        assert prompt_sha == S.prompt_sha256() and model == MODEL
        self.kept_calls.append([r[1] for r in rows])
        for key, _jid, label in rows:
            self.rows.setdefault(key, label)
        return {r[0]: self.rows[r[0]] for r in rows}


def _memo(store):
    return S.LabelMemo(recall=store.recall, keep=store.keep)


def _gate(ctx, judge, memo):
    return S.situation_gate(ctx, judge, MODEL, repo=_Repo(), cal=CAL, memo=memo)


def test_a_label_once_read_is_the_label_later_asks_get_even_if_the_judge_would_now_read_otherwise():
    store = _Store()
    ctx = _ctx(_item("a", {"u8": "same_text"}), _item("b", {"u8": "same_text"}))
    first = _gate(ctx, _judge({"a": "same_situation", "b": "related"}), _memo(store))
    assert [i.judgment_id for i in first.items] == ["a"]
    flipped = _judge({"a": "related", "b": "same_situation"})        # the judge's border variation, next run
    again = _gate(ctx, flipped, _memo(store))
    assert [i.judgment_id for i in again.items] == ["a"]
    assert flipped.seen == []                                        # nothing was read again
    assert again.trace["situation"]["remembered"] == ["a", "b"] and again.trace["situation"]["memo"] == "on"


def test_only_inputs_not_yet_read_go_to_the_judge_and_are_kept():
    store = _Store()
    _gate(_ctx(_item("a", {"u8": "same_text"})), _judge({"a": "same_situation"}), _memo(store))
    judge = _judge({"a": "unrelated", "c": "same_situation"})
    out = _gate(_ctx(_item("a", {"u8": "same_text"}), _item("c", {"u8": "same_text"})), judge, _memo(store))
    assert judge.seen == [["c"]]
    assert store.kept_calls[-1] == ["c"]
    assert [i.judgment_id for i in out.items] == ["a", "c"]


def test_another_question_or_paragraph_is_another_input():
    it = _item("a", {"u8": "same_text"})
    facts = {"a": ["facts of a"]}
    k = S.label_key("Q one", it, facts, MODEL)
    assert k != S.label_key("Q two", it, facts, MODEL)
    assert k != S.label_key("Q one", it, {"a": ["other facts"]}, MODEL)
    assert k != S.label_key("Q one", it, facts, "another-judge")
    assert k == S.label_key("Q one", _item("a", {"u8": "not_dated"}), facts, MODEL)   # the judge never reads links


def test_the_first_read_wins_when_two_requests_read_the_same_input_at_once():
    store = _Store()
    ctx = _ctx(_item("a", {"u8": "same_text"}))
    key = S.label_key(ctx.question, ctx.items[0], {"a": ["facts of a"]}, MODEL)
    real_keep = store.keep

    def keep(rows, p, m):                       # another request stored its read between our recall and our keep
        store.rows[key] = "same_situation"
        return real_keep(rows, p, m)
    memo = S.LabelMemo(recall=store.recall, keep=keep)
    out = _gate(ctx, _judge({"a": "related"}), memo)
    assert isinstance(out, PrecedentContext) and [i.judgment_id for i in out.items] == ["a"]


def test_an_unreadable_label_is_not_kept():
    store = _Store()
    _gate(_ctx(_item("a", {"u8": "same_text"})), lambda q, items, f: [None], _memo(store))
    assert store.rows == {}


def test_a_memo_that_cannot_be_read_or_written_leaves_the_judges_reads():
    def broken(*a, **k):
        raise OSError("no table")
    ctx = _ctx(_item("a", {"u8": "same_text"}))
    out = _gate(ctx, _judge({"a": "same_situation"}), S.LabelMemo(recall=broken, keep=broken))
    assert [i.judgment_id for i in out.items] == ["a"] and out.trace["situation"]["memo"].startswith("unavailable")
    out = _gate(ctx, _judge({"a": "same_situation"}), S.LabelMemo(recall=lambda keys: {}, keep=broken))
    assert [i.judgment_id for i in out.items] == ["a"] and out.trace["situation"]["memo"].startswith("unkept")


def test_without_a_memo_every_label_is_read():
    judge = _judge({"a": "same_situation"})
    out = _gate(_ctx(_item("a", {"u8": "same_text"})), judge, None)
    assert judge.seen == [["a"]] and out.trace["situation"]["memo"] == "off"


def test_the_judge_being_down_is_still_said(monkeypatch):
    def down(q, items, f):
        raise S.JudgeUnavailable("timeout")
    with pytest.raises(S.JudgeUnavailable):
        _gate(_ctx(_item("a", {"u8": "same_text"})), down, _memo(_Store()))
