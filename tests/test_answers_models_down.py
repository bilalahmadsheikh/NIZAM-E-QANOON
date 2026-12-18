"""D-364 (owner, 15 Dec 2026): while a GPU model is down nothing stands in for it. The statute search, the judgment
search, the judgment reader (the situation judge) and the writer each being down is said -- 503 MODELS_UNAVAILABLE on
/v1/answers, an "error" event on the stream -- and no answer is made around it: no lexical-only or unreranked
retrieval, no judgment silently dropped, no "failed the checks" for a writer that never answered."""
from __future__ import annotations

import datetime as dt
import json

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from nizam.api import answers  # noqa: E402
from nizam.domain.precedent import PrecedentContext  # noqa: E402
from nizam.domain.precedent.context import PrecedentAbstention  # noqa: E402
from nizam.domain.precedent.situation import JudgeUnavailable, ProviderJudge  # noqa: E402
from nizam.generation.contracts import GenerationFailure, ProviderFailure  # noqa: E402
from nizam.retrieval.gate import Abstention, GroundingContext  # noqa: E402

from test_answers_precedent import _ctx, _item  # noqa: E402
from test_generation_g0 import _packet  # noqa: E402

DAY = dt.date(2026, 11, 29)
LAW = GroundingContext(query=None, filters=None, items=(), confidence=1, threshold=0, gate={}, trace={})


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    answers.ANSWERS._d.clear()
    monkeypatch.setattr(answers, "corpus_version", lambda: 1)
    monkeypatch.delenv("NIZAM_ANSWER_PRECEDENT", raising=False)
    yield
    answers.ANSWERS._d.clear()


def _searched(**over):
    s = dict(dense_space="gpu", paragraph_chooser={"used": True})
    s.update(over)
    return {"search": s}


# ---- which retrievals count as the models being down --------------------------------------------------------------

def test_a_degraded_law_context_or_abstention_is_down_and_a_full_one_is_not():
    assert answers.law_path_down(LAW) is None
    for mode in ("lexical_only", "dense_cpu", "unreranked", "lexical_only+unreranked"):
        ctx = GroundingContext(query=None, filters=None, items=(), confidence=1, threshold=0, gate={}, trace={},
                               degraded=mode)
        assert answers.law_path_down(ctx) == mode
    assert answers.law_path_down(Abstention("RETRIEVAL_DEGRADED", "reduced mode")) == "RETRIEVAL_DEGRADED"
    assert answers.law_path_down(Abstention("INSUFFICIENT_EVIDENCE", "x", trace={"degraded": {"mode": "lexical_only"}})) \
        == "lexical_only"
    assert answers.law_path_down(Abstention("INSUFFICIENT_EVIDENCE", "nothing found")) is None


def test_a_judgment_search_off_the_8b_space_or_without_the_chooser_is_down():
    assert answers.precedent_path_down(_searched()) is None
    assert answers.precedent_path_down({"veto": {"forum": "x"}}) is None                 # nothing searched
    assert "8B encoder" in answers.precedent_path_down(_searched(dense_space="cpu"))
    assert "8B encoder" in answers.precedent_path_down({"search": {"dense_unavailable": "OSError"}})
    assert "8B reranker" in answers.precedent_path_down(
        _searched(paragraph_chooser={"used": False, "reason": "ConnectError: refused"}))


# ---- L5: the judge and the judgment search ------------------------------------------------------------------------

def test_a_judge_whose_server_is_down_raises_never_reads_as_a_label():
    class Down:
        def complete(self, req):
            return ProviderFailure("PROVIDER_UNAVAILABLE", "connection refused")
    with pytest.raises(JudgeUnavailable):
        ProviderJudge(Down(), "qwen4-35b-a3b-q4km")("q", [_item()], {})


def test_precedent_for_says_the_judge_is_down():
    def gate_fn(ctx, judge, judge_model=None, **kw):
        raise JudgeUnavailable("timeout")
    with pytest.raises(answers.ModelsDown) as e:
        answers.precedent_for("q", LAW, DAY, "", judge_fn=lambda: (object(), "m"),
                              context_fn=lambda q, **kw: _ctx([_item()]), gate_fn=gate_fn)
    assert e.value.which == "judge"


def test_precedent_for_says_the_judgment_search_ran_without_the_8b_models():
    ctx = PrecedentContext(**{**_ctx([_item()]).__dict__, "trace": _searched(dense_space="cpu")})
    with pytest.raises(answers.ModelsDown) as e:
        answers.precedent_for("q", LAW, DAY, "", judge_fn=lambda: (object(), "m"), context_fn=lambda q, **kw: ctx,
                              gate_fn=lambda *a, **k: pytest.fail("the judge must not run on a degraded search"))
    assert e.value.which == "search"


def test_gated_precedent_says_the_judgment_search_ran_without_the_8b_models():
    abst = PrecedentAbstention("INSUFFICIENT_PRECEDENT", "x", [], _searched(dense_space=None, dense_unavailable="OSError"))
    with pytest.raises(answers.ModelsDown):
        answers.gated_precedent("q", LAW, DAY, "", context_fn=lambda q, **kw: abst)


def test_a_database_fault_in_l5_is_still_unavailable_not_models_down():
    def boom(*a, **k):
        raise RuntimeError("judgment index down")
    assert answers.precedent_for("q", LAW, DAY, "", judge_fn=lambda: (object(), "m"),
                                 context_fn=boom)[2] == dict(outcome="unavailable", why="RuntimeError")


# ---- the routes ---------------------------------------------------------------------------------------------------

def _client(monkeypatch, *, retrieve, precedent=None, generate_result=None):
    monkeypatch.setattr("nizam.generation.record.retrieval_of", lambda ctx: {"gate": {}})
    monkeypatch.setattr("nizam.generation.packet.from_grounding", lambda ctx, **kw: _packet())
    calls = []

    def gen(req, provider, retrieval):
        calls.append(req)
        return generate_result

    app = FastAPI()
    answers.register(app, lambda d: d or DAY, retrieve_fn=lambda q, f, **kw: retrieve,
                     writer_fn=lambda: object(), generate_fn=gen,
                     precedent_fn=precedent or (lambda *a: ((), (), dict(outcome="none"))),
                     cards_fn=lambda ids, day: {}, relations_fn=lambda ids, day: [])
    return TestClient(app), calls


def _down(which):
    def fn(*a):
        raise answers.ModelsDown(which, "down")
    return fn


def test_the_json_route_answers_503_and_names_the_model(monkeypatch):
    degraded = GroundingContext(query=None, filters=None, items=(), confidence=1, threshold=0, gate={}, trace={},
                                degraded="lexical_only")
    for retrieve, precedent, which in ((degraded, None, "search"), (LAW, _down("judge"), "judge")):
        c, calls = _client(monkeypatch, retrieve=retrieve, precedent=precedent)
        r = c.post("/v1/answers", json={"q": "punishment for theft"})
        assert r.status_code == 503, r.text
        d = r.json()["detail"]
        assert d["code"] == "MODELS_UNAVAILABLE" and d["which"] == which and d["message"] == answers.MODELS_DOWN_MESSAGE
        assert not calls and not answers.ANSWERS._d                     # the writer never ran, nothing cached


def test_a_writer_that_never_answered_is_down_not_a_failed_check(monkeypatch):
    fail = GenerationFailure("PROVIDER_UNAVAILABLE", "connection refused", "answer:x")
    c, calls = _client(monkeypatch, retrieve=LAW, generate_result=fail)
    r = c.post("/v1/answers", json={"q": "punishment for theft"})
    assert r.status_code == 503 and r.json()["detail"]["which"] == "writer" and len(calls) == 1


def test_a_real_check_failure_is_still_a_failed_reply(monkeypatch):
    fail = GenerationFailure("SUPPORT_INVALID", "a claim without support", "answer:x")
    c, _ = _client(monkeypatch, retrieve=LAW, generate_result=fail)
    r = c.post("/v1/answers", json={"q": "punishment for theft"})
    assert r.status_code == 200 and r.json()["outcome"] == "failed" and r.json()["code"] == "SUPPORT_INVALID"


def test_the_stream_says_the_models_are_down_after_the_scope(monkeypatch):
    degraded = GroundingContext(query=None, filters=None, items=(), confidence=1, threshold=0, gate={}, trace={},
                                degraded="unreranked")
    c, calls = _client(monkeypatch, retrieve=degraded)
    text = c.post("/v1/answers/stream", json={"q": "punishment for theft"}).text
    events = [b.split("\n")[0].removeprefix("event: ") for b in text.strip().split("\n\n")]
    assert events == ["scope", "error"]
    data = json.loads(text.strip().split("\n\n")[-1].split("data: ", 1)[1])
    assert data["code"] == "MODELS_UNAVAILABLE" and data["which"] == "search" and not calls
