"""The court fee read from printed words (docs/06 §8, D-476): the arithmetic and, above all, when no figure may be given."""
from contextlib import nullcontext
from datetime import date
from decimal import Decimal

import pytest

pytest.importorskip("psycopg")
from nizam.domain import law_words
from nizam.domain.court_fee import service as S

DAY = date(2027, 1, 2)
PUNJAB = ("Plaint or memorandum of appeal. 98[Seven-and-a-half] per centum on the amount or value of the subject-matter in dispute subject to a "
          "maximum of 99[fifteen thousand] rupees.")
KP = ("4[1]. Plaint. Seven-and-a half percent (7.5%) on the amount or value of the subject matter in dispute, subject to a minimum of five hundred "
      "rupees and a maximum of fifteen thousand rupees. A fee of one-half the amount prescribed in the foregoing scale.")
LAW = {
    (2128, "s_2"): "no court fee shall be payable in respect of– any criminal case; and any case of civil nature the value of which does not exceed twenty-five thousand rupees.",
    (996, "s_2"): "no court fee shall be payable in— any criminal case; and any case the value of which does not exceed twenty-five thousand rupees.]",
    (996, "s_2_A"): "Payment of court fees at punitive rate.", (3893, "sch_SCHEDULE_I.cl_1"): PUNJAB, (3581, "sch_SCHEDULE_1"): KP,
    (3893, "sch_SCHEDULE_I.cl_2"): "A fee of one-half the amount prescribed in Serial No. 1.", (3893, "s_7"): "Computation", (3581, "s_7"): "Computation",
    (4053, "sch_SCHEDULE_I.cl_1"): "Six annas.",
    (2944, "s_19"): "the Court fee shall be rupees fifteen for any kind of suit or appeal under this Act.]",
    (3780, "s_19"): "the court fees shall be rupee one for any kind of suit.",
    (9922, "s_19"): "no court-fees shall be charged on any plaint filed before a Family Court.",
}


@pytest.fixture
def fees(monkeypatch):
    law = dict(LAW)
    monkeypatch.setattr(law_words.L, "units", lambda conn, document, units, as_of, clauses=False: {
        u: {"provision_id": f"{document}/{u}", "citation": f"cited {document} {u}", "currency": "current", "text": law[document, u]}
        for u in units if (document, u) in law})
    engine = S.CourtFee(lambda: nullcontext())
    engine.law = law
    return engine


@pytest.mark.parametrize("words,value", [
    ("Seven-and-a-half per centum", "7.5"), ("Seven-and-a half percent", "7.5"), ("maximum of fifteen thousand rupees", "15000"),
    ("does not exceed twenty-five thousand rupees", "25000"), ("minimum of five hundred rupees", "500"), ("rupee one", "1"), ("two lakh fifty thousand", "250000"),
    ("no number here", None), ("five or ten rupees", None)])
def test_a_number_is_read_from_its_words(words, value):
    assert S.number(words) == (Decimal(value) if value else None)


@pytest.mark.parametrize("area,amount,fee", [
    ("punjab", "150000", "11250"), ("punjab", "200000", "15000"), ("punjab", "5000000", "15000"), ("punjab", "25001", "1875"),
    ("kp", "150000", "11250"), ("kp", "9000000", "15000")])
def test_a_larger_claim_pays_its_part_up_to_the_most(fees, area, amount, fee):
    got = fees.fee("claim", area=area, day=DAY, amount=Decimal(amount))
    assert got["status"] == "fee" and got["amount"] == Decimal(fee) and got["lines"][0]["rests_on"]["citation"] and got["valued_by"]


@pytest.mark.parametrize("area", ["punjab", "kp"])
def test_a_small_claim_and_a_criminal_case_pay_nothing(fees, area):
    assert fees.fee("claim", area=area, day=DAY, amount=Decimal(25000))["status"] == "none"
    assert fees.fee("criminal", area=area, day=DAY)["status"] == "none"


def test_possession_pays_half(fees):
    assert fees.fee("possession", area="punjab", day=DAY, amount=Decimal(100000))["amount"] == Decimal(3750)
    assert fees.fee("possession", area="kp", day=DAY, amount=Decimal(1000000))["amount"] == Decimal(7500)


def test_a_family_case_pays_its_own_fee(fees):
    assert fees.fee("family", area="ict", day=DAY)["amount"] == 15 and fees.fee("family", area="ict", day=DAY)["notes"]
    assert fees.fee("family", area="kp", day=DAY)["amount"] == 1
    assert fees.fee("family", area="ajk", day=DAY)["status"] == "none"


def test_no_figure_where_the_law_held_does_not_settle_it(fees):
    for area in ("sindh", "balochistan", "ict", "ajk", "gb"):
        got = fees.fee("claim", area=area, day=DAY, amount=Decimal(900000))
        assert got["status"] == "not_settled" and got["amount"] is None and got["why"]
    assert fees.fee("criminal", area="ict", day=DAY)["status"] == "not_settled"
    assert fees.fee("other", area="punjab", day=DAY)["status"] == "not_settled"
    assert fees.fee("claim", area="punjab", day=DAY)["status"] == "amount_needed"


def test_a_law_whose_words_changed_gives_no_figure(fees):
    fees.law[3893, "sch_SCHEDULE_I.cl_1"] = PUNJAB.replace("fifteen thousand", "fifty thousand")
    got = fees.fee("claim", area="punjab", day=DAY, amount=Decimal(900000))
    assert got["status"] == "not_settled" and got["amount"] is None


def test_an_unknown_filing_is_refused(fees):
    with pytest.raises(S.Unknown):
        fees.fee("murder", area="punjab", day=DAY)
