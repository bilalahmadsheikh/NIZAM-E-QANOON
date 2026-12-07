"""Names withheld in sensitive judgments (D-131; D-122; docs/PRECEDENT-MODEL.md §6.3). Pure functions.

Used by the builder (nizam.workers.judgment_privacy), which decides once per judgment what is withheld, and by the
readers (nizam.storage.judgment_read), which redact text and refuse a search that names a withheld person.

- `parties(text)`: the first 'A v. B' pair printed in a header, with role words ('...Petitioner(s)') dropped.
- `is_institution(side)`: the State, a government, an office, a court, a company: never withheld.
- `names_of(side)`: the persons named on one side ('Ch. X (deceased) through his widow Mst. Y' -> X, Y).
- `victim_names(texts)`, `minor_names(texts)`: persons the body names as a victim, prosecutrix or abductee, every
  'Mst.'/'Miss' name (sexual offences), or as a minor or juvenile. Best effort: a name the text never ties to those
  words is not found, and the limits are reported (D-131).
- `redact(text, names)`: each withheld name replaced by WITHHELD, longest first, whole words only.
- `names_queried(query, names)`: whether a query names a withheld person (a whole name, or two of its words).
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

WITHHELD = "[name withheld]"


@lru_cache(maxsize=1)
def common_words() -> frozenset[str]:
    """The words typed in at least 3 released SC judgments (the J9 list, D-130): a one-word name that is one of them
    ('Muhammad', 'Ali') is not withheld wherever it occurs, only as part of the full name."""
    path = Path(__file__).resolve().parents[1] / "corpus" / "data" / "judgment_vocab.txt"
    try:
        return frozenset(path.read_text(encoding="utf-8").split())
    except OSError:
        return frozenset()

_VS = re.compile(r"\s(?:versus|vs\.?|v/s|v\.)\s", re.I)
# one character class for the dots, dashes and spaces before a role word: '(?:\.{2,}|-{2,}|\s)*' split a long run of
# dashes in exponentially many ways ('... etc. ----------------', D-131)
_ROLE = re.compile(r"[\s.…\-]*\(?\b(?:petitioners?|appellants?|applicants?|respondents?|complainants?|"
                   r"accused|convicts?|plaintiffs?|defendants?|decree[- ]holders?|judgment[- ]debtors?)\b\s*(?:\(s\))?"
                   r"\)?\.?\s*$", re.I)
_STOP_LEFT = re.compile(r".*(?:\)|\]|/\s*\d{4}\b|\b(?:of\s*\d{4}|\d{4}\.)|(?:jurisdiction|department)\s*[\])]?)\s*",
                        re.I | re.S)
# 'JUDGMENT' spelled out (spaced or not), never 'Judge': 'Learned District Judge' is a party
_STOP_RIGHT = re.compile(r"\s*(?:\(|…|\.{3,}|\b(?:date\s+of\s+hearing|for\s+the|petitioners?\s+by|appellants?\s+by|"
                         r"respondents?\s+by|present\b|order\s+with|sr\.?\s*no|s\.\s*no|"
                         r"j\s*u\s*d\s*g\s*e?\s*m\s*e\s*n\s*t\b|order\b|in\s+the\s+matter|criminal\s+appeal|"
                         r"writ\s+petition|murder\s+reference))", re.I)

_INSTITUTION = re.compile(
    r"\b(?:the\s+state|state\b|government|govt|province|federation|pakistan|punjab|sindh|khyber|balochistan|"
    r"islamabad|azad|secretary|commissioner|collector|director|inspector|police|s\.?h\.?o|station\s+house|"
    r"registrar|judge|court|tribunal|board|authority|commission|council|corporation|company|ltd|limited|bank|"
    r"university|college|school|department|ministry|wapda|nab|fbr|c\.?i\.?r|election|municipal|committee|"
    r"district|officer|chairman|union|society|association|trust|m/s|messrs|pvt|private|enterprises?|industries|"
    r"mills|tehsil|cantonment|hospital|institute|agency|federal|provincial|cooperative|insurance|estate|"
    r"development|ltd\.|deputy|assistant|chief|minister|president|accountability|customs|revenue|excise|"
    r"municipality|town|cda|lda|pda|rda|kda|k-electric|lesco|pesco|fesco|iesco|gepco|mepco|hesco|sngpl|ssgc|"
    r"railways?|post|nadra|ogra|pta|pemra|secp)\b", re.I)
_HONORIFIC = re.compile(r"^\s*(?:mst\.?|mrs\.?|mr\.?|miss|ms\.?|ch\.?|chaudhry|rana|malik|mian|syed|hafiz|haji|"
                        r"dr\.?|sardar|raja|khawaja|kh\.?|sh\.?|sheikh|qazi|pir|sahibzada|nawab|begum|bibi)\s+", re.I)


def parties(text: str) -> tuple[str, str] | None:
    """The first 'A v. B' printed in `text` (a header), each side cut at what plainly is not a name."""
    if not text:
        return None
    t = " ".join(text.split())
    m = _VS.search(t)
    if not m:
        return None
    left = t[max(0, m.start() - 300):m.start()]     # the name sits just before 'versus'; a long header is not rescanned
    sm = _STOP_LEFT.match(left)
    if sm and sm.end() < len(left):
        left = left[sm.end():]
    left = _ROLE.sub("", left[-160:]).strip(" .,;:-…()[]")
    right = t[m.end():]
    rm = _STOP_RIGHT.search(right)
    right = _ROLE.sub("", right[:rm.start()] if rm else right[:160]).strip(" .,;:-…()[]")
    if not left or not right or len(left) > 160 or len(right) > 160:
        return None
    return left, right


def is_institution(side: str) -> bool:
    return bool(_INSTITUTION.search(side))


# D-313: a residence, a caste or a role is not a person. Read from released withheld lists: 'r/o Jan Khan Kalay Takh
# Bhai', 'Resident of village Malikdino Deh 258', 'Taluka Kot Ghulam Muhammad', 'Advocate', 'Counsel', 'father; Ayub
# Khan'. The clause runs to the next comma, semicolon or ampersand.
# 'r/o' as OCR reads it too: 'rio', 'rIo', 'r1o', 'R o'
_RESIDENCE = re.compile(r"(?i:\b(?:r\s*[/il1|]\s*o|r\.\s*o\.|residents?(?:\s+of)?|(?:by\s+)?caste|villages?|vill\.|"
                        r"moha\s?l?lah?|mauza|moza|tehsil|teshil|taluka|deh|distt\.?|police\s+station|p\.\s?s\.|"
                        r"post\s+office|presently|now\s+confined|confined|ward\s+no|house\s+no|street\s+no|chak\s+no|"
                        r"block)\b[^,;&]*)|\bR\s+o\b[^,;&]*")
_ROLE_WORD = re.compile(r"(?i)^(?:learned\s+)?(?:advocates?(?:[- ]general)?|counsel(?:\s+for)?|attorney(?:[- ]general)?|"
                        r"prosecutor(?:[- ]general)?|amicus(?:\s+curiae)?|proxy|guardian|minors?|appellants?|"
                        r"respondents?|petitioners?|applicants?|complainants?|accused|convicts?|both|all)$")
_KIN_LEAD = re.compile(r"(?i)^(?:(?:real\s+)?(?:father|mother|husband|wife|guardian|brother|sister|son|daughter)|"
                       r"appellants?|respondents?|petitioners?|applicants?|complainants?|accused|convicts?|both|all)"
                       r"\b\s*[:;,-]?\s*")
_KIN_TRAIL = re.compile(r"(?i)\s+(?:through\s+)?(?:(?:his|her|the)\s+)?(?:real\s+)?(?:father|mother|husband|wife|guardian|"
                        r"brother|sister)$")
# the Urdu and Arabic joining words inside a name: 'Khan-i-Zaman' is 'Khan-e-Zaman' and 'Khan Zaman' in another hand
CONNECTORS = frozenset({"i", "e", "ul", "ud", "un", "ur", "al", "el", "bin", "binte", "bint"})
_SEP = r"(?:[\s.\-]+(?:i|e|ul|ud|un|ur|al|el|bin|binte|bint)[\s.\-]+|[\s.\-]+)"


def name_words(name: str) -> list[str]:
    """a name's words without joining words, digits or punctuation: 'Khan-i-Zaman' -> ['Khan', 'Zaman']"""
    return [w for w in re.findall(r"[A-Za-z][A-Za-z']*", name) if w.lower() not in CONNECTORS]


def _tidy(name: str) -> str | None:
    """one name as withheld: residence clauses, kinship and role words, party numbering cut away; None when nothing
    of a person is left ('Counsel for', 'R o', 'Appellants 1'). Every finder's names pass here (D-313)"""
    n = _RESIDENCE.sub(" ", name)
    n = _KIN_TRAIL.sub("", _KIN_LEAD.sub("", n.strip(" .,;:()-/")))
    n = re.sub(r"^\d+\s*[.)-]?\s*|\s+\d+$|(?i:\s+(?:both|all|etc))$", "", n.strip(" .,;:()-/")).strip(" .,;:()-/")
    n = " ".join(n.split())
    if len(n) < 3 or _ROLE_WORD.match(n) or not re.search(r"[A-Za-z]{3}", n) or _COUNSEL_LINE.match(n):
        return None
    return n


# a counsel line read as a party ('Counsel for appellant Mr X', 'Counsels/ Representatives for Respondents: ...'): the
# advocate is not a party, and the words are not a name
_COUNSEL_LINE = re.compile(r"(?i)^(?:learned\s+)?(?:counsels?|advocates?|representatives?)\b")


def with_variants(names: list[str], places: frozenset[str] = frozenset()) -> list[str]:
    """D-313: the forms a withheld name takes in the body. A party line prints the full name with caste or numbering
    ('Essa Khan Dhoond 2') while the body says 'Essa Khan': a name of three words or more is also withheld as its first
    two. A district or city name ('Mardan') is never a name (places: lower-case gazetteer names). Over-marking only
    withholds names (D-131)."""
    out = []
    for n in names:
        n = _tidy(n)
        if not n or n.lower() in places:
            continue
        out.append(n)
        words = name_words(n)
        short = _tidy(" ".join(words[:2])) if len(words) >= 3 else None
        if short and short.lower() not in places:
            out.append(short)
    return list(dict.fromkeys(out))


def names_of(side: str) -> list[str]:
    """The persons named on one side, each as printed without an honorific, 'etc.' or 'and others'."""
    s = re.sub(r"(?i)\(\s*deceased\s*\)|\b(?:etc\.?|and\s+(?:\d+\s+)?(?:another|others?))|&\s*(?:\d+\s+)?(?:another|others?)"
               r"|\b\d+\s+others?\b", " ", side)
    s = _RESIDENCE.sub(" ", s)
    # an order sheet's column labels can stick to a name ('where necessary. Munawar Hussain'); an honorific's stop is
    # kept, every other full stop ends a part
    s = re.sub(r"(?i)order\s+with\s+signatures?\s+of\s+(?:the\s+)?judges?|(?:and\s+)?that\s+of\s+parties(?:\s+or\s+counsel)?|"
               r"where\s+necessary|s\.?\s*no\.?\s+of\s+order|date\s+of\s+order|proceedings?", " ", s)
    s = re.sub(r"(?i)\b(Mst|Mrs|Mr|Ms|Dr|Ch|Sh|Kh|M)\.\s*", r"\1 ", s)
    out = []
    for part in re.split(r"(?i)\s*(?:,|;|&|\.\s+|\band\b|\bthrough\s+(?:his|her|their)?\s*\w*|\balias\b|\bs/o\b|\bd/o\b|"
                         r"\bw/o\b|\bson\s+of\b|\bdaughter\s+of\b|\bwife\s+of\b|\bwidow\b)\s*", s):
        part = _KIN_TRAIL.sub("", _KIN_LEAD.sub("", part.strip(" .,;:()-")))
        printed = re.sub(r"^\d+\s*[.)-]?\s*|\s+\d+$", "", part.strip(" .,;:()-")).strip(" .,;:()-")
        part = _HONORIFIC.sub("", part.strip(" .,;:()-")).strip(" .,;:()-")
        # D-313: 'Mian Dad' is a name; stripping a title-like word leaves 'Dad', a common word never redacted alone,
        # so the printed form is kept too (as _clean does for the body's names)
        if len(part.split()) == 1 and len(printed.split()) == 2 and not re.match(r"(?i)^(?:mst|mrs|mr|miss|ms)\b", printed):
            out.append(" ".join(printed.split()))
        part = re.sub(r"^\d+\s*[.)-]?\s*|\s+\d+$", "", part).strip(" .,;:()-")     # party numbering: '2. X', 'Jano 2'
        if (len(part) >= 3 and not is_institution(part) and not _ROLE_WORD.match(part)
                and re.search(r"[A-Za-z]{3}", part)):
            out.append(" ".join(part.split()))
    return list(dict.fromkeys(out))


# one space between words (texts are whitespace-folded first): '\s+' beside an optional part and '\s*' backtracks
# without end on a long run of spaces, which OCR text has (D-131)
_NAME = r"(?:(?:Mst|Mrs|Miss|Ms|Mr)\.? )?[A-Z][a-z]+(?: (?:(?:ul|ud|un|ur)[- ])?[A-Z][a-z]+){0,3}"
# a name of two words or more, or one word after an honorific: a capitalised word that opens a sentence before 'the
# victim' ('Oftentimes the victim's husband') is not a name
_NAME2 = (r"(?:(?:Mst|Mrs|Miss|Ms|Mr)\.? [A-Z][a-z]+(?: [A-Z][a-z]+){0,2}|"
          r"[A-Z][a-z]+(?: (?:(?:ul|ud|un|ur)[- ])?[A-Z][a-z]+){1,3})")
_KIN = r"(?:\s+(?:son|daughter|child|girl|boy|brother|sister|niece|nephew))?"
_VICTIM_BEFORE = re.compile(r"\b(?:victim|prosecutrix|abductee|the\s+deceased\s+girl)\s*(?:namely|i\.e\.?|viz\.?|,)?\s*"
                            r"\(?\s*(" + _NAME + r")")
_VICTIM_AFTER = re.compile(r"(" + _NAME2 + r")\s*\(?\s*(?:the\s+)?(?:victim|prosecutrix|abductee)\b")
_MST = re.compile(r"\b(?:Mst|Miss)\.?\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2})")
_MINOR_BEFORE = re.compile(r"\b(?:minor|juvenile)" + _KIN + r"\s*(?:namely|i\.e\.?|viz\.?|,)?\s*\(?\s*(" + _NAME + r")")
_MINOR_AFTER = re.compile(r"(" + _NAME2 + r")\s*\(\s*[“\"']?\s*(?:the\s+|a\s+)?(?:minor|juvenile)\b")
_NOT_A_NAME = re.compile(r"^(?:The|This|That|He|She|It|In|On|At|By|For|And|But|Under|Section|Article|Court|State|Police)$")


def _clean(names) -> list[str]:
    out = []
    for raw in names:
        raw = re.sub(r"(?i)^(?:mst|mrs|miss|ms|mr)\.?\s+", "", " ".join(raw.split())).strip(" .,")
        n = _HONORIFIC.sub("", raw).strip(" .,")
        # 'Mian Gul': stripping a title-like word leaves one word, so the name is also kept as printed
        for cand in ([n, raw] if len(n.split()) == 1 and len(raw.split()) > 1 else [n]):
            if len(cand) >= 3 and not _NOT_A_NAME.match(cand.split()[0]) and not is_institution(cand):
                out.append(cand)
    return list(dict.fromkeys(out))


def victim_names(texts: list[str]) -> list[str]:
    found = []
    for t in (" ".join(x.split()) for x in texts):
        found += [m.group(1) for m in _VICTIM_BEFORE.finditer(t)] + [m.group(1) for m in _VICTIM_AFTER.finditer(t)]
        found += [m.group(1) for m in _MST.finditer(t)]
    return _clean(found)


def minor_names(texts: list[str]) -> list[str]:
    found = []
    for t in (" ".join(x.split()) for x in texts):
        found += [m.group(1) for m in _MINOR_BEFORE.finditer(t)] + [m.group(1) for m in _MINOR_AFTER.finditer(t)]
    return _clean(found)


def redact(text: str, names: list[str], common: frozenset[str] = frozenset()) -> str:
    """Each withheld name replaced by WITHHELD, longest first, whole words, case-insensitive. A one-word name is
    replaced only when it is not a common word (`common`, e.g. the judgment vocabulary): 'Muhammad' alone is not
    withheld everywhere, 'Muhammad Arslan' is."""
    if not text or not names:
        return text
    for n in sorted(set(names), key=len, reverse=True):
        words = name_words(n) or n.split()
        if len(words) == 1 and len(words[0]) >= 3 and words[0].lower() in common:
            # D-313: a common one-word name is still a name after 'Mst.', 'Mrs.' or 'Miss' ('Mst. Muhammadi')
            text = re.sub(r"(?i)(?<![\w])((?:Mst|Mrs|Miss|Ms)\.?\s+)" + re.escape(words[0]) + r"(?![\w])",
                          lambda m: m.group(1) + WITHHELD, text)
            continue
        if len(words) == 1 and len(words[0]) < 3:                    # 3, as audit A29 counts a name (D-138)
            continue
        # D-313: the words in order, joined by spaces, dots, hyphens or a joining word ('Khan-i-Zaman' finds
        # 'Khan-e-Zaman', 'Khan Zaman', 'Khan ul Zaman')
        text = re.sub(r"(?<![\w])" + _SEP.join(map(re.escape, words)) + r"(?![\w])", WITHHELD, text, flags=re.I)
    return text


def names_queried(query: str, names: list[str]) -> bool:
    """Whether a query names a withheld person: a whole name, or two words of one name."""
    q = " " + " ".join(re.findall(r"[a-z]+", query.lower())) + " "
    qw = set(q.split())
    for n in names:
        words = re.findall(r"[a-z]+", n.lower())
        if len(words) >= 2 and (" " + " ".join(words) + " " in q or len(qw & set(w for w in words if len(w) >= 3)) >= 2):
            return True
    return False
