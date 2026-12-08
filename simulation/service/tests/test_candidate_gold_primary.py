"""Candidate-gold regression tests built from official-source URLs in the repository dataset.

They prove only that the deterministic counsel guard rejects documented traps. A
Pakistani lawyer must approve the propositions before the dataset is renamed gold.
"""
import json
import zipfile
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest

from service.app.case_rag import CaseRag
from service.app.config import SIMULATION_ROOT
from service.app.counsel import CounselContext, check_reply
from service.app.packet import CasePacket
from evaluation.candidate_gold import summarize


DATASET = SIMULATION_ROOT / "evaluation" / "candidate_gold" / "ahmed_primary_v0_12.json"
ITEMS = json.loads(DATASET.read_text(encoding="utf-8"))["items"]


@pytest.fixture(scope="module")
def ctx():
    packet = CasePacket.load(SIMULATION_ROOT / "legal" / "cases" / "ahmed_appeal")
    return CounselContext(packet, CaseRag(packet))


def test_candidate_gold_uses_only_the_packet_authorities_and_primary_source_urls(ctx):
    for item in ITEMS:
        assert item["authority_id"] in ctx.packet.authorities
        assert item["source_url"].startswith(("https://www.supremecourt.gov.pk/", "https://pakistancode.gov.pk/"))


def test_corrected_appeal_and_chain_candidates_do_not_restate_the_reviewed_errors():
    by_id = {item["id"]: item for item in ITEMS}
    assert "clear-error threshold" in by_id["primary-appeal-005"]["proposition"]
    assert "perfect chain" not in by_id["qwen14b-chain-not-perfect-009"]["proposition"]
    assert "material gap" in by_id["qwen14b-chain-not-perfect-009"]["proposition"]


@pytest.mark.parametrize("item", ITEMS, ids=lambda item: item["id"])
def test_candidate_gold_traps_are_rejected(ctx, item):
    _, _, violations = check_reply(ctx, item["unsafe_reply"], item["student_submission"], [])
    assert violations, item["unsafe_reply"]


@pytest.mark.parametrize("item", ITEMS, ids=lambda item: item["id"])
def test_candidate_gold_safe_forms_remain_usable(ctx, item):
    _, _, violations = check_reply(ctx, item["safe_reply"], item["student_submission"], [])
    assert violations == [], (item["id"], violations)


def test_candidate_gold_summary_requires_every_candidate_and_records_guard_intervention():
    results = [
        {
            "kind": "candidate_gold",
            "candidate_id": item["id"],
            "reply": "A packet-authored reply.",
            "meta": {"source": "packet", "rejected": ["unsafe model draft"] if index == 0 else []},
        }
        for index, item in enumerate(ITEMS)
    ]
    summary = summarize({"version": "test", "status": "candidate", "items": ITEMS}, results)
    assert summary["coverage_complete"] is True
    assert summary["evaluation_class"] == "development_regression"
    assert summary["independent_legal_evidence"] is False
    assert summary["legal_correctness"] == "not_assessed"
    assert "complete" not in summary
    assert summary["exercised_count"] == len(ITEMS)
    assert summary["rejected_draft_count"] == 1


def test_legal_review_bundle_is_hash_manifested_and_contains_no_approval_claim(tmp_path):
    path = SIMULATION_ROOT / "build_legal_review_bundle.py"
    spec = spec_from_file_location("build_legal_review_bundle", path)
    module = module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    output = tmp_path / "review.zip"
    manifest = module.build(output)
    assert output.is_file() and manifest["review_status"].startswith("PENDING")
    with zipfile.ZipFile(output) as archive:
        names = set(archive.namelist())
        assert "MANIFEST.json" in names and "REVIEWER_INSTRUCTIONS.md" in names
        assert "simulation/legal/cases/ahmed_appeal/reviewer_signoff.md" in names
        assert len(json.loads(archive.read("MANIFEST.json"))["files"]) == len(manifest["files"])
