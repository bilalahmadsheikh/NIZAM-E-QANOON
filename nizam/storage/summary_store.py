"""Stored judgment summaries and the job queue (0153; docs/07 §11; D-293). SQL only; the worker is
nizam/workers/summary_jobs.py and the reader of a summary is nizam/domain/precedent/summary.py.

    enqueue(conn, judgment_id, pipeline_key)       -> (job id, created?)   idempotent per open (kind, input digest)
    lease(conn, owner, seconds)                    -> job row | None       FOR UPDATE SKIP LOCKED; expired leases first
    heartbeat / succeed / fail                                             the job's terminal states, typed
    store(conn, ...)                               -> summary id           append-only (judgment_summary)
    latest(conn, judgment_id, pipeline_key, source_digest) -> row | None   what a reader is served
"""
from __future__ import annotations

import hashlib
import json

from psycopg.rows import dict_row

KIND = "judgment_summary"


def input_digest(judgment_id: str, pipeline_key: str) -> str:
    """a summary job's input: the judgment and the pipeline (the packet is rebuilt by the worker, and its digest is
    recorded with the result, so a judgment re-read since gets a new summary)"""
    return hashlib.sha256(f"{KIND}|{judgment_id}|{pipeline_key}".encode("utf-8")).hexdigest()


def enqueue(conn, judgment_id: str, pipeline_key: str, priority: int = 0) -> tuple[str, bool]:
    digest = input_digest(judgment_id, pipeline_key)
    row = _q(conn, """INSERT INTO job (kind, scope_json, input_digest, priority)
                          VALUES (%s, %s::jsonb, %s, %s)
                          ON CONFLICT (kind, input_digest) WHERE status IN ('queued', 'leased') DO NOTHING
                          RETURNING id::text""",
                       (KIND, json.dumps(dict(judgment_id=str(judgment_id), pipeline_key=pipeline_key)), digest,
                        priority)).fetchone()
    if row:
        return _first(row), True
    open_ = _q(conn, """SELECT id::text FROM job WHERE kind = %s AND input_digest = %s
                             AND status IN ('queued', 'leased')""", (KIND, digest)).fetchone()
    return _first(open_), False


def lease(conn, owner: str, seconds: int = 900):
    """the next ready job, leased to `owner`. A lease that expired (its worker died) is returned to the queue first;
    one whose attempts are spent is closed as dead (PROVIDER_LEASE_EXPIRED), never retried for ever."""
    _q(conn, """UPDATE job SET status = 'dead', lease_owner = NULL, lease_until = NULL, finished_at = now(),
                                   error_code = 'LEASE_EXPIRED'
                     WHERE status = 'leased' AND lease_until < now() AND attempts >= max_attempts""")
    _q(conn, """UPDATE job SET status = 'queued', lease_owner = NULL, lease_until = NULL
                     WHERE status = 'leased' AND lease_until < now()""")
    return _q(conn, """
        UPDATE job SET status = 'leased', lease_owner = %s, lease_until = now() + make_interval(secs => %s),
                       heartbeat_at = now(), attempts = attempts + 1
         WHERE id = (SELECT id FROM job WHERE status = 'queued' AND available_at <= now()
                      ORDER BY priority DESC, available_at, id FOR UPDATE SKIP LOCKED LIMIT 1)
        RETURNING id::text, kind, scope_json, input_digest, attempts, max_attempts""", (owner, seconds)).fetchone()


def heartbeat(conn, job_id: str, owner: str, seconds: int = 900) -> bool:
    r = _q(conn, """UPDATE job SET heartbeat_at = now(), lease_until = now() + make_interval(secs => %s)
                         WHERE id = %s AND status = 'leased' AND lease_owner = %s RETURNING id""",
                     (seconds, job_id, owner)).fetchone()
    return r is not None


def succeed(conn, job_id: str, owner: str, result_ref: str) -> None:
    _close(conn, job_id, owner, "succeeded", result_ref=result_ref)


def fail(conn, job_id: str, owner: str, code: str, retry_after_s: int | None = None) -> str:
    """a provider fault with attempts left goes back to the queue after retry_after_s; otherwise the job is closed:
    'failed' for a refusal no retry can change (the judgment is too long, not released), 'dead' when retries ran out"""
    row = _q(conn, "SELECT attempts, max_attempts FROM job WHERE id = %s", (job_id,)).fetchone()
    attempts, max_attempts = (row["attempts"], row["max_attempts"]) if isinstance(row, dict) else row
    if retry_after_s is not None and attempts < max_attempts:
        _q(conn, """UPDATE job SET status = 'queued', lease_owner = NULL, lease_until = NULL, error_code = %s,
                                       available_at = now() + make_interval(secs => %s)
                         WHERE id = %s AND lease_owner = %s""", (code, retry_after_s, job_id, owner))
        return "queued"
    status = "dead" if retry_after_s is not None else "failed"
    _close(conn, job_id, owner, status, error_code=code)
    return status


def _close(conn, job_id, owner, status, result_ref=None, error_code=None):
    r = _q(conn, """UPDATE job SET status = %s, result_ref = %s, error_code = %s, finished_at = now(),
                                       lease_owner = NULL, lease_until = NULL
                         WHERE id = %s AND status = 'leased' AND lease_owner = %s RETURNING id""",
                     (status, result_ref, error_code, job_id, owner)).fetchone()
    if r is None:
        raise RuntimeError(f"job {job_id} is not leased to {owner}: its lease expired and it may run again")


def store(conn, *, judgment_id: str, decided_on, pipeline_key: str, packet_digest: str, source_digest: str, run_id: str,
          job_id: str | None, outcome: str, blocks=None, citations=None, dropped=(), reasons=(),
          failure_code: str | None = None, section_runs=()) -> str:
    row = _q(conn, """INSERT INTO judgment_summary (judgment_id, decided_on, pipeline_key, packet_digest, source_digest,
                                 run_id, job_id, outcome, blocks, citations, dropped, reasons, failure_code, section_runs)
                          VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s::jsonb, %s::jsonb, %s::jsonb, %s,
                                  %s::uuid[])
                          RETURNING id::text""",
                       (judgment_id, decided_on, pipeline_key, packet_digest, source_digest, run_id, job_id, outcome,
                        None if blocks is None else json.dumps(blocks, ensure_ascii=False, default=str),
                        None if citations is None else json.dumps(citations, ensure_ascii=False, default=str),
                        json.dumps(list(dropped), default=str), json.dumps(list(reasons), default=str),
                        failure_code, list(section_runs))).fetchone()
    return _first(row)


def latest(conn, judgment_id: str, pipeline_key: str, source_digest: str):
    """the newest stored outcome for exactly this judgment text and pipeline (0154: by source digest), or None"""
    return _q(conn, """SELECT id::text, outcome, blocks, citations, dropped, reasons, failure_code, run_id::text,
                                  created_at
                             FROM judgment_summary
                            WHERE judgment_id = %s AND pipeline_key = %s AND source_digest = %s
                            ORDER BY created_at DESC LIMIT 1""", (judgment_id, pipeline_key, source_digest)).fetchone()


def job_state(conn, judgment_id: str, pipeline_key: str):
    """the newest job for this judgment and pipeline (queued, leased or closed), or None"""
    return _q(conn, """SELECT id::text, status, attempts, error_code, created_at, finished_at FROM job
                            WHERE kind = %s AND input_digest = %s ORDER BY created_at DESC LIMIT 1""",
                        (KIND, input_digest(judgment_id, pipeline_key))).fetchone()


def _q(conn, sql, params=()):
    """every statement here reads rows by name, whatever the connection's row factory"""
    cur = conn.cursor(row_factory=dict_row)
    cur.execute(sql, params)
    return cur


def _first(row):
    if row is None:
        return None
    return next(iter(row.values())) if isinstance(row, dict) else row[0]
