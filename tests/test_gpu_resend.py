"""D-391: an embedding or rerank request that did not come back is sent once more (it changes nothing on the server):
a timeout, a dropped connection or a 5xx. A 4xx is not resent; a second failure is raised as OSError (the models are
down, D-364), never answered around."""
from __future__ import annotations

import io
import json
import urllib.error
from types import SimpleNamespace

import pytest

from nizam.inference import remote
from nizam.inference.remote import RemoteEncoder, send_twice
from nizam.inference.reranker import RemoteReranker


def _seq(*outcomes):
    calls = []

    def send():
        calls.append(1)
        o = outcomes[len(calls) - 1]
        if isinstance(o, BaseException):
            raise o
        return o
    send.calls = calls
    return send


def _http(code):
    return urllib.error.HTTPError("http://x", code, "err", {}, io.BytesIO(b""))


@pytest.mark.parametrize("first", [TimeoutError("timed out"), ConnectionResetError("reset"),
                                   urllib.error.URLError("refused"), _http(502), _http(503)])
def test_a_request_that_did_not_come_back_is_sent_once_more(first):
    send = _seq(first, {"ok": 1})
    assert send_twice(send, "x") == {"ok": 1} and len(send.calls) == 2


@pytest.mark.parametrize("code", [400, 401, 404, 422])
def test_a_4xx_is_not_resent(code):
    send = _seq(_http(code), {"ok": 1})
    with pytest.raises(urllib.error.HTTPError):
        send_twice(send, "x")
    assert len(send.calls) == 1


def test_two_failures_are_raised_as_the_models_being_down():
    send = _seq(TimeoutError("a"), TimeoutError("b"), {"ok": 1})
    with pytest.raises(OSError, match="failed twice"):
        send_twice(send, "x")
    assert len(send.calls) == 2


def test_a_success_is_sent_once():
    send = _seq({"ok": 1}, {"ok": 2})
    assert send_twice(send, "x") == {"ok": 1} and len(send.calls) == 1


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _urlopen(outcomes, seen):
    def urlopen(req, timeout):
        seen.append((req.full_url, timeout, json.loads(req.data)))
        o = outcomes[len(seen) - 1]
        if isinstance(o, BaseException):
            raise o
        return _Resp(json.dumps(o).encode())
    return urlopen


def test_the_encoder_resends_the_same_request_after_a_stall(monkeypatch):
    seen = []
    monkeypatch.setattr(remote.urllib.request, "urlopen",
                        _urlopen([TimeoutError("stalled in the tunnel"), {"data": [{"embedding": [1.0]}]}], seen))
    out = RemoteEncoder._http_post(SimpleNamespace(url="http://enc", timeout=30.0), {"model": "m", "input": ["q"]})
    assert out == {"data": [{"embedding": [1.0]}]}
    assert len(seen) == 2 and seen[0] == seen[1] == ("http://enc/v1/embeddings", 30.0, {"model": "m", "input": ["q"]})


def test_the_reranker_resends_the_same_request_after_a_stall(monkeypatch):
    seen = []
    monkeypatch.setattr(remote.urllib.request, "urlopen",
                        _urlopen([ConnectionResetError("reset"), [{"index": 0, "score": 1.0}]], seen))
    body = {"query": "q", "texts": ["t"], "raw_scores": True, "truncate": True}
    out = RemoteReranker._http_post(SimpleNamespace(url="http://rr", timeout=120.0), "/rerank", body)
    assert out == [{"index": 0, "score": 1.0}] and len(seen) == 2 and seen[0] == seen[1]
