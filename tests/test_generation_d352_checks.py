"""D-352: T1/4. Three limits of the checks closed, each against the refusal it must keep. The sources are the items as the
packet served them (Sindh Child Marriages Restraint Act, 2013, s. 2; Transfer of Property Act, 1882, s. 107)."""
from nizam.generation.t1 import _urdu_quantities, check

SINDH_S2 = ('2. Definitions. In this Act, unless there is anything repugnant in the subject or context —\n'
            '  (a) "child" means a person male or female who is under eighteen years of age;\n'
            '  (b) "child marriage" means a marriage to which either of the contracting party is a child;\n'
            '  (c) "Code" means the Code of Criminal Procedure, 1898 (No. V of 1898);\n'
            '  (d) "contracting party" to marriage means either of the party whose marriage is, or is about to be '
            'solemnized;\n  (e) "Court" means the Court of a Judicial Magistrate of First Class;\n'
            '  (f) "Government" means the Government of Sindh.')
SINDH = "Sindh Child Marriages Restraint Act, 2013, s. 2 Definitions."
TPA_S107 = ("107. Leases how made A lease of immoveable property from year to year, or for any term exceeding one year, or "
            "reserving a yearly rent, can be made only by a registered instrument. 3[All other leases of immoveable "
            "property may be made either by a registered instrument or by oral agreement accompanied by delivery of "
            "possession.] 1[Where a lease of immoveable property is made by a registered instrument, such instrument "
            "or, where there are more instruments than one, each such instrument shall be executed by both the lessor "
            "and the lessee:]\n  Provided that the 4[Provincial Government] may, 4[* * *] from time to time, by "
            "notification in the 4[official Gazette], direct that leases of immoveable property, other than leases from "
            "year to year, or for any term exceeding one year, or reserving a yearly rent, or any class of such leases, "
            "may be made by unregistered instrument or by oral agreement without delivery of possession.]")
TPA = "Transfer of Property Act, 1882, s. 107 Leases how made"
LEASE_Q = "My landlord in Thatta agreed by word of mouth to lease me his farmland for three years. Is that lease valid?"


def test_a_definitions_sections_opening_and_a_citations_no_are_no_negation():
    # golden dev S1-C06: neither cited definition says such a marriage is not allowed
    why = check("No, in Sindh a child is defined as a person under eighteen years of age, whether male or female, so a "
                "marriage at sixteen is a child marriage and is not allowed.", [SINDH_S2], {"sindh"}, None,
                "short_answer", SINDH, question="Can a girl of 16 be married in Sindh? Is it allowed?")
    assert why and why.startswith("T1_NEGATION")
    # what the definitions do say stands
    assert check("A child is a person, male or female, who is under eighteen years of age.", [SINDH_S2], {"sindh"},
                 None, "rule", SINDH) is None


def test_a_real_negation_or_exception_still_supports_the_claim():
    src = SINDH_S2 + "\n3. No marriage shall be solemnized unless both contracting parties are eighteen years of age."
    assert check("A marriage is not to be solemnized unless both parties are eighteen years of age.", [src], {"sindh"},
                 None, "rule", SINDH) is None
    # "unless a different intention appears" is law (Sale of Goods Act, s. 23), not a definitions formula: it stays
    sga = ("Unless a different intention appears, the following are rules for ascertaining the intention of the parties "
           "as to the time at which the property in the goods is to pass to the buyer.")
    assert check("The rules apply only unless a different intention appears.", [sga], {"fed"}, None, "coverage_limit",
                 "Sale of Goods Act, 1930, s. 20") is None


def test_a_footnote_number_is_no_number_the_law_states():
    # the provision's only 3 is its footnote mark "3["; a claim's "three months" has nothing to stand on
    why = check("A lease for a term of three months can be made only by a registered instrument.", [TPA_S107], {"fed"},
                None, "rule", TPA)
    assert why and why.startswith("T1_QUANTITY: 3 month")


def test_the_readers_own_measure_beside_the_laws_of_that_unit():
    claim = ("A lease of immoveable property for a term exceeding one year can be made only by a registered instrument, "
             "so an oral lease for three years does not meet that requirement.")
    assert check(claim, [TPA_S107], {"fed"}, None, "short_answer", TPA, question=LEASE_Q) is None
    # the same in an Urdu and a Roman Urdu question
    assert check(claim, [TPA_S107], {"fed"}, None, "short_answer", TPA,
                 question="کیا تین سال کے لیے زمین کا زبانی پٹہ درست ہے یا رجسٹری ضروری ہے؟") is None
    assert check(claim, [TPA_S107], {"fed"}, None, "short_answer", TPA,
                 question="teen saal ka zabani patta theek hai?") is None
    # the reader did not say three years: refused
    why = check(claim, [TPA_S107], {"fed"}, None, "short_answer", TPA, question="Is an oral lease of farmland valid?")
    assert why and why.startswith("T1_QUANTITY: 3 year")
    # the reader's unit must be the law's: three months against the law's years is refused
    why = check("A lease for a term exceeding one year needs a registered instrument, so an oral lease for three months "
                "is different.", [TPA_S107], {"fed"}, None, "short_answer", TPA,
                question="Is an oral lease for three months valid?")
    assert why and why.startswith("T1_QUANTITY: 3 month")


def test_an_age_keeps_its_own_rule():
    # golden test S10-C17: a "16-year-old" is an age; it is measured against the law's AGE (D-349), never against a
    # term of imprisonment that happens to be in years
    src = ("Whoever performs, conducts or directs any child marriage shall be punished with rigorous imprisonment which "
           "shall not be less than two years.")
    why = check("A 16-year-old girl's marriage is an offence, punishable by rigorous imprisonment of at least two years.",
                [src], {"gb"}, None, "short_answer", "Gilgit-Baltistan Child Marriage Restraint Act, s. 3",
                question="In Gilgit a family is marrying off their 16-year-old daughter. Is that an offence there?")
    assert why and why.startswith("T1_QUANTITY: 16")


def test_urdu_and_roman_urdu_measures_need_their_unit():
    assert _urdu_quantities("پچاس ہزار روپے کا دعویٰ") == {(50000.0, "money")}
    assert _urdu_quantities("pachas hazar rupay") == {(50000.0, "money")}
    assert _urdu_quantities("۵ سال") == {(5.0, "year")}
    assert _urdu_quantities("do you know the law") == set()          # "do" without a unit is nothing
    assert _urdu_quantities("ek baat batayein") == set()
