"""POST /v1/answers/stream (D-358, ANSWER-LAYER-PLAN C2): the answer's steps sent as they happen.

What is guarded: the found event carries only the evidence records (citation, heading, Parts and Chapters, the law's
standing), never the writer's text; nothing the writer produced is sent until the checks have passed it, so a reply
that fails them streams no blocks; an abstention is one answer event and never shows found; a writer that is not
connected is a 503 before the stream opens; a fault after it opens is an error event, never partial text."""
from __future__ import annotations

import datetime as dt
import json
from types import SimpleNamespace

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


@pytest.fixture(autouse=True)
def _fresh_cache(monkeypatch):
    answers.ANSWERS._d.clear()
    monkeypatch.setattr(answers, "corpus_version", lambda: 1)
    yield
    answers.ANSWERS._d.clear()


def _ev(unit, role="governing", rank=1, divisions=(), status="in_force", currency="current"):
    return SimpleNamespace(unit_id=unit, role=role, rank=rank, citation=f"Pakistan Penal Code, 1860, s. {unit}",
                           heading="Public servant taking gratification", divisions=divisions,
                           law=dict(title="Pakistan Penal Code", jurisdiction="federal", status=status,
                                    currency=currency, currency_reason=None),
                           text="Whoever, being   a public servant,\naccepts any gratification ...")


def _ctx(evidence=(), degraded=None):
    return SimpleNamespace(evidence=tuple(evidence), degraded=degraded)


def _events(text: str) -> list:
    out = []
    for frame in text.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in frame.split("\n"))
        out.append((lines["event"], json.loads(lines["data"])))
    return out


def _client(retrieve_fn, writer_fn, generate_fn=None, precedent_fn=None):
    app = FastAPI()
    answers.register(app, lambda d: d or DAY, retrieve_fn=retrieve_fn, writer_fn=writer_fn, generate_fn=generate_fn,
                     precedent_fn=precedent_fn or (lambda *a: ((), (), {"outcome": "off"})),
                     cards_fn=lambda ids, day: {}, relations_fn=lambda ids, day: [])
    return TestClient(app)


def _gen(req, provider, retrieval):
    return generate(req, provider, retrieval, reader=FakeReader(), record=False)


def _wire(monkeypatch):
    monkeypatch.setattr("nizam.generation.packet.from_grounding", lambda ctx, **kw: _packet())
    monkeypatch.setattr("nizam.generation.record.retrieval_of", lambda ctx: {"gate": {}})


def test_the_steps_arrive_in_order_and_found_is_the_records_only(monkeypatch):
    _wire(monkeypatch)
    ctx = _ctx([_ev("161", rank=2, divisions=(("chapter", "IX", "Of Offences by or relating to Public Servants"),)),
                _ev("162", role="definition", rank=None), _ev("165A", rank=1)])
    joined = lambda *a: ((), (), {"outcome": "none", "coverage": ["Lahore High Court, 2010-2026"]})  # noqa: E731
    c = _client(lambda q, f, **kw: ctx, lambda: ScriptedProvider(json.dumps(_d())), generate_fn=_gen,
                precedent_fn=joined)
    r = c.post('/v1/answers/stream', json={"q": "punishment for bribery", "territory": "punjab"})
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
    ev = _events(r.text)
    assert [e for e, _ in ev] == ["scope", "found", "precedent", "writing", "answer"]
    found = ev[1][1]
    assert [i["unit_id"] for i in found["items"]] == ["165A", "161"]          # governing units, bundle order
    assert found["items"][1]["divisions"] == ["Chapter IX (Of Offences by or relating to Public Servants)"]
    assert found["items"][0]["snippet"].startswith("Whoever, being a public servant, accepts")
    assert set(found["items"][0]) == {"unit_id", "citation", "heading", "divisions", "law", "jurisdiction",
                                      "status", "currency", "currency_reason", "snippet"}       # no writer field
    assert ev[2][1]["outcome"] == "none" and ev[2][1]["coverage"] == ["Lahore High Court, 2010-2026"]
    assert ev[4][1]["outcome"] == "answer" and ev[4][1]["blocks"]


def test_the_writing_event_carries_counts_and_never_text(monkeypatch):
    """D-398: the app's loader says the writer is at work and from how many records; the event holds counts and the
    language only, so nothing the writer has written, or will write, can reach the reader before the checks"""
    _wire(monkeypatch)
    c = _client(lambda q, f, **kw: _ctx([_ev("161"), _ev("165A", rank=2)]),
                lambda: ScriptedProvider(json.dumps(_d())), generate_fn=_gen)
    ev = _events(c.post('/v1/answers/stream', json={"q": "punishment for bribery", "territory": "punjab"}).text)
    writing = dict(ev)["writing"]
    assert set(writing) == {"sections", "judgments", "language"}
    assert all(isinstance(writing[k], int) for k in ("sections", "judgments")) and writing["sections"] >= 1
    assert writing["judgments"] == 1 and writing["language"] == "en"      # the test packet holds one judgment


def test_the_stream_and_the_json_route_give_the_same_answer(monkeypatch):
    _wire(monkeypatch)
    c = _client(lambda q, f, **kw: _ctx([_ev("161")]), lambda: ScriptedProvider(*[json.dumps(_d())] * 2),
                generate_fn=_gen)
    q = {"q": "punishment for bribery", "territory": "sindh"}
    streamed = _events(c.post('/v1/answers/stream', json=q).text)[-1][1]
    answers.ANSWERS._d.clear()
    plain = c.post('/v1/answers', json=q).json()
    assert streamed["blocks"] == plain["blocks"] and streamed["citations"] == plain["citations"]


def test_a_reply_that_fails_the_checks_streams_no_text(monkeypatch):
    _wire(monkeypatch)
    c = _client(lambda q, f, **kw: _ctx([_ev("161")]), lambda: ScriptedProvider("not json", "not json"),
                generate_fn=_gen)
    ev = _events(c.post('/v1/answers/stream', json={"q": "punishment for bribery"}).text)
    assert [e for e, _ in ev] == ["scope", "found", "writing", "answer"]
    assert ev[-1][1]["outcome"] == "failed" and "blocks" not in ev[-1][1]


def test_an_abstention_is_one_answer_event_and_found_is_never_sent():
    abst = Abstention("INSUFFICIENT_EVIDENCE", "Nothing held answers this.", gate={"decision": "abstain"})
    c = _client(lambda q, f, **kw: abst, lambda: ScriptedProvider("{}"))
    ev = _events(c.post('/v1/answers/stream', json={"q": "speed limit on the moon"}).text)
    assert [e for e, _ in ev] == ["scope", "answer"] and ev[-1][1]["outcome"] == "abstained"


def test_without_a_writer_the_stream_never_opens():
    asked = []
    c = _client(lambda q, f, **kw: asked.append(q), lambda: None)
    r = c.post('/v1/answers/stream', json={"q": "punishment for bribery"})
    assert r.status_code == 503 and r.json()["detail"]["code"] == "WRITER_UNAVAILABLE" and not asked


def test_a_fault_after_the_stream_opens_is_an_error_event_with_no_text(monkeypatch):
    _wire(monkeypatch)

    def broken(req, provider, retrieval):
        raise RuntimeError("the writer went away")

    c = _client(lambda q, f, **kw: _ctx([_ev("161")]), lambda: ScriptedProvider("{}"), generate_fn=broken)
    ev = _events(c.post('/v1/answers/stream', json={"q": "punishment for bribery"}).text)
    assert [e for e, _ in ev] == ["scope", "found", "writing", "error"]
    assert ev[-1][1]["code"] == "ANSWER_FAILED" and "the writer went away" not in json.dumps(ev[-1][1])


def test_a_cached_answer_is_sent_at_once(monkeypatch):
    _wire(monkeypatch)
    calls = []

    def retrieve(q, f, **kw):
        calls.append(q)
        return _ctx([_ev("161")])

    c = _client(retrieve, lambda: ScriptedProvider(*[json.dumps(_d())] * 2), generate_fn=_gen)
    q = {"q": "punishment for bribery", "territory": "punjab"}
    c.post('/v1/answers/stream', json=q)
    ev = _events(c.post('/v1/answers/stream', json=q).text)
    assert [e for e, _ in ev] == ["answer"] and ev[0][1]["cached"] is True and len(calls) == 1


def test_found_keeps_a_repealed_laws_standing_for_the_reader():
    """C4 at the first sight of the law: a not-current law is shown as the records say, never as plain law"""
    out = answers.found_out(_ctx([_ev("161", status="repealed", currency="not_current")]))
    assert out["items"][0]["status"] == "repealed" and out["items"][0]["currency"] == "not_current"


def test_a_streamed_writer_tells_its_progress_by_counts_and_records_and_the_answer_is_unchanged(monkeypatch):
    """D-399: with the writer streaming, the reader is told how far the prompt has been read and, as it writes, how
    many points and words and which of the found sections it cites (by the packet's own unit ids). No event before the
    answer carries the writer's words, and the answer is the one the unstreamed writer gives."""
    from test_writer_stream import MODEL, _server
    from nizam.generation.providers.openai_compat import OpenAICompatProvider
    _wire(monkeypatch)
    text = json.dumps(_d())

    def gen(req, provider, retrieval, on_stream=None):
        return generate(req, provider, retrieval, reader=FakeReader(), record=False, on_stream=on_stream)

    def run(stream):
        monkeypatch.setenv("NIZAM_WRITER_STREAM", "on" if stream else "off")
        answers.ANSWERS._d.clear()
        prov = OpenAICompatProvider("http://gpu-host:8000", MODEL, transport=_server(text, []))
        c = _client(lambda q, f, **kw: _ctx([_ev("161")]), lambda: prov, generate_fn=gen)
        return _events(c.post('/v1/answers/stream', json={"q": "punishment for bribery", "territory": "punjab"}).text)

    plain, streamed = run(False), run(True)
    names = [e for e, _ in streamed]
    assert names[:3] == ["scope", "found", "writing"] and names[-1] == "answer"
    assert "reading" in names and "drafting" in names and [e for e, _ in plain] == ["scope", "found", "writing", "answer"]
    assert names.index("reading") < names.index("drafting")
    drafts = [p for e, p in streamed if e == "drafting"]
    units = {i.unit_id for i in __import__("test_generation_g0")._packet().items if i.unit_id}
    for p in drafts:
        assert set(p) == {"points", "words", "sections", "current"} and set(p["sections"]) <= units
    assert drafts[-1]["points"] >= 1 and drafts[-1]["sections"]
    words = {w.strip('.,;:"').lower() for c in _d()["blocks"] for cl in c["claims"] for w in cl["text"].split()}
    for e, p in streamed[:-1]:                         # nothing before the answer holds a word the writer wrote
        if e in ("reading", "drafting"):
            assert not any(isinstance(v, str) and v.lower() in words for v in p.values())
    a, b = plain[-1][1], streamed[-1][1]
    assert a["outcome"] == b["outcome"] == "answer" and a["blocks"] == b["blocks"] and a["citations"] == b["citations"]
    w = b["trail"]["timing_ms"]["writer"]
    assert set(w) == {"reading", "drafting", "after", "first_progress"} and all(v is not None for v in w.values())
    assert "writer" not in a["trail"]["timing_ms"]
    assert b["trail"]["timing_ms"]["total"] == sum(v for k, v in b["trail"]["timing_ms"].items()
                                                   if k not in ("total", "writer"))
