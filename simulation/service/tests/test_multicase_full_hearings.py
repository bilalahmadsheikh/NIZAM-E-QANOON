"""Every fictional benchmark packet must run as a complete diary hearing."""
from pathlib import Path

from fastapi.testclient import TestClient

from evaluation.multicase_suite import CASES, materialize
from service.app.case_rag import CaseRag
from service.app.config import Settings
from service.app.counsel import CounselContext
from service.app.main import create_app
from service.app.packet import CasePacket
from service.app.verdict import DecisionRules, decide


def _rules(packet: CasePacket) -> DecisionRules:
    authority_id = next(iter(packet.authorities))
    return DecisionRules(
        id="benchmark_merits", title="Educational packet merits rule", version="1.0.0-candidate",
        review_status="Fictional benchmark outcome; not legal advice.", authority_refs=[authority_id],
        standard="The party advancing relief must establish its packet proposition on the fixed record.",
        material_issues=["merits"],
        outcomes={
            "allowed": {"order": "The requested educational relief is allowed.", "provision": "packet merits rule"},
            "dismissed": {"order": "The requested educational relief is dismissed.", "provision": "packet merits rule"},
        },
        rules=[
            {"when": "any_material_not_established", "outcome": "allowed", "explanation": "The fixed record did not establish a material proposition."},
            {"when": "otherwise", "outcome": "dismissed", "explanation": "No material proposition was shown unestablished."},
        ],
    )


def test_every_non_ahmed_packet_has_a_deterministic_win_and_loss_path(tmp_path: Path):
    folders = materialize(tmp_path)
    for case in CASES:
        if case["case_id"] == "ahmed_appeal":
            continue  # Ahmed's full acquittal/dismissal API hearing is covered in test_verdict.py.
        packet = CasePacket.load(folders[case["case_id"]], study=False)
        rules = _rules(packet)
        assert decide(rules, {"merits": "not_established"})["outcome"] == "allowed", case["case_id"]
        assert decide(rules, {"merits": "open"})["outcome"] == "dismissed", case["case_id"]
        ctx = CounselContext(packet, CaseRag(packet), counsel_role=case["counsel_role"], user_role=case["user_role"],
                             position=case["position"], criminal_guardrails=case.get("criminal_guardrails", False))
        # The fixed fact is a supported losing-side challenge; a blank issue remains the opposing win path.
        assert packet.tagged_record["record.fact"] == case["fact"], case["case_id"]
        assert ctx.packet.issues["merits"]["record_refs"] == ["record.fact"], case["case_id"]


def _run_hearing(client: TestClient, case_id: str, first_submission: str) -> dict:
    """Argue every round through the public API, then obtain the delivered verdict."""
    created = client.post("/diaries", json={"case_id": case_id, "user_side": "appellant"})
    assert created.status_code == 200, created.text
    diary_id = created.json()["diary_id"]
    for text in (first_submission, "The fixed packet must control.", "The burden remains on the party seeking relief.",
                 "The Court should decide only on the agreed record.", "Those are the closing submissions."):
        update = client.post(f"/diaries/{diary_id}/turns", json={"text": text})
        assert update.status_code == 200, update.text
    closed = client.get(f"/diaries/{diary_id}?wait=true")
    assert closed.status_code == 200 and closed.json()["status"] == "arguments_closed", closed.text
    verdict = client.post(f"/diaries/{diary_id}/verdict")
    assert verdict.status_code == 200, verdict.text
    return verdict.json()


def test_every_benchmark_is_selectable_and_has_a_complete_api_win_and_loss_hearing(tmp_path: Path):
    """A new packet is not accepted until students can actually finish both outcome paths."""
    settings = Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path, monitor_enabled=False)
    with TestClient(create_app(settings)) as client:
        available = {item["case_id"] for item in client.get("/cases").json()}
        assert {case["case_id"] for case in CASES} <= available
        for case in CASES:
            if case["case_id"] == "ahmed_appeal":
                continue  # Dedicated Ahmed full-hearing tests retain its criminal-specific rules.
            packet = CasePacket.load(tmp_path / "benchmark_cases" / case["case_id"], study=False)
            winning = _run_hearing(client, case["case_id"], packet.tagged_record["record.fact"])
            assert winning["verdict"]["outcome"] == "allowed", case["case_id"]
            assert winning["issues"][0]["status"] == "not_established", case["case_id"]

            losing = _run_hearing(client, case["case_id"], "The opposing party is wrong.")
            assert losing["verdict"]["outcome"] == "dismissed", case["case_id"]
            assert losing["issues"][0]["status"] == "open", case["case_id"]
