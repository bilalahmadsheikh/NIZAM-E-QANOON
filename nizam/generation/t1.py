"""T1 (docs/05 §7; D-193): deterministic checks of each rendered claim against the words of the items it cites.

  quantities   every number, duration, amount or fraction a claim states appears in a cited item's text, in digits or
               in words ("three years" = "3 years"), with the same unit; amendment footnotes are not sources (they print
               the values a law replaced)
  modality     a claim of duty (shall, must, is required to) needs a duty in its source; a claim of permission (may,
               can, is entitled to) needs a permission; a claim of prohibition or any negation needs a negation in its
               source ("shall" never becomes "may", nor "may" "shall")
  place        a claim naming a province or territory cites that place's law, or the packet is scoped to that place

A claim is read against the whole items it cites (D-204): the smoke test showed that reading it against only its
quote rejected faithful claims whose "may" or "twenty-five years" sat in the provision's stem. A failure rejects the
claim with a deterministic reason (`T1_QUANTITY`, `T1_MODALITY`, `T1_NEGATION`, `T1_PLACE`).
T1 proves only what words can prove: whether the claim is SUPPORTED is T2's (multilingual NLI) and T3's. Quotation
offsets and identity, version and date are proved by the renderer (D-192) and T0 forbids dates in the text.
"""
from __future__ import annotations

import re
from dataclasses import replace

from nizam.generation.packet import EvidencePacket
from nizam.generation.render import RenderedDraft
from nizam.retrieval.aliases import holds_lay_words, lay_words
from nizam.shared import premises

_ONES = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen "
                                    "fourteen fifteen sixteen seventeen eighteen nineteen".split())}
_TENS = {w: 10 * (i + 2) for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split())}
_SCALES = {"hundred": 100, "thousand": 1_000, "lakh": 100_000, "lakhs": 100_000, "lac": 100_000, "lacs": 100_000,
           "million": 1_000_000, "crore": 10_000_000, "crores": 10_000_000}
_FRACTIONS = {"half": 0.5, "one-half": 0.5, "one half": 0.5, "one-third": 1 / 3, "one third": 1 / 3,
              "two-thirds": 2 / 3, "two thirds": 2 / 3, "one-fourth": 0.25, "one fourth": 0.25, "quarter": 0.25,
              "one-quarter": 0.25, "three-fourths": 0.75, "three fourths": 0.75, "one-fifth": 0.2, "one fifth": 0.2,
              "one-sixth": 1 / 6, "one sixth": 1 / 6, "one-eighth": 0.125, "one eighth": 0.125}
_UNITS = [("year", r"years?"), ("month", r"months?"), ("week", r"weeks?"), ("day", r"days?"), ("hour", r"hours?"),
          ("money", r"rupees?|rs\.?|pkr"), ("percent", r"per\s?cent|percent|%")]
_UNIT_AFTER = re.compile(r"^\W{0,3}(?:(?:of|thousand|hundred|lakh|lakhs|crore|crores|calendar|clear|working|"
                         r"either description|rigorous|simple)\s+){0,2}(" + "|".join(p for _, p in _UNITS) + r")(?![a-z])",
                         re.I)
_UNIT_BEFORE = re.compile(r"\b(rs\.?|pkr|rupees)\s*$", re.I)
_NUMWORD = r"(?:" + "|".join(sorted(list(_ONES) + list(_TENS) + list(_SCALES), key=len, reverse=True)) + r")"
_WORDNUM = re.compile(rf"\b{_NUMWORD}(?:[\s-]+(?:and\s+)?{_NUMWORD})*\b", re.I)
_DIGITS = re.compile(r"(?<![\w.])(\d{1,3}(?:,\d{2,3})+|\d+(?:\.\d+)?)(?![\w])")
_FRACTION = re.compile(r"\b(" + "|".join(re.escape(f) for f in sorted(_FRACTIONS, key=len, reverse=True)) + r")\b",
                       re.I)
# D-234 (pilot3: "two- thirds" broken at a line's hyphen, "two third" in the singular): a fraction with its numerator
# in words, any spacing or hyphen between, either number of the denominator. A bare "third" or "fourth" ("a third
# party", "the Fourth Schedule") is an ordinal, never a fraction; only "half" and "quarter" stand alone (_FRACTIONS).
_DENOMINATORS = {"half": 2, "halves": 2, "third": 3, "thirds": 3, "fourth": 4, "fourths": 4, "quarter": 4,
                 "quarters": 4, "fifth": 5, "fifths": 5, "sixth": 6, "sixths": 6, "eighth": 8, "eighths": 8}
_NUMERATORS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "seven": 7}
_SPELT_FRACTION = re.compile(r"\b(" + "|".join(_NUMERATORS) + r")[\s-]+(" + "|".join(_DENOMINATORS) + r")\b", re.I)


def _words_value(s: str) -> int | None:
    total, cur = 0, 0
    seen = False
    for w in re.split(r"[\s-]+", s.lower()):
        if w == "and" or not w:
            continue
        if w in _ONES:
            cur += _ONES[w]
        elif w in _TENS:
            cur += _TENS[w]
        elif w in _SCALES:
            scale = _SCALES[w]
            if scale == 100:
                cur = (cur or 1) * 100
            else:
                total += (cur or 1) * scale
                cur = 0
        else:
            return None
        seen = True
    return total + cur if seen else None


def _max_scale(words: list[str]) -> int:
    return max((_SCALES[w] for w in words if w in _SCALES), default=1)


def _numbers_in_run(s: str) -> list[tuple[int, int]]:
    """the spans of the separate numbers in one run of number words. D-217: "between ten thousand and one hundred
    thousand rupees" was read as 110,000. An "and" joins only a smaller part ("two thousand and fifty", "one lakh and
    fifty thousand"); when the words after it reach the scale already reached ("... thousand and one hundred
    thousand"), a new number starts. D-424: an "and" joins only after a hundred or more: "within one, two and three
    months" (the tax return's reduced penalties) states two and three, never five."""
    parts = [(m.start(), m.end()) for m in re.finditer(r"\S+", s)]
    spans, start, reached = [], 0, 1
    i = 0
    while i < len(parts):
        w = s[parts[i][0]:parts[i][1]].lower()
        if w == "and" and i + 1 < len(parts):
            nxt = []
            for a, b in parts[i + 1:]:
                t = s[a:b].lower()
                if t == "and":
                    break
                nxt += re.split(r"-", t)
            if _max_scale(nxt) >= reached:
                spans.append((start, parts[i - 1][1]))
                start, reached = parts[i + 1][0], 1
            i += 1
            continue
        reached = max(reached, _max_scale(re.split(r"-", w)))
        i += 1
    spans.append((start, len(s)))
    return spans


def _unit(text: str, start: int, end: int) -> str | None:
    m = _UNIT_AFTER.match(text[end:end + 40])
    if m:
        u = m.group(1).lower()
        for name, pat in _UNITS:
            if re.fullmatch(pat, u, re.I):
                return name
    if _UNIT_BEFORE.search(text[max(0, start - 8):start]):
        return "money"
    return None


def quantities(text: str) -> set[tuple]:
    """{(value, unit or None)} a text states: digits, number words, fractions"""
    out: set[tuple] = set()
    taken: list[tuple[int, int]] = []
    for m in _SPELT_FRACTION.finditer(text):
        n, d = _NUMERATORS[m.group(1).lower()], _DENOMINATORS[m.group(2).lower()]
        if n < d:
            out.add((round(n / d, 4), "fraction"))
            taken.append(m.span())
    for m in _FRACTION.finditer(text):
        if any(a <= m.start() < b for a, b in taken):
            continue
        out.add((round(_FRACTIONS[m.group(1).lower()], 4), "fraction"))
        taken.append(m.span())
    for m in _DIGITS.finditer(text):
        v = float(m.group(1).replace(",", ""))
        out.add((v, _unit(text, *m.span())))
    for m in _WORDNUM.finditer(text):
        if any(a <= m.start() < b for a, b in taken):
            continue
        spans = _numbers_in_run(m.group(0))
        last = _unit(text, m.start() + spans[-1][0], m.start() + spans[-1][1])      # "two and three months": both
        for a, b in spans:
            v = _words_value(m.group(0)[a:b])
            if v is not None:
                out.add((float(v), _unit(text, m.start() + a, m.start() + b) or (last if v < 100 else None)))
    for m in _ORDINAL_COUNT.finditer(text):
        out.add((float(_ORDINALS[m.group(1).lower()]), _unit(text, m.start(1), m.end(1))))
    return out


# D-373 (golden dev S8-C14, both writers): the Exit from Pakistan (Control) Ordinance's record prints "may, within
# fifteenth days of the making of the order, make a representation". An ordinal before a PLURAL unit can only be a
# misprinted count ("fifteenth days" is fifteen days); "the thirtieth day of September" (singular) stays a date and
# states no quantity.
_ORDINALS = {w: i + 1 for i, w in enumerate(
    "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth "
    "fifteenth sixteenth seventeenth eighteenth nineteenth twentieth".split())}
_ORDINALS.update({"thirtieth": 30, "fortieth": 40, "fiftieth": 50, "sixtieth": 60, "ninetieth": 90})
_ORDINAL_COUNT = re.compile(r"\b(" + "|".join(sorted(_ORDINALS, key=len, reverse=True)) + r")\s+(?=(?:days|weeks|"
                            r"months|years)\b)", re.I)


# D-352: the reader's own measures in an Urdu or Roman Urdu question ("کیا تین سال کے لیے زمین کا زبانی پٹہ درست ہے",
# "teen saal ka zabani patta"), read only for the reader-measure allowance in check(), question side only. A number
# word counts only directly before a unit word, so "do" (two / do) and "nau" stand alone as nothing.
_UR_ONES = {"ایک": 1, "دو": 2, "تین": 3, "چار": 4, "پانچ": 5, "چھ": 6, "چھے": 6, "سات": 7, "آٹھ": 8, "نو": 9,
            "دس": 10, "گیارہ": 11, "بارہ": 12, "تیرہ": 13, "چودہ": 14, "پندرہ": 15, "سولہ": 16, "سترہ": 17,
            "اٹھارہ": 18, "انیس": 19, "بیس": 20, "پچیس": 25, "تیس": 30, "چالیس": 40, "پچاس": 50, "ساٹھ": 60,
            "ستر": 70, "اسی": 80, "نوے": 90, "سو": 100,
            "ek": 1, "do": 2, "teen": 3, "tin": 3, "char": 4, "chaar": 4, "panch": 5, "paanch": 5, "chay": 6,
            "chhe": 6, "che": 6, "saat": 7, "aath": 8, "aat": 8, "nau": 9, "das": 10, "gyara": 11, "gyarah": 11,
            "bara": 12, "barah": 12, "tera": 13, "terah": 13, "chauda": 14, "chodah": 14, "pandra": 15,
            "pandrah": 15, "sola": 16, "solah": 16, "satra": 17, "satrah": 17, "athara": 18, "atharah": 18,
            "unees": 19, "unnees": 19, "bees": 20, "pachees": 25, "tees": 30, "chalees": 40, "chalis": 40,
            "pachas": 50, "pachaas": 50, "saath": 60, "sattar": 70, "assi": 80, "nabbe": 90, "sau": 100}
_UR_SCALE = {"ہزار": 1000, "لاکھ": 100000, "کروڑ": 10000000, "hazar": 1000, "hazaar": 1000, "lakh": 100000,
             "lac": 100000, "crore": 10000000, "karor": 10000000}
_UR_UNITS = {"سال": "year", "برس": "year", "مہینے": "month", "مہینہ": "month", "ماہ": "month", "ہفتے": "week",
             "ہفتہ": "week", "دن": "day", "روپے": "money", "روپیہ": "money",
             "saal": "year", "sal": "year", "baras": "year", "mahina": "month", "mahine": "month", "mahinay": "month",
             "maah": "month", "hafta": "week", "haftay": "week", "hafte": "week", "din": "day", "rupay": "money",
             "rupaye": "money", "rupey": "money", "rupees": "money", "rupee": "money"}
_UR_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def _urdu_quantities(text: str) -> set[tuple]:
    """{(value, unit)} an Urdu or Roman Urdu question states as a number directly followed by a unit word"""
    toks = re.findall(r"[\w\u0600-\u06FF]+", (text or "").translate(_UR_DIGITS).lower())
    out: set[tuple] = set()
    for i, t in enumerate(toks):
        unit = _UR_UNITS.get(t)
        if unit is None or i == 0:
            continue
        j, value, scale = i - 1, 0.0, 1.0
        if toks[j] in _UR_SCALE:
            scale, j = _UR_SCALE[toks[j]], j - 1
            if j < 0:
                continue
        w = toks[j]
        n = float(w) if w.isdigit() else _UR_ONES.get(w)
        if n is None:
            continue
        value = n * scale
        out.add((value, unit))
    return out


# D-424: "(6) Where the landlord ..." numbers a sub-section; it states no quantity. It had let "6 days longer, that is 60
# days" through, where the law says fifteen days and sixty
_ENUMERATOR = re.compile(r"\(\s*\d{1,3}(?:-?[A-Z]{1,2})?\s*\)(?!\s*(?:day|week|month|year|hour|rupee))|(?m:^\W*\d{1,3}(?:-?[A-Z]{1,2})?\s*\.(?!\d))|"
                         r"\b(?:sections?|articles?|rules?|clauses?|sub-?sections?|paragraphs?|s\.|ss\.)\s*\(?\d{1,3}", re.I)


def measured_in(q: tuple, src: str) -> bool:
    """a number with a unit ("6 days") that the source states with that unit, or as a number that is not a section's or
    a clause's own label"""
    return _held(q, quantities(_ENUMERATOR.sub(" ", src)))


def _held(q: tuple, source: set[tuple]) -> bool:
    v, u = q
    if u == "fraction":
        return q in source
    return any(sv == v and (u is None or su is None or su == u) for sv, su in source if su != "fraction")


_OBLIGATION = re.compile(r"\b(?:shall|must|is required to|are required to|has to|have to|is bound to|are bound to|"
                         r"is obliged to|obligatory|mandatory)\b(?!\s+not\b)", re.I)
_PERMISSION = re.compile(r"\b(?:may|can|is entitled to|are entitled to|entitled|lawful|is allowed to|are allowed to|"
                         r"empowered|power to)\b(?!\s+not\b)", re.I)
# D-234 (pilot3): what a SOURCE says that grants a power without the word "may". "with power, subject to the provisions
# of this Ordinance, to acquire and hold property" grants the power its claim "has the power to acquire" states; a
# person "who shall be competent to act" may act. Read in the source only: a claim still needs its own permission word.
_PERMISSION_IN_SOURCE = re.compile(r"\b(?:with|has|have|having)\s+(?:the\s+|full\s+|all\s+)?powers?\b|\bcompetent to\b"
                                   # D-349 (golden dev, read claim by claim): "the right ... shall be exercisable only in
                                   # case of", "the Court ... shall have jurisdiction to try a suit", "Nothing in this
                                   # Chapter shall be deemed to prevent a Magistrate from acquitting" each grant what a
                                   # claim's "can be exercised", "can be filed in" and "may acquit" state
                                   r"|\bexercisable\b|(?<!\bnot\s)\b(?:have|has|having)\s+(?:the\s+)?jurisdiction\b"
                                   r"|\bnothing\b[^.;]{0,120}?\bprevent\w*\b[^.;]{0,120}?\bfrom\b",
                                   re.I)
# D-481: "a final order passed by a Rent Tribunal ... including an order in respect of adjustment of ... security" says the
# Tribunal passes such orders, so a claim that it "can pass a final order" on them is read from it. Only that power, in those
# words, is set aside; any other "may" or "can" in the same claim still needs its own source
_ORDER_PASSED_BY = re.compile(r"\b(?:orders?|decrees?|awards?)\s+(?:passed|made)\s+by\s+(?:a|an|the|any|such)\s+(?:\w+\s+){0,3}?"
                              r"(?P<who>Tribunal|Court|Controller|Authority|Magistrate|Commission)\b", re.I)
_CAN_PASS_ORDER = re.compile(r"\b(?P<who>Tribunal|Court|Controller|Authority|Magistrate|Commission)\s+(?:can|may)\s+(?:pass|make)\s+"
                             r"(?:a|an|the|such)?\s*(?:final\s+)?(?:orders?|decrees?|awards?)\b", re.I)


def _without_passed_orders(text: str, src: str) -> str:
    makers = {m["who"].lower() for m in _ORDER_PASSED_BY.finditer(src)}
    return _CAN_PASS_ORDER.sub(lambda m: " " if m["who"].lower() in makers else m[0], text) if makers else text


# D-481: "and the tenant can apply to that Tribunal", in a short answer that cites only what the Tribunal may order. Who may
# apply, and to which body, is stated by a rule claim of the same law that stands beside it
_APPLY_TO = re.compile(r"\b(?:the|a|an|any)\s+(?P<who>\w+)\s+(?:can|may)\s+(?:apply|complain|file\s+an?\s+(?:application|complaint))\s+"
                       r"(?:to|in|before)\s+(?:the|a|an|that|this|such)\s+(?:\w+\s+){0,3}?"
                       r"(?P<body>Tribunal|Court|Controller|Authority|Magistrate|Commission)\b", re.I)


def route_stated(text: str, sources: list[str], others: list[str]) -> bool:
    """every permission left in `text` is that somebody may apply to a body, and one of `others` (texts of standing rule
    claims of the same law) says the same of the same person and body"""
    left = _without_passed_orders(_NO_MAY.sub(" ", text), "\n".join(sources))
    asked = {(m["who"].lower(), m["body"].lower()) for m in _APPLY_TO.finditer(left)}
    said = {(m["who"].lower(), m["body"].lower()) for o in others for m in _APPLY_TO.finditer(o)}
    return bool(asked) and asked <= said and not _PERMISSION.search(_APPLY_TO.sub(" ", left))


# D-349: "no person ... may discriminate" is a prohibition in the words of a permission; it is read by the negation
# check (which needs a negation in the source), never as a permission
_NO_MAY = re.compile(r"\b(?:no|nor|neither)\b(?:(?!\b(?:and|but|while|whereas|however)\b)[^.;]){0,120}?"
                     r"\b(?:may|can)\b", re.I)
# D-349: a permission bounded by "only" ("can stay ... only with the manager's prior written permission") restates a ban
# with its exception ("shall not stay ... without prior permission in writing of the manager")
_BAN_WITH_EXCEPTION = re.compile(
    r"\b(?:shall|may|must)\s+not\b[^.;]{0,200}?\b(?:without|unless|except|other\s+than|save|until|otherwise\s+than)\b|"
    r"\bno\b[^.;]{0,120}?\bshall\b[^.;]{0,200}?\b(?:without|unless|except|other\s+than|save|until|otherwise\s+than)\b",
    re.I)
# D-349: an Article of the Limitation Act's schedule states a period of limitation ("113. For specific performance of a
# contract. Three years ..."): a suit "must be filed within three years" is what the period means (s. 3: a suit
# instituted after it shall be dismissed). Only this duty, only from that Act; the quantity is still checked
_LIMITATION_DUTY = re.compile(r"\b(?:must|shall|has\s+to|have\s+to|is\s+required\s+to|are\s+required\s+to)\s+be\s+"
                              r"(?:filed|brought|instituted|presented|made|preferred|lodged)\s+within\b", re.I)
# D-491: the other side of it: a row for an application "by a defendant, for an order to set aside a decree passed ex parte"
# says who may apply within its period. Only the act of going to court, and only with the time it must be done in
_LIMITATION_RIGHT = re.compile(r"\b(?:may|can)\s+(?:apply|appeal|sue|(?:be\s+)?(?:file[d]?|brought|bring|instituted?|presented?|made|make|"
                               r"preferred|prefer|lodged?))\b(?=[^.;]{0,160}?\bwithin\b)", re.I)
_LIMITATION_ACT = re.compile(r"\blimitation\s+act\b", re.I)
# D-349: the reader's own age, as a claim applies the law to it ("a 17-year-old", "a ten-year-old"); never a value the
# law states
_N = rf"(\d{{1,3}}|{_NUMWORD}(?:[\s-]+{_NUMWORD})?)"
# D-350: also "married at sixteen", "a girl aged sixteen" (golden dev S1-C06: "a marriage at sixteen is a child
# marriage", the question "marry her off at 16"); every other condition below still holds
_PERSONS_AGE = re.compile(rf"\b{_N}[\s-]+years?[\s-]+old\b|\b(?:at|aged)\s+(?:the\s+age\s+of\s+)?{_N}\b(?![\s-]+"
                          rf"(?:days?|weeks?|months?|per\s*cent|percent|rupees|o'?clock|am|pm)\b)", re.I)
# ... and the ages the law states, which the reader's is measured against: "below the age of eighteen years", "of the
# age of five to sixteen years", "not below the age of fourteen", "fourteen years of age". A term of punishment ("two
# years") is not an age (golden test, S10-C17)
_LAW_AGE = re.compile(rf"\b(?:age\s+of|aged|under|below|above|over|not\s+(?:below|less\s+than|more\s+than|above))\s+"
                      rf"(?:the\s+age\s+of\s+)?{_N}(?:\s+(?:to|and)\s+{_N})?|\b{_N}\s+years?\s+of\s+age\b", re.I)


def _ages_in(text: str, rx) -> set:
    out = set()
    for m in rx.finditer(text):
        for g in m.groups():
            if g:
                v = int(g) if g.isdigit() else _words_value(g)
                if v is not None:
                    out.add(float(v))
    return out
# "may extend to" / "may extend up to" is a ceiling on a punishment or a term, not a permission: a claim "the fine may
# extend up to one hundred rupees" from "fine not exceeding one hundred rupees" states the source's ceiling. It is set
# aside before the permission check only when the source states a ceiling.
_CEILING_CLAIM = re.compile(r"\b(?:may|can)\s+(?:extend|go)\s+(?:up\s+)?to\b", re.I)
_CEILING_SOURCE = re.compile(r"\bnot\s+exceeding\b|\bnot\s+more\s+than\b|\bmay\s+extend\s+to\b|\bup\s+to\b|"
                             r"\bmaximum\b|\bnot\s+to\s+exceed\b", re.I)
_NEGATION = re.compile(r"\b(?:not|no|never|nothing|neither|nor|without|cannot|none|prohibit\w*|forbid\w*|bar(?:s|red)?)"
                       r"\b|n't\b", re.I)
# how a statute excludes: a source's "other than legal remuneration" supports a claim's "is not punished if ..."
_EXCLUSION = re.compile(r"\b(?:other than|except|excepting|unless|save|saving|exempt\w*|notwithstanding|otherwise than)\b",
                        re.I)
# D-352 (golden dev S1-C06): the words an interpretation section opens with -- "unless there is anything repugnant in
# the subject or context", "unless the context otherwise requires", "if there is nothing repugnant in the subject or
# context" -- state no rule of law; they only let a definition yield to its context. Read as the source's negation or
# exclusion they let "a marriage at sixteen is a child marriage and is not allowed" stand on two definitions sections
# that say nothing of whether such a marriage is allowed. Set aside, source side only, before the negation and "only"
# tests.
_CONTEXT_FORMULA = re.compile(
    r"\b(?:unless|if|where)\s+(?:there\s+is\s+)?(?:anything|nothing)\s+repugnant\s+in\s+the\s+(?:subject\s+or\s+)?"
    r"context\b"
    r"|\bunless\s+(?:the\s+)?(?:subject\s+or\s+)?context\s+(?:otherwise\s+)?(?:so\s+)?requires?(?:\s+otherwise)?\b"
    # the same claim stood on "the Code of Criminal Procedure, 1898 (No. V of 1898)": "No." is "number" there
    r"|\b(?-i:Nos?)\.\s*(?=(?-i:[IVXLCDM]+|\d+)\b)|\b(?-i:No)\s+(?=(?-i:[IVXLCDM]+|\d+)\s+of\s+\d{4})", re.I)
# D-225 (pilot3: 31 of 52 rejected claims): a coverage_limit claim says what the EVIDENCE does not hold ("the rules
# that prescribe this are not before you"; the policy asks for exactly that, prompt.py). That negation speaks of the
# items, not of the law, so no source states it. Only such a negation is set aside, and only in a coverage_limit
# claim: the clause from the negation to the evidence it names, never across another negation, comma or sentence end
# ("the law does not allow an appeal, and the rules are not before you" keeps its first "not"), or the evidence as the
# subject of the negation ("the items before you do not state ...").
_EVIDENCE = (r"(?:before (?:you|me)|(?:in|among|from|by|within) (?:the |these |any )?(?:\w+ ){0,2}?"
             r"(?:evidence|items?|material|provisions? (?:given|provided|before you)))")
_ABSENT_FROM_EVIDENCE = re.compile(
    r"\b(?:not|no|nothing|none)\b(?:(?!\b(?:not|no|nothing|none)\b)[^.;,]){0,60}?\b" + _EVIDENCE + r"(?!\w)"
    r"|\b(?:the |these )?(?:\w+ ){0,2}?(?:evidence|items?)(?: (?:before (?:you|me)|provided|given))? (?:do|does|did) not\b",
    re.I)
_EVIDENCE_SUBJECT = re.compile(
    r"\b(?:the |these )?(?:\w+ ){0,2}?(?:evidence|items?)(?: (?:before (?:you|me)|provided|given))? (?:do|does|did) not\b",
    re.I)
_PLACES = [("punjab", r"punjab"), ("sindh", r"sindh?"), ("kp", r"khyber[\s-]+pakhtunkhwa|\bkpk?\b|n\.?w\.?f\.?p"),
           ("balochistan", r"balochistan|baluchistan"), ("ict", r"islamabad(?:\s+capital\s+territory)?|\bict\b"),
           ("ajk", r"azad\s+(?:jammu\s+(?:and|&)\s+)?kashmir|\bajk\b"), ("gb", r"gilgit[\s-]*baltistan|\bgb\b")]


# D-306 (training-set audit, a reader's flag): "only if" where the source says "if" turns a sufficient condition into
# the only one. A claim's "only", "solely" or "exclusively" needs an exclusive construction in its sources: the word
# itself, or "unless", "except", "save", "other than", a "no person / no one / none" rule, or "not ... without / until /
# before". "Shall not ... unless" rightly reads as "only if". "Not only ... but also" is not exclusive.
_EXCLUSIVE_CLAIM = re.compile(r"\b(?:only|solely|exclusively)\b", re.I)
_NOT_ONLY = re.compile(r"\bnot\s+only\b", re.I)
_EXCLUSIVE_SOURCE = re.compile(
    r"\b(?:only|solely|exclusively|unless|except|excepting|save|other\s+than|no\s+(?:person|one|other|court|"
    r"suit|appeal|application|order|officer)|none|nobody|nothing\s+(?:in|shall))\b|"
    r"\bnot\b(?:\W+\w+){0,6}?\W+(?:without|until|till|before|unless)\b"
    # D-349: "No direction under clause (i) ... shall be made until the civil servant has been informed" is exclusive
    r"|\bno\b[^.;]{0,120}?\bshall\b[^.;]{0,80}?\b(?:until|till|unless|before|without|except)\b", re.I)
# D-486: "qatl-i-amd involves intention to cause death, while qatl shibh-i-amd involves intent only to cause harm": set beside a
# greater intent, "only" says which intent the offence needs, as its definition does; it limits no right and no rule. Read so only
# where the claim sets two things side by side and the sources define an act by its intent.
_LESSER_INTENT = re.compile(r"\b(intent(?:ion)?|intends|intending|knowledge)\s+only\b|\bonly\s+((?:an?\s+|the\s+)?intent(?:ion)?|intends|intending)\b", re.I)
_SET_BESIDE = re.compile(r"\b(?:while|whereas|whilst|in\s+contrast|but)\b", re.I)
_DEFINED_BY_INTENT = re.compile(r"\bwith\s+(?:the\s+)?intent(?:ion)?\b[^;]{0,400}?\b(?:is\s+said\s+to|means|is\s+called|commits?)\b", re.I | re.S)


def _without_lesser_intent(claim: str, src: str) -> str:
    return _LESSER_INTENT.sub(lambda m: m.group(1) or m.group(2), claim) \
        if _SET_BESIDE.search(claim) and _DEFINED_BY_INTENT.search(src) else claim


_EXTENT = re.compile(r"\b(?:it|this\s+(?:act|ordinance|order|regulation|code|law))\s+(?:shall\s+)?extends?\s+to\b", re.I)
_ONLY_PLACE = re.compile(r"\bonly\s+(?:in|to|within|throughout)\s+(?:the\s+)?((?:[\w'-]+\s*){1,4})", re.I)


def _only_the_extent(claim: str, src: str) -> bool:
    """every "only in/to/within <place>" of the claim names the place an extent clause of the sources extends to: the
    first two words after it stand in that clause ("only in the Islamabad Capital Territory" on "It extends to the
    Islamabad Capital Territory"); "only in the case of ..." names no place the clause holds"""
    clauses = [re.split(r"[.;\n]", src[m.end():m.end() + 160])[0].lower() for m in _EXTENT.finditer(src)]
    found = list(_ONLY_PLACE.finditer(claim))
    if not clauses or not found:
        return False
    for m in found:
        words = [w for w in re.findall(r"[a-z]+", m.group(1).lower()) if w not in ("the", "of", "and")][:2]
        if not words or not any(all(re.search(r"\b" + w + r"\b", c) for w in words) for c in clauses):
            return False
    return True
# D-349: a proviso is a condition the rule holds only under ("provided that the transferee ... has acted in good faith"):
# a claim whose own quote is that proviso may say "only if"
_PROVISO = re.compile(r"\bprovided\s+(?:also\s+)?that\b", re.I)


# D-307 (the author's read of the training set: 7 of 12 sampled were real drops): a claim whose OWN quoted words carry a
# "subject to" qualifier ("subject to sub-section (3)", "subject to such conditions as may be prescribed", "subject to the
# provisions of any other law", "Subject to sections 10 and 13") must keep it: dropped, the rule reads as unqualified.
# Not a qualifier: the boilerplate "subject to the provisions of this Act/Ordinance", "a person subject to this Act" (one
# within its reach), "on any subject to any public servant".
_SUBJECT_TO = re.compile(
    r"\bsubject\s+to\s+(?!the\s+provisions\s+of\s+this\s+(?:act|ordinance|order|code|regulation|law)\b)"
    r"(?!this\s+(?:act|ordinance|order|code)\b)(?!any\s+public\s+servant)"
    r"(?:the\s+(?:other\s+)?provisions?\s+of\s+|such\s+|any\s+|the\s+)?"
    r"(?:sub-?sections?|sections?|clauses?|articles?|rules?|paragraphs?|regulations?|conditions?|restrictions?|limitations?|"
    r"exceptions?|right|rights|approval|prior|previous|other|any\s+other|terms?|orders?|directions?|control|"
    r"the\s+rules|such\s+conditions|payment|sanction)", re.I)
_PERSON_SUBJECT_TO = re.compile(r"\b(?:person|persons|officer|member|members|employee|anyone)\s+subject\s+to\b", re.I)
_KEEPS_QUALIFIER = re.compile(r"\b(?:subject\s+to|except|unless|save|conditions?|other\s+law|provisions?\s+of|"
                              r"restrictions?|limitations?|approval|sanction|right\s+of\s+appeal|right\s+of\s+objection|"
                              r"as\s+may\s+be\s+prescribed|prescribed)\b", re.I)


def dropped_qualifier(claim: str, quotes: list[str]) -> str | None:
    """D-307: the "subject to" qualifier the claim's own quote carries and the claim drops, or None"""
    for q in quotes:
        m = _SUBJECT_TO.search(_PERSON_SUBJECT_TO.sub(" ", q or ""))
        if m and not _KEEPS_QUALIFIER.search(claim):
            return m.group(0)
    return None


# D-316 (the lawyer-style review of assembly-4: 34 of 579 claims unfaithful, 31 real; README rule 97%). Four classes
# the checks let through, each read from the reviewed claims:
#
# 1. POLARITY: the quote prohibits and the claim permits. "No notice of dismissal ... shall be valid or operative"
#    became "A notice ... shall be valid or operative"; T1_NEGATION read only a claim that ADDS a negation. A quote
#    carrying a negation needs a claim that carries one (or "only", an exclusion, a prohibition word). And "no person
#    shall purchase ... otherwise than by a crossed cheque" read as "the purchase must be made otherwise than by ...":
#    a claim pairing a duty with "otherwise than" where its source pairs a prohibition with it reverses the rule.
# a RULE's negation only: "No notice ... shall be valid", "shall not", "may not", "cannot", "is prohibited"; never "No."
# before a number ("Respondent No. 1", "survey No.219"), "whether or not", "not limited to", "not only"
_NEG_IN_QUOTE = re.compile(r"\bno\b(?!\.)(?!\s*\d)[^.;]{1,220}?\s(?:shall|may|can|will|is|are|be)\b|"
                           r"\b(?:shall|may|must|can|will|is|are)\s+not\b(?!\s+(?:only|limited))|\bcannot\b|"
                           r"\bshall\s+in\s+no\b|\bprohibit(?:ed|s)?\b|\bforbid(?:den|s)?\b", re.I)
_NEG_HARMLESS = re.compile(r"\bwhether\s+or\s+not\b|\bnot\s+(?:only|limited\s+to)\b", re.I)
# a negation paired with an exception is a condition ("shall not be confiscated unless it is proved"; "shall not be a
# person other than the relatives"): the claim may state it positively; the condition check reads the exception
_NEG_WITH_EXCEPTION = re.compile(r"\b(?:unless|except|other\s+than|save|otherwise\s+than|without)\b", re.I)
_KEEPS_NEGATION = re.compile(r"\b(?:no|not|never|nothing|none|neither|nor|cannot|without|prohibit\w*|forbid\w*|bar\w*|"
                             r"only|unless|except|save|other\s+than|otherwise\s+than|invalid|void|inoperative|illegal|"
                             r"unlawful|offence|penal\w*|punish\w*|restrain\w*|precluded|disqualif\w*|ineligible|"
                             r"unavailab\w*|inapplicab\w*|barred|fail\w*|refus\w*|declin\w*|reject\w*|denied|lack\w*|"
                             r"withh[oe]ld\w*|absence|absent)\b|n't\b", re.I)
_DUTY_OTHERWISE = re.compile(r"\b(?:must|shall|is\s+required\s+to|has\s+to)\b[^.;]{0,60}\botherwise\s+than\b", re.I)
_BAN_OTHERWISE = re.compile(r"\bno\s+\w+(?:\s+\w+)?\s+shall\b[\s\S]{0,400}?\botherwise\s+than\b", re.I)


def polarity_reversed(claim: str, quotes: list[str], src: str) -> str | None:
    """D-316: the negation the claim's own quote carries and the claim drops, or a duty read from a ban"""
    if _DUTY_OTHERWISE.search(claim) and _BAN_OTHERWISE.search(src):
        return "otherwise than"
    for q in quotes:
        q = _NEG_HARMLESS.sub(" ", q or "")
        m = _NEG_IN_QUOTE.search(q)
        if m and not _NEG_WITH_EXCEPTION.search(q) and not _KEEPS_NEGATION.search(claim):
            return m.group(0)
    return None


# 2. CONDITION: the sentence the quote comes from carries a condition or exception the claim drops: "unless no person
#    authorized to give such consent be resident in Pakistan", "if known", "otherwise than by ...", "on satisfactory
#    performance", "Provided that ... only if he has not attained the age of superannuation", "save as provided by
#    sub-section (4)", "if he is not required or involved in any other case". 20 of the 31 real problems. Read in the
#    quote's own sentence (and a proviso that opens the next): a claim keeping no condition word drops it.
# D-349: "except" and "save" are words, not the heading "Exception" (PPC s. 494: "Exception __ This section does not
# extend to ...") or "saved"
_CONDITION = re.compile(r"\b(?:unless|except(?![a-z])(?:\s+(?:where|when|in|as|that|for))?|excepting|"
                        r"save(?![a-z])(?:\s+as|\s+where|\s+in)?|"
                        r"if\s+known|otherwise\s+than|only\s+if|only\s+where|only\s+when|"
                        r"on\s+satisfactory|if\s+(?:he|she|it|they|the\s+\w+)\s+(?:is|are|has|have|be)\s+not\b|"
                        r"should\s+(?:the\s+)?\w+\s+consider|in\s+the\s+case\s+of\s+an?\s+\w+\s+other\s+than|"
                        r"other\s+than\s+an?\b)", re.I)
_KEEPS_CONDITION = re.compile(r"\b(?:unless|except\w*|save|provided|if|only|where|when|whenever|condition\w*|subject\s+to|"
                              r"otherwise\s+than|other\s+than|limited|limit\w*|exception|proviso|so\s+long\s+as|until|"
                              r"provided\s+that|as\s+long\s+as|in\s+the\s+case\s+of|on\s+satisfactory|consider\w*)\b", re.I)
# a clause ends at a full stop, semicolon or colon before a new clause (a capital, a digit, an opening bracket or quote
# mark), and before "Explanation", "Exception" or "Provided": a definition list's opening "unless the context otherwise
# requires" is not part of each definition, and a proviso is read as its own clause
_SENTENCE_END = re.compile(r"(?<!\bs)(?<!\bNo)(?<!\bno)(?<!\bArt)(?<!\bsub)(?<!\bcl)[.;:—–](?=\s*(?:[(\[“\"‘'‟]|[A-Z\d]|$))|"
                           r"(?=\b(?:Explanation|Exception|Provided)\b)")
_NEAR = 220                 # a condition counts within this many characters of the quote, in its clause


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"\d+\[|\]", "", s or "")).strip()


def quote_sentence(quote: str, source: str) -> str | None:
    """the sentence of SOURCE that holds QUOTE (footnote markers and spacing ignored), with a proviso that opens the next
    sentence; None when the quote is not found"""
    s, q = _norm(source), _norm(quote)
    i = s.find(q) if q else -1
    if i < 0:
        return None
    starts = [m.end() for m in _SENTENCE_END.finditer(s, 0, i) if m.end() <= i]
    a = max(starts[-1] if starts else 0, i - _NEAR)
    # D-349: a quote that ends with its sentence's own stop ends the sentence there; searching after it read the next
    # sentence's "except" (Art. 10(3), "... providing for preventive detention.", then 10(4) "... except to deal with")
    m = _SENTENCE_END.search(s, i + len(q) - (1 if q[-1:] in ".;:" else 0))
    b = max(min(m.start() if m else len(s), i + len(q) + _NEAR), i + len(q))       # the quote is always whole in it
    return s[a:b]


_STOP = frozenset("the a an of to in on for by or and any such his her its their be is are was were has have had shall "
                  "may this that which who whom with as at from under said same other than been being not no".split())


def _content(s: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]{4,}", s.lower()) if w not in _STOP}


def condition_kept(claim: str, marker: str, clause: str) -> bool:
    """the claim keeps a condition when it carries its marker ('unless', 'otherwise than', 'if known') or at least half
    of the condition's own content words ('resident', 'pakistan'): a claim's unrelated 'if' or 'where' does not keep it"""
    if re.search(r"\b" + re.escape(marker.split()[0]) + r"\b", claim, re.I):
        return True
    # D-349: "a licence can generally be taken back, subject to certain exceptions" keeps "unless" by naming it
    if re.match(r"(?:unless|except|save)", marker, re.I) and re.search(r"\bexceptions?\b", claim, re.I):
        return True
    words = _content(clause) - _content(marker)
    return bool(words) and len(words & _content(claim)) * 2 >= len(words)


# D-349: "Save as otherwise provided in this Chapter" is boilerplate, as D-307 found "subject to the provisions of this
# Act" is; and "except as follows" introduces the list the quote is part of, so the quote is that exception itself
_BOILERPLATE_CONDITION = re.compile(r"(?:save|except)\s+as\s+(?:otherwise\s+)?(?:expressly\s+)?provided\s+(?:in|by)\s+"
                                    r"this\s+(?:chapter|act|ordinance|part|code|order|regulation)\s*(?:$|\))", re.I)        # "this section": its own sub-sections
_LEAD_IN = re.compile(r"except\s+(?:as\s+follows|in\s+the\s+following\s+cases?)\W*$", re.I)
# D-373 (golden dev, the failures of A1 and B1 read against their sources):
# (a) S2-P04: "Provided that he shall not be asked ... unless__ (i) ...; or (ii) he has personally ... asked questions
#     of any witness for the prosecution ...": the quote is one of the exceptions the "unless" opens, and the claim
#     states it as an exception ("the protection ... does not apply if the accused has asked ..."). A claim that
#     restates such a quote as the rule itself ("shall not be asked ... if he has asked") states no exception and is
#     still refused.
# (b) S7-P07: Guardians and Wards Act s. 26: "A guardian ..., unless he is the Collector ..., shall not ... remove the
#     ward ... except for such purposes as may be prescribed". A claim whose quote IS an exception ("unless he is the
#     Collector ...") and states it as one is about that exception, not the rule: the rule's other conditions are the
#     rule's claim to keep.
# (c) S4-U04: Sindh Shops Act s. 19(2): "No temporary employee ... shall be entitled to any notice ... if his services
#     are terminated, but the services of a temporary employee shall not be terminated as a punishment unless he has
#     been given an opportunity ...". After ", but" a new subject and its own verb open another clause, and its
#     condition qualifies that clause, not the quoted one.
_STATES_EXCEPTION = re.compile(r"\b(?:unless|except\w*|save\s+(?:where|when|if|in|as|for)|(?:does|do|shall|will)\s+"
                               r"not\s+apply|not\s+applicable|no\s+longer\s+appl\w+|ceases?\s+to\s+apply)\b", re.I)
_OPENS_LIST = re.compile(r"\s*(?:_{2,}|[—–:-]|\((?:[a-z]{1,2}|[ivxlc]{1,6}|\d{1,3})\))", re.I)
_QUOTE_IS_EXCEPTION = re.compile(r"^\W*(?:unless|except(?![a-z])|excepting|save(?![a-z])|other\s+than|otherwise\s+than)",
                                 re.I)
_NEW_CLAUSE = re.compile(r"[,;]?\s*\bbut\s+(?:the|a|an|any|no|such|his|her|its|their|he|she|it|they|every)\b[^,;:]{0,100}?"
                         r"\b(?:shall|may|must|will|is|are|can)\b"
                         # D-384 (S6-R07): QSO Art. 161, "... nor shall the judge ask any question which it would be
                         # improper ... under Article 143 or 144; nor shall he dispense with primary evidence of any
                         # document, except in the cases hereinbefore excepted": after a semicolon, "nor" and its own
                         # verb open another clause, and that clause's "except" is its own
                         r"|;\s*nor\s+(?:shall|may|will|can|is|are|does|do|must)\b", re.I)


def _blank(m: re.Match) -> str:
    return " " * len(m.group(0))


# D-384 (golden dev S5-P09, S10-C20): a "must" that restates a condition the law sets, not a duty it imposes.
# TPA s. 41: "the transfer shall not be voidable ...: provided that the transferee, after taking reasonable care to
# ascertain that the transferor had power to make the transfer, has acted in good faith" -> "the transferee must have
# taken reasonable care ... and must have acted in good faith". GB Sound Systems Act s. 4(2): "a person may use ...
# (b) external sound system at a public place ... with the prior permission of the Government ... and the use of such
# sound system is in accord with the conditions mentioned in such permission" -> "may be used ... and the use must be
# in accord with the conditions in that permission". Only "must" (never "shall", "is required to"); only when at least
# two thirds of the words the "must" governs stand in the quoted text after a condition's opening ("provided that",
# "if", "where", or "and the use ... is" beside a permission the claim itself states), with no modal between, so
# "if the tenant defaults, the landlord may evict the tenant" never licenses "the landlord must evict the tenant"
_MUST_CLAUSE = re.compile(r"\bmust\s+([^,;.]+)", re.I)
_CONDITION_OPENS = re.compile(r"\bprovided\s+(?:also\s+)?that\b|\bif\b|\bwhere\b|\bon\s+condition\s+that\b|"
                              r"\bso\s+long\s+as\b", re.I)
_STATE_OPENS = re.compile(r"\band\s+(?:the|such|its|his|her|their)\s+[^,;:]{0,60}?\b(?:is|are|has|have)\b", re.I)
_MODAL = re.compile(r"\b(?:may|shall|can|must|will|should)\b", re.I)


def _conditions_as_must(text: str, quotes: tuple, src: str) -> str:
    """TEXT with each "must" clause that restates a condition of its quoted law blanked (D-384)"""
    s = _norm(src)

    def restates(m: re.Match) -> bool:
        words = _content(m.group(1))
        if len(words) < 2:
            return False
        permits = bool(_PERMISSION.search(text[:m.start()]))
        for q in quotes:
            nq = _norm(q or "")
            i = s.find(nq) if nq else -1
            if i < 0:
                continue
            region = s[max(0, i - _NEAR):i + len(nq)]
            opens = list(_CONDITION_OPENS.finditer(region)) + (list(_STATE_OPENS.finditer(region)) if permits else [])
            for o in opens:
                if o.end() < len(region) - len(nq) - _NEAR // 2:      # an opening well before the quote is another's
                    continue
                tail = region[o.end():]
                cut = _MODAL.search(tail)
                tail = tail[:cut.start()] if cut else tail
                if len(words & _content(tail)) * 3 >= len(words) * 2:
                    return True
        return False

    return _MUST_CLAUSE.sub(lambda m: " " * len(m.group(0)) if restates(m) else m.group(0), text)


def _only_marker(quote: str, marker: str) -> bool:
    return len(_content(quote) - _content(marker)) < 2


_EXCEPTED_IF = re.compile(r"\b(?:not|no|never|cannot|free\s+from|escapes?)\b[^.;]{0,80}?\b(?:if|when|where)\b", re.I)


def condition_disclosed(marker: str, sources: list[str], others: list[tuple[str, list[str]]]) -> bool:
    """D-384 (golden dev S6-P01): a condition one claim leaves out is disclosed when another claim of the same answer
    states it: that claim carries the condition's marker and quotes the words the marker opens, found in the same
    source after the marker and within its clause. CrPC s. 164(3), "A Magistrate shall, before recording any such
    confession, explain ... and no Magistrate shall record any such confession unless, upon questioning the person
    making it, he has reason to believe that it was made voluntarily": the explain-duty's claim need not restate the
    "unless" its neighbour states word for word ("shall not record a confession unless ... made voluntarily"). Another
    claim that merely says "unless" without quoting the condition's words discloses nothing"""
    head = marker.split()[0]
    for text, quotes in others:
        # D-460: "unless he can establish ... that he had made arrangements with his bank" (PPC s. 489-F) told as "is not
        # liable if he can prove that he had made arrangements with his bank" states the same exception
        if not (re.search(r"\b" + re.escape(head) + r"\b", text, re.I)
                or (head.lower() in ("unless", "except", "save") and _EXCEPTED_IF.search(text))):
            continue
        for src in sources:
            s = _norm(src)
            for m in re.finditer(r"\b" + re.escape(marker) + r"\b", s, re.I):
                # the condition's own clause, with its marker: D-472, a quote may open on the "unless" itself
                after = re.split(r";|\.(?=\s|$)", s[m.start():m.end() + _NEAR])[0]
                if any(_norm(q).rstrip(" .;,") in after and not _only_marker(_norm(q), marker) for q in quotes if _norm(q)):
                    return True
    return False


# D-448: "no such officer shall search ... except, (a) ... with the prior permission in writing of a Sessions Judge; and
# (b) ... of the High Court" (CrPC s. 165) said as "may not search ... without prior written permission from a Sessions
# Judge or the High Court". A ban with "without P" keeps the ban's "except with P" when P is what the exception opens on
_BANNED_WITHOUT = re.compile(r"\b(?:not|no|never|cannot|can't|neither|nor)\b[^.;]{0,200}?\bwithout\s+([^.;]{4,160})", re.I)
_EXCEPTION_REACH = 700


def _without_what_it_excepts(claim: str, marker: str, after: str) -> bool:
    m = _BANNED_WITHOUT.search(claim)
    if not m or not re.match(r"except|unless|save", marker, re.I):
        return False
    said = {w[:4] for w in _content(m.group(1)) - {"from", "first"}}
    # the exception's own words end where the rule's verb begins: "unless he is the Collector ..., shall not, without the
    # leave of the Court, remove the ward" (Guardians and Wards Act s. 26) excepts the Collector, not the Court's leave
    verb = _MODAL.search(after)
    held = {w[:4] for w in _content(after[:verb.start()] if verb else after)}
    return len(said) >= 2 and len(said & held) * 4 >= len(said) * 3


_POINTS_TO_SUBSECTIONS = re.compile(r"\bsubject\s+to\s+(?:the\s+provisions?\s+of\s+)?sub-?\s?sections?\s*"
                                    r"((?:\(\s*\d{1,2}[A-Z]?\s*\)(?:\s*(?:,|and|or)\s*)*)+)", re.I)
_SUBSECTION_OPENS = re.compile(r"(?m)^\W*\(\s*(\d{1,2}[A-Z]?)\s*\)")


def qualifier_disclosed(quotes: list[str], sources: list[str], others: list[tuple[str, list[str]]]) -> bool:
    """D-448: "shall, subject to the provisions of sub-section (3), be entitled ... to the same share as a son" (Hindu
    Women's Rights to Property Act, s. 3), beside a claim that states sub-section (3) itself ("a limited interest known
    as a Hindu woman's estate"): the reader is told what the share is subject to. Every sub-section a quote points to
    must be quoted by another standing claim of the same section; a pointer to another section is never read here"""
    asked = 0
    for q in quotes:
        if not dropped_qualifier("", [q]):
            continue
        m = _POINTS_TO_SUBSECTIONS.search(q)
        src = next((s for s in sources if _norm(q) in _norm(s)), None)
        if not m or src is None:
            return False
        asked += 1
        opens = [(x.group(1), x.start()) for x in _SUBSECTION_OPENS.finditer(src)]
        body = {n: _norm(src[at:opens[k + 1][1] if k + 1 < len(opens) else len(src)]) for k, (n, at) in enumerate(opens)}
        for n in re.findall(r"\d{1,2}[A-Z]?", m.group(1)):
            if not any(_norm(o) and _norm(o) in body.get(n, "") for _t, qs in others for o in qs):
                return False
    return asked > 0


def dropped_condition(claim: str, quotes: list[str], sources: list[str]) -> str | None:
    """D-316: a condition or exception in the quote's own clause, near it, that the claim does not keep, or None.
    Every condition there is read: keeping one ('except where livestock') does not keep another ('save as provided by
    sub-section (4)')"""
    states_exception = bool(_STATES_EXCEPTION.search(claim))
    for q in quotes:
        if states_exception and _QUOTE_IS_EXCEPTION.match(q or ""):       # D-373 (b)
            continue
        for src in sources:
            sent = quote_sentence(q, src)
            if sent is None:
                continue
            nq = _norm(q)
            j = sent.find(nq)
            outside = sent[:j] + " " * len(nq) + sent[j + len(nq):] if j >= 0 else sent
            # D-373 (S3-C05): a definitions section's opening ("In this Act, unless there is anything repugnant in the
            # subject or context") is no condition of a definition, as D-352 found it is no negation
            outside = _CONTEXT_FORMULA.sub(_blank, outside)
            for m in _CONDITION.finditer(outside):
                clause = re.split(r"[,;:]", outside[m.start():m.start() + 160])[0]
                if _BOILERPLATE_CONDITION.match(clause) or (j >= 0 and m.start() < j and _LEAD_IN.match(clause)):
                    continue
                if j >= 0 and m.start() < j and states_exception and _OPENS_LIST.match(outside, m.end()):   # (a)
                    continue
                if j >= 0 and m.start() >= j + len(nq) and _NEW_CLAUSE.search(outside, j + len(nq), m.start()):  # (c)
                    continue
                if condition_kept(claim, m.group(0), clause):
                    continue
                at = _norm(src).find(sent)
                if at >= 0 and _without_what_it_excepts(claim, m.group(0),
                                                        _norm(src)[at + m.end():at + m.end() + _EXCEPTION_REACH]):
                    continue
                return m.group(0)
            break
    return None


# 3. ATTRIBUTION: a party's argument, prayer or allegation reported as what the court observed, found or directed
#    ("learned counsel for the respondents argues that civil court was having no jurisdiction" became "the court
#    observed that the civil court had no jurisdiction"; a petitioner's prayer became the court's direction). Read in the
#    judgment paragraph before the quote: a party speaking there, and a claim giving the words to the court.
_PARTY_SPEAKS = re.compile(r"\b(?:learned\s+counsel|counsel\s+for|argue[sd]?|arguments?|contend\w*|submi(?:t|ts|tted|ssions?)|"
                           r"prayed|prayer|pray(?:s|ing)?|grievance|alleg\w*|averr\w*|it\s+is\s+the\s+case\s+of|"
                           r"(?:petitioner|appellant|respondent|plaintiff|defendant|complainant)s?\s+(?:has|have|had)\s+"
                           r"(?:stated|claimed|asserted|urged)|urged|maintained\s+that|stance\s+of)\b", re.I)
_COURT_SAYS = re.compile(r"\b(?:the\s+)?court\s+(?:observed|held|found|directed|ordered|noted|stated|reasoned|ruled|"
                         r"concluded|declared|said|explained|considered|decided|recorded)\b|\bcourt's\s+(?:view|finding|"
                         r"observation|direction)|\b(?:the\s+)?(?:bench|judge|high\s+court)\s+(?:observed|held|found|"
                         r"directed|ordered)\b", re.I)
_CLAIM_GIVES_PARTY = re.compile(r"\b(?:argu\w*|contend\w*|submi\w*|pray\w*|alleg\w*|claim\w*|sought|asked|urged|challeng\w*|"
                                r"grievance|counsel)\b", re.I)


_ABSENCE = re.compile(r"\b(?:in\s+(?:the\s+)?absence\s+of|failing|where\s+there\s+is\s+no|if\s+there\s+is\s+no)\s+"
                      r"(?P<what>[^,;:.]{3,80}?)\s*,?\s*$", re.I)
_SAYS_ABSENCE = re.compile(r"\b(?:absence|absent|without|failing|(?:if|where|when)\s+(?:there\s+(?:is|was)\s+)?no|"
                           r"(?:is|was|are|were|has|have|had)\s+(?:not|no|never)\s+(?:been\s+)?(?:\w+\s+)?"
                           r"(?:agree|fix|made|given|specif)\w*|never\s+\w+)\b", re.I)


def _reader_says_absence(question: str, what: str) -> bool:
    """the reader says the ground is absent for them ("We never agreed a payment day", for "such agreement")"""
    ground = {w.lower()[:5] for w in re.findall(r"[A-Za-z]{5,}", what)} - {"where", "there", "their", "which"}
    return any(_SAYS_ABSENCE.search(s) and ground & {w.lower()[:5] for w in re.findall(r"[A-Za-z]{5,}", s)}
               for s in re.split(r"(?<=[.;?!])\s+", question or ""))


def dropped_alternative(claim: str, quotes: list[str], sources: list[str], question: str = "") -> str | None:
    """t1/6 (D-423): the law gives two rules, the second only "in the absence of" the first's ground ("within fifteen days
    after the expiry of the period fixed by mutual agreement, or in the absence of such agreement, within the sixty
    days"), and the claim quotes the second from after those words and does not say when it applies. It told a tenant with
    an agreed date that the landlord must wait sixty days. A stated alternative is wrong, not merely incomplete: another
    claim that quotes the whole rule does not cure it, so this is no T1_CONDITION (D-384)"""
    for q in quotes:
        for src in sources:
            sent = quote_sentence(q, src)
            if sent is None:
                continue
            m = _ABSENCE.search(sent[:max(0, sent.find(_norm(q)))])
            if m and not _SAYS_ABSENCE.search(claim) and not _reader_says_absence(question, m.group("what")):
                return " ".join(m.group(0).split())
            break
    return None


_NOT_REACHED = re.compile(
    r"\bnot\s+yet\b|\bcannot\s+yet\b|\b(?:still|are|is|you're)\s+(?:still\s+)?(?:inside|within|under|below|short\s+of|"
    r"less\s+than|fewer\s+than)\b|\b(?:has|have)(?:\s+not|n't)\s+(?:yet\s+)?(?:passed|expired|ended|lapsed|run\s+out)\b"
    r"|\b(?:is|are)(?:\s+not|n't)\s+(?:yet\s+)?(?:up|over|past|enough|beyond)\b", re.I)
_REACHED = re.compile(
    r"\b(?:has|have)\s+(?:already\s+|now\s+)?(?:passed|expired|ended|lapsed|run\s+out)\b"
    r"|\b(?:is|are|you're)\s+(?:already\s+|now\s+)?(?:past|over|beyond|outside|more\s+than|longer\s+than|above)\b"
    r"|\bexceeds?\b(?<!not exceed)|\btoo\s+late\b", re.I)


def _placed(text: str) -> list[tuple]:
    """[(value, unit, position)] of the whole numbers with a unit a text states, in order"""
    out, taken = [], []
    for m in _DIGITS.finditer(text):
        out.append((float(m.group(1).replace(",", "")), _unit(text, *m.span()), m.start()))
        taken.append(m.span())
    for m in _WORDNUM.finditer(text):
        if any(a <= m.start() < b for a, b in taken):
            continue
        for a, b in _numbers_in_run(m.group(0)):
            v = _words_value(m.group(0)[a:b])
            if v is not None:
                out.append((float(v), _unit(text, m.start() + a, m.start() + b), m.start() + a))
    return sorted((x for x in out if x[1]), key=lambda x: x[2])


def measure_misread(text: str, question: str) -> str | None:
    """t1/7 (D-423): the reader's own number set on the wrong side of the law's. "At 16 days late you are still inside the
    15-day grace period" passed every check: both numbers were known, one from the question and one from the law. Where
    one sentence states both, in one unit, and says the law's is reached or not reached, the arithmetic must agree.
    Read against the law's number nearest the reader's; equal numbers are not judged (whether the last day counts is a
    question of law), nor is a sentence that says both ways unless neither can be true"""
    asked = {q for q in quantities(question) | _urdu_quantities(question) if q[1] in ("day", "week", "month", "year", "money")}
    if not asked:
        return None
    for sent in re.split(r"(?<=[.;?!])\s+", text):
        placed = _placed(sent)
        for v, u, at in placed:
            if (v, u) not in asked:
                continue
            laws = [(abs(p - at), w) for w, wu, p in placed if wu == u and (w, wu) not in asked]
            if not laws:
                continue
            short_of, past = bool(_NOT_REACHED.search(sent)), bool(_REACHED.search(_NOT_REACHED.sub(" ", sent)))
            near, values = min(laws)[1], [w for _d, w in laws]
            wrong = (v > max(values) or v < min(values)) and len(values) > 1 if short_of and past else \
                (v > near) if short_of else (v < near) if past else False
            if wrong:
                n = lambda x: int(x) if x == int(x) else x  # noqa: E731
                return f"{n(v)} {u} against {n(near)} {u}"
    return None


def misattributed(claim: str, block_kind: str | None, quotes: list[str], paragraphs: list[str]) -> bool:
    """D-316: True when the quote sits in a party's submission and the claim gives the words to the court"""
    court_voice = bool(_COURT_SAYS.search(claim)) or block_kind in ("interpretation", "holding", "reasoning")
    if not court_voice or _CLAIM_GIVES_PARTY.search(claim):
        return False
    for q in quotes:
        for p in paragraphs:
            s, nq = _norm(p), _norm(q)
            i = s.find(nq) if nq else -1
            if i < 0:
                continue
            before = s[max(0, i - 300):i]
            starts = [m.end() for m in _SENTENCE_END.finditer(before)]
            lead = before[starts[-1]:] if starts else before                 # the quote's own sentence
            if _PARTY_SPEAKS.search(lead) and not re.search(r"\b(?:we|this\s+court)\s+(?:find|hold|are\s+of)", lead, re.I):
                return True
    return False


# 4. LAW NAME: a claim names a law the evidence does not hold ("the Pakistan (Control of Entry) Act", in none of the
#    sources): the prompt's LAWS list is the only names a claim may give a law, now enforced.
_LAW_NAME = re.compile(r"\b((?:[A-Z][\w'’&.-]*|\([^()]{1,60}\))(?:\s+(?:[A-Z][\w'’&.-]*|\([^()]{1,60}\)|"
                       r"of|and|for|the|on|in|to|&)){0,9}\s+(?:Act|Ordinance|Order|Code|Rules|Regulations))\b")
_LAW_GENERIC = re.compile(r"^(?:the|this|that|an?|such|said|any|every|each|same|parent|principal|relevant|later|earlier|"
                          r"other|new|old|amending|repealed|federal|provincial)(?:\s+\w+)?\s+(?:act|ordinance|order|code|"
                          r"rules|regulations)$", re.I)


def _law_key(s: str) -> str:
    s = re.sub(r",?\s*\(?\d{4}\)?.*$", "", s.lower())
    s = re.sub(r"^(?:the\s+)+", "", s)
    return re.sub(r"[^a-z]+", " ", s).strip()


def _copies(packet) -> dict:
    """{unit id: its law and number}, one value for every print of the same unit: the corpus holds the federal and a
    provincial print of many Acts ('Pakistan Penal Code, 1860, s. 489F' and '..., 489-F'), a judgment is linked to one of them
    and the answer may cite the other. Until D-455 a judgment on s.489F was refused beside an answer on s.489-F"""
    out = {}
    for it in packet.items:
        if it.kind != "provision" or not it.unit_id or not it.label:
            continue
        m = re.match(r"(?P<law>.*?\b(?:1[6-9]|20)\d\d)\s*,\s*"
                     r"(?P<unit>Order\s+\w+(?:,\s*Rule\s+[\w-]+)?|(?:s\.|Art\.|r\.|reg\.|Section|Article)?\s*[\w-]+)", it.label)
        if m:
            unit = re.sub(r"^(?:s|art|r|reg|section|article)\.?\s+|[\s-]", "", m.group("unit").lower())
            out[it.unit_id] = (_law_key(m.group("law")), re.search(r"\d{4}$", m.group("law")).group(0), unit)
    return out


def unknown_law_name(claim: str, known: set[str]) -> str | None:
    """D-316: a law the claim names that is not among the packet's laws (by title, ignoring year and 'The'), or None"""
    for m in _LAW_NAME.finditer(claim):
        # a sentence-opening preposition is not part of the name ("Under the Code of Criminal Procedure")
        name = re.sub(r"^(?:(?:Under|In|By|Of|For|As|Per|With|From|To|At|On|Unlike|Like|Whereas|While|Also|And|Both|"
                      r"Section|Sections|Article|Articles|Rule|Rules)\s+)+(?:the\s+)?", "", m.group(1))
        if not name or _LAW_GENERIC.match(name):
            continue
        k = _law_key(name)
        if len(k.split()) < 2:
            continue
        if not any(k in kn or kn in k for kn in known):
            return name
    return None


# D-351 (golden dev under policy/10, read claim by claim): two refusals of faithful claims.
# (a) An amendment marker inside a number the record prints ("one hundred and 1[eighty-three] days", ITO 2001 s. 82)
#     hid the number from the source's quantities, so "183 days" was refused. The source's markers are set aside before
#     its numbers are read: a footnote number of one or two digits glued to "[", and the closing "]". Source side only.
#     D-352: read from the marker-free text alone. D-351 also kept the text as printed, so a footnote number ("7[")
#     still counted as a number the law states: "7 days" stood on a provision whose only 7 was its footnote mark.
_AMENDMENT_MARK = re.compile(r"\b\d{1,2}\[|\]")
# (b) A law's own title is not the claim's assertion: "the Prohibition of Interest on Private Loans Act" was read as a
#     negation ("prohibit"). A title the cited items' labels hold is set aside before the modality, negation and "only"
#     tests; a title they do not hold is T1_LAWNAME's to judge, and stays.
_TITLE_LEAD = re.compile(r"^(?:(?:Under|In|By|Of|For|As|Per|With|From|To|At|On|Unlike|Like|Whereas|While|Also|And|Both|"
                         r"Section|Sections|Article|Articles|Rule|Rules)\s+)+(?:the\s+)?")


def _without_held_titles(text: str, names: str) -> str:
    held = {_law_key(line) for line in names.splitlines() if line.strip()} - {""}
    if not held:
        return text

    def blank(m: re.Match) -> str:
        k = _law_key(_TITLE_LEAD.sub("", m.group(1)))
        return " " if len(k.split()) >= 2 and any(k in h for h in held) else m.group(0)
    return _LAW_NAME.sub(blank, text)


# D-445. Rent law gives a home and a shop different grounds. Asked about a rented house, the writer told the tenant that
# the landlord's son's need is no ground, on a judgment that evicted nobody from a home: it was about a shop, and the
# judgment itself says that for a residential building the son's need is one (Cantonments Rent Restriction Act, 1963)
def other_premises(text: str, items: list, packet) -> str | None:
    """T1_PREMISES (D-445): the reader asks about letting one kind of premises, the claim rests on a judgment about the
    other, and the claim does not say so. A judgment's kind is that of its first paragraph in the packet that names only
    one (its opening states the facts); where none does, nothing is said."""
    asked = premises.asked(packet.question)
    if asked is None:
        return None
    for jid in dict.fromkeys(i.judgment_id for i in items if i.kind == "judgment_paragraph" and i.judgment_id):
        kind = premises.judged(i.text for i in packet.items if i.judgment_id == jid)
        if kind and kind != asked and not (premises.TRADE if kind == "trade" else premises.HOME).search(text):
            return "the judgment is about " + ("a shop or commercial building" if kind == "trade" else "a home")
    return None


# D-493: "extends to causing death in two situations: for defence of the body, when ...; and for defence of property, when ..." counts the
# claim's own list, which the reader can count. Only where a colon follows, and the list parted by semicolons holds that many
_OWN_COUNT = re.compile(r"\b(two|three|four|five|six)(?=\s+(?:(?:main|separate|different|distinct|possible)\s+)?(?:situations?|ways|routes|kinds|types|"
                        r"circumstances|cases|parts|steps|grounds|conditions|things|places)\b[^.:;]{0,60}:\s*([^.]+))", re.I)


def _without_own_count(text: str) -> str:
    number = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6}
    return _OWN_COUNT.sub(lambda m: "the" if len([p for p in m.group(2).split(";") if p.strip()]) == number[m.group(1).lower()] else m.group(0), text)


def check(text: str, sources: list[str], jurisdictions: set[str], territory: str | None,
          block_kind: str | None = None, names: str = "", question: str = "", quotes: tuple = ()) -> str | None:
    """the first T1 reason a claim fails, or None. sources: the cited items' texts; jurisdictions: theirs.
    block_kind: a coverage_limit claim's negation of the evidence is not read as a negation of the law (D-225).
    names: the cited items' record labels and headings. A place the sources' words or names state is theirs to state
    (D-225, pilot3: "the High Court for the Islamabad Capital Territory has its principal seat at Islamabad", from the
    Constitution, was refused as naming ICT; so was the Islamabad Healthcare Regulation Act by its own title)."""
    src = "\n".join(sources)
    full = text
    text = _without_held_titles(text, names)               # D-351 (b): the law's title asserts nothing
    # D-373 (golden dev S3-C08): "... but the evidence provided does not include a law that gives a person a right to
    # sue" in a short answer speaks of the evidence, as a coverage_limit claim does (D-225): the short answer may say
    # that the evidence holds no such law. There only the evidence AS SUBJECT is set aside ("the evidence (before you)
    # does not"), never "not allowed by the provisions given", which states law. A rule or qualification claim states
    # law and keeps D-225's reading: such a negation there is refused
    negated = (_ABSENT_FROM_EVIDENCE.sub(" ", text) if block_kind == "coverage_limit"
               else _EVIDENCE_SUBJECT.sub(" ", text) if block_kind == "short_answer" else text)
    held = quantities(_AMENDMENT_MARK.sub("", src))      # D-351 (a); D-352: a footnote number is no number the law states
    stated = [q for q in quantities(_without_own_count(full)) if q != (1.0, None)]      # "no one", "one of them": English, not a quantity
    # D-349: an age the reader gave ("my son is 10") that the claim applies the law to ("a ten-year-old falls within five
    # to sixteen"): allowed only as "N years old", only when the question states it, and only beside an age the law
    # states, which is what the claim measures it against
    asked_q = quantities(question) | _urdu_quantities(question)
    asked = {v for v, _ in asked_q}
    ages = _ages_in(text, _PERSONS_AGE)
    anchored = bool(_ages_in(src, _LAW_AGE) & {q[0] for q in stated})
    # D-352: the same for any measure the reader gave. "My landlord agreed by word of mouth to lease me his farmland for
    # three years": "an oral lease for three years does not meet that requirement" measures the reader's three years
    # against the law's "a term exceeding one year". Allowed only with the question's own value and unit, and only
    # beside a quantity of that unit the cited law states (S5-C09, S5-U02; until D-352 they stood on a footnote "3[")
    measured = {q[1] for q in stated if q[1] and _held(q, held)}
    labels_out = quantities(_ENUMERATOR.sub(" ", _AMENDMENT_MARK.sub("", src)))      # D-424 (t1/8)
    for q in sorted(stated, key=lambda q: (q[0], q[1] or "")):
        if not _held(q, labels_out if q[1] in ("day", "week", "month", "year", "hour", "money") else held):
            if anchored and q[0] in asked and q[0] in ages and q[1] in ("year", None):
                continue
            if q[1] and q in asked_q and q[1] in measured and q[0] not in ages:      # an age: D-349's rule alone
                continue
            v = int(q[0]) if q[0] == int(q[0]) else q[0]
            return f"T1_QUANTITY: {v}{' ' + q[1] if q[1] else ''} is in no cited text"
    misread = measure_misread(text, question)
    if misread:
        return f"T1_MEASURE: the reader's number is on the other side of the law's ({misread})"
    duty = _LIMITATION_DUTY.sub(" ", text) if _LIMITATION_ACT.search(names) else text
    if _OBLIGATION.search(duty) and not _OBLIGATION.search(src):
        duty = _conditions_as_must(duty, quotes, src)                  # D-384: a condition restated with "must"
    if _OBLIGATION.search(duty) and not _OBLIGATION.search(src):
        return "T1_MODALITY: the claim states a duty its sources do not"
    permitted = _CEILING_CLAIM.sub(" ", text) if _CEILING_SOURCE.search(src) else text
    permitted = _LIMITATION_RIGHT.sub(" ", permitted) if _LIMITATION_ACT.search(names) else permitted      # D-491
    permitted = _without_passed_orders(_NO_MAY.sub(" ", permitted), src)
    bounded = bool(_EXCLUSIVE_CLAIM.search(_NOT_ONLY.sub(" ", text))) and bool(_BAN_WITH_EXCEPTION.search(src))
    if _PERMISSION.search(permitted) and not (_PERMISSION.search(src) or _PERMISSION_IN_SOURCE.search(src) or bounded):
        return "T1_MODALITY: the claim states a permission its sources do not"
    rule_src = _CONTEXT_FORMULA.sub(" ", src)                # D-352: a definitions section's opening states no rule
    if _NEGATION.search(negated) and not (_NEGATION.search(rule_src) or _EXCLUSION.search(rule_src)):
        return "T1_NEGATION: the claim negates what its sources do not"
    # D-373 (golden dev S9-R01): "The prohibition applies only in the Islamabad Capital Territory", on "It extends to
    # the Islamabad Capital Territory": an extent clause states the whole of the law's reach, so "only in/to/within"
    # that place is the clause's own limit. Any other "only" still needs its own source
    extent = _only_the_extent(text, rule_src)
    if _EXCLUSIVE_CLAIM.search(_NOT_ONLY.sub(" ", _without_lesser_intent(text, rule_src))) and not _EXCLUSIVE_SOURCE.search(rule_src) \
            and not any(_PROVISO.search(q or "") for q in quotes) and not extent:
        return "T1_EXCLUSIVE: the claim says only/solely/exclusively where its sources state no such limit"
    for code, pat in _PLACES:
        # D-349: Islamabad's law is federal law (the corpus tags ICT's own Acts "fed"): naming Islamabad on federal
        # sources is within them
        if code == "ict" and "fed" in jurisdictions:
            continue
        if re.search(pat, full, re.I) and code != territory and code not in jurisdictions \
                and not re.search(pat, src + "\n" + names, re.I):
            return f"T1_PLACE: the claim names {code}, outside its sources and the packet's scope"
    return None


RULE_BLOCKS = ("rule", "qualification", "conditional_application")


# A judgment summary's outcome against the recorded disposition (D-291, docs/JUDGMENT-SUMMARY.md §3). The recorded
# disposition is the parser's reading of the order's last two paragraphs (nizam/corpus/judgment.py _disposition), left
# None where two readings conflict; 'disposed' and 'adjourned' name no result and are not checked. An outcome claim
# naming a result is rejected when none of the results it names is compatible with the recorded one: rejecting drops
# an optional claim, and the reader still sees the recorded disposition with the court's own sentence.
_OUTCOME_WORDS = (                       # most specific first; a matched span is blanked before the next is tried
    ("leave_refused", re.compile(r"\bleave\b[^.;]{0,40}?\b(?:refused|declined|dismissed|rejected)\b|\b(?:refused|"
                                 r"declined)\s+(?:to\s+grant\s+)?leave\b", re.I)),
    ("leave_granted", re.compile(r"\bleave\b[^.;]{0,40}?\bgranted\b|\bgranted\s+leave\b", re.I)),
    ("partly_allowed", re.compile(r"\b(?:partly|partially|in part)\s+(?:allowed|accepted|succeed\w*)\b|\ballowed\s+"
                                  r"(?:in part|partly|partially|to the extent)\b", re.I)),
    ("remanded", re.compile(r"\bremand\w*\b|\bsent\s+back\b|\bfor\s+(?:a\s+)?(?:fresh|de novo)\s+decision\b", re.I)),
    ("allowed", re.compile(r"\b(?:allowed|accepted|granted|succeed(?:s|ed))\b", re.I)),
    ("dismissed", re.compile(r"\b(?:dismiss(?:ed|es)?|rejected|refused|fail(?:s|ed))\b", re.I)),
)
_OUTCOME_COMPATIBLE = {
    "allowed": {"allowed", "remanded"},                       # "allowed and the case remanded" is one order
    "dismissed": {"dismissed"},
    "remanded": {"remanded", "allowed", "partly_allowed"},
    "partly_allowed": {"partly_allowed", "allowed", "dismissed"},
    "leave_refused": {"leave_refused", "dismissed"},
    "leave_granted": {"leave_granted", "allowed"},
}


def outcome_classes(text: str) -> set:
    found, rest = set(), text
    for name, rx in _OUTCOME_WORDS:
        if rx.search(rest):
            found.add(name)
            rest = rx.sub(" ", rest)
    return found


def outcome_disagrees(text: str, recorded: str | None) -> str | None:
    compatible = _OUTCOME_COMPATIBLE.get(recorded or "")
    if not compatible:
        return None
    named = outcome_classes(text)
    if named and not named & compatible:
        return f"T1_OUTCOME: the claim says {', '.join(sorted(named))}; the recorded disposition is {recorded}"
    return None


def apply(rendered: RenderedDraft, packet: EvidencePacket) -> RenderedDraft:
    """T1 over every rendered claim; a rejected one keeps its first reason. Returns the draft with the verdicts added.

    Then "applies" (D-282; ANSWER-COMPOSITION stage 6, check 3(a)): a claim citing a judgment paragraph stands only if
    that judgment reads (cites, by its resolved statute citations) a provision unit the answer's own surviving rule,
    qualification or conditional claims cite. A judgment on another law, or on a provision the answer does not rest
    on, is not the answer's authority, however close its words. Checks 3(b)-(d) hold by construction: authority words
    are rendered from records (T0 forbids the model's), verified adverse judgments never enter the packet, and
    precedent search returns only judgments decided by as_of."""
    claims, verdicts = list(rendered.claims), list(rendered.verdicts)
    # a judgment summary (D-289) is about the judgment itself: the applies check, which ties an ANSWER's judgment
    # claims to its rule claims, does not apply; quantities, modality, negation and place still do
    from nizam.generation.contracts import SUMMARY_QUOTE_REQUIRED
    summary = any(c.block_kind in SUMMARY_QUOTE_REQUIRED for c in claims)
    from nizam.generation.packet import judgments_only
    precedent_route = judgments_only(packet)

    def judged(c) -> bool:
        return any(packet.item(h).kind == "judgment_paragraph" for h in c.citations)

    # statute claims first (a stable sort: a statute-only draft keeps its order and its verdicts exactly as before), so
    # the units the surviving rule claims cite are known before any judgment claim is read
    order = sorted(range(len(claims)), key=lambda i: bool(claims[i].citations) and judged(claims[i]))
    ruled: set = set()
    same = _copies(packet)                  # D-455: {unit: the law and number it is a print of}
    withheld: dict = {}                     # D-384: claims refused for a dropped condition, with the condition
    routed: dict = {}                       # D-481: short answers refused for saying who may apply, and where
    pointed: dict = {}                      # D-448: claims refused for a dropped "subject to sub-section (3)"
    # D-316: the laws the packet holds, by title (the prompt's LAWS list is built from these labels)
    laws_known = {_law_key(i.label or "") for i in packet.items if i.kind == "provision" and i.label} - {""}
    # D-483: the sections that hold the statute's words for the lay term asked about ("can I keep my children": Guardians and
    # Wards Act s.25) are what the question is on, whether or not a rule claim cites them; a judgment that reads one applies
    if rows := lay_words(packet.question or ""):
        ruled |= {i.unit_id for i in packet.items if i.kind == "provision" and i.unit_id
                  and holds_lay_words(f"{i.heading or ''} {i.text}", rows)}
    for i in order:
        c = claims[i]
        if c.status != "rendered" or not c.citations:
            continue
        items = [packet.item(h) for h in c.citations]
        # D-204 (supersedes D-202's narrower reading): a claim is read against the whole items it cites. A provision
        # states its force in a stem ("A landlord may seek eviction ... if-") and its condition in a clause; a claim
        # quoting the clause rightly carries the stem's "may". The quote proves the claim's anchor exists (T0).
        sources = [packet.item(h).text for h in c.citations]
        why = check(c.text, sources,
                    {str(dict(i.facts).get("jurisdiction")) for i in items if dict(i.facts).get("jurisdiction")},
                    packet.territory, c.block_kind,
                    "\n".join(f"{i.label or ''} {i.heading or ''}" for i in items),
                    question=packet.question or "", quotes=tuple(q.text for q in c.quotes))
        # D-359 (B3): on the precedent route there is no rule claim; the precedent gate (D-174) passed these
        # judgments for the question itself (ANSWER-COMPOSITION stage 7, applies (a): "or is a precedent-route answer")
        if not why and judged(c) and not summary and not precedent_route:
            reads = {u for it in items if it.kind == "judgment_paragraph" for u in it.reads}
            if not reads & ruled and not {same.get(u, u) for u in reads} & {same.get(u, u) for u in ruled}:
                why = "T1_APPLIES: the judgment reads no provision the answer's rule claims cite"
        if not why and judged(c) and not summary:
            other = other_premises(c.text, items, packet)
            if other:
                why = f"T1_PREMISES: {other}, and the claim does not say so"
        if not why and summary and c.block_kind == "outcome":
            why = outcome_disagrees(c.text, (packet.coverage or {}).get("disposition"))
        # D-316: the four classes the assembly-4 review found (polarity, condition, attribution, law name)
        quotes = [q.text for q in c.quotes]
        if not why and (c.block_kind in RULE_BLOCKS + ("short_answer",) or (summary and c.block_kind == "law_applied")):
            pr = polarity_reversed(c.text, quotes, "\n".join(sources))
            if pr:
                why = f"T1_POLARITY: the claim drops its quote's {pr!r}"
        if not why and c.block_kind not in ("coverage_limit", "conflict") and \
                (not summary or c.block_kind in ("law_applied", "outcome")):
            dc = dropped_condition(c.text, quotes, sources)
            if dc:
                why = f"T1_CONDITION: the claim drops the quoted sentence's {dc!r}"
        if not why and c.block_kind not in ("coverage_limit", "conflict") and not summary:
            da = dropped_alternative(c.text, quotes, sources, packet.question or "")
            if da:
                why = f"T1_ALTERNATIVE: the claim does not say its rule applies only {da!r}"
        if not why and judged(c) and misattributed(
                c.text, c.block_kind, quotes, [it.text for it in items if it.kind == "judgment_paragraph"]):
            why = "T1_ATTRIBUTION: the quoted words are a party's submission, given to the court"
        if not why and not summary:
            src_all = "\n".join(sources).lower()
            ln = unknown_law_name(c.text, laws_known)
            if ln and ln.lower() not in src_all:
                why = f"T1_LAWNAME: the claim names {ln!r}, which the evidence does not hold"
        # read last (D-448), so a claim it alone refuses is one another claim may complete
        # a conflict claim states the relation itself; a summary's narrative blocks restate a condition as a fact ("the
        # college was approved as self-financing"): the rule reads statements of law (answers, a summary's law_applied)
        if not why and c.block_kind not in ("coverage_limit", "conflict") and \
                (not summary or c.block_kind == "law_applied"):
            dq = dropped_qualifier(c.text, [q.text for q in c.quotes])
            if dq:
                why = f"T1_QUALIFIER: the claim drops its quote's {dq!r}"
        verdicts.append((c.claim_id, "T1", "reject" if why else "pass", why))
        if why:
            if why.startswith("T1_CONDITION"):
                withheld[i] = (c, dc, sources)
            elif why.startswith("T1_QUALIFIER"):
                pointed[i] = (c, quotes, sources)
            elif c.block_kind == "short_answer" and why.startswith("T1_MODALITY: the claim states a permission"):
                routed[i] = (c, sources, {dict(it.facts).get("instrument_id") for it in items if it.kind == "provision"} - {None})
            claims[i] = replace(c, status="rejected", reason=why, quotes=())
        elif c.block_kind in RULE_BLOCKS:
            ruled |= {it.unit_id for it in items if it.kind == "provision" and it.unit_id}
    # D-384: a condition left out of one claim and stated, in the law's own words, by another claim that stands is
    # disclosed in the answer. Read after every claim's own checks, so only a standing claim can disclose it
    for i, (c, dc, sources) in withheld.items():
        others = [(o.text, [q.text for q in o.quotes]) for j, o in enumerate(claims)
                  if j != i and o.status == "rendered" and set(o.citations) & set(c.citations)]
        if condition_disclosed(dc, sources, others):
            claims[i] = c
            verdicts = [(cid, tier, "pass", None) if (cid, tier) == (c.claim_id, "T1") else (cid, tier, v, w)
                        for cid, tier, v, w in verdicts]
    for i, (c, quotes, sources) in pointed.items():
        others = [(o.text, [q.text for q in o.quotes]) for j, o in enumerate(claims)
                  if j != i and o.status == "rendered" and set(o.citations) & set(c.citations)]
        if qualifier_disclosed(quotes, sources, others):
            claims[i] = c
            verdicts = [(cid, tier, "pass", None) if (cid, tier) == (c.claim_id, "T1") else (cid, tier, v, w)
                        for cid, tier, v, w in verdicts]
    # D-481: the short answer then cites that rule's section too, so the reader opens the words that say it. The checks after
    # the permission one have not read the claim yet; they do here, as they would have
    for i, (c, sources, laws) in routed.items():
        for o in claims:
            if o.status != "rendered" or o.block_kind not in RULE_BLOCKS:
                continue
            its = [packet.item(h) for h in o.citations]
            if not laws & {dict(it.facts).get("instrument_id") for it in its if it.kind == "provision"}:
                continue
            if not route_stated(c.text, sources, [o.text]):
                continue
            whole = replace(c, citations=tuple(dict.fromkeys((*c.citations, *o.citations))))
            again = apply(replace(rendered, claims=(whole,), verdicts=()), packet)
            if again.claims[0].status == "rendered":
                claims[i] = whole
                verdicts = [(cid, tier, "pass", None) if (cid, tier) == (c.claim_id, "T1") else (cid, tier, v, w)
                            for cid, tier, v, w in verdicts]
                break
    return replace(rendered, claims=tuple(claims), verdicts=tuple(verdicts))
