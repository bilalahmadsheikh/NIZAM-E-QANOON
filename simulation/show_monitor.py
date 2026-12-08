"""Print a readable courtroom run timeline from a JSONL monitor log."""

from __future__ import annotations

import argparse
import json
import os
from hashlib import sha256
from hmac import compare_digest, new
from collections import defaultdict
from pathlib import Path


DEFAULT_DIRECTORY = Path(__file__).resolve().parent / "service" / "runtime" / "monitor"


def verify(
    entries: list[dict], hmac_key: str = "", require_signature: bool = False
) -> bool:
    """Validate a monitor log and return whether every event is HMAC-signed."""
    assert entries, "log is empty"
    previous_hash = None
    signed: bool | None = None
    for index, entry in enumerate(entries, start=1):
        actual_hmac = entry.pop("entry_hmac", None)
        actual_hash = entry.pop("entry_hash", None)
        event_is_signed = actual_hmac is not None
        if signed is None:
            signed = event_is_signed
        assert (
            event_is_signed == signed
        ), f"line {index}: signed and unsigned events are mixed"
        assert (
            actual_hash
        ), f"line {index}: missing entry_hash (this is a pre-integrity-monitor log)"
        assert (
            entry.get("previous_hash") == previous_hash
        ), f"line {index}: previous hash does not match"
        canonical = json.dumps(
            entry,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            default=str,
        )
        expected_hash = sha256(canonical.encode("utf-8")).hexdigest()
        assert actual_hash == expected_hash, f"line {index}: event content has changed"
        if event_is_signed:
            assert (
                hmac_key
            ), f"line {index}: log is signed; set NQ_MONITOR_HMAC_KEY to verify it"
            sealed = json.dumps(
                {**entry, "entry_hash": actual_hash},
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
                default=str,
            )
            expected_hmac = new(
                hmac_key.encode("utf-8"), sealed.encode("utf-8"), "sha256"
            ).hexdigest()
            assert compare_digest(
                actual_hmac, expected_hmac
            ), f"line {index}: HMAC signature is invalid"
        assert entry["sequence"] == index, f"line {index}: sequence is broken"
        previous_hash = actual_hash
    assert (
        entries[-1]["event"] == "service.stopped"
    ), "log is incomplete: service.stopped is missing"
    assert signed or not (
        hmac_key or require_signature
    ), "log is unsigned; a signing key is required for tamper evidence"
    return bool(signed)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Show a readable courtroom execution timeline."
    )
    parser.add_argument(
        "log", nargs="?", type=Path, help="A courtroom-*.jsonl log file."
    )
    parser.add_argument(
        "--latest", action="store_true", help="Read the latest local monitor log."
    )
    parser.add_argument(
        "--verify", action="store_true", help="Verify the log's append-only hash chain."
    )
    parser.add_argument(
        "--require-signature",
        action="store_true",
        help="Reject an unsigned log; recommended for audit use.",
    )
    parser.add_argument(
        "--hmac-key", help="Signing key; defaults to NQ_MONITOR_HMAC_KEY."
    )
    args = parser.parse_args()
    if args.log:
        path = args.log
    elif args.latest:
        logs = sorted(
            DEFAULT_DIRECTORY.glob("courtroom-*.jsonl"),
            key=lambda item: item.stat().st_mtime,
        )
        if not logs:
            parser.error(f"No monitor logs found in {DEFAULT_DIRECTORY}")
        path = logs[-1]
    else:
        parser.error("provide a log path or --latest")
    entries = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if args.verify:
        try:
            signed = verify(
                [entry.copy() for entry in entries],
                args.hmac_key or os.getenv("NQ_MONITOR_HMAC_KEY", ""),
                args.require_signature,
            )
        except AssertionError as exc:
            print(f"INTEGRITY FAILED: {exc}")
            return 1
        print(
            "INTEGRITY VERIFIED: HMAC signature and hash chain are intact."
            if signed
            else "INTEGRITY VERIFIED: hash chain is intact, but this log is unsigned."
        )
    print(f"Run log: {path}\nEvents: {len(entries)}")
    grouped: dict[str, list[dict]] = defaultdict(list)
    for entry in entries:
        grouped[entry.get("request_id") or "service"].append(entry)
    for request_id, events in grouped.items():
        print(f"\n[{request_id}]")
        for entry in events:
            detail = entry.get("error") or entry.get("reason") or ""
            status = f" status={entry['status_code']}" if "status_code" in entry else ""
            duration = (
                f" {entry['elapsed_seconds']}s" if "elapsed_seconds" in entry else ""
            )
            print(
                f"  {entry['sequence']:>3} {entry['event']}{status}{duration} {detail}".rstrip()
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
