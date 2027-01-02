"""Append-only, local observability for each courtroom service run."""

from __future__ import annotations

import json
import re
from hashlib import sha256
from hmac import new
import threading
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


_request_id: ContextVar[str | None] = ContextVar("courtroom_request_id", default=None)

_SAID = ("question", "explanation")  # what a person said in court, and a model's remarks that repeat it
_INPUT = re.compile(r"input_value=.*?(?=, input_type=|\n|$)", re.S)
_QUOTED = re.compile(r"(['\"“])(?:(?!\1|”).){40,}(?:\1|”)", re.S)


def without_words(details: dict[str, object]) -> dict[str, object]:
    """The entry with nobody's words in it (D-467, docs/11 §3): a log keeps how long a thing was, never what it said. An error
    keeps its kind and place; a checker's message also quotes the input it refused, which is cut."""
    kept: dict[str, object] = {}
    for key, value in details.items():
        if key in _SAID:
            kept[f"{key}_length"] = len(str(value or ""))
        elif key in ("error", "violation", "reason") and isinstance(value, str):
            kept[key] = _QUOTED.sub("[not kept]", _INPUT.sub("input_value=[not kept]", value))[:600]
        else:
            kept[key] = value
    return kept


class ExecutionMonitor:
    def __init__(self, directory: Path, enabled: bool = True, include_voice_text: bool = False, hmac_key: str = "") -> None:
        self.enabled = enabled
        self.include_voice_text = include_voice_text
        self._hmac_key = hmac_key.encode("utf-8")
        self.run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8]
        self.path = directory / f"courtroom-{self.run_id}.jsonl"
        self._sequence = 0
        self._previous_hash: str | None = None
        self._lock = threading.Lock()
        if self.enabled:
            directory.mkdir(parents=True, exist_ok=True)
            self.record("service.started")

    def record(self, event: str, **details: object) -> None:
        if not self.enabled:
            return
        with self._lock:
            self._sequence += 1
            entry = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "run_id": self.run_id,
                "sequence": self._sequence,
                "event": event,
                "request_id": _request_id.get(),
                "previous_hash": self._previous_hash,
                **without_words(details),
            }
            canonical = json.dumps(entry, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
            entry["entry_hash"] = sha256(canonical.encode("utf-8")).hexdigest()
            if self._hmac_key:
                sealed = json.dumps(entry, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
                entry["entry_hmac"] = new(self._hmac_key, sealed.encode("utf-8"), "sha256").hexdigest()
            self._previous_hash = entry["entry_hash"]
            with self.path.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")

    @contextmanager
    def request(self, request_id: str):
        token = _request_id.set(request_id)
        try:
            yield
        finally:
            _request_id.reset(token)
