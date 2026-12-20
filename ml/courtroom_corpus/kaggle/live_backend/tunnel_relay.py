"""A local relay to the Kaggle tunnel (D-333): http://127.0.0.1:8899 -> https://<name>.trycloudflare.com.

    python tunnel_relay.py https://<name>.trycloudflare.com [--port 8899]

Why: from some networks one of the Cloudflare edge addresses a quick-tunnel name resolves to accepts no connection,
and a client that picks it waits for the operating system's TCP timeout (~130 s, measured 8 Dec 2026: 104.16.230.132
hung, 104.16.231.132 answered in 0.1 s). The relay connects to each IPv4 address of the name with a 5 s limit and
uses the first that answers (remembering it), with TLS and SNI for the real name, so the clients (the courtroom
service, the writer adapter) see one fast local address. Requests, headers (the bearer token included) and bodies
pass through unchanged; nothing is stored or logged but the method, path, status and time.

D-399: a reply that is an event stream (Content-Type text/event-stream: the writer's streamed answer) is passed on
chunk by chunk as it arrives, not read whole first. Once part of it has gone on it cannot be resent, so a cut stream
ends the reader's reply unfinished (no closing chunk) and the reader decides (the writer's adapter resends it, not
streamed, within the same window). Every other reply is read whole and resent as before.
"""
from __future__ import annotations

import argparse
import http.client
import socket
import ssl
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

CONNECT_LIMIT_S = 5.0
HOP = {"connection", "keep-alive", "proxy-connection", "transfer-encoding", "upgrade", "host", "content-length"}


class Edge:
    def __init__(self, host: str):
        self.host = host
        self.good: str | None = None
        self.ctx = ssl.create_default_context()

    def addresses(self) -> list[str]:
        found = [a[4][0] for a in socket.getaddrinfo(self.host, 443, socket.AF_INET, socket.SOCK_STREAM)]
        found = list(dict.fromkeys(found))
        return ([self.good] if self.good in found else []) + [a for a in found if a != self.good]

    def connection(self, timeout: float) -> http.client.HTTPSConnection:
        last = None
        for ip in self.addresses():
            try:
                raw = socket.create_connection((ip, 443), timeout=CONNECT_LIMIT_S)
            except OSError as exc:
                last = exc
                if ip == self.good:
                    self.good = None
                continue
            raw.settimeout(timeout)
            conn = http.client.HTTPSConnection(self.host, 443, timeout=timeout, context=self.ctx)
            conn.sock = self.ctx.wrap_socket(raw, server_hostname=self.host)
            self.good = ip
            return conn
        raise OSError(f"no edge address of {self.host} accepted a connection within {CONNECT_LIMIT_S} s: {last}")


RESEND_S = 90.0
RESEND_PAUSE_S = 3.0


def send(edge, timeout: float, resend_s: float, method: str, path: str, body, headers, started: float,
         sleep=time.sleep):
    """one request through the edge, sent again if the connection fails or is cut before the whole reply arrived.

    D-388 (D-383: the tunnel lost 2 of 7 live answers to a TLS EOF mid-reply and an edge that refused this network,
    both answered by the model). A failed connection -- no edge address accepted it, a reset, a TLS EOF -- is sent
    again, byte for byte, every RESEND_PAUSE_S until `resend_s` has passed since the request arrived. Every endpoint
    behind the tunnel answers the same request the same way (the encoder, the reranker, the writer at temperature 0),
    so this is a transport resend, never a repair prompt (docs/05 §7: no second attempt with a changed request). A
    timeout while connecting (the TLS handshake with the edge, seen live 16 Dec) is resent: nothing was sent yet. A
    timeout after the request went out is not: it may still be running, and the caller's own limit governs it."""
    tries = 0
    while True:
        tries += 1
        sent = False
        try:
            conn = edge.connection(timeout)
            sent = True
            conn.request(method, path, body=body, headers=headers)
            resp = conn.getresponse()
            if is_stream(resp):
                return conn, resp, None                # D-399: passed on as it arrives, by the handler
            return conn, resp, resp.read()
        except OSError as exc:
            if sent and isinstance(exc, (socket.timeout, TimeoutError)):
                raise
            if time.time() - started + RESEND_PAUSE_S > resend_s:
                raise
            print(f"{method} {path} resend {tries} after {type(exc).__name__}: {exc}", flush=True)
            sleep(RESEND_PAUSE_S)


def is_stream(resp) -> bool:
    get = getattr(resp, "getheader", None)
    return get is not None and (get("Content-Type") or "").split(";")[0].strip().lower() == "text/event-stream"


def pass_stream(resp, out, read=65536) -> int:
    """D-399: an event stream's bytes to the reader as chunked transfer, each piece as it arrives; returns the bytes
    passed. A cut upstream raises before the closing chunk, so the reader sees an unfinished reply, never a whole one"""
    n = 0
    while True:
        piece = resp.read1(read)
        if not piece:
            break
        out.write(f"{len(piece):X}\r\n".encode() + piece + b"\r\n")
        out.flush()
        n += len(piece)
    out.write(b"0\r\n\r\n")
    out.flush()
    return n


def handler_for(edge: Edge, timeout: float, resend_s: float = RESEND_S):
    class Relay(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def _relay(self):
            started = time.time()
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0)) if self.command in ("POST", "PUT", "PATCH") else None
            headers = {k: v for k, v in self.headers.items() if k.lower() not in HOP}
            try:
                conn, resp, data = send(edge, timeout, resend_s, self.command, self.path, body, headers, started)
            except OSError as exc:
                msg = f'{{"detail": "relay: {type(exc).__name__}: {exc}"}}'.encode()
                self.send_response(502)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(msg)))
                self.end_headers()
                self.wfile.write(msg)
                print(f"{self.command} {self.path} -> 502 ({exc})", flush=True)
                return
            self.send_response(resp.status)
            for k, v in resp.getheaders():
                if k.lower() not in HOP:
                    self.send_header(k, v)
            if data is None:                           # D-399: an event stream, passed on as it arrives
                self.send_header("Transfer-Encoding", "chunked")
                self.end_headers()
                try:
                    n = pass_stream(resp, self.wfile)
                except OSError as exc:
                    self.close_connection = True
                    print(f"{self.command} {self.path} -> {resp.status} stream cut after "
                          f"{time.time() - started:.1f}s ({type(exc).__name__})", flush=True)
                    conn.close()
                    return
                conn.close()
                print(f"{self.command} {self.path} -> {resp.status} streamed {n} bytes in "
                      f"{time.time() - started:.1f}s via {edge.good}", flush=True)
                return
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            conn.close()
            print(f"{self.command} {self.path} -> {resp.status} in {time.time() - started:.1f}s via {edge.good}", flush=True)

        do_GET = do_POST = do_PUT = do_DELETE = do_PATCH = _relay

        def log_message(self, *args):          # the relay prints its own one line; never the headers
            pass

    return Relay


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url", help="https://<name>.trycloudflare.com")
    ap.add_argument("--port", type=int, default=8899)
    ap.add_argument("--timeout", type=float, default=900, help="read timeout for one request (a long answer is minutes)")
    ap.add_argument("--resend-seconds", type=float, default=RESEND_S,
                    help="how long a failed connection is sent again (0: never, the relay as before D-388)")
    a = ap.parse_args()
    u = urlsplit(a.url)
    if u.scheme != "https" or not u.hostname:
        sys.exit("give the https:// tunnel URL")
    server = ThreadingHTTPServer(("127.0.0.1", a.port), handler_for(Edge(u.hostname), a.timeout, a.resend_seconds))
    print(f"relay http://127.0.0.1:{a.port} -> https://{u.hostname}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
