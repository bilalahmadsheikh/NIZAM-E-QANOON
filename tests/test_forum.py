"""Where to go, docs/06 §8 (D-477): the table itself, and that a place falls away when the law stops saying it."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest
import yaml

from nizam.domain.course import service as course
from nizam.domain.court_fee import service as fees
from nizam.domain.forum import service as S

ROOT = Path(__file__).resolve().parents[1]
AREAS = {"punjab", "sindh", "kp", "balochistan", "ict", "ajk", "gb"}
DAY = date(2027, 1, 2)


def test_every_link_out_of_the_table_leads_somewhere():
    limits = {s["key"] for s in yaml.safe_load((ROOT / "nizam/domain/limitation/cases.yaml").read_text(encoding="utf-8"))["situations"]}
    papers = set()
    for f in (ROOT / "data/documents/templates").glob("*/*/template.json"):
        d = json.loads(f.read_text(encoding="utf-8"))
        papers.add(d["id"] + (f"@{d['area']}" if d.get("area") else ""))         # a paper for one area's law is named with that area
    t = S.table()
    keys = [x["key"] for x in t["troubles"]]
    assert len(keys) == len(set(keys)) and {x["for"] for x in t["troubles"]} == {g["key"] for g in t["groups"]}
    for x in t["troubles"]:
        assert x.get("limit") in limits | {None}, x["key"]
        assert x.get("fee") in {k["key"] for k in fees.kinds()} | {None}, x["key"]
        assert set(x.get("papers", [])) <= papers, x["key"]
        assert x.get("course") in set(course.table()) | {None}, x["key"]
        for p in x["places"]:
            assert p["areas"] and set(p["areas"]) <= AREAS and p.get("note") in {*S.NOTE, None} and len(p["words"]) > 20
        # two places in one area are told apart by what each is for
        for a in AREAS:
            here = [p for p in x["places"] if a in p["areas"]]
            assert len(here) < 2 or sum("when" in p for p in here) >= len(here) - 1, (x["key"], a)


class Law:
    def __init__(self, gone=()):
        self.gone = gone

    def says(self, document, unit, words, day):
        return None if (document, unit) in self.gone else {"quote": words, "provision_id": unit, "citation": f"{document} {unit}"}


def forum(gone=()):
    f = S.Forum(None)
    f._law = Law(gone)
    return f


def test_the_laws_words_and_citation_come_with_the_place():
    got = forum().where("consumer", area="ict", day=DAY)
    assert got["places"][0]["go"] == "The Court of Sessions, Islamabad" and got["why"] is None and got["papers"] == ["consumer-complaint"]
    assert [w["rests_on"]["citation"] for w in got["places"][0]["law"]] == ["2587 s_8", "2587 s_2.cl_a"]


@pytest.mark.parametrize("gone", [(2587, "s_8"), (2587, "s_2.cl_a")])
def test_a_law_that_no_longer_says_it_gives_no_place(gone):
    got = forum({gone}).where("consumer", area="ict", day=DAY)
    assert got["places"] == [] and got["why"] == S.NOT_HELD


def test_a_paper_for_one_areas_law_is_offered_only_there():
    assert forum().where("information", area="punjab", day=DAY)["papers"] == ["information-request-federal", "information-request-punjab"]
    assert forum().where("information", area="kp", day=DAY)["papers"] == ["information-request-federal"]


def test_every_step_belongs_to_a_trouble_and_an_area_that_has_a_place():
    places = {x["key"]: {a for p in x["places"] for a in p["areas"]} for x in S.table()["troubles"]}
    for key, steps in S.steps().items():
        assert [s["stage"] for s in steps] == sorted((s["stage"] for s in steps), key=["first", "then", "after"].index), key
        for s in steps:
            areas = [a for p in s["at"] for a in p["areas"]]
            assert areas and len(areas) == len(set(areas)) and set(areas) <= places[key], (key, s["say"])
            # a number of days is read in the law's words, never in ours
            assert not any(c.isdigit() for c in s["say"]) and not {"ten", "fifteen", "thirty", "sixty", "ninety", "days", "months"} & set(s["say"].lower().split()), s["say"]


def test_a_step_the_law_no_longer_prints_is_left_out_and_the_rest_stand():
    whole, less = (forum(g).where("consumer", area="punjab", day=DAY)["steps"] for g in ((), {(6267, "s_28.ss_3")}))
    assert [s["stage"] for s in whole] == ["first"] * 3 + ["then"] * 2 + ["after"] and len(less) == len(whole) - 1
    assert whole[0]["law"]["rests_on"]["citation"] == "6267 s_28.ss_3"
    assert forum({(2587, "s_8")}).where("consumer", area="ict", day=DAY)["steps"] == []


def test_an_unknown_trouble_is_refused():
    with pytest.raises(S.Unknown):
        forum().where("nothing", area="ict", day=DAY)


@pytest.mark.parametrize("said,key", [
    ("The police refuse to register my FIR", "fir"), ("police FIR darj nahi kar rahi", "fir"), ("پولیس ایف آئی آر درج نہیں کر رہی", "fir"),
    ("How does a wife get khula?", "family"), ("My manager keeps harassing me at the office", "harassment"), ("میرا باس دفتر میں ہراساں کرتا ہے", "harassment"),
    ("A cheque given to me has bounced", "money"), ("NADRA has blocked my card and does not answer", "federal_office"),
    ("My hand was crushed by a machine at the factory", "work_injury"), ("A man was killed at his workplace by robbers", None),
    ("My salary was not paid for two months", "wages"), ("Someone hacked my account", "online"),
    ("My brother has been arrested. How can he get bail?", "arrested"), ("پولیس نے میرے بھائی کو گرفتار کر لیا ہے", "arrested"), ("Can I be dismissed without notice?", "dismissed"),
    ("How can a jointly owned house be divided?", "shared_property"), ("Company ne mujhe naukri se nikal diya", "dismissed"), ("گھر کی تقسیم کیسے ہو گی؟", "shared_property"),
    ("My landlord will not return my security deposit. What can I do?", "rent"), ("Can my landlord evict me without notice?", "rent"), ("Makan malik ghar se nikal raha hai", "rent"),
    ("When is a suit dismissed for want of notice?", None), ("When may bail already granted be cancelled?", None), ("Can the police arrest without a warrant?", None),
    ("The sample was not in safe custody of the laboratory", None), ("Can an FIR be quashed?", None), ("What is res judicata?", None),
    ("Is he in police custody?", None), ("How do I appeal a khula decree?", None),
    ("My husband divorced me. Can I keep my children?", "family"), ("My wife left and took my daughter. How can I see my child?", "family"),
    ("Kya main apne bachon se mil sakta hoon?", "family"), ("کیا میں اپنے بچوں سے مل سکتا ہوں؟", "family"),
    ("Can I get my son admission in a school?", None), ("Can I meet my son in jail?", None), ("Can I keep my daughter's jewellery?", None)])
def test_an_answer_links_the_place_only_when_its_question_is_plainly_about_it(said, key):
    from nizam.domain.forum.related import related
    assert [r["key"] for r in related(said)] == ([key] if key else [])


def test_brothers_who_keep_a_share_lead_to_dividing_it_and_to_the_law_for_women():
    """D-481: the question does not say who asks, so both pages are offered, the one for everyone first."""
    from nizam.domain.forum.related import related
    assert [r["key"] for r in related("My brothers are not giving me my share of our father's house. What can I do?")] == ["shared_property", "womans_property"]
