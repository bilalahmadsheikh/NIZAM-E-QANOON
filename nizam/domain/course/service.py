"""How a case goes, stage by stage (docs/06 §10, D-495): a table of units and their printed words, read from the law on the date asked. A
stage the area's law does not print is left out, never filled from another area (D-INV-4, INV-5)."""
from __future__ import annotations

from datetime import date
from functools import lru_cache
from pathlib import Path

import yaml

from nizam.domain.law_words import LawWords, record

NOT_HELD = "The law held here does not set out these stages for the area chosen."
OWN = ("Some matters have their own courts and steps: a family case, a rent case, terrorism, narcotics, a bank loan, a worker's claim. Their own "
       "Acts come first where they say something different.")
FEDERAL_PRINT = "Where the federal print of the Code is quoted, a change made for this area alone may not be in it."


class Unknown(LookupError):
    """No such course"""


@lru_cache(1)
def table() -> dict:
    return yaml.safe_load((Path(__file__).parent / "course.yaml").read_text(encoding="utf-8"))


def courses() -> list[dict]:
    return [{"key": k, "say": c["say"], "say_ur": c["ur"], "line": c["line"]} for k, c in table().items()]


class Course:
    def __init__(self, transaction):
        self._law = LawWords(transaction)

    def _step(self, step: dict, area: str, day: date) -> dict | None:
        p = next((p for p in step["at"] if area in p["areas"]), None)
        u = p and self._law.says(p["document"], p["unit"], p["words"], day)
        return u and {"say": step["say"], "court": step.get("court"), "law": {"quote": u["quote"], "rests_on": record(u)}}

    def course(self, key: str, *, area: str, day: date) -> dict:
        c = table().get(key)
        if c is None:
            raise Unknown(key)
        parts = [{"say": p["say"], "steps": steps, **{k: p.get("see", {}).get(k) for k in ("where", "limit", "fee")}, "courtroom": p.get("see", {}).get("courtroom", False)}
                 for p in c["parts"] if (steps := [s for x in p["steps"] if (s := self._step(x, area, day))])]
        return {"key": key, "say": c["say"], "parts": parts, "why": None if parts else NOT_HELD,
                # Islamabad's Code is the federal print; Punjab keeps its own print of the civil one
                "notes": [OWN] + ([] if area == "ict" or (key, area) == ("civil", "punjab") else [FEDERAL_PRINT])}
