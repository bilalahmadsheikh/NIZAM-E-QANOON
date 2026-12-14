"""D-371: the served gate thresholds are what their rules yield from their frozen dev evidence, and no lower threshold
meets the rule's target with more coverage. Asserts the rule, never today's numbers (a count is a tripwire)."""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evals"))

np = pytest.importorskip("numpy")
import threshold_proof as TP  # noqa: E402


@pytest.fixture(scope="module")
def proof():
    return {"law": TP.law_gate(), "precedent": TP.precedent_gate(), "situation": TP.situation_gate()}


@pytest.mark.parametrize("gate", ["law", "precedent"])
def test_served_calibration_is_the_rules_refit(proof, gate):
    g = proof[gate]
    assert g["mismatches"] == [], g["mismatches"]
    assert g["tau_served"] == g["tau_refit"]


@pytest.mark.parametrize("gate", ["law", "precedent"])
def test_served_level_meets_target_and_no_lower_level_does_better(proof, gate):
    g = proof[gate]
    served = [s for s in g["sweep"] if s["is_served"]]
    assert len(served) == 1 and served[0]["meets_target"]
    below = [s for s in g["sweep"] if s["tau"] < served[0]["tau"]]
    assert below, "the sweep reaches below the served threshold"
    for s in below:
        # a lower threshold either misses the target, or passes no more sufficient cases (so only adds wrong ones)
        assert (not s["meets_target"]) or s["coverage_of_sufficient"] <= served[0]["coverage_of_sufficient"], s


@pytest.mark.parametrize("gate", ["law", "precedent"])
def test_sweep_counts_are_consistent(proof, gate):
    for s in proof[gate]["sweep"]:
        assert 0 <= s["wrong"] <= s["passed"]
        lo, hi = s["wilson95"]
        assert lo <= (s["precision"] or 0) <= hi
    covs = [s["coverage_of_sufficient"] for s in proof[gate]["sweep"]]
    assert covs == sorted(covs), "coverage never falls as the threshold falls"


def test_a_hand_moved_threshold_is_caught():
    cal = json.loads(TP.LAW_CAL.read_text(encoding="utf-8"))["modes"][TP.LAW_MODE]
    moved = copy.deepcopy(cal)
    moved["tau"] = round(cal["tau"] - 0.02, 6)
    bad = TP._compare(moved, np.array(cal["mean"]), np.array(cal["scale"]), np.array(cal["coef"]),
                      cal["intercept"], cal["tau"], cal["features"])
    assert any(b.startswith("tau ") for b in bad)
    assert TP._compare(cal, np.array(cal["mean"]), np.array(cal["scale"]), np.array(cal["coef"]),
                       cal["intercept"], cal["tau"], cal["features"]) == []


def test_sweep_uses_the_rules_own_levels():
    # a probability that rounds UP to a level sits below it, and the rule (gate_fit.choose_tau) does not pass it
    p = np.array([0.9, 0.8, 0.6999999996, 0.6, 0.5, 0.4])
    y = np.array([1.0, 1.0, 0.0, 1.0, 1.0, 0.0])
    rows = {round(s["tau"], 9): s for s in TP.sweep(p, y, 0.6, 0.5)}
    assert rows[0.9]["passed"] == 1
    assert rows[0.7]["passed"] == 2 and rows[0.7]["rounded_out"] == 1
    assert rows[0.6]["passed"] == 4 and rows[0.6]["wrong"] == 1


def test_situation_gate_has_no_threshold_and_its_interval_reproduces(proof):
    s = proof["situation"]
    assert s["threshold"].startswith("none")
    rec = s["confirmed"]["wilson"]
    assert abs(s["wilson95_recomputed"][0] - rec[0]) < 1e-3 and abs(s["wilson95_recomputed"][1] - rec[1]) < 1e-3
