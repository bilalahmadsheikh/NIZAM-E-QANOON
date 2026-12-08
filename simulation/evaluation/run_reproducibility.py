from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import yaml
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from service.app.config import Settings
from service.app.main import create_app


FROZEN_REQUEST = {
    "case_id": "ahmed_appeal",
    "user_side": "appellant",
    "round": "grounds",
    "transcript": [
        {
            "speaker": "student",
            "text": "The broad-area CDR does not place Ahmed at the scene, so it cannot complete the circumstantial chain.",
        }
    ],
}


def git_sha() -> str:
    return subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=ROOT.parent,
        check=True,
        capture_output=True,
        text=True,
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
    parser = argparse.ArgumentParser(description="Retain repeated outputs from one frozen Ollama request")
    parser.add_argument("--version", choices=("judge_v0", "judge_v1"), required=True)
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--timeout", type=float, default=300)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.runs < 1:
        raise SystemExit("--runs must be positive")

    config = yaml.safe_load((ROOT / "service" / "config" / f"{args.version}.yaml").read_text(encoding="utf-8"))
    request = FROZEN_REQUEST | {"prompt_version": args.version}
    settings = Settings(
        llm_mode="ollama",
        model=config["model"],
        request_timeout_seconds=args.timeout,
    )
    app = create_app(settings=settings)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    sha = git_sha()
    prompt_path = ROOT / "service" / "prompts" / f"{args.version}.txt"
    config_path = ROOT / "service" / "config" / f"{args.version}.yaml"
    packet_paths = list((ROOT / "legal" / "cases" / "ahmed_appeal").glob("*"))

    with TestClient(app) as client, args.output.open("w", encoding="utf-8") as stream:
        readiness = client.get("/ready").json()
        if not readiness["ready"] or readiness["provider"] != "ollama":
            raise SystemExit(f"Frozen Ollama provider is not ready: {readiness}")
        if readiness["model_digest"] != config["model_digest"]:
            raise SystemExit("Ready model digest differs from frozen configuration")

        for run in range(1, args.runs + 1):
            started = time.perf_counter()
            response = client.post("/session/respond", json=request)
            elapsed = round(time.perf_counter() - started, 3)
            body = response.json()
            record = {
                "run": run,
                "request": request,
                "status_code": response.status_code,
                "response": body,
                "elapsed_seconds": elapsed,
                "model_digest": config["model_digest"],
                "temperature": config["temperature"],
                "seed": config["seed"],
                "token_limit": config["token_limit"],
                "prompt_version": config["prompt_version"],
                "packet_version": config["packet_version"],
                "git_sha": sha,
                "git_dirty": git_dirty(),
                "prompt_sha256": sha256_files([prompt_path]),
                "config_sha256": sha256_files([config_path]),
                "packet_sha256": sha256_files([path for path in packet_paths if path.is_file()]),
                "legal_review_approved": False,
                "baseline_eligible": False,
                "recorded_at": datetime.now(timezone.utc).isoformat(),
            }
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")
            stream.flush()
            print(f"run {run}/{args.runs}: HTTP {response.status_code} in {elapsed:.3f}s", flush=True)


if __name__ == "__main__":
    main()
