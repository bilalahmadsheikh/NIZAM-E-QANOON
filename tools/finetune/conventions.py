"""The statute book's drafting conventions, checked in a reply (D-235): the "law words" a legal writer must read right.

T1 proves a claim's number is in its source; it cannot see that the source's number was a CEILING ("may extend to
three years") the claim states as fixed ("is punished with three years"), the most damaging error class in docs/05
§7. These checks read each claim against the items it cites:

  ceiling      the source gives N only after "may extend to", "not exceeding", "not more than", "up to": the claim
               states N without a ceiling word near it ("up to", "not more than", "at most", "maximum", ...)
  minimum      the source gives N only after "not less than", "at least", "minimum of": the claim states N without a
               floor word ("at least", "not less than", "minimum", "or more")
  includes     the cited definition "includes" and does not "mean": the claim calls it exhaustive ("only", "solely",
               "exclusively", "limited to")
  deemed       the quote says "shall be deemed" / "deemed to be": the claim states it as plain fact, with none of
               "deemed", "treated as", "regarded as", "taken to be", "considered"

A measure for the training set (grading.Grade.conventions), not yet a serving check: its false refusals are read on
the pilot first (FINETUNE-PLAN §3.5d).
"""
from __future__ import annotations

import re

from nizam.generation import t1

_CEIL_SRC = re.compile(r"\b(?:may\s+extend\s+to|not\s+exceeding|not\s+more\s+than|not\s+to\s+exceed|up\s+to|upto|"
                       r"maximum\s+of)\s*$", re.I)
_FLOOR_SRC = re.compile(r"\b(?:not\s+less\s+than|no\s+less\s+than|at\s+least|minimum\s+of|shall\s+not\s+be\s+less\s+than)"
                        r"\s*$", re.I)
_CEIL_CLAIM = re.compile(r"\b(?:up\s*to|not\s+(?:be\s+)?more\s+than|no\s+more\s+than|not\s+exceed\w*|at\s+most|maximum|"
                         r"may\s+extend|extend\w*\s+to|as\s+much\s+as|a\s+ceiling|cap(?:ped)?|limit\w*\s+(?:of|to)|"
                         r"within|no\s+later\s+than|not\s+later\s+than|before\s+the\s+end\s+of|between)\b", re.I)
_FLOOR_CLAIM = re.compile(r"\b(?:at\s+least|not\s+(?:be\s+)?less\s+than|no\s+less\s+than|minimum|or\s+more|"
                          r"no\s+fewer\s+than|not\s+below|a\s+floor|not\s+later\s+than|no\s+later\s+than|between)\b", re.I)
_EXHAUSTIVE = re.compile(r"\b(?:only|solely|exclusively|limited\s+to|nothing\s+else|no\s+other)\b", re.I)
# a fiction: "shall be deemed to be", "is deemed", "deemed to have" -- not "as deemed appropriate" (a judgment) nor
# "Nothing ... shall be deemed to affect" (a saving clause, rightly stated "does not affect")
_DEEMED_SRC = re.compile(r"\b(?:shall|is|are|be|been|was|were)\s+(?:be\s+)?deemed\b|\bdeemed\s+to\s+(?:be|have)\b",
                         re.I)
_SAVING = re.compile(r"\bnothing\b[^.;]{0,120}?\bdeemed\b", re.I)
_DEEMED_CLAIM = re.compile(r"\b(?:deemed|treated\s+as|regarded\s+as|taken\s+to\s+be|considered|counts?\s+as|"
                           r"as\s+if|fiction)\b", re.I)


# D-269 (qwen4cmp tq-00019): "three times the amount" is a multiplier, not a bare three: without its own unit it matched
# "three years" in the same provision, and a floor of years was reported as a ceiling of times
_TIMES = re.compile(r"\s*times\b", re.I)


def _unit_of(text: str, s: int, e: int) -> str | None:
    return "times" if _TIMES.match(text[e:e + 12]) else t1._unit(text, s, e)


def numbers(text: str) -> list[tuple[int, int, float, str | None]]:
    """(start, end, value, unit) of every number a text states, in digits or words (t1's readers)"""
    out = []
    for m in t1._DIGITS.finditer(text):
        out.append((m.start(), m.end(), float(m.group(1).replace(",", "")), _unit_of(text, *m.span())))
    for m in t1._WORDNUM.finditer(text):
        for a, b in t1._numbers_in_run(m.group(0)):
            v = t1._words_value(m.group(0)[a:b])
            if v is not None:
                s, e = m.start() + a, m.start() + b
                out.append((s, e, float(v), _unit_of(text, s, e)))
    return out


# D-269 (qwen4cmp smoke-02, smoke-06): "is not limited to money; it includes ..." says the definition is NOT exhaustive,
# and an "only" in another sentence than the definition's word ("only clause (a) or (b) applies. X includes ...") is
# not about the definition. A claim calls an inclusive definition exhaustive only with an un-negated exhaustive word in
# the same sentence as "includes", "defined" or "means".
_NEGATED = re.compile(r"(?:\bnot|n't|\bnor|\bnever)\s+(?:be\s+|merely\s+|just\s+)?$", re.I)
_SENTENCE = re.compile(r"(?<=[.;])\s+")


def _calls_exhaustive(text: str) -> bool:
    for sent in _SENTENCE.split(text):
        if not re.search(r"\b(?:includ|defin|mean)\w*", sent, re.I):
            continue
        if any(not _NEGATED.search(sent[max(0, m.start() - 16):m.start()]) for m in _EXHAUSTIVE.finditer(sent)):
            return True
    return False


def _bounded(source: str, which: re.Pattern) -> set[tuple[float, str | None]]:
    """values the source states ONLY behind a ceiling (or floor) phrase: a value it also states plainly is not one"""
    behind, plain = set(), set()
    for s, e, v, u in numbers(source):
        (behind if which.search(source[max(0, s - 40):s]) else plain).add((v, u))
    return {q for q in behind if q not in plain}


# D-236 (legalcmp smoke-06, pilot3 tq-00901 and tq-00597): a number joined to its unit and followed by a word for the
# rule ITSELF names that rule ("the twenty-five-year imprisonment option does not apply", "the six-month period"), it
# does not state the term. "faces a ten-year sentence" still states one: "sentence" is not such a word.
_NAMES_THE_RULE = re.compile(r"^-?\s*(?:year|month|week|day)s?\b(?:\s+\w+){0,2}?\s+(?:option|period|limit|rule|"
                             r"provision|alternative|ceiling|cap|bar|requirement|condition)\b", re.I)


def _names_the_rule(text: str, e: int) -> bool:
    return bool(_NAMES_THE_RULE.match(text[e:e + 50]))


def _near(text: str, s: int, e: int, rx: re.Pattern) -> bool:
    return bool(rx.search(text[max(0, s - 45):s]) or rx.search(text[e:e + 30]))


def claim_violations(text: str, sources: list[str], quotes: list[str]) -> list[str]:
    """the conventions one claim breaks against the items it cites"""
    src = "\n".join(sources)
    found = []
    ceil, floor = _bounded(src, _CEIL_SRC), _bounded(src, _FLOOR_SRC)
    for s, e, v, u in numbers(text):
        if (v == 1.0 and u is None) or _names_the_rule(text, e):
            continue
        if any(v == cv and (u is None or cu is None or u == cu) for cv, cu in ceil) and not _near(text, s, e, _CEIL_CLAIM):
            found.append(f"ceiling: {text[s:e]} stated as fixed")
        if any(v == fv and (u is None or fu is None or u == fu) for fv, fu in floor) \
                and not _near(text, s, e, _FLOOR_CLAIM):
            found.append(f"minimum: {text[s:e]} stated without its floor")
    if re.search(r"\bincludes?\b", src, re.I) and not re.search(r"\bmeans\b", src, re.I) and _calls_exhaustive(text):
        found.append("includes: an inclusive definition called exhaustive")
    if any(_DEEMED_SRC.search(q or "") and not _SAVING.search(q or "") for q in quotes) \
            and not _DEEMED_CLAIM.search(text):
        found.append("deemed: a legal fiction stated as fact")
    return sorted(set(found))


def violations(draft, packet) -> list[tuple[str, str]]:
    """(claim_id, what) for every claim of a Draft"""
    out = []
    for b in draft.blocks:
        for c in b.claims:
            if b.kind == "coverage_limit" or not c.support:
                continue
            sources = [packet.item(s.handle).text for s in c.support]
            quotes = [s.quote for s in c.support if s.quote]
            out += [(c.claim_id, v) for v in claim_violations(c.text, sources, quotes)]
    return out
