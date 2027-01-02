"""How a case goes, docs/06 §10 (D-495): the table itself, and that a stage falls away when the area's law does not print it."""
from __future__ import annotations

import re
from datetime import date
from pathlib import Path

import pytest
import yaml

from nizam.domain.court_fee import service as fees
from nizam.domain.course import service as S
from nizam.domain.forum import service as forum

ROOT = Path(__file__).resolve().parents[1]
AREAS = {"punjab", "sindh", "kp", "balochistan", "ict", "ajk", "gb"}
DAY = date(2027, 1, 2)
STEPS = [(k, p, s) for k, c in S.table().items() for p in c["parts"] for s in p["steps"]]


class Law:
    def __init__(self, gone=()):
        self.gone = gone

    def says(self, document, unit, words, day):
        return None if (document, unit) in self.gone else {"quote": words, "provision_id": unit, "citation": f"{document} {unit}"}


def course(key, area, gone=()):
    c = S.Course(None)
    c._law = Law(gone)
    return c.course(key, area=area, day=DAY)


def says(got):
    return [s["say"] for p in got["parts"] for s in p["steps"]]


def test_the_table_is_well_formed():
    limits = {s["key"] for s in yaml.safe_load((ROOT / "nizam/domain/limitation/cases.yaml").read_text(encoding="utf-8"))["situations"]}
    troubles, kinds = {t["key"] for t in forum.table()["troubles"]}, {k["key"] for k in fees.kinds()}
    for c in S.table().values():
        for p in c["parts"]:
            see = p.get("see", {})
            assert p["steps"] and set(see) <= {"where", "limit", "fee", "courtroom"}, p["say"]
            assert see.get("where") in troubles | {None} and see.get("limit") in limits | {None} and see.get("fee") in kinds | {None}, p["say"]
    for _, _, s in STEPS:
        assert not re.search(r"\d", s["say"]) and s.get("court") in {None, "session", "magistrate"}, s["say"]   # a number is read in the law's words only
        named = [a for p in s["at"] for a in p["areas"]]
        assert len(named) == len(set(named)) and set(named) <= AREAS and all(len(p["words"]) > 20 for p in s["at"]), s["say"]


def test_each_area_is_given_its_own_act_where_it_has_changed_the_code():
    laws = lambda area: {s["law"]["rests_on"]["citation"] for p in course("civil", area)["parts"] for s in p["steps"]}     # noqa: E731
    assert {c.split()[0] for c in laws("punjab")} == {"4490"}
    assert "2768 s_6" in laws("kp") and "4463 ord_ORDER_VIII.cl_1.prov_Provided" not in laws("kp")
    assert "1367 s_6" in laws("balochistan") and {c.split()[0] for c in laws("ict")} == {"4463"}
    # the second appeal was taken out of the Code in one province: nobody there is told of one
    assert any("no second appeal" in s for s in says(course("civil", "kp"))) and not any("A second appeal" in s for s in says(course("civil", "kp")))
    assert any("A second appeal" in s for s in says(course("civil", "sindh")))


def test_a_stage_the_law_does_not_print_is_left_out_and_an_empty_part_with_it():
    whole = course("criminal", "punjab")
    less = course("criminal", "punjab", gone={(4501, "s_496"), (4501, "s_497"), (4501, "s_498"), (4501, "s_371")})
    assert "Bail" in [p["say"] for p in whole["parts"]] and "Bail" not in [p["say"] for p in less["parts"]]
    assert len(says(whole)) - len(says(less)) == 4


def test_an_area_whose_law_is_not_held_is_said_so():
    got = course("criminal", "ajk")
    assert got["parts"] == [] and got["why"] == S.NOT_HELD
    with pytest.raises(S.Unknown):
        course("poetry", "punjab")


def test_the_note_about_a_change_made_for_one_area_stands_only_where_it_can_matter():
    assert S.FEDERAL_PRINT not in course("civil", "punjab")["notes"] and S.FEDERAL_PRINT in course("criminal", "punjab")["notes"]
    assert S.FEDERAL_PRINT not in course("criminal", "ict")["notes"] and S.OWN in course("criminal", "ict")["notes"]


@pytest.mark.parametrize("said, key", [
    ("What happens after an FIR is registered?", "criminal"), ("FIR ke baad kya hota hai?", "criminal"), ("ایف آئی آر کے بعد کیا ہوتا ہے؟", "criminal"),
    ("My brother was arrested. What happens next?", "criminal"), ("How does a murder trial go?", "criminal"),
    ("What are the stages of a civil suit?", "civil"), ("What happens after a suit is filed?", "civil"),
    ("What steps are taken after a divorce?", None), ("What happens if a cheque bounces?", None), ("The police refuse to register my FIR", None),
    ("What happens when a tenant does not pay rent?", None), ("What is the procedure for framing a charge?", None)])
def test_the_page_is_offered_only_when_the_course_of_a_case_is_asked_about(said, key):
    from nizam.domain.course.related import related
    assert [r["key"] for r in related(said)] == ([key] if key else [])
