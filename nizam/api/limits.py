"""How much one address, and everyone together, may ask of a service at once (D-467; docs/07 §13, docs/11 §7-8).

Three things are bounded for each kind of request: how often one address asks, how many it has open, and how many are open
in all. The last protects the rest of the app: an answer takes a minute or more, and without a bound forty of them would
hold every worker and the law library would stop answering. A body's size is bounded before it is read.

Many phones here share one address behind their network's gateway, so the limits per address are set for a crowd, not a
person. An address is never stored: it is kept in memory as a keyed hash, with a key made when the process starts, and
forgotten once it has nothing owing. `X-Forwarded-For` is believed only from the proxies named in *_TRUSTED_PROXIES.

The same file serves the API and the courtroom, which are installed apart (simulation/service/app/limits.py; a test holds the
two alike). Each gives its own rules.
"""
from __future__ import annotations

import hashlib
import hmac
import ipaddress
import json
import math
import re
import secrets
import time
from dataclasses import dataclass


@dataclass(frozen=True)
class Rule:
    name: str
    path: str                       # a pattern for the start of the path
    methods: tuple[str, ...] = ()   # any, when empty
    per_minute: int = 0             # 0: not limited
    per_hour: int = 0
    open_each: int = 0              # at once, from one address
    open_all: int = 0               # at once, from everyone
    largest: int = 0                # bytes of body; 0: the route has its own limit


SLOW_DOWN = "Too many requests from this connection just now. Please wait {wait} and try again."
BUSY = "Too many people are being answered at this moment. Please try again in {wait}."
TOO_LARGE = "That is more than can be sent at once."


def _said(seconds: int) -> str:
    return f"{seconds} second{'s' if seconds != 1 else ''}" if seconds < 90 else f"{math.ceil(seconds / 60)} minutes"


class Limits:
    """pure ASGI, so a streamed answer holds its place until its last byte; the first rule that fits a request is its rule"""

    def __init__(self, app, rules: tuple[Rule, ...], proxies: str = "", scale: float = 1.0, plain: bool = False,
                 clock=time.monotonic) -> None:
        self.app, self.clock, self.scale, self.plain = app, clock, scale, plain      # plain: the service's refusals are one sentence each
        self.rules = [(rule, re.compile(rule.path)) for rule in rules]
        self.proxies = [ipaddress.ip_network(item.strip(), strict=False) for item in proxies.split(",") if item.strip()]
        self._key = secrets.token_bytes(32)
        self._due: dict[tuple, float] = {}       # (rule, window, address) -> when all it has asked for will have been paid off
        self._open: dict[tuple, int] = {}

    # ---- who is asking ---------------------------------------------------------------------------------------------
    def _proxy(self, host: str) -> bool:
        try:
            return any(ipaddress.ip_address(host) in net for net in self.proxies)
        except ValueError:
            return False

    def address(self, scope) -> str:
        host = (scope.get("client") or ("",))[0]
        if self.proxies and self._proxy(host):
            sent = ",".join(value.decode("latin-1") for name, value in scope["headers"] if name == b"x-forwarded-for")
            for hop in reversed([item.strip() for item in sent.split(",") if item.strip()]):
                host = hop
                if not self._proxy(hop):         # the nearest address no proxy of ours wrote
                    break
        try:
            ip = ipaddress.ip_address(host)
            if ip.version == 6 and ip.ipv4_mapped is None:
                host = str(ipaddress.ip_network(f"{ip}/64", strict=False).network_address)   # one customer holds a whole /64
        except ValueError:
            host = "unknown"
        return hmac.new(self._key, host.encode(), hashlib.sha256).hexdigest()[:16]

    # ---- how much --------------------------------------------------------------------------------------------------
    def _wait(self, rule: Rule, who: str) -> int:
        """0 and the request is counted, or the seconds until one more would be allowed (a leaky bucket in one number)"""
        now, due = self.clock(), []
        for name, allowed, window in (("m", rule.per_minute, 60), ("h", rule.per_hour, 3600)):
            if allowed:
                allowed = max(1, round(allowed * self.scale)); key = (rule.name, name, who)
                then = max(self._due.get(key, now), now) + window / allowed
                if then - now > window + 1e-6:
                    return max(1, math.ceil(then - now - window))
                due.append((key, then))
        self._due.update(due)
        if len(self._due) > 20000:
            self._due = {key: then for key, then in self._due.items() if then > now}
        return 0

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] == "OPTIONS":
            return await self.app(scope, receive, send)
        rule = next((rule for rule, pattern in self.rules if (not rule.methods or scope["method"] in rule.methods) and pattern.match(scope["path"])), None)
        if rule is None:
            return await self.app(scope, receive, send)
        if rule.largest:
            length = next((value for name, value in scope["headers"] if name == b"content-length"), b"")
            if length.isdigit() and int(length) > rule.largest:
                return await self._refuse(send, 413, "TOO_LARGE", TOO_LARGE)
        who = self.address(scope)
        mine, all_ = (rule.name, who), (rule.name, None)
        if rule.open_each and self._open.get(mine, 0) >= max(1, round(rule.open_each * self.scale)):
            return await self._refuse(send, 429, "TOO_MANY_REQUESTS", SLOW_DOWN, 10)
        if rule.open_all and self._open.get(all_, 0) >= rule.open_all:
            return await self._refuse(send, 503, "BUSY", BUSY, 20)
        wait = self._wait(rule, who)
        if wait:
            return await self._refuse(send, 429, "TOO_MANY_REQUESTS", SLOW_DOWN, wait)
        for key in (mine, all_):
            self._open[key] = self._open.get(key, 0) + 1
        try:
            await self._bounded(rule.largest, scope, receive, send)
        finally:
            for key in (mine, all_):
                self._open[key] -= 1
                if not self._open[key]:
                    del self._open[key]

    async def _bounded(self, largest: int, scope, receive, send) -> None:
        """A body that gives no length is counted as it comes; once it is past the limit the route never sees the rest."""
        if not largest:
            return await self.app(scope, receive, send)
        seen = {"bytes": 0, "over": False, "told": False, "begun": False}

        async def take():
            message = await receive()
            seen["bytes"] += len(message.get("body", b""))
            if seen["bytes"] > largest:
                seen["over"] = True
                return {"type": "http.request", "body": b"", "more_body": False}
            return message

        async def give(message):
            if seen["over"] and not seen["begun"]:
                if not seen["told"]:
                    seen["told"] = True
                    await self._refuse(send, 413, "TOO_LARGE", TOO_LARGE)
                return
            seen["begun"] = True
            await send(message)

        await self.app(scope, take, give)

    async def _refuse(self, send, status: int, code: str, message: str, wait: int = 0) -> None:
        said = message.format(wait=_said(wait))
        detail = said if self.plain else {"code": code, "message": said, "retry_after_s": wait or None}
        body = json.dumps({"detail": detail}).encode()
        headers = [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode()), (b"cache-control", b"no-store")]
        if wait:
            headers.append((b"retry-after", str(wait).encode()))
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})


# ---- what each service allows ------------------------------------------------------------------------------------------
KB, MB = 1024, 1024 * 1024
API = (
    Rule("answer", r"/v1/answers(/stream)?$", ("POST",), per_minute=12, per_hour=180, open_each=4, open_all=24, largest=32 * KB),
    Rule("speech", r"/v1/speech$", ("POST",), per_minute=30, per_hour=400, open_each=4, open_all=16),                      # its route counts the bytes
    Rule("search", r"/v1/(search|citations/resolve|precedent/search)$|/v1/precedent/judgments/[^/]+/summary$", per_minute=90, per_hour=1500, open_each=10, open_all=30, largest=32 * KB),
    Rule("papers", r"/v1/documents/", ("POST", "DELETE"), per_minute=60, per_hour=900, open_each=6, open_all=20),          # its routes too
    Rule("installer", r"/v1/apps/.*\.apk$", per_minute=10, per_hour=60, open_each=4, open_all=24),
    Rule("read", r"/", per_minute=900, open_each=60, largest=64 * KB),
)
COURT = (
    Rule("listen", r"/voice/stt$", ("POST",), per_minute=240, open_each=6, open_all=24, largest=10 * MB),                  # a dictation sends what it has every second
    Rule("speak", r"/voice/tts$", ("POST",), per_minute=300, open_each=10, open_all=40, largest=32 * KB),
    Rule("draft", r"/user-cases/draft$", ("POST",), per_minute=6, per_hour=40, open_each=1, open_all=6, largest=16 * MB),
    Rule("argue", r"/(session/|diaries|legal-rag|sessions/[^/]+/(actions|strategy))", ("POST", "GET"), per_minute=180, open_each=8, open_all=40, largest=1 * MB),
    Rule("keep", r"/(sessions|user-cases)", ("POST", "DELETE"), per_minute=40, per_hour=400, open_each=4, open_all=24, largest=512 * KB),
    Rule("read", r"/", per_minute=900, open_each=60, largest=64 * KB),
)
