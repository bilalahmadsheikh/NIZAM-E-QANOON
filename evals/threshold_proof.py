"""threshold_proof.py [--out evals/results/threshold-proof-<date>.json] : proof, from frozen DEV evidence, of the
thresholds the served gates use, and what moving each one would cost (D-371).

For each served gate with a numeric threshold:
  1. reproduce: refit from the frozen dev features with the project's own functions and rule (evals/gate_fit.py,
     evals/precedent_gate.py): the same feature set must be chosen, the same tau, and the same served weights. A
     mismatch means the served calibration is not what its rule yields from its evidence (INV-2: a threshold is
     fitted, never set by hand);
  2. sweep: out-of-fold, at each distinct probability around tau, the answers that would pass, the wrong ones among
     them, precision with its Wilson 95% interval, and coverage of the sufficient cases, so a proposed move is priced
     in wrong answers before anyone argues for it;
  3. verdict: by the rule's own definition tau is the LOWEST probability at which out-of-fold precision still meets
     the target with at least MIN_PASS passing. So no lower tau meets the target on this evidence, and a higher tau
     only refuses sufficient cases. A move is justified by new evidence (a refit on more or better labelled dev cases,
     a new reranker or space), never by preference.

The situation gate (D-284) has no numeric threshold: it passes a judgment the judge labels same_situation. Its proof
is its measured precision on blind-labelled dev pairs, reported from its calibration.

Reads dev only. Nothing here reads a test split.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import date
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "evals"))

import gate_fit as GF  # noqa: E402

LAW_CAL = ROOT / "nizam/retrieval/gate_calibration.json"
LAW_MODE = "gpu-nf4"                                        # the served profile: the 8B reranker in NF4 (D-182, D-248)
LAW_FEATURES = ROOT / "evals/results/gate-features-dev-wl-gloss.json"   # frozen before the test was read (D-248)
LAW_FEATURES_MODE = "gpu"
PREC_CAL = ROOT / "nizam/domain/precedent/gate_calibration.json"
PREC_PROFILE = "gpu"
PREC_FEATURES = ROOT / "evals/results/precedent-gate-features-dev-gpu.json"
SIT_CAL = ROOT / "nizam/domain/precedent/situation_calibration.json"
SWEEP = 6                                                   # rungs either side of tau


def wilson(k: int, n: int, z: float = 1.959964):
    if n == 0:
        return [0.0, 1.0]
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(c - h, 4), round(c + h, 4)]


def _choose(sets: dict, rows: list[dict], y: np.ndarray, groups: list[str], tie: float):
    best = None
    for name, feats in sets.items():
        X = np.array([[r[f] for f in feats] for r in rows], dtype=float)
        p = GF.oof(X, y, groups)
        ll = GF.log_loss(p, y)
        if best is None or ll < best[1] - tie or (abs(ll - best[1]) <= tie and len(feats) < len(sets[best[0]])):
            best = (name, ll, p, X)
    return best


def _tau(p, y, targets, min_pass, min_cov):
    for t in targets:
        cand = choose_tau_min(p, y, t, min_pass)
        cov = float(((p >= cand) & (y == 1)).sum() / max(y.sum(), 1)) if cand is not None else 0.0
        if cand is not None and cov >= min_cov:
            return cand, t
    return None, None


def choose_tau_min(p, y, target, min_pass):
    """gate_fit.choose_tau with the rule's MIN_PASS (both rules use 5; passed explicitly so a change shows here)"""
    best = None
    for t in sorted(set(np.round(p, 9)), reverse=True):
        m = p >= t
        if m.sum() >= min_pass and y[m].mean() >= target:
            best = float(t)
    return best


def sweep(p: np.ndarray, y: np.ndarray, tau: float, target: float) -> list[dict]:
    """the rule's own levels and test (gate_fit.choose_tau: levels rounded to 9 places, pass iff p >= level)"""
    levels = sorted(set(np.round(p, 9)), reverse=True)
    i = min(range(len(levels)), key=lambda k: abs(levels[k] - tau))
    out = []
    for t in levels[max(0, i - SWEEP): i + SWEEP + 1]:
        m = p >= t
        n, k = int(m.sum()), int(y[m].sum())
        # a case whose probability rounds UP to this level is below it, so the level does not pass it
        hidden = int(((np.round(p, 9) == t) & (p < t)).sum())
        out.append({"tau": round(float(t), 9), "is_served": bool(abs(t - tau) < 5e-7), "passed": n, "wrong": n - k,
                    "precision": round(k / n, 4) if n else None, "wilson95": wilson(k, n),
                    "coverage_of_sufficient": round(k / max(int(y.sum()), 1), 4),
                    "meets_target": bool(n >= 5 and k / n >= target), "rounded_out": hidden})
    return out


def to_reach(p: np.ndarray, y: np.ndarray, coverages=(0.5, 0.8, 0.9, 0.99)) -> list[dict]:
    """the highest level at which out-of-fold coverage of the sufficient cases reaches each figure, and its price"""
    out = []
    for want in coverages:
        for t in sorted(set(np.round(p, 9)), reverse=True):
            m = p >= t
            k = int(y[m].sum())
            if k / max(int(y.sum()), 1) >= want:
                n = int(m.sum())
                out.append({"coverage": want, "tau": round(float(t), 6), "passed": n, "wrong": n - k,
                            "precision": round(k / n, 4), "wilson95": wilson(k, n)})
                break
    return out


def _compare(served: dict, mu, sd, coef, b, tau, feats) -> list[str]:
    bad = []
    if list(served["features"]) != list(feats):
        bad.append(f"features {served['features']} != refit {feats}")
    if abs(served["tau"] - round(tau, 6)) > 1e-6:
        bad.append(f"tau {served['tau']} != refit {round(tau, 6)}")
    for key, got in (("mean", mu), ("scale", sd), ("coef", coef)):
        if any(abs(a - float(g)) > 1e-6 for a, g in zip(served[key], got)):
            bad.append(f"{key} {served[key]} != refit {[round(float(g), 8) for g in got]}")
    if abs(served["intercept"] - b) > 1e-6:
        bad.append(f"intercept {served['intercept']} != refit {round(b, 8)}")
    return bad


def law_gate() -> dict:
    cal = json.loads(LAW_CAL.read_text(encoding="utf-8"))["modes"][LAW_MODE]
    data = json.loads(LAW_FEATURES.read_text(encoding="utf-8"))
    assert data["split"] == "dev", "the law gate is proved on dev only"
    rows = [c["modes"][LAW_FEATURES_MODE] | {"family": c["family"]} for _, c in sorted(data["cases"].items())
            if LAW_FEATURES_MODE in c.get("modes", {}) and not c["modes"][LAW_FEATURES_MODE].get("pending")
            and not c.get("veto")]                          # the reach addendum (D-175): vetoed cases never score
    scored = [r for r in rows if r["features"]["top"] is not None]
    y = np.array([r["sufficient"] for r in scored], dtype=float)
    groups = [r["family"] for r in scored]
    name, ll, p, X = _choose(GF.SETS, [r["features"] for r in scored], y, groups, GF.TIE)
    tau, target = _tau(p, y, GF.TARGETS, GF.MIN_PASS, GF.MIN_COVERAGE)
    mu, sd, coef, b = GF.fit(X, y)
    passed = p >= tau
    return {"gate": "law (retrieval, D-102/D-248)", "profile": LAW_MODE, "evidence": str(LAW_FEATURES.relative_to(ROOT)),
            "label": "sufficient: a necessary gold unit in the bundle (gold names the units that answer)",
            "scored": len(scored), "sufficient": int(y.sum()), "chosen": name, "target_precision": target,
            "tau_served": cal["tau"], "tau_refit": round(tau, 6),
            "mismatches": _compare(cal, mu, sd, coef, b, tau, GF.SETS[name]),
            "oof": {"passed": int(passed.sum()), "wrong": int((passed & (y == 0)).sum()),
                    "precision": round(float(y[passed].mean()), 4),
                    "wilson95": wilson(int(y[passed].sum()), int(passed.sum())),
                    "coverage_of_sufficient": round(float((passed & (y == 1)).sum() / y.sum()), 4),
                    "sufficient_refused": int((~passed & (y == 1)).sum())},
            "sweep": sweep(p, y, tau, target), "to_reach": to_reach(p, y)}


def precedent_gate() -> dict:
    import precedent_gate as PGE
    cal = json.loads(PREC_CAL.read_text(encoding="utf-8"))["profiles"][PREC_PROFILE]
    data = json.loads(PREC_FEATURES.read_text(encoding="utf-8"))
    assert data["split"] == "dev" and data["profile"] == PREC_PROFILE
    scored = [r for _, r in sorted(data["cases"].items()) if r["features"] is not None]
    y = np.array([r["sufficient"] for r in scored], dtype=float)
    groups = [r["family"] for r in scored]
    sets = PGE.RULE["candidate_feature_sets"]
    name, ll, p, X = _choose(sets, [r["features"] for r in scored], y, groups, PGE.TIE)
    tau, target = _tau(p, y, PGE.TARGETS, PGE.MIN_PASS, PGE.MIN_COVERAGE)
    mu, sd, coef, b = GF.fit(X, y)
    passed = p >= tau
    return {"gate": "precedent (S2, D-174; the judgments-only route, D-359)", "profile": PREC_PROFILE,
            "evidence": str(PREC_FEATURES.relative_to(ROOT)),
            "label": PGE.RULE["label"], "scored": len(scored), "sufficient": int(y.sum()), "chosen": name,
            "target_precision": target, "tau_served": cal["tau"], "tau_refit": round(tau, 6),
            "mismatches": _compare(cal, mu, sd, coef, b, tau, sets[name]),
            "oof": {"passed": int(passed.sum()), "wrong": int((passed & (y == 0)).sum()),
                    "precision": round(float(y[passed].mean()), 4),
                    "wilson95": wilson(int(y[passed].sum()), int(passed.sum())),
                    "coverage_of_sufficient": round(float((passed & (y == 1)).sum() / y.sum()), 4),
                    "sufficient_refused": int((~passed & (y == 1)).sum())},
            "sweep": sweep(p, y, tau, target), "to_reach": to_reach(p, y)}


def situation_gate() -> dict:
    cal = json.loads(SIT_CAL.read_text(encoding="utf-8"))
    g = cal["profiles"]["gpu"]
    c = g["confirmed"]
    return {"gate": "situation (D-284)", "threshold": "none: passes iff the judge labels the pair same_situation",
            "confirmed": c, "wilson95_recomputed": wilson(c["correct"], c["pairs"]),
            "coverage_dev": g["coverage_dev"], "provisional": cal["provisional"]}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / f"evals/results/threshold-proof-{date.today().isoformat()}.json")
    a = ap.parse_args()
    out = {"built": date.today().isoformat(), "law": law_gate(), "precedent": precedent_gate(),
           "situation": situation_gate()}
    a.out.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for k in ("law", "precedent"):
        g = out[k]
        print(f"{k}: served tau {g['tau_served']} refit {g['tau_refit']} ({g['chosen']}, target {g['target_precision']})"
              f" mismatches {g['mismatches'] or 'none'}; oof {g['oof']}")
        for s in g["sweep"]:
            print(f"   tau {s['tau']:.9f}{' *' if s['is_served'] else '  '} passed {s['passed']:3d} wrong {s['wrong']:2d}"
                  f" precision {s['precision']} {s['wilson95']} coverage {s['coverage_of_sufficient']}"
                  f" {'meets' if s['meets_target'] else 'below'}"
                  f"{' (a case at this level rounds up: not passed)' if s['rounded_out'] else ''}")
        for r in g["to_reach"]:
            print(f"   coverage {r['coverage']}: tau {r['tau']} passed {r['passed']} wrong {r['wrong']} "
                  f"precision {r['precision']} {r['wilson95']}")
    s = out["situation"]
    print(f"situation: {s['threshold']}; confirmed {s['confirmed']['correct']}/{s['confirmed']['pairs']} "
          f"wilson {s['wilson95_recomputed']}; coverage {s['coverage_dev']}")
    print(f"wrote {a.out}")
    return 0 if not (out["law"]["mismatches"] or out["precedent"]["mismatches"]) else 1


if __name__ == "__main__":
    sys.exit(main())
