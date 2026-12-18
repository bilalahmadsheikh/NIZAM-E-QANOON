"""D-394: the offline judgment-drop measurement (evals/judgment_drop.py) drops only judgment claims, and only when
every T0 error is theirs; the whole-judgment variant takes every claim about the same judgment with it."""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from evals import judgment_drop as J  # noqa: E402


class _Packet:
    def __init__(self, items):
        self.items = items

    def item(self, h):
        return self.items[h]


P = _Packet({"E1": SimpleNamespace(kind="provision", judgment_id=None),
             "E2": SimpleNamespace(kind="judgment_paragraph", judgment_id="j1"),
             "E3": SimpleNamespace(kind="judgment_paragraph", judgment_id="j1"),
             "E4": SimpleNamespace(kind="judgment_paragraph", judgment_id="j2")})
D = {"blocks": [
    {"block_id": "B1", "kind": "rule", "claims": [{"claim_id": "C1", "support": [{"handle": "E1"}], "text": "law"}]},
    {"block_id": "B2", "kind": "interpretation", "claims": [
        {"claim_id": "C2", "support": [{"handle": "E2"}], "text": "facts of j1"},
        {"claim_id": "C3", "support": [{"handle": "E3"}], "text": "the court held"},
        {"claim_id": "C4", "support": [{"handle": "E4"}], "text": "j2 held"},
        {"claim_id": "C5", "support": [{"handle": "E4"}, {"handle": "E1"}], "text": "mixed"}]}]}


def test_only_interpretation_claims_citing_judgments_alone_are_judgment_claims():
    assert J.judgment_claims(D, P) == {"C2", "C3", "C4"}


def test_drop_removes_the_claims_and_empty_blocks():
    out = J.drop(D, {"C2", "C3", "C4", "C5"})
    assert [b["block_id"] for b in out["blocks"]] == ["B1"]
    assert [c["claim_id"] for c in J.drop(D, {"C2"})["blocks"][1]["claims"]] == ["C3", "C4", "C5"]


def test_the_whole_judgment_variant_takes_the_same_judgments_claims_only():
    jc = J.judgment_claims(D, P)
    assert J.same_judgment(D, P, {"C2"}, jc) == {"C2", "C3"}          # j1's other claim; never j2's, never the law's
    assert J.same_judgment(D, P, {"C4"}, jc) == {"C4"}                 # C5 cites a provision too: not a judgment claim
