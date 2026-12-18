"""D-393: a failed writer request leaves its reason in the Kaggle session's log, without the prompt."""
from __future__ import annotations

import hashlib
import importlib
import io
import json
import sys
import urllib.error
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))


@pytest.fixture()
def serve(monkeypatch, tmp_path):
    monkeypatch.setenv("NQ_KAGGLE_TUNNEL_TOKEN_SHA256", hashlib.sha256(b"t" * 32).hexdigest())
    log = tmp_path / "llama.log"
    log.write_text("slot launch_slot_: id 0 | task 7 | the user's words here\n"
                   "decode: failed to find a memory slot for batch of size 512\n"
                   "srv send_error: task id = 7, error: Compute error.\n", encoding="utf-8")
    monkeypatch.setenv("NQ_LLAMA_LOG", str(log))
    sys.modules.pop("serve_qwen4", None)
    return importlib.import_module("serve_qwen4")


def _lines(capsys):
    return [json.loads(ln.split("=", 1)[1]) for ln in capsys.readouterr().out.splitlines()
            if ln.startswith("NQ_LLAMA_ERROR=")]


def test_a_server_error_is_reported_with_its_log_lines_but_not_the_prompt(serve, monkeypatch, capsys):
    def boom(path, body=None, timeout=900):
        raise urllib.error.HTTPError(path, 500, "x", {}, io.BytesIO(b'{"error":{"message":"Compute error."}}'))
    monkeypatch.setattr(serve, "llama", boom)
    with pytest.raises(serve.HTTPException) as e:
        serve.chat_completions({"messages": [{"role": "user", "content": "secret question"}]})
    assert e.value.status_code == 500
    [rep] = _lines(capsys)
    assert rep["status"] == 500 and "Compute error." in rep["said"]
    assert any("failed to find a memory slot" in ln for ln in rep["log"])
    assert not any("user's words" in ln for ln in rep["log"]) and "secret question" not in json.dumps(rep)


def test_an_unexpected_proxy_error_is_reported_too(serve, monkeypatch, capsys):
    def boom(path, body=None, timeout=900):
        raise ValueError("bad json")
    monkeypatch.setattr(serve, "llama", boom)
    with pytest.raises(serve.HTTPException) as e:
        serve.chat_completions({"messages": []})
    assert e.value.status_code == 500
    [rep] = _lines(capsys)
    assert rep["said"] == "ValueError: bad json"


def test_a_good_reply_reports_nothing(serve, monkeypatch, capsys):
    monkeypatch.setattr(serve, "llama", lambda path, body=None, timeout=900: {"choices": []})
    assert serve.chat_completions({"messages": []}) == {"choices": []}
    assert _lines(capsys) == []
