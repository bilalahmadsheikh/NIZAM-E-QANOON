"""D-388: one live batch against another on the same golden DEV questions (.scratch/live_measure2.py's picks): the
outcome, the judgments shown (case ids, in order) and the judgment step's outcome, and the time of each stage from the
INV-3 trail (retrieve, precedent, write_and_check, total). Identity of what is shown is the check that parallel
discovery and parallel judge slots changed nothing; the times are what they saved.

    python evals/live_compare.py BEFORE_DIR AFTER_DIR OUT.json
"""
from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path


def load(d: Path) -> dict:
    out = {}
    for f in sorted(p for p in d.glob("S*.json") if p.name[:1] == "S" and p.stem != "summary"):
        ev = json.loads(f.read_text(encoding="utf-8"))["events"]
        ans = next((p for e, _, p in ev if e == "answer"), None) or {}
        err = next((p for e, _, p in ev if e in ("error", "http_error")), None)
        prec = (ans.get("trail") or {}).get("precedent") or {}
        # the situation judge's label for each judgment it read, in order (INV-3), and the judgments the answer cites
        shown = dict(labels=prec.get("labels"), candidates=prec.get("candidates"), kept=prec.get("kept"),
                     cited=sorted(c.get("judgment_id") for c in (ans.get("citations") or {}).values()
                                  if isinstance(c, dict) and c.get("judgment_id")))
        out[f.stem] = dict(outcome=ans.get("outcome") or (err and "error"), error=err and (err.get("code") or err),
                           precedent=prec.get("outcome"), shown=shown,
                           timing=(ans.get("trail") or {}).get("timing_ms") or {},
                           first_found=next((t for e, t, _ in ev if e == "found"), None))
    return out


before, after = load(Path(sys.argv[1])), load(Path(sys.argv[2]))
rows, stages = [], ("retrieve", "precedent", "write_and_check", "total")
for case in sorted(set(before) & set(after)):
    b, a = before[case], after[case]
    rows.append(dict(case=case, outcome=(b["outcome"], a["outcome"]), judgments=(b["precedent"], a["precedent"]),
                     same_shown=b["shown"] == a["shown"], shown=(b["shown"], a["shown"]),
                     **{s: (b["timing"].get(s), a["timing"].get(s)) for s in stages}))
both = [r for r in rows if r["outcome"] == ("answer", "answer")]


def med(stage, i):
    v = [r[stage][i] / 1000 for r in both if r[stage][i] is not None]
    return round(statistics.median(v), 1) if v else None


summary = dict(cases=len(rows), answered_both=len(both),
               same_outcome=sum(1 for r in rows if r["outcome"][0] == r["outcome"][1]),
               same_judgments_shown=sum(1 for r in both if r["same_shown"]),
               same_precedent_outcome=sum(1 for r in both if r["judgments"][0] == r["judgments"][1]),
               median_s={s: dict(before=med(s, 0), after=med(s, 1)) for s in stages})
Path(sys.argv[3]).write_text(json.dumps(dict(summary=summary, rows=rows), indent=1, ensure_ascii=False),
                             encoding="utf-8")
print(json.dumps(summary, indent=1))
for r in rows:
    print(r["case"], r["outcome"], r["judgments"], "same" if r["same_shown"] else f"DIFF {r['shown']}",
          {s: r[s] for s in stages})
