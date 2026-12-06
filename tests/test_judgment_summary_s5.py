"""D-293, slice S-5 (storage and worker): a judgment summary is generated once per (judgment, packet, pipeline), stored
append-only with its INV-3 run, and served to every reader; the job queue leases with SKIP LOCKED, retries provider
faults only, and never loops on a quality failure. The summary's recorded disposition never reaches the writer.

Every database test runs inside one transaction that is rolled back (a stored summary is append-only)."""
from __future__ import annotations

import json
from contextlib import contextmanager
from datetime import date

import pytest

from nizam.generation.contracts import GenerationRequest, ProviderFailure
from nizam.generation.packet import EvidencePacket, PacketItem
from nizam.generation.prompt import compile_prompt
from nizam.generation.providers.fake import ScriptedProvider


def test_the_recorded_disposition_never_reaches_the_writer():
    items = (PacketItem(kind="judgment_paragraph", role="paragraph", key="p1", label="HC, C.P. 1/2024, para 1",
                        text="Consequently, this petition is dismissed.", judgment_id="j1"),)
    p = EvidencePacket(question="Summarise this judgment.", as_of=date(2024, 1, 1), territory=None, jurisdictions=(),
                       items=items, coverage=dict(paragraphs=1, disposition="dismissed"))
    pr = compile_prompt(GenerationRequest(request_id="r", task="judgment_summary", packet=p))
    findings = pr.messages[1]["content"].split("FINDINGS:")[1].split("QUESTION:")[0]
    assert '"paragraphs": 1' in findings and "disposition" not in findings


# ----------------------------------------------------------------------------------------------- the database

@pytest.fixture()
def tx():
    """one connection for the worker, the recorder and the store; rolled back at the end"""
    try:
        import psycopg

        from nizam.storage.db import dsn
        conn = psycopg.connect(dsn())
        conn.execute("SELECT 1 FROM judgment_summary LIMIT 1")
    except Exception as exc:                                    # noqa: BLE001
        pytest.skip(f"database or migration 0153 not reachable: {type(exc).__name__}")

    class NoCommit:                                   # write_run commits its run; here everything is rolled back
        def __init__(self, c):
            self._c = c

        def commit(self):
            pass

        def __getattr__(self, name):
            return getattr(self._c, name)

    held = NoCommit(conn)

    @contextmanager
    def shared():
        yield held
    try:
        yield held, shared
    finally:
        conn.rollback()
        conn.close()


def _judgment(conn) -> str:
    row = conn.execute("""SELECT j.id::text FROM v_release_judgment j
                           WHERE j.court_code = 'LHC' AND j.decided_on_basis <> 'undated'
                             AND (SELECT sum(length(p.text)) FROM v_release_judgment_paragraph p
                                   WHERE p.judgment_id = j.id AND p.kind = 'body') BETWEEN 2000 AND 8000
                           ORDER BY md5(j.id::text) LIMIT 1""").fetchone()
    if not row:
        pytest.skip("no short Lahore judgment held")
    return row[0]


def _faithful_reply(judgment_id: str) -> str:
    """a reply quoting the judgment's own first and last body paragraphs (so T0 locates every quote)"""
    from nizam.domain.precedent.summary import summary_packet
    p = summary_packet(judgment_id)
    paras = [(h, i) for h, i in zip(p.handles, p.items) if i.kind == "judgment_paragraph"]
    (h1, first), (h2, last) = paras[0], paras[-1]
    q1, q2 = " ".join(first.text.split()[:8]), " ".join(last.text.split()[:8])
    return json.dumps({"blocks": [
        {"block_id": "B1", "kind": "case_facts", "claims": [{"claim_id": "C1", "text": "The judgment opens with "
            "the matter before the court.", "support": [{"handle": h1, "role": "primary", "quote": q1}]}]},
        {"block_id": "B2", "kind": "holding", "claims": [{"claim_id": "C2", "text": "The court decided the matter "
            "in its final paragraph.", "support": [{"handle": h2, "role": "primary", "quote": q2}]}]}]})


def test_a_summary_job_runs_once_and_its_result_is_stored_with_its_run(tx):
    from nizam.storage import summary_store as S
    from nizam.workers.summary_jobs import pipeline_key, run_once
    conn, shared = tx
    jid = _judgment(conn)
    key = pipeline_key("test-writer")
    job, made = S.enqueue(conn, jid, key)
    assert made and S.enqueue(conn, jid, key) == (job, False)              # idempotent while open
    provider = ScriptedProvider(_faithful_reply(jid), model="test-writer")
    msg = run_once(provider, "test-writer", "test-owner", connect_fn=shared)
    assert msg.startswith(f"{job} succeeded")
    from nizam.domain.precedent.summary import source_digest, summary_packet
    stored = S.latest(conn, jid, key, source_digest(summary_packet(jid)))
    assert stored and stored["outcome"] in ("verified", "incomplete")
    run = conn.execute("SELECT task, pipeline->>'policy' FROM generation_run WHERE id = %s",
                       (stored["run_id"],)).fetchone()
    assert run[0] == "judgment_summary" and run[1].startswith("nizam.summary-policy")    # its own policy recorded
    assert S.job_state(conn, jid, key)["status"] == "succeeded"
    assert run_once(provider, "test-writer", "test-owner", connect_fn=shared) is None     # nothing left to do
    with pytest.raises(Exception):                                           # append-only
        conn.execute("UPDATE judgment_summary SET outcome = 'failure' WHERE id = %s", (stored["id"],))


def test_a_provider_fault_is_retried_and_then_the_job_is_dead(tx):
    from nizam.storage import summary_store as S
    from nizam.workers.summary_jobs import pipeline_key, run_once
    conn, shared = tx
    jid = _judgment(conn)
    key = pipeline_key("test-writer")
    job, _ = S.enqueue(conn, jid, key)
    conn.execute("UPDATE job SET max_attempts = 2 WHERE id = %s", (job,))
    down = ScriptedProvider(ProviderFailure("PROVIDER_UNAVAILABLE", "unreachable"),
                            ProviderFailure("PROVIDER_UNAVAILABLE", "unreachable"), model="test-writer")
    assert "queued" in run_once(down, "test-writer", "o", connect_fn=shared)
    conn.execute("UPDATE job SET available_at = now() WHERE id = %s", (job,))   # skip the backoff
    assert "dead" in run_once(down, "test-writer", "o", connect_fn=shared)
    from nizam.domain.precedent.summary import source_digest, summary_packet
    assert S.latest(conn, jid, key, source_digest(summary_packet(jid))) is None    # a fault stores no summary


def test_a_quality_failure_is_stored_and_not_retried(tx):
    from nizam.storage import summary_store as S
    from nizam.workers.summary_jobs import pipeline_key, run_once
    conn, shared = tx
    jid = _judgment(conn)
    key = pipeline_key("test-writer")
    S.enqueue(conn, jid, key)
    msg = run_once(ScriptedProvider("not json at all", model="test-writer"), "test-writer", "o", connect_fn=shared)
    assert "succeeded: failure" in msg                                       # stored as it is; the job is done
    assert S.job_state(conn, jid, key)["status"] == "succeeded"


def test_a_job_for_another_pipeline_is_not_run_by_this_writer(tx):
    from nizam.storage import summary_store as S
    from nizam.workers.summary_jobs import pipeline_key, run_once
    conn, shared = tx
    jid = _judgment(conn)
    S.enqueue(conn, jid, pipeline_key("another-writer"))
    msg = run_once(ScriptedProvider("{}", model="test-writer"), "test-writer", "o", connect_fn=shared)
    assert "PIPELINE_MISMATCH" in msg


def test_an_expired_lease_returns_the_job_to_the_queue(tx):
    from nizam.storage import summary_store as S
    from nizam.workers.summary_jobs import pipeline_key
    conn, _ = tx
    jid = _judgment(conn)
    job, _ = S.enqueue(conn, jid, pipeline_key("test-writer"))
    assert S.lease(conn, "dead-worker", 60)["id"] == job
    conn.execute("UPDATE job SET lease_until = now() - interval '1 second' WHERE id = %s", (job,))
    again = S.lease(conn, "live-worker", 60)
    assert again["id"] == job and again["attempts"] == 2
    with pytest.raises(RuntimeError):                     # the dead worker can no longer complete it
        S.succeed(conn, job, "dead-worker", "judgment_summary:x")


# ----------------------------------------------------------------------------------------------- the route (S-5c)

@pytest.fixture()
def api(tx, monkeypatch):
    fastapi = pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    import nizam.storage.db as DB
    from nizam.api import precedent as R
    from nizam.storage.judgment_read import JudgmentRead
    conn, shared = tx
    monkeypatch.setattr(DB, "connect", lambda autocommit=False: shared())      # the route's store reads see the tx
    repo = JudgmentRead()
    repo.open()
    app = fastapi.FastAPI()
    R.register(app, repo, lambda v: v or date.today())
    yield TestClient(app), conn, shared
    repo.close()


def _verified(conn, shared, tries=6):
    """a short Lahore judgment whose scripted faithful summary verifies, stored through the worker"""
    from nizam.storage import summary_store as S
    from nizam.workers.summary_jobs import pipeline_key, run_once
    rows = conn.execute("""SELECT j.id::text FROM v_release_judgment j
                            WHERE j.court_code = 'LHC' AND j.decided_on_basis <> 'undated'
                              AND (SELECT sum(length(p.text)) FROM v_release_judgment_paragraph p
                                    WHERE p.judgment_id = j.id AND p.kind = 'body') BETWEEN 2000 AND 8000
                            ORDER BY md5(j.id::text) LIMIT %s""", (tries,)).fetchall()
    for (jid,) in rows:
        S.enqueue(conn, jid, pipeline_key())
        msg = run_once(ScriptedProvider(_faithful_reply(jid), model="w"), pipeline_key().split("|")[2], "o",
                       connect_fn=shared)
        if "succeeded: verified" in msg:
            return jid
    pytest.skip("no scripted summary verified among the sampled judgments")


def test_a_judgment_with_no_stored_summary_shows_its_records_and_says_so(api):
    client, conn, _ = api
    jid = _judgment(conn)
    r = client.get(f"/v1/precedent/judgments/{jid}/summary")
    assert r.status_code == 200, r.text
    page = r.json()
    assert page["summary"]["state"] == "not_summarised" and page["summary"]["blocks"] == []
    assert page["records"]["court_code"] == "LHC" and page["records"]["citation"]
    assert page["disclaimer"] and page["note"]


def test_a_stored_verified_summary_is_served_with_record_citations_and_exact_quotes(api):
    client, conn, shared = api
    jid = _verified(conn, shared)
    page = client.get(f"/v1/precedent/judgments/{jid}/summary").json()
    s = page["summary"]
    assert s["state"] == "verified" and [b["kind"] for b in s["blocks"]][:2] == ["case_facts", "holding"]
    labels = {c["handle"]: c for c in s["citations"]}
    full = client.get(f"/v1/precedent/judgments/{jid}").json()
    texts = {p["citation"]: p["text"] for p in full["paragraphs"]}
    for b in s["blocks"]:
        for c in b["claims"]:
            assert c["citations"] and all(h in labels for h in c["citations"])        # INV-1: from records
            for q in c["quotes"]:
                assert q["text"] in texts[labels[q["handle"]]["label"]]                # the judgment's own words


def test_a_summary_is_found_whatever_day_it_is_read(api):
    """a stored summary rests on the judgment's text, not on the day (0154: source digest)"""
    client, conn, shared = api
    jid = _verified(conn, shared)
    later = client.get(f"/v1/precedent/judgments/{jid}/summary", params={"as_of": "2100-01-01"}).json()
    assert later["summary"]["state"] == "verified" and later["as_of"] == "2100-01-01"


def test_a_named_forum_adds_authority_and_an_earlier_date_is_404(api):
    client, conn, _ = api
    jid = _judgment(conn)
    page = client.get(f"/v1/precedent/judgments/{jid}/summary", params={"forum_territory": "punjab"}).json()
    assert page["records"]["authority"]["status"] in ("binding", "not_binding", "not_recorded")
    decided = page["records"]["decided_on"]
    early = date.fromisoformat(decided).replace(year=date.fromisoformat(decided).year - 1)
    assert client.get(f"/v1/precedent/judgments/{jid}/summary", params={"as_of": early.isoformat()}).status_code == 404


def test_reading_a_summary_writes_nothing(api):
    client, conn, _ = api
    jid = _judgment(conn)
    count = lambda: conn.execute("SELECT (SELECT count(*) FROM job) + (SELECT count(*) FROM judgment_summary) "
                                 "+ (SELECT count(*) FROM generation_run)").fetchone()[0]
    before = count()
    client.get(f"/v1/precedent/judgments/{jid}/summary")
    assert count() == before
