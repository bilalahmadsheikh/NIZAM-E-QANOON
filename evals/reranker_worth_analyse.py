"""D-387 analysis: ranking, bundle sufficiency, gate coverage and latency, unreranked vs reranked (golden DEV only).
argv[1] = features.json from evals/reranker_worth.py, argv[2] = summary json to write."""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path("/mnt/e/Nizam_e_Qanoon")
sys.path.insert(0, str(ROOT / "evals"))
sys.path.insert(0, str(ROOT))
from gate_fit import SETS, TARGETS, MIN_COVERAGE, TIE, oof, log_loss, choose_tau, fit, predict  # noqa: E402
from paired_bootstrap import paired  # noqa: E402

data = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
cases = data["cases"]
out = {"cases": len(cases)}

# ---- ranking, answerable cases with gold units --------------------------------------------------------------------
keys = ("ndcg10", "mrr10", "recall10", "recall50", "hit1")
rank = {}
both = [(cid, c) for cid, c in sorted(cases.items())
        if c["modes"].get("gpu", {}).get("metrics") and c["modes"].get("unreranked", {}).get("metrics")]
for k in keys:
    a = [{"case": cid, k: c["modes"]["unreranked"]["metrics"][k]} for cid, c in both]
    b = [{"case": cid, k: c["modes"]["gpu"]["metrics"][k]} for cid, c in both]
    rank[k] = {"unreranked": round(float(np.mean([x[k] for x in a])), 4),
               "reranked": round(float(np.mean([x[k] for x in b])), 4), "diff": paired(a, b, k)}
out["ranking"] = {"n": len(both), **rank}
# per stratum NDCG
strata = {}
for cid, c in both:
    s = strata.setdefault(c["stratum"], {"n": 0, "u": [], "g": []})
    s["n"] += 1
    s["u"].append(c["modes"]["unreranked"]["metrics"]["ndcg10"])
    s["g"].append(c["modes"]["gpu"]["metrics"]["ndcg10"])
out["ndcg_by_stratum"] = {k: {"n": v["n"], "unreranked": round(float(np.mean(v["u"])), 4),
                              "reranked": round(float(np.mean(v["g"])), 4)} for k, v in sorted(strata.items())}
# win / loss counts
w = sum(1 for _, c in both if c["modes"]["gpu"]["metrics"]["ndcg10"] > c["modes"]["unreranked"]["metrics"]["ndcg10"])
l = sum(1 for _, c in both if c["modes"]["gpu"]["metrics"]["ndcg10"] < c["modes"]["unreranked"]["metrics"]["ndcg10"])
out["ndcg_wins_losses_ties"] = [w, l, len(both) - w - l]

# ---- bundle sufficiency (every necessary unit in the bundle the writer reads) ------------------------------------
ans = [(cid, c) for cid, c in cases.items() if c["expected"] == "answer" and "gpu" in c["modes"]]
su = sum(c["modes"]["unreranked"]["sufficient"] for _, c in ans)
sg = sum(c["modes"]["gpu"]["sufficient"] for _, c in ans)
gained = sorted(cid for cid, c in ans if c["modes"]["gpu"]["sufficient"] and not c["modes"]["unreranked"]["sufficient"])
lost = sorted(cid for cid, c in ans if c["modes"]["unreranked"]["sufficient"] and not c["modes"]["gpu"]["sufficient"])
out["sufficiency"] = {"answerable": len(ans), "unreranked": su, "reranked": sg, "gained": gained, "lost": lost,
                      "diff": paired([{"case": cid, "s": c["modes"]["unreranked"]["sufficient"]} for cid, c in ans],
                                     [{"case": cid, "s": c["modes"]["gpu"]["sufficient"]} for cid, c in ans], "s")}
out["expected_counts"] = {e: sum(1 for c in cases.values() if c["expected"] == e)
                          for e in sorted({c["expected"] for c in cases.values()})}


# ---- gate: fit each mode by the D-102 rule (leave-one-family-out, 0.95 then 0.90 with 10% coverage) ---------------
def gate(mode, reach):
    rows = [(cid, c, c["modes"][mode]) for cid, c in sorted(cases.items())
            if mode in c["modes"] and not (reach and c.get("veto"))]
    scored = [(cid, c, m) for cid, c, m in rows if m["features"]["top"] is not None]
    y = np.array([m["sufficient"] for _, _, m in scored], dtype=float)
    groups = [c["family"] for _, c, _ in scored]
    best = None
    sets = {}
    for name, feats in SETS.items():
        X = np.array([[m["features"][f] for f in feats] for _, _, m in scored], dtype=float)
        p = oof(X, y, groups)
        ll = log_loss(p, y)
        sets[name] = round(ll, 4)
        if best is None or ll < best[1] - TIE or (abs(ll - best[1]) <= TIE and len(feats) < len(SETS[best[0]])):
            best = (name, ll, p)
    name, ll, p = best
    rep = {"rows": len(rows), "scored": len(scored), "sufficient": int(y.sum()), "chosen": name,
           "features": SETS[name], "oof_log_loss": round(ll, 4), "sets_log_loss": sets}
    for t in TARGETS:
        tau = choose_tau(p, y, t)
        if tau is None:
            rep[f"at_{t}"] = {"tau": None, "coverage": 0.0}
            continue
        m = p >= tau
        rep[f"at_{t}"] = {"tau": round(tau, 4), "answered": int(m.sum()),
                          "right": int((m & (y == 1)).sum()), "wrong": int((m & (y == 0)).sum()),
                          "precision": round(float(y[m].mean()), 4),
                          "coverage": round(float((m & (y == 1)).sum() / y.sum()), 4)}
    # coverage at equal precision levels on the risk-coverage curve
    order = np.argsort(-p)
    curve = {}
    for prec in (0.99, 0.95, 0.90, 0.85):
        bestn = 0
        for n in range(5, len(p) + 1):
            if y[order[:n]].mean() >= prec:
                bestn = n
        curve[str(prec)] = {"answered": bestn, "right": int(y[order[:bestn]].sum()),
                            "coverage": round(float(y[order[:bestn]].sum() / y.sum()), 4)}
    rep["max_coverage_at_precision"] = curve
    return rep


out["gate"] = {}
for reach in (False, True):
    for mode in ("unreranked", "dense", "gpu"):
        if all(mode in c["modes"] for c in cases.values()):
            out["gate"][f"{mode}{'_reach' if reach else ''}"] = gate(mode, reach)

# ---- the SERVED calibration applied to these reranked features (no refit): what the live gate would do -----------
cal = json.loads((ROOT / "nizam/retrieval/gate_calibration.json").read_text(encoding="utf-8"))
for mname, mc in cal["modes"].items():
    if mname not in ("gpu", "gpu-nf4"):
        continue
    X = np.array([[c["modes"]["gpu"]["features"][f] if c["modes"]["gpu"]["features"]["top"] is not None else np.nan
                   for f in mc["features"]] for c in cases.values()], dtype=float)
    y = np.array([c["modes"]["gpu"]["sufficient"] for c in cases.values()])
    veto = np.array([bool(c.get("veto")) for c in cases.values()])
    ok = ~np.isnan(X).any(1)
    p = np.full(len(y), -1.0)
    p[ok] = predict(X[ok], np.array(mc["mean"]), np.array(mc["scale"]), np.array(mc["coef"]), mc["intercept"])
    passed = (p >= mc["tau"]) & ~veto
    out[f"served_{mname}_on_these"] = {"tau": mc["tau"], "features": mc["features"], "answered": int(passed.sum()),
                                       "right": int((passed & (y == 1)).sum()), "wrong": int((passed & (y == 0)).sum()),
                                       "sufficient_total": int(y.sum()),
                                       "coverage": round(float((passed & (y == 1)).sum() / y.sum()), 4)}

# ---- latency -------------------------------------------------------------------------------------------------------
def q(v):
    v = np.array([x for x in v if x is not None], dtype=float)
    return {"n": len(v), "median": round(float(np.median(v))), "p90": round(float(np.percentile(v, 90))),
            "mean": round(float(v.mean()))}


out["ms"] = {k: q([c.get("ms", {}).get(k) for c in cases.values()])
             for k in ("candidates", "rerank", "rerank_score", "encode")}
out["dense_same_bundle"] = [sum(1 for c in cases.values() if c["modes"].get("dense", {}).get("same_bundle")),
                            sum(1 for c in cases.values() if "dense" in c["modes"])]
Path(sys.argv[2]).write_text(json.dumps(out, indent=1), encoding="utf-8")
print(json.dumps({k: v for k, v in out.items() if k not in ("gate",)}, indent=1)[:6000])
for k, v in out["gate"].items():
    print(k, {x: v[x] for x in ("scored", "sufficient", "chosen", "at_0.95", "at_0.9")})
