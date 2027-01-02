"""The court fee of docs/06 §8, for the filings the held law settles (D-476). Each figure is read from the law's printed words on
the date asked (INV-5) and carries the unit it rests on (INV-1). Where the law held does not settle it, no figure is given."""
from __future__ import annotations

import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache
from pathlib import Path

import yaml

from nizam.domain.law_words import LawWords, plain, record  # noqa: F401  (plain: the words as tests and fees.yaml read them)

_ONES = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen "
                                    "nineteen".split())}
_TENS = {w: 10 * i for i, w in enumerate("x x twenty thirty forty fifty sixty seventy eighty ninety".split()) if w != "x"}
_TIMES = {"hundred": 100, "thousand": 1000, "lakh": 100000}


class Unknown(LookupError):
    """No such filing"""


@lru_cache(1)
def table() -> dict:
    return yaml.safe_load((Path(__file__).parent / "fees.yaml").read_text(encoding="utf-8"))


def kinds() -> list[dict]:
    return [{"key": k["key"], "say": k["say"], "say_ur": k["ur"], "about": k["about"], "amount": k.get("amount", False)} for k in table()["kinds"]]


def number(words: str) -> Decimal | None:
    """The number written in the words: 'maximum of fifteen thousand rupees', 'Seven-and-a-half per centum'. None when there is none, or two."""
    total, part, seen, found = 0, 0, False, []
    for w in re.findall(r"[a-z]+", words.lower()) + ["."]:
        if w in _ONES or w in _TENS:
            part, seen = part + (_ONES.get(w) or _TENS.get(w) or 0), True
        elif w in _TIMES and seen:
            total, part = (total, part * 100) if w == "hundred" else (total + part * _TIMES[w], 0)
        elif w in ("and", "a") and seen:
            continue
        elif w == "half" and seen:
            found.append(Decimal(total + part) + Decimal("0.5"))
            total, part, seen = 0, 0, False
        elif seen:
            found.append(Decimal(total + part))
            total, part, seen = 0, 0, False
    return found[0] if len(found) == 1 else None


def rupees(x: Decimal) -> str:
    return f"{x:,.2f}".removesuffix(".00")


class CourtFee:
    def __init__(self, transaction):
        self._law = LawWords(transaction)

    def _unit(self, document: int, unit: str, day: date) -> dict | None:
        return self._law.unit(document, unit, day)

    def _says(self, entry: dict, unit: str, words: str, day: date) -> dict | None:
        """The unit, when it is in force on the date and still prints the words"""
        return self._law.says(entry["document"], unit, words, day)

    def fee(self, kind: str, *, area: str, day: date, amount: Decimal | None = None) -> dict:
        t = table()
        if kind not in {k["key"] for k in t["kinds"]}:
            raise Unknown(kind)
        pick = lambda name: next((e for e in t[name] if area in e["areas"]), None)                       # noqa: E731
        free = pick("free")
        if kind == "criminal":
            u = free and self._says(free, free["unit"], free["criminal"], day)
            return _reply("none", lines=[_line("No court fee is payable in a criminal case.", u)]) if u else _reply("not_settled", why="criminal_not_held")
        if kind == "family":
            e = pick("family")
            words = e and (e.get("none") or e["fee"])
            u = e and self._says(e, e["unit"], words, day)
            if not u:
                return _reply("not_settled", why="not_held")
            lines = [_line("The Family Courts law sets its own fee, whatever the claim is worth.", u)]
            notes = ["federal_print"] if e.get("print") == "federal" else []
            return _reply("none", lines=lines, notes=notes) if e.get("none") else _reply("fee", number(words), lines=lines, notes=notes)
        if kind == "other":
            return _reply("not_settled", why="fixed_fees")
        if amount is None:
            return _reply("amount_needed")
        u = free and self._says(free, free["unit"], free["small"], day)
        if u and amount <= (top := number(free["small"])):
            lines = [_line(f"No court fee is payable in a civil case worth up to Rs {rupees(top)}, at any stage.", u)]
            false = free.get("unless") and self._unit(free["document"], free["unless"], day)
            if false:
                lines.append(_line("A claim the court finds false, and frivolous or vexatious, can be charged double the fee.", false))
            return _reply("none", lines=lines)
        e = pick("claim")
        u = e and self._says(e, e["unit"], e["rate"], day)
        if not u or any(w not in u["printed"] for w in (e["most"], e.get("least", ""))):
            scale = self._unit(t["scale"]["document"], t["scale"]["unit"], day) if area in ("sindh", "balochistan", "ict", "gb") else None
            return _reply("not_settled", why="scale_not_held", lines=[_line("The scale held here, from the federal print of the Act.", scale)] if scale else [])
        rate, most, least = number(e["rate"].split(" on ")[0].replace("(7.5%)", "")), number(e["most"]), number(e["least"]) if e.get("least") else None
        raw = amount * rate / 100
        fee = min(max(raw, least or Decimal(0)), most)
        lines = [_line(f"{rate.normalize():f}% of Rs {rupees(amount)} is Rs {rupees(_half(raw))}.", u)]
        if raw > most:
            lines.append(_line(f"The most the law asks is Rs {rupees(most)}. A claim of Rs {rupees(most * 100 / rate)} or more pays that.", u))
        elif least and raw < least:
            lines.append(_line(f"The least the law asks is Rs {rupees(least)}.", u))
        if kind == "possession":
            h = self._says(e, e["half"]["unit"], e["half"]["words"], day)
            if not h:
                return _reply("not_settled", why="not_held")
            fee = fee / 2
            lines.append(_line("A suit for possession under section 9 of the Specific Relief Act pays half of that.", h))
        valued = self._unit(e["document"], e["valued"], day)
        return _reply("fee", _half(fee), lines=lines, notes=["appeal"], valued=valued)


def _half(x: Decimal) -> Decimal:
    """To the nearest fifty paisas, as the Schedule's note says"""
    return ((x * 2).quantize(Decimal(1), ROUND_HALF_UP) / 2).quantize(Decimal("0.01"))


def _line(say: str, unit: dict) -> dict:
    return {"say": say, "rests_on": record(unit)}


WHY = {
    "fixed_fees": "These fees are fixed by the paper, and have been changed more than once since 2024 by notices that are not held here. Ask at the "
                  "court's filing counter for today's.",
    "scale_not_held": "The law held here does not settle the fee for a claim this size in this area: its later changes are not all held. Ask at the "
                      "court's filing counter.",
    "criminal_not_held": "The law held here does not say whether a fee is payable in this area. Ask at the court's filing counter.",
    "not_held": "The law held here does not settle this fee. Ask at the court's filing counter.",
}
NOTE = {
    "appeal": "An appeal pays on the part of the claim still in dispute.",
    "federal_print": "This is the federal print of the law; a change made for this area alone may not be in it.",
}


def _reply(status: str, amount: Decimal | None = None, *, lines: list = (), why: str | None = None, notes: list = (), valued: dict | None = None) -> dict:
    return {"status": status, "amount": amount, "lines": list(lines), "why": WHY.get(why), "notes": [NOTE[n] for n in notes],
            "valued_by": valued and record(valued)}
