"""D-366: every answer's time is measured and kept. The trail ("How this was found") carries the time of each step
(retrieve, precedent, write and check, total); the INV-3 record carries the same retrieval and judgment-search times,
each retrieval stage's milliseconds, the writer's call and the checks, and the model server's own reading and writing
times. Nothing estimated: each figure is a clock read on this request."""
from __future__ import annotations

import json

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from nizam.api import answers  # noqa: E402
from nizam.generation import record as R  # noqa: E402
from nizam.generation.generate import generate, generate_recorded  # noqa: E402
from nizam.generation.providers.fake import ScriptedProvider  # noqa: E402
from nizam.generation.providers.openai_compat import _usage  # noqa: E402
from nizam.retrieval.gate import Abstention  # noqa: E402

from test_answers_followup_trail import DAY, _ctx  # noqa: E402
from test_generation_g0 import _packet, _req  # noqa: E402
from test_generation_g1_render import FakeReader  # noqa: E402
from test_generation_g2_t4 import _d  # noqa: E402


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    answers.ANSWERS._d.clear()
    monkeypatch.setattr(answers, "corpus_version", lambda: 1)
    yield
    answers.ANSWERS._d.clear()


def test_the_trail_and_the_record_carry_each_steps_time(monkeypatch):
    monkeypatch.setattr("nizam.generation.packet.from_grounding", lambda ctx, **kw: _packet())
    monkeypatch.setattr("nizam.generation.record.retrieval_of", lambda ctx: {"gate": {}})
    seen = {}

    def gen(req, provider, retrieval):
        seen["retrieval"] = retrieval
        return generate(req, provider, retrieval, reader=FakeReader(), record=False)

    app = FastAPI()
    answers.register(app, lambda d: d or DAY, retrieve_fn=lambda q, f, **kw: _ctx(),
                     writer_fn=lambda: ScriptedProvider(json.dumps(_d())), generate_fn=gen,
                     precedent_fn=lambda *a: ((), (), {"outcome": "none"}),
                     cards_fn=lambda ids, day: {}, relations_fn=lambda ids, day: [])
    t = TestClient(app).post('/v1/answers', json={"q": "What is the punishment for bribery?"}).json()["trail"]
    tm = t["timing_ms"]
    assert set(tm) == {"retrieve", "precedent", "write_and_check", "total"}
    assert all(isinstance(v, int) and v >= 0 for v in tm.values())
    assert tm["total"] == tm["retrieve"] + tm["precedent"] + tm["write_and_check"]
    assert set(seen["retrieval"]["timing_ms"]) == {"retrieve", "precedent"}           # the record's copy


def test_an_abstention_carries_its_time_too():
    abst = Abstention("INSUFFICIENT_EVIDENCE", "Nothing held answers this.", gate={"decision": "abstain"})
    app = FastAPI()
    answers.register(app, lambda d: d or DAY, retrieve_fn=lambda q, f, **kw: abst, writer_fn=lambda: object(),
                     cards_fn=lambda ids, day: {}, relations_fn=lambda ids, day: [])
    tm = TestClient(app).post('/v1/answers', json={"q": "speed limit on the moon"}).json()["trail"]["timing_ms"]
    assert set(tm) == {"retrieve", "precedent", "total"}


def test_each_retrieval_stage_is_kept_and_a_missing_one_is_absent_not_zero():
    trace = {"ms": 1500, "encode_ms": 91, "stage_ms": {"gate": 700}, "dense_stage_ms": {"dense_window": 520,
             "encoder": {"model": "x"}}, "rerank": {"passages_ms": 140, "score_ms": 12600}, "assembly_ms": 210}
    assert R.stage_ms(trace) == {"ms": 1500, "encode_ms": 91, "lexical.gate": 700, "dense.dense_window": 520,
                                 "rerank.passages_ms": 140, "rerank.score_ms": 12600, "assembly_ms": 210}
    assert R.stage_ms({}) == {}


def test_the_model_servers_own_times_are_kept_with_the_token_counts():
    d = {"usage": {"prompt_tokens": 14049, "completion_tokens": 835},
         "timings": {"prompt_n": 14049, "prompt_ms": 16100.5, "predicted_n": 835, "predicted_ms": 29800.2,
                     "cache_n": 4700, "prompt_per_token_ms": 1.1, "note": "x"}}
    u = _usage(d)
    assert u["prompt_tokens"] == 14049 and u["timings"] == {"prompt_n": 14049, "prompt_ms": 16100.5,
                                                            "predicted_n": 835, "predicted_ms": 29800.2, "cache_n": 4700}
    assert _usage({"usage": {"prompt_tokens": 1}}) == {"prompt_tokens": 1}            # a server without timings


def test_the_record_carries_the_writer_and_the_checks_time(monkeypatch):
    kept = {}
    monkeypatch.setattr("nizam.storage.generation_record.write_run", lambda rec, **kw: kept.setdefault("rec", rec)
                        and "run-1")
    out, run_id = generate_recorded(_req(), ScriptedProvider(json.dumps(_d())), retrieval={"gate": {}},
                                    reader=FakeReader())
    tm = kept["rec"]["run"]["pipeline"]["timing_ms"]
    assert set(tm) == {"writer", "checks"} and all(isinstance(v, int) and v >= 0 for v in tm.values())
