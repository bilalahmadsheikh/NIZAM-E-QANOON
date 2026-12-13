"""D-351: two T1 refusals of faithful claims found reading golden dev under policy/10, claim by claim. The sources are
the items exactly as the packet served them (Sindh's Prohibition of Interest on Private Loans Act, 2023, ss. 5 and 7;
the Income Tax Ordinance, 2001, s. 82). Each fix is checked against the refusal it must keep."""
from nizam.generation.t1 import check

LOANS_S7 = ("7. Liability to pay interest on debt to stand extinguished. On the commencement of this Act, every obligation "
            "of any debtor or borrower to pay interest on debtor such part of interest shall stand extinguished.")
LOANS_S5 = ("5. Punishment for harassment. Whoever harasses any borrower or debtor, whether on his own or on behalf of "
            "anybody else with the intention to force such borrower or debtor to pay back any loan or debt or any part "
            "thereof or any interest thereupon, shall be punished with imprisonment of either description for a term which "
            "may extend to five years and shall also be liable to fine up to five hundred thousand rupees.")
LOANS = "Prohibition of Interest on Private Loans Act, 2023, s. 7 "
ITO_S82 = ("82. Resident individual An individual shall be a resident individual for a tax year if the individual —\n"
           "  (a) is present in Pakistan for a period of, or periods amounting in aggregate to, one hundred and "
           "1[eighty-three] days or more in the tax year; 2[ ] 3[or] 4[ ] 5[ ] 6[ ]\n"
           "  (c) is an employee or official of the Federal Government or a Provincial Government posted abroad in the tax "
           "year 7[;\n  (d) being a citizen of Pakistan is not present in any other country for more than one hundred and "
           "eighty-two days during the tax year or who is not a resident taxpayer of any other country.]")
ITO = "Income Tax Ordinance, 2001, s. 82 "


def test_a_laws_own_title_is_not_read_as_the_claims_negation():
    # S9-C03 and S9-C15: "Prohibition" is the law's name, not the claim's word
    assert check("Under the Prohibition of Interest on Private Loans Act, every obligation of a borrower to pay "
                 "interest on a debt stands extinguished.", [LOANS_S7], {"sindh"}, None, "short_answer", LOANS) is None
    assert check("Yes, harassing a borrower to force repayment of a loan or interest is a punishable offence under the "
                 "Prohibition of Interest on Private Loans Act.", [LOANS_S5], {"sindh"}, None, "short_answer",
                 LOANS.replace("s. 7", "s. 5")) is None


def test_a_negation_outside_the_title_is_still_refused():
    why = check("Under the Prohibition of Interest on Private Loans Act, a borrower is not liable to repay the loan.",
                [LOANS_S7], {"sindh"}, None, "short_answer", LOANS)
    assert why and why.startswith("T1_NEGATION")
    # a "prohibited" the claim states itself, outside any title, needs a source that says so
    why = check("Private money-lending on interest is prohibited.", [LOANS_S7], {"sindh"}, None, "short_answer", LOANS)
    assert why and why.startswith("T1_NEGATION")


def test_a_title_the_cited_items_do_not_hold_is_not_set_aside():
    # the title is set aside only when a cited item's label holds it: another law's "Prohibition" still reads as one
    why = check("Under the Prohibition of Smoking Act, every obligation of a borrower to pay interest stands "
                "extinguished.", [LOANS_S7], {"sindh"}, None, "short_answer", "Contract Act, 1872, s. 2 ")
    assert why and why.startswith("T1_NEGATION")


def test_a_number_the_record_prints_round_an_amendment_marker_is_read():
    # S1-P10: "one hundred and 1[eighty-three] days" states 183 days
    claim = "An individual is a resident individual for a tax year if they are present in Pakistan for 183 days or more."
    assert check(claim, [ITO_S82], {"fed"}, None, "short_answer", ITO) is None
    why = check(claim.replace("183", "184"), [ITO_S82], {"fed"}, None, "short_answer", ITO)
    assert why and why.startswith("T1_QUANTITY")
    # the marked text is read beside the printed one, never instead of it, so the fix only accepts more: a footnote
    # number ("7[") still counts as a number the source prints, as it did before D-351 (a known limit, not tightened)
    why = check("A resident individual is present in Pakistan for 185 days.", [ITO_S82], {"fed"}, None,
                "short_answer", ITO)
    assert why and why.startswith("T1_QUANTITY")
