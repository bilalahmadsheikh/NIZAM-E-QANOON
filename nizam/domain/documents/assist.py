"""The document assistant (D-462): a document asked for in the chat, filled from what the person writes.

    asks_for_document("Mujhe CNIC gum hone ka halafnama bana do")  -> True
    match(templates, message)                                     -> the templates that fit, best first, and if one is clear
    take(template, message, values, asked, ...)                   -> the values the message gives, and what was wrong

Rules first. Whether a document is asked for, which one, and a reply to one question ("House 12, Street 4, Gujrat") are
all read by rules, so the assistant works while every GPU model is down. The writer's model is used only to read several
details out of one message; it returns field and value, and a value is kept only when the message itself holds it
(nizam/generation/form_values.py), so nothing is put into a person's sworn document that they did not write.

Stateless, as the document factory is (docs/06 §9): the caller sends the values back each time. Nothing here stores, logs
or caches a message or a value, and none of it enters the INV-3 answer record, which is for answers about the law."""
from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Callable, Mapping, Sequence

from nizam.domain.documents.validation import validate_value

MAX_MESSAGE = 2000
ASK_WITH_MODEL = 3               # details asked for at once when the model can read them out of one reply; else one

_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def plain(text: str) -> str:
    """one spacing, ASCII digits, straight quotes; the words themselves untouched"""
    return " ".join(unicodedata.normalize("NFC", text or "").translate(_DIGITS).replace("’", "'").split())


# --- is a document asked for? ------------------------------------------------------------------------------------------

_NOUN_EN = (r"(?:affidavits?|agreements?|contracts?|deeds?|notices?|applications?|petitions?|complaints?|letters?|undertakings?"
            r"|declarations?|certificates?|authori[sz]ations?|claims?|requests?|suits?|vakalat ?namas?|wakalat ?namas?|powers? of attorney|plaints?|documents?|forms?|templates?)")
_NOUN_RU = (r"(?:hal[a]?f ?na[a]?ma[h]?|bayan[- ]?e?[- ]?hal[a]?fi|iqrar ?nama|d[a]?rkh?[wu]?a?st|arzi|m[uo]a?[h]?ida|kira[y]?a ?nama"
            r"|mukhtar ?nama|wakalat ?nama|shikayat|dasta?w?ve?z|notice|affidavit|agreement|application|complaint|petition|request|claim|dawa|case|form|letter)")
_NOUN_UR = r"(?:حلف ?نام[ہے]|بیان حلفی|اقرار ?نام[ہے]|درخواست|عرضی|معاہد[ہے]|کرای[ہے] ?نام[ہے]|مختار ?نام[ہے]|وکالت ?نام[ہے]|شکایت|دستاویز|نوٹس|فارم|ایگریمنٹ|ایفیڈیوٹ)"
_MAKE_EN = r"(?:make|draft|write|prepare|create|generate|fill(?: (?:in|out|up))?|compose|type up|draw up)"
_GAP = r"(?:[\w'()&/-]+ ){0,8}?"
_NOT_LAW = r"(?! (?:period|law|laws|act|rules?|procedure|fees?)\b)"       # "notice period law" is a question about the law
_ASK_EN = re.compile(
    rf"\b{_MAKE_EN} {_GAP}{_NOUN_EN}\b{_NOT_LAW}"
    rf"|\b(?:need|want|require|get me|give me|i'?d like|looking for)(?: to (?:make|draft|write|prepare|create|get|send|fill)| (?!to )) ?{_GAP}{_NOUN_EN}\b{_NOT_LAW}"
    rf"|^(?:an? |my )?{_GAP}{_NOUN_EN} (?:please|plz|pls|template|format|sample|draft)\b", re.I)
_ASK_RU = re.compile(
    rf"\b{_NOUN_RU}\b(?: \w+){{0,5}}? (?:bana\w*|ban[wv]a\w*|likh\w*|tay?yar|chah?i?ye\w*|chahe?ye|de do|dedo|dein|den|draft|make|write)\b"
    rf"|\b(?:bana\w*|ban[wv]a\w*|likh\w*) (?:\w+ ){{0,6}}?{_NOUN_RU}\b", re.I)
_ASK_UR = re.compile(rf"{_NOUN_UR}.{{0,40}}?(?:بنا|بنوا|لکھ|تیار|چاہی|دے دی|دیں|ڈرافٹ)|(?:بنا|لکھ|تیار).{{0,40}}?{_NOUN_UR}")
# a question about the law is not an order for a paper; "can you make me..." and "kya aap ... bana sakte hain" are
_QUESTION = re.compile(
    r"\?\s*$|^(?:and |but |so |please )?(?:what|how|when|why|who|which|whether|where|is|are|was|does|do|did|can|could|should|must|may|will|would|has|have)\b"
    r"|\b(?:know|tell me|explain|understand) (?:if|whether|how|what|when|why|which|where|who)\b|\bhow to\b|\b(?:can i|do i|should i|must i|am i)\b|\b(?:kya|kaise|kaisay|kese|kab|kyun|kyu|kitn[aeiy]\w*|kaun|kon|kahan|konsa|kaunsa)\b"
    r"|کیا|کیسے|کب|کیوں|کتن|کون|کہاں", re.I)
_ORDER = re.compile(
    rf"\b(?:can|could|would|will) you (?:please |kindly )?(?:help me )?(?:to )?{_MAKE_EN}\b|\bplease (?:help me )?{_MAKE_EN}\b|\bhelp me (?:to )?{_MAKE_EN}\b"
    r"|\b(?:kya )?(?:aa?p|tum) .{0,80}(?:bana|likh|tay?yar)\w*(?: kar)? (?:sakt|de|do|d[ei])|آپ.{0,80}(?:بنا|لکھ|تیار)", re.I)


def asks_for_document(message: str) -> bool:
    """an order for a paper ("draft me an affidavit for a lost CNIC"), not a question about one ("is an affidavit needed?")"""
    text = plain(message)
    if not text or len(text) > MAX_MESSAGE:
        return False
    if not (_ASK_EN.search(text) or _ASK_RU.search(text) or _ASK_UR.search(text)):
        return False
    return not _QUESTION.search(text) or bool(_ORDER.search(text))


# --- which document? ---------------------------------------------------------------------------------------------------

# what people write -> the words the templates' titles and keywords use. Each pattern adds its words to the message's own.
_SAID: tuple[tuple[str, str], ...] = (
    (r"\bhal[a]?f ?na[a]?ma[h]?\b|\bbayan[- ]?e?[- ]?hal[a]?fi\b|حلف ?نام|بیان حلفی|ایفیڈیوٹ", "affidavit"),
    (r"\bshana?kht\w*(?: card)?\b|\bn\.?i\.?c\b|\bid(?:entity)? card\b|شناختی|آئی ڈی کارڈ", "cnic"),
    (r"\bloss\b|\bgum\w*\b|\bkho\w* (?:gaya|gayi|gai|giya)\b|\bmisplaced?\b|\bstolen\b|\bchori\b|گم|کھو|چوری", "lost"),
    (r"\bkira[y]?a?\w*\b|\brent(?:al|ed)?\b|\blease\b|\btenan\w+\b|\blandlord\b|\bmakan malik\b|کرای", "tenancy rent landlord tenant"),
    (r"\bnaam\b.{0,30}\b(?:ghalat|galat|theek|durust|sahi|tabdeel|correct)\w*|\bname\b.{0,40}\b(?:wrong|correct\w*|change|spell\w*|mistake)\b|\b(?:correct|change|wrong|misspel\w+)\b.{0,30}\bname\b|نام.{0,30}(?:غلط|درست|تصحیح|تبدیل)", "name correction"),
    (r"\b(?:walid|abbu|abba|baap|father)(?: ?'?s?| ka| ke| ki)? (?:naam|name)\b|والد کا نام|ولدیت", "father name"),
    (r"\bpaida\w*\b|\bbirth\b|\bborn\b|پیدائش", "birth"),
    (r"\bwafat\b|\bmaut\b|\binteqal\b|\bdeath\b|\bdied\b|\bdeceased\b|\bpassed away\b|وفات|موت|انتقال", "death deceased"),
    (r"\bnikah?\b|\bshaadi\b|\bshadi\b|\bmarriage\b|\bmarried\b|نکاح|شادی", "marriage nikah"),
    (r"\bamdan[iy]\b|\btankh?wah?\b|\bsalary\b|\bearnings?\b|آمدن|تنخواہ", "income salary"),
    (r"\b(?:tankh?wah?|salary|wages?|mazdoori|ujrat)\b.{0,40}\b(?:na|nahi|nahin|nai|not|unpaid|band|ruk\w*|held|late|due)\b|\b(?:unpaid|held|pending|due) (?:salary|wages?)\b|\b(?:mazdoori|ujrat)\b|(?:تنخواہ|اجرت|مزدوری).{0,40}(?:نہیں|بند|روک)", "unpaid wages employer"),
    (r"\bqabz\w*\b|\bpossession\b|قبض", "possession"),
    (r"\bmal[i]?kiy[a]?t\b|\bmalik\b|\bowner\w*\b|ملکیت", "ownership owner property"),
    (r"\bwaris\w*\b|\bwirasat\w*\b|\bwarasat\w*\b|\bheirs?\b|\binherit\w*\b|وارث|ورثا|وراثت", "heirs heirship succession inheritance"),
    (r"\bbij[l]?[iy]\b|\bgas\b|\belectric\w*\b|\bmeter\b|\bpani\b|\bwater\b|\bwapda\b|بجلی|گیس|میٹر", "utility connection electricity"),
    (r"\bthana\b|\bthanay\b|\bpolice\b|\bf\.?i\.?r\b|پولیس|تھان|ایف ?آئی ?آر", "police"),
    (r"\bshikaya?t\b|\bcomplain\w*\b|شکایت", "complaint"),
    (r"\bdu[k]?kandar\b|\bdukaan?dar\b|\bshop ?keeper\b|\bseller\b|\bdefective\b|\brefund\b|\bwarranty\b|\bkharab\b|\bonline order\b|دکاندار|خراب", "consumer defective refund"),
    (r"\bqarz\w*\b|\bkar[z]\b|\bloan\b|\budhaa?r\b|قرض|ادھار", "loan"),
    (r"\bkarobar\w*\b|\bbusiness\b|\bdu[k]?kan\b|\bshop\b|کاروبار|دکان", "business"),
    (r"\bsharaka?t\b|\bsharik\b|\bpartner\w*\b|شراکت|پارٹنر", "partnership partners"),
    (r"\bsanad\b|\bdegree\b|\bmarks? ?sheet\b|\bmatric\b|\bcertificate\b|سند|ڈگری", "certificate"),
    (r"\bche(?:que|ck)\b|چیک", "cheque dishonour bounced"),
    (r"\bkhul[a]?\b|\bkhula[a]?\b|خلع", "khula dissolution marriage"),
    (r"\bnan ?(?:o|-?e-?)? ?nafqa\w*\b|\bkharch[ae]\b|\bmaintenance\b|نان ?و? ?نفقہ|خرچ", "maintenance"),
    (r"\bzamanat\b|\bbail\b|ضمانت", "bail"),
    (r"\bvakalat ?nama\b|\bwakalat ?nama\b|وکالت ?نام", "vakalatnama advocate"),
    (r"\bmukhtar ?(?:nama|e ?aam)\b|\bpower of attorney\b|مختار", "power attorney"),
    (r"\bt[a]?qse?e?m\b|\bbatw?ara\b|\bpartition\b|تقسیم|بٹوار", "partition property"),
    (r"\bmohtasi[b]\b|\bombudsman\b|محتسب", "ombudsman mohtasib"),
    (r"\bmaloomaa?t\b|\bright to (?:information|know)\b|\brti\b|معلومات تک رسائی", "information request"),
    (r"\bharass?\w*\b|\bblack ?mail\w*\b|\bcyber\w*\b|\bfia\b|\bhacked?\b|\bfake (?:id|account|profile)\b|بلیک میل|ہراس|سائبر", "cybercrime harassment online"),
    (r"\bnotice\b|نوٹس", "legal notice"),
)
_SAID_RX = tuple((re.compile(p, re.I), words) for p, words in _SAID)
_STOP = frozenset("a an the i me my we us our you your he his she her it its they of for to in on at by with and or from as is are was "
                  "be been has have had need want make draft write prepare create generate please plz help get give would like "
                  "document template form format sample some any this that about because ka ke ki ko se hai hain ho mein main "
                  "mujhe mera meri mere ek aur bana banao do de likh likho chahiye liye wala karna kar name".split())
_KIND_WORDS = {"affidavit": {"affidavit"}, "agreement": {"agreement", "contract", "deed"}, "legal_notice": {"notice"},
               "complaint": {"complaint"}, "petition_or_pleading": {"petition", "plaint", "suit", "application"},
               "application_or_letter": {"application", "letter"}, "form": {"form", "application"},
               "declaration_undertaking": {"declaration", "undertaking", "guarantee"}}
_GENERIC = {"affidavit": "general-affidavit"}


def _stem(word: str) -> str:
    return word[:-1] if len(word) > 4 and word.endswith("s") and not word.endswith("ss") else word


def _words(text: str) -> set[str]:
    return {_stem(w) for w in re.findall(r"[a-z]+", text.lower().replace("'s", ""))} - _STOP


@dataclass(frozen=True)
class Match:
    templates: tuple                       # best first, at most five
    clear: bool                            # the first one is what was asked for


def match(templates: Sequence, message: str) -> Match:
    """The served templates that fit the message. A word counts for more the fewer templates use it, so "affidavit", which
    half of them are, decides little and "nikah" decides much."""
    text = plain(message)
    said = _words(text)
    for rx, words in _SAID_RX:
        if rx.search(text):
            said |= {_stem(w) for w in words.split()}
    weights = []                                # per template: word -> 3 title, 2 keywords, 1 purpose
    for t in templates:
        m, w = t.meta, {}
        for source, n in ((m["purpose"], 1.0), (" ".join(m["keywords"]), 2.0), (m["title"], 3.0)):
            for word in _words(source):
                w[word] = max(w.get(word, 0.0), n)
        weights.append(w)
    seen = {word: sum(word in w for w in weights) for word in said}
    idf = {word: math.log((len(templates) + 1) / n) for word, n in seen.items() if n}
    scored = []
    for t, w in zip(templates, weights):
        score = sum(idf[word] * w[word] for word in said if word in w)
        kinds = _KIND_WORDS.get(t.meta["document_kind"], set())
        asked_kinds = {k for k, ws in _KIND_WORDS.items() if ws & said}
        if asked_kinds and t.meta["document_kind"] not in asked_kinds:
            score *= 0.5                        # a notice asked for is not an affidavit, whatever they are both about
        # the words of its own title the message does not hold: "Loan Undertaking Affidavit" for "loan application"
        title = _words(t.meta["title"]) - kinds
        if title:
            score *= 0.6 + 0.4 * len(title & said) / len(title)
        scored.append((score, t.meta["title"], t))
    scored.sort(key=lambda x: (-x[0], x[1]))
    subject = said - set().union(*_KIND_WORDS.values()) - {"legal"}
    if not (subject & set(idf)):                # only the kind is named: "make me an affidavit"
        kind = next((k for k, ws in _KIND_WORDS.items() if ws & said), None)
        same = [t for t in templates if t.meta["document_kind"] == kind]
        first = [t for t in same if t.meta["id"] == _GENERIC.get(kind)]
        best = [t for s, _, t in scored if t in same and t not in first]
        return Match(tuple((first + best)[:5]), False)
    top = scored[0][0]
    if top < 4.0:
        return Match((), False)
    near = tuple(t for s, _, t in scored if s >= max(4.0, 0.55 * top))[:5]
    return Match(near, len(scored) < 2 or scored[1][0] < 0.72 * top)


def related(templates: Sequence, message: str) -> tuple:
    """For a question about the law: the papers here that it is plainly about, to be offered beneath its answer. Either the
    message names a paper, or it holds every word of a template's title but its kind ("my CNIC is lost, what do I do")."""
    text = plain(message)
    found = match(templates, text)
    if re.search(rf"\b{_NOUN_EN}\b|\b{_NOUN_RU}\b|{_NOUN_UR}", text, re.I) and (found.clear or len(found.templates) < 5):
        return found.templates[:3]
    said = _words(text)
    for rx, words in _SAID_RX:
        if rx.search(text):
            said |= {_stem(w) for w in words.split()}

    def whole(t) -> bool:
        title = _words(t.meta["title"]) - _KIND_WORDS.get(t.meta["document_kind"], set())
        title = {"lost" if w == "loss" else w for w in title}
        return len(title) >= 2 and title <= said
    return tuple(t for t in found.templates if whole(t))[:3]


_AREAS = {"punjab": "Punjab", "sindh": "Sindh", "kp": "Khyber Pakhtunkhwa", "balochistan": "Balochistan", "ict": "Islamabad",
          "ajk": "Azad Jammu and Kashmir", "gb": "Gilgit-Baltistan"}


def elsewhere(template, message: str) -> str | None:
    """D-473: why a paper written for one area's law is not begun for a message about another area, or None. Only when every
    place the message names is in one other area: "I live in Karachi, the flat is in Lahore" begins the Punjab paper."""
    area = getattr(template, "area", None)
    if not area:
        return None
    from nizam.retrieval.places import places
    text = plain(message)
    named = places(text) or places(text.title())       # the gazetteer is case-sensitive; "karachi" is Karachi here
    there = {t for _, t in named}
    if len(there) != 1 or area in there or not there <= set(_AREAS):
        return None
    place, where = named[0][0], _AREAS[there.pop()]
    at = where if place.lower() == where.lower() else f"{place}, in {where}"
    return (f"This paper is written for the law of {_AREAS[area]}. You wrote about {at}, where the law on it can be different, so it is not "
            f"filled in here. There is no paper of this kind for {where} yet.")


# --- the values --------------------------------------------------------------------------------------------------------

_CNIC = re.compile(r"(?<!\d)(\d{5})[- ]?(\d{7})[- ]?(\d)(?!\d)")
_PHONE = re.compile(r"(?<![\d-])(?:\+?92|0)[- ]?3\d{2}[- ]?\d{3}[- ]?\d{4}(?![\d-])")
_MONTHS = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
_DMY = re.compile(r"(?<!\d)(\d{1,2})[./ -](\d{1,2})[./ -](\d{4})(?!\d)")
_YMD = re.compile(r"(?<!\d)(\d{4})[./-](\d{1,2})[./-](\d{1,2})(?!\d)")
_D_MONTH = re.compile(r"(?<!\d)(\d{1,2})(?:st|nd|rd|th)?(?: of)?[ -]([a-z]{3,9})\.?,?[ -](\d{4})(?!\d)", re.I)
_MONTH_D = re.compile(r"\b([a-z]{3,9})\.? (\d{1,2})(?:st|nd|rd|th)?,? (\d{4})(?!\d)", re.I)
_AMOUNT = re.compile(r"(?<![\d.,])(\d[\d,]*(?:\.\d+)?)\s*(lakhs?|lacs?|crores?|karor|thousand|hazaa?r|million|k)?\b", re.I)
_TIMES = {"lakh": 100_000, "lac": 100_000, "crore": 10_000_000, "karor": 10_000_000, "thousand": 1000, "hazar": 1000,
          "hazaar": 1000, "million": 1_000_000, "k": 1000}
_URDU = re.compile(r"[؀-ۿ]")
SKIP = re.compile(r"^(?:skip|none|n/?a|no(?:ne)?|nil|leave (?:it )?(?:blank|empty)|(?:i )?(?:don'?t|do not) (?:know|have)(?: (?:it|one|this|that))?"
                  r"|pata nahi[n]?|nahi[n]?(?: pata| hai)?|chhor do|معلوم نہیں|نہیں)\.?$", re.I)
_LEAD = re.compile(r"^(?:(?:my|his|her|the|our) (?:full |own )?[\w' ]{0,40}? (?:is|are|was)|it(?:'s| is| was)|i am|i'm|this is"
                   r"|mera(?: poora)? naam|mere walid ka naam)[: ]+", re.I)


def _date(y: int, m: int, d: int) -> str | None:
    try:
        return date(y, m, d).isoformat()
    except ValueError:
        return None


def read_date(text: str, today: date) -> str | None:
    """the one date a text gives, as YYYY-MM-DD; day before month, as dates are written in Pakistan. Two dates: none."""
    t = plain(text)
    found = [_date(int(m[1]), int(m[2]), int(m[3])) for m in _YMD.finditer(t)]
    found += [_date(int(m[3]), int(m[2]), int(m[1])) for m in _DMY.finditer(t)]
    found += [_date(int(m[3]), _MONTHS[m[2][:3].lower()], int(m[1])) for m in _D_MONTH.finditer(t) if m[2][:3].lower() in _MONTHS]
    found += [_date(int(m[3]), _MONTHS[m[1][:3].lower()], int(m[2])) for m in _MONTH_D.finditer(t) if m[1][:3].lower() in _MONTHS]
    if not found:
        if re.search(r"\b(?:today|aaj)\b|آج", t, re.I):
            return today.isoformat()
        if re.search(r"\byesterday\b", t, re.I):
            return (today - timedelta(days=1)).isoformat()
    found = list(dict.fromkeys(found))
    return found[0] if len(found) == 1 else None


def read_amounts(text: str) -> list[str]:
    out = []
    for m in _AMOUNT.finditer(plain(text)):
        unit = (m[2] or "").lower()
        n = float(m[1].replace(",", "")) * _TIMES.get(unit.rstrip("s") or "-", 1)
        out.append(str(int(n)) if n == int(n) else str(n))
    return out


def normal(f: Mapping[str, Any], text: str, today: date) -> str | None:
    """one reply as this field's value, in the form the template wants, or None when it does not hold one"""
    t = plain(text)
    kind = f["type"]
    if kind == "cnic":
        found = list(dict.fromkeys("-".join(m.groups()) for m in _CNIC.finditer(t)))
        return found[0] if len(found) == 1 else None
    if kind == "phone":
        found = list(dict.fromkeys(re.sub(r"[- ]", "", m.group(0)) for m in _PHONE.finditer(t)))
        if len(found) != 1:
            return None
        return "0" + found[0][2:] if found[0].startswith("92") else found[0]
    if kind == "date":
        return read_date(t, today)
    if kind == "number":
        found = list(dict.fromkeys(read_amounts(t)))
        return found[0] if len(found) == 1 else None
    if kind == "multiline":
        return "\n".join(" ".join(line.split()) for line in (text or "").strip().splitlines() if line.strip()) or None
    return _LEAD.sub("", t).strip(" .،۔") or None


_TODAY_FIELD = re.compile(r"^(?:date|today'?s date|date of (?:signing|the (?:notice|complaint|application|declaration|letter|petition|affidavit|agreement))"
                          r"|(?:notice|complaint|application|letter|signing) date)$", re.I)


@dataclass
class Taken:
    values: dict[str, str] = field(default_factory=dict)
    check: set[str] = field(default_factory=set)           # read by the model or from Urdu: the person is asked to look
    problems: dict[str, str] = field(default_factory=dict)
    skipped: set[str] = field(default_factory=set)
    read_by: str = "rules"


ModelReader = Callable[[Sequence[Mapping[str, Any]], str], Mapping[str, str]]


def _put(out: Taken, f: Mapping[str, Any], value: str | None, check: bool = False) -> bool:
    if value is None:
        return False
    wrong = validate_value(f, value)
    if wrong:
        out.problems[f["key"]] = wrong
        return False
    out.values[f["key"]] = value
    out.problems.pop(f["key"], None)
    if check:
        out.check.add(f["key"])
    return True


_WANTS = {"cnic": "Write the 13 digits of the CNIC, like 12345-1234567-1.", "phone": "Write a number like 03001234567.",
          "date": "Write one date, like 5 March 2026.", "number": "Write one number."}


IN_ENGLISH = "This document is in English. Please write this in English letters, as it is on the CNIC or the record."


def _rule_single(f: Mapping[str, Any], message: str, today: date) -> tuple[str | None, str | None]:
    """(value, problem) for a reply to one question"""
    value = normal(f, message, today)
    if value is None:
        return None, _WANTS.get(f["type"], "Write this detail.")
    if f["type"] in ("text", "multiline") and _URDU.search(value):
        return None, IN_ENGLISH
    return value, None


def take(fields: Sequence[Mapping[str, Any]], message: str, have: Mapping[str, str], asked: Sequence[str], today: date,
         reader: ModelReader | None = None) -> Taken:
    """What this message adds to the form. `asked` are the fields the last reply asked for; `reader` is the model's, or None
    while it is down."""
    by_key = {f["key"]: f for f in fields}
    want = [by_key[k] for k in asked if k in by_key]
    out = Taken()
    text = plain(message)
    if not text:
        return out
    if want and SKIP.match(text):
        out.skipped = {f["key"] for f in want}
        return out

    lines = [x for x in (message or "").splitlines() if x.strip()]
    if len(want) == 1:
        f = want[0]
        value, problem = _rule_single(f, message, today)
        # a reply with other details in it ("Ali Khan, my CNIC is 35202...") is read whole by the model
        other = f["type"] in ("text", "multiline") and (_CNIC.search(text) or _PHONE.search(text) or (_LEAD.match(text) is None and len(text) > 160 and f["type"] == "text"))
        if value is not None and not (other and reader):
            _put(out, f, value)
            return out
        if reader is None:
            out.problems[f["key"]] = problem or _WANTS.get(f["type"], "Write this detail.")
            return out
    elif len(want) > 1 and len(lines) == len(want):            # one line for each thing asked, in the order asked
        given = [_rule_single(f, x, today) for f, x in zip(want, lines)]
        if all(v is not None and validate_value(f, v) is None for (v, _), f in zip(given, want)):
            for f, (v, _) in zip(want, given):
                out.values[f["key"]] = v
            return out

    if reader is not None:
        read = reader(fields, message)
        if read:
            out.read_by = "model"
        for key, raw in read.items():
            f = by_key.get(key)
            if f is not None:
                value = normal(f, raw, today) if f["type"] not in ("text", "multiline") else raw.strip()
                if value and _URDU.search(value):
                    out.problems[key] = IN_ENGLISH
                    continue
                _put(out, f, value, check=f["type"] in ("text", "multiline"))
    if not out.values:
        # by rule alone: a CNIC, a phone number or a date that only one unfilled field can hold
        for kind in ("cnic", "phone", "date"):
            free = [f for f in (want or fields) if f["type"] == kind and f["key"] not in have and (want or f["required"])]
            if kind == "date":
                free = [f for f in free if not _TODAY_FIELD.match(f["label"])]
            if len(free) == 1:
                _put(out, free[0], normal(free[0], message, today), check=True)
        for f in want:
            if f["key"] not in out.values and f["key"] not in out.problems and len(want) == 1:
                out.problems[f["key"]] = _rule_single(f, message, today)[1] or _WANTS.get(f["type"], "Write this detail.")
    return out


def dated_today(fields: Sequence[Mapping[str, Any]], have: Mapping[str, str], today: date) -> dict[str, str]:
    """the day the paper is made, filled as today and shown to the person, who can change it"""
    return {f["key"]: today.isoformat() for f in fields
            if f["type"] == "date" and f["required"] and f["key"] not in have and _TODAY_FIELD.match(f["label"])}


def next_asked(fields: Sequence[Mapping[str, Any]], have: Mapping[str, str], skipped: Sequence[str], with_model: bool) -> list[Mapping]:
    """the next details to ask for: in the form's own order, together while the model can read them apart, and a long
    account of what happened always on its own"""
    left = [f for f in fields if f["required"] and f["key"] not in have and f["key"] not in set(skipped)]
    if not left or not with_model or left[0]["type"] == "multiline":
        return left[:1]
    out = []
    for f in left[:ASK_WITH_MODEL]:
        if f["type"] == "multiline":
            break
        out.append(f)
    return out
