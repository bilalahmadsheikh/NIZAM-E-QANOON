"""Time limits (docs/06 §7): the cases a reader may mean, each in the law's own words, and the last day for the one they choose.

The service never chooses a cause of action (LIM-0): it lists candidates and the reader picks. Every period, starting point and
section is read from a record as at a date (INV-1, INV-5). Nothing is calculated when the print gives no single period, or one
that no such case could have; and where the federal and the Punjab prints differ, the other one's period is shown beside it.
"""
from __future__ import annotations

import re
import threading
from datetime import date
from functools import lru_cache
from pathlib import Path

import yaml

from nizam.domain.limitation import compute as C
from nizam.domain.limitation.periods import Period, believable, read_period, split_row
from nizam.storage import limitation_read as L

FEDERAL, PUNJAB = 4237, 4006                       # the Limitation Act, 1908: the federal print, and Punjab's as Punjab amended it
AREAS = ("punjab", "sindh", "kp", "balochistan", "ict", "ajk", "gb")
KIND = {"FIRST": "suit", "SECOND": "appeal", "THIRD": "application"}
# the sections of the Act the calculation rests on, by the end of their path: in the federal print, and where Punjab's differs
SECTIONS = {"3": "s_3", "4": "s_4", "5": "s_5", "6(1)": "s_6.ss_1", "8": "s_8", "12(1)": "s_12.ss_1", "12(5)": "s_12.ss_5",
            "13": "s_13", "14": "s_14.ss_1", "15": "s_15", "18": "s_18", "19(1)": "s_19.ss_1", "20": "s_20", "29(2)": "s_29.ss_2"}
OPENING = {"s_6.ss_1": "s_6", "s_12.ss_1": "s_12", "s_14.ss_1": "s_14", "s_19.ss_1": "s_19"}   # Punjab keeps '(1)' in the section itself
REVIEW = re.compile(r"review of judgment|leave to appeal", re.I)

STEP = {
    "first_day_left_out": "The day it happened is left out. Counting starts on the next day.",
    "period_ends": "The time the law gives, counted from there.",
    "copy_time_left_out": "The days spent waiting for the certified copy are left out. To be safe, the day it was asked for and the day it was ready are not among them.",
    "other_court_left_out": "The days the case spent in a court that could not hear it are left out.",
    "fresh_time": "A signed acknowledgment starts the time again from the day it was signed.",
    "after_disability": "Time for a person who was under age or of unsound mind when it began is counted from the day that ended, and never for more than three years from it.",
    "disability_adds_nothing": "The ordinary time already ends later than this rule would give, so nothing is added.",
}
CONDITION = {
    "copy_asked_late": "The copy was asked for after the time had already ended, so waiting for it adds nothing.",
    "elsewhere_late": "The other case was brought after the time had already ended, so it adds nothing.",
    "good_faith": "The court must be satisfied that the other case was brought with due care and in good faith, and failed for want of jurisdiction or a like reason. If it is not, the earlier date stands.",
    "acknowledged_late": "It was signed after the time had already ended, so it does not start the time again.",
    "signed_by_them": "It must be in writing, about this same debt or property, and signed by the person you claim from or their agent. If that is disputed and not proved, the earlier date stands.",
    "disability_before": "That had ended before the time began, so it changes nothing.",
    "disability_proved": "The age or the illness has to be proved. If it is not, the earlier date stands.",
    "special_no_acknowledgment": "This time is set by a law of its own, and the rule about acknowledgments is not applied to those.",
    "special_no_disability": "This time is set by a law of its own, and the extra time for age or illness is not applied to those.",
    "pre_emption_no_disability": "The extra time for age or illness is not given for pre-emption.",
}
ALWAYS = [
    ("3", "late", "One filed after its time is dismissed, even if the other side does not raise it."),
    ("4", "closed", "If the court is closed on the last day, it may be filed on the day the court opens again."),
]
LATE = ("5", "sufficient_cause", "The court may still admit it late when it is satisfied there was sufficient cause. That is for the court to decide, and it is never certain.")
GOVERNS = ("29(2)", "own_law", "Where another law sets a time of its own, that time is the one that counts.")
MAY = [  # what else the Act lets change the date, when the reader has not told us of it
    ("18", "fraud", "Fraud kept you from knowing of your right: time can begin when you came to know."),
    ("19(1)", "acknowledgment", "The other side signed a written acknowledgment before the time ended."),
    ("20", "payment", "Part of the debt, or interest on a legacy, was paid before the time ended."),
    ("6(1)", "disability", "The person was under age or of unsound mind when time began."),
    ("13", "absent", "The person sued was out of Pakistan."),
    ("14", "wrong_court", "The case was first brought in a court that could not hear it."),
    ("15", "stayed", "An injunction or order stopped the case from being brought, or a law required notice first."),
]
SPECIAL_KEEPS = {"13", "14", "15", "18"}          # s. 29(2)(a): of these, only ss. 4, 9 to 18 and 22 help another law's period


class Unknown(LookupError):
    """No such case in the law as it stands on the date"""


@lru_cache(1)
def table() -> dict:
    data = yaml.safe_load((Path(__file__).parent / "cases.yaml").read_text(encoding="utf-8"))
    data["by_key"] = {s["key"]: s for s in data["situations"]}
    return data


def situations() -> dict:
    t = table()
    return {"groups": [g | {"situations": [{"key": s["key"], "say": s["say"], "say_ur": s["ur"]} for s in t["situations"] if s["for"] == g["key"]]}
                       for g in t["groups"]]}


class Limitation:
    """Reads through `transaction` (the library's read-only one); the Schedule of a date is kept, it is 185 rows."""
    def __init__(self, transaction):
        self._tx, self._kept, self._lock = transaction, {}, threading.Lock()

    def _get(self, key, read):
        with self._lock:
            if key in self._kept:
                return self._kept[key]
        value = read()
        with self._lock:
            if len(self._kept) > 64:
                self._kept.clear()
            self._kept[key] = value
        return value

    def _schedule(self, document: int, day: date) -> list[dict]:
        def read():
            with self._tx() as conn:
                return L.schedule(conn, document, as_of=day)
        return self._get(("schedule", document, day), read)

    def sections(self, area: str, day: date) -> dict[str, dict]:
        document = PUNJAB if area == "punjab" else FEDERAL

        def read():
            with self._tx() as conn:
                found = L.units(conn, document, [*SECTIONS.values(), *OPENING.values()], as_of=day)
            return {name: found.get(end) or found.get(OPENING.get(end, "")) for name, end in SECTIONS.items()}
        return self._get(("sections", document, day), read)

    # ---------------------------------------------------------------- the cases

    def _article(self, row: dict, area: str, day: date) -> dict:
        kind = KIND[row["division"]]
        cells = split_row(row["text"])
        why = None
        if cells.period is None:
            why = "no_single_period"
        elif not believable(kind, cells.period):
            why = "print_looks_wrong"
        other = None
        twin = next((r for r in self._schedule(FEDERAL if area == "punjab" else PUNJAB, day)
                     if r["label"].replace("-", "") == row["label"].replace("-", "")), None)
        if twin and cells.period:
            theirs = split_row(twin["text"]).period
            if theirs and theirs.rough_days() != cells.period.rough_days():
                other = {"citation": twin["citation"], "provision_id": twin["provision_id"], "period": theirs.words,
                         "of": "federal" if area == "punjab" else "punjab"}
        return {"provision_id": row["provision_id"], "citation": row["citation"], "kind": kind, "special": False,
                "what": cells.what, "period": cells.period.words if cells.period else None, "begins": cells.begins,
                "text": row["text"], "why_not": why, "other_print": other, "held_from": None, "clauses": [],
                "copies": kind == "appeal" or bool(REVIEW.search(cells.what)), "_period": cells.period}

    def _special(self, entry: dict, day: date) -> dict | None:
        def read():
            with self._tx() as conn:
                return L.units(conn, entry["document"], [entry["unit"]], as_of=day, clauses=bool(entry.get("clauses"))).get(entry["unit"])
        unit = self._get(("special", entry["document"], entry["unit"], day), read)
        if unit is None or unit["currency"] not in ("current", None):
            return None
        period, words = printed(unit["text"], entry["words"])
        if period is None:                                            # the law's words changed: say nothing rather than an old time
            return None
        return {"provision_id": unit["provision_id"], "citation": unit["citation"], "kind": entry["kind"], "special": True,
                "what": "", "period": period.words, "begins": words, "text": unit["text"], "why_not": None, "other_print": None,
                "held_from": entry.get("held_from"), "clauses": unit.get("clauses", []), "copies": entry["kind"] == "appeal",
                "_period": period}

    def cases(self, *, area: str, day: date, situation: str | None = None, q: str = "") -> dict:
        """The candidates for a situation or for words, a law of its own first"""
        rows = self._schedule(PUNJAB if area == "punjab" else FEDERAL, day)
        own: list[dict] = []
        if situation:
            entry = table()["by_key"].get(situation)
            if entry is None:
                raise Unknown(situation)
            by_label = {r["label"].replace("-", ""): r for r in rows}
            chosen = [by_label[a] for a in entry["articles"] if a in by_label]
            own = [c for e in table()["special"] if e["for"] == situation and area in e["areas"] for c in [self._special(e, day)] if c]
            if own and entry.get("special_governs"):
                chosen = []
        else:
            chosen = find(rows, q)
        return {"cases": own + [self._article(r, area, day) for r in chosen],
                "adopted": area in ("ajk", "gb")}                     # the federal print: these places adopt it by laws of their own

    def case(self, provision_id: str, *, area: str, day: date) -> dict:
        for r in self._schedule(PUNJAB if area == "punjab" else FEDERAL, day):
            if r["provision_id"] == provision_id:
                return self._article(r, area, day)
        for e in table()["special"]:
            if area in e["areas"]:
                c = self._special(e, day)
                if c and c["provision_id"] == provision_id:
                    return c
        raise Unknown(provision_id)

    # ---------------------------------------------------------------- the date

    def last_day(self, provision_id: str, begins: date, *, area: str, day: date, **facts) -> dict:
        case = self.case(provision_id, area=area, day=day)
        if case["why_not"]:
            return {"status": "not_covered", "case": case}
        period, notice = case["_period"], case["kind"] == "notice"
        if notice and any(facts.values()):
            raise C.NotPossible(next(k for k, v in facts.items() if v), "Only the date it happened is used for a notice.")
        r = C.compute(period, begins, kind=case["kind"], copies=case["copies"], special=case["special"],
                      pre_emption=not case["special"] and "pre-emption" in case["what"].lower().replace("- ", "-"), **facts)
        law = self.sections(area, day)

        def rests(name: str) -> dict | None:
            u = law.get(name)
            return u and {"provision_id": u["provision_id"], "citation": u["citation"]}
        steps = [{"code": s.code, "say": STEP[s.code], "days": s.days, "day": s.day,
                  "rests_on": {"provision_id": case["provision_id"], "citation": case["citation"]} if s.code == "period_ends"
                  else None if notice else rests(s.section)} for s in r.steps]
        rules = [] if notice else [*ALWAYS, *([GOVERNS] if case["special"] else [LATE] if case["kind"] != "suit" and case["copies"] else [])]
        told = {"19(1)": "acknowledged", "6(1)": "disability_ended", "14": "elsewhere_from"}
        may = [] if notice else [m for m in MAY if not facts.get(told.get(m[0], "")) and (m[0] in SPECIAL_KEEPS or not case["special"])
                                 and (case["kind"] != "appeal" or m[0] in ("18",))]
        if case["kind"] == "appeal":
            may = []                                                  # ss. 13 to 20 speak of suits and applications
        return {"status": r.status, "case": case, "begins": begins, "base": r.base, "last_day": r.last_day,
                "sunday": r.last_day.weekday() == 6, "passed": r.last_day < day, "days_left": max((r.last_day - day).days, 0),
                "steps": steps, "conditions": [{"code": c, "say": CONDITION[c]} for c in r.conditions],
                "rules": [{"code": code, "say": say, "rests_on": rests(name)} for name, code, say in rules if law.get(name)],
                "may_change": [{"code": code, "say": say, "rests_on": rests(name)} for name, code, say in may if law.get(name)]}


def printed(text: str, words: str) -> tuple[Period | None, str]:
    """The period inside the fragment the table points at, and the sentence part around it, as the law prints it. Amendment marks
    ('2[three years]') are read through."""
    plain = re.sub(r"(?<![\w(])\d{1,2}\s*\[|[\[\]]|\*", "", " ".join(text.split()))
    at = plain.lower().find(words.lower())
    if at < 0:
        return None, ""
    period = read_period(plain[max(0, at - 24):at + len(words)])      # '2[three years] from the date on which ...'
    start = max(plain.rfind(". ", 0, at) + 2 if ". " in plain[:at] else 0, 0)
    stop = min((i for i in (plain.find(c, at + len(words)) for c in (":", ";", ". ", ".—")) if i > 0), default=len(plain))
    return period, plain[start:stop].strip(" .–—-")


_SKIP = set("a an the of for to in on by or and any is was with from my i me his her it suit want file case time limit long how".split())


def find(rows: list[dict], q: str) -> list[dict]:
    """The Schedule's rows that hold the words, most of them first; a bare number is an Article's"""
    q = " ".join((q or "").lower().split())
    number = re.fullmatch(r"(?:art(?:icle)?\.?\s*)?(\d{1,3}-?[a-c]?)", q)
    if number:
        return [r for r in rows if r["label"].replace("-", "").lower() == number.group(1).replace("-", "")]
    words = [w for w in re.findall(r"[a-z]{3,}", q) if w not in _SKIP]
    if not words:
        return []
    stems = [re.sub(r"(ies|es|s|ing|ed|e)$", "", w) if len(w) > 4 else w for w in words]
    scored = []
    for r in rows:
        text = re.sub(r"(?<=[a-z])- (?=[a-z])", "", r["text"].lower())
        hits = sum(bool(re.search(rf"\b{re.escape(s)}", text)) for s in stems)
        if hits and hits >= (len(stems) + 1) // 2:
            scored.append((-hits, len(text), r))                    # the shortest row that holds them is the most about them
    best = min(scored)[0] if scored else 0
    return [r for h, _, r in sorted(scored, key=lambda s: s[:2]) if h == best or -h >= 2][:20]
