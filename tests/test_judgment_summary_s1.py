"""D-288, slice S-1: the judgment-summary task's contract, prompt and packet. Its schema and policy are its own; the
legal answer's are unchanged."""
from __future__ import annotations

import json
from datetime import date

import pytest

from nizam.generation.contracts import (SCHEMA_VERSION, SUMMARY_SCHEMA_VERSION, GenerationRequest, output_model,
                                        output_schema)
from nizam.generation.packet import EvidencePacket, PacketItem
from nizam.generation.prompt import POLICY, SUMMARY_POLICY, SUMMARY_POLICY_VERSION, compile_prompt

PARA1 = "The petitioner, a tenant of a shop, challenges the eviction order passed by the Rent Controller."
PARA2 = "We hold that the landlord proved his bona fide personal need and the eviction order is upheld."


def _summary_packet():
    items = (PacketItem(kind="judgment_paragraph", role="paragraph", key="p1", label="High Court, C.P. 1/2024, para 1",
                        text=PARA1, judgment_id="j1", facts=(("court", "High Court"),)),
             PacketItem(kind="judgment_paragraph", role="paragraph", key="p2", label="High Court, C.P. 1/2024, para 2",
                        text=PARA2, judgment_id="j1", facts=(("court", "High Court"),)))
    return EvidencePacket(question="Summarise this judgment.", as_of=date(2024, 1, 1), territory=None,
                          jurisdictions=(), items=items)


def test_the_summary_schema_has_its_own_blocks_and_requires_quotes():
    s = output_schema(("E1", "E2"), "judgment_summary")
    text = json.dumps(s)
    assert s["$id"] == SUMMARY_SCHEMA_VERSION
    for kind in ("case_facts", "holding", "law_applied", "outcome"):
        assert kind in text
    assert "short_answer" not in text and "missing_facts" not in text
    M = output_model(("E1", "E2"), "judgment_summary")
    with pytest.raises(Exception):          # a support without its quote is refused by the contract itself
        M.model_validate({"blocks": [{"block_id": "B1", "kind": "holding", "claims": [
            {"claim_id": "C1", "support": [{"handle": "E1", "role": "primary"}], "text": "x"}]}]})


def test_the_legal_answers_schema_is_unchanged():
    a = output_schema(("E1", "E2"))
    assert a["$id"] == SCHEMA_VERSION and "short_answer" in json.dumps(a) and "case_facts" not in json.dumps(a)
    assert output_schema(("E1", "E2"), "legal_answer") == a


def test_a_summary_request_needs_a_judgment_and_takes_the_summary_schema_version():
    r = GenerationRequest(request_id="r", task="judgment_summary", packet=_summary_packet())
    assert r.schema_version == SUMMARY_SCHEMA_VERSION
    law_only = EvidencePacket(question="q", as_of=date(2024, 1, 1), territory=None, jurisdictions=(),
                              items=(PacketItem(kind="provision", role="governing", key="s1", label="Act, s. 1",
                                                text="Words of the law here.", unit_id="u1"),))
    with pytest.raises(ValueError):
        GenerationRequest(request_id="r", task="judgment_summary", packet=law_only)


def test_the_summary_prompt_is_the_summary_policy_and_schema_only():
    pr = compile_prompt(GenerationRequest(request_id="r", task="judgment_summary", packet=_summary_packet()))
    system = pr.messages[0]["content"]
    assert system.startswith(SUMMARY_POLICY) and POLICY[:80] not in system
    assert pr.policy_version == SUMMARY_POLICY_VERSION + f"+{__import__('nizam.generation.prompt', fromlist=['x']).AUDIENCE_VERSION}-citizen" and pr.json_schema["$id"] == SUMMARY_SCHEMA_VERSION
    assert "TASK: judgment_summary" in pr.messages[1]["content"]
