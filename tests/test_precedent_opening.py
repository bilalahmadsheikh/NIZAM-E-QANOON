"""D-280: a judgment enters the packet with its opening paragraphs (its situation) before the paragraph that reads the
law; judgment-only instructions are compiled only into a prompt whose packet holds a judgment (D-275), so a
statute-only prompt is unchanged."""
from __future__ import annotations

from datetime import date

import pytest

from nizam.domain.precedent import PrecedentContext, PrecedentItem
from nizam.domain.precedent.packet import packet_items
from nizam.generation.contracts import GenerationRequest
from nizam.generation.packet import EvidencePacket, PacketItem
from nizam.generation.prompt import (JUDGMENT_SECTION, JUDGMENT_SECTION_VERSION, POLICY, POLICY_VERSION,
                                     compile_prompt)

S8 = ("The Federal Government may cancel a passport after giving the holder a notice to show cause why it should not "
      "be cancelled.")
HELD = "The passport could be cancelled only after issuing that person a show cause notice in terms of sub-section (2)."
FACTS1 = "The petitioner seeks the removal of his name from the Exit Control List and the unblocking of his passport."


def _item(opening=()):
    return PrecedentItem(judgment_id="j1", paragraph_id="p9", citation="High Court of Sindh, C.P. 1/2024, para 9",
                         court="High Court of Sindh", decided_on=date(2024, 5, 2), decided_no_later_than=None,
                         text=HELD, score=0.9, generators=("dense",), authority={"status": "binding"},
                         interprets={}, awaiting_review=(), opening=opening)


def _ctx(*items):
    return PrecedentContext(question="q", as_of=date(2026, 12, 6), forum=None, items=items, seed={}, coverage=[],
                            gated=True)


def _packet(extra=()):
    law = PacketItem(kind="provision", role="governing", key="s8", label="Passports Act, 1974, s. 8", text=S8,
                     unit_id="u8", version_ids=("v8",))
    return EvidencePacket(question="Can my passport be cancelled without hearing me?", as_of=date(2026, 12, 6),
                          territory="sindh", jurisdictions=("sindh", "fed"), items=(law, *extra))


def test_opening_paragraphs_come_first_and_the_matched_one_is_not_repeated():
    it = _item(opening=(dict(paragraph_id="p1", citation="High Court of Sindh, C.P. 1/2024, para 1", text=FACTS1),
                        dict(paragraph_id="p9", citation="High Court of Sindh, C.P. 1/2024, para 9", text=HELD)))
    items = packet_items(_ctx(it))
    assert [(x.role, x.key) for x in items] == [("facts", "p1"), ("interpretation", "p9")]
    assert items[0].label.endswith("para 1") and items[0].judgment_id == "j1"
    assert dict(items[0].facts)["authority_for_this_forum"] == "binding"


def test_an_item_without_an_opening_still_gives_its_paragraph():
    (x,) = packet_items(_ctx(_item()))
    assert (x.role, x.key) == ("interpretation", "p9")


def test_facts_is_a_judgment_role_only():
    PacketItem(kind="judgment_paragraph", role="facts", key="k", label="l", text="t")
    with pytest.raises(ValueError):
        PacketItem(kind="provision", role="facts", key="k", label="l", text="t")


def test_a_statute_only_prompt_has_no_judgment_section_and_keeps_its_policy_version():
    pr = compile_prompt(GenerationRequest(request_id="r", task="legal_answer", packet=_packet()))
    system = pr.messages[0]["content"]
    assert JUDGMENT_SECTION not in system
    from nizam.generation.prompt import AUDIENCE_ANSWER, AUDIENCE_VERSION
    assert system.startswith(POLICY + AUDIENCE_ANSWER["citizen"] + "\nOutput schema (")      # D-308: default audience
    assert pr.policy_version == f"{POLICY_VERSION}+{AUDIENCE_VERSION}-citizen"


def test_a_prompt_with_a_judgment_carries_the_section_and_says_so():
    extra = packet_items(_ctx(_item(opening=(dict(paragraph_id="p1", citation="c1", text=FACTS1),))))
    pr = compile_prompt(GenerationRequest(request_id="r", task="legal_answer", packet=_packet(extra)))
    system = pr.messages[0]["content"]
    from nizam.generation.prompt import AUDIENCE_ANSWER, AUDIENCE_VERSION
    assert system.startswith(POLICY + JUDGMENT_SECTION + AUDIENCE_ANSWER["citizen"] + "\nOutput schema (")
    assert pr.policy_version == f"{POLICY_VERSION}+{JUDGMENT_SECTION_VERSION}+{AUDIENCE_VERSION}-citizen"
    user = pr.messages[1]["content"]
    assert "judgment_paragraph facts" in user and "judgment_paragraph interpretation" in user
