"""docs/06 §7 against the released corpus: every line of cases.yaml is the law, today, and the Schedule reads whole."""
from __future__ import annotations

import os
from datetime import date

import pytest

pytestmark = pytest.mark.skipif(not os.environ.get("NIZAM_DB_TESTS", "1") == "1", reason="database tests are off")
DAY = date.today()


@pytest.fixture(scope="module")
def engine():
    from nizam.domain.limitation.service import Limitation
    from nizam.storage.library_read import LibraryRead
    repo = LibraryRead()
    try:
        repo.open()
        with repo.transaction() as conn:
            conn.execute("SELECT 1")
    except Exception as error:                                       # noqa: BLE001
        pytest.skip(f"no database: {type(error).__name__}")
    yield Limitation(repo.transaction)
    repo.close()


def test_every_special_law_still_says_what_the_table_reads_in_it(engine):
    from nizam.domain.limitation.service import table
    lost = [(e["for"], e["document"], e["unit"]) for e in table()["special"] if engine._special(e, DAY) is None]
    assert not lost


def test_every_article_named_exists_in_both_prints(engine):
    from nizam.domain.limitation.service import FEDERAL, PUNJAB, table
    for document in (FEDERAL, PUNJAB):
        held = {r["label"].replace("-", "") for r in engine._schedule(document, DAY)}
        assert not {a for s in table()["situations"] for a in s["articles"]} - held


def test_every_row_of_the_schedule_reads_or_says_why_not(engine):
    from nizam.domain.limitation.service import FEDERAL, PUNJAB
    for document, area in ((FEDERAL, "sindh"), (PUNJAB, "punjab")):
        rows = [engine._article(r, area, DAY) for r in engine._schedule(document, DAY)]
        assert len(rows) >= 185 and {r["kind"] for r in rows} == {"suit", "appeal", "application"}
        assert all(r["citation"] and r["citation"].startswith("Limitation Act, 1908, ") for r in rows)
        refused = {r["citation"].rsplit(" ", 1)[1]: r["why_not"] for r in rows if r["why_not"]}
        assert refused == {"183": "no_single_period", "154": "print_looks_wrong"}
        assert all(r["what"] and r["begins"] for r in rows if not r["why_not"])


def test_where_the_two_prints_differ_both_are_shown(engine):
    differ = {c["citation"].rsplit(" ", 1)[1] for c in (engine._article(r, "punjab", DAY) for r in engine._schedule(4006, DAY)) if c["other_print"]}
    assert differ == {"150"}


@pytest.mark.parametrize("name", ["3", "4", "5", "6(1)", "8", "12(1)", "12(5)", "13", "14", "15", "18", "19(1)", "20", "29(2)"])
@pytest.mark.parametrize("area", ["punjab", "kp"])
def test_every_section_a_step_rests_on_is_held(engine, area, name):
    words = {"3": "shall be dismissed", "4": "on the day that the court re-opens", "5": "sufficient cause", "6(1)": "after the disability has ceased",
             "8": "for more than three years from the cessation of the disability", "12(1)": "the day from which such period is to be reckoned shall be excluded",
             "12(5)": "the time intervening between the day on which an application for the copy is made", "13": "absent from", "14": "due diligence",
             "15": "stayed by injunction", "18": "first became known", "19(1)": "fresh period of limitation", "20": "fresh period of limitation",
             "29(2)": "special or local law"}[name]
    unit = engine.sections(area, DAY)[name]
    if name == "18":                                                 # its closing words stand in clause (b)
        words = "fraud"
    assert unit and words in unit["text"].lower(), unit and unit["text"][:200]


def test_a_loan_and_an_appeal_counted_from_the_corpus(engine):
    loan = next(c for c in engine.cases(area="sindh", day=DAY, situation="money_lent")["cases"] if "money lent" in c["what"])
    r = engine.last_day(loan["provision_id"], date(2024, 3, 15), area="sindh", day=date(2027, 1, 2))
    assert (r["last_day"], r["status"], r["passed"]) == (date(2027, 3, 15), "complete", False)
    assert r["steps"][0]["rests_on"]["citation"].endswith("s. 12(1)") and not [x for x in r["rules"] if x["code"] == "sufficient_cause"]
    own = engine.cases(area="punjab", day=DAY, situation="consumer")["cases"]
    assert [c["period"] for c in own] == ["thirty days", "30 days"] and all(c["special"] for c in own)


def test_words_find_the_row_a_reader_means(engine):
    first = lambda q: engine.cases(area="kp", day=DAY, q=q)["cases"][0]["citation"]      # noqa: E731
    assert first("arrears of rent").endswith(" 110") and first("article 113").endswith(" 113")
    assert "money lent" in engine.cases(area="kp", day=DAY, q="money lent to a friend")["cases"][0]["what"]
