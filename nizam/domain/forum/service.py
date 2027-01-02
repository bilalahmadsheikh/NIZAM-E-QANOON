"""Which court or office a trouble goes to (docs/06 §8, D-477) and what happens in order (§10, D-478): tables of units and their printed
words, never a guess (D-INV-4)."""
from __future__ import annotations

from datetime import date
from functools import lru_cache
from pathlib import Path

import yaml

from nizam.domain.law_words import LawWords, record

NOTE = {
    "federal_print": "This is the federal print of the law; a change made for this area alone may not be in it.",
    "labour_code": "Punjab has passed a Labour Code (2026) that repeals this Act from a date the government fixes by notice. That notice is not held "
                   "here, so ask the Labour Department which one applies today.",
    "consumer_punjab": "The separate consumer courts were closed in 2025. Judges of the district courts now hear these claims.",
    "violence_punjab": "This Act starts area by area, on dates the government notifies. Ask whether it has started in the district.",
    "succession": "A court hears the matter only if NADRA declines it.",
    "civil_grade": "Which civil judge that is depends on what the claim is worth. The court's filing counter says which.",
}
NOT_HELD = "The law held here does not name the court or office for this in the area chosen."


class Unknown(LookupError):
    """No such trouble"""


@lru_cache(1)
def table() -> dict:
    return yaml.safe_load((Path(__file__).parent / "forum.yaml").read_text(encoding="utf-8"))


@lru_cache(1)
def steps() -> dict:
    return yaml.safe_load((Path(__file__).parent / "steps.yaml").read_text(encoding="utf-8"))


def troubles() -> list[dict]:
    t = table()
    return [{"key": g["key"], "say": g["say"],
             "troubles": [{"key": x["key"], "say": x["say"], "say_ur": x["ur"], "emergency": x.get("emergency", False)} for x in t["troubles"] if x["for"] == g["key"]]} for g in t["groups"]]


class Forum:
    def __init__(self, transaction):
        self._law = LawWords(transaction)

    def _place(self, p: dict, day: date) -> dict | None:
        u = self._law.says(p["document"], p["unit"], p["words"], day)
        more = [self._law.says(p["document"], x["unit"], x["words"], day) for x in (p.get("near"), p.get("also")) if x]
        if u is None or None in more:                                      # who the "Court" is must be printed too, or the place is not known
            return None
        return {"go": p["go"], "when": p.get("when"), "note": NOTE.get(p.get("note")),
                "law": [{"quote": x["quote"], "rests_on": record(x)} for x in (u, *more)]}

    def _steps(self, key: str, area: str, day: date) -> list[dict]:
        """The steps the area's law prints on the date, in the table's order; one it does not print is left out"""
        out = []
        for s in steps().get(key, []):
            p = next((p for p in s["at"] if area in p["areas"]), None)
            if p and (u := self._law.says(p["document"], p["unit"], p["words"], day)):
                out.append({"stage": s["stage"], "say": s["say"], "law": {"quote": u["quote"], "rests_on": record(u)}})
        return out

    def where(self, key: str, *, area: str, day: date) -> dict:
        x = next((x for x in table()["troubles"] if x["key"] == key), None)
        if x is None:
            raise Unknown(key)
        places = [y for p in x["places"] if area in p["areas"] and (y := self._place(p, day))]
        return {"key": key, "say": x["say"], "places": places, "steps": self._steps(key, area, day) if places else [], "why": None if places else NOT_HELD,
                "limit": x.get("limit"), "fee": x.get("fee"), "course": x.get("course"), "papers": [p.split("@")[0] for p in x.get("papers", []) if p.partition("@")[2] in ("", area)]}
