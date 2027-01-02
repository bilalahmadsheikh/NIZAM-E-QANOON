"""D-424 (live, 27 Dec 2026): one slip of copying had refused two whole answers. A quote that stands word for word one
section off, or lacks a small word, is put right from the record; anything more is refused as before."""
from __future__ import annotations

from nizam.generation import t0
from nizam.generation.packet import EvidencePacket, PacketItem

LAW = ("(1) If personal injury is caused to a workman by accident arising out of and in the course of his employment, his "
       "employer shall be liable to pay compensation in accordance with the provisions of this Chapter: Provided that "
       "the employer shall not be so liable for any injury which does not result in disablement exceeding four days.")
NEXT = "(2) The provisions of this section shall apply to every person who makes a demand in the presence of two witnesses."


def _p(*others):
    items = [PacketItem(kind="provision", role="governing", key="u1", label="Workmen's Compensation Act, 1923, s. 3", text=LAW,
                        reads=("u1",)),
             PacketItem(kind="provision", role="governing", key="u2", label="Workmen's Compensation Act, 1923, s. 4", text=NEXT,
                        reads=("u2",)), *others]
    return EvidencePacket(question="q", as_of="2026-12-27", territory="punjab", jurisdictions=("fed",), items=tuple(items))


def _d(quote, handle="E1"):
    return {"blocks": [{"block_id": "B1", "kind": "rule", "claims": [
        {"claim_id": "C1", "text": "x", "support": [{"handle": handle, "role": "primary", "quote": quote, "span": None}]}]}]}


def _mend(quote, handle="E1", p=None):
    d, done = t0.mend_quotes(_d(quote, handle), p or _p())
    return d["blocks"][0]["claims"][0]["support"][0], done


def test_a_dropped_small_word_takes_the_laws_own_words():
    s, done = _mend("If personal injury is caused to a workman by accident arising out of and in the course of employment, his "
                    "employer shall be liable to pay compensation in accordance with the provisions of this Chapter")
    assert "in the course of his employment, his employer" in s["quote"] and s["quote"] in LAW and done[0][0] == "C1"


def test_words_that_stand_in_the_section_beside_it_cite_that_section():
    s, done = _mend("shall apply to every person who makes a demand in the presence of two witnesses")
    assert s["handle"] == "E2" and "E2, not E1" in done[0][1]


def test_what_is_not_a_slip_of_copying_is_left_to_be_refused():
    base = "injury is caused to a workman by accident arising out of and in the course of his employment, his employer {} pay"
    for changed in (base.format("may be liable to"), base.format("shall not be liable to"),
                    "the employer shall be so liable for any injury which does not result in disablement exceeding four days",
                    "the employer shall not be so liable for any injury which does not result in disablement exceeding six days",
                    "his employment, his employer"):
        s, done = _mend(changed)
        assert done == () and s["quote"] == changed and s["handle"] == "E1", changed


def test_another_laws_words_or_two_places_are_not_a_slip():
    q = "shall apply to every person who makes a demand in the presence of two witnesses"
    twin = PacketItem(kind="provision", role="governing", key="u3", label="Workmen's Compensation Act, 1923, s. 5", text=NEXT, reads=("u3",))
    assert _mend(q, p=_p(twin))[1] == ()
    p = EvidencePacket(question="q", as_of="2026-12-27", territory="punjab", jurisdictions=("fed",), items=(
        PacketItem(kind="provision", role="governing", key="u1", label="Factories Act, 1934, s. 3", text=LAW, reads=("u1",)),
        PacketItem(kind="provision", role="governing", key="u2", label="Mines Act, 1923, s. 4", text=NEXT, reads=("u2",))))
    assert _mend(q, p=p)[1] == ()


def test_the_other_print_of_the_same_act_is_cited_when_the_words_are_its_own():
    """D-493: two prints of the Anti-Terrorism Act, 1997 differ in s. 21H's proviso; the writer quoted one and named the other."""
    q = "shall apply to every person who makes a demand in the presence of two witnesses"
    at = lambda law: PacketItem(kind="provision", role="governing", key=law, label=f"{law}, s. 21H", text=NEXT, reads=(law,))      # noqa: E731
    mine = PacketItem(kind="provision", role="governing", key="u1", label="Anti-terrorism Act, 1997, s. 21H", text=LAW, reads=("u1",))
    packet = lambda *items: EvidencePacket(question="q", as_of="2026-12-27", territory="punjab", jurisdictions=("fed",), items=(mine, *items))   # noqa: E731
    s, done = _mend(q, p=packet(at("Anti-Terrorism Act, 1997")))
    assert s["handle"] == "E2" and done
    assert _mend(q, p=packet(at("Azad Jammu and Kashmir Anti Terrorism Act, 2014")))[1] == ()       # another law
