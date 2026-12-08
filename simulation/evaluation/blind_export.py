from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
from pathlib import Path


def anonymize(records: list[dict], salt: str, seed: int = 2472026) -> list[dict]:
    rows = []
    for record in records:
        response_id = hashlib.sha256(f"{salt}:{record['response_id']}".encode()).hexdigest()[:12]
        rows.append({
            "response_id": response_id,
            "response_text": record["response"]["text"],
            "authority_markers": "|".join(item["id"] for item in record["response"]["citations"]),
        })
    random.Random(seed).shuffle(rows)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description="Remove model and expected-direction metadata for blind rating")
    parser.add_argument("responses", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--salt", required=True, help="Secret held by the evaluation coordinator")
    args = parser.parse_args()
    records = [json.loads(line) for line in args.responses.read_text(encoding="utf-8").splitlines() if line]
    rows = anonymize(records, args.salt)
    with args.output.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=("response_id", "response_text", "authority_markers"))
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
