"""D-356 (A2, A3): JudgmentRead.cards on the released corpus. Every field is a record; an undated judgment never
shows a decision date; withheld names stay withheld; a judgment decided after the answer's date has no card."""
from __future__ import annotations

from datetime import date, timedelta

import pytest

from nizam.storage.judgment_read import JudgmentRead

DAY = date(2026, 12, 14)


@pytest.fixture(scope="module")
def repo():
    r = JudgmentRead()
    try:
        r.open()
        with r.transaction() as c:
            c.execute("SELECT 1")
    except Exception as exc:                                    # noqa: BLE001
        pytest.skip(f"corpus not reachable: {type(exc).__name__}")
    yield r
    r.close()


def _one(repo, sql):
    with repo.transaction() as c:
        row = c.execute(sql).fetchone()
    if not row:
        pytest.skip("no such judgment in this corpus")
    return row


def test_a_reported_judgment_shows_its_report_and_the_law_it_cites(repo):
    row = _one(repo, """SELECT r.judgment_id AS id FROM reporter_citation r
                          JOIN v_release_judgment j ON j.id = r.judgment_id
                         WHERE EXISTS (SELECT 1 FROM judgment_statute_reference s
                                        WHERE s.judgment_id = r.judgment_id AND s.resolution = 'resolved')
                         LIMIT 1""")
    card = repo.cards([row["id"]], DAY)[str(row["id"])]
    assert card["reported_as"] and card["court"] and card["case"]
    assert card["citation"].startswith(card["court"])
    assert card["cites_provisions"] and all(p["citation"] and p["status_now"] for p in card["cites_provisions"])


def test_an_undated_judgment_shows_its_bounds_never_a_date(repo):
    row = _one(repo, "SELECT id FROM v_release_judgment WHERE decided_on_basis = 'undated' LIMIT 1")
    card = repo.cards([row["id"]], DAY)[str(row["id"])]
    assert card["undated"] is True and card["decided_on"] is None and card["decided_no_later_than"]
    assert "date of decision not printed" in card["citation"]


def test_withheld_names_stay_withheld(repo):
    row = _one(repo, """SELECT d.judgment_id AS id, d.parties_display FROM judgment_display d
                          JOIN v_release_judgment j ON j.id = d.judgment_id WHERE d.redacted LIMIT 1""")
    card = repo.cards([row["id"]], DAY)[str(row["id"])]
    assert card["names_withheld"] is True and card["parties"] == row["parties_display"]
    assert "names" not in card                                  # the internal list is never returned


def test_a_judgment_decided_after_the_answers_date_has_no_card(repo):
    row = _one(repo, "SELECT id, decided_on FROM v_release_judgment WHERE decided_on_basis <> 'undated' LIMIT 1")
    assert repo.cards([row["id"]], row["decided_on"] - timedelta(days=1)) == {}
    assert str(row["id"]) in repo.cards([row["id"]], row["decided_on"])


def test_a_recorded_treatment_between_two_cited_judgments_is_shown_as_machine_read(repo):
    """D-360 (B4): case_treatment between the answer's own judgments, positive or neutral ones labelled unverified"""
    row = _one(repo, """SELECT t.judgment_id::text AS citing, t.dst_judgment_id::text AS cited, t.treatment,
                               t.decided_on
                          FROM case_treatment t
                          JOIN v_release_judgment a ON a.id = t.judgment_id
                          JOIN v_release_judgment b ON b.id = t.dst_judgment_id
                         WHERE t.review_status = 'machine_candidate' AND t.judgment_id <> t.dst_judgment_id
                         LIMIT 1""")
    rel = repo.relations([row["citing"], row["cited"]], DAY)
    mine = [r for r in rel if r["citing"] == row["citing"] and r["cited"] == row["cited"]]
    assert mine and mine[0]["treatment"] == row["treatment"] and mine[0]["verified"] is False
    assert mine[0]["conflict"] is False                            # no negative treatment is shown unverified
    assert repo.relations([row["citing"]], DAY) == []                 # one judgment has no relation
    assert not [r for r in repo.relations([row["citing"], row["cited"]], row["decided_on"] - timedelta(days=1))
                if r["citing"] == row["citing"]]                       # before the citing judgment, nothing
