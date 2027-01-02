"""D-497: which sections of a federal law a province has changed for itself, read from its own amending Acts."""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[1] / "tools")]

import record_area_amendments as ra  # noqa: E402

OPENS = ("In the Code of Civil Procedure, 1908 (Act No. V of 1908) hereinafter referred to as the said Act, for section 3, the following "
         "shall be substituted, namely: “3. Hierarchy of courts.---For the purpose of this Code, in section 9 the courts are those of the Ordinance.”")
HELD = [("s_3", "section", "3", "The District Court"), ("pt_I.s_26", "section", "26", "Every suit"), ("pt_VII.s_96", "section", "96", "An appeal"),
        ("sch_I.art_147", "article", "147", "a mortgagee"), ("sch_I.art_148", "article", "148", "to redeem"), ("s_9", "section", "9", "Courts")]


def _plan(texts, title="The Khyber Pakhtunkhwa Code of Civil Procedure (Amendment) Act, 2020", kind="act", year=2020, own=False):
    laws = [("fed", "fed", "act", "Code of Civil Procedure", 1908, 1, 0, None), ("kp", "kp", kind, title, year, 2, 0, None)]
    if own:
        laws.append(("own", "kp", "act", "Code of Civil Procedure", 1908, 3, 0, None))
    return ra.plan(laws, {"kp": [(f"s_{i}", i + 1, t) for i, t in enumerate(texts, 1)]}, lambda t: HELD)


def _units(rows):
    return [(r["path"], r["effect"]) for r in rows]


def test_the_sections_a_province_rewrote_and_the_ones_it_added():
    rows, _ = _plan([OPENS, "In the said Act, after section 26, as so amended, the following new sections shall be inserted, namely: “26A. Written statement.”",
                     "In the said Act, for section 96, the following shall be substituted, namely: “96. Appeal from final judgment or decree.”"])
    assert _units(rows) == [("s_3", "changed"), ("pt_I.s_26", "added_after"), ("pt_VII.s_96", "changed")]
    assert {r["territory"] for r in rows} == {"kp"}


def test_the_new_words_themselves_are_not_read_as_a_command():
    rows, _ = _plan([OPENS])
    assert "s_9" not in [r["path"] for r in rows]


def test_a_law_mentioned_in_passing_is_not_the_one_being_amended():
    passing = "In the said Act, for clause (82), “worker” means a person employed in a factory as defined in the Factories Act, 1934 or elsewhere."
    rows, _ = _plan([OPENS, passing, "In the said Act, in section 96, a comma shall be omitted."])
    assert _units(rows)[-1] == ("pt_VII.s_96", "changed") and {r["title"] for r in rows} == {"Code of Civil Procedure"}


def test_articles_are_looked_for_in_the_schedule_only():
    rows, _ = _plan(["In the Code of Civil Procedure, 1908 (Act No. V of 1908), in the First Schedule, in Part-IX, Articles 147 and 148 shall be deleted."])
    assert _units(rows) == [("sch_I.art_147", "removed"), ("sch_I.art_148", "removed")]


@pytest.mark.parametrize("kw", [dict(kind="ordinance"), dict(own=True), dict(year=1964), dict(title="Code of Civil Procedure (Amendment) Act, 2020"),
                                dict(title="Code of Civil Procedure (Khyber Pakhtunkhwa Amendment) Bill, 2020")])
def test_what_is_not_one_province_s_own_act_is_not_read(kw):
    """an Ordinance can lapse; a province's own copy carries its own changes; a West Pakistan Act and a federal one are not one
    province's; a Bill is not law"""
    assert _plan([OPENS], **kw)[0] == []


def test_the_preamble_can_say_whose_act_it_is():
    rows, _ = _plan(["WHEREAS it is expedient to amend the Code in its application to the Province of Khyber Pakhtunkhwa;", OPENS],
                    title="Code of Civil Procedure (Amendment) Act, 2020")
    assert _units(rows) == [("s_3", "changed")]


# --- from the corpus --------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def repo():
    try:
        from nizam.storage.library_read import LibraryRead
        r = LibraryRead()
        r.open()
        with r.transaction() as conn:
            n = conn.execute("SELECT count(*) AS n FROM provision_area_amendment").fetchone()
        if not (n["n"] if isinstance(n, dict) else n[0]):
            pytest.skip("no area amendments recorded")
    except Exception as exc:                                    # noqa: BLE001
        pytest.skip(f"storage unavailable: {type(exc).__name__}")
    yield r
    r.close()


def _cpc(repo, label):
    with repo.transaction() as conn:
        row = conn.execute("""SELECT v.provision_id FROM v_provision_area_amendment_current v JOIN provision p ON p.id = v.provision_id
                                JOIN instrument i ON i.id = p.instrument_id
                               WHERE v.territory = 'kp' AND p.label = %s AND i.year = 1908 AND i.short_title ILIKE 'Code of Civil%%' LIMIT 1""", (label,)).fetchone()
    return row["provision_id"] if isinstance(row, dict) else row[0]


def test_section_96_of_the_code_says_kp_has_changed_it_and_still_reads_in_full(repo):
    day = date(2027, 1, 2)
    unit = _cpc(repo, "96")
    for area in (None, "kp"):
        seen = repo.unit_text(unit, as_of=day, territory=area)
        assert seen["nodes"]
        (note,) = [n for n in seen["changed_in"] if n["territory"] == "kp"]
        assert note["effect"] == "changed" and "2020" in note["law"] and note["provision_id"]
    assert not repo.unit_text(unit, as_of=day, territory="sindh").get("changed_in")
    assert not repo.unit_text(unit, as_of=date(2018, 1, 1)).get("changed_in")       # INV-5: nothing to tell before the Act


def test_every_standing_row_is_a_province_s_change_to_a_federal_text(repo):
    with repo.transaction() as conn:
        row = conn.execute("""SELECT count(*) AS n FROM v_provision_area_amendment_current v
                                JOIN instrument a ON a.id = v.amended_instrument_id JOIN instrument b ON b.id = v.amending_instrument_id
                               WHERE a.jurisdiction <> 'fed' OR b.jurisdiction::text <> v.territory OR b.kind <> 'act'""").fetchone()
    assert (row["n"] if isinstance(row, dict) else row[0]) == 0
