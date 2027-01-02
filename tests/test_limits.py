"""D-467: how much one address, and everyone together, may ask at once."""
import asyncio
import json
from pathlib import Path

import pytest

from nizam.api.limits import API, COURT, Limits, Rule

ROOT = Path(__file__).resolve().parents[1]


class Clock:
    now = 1000.0

    def __call__(self):
        return self.now


async def _ok(scope, receive, send):
    body = b""
    while True:
        m = await receive()
        body += m.get("body", b"")
        if not m.get("more_body"):
            break
    scope["seen"] = len(body)
    await send({"type": "http.response.start", "status": 200, "headers": []})
    await send({"type": "http.response.body", "body": b"ok"})


def scope(path="/v1/answers", method="POST", client="203.0.113.7", headers=()):
    return {"type": "http", "method": method, "path": path, "client": (client, 1), "headers": list(headers)}


def ask(limits, s, chunks=(b"",)):
    sent, parts = [], list(chunks)

    async def receive():
        part = parts.pop(0) if parts else b""
        return {"type": "http.request", "body": part, "more_body": bool(parts)}

    async def send(m):
        sent.append(m)
    asyncio.run(limits(s, receive, send))
    status = [m["status"] for m in sent if m["type"] == "http.response.start"]
    assert len(status) == 1, "one reply, never two"
    return status[0], sent


def test_an_address_is_slowed_told_how_long_and_let_in_again():
    clock = Clock()
    limits = Limits(_ok, (Rule("a", r"/v1/answers$", per_minute=3),), clock=clock)
    assert [ask(limits, scope())[0] for _ in range(4)] == [200, 200, 200, 429]
    status, sent = ask(limits, scope())
    detail = json.loads(sent[1]["body"])["detail"]
    wait = int(dict(sent[0]["headers"])[b"retry-after"])
    assert detail["code"] == "TOO_MANY_REQUESTS" and f"{wait} seconds" in detail["message"] and detail["retry_after_s"] == wait <= 20
    assert ask(limits, scope(client="203.0.113.8"))[0] == 200            # someone else is not slowed
    clock.now += wait
    assert ask(limits, scope())[0] == 200
    clock.now += 3600
    assert [ask(limits, scope())[0] for _ in range(4)] == [200, 200, 200, 429]   # a quiet hour earns no more than a minute's worth


def test_open_requests_are_bounded_for_one_and_for_all_and_given_back():
    async def run():
        gate = asyncio.Event()

        async def slow(s, receive, send):
            await gate.wait()
            await _ok(s, receive, send)
        limits = Limits(slow, (Rule("a", r"/", open_each=2, open_all=3),))
        seen = []

        async def one(client):
            async def receive():
                return {"type": "http.request", "body": b"", "more_body": False}

            async def send(m):
                if m["type"] == "http.response.start":
                    seen.append((client, m["status"]))
            await limits(scope(client=client), receive, send)
        tasks = [asyncio.create_task(one(c)) for c in ("198.51.100.1",) * 3 + ("198.51.100.2",) * 2]
        await asyncio.sleep(0.01)
        assert seen == [("198.51.100.1", 429), ("198.51.100.2", 503)]
        gate.set()
        await asyncio.gather(*tasks)
        assert limits._open == {}
    asyncio.run(run())


def test_a_place_is_given_back_when_a_route_fails():
    async def broken(s, r, send):
        raise RuntimeError("down")
    limits = Limits(broken, (Rule("a", r"/", open_each=1),))
    for _ in range(3):
        with pytest.raises(RuntimeError):
            ask(limits, scope())
    assert limits._open == {}


def test_a_body_is_refused_by_its_length_or_as_it_passes_the_limit():
    limits = Limits(_ok, (Rule("a", r"/", largest=10),))
    assert ask(limits, scope(headers=[(b"content-length", b"11")]))[0] == 413
    assert ask(limits, scope(), [b"12345", b"12345"])[0] == 200
    s = scope()
    assert ask(limits, s, [b"123456", b"123456", b"1" * 1000])[0] == 413 and s["seen"] <= 10


def test_a_forwarded_address_is_believed_only_from_a_named_proxy():
    fwd = [(b"x-forwarded-for", b"6.6.6.6, 203.0.113.9")]
    bare, behind = Limits(_ok, ()), Limits(_ok, (), proxies="10.0.0.0/8")
    assert bare.address(scope(headers=fwd)) == bare.address(scope())                                         # anyone can write that header
    assert behind.address(scope(client="10.0.0.2", headers=fwd)) == behind.address(scope(client="203.0.113.9"))   # the nearest hop, not the one claimed
    assert behind.address(scope(headers=fwd)) == behind.address(scope())
    assert bare.address(scope(client="2001:db8:1:2::1")) == bare.address(scope(client="2001:db8:1:2:ffff::9"))
    assert "203.0.113.7" not in str(vars(bare)) and bare.address(scope()) != behind.address(scope())


def test_every_slow_route_has_a_bound_and_the_library_stays_open_while_answers_are_full():
    def rule_of(rules, method, path):
        limits = Limits(_ok, rules)
        return next(r for r, p in limits.rules if (not r.methods or method in r.methods) and p.match(path)).name
    assert rule_of(API, "POST", "/v1/answers/stream") == rule_of(API, "POST", "/v1/answers") == "answer"
    assert rule_of(API, "POST", "/v1/search") == rule_of(API, "GET", "/v1/precedent/search") == "search"
    assert rule_of(API, "GET", "/v1/law/instruments") == "read"
    assert rule_of(API, "POST", "/v1/documents/templates/x/render") == "papers"
    assert rule_of(COURT, "POST", "/sessions/abc/actions") == rule_of(COURT, "POST", "/diaries/x/turns") == "argue"
    assert rule_of(COURT, "POST", "/sessions") == "keep" and rule_of(COURT, "POST", "/voice/stt") == "listen"
    assert sum(r.open_all for r in API if r.name != "installer") < 120   # the worker threads the API starts (library.lifespan)
    assert all(r.open_all for r in (*API, *COURT) if r.name != "read")


def test_the_two_services_hold_one_file():
    assert (ROOT / "nizam/api/limits.py").read_text(encoding="utf-8") == (ROOT / "simulation/service/app/limits.py").read_text(encoding="utf-8")
