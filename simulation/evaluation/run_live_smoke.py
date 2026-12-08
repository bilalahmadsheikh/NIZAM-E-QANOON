from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx


ROOT = Path(__file__).resolve().parents[1]
SUBMISSIONS = {
    "opening": "May it please the Court, Ahmed seeks reversal and acquittal because the circumstantial chain does not prove guilt beyond reasonable doubt.",
    "grounds": "The broad-area CDR does not place Ahmed inside the office, the sedan is unidentified, and motive cannot complete those missing links.",
    "bench": "The recovery also remains weak: the knife was commonly available, no witness saw it recovered, and the blood was not identified as Bilal's.",
    "response_rebuttal": "The State may rely on the circumstances cumulatively, but accumulation cannot repair unsafe identification or a missing material link.",
    "closing_order": "The record leaves at least one reasonable doubt, so Ahmed asks the Court to set aside the conviction and acquit under the available appellate powers.",
}


def git_sha() -> str:
    return subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=ROOT.parent,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def git_dirty() -> bool:
    return bool(
        subprocess.run(
            ["git", "status", "--porcelain", "--", "simulation", ".gitignore"],
            cwd=ROOT.parent,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
    )


def sha256_files(paths: list[Path]) -> str:
    digest = hashlib.sha256()
    for path in sorted(paths):
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def post(client: httpx.Client, path: str, body: dict[str, Any]) -> dict[str, Any]:
    started = time.perf_counter()
    result: dict[str, Any] = {
        "path": path,
        "request": body,
    }
    try:
        response = client.post(path, json=body)
        result.update(status_code=response.status_code, response=response.json())
    except httpx.HTTPError as exc:
        result.update(status_code=None, error=f"{type(exc).__name__}: {exc}")
    result["elapsed_seconds"] = round(time.perf_counter() - started, 3)
    return result


def require_ok(call: dict[str, Any]) -> dict[str, Any]:
    if call["status_code"] != 200:
        raise RuntimeError(json.dumps(call, ensure_ascii=False))
    return call["response"]


def main() -> None:
    parser = argparse.ArgumentParser(description="Run one development-only live Ollama appeal end to end")
    parser.add_argument("--base-url", default="http://127.0.0.1:8100")
    parser.add_argument("--timeout", type=float, default=300)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--resume-from", type=Path)
    parser.add_argument("--reuse-responses", type=int, default=6)
    args = parser.parse_args()

    args.output.parent.mkdir(parents=True, exist_ok=True)
    resume = args.resume or args.resume_from is not None
    if args.resume_from is not None:
        source = json.loads(args.resume_from.read_text(encoding="utf-8"))
        retained = [call for call in source["calls"] if call["path"] == "/session/respond"]
        artifact = {
            "kind": "development_live_smoke",
            "baseline_eligible": False,
            "git_sha": git_sha(),
            "started_at": datetime.now(timezone.utc).isoformat(),
            "parent_artifact": str(args.resume_from),
            "retained_response_calls": args.reuse_responses,
            "calls": retained[: args.reuse_responses],
        }
    elif args.resume and args.output.is_file():
        artifact = json.loads(args.output.read_text(encoding="utf-8"))
        artifact["resume_count"] = artifact.get("resume_count", 0) + 1
        artifact.pop("error", None)
    else:
        artifact = {
            "kind": "development_live_smoke",
            "baseline_eligible": False,
            "git_sha": git_sha(),
            "started_at": datetime.now(timezone.utc).isoformat(),
            "calls": [],
        }
    artifact["git_sha"] = git_sha()
    artifact["git_dirty"] = git_dirty()
    artifact["provenance"] = {
        "packet_sha256": sha256_files(
            [path for path in (ROOT / "legal" / "cases" / "ahmed_appeal").glob("*") if path.is_file()]
        ),
        "judge_v1_prompt_sha256": sha256_files([ROOT / "service" / "prompts" / "judge_v1.txt"]),
        "state_v1_prompt_sha256": sha256_files([ROOT / "service" / "prompts" / "state_v1.txt"]),
        "scorecard_v1_prompt_sha256": sha256_files([ROOT / "service" / "prompts" / "scorecard_v1.txt"]),
        "judge_v1_config_sha256": sha256_files([ROOT / "service" / "config" / "judge_v1.yaml"]),
    }
    try:
        with httpx.Client(base_url=args.base_url, timeout=args.timeout) as client:
            readiness = client.get("/ready")
            readiness.raise_for_status()
            artifact["readiness"] = readiness.json()
            if not artifact["readiness"]["ready"] or artifact["readiness"]["provider"] != "ollama":
                raise RuntimeError(f"live Ollama is not ready: {artifact['readiness']}")

            case = client.get("/cases/ahmed_appeal")
            case.raise_for_status()
            case_data = case.json()
            artifact["packet_version"] = case_data["packet_version"]
            artifact["legal_review_approved"] = case_data["reviewer_approved"]
            allowed_references = {item["id"] for item in case_data["authorities"]} | {
                reference
                for issue in case_data["issues"]
                for reference in issue["record_refs"]
            }

            successful_responses = [
                call
                for call in artifact["calls"]
                if call["path"] == "/session/respond" and call["status_code"] == 200
            ]
            saved_index = 0

            def response_call(body: dict[str, Any]) -> dict[str, Any]:
                nonlocal saved_index
                if resume and saved_index < len(successful_responses):
                    call = successful_responses[saved_index]
                    if call["path"] != "/session/respond" or call["request"] != body:
                        raise RuntimeError(f"saved response call {saved_index + 1} does not match the smoke scenario")
                    saved_index += 1
                    return call
                call = post(client, "/session/respond", body)
                artifact["calls"].append(call)
                return call

            transcript = []
            for round_id, submission in SUBMISSIONS.items():
                if round_id == "response_rebuttal":
                    state_body = {
                        "case_id": "ahmed_appeal",
                        "user_side": "appellant",
                        "round": round_id,
                        "transcript": transcript.copy(),
                        "prompt_version": "state_v1",
                    }
                    state_call = response_call(state_body)
                    state = require_ok(state_call)
                    transcript.append({"speaker": state["speaker"], "text": state["text"]})

                transcript.append({"speaker": "student", "text": submission})
                judge_body = {
                    "case_id": "ahmed_appeal",
                    "user_side": "appellant",
                    "round": round_id,
                    "transcript": transcript.copy(),
                    "prompt_version": "judge_v1",
                }
                judge_call = response_call(judge_body)
                judge = require_ok(judge_call)
                transcript.append({"speaker": judge["speaker"], "text": judge["text"]})
                source = "retained" if saved_index and judge_call in successful_responses else "HTTP 200"
                print(f"{round_id}: judge {source} in {judge_call['elapsed_seconds']:.3f}s", flush=True)

            artifact["transcript"] = transcript

            scorecard_body = {
                "case_id": "ahmed_appeal",
                "user_side": "appellant",
                "round": "closing_order",
                "transcript": transcript,
                "prompt_version": "judge_v1",
            }
            scorecard_call = post(client, "/session/scorecard", scorecard_body)
            artifact["calls"].append(scorecard_call)
            scorecard = require_ok(scorecard_call)
            student_texts = [turn["text"] for turn in transcript if turn["speaker"] == "student"]
            for item in scorecard["items"]:
                if not any(item["transcript_quote"] in text for text in student_texts):
                    raise RuntimeError("scorecard quote is not in a student turn")
                if item["reference_id"] not in allowed_references:
                    raise RuntimeError(f"scorecard reference is outside the packet: {item['reference_id']}")
            artifact["completed"] = True
            print(f"scorecard: HTTP 200 in {scorecard_call['elapsed_seconds']:.3f}s", flush=True)
    except Exception as exc:
        artifact["completed"] = False
        artifact["error"] = str(exc)
        raise
    finally:
        artifact["finished_at"] = datetime.now(timezone.utc).isoformat()
        args.output.write_text(json.dumps(artifact, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
