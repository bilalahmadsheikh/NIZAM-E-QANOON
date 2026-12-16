"""D-388: is the situation judge's label the same when its calls run in turn (NIZAM_JUDGE_PARALLEL=1) and together
(5, the writer's four slots), and the same from one run to the next? The live batch (evals/live_compare.py) changed 3
of 29 labels against D-385; this separates the slots from the judge's own run-to-run variation. For each golden DEV
question: the law searched once and the judgments found once (as served), then the same judge calls repeated, in turn
and together, `--repeats` times each. Needs the live writer (NIZAM_WRITER_URL/TOKEN) and the GPU service.

    python evals/judge_determinism.py OUT.json CASE [CASE ...]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from nizam.api.answers import filters_for, judge  # noqa: E402
from nizam.domain.precedent import context_for, seed_from  # noqa: E402
from nizam.domain.precedent.situation import ProviderJudge, situation_gate  # noqa: E402
from nizam.retrieval.gate import Abstention, retrieve  # noqa: E402
from nizam.storage.authority import Subordinate  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("out")
ap.add_argument("cases", nargs="+")
ap.add_argument("--repeats", type=int, default=2)
a = ap.parse_args()
rows = {json.loads(line)["caseId"]: json.loads(line) for f in sorted((ROOT / "evals/golden").glob(
    "golden-pk-v1-set*.draft.jsonl")) for line in f.read_text(encoding="utf-8").splitlines() if line.strip()}
provider, model = judge()
out = []
for cid in a.cases:
    r = rows[cid]
    q, sc = r["question"]["text"][:600], r["scope"]
    terr = sc.get("territory") if sc.get("territory") in ("punjab", "sindh", "kp", "balochistan", "ict", "ajk", "gb") else ""
    day = date.fromisoformat(sc["asOf"]) if sc.get("asOf") else date.today()
    law = retrieve(q, filters_for(day, terr), territory_check=bool(terr))
    if isinstance(law, Abstention):
        out.append(dict(case=cid, law="abstained"))
        continue
    ungated = context_for(q, as_of=day, forum=Subordinate(terr) if terr else None, gate=False, **seed_from(law))
    runs = []
    for width in ("1", "5") * a.repeats:
        os.environ["NIZAM_JUDGE_PARALLEL"] = width
        t = time.time()
        prec = situation_gate(ungated, ProviderJudge(provider, model), judge_model=model)
        tr = (getattr(prec, "trace", None) or {}).get("situation") or {}
        runs.append(dict(width=int(width), s=round(time.time() - t, 1), labels=tr.get("labels"), kept=tr.get("kept")))
        print(cid, width, runs[-1]["s"], [lab for _, lab in (tr.get("labels") or [])], flush=True)
    base = runs[0]["labels"]
    out.append(dict(case=cid, runs=runs, all_same=all(x["labels"] == base for x in runs),
                    serial_same=all(x["labels"] == base for x in runs if x["width"] == 1),
                    parallel_same=all(x["labels"] == runs[1]["labels"] for x in runs if x["width"] == 5)))
Path(a.out).write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
print(json.dumps([{k: v for k, v in o.items() if k != "runs"} for o in out], indent=1))
