"""D-359 (B3) and D-360 (B4): the answer's route, and the relations between its judgments.

The route is chosen from the question's words and the law gate's own finding, never by a model: a case by number,
"judgments on ...", or the statute search's source veto (refer_to precedent, D-170) take the precedent route, where
judgments are cited only if the precedent gate (D-174) passes them. Measured on the golden sets (regex only, 14 Dec):
no answerable law question of the 500 is routed; 19 of 19 case lookups and 15 of 15 "judgments on" questions are.
INV-2: with the law gate abstaining and the precedent gate abstaining, the reply is an abstention, with the nearest
judgments apart as leads. A recorded treatment between two cited judgments is shown from the record; a negative one
only once a lawyer verified it."""
from __future__ import annotations

import datetime as dt
import json
from types import SimpleNamespace

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from nizam.api import answers  # noqa: E402
from nizam.domain.precedent.route import route_of  # noqa: E402
from nizam.generation.contracts import GenerationFailure  # noqa: E402
from nizam.retrieval.gate import Abstention  # noqa: E402

from test_generation_d359_precedent_only import _items  # noqa: E402

DAY = dt.date(2026, 11, 29)


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    answers.ANSWERS._d.clear()
    monkeypatch.setattr(answers, "corpus_version", lambda: 1)
    monkeypatch.setattr(answers, "laws_count", lambda f: None)       # D-386: no database here
    yield
    answers.ANSWERS._d.clear()


@pytest.mark.parametrize("q,why", [
    ("Supreme Court Civil Appeal No. 415 of 2018", "case"),
    ("Lahore High Court Crl. Appeal 138/2024", "case"),
    ("Crl. Misc. Appl. No. S-424 of 2025 (SHC)", "case"),
    ("SC Civil Petition No. 1729-L of 2017", "case"),
    ("IHC W.P. No. 2155/2026", "case"),
    ("Judgments on section 489-F of the Pakistan Penal Code", "judgments_on"),
    ("Case law on Article 79 of the Qanun-e-Shahadat Order 1984", "judgments_on"),
    ("Can my landlord evict me without notice?", None),
    ("What is the punishment for theft under section 379?", None),
    ("Who decides on custody of a child after divorce?", None),
    ("Within how many days of the order of 2024 must an appeal be filed?", None),
])
def test_the_route_is_read_from_the_words(q, why):
    assert route_of(q) == (("precedent", why) if why else ("law", None))


def test_the_law_gates_source_finding_takes_the_precedent_route():
    abst = Abstention("CORPUS_GAP", "x", gate={"refer_to": "precedent"})
    assert route_of("What did the Supreme Court hold about an oral gift?", abst) == ("precedent", "source")


def _abst(code="INSUFFICIENT_EVIDENCE", **gate):
    return Abstention(code, "Nothing held answers this.", gate={"decision": "abstain", **gate})


def _client(retrieve_fn, gated_fn, generate_fn=None, precedent_fn=None, relations_fn=None):
    app = FastAPI()
    answers.register(app, lambda d: d or DAY, retrieve_fn=retrieve_fn, writer_fn=lambda: object(),
                     generate_fn=generate_fn or (lambda *a, **k: pytest.fail("nothing may be written")),
                     precedent_fn=precedent_fn or (lambda *a: pytest.fail("the situation gate is the law route's")),
                     gated_fn=gated_fn, cards_fn=lambda ids, day: {},
                     relations_fn=relations_fn or (lambda ids, day: []))
    return TestClient(app)


def test_law_abstains_and_the_precedent_gate_passes_an_answer_from_judgments_alone():
    seen = {}

    def gated(q, law, day, territory):
        seen["law"] = law
        return _items(), ("Lahore High Court, 2010-2026",), dict(outcome="joined", judgments=1,
                                                                coverage=["Lahore High Court, 2010-2026"])

    def gen(req, provider, retrieval):
        seen["packet"], seen["retrieval"] = req.packet, retrieval
        return GenerationFailure("SCHEMA_INVALID", "r", None, None)

    c = _client(lambda q, f, **kw: _abst(), gated, generate_fn=gen)
    r = c.post('/v1/answers/stream', json={"q": "Judgments on section 161 of the Pakistan Penal Code"})
    events = [frame.split("\n")[0][7:] for frame in r.text.strip().split("\n\n")]
    assert events == ["scope", "precedent", "answer"]                    # no law was found, so no found event
    p = seen["packet"]
    assert all(i.kind == "judgment_paragraph" for i in p.items) and p.precedent_coverage
    assert seen["retrieval"]["law"]["outcome"] == "abstained"            # INV-3: both gates' decisions recorded
    assert seen["retrieval"]["precedent"]["route"] == "judgments_on"


def test_both_gates_abstain_and_the_reply_is_an_abstention_with_the_judgments_apart():
    lead = dict(judgment_id="j1", paragraph_id="p1", citation="Lahore High Court, Crl. A. 5 of 2021", court="LHC",
                decided_on="2021-03-04")
    gated = lambda *a: ((), (), dict(outcome="none", code="INSUFFICIENT_PRECEDENT",  # noqa: E731
                                     reason="No judgment in the library answers this clearly enough to rely on.",
                                     coverage=["Lahore High Court, 2010-2026"], nearest=[lead]))
    c = _client(lambda q, f, **kw: _abst(), gated)
    body = c.post('/v1/answers', json={"q": "Supreme Court Civil Appeal No. 415 of 2018"}).json()
    assert body["outcome"] == "abstained" and body["route"] == "precedent"
    assert body["precedent"]["nearest"] == [lead] and body["precedent"]["note"].startswith("No judgment")
    assert "blocks" not in body


def test_a_law_question_never_takes_the_precedent_route():
    c = _client(lambda q, f, **kw: _abst(), lambda *a: pytest.fail("not the precedent route"))
    body = c.post('/v1/answers', json={"q": "Can my landlord evict me without notice?"}).json()
    assert body["outcome"] == "abstained" and "route" not in body


def test_law_passes_on_the_precedent_route_and_the_gated_judgments_join_it(monkeypatch):
    seen = {}

    def fg(ctx, extra_items=(), precedent_coverage=()):
        seen["extra"] = extra_items
        from test_generation_g0 import _packet
        return _packet(with_judgment=False)

    monkeypatch.setattr("nizam.generation.packet.from_grounding", fg)
    monkeypatch.setattr("nizam.generation.record.retrieval_of", lambda ctx: {"gate": {}})
    law = SimpleNamespace(evidence=(), degraded=None, gate={})
    gated = lambda *a: (_items(), (), dict(outcome="joined", judgments=1, coverage=[]))  # noqa: E731
    c = _client(lambda q, f, **kw: law, gated,
                generate_fn=lambda req, provider, retrieval: GenerationFailure("SCHEMA_INVALID", "r", None, None))
    c.post('/v1/answers', json={"q": "Judgments on section 161 of the Pakistan Penal Code"})
    assert seen["extra"] == _items()                                      # the precedent gate's judgments, not B1's


def test_a_fresh_question_asking_two_things_is_searched_by_part_and_a_follow_up_never(monkeypatch):
    """D-376, on since D-380 (NIZAM_PART_SEARCH=off its ablation arm); the parts are the reader's own questions, never a composed follow-up's"""
    seen = []

    def retrieve(q, f, **kw):
        seen.append(kw.get("parts"))
        return Abstention("INSUFFICIENT_EVIDENCE", "r")
    two = "What is the punishment for murder? Someone stole my motorbike. What can the thief get?"
    monkeypatch.delenv("NIZAM_PART_SEARCH", raising=False)              # on by default since D-380
    c = _client(retrieve, lambda *a: ((), (), dict(outcome="off")))
    c.post('/v1/answers', json={"q": two})
    c.post('/v1/answers', json={"q": "Can he evict me?", "follow_up": {"previous": two}})
    c.post('/v1/answers', json={"q": "Can he evict me?"})
    assert seen == [["What is the punishment for murder?", "Someone stole my motorbike. What can the thief get?"],
                    None, None]
    monkeypatch.setenv("NIZAM_PART_SEARCH", "off")
    c.post('/v1/answers', json={"q": "What is the fine for theft? What is the fine for murder?"})   # not cached
    assert len(seen) == 4 and seen[-1] is None


def test_a_case_named_by_number_is_answered_from_that_judgment_alone(monkeypatch):
    """D-374: a law found by a case number's words is not the judgment's law; joined, every claim on the judgment failed
    the applies check (golden precedent dev: 1 of 7 verified, 7 of 7 from the judgment alone)"""
    seen = {}
    monkeypatch.setattr("nizam.generation.packet.from_grounding",
                        lambda *a, **k: pytest.fail("the law found by the number's words is not joined"))
    law = SimpleNamespace(evidence=(), degraded=None, gate={"decision": "pass", "p": 0.9})

    def gen(req, provider, retrieval):
        seen["packet"], seen["retrieval"] = req.packet, retrieval
        return GenerationFailure("SCHEMA_INVALID", "r", None, None)

    gated = lambda *a: (_items(), ("Supreme Court, 2009-2026",), dict(outcome="joined", judgments=1,  # noqa: E731
                                                                     coverage=["Supreme Court, 2009-2026"]))
    c = _client(lambda q, f, **kw: law, gated, generate_fn=gen)
    c.post('/v1/answers', json={"q": "Supreme Court Civil Appeal No. 415 of 2018"})
    assert all(i.kind == "judgment_paragraph" for i in seen["packet"].items)
    assert seen["retrieval"]["law"] == dict(outcome="passed_not_joined", why="case_lookup", gate=law.gate)  # INV-3
    assert seen["retrieval"]["precedent"]["route"] == "case"


def test_a_recorded_relation_between_two_cited_judgments_is_attached():
    out = {"citations": {"E1": dict(kind="judgment_paragraph", judgment_id="j1"),
                         "E2": dict(kind="judgment_paragraph", judgment_id="j2"),
                         "E3": dict(kind="provision", judgment_id=None)}}
    rel = [dict(citing="j2", cited="j1", treatment="distinguished", verified=False, conflict=False,
                paragraph_id="p")]
    asked = {}

    def fn(ids, day):
        asked["ids"] = ids
        return rel

    answers.attach_relations(out, DAY, fn)
    assert asked["ids"] == ["j1", "j2"] and out["judgment_relations"] == rel
    one = {"citations": {"E1": dict(kind="judgment_paragraph", judgment_id="j1")}}
    answers.attach_relations(one, DAY, lambda *a: pytest.fail("one judgment has no relation"))
    assert "judgment_relations" not in one
    broken = dict(out)
    broken.pop("judgment_relations")
    answers.attach_relations(broken, DAY, lambda *a: 1 / 0)              # a failed read leaves the answer alone
    assert "judgment_relations" not in broken


def test_a_decline_says_what_was_searched_and_a_scope_finding_says_none_was(monkeypatch):
    # D-386 (docs/13 §5): the date, the places and how many laws, from the release view; never for a scope finding
    monkeypatch.setattr(answers, "laws_count", lambda f: 5392 if f.jurisdictions == ("punjab", "fed") else 10809)
    c = _client(lambda q, f, **kw: _abst(), lambda *a: pytest.fail("not the precedent route"))
    body = c.post('/v1/answers', json={"q": "Can my landlord evict me without notice?", "territory": "punjab"}).json()
    assert body["outcome"] == "abstained"
    assert body["searched"] == {"as_of": "2026-11-29", "territory": "punjab", "jurisdictions": ["punjab", "fed"],
                                "laws": 5392}
    body = c.post('/v1/answers', json={"q": "Can my landlord evict me without notice?"}).json()
    assert body["searched"]["territory"] is None and body["searched"]["laws"] == 10809
    c = _client(lambda q, f, **kw: _abst("CORPUS_GAP"), lambda *a: pytest.fail("not the precedent route"))
    body = c.post('/v1/answers', json={"q": "What is the speed limit in Germany?"}).json()
    assert body["outcome"] == "abstained" and body["searched"] is None


def test_the_count_is_read_from_the_release_view_once_per_corpus_version():
    from nizam.api import search

    class Cur:
        calls = []

        def execute(self, sql, args):
            assert "v_release_instrument" in sql and "duplicate_of IS NULL" in sql
            self.calls.append(args)

        def fetchone(self):
            return (1366 + 4026,)

    s = SimpleNamespace(cur=Cur())
    search._LAWS_HELD.clear()
    assert search.laws_held(s, ("punjab", "fed"), 7) == 5392
    assert search.laws_held(s, ("fed", "punjab"), 7) == 5392          # the same scope, any order: not read again
    assert len(Cur.calls) == 1 and Cur.calls[0] == (["fed", "punjab"], ["fed", "punjab"])
    search.laws_held(s, ("punjab", "fed"), 8)                          # a new corpus version reads again
    assert len(Cur.calls) == 2
    assert search.laws_held(s, None, None) is None                     # corpus unknown: no count
