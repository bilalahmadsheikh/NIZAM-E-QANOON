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


def test_an_order_passed_by_a_tribunal_is_one_it_can_pass_and_nothing_more():
    """D-481: read from a definition that grants no power in words; the allowance covers that one power only."""
    law = ["\u201cfinal order\u201d means a final order passed by a Rent Tribunal including an order in respect of adjustment of pagri, security or costs"]
    assert t1.check("A Rent Tribunal can pass a final order on adjustment of security.", law, {"fed"}, None) is None
    for claim in ("A tenant can recover the security.", "The High Court can pass a final order on adjustment of security.",
                  "A Rent Tribunal can pass a final order, and a tenant may refuse to pay costs."):
        assert t1.check(claim, law, {"fed"}, None).startswith("T1_MODALITY"), claim


def test_who_may_apply_is_read_from_the_rule_beside_it():
    """D-481: the same person and the same body, and no other permission left over"""
    law = ["\u201cfinal order\u201d means a final order passed by a Rent Tribunal including an order in respect of security"]
    rule = ["If a landlord fails to fulfil an obligation, the tenant may file an application in the Rent Tribunal for an order."]
    short = "A Rent Tribunal can pass a final order adjusting a security deposit, and the tenant can apply to that Tribunal."
    assert t1.route_stated(short, law, rule)
    assert not t1.route_stated(short, law, [])
    assert not t1.route_stated(short.replace("the tenant can", "the landlord can"), law, rule)
    assert not t1.route_stated(short.replace("that Tribunal", "the High Court"), law, rule)
    assert not t1.route_stated(short + " The tenant may stop paying rent.", law, rule)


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


# ------------------------------------------------------------------------------------------------ t1/6 (D-423)

_RENT = ("(ii) the tenant has failed to pay rent in respect of the premises in his possession within fifteen days after the "
         "expiry of the period fixed by mutual agreement between the tenant and landlord for payment of the rent, or in "
         "the absence of such agreement, within the sixty days after the rent has become due for payment;")
_SIXTY = ["within the sixty days after the rent has become due for payment"]


def test_a_rule_for_want_of_an_agreement_says_so():
    from nizam.generation.t1 import dropped_alternative as da
    assert da("A landlord cannot get an eviction order until sixty days after the rent became due.", _SIXTY, [_RENT])
    assert da("If no date was agreed, eviction waits until sixty days after the rent became due.", _SIXTY, [_RENT]) is None
    assert da("Without an agreement, it waits sixty days after the rent became due.", _SIXTY, [_RENT]) is None
    assert da("Rent unpaid within fifteen days of the agreed date is a ground.",
              ["within fifteen days after the expiry of the period fixed by mutual agreement"], [_RENT]) is None


# ------------------------------------------------------------------------------------------------ t1/7 (D-423)

@pytest.mark.parametrize("text,question,wrong", [
    ("At 16 days late you are still inside the 15-day grace period.", "I am 16 days late on rent", True),
    ("At 14 days late you are still inside the 15-day grace period.", "I am 14 days late on rent", False),
    ("Not yet, sixteen days is short and the fifteen days have not passed.", "I am 16 days late", True),
    ("At 16 days late the 15 days have passed.", "I am 16 days late on rent", False),
    ("At 14 days late the 15 days have already passed.", "I am 14 days late on rent", True),
    ("At 15 days late the 15 days have not passed.", "I am 15 days late on rent", False),
    ("The 15 days have passed at 40 days, but the 60 days have not passed.", "I am 40 days late", False),
    ("You are 16 days late and must pay within 6 months.", "I am 16 days late on rent", False),
    ("Not yet: the 60 days have not passed.", "Can he throw me out?", False),
])
def test_the_readers_number_falls_on_the_side_of_the_laws_the_claim_says(text, question, wrong):
    assert bool(t1.measure_misread(text, question)) is wrong


def test_a_reader_who_says_there_was_no_agreement_has_said_when_the_rule_applies():
    """live 27 Dec: the right answer to "We never agreed a payment day" (sixty days) was refused"""
    law = ["the tenant has failed to pay rent within fifteen days after the expiry of the period fixed by mutual "
           "agreement, or in the absence of such agreement, within the sixty days after the rent has become due"]
    q = ["within the sixty days after the rent has become due"]
    claim = "A tenant cannot be evicted for rent default until sixty days after the rent becomes due."
    assert t1.dropped_alternative(claim, q, law, "I'm 40 days late on rent. We never agreed a payment day.") is None
    assert t1.dropped_alternative(claim, q, law, "I'm 16 days late on rent. My agreement says I pay on the 1st.")
    assert t1.dropped_alternative(claim, q, law, "My landlord gave no receipt. I am 16 days late.")
