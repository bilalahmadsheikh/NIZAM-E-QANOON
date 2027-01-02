"""D-306: checks added after the training-set audit (and a reader's flags on the lawyer sheet). A claim cut at its
length limit, a claim in a foreign script, an evidence handle in a claim's text, the same claim twice, and an "only"
its sources do not state, are each refused. Each test also holds the case the rule must NOT refuse."""
from __future__ import annotations

from datetime import date

from nizam.generation import t0, t1
from nizam.generation.contracts import MAX_CLAIM_CHARS
from nizam.generation.packet import EvidencePacket, PacketItem

TEXT = "No person shall collect for a charitable fund unless a declaration has been delivered to the authority."


def _packet():
    return EvidencePacket(question="q", as_of=date(2024, 1, 1), territory=None, jurisdictions=(),
                          items=(PacketItem(kind="provision", role="governing", key="s1", label="Act, s. 1", text=TEXT,
                                            unit_id="u1"),))


def _draft(*texts):
    return {"blocks": [{"block_id": "B1", "kind": "rule", "claims": [
        {"claim_id": f"C{i}", "text": t, "support": [{"handle": "E1", "role": "primary",
                                                       "quote": "collect for a charitable fund"}]}
        for i, t in enumerate(texts, 1)]}]}


def test_a_claim_cut_at_its_length_limit_is_refused():
    cut = ("A person may collect for a charitable fund after a declaration " * 10)[:MAX_CLAIM_CHARS]
    assert any("cut off" in e for e in t0.support_errors(_draft(cut), _packet()))
    whole = "A person may collect for a charitable fund only after delivering a declaration."
    assert not t0.support_errors(_draft(whole), _packet())


def test_the_same_claim_twice_is_refused():
    c = "No person may collect for a charitable fund without a declaration."
    assert any("repeated" in e for e in t0.support_errors(_draft(c, "  " + c.upper()), _packet()))
    assert not t0.support_errors(_draft(c, "The declaration goes to the authority."), _packet())


def test_a_handle_or_a_foreign_script_in_a_claim_is_refused():
    assert t0.forbidden("The court applied the provision cited in E23.").startswith("handle_in_text")
    assert t0.forbidden("The Commission has the powers of a civil court under the Code of Criminal它").startswith(
        "foreign_script")
    assert t0.forbidden("Form E-1 and category E are named in the schedule.") is None      # not a handle
    assert t0.forbidden("ملزم کو ضمانت مل سکتی ہے") is None                                  # Urdu is not foreign


def test_only_needs_an_exclusive_construction_in_the_source():
    src = ["The Collector may refer the award to the Court if any person interested applies in writing."]
    assert t1.check("The Collector may refer the award only if a person applies.", src, set(), None).startswith(
        "T1_EXCLUSIVE")
    assert t1.check("The Collector may refer the award if a person applies.", src, set(), None) is None
    assert t1.check("A person collects for a charitable fund only after a declaration is delivered.", [TEXT],
                    set(), None) is None                                    # "no person shall ... unless"
    r = t1.check("The Collector may not only refer the award but also hear objections.",
                 src + ["The Collector shall hear objections."], set(), None)
    assert not (r or "").startswith("T1_EXCLUSIVE")                      # "not only" is not exclusive


def test_a_claim_cut_just_short_of_the_limit_is_refused_too():
    """the decoder's limit counts escapes and soft hyphens: assembly-2 held 15 claims cut at 398-399 characters"""
    cut = ("Under the Act a licence may be cancelled for breach of its conditions and the Regula " * 6)[:MAX_CLAIM_CHARS - 1]
    assert not cut.endswith(".") and any("cut off" in e for e in t0.support_errors(_draft(cut), _packet()))
    whole = cut[:MAX_CLAIM_CHARS - 3].rstrip() + "."
    assert not any("cut off" in e for e in t0.support_errors(_draft(whole), _packet()))


def test_a_claim_dropping_its_quotes_subject_to_qualifier_is_caught():
    """D-307: read in the training set: "Subject to sections 10 and 13, the Court may ... award mesne profits" became
    an unqualified rule. Boilerplate and "a person subject to this Act" are not qualifiers"""
    from nizam.generation.t1 import dropped_qualifier
    q = ["Subject to sections 10 and 13, the Court may, at the time of final settlement, award mesne profits"]
    assert dropped_qualifier("The Court may award mesne profits at the final settlement.", q)
    assert dropped_qualifier("Subject to two other provisions, the Court may award mesne profits.", q) is None
    assert dropped_qualifier("The Board has power to regulate technical education.",
                             ["Subject to the provisions of this Ordinance, the Board shall have power to organize"]) is None
    assert dropped_qualifier("A court-martial trial cannot begin after three years.",
                             ["no trial by Court-martial of any person subject to this Act for any offence"]) is None
    assert dropped_qualifier("A local government may levy the taxes in the schedule.",
                             ["A local government subject to the provisions of any other law may levy"])


def test_the_lesser_intent_of_two_offences_is_no_limit_but_any_other_only_is():
    """D-486: "What is the difference between qatl-i-amd and qatl shibh-i-amd?" was right and refused for its "only" """
    amd = ("Whoever, with the intention of causing death or with the intention of causing bodily injury to a person, by doing an act "
           "which in the ordinary course of nature is likely to cause death, causes the death of such person, is said to commit qatl-i-amd.")
    shibh = ("Whoever, with intent to cause harm to the body or mind of any person, causes the death of that or of any other person by means "
             "of a weapon or an act which in the ordinary course of nature is not likely to cause death is said to commit qatl-shibh-i-amd.")
    said = ("Qatl-i-amd involves intention to cause death, while qatl shibh-i-amd involves {} by means not likely to cause death.")
    for words in ("intent only to cause harm", "only an intent to cause harm"):
        assert t1.check(said.format(words), [amd, shibh], {"fed"}, None) is None, words
    for wrong in ("Qatl shibh-i-amd involves intent only to cause harm.",                      # nothing is set beside it
                  "Qatl-i-amd is punished, while qatl shibh-i-amd is tried only by a Sessions Court with intent to cause harm."):
        assert t1.check(wrong, [amd, shibh], {"fed"}, None).startswith("T1_EXCLUSIVE"), wrong
