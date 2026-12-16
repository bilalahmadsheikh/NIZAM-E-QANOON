"""D-387: is judgment discovery independent of the law result, and where does its time go? Golden DEV only.

For N dev cases the rerank run scored (features.json from evals/reranker_worth.py), the law seed is that case's served
reranked bundle (its top-10 units). context_for(..., gate=False) runs twice on the live GPU service:
  with the seed (what precedent_for does after the law gate passes) and with none (what could run beside law search).
Compares the discovered judgments (id, paragraph, order) and records each run's time and the search's stage_ms, and how
many discovered judgments cite a seed unit (the situation gate's condition 1, which reads at most 5).
"""
import json
import sys
import time
from datetime import date
from pathlib import Path

ROOT = Path("/mnt/e/Nizam_e_Qanoon")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "evals"))
from gate_features import all_cases  # noqa: E402

from nizam.domain.precedent import context_for  # noqa: E402

feats = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))["cases"]
out_path = Path(sys.argv[2])
n = int(sys.argv[3]) if len(sys.argv) > 3 else 24
out = []
picked = 0
for d in all_cases("dev"):
    cid = d["caseId"]
    c = feats.get(cid)
    if not c or d["expectedOutcome"] not in ("answer", "conditional") or "gpu" not in c["modes"]:
        continue
    if picked % 1 == 0 and picked >= n:
        break
    picked += 1
    q, day = d["question"]["text"], date.fromisoformat(d["scope"]["asOf"])
    seed = [b["unit"] for b in c["modes"]["gpu"]["bundle"]]
    row = {"case": cid, "stratum": d["stratum"]}
    for name, kw in (("none", dict(seed_units=[], seed_kind="none")),
                     ("seeded", dict(seed_units=seed, seed_kind="context"))):
        t = time.perf_counter()
        ctx = context_for(q, as_of=day, gate=False, **kw)
        ms = round((time.perf_counter() - t) * 1000)
        items = getattr(ctx, "items", None) or getattr(ctx, "nearest", None) or ()
        tr = getattr(ctx, "trace", {}) or {}
        row[name] = {"ms": ms, "kind": type(ctx).__name__, "code": getattr(ctx, "code", None),
                     "hits": [[str(i.judgment_id), str(i.paragraph_id)] for i in items],
                     "citing_law": sum(1 for i in items if getattr(i, "interprets", None)),
                     "stage_ms": (tr.get("search") or {}).get("stage_ms")}
    row["same"] = row["none"]["hits"] == row["seeded"]["hits"]
    out.append(row)
    out_path.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"  {cid} same={row['same']} none {row['none']['ms']} ms seeded {row['seeded']['ms']} ms "
          f"hits {len(row['seeded']['hits'])} citing_law {row['seeded']['citing_law']} "
          f"stages {row['seeded']['stage_ms']}", flush=True)
print("done", len(out), "same", sum(r["same"] for r in out))
