"""docs/06 §8 against the released corpus: every place in forum.yaml is printed in the law today (D-477)."""
from __future__ import annotations

import os
from datetime import date

import pytest

pytestmark = pytest.mark.skipif(not os.environ.get("NIZAM_DB_TESTS", "1") == "1", reason="database tests are off")


@pytest.fixture(scope="module")
def forum():
    from nizam.domain.forum.service import Forum
    from nizam.storage.library_read import LibraryRead
    repo = LibraryRead()
    try:
        repo.open()
        with repo.transaction() as conn:
            conn.execute("SELECT 1")
    except Exception as error:                                       # noqa: BLE001
        pytest.skip(f"no database: {type(error).__name__}")
    yield Forum(repo.transaction)
    repo.close()


def test_every_place_and_step_is_printed_in_the_law_and_cited(forum):
    from nizam.domain.forum.service import steps, table
    lost = []
    for key, ss in steps().items():
        for p in (p for s in ss for p in s["at"]):
            if not forum._law.says(p["document"], p["unit"], p["words"], date.today()):
                lost.append((key, p["document"], p["unit"], "step"))
    for x in table()["troubles"]:
        for p in x["places"]:
            for u in (p, p.get("near"), p.get("also")):
                if u and not forum._law.says(p["document"], u["unit"], u["words"], date.today()):
                    got = forum._law.unit(p["document"], u["unit"], date.today())
                    lost.append((x["key"], p["document"], u["unit"], got and (got["currency"], got["printed"][:260])))
    assert not lost, "\n".join(map(str, lost))


def test_an_area_the_law_held_does_not_name_is_said_so_and_never_lent_another_areas_court(forum):
    got = forum.where("consumer", area="gb", day=date.today())
    assert got["places"] == [] and "does not name" in got["why"]
    punjab = forum.where("rent", area="punjab", day=date.today())["places"]
    assert [p["go"] for p in punjab] == ["The Rent Tribunal"] and punjab[0]["law"][0]["rests_on"]["citation"].startswith("Punjab Rented Premises Act")
    # before the Act was made there is no such tribunal (INV-5)
    assert forum.where("rent", area="punjab", day=date(2005, 1, 1))["places"] == []
