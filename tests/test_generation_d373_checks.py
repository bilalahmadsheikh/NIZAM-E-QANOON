"""D-373: the checks' false refusals left in the golden dev failures of A1 (law) and B1 (law and judgments), read claim
by claim against the law's words as served. Each rule is tested on the faithful claim it wrongly refused and on a wrong
claim it must still refuse."""
from __future__ import annotations

from datetime import date

from nizam.generation import t0, t1
from nizam.generation.packet import EvidencePacket, PacketItem

# the records as served (golden dev)
ICT_DEFS = ("2. Definitions In this Act, unless there is anything repugnant in the subject or context.__\n"
            "  (a) “child” means a person male or female who is under eighteen years of age;\n"
            "  (b) “child bride” means the female child who has not attained the age of eighteen years;")
CRPC_340 = ("(2) Any person accused of an offence before a Criminal Court ... shall, if he does not plead guilty, give "
            "evidence on oath in disproof of the charges or allegations made against him:\n"
            "    Provided that he shall not be asked, and, if asked, shall not be required to answer, any question "
            "tending to show that he has committed or been convicted of any offence other than the offence with which "
            "he is charged or for which he is being tried, or is of bad character, unless__\n"
            "    (i) the proof that he has committed or been convicted of such offence is admissible in evidence to show "
            "that he is guilty of the offence with which he is charged or for which he is being tried; or\n"
            "    (ii) he has personally or by his pleader asked questions of any witness for the prosecution with a view "
            "to establishing his own good character, or has given evidence of his good character; or\n"
            "    (iii) he has given evidence against any other person charged with or tried for the same offence.]")
GWA_26 = ("26. Removal of ward from jurisdiction. (1) A guardian of the person appointed or declared by the Court, unless "
          "he is the Collector or is a guardian appointed by will or other instrument, shall not, without the leave of "
          "the Court by which he was appointed or declared, remove the ward from the limits of its jurisdiction except "
          "for such purposes as may be prescribed.")
SHOPS_19 = ("(2) No temporary employee, whether monthly rated, weekly rated or daily rated, and no apprentice shall be "
            "entitled to any notice or pay in lieu thereof if his services are terminated, but the services of a "
            "temporary employee shall not be terminated as a punishment unless he has been given an opportunity of "
            "explaining the charges leveled against him.")
ECL_3 = ("3. Review (1) Any person aggrieved by an order of the Federal Government under sub-section (1) of section 2 "
         "may, within fifteenth days of the making of the order, make a representation to the Federal Government for a "
         "review of the order, setting out in the representation the grounds on which he seeks the review.")
LOANS_1 = ("1. Short title, extent and commencement ––(1) This Act may be called the Islamabad Capital Territory "
           "Prohibition of Interest on Private Loans Act, 2023.\n  (2) It extends to the Islamabad Capital Territory.")
SHARIAH_17 = ("17. Safeguard against false imputations, etc. The State shall take legislative and administrative measures "
              "to protect the honour and reputation of the citizens against false imputations.")
ART_184 = "184. [Omitted] 1[* * * * * * *]"
ART_95 = ("95. To set aside a decree obtained by fraud, or for other relief on the ground of fraud. 1[Three years] When "
          "the fraud becomes known to the party wronged.")


def test_a_definitions_sections_opening_is_no_condition_of_a_definition():
    q = ["means a person male or female who is under eighteen years of age"]
    assert t1.dropped_condition("A child means a person, male or female, who is under eighteen years of age.",
                                q, [ICT_DEFS]) is None
    # a condition inside the definition itself still counts
    law = "2. In this Act, (a) “owner” means the person registered as owner unless the vehicle is leased;"
    assert t1.dropped_condition("The owner is the person registered as owner.",
                                ["means the person registered as owner"], [law]) == "unless"


def test_a_quote_from_the_exceptions_an_unless_opens_stated_as_an_exception():
    q = ["he has personally or by his pleader asked questions of any witness for the prosecution with a view to "
         "establishing his own good character"]
    ok = ("The protection against questions about other offences does not apply if the accused has asked prosecution "
          "witnesses questions to establish his own good character.")
    assert t1.dropped_condition(ok, q, [CRPC_340]) is None
    # the same words read as the rule itself are wrong, and still refused
    wrong = ("An accused shall not be asked about other offences if he has asked prosecution witnesses questions to "
             "establish his own good character.")
    assert t1.dropped_condition(wrong, q, [CRPC_340]) == "unless"


def test_a_claim_about_an_exception_need_not_restate_the_rules_other_conditions():
    exc = ["unless he is the Collector or is a guardian appointed by will or other instrument"]
    ok = "The leave requirement does not apply if the guardian is the Collector or a guardian appointed by will."
    assert t1.dropped_condition(ok, exc, [GWA_26]) is None
    # the rule's claim still has to keep the exception it drops
    rule = ["shall not, without the leave of the Court by which he was appointed or declared, remove the ward from the "
            "limits of its jurisdiction except for such purposes as may be prescribed"]
    assert t1.dropped_condition("A guardian appointed by the Court shall not remove the ward from its jurisdiction "
                                "without its leave, except for prescribed purposes.", rule, [GWA_26]) == "unless"


def test_a_condition_after_but_and_a_new_subject_qualifies_its_own_clause():
    q = ["No temporary employee, whether monthly rated, weekly rated or daily rated, and no apprentice shall be entitled "
         "to any notice or pay in lieu thereof if his services are terminated"]
    assert t1.dropped_condition("A temporary employee or apprentice is not entitled to notice or pay in lieu of notice "
                                "on termination.", q, [SHOPS_19]) is None
    # "but not unless" with no new subject still qualifies the quoted clause
    law = "(1) An employee shall be entitled to a bonus, but not unless he has served for one year."
    assert t1.dropped_condition("An employee is entitled to a bonus.", ["An employee shall be entitled to a bonus"],
                                [law]) == "unless"


def test_an_ordinal_before_a_plural_unit_is_the_count_the_law_misprinted():
    assert (15.0, "day") in t1.quantities(ECL_3)
    assert t1.check("A person aggrieved may make a representation within fifteen days of the order.", [ECL_3],
                    {"fed"}, None) is None
    assert t1.check("A person aggrieved may make a representation within sixteen days of the order.", [ECL_3],
                    {"fed"}, None).startswith("T1_QUANTITY")
    # a date stays a date: "the thirtieth day of September" states no count of days
    assert (30.0, "day") not in t1.quantities("on or before the thirtieth day of September")


def test_the_evidence_as_subject_of_a_negation_in_a_short_answer():
    ok = ("The Enforcement of Shari'ah Act requires the State to take measures to protect a citizen's honour, but the "
          "evidence provided does not include a law that gives a person a right to sue for defamation.")
    assert t1.check(ok, [SHARIAH_17], {"fed"}, None, "short_answer") is None
    # a negation of the law, however it names the evidence, still needs a source that states it
    assert t1.check("Suing for defamation is not allowed by the provisions given.", [SHARIAH_17], {"fed"}, None,
                    "short_answer").startswith("T1_NEGATION")


def test_only_in_the_place_an_extent_clause_names():
    ok = "The prohibition applies only in the Islamabad Capital Territory."
    assert t1.check(ok, [LOANS_1], {"fed"}, None) is None
    for wrong in ("The prohibition applies only in the case of a written loan.",
                  "The prohibition applies only in Punjab."):
        why = t1.check(wrong, [LOANS_1], {"fed"}, None)
        assert why and why.startswith(("T1_EXCLUSIVE", "T1_PLACE")), wrong


def _packet(*texts):
    items = tuple(PacketItem(kind="provision", role="governing", key=f"p{i}", label=f"Act, s. {i}", text=t,
                             unit_id=f"u{i}", version_ids=(f"v{i}",)) for i, t in enumerate(texts, 1))
    return EvidencePacket(question="q", as_of=date(2026, 12, 15), territory=None, jurisdictions=("fed",), items=items)


def _draft(*claims):
    return {"blocks": [{"block_id": f"B{i}", "kind": kind, "claims": [
        {"claim_id": f"C{i}", "text": text, "support": [{"handle": h, "role": "primary", "quote": q}],
         "epistemic": "source_stated", "risk_tags": []}]} for i, (kind, text, h, q) in enumerate(claims, 1)],
        "missing_facts": []}


def test_a_short_quote_that_is_the_whole_item():
    p = _packet(ART_184, ART_95)
    assert t0.support_errors(_draft(("coverage_limit", "Article 184 is omitted in the record before you.", "E1",
                                     "184. [Omitted]")), p) == []
    # a short quote from a longer item is still too little alone (D-350)
    assert any("fewer than 3" in e for e in t0.support_errors(
        _draft(("rule", "A suit to set aside a decree for fraud has three years.", "E2", "Three years")), p))


def test_a_short_answer_that_is_the_rule_word_for_word():
    p = _packet(ART_95)
    q = "To set aside a decree obtained by fraud"
    text = "A suit to set aside a decree obtained by fraud has three years from when the fraud becomes known."
    assert t0.support_errors(_draft(("short_answer", text, "E1", q), ("rule", text, "E1", q)), p) == []
    # two rule claims saying the same thing are padding, and still refused
    assert any("repeated" in e for e in t0.support_errors(
        _draft(("short_answer", "Three years.", "E1", q), ("rule", text, "E1", q), ("rule", text, "E1", q)), p))


# --- D-491 (2 Jan 2027): two answers asked live and lost to a check read too strictly -----------------------------------
SRA_18 = ("18. Purchaser's rights against vendor with imperfect title. Where a person contracts to sell or let certain property, having only "
          "an imperfect title thereto, the purchaser or lessee (except as otherwise provided by this Chapter) has the following rights:__\n"
          "    (a) if the vendor or lessor has subsequently to the sale or lease acquired any interest in the property, the purchaser or "
          "lessee may compel him to make good the contract out of such interest;")


def test_a_chapters_own_saving_in_brackets_is_no_condition_of_the_claim():
    quote = "the purchaser or lessee may compel him to make good the contract out of such interest"
    claim = "If the seller later acquires an interest in the property, the buyer may compel the seller to make good the contract."
    assert t1.dropped_condition(claim, [quote], [SRA_18]) is None
    real = SRA_18.replace("otherwise provided by this Chapter", "regards a lease for less than a year")
    assert t1.dropped_condition(claim, [quote], [real])


def test_a_limitation_row_lets_a_person_apply_within_its_time_and_says_nothing_else():
    row = ("164. By a defendant, for an order to set aside a decree passed ex parte. Thirty days. The date of the decree or where the "
           "summons was not duly served, when the applicant has knowledge of the decree.")
    within = "a defendant may apply for an order to set aside an ex parte decree within thirty days"
    assert not t1._PERMISSION.search(t1._LIMITATION_RIGHT.sub(" ", within))
    for other in ("the court may set aside an ex parte decree within thirty days", "a defendant may apply to set aside an ex parte decree"):
        assert t1._PERMISSION.search(t1._LIMITATION_RIGHT.sub(" ", other)), other
    assert not t1._PERMISSION.search(row)


def test_a_quotation_that_stops_inside_a_word_is_carried_to_its_end():
    text = "Such transfer can be made only by a registered instrument."
    p = _packet(text)

    def draft(q):
        return _draft(("rule", "A transfer is made by a registered instrument.", p.handles[0], q))
    out, done = t0.whole_words(draft("can be made only by a registered ins"), p)
    assert out["blocks"][0]["claims"][0]["support"][0]["quote"] == "can be made only by a registered instrument" and done[0][0] == "C1"
    for q in ("can be made only by a registered", "stered instrument", "can be made by a reg"):      # whole; starts inside; not there
        assert t0.whole_words(draft(q), p) == (draft(q), ())


def test_the_writers_count_of_its_own_list_is_no_quantity_of_the_law():
    """D-493: asked live when private defence extends to causing death, a sound answer was refused for "in two situations"."""
    plain = lambda text: (2.0, None) in t1.quantities(t1._without_own_count(text))                # noqa: E731
    assert not plain("It extends to causing death in two situations: for defence of the body, when X; and for defence of property, when Y.")
    assert plain("It extends to causing death in two situations: for defence of the body, of property, or of another.")   # not its own count
    assert plain("It extends to causing death in two situations.") and plain("The court may fine him two times.")
