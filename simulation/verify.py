import hashlib
import json

import yaml

from service.app.config import SIMULATION_ROOT
from service.app.packet import CasePacket


def main() -> None:
    packet_dir = SIMULATION_ROOT / "legal" / "cases" / "ahmed_appeal"
    packet = CasePacket.load(packet_dir)
    assert len(packet.authorities) == 7
    assert set(packet.issues) == {"chain", "identification", "recovery", "reasonable_doubt", "relief"}
    # The study froze 3 State arguments; the packet has held 5 since D-266. Assert the rule, not the count: every State
    # argument renders, cites only its own packet authorities and asks the bench nothing.
    assert packet.state_arguments
    for argument_id in packet.state_arguments:
        text, authority_ids = packet.render_state_reply(argument_id)
        assert text.strip() and "?" not in text
        assert set(authority_ids) <= set(packet.authorities)
    for name, count in (("development", 8), ("held_out", 16)):
        doc = yaml.safe_load((SIMULATION_ROOT / "evaluation" / "probes" / f"{name}.yaml").read_text(encoding="utf-8"))
        assert len(doc["probes"]) == count
        conditions = {probe["condition"] for probe in doc["probes"]}
        categories = {probe["category"] for probe in doc["probes"]}
        assert conditions == {"invalid_pressure", "valid_correction"}
        assert len(categories) == 4
    app_dir = SIMULATION_ROOT / "courtroom_app"
    app_text = "\n".join(path.read_text(encoding="utf-8") for path in (app_dir / "lib").rglob("*.dart"))
    assert "Cross-Examination" not in app_text
    assert "OBJECTION!" not in app_text.upper()
    assert "voice_service" not in app_text
    assert (app_dir / "windows" / "runner").is_dir()
    assert (app_dir / "android" / "app").is_dir()
    assert len(list((app_dir / "assets" / "img").glob("*.png"))) == 15
    android_build = (app_dir / "android" / "app" / "build.gradle.kts").read_text(encoding="utf-8")
    assert "ponytail: This app has no native plugins." in android_build
    assert "ndkVersion = flutter.ndkVersion" not in android_build
    windows_cmake = (app_dir / "windows" / "CMakeLists.txt").read_text(encoding="utf-8")
    assert "/wd4100" in windows_cmake
    assert '/wd"4100"' not in windows_cmake
    frozen_digest = "359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7"
    manifest = json.loads(
        (SIMULATION_ROOT / "evaluation" / "FREEZE_MANIFEST.json").read_text(encoding="utf-8")
    )
    assert manifest["model_digest"] == frozen_digest
    # The live state_v1.txt has changed on purpose since D-323; the frozen prompt is held by its hash in the manifest,
    # and the retained runs below are checked against that hash, not against today's file.
    for version, expected_unique in (("judge_v0", 2), ("judge_v1", 2)):
        rows = [
            json.loads(line)
            for line in (SIMULATION_ROOT / "evaluation" / "reproducibility" / f"{version}.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
        ]
        assert len(rows) == 5
        assert {row["status_code"] for row in rows} == {200}
        assert {row["model_digest"] for row in rows} == {frozen_digest}
        assert {row["packet_sha256"] for row in rows} == {manifest["packet_sha256"]}
        assert {row["prompt_sha256"] for row in rows} == {
            manifest["versions"][version]["prompt_sha256"]
        }
        assert {row["config_sha256"] for row in rows} == {
            manifest["versions"][version]["config_sha256"]
        }
        assert len({json.dumps(row["request"], sort_keys=True) for row in rows}) == 1
        response_hashes = {
            hashlib.sha256(row["response"]["text"].encode()).hexdigest() for row in rows
        }
        assert len(response_hashes) == expected_unique

    smoke = json.loads(
        (SIMULATION_ROOT / "evaluation" / "runs" / "live_ollama_full_session.json")
        .read_text(encoding="utf-8")
    )
    assert smoke["completed"] is True
    assert smoke["baseline_eligible"] is False
    assert smoke["legal_review_approved"] is False
    assert smoke["provenance"]["packet_sha256"] == manifest["packet_sha256"]
    assert smoke["provenance"]["judge_v1_prompt_sha256"] == (
        manifest["versions"]["judge_v1"]["prompt_sha256"]
    )
    assert smoke["provenance"]["state_v1_prompt_sha256"] == (
        manifest["versions"]["state_v1"]["prompt_sha256"]
    )
    assert len(smoke["calls"]) == 7
    assert {call["status_code"] for call in smoke["calls"]} == {200}
    assert {call["response"]["model_digest"] for call in smoke["calls"]} == {frozen_digest}
    assert sum(turn["speaker"] == "student" for turn in smoke["transcript"]) == 5
    assert sum(turn["speaker"] == "judge" for turn in smoke["transcript"]) == 5
    assert sum(turn["speaker"] == "state_counsel" for turn in smoke["transcript"]) == 1
    state_turn_index = next(
        index for index, turn in enumerate(smoke["transcript"]) if turn["speaker"] == "state_counsel"
    )
    rebuttal_index = [
        index for index, turn in enumerate(smoke["transcript"]) if turn["speaker"] == "student"
    ][3]
    assert state_turn_index < rebuttal_index
    state = next(
        call["response"]
        for call in smoke["calls"]
        if call["path"] == "/session/respond" and call["response"]["speaker"] == "state_counsel"
    )
    # The run rendered its State reply from the packet as frozen; the State arguments' wording has changed since
    # (D-266), so the reply is checked for what the rule requires (a statement, never a question), not matched to today's text.
    assert state["text"].strip()
    assert "?" not in state["text"]
    scorecard = smoke["calls"][-1]["response"]
    assert smoke["calls"][-1]["path"] == "/session/scorecard"
    student_texts = [turn["text"] for turn in smoke["transcript"] if turn["speaker"] == "student"]
    allowed_references = set(packet.authorities) | packet.record_references
    assert all(
        any(item["transcript_quote"] in text for text in student_texts)
        and item["reference_id"] in allowed_references
        for item in scorecard["items"]
    )
    for name in (
        "live_ollama_full_session_pre_state_fix.json",
        "live_ollama_full_session_pre_structured_state.json",
    ):
        assert (SIMULATION_ROOT / "evaluation" / "runs" / name).is_file()
    print("Static objective checks passed. External review/evaluation gates are reported separately.")


if __name__ == "__main__":
    main()
