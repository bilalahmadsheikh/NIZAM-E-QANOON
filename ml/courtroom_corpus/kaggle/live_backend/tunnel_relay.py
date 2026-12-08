"""A local relay to the Kaggle tunnel (D-333): http://127.0.0.1:8899 -> https://<name>.trycloudflare.com.

    python tunnel_relay.py https://<name>.trycloudflare.com [--port 8899]

Why: from some networks one of the Cloudflare edge addresses a quick-tunnel name resolves to accepts no connection,
and a client that picks it waits for the operating system's TCP timeout (~130 s, measured 8 Dec 2026: 104.16.230.132
hung, 104.16.231.132 answered in 0.1 s). The relay connects to each IPv4 address of the name with a 5 s limit and
uses the first that answers (remembering it), with TLS and SNI for the real name, so the clients (the courtroom
service, the writer adapter) see one fast local address. Requests, headers (the bearer token included) and bodies
pass through unchanged; nothing is stored or logged but the method, path, status and time.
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


def handler_for(edge: Edge, timeout: float):
    class Relay(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def _relay(self):
            started = time.time()
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0)) if self.command in ("POST", "PUT", "PATCH") else None
            headers = {k: v for k, v in self.headers.items() if k.lower() not in HOP}
            try:
                conn = edge.connection(timeout)
                conn.request(self.command, self.path, body=body, headers=headers)
                resp = conn.getresponse()
                data = resp.read()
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
    a = ap.parse_args()
    u = urlsplit(a.url)
    if u.scheme != "https" or not u.hostname:
        sys.exit("give the https:// tunnel URL")
    server = ThreadingHTTPServer(("127.0.0.1", a.port), handler_for(Edge(u.hostname), a.timeout))
    print(f"relay http://127.0.0.1:{a.port} -> https://{u.hostname}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
