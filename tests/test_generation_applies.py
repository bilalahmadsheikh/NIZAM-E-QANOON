"""D-282: the "applies" check (ANSWER-COMPOSITION stage 6, check 3(a)). A claim about a judgment stands only if the
judgment reads a provision the answer's own surviving rule claims cite; a statute-only draft is checked exactly as
before."""
from __future__ import annotations

import json
from dataclasses import replace

from nizam.generation import t1, t4
from nizam.generation.packet import EvidencePacket
from nizam.generation.render import render

from test_generation_g0 import _packet, _reply
from test_generation_g1_render import FakeReader, _draft


def _rendered(packet: EvidencePacket, reply: dict):
    return t1.apply(render(_draft(reply, packet), packet, FakeReader()), packet)


def _with_reads(packet: EvidencePacket, reads: tuple) -> EvidencePacket:
    items = tuple(replace(i, reads=reads) if i.kind == "judgment_paragraph" else i for i in packet.items)
    return replace(packet, items=items)


def _status(r, claim_id):
    return next((c.status, c.reason) for c in r.claims if c.claim_id == claim_id)


def test_a_judgment_that_reads_the_rules_provision_stands():
    r = _rendered(_packet(), _reply())
    assert _status(r, "C3") == ("rendered", None)


def test_a_judgment_on_another_provision_is_rejected_and_the_answer_stands_without_it():
    p = _with_reads(_packet(), ("u171e",))          # it cites s.171E; the reply's rule claim cites s.161 only
    reply = _reply()
    reply["blocks"][1]["kind"] = "rule"            # the governing rule T4 requires (as test_generation_g2_t4 does)
    r = _rendered(p, reply)
    status, why = _status(r, "C3")
    assert status == "rejected" and why.startswith("T1_APPLIES")
    assert _status(r, "C2") == ("rendered", None)
    out = t4.gate(t4.register(r), p)
    assert isinstance(out, t4.VerifiedAnswer)        # the judgment was optional; the law answer survives


def test_a_judgment_with_no_recorded_reading_is_rejected():
    r = _rendered(_with_reads(_packet(), ()), _reply())
    assert _status(r, "C3")[1].startswith("T1_APPLIES")


def test_a_rule_claim_rejected_by_t1_does_not_count_for_the_judgment():
    reply = _reply()
    reply["blocks"][1]["claims"][0]["text"] = ("If a public servant accepted the payment, the provision allows "
                                               "imprisonment for up to seven years.")          # T1_QUANTITY
    r = _rendered(_packet(), reply)
    assert _status(r, "C2")[1].startswith("T1_QUANTITY")
    assert _status(r, "C3")[1].startswith("T1_APPLIES")


def test_a_statute_only_draft_keeps_its_order_and_verdicts():
    p = _packet(with_judgment=False)
    reply = _reply()
    reply["blocks"] = reply["blocks"][:2]
    r = _rendered(p, reply)
    assert [v[0] for v in r.verdicts if v[1] == "T1"] == ["C1", "C2"]
    assert all(v[2] == "pass" for v in r.verdicts if v[1] == "T1")
    json.dumps([list(v) for v in r.verdicts])
