"""situation_gate_fit.py OUT --judge RESULTS_JSON --rerank RERANK_OUT_DIR [--write-calibration] : fit the situation
gate (D-276, D-277) on the dev pairs, under evals/results/situation-gate-rule-2026-12-06.json (fixed before labels).

OUT is situation_pairs.py's directory (pairs.jsonl, features.jsonl, rerank-index.json, blind40-labels-author.json).
RESULTS_JSON is gen_smoke_kernel.py's results.json of the labelling run (the writer's replies, one per pair);
RERANK_OUT_DIR holds rerank_kernel.py's scores-qwen3-8b.npy (row order = rerank/pairs.jsonl = rerank-index.json).

Steps: parse the labels; agreement with the author's blind 40 (the rule's precondition); the features; out-of-fold
fits by golden family for every candidate set; the chosen set and tau; the report (OUT/situation-gate-report.json).
--write-calibration writes nizam/domain/precedent/situation_calibration.json, only when the rule passed.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "evals"))

from gate_fit import choose_tau, fit, oof, predict  # noqa: E402

RULE_PATH = ROOT / "evals/results/situation-gate-rule-2026-12-06.json"
CAL_PATH = ROOT / "nizam/domain/precedent/situation_calibration.json"
LABELS = ("same_situation", "related", "unrelated")


def wilson(k: int, n: int, z: float = 1.96):
    if not n:
        return (None, None)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    r = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (round((c - r) / d, 3), round((c + r) / d, 3))


def labels_from(results: Path) -> dict:
    res = json.loads(results.read_text(encoding="utf-8"))
    out = {}
    for r in res.get("replies", []):
        try:
            d = json.loads(r.get("text") or "")
            if d.get("label") in LABELS:
                out[r["request_id"]] = dict(label=d["label"], same_law=bool(d.get("same_law")), why=d.get("why"))
        except (ValueError, AttributeError):
            pass
    return out


def families() -> dict:
    fam = {}
    for p in sorted((ROOT / "evals/golden").glob("golden-pk-v1-set*.draft.jsonl")):
        for x in open(p, encoding="utf-8"):
            c = json.loads(x)
            fam[c["caseId"]] = c["familyId"]
    return fam


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--judge", type=Path, required=True)
    ap.add_argument("--rerank", type=Path, required=True)
    ap.add_argument("--write-calibration", action="store_true")
    a = ap.parse_args()
    rule = json.loads(RULE_PATH.read_text(encoding="utf-8"))
    pairs = {json.loads(x)["pid"]: json.loads(x) for x in open(a.out / "pairs.jsonl", encoding="utf-8")}
    feats = {json.loads(x)["pid"]: json.loads(x) for x in open(a.out / "features.jsonl", encoding="utf-8")}
    labels = labels_from(a.judge)
    rep: dict = dict(rule=str(RULE_PATH.relative_to(ROOT)), pairs=len(pairs), labelled=len(labels),
                     label_counts={k: sum(v["label"] == k for v in labels.values()) for k in LABELS})
    # 1. the precondition: the writer's labels against the author's blind 40
    author = json.loads((a.out / "blind40-labels-author.json").read_text(encoding="utf-8"))["labels"]
    both = [p for p in author if p in labels]
    agree = sum((author[p] == "same_situation") == (labels[p]["label"] == "same_situation") for p in both)
    exact = sum(author[p] == labels[p]["label"] for p in both)
    rep["agreement"] = dict(pairs=len(both), same_situation_vs_not=round(agree / len(both), 3) if both else None,
                            three_way=round(exact / len(both), 3) if both else None,
                            disagreements=[dict(pid=p, author=author[p], writer=labels[p]["label"],
                                                why=labels[p]["why"]) for p in both
                                           if (author[p] == "same_situation") != (labels[p]["label"] == "same_situation")])
    ok_labels = bool(both) and agree / len(both) >= 0.80
    rep["labels_usable"] = ok_labels
    # 2. the features: the 8B reranker's scores joined by the index
    index = json.loads((a.out / "rerank-index.json").read_text(encoding="utf-8"))
    scores = np.load(a.rerank / "scores-qwen3-8b.npy")
    if len(scores) != len(index):
        raise SystemExit(f"{len(scores)} reranker scores for {len(index)} rows")
    rr: dict = {}
    for (pid, which), s in zip(index, scores):
        d = rr.setdefault(pid, {})
        if which == "para":
            d["rr_para"] = float(s)
        else:
            d["rr_facts"] = max(d.get("rr_facts", -1e9), float(s))
    fam = families()
    rows = []
    for pid, p in pairs.items():
        if pid not in labels or pid not in feats:
            continue
        f = dict(feats[pid], **rr.get(pid, {}))
        f.setdefault("rr_facts", f.get("rr_para"))           # a judgment with no opening paragraph held
        rows.append(dict(pid=pid, case=p["case"], family=fam.get(p["case"], p["case"]), sc=p["supreme_court"],
                         y=1 if labels[pid]["label"] == "same_situation" else 0, f=f))
    y = np.array([r["y"] for r in rows], dtype=float)
    groups = [r["family"] for r in rows]
    cases = sorted({r["case"] for r in rows})
    ceiling = {r["case"] for r in rows if r["y"]}
    rep["ceiling"] = dict(questions=len(cases), with_a_same_situation_pair=len(ceiling),
                          share=round(len(ceiling) / len(cases), 3) if cases else None)
    # 3. every candidate set out of fold; tau out of fold
    results = {}
    for name, cols in rule["candidate_feature_sets"].items():
        X = np.array([[float(r["f"].get(c) if r["f"].get(c) is not None else 0.0) for c in cols] for r in rows])
        p = oof(X, y, groups)
        tau = choose_tau(p, y, rule["target_answered_precision"])
        if tau is None:
            results[name] = dict(features=cols, tau=None)
            continue
        m = p >= tau
        k, n = int(y[m].sum()), int(m.sum())
        passed_cases = {rows[i]["case"] for i in np.where(m)[0]}
        results[name] = dict(features=cols, tau=round(tau, 6), passed=n, correct=k, precision=round(k / n, 3),
                             wilson=wilson(k, n), coverage_of_positives=round(k / max(1, int(y.sum())), 3),
                             questions_with_a_pass=len(passed_cases),
                             supreme_court_share=round(sum(rows[i]["sc"] for i in np.where(m)[0]) / n, 3))
    rep["candidates"] = results
    ok = {k: v for k, v in results.items() if v.get("tau") is not None and v["passed"] >= rule["min_pass"]}
    chosen = None
    if ok:
        best = max(v["coverage_of_positives"] for v in ok.values())
        chosen = min((k for k, v in ok.items() if v["coverage_of_positives"] >= best - 0.005),
                     key=lambda k: len(ok[k]["features"]))
    rep["chosen"] = chosen
    rep["rule_passed"] = bool(chosen) and ok_labels
    print(json.dumps({k: v for k, v in rep.items() if k != "agreement"} | {"agreement": {
        k: v for k, v in rep["agreement"].items() if k != "disagreements"}}, indent=1))
    (a.out / "situation-gate-report.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False), encoding="utf-8")
    # 4. the calibration: refit on every dev pair with the chosen set, tau as chosen out of fold
    if a.write_calibration:
        if not rep["rule_passed"]:
            raise SystemExit("the rule did not pass: no calibration is written (D-276: law answers carry no judgment)")
        cols = results[chosen]["features"]
        X = np.array([[float(r["f"].get(c) if r["f"].get(c) is not None else 0.0) for c in cols] for r in rows])
        mu, sd, coef, b = fit(X, y)
        cal = dict(version="situation-gate-v1-2026-12-06", rule=rep["rule"], provisional=(
            "labels by the writer (Qwen4-35B-A3B) on golden dev pairs, checked against the author's blind 40; "
            "refit when two people have reviewed them"),
            profiles={"gpu": dict(features=cols, mean=mu.tolist(), scale=sd.tolist(), coef=coef.tolist(),
                                  intercept=b, tau=results[chosen]["tau"],
                                  target_precision=rule["target_answered_precision"],
                                  oof=results[chosen], fitted_on=f"dev, {len(rows)} pairs, {len(cases)} questions")})
        CAL_PATH.write_text(json.dumps(cal, indent=1), encoding="utf-8")
        print("calibration ->", CAL_PATH)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
