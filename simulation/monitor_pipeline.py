"""Trace the simulation's deterministic API paths and retain every transition.

This uses the explicitly labelled scripted provider. It proves application contracts
without calling Ollama, Google, local voice models, or a running HTTP server.
"""

from __future__ import annotations

import argparse
import json
import tempfile
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from fastapi.testclient import TestClient

from service.app.config import Settings
from service.app.main import create_app
from service.app.packet import CasePacket


ROOT = Path(__file__).resolve().parent
SUBMISSIONS = {
    "opening": "Ahmed seeks reversal because the State has not proved every link beyond reasonable doubt.",
    "grounds": "The broad-area CDR does not place Ahmed inside the office and the vehicle is unidentified.",
    "bench": "The recovery is weak because the shared storeroom and unidentified blood do not connect the knife to Bilal.",
    "response_rebuttal": "Circumstances cannot repair unsafe identification or a missing material link.",
    "closing_order": "The remaining reasonable doubt requires acquittal under the available appellate powers.",
}


class Trace:
    def __init__(self) -> None:
        self.steps: list[dict[str, Any]] = []

    def check(self, name: str, operation: str, action: Callable[[], Any], validate: Callable[[Any], None]) -> Any:
        started = time.perf_counter()
        entry: dict[str, Any] = {"name": name, "operation": operation, "started_at": datetime.now(timezone.utc).isoformat()}
        try:
            value = action()
            validate(value)
            entry.update(status="passed", detail=value)
            return value
        except Exception as exc:
            entry.update(status="failed", error=f"{type(exc).__name__}: {exc}", traceback=traceback.format_exc())
            raise
        finally:
            entry["elapsed_seconds"] = round(time.perf_counter() - started, 3)
            self.steps.append(entry)


def require_status(expected: int) -> Callable[[Any], None]:
    def validate(response: Any) -> None:
        assert response.status_code == expected, response.text
    return validate


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def main() -> int:
    parser = argparse.ArgumentParser(description="Trace every deterministic simulation API transition.")
    parser.add_argument("--output", type=Path, help="Optional JSON trace location.")
    args = parser.parse_args()
    trace = Trace()
    outcome = "passed"
    try:
        packet_dir = ROOT / "legal" / "cases" / "ahmed_appeal"
        packet = trace.check(
            "packet-load", "Load and validate the closed legal packet.",
            lambda: CasePacket.load(packet_dir),
            lambda value: require(value.case_id == "ahmed_appeal", "unexpected case ID"),
        )
        trace.steps[-1]["detail"] = {"case_id": packet.case_id, "version": packet.version, "issues": sorted(packet.issues), "authorities": sorted(packet.authorities), "reviewer_approved": packet.reviewer_approved(packet_dir)}

        with tempfile.TemporaryDirectory(prefix="nq-simulation-monitor-") as runtime:
            settings = Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=Path(runtime))
            with TestClient(create_app(settings=settings)) as client:
                health = trace.check("health", "GET /health", lambda: client.get("/health"), require_status(200))
                assert health.json() == {"status": "ok"}
                trace.steps[-1]["detail"] = health.json()

                ready = trace.check("readiness", "GET /ready", lambda: client.get("/ready"), require_status(200))
                assert ready.json()["ready"] is True and ready.json()["mode"] == "scripted"
                trace.steps[-1]["detail"] = ready.json()

                case = trace.check("case-summary", "GET /cases/ahmed_appeal", lambda: client.get("/cases/ahmed_appeal"), require_status(200))
                assert case.json()["packet_version"] == packet.version
                trace.steps[-1]["detail"] = {"packet_version": case.json()["packet_version"], "authority_count": len(case.json()["authorities"])}

                transcript: list[dict[str, str]] = []
                for round_id, submission in SUBMISSIONS.items():
                    if round_id == "response_rebuttal":
                        state_body = {"case_id": "ahmed_appeal", "user_side": "appellant", "round": round_id, "transcript": transcript.copy(), "prompt_version": "state_v1"}
                        state = trace.check("state-counsel", "POST /session/respond (closed state selector)", lambda: client.post("/session/respond", json=state_body), require_status(200)).json()
                        assert state["speaker"] == "state_counsel" and state["citations"]
                        trace.steps[-1]["detail"] = state
                        transcript.append({"speaker": state["speaker"], "text": state["text"]})

                    transcript.append({"speaker": "student", "text": submission})
                    body = {"case_id": "ahmed_appeal", "user_side": "appellant", "round": round_id, "transcript": transcript.copy(), "prompt_version": "judge_v1"}
                    reply = trace.check(f"judge-{round_id}", "POST /session/respond", lambda body=body: client.post("/session/respond", json=body), require_status(200)).json()
                    assert reply["speaker"] == "judge" and reply["prompt_version"] == "judge_v1" and reply["citations"]
                    trace.steps[-1]["detail"] = reply
                    transcript.append({"speaker": reply["speaker"], "text": reply["text"]})

                score_body = {"case_id": "ahmed_appeal", "user_side": "appellant", "round": "closing_order", "transcript": transcript, "prompt_version": "judge_v1"}
                scorecard = trace.check("scorecard", "POST /session/scorecard", lambda: client.post("/session/scorecard", json=score_body), require_status(200)).json()
                assert all(item["reference_id"] in set(packet.authorities) | packet.record_references for item in scorecard["items"])
                assert all(any(item["transcript_quote"] in turn["text"] for turn in transcript if turn["speaker"] == "student") for item in scorecard["items"])
                trace.steps[-1]["detail"] = scorecard

                trial = trace.check("trial-create", "POST /sessions", lambda: client.post("/sessions"), require_status(201)).json()
                session_id = trial["session_id"]
                assert trial["stage"] == "preparation"
                trace.steps[-1]["detail"] = {"session_id": session_id, "stage": trial["stage"], "actions": [item["type"] for item in trial["available_actions"]]}

                action_url = f"/sessions/{session_id}/actions"
                actions = [
                    ("trial-inspect", {"type": "EXAMINE_EVIDENCE", "evidence_id": "cdr"}, "preparation"),
                    ("trial-present", {"type": "PRESENT_EVIDENCE", "evidence_id": "cdr"}, "preparation"),
                    ("trial-call-witness", {"type": "CALL_WITNESS"}, "examination"),
                    ("trial-question", {"type": "ASK_QUESTION", "text": "Could you identify the face in poor lighting?"}, "examination"),
                    ("trial-objection", {"type": "OBJECTION", "subtype": "SPECULATION"}, "examination"),
                    ("trial-end-examination", {"type": "END_EXAMINATION"}, "closing"),
                    ("trial-closing", {"type": "SUBMIT_CLOSING", "text": "The record leaves reasonable doubt."}, "complete"),
                ]
                for name, payload, expected_stage in actions:
                    state = trace.check(name, f"POST {action_url}", lambda payload=payload: client.post(action_url, json=payload), require_status(200)).json()
                    assert state["stage"] == expected_stage
                    trace.steps[-1]["detail"] = {"stage": state["stage"], "score": state["score"], "events": [event["type"] for event in state["events"]], "feedback": state["feedback"]}
                assert state["available_actions"] == [] and state["score"] == 11
    except Exception:
        outcome = "failed"

    report = {
        "kind": "simulation_pipeline_trace",
        "mode": "scripted",
        "outcome": outcome,
        "failed_step": trace.steps[-1]["name"] if outcome == "failed" and trace.steps else None,
        "steps": trace.steps,
    }
    payload = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload + "\n", encoding="utf-8")
    print(payload)
    return 0 if outcome == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
