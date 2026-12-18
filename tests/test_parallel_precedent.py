"""D-388: the judgment search runs beside the law search. with_seed must turn an unseeded discovery into exactly what
context_for returns with the law's seed (the items, their `interprets`, the seed, the precedent gate's decision), and
the answer path must use it only where nothing else changes. The database test skips when the corpus is unreachable."""
from __future__ import annotations

import datetime as dt
from concurrent.futures import Future

import pytest

from nizam.domain.precedent import PrecedentAbstention, PrecedentContext, PrecedentItem, context_for, with_seed

TODAY = dt.date(2026, 11, 27)


def _item(j, p, score):
    return PrecedentItem(judgment_id=j, paragraph_id=p, citation=f"c{j}", court="LHC", decided_on=TODAY,
                         decided_no_later_than=None, text="t", score=score, generators=("dense",),
                         authority={"status": "not_binding"}, interprets={}, awaiting_review=())


def _discovered():
    items = (_item("j1", "p1", 0.9), _item("j2", "p2", 0.5), _item("j3", "p3", 0.4))
    return PrecedentContext(question="q", as_of=TODAY, forum=None, items=items, seed=dict(kind="none", units=[]),
                            coverage=["cov"], trace=dict(search={}, law_join=False, seed_kind="none", seed_units=0,
                                                         profile="gpu", features={"top": 0.9}))


class Notes:
    def __init__(self):
        self.asked = []

    def version_notes(self, jids, seed, as_of):
        self.asked.append((list(jids), list(seed), as_of))
        return {"j2": {seed[0]: "same_text"}}


def test_the_seed_marks_judgments_and_changes_nothing_else():
    repo = Notes()
    got = with_seed(_discovered(), seed_units=["u1", "u1", "u2"], seed_kind="context", repo=repo)
    assert [i.judgment_id for i in got.items] == ["j1", "j2", "j3"]           # never chooses or reorders
    assert [i.interprets for i in got.items] == [{}, {"u1": "same_text"}, {}]
    assert got.seed == dict(kind="context", units=["u1", "u2"]) and not got.gated
    assert got.trace["seed_kind"] == "context" and got.trace["seed_units"] == 2
    assert repo.asked == [(["j1", "j2", "j3"], ["u1", "u2"], TODAY)]


def test_no_seed_reads_nothing_and_an_abstention_passes_through():
    got = with_seed(_discovered(), repo=None)              # no seed: no repository opened at all
    assert all(i.interprets == {} for i in got.items) and got.seed["kind"] == "none"
    a = PrecedentAbstention("NO_PRECEDENT_FOUND", "x", ["cov"], trace={"search": {}})
    b = with_seed(a, seed_units=["u1"], seed_kind="context")
    assert b.code == a.code and b.trace["seed_units"] == 1


def test_only_an_unseeded_ungated_discovery_is_accepted():
    d = _discovered()
    from dataclasses import replace
    for bad in (replace(d, gated=True), replace(d, seed=dict(kind="context", units=["u"])),
                replace(d, trace=dict(d.trace, law_join=True))):
        with pytest.raises(TypeError):
            with_seed(bad, seed_units=["u1"], repo=Notes())


def test_the_precedent_gate_is_decided_on_the_same_features(monkeypatch):
    from nizam.domain.precedent import gate as PG
    seen = []

    def decide(feats, profile, cal=None):
        seen.append((feats, profile))
        return {"decision": "pass" if feats["top"] > 0.8 else "abstain", "code": "INSUFFICIENT_PRECEDENT"}
    monkeypatch.setattr(PG, "decide", decide)
    ok = with_seed(_discovered(), gate=True, repo=None)
    assert isinstance(ok, PrecedentContext) and ok.gated and seen[-1] == ({"top": 0.9}, "gpu")
    low = _discovered()
    from dataclasses import replace
    low = replace(low, trace=dict(low.trace, features={"top": 0.1}))
    no = with_seed(low, gate=True, repo=None)
    assert isinstance(no, PrecedentAbstention) and no.code == "INSUFFICIENT_PRECEDENT"
    assert [i.judgment_id for i in no.nearest] == ["j1", "j2", "j3"]


def test_precedent_for_uses_the_discovery_it_is_given():
    from nizam.api.answers import precedent_for
    fut = Future()
    fut.set_result(_discovered())
    got = {}

    def gate_fn(ungated, judge, judge_model=None, **kw):
        got["ctx"] = ungated
        return PrecedentAbstention("NO_PRECEDENT_FOUND", "x", [])

    def context_fn(*a, **k):
        raise AssertionError("the search must not run again")
    _, _, summary = precedent_for("q", None, TODAY, "punjab", judge_fn=lambda: ("p", "m"), context_fn=context_fn,
                                  gate_fn=gate_fn, discovery=fut)
    assert got["ctx"].items == _discovered().items and summary["discovery"] == "parallel"


def test_discovery_is_not_started_when_off_or_when_the_scope_rules_decline(monkeypatch):
    from nizam.api import answers
    from nizam.storage.lexical import Filters
    f = Filters(as_of=TODAY, jurisdictions=("fed",))
    monkeypatch.setenv("NIZAM_PARALLEL_PRECEDENT", "off")
    assert answers.start_discovery("Is theft bailable?", TODAY, None, f) is None
    monkeypatch.setenv("NIZAM_PARALLEL_PRECEDENT", "on")
    monkeypatch.setenv("NIZAM_ANSWER_PRECEDENT", "off")
    assert answers.start_discovery("Is theft bailable?", TODAY, None, f) is None
    monkeypatch.setenv("NIZAM_ANSWER_PRECEDENT", "on")
    assert answers.start_discovery("Who murdered my neighbour last week?", TODAY, None, f) is None   # D-386 veto


# ------------------------------------------------------------------------------------------------------ database

@pytest.fixture(scope="module")
def repo():
    try:
        from nizam.storage.judgment_read import JudgmentRead
        r = JudgmentRead()
        r.open()
        with r.transaction() as conn:
            if not conn.execute("SELECT EXISTS (SELECT 1 FROM v_release_judgment) AS h").fetchone()["h"]:
                pytest.skip("no judgment released")
    except pytest.skip.Exception:
        raise
    except Exception as exc:                                    # noqa: BLE001
        pytest.skip(f"corpus not reachable: {type(exc).__name__}")
    yield r
    r.close()


def test_on_the_corpus_with_seed_equals_context_for_with_the_seed(repo):
    from nizam.retrieval.precedent import search
    r = search("section 497 CrPC", as_of=TODAY, k=1, repo=repo)
    if not r.cited_provisions:
        pytest.skip("section 497 CrPC not resolved")
    s497 = r.cited_provisions[0]["provision_id"]
    q = "When does a case call for further inquiry so that the accused gets bail?"
    plain = context_for(q, as_of=TODAY, k=5, repo=repo, gate=False)
    if isinstance(plain, PrecedentAbstention):
        pytest.skip("nothing found")
    for gate in (False, True):
        old = context_for(q, as_of=TODAY, seed_units=[s497], seed_kind="context", k=5, repo=repo, gate=gate)
        new = with_seed(plain, seed_units=[s497], seed_kind="context", gate=gate, repo=repo)
        assert type(new) is type(old)
        if isinstance(old, PrecedentContext):
            assert [(i.judgment_id, str(i.paragraph_id), i.interprets) for i in new.items] == \
                   [(i.judgment_id, str(i.paragraph_id), i.interprets) for i in old.items]
            assert new.seed == old.seed and new.gated == old.gated
        else:
            assert new.code == old.code and [i.judgment_id for i in new.nearest] == [i.judgment_id for i in old.nearest]
        assert (new.trace.get("gate") or {}).get("decision") == (old.trace.get("gate") or {}).get("decision")
