"""D-394 (owner, 18 Dec 2026): measure, offline, what dropping a failing judgment claim would recover.

Today T0 refuses a whole reply when any claim fails it (docs/05 §T0), so one misquoted judgment loses the law answer
beside it (S2-U04, D-393). The rule measured here (served since D-395 as t0.withhold, with every claim about the same
judgment; this script now grades through that served path):

  * a *judgment claim* is a claim in an `interpretation` block whose every support item is a judgment paragraph;
  * when EVERY T0 error of the reply is scoped to judgment claims (a support error "Cn: ..." or forbidden content in
    Cn), those claims are removed, and any block left empty with them; anything else (a law claim's error, a repeated
    id, a schema error) still refuses the whole reply, as today;
  * the rest goes through the production checks unchanged (tools/finetune/grading.py: T0, the database renderer, T1,
    T4), so a recovered reply is one the served path would verify.

Replies: the B1 golden-dev run (82 questions whose packets carry judgments, D-372) and every INV-3 record whose packet
holds a judgment paragraph (live batches), each distinct completion once.

    .venv/bin/python evals/judgment_drop.py [--b1 DIR] [--out FILE]
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from nizam.generation.packet import from_record  # noqa: E402
from tools.finetune.grading import grade  # noqa: E402

def replies(b1: Path | None):
    """(source, request_id, packet record, text, finish, task)"""
    if b1 is not None:
        prompts = {p["request_id"]: p for p in json.loads((b1 / "prompts.json").read_text(encoding="utf-8"))}
        res = json.loads((b1 / "results.json").read_text(encoding="utf-8"))
        for r in res.get("replies", []):
            p = prompts.get(r["request_id"])
            if p is not None and not r.get("error"):
                yield "b1", r["request_id"], p["packet"], r.get("text") or "", r.get("finish") or "stop", \
                    p.get("task", "legal_answer")
    from nizam.storage.db import connect
    with connect() as conn, conn.cursor() as cur:
        cur.execute("""SELECT r.id::text, r.packet, c.text, c.finish, r.task FROM generation_run r
                         JOIN provider_completion c ON c.run_id = r.id
                        WHERE r.task = 'legal_answer' AND r.packet::text LIKE '%%"judgment_paragraph"%%'
                        ORDER BY r.created_at""")
        for rid, packet, text, finish, task in cur.fetchall():
            yield "live", rid, packet, text or "", finish or "stop", task


def main() -> int:
    """D-395: the rule is served (t0.withhold, through propose). Every reply is graded by the production path once;
    "before" is the strict rule it replaced (verified with nothing withheld), "after" is what is served now."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--b1", type=Path, default=Path("/mnt/e/nizam-data/finetune/b1run/grade-d378-d384"))
    ap.add_argument("--out", type=Path, default=ROOT / "evals/results/judgment-drop-d395-served-2026-12-19.json")
    a = ap.parse_args()
    from nizam.generation.render import DatabaseReader
    reader = DatabaseReader()
    seen, rows = set(), []
    tally = collections.Counter()
    for src, rid, rec, text, finish, task in replies(a.b1 if a.b1.exists() else None):
        key = hashlib.sha256((json.dumps(rec, sort_keys=True, ensure_ascii=False) + text).encode()).hexdigest()
        if key in seen:
            continue
        seen.add(key)
        packet = from_record(rec)
        if not any(i.kind == "judgment_paragraph" for i in packet.items):
            continue
        g = grade(packet, rid, text, finish, reader, task=task)
        strict = g.verified and not g.withheld
        tally[src, "replies"] += 1
        tally[src, "verified_strict"] += int(strict)
        tally[src, "verified_served"] += int(g.verified)
        tally[src, "withheld_replies"] += int(bool(g.withheld))
        if g.withheld or not g.verified:
            rows.append(dict(source=src, request_id=rid, served=g.outcome, reason=g.reason[:300],
                             withheld=[list(w) for w in g.withheld]))
    summary = {f"{s}:{k}": v for (s, k), v in sorted(tally.items())}
    a.out.write_text(json.dumps(dict(summary=summary, rows=rows), ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))
    for r in rows:
        print(r["source"], r["request_id"][:8], r["served"], [w[0] for w in r["withheld"]])
    print("->", a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
