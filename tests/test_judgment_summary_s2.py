"""D-289, slice S-2: the checks a judgment summary passes. T0 (quotes located, each block on its kind of evidence), T1
(numbers, modality, negation against the cited paragraphs; the answers' applies check does not apply) and the summary
gate (facts and holding required; "held" only in holding)."""
from __future__ import annotations

import json
from datetime import date

from nizam.generation import t1, t4
from nizam.generation.contracts import Draft, GenerationFailure, GenerationRequest
from nizam.generation.draft import propose
from nizam.generation.packet import EvidencePacket, PacketItem
from nizam.generation.providers.fake import ScriptedProvider
from nizam.generation.render import render

P1 = "The petitioner, a tenant of a shop, challenges the eviction order passed by the Rent Controller."
P2 = "We are of the view that the landlord proved his bona fide personal need, so the eviction order is upheld."
P3 = "The tenant shall vacate the shop within sixty days of this judgment."
S13 = "A landlord may seek eviction of a tenant on the ground of bona fide personal need."
TEXT = {"p1": P1, "p2": P2, "p3": P3}


def _packet():
    items = (PacketItem(kind="judgment_paragraph", role="paragraph", key="p1", label="HC, C.P. 1/2024, para 1",
                        text=P1, judgment_id="j1"),
             PacketItem(kind="judgment_paragraph", role="paragraph", key="p2", label="HC, C.P. 1/2024, para 2",
                        text=P2, judgment_id="j1"),
             PacketItem(kind="judgment_paragraph", role="paragraph", key="p3", label="HC, C.P. 1/2024, para 3",
                        text=P3, judgment_id="j1"),
             PacketItem(kind="provision", role="reference", key="s13", label="Rent Ordinance, s. 13", text=S13,
                        unit_id="u13", version_ids=("v13",)))
    return EvidencePacket(question="Summarise this judgment.", as_of=date(2024, 1, 1), territory=None,
                          jurisdictions=(), items=items)


class Reader:
    def live_versions(self, packet, version_ids):
        return set(version_ids)

    def paragraphs(self, keys):
        return {k: {"text": TEXT[k], "source_url": None} for k in keys}


def _claim(cid, text, *sup):
    return {"claim_id": cid, "support": [{"handle": h, "role": "primary", "quote": q} for h, q in sup], "text": text}


def _good():
    return {"blocks": [
        {"block_id": "B1", "kind": "case_facts", "claims": [
            _claim("C1", "A tenant of a shop challenged an eviction order passed by the Rent Controller.",
                   ("E1", "challenges the eviction order passed by the Rent Controller"))]},
        {"block_id": "B2", "kind": "holding", "claims": [
            _claim("C2", "The court held that the landlord proved his bona fide personal need and upheld the eviction.",
                   ("E2", "the landlord proved his bona fide personal need"))]},
        {"block_id": "B3", "kind": "law_applied", "claims": [
            _claim("C3", "The court applied the provision allowing eviction for a landlord's bona fide personal need.",
                   ("E4", "seek eviction of a tenant on the ground of bona fide personal need"),
                   ("E2", "proved his bona fide personal need"))]},
        {"block_id": "B4", "kind": "outcome", "claims": [
            _claim("C4", "The tenant was directed to vacate the shop within sixty days.",
                   ("E3", "shall vacate the shop within sixty days"))]}]}


def _run(reply):
    p = _packet()
    out = propose(GenerationRequest(request_id="r", task="judgment_summary", packet=p),
                  ScriptedProvider(json.dumps(reply)))
    if not isinstance(out, Draft):
        return out, None
    r = t4.register(t1.apply(render(out, p, Reader()), p))
    return t4.gate(r, p), r


def _reason(r, cid):
    return next(c.reason for c in r.claims if c.claim_id == cid)


def test_a_faithful_summary_verifies():
    out, r = _run(_good())
    assert isinstance(out, t4.VerifiedAnswer), out
    assert [b.kind for b in out.blocks] == ["case_facts", "holding", "law_applied", "outcome"]


def test_an_invented_quote_refuses_the_whole_summary():
    reply = _good()
    reply["blocks"][1]["claims"][0]["support"][0]["quote"] = "the landlord proved his need beyond doubt"
    out, _ = _run(reply)
    assert isinstance(out, GenerationFailure) and out.code == "SUPPORT_INVALID"


def test_held_outside_the_holding_is_rejected_and_facts_are_then_missing():
    reply = _good()
    reply["blocks"][0]["claims"][0]["text"] = "The court held that a tenant challenged the eviction order."
    out, r = _run(reply)
    assert _reason(r, "C1").startswith("T4_HELD_OUTSIDE_HOLDING")
    assert isinstance(out, t4.AnswerIncomplete) and "no verified case_facts claim" in out.reasons


def test_law_applied_must_cite_a_provision_and_other_blocks_the_judgment():
    reply = _good()
    reply["blocks"][2]["claims"][0]["support"] = reply["blocks"][2]["claims"][0]["support"][1:]
    out, _ = _run(reply)
    assert isinstance(out, GenerationFailure) and "law_applied claim cites no provision" in out.detail
    reply = _good()
    reply["blocks"][1]["claims"][0]["support"] = [{"handle": "E4", "role": "primary",
                                                    "quote": "seek eviction of a tenant"}]
    out, _ = _run(reply)
    assert isinstance(out, GenerationFailure) and "cites none of the judgment's paragraphs" in out.detail


def test_a_summary_without_its_holding_is_incomplete():
    reply = _good()
    reply["blocks"] = [b for b in reply["blocks"] if b["kind"] != "holding"]
    out, _ = _run(reply)
    assert isinstance(out, t4.AnswerIncomplete) and "no verified holding claim" in out.reasons


def test_a_number_the_judgment_does_not_state_is_rejected_and_applies_is_not_used():
    reply = _good()
    reply["blocks"][3]["claims"][0]["text"] = "The tenant was directed to vacate the shop within ninety days."
    out, r = _run(reply)
    assert _reason(r, "C4").startswith("T1_QUANTITY")
    assert all(not (c.reason or "").startswith("T1_APPLIES") for c in r.claims)
    assert isinstance(out, t4.VerifiedAnswer)                     # the outcome is optional; facts and holding stand
