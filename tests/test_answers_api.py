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


@pytest.fixture(autouse=True)
def _fresh_cache(monkeypatch):
    answers.ANSWERS._d.clear()           # each test starts with no remembered answer
    monkeypatch.setattr(answers, "corpus_version", lambda: 1)       # no database here: one fixed corpus
    yield
    answers.ANSWERS._d.clear()


def _client(retrieve_fn, writer_fn, generate_fn=None, calls=None, precedent_fn=None):
    app = FastAPI()
    answers.register(app, lambda d: d or DAY, retrieve_fn=retrieve_fn, writer_fn=writer_fn, generate_fn=generate_fn,
                     precedent_fn=precedent_fn or (lambda *a: ((), (), {"outcome": "off"})), cards_fn=lambda ids, day: {},
                     relations_fn=lambda ids, day: [])
    return TestClient(app)


def test_without_a_writer_the_route_refuses_and_does_not_search():
    asked = []
    c = _client(lambda q, f, **kw: asked.append(q), lambda: None)
    r = c.post('/v1/answers', json={"q": "punishment for bribery"})
    assert r.status_code == 503 and r.json()["detail"]["code"] == "WRITER_UNAVAILABLE" and not asked


def test_an_abstention_is_returned_and_never_reaches_the_writer():
    wrote = []
    abst = Abstention("INSUFFICIENT_EVIDENCE", "Nothing held answers this.", suggestions=("Name the law",),
                      gate={"decision": "abstain"})
    c = _client(lambda q, f, **kw: abst, lambda: ScriptedProvider("{}"), generate_fn=lambda *a, **k: wrote.append(a))
    body = c.post('/v1/answers', json={"q": "what is the speed limit on the moon"}).json()
    assert body["outcome"] == "abstained" and body["code"] == "INSUFFICIENT_EVIDENCE"
    assert body["reason"] == "Nothing held answers this." and body["suggestions"] == ["Name the law"]
    assert body["nearest"] == [] and not wrote


@pytest.mark.parametrize("code,linked", [("INSUFFICIENT_EVIDENCE", True), ("CORPUS_GAP", False)])
def test_a_declined_question_still_links_the_pages_it_is_plainly_about(code, linked):
    """D-490: declined, a worker is still told where to go and how long there is; another country's law links nothing"""
    abst = Abstention(code, "Nothing held answers this.", suggestions=(), gate={"decision": "abstain"})
    c = _client(lambda q, f, **kw: abst, lambda: ScriptedProvider("{}"))
    body = c.post('/v1/answers', json={"q": "My employer has not paid my salary for three months"}).json()
    got = [[x["key"] for x in body.get(k, [])] for k in ("time_limits", "where_to_go")]
    assert body["outcome"] == "abstained" and got == ([["wages"], ["wages"]] if linked else [[], []])


def test_what_happens_after_an_fir_is_declined_and_linked_to_the_whole_course():
    """D-495: no one section answers it, so the search declines; the page that goes through the Chapter is offered"""
    abst = Abstention("INSUFFICIENT_EVIDENCE", "Nothing held answers this.", suggestions=(), gate={"decision": "abstain"})
    c = _client(lambda q, f, **kw: abst, lambda: ScriptedProvider("{}"))
    body = c.post('/v1/answers', json={"q": "What happens after an FIR is registered?"}).json()
    assert body["outcome"] == "abstained" and [x["key"] for x in body["courses"]] == ["criminal"]


def test_a_passing_context_is_written_checked_and_returned_with_record_citations(monkeypatch):
    packet = _packet()
    monkeypatch.setattr("nizam.generation.packet.from_grounding", lambda ctx, **kw: packet)
    monkeypatch.setattr("nizam.generation.record.retrieval_of", lambda ctx: {"gate": {}})
    seen = {}

    def gen(req, provider, retrieval):
        seen["req"] = req
        return generate(req, provider, retrieval, reader=FakeReader(), record=False)

    c = _client(lambda q, f, **kw: object(), lambda: ScriptedProvider(json.dumps(_d())), generate_fn=gen)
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
    monkeypatch.setattr("nizam.generation.packet.from_grounding", lambda ctx, **kw: _packet())
    monkeypatch.setattr("nizam.generation.record.retrieval_of", lambda ctx: {"gate": {}})
    gen = lambda req, provider, retrieval: generate(req, provider, retrieval, reader=FakeReader(), record=False)  # noqa: E731
    c = _client(lambda q, f, **kw: object(), lambda: ScriptedProvider("not json at all"), generate_fn=gen)
    body = c.post('/v1/answers', json={"q": "punishment for bribery"}).json()
    assert body["outcome"] == "failed" and "blocks" not in body and body["code"]


def test_a_repeated_question_is_answered_from_the_cache_without_searching_or_writing(monkeypatch):
    """D-336: same question, date, place, language and reading level -> the remembered answer, marked cached; a
    different place is a different question"""
    monkeypatch.setattr("nizam.generation.packet.from_grounding", lambda ctx, **kw: _packet())
    monkeypatch.setattr("nizam.generation.record.retrieval_of", lambda ctx: {"gate": {}})
    calls = []

    def retrieve(q, f, **kw):
        calls.append(q)
        return object()

    gen = lambda req, provider, retrieval: generate(req, provider, retrieval, reader=FakeReader(), record=False)  # noqa: E731
    c = _client(retrieve, lambda: ScriptedProvider(*[json.dumps(_d())] * 3), generate_fn=gen)
    first = c.post('/v1/answers', json={"q": "Punishment for  bribery", "territory": "punjab"}).json()
    again = c.post('/v1/answers', json={"q": "punishment for bribery", "territory": "punjab"}).json()
    assert first["outcome"] == "answer" and "cached" not in first
    assert again["cached"] is True and again["blocks"] == first["blocks"] and len(calls) == 1
    other = c.post('/v1/answers', json={"q": "punishment for bribery", "territory": "sindh"}).json()
    assert "cached" not in other and len(calls) == 2


def test_a_failed_reply_is_never_cached(monkeypatch):
    monkeypatch.setattr("nizam.generation.packet.from_grounding", lambda ctx, **kw: _packet())
    monkeypatch.setattr("nizam.generation.record.retrieval_of", lambda ctx: {"gate": {}})
    gen = lambda req, provider, retrieval: generate(req, provider, retrieval, reader=FakeReader(), record=False)  # noqa: E731
    c = _client(lambda q, f, **kw: object(), lambda: ScriptedProvider("not json", "not json"), generate_fn=gen)
    assert c.post('/v1/answers', json={"q": "punishment for bribery"}).json()["outcome"] == "failed"
    assert "cached" not in c.post('/v1/answers', json={"q": "punishment for bribery"}).json()


def test_with_no_area_the_province_veto_steps_aside_and_with_an_area_it_stays():
    """D-337: no territory -> the law of every area found (territory_check=False), the scope says so; a chosen area
    keeps the gate exactly as it was. The calibrated threshold is the gate's either way (INV-2)."""
    seen = []
    abst = Abstention("INSUFFICIENT_EVIDENCE", "Nothing held answers this.", gate={"decision": "abstain"})

    def retrieve(q, f, **kw):
        seen.append(kw)
        return abst

    c = _client(retrieve, lambda: ScriptedProvider("{}"))
    body = c.post('/v1/answers', json={"q": "can my landlord evict me"}).json()
    assert seen[-1] == {"territory_check": False} and body["scope"]["all_areas"] is True
    body = c.post('/v1/answers', json={"q": "can my landlord evict me", "territory": "punjab"}).json()
    assert seen[-1] == {} and body["scope"]["all_areas"] is False


def _writing_client(monkeypatch, replies=3, degraded=None):
    monkeypatch.setattr("nizam.generation.packet.from_grounding", lambda ctx, **kw: _packet())
    monkeypatch.setattr("nizam.generation.record.retrieval_of", lambda ctx: {"gate": {}})
    calls = []

    class Ctx:
        pass

    def retrieve(q, f, **kw):
        calls.append(q)
        ctx = Ctx()
        ctx.degraded = degraded
        return ctx

    gen = lambda req, provider, retrieval: generate(req, provider, retrieval, reader=FakeReader(), record=False)  # noqa: E731
    return _client(retrieve, lambda: ScriptedProvider(*[json.dumps(_d())] * replies), generate_fn=gen), calls


def test_a_corpus_change_is_never_answered_from_before_it(monkeypatch):
    """docs/05 §9.1: the key carries the corpus version, so after a release the same question is asked afresh"""
    c, calls = _writing_client(monkeypatch)
    q = {"q": "punishment for bribery", "territory": "punjab"}
    assert "cached" not in c.post('/v1/answers', json=q).json()
    assert c.post('/v1/answers', json=q).json()["cached"] is True and len(calls) == 1
    monkeypatch.setattr(answers, "corpus_version", lambda: 2)                     # a release, a replay, a relink
    assert "cached" not in c.post('/v1/answers', json=q).json() and len(calls) == 2


def test_when_the_corpus_version_cannot_be_read_nothing_is_cached(monkeypatch):
    monkeypatch.setattr(answers, "corpus_version", lambda: None)
    c, calls = _writing_client(monkeypatch)
    q = {"q": "punishment for bribery", "territory": "punjab"}
    for _ in range(2):
        assert c.post('/v1/answers', json=q).json()["outcome"] == "answer"
    assert len(calls) == 2 and not answers.ANSWERS._d


def test_a_degraded_retrieval_is_refused_as_models_down(monkeypatch):
    """D-364 (owner, 15 Dec 2026): made while a GPU model was down, the retrieval is not answered from at all: 503
    MODELS_UNAVAILABLE, nothing written, nothing cached (`calls` counts retrievals)"""
    c, calls = _writing_client(monkeypatch, degraded="unreranked")
    q = {"q": "punishment for bribery", "territory": "punjab"}
    r = c.post('/v1/answers', json=q)
    assert r.status_code == 503
    d = r.json()["detail"]
    assert d["code"] == "MODELS_UNAVAILABLE" and d["which"] == "search" and "Nothing else is used" in d["message"]
    assert len(calls) == 1 and not answers.ANSWERS._d
    assert c.post('/v1/answers', json=q).status_code == 503 and len(calls) == 2    # asked afresh, never cached


def test_the_key_carries_the_corpus_and_pipeline_versions():
    key = answers.serving_key("q", DAY, "punjab")
    assert ("corpus", 1) in key and key[-1][0] == "pipeline" and len(key[-1][1]) == 16
    assert answers.pipeline_version() == answers.pipeline_version()               # computed once per process


def test_what_a_request_writes_is_not_counted_as_the_corpus_changing():
    """every table the request path inserts into (the INV-3 record, the job queue, stored summaries, the judge's
    remembered labels) is excluded from the corpus write counter, or recording an answer would empty the cache
    (D-391: a new label row did, live, until situation_label joined RUN_TABLES)"""
    import re
    from pathlib import Path
    from nizam.storage.db import RUN_TABLES
    root = Path(answers.__file__).resolve().parents[1] / "storage"
    written = set()
    for f in ("generation_record.py", "summary_store.py", "situation_label.py"):
        written |= set(re.findall(r"(?:INSERT INTO|UPDATE)\s+([a-z_]+)", (root / f).read_text(encoding="utf-8")))
    assert written and written <= set(RUN_TABLES), written - set(RUN_TABLES)


def test_a_cited_section_gone_in_one_area_says_so_and_a_read_that_fails_changes_nothing():
    """D-496: with no area chosen, a section KP has dropped is still quoted, with the area and the Act that dropped it"""
    note = dict(territory="kp", law="The KP Act, 2020", law_id="l", provision_id="p")
    out = {"citations": {"S1": dict(kind="provision", unit_id="u1"), "S2": dict(kind="provision", unit_id="u2"),
                         "J1": dict(kind="judgment_paragraph", unit_id=None)}}
    asked = []
    answers.attach_area_changes(out, "2027-01-02", None, lambda ids, day, area: asked.append((ids, area)) or {
        "u1": {"withdrawn_in": [note], "changed_in": []}})
    assert asked == [(["u1", "u2"], None)]
    assert out["citations"]["S1"]["withdrawn_in"] == [note] and "changed_in" not in out["citations"]["S1"] and "withdrawn_in" not in out["citations"]["S2"]

    def down(*_):
        raise OSError("no database")
    plain = {"citations": {"S1": dict(kind="provision", unit_id="u1")}}
    answers.attach_area_changes(plain, "2027-01-02", None, down)
    assert "withdrawn_in" not in plain["citations"]["S1"]
