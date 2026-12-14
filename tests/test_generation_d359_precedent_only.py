"""D-359 (B3): an answer from judgments alone, the precedent route. The packet holds only the gated precedent
context's paragraphs; the writer is told there is no rule block; T4 requires a verified short answer and a verified
interpretation instead of a rule; the applies check (D-282) steps aside because the precedent gate passed the
judgments for the question itself. A law packet is checked exactly as before."""
from __future__ import annotations

from dataclasses import replace
from datetime import date

import pytest

from nizam.generation import t1, t4
from nizam.generation.contracts import GenerationRequest
from nizam.generation.packet import EvidencePacket, PacketItem, from_precedent, judgments_only
from nizam.generation.prompt import JUDGMENT_SECTION_VERSION, PRECEDENT_ONLY_VERSION, compile_prompt
from nizam.generation.render import render

from test_generation_g0 import PARA, QUOTE_C3, _packet
from test_generation_g1_render import FakeReader, _draft

FACTS = "The appellant, a revenue officer, was found to have accepted money from a landowner for a mutation entry."


def _items(reads=()):
    return (PacketItem(kind="judgment_paragraph", role="facts", key="para0", label="LHC/CRLA/1/2020 para 2",
                       text=FACTS, judgment_id="j1", facts=(("court", "LHC"),), reads=reads),
            PacketItem(kind="judgment_paragraph", role="interpretation", key="para1", label="LHC/CRLA/1/2020 para 7",
                       text=PARA, judgment_id="j1", facts=(("court", "LHC"), ("authority_for_this_forum", "binding")),
                       reads=reads))


def _prec_packet(reads=()):
    return from_precedent("Judgments on section 161 of the Pakistan Penal Code", date(2026, 11, 29), "punjab",
                          ("punjab", "fed"), _items(reads), ("Lahore High Court, 2010-2026",))


def _reply(blocks=None):
    return {"blocks": blocks or [
        {"block_id": "B1", "kind": "short_answer", "claims": [
            {"claim_id": "C1", "text": "In the judgments found, the court treated the offence as complete once the "
                                       "gratification is accepted.",
             "support": [{"handle": "E2", "role": "primary", "quote": QUOTE_C3}], "epistemic": "source_stated",
             "risk_tags": []}]},
        {"block_id": "B2", "kind": "interpretation", "claims": [
            {"claim_id": "C2", "text": "In a case where a revenue officer accepted money from a landowner, the "
                                       "facts are as the judgment records.",
             "support": [{"handle": "E1", "role": "primary", "quote": "accepted money from a landowner"}],
             "epistemic": "source_stated", "risk_tags": []},
            {"claim_id": "C3", "text": "The court held that the offence is complete when the gratification is "
                                       "accepted.",
             "support": [{"handle": "E2", "role": "primary", "quote": QUOTE_C3}], "epistemic": "source_stated",
             "risk_tags": []}]}],
        "missing_facts": []}


def _checked(packet, reply):
    paras = {"para0": {"text": FACTS, "source_url": "https://court.example/j1.pdf"},
             "para1": {"text": PARA, "source_url": "https://court.example/j1.pdf"}}
    return t1.apply(render(_draft(reply, packet), packet, FakeReader(paragraphs=paras)), packet)


def test_the_packet_holds_judgments_only_and_refuses_anything_else():
    p = _prec_packet()
    assert judgments_only(p) and not judgments_only(_packet()) and not judgments_only(_packet(with_judgment=False))
    with pytest.raises(ValueError):
        from_precedent("q", date(2026, 11, 29), None, (), (), ())                      # no gated judgment, no packet
    law = _packet().items[0]
    with pytest.raises(TypeError):
        from_precedent("q", date(2026, 11, 29), None, (), (law,), ())                 # a provision is not this route
    with pytest.raises(ValueError):
        from_precedent("q", date(2026, 11, 29), None, (), _items() + _items()[:1], ())   # a node twice


def test_the_writer_is_told_there_is_no_rule_block():
    pr = compile_prompt(GenerationRequest(request_id="r", task="legal_answer", packet=_prec_packet()))
    system = pr.messages[0]["content"]
    assert f"+{PRECEDENT_ONLY_VERSION}" in pr.policy_version and "there is no rule block" in system
    assert "The statute comes first" not in system                       # the law answer's judgment section is not used
    law = compile_prompt(GenerationRequest(request_id="r", task="legal_answer", packet=_packet()))
    assert f"+{JUDGMENT_SECTION_VERSION}" in law.policy_version   # a law + judgment packet compiles as before


def test_a_precedent_answer_with_a_short_answer_and_an_interpretation_is_verified():
    p = _prec_packet()
    r = _checked(p, _reply())
    assert all(c.status == "rendered" for c in r.claims), [(c.claim_id, c.reason) for c in r.claims]
    out = t4.gate(t4.register(r), p)
    assert isinstance(out, t4.VerifiedAnswer), out


def test_the_applies_check_steps_aside_only_on_the_precedent_route():
    r = _checked(_prec_packet(reads=()), _reply())                     # the judgment reads no provision: still stands
    assert next(c for c in r.claims if c.claim_id == "C3").status == "rendered"
    law = replace(_packet(), items=tuple(replace(i, reads=()) if i.kind == "judgment_paragraph" else i
                                         for i in _packet().items))
    from test_generation_g0 import _reply as law_reply
    lr = _checked(law, law_reply())
    assert next(c for c in lr.claims if c.claim_id == "C3").reason.startswith("T1_APPLIES")   # unchanged for law


def test_without_a_verified_interpretation_the_precedent_answer_is_incomplete():
    reply = _reply()
    reply["blocks"] = reply["blocks"][:1]                               # a short answer and nothing the courts held
    p = _prec_packet()
    out = t4.gate(t4.register(_checked(p, reply)), p)
    assert isinstance(out, t4.AnswerIncomplete) and "no verified interpretation claim" in out.reasons


def test_a_rule_block_citing_a_judgment_is_still_refused():
    from nizam.generation.t0 import support_errors
    reply = _reply()
    reply["blocks"].append({"block_id": "B3", "kind": "rule", "claims": [
        {"claim_id": "C4", "text": "The offence is complete on acceptance.",
         "support": [{"handle": "E2", "role": "primary", "quote": QUOTE_C3}], "epistemic": "source_stated",
         "risk_tags": []}]})
    assert any("provisions only" in e for e in support_errors(reply, _prec_packet()))


def test_an_empty_packet_is_not_a_precedent_route():
    p = EvidencePacket(question="q", as_of=date(2026, 11, 29), territory=None, jurisdictions=(), items=())
    assert not judgments_only(p)
