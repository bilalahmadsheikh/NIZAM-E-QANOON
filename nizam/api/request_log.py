"""The API's request log: one JSON line per request, in one place, kept 14 days (D-428; docs/API-LOGS.md).

It replaces uvicorn's access lines, which went to logs/api.log beside tracebacks and grew without limit. Each line:

    ts        when the request arrived, UTC
    id        the request's id, returned to the client as X-Request-Id, so a reader's report can be matched to a line
    method, path, route   the path asked and the route that served it (route groups /v1/law/provisions/{id} as one)
    query     the query string of a GET. The library's and judgment search's words are in it: the owner's ruling of
              28 Dec 2026 (D-427) keeps them. A POST's body is NEVER logged: a question to Ask Nizam is not here. Nor is
              the query of PRIVATE_QUERY (D-469): what is typed to find a time limit says what happened to the person
    status, ms            the reply's code and the whole time to its last byte (a streamed answer included)
    client    the caller's address with its last part removed: enough to see one caller's burst, not who it was
    error     the exception's class when a route failed; its traceback is in logs/api.log

Where: NIZAM_API_LOG_DIR (default <repo>/logs), file api-requests.jsonl, a new file each midnight UTC, 14 kept: the
operational-log window of docs/11 §5. NIZAM_API_LOG=off writes none. A log that cannot be written never fails a request.
"""
from __future__ import annotations

import json
import logging
import logging.handlers
import os
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

KEEP_DAYS = 14
FILE = "api-requests.jsonl"
QUERY_CHARS = 600
PRIVATE_QUERY = ("/v1/limitation/", "/v1/forum")


def log_dir() -> Path:
    return Path(os.environ.get("NIZAM_API_LOG_DIR") or Path(__file__).resolve().parents[2] / "logs")


def channel(directory: Path | None = None) -> logging.Logger | None:
    """the rotating file logger, or None when the log is off or its folder cannot be written"""
    if os.environ.get("NIZAM_API_LOG", "on") == "off":
        return None
    d = Path(directory or log_dir())
    logger = logging.getLogger(f"nizam.requests.{d}")
    if logger.handlers:
        return logger
    try:
        d.mkdir(parents=True, exist_ok=True)
        h = logging.handlers.TimedRotatingFileHandler(d / FILE, when="midnight", backupCount=KEEP_DAYS, utc=True,
                                                      encoding="utf-8", delay=True)
    except OSError:
        return None
    h.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(h)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    return logger


def masked(host: str | None) -> str | None:
    """203.0.113.7 -> 203.0.113.x; an IPv6 address keeps its first three groups"""
    if not host:
        return None
    if ":" in host:
        return ":".join(host.split(":")[:3]) + "::x"
    parts = host.split(".")
    return ".".join(parts[:3] + ["x"]) if len(parts) == 4 else "local"


class RequestLog:
    """pure ASGI, so a streamed answer passes through untouched and is timed to its end"""

    def __init__(self, app, directory: Path | None = None):
        self.app, self.log = app, channel(directory)

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        rid, t0, at = uuid.uuid4().hex[:16], time.perf_counter(), datetime.now(timezone.utc)
        seen = {"status": None}

        async def out(message):
            if message["type"] == "http.response.start":
                seen["status"] = message["status"]
                message = dict(message, headers=[*message.get("headers", []), (b"x-request-id", rid.encode())])
            await send(message)

        error = None
        try:
            await self.app(scope, receive, out)
        except BaseException as exc:
            error = type(exc).__name__
            raise
        finally:
            if self.log is not None:
                route = scope.get("route")
                client = scope.get("client")
                line = dict(ts=at.isoformat(timespec="milliseconds"), id=rid, method=scope["method"],
                            path=scope["path"], route=getattr(route, "path", None),
                            query=None if scope["path"].startswith(PRIVATE_QUERY) else
                            (scope.get("query_string") or b"").decode("latin-1")[:QUERY_CHARS] or None,
                            status=seen["status"], ms=round((time.perf_counter() - t0) * 1000),
                            client=masked(client[0] if client else None))
                if error:
                    line["error"] = error
                try:
                    self.log.info(json.dumps(line, ensure_ascii=False))
                except Exception:                       # noqa: BLE001 -- the log never fails a request
                    pass


def summary(lines) -> list[dict]:
    """per route: how many, how many failed, the median and 95th percentile time; the busiest first (./nz api log)"""
    by: dict = {}
    for raw in lines:
        try:
            r = json.loads(raw)
        except ValueError:
            continue
        by.setdefault(f"{r.get('method')} {r.get('route') or r.get('path')}", []).append(r)
    out = []
    for route, rs in by.items():
        ms = sorted(r.get("ms") or 0 for r in rs)
        out.append(dict(route=route, count=len(rs), failed=sum((r.get("status") or 500) >= 500 for r in rs),
                        p50=ms[len(ms) // 2], p95=ms[min(len(ms) - 1, int(len(ms) * .95))]))
    return sorted(out, key=lambda r: -r["count"])


def main() -> None:
    path = log_dir() / FILE
    if not path.exists():
        print(f"no requests logged yet ({path})")
        return
    with path.open(encoding="utf-8") as f:
        rows = summary(f)
    print(f"{path}: since midnight UTC\n{'requests':>9} {'failed':>7} {'median ms':>10} {'95% ms':>8}  route")
    for r in rows:
        print(f"{r['count']:>9} {r['failed']:>7} {r['p50']:>10} {r['p95']:>8}  {r['route']}")


if __name__ == "__main__":
    main()
