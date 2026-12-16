"""D-387 measurement: what the 8B reranker adds on the served GPU path, golden DEV only.

For every dev case (answerable and abstain), scoped as evals/gate_features.py scopes it, on the LIVE GPU service:
  candidates(windows=False)  -> the slate in fused order (citations, then the 8B dense units): mode 'unreranked'
  rerank(slate)              -> the served 8B reranker (nf4, 800 x 50) and within-law pass: mode 'gpu'
Per case and mode: gate features + sufficiency label (gate_features.row), and ranking metrics over the whole slate
(NDCG@10, MRR@10, recall@10/@50, hit@1, binary gains on the necessary units, each credited once), plus the time of
each stage. Writes a gate-features-shaped file so evals/gate_fit.py can fit both modes (to a scratch calibration).
"""
import copy
import json
import math
import sys
import time
from datetime import date
from pathlib import Path

ROOT = Path("/mnt/e/Nizam_e_Qanoon")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "evals"))
from gate_features import all_cases, row  # noqa: E402

from nizam.retrieval import gate as G  # noqa: E402
from nizam.retrieval.candidates import candidates  # noqa: E402
from nizam.retrieval.query import parse  # noqa: E402
from nizam.retrieval.rerank import SLATE_WINDOWS, rerank  # noqa: E402
from nizam.storage.db import connect  # noqa: E402
from nizam.storage.lexical import Filters  # noqa: E402

OUT = Path(sys.argv[1])
prior = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else None
data = prior or {"provisional": "golden sets 1-10 are drafts (D-095, D-104)", "rule": "D-387 measurement",
                 "split": "dev", "bundle": G.BUNDLE, "built": date.today().isoformat(), "cases": {}}
cases = data["cases"]


def metrics(d, r, paths):
    gold = {u["provisionId"]: u["path"] for u in d["retrievalGold"].get("necessaryUnits") or []}
    if not gold:
        return None
    ranked = [paths.get(c.unit_id, "") for c in r.candidates]
    credited, gains = set(), []
    for p in ranked:
        g = next((u for u, gp in gold.items() if u not in credited and (p == gp or p.startswith(gp + "."))), None)
        if g:
            credited.add(g)
        gains.append(1 if g else 0)
    dcg = sum(g / math.log2(i + 2) for i, g in enumerate(gains[:10]))
    idcg = sum(1 / math.log2(i + 2) for i in range(min(len(gold), 10)))
    first = next((i for i, g in enumerate(gains, 1) if g), None)

    def rec(k):
        hit = set()
        for p in ranked[:k]:
            for u, gp in gold.items():
                if p == gp or p.startswith(gp + "."):
                    hit.add(u)
        return len(hit) / len(gold)
    return {"ndcg10": round(dcg / idcg, 4), "mrr10": round(1 / first, 4) if first and first <= 10 else 0.0,
            "recall10": round(rec(10), 4), "recall50": round(rec(50), 4), "hit1": int(first == 1)}


def dense_features(r, fu):
    """the 8B encoder's own similarity for the fused slate's bundle (unitScore as dense_units computes it)"""
    from nizam.retrieval.candidates import _load_encoder
    from nizam.retrieval.lexical import dense_units
    du, _ = dense_units(r.qvec, r.filters, _load_encoder("gpu").info)
    dmap = {u.unit_id: float(s) for u, s in du}
    bundle = r.candidates[:G.BUNDLE]
    ds = sorted((dmap[c.unit_id] for c in bundle if c.unit_id in dmap), reverse=True)
    return {"top": ds[0] if ds else None, "margin": (ds[0] - ds[1]) if len(ds) > 1 else 0.0,
            "conc": fu["conc"], "cited": fu["cited"], "agree": fu["agree"], "n_scored": len(ds)}


t_all = time.time()
if "--dense" in sys.argv:          # second pass: the dense-score features only (no rerank), slate order re-checked
    n = 0
    for d in all_cases("dev"):
        cid, q = d["caseId"], d["question"]["text"]
        rec = cases.get(cid)
        if not rec or "gpu" not in rec["modes"] or "dense" in rec["modes"]:
            continue
        j = d["scope"]["jurisdiction"]
        juris = ("fed",) if j in ("fed", "foreign") else (j, "fed")
        f = Filters(as_of=date.fromisoformat(d["scope"]["asOf"]), jurisdictions=juris)
        try:
            r = candidates(parse(q), f, 50, windows=SLATE_WINDOWS["gpu"])
            if r.degraded or r.trace.get("dense_generation") != 2:
                raise RuntimeError(f"slate degraded {r.degraded}")
            fu = rec["modes"]["unreranked"]["features"]
            rec["modes"]["dense"] = {"features": dense_features(r, fu),
                                     "sufficient": rec["modes"]["unreranked"]["sufficient"],
                                     "same_bundle": [c.unit_id for c in r.candidates[:G.BUNDLE]]
                                     == [b["unit"] for b in rec["modes"]["unreranked"]["bundle"]]}
        except Exception as exc:  # noqa: BLE001
            print(f"  {cid} ERROR {type(exc).__name__}: {str(exc)[:160]}", flush=True)
            continue
        n += 1
        OUT.write_text(json.dumps(data), encoding="utf-8")
        print(f"  {cid} dense top {rec['modes']['dense']['features']['top']}  [{n}, {round(time.time()-t_all)} s]",
              flush=True)
    print("dense done", n)
    sys.exit(0)

with connect() as conn, conn.cursor() as cur:
    for d in all_cases("dev"):
        cid, q = d["caseId"], d["question"]["text"]
        if cid in cases and "gpu" in cases[cid].get("modes", {}):
            continue
        j = d["scope"]["jurisdiction"]
        juris = ("fed",) if j in ("fed", "foreign") else (j, "fed")
        f = Filters(as_of=date.fromisoformat(d["scope"]["asOf"]), jurisdictions=juris)
        spec = parse(q)
        finding = G.pre_veto(spec, f)
        rec = {"family": d["familyId"], "stratum": d["stratum"], "script": d["question"].get("script", "latin"),
               "expected": d["expectedOutcome"], "abstention_code": (d.get("abstention") or {}).get("code"),
               "veto": finding.__dict__ if finding else None, "modes": {}}
        try:
            t = time.perf_counter()
            r = candidates(spec, f, 50, windows=SLATE_WINDOWS["gpu"])
            tc = (time.perf_counter() - t) * 1000
            if r.degraded or r.trace.get("dense_generation") != 2:
                raise RuntimeError(f"slate degraded {r.degraded} gen {r.trace.get('dense_generation')}")
            ru = copy.deepcopy(r)
            ru.degraded = "unreranked"
            t = time.perf_counter()
            rr = rerank(copy.deepcopy(r))
            trr = (time.perf_counter() - t) * 1000
            if rr.degraded:
                raise RuntimeError(f"rerank degraded {rr.degraded} {rr.trace.get('degraded_stages')}")
        except Exception as exc:  # noqa: BLE001 -- recorded, the case is retried on the next run
            print(f"  {cid} ERROR {type(exc).__name__}: {str(exc)[:160]}", flush=True)
            continue
        ids = list({c.unit_id for c in r.candidates} | {c.unit_id for c in rr.candidates})
        cur.execute("SELECT id::text, path::text FROM provision WHERE id = ANY(%s::uuid[])", (ids,))
        paths = dict(cur.fetchall())
        rec["modes"]["unreranked"] = row(d, ru, "unreranked", tc, cur) | {"metrics": metrics(d, ru, paths)}
        rec["modes"]["gpu"] = row(d, rr, "gpu", tc + trr, cur) | {"metrics": metrics(d, rr, paths)}
        # the 8B encoder's own similarity for the fused slate (a fairer no-reranker gate than RRF scores, which are a
        # function of rank): unitScore as the dense generator computes it (DB only, the question vector replayed)
        try:
            rec["modes"]["dense"] = {"features": dense_features(r, rec["modes"]["unreranked"]["features"]),
                                     "sufficient": rec["modes"]["unreranked"]["sufficient"]}
        except Exception as exc:  # noqa: BLE001
            print(f"  {cid} dense scores: {type(exc).__name__}: {str(exc)[:120]}", flush=True)
        rec["ms"] = {"candidates": round(tc), "rerank": round(trr),
                     "rerank_score": (rr.trace.get("rerank") or {}).get("score_ms"),
                     "encode": r.trace.get("encode_ms")}
        cases[cid] = rec
        OUT.write_text(json.dumps(data), encoding="utf-8")
        u, g = rec["modes"]["unreranked"], rec["modes"]["gpu"]
        print(f"  {cid} {d['stratum']:<12} suff {u['sufficient']}->{g['sufficient']} "
              f"ndcg {(u['metrics'] or {}).get('ndcg10')}->{(g['metrics'] or {}).get('ndcg10')} "
              f"cand {rec['ms']['candidates']} rr {rec['ms']['rerank']} ms  [{len(cases)} done, "
              f"{round(time.time() - t_all)} s]", flush=True)
print("done", len(cases))
