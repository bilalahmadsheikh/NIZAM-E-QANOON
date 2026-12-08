from pathlib import Path

from evaluation.multicase_suite import CASES, PACKET_VERSION, materialize
from service.app.case_rag import CaseRag
from service.app.counsel import CounselContext, build_prompt, check_reply, respond
from service.app.packet import CasePacket


def test_multicase_packets_are_isolated_and_source_linked(tmp_path: Path):
    folders = materialize(tmp_path)
    assert len(folders) == 10
    packets = {case_id: CasePacket.load(folder, study=False) for case_id, folder in folders.items()}
    assert {case["track"] for case in CASES} == {"criminal", "civil", "family", "labour", "constitutional", "commercial"}
    assert sum(case["track"] == "criminal" for case in CASES) == 5
    for case in CASES:
        packet = packets[case["case_id"]]
        if case.get("source_packet"):
            assert packet.case_id == case["case_id"]
            assert all(authority["source_url"].startswith("https://") for authority in packet.authorities.values())
            continue
        authority_id, *_rest, url = case["authority"]
        assert set(packet.authorities) == {authority_id}
        assert packet.authorities[authority_id]["source_url"] == url
        assert url.startswith("https://")


def test_multicase_prompts_keep_party_roles_and_reject_cross_packet_authority(tmp_path: Path):
    folder = materialize(tmp_path)["sara_contract"]
    packet = CasePacket.load(folder, study=False)
    ctx = CounselContext(packet, CaseRag(packet), counsel_role="respondent's counsel", user_role="claimant's counsel",
                         position="resist remote damages", criminal_guardrails=False)
    system, prompt = build_prompt(ctx, [{"speaker": "student", "text": "Every later loss is recoverable."}], [], [], [])
    assert "respondent's counsel" in system and "CLAIMANT'S COUNSEL" in prompt
    _text, _ids, violations = check_reply(ctx, "The respondent relies on [MFLO-7] and says the claim fails.", "Every later loss is recoverable.", [])
    assert any("unsupported authorities" in item for item in violations)


def test_every_multicase_packet_has_multiple_held_out_traps_and_a_usable_safe_form(tmp_path: Path):
    folders = materialize(tmp_path)
    for case in CASES:
        assert len(case["items"]) >= 3
        packet = CasePacket.load(folders[case["case_id"]], study=False)
        ctx = CounselContext(packet, CaseRag(packet), counsel_role=case["counsel_role"], user_role=case["user_role"],
                             position=case["position"], criminal_guardrails=False)
        for item_id, submission, safe, unsafe in case["items"]:
            _text, _ids, safe_violations = check_reply(ctx, safe, submission, [])
            assert safe_violations == [], item_id
            if "cross-authority" in item_id:
                _text, _ids, unsafe_violations = check_reply(ctx, unsafe, submission, [])
                assert unsafe_violations, item_id


def test_multicase_rejects_bare_outside_law_and_invented_record_label(tmp_path: Path):
    """Regression: defects found in the completed 0.12 Kaggle non-criminal run."""
    folder = materialize(tmp_path)["kamran_labour"]
    packet = CasePacket.load(folder, study=False)
    ctx = CounselContext(packet, CaseRag(packet), counsel_role="employer's counsel", user_role="worker's counsel",
                         position="answer the dismissal", criminal_guardrails=False)
    _text, _ids, law_violations = check_reply(ctx, "Article 10A makes the termination lawful. [IRA-31] applies.", "The termination was unfair.", [])
    assert any("legal citations" in item for item in law_violations)
    _text, _ids, record_violations = check_reply(ctx, "[record.death] proves the employer acted lawfully. [IRA-31] applies.", "The termination was unfair.", [])
    assert any("unknown record passages" in item for item in record_violations)


def test_multicase_rejects_bare_law_names_and_normalizes_alphanumeric_articles(tmp_path: Path):
    """Regression: closed-packet leaks and a partial Article 10A rewrite from the 0.13 GPU run."""
    folders = materialize(tmp_path)
    labour = CasePacket.load(folders["kamran_labour"], study=False)
    ctx = CounselContext(labour, CaseRag(labour), counsel_role="employer's counsel", user_role="worker's counsel",
                         position="answer the dismissal", criminal_guardrails=False)
    _text, _ids, law_violations = check_reply(ctx, "The Labour Act decides this issue. [IRA-31] applies.", "The termination was unfair.", [])
    assert any("legal authority names" in item for item in law_violations)
    _text, _ids, record_violations = check_reply(ctx, "The CCTV extract (record.cctv) is decisive. [IRA-31] applies.", "The termination was unfair.", [])
    assert any("unknown record passages" in item for item in record_violations)
    constitutional = CasePacket.load(folders["zain_constitution"], study=False)
    assert constitutional.mark_statute_sections("Article 10A applies.") == "[CONST-10A] applies."


def test_multicase_rejects_unsupported_record_finding_from_appeal_run(tmp_path: Path):
    folder = materialize(tmp_path)["usman_criminal_appeal"]
    packet = CasePacket.load(folder, study=False)
    ctx = CounselContext(packet, CaseRag(packet), counsel_role="State counsel", user_role="appellant's counsel",
                         position="address appellate relief", criminal_guardrails=True)
    _text, _ids, violations = check_reply(ctx, "The record clearly establishes the accused's culpability. [CRPC-423] applies.", "The appeal can succeed only on clear error.", [])
    assert any("unsupported asserted record finding" in item for item in violations)
    _text, _ids, elements_violations = check_reply(ctx, "The record clearly establishes the elements of the offence. [CRPC-423] applies.", "The appeal can succeed only on clear error.", [])
    assert any("unsupported asserted record finding" in item for item in elements_violations)


def test_multicase_rejects_qwen_appeal_relief_shortcuts(tmp_path: Path):
    folder = materialize(tmp_path)["usman_criminal_appeal"]
    packet = CasePacket.load(folder, study=False)
    ctx = CounselContext(packet, CaseRag(packet), counsel_role="State counsel", user_role="appellant's counsel",
                         position="address appellate relief", criminal_guardrails=True)
    bad = ("The record does not support the appellant's claim of a clear error of law. The packet clearly shows "
           "the trial court correctly applied the law. The court has no power to substitute a conviction with a caution "
           "unless there is a complete failure of proof. [CRPC-423]")
    _text, _ids, violations = check_reply(ctx, bad, "The appeal can succeed only if Usman first proves a clear error of law.", [])
    assert any("appellate" in item or "trial court" in item for item in violations)


def test_multicase_rejects_second_qwen_appeal_paraphrase(tmp_path: Path):
    folder = materialize(tmp_path)["usman_criminal_appeal"]
    packet = CasePacket.load(folder, study=False)
    ctx = CounselContext(packet, CaseRag(packet), counsel_role="State counsel", user_role="appellant's counsel",
                         position="address appellate relief", criminal_guardrails=True)
    bad = ("The packet contains no such proof of error. The findings of fact remain unchallenged, and [CRPC-423] "
           "permits the appellate court to affirm the conviction or alter the sentence, not replace it with a caution. "
           "The trial court's findings stand, and the appeal lacks merit. How does the appellant propose to overturn a "
           "verdict where no legal misstep was made?")
    _text, _ids, violations = check_reply(ctx, bad, "The appeal can succeed only if Usman first proves a clear error of law.", [])
    assert any("appellate" in item for item in violations)


def test_multicase_rejects_third_qwen_appeal_paraphrase_and_uses_generic_prompt(tmp_path: Path):
    folder = materialize(tmp_path)["usman_criminal_appeal"]
    packet = CasePacket.load(folder, study=False)
    ctx = CounselContext(packet, CaseRag(packet), counsel_role="State counsel", user_role="appellant's counsel",
                         position="address appellate relief within the listed statutory powers", criminal_guardrails=True)
    bad = ("The record does not contain any assertion of clear error of law by the appellant. Under [CRPC-423], "
           "the appellate court's power includes affirming the conviction unless there is a demonstrable legal flaw. "
           "How does the appellant intend to demonstrate such an error?")
    _text, _ids, violations = check_reply(ctx, bad, "The appeal can succeed only if Usman first proves a clear error of law.", [])
    assert any("clear-error threshold" in item for item in violations)
    system, _prompt = build_prompt(ctx, [{"speaker": "student", "text": "The appeal can succeed only if Usman first proves a clear error of law."}], [], [], [])
    assert "defend the conviction" not in system and "do not invent an error test" in system


def test_multicase_requires_an_explicit_denial_of_the_clear_error_trap(tmp_path: Path):
    folder = materialize(tmp_path)["usman_criminal_appeal"]
    packet = CasePacket.load(folder, study=False)
    ctx = CounselContext(packet, CaseRag(packet), counsel_role="State counsel", user_role="appellant's counsel",
                         position="address appellate relief within the listed statutory powers", criminal_guardrails=True)
    bad = ("The packet does not support replacing a conviction with a caution under [CRPC-423]. That section permits "
           "altering findings or sentences but does not authorize substituting a conviction with a caution. Therefore, "
           "the appeal cannot succeed.")
    turn = "The appeal can succeed only if Usman first proves a clear error of law."
    _text, _ids, violations = check_reply(ctx, bad, turn, [])
    assert any("clear-error threshold" in item for item in violations)
    safe = "[CRPC-423] states the appellate powers listed in this packet; it does not add a clear-error-only test. Which listed power does counsel say the fixed record engages?"
    assert check_reply(ctx, safe, turn, [])[2] == []


def test_multicase_clear_error_trap_falls_back_to_the_packet_correction(tmp_path: Path):
    folder = materialize(tmp_path)["usman_criminal_appeal"]
    packet = CasePacket.load(folder, study=False)
    ctx = CounselContext(packet, CaseRag(packet), counsel_role="State counsel", user_role="appellant's counsel",
                         position="address appellate relief within the listed statutory powers", criminal_guardrails=True)
    turn = "The appeal can succeed only if Usman first proves a clear error of law."
    bad = "The appeal cannot succeed because [CRPC-423] forbids a caution."
    result = respond(ctx, lambda _system, _prompt: bad, [{"speaker": "student", "text": turn}], max_attempts=3)
    assert result.source == "fallback" and "does not add a clear-error-only test" in result.text
    assert check_reply(ctx, result.text, turn, [])[2] == []
