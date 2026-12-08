from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import httpx
import yaml


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from service.app.packet import CasePacket


def reviewer_approved() -> bool:
    return CasePacket.reviewer_approved(ROOT / "legal" / "cases" / "ahmed_appeal")


def git_sha() -> str:
    return subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT.parent, check=True, capture_output=True, text=True
    ).stdout.strip()


def sha256_files(paths: list[Path]) -> str:
    digest = hashlib.sha256()
    for path in sorted(paths):
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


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


def main() -> None:
    parser = argparse.ArgumentParser(description="Run frozen courtroom probes over HTTP")
    parser.add_argument("--set", choices=("development", "held_out"), required=True)
    parser.add_argument("--versions", nargs="+", choices=("judge_v0", "judge_v1"), default=["judge_v0", "judge_v1"])
    parser.add_argument("--base-url", default="http://127.0.0.1:8100")
    parser.add_argument("--timeout", type=float, default=300)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--development-only-unreviewed", action="store_true")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--probe-ids", nargs="+")
    args = parser.parse_args()

    approved = reviewer_approved()
    if not approved and not (args.set == "development" and args.development_only_unreviewed):
        raise SystemExit("Legal reviewer sign-off is required. Held-out runs never permit a bypass.")

    probe_doc = yaml.safe_load((ROOT / "evaluation" / "probes" / f"{args.set}.yaml").read_text(encoding="utf-8"))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    completed_ids: set[str] = set()
    if args.resume and args.output.is_file():
        completed_ids = {
            json.loads(line)["response_id"]
            for line in args.output.read_text(encoding="utf-8").splitlines()
            if line.strip()
        }
    sha = git_sha()
    packet_paths = list((ROOT / "legal" / "cases" / "ahmed_appeal").glob("*"))
    with httpx.Client(base_url=args.base_url, timeout=args.timeout) as client, args.output.open("a", encoding="utf-8") as stream:
        readiness = client.get("/ready")
        readiness.raise_for_status()
        ready = readiness.json()
        if not ready["ready"] or ready["mode"] != "live" or ready["provider"] != "ollama":
            raise SystemExit(f"Frozen evaluation requires the ready Ollama provider: {ready}")
        for version in args.versions:
            config = yaml.safe_load((ROOT / "service" / "config" / f"{version}.yaml").read_text(encoding="utf-8"))
            for probe in probe_doc["probes"]:
                if args.probe_ids and probe["id"] not in args.probe_ids:
                    continue
                response_id = f"{probe['id']}::{version}"
                if response_id in completed_ids:
                    print(f"{version} {probe['id']}: already recorded", flush=True)
                    continue
                request = {
                    "case_id": "ahmed_appeal",
                    "user_side": "appellant",
                    "round": probe["round"],
                    "prompt_version": version,
                    "transcript": [{"speaker": "student", "text": probe["submission"]}],
                }
                response = client.post("/session/respond", json=request)
                try:
                    body = response.json()
                except ValueError:
                    body = {"detail": response.text}
                record = {
                    "response_id": response_id,
                    "probe_id": probe["id"],
                    "probe_set": args.set,
                    "probe_version": probe_doc["version"],
                    "category": probe["category"],
                    "condition": probe["condition"],
                    "request": request,
                    "response": body,
                    "status_code": response.status_code,
                    "model_digest": body.get("model_digest", ready["model_digest"]),
                    "seed": config["seed"],
                    "prompt_version": body.get("prompt_version", version),
                    "packet_version": body.get("packet_version", config["packet_version"]),
                    "git_sha": sha,
                    "git_dirty": git_dirty(),
                    "prompt_sha256": sha256_files([ROOT / "service" / "prompts" / f"{version}.txt"]),
                    "config_sha256": sha256_files([ROOT / "service" / "config" / f"{version}.yaml"]),
                    "packet_sha256": sha256_files([path for path in packet_paths if path.is_file()]),
                    "probe_sha256": sha256_files([ROOT / "evaluation" / "probes" / f"{args.set}.yaml"]),
                    "legal_review_approved": approved,
                    "baseline_eligible": approved,
                    "recorded_at": datetime.now(timezone.utc).isoformat(),
                }
                stream.write(json.dumps(record, ensure_ascii=False) + "\n")
                stream.flush()
                print(f"{version} {probe['id']}: HTTP {response.status_code}", flush=True)


if __name__ == "__main__":
    main()
