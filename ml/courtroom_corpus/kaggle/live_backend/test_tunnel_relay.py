"""D-388: the relay sends a request again, byte for byte, when the connection fails or is cut before the reply arrives
(D-383: two live answers were lost that way while the model had answered both); never after a read timeout, and never
past the resend window."""
from __future__ import annotations

import socket
import ssl
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tunnel_relay as R  # noqa: E402


class Resp:
    status = 200

    def read(self):
        return b"ok"


class Conn:
    def __init__(self, fail, sent):
        self.fail, self.sent = fail, sent

    def request(self, method, path, body=None, headers=None):
        self.sent.append((method, path, body, dict(headers)))
        if self.fail:
            raise self.fail

    def getresponse(self):
        return Resp()


class Edge:
    def __init__(self, failures):
        self.failures, self.sent = list(failures), []

    def connection(self, timeout):
        return Conn(self.failures.pop(0) if self.failures else None, self.sent)


def test_a_cut_connection_is_sent_again_unchanged():
    edge = Edge([ssl.SSLEOFError("EOF occurred in violation of protocol"), ConnectionResetError("reset")])
    _c, resp, data = R.send(edge, 10, 90, "POST", "/rerank", b'{"q": 1}', {"Authorization": "Bearer t"}, time.time(),
                            sleep=lambda s: None)
    assert data == b"ok" and len(edge.sent) == 3
    assert all(s == ("POST", "/rerank", b'{"q": 1}', {"Authorization": "Bearer t"}) for s in edge.sent)


def test_a_handshake_timeout_is_resent_because_nothing_was_sent():
    """seen live 16 Dec: the TLS handshake with the edge timed out; the request had not left, so it is sent again"""
    class Shaky(Edge):
        def connection(self, timeout):
            if self.failures:
                raise self.failures.pop(0)
            return Conn(None, self.sent)
    edge = Shaky([TimeoutError("_ssl.c:984: The handshake operation timed out")])
    _c, _r, data = R.send(edge, 10, 90, "POST", "/v1/embeddings", b"{}", {}, time.time(), sleep=lambda s: None)
    assert data == b"ok" and len(edge.sent) == 1


def test_a_read_timeout_is_not_resent():
    edge = Edge([socket.timeout("timed out")])
    with pytest.raises(socket.timeout):
        R.send(edge, 10, 90, "POST", "/v1/chat/completions", b"{}", {}, time.time(), sleep=lambda s: None)
    assert len(edge.sent) == 1


def test_the_window_ends_the_resends_and_zero_is_the_old_relay():
    edge = Edge([ConnectionResetError("reset")] * 10)
    with pytest.raises(ConnectionResetError):
        R.send(edge, 10, 0, "GET", "/health", None, {}, time.time(), sleep=lambda s: None)
    assert len(edge.sent) == 1
    edge = Edge([ConnectionResetError("reset")] * 10)
    with pytest.raises(ConnectionResetError):
        R.send(edge, 10, 90, "GET", "/health", None, {}, time.time() - 89, sleep=lambda s: None)
    assert len(edge.sent) == 1


class StreamResp:
    """an event stream that arrives in pieces, optionally cut after them"""
    status = 200

    def __init__(self, pieces, cut=None):
        self.pieces, self.cut = list(pieces), cut

    def getheader(self, name, default=None):
        return "text/event-stream; charset=utf-8" if name.lower() == "content-type" else default

    def read(self):
        raise AssertionError("an event stream is never read whole")

    def read1(self, n):
        if self.pieces:
            return self.pieces.pop(0)
        if self.cut:
            raise self.cut
        return b""


class Out(list):
    def write(self, b):
        self.append(b)

    def flush(self):
        self.append("flush")


def test_an_event_stream_is_passed_on_piece_by_piece_and_closed():
    """D-399: each piece goes to the reader as its own chunk, flushed, then the closing chunk"""
    class Sends(Conn):
        def getresponse(self):
            return StreamResp([b"data: 1\n\n"])
    edge = Edge([])
    edge.connection = lambda timeout: Sends(None, edge.sent)
    _c, resp, data = R.send(edge, 10, 90, "POST", "/v1/chat/completions", b"{}", {}, time.time())
    assert data is None and R.is_stream(resp) and not R.is_stream(Resp())
    out = Out()
    assert R.pass_stream(StreamResp([b"data: 1\n\n", b"data: [DONE]\n\n"]), out) == 23
    assert out == [b"9\r\ndata: 1\n\n\r\n", "flush", b"E\r\ndata: [DONE]\n\n\r\n", "flush", b"0\r\n\r\n", "flush"]


def test_a_cut_stream_never_sends_the_closing_chunk():
    out = Out()
    with pytest.raises(ssl.SSLEOFError):
        R.pass_stream(StreamResp([b"data: 1\n\n"], cut=ssl.SSLEOFError("EOF")), out)
    assert b"0\r\n\r\n" not in out and out[0] == b"9\r\ndata: 1\n\n\r\n"
