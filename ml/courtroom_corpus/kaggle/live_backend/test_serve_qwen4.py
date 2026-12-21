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


class FakeStream:
    def __init__(self, pieces, cut=None):
        self.pieces, self.cut, self.closed = list(pieces), cut, False

    def read1(self, n):
        if self.pieces:
            return self.pieces.pop(0)
        if self.cut:
            raise self.cut
        return b""

    def close(self):
        self.closed = True


def _client(serve):
    from fastapi.testclient import TestClient
    return TestClient(serve.app), {"Authorization": "Bearer " + "t" * 32}


def test_a_streamed_request_is_passed_on_as_it_comes_and_frees_its_slot(serve, monkeypatch):
    """D-399: the writer's streamed request reaches llama-server unchanged; its events come back verbatim and the
    slot is free again when the stream ends"""
    sent, fake = [], FakeStream([b"data: {\"a\": 1}\n\n", b"data: [DONE]\n\n"])
    monkeypatch.setattr(serve, "held_adapter_ids", lambda: [])          # a session holding no adapter

    def urlopen(req, timeout=None):
        sent.append(json.loads(req.data))
        return fake
    monkeypatch.setattr(serve.urllib.request, "urlopen", urlopen)
    c, auth = _client(serve)
    body = {"model": "m", "messages": [], "stream": True, "stream_options": {"include_usage": True}}
    r = c.post("/v1/chat/completions", json=body, headers=auth)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
    assert r.content == b"data: {\"a\": 1}\n\ndata: [DONE]\n\n" and sent == [body] and fake.closed
    assert serve.generation_lock.acquire(blocking=False)
    serve.generation_lock.release()


def test_a_refused_stream_is_the_same_error_and_frees_its_slot(serve, monkeypatch, capsys):
    def urlopen(req, timeout=None):
        raise urllib.error.HTTPError("u", 400, "bad", {}, io.BytesIO(b'{"error": {"message": "context too long"}}'))
    monkeypatch.setattr(serve, "held_adapter_ids", lambda: [])
    monkeypatch.setattr(serve.urllib.request, "urlopen", urlopen)
    c, auth = _client(serve)
    r = c.post("/v1/chat/completions", json={"stream": True}, headers=auth)
    assert r.status_code == 400 and "context too long" in r.text
    assert _lines(capsys)[0]["status"] == 400
    assert serve.generation_lock.acquire(blocking=False)
    serve.generation_lock.release()


def test_a_stream_cut_by_the_server_is_logged_and_frees_its_slot(serve, monkeypatch, capsys):
    monkeypatch.setattr(serve, "held_adapter_ids", lambda: [])
    monkeypatch.setattr(serve.urllib.request, "urlopen",
                        lambda req, timeout=None: FakeStream([b"data: 1\n\n"], cut=ConnectionResetError("gone")))
    c, auth = _client(serve)
    r = c.post("/v1/chat/completions", json={"stream": True}, headers=auth)
    assert r.content == b"data: 1\n\n"
    assert "stream cut" in _lines(capsys)[0]["said"]
    assert serve.generation_lock.acquire(blocking=False)
    serve.generation_lock.release()


# --- D-401: the courtroom adapter, turned on by name for courtroom requests only ---
@pytest.fixture()
def court(monkeypatch, tmp_path):
    monkeypatch.setenv("NQ_KAGGLE_TUNNEL_TOKEN_SHA256", hashlib.sha256(b"t" * 32).hexdigest())
    monkeypatch.setenv("NQ_COURT_LORA_FILE", "court-lora-1.gguf")
    monkeypatch.setenv("NQ_COURT_LORA_SHA256", "ab" * 32)
    sys.modules.pop("serve_qwen4", None)
    return importlib.import_module("serve_qwen4")


def _fake_llama(sent, held=({"id": 0, "path": "/kaggle/input/w/writer-lora.gguf"},
                            {"id": 1, "path": "/kaggle/input/c/court-lora-1.gguf"})):
    def llama(path, body=None, timeout=900):
        if path == "/lora-adapters":
            return list(held)
        sent.append(body)
        return {"choices": [{"message": {"content": '{"speaker": "judge", "text": "Counsel, which provision?"}'}}], "usage": {}}
    return llama


def _gen(serve, **extra):
    from fastapi.testclient import TestClient
    body = dict(system="s", payload={"generation": {"num_predict": 50}}, schema={"type": "object"}, **extra)
    return TestClient(serve.app).post("/v1/generate", json=body, headers={"Authorization": "Bearer " + "t" * 32})


def test_a_courtroom_request_naming_the_court_adapter_turns_on_exactly_that_one(court, monkeypatch):
    sent = []
    monkeypatch.setattr(court, "llama", _fake_llama(sent))
    r = _gen(court, adapter="court")
    assert r.status_code == 200 and sent[0]["lora"] == [{"id": 0, "scale": 0.0}, {"id": 1, "scale": 1.0}]
    assert r.json()["digest"].endswith("+court:" + "ab" * 8)


def test_without_the_adapter_field_every_held_adapter_is_stated_off(court, monkeypatch):
    """D-404: llama-server gives a request naming no adapter its start-up list (every adapter at 1.0), so the base
    request must name them all at 0"""
    sent = []
    monkeypatch.setattr(court, "llama", _fake_llama(sent))
    r = _gen(court)
    assert r.status_code == 200 and sent[0]["lora"] == [{"id": 0, "scale": 0.0}, {"id": 1, "scale": 0.0}]
    assert "+court" not in r.json()["digest"]


def test_the_court_request_states_the_writer_adapter_off(court, monkeypatch):
    sent = []
    monkeypatch.setattr(court, "llama", _fake_llama(sent))
    assert _gen(court, adapter="court").status_code == 200
    assert sent[0]["lora"] == [{"id": 0, "scale": 0.0}, {"id": 1, "scale": 1.0}]


def test_a_writer_request_naming_no_adapter_gets_none(court, monkeypatch):
    """the writer at NIZAM_WRITER_LORA=off is the base model, not every adapter at 1.0 (D-404)"""
    sent = []
    monkeypatch.setattr(court, "llama", _fake_llama(sent))
    court.chat_completions({"model": "m", "messages": []})
    assert sent[0]["lora"] == [{"id": 0, "scale": 0.0}, {"id": 1, "scale": 0.0}]


def test_a_writer_request_naming_its_adapter_has_the_court_adapter_stated_off(court, monkeypatch):
    sent = []
    monkeypatch.setattr(court, "llama", _fake_llama(sent))
    court.chat_completions({"model": "m", "messages": [], "lora": [{"id": 0, "scale": 1.0}]})
    assert sent[0]["lora"] == [{"id": 0, "scale": 1.0}, {"id": 1, "scale": 0.0}]


def test_a_streamed_writer_request_states_every_adapter(court, monkeypatch):
    sent = []
    monkeypatch.setattr(court, "llama", _fake_llama([]))

    def urlopen(req, timeout=None):
        sent.append(json.loads(req.data))
        return FakeStream([b"data: [DONE]\n\n"])
    monkeypatch.setattr(court.urllib.request, "urlopen", urlopen)
    c, auth = _client(court)
    c.post("/v1/chat/completions", json={"stream": True, "lora": [{"id": 0, "scale": 1.0}]}, headers=auth)
    assert sent[0]["lora"] == [{"id": 0, "scale": 1.0}, {"id": 1, "scale": 0.0}]


def test_a_session_holding_no_adapter_forwards_the_request_unchanged(serve, monkeypatch):
    sent = []
    monkeypatch.setattr(serve, "llama", _fake_llama(sent, held=()))
    assert _gen(serve).status_code == 200 and "lora" not in sent[0]
    serve.chat_completions({"model": "m", "messages": []})
    assert "lora" not in sent[1]


def test_the_court_adapter_is_refused_never_replaced_by_the_base_when_not_held(court, monkeypatch):
    sent = []
    monkeypatch.setattr(court, "llama", _fake_llama(sent, held=({"id": 0, "path": "/x/writer-lora.gguf"},)))
    assert _gen(court, adapter="court").status_code == 409 and sent == []


def test_a_session_without_the_court_adapter_refuses_it(serve, monkeypatch):
    sent = []
    monkeypatch.setattr(serve, "llama", _fake_llama(sent))
    assert _gen(serve, adapter="court").status_code == 409 and sent == []
