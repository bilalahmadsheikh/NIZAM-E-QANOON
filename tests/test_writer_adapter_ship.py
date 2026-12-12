"""D-346: the live launcher serves exactly the adapter the writer pins, loaded unapplied, and --no-lora serves the base."""
from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LIVE = ROOT / "ml/courtroom_corpus/kaggle/live_backend"


@pytest.fixture(scope="module")
def launcher():
    sys.path.insert(0, str(LIVE))
    import launch_live_qwen4 as L
    return L


def test_the_launcher_and_the_writer_pin_the_same_adapter(launcher):
    from nizam.generation.writer_adapter import SHIPPED
    assert (launcher.LORA_FILE, launcher.LORA_SHA256) == (SHIPPED["file"], SHIPPED["sha256"])


def test_the_job_loads_the_adapter_unapplied_after_its_hash_check(launcher):
    src = launcher.job_source("t" * 43)
    ast.parse(src)
    assert f'"{launcher.LORA_SHA256}"' in src and "--lora-init-without-apply" in src
    assert src.index("writer_adapter_checked") < src.index("starting_qwen4")
    assert "t" * 43 not in src                                   # the token itself never reaches Kaggle


def test_no_lora_serves_the_base_alone(launcher):
    src = launcher.job_source("t" * 43, lora=False)
    ast.parse(src)
    assert 'if "":' in src                                       # the adapter block never runs
