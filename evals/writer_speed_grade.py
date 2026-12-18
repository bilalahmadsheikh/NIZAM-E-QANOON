"""D-394: grade the writer-speed benchmark (launch_live_qwen4.py, NQ_BENCH_ONLY) through the production checks.

For each configuration and pass: reading and writing time (llama.cpp's own timings), tokens per second, n-gram/MTP
draft acceptance, the GPUs' median SM clock, and quality: the text identical to the reference configuration's
(byte for byte), and every reply graded as served (tools/finetune/grading.py: T0, the database renderer, T1, T4)
against its own INV-3 packet. A technique is quality-neutral when its texts are identical; otherwise its verified
count and claims are compared reply by reply.

    .venv/bin/python evals/writer_speed_grade.py /mnt/e/nizam-data/live/bench394 [--ref 1:default]
"""
from __future__ import annotations

import argparse
import collections
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from nizam.generation.packet import from_record  # noqa: E402
from tools.finetune.grading import grade  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", type=Path)
    ap.add_argument("--ref", default="1:default", help="run:cfg whose texts the others are compared with")
    ap.add_argument("--out", type=Path, default=ROOT / "evals/results/writer-speed-d394-2026-12-18.json")
    a = ap.parse_args()
    rows = [json.loads(l) for l in (a.folder / "bench_out.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    from nizam.generation.render import DatabaseReader
    from nizam.storage.db import connect
    reader = DatabaseReader()
    packets = {}
    with connect() as conn, conn.cursor() as cur:
        for rid in {r["run_id"] for r in rows}:
            cur.execute("SELECT packet FROM generation_run WHERE id = %s", (rid,))
            packets[rid] = from_record(cur.fetchone()[0])
    groups = collections.OrderedDict()
    for r in rows:
        groups.setdefault(f"{r['run']}:{r['cfg']}#{r.get('pass', 0)}", []).append(r)
    ref_key = next((k for k in groups if k.startswith(a.ref + "#")), None)
    ref = {r["run_id"]: r for r in groups.get(ref_key, [])}
    table, detail = {}, []
    for key, rs in groups.items():
        g = [grade(packets[r["run_id"]], r["run_id"], r["text"], r.get("finish") or "stop", reader) for r in rs]
        same = sum(1 for r in rs if r["run_id"] in ref and ref[r["run_id"]]["sha"] == r["sha"])
        pm = sum(r["prompt_ms"] or 0 for r in rs) / 1000
        gm = sum(r["gen_ms"] or 0 for r in rs) / 1000
        pn = sum(r["prompt_n"] or 0 for r in rs)
        gn = sum(r["gen_n"] or 0 for r in rs)
        dn = sum(r.get("draft_n") or 0 for r in rs)
        da = sum(r.get("draft_accepted") or 0 for r in rs)
        sm = [c.get("sm_median") for r in rs for c in (r.get("clocks") or {}).values() if c.get("sm_median")]
        table[key] = dict(replies=len(rs), read_s=round(pm, 1), read_tps=round(pn / pm) if pm else None,
                          write_s=round(gm, 1), write_tps=round(gn / gm, 1) if gm else None,
                          total_s=round(pm + gm, 1), wall_s=round(sum(r["wall_s"] for r in rs), 1),
                          draft=f"{da}/{dn}" if dn else None, sm_clock_median=statistics.median(sm) if sm else None,
                          same_text_as_ref=f"{same}/{len(rs)}", verified=sum(x.verified for x in g),
                          clean=sum(x.clean for x in g), claims_rendered=f"{sum(x.rendered for x in g)}/{sum(x.claims for x in g)}",
                          refusals=dict(collections.Counter(x.outcome for x in g if not x.verified)))
        for r, x in zip(rs, g):
            detail.append(dict(cfg=key, run_id=r["run_id"], sha=r["sha"], same_as_ref=r["run_id"] in ref and
                               ref[r["run_id"]]["sha"] == r["sha"], outcome=x.outcome, verified=x.verified,
                               claims=x.claims, rendered=x.rendered, prompt_tps=r.get("prompt_tps"),
                               gen_tps=r.get("gen_tps"), draft_n=r.get("draft_n"), draft_accepted=r.get("draft_accepted")))
    a.out.write_text(json.dumps(dict(ref=ref_key, table=table, detail=detail), indent=1, ensure_ascii=False),
                     encoding="utf-8")
    for k, t in table.items():
        print(k, json.dumps(t, ensure_ascii=False))
    print("->", a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
