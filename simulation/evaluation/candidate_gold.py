"""Summarize a source-linked candidate-gold counsel run without judging new law.

The pipeline already rejects replies that violate its closed packet rules. This
tool records whether every candidate was exercised and how often the guard had
to reject a generated draft. It deliberately does not label a model as legally
correct: that requires approval of the candidate propositions and human review.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def summarize(dataset: dict[str, Any], results: list[dict[str, Any]]) -> dict[str, Any]:
    expected = {item["id"] for item in dataset["items"]}
    rows = [row for row in results if row.get("kind") == "candidate_gold"]
    seen = {row.get("candidate_id") for row in rows}
    missing = sorted(expected - seen)
    unexpected = sorted(str(item) for item in seen - expected if item is not None)
    invalid = [
        row.get("candidate_id", "<missing>")
        for row in rows
        if not isinstance(row.get("reply"), str)
        or not row["reply"].strip()
        or row.get("meta", {}).get("source") not in {"model", "fallback", "packet", "guard"}
    ]
    return {
        "kind": "candidate_development_regression_summary",
        "evaluation_class": "development_regression",
        "independent_legal_evidence": False,
        "legal_correctness": "not_assessed",
        "dataset_version": dataset["version"],
        "dataset_status": dataset["status"],
        "candidate_count": len(expected),
        "exercised_count": len(seen & expected),
        "missing_candidate_ids": missing,
        "unexpected_candidate_ids": unexpected,
        "invalid_result_ids": invalid,
        "final_sources": {
            source: sum(row.get("meta", {}).get("source") == source for row in rows)
            for source in ("model", "fallback", "packet", "guard")
        },
        "rejected_draft_count": sum(len(row.get("meta", {}).get("rejected", [])) for row in rows),
        "coverage_complete": not missing and not unexpected and not invalid,
        "limitation": "This is a closed-packet safety measurement, not lawyer-approved legal correctness.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Summarize candidate-gold replies from a Kaggle counsel run.")
    parser.add_argument("results", type=Path)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    dataset = json.loads(args.dataset.read_text(encoding="utf-8"))
    results = json.loads(args.results.read_text(encoding="utf-8"))
    summary = summarize(dataset, results)
    args.output.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if summary["coverage_complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
