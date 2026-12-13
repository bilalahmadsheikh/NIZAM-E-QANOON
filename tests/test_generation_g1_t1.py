"""G1b, T1 (docs/05 §7; D-193): a claim's numbers, modality, negation and place are checked against the words of what
it cites. Deterministic: a failure rejects the claim with its reason."""
from __future__ import annotations

import json

import pytest

from nizam.generation import t1
from nizam.generation.draft import propose
from nizam.generation.providers.fake import ScriptedProvider
from nizam.generation.render import render

from test_generation_g0 import S161, _packet, _reply, _req
from test_generation_g1_render import FakeReader


@pytest.mark.parametrize("text,expected", [
    ("imprisonment for three years", {(3.0, "year")}),
    ("imprisonment for 3 years", {(3.0, "year")}),
    ("a fine of Rs. 5,000", {(5000.0, "money")}),
    ("a fine of five thousand rupees", {(5000.0, "money")}),
    ("a fine of one lakh rupees", {(100000.0, "money")}),
    ("within fourteen days", {(14.0, "day")}),
    ("one-third of the estate", {(round(1 / 3, 4), "fraction")}),
    ("twenty-five per cent", {(25.0, "percent")}),
    ("10% of the value", {(10.0, "percent")}),
    ("two hundred and fifty witnesses", {(250.0, None)}),
])
def test_quantities_are_read_in_digits_and_in_words(text, expected):
    assert expected <= t1.quantities(text), t1.quantities(text)


@pytest.mark.parametrize("text,expected,never", [
    # D-217 (legalcmp4 tq-00329): a range is two numbers, not their sum
    ("fined between ten thousand and one hundred thousand rupees", {(10000.0, None), (100000.0, "money")}, 110000.0),
    ("two thousand and fifty rupees", {(2050.0, "money")}, 2000.0),
    ("one lakh and fifty thousand rupees", {(150000.0, "money")}, 100000.0),
    ("one hundred and ten days", {(110.0, "day")}, 100.0),
])
def test_an_and_joins_only_a_smaller_part(text, expected, never):
    q = t1.quantities(text)
    assert expected <= q and never not in {v for v, _ in q}, q


def test_a_range_in_words_is_held_by_the_law_that_states_both_ends():
    law = ("If any person overloads any animal, he shall be punished with fine which may extend to 5[one hundred "
           "thousand rupees, but shall not be less than ten thousand rupees], or with imprisonment for a term which "
           "may extend to one month.")
    claim = ("A person who overloads an animal can be fined between ten thousand and one hundred thousand rupees, "
             "or imprisoned for up to one month.")
    assert t1.check(claim, [law], {"fed"}, None) is None


SRC = [S161]                         # "... may extend to three years, or with fine, or with both."


@pytest.mark.parametrize("claim,reason", [
    ("The provision allows imprisonment for up to three years.", None),
    ("The provision allows imprisonment for up to 3 years.", None),
    ("The provision allows imprisonment for up to seven years.", "T1_QUANTITY"),
    ("The provision allows imprisonment for up to three months.", "T1_QUANTITY"),
    ("The fine is 5000 rupees.", "T1_QUANTITY"),
    ("The court may impose imprisonment, a fine or both.", None),
    ("A public servant who accepts gratification shall be punished.", None),
    ("The person must surrender the gratification to the state.", None),   # 'must' is a duty; S161 has 'shall'
    ("No one is punished if the payment is legal remuneration.", None),    # S161's 'other than' excludes it
])
def test_a_claim_is_checked_against_its_sources_words(claim, reason):
    why = t1.check(claim, SRC, {"fed"}, None)
    if reason is None:
        assert why is None, why
    else:
        assert why and why.startswith(reason), why


def test_shall_never_becomes_may_nor_may_shall():
    duty_only = ["The officer shall record the statement in writing."]
    assert t1.check("The officer may record the statement.", duty_only, {"fed"}, None).startswith("T1_MODALITY")
    leave_only = ["The court may grant leave to appeal."]
    assert t1.check("The court shall grant leave to appeal.", leave_only, {"fed"}, None).startswith("T1_MODALITY")
    assert t1.check("The court may grant leave to appeal.", leave_only, {"fed"}, None) is None


def test_a_negation_needs_a_negation_in_the_source():
    src = ["Every person accused of an offence shall be produced before a magistrate."]
    assert t1.check("A person accused of an offence need not be produced before a magistrate.", src, {"fed"},
                    None).startswith("T1_NEGATION")
    assert t1.check("A person accused shall be produced before a magistrate.", src, {"fed"}, None) is None
    neg = ["No person shall be detained without being informed of the grounds."]
    assert t1.check("A person cannot be detained without being told why.", neg, {"fed"}, None) is None


PRESCRIBED = ["89. The committee shall have such powers of control over the official assignee as may be prescribed."]


@pytest.mark.parametrize("claim", [
    # D-225: pilot3's coverage_limit claims, each the policy's own "rules that are not before you"
    "The specific powers of control are detailed in rules that are not before you.",
    "The details are prescribed by rules, which are not provided in the evidence.",
    "The specific punishment for this offence is not stated in the provided evidence.",
    "The items before you do not state the general powers of courts under the Code itself.",
    "The evidence does not provide a single unified rule for all federal agencies.",
])
def test_a_coverage_limit_may_say_what_the_evidence_does_not_hold(claim):
    assert t1.check(claim, PRESCRIBED, {"fed"}, None, "coverage_limit") is None
    assert t1.check(claim, PRESCRIBED, {"fed"}, None, "rule").startswith("T1_NEGATION")   # only in coverage_limit


@pytest.mark.parametrize("claim", [
    "The official assignee is not bound by the committee, and the rules are not before you.",
    "No appeal lies against the order; the rules are not in the evidence.",
    "No appeal lies against the order, and the items do not list the rules.",
])
def test_a_coverage_limit_still_may_not_negate_the_law(claim):
    # the law's own negation stays checked: across a comma, a semicolon, or a negation that is not of the evidence
    assert t1.check(claim, PRESCRIBED, {"fed"}, None, "coverage_limit").startswith("T1_NEGATION")


def test_a_place_the_sources_and_scope_do_not_hold_is_refused():
    src = ["The landlord shall not evict the tenant except by an order of the Rent Controller."]
    assert t1.check("In Sindh, the landlord cannot evict without an order.", src, {"punjab"}, "punjab") \
        .startswith("T1_PLACE")
    assert t1.check("In Punjab, the landlord cannot evict without an order.", src, {"punjab"}, "punjab") is None
    assert t1.check("In Punjab, the landlord cannot evict without an order.", src, {"fed"}, "punjab") is None


def test_a_place_the_cited_law_itself_names_may_be_stated():
    # D-225, pilot3: federal law that names a place is the place's to state
    art = ["(1) The High Court for the Islamabad Capital Territory shall have its principal seat at Islamabad."]
    assert t1.check("The High Court for the Islamabad Capital Territory sits at Islamabad.", art, {"fed"}, None) is None
    act = ["The Authority shall maintain a register of all healthcare establishments."]
    # D-349: Islamabad's law is federal, so a federal source may name it; a provincial one only by its own words or name
    claim = "Under the Islamabad Healthcare Regulation Act, the Authority shall maintain a register."
    assert t1.check(claim, act, {"fed"}, None) is None
    assert t1.check(claim, act, {"punjab"}, None).startswith("T1_PLACE")
    lahore = "Under the Punjab Healthcare Commission Act, the Authority in Punjab shall maintain a register."
    assert t1.check(lahore, act, {"sindh"}, None).startswith("T1_PLACE")
    assert t1.check(lahore, act, {"sindh"}, None, names="Punjab Healthcare Commission Act, 2010, s. 4") is None
    # a place neither the words nor the names state is still refused
    assert t1.check("In Sindh, the Authority shall maintain a register.", act, {"fed"}, None,
                    names="Islamabad Healthcare Regulation Act, 2018, s. 11").startswith("T1_PLACE")


def test_apply_rejects_only_the_failing_claim_and_records_every_verdict():
    d = _reply()
    d["blocks"][1]["claims"][0]["text"] = ("If a public servant accepted the payment for an official act, the "
                                           "provision allows imprisonment for up to seven years.")
    d["blocks"][1]["claims"][0]["support"][0].pop("span", None)        # its quote holds "three years", not seven
    draft = propose(_req(), ScriptedProvider(json.dumps(d)))
    r = t1.apply(render(draft, _packet(), FakeReader()), _packet())
    by = {c.claim_id: c for c in r.claims}
    assert by["C2"].status == "rejected" and by["C2"].reason.startswith("T1_QUANTITY: 7 year")
    assert by["C1"].status == "rendered"
    # D-282: C3 cites a judgment that reads only s.161, and the one claim citing s.161 (C2) fell, so C3 no longer applies
    assert by["C3"].status == "rejected" and by["C3"].reason.startswith("T1_APPLIES")
    tiers = [(cid, tier, v) for cid, tier, v, _ in r.verdicts]
    assert ("C2", "render", "pass") in tiers and ("C2", "T1", "reject") in tiers and ("C1", "T1", "pass") in tiers
