"""D-388 (the open question from D-386): the gate's margin counts another copy of the same section as a rival. With no
area chosen, the federal Penal Code's s.302 and a province's copy of it both lead, and the margin between them is near
zero, so a question whose law is plain abstains. This measures the alternative on golden DEV, with the served
calibration and tau unchanged (INV-2, D-371): the margin taken against the best bundle candidate that is NOT a copy of
the lead unit (the search route's copy key, nizam/api/search.copy_key: title without brackets or years, year, label).
No model runs: the reranker scores are D-387's (features.json).

    python evals/margin_copies.py FEATURES.json OUT.json

Every case whose decision changes is listed with its question and whether its bundle is sufficient, so each is read.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from nizam.retrieval.gate import copy_key  # noqa: E402
from nizam.storage.db import connect  # noqa: E402

feat_path, out_path = Path(sys.argv[1]), Path(sys.argv[2])
F = json.loads(feat_path.read_text(encoding="utf-8"))
cal = json.loads((ROOT / "nizam/retrieval/gate_calibration.json").read_text(encoding="utf-8"))
MODE = "gpu-nf4"
m = cal["modes"][MODE]


def prob(feats: dict) -> float:
    z = sum(w * ((feats[f] - mu) / sd) for f, w, mu, sd in zip(m["features"], m["coef"], m["mean"], m["scale"]))
    z += m["intercept"]
    return 1.0 / (1.0 + math.exp(-z)) if z >= -700 else 0.0


units = sorted({b["unit"] for c in F["cases"].values() for b in (c["modes"].get("gpu") or {}).get("bundle", [])})
with connect() as conn, conn.cursor() as cur:
    cur.execute("""SELECT p.id::text, p.label, i.short_title, i.year, i.jurisdiction::text
                     FROM provision p JOIN instrument i ON i.id = p.instrument_id WHERE p.id = ANY(%s::uuid[])""",
                (units,))
    meta = {r[0]: r[1:] for r in cur.fetchall()}
questions = {}
for p in sorted((ROOT / "evals/golden").glob("golden-pk-v1-set*.draft.jsonl")):
    for line in p.read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            questions[r["caseId"]] = (r.get("question") or {}).get("text")

rows, changed = [], []
for cid, c in F["cases"].items():
    g = c["modes"].get("gpu")
    if not g or g["features"]["top"] is None:
        continue
    scored = sorted((b for b in g["bundle"] if b.get("rerank") is not None), key=lambda b: -b["rerank"])
    lead = scored[0]
    lm = meta.get(lead["unit"])
    key = copy_key(lm[1], lm[2], lm[0]) if lm else None
    rivals = [b for b in scored[1:] if not (key and (mm := meta.get(b["unit"])) and copy_key(mm[1], mm[2], mm[0]) == key)]
    copies = len(scored) - 1 - len(rivals)
    old = dict(g["features"])
    new = dict(old)
    if rivals:
        new["margin"] = round(lead["rerank"] - rivals[0]["rerank"], 6)
    else:            # every other scored candidate is a copy of the lead: the margin is to the last of them
        new["margin"] = round(lead["rerank"] - scored[-1]["rerank"], 6) if len(scored) > 1 else 0.0
    p0, p1 = prob(old), prob(new)
    veto = bool(c.get("veto"))
    d0, d1 = (p0 >= m["tau"]) and not veto, (p1 >= m["tau"]) and not veto
    row = dict(case=cid, expected=c["expected"], sufficient=g["sufficient"], veto=veto, copies=copies,
               lead=f"{lm[1]} {lm[2]} s.{lm[0]} ({lm[3]})" if lm else None,
               margin_old=old["margin"], margin_new=new["margin"], p_old=round(p0, 4), p_new=round(p1, 4),
               answered_old=d0, answered_new=d1)
    rows.append(row)
    if d0 != d1:
        changed.append({**row, "question": questions.get(cid)})


def tally(key):
    a = [r for r in rows if r[key]]
    return dict(answered=len(a), right=sum(1 for r in a if r["sufficient"]),
                wrong=sum(1 for r in a if not r["sufficient"]),
                answered_unanswerable=sum(1 for r in a if r["expected"] != "answer"))


out = dict(rule="D-388 margin over copies", calibration=cal.get("version"), mode=MODE, tau=m["tau"],
           cases=len(rows), with_copies_in_bundle=sum(1 for r in rows if r["copies"]),
           margin_changed=sum(1 for r in rows if r["margin_old"] != r["margin_new"]),
           before=tally("answered_old"), after=tally("answered_new"), changed=changed, rows=rows)
out_path.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
print(json.dumps({k: v for k, v in out.items() if k not in ("rows",)}, indent=1, ensure_ascii=False))
