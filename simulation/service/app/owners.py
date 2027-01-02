"""Whose hearing, case diary or practice case it is (D-467; docs/11 §6).

There are no accounts. The app makes one random key on the device, keeps it there, and sends it with every request
(`X-Nomosphere-Device`). What is stored is the key's sha256, so neither the files nor a log can be used to ask for
someone's work. A list shows the caller's own items and nothing else; an item of another's is "not found", the same
answer as one that does not exist. An item saved before there were owners is reached by its own unguessable id only.

NQ_REQUIRE_DEVICE=on refuses these routes to a caller with no key. Turn it on wherever more than one person can reach the
service: a case built from a real client's papers is kept here.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from contextvars import ContextVar

HEADER = "x-nomosphere-device"
_KEY = re.compile(r"[A-Za-z0-9_-]{32,128}")
_KEPT = re.compile(r"^/(sessions(?!/(story|cases|options|law)\b)|diaries|user-cases(?!/catalogue\b))")
_owner: ContextVar[str] = ContextVar("owner", default="")


def owner_of(key: str | None) -> str:
    """"" when no key, or one that could not have been made by the app, was sent"""
    return hashlib.sha256(key.encode()).hexdigest() if key and _KEY.fullmatch(key) else ""


def caller() -> str:
    return _owner.get()


def reachable(owner: str) -> bool:
    """an item asked for by its id: the caller's own, or one saved before there were owners"""
    return not owner or owner == caller()


class Owners:
    """pure ASGI: the owner is set for the request and everything it starts, background work included"""

    def __init__(self, app, required: bool | None = None) -> None:
        self.app = app
        self.required = os.getenv("NQ_REQUIRE_DEVICE", "off").lower() == "on" if required is None else required

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        key = next((value.decode("latin-1") for name, value in scope["headers"] if name == HEADER.encode()), None)
        owner = owner_of(key)
        if self.required and not owner and _KEPT.match(scope["path"]):
            body = json.dumps({"detail": "This copy of the app cannot keep a hearing. Please update it."}).encode()
            await send({"type": "http.response.start", "status": 400, "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
            return await send({"type": "http.response.body", "body": body})
        token = _owner.set(owner)
        try:
            await self.app(scope, receive, send)
        finally:
            _owner.reset(token)
