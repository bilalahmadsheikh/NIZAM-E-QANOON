"""POST /v1/answers (D-334): retrieve -> gate -> the writer -> the checks, end to end with fakes for L3 and the model.

INV-2: an abstention is returned as one and never reaches the writer; with no writer configured the route refuses
(503) rather than answering any other way. A verified answer carries only claims that passed every tier, each with
the records' citations (INV-1)."""
from __future__ import annotations

import datetime as dt
import json

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from nizam.api import answers  # noqa: E402
from nizam.generation.generate import generate  # noqa: E402
from nizam.generation.providers.fake import ScriptedProvider  # noqa: E402
from nizam.retrieval.gate import Abstention  # noqa: E402

from test_generation_g0 import _packet  # noqa: E402
from test_generation_g1_render import FakeReader  # noqa: E402
from test_generation_g2_t4 import _d  # noqa: E402

DAY = dt.date(2026, 11, 29)


def _client(retrieve_fn, writer_fn, generate_fn=None, calls=None):
    app = FastAPI()
    answers.register(app, lambda d: d or DAY, retrieve_fn=retrieve_fn, writer_fn=writer_fn, generate_fn=generate_fn)
    return TestClient(app)


def test_without_a_writer_the_route_refuses_and_does_not_search():
    asked = []
    c = _client(lambda q, f: asked.append(q), lambda: None)
    r = c.post('/v1/answers', json={"q": "punishment for bribery"})
    assert r.status_code == 503 and r.json()["detail"]["code"] == "WRITER_UNAVAILABLE" and not asked


def test_an_abstention_is_returned_and_never_reaches_the_writer():
    wrote = []
    abst = Abstention("INSUFFICIENT_EVIDENCE", "Nothing held answers this.", suggestions=("Name the law",),
                      gate={"decision": "abstain"})
    c = _client(lambda q, f: abst, lambda: ScriptedProvider("{}"), generate_fn=lambda *a, **k: wrote.append(a))
    body = c.post('/v1/answers', json={"q": "what is the speed limit on the moon"}).json()
    assert body["outcome"] == "abstained" and body["code"] == "INSUFFICIENT_EVIDENCE"
    assert body["reason"] == "Nothing held answers this." and body["suggestions"] == ["Name the law"]
    assert body["nearest"] == [] and not wrote


def test_a_passing_context_is_written_checked_and_returned_with_record_citations(monkeypatch):
    packet = _packet()
    monkeypatch.setattr("nizam.generation.packet.from_grounding", lambda ctx: packet)
    monkeypatch.setattr("nizam.generation.record.retrieval_of", lambda ctx: {"gate": {}})
    seen = {}

    def gen(req, provider, retrieval):
        seen["req"] = req
        return generate(req, provider, retrieval, reader=FakeReader(), record=False)

    c = _client(lambda q, f: object(), lambda: ScriptedProvider(json.dumps(_d())), generate_fn=gen)
    r = c.post('/v1/answers', json={"q": "punishment for bribery", "territory": "punjab", "reading_level": "lawyer"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["outcome"] == "answer", body
    assert [b["kind"] for b in body["blocks"]][:2] == ["short_answer", "rule"]
    cited = {h for b in body["blocks"] for cl in b["claims"] for h in cl["citations"]}
    assert cited and cited <= set(body["citations"])
    assert body["citations"]["E1"]["label"] == "Pakistan Penal Code, 1860, s. 161"      # the record's, not the model's
    assert body["scope"]["territory"] == "punjab" and body["disclaimer"]
    assert seen["req"].task == "legal_answer" and seen["req"].reading_level == "lawyer"


def test_a_reply_that_fails_the_checks_shows_nothing_the_writer_wrote(monkeypatch):
    monkeypatch.setattr("nizam.generation.packet.from_grounding", lambda ctx: _packet())
    monkeypatch.setattr("nizam.generation.record.retrieval_of", lambda ctx: {"gate": {}})
    gen = lambda req, provider, retrieval: generate(req, provider, retrieval, reader=FakeReader(), record=False)  # noqa: E731
    c = _client(lambda q, f: object(), lambda: ScriptedProvider("not json at all"), generate_fn=gen)
    body = c.post('/v1/answers', json={"q": "punishment for bribery"}).json()
    assert body["outcome"] == "failed" and "blocks" not in body and body["code"]
