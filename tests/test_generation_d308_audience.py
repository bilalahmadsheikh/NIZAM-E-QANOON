"""D-308: four audiences (citizen, lawyer, judge, student). Each compiles its own section into the policy; the packet,
schema, evidence and checks are identical across modes; the legacy levels compile none, so a run recorded before
D-308 replays byte-identically."""
from __future__ import annotations

import pytest

from nizam.generation.contracts import READING_LEVELS, GenerationRequest
from nizam.generation.prompt import AUDIENCE_ANSWER, AUDIENCE_SUMMARY, AUDIENCE_VERSION, POLICY, compile_prompt

from test_generation_g0 import _packet


@pytest.mark.parametrize("mode", READING_LEVELS)
def test_each_audience_adds_only_its_section(mode):
    base = compile_prompt(GenerationRequest(request_id="r", task="legal_answer", packet=_packet(with_judgment=False),
                                            reading_level="plain"))
    pr = compile_prompt(GenerationRequest(request_id="r", task="legal_answer", packet=_packet(with_judgment=False),
                                          reading_level=mode))
    assert AUDIENCE_ANSWER[mode] in pr.messages[0]["content"]
    assert pr.messages[0]["content"].replace(AUDIENCE_ANSWER[mode], "") == base.messages[0]["content"]
    assert pr.json_schema == base.json_schema                                      # the same answer contract
    evidence = lambda p: p.messages[1]["content"].split("EVIDENCE:")[1]
    assert evidence(pr) == evidence(base)                                          # the same evidence
    assert pr.policy_version.endswith(f"+{AUDIENCE_VERSION}-{mode}")
    for other in set(READING_LEVELS) - {mode}:
        assert AUDIENCE_ANSWER[other] not in pr.messages[0]["content"]


def test_the_legacy_levels_compile_no_audience_and_the_default_is_citizen():
    legacy = compile_prompt(GenerationRequest(request_id="r", task="legal_answer", packet=_packet(with_judgment=False),
                                              reading_level="plain"))
    assert legacy.messages[0]["content"].startswith(POLICY + "\nOutput schema (")
    assert GenerationRequest(request_id="r", task="legal_answer", packet=_packet()).reading_level == "citizen"
    with pytest.raises(ValueError):
        GenerationRequest(request_id="r", task="legal_answer", packet=_packet(), reading_level="child")


def test_every_audience_keeps_the_policys_rules_and_never_invites_advice():
    for mode in READING_LEVELS:
        for text in (AUDIENCE_ANSWER[mode], AUDIENCE_SUMMARY[mode]):
            assert "quote first" in text and "no advice" in text
            assert "you should" not in text.replace('never "you should"', "")
