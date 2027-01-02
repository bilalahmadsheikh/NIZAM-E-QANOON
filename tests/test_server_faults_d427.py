"""D-427 / D-428: the faults of the 27 Dec check. The models being off is said in seconds; a law's standing is the one of
the date asked; saved questions go after 30 days and nothing newer can; the API's login can read the law and never write
it; one request, one line in the log, and no body in it."""
from __future__ import annotations

import datetime as dt
import json
import threading
import time
import uuid

import pytest

from nizam.inference import liveness
from nizam.storage import retention
from nizam.storage.standing import standing_at


# ---- the models being off is said in seconds ----------------------------------------------------------------------

@pytest.fixture()
def server(monkeypatch):
    liveness._STATE.clear()
    monkeypatch.setenv("NIZAM_GPU_ENCODER_URL", "http://127.0.0.1:9")
    monkeypatch.setenv("NIZAM_WRITER_URL", "http://127.0.0.1:9")
    monkeypatch.setenv("NIZAM_MODELS_CHECK_S", "1.5")
    yield
    liveness._STATE.clear()


def test_a_server_that_never_replies_is_down_within_the_limit(server):
    hang = threading.Event()
    t0 = time.monotonic()
    why = liveness.down("writer", get=lambda *a: hang.wait(30))
    assert "no reply within" in why and time.monotonic() - t0 < 2.5
    hang.set()


def test_one_stalled_check_does_not_read_as_down(server, monkeypatch):
    monkeypatch.setattr(liveness, "HEDGE_S", 0.1)
    calls = []

    def get(url, token, limit):
        calls.append(url)
        if len(calls) == 1:
            time.sleep(1.2)                               # the first request stalls in the tunnel; the second answers
    assert liveness.down("search", get=get) is None and len(calls) == 2


def test_down_is_remembered_briefly_and_up_for_longer(server):
    n = []

    def refuse(*a):
        n.append(1)
        raise ConnectionRefusedError("nothing there")
    assert "ConnectionRefused" in liveness.down("writer", get=refuse)
    first = len(n)
    liveness.down("writer", get=refuse)
    assert len(n) == first                                # remembered
    liveness._STATE["writer"] = (time.monotonic() - liveness.DOWN_FOR_S - 1, "old")
    assert liveness.down("writer", get=lambda *a: None) is None      # back: used at the next question


def test_no_url_is_down_without_asking(server, monkeypatch):
    monkeypatch.delenv("NIZAM_WRITER_URL")
    assert liveness.down("writer", get=lambda *a: pytest.fail("asked")) == "not configured on this host"


def test_answers_say_the_models_are_down_before_searching(server, monkeypatch):
    pytest.importorskip("fastapi")
    from nizam.api import answers
    monkeypatch.setenv("NIZAM_DENSE_PROFILE", "gpu")
    with pytest.raises(answers.ModelsDown) as e:
        answers.models_check(("search", "writer"))
    assert e.value.which == "search"
    monkeypatch.setenv("NIZAM_DENSE_PROFILE", "cpu")      # the laptop's own models have no server to ask
    answers.models_check(("search",))


# ---- a law's standing is the one of the date asked ----------------------------------------------------------------

D = dt.date


def test_a_law_not_yet_made_is_never_in_force():
    con = dict(currency="current", reason="owner_presumption_in_force", year=1973, enacted_on="1973-04-12",
               commenced_on="1973-08-14")
    assert standing_at(D(1950, 1, 1), **con) == ("not_yet", "not_yet_made")
    assert standing_at(D(1973, 6, 1), **con) == ("not_yet", "not_yet_commenced")
    assert standing_at(D(2026, 12, 28), **con) == ("current", "owner_presumption_in_force")


def test_a_year_that_disagrees_with_the_date_never_hides_a_law():
    # enacted in December 1964 by its date, catalogued under 1965: on 31 Dec 1964 it is not called "not yet made"
    assert standing_at(D(1964, 12, 31), currency="current", reason="repealed", year=1965, enacted_on="1964-12-20")[0] \
        == "current"


def test_a_law_repealed_later_was_in_force_then_and_an_undated_repeal_says_nothing():
    r = dict(currency="not_current", reason="repealed", year=1979, repealed_on="2002-07-01")
    assert standing_at(D(1990, 1, 1), **r) == ("current", "in_force_then")
    assert standing_at(D(2002, 7, 1), **r) == ("not_current", "repealed")
    u = dict(currency="not_current", reason="repealed_date_not_established", year=1950, not_current_from="1980-01-01")
    assert standing_at(D(1960, 1, 1), **u) == ("not_current", "repealed_date_not_established")


def test_a_law_with_no_record_stays_without_one():
    assert standing_at(D(1950, 1, 1), currency=None, reason=None, year=1973) == (None, None)


# ---- the request log ----------------------------------------------------------------------------------------------

def test_one_line_per_request_with_no_body_and_no_full_address(tmp_path):
    pytest.importorskip("fastapi")
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from nizam.api.request_log import FILE, RequestLog, masked, summary
    app = FastAPI()
    app.add_middleware(RequestLog, directory=tmp_path)

    @app.post("/v1/answers")
    def ask(body: dict):
        return {"ok": True}

    @app.get("/v1/law/{x}")
    def law(x: str):
        return {"x": x}

    with TestClient(app) as c:
        r = c.post("/v1/answers", json={"q": "my husband beats me"})
        assert len(r.headers["x-request-id"]) == 16
        c.get("/v1/law/7?q=bail")
        c.get("/v1/limitation/cases?q=my+brother+took+the+house")      # D-469: what happened to a person is not kept
    text = (tmp_path / FILE).read_text(encoding="utf-8")
    assert "husband" not in text and "brother" not in text
    a, b = [json.loads(x) for x in text.splitlines()][:2]
    assert a["status"] == 200 and a["id"] == r.headers["x-request-id"]
    assert b["route"] == "/v1/law/{x}" and b["query"] == "q=bail"
    assert masked("203.0.113.7") == "203.0.113.x" and masked("2001:db8:1:2::9") == "2001:db8:1::x"
    assert {s["route"] for s in summary(text.splitlines())} == {"POST /v1/answers", "GET /v1/law/{x}",
                                                                 "GET /v1/limitation/cases"}


# ---- saved questions and the API's login (needs the database) -------------------------------------------------------

@pytest.fixture()
def conn():
    psycopg = pytest.importorskip("psycopg")
    from nizam.storage.db import dsn
    try:
        c = psycopg.connect(dsn(), connect_timeout=3)
        if not c.execute("SELECT to_regprocedure('erase_old_questions(int)') IS NOT NULL").fetchone()[0]:
            c.close()
            pytest.skip("migration 0163 is not applied")
    except psycopg.OperationalError as exc:
        pytest.skip(f"no database: {type(exc).__name__}")
    yield c
    c.rollback()                                          # nothing a test writes or deletes is kept
    c.close()


def _run(conn, days_old: int, task: str = "legal_answer") -> str:
    sha = uuid.uuid4().hex * 2
    when = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days_old)
    conn.execute("""INSERT INTO prompt_artifact (sha256, policy_version, schema_version, messages, json_schema, created_at)
                    VALUES (%s, 'test', 'test', '[]', '{}', %s)""", (sha, when))
    rid = f"test:{uuid.uuid4().hex}"
    run = conn.execute("""INSERT INTO generation_run (request_id, task, language, reading_level, question, as_of,
                              packet_digest, packet, retrieval, prompt_sha256, outcome, pipeline, record_sha256,
                              created_at)
                          VALUES (%s, %s, 'en', 'plain', 'a test question', '2026-12-28', %s, '{}', '{}', %s, 'draft',
                                  '{}', %s, %s) RETURNING id""", (rid, task, sha, sha, sha, when)).fetchone()[0]
    conn.execute("""INSERT INTO answer_claim (run_id, claim_id, block_id, block_kind, ordinal, text, epistemic, status)
                    VALUES (%s, 'c1', 'b1', 'rule', 1, 'x', 'stated', 'rendered')""", (run,))
    conn.execute("""INSERT INTO answer_claim_evidence (run_id, claim_id, ordinal, handle, role, kind, node_id)
                    VALUES (%s, 'c1', 1, 'E1', 'support', 'provision', gen_random_uuid())""", (run,))
    return rid


def test_only_questions_past_thirty_days_are_deleted_and_summaries_never(conn):
    old, new, summ = _run(conn, 31), _run(conn, 29), _run(conn, 400, task="judgment_summary")
    runs, prompts = conn.execute("SELECT runs, prompts FROM erase_old_questions(30)").fetchone()
    assert runs >= 1 and prompts >= 1
    left = {r[0] for r in conn.execute("SELECT request_id FROM generation_run WHERE request_id = ANY(%s)",
                                       ([old, new, summ],))}
    assert left == {new, summ}
    assert conn.execute("SELECT runs FROM question_erasure ORDER BY id DESC LIMIT 1").fetchone()[0] == runs


def test_nothing_younger_than_thirty_days_can_be_deleted_by_the_function(conn):
    import psycopg
    with pytest.raises(psycopg.errors.RaiseException, match="at least 30 days"):
        conn.execute("SELECT * FROM erase_old_questions(1)")


def test_the_record_stays_append_only_after_an_erasure_in_the_same_transaction(conn):
    import psycopg
    _run(conn, 31)
    new = _run(conn, 1)
    conn.execute("SELECT * FROM erase_old_questions(30)")
    with pytest.raises(psycopg.errors.RaiseException, match="append-only"):
        conn.execute("DELETE FROM generation_run WHERE request_id = %s", (new,))


def test_the_api_login_reads_the_law_adds_a_record_and_changes_nothing(conn):
    import psycopg
    conn.execute("SELECT set_config('nzq.as_of', '2026-12-28', true), set_config('nzq.territory', '', true)")
    conn.execute("SET LOCAL ROLE nizam_api")
    assert conn.execute("SELECT count(*) FROM (SELECT 1 FROM operative_provision LIMIT 1) x").fetchone()[0] == 1
    _run(conn, 1)                                         # an answer's record can be added
    for sql in ("UPDATE instrument SET short_title = short_title WHERE false",
                "DELETE FROM provision WHERE false",
                "UPDATE generation_run SET question = '' WHERE false",
                "DELETE FROM generation_run WHERE false",
                "CREATE TABLE public.x_api (a int)",
                "SELECT 1 FROM job LIMIT 1"):
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            with conn.transaction():
                conn.execute(sql)


def test_the_eraser_survives_a_failure_and_stops_when_told():
    stop, n = threading.Event(), []

    def erase():
        n.append(1)
        if len(n) == 1:
            raise OSError("database away")
        stop.set()
        return dict(runs=0, prompts=0)
    retention.keep_erasing(stop, erase=erase, first_s=0.01, every_s=0.01)
    assert len(n) == 2


def test_the_days_setting_can_lengthen_but_never_shorten(monkeypatch):
    monkeypatch.setenv("NIZAM_QUESTION_DAYS", "7")
    assert retention.days() == 30
    monkeypatch.setenv("NIZAM_QUESTION_DAYS", "45")
    assert retention.days() == 45
