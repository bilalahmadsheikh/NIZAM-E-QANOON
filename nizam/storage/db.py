"""The one place a database driver is imported (`.importlinter` contract 6).

Connection settings come from infra/.env so that the scripts, the containers and
the Python code cannot disagree about which cluster they mean.
"""
from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path

import psycopg

_ENV_LOADED = False


def _load_env() -> None:
    """Read infra/.env without adding a dependency for six key=value lines."""
    global _ENV_LOADED
    if _ENV_LOADED:
        return
    env = Path(__file__).resolve().parents[2] / "infra" / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip())
    _ENV_LOADED = True


def dsn() -> str:
    """Every connection plans each statement for its own parameters (`plan_cache_mode = force_custom_plan`, D-126).

    psycopg prepares a statement on the server after five executions, and Postgres may then reuse a generic plan.
    Under a generic plan pg_search 0.25.6's operators are not exact: the match-all title search (`&&&`) returned
    laws missing its words ('Pakistan Penal Code' put the Constitution first, so every s.302 PPC citation of a
    linker run went unresolved), or failed with 'unrecognized node type'. A custom plan is exact and repeatable,
    with or without parallel workers. Planning each statement costs well under a millisecond here."""
    _load_env()
    return (
        f"host={os.environ.get('POSTGRES_HOST', 'localhost')} "
        f"port={os.environ.get('POSTGRES_PORT', '5433')} "
        f"dbname={os.environ.get('POSTGRES_DB', 'nizam_clean')} "
        f"user={os.environ.get('POSTGRES_USER', 'nizam')} "
        f"password={os.environ.get('POSTGRES_PASSWORD', '')} "
        f"options='-c plan_cache_mode=force_custom_plan'"
    )


@contextmanager
def connect(autocommit: bool = False):
    """A connection that commits on success and rolls back on any exception."""
    conn = psycopg.connect(dsn(), autocommit=autocommit)
    try:
        yield conn
        if not autocommit:
            conn.commit()
    except Exception:
        if not autocommit:
            conn.rollback()
        raise
    finally:
        conn.close()


# What a request itself writes (the INV-3 generation record, 0151; the job queue and stored summaries, 0153-0156):
# never part of the corpus, so recording an answer does not count as the law changing.
RUN_TABLES = ("prompt_artifact", "generation_run", "provider_completion", "answer_claim", "answer_claim_evidence",
              "verification_result", "job", "judgment_summary",
              "situation_label")   # D-391: the judge's remembered labels are written by answers, not the corpus


def corpus_write_counter(connect_fn=connect) -> int:
    """How many rows have been inserted, updated or deleted in every table but RUN_TABLES since the statistics began
    (pg_stat_user_tables, materialised views included). It only grows, so any release, replay, relink or refresh
    gives a new value. A reply cache keys on it (docs/05 §9.1, docs/07 §13.2): a reply built on the corpus before a
    change is never served after it. A statistics reset also gives a new value, which only costs a cache miss."""
    with connect_fn() as conn, conn.cursor() as cur:
        cur.execute("""SELECT coalesce(sum(n_tup_ins + n_tup_upd + n_tup_del), 0)::bigint
                         FROM pg_stat_user_tables WHERE relname <> ALL(%s)""", (list(RUN_TABLES),))
        return int(cur.fetchone()[0])
