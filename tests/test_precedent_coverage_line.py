"""D-313: the precedent coverage reaches the writer as plain lines, never as a Python repr."""
from datetime import date
from decimal import Decimal

from nizam.domain.precedent.context import PrecedentContext
from nizam.domain.precedent.packet import coverage_line, coverage_of


ROW = {"court_code": "AJKHC", "first_decided": date(2022, 6, 8), "last_decided": date(2026, 10, 26),
       "judgments": Decimal("203"), "undated": Decimal("5"), "cases": 647}


def test_line_is_plain():
    s = coverage_line(ROW)
    assert s == "AJKHC: 203 judgments released (5 undated), 647 cases, decided 2022-06-08 to 2026-10-26"
    assert "Decimal" not in s and "datetime" not in s and "{" not in s


def test_missing_values_are_marked_not_invented():
    s = coverage_line({"court_code": "GBCC", "judgments": 0, "undated": 0, "cases": 3})
    assert s == "GBCC: 0 judgments released (0 undated), 3 cases, decided ? to ?"


def test_coverage_of_keeps_strings_and_formats_rows():
    ctx = PrecedentContext(question="q", as_of=date(2026, 12, 7), forum=None, items=(), seed={},
                           coverage=[ROW, "already a line"], gated=True)
    out = coverage_of(ctx)
    assert out == (coverage_line(ROW), "already a line")
