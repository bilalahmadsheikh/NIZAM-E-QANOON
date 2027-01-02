"""A period of limitation read out of a law's own words (docs/06 §7, LIM-1). Pure: no database, no clock.

A row of the First Schedule is stored as the page prints it (D-185, D-186): what the case is for, how long, and from when.
`split_row` finds the printed period and returns the three parts; the words are the record's, never rewritten (INV-1). Where
the print gives no period, or one that cannot be right for its class, nothing is calculated.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

_SMALL = {w: i for i, w in enumerate(
    "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen "
    "nineteen".split(), 1)}
_TENS = {w: i * 10 for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
_NUMBER_WORD = "|".join(sorted([*_SMALL, *_TENS, "hundred"], key=len, reverse=True))
# the whole printed number: 'one hundred and twenty days' is 120, never its last word, 'twenty days'
_WORD = rf"(?:{_NUMBER_WORD})(?:(?:\s+and\s+|[\s-]+)(?:{_NUMBER_WORD}))*"
# '2[Three years]', 'Ninety days..', '120 days', 'thirty (30) days', 'six weeks'. A possessive ("three years' rent") is not one.
PERIOD = re.compile(rf"(?<![\w-])(?:(?P<word>{_WORD})(?:\s*\(\d+\))?|(?P<figure>\d{{1,3}}))\s+(?P<unit>day|week|month|year)s?\b(?!\s*[’'])",
                    re.I)


@dataclass(frozen=True)
class Period:
    count: int
    unit: str                       # day | week | month | year
    words: str                      # as printed

    def rough_days(self) -> int:
        """For comparing two periods only, never for a date."""
        return self.count * {"day": 1, "week": 7, "month": 30, "year": 365}[self.unit]


@dataclass(frozen=True)
class Row:
    """One case the law sets a time for, in the law's own words"""
    what: str
    period: Period | None
    begins: str


def read_period(text: str, near: str | None = None) -> Period | None:
    """The period in `text`. With `near`, only the one inside that printed fragment."""
    text = " ".join((text or "").split())
    if near is not None:
        near = " ".join(near.split())
        if near.lower() not in text.lower():
            return None
        text = near
    found = PERIOD.search(text)
    return _period(found) if found else None


def _number(words: str) -> int:
    total = 0
    for w in re.findall(r"[a-z]+", words.lower()):
        if w == "hundred":
            total = max(total, 1) * 100
        elif w != "and":
            total += _SMALL.get(w) or _TENS[w]
    return total


def _period(m: re.Match) -> Period:
    word = m.group("word")
    count = _number(word) if word else int(m.group("figure"))
    return Period(count, m.group("unit").lower(), " ".join(m.group(0).split()))


_EDGE = re.compile(r"^[\s.\])]+|[\s.]*(?:\d{1,2}\s*\[|\[)?\s*$")


# a footnote's number left at the end of a cell: 'labourer 6', 'such suits3', 'Act, 1863 1'. A number the law means follows
# the word it belongs to ('Article 4', 'section 48') and stays.
_NOTE = re.compile(r"(?<=[a-z])\d{1,2}$|(?<=[a-z.]|\d)\s+\d{1,2}$")
_ITS_NUMBER = re.compile(r"\b(?:articles?|arts?\.?|sections?|ss?\.|rules?|orders?|clauses?|forms?|no\.?|nos\.?|parts?|chapters?|and|or|to|of)\s+\d{1,2}$", re.I)


def _plain(s: str) -> str:
    """A cell without the print's amendment brackets, note numbers and leader dots, for showing beside the period. The whole
    row, as printed, is a tap away."""
    s = re.sub(r"(?<![\w(])\d{1,2}\s*\[", "", s)                    # '1[Pakistan'
    s = re.sub(r"[\[\]]|(?:\s*\*){2,}|\*", "", s)
    s = re.sub(r"\s*\.\s*\.[\s.]*", " ", s)                          # '.. ..'
    s = re.sub(r"\s+([,.;:)])", r"\1", " ".join(s.split()))
    s = s.strip(" .")
    return s if _ITS_NUMBER.search(s) else _NOTE.sub("", s).strip(" .")


def split_row(text: str) -> Row:
    """What the case is for, the period, and when it begins, from one printed row of the Schedule."""
    text = " ".join((text or "").split())
    found = list(PERIOD.finditer(text))
    if not found:
        return Row(_plain(text), None, "")
    first, last = found[0], found[-1]
    period = _period(first)
    if any(_period(m).rough_days() != period.rough_days() for m in found):
        return Row(_plain(text), None, "")                          # two different periods in one row: not for us to choose
    what = _EDGE.sub("", text[:first.start()])
    return Row(_plain(what), period, _plain(text[last.end():].lstrip(" .]")))


# The Schedule's three Divisions. A period longer than these cannot be right: both official prints give "Thirty years" for a
# criminal appeal to a court below the High Court (Article 154), and a date thirty years off must never be shown as a deadline.
LONGEST = {"appeal": 366, "application": 12 * 366, "suit": 60 * 366}


def believable(kind: str, period: Period) -> bool:
    return period.rough_days() <= LONGEST[kind]
