"""docs/06 §10 against the released corpus: every stage in course.yaml is printed in the law today (D-495)."""
from __future__ import annotations

import os
from datetime import date

import pytest

pytestmark = pytest.mark.skipif(not os.environ.get("NIZAM_DB_TESTS", "1") == "1", reason="database tests are off")


@pytest.fixture(scope="module")
def course():
    from nizam.domain.course.service import Course
    from nizam.storage.library_read import LibraryRead
    repo = LibraryRead()
    try:
        repo.open()
        with repo.transaction() as conn:
            conn.execute("SELECT 1")
    except Exception as error:                                       # noqa: BLE001
        pytest.skip(f"no database: {type(error).__name__}")
    yield Course(repo.transaction)
    repo.close()


def test_every_stage_is_printed_in_the_law_and_cited(course):
    from nizam.domain.course.service import table
    lost = []
    for key, c in table().items():
        for p in (p for part in c["parts"] for s in part["steps"] for p in s["at"]):
            if not course._law.says(p["document"], p["unit"], p["words"], date.today()):
                got = course._law.unit(p["document"], p["unit"], date.today())
                lost.append((key, p["document"], p["unit"], got and (got["currency"], got["printed"][:600])))
    assert not lost, "\n".join(map(str, lost))


def test_an_older_date_is_read_in_the_law_of_that_date(course):
    # KP took the second appeal out in December 2020: a year before, its Act says nothing of it
    now = [s["say"] for p in course.course("civil", area="kp", day=date.today())["parts"] for s in p["steps"]]
    then = [s["say"] for p in course.course("civil", area="kp", day=date(2019, 6, 1))["parts"] for s in p["steps"]]
    assert any("no second appeal" in s for s in now) and not any("no second appeal" in s for s in then)
