"""D-284: the situation gate. A judgment joins a law answer only if it cites the answer's law and the calibrated judge
(the writer, the measured prompt) says same_situation; an uncalibrated judge or a changed prompt passes nothing."""
from __future__ import annotations

import contextlib
from datetime import date

import pytest

from nizam.domain.precedent import PrecedentAbstention, PrecedentContext, PrecedentItem
from nizam.domain.precedent import situation as S


def _item(jid, interprets):
    return PrecedentItem(judgment_id=jid, paragraph_id=f"p-{jid}", citation=f"c-{jid}", court="High Court of Sindh",
                         decided_on=date(2024, 1, 1), decided_no_later_than=None, text=f"held in {jid}", score=0.5,
                         generators=("dense",), authority={"status": "binding"}, interprets=interprets,
                         awaiting_review=())


def _ctx(*items, gated=False):
    return PrecedentContext(question="Can my passport be cancelled without hearing me?", as_of=date(2026, 12, 6),
                            forum=None, items=items, seed={"kind": "context", "units": ["u8"]}, coverage=[],
                            gated=gated)


class _Repo:
    def open(self): pass
    def close(self): pass
    @contextlib.contextmanager
    def transaction(self):
        yield None


CAL = {"version": "t", "profiles": {"gpu": {"judge_alias": "qwen4-35b-a3b-q4km", "prompt_sha256": S.prompt_sha256()}}}


@pytest.fixture(autouse=True)
def _facts(monkeypatch):
    monkeypatch.setattr(S, "judge_facts", lambda conn, ids: {i: [f"facts of {i}"] for i in ids})


def _judge(labels):
    seen = []

    def j(question, items, facts):
        seen.append([str(i.judgment_id) for i in items])
        assert all(facts.get(str(i.judgment_id)) for i in items)     # the judge reads each judgment's opening
        return [labels[str(i.judgment_id)] for i in items]
    j.seen = seen
    return j


def test_only_judgments_on_the_answers_law_judged_same_situation_pass():
    ctx = _ctx(_item("a", {"u8": "same_text"}), _item("b", {}), _item("c", {"u8": "not_dated"}))
    judge = _judge({"a": "same_situation", "c": "related"})
    out = S.situation_gate(ctx, judge, "qwen4-35b-a3b-q4km", repo=_Repo(), cal=CAL)
    assert isinstance(out, PrecedentContext) and out.gated
    assert [i.judgment_id for i in out.items] == ["a"]
    assert judge.seen == [["a", "c"]]                                 # b cites none of the answer's units: not asked
    assert out.trace["situation"]["kept"] == 1


def test_none_passing_is_an_abstention_with_the_candidates_apart():
    ctx = _ctx(_item("a", {"u8": "same_text"}))
    out = S.situation_gate(ctx, _judge({"a": "unrelated"}), "qwen4-35b-a3b-q4km", repo=_Repo(), cal=CAL)
    assert isinstance(out, PrecedentAbstention) and out.code == "INSUFFICIENT_PRECEDENT"
    assert [i.judgment_id for i in out.nearest] == ["a"]


def test_no_judgment_on_the_answers_law_is_no_precedent_found():
    out = S.situation_gate(_ctx(_item("b", {})), _judge({}), "qwen4-35b-a3b-q4km", repo=_Repo(), cal=CAL)
    assert isinstance(out, PrecedentAbstention) and out.code == "NO_PRECEDENT_FOUND"


@pytest.mark.parametrize("model,cal", [
    ("another-model", CAL),
    ("qwen4-35b-a3b-q4km", {"profiles": {"gpu": {"judge_alias": "qwen4-35b-a3b-q4km", "prompt_sha256": "0" * 64}}}),
    ("qwen4-35b-a3b-q4km", {}),
])
def test_an_uncalibrated_judge_or_a_changed_prompt_passes_nothing(model, cal):
    ctx = _ctx(_item("a", {"u8": "same_text"}))
    out = S.situation_gate(ctx, _judge({"a": "same_situation"}), model, repo=_Repo(), cal=cal)
    assert isinstance(out, PrecedentAbstention) and out.code == "PRECEDENT_GATE_UNCALIBRATED"


def test_a_gated_context_is_refused():
    with pytest.raises(TypeError):
        S.situation_gate(_ctx(_item("a", {"u8": "x"}), gated=True), _judge({}), "qwen4-35b-a3b-q4km", cal=CAL)


def test_the_shipped_calibration_matches_the_prompt():
    c = S.calibration()["profiles"]["gpu"]
    assert c["prompt_sha256"] == S.prompt_sha256()
    assert c["judge_alias"] == "qwen4-35b-a3b-q4km" and c["confirmed"]["precision"] >= 0.90


def test_the_provider_judge_sends_the_calibrated_prompt_and_reads_the_label():
    from nizam.generation.contracts import ProviderCompletion

    class P:
        def __init__(self): self.reqs = []
        def complete(self, req):
            self.reqs.append(req)
            return ProviderCompletion(text='{"label": "same_situation", "same_law": true, "why": "x"}', finish="stop",
                                      model="qwen4-35b-a3b-q4km")
        def capabilities(self): return {}
    p = P()
    labels = S.ProviderJudge(p, "qwen4-35b-a3b-q4km")("q", [_item("a", {"u8": "x"})], {"a": ["f1"]})
    assert labels == ["same_situation"]
    r = p.reqs[0]
    assert r.messages[0]["content"] == S.SYSTEM and r.json_schema == S.SCHEMA and r.temperature == 0.0
    assert "f1" in r.messages[1]["content"] and r.model_snapshot == "qwen4-35b-a3b-q4km"


def test_the_judge_calls_go_together_and_the_labels_keep_the_items_order():
    """D-388: sent at once (a several-slot writer answers them together); each label still belongs to its own item,
    and one call finding the model down is said, never read as "not the same situation" (D-364)"""
    import threading
    import time
    from nizam.generation.contracts import ProviderCompletion, ProviderFailure

    class P:
        def __init__(self, down=None):
            self.live, self.most, self.down, self.lock = 0, 0, down, threading.Lock()
        def complete(self, req):
            with self.lock:
                self.live += 1
                self.most = max(self.most, self.live)
            name = req.messages[1]["content"]
            time.sleep(0.2 if "j0" in name else 0.05)         # the first answers last
            with self.lock:
                self.live -= 1
            if self.down and self.down in name:
                return ProviderFailure(code="PROVIDER_UNAVAILABLE", detail="gone")
            lab = "same_situation" if "j1" in name or "j3" in name else "related"
            return ProviderCompletion(text='{"label": "%s", "same_law": true, "why": "x"}' % lab, finish="stop",
                                      model="m")
        def capabilities(self): return {}
    items = [_item(f"j{i}", {"u8": "x"}) for i in range(5)]
    p = P()
    labels = S.ProviderJudge(p, "m")("q", items, {})
    assert labels == ["related", "same_situation", "related", "same_situation",
                      "related"]
    assert p.most == 5
    with pytest.raises(S.JudgeUnavailable):
        S.ProviderJudge(P(down="j2"), "m")("q", items, {})
