"""D-401: the launcher attaches, checks and loads the courtroom adapter only when NQ_COURT_LORA names it."""
from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import launch_live_qwen4 as L  # noqa: E402

SHA = "cd" * 32


def test_unset_leaves_the_session_exactly_as_before(monkeypatch):
    monkeypatch.delenv("NQ_COURT_LORA", raising=False)
    src = L.job_source("t" * 40)
    assert L.court_lora() == ("", "")
    assert 'if "":' in src and '"NQ_COURT_LORA_FILE": ""' in src
    ast.parse(src)


def test_a_named_adapter_is_sha_checked_and_loaded_unapplied_beside_the_writers(monkeypatch):
    monkeypatch.setenv("NQ_COURT_LORA", f"court-lora-1.gguf@{SHA}")
    src = L.job_source("t" * 40)
    ast.parse(src)
    assert 'glob.glob("/kaggle/input/**/court-lora-1.gguf"' in src and f'!= "{SHA}"' in src
    assert '"NQ_COURT_LORA_FILE": "court-lora-1.gguf"' in src
    assert 'lora_arg.replace(" --lora-init-without-apply", "")' in src     # one init flag, after both adapters


@pytest.mark.parametrize("bad", ["court.gguf", "court.gguf@123", f"../x.gguf@{SHA}", f"court.bin@{SHA}"])
def test_a_malformed_pin_is_refused(bad):
    with pytest.raises(SystemExit):
        L.court_lora(bad)
