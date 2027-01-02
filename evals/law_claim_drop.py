"""D-457: what withholding a faulty claim about the law recovers, offline, on every stored reply.

Each stored live reply that T0 refused (every one with --all) is graded by the production checks (tools/finetune/grading.py), once as
served and once with the law part of t0.withhold off (the rule before D-457). No model runs.

    uv run --no-sync python evals/law_claim_drop.py [--all] [--out FILE] [--show]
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

from nizam.generation import t0  # noqa: E402
from nizam.generation.packet import from_record  # noqa: E402
from tools.finetune.grading import grade  # noqa: E402


def live(only_failed: bool):
    from nizam.storage.db import connect
    with connect() as conn, conn.cursor() as cur:
        cur.execute("""SELECT r.id::text, r.question, r.packet, c.text, c.finish FROM generation_run r
                         JOIN provider_completion c ON c.run_id = r.id
                        WHERE r.task = 'legal_answer' AND (NOT %s OR r.failure_code IN ('SUPPORT_INVALID', 'FORBIDDEN_CONTENT'))
                        ORDER BY r.created_at""", (only_failed,))
        yield from cur.fetchall()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true", help="every live reply, not only those T0 refused")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--show", action="store_true")
    a = ap.parse_args()
    from nizam.generation.render import DatabaseReader
    reader, served = DatabaseReader(), t0._withhold_law
    seen, rows, tally = set(), [], collections.Counter()
    for rid, question, rec, text, finish in live(not a.all):
        key = hashlib.sha256((json.dumps(rec, sort_keys=True, ensure_ascii=False) + (text or "")).encode()).hexdigest()
        if key in seen or not text:
            continue
        seen.add(key)
        packet = from_record(rec)
        t0._withhold_law = lambda *x: None
        before = grade(packet, rid, text, finish or "stop", reader)
        t0._withhold_law = served
        now = grade(packet, rid, text, finish or "stop", reader)
        tally["replies"] += 1
        tally["verified_before"] += before.verified
        tally["verified_now"] += now.verified
        if before.verified != now.verified or (now.withheld and not before.withheld):
            rows.append(dict(id=rid, question=question, before=before.outcome, why=before.reason[:300], now=now.outcome,
                             now_why=now.reason[:300], withheld=[list(w) for w in now.withheld]))
            if a.show:
                print(rid[:8], question[:90], "|", before.reason[:200], "->", now.outcome, now.reason[:160], [w[0] + ": " + w[2][:60] for w in now.withheld])
    print(dict(tally))
    if a.out:
        a.out.write_text(json.dumps(dict(summary=dict(tally), rows=rows), ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
