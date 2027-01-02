"""D-464: the sections the project's own papers rest on still read, in the released corpus, as they read when the papers were written."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "papers"))


def test_every_section_reads_as_the_papers_say():
    psycopg = pytest.importorskip("psycopg")
    import build as papers_build
    from nizam.storage.db import connect
    try:
        opened = connect()
        conn = opened.__enter__()
    except psycopg.OperationalError as err:
        pytest.skip(f"no database: {err}")
    try:
        assert papers_build.law_problems(conn, [(p["id"], *row) for p in papers_build.papers() for row in p["law"]]) == []
    finally:
        opened.__exit__(None, None, None)
