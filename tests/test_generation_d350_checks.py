"""D-350: the checks' false rejections left on golden dev after T1/2 (D-349), read answer by answer. Each rule is tested
on the faithful reply it was wrongly refusing (the law's words exactly as served) and on a wrong one it must still
refuse. The conflict disclosure from the link record is tested in test_generation_g2_t4.py."""
from __future__ import annotations

import json
from datetime import date

from nizam.generation import t0, t1
from nizam.generation.contracts import Draft, GenerationFailure, GenerationRequest
from nizam.generation.draft import propose
from nizam.generation.packet import EvidencePacket, PacketItem
from nizam.generation.providers.fake import ScriptedProvider
from nizam.generation.render import render

# the record's own extraction, as served to the writer (golden dev)
HARASSMENT = ("5. The Inquiry Committee shall have power,-\n    (a) to summon and enforce attendanceof any person and "
              "examine himon oath;\n    (b) to require the discovery and production of any document;")
BAILMENT = ("148. Explanation —If a person already in possession of the goods of another contracts to hold them as a "
            "bailee, he thereby becomes the bailee, and the owner becomes the bailor, of such goods al- though they may "
            "not have been delivered by way of bailment.")
PASSPORTS = ("(c) The Additional Secretary of the Division concerned in case of category „A‟ and Director General in case "
             "of category „B‟ may consider omission of name of any person from such list on appeal even before the "
             "normal period of five years; and")
HINDU = ("15. (1) on the ground that they have.been living separately for a period of one year or more, that they have "
         "not been able to live together")
FOREIGNERS = ("3. Power to make orders.\n  (1) The 1[Federal Government] may by order2 make provision, either generally or "
              "with respect to all foreigners, for prohibiting, regulating or restricting the entry of foreigners into "
              "3[Pakistan] or their departure therefrom")
COPYRIGHT_FEE = "(6) For an application for registration of copyright in a musical work - 5.00 per work."
ART103 = ("103. By a 2[Muslim] for exigible dower (mu’ajjal). 1[Three years] When the dower is demanded and refused, or "
          "(where, during the continuance of the marriage, no such demand has been made) when the marriage is dissolved "
          "by death or divorce.")
SCHEDULE = "THE SCHEDULE 1. Dissolution of marriage. 2. Dower. 3. Maintenance. 4. Restitution of conjugal rights."


def test_a_quote_is_found_past_the_records_joined_and_split_words():
    for quote, law in [
            ("to summon and enforce attendance of any person and examine him on oath", HARASSMENT),
            ("of such goods although they may not have been delivered by way of bailment", BAILMENT),
            ("Director General in case of category 'B' may consider omission of name of any person", PASSPORTS),
            ("they have been living separately for a period of one year or more", HINDU),
            ("The Federal Government may by order make provision, either generally", FOREIGNERS)]:
        span = t0.locate(quote, law)
        assert span is not None, quote
        a, z = span
        assert law[a].isalpha() and law[z - 1].isalnum()            # the record's own words, start to end
    # still refused: a word changed or left out, a quote ending inside the record's word, a number that differs
    assert t0.locate("to summon and compel attendance of any person", HARASSMENT) is None
    assert t0.locate("enforce attendance of any person and examine him", HARASSMENT) is None    # "himon": inside
    assert t0.locate("registration of copyright in a musical work - 500 per work", COPYRIGHT_FEE) is None
    assert t0.locate("registration of copyright in a musical work - 5.00 per work", COPYRIGHT_FEE) is not None
    # a quote's own number always counts: the record's glued footnote number is left out, the quote's never
    assert t0.locate("Federal Government may by order3 make provision", FOREIGNERS) is None
    assert t0.locate("Article 25 of the Constitution", "under Article25 of the Constitution") is not None
    assert t0.locate("Article 26 of the Constitution", "under Article25 of the Constitution") is None
    # a few letters alone could stand anywhere: the letters-only pass needs twelve
    assert t0._locate_letters("in a mu sical", COPYRIGHT_FEE) is None


def _packet(*texts):
    items = tuple(PacketItem(kind="provision", role="governing", key=f"p{i}", label=f"Act, s. {i}", text=t,
                             unit_id=f"u{i}", version_ids=(f"v{i}",)) for i, t in enumerate(texts, 1))
    return EvidencePacket(question="When can a wife claim her dower?", as_of=date(2026, 12, 13), territory=None,
                          jurisdictions=("fed",), items=items)


def _rule(*supports):
    return {"blocks": [{"block_id": "B1", "kind": "rule", "claims": [
        {"claim_id": "C1", "text": "A suit for exigible dower has three years from when it is demanded and refused.",
         "support": [{"handle": h, "role": "primary", "quote": q} for h, q in supports]}]}]}


def test_a_short_quote_beside_a_full_one_is_a_pointer_not_the_claims_ground():
    p = _packet(ART103, SCHEDULE)
    ok = _rule(("E1", "Three years"), ("E1", "When the dower is demanded and refused"))
    assert t0.support_errors(ok, p) == []
    # beside a full quote of another item too (the Family Courts Act's s. 5 with its Schedule's "Maintenance.")
    assert t0.support_errors(_rule(("E1", "When the dower is demanded and refused"), ("E2", "Maintenance.")), p) == []
    # alone it is still too little to rest a claim on
    assert any("fewer than 3" in e for e in t0.support_errors(_rule(("E1", "Three years")), p))
    assert any("fewer than 3" in e for e in t0.support_errors(_rule(("E2", "Dower")), p))
    # beside a full quote that is not found, it anchors nothing
    bad = _rule(("E1", "Four years"), ("E1", "When the dower is demanded and paid"))
    assert any("fewer than 3" in e for e in t0.support_errors(bad, p))
    # a short quote must be found, and must hold a word ("No. " is no pointer)
    assert any("not in E1" in e for e in t0.support_errors(
        _rule(("E1", "Four years"), ("E1", "When the dower is demanded and refused")), p))
    assert any("fewer than 3" in e for e in t0.support_errors(
        _rule(("E1", "No. "), ("E1", "When the dower is demanded and refused")), p))


def test_a_cut_off_question_to_the_reader_is_dropped_and_the_answer_stands():
    from test_generation_g0 import _packet as g0_packet, _reply
    from test_generation_g1_render import FakeReader
    cut = ("Was the property mortgaged to a financial institution under the Financial Institutions (Recovery of "
           "Finances) Ordinance, or under the Naya Pakistan Housing and Development Authority (Mortgage) "
           "Regulations?")[:200]
    assert len(cut) == 200 and t0.cut_question(cut)
    d = _reply()
    d["missing_facts"].append({"fact_id": "F2", "question": cut, "turns_on": ["E1"]})
    p = g0_packet()
    draft = propose(GenerationRequest(request_id="r1", task="legal_answer", packet=p), ScriptedProvider(json.dumps(d)))
    assert isinstance(draft, Draft), draft
    r = render(draft, p, FakeReader())
    assert [f[0] for f in r.missing_facts] == ["F1"]
    assert ("F2", "render", "reject", "QUESTION_CUT_OFF: the question reaches its length limit") in r.verdicts
    assert not t0.cut_question("Was the property mortgaged to a bank?")
    # a claim cut at its limit still refuses the whole reply (D-306): a cut claim can lose its condition
    d2 = _reply()
    d2["blocks"][0]["claims"][0]["text"] = ("The punishment depends on who received the payment and whether " * 8)[:400]
    out = propose(GenerationRequest(request_id="r2", task="legal_answer", packet=p), ScriptedProvider(json.dumps(d2)))
    assert isinstance(out, GenerationFailure)


CHILD = ('2. (a) "child" means a person male or female who is under eighteen years of age; (b) "child marriage" means '
         "a marriage to which either of the contracting party is a child.")


def test_the_readers_age_written_at_or_aged_is_the_readers():
    q = "My cousin's family in Hyderabad wants to marry her off at 16. Is that allowed in Sindh?"
    assert t1.check("A child is a person under eighteen years of age, so a marriage at sixteen is a child "
                    "marriage.", [CHILD], {"sindh"}, None, question=q) is None
    # golden dev S1-C06 said more: "is not allowed" is in no definition it cites, and the negation check still says so
    assert t1.check("No, a child is a person under eighteen years of age, so a marriage at sixteen is a child "
                    "marriage and is not allowed.", [CHILD], {"sindh"}, None, question=q).startswith("T1_NEGATION")
    assert t1.check("A child is a person under eighteen, so a girl aged sixteen is a child.", [CHILD], {"sindh"},
                    None, question=q) is None
    # never as the law's value, never beside nothing of the law's, never an age the question did not give
    assert t1.check("The law allows a marriage at sixteen.", [CHILD], {"sindh"}, None,
                    question=q).startswith("T1_QUANTITY")
    assert t1.check("The minimum age is sixteen and a child is under eighteen.", [CHILD], {"sindh"}, None,
                    question=q).startswith("T1_QUANTITY")
    assert t1.check("A child is under eighteen, so a marriage at fifteen is a child marriage.", [CHILD], {"sindh"},
                    None, question=q).startswith("T1_QUANTITY")
