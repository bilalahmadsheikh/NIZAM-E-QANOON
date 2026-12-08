"""Build a portable, hash-manifested evidence bundle for external packet review.

The bundle deliberately contains no claim of approval. Its job is to let a
qualified reviewer inspect exactly the record, authorities, candidate tests and
observed model failures that a future release would rely on.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parent
CASE = ROOT / "legal" / "cases" / "ahmed_appeal"

FILES = (
    ROOT / "README.md",
    ROOT / "LIMITATIONS.md",
    ROOT / "REALISM_READINESS.md",
    ROOT / "LEGAL_RAG_AND_RELEASES.md",
    ROOT / "evaluation" / "PRE_REVIEW_AI_2026-12-03.md",
    CASE / "overview.md",
    CASE / "agreed_record.md",
    CASE / "authorities.yaml",
    CASE / "burden_map.yaml",
    CASE / "disputed_issues.yaml",
    CASE / "reviewer_signoff.md",
    ROOT / "evaluation" / "candidate_gold" / "ahmed_primary_v0_12.json",
    ROOT / "evaluation" / "candidate_gold" / "QWEN3_14B_CANDIDATE_RUN_2026-11-25.md",
    ROOT / "evaluation" / "candidate_gold" / "QWEN3_14B_CANDIDATE_RUN_2_2026-11-25.md",
    ROOT / "evaluation" / "candidate_gold" / "QWEN3_14B_CANDIDATE_RUN_3_2026-11-25.md",
    ROOT / "evaluation" / "candidate_gold" / "QWEN3_14B_CANDIDATE_RUN_4_2026-11-25.md",
    ROOT / "evaluation" / "candidate_gold" / "QWEN3_14B_CANDIDATE_RUN_5_2026-11-27.md",
    ROOT / "evaluation" / "candidate_gold" / "QWEN3_14B_RALLY_V0141_2026-11-28.md",
    PROJECT / "ml" / "courtroom_corpus" / "counsel_candidate_gold_candidate_gold_v010_qwen14b.json",
    PROJECT / "ml" / "courtroom_corpus" / "counsel_candidate_gold_candidate_gold_v010_2_qwen14b.json",
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(output: Path) -> dict[str, object]:
    missing = [str(path) for path in FILES if not path.is_file()]
    if missing:
        raise FileNotFoundError("Review bundle inputs missing: " + ", ".join(missing))
    manifest = {
        "kind": "nizam_e_qanoon_legal_review_bundle",
        "case_id": "ahmed_appeal",
        "review_status": "PENDING: bundle is evidence for an external qualified reviewer, not approval",
        "files": [
            {"path": str(path.relative_to(PROJECT)).replace("\\", "/"), "sha256": sha256(path)}
            for path in FILES
        ],
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in FILES:
            archive.write(path, arcname=str(path.relative_to(PROJECT)).replace("\\", "/"))
        archive.writestr("MANIFEST.json", json.dumps(manifest, indent=2) + "\n")
        archive.writestr(
            "REVIEWER_INSTRUCTIONS.md",
            "# Reviewer instructions\n\n"
            "Review the fictional agreed record and each authority proposition against the listed primary sources. "
            "Review the candidate cases and recorded model failures. Complete the included "
            "`reviewer_signoff.md` only if the packet is accurate for the stated educational scope. "
            "Do not treat this bundle as legal advice, a real case file, or a court submission.\n",
        )
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a hash-manifested legal-review evidence bundle.")
    parser.add_argument("--output", type=Path, default=ROOT / "evaluation" / "legal_review_bundle.zip")
    args = parser.parse_args()
    manifest = build(args.output)
    print(json.dumps({"output": str(args.output), "file_count": len(manifest["files"]), "review_status": manifest["review_status"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
