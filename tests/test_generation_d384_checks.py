"""D-384: the checks' false refusals left in golden dev after D-373, read claim by claim against the law's words as
served. Each rule is tested on the faithful claim it wrongly refused and on a wrong claim it must still refuse."""
from __future__ import annotations

from nizam.generation import t1

CRPC_164_3 = ("(3) 5[A Magistrate shall, before recording any such confession, explain to the person making it that he is "
              "not bound to make a confession and that if he does so it may be used as evidence against him and no "
              "Magistrate] shall record any such confession unless, upon questioning the person making it, he has "
              "reason to believe that it was made voluntarily; and, when he records any confession, he shall make a "
              "memorandum at the foot of such record to the following effect:__")
QSO_161 = ("161. Judge’s power to put questions or order production The Judge may, in order to discover or to obtain "
           "proper proof of relevant facts, ask any question he pleases, in any form, at any time, of any witness, or "
           "of the parties about any fact relevant or irrelevant; and may order the production of any document or "
           "thing: Provided also that this Article shall not authorise any Judge to compel any witness to answer any "
           "question or to produce any document which such witness would be entitled to refuse to answer or produce "
           "under Articles 4 to 14, both inclusive, if the question were asked or the document were called for by the "
           "adverse party; nor shall the judge ask any question which it would be improper for any other person to "
           "ask under Article 143 or 144; nor shall he dispense with primary evidence of any document, except in the "
           "cases hereinbefore excepted.")
TPA_41 = ("41. Transfer by ostensible owner Where, with the consent, express or implied, of the persons interested in "
          "immoveable property, a person is the ostensible owner of such property and transfers the same for "
          "consideration, the transfer shall not be voidable on the ground that the transferor was not authorized to "
          "make it: provided that the transferee, after taking reasonable care to ascertain that the transferor had "
          "power to make the transfer, has acted in good faith.")
GB_SOUND_4_2 = ("(2) Subject to subsection (2) of section 3, a person may use: (a) one external sound system at a place "
                "of worship for the purpose of Azan, Arabic Khutba delivered on a Friday or on Eid, announcement of "
                "death of a person, lost or found a thing or a person; or (b) external sound system at a public place "
                "and during reasonable hours with the prior permission of the Government or an officer authorized by "
                "the Government and the use of such sound system is in accord with the conditions mentioned in such "
                "permission.")
RENT = ("15. Eviction. If the tenant has failed to pay the rent within fifteen days of its falling due, the landlord may "
        "apply to the Controller for an order directing the tenant to put the landlord in possession.")


# (A) a condition another claim of the answer states in the law's own words -----------------------------------------

def test_a_condition_another_standing_claim_quotes_is_disclosed():
    explain = ("Before recording a confession, the Magistrate shall explain to the person that he is not bound to make "
               "a confession and that it may be used as evidence against him.")
    q = ["he is not bound to make a confession and that if he does so it may be used as evidence against him and no "
         "Magistrate"]
    assert t1.dropped_condition(explain, q, [CRPC_164_3]) == "unless"       # alone, the claim drops it
    neighbour = ("The Magistrate shall not record a confession unless, after questioning the person, he has reason to "
                 "believe it was made voluntarily.", ["he has reason to believe that it was made voluntarily"])
    assert t1.condition_disclosed("unless", [CRPC_164_3], [neighbour])


def test_a_neighbour_that_says_unless_without_quoting_the_condition_discloses_nothing():
    says_only = ("The Magistrate shall not record a confession unless the law allows it.",
                 ["shall record any such confession"])
    assert not t1.condition_disclosed("unless", [CRPC_164_3], [says_only])
    other_words = ("A confession is not recorded unless it is voluntary.",
                   ["he shall make a memorandum at the foot of such record"])
    assert not t1.condition_disclosed("unless", [CRPC_164_3], [other_words])
    assert not t1.condition_disclosed("unless", [CRPC_164_3], [])


PPC_489F = ("489-F. Dishonestly issuing a cheque. Whoever dishonestly issues a cheque towards re-payment of a loan which is "
            "dishonoured on presentation, shall be punished with imprisonment which may extend to three years, or with fine, or "
            "with both, unless he can establish, for which the burden of proof shall rest on him, that he had made arrangements "
            "with his bank to ensure that the cheque would be honoured and that the bank was at fault in dishonouring the cheque.")


def test_an_exception_told_as_not_liable_if_is_the_laws_unless():
    # D-460, live: the punishment was refused for its 'unless' beside this very line
    q = ["he had made arrangements with his bank to ensure that the cheque would be honoured"]
    told = "The accused is not liable if he can prove that he had made arrangements with his bank to have the cheque honoured."
    assert t1.condition_disclosed("unless", [PPC_489F], [(told, q)])
    # the quote must still be the exception's own words, and a plain duty beside it discloses nothing
    assert not t1.condition_disclosed("unless", [PPC_489F], [(told, ["shall be punished with imprisonment"])])
    assert not t1.condition_disclosed("unless", [PPC_489F], [("He had made arrangements with his bank.", q)])


def test_the_quote_may_open_on_the_unless_itself():
    # D-472, live: the writer quoted the exception from its first word, and the punishment beside it was refused
    told = "The accused is not punishable if he can prove that he had made arrangements with his bank."
    q = PPC_489F[PPC_489F.index("unless"):]
    assert t1.condition_disclosed("unless", [PPC_489F], [(told, [q])])
    assert not t1.condition_disclosed("unless", [PPC_489F], [(told, ["unless he can"])])      # the marker and no more says nothing


# (B) "; nor shall ..." opens another clause --------------------------------------------------------------------------

def test_the_except_of_a_later_nor_clause_is_that_clauses_own():
    q = ["nor shall the judge ask any question which it would be improper for any other person to ask under Article "
         "143 or 144"]
    ok = ("The judge cannot ask a question that it would be improper for any other person to ask under the provisions "
          "the judge's power provision names.")
    assert t1.dropped_condition(ok, q, [QSO_161]) is None


def test_a_quote_inside_the_nor_clause_still_keeps_its_except():
    q = ["nor shall he dispense with primary evidence of any document"]
    wrong = "The judge can never dispense with primary evidence of a document."
    assert t1.dropped_condition(wrong, q, [QSO_161]) is not None


# (C) a condition restated with "must" --------------------------------------------------------------------------------

def test_a_proviso_restated_with_must_is_a_condition_not_a_duty():
    q = ("provided that the transferee, after taking reasonable care to ascertain that the transferor had power to "
         "make the transfer, has acted in good faith",)
    ok = ("The protection is subject to a proviso: the transferee must have taken reasonable care to ascertain that "
          "the transferor had power to make the transfer, and must have acted in good faith.")
    assert t1.check(ok, [TPA_41], {"fed"}, None, "qualification", quotes=q) is None


def test_a_permissions_own_condition_restated_with_must():
    q = ("external sound system at a public place and during reasonable hours with the prior permission of the "
         "Government or an officer authorized by the Government and the use of such sound system is in accord with "
         "the conditions mentioned in such permission",)
    ok = ("An external sound system may be used at a public place during reasonable hours with prior permission of "
          "the Government or an authorised officer, and the use must be in accord with the conditions in that "
          "permission.")
    assert t1.check(ok, [GB_SOUND_4_2], {"gb"}, None, "qualification", quotes=q) is None
    # without the claim's own permission the same "must" is a duty the law does not state
    duty = "The user must be in accord with the conditions in that permission."
    assert t1.check(duty, [GB_SOUND_4_2], {"gb"}, None, "rule", quotes=q).startswith("T1_MODALITY")


def test_must_is_still_refused_for_what_the_law_only_permits():
    q = ("the landlord may apply to the Controller for an order directing the tenant to put the landlord in "
         "possession",)
    for wrong in ("If the tenant fails to pay rent within fifteen days, the landlord must apply to the Controller for "
                  "an order directing the tenant to put the landlord in possession.",
                  "The landlord must apply to the Controller for possession."):
        assert t1.check(wrong, [RENT], {"fed"}, None, "rule", quotes=q).startswith("T1_MODALITY")
    # a condition of the landlord's permission, restated with "must", is a condition
    q2 = ("If the tenant has failed to pay the rent within fifteen days of its falling due",)
    ok = "For the landlord to apply, the tenant must have failed to pay the rent within fifteen days of its falling due."
    assert t1.check(ok, [RENT], {"fed"}, None, "conditional_application", quotes=q2) is None


def test_shall_is_never_read_as_a_restated_condition():
    q = ("provided that the transferee, after taking reasonable care to ascertain that the transferor had power to "
         "make the transfer, has acted in good faith",)
    wrong = "The transferee shall take reasonable care to ascertain that the transferor had power to make the transfer."
    assert t1.check(wrong, [TPA_41], {"fed"}, None, "rule", quotes=q).startswith("T1_MODALITY")
