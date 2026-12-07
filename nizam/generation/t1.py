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
    thousand"), a new number starts."""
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
            if reached > 1 and _max_scale(nxt) >= reached:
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
        for a, b in _numbers_in_run(m.group(0)):
            v = _words_value(m.group(0)[a:b])
            if v is not None:
                out.add((float(v), _unit(text, m.start() + a, m.start() + b)))
    return out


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
_PERMISSION_IN_SOURCE = re.compile(r"\b(?:with|has|have|having)\s+(?:the\s+|full\s+|all\s+)?powers?\b|\bcompetent to\b",
                                   re.I)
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
    r"\bnot\b(?:\W+\w+){0,6}?\W+(?:without|until|till|before|unless)\b", re.I)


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


def check(text: str, sources: list[str], jurisdictions: set[str], territory: str | None,
          block_kind: str | None = None, names: str = "") -> str | None:
    """the first T1 reason a claim fails, or None. sources: the cited items' texts; jurisdictions: theirs.
    block_kind: a coverage_limit claim's negation of the evidence is not read as a negation of the law (D-225).
    names: the cited items' record labels and headings. A place the sources' words or names state is theirs to state
    (D-225, pilot3: "the High Court for the Islamabad Capital Territory has its principal seat at Islamabad", from the
    Constitution, was refused as naming ICT; so was the Islamabad Healthcare Regulation Act by its own title)."""
    src = "\n".join(sources)
    negated = _ABSENT_FROM_EVIDENCE.sub(" ", text) if block_kind == "coverage_limit" else text
    held = quantities(src)
    for q in sorted(quantities(text), key=lambda q: (q[0], q[1] or "")):
        if q == (1.0, None):         # "no one", "one of them": English, not a quantity
            continue
        if not _held(q, held):
            v = int(q[0]) if q[0] == int(q[0]) else q[0]
            return f"T1_QUANTITY: {v}{' ' + q[1] if q[1] else ''} is in no cited text"
    if _OBLIGATION.search(text) and not _OBLIGATION.search(src):
        return "T1_MODALITY: the claim states a duty its sources do not"
    permitted = _CEILING_CLAIM.sub(" ", text) if _CEILING_SOURCE.search(src) else text
    if _PERMISSION.search(permitted) and not (_PERMISSION.search(src) or _PERMISSION_IN_SOURCE.search(src)):
        return "T1_MODALITY: the claim states a permission its sources do not"
    if _NEGATION.search(negated) and not (_NEGATION.search(src) or _EXCLUSION.search(src)):
        return "T1_NEGATION: the claim negates what its sources do not"
    if _EXCLUSIVE_CLAIM.search(_NOT_ONLY.sub(" ", text)) and not _EXCLUSIVE_SOURCE.search(src):
        return "T1_EXCLUSIVE: the claim says only/solely/exclusively where its sources state no such limit"
    for code, pat in _PLACES:
        if re.search(pat, text, re.I) and code != territory and code not in jurisdictions \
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

    def judged(c) -> bool:
        return any(packet.item(h).kind == "judgment_paragraph" for h in c.citations)

    # statute claims first (a stable sort: a statute-only draft keeps its order and its verdicts exactly as before), so
    # the units the surviving rule claims cite are known before any judgment claim is read
    order = sorted(range(len(claims)), key=lambda i: bool(claims[i].citations) and judged(claims[i]))
    ruled: set = set()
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
                    "\n".join(f"{i.label or ''} {i.heading or ''}" for i in items))
        if not why and judged(c) and not summary:
            reads = {u for it in items if it.kind == "judgment_paragraph" for u in it.reads}
            if not reads & ruled:
                why = "T1_APPLIES: the judgment reads no provision the answer's rule claims cite"
        if not why and summary and c.block_kind == "outcome":
            why = outcome_disagrees(c.text, (packet.coverage or {}).get("disposition"))
        # a conflict claim states the relation itself; a summary's narrative blocks restate a condition as a fact ("the
        # college was approved as self-financing"): the rule reads statements of law (answers, a summary's law_applied)
        if not why and c.block_kind not in ("coverage_limit", "conflict") and \
                (not summary or c.block_kind == "law_applied"):
            dq = dropped_qualifier(c.text, [q.text for q in c.quotes])
            if dq:
                why = f"T1_QUALIFIER: the claim drops its quote's {dq!r}"
        verdicts.append((c.claim_id, "T1", "reject" if why else "pass", why))
        if why:
            claims[i] = replace(c, status="rejected", reason=why, quotes=())
        elif c.block_kind in RULE_BLOCKS:
            ruled |= {it.unit_id for it in items if it.kind == "provision" and it.unit_id}
    return replace(rendered, claims=tuple(claims), verdicts=tuple(verdicts))
