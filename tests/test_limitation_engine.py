"""docs/06 §7: the period a law prints, and the last day it gives. Pure."""
from __future__ import annotations

from datetime import date

import pytest

from nizam.domain.limitation.compute import NotPossible, add, compute
from nizam.domain.limitation.periods import Period, believable, read_period, split_row

Y3, D30, M4 = Period(3, "year", "Three years"), Period(30, "day", "Thirty days"), Period(4, "month", "four months")


@pytest.mark.parametrize("text,what,count,unit,begins", [
    ("For money payable for money lent. 1[Three years] When the loan is made.", "For money payable for money lent", 3, "year",
     "When the loan is made"),
    ("To enforce a right of pre- emption whether founded on law. 1[One year]. .. When the purchaser takes possession.",
     "To enforce a right of pre- emption whether founded on law", 1, "year", "When the purchaser takes possession"),
    ("For arrears of rent .. 2[Three years] When the arrears become due.", "For arrears of rent", 3, "year", "When the arrears become due"),
    ("in a patni taluq sold for arrears of rent. 1[Twelve years] Twelve years When the sale becomes final.",
     "in a patni taluq sold for arrears of rent", 12, "year", "When the sale becomes final"),
    ("Against a wrong 1[Pakistan.] Ninety days. .. When the act or omission takes place.", "Against a wrong Pakistan", 90, "day",
     "When the act or omission takes place"),
    ("For compensation for obstructing a way or a watercourse. Three Years. The date of the obstruction.",
     "For compensation for obstructing a way or a watercourse", 3, "year", "The date of the obstruction"),
])
def test_a_printed_row_gives_its_three_parts(text, what, count, unit, begins):
    row = split_row(text)
    assert (row.what, row.period.count, row.period.unit, row.begins) == (what, count, unit, begins)


def test_a_row_with_two_different_periods_is_not_chosen_between():
    assert split_row("For this, ninety days or six months. When it happens.").period is None
    assert split_row("* * * * * *").period is None


def test_a_period_in_a_section_is_read_where_it_is_pointed_at():
    text = "may, within thirty (30) days from passing of such judgment ... decided within sixty days:"
    assert read_period(text, "within thirty (30) days from passing of such judgment").count == 30
    assert read_period(text, "within forty days") is None
    assert read_period("shall be 120 days from the date.").count == 120
    assert read_period("three years’ rent") is None


@pytest.mark.parametrize("text,count", [("shall be 2[one hundred and twenty days] from the date", 120), ("twenty-one days", 21),
                                        ("forty five (45) days of the receipt", 45), ("one hundred (100) days", 100)])
def test_the_whole_printed_number_is_read_never_its_last_word(text, count):
    assert read_period(text).count == count


def test_a_period_no_such_case_could_have_is_refused():
    # both official prints give "Thirty years" for a criminal appeal to a court below the High Court (Article 154)
    assert not believable("appeal", Period(30, "year", "Thirty years"))
    assert believable("suit", Period(60, "year", "Sixty years")) and believable("appeal", Period(6, "month", "Six months"))


@pytest.mark.parametrize("start,period,end", [
    (date(2024, 3, 15), Y3, date(2027, 3, 15)), (date(2026, 1, 31), Period(1, "month", ""), date(2026, 2, 28)),
    (date(2024, 2, 29), Y3, date(2027, 2, 28)), (date(2026, 12, 20), D30, date(2027, 1, 19)),
    (date(2026, 10, 31), M4, date(2027, 2, 28)), (date(2026, 1, 1), Period(6, "week", ""), date(2026, 2, 12)),
])
def test_the_first_day_is_left_out_and_months_are_calendar_months(start, period, end):
    assert add(start, period) == end


def test_the_days_waiting_for_a_copy_are_left_out_of_an_appeal():
    r = compute(D30, date(2026, 12, 1), kind="appeal", copies=True, copy_asked=date(2026, 12, 5), copy_ready=date(2026, 12, 15))
    assert r.base == date(2026, 12, 31) and r.last_day == date(2027, 1, 9) and r.status == "complete"   # nine days between
    assert [s.section for s in r.steps] == ["12(1)", "", "12(5)"]
    with pytest.raises(NotPossible):
        compute(Y3, date(2026, 1, 1), kind="suit", copy_asked=date(2026, 1, 5), copy_ready=date(2026, 1, 9))
    late = compute(D30, date(2026, 12, 1), kind="appeal", copies=True, copy_asked=date(2027, 1, 5), copy_ready=date(2027, 1, 9))
    assert late.last_day == late.base and "copy_asked_late" in late.conditions


def test_an_acknowledgment_gives_fresh_time_only_while_time_is_running():
    r = compute(Y3, date(2024, 1, 10), kind="suit", acknowledged=date(2025, 6, 1))
    assert r.last_day == date(2028, 6, 1) and r.status == "conditional"
    late = compute(Y3, date(2020, 1, 10), kind="suit", acknowledged=date(2024, 6, 1))
    assert late.last_day == late.base == date(2023, 1, 10) and "acknowledged_late" in late.conditions


@pytest.mark.parametrize("period,ended,last", [
    # the Act's own illustrations to s. 8: (a) twelve years for a legacy, majority eleven years in: three years from majority
    (Period(12, "year", ""), date(2021, 1, 1), date(2024, 1, 1)),
    # (b) twelve years, sane again six years in: the ordinary six years left, nothing added
    (Period(12, "year", ""), date(2016, 1, 1), date(2022, 1, 1)),
    # illustration (a) to s. 6: three years for hire, majority four years in
    (Y3, date(2014, 1, 1), date(2017, 1, 1)),
])
def test_disability_as_the_acts_own_illustrations_have_it(period, ended, last):
    r = compute(period, date(2010, 1, 1), kind="suit", disability_ended=ended)
    assert r.last_day == last


def test_another_laws_period_takes_no_acknowledgment_or_disability():
    r = compute(M4, date(2026, 1, 1), kind="suit", special=True, acknowledged=date(2026, 2, 1), disability_ended=date(2026, 3, 1))
    assert r.last_day == r.base and {"special_no_acknowledgment", "special_no_disability"} <= set(r.conditions)


def test_time_in_a_court_that_could_not_hear_it_counts_both_days():
    r = compute(Period(1, "year", ""), date(2025, 1, 1), kind="suit", elsewhere_from=date(2025, 3, 1), elsewhere_to=date(2025, 3, 31))
    assert r.last_day == date(2026, 2, 1) and "good_faith" in r.conditions


@pytest.mark.parametrize("kw", [dict(copy_asked=date(2026, 12, 5)), dict(copy_asked=date(2026, 12, 9), copy_ready=date(2026, 12, 5)),
                                dict(copy_asked=date(2026, 11, 1), copy_ready=date(2026, 12, 5))])
def test_dates_that_cannot_be_true_together_are_named(kw):
    with pytest.raises(NotPossible) as e:
        compute(D30, date(2026, 12, 1), kind="appeal", copies=True, **kw)
    assert e.value.field.startswith("copy_")


@pytest.mark.parametrize("printed_cell, shown", [
    ("For the wages of a household servant, artisan or labourer 6[. One year. When the wages accrue due.", "For the wages of a household servant, artisan or labourer"),
    ("the ordinary procedure in such suits3 One year. When the debt becomes payable.", "the ordinary procedure in such suits"),
    ("under the Waste Lands (Claims) Act, 1863 1 Thirty days. The date of the award.", "under the Waste Lands (Claims) Act, 1863"),
    ("not provided for by this Schedule, Article 4 One year. When due.", "not provided for by this Schedule, Article 4"),
    ("or by section 48 Three years. When the right accrues.", "or by section 48"),
])
def test_a_footnotes_number_is_not_shown_as_the_laws(printed_cell, shown):
    assert split_row(printed_cell).what == shown
