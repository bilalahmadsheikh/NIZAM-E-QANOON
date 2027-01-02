"""A rule table's reading of the law: a unit counts only while it is in force on the date and still prints the words the table names
(INV-5). Shared by the court fee (D-476) and the forum (D-477)."""
from __future__ import annotations

import re
import threading
from datetime import date

from nizam.storage import limitation_read as L


def plain(text: str) -> str:
    """The printed words without amendment marks: '98[Seven-and-a-half] per centum' -> 'Seven-and-a-half per centum'"""
    t = " ".join(re.sub(r"(?<![\w(])\d{1,3}\s*\[|[\[\]]|\*", " ", text or "").split())
    return re.sub(r"\s+([,.;:)])", r"\1", t)


def record(unit: dict) -> dict:
    return {"provision_id": unit["provision_id"], "citation": unit["citation"]}


class LawWords:
    def __init__(self, transaction, keeps: int = 256):
        self._tx, self._keeps, self._kept, self._lock = transaction, keeps, {}, threading.Lock()

    def unit(self, document: int, unit: str, day: date) -> dict | None:
        key = (document, unit, day)
        with self._lock:
            if key in self._kept:
                return self._kept[key]
        with self._tx() as conn:
            u = L.units(conn, document, [unit], as_of=day, clauses=True).get(unit)
        if u is not None:
            u["printed"] = plain(" ".join([u["text"], *(c["text"] for c in u.get("clauses", []))]))
        with self._lock:
            if len(self._kept) >= self._keeps:
                self._kept.clear()
            self._kept[key] = u
        return u

    def says(self, document: int, unit: str, words: str, day: date) -> dict | None:
        """The unit, when it is in force on the date and still prints the words; `quote` is those words as printed"""
        u = self.unit(document, unit, day)
        at = u["printed"].lower().find(words.lower()) if u and u["currency"] in ("current", None) else -1
        return None if at < 0 else u | {"quote": u["printed"][at:at + len(words)]}
