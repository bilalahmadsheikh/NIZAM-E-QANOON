"""D-388 proof, on the live GPU service (golden DEV only): the second reranker copy and the judgment search beside the
law search change no output, and what they save.

    python evals/parallel_identity.py FEATURES.json PRECEDENT.json OUT.json [n_law] [n_both]

FEATURES.json / PRECEDENT.json: D-387's runs (evals/reranker_worth.py, evals/precedent_seed_check.py) on the service
as it was (one reranker copy, output head kept). Checks:
  A. /health: both copies loaded, and what each card holds.
  B. law ranking (lane first, card 1): the first n_law dev questions re-ranked -- the bundle's units, their order and
     the reranker's scores against D-387's, and the gate's features.
  C. the judgment search's chooser on lane second (card 0): the 24 questions' judgments and paragraphs against
     D-387's (chosen on card 1), and its time.
  D. both at once: n_both questions, law search and judgment search in turn and then together; wall time, and the
     results of the two ways compared.
"""
import copy
import json
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

ROOT = Path("/mnt/e/Nizam_e_Qanoon")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "evals"))
from gate_features import all_cases  # noqa: E402

from nizam.domain.precedent import context_for  # noqa: E402
from nizam.retrieval import gate as G  # noqa: E402
from nizam.retrieval.candidates import candidates  # noqa: E402
from nizam.retrieval.query import parse  # noqa: E402
from nizam.retrieval.rerank import SLATE_WINDOWS, rerank  # noqa: E402
from nizam.storage.lexical import Filters  # noqa: E402

feats = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))["cases"]
prec = {r["case"]: r for r in json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))}
OUT = Path(sys.argv[3])
n_law = int(sys.argv[4]) if len(sys.argv) > 4 else 60
n_both = int(sys.argv[5]) if len(sys.argv) > 5 else 12
out = {}
import os  # noqa: E402

req = urllib.request.Request(os.environ["NIZAM_GPU_RERANKER_URL"] + "/health",
                             headers={"Authorization": "Bearer " + os.environ["NIZAM_GPU_TOKEN"]})
h = json.loads(urllib.request.urlopen(req, timeout=60).read())
out["health"] = {k: h.get(k) for k in ("encoder", "reranker", "reranker_second")}
print("A health:", json.dumps(out["health"])[:900], flush=True)
if not h.get("reranker_second"):
    print("A: NO SECOND COPY LOADED -- lane second is served by the first copy", flush=True)

dev = {d["caseId"]: d for d in all_cases("dev")}


def law(d):
    j = d["scope"]["jurisdiction"]
    f = Filters(as_of=date.fromisoformat(d["scope"]["asOf"]), jurisdictions=("fed",) if j in ("fed", "foreign")
                else (j, "fed"))
    r = candidates(parse(d["question"]["text"]), f, 50, windows=SLATE_WINDOWS["gpu"])
    if r.degraded:
        raise RuntimeError(f"slate degraded {r.degraded}")
    rr = rerank(copy.deepcopy(r))
    if rr.degraded:
        raise RuntimeError(f"rerank degraded {rr.degraded}")
    return rr


def discover(d):
    return context_for(d["question"]["text"], as_of=date.fromisoformat(d["scope"]["asOf"]), gate=False,
                       seed_units=[], seed_kind="none")


def hits(ctx):
    items = getattr(ctx, "items", None) or getattr(ctx, "nearest", None) or ()
    return [[str(i.judgment_id), str(i.paragraph_id)] for i in items]


# B. law ranking on lane first
rows, same_order, max_diff = [], 0, 0.0
for cid in [c for c in dev if c in feats and "gpu" in feats[c]["modes"]][:n_law]:
    try:
        rr = law(dev[cid])
    except Exception as exc:  # noqa: BLE001
        print(f"  B {cid} ERROR {type(exc).__name__}: {str(exc)[:120]}", flush=True)
        continue
    old = feats[cid]["modes"]["gpu"]["bundle"]
    new = [(c.unit_id, c.rerank_score) for c in rr.candidates[:G.BUNDLE]]
    order = [b["unit"] for b in old] == [u for u, _ in new]
    diff = max((abs(b["rerank"] - s) for b, (_u, s) in zip(old, new) if s is not None), default=0.0)
    fnew = G.features(rr, "gpu")
    fold = feats[cid]["modes"]["gpu"]["features"]
    rows.append(dict(case=cid, same_order=order, max_score_diff=round(diff, 6),
                     top=(fold["top"], fnew["top"]), margin=(fold["margin"], fnew["margin"])))
    same_order += order
    max_diff = max(max_diff, diff)
    print(f"  B {cid} order {'same' if order else 'DIFFERENT'} max |score diff| {diff:.6f}", flush=True)
out["law_lane_first"] = dict(n=len(rows), same_order=same_order, max_score_diff=round(max_diff, 6), rows=rows)
OUT.write_text(json.dumps(out, indent=1), encoding="utf-8")

# C. the chooser on lane second
crow, same = [], 0
for cid, old in prec.items():
    t = time.perf_counter()
    ctx = discover(dev[cid])
    ms = round((time.perf_counter() - t) * 1000)
    tr = (getattr(ctx, "trace", {}) or {}).get("search") or {}
    ok = hits(ctx) == old["none"]["hits"]
    same += ok
    crow.append(dict(case=cid, same=ok, ms=ms, chooser_ms=(tr.get("stage_ms") or {}).get("chooser"),
                     chooser=tr.get("paragraph_chooser")))
    print(f"  C {cid} {'same' if ok else 'DIFFERENT'} {ms} ms chooser {(tr.get('stage_ms') or {}).get('chooser')}",
          flush=True)
out["chooser_lane_second"] = dict(n=len(crow), same=same, rows=crow)
OUT.write_text(json.dumps(out, indent=1), encoding="utf-8")

# D. both at once
drow = []
for cid in list(prec)[:n_both]:
    d = dev[cid]
    t = time.perf_counter()
    a1 = law(d)
    a2 = discover(d)
    seq = time.perf_counter() - t
    t = time.perf_counter()
    with ThreadPoolExecutor(2) as pool:
        fl, fd = pool.submit(law, d), pool.submit(discover, d)
        b1, b2 = fl.result(), fd.result()
    par = time.perf_counter() - t
    same_law = [c.unit_id for c in a1.candidates[:G.BUNDLE]] == [c.unit_id for c in b1.candidates[:G.BUNDLE]]
    same_j = hits(a2) == hits(b2)
    drow.append(dict(case=cid, in_turn_s=round(seq, 1), together_s=round(par, 1), same_law=same_law,
                     same_judgments=same_j))
    print(f"  D {cid} in turn {seq:.1f} s, together {par:.1f} s, law same {same_law}, judgments same {same_j}",
          flush=True)
out["both_at_once"] = dict(n=len(drow), rows=drow)
OUT.write_text(json.dumps(out, indent=1), encoding="utf-8")
print("done", json.dumps({k: {x: v[x] for x in v if x != "rows"} for k, v in out.items() if k != "health"}))
