"""Urdu explanations of a verified answer, each one checked against its English before it is shown (D-367).

    u = explain(answer, provider, reading_level)      # answer: a VerifiedAnswer, already through T0, T1 and T4
    u.shown("B1.C1") -> Urdu text | None

docs/13 §9.1: "One grounded payload drives both languages ... A parity failure with legal effect blocks that language.
The interface may state 'translation under review' but may not silently fall back to a different legal claim."
docs/05 §12.2: "Urdu explanation strengthens duty or removes exception -> Bilingual verifier rejection." docs/08 §6.1:
only explanation is in Urdu; statutory text is shown verbatim in its enacted language.

So the English answer is written and checked exactly as it is for an English reader (the writer's prompt is the same;
its citations and quotes come from records, INV-1). One more call then writes each verified claim and each question
to the reader in Urdu, on the base model, with no adapter (the adapter learnt English answers; the courtroom and
judgment summaries run on the base too). Every Urdu text then faces `parity()`, a deterministic check, the bilingual
counterpart of T1. The Urdu text must keep the English claim's numbers and units. It must keep its negation, and its
duty or permission. It must keep its exception, condition and "only". It must add none of these, add no advice, and
pass T0's own INV-1 rules.
A text that fails is not shown: its claim is shown in its verified English, with the reason kept. Nothing here can
change what the answer says in English, and an Urdu text never reaches a reader unchecked.

This is an automated check of the markers of legal force, not a bilingual lawyer's review: docs/13 §9.1 asks for
independent bilingual reviewers, which stay open (DECISION-LOG, open questions).
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field

from nizam.generation import t0, t1
from nizam.generation.contracts import ProviderCompletion, ProviderFailure, ProviderRequest

URDU_POLICY_VERSION = "nizam.urdu/1"
URDU_SCHEMA_VERSION = "nizam.urdu.schema/1"
BILINGUAL_VERSION = "nizam.bilingual/2"
URDU_MAX_TOKENS = 6000            # 20 claims and 3 questions of up to 400 characters each, in Urdu, never cut
MAX_URDU_CHARS = 1000

SYSTEM = """You explain statements of Pakistani law in Urdu, for a reader who reads Urdu more easily than English.

Each statement you are given has already been checked against the law's own text. Write each one's meaning in Urdu.
You add no law and you give no advice. Some items are questions to the reader; they stay questions.

For every item:
1. Say exactly what the English says, no more and no less. Keep every person, act, condition, exception and limit.
2. Keep its force. A duty stays a duty ("لازم ہے", "... کرے گا"). A permission stays a permission ("... کر سکتا ہے").
   A prohibition stays a prohibition ("نہیں کر سکتا", "ممنوع ہے"). Never turn "may" into "must", or "must" into "may".
3. Keep every "not", "no", "without", "unless", "except", "only", "if" and "subject to" ("نہیں", "بغیر", "جب تک ... نہ",
   "سوائے", "صرف", "اگر", "کے تابع"). Add none the English does not have.
4. Write every number in digits (3, 500, 10,000), with its unit in Urdu (سال، مہینے، دن، روپے، فیصد). Add no number.
5. Write no section, Article, clause or rule number, no law's year or number, no date, no web address and no quotation
   marks. Keep the name of a law, an office or a court in English, as the statement writes it.
6. Write as information about the law ("قانون کے مطابق ..."). Never advise the reader ("آپ کو ... چاہیے").

Reply with JSON only: {"items": [{"id": "...", "ur": "..."}]}, one item for every id you are given, in the same order."""

_LEVEL = {"citizen": "Use plain words a reader without legal training understands; keep a legal term only with its "
                     "meaning in plain words.",
          "student": "Use plain Urdu; keep the legal term in Urdu where one is in common use.",
          "lawyer": "Keep the legal terms; the reader is a lawyer.",
          "judge": "Keep the legal terms; the reader is a judge."}


# ------------------------------------------------------------------------------------------------ the call

@dataclass(frozen=True)
class UrduItem:
    id: str                          # "B1.C2" for a claim, "F1" for a question to the reader
    en: str                          # the verified English
    ur: str | None                   # the model's Urdu, as written (None: not written)
    verdict: str                     # pass | reject
    reason: str | None = None


@dataclass(frozen=True)
class UrduResult:
    items: tuple                     # UrduItem, the answer's order
    prompt_sha256: str
    failure: str | None = None       # a failure code when no item could be read (PROVIDER_UNAVAILABLE, TRUNCATED, ...)
    detail: str = ""
    completion: ProviderCompletion | None = None
    ms: int | None = None

    def shown(self, item_id: str) -> str | None:
        for it in self.items:
            if it.id == item_id:
                return it.ur if it.verdict == "pass" else None
        return None

    def record(self) -> dict:
        """what the INV-3 record keeps: the prompt's hash, the reply verbatim, every item's verdict"""
        c = self.completion
        return dict(policy=URDU_POLICY_VERSION, schema=URDU_SCHEMA_VERSION, check=BILINGUAL_VERSION,
                    prompt_sha256=self.prompt_sha256, failure=self.failure, detail=self.detail,
                    completion=(dict(text=c.text, finish=c.finish, model=c.model, usage=c.usage) if c else None),
                    items=[dict(id=i.id, en=i.en, ur=i.ur, verdict=i.verdict, reason=i.reason) for i in self.items],
                    ms=self.ms)


def sources(answer) -> list[tuple[str, str]]:
    """[(id, English)]: every verified claim, then every question to the reader, in the answer's order"""
    out = [(f"{b.block_id}.{c.claim_id}", c.text) for b in answer.blocks for c in b.claims]
    out += [(str(f[0]), str(f[1])) for f in answer.missing_facts]
    return out


def schema(ids: list[str]) -> dict:
    return {"$schema": "https://json-schema.org/draft/2020-12/schema", "$id": URDU_SCHEMA_VERSION,
            "type": "object", "additionalProperties": False, "required": ["items"],
            "properties": {"items": {
                "type": "array", "minItems": len(ids), "maxItems": len(ids),
                "items": {"type": "object", "additionalProperties": False, "required": ["id", "ur"],
                          "properties": {"id": {"enum": list(ids)},
                                         "ur": {"type": "string", "minLength": 1, "maxLength": MAX_URDU_CHARS}}}}}}


def messages(items: list[tuple[str, str]], reading_level: str) -> tuple:
    user = (_LEVEL.get(reading_level, _LEVEL["citizen"]) + "\n\nItems:\n"
            + json.dumps([dict(id=i, en=t) for i, t in items], ensure_ascii=False, indent=1))
    return (dict(role="system", content=SYSTEM), dict(role="user", content=user))


def prompt_sha256(msgs: tuple, sch: dict) -> str:
    return hashlib.sha256(json.dumps(dict(policy=URDU_POLICY_VERSION, messages=msgs, schema=sch),
                                     ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def read_reply(text: str, ids: list[str], refused: dict | None = None) -> dict:
    """{id: Urdu} from the reply; raises t0.T0Error on anything the schema forbids.

    bilingual/2 (D-378): an id written twice no longer withholds the whole reply. The same text twice is one item. An
    id given two different texts cannot say which is its own: that id is refused ("id_repeated"), and because a
    repeated id may mean the labels slipped, every other item is then taken only where it stands at its own place in
    the order asked ("id_misplaced" otherwise). `refused`, when given, receives {id: reason}."""
    obj = t0.parse(text)
    if set(obj) != {"items"} or not isinstance(obj["items"], list):
        raise t0.T0Error("SCHEMA_INVALID", "the reply is not {items: [...]}")
    seq: list[tuple[str, str]] = []
    for it in obj["items"]:
        if not isinstance(it, dict) or set(it) != {"id", "ur"} or not isinstance(it["ur"], str):
            raise t0.T0Error("SCHEMA_INVALID", "an item is not {id, ur}")
        if it["id"] not in ids:
            raise t0.T0Error("SCHEMA_INVALID", f"unknown id {it['id']!r}")
        if not it["ur"].strip() or len(it["ur"]) > MAX_URDU_CHARS:
            raise t0.T0Error("SCHEMA_INVALID", f"{it['id']}: empty or longer than {MAX_URDU_CHARS}")
        if (it["id"], it["ur"]) not in seq:                  # the same text twice is one item
            seq.append((it["id"], it["ur"]))
    count: dict[str, int] = {}
    for i, _ in seq:
        count[i] = count.get(i, 0) + 1
    repeated = {i for i, n in count.items() if n > 1}
    got: dict[str, str] = {}
    out_refused: dict[str, str] = {}
    for k, (i, ur) in enumerate(seq):
        if i in repeated:
            out_refused[i] = "id_repeated"
        elif repeated and (k >= len(ids) or ids[k] != i):
            out_refused[i] = "id_misplaced"
        else:
            got[i] = ur
    if refused is not None:
        refused.update(out_refused)
    return got


def judge_items(items: list[tuple[str, str]], got: dict, refused: dict | None = None) -> tuple:
    out = []
    for i, en in items:
        ur = got.get(i)
        if ur is None:
            out.append(UrduItem(i, en, None, "reject", (refused or {}).get(i, "not_written")))
            continue
        why = parity(en, ur, question=not i.startswith("B"))
        out.append(UrduItem(i, en, ur, "reject" if why else "pass", why))
    return tuple(out)


def explain(answer, provider, reading_level: str = "citizen", max_tokens: int = URDU_MAX_TOKENS) -> UrduResult:
    """one call, no retry and no repair prompt (docs/05 §7); every item judged by parity()"""
    import time
    items = sources(answer)
    ids = [i for i, _ in items]
    sch, msgs = schema(ids), messages(items, reading_level)
    sha = prompt_sha256(msgs, sch)

    def withheld(code, detail, completion=None, ms=None):
        return UrduResult(items=tuple(UrduItem(i, en, None, "reject", code) for i, en in items), prompt_sha256=sha,
                          failure=code, detail=detail, completion=completion, ms=ms)

    t = time.perf_counter()
    out = provider.complete(ProviderRequest(messages=msgs, json_schema=sch, schema_version=URDU_SCHEMA_VERSION,
                                            max_tokens=max_tokens, temperature=0.0,
                                            prefix_cache_key=f"{URDU_POLICY_VERSION}|{URDU_SCHEMA_VERSION}"))
    ms = round((time.perf_counter() - t) * 1000)
    if isinstance(out, ProviderFailure):
        code = out.code if out.code in ("PROVIDER_REFUSAL", "TRUNCATED") else "PROVIDER_UNAVAILABLE"
        return withheld(code, f"{out.code}: {out.detail}", ms=ms)
    if not isinstance(out, ProviderCompletion):
        return withheld("PROVIDER_UNAVAILABLE", f"the provider returned {type(out).__name__}", ms=ms)
    if out.finish != "stop":
        code = {"length": "TRUNCATED", "refusal": "PROVIDER_REFUSAL"}.get(out.finish, "PROVIDER_UNAVAILABLE")
        return withheld(code, f"finish reason {out.finish!r}", out, ms)
    refused: dict = {}
    try:
        got = read_reply(out.text, ids, refused)
    except t0.T0Error as e:
        return withheld(e.code, e.detail, out, ms)
    return UrduResult(items=judge_items(items, got, refused), prompt_sha256=sha, completion=out, ms=ms)


def rejudge(recorded: dict) -> list[tuple]:
    """replay: the recorded reply re-read and every item re-judged by today's parity(); [(id, verdict, reason)]"""
    items = [(i["id"], i["en"]) for i in recorded.get("items") or ()]
    c = recorded.get("completion")
    if recorded.get("failure") or not c:
        return [(i, "reject", recorded.get("failure")) for i, _ in items]
    refused: dict = {}
    try:
        got = read_reply(c["text"], [i for i, _ in items], refused)
    except t0.T0Error as e:
        return [(i, "reject", e.code) for i, _ in items]
    return [(x.id, x.verdict, x.reason) for x in judge_items(items, got, refused)]


# ------------------------------------------------------------------------------------------------ the parity check

_DIACRITICS = re.compile("[\\u064B-\\u065F\\u0670\\u06D6-\\u06ED\\u200C\\u200D\\u200E\\u200F]")
_LETTER_FIX = str.maketrans({"ي": "ی", "ى": "ی", "ك": "ک", "ۂ": "ہ", "ة": "ہ", "٬": ",", "٫": ".", "،": "، "})
_UR_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def norm_ur(s: str) -> str:
    return re.sub(r"\s+", " ", _DIACRITICS.sub("", (s or "").translate(_LETTER_FIX).translate(_UR_DIGITS))).strip()


def _w(*words: str) -> str:
    """an alternation of whole Urdu words (Urdu letters are \\w; diacritics are removed first)"""
    return r"(?<!\w)(?:" + "|".join(sorted(words, key=len, reverse=True)) + r")(?!\w)"


# numbers: the prompt asks for digits; number words count only before a scale or a unit (so "ایک شخص", "a person",
# and "دو" as "give" are no number), as T1 reads the reader's Urdu (D-352)
_UR_ONES = {k: v for k, v in t1._UR_ONES.items() if re.search(r"[؀-ۿ]", k)}
_UR_ONES.update({"اکیس": 21, "بائیس": 22, "تئیس": 23, "چوبیس": 24, "پینتیس": 35, "پینتالیس": 45, "پچپن": 55})
_UR_ONES["صفر"] = 0                                         # bilingual/2: "صفر فیصد", zero per cent
_UR_SCALES = {"سو": 100, "ہزار": 1_000, "لاکھ": 100_000, "کروڑ": 10_000_000, "ارب": 1_000_000_000,
              "ملین": 1_000_000, "بلین": 1_000_000_000}
# bilingual/2: ordinals ("دسویں جماعت", class ten; "اکیسویں سالگرہ"), read where the English needs a number
_UR_ORDINALS = {"پہلا": 1, "پہلی": 1, "پہلے": 1, "دوسرا": 2, "دوسری": 2, "دوسرے": 2, "تیسرا": 3, "تیسری": 3,
                "تیسرے": 3, "چوتھا": 4, "چوتھی": 4, "چوتھے": 4, "چھٹا": 6, "چھٹی": 6, "چھٹے": 6, "نواں": 9, "نویں": 9}
_UR_ORDINAL_END = re.compile(r"^(\w+?)(?:واں|ویں|وی)$")
_EN_ORD_UNITS = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8,
                 "ninth": 9, "tenth": 10, "eleventh": 11, "twelfth": 12, "thirteenth": 13, "fourteenth": 14,
                 "fifteenth": 15, "sixteenth": 16, "seventeenth": 17, "eighteenth": 18, "nineteenth": 19}
_EN_ORD_TENS = {"twentieth": 20, "thirtieth": 30, "fortieth": 40, "fiftieth": 50, "sixtieth": 60, "seventieth": 70,
                "eightieth": 80, "ninetieth": 90, "hundredth": 100}
_EN_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80,
            "ninety": 90}
_EN_ORDINAL = re.compile(r"\b(?:(" + "|".join(_EN_TENS) + r")[\s-])?(" + "|".join(list(_EN_ORD_UNITS) + list(_EN_ORD_TENS))
                         + r")\b", re.I)
_EN_TIMES = {"once": 1, "twice": 2, "thrice": 3, "duplicate": 2, "triplicate": 3, "quadruplicate": 4}
_EN_ONE_UNIT = re.compile(r"\b(?:a|an|one|each|every|per)\s+(?:year|month|week|day|hour)s?\b", re.I)


def _en_ordinals(en: str) -> tuple[set, set]:
    """({ordinal values} the English names, {the tens t1 reads inside a compound ordinal: 20 in "twenty-first"})"""
    vals, parts = set(), set()
    for m in _EN_ORDINAL.finditer(en):
        tens = _EN_TENS.get((m.group(1) or "").lower(), 0)
        unit = m.group(2).lower()
        vals.add(float(tens + _EN_ORD_UNITS.get(unit, _EN_ORD_TENS.get(unit, 0))))
        if tens:
            parts.add(float(tens))
    return vals, parts
_UR_UNITS = {"سال": "year", "برس": "year", "سالوں": "year", "برسوں": "year", "مہینے": "month", "مہینہ": "month",
             "مہینوں": "month", "ماہ": "month", "ہفتے": "week", "ہفتہ": "week", "ہفتوں": "week", "دن": "day",
             "دنوں": "day", "یوم": "day", "ایام": "day", "روز": "day", "گھنٹے": "hour", "گھنٹہ": "hour",
             "گھنٹوں": "hour", "روپے": "money", "روپیہ": "money", "روپوں": "money", "روپیے": "money",
             "فیصد": "percent"}
_UR_FRACTIONS = {"نصف": 0.5, "آدھا": 0.5, "آدھی": 0.5, "آدھے": 0.5}
_TOKEN = re.compile(r"\d+(?:[.,]\d+)*%?|[^\W\d_]+")


def urdu_quantities(text: str) -> set[tuple]:
    """{(value, unit or None)} an Urdu text states: digits (Urdu, Arabic-Indic or Western), digits or number words
    with a scale (ہزار، لاکھ), number words before a unit, and the fraction words"""
    toks = _TOKEN.findall(norm_ur(text))
    out: set[tuple] = set()
    i = 0
    while i < len(toks):
        t = toks[i]
        value = None
        if t[0].isdigit():
            pct = t.endswith("%")
            try:
                value = float(t.rstrip("%").replace(",", ""))
            except ValueError:
                value = None
            if value is not None and pct:
                out.add((value, "percent"))
                i += 1
                continue
        elif t in _UR_FRACTIONS:
            out.add((_UR_FRACTIONS[t], "fraction"))
        elif t == "تہائی" or t == "چوتھائی":
            n = {"ایک": 1, "دو": 2, "تین": 3}.get(toks[i - 1], 1) if i else 1
            out.add((round(n / (3 if t == "تہائی" else 4), 4), "fraction"))
        elif t in _UR_ONES and i + 1 < len(toks) and (toks[i + 1] in _UR_SCALES or toks[i + 1] in _UR_UNITS):
            value = float(_UR_ONES[t])
        if value is not None:
            j = i + 1
            last = None
            while j < len(toks) and toks[j] in _UR_SCALES:
                value *= _UR_SCALES[toks[j]]
                last = _UR_SCALES[toks[j]]
                j += 1
            while last and j < len(toks):                 # a smaller group after a scale adds to it
                t2 = toks[j]
                if t2[0].isdigit():
                    try:
                        part = float(t2.replace(",", ""))
                    except ValueError:
                        break
                elif t2 in _UR_ONES and j + 1 < len(toks) and (toks[j + 1] in _UR_SCALES or toks[j + 1] in _UR_UNITS):
                    part = float(_UR_ONES[t2])
                else:
                    break
                k, sub = j + 1, None
                while k < len(toks) and toks[k] in _UR_SCALES:
                    part *= _UR_SCALES[toks[k]]
                    sub = _UR_SCALES[toks[k]]
                    k += 1
                if part >= last:
                    break
                value += part
                last, j = sub, k
            unit = _UR_UNITS.get(toks[j]) if j < len(toks) else None
            out.add((value, unit))
            i = j
            continue
        i += 1
    return out


def _numbers(en: str, ur: str) -> str | None:
    eq = t1.quantities(en)
    uq = urdu_quantities(ur)
    ev = {round(v, 4) for v, _ in eq}
    uv = {round(v, 4) for v, _ in uq}
    # a bare "one" ("any one of them") may be "ایک" or nothing in Urdu; with a unit it is a number like any other
    need = {round(v, 4) for v, u in eq if not (v == 1.0 and u is None)}
    # bilingual/2: an English ordinal is a number ("the eighteenth anniversary" is "18ویں سالگرہ"; "twenty-first" is
    # 21, not the 20 inside it); "once", "twice", "triplicate" and "a year" are numbers the Urdu may write in digits
    ords, ord_parts = _en_ordinals(en)
    need = (need - {round(v, 4) for v in ord_parts}) | {round(v, 4) for v in ords if v > 1}
    ev |= {round(v, 4) for v in ords}
    ev |= {float(v) for w, v in _EN_TIMES.items() if re.search(rf"\b{w}\b", en, re.I)}
    if _EN_ONE_UNIT.search(en):
        ev.add(1.0)
    # a number the English needs may be spelt as a word anywhere ("دو یا زیادہ افراد"); an ADDED number is read only
    # from digits and from words before a scale or unit, so "ایک شخص" (a person) adds nothing
    words = _TOKEN.findall(norm_ur(ur))
    spelt = {round(float(_UR_ONES[w]), 4) for w in words if w in _UR_ONES}
    spelt |= {float(_UR_ORDINALS[w]) for w in words if w in _UR_ORDINALS}
    spelt |= {float(_UR_ONES[m.group(1)]) for w in words for m in [_UR_ORDINAL_END.match(w)]
              if m and m.group(1) in _UR_ONES}
    missing = sorted(need - uv - spelt)
    if missing:
        return f"number_missing: {missing[0]:g}"
    added = sorted(uv - ev)
    if added:
        return f"number_added: {added[0]:g}"
    for v, u in uq:
        if u is None or u == "fraction":
            continue
        units = {eu for evv, eu in eq if round(evv, 4) == round(v, 4)}
        if units and None not in units and u not in units:
            return f"unit_changed: {v:g} {sorted(units)[0]} -> {u}"
    return None


_EN_NEG = t1._NEGATION
_EN_FAILS = re.compile(r"\bfail(?:s|ed|ing|ure)?\s+to\b|\bomit(?:s|ted|ting)?\s+to\b|\brefus\w+|\bdefault\w*\b|"
                       r"\babsence\s+of\b|\bin\s+default\b|\bun(?:less|til)\b", re.I)
# "بنا" is "without" only before what it is without ("بنا اجازت"); before a helper or a pause it is the verb "made",
# "became" ("پسند بنا سکے", "موت کا سبب بنا،")
_UR_NEG = re.compile(_w("نہیں", "نہ", "مت", "بغیر", "ممنوع", "منع", "ہرگز", "ناممکن") + r"|(?<!\w)بنا(?!\w)(?!\s*(?:"
                     r"سک\w*|دیا|دی|دیے|دیں|لیا|لی|لیے|کر|ہے|ہیں|تھا|تھی|تھے|ہو|ہوا|ہوئی|ہوں|رہا|رہی|رہے|گیا|گئی|گئے|"
                     r"پر|[،۔,.;؛)]|$))")
_UR_UNLESS = re.compile(r"(?<!\w)جب\s+تک(?:(?![۔.؛;])[\s\S]){0,120}?(?<!\w)(?:نہ|نہیں)(?!\w)")
_UR_NOT_ONLY = re.compile(r"(?<!\w)نہ\s+صرف(?!\w)")
_EN_NOT_ONLY = re.compile(r"\bnot\s+only\b", re.I)
_EN_HARMLESS = t1._NEG_HARMLESS          # "whether or not", "not only", "not limited to"

# bilingual/2 (D-377, urdu1's refusals read pair by pair): a noun or an adjective is no duty ("marital obligations", "an
# essential term"); "چاہیے" ("ہونا چاہیے", must be) and the plural "ذمہ داریاں" carry one
_EN_DUTY = re.compile(t1._OBLIGATION.pattern + r"|\b(?:required|necessary|compulsory|obliged|"
                      r"obligated|under\s+an?\s+obligation|"
                      r"(?:is|are|be|has|have)\s+(?:the\s+|a\s+|an\s+|his\s+|her\s+|its\s+|their\s+)?(?:duty|obligation)|"
                      r"duty\s+to|"
                      r"needs?\s+to|(?:is|are|be)\s+essential|essential\s+(?:that|to|for)|bound\s+to)\b", re.I)
_EN_DUTY_NOT = re.compile(r"\b(?:shall|must|is\s+bound\s+to|are\s+bound\s+to)\s+not\b", re.I)
_UR_DUTY = re.compile(_w("لازم", "لازمی", "ضروری", "پابند", "واجب", "فرض", "ہوگا", "ہوگی", "ہونگے", "ہوں گے",
                         "لازماً", "لازما", "ذمہ داری", "ذمہ داریاں", "ذمہ داریوں", "ذمہ دار", "چاہیے", "چاہئے",
                         "چاہیئے", "چاہییں", "چاہئیں") + r"|(?:گا|گی|گے)(?!\w)|" +
                     # "has to" as an infinitive with "to be" ("جانچنا ہے", "رائے بنانی ہو")
                     r"(?<!\w)\w+(?:نا|نی|نے)\s+(?:ہے|ہیں|ہو|ہوں|ہوگا|ہوگی|تھا|تھی|پڑ\w*)(?!\w)")
# bilingual/2: Urdu states a requirement in the subjunctive ("بیان کی جائیں", "درخواست دے", "مکمل کرے"), with no
# "سکنا" to make it a permission; "shall be punishable / liable / entitled" is a liability or a right, not a duty
_UR_SUBJ_DUTY = re.compile(r"(?<!\w)(?:جائے|جائیں|کرے|کریں|دے|دیں|لے|لیں|رکھے|رکھیں|بنائے|ہو|ہوں)\s*[۔.]|"
                           r"(?<!\w)(?:جائے|جائیں|کرے|کریں|دے|دیں)(?!\w)")
_EN_DUTY_LIABLE = re.compile(r"\b(?:shall|must)\s*(?:also\s+)?(?:,[^,]{0,80},\s*)?be\s+(?:punishable|liable|entitled)\b|"
                             r"\b(?:the|such)\s+required\b|\brequired\s+by\b|\bcompulsory\s+(?:nature|acquisition)\b",
                             re.I)
_UR_LIABLE = re.compile(_w("سزا", "جرمانہ", "جرمانے", "حق", "مطلوب", "مطلوبہ", "مجبوری", "مستوجب", "مستحق"))
_UR_STRONG_DUTY = re.compile(_w("لازم", "لازمی", "ضروری", "پابند", "واجب", "لازماً", "لازما"))
# Urdu may state as a duty what the English states as owed or required ("ادا کرنا لازم ٹیکس", tax payable; "افسر کو
# لازم ہے", "requires the officer to"): no added duty. "requires" is not itself read as one (a condition is "requires",
# D-306). "واجب الادا" is "due"
_EN_OWED = re.compile(r"\b(?:payable|due|liable|owed|owes|owing|requires?|requiring)\b", re.I)
_UR_DUE = re.compile(r"(?<!\w)واجب\s*الادا(?!\w)")
_EN_PERMIT = re.compile(t1._PERMISSION.pattern + r"|\b(?:right|rights|allowed|permitted|permissible|authori[sz]ed|"
                        r"discretion|option|valid|legal|lawfully)\b", re.I)
_UR_PERMIT = re.compile(r"(?<!\w)سک(?:تا|تی|تے|یں|ے|ا|ی)?(?!\w)|" +
                        _w("اختیار", "حق", "حقوق", "مجاز", "جائز", "اجازت", "حقدار", "قانونی", "درست", "صحیح", "مؤثر",
                           "موثر"))
# a drafting formula is no permission: "as he may deem fit", "as may be prescribed" (the Urdu "جتنے وہ مناسب سمجھے",
# "مقررہ")
_EN_MAY_FORMULA = re.compile(r"\b(?:as|which|that)\s+(?:\w+\s+){0,2}?may\s+(?:be\s+)?(?:deem\w*|think\w*|consider\w*|"
                             r"prescribed|determined|specified|notified|fixed|directed|appointed|fit|appropriate|"
                             r"necessary|required)\b", re.I)
# "a fine which may extend to one million rupees" is a ceiling, "... تک جرمانہ": no permission to lose
# "except in conformity with X" said as "X کے مطابق عمل کے بغیر" (without conforming to X)
_EN_EXCEPT_CONFORMING = re.compile(r"\b(?:except|otherwise\s+than|other\s+than)\s+(?:in\s+)?(?:conformity|accordance)\b",
                                   re.I)
_EN_MAY_EXTEND = re.compile(r"\b(?:which\s+|that\s+)?may\s+extend\s+(?:up\s+)?to\b", re.I)
_UR_UP_TO = re.compile(r"(?<!\w)تک(?!\w)")

_EN_EXCEPT = re.compile(t1._EXCLUSION.pattern + r"|\bprovided\s+(?:also\s+)?that\b|\bsubject\s+to\b|\bbut\s+not\b", re.I)
_UR_EXCEPT = re.compile(_w("سوائے", "ماسوائے", "علاوہ", "بجز", "مستثنی", "مستثنیٰ", "استثنا", "استثنی", "بشرطیکہ", "بشرط",
                           "تابع", "باوجود", "البتہ", "لیکن", "مگر", "ماسوا", "سوا", "چھوٹ", "رعایت") +
                        r"|(?<!\w)جب\s+تک\s+کہ(?!\w)")
# "other than X" may be "any other" ("کسی اور عدالت"); "subject to such conditions" may be "conditions" ("شرائط")
_EN_OTHER_THAN = re.compile(r"\b(?:other|otherwise)\s+than\b", re.I)
_UR_ANY_OTHER = re.compile(_w("کسی اور", "کوئی اور", "اور کوئی", "دوسری", "دوسرے", "دوسرا"))
_EN_SUBJECT_TO_TERMS = re.compile(r"\bsubject\s+to\s+(?:such\s+|the\s+|any\s+)?(?:conditions|terms|restrictions)\b", re.I)
_UR_TERMS = re.compile(_w("شرط", "شرائط", "پابندیاں", "پابندیوں"))
_UR_STRONG_EXCEPT = re.compile(_w("سوائے", "ماسوائے", "بجز", "مستثنی", "مستثنیٰ", "بشرطیکہ", "ماسوا"))
_EN_ONLY = re.compile(r"\b(?:only|solely|exclusively|sole)\b", re.I)
_UR_ONLY = re.compile(_w("صرف", "محض", "فقط", "ہی", "تنہا", "سوائے", "بجز", "ماسوائے"))
_UR_STRONG_ONLY = re.compile(_w("صرف", "محض", "فقط"))
# a condition: "where" and "when" open one in a statute; Urdu keeps it as a condition or as a relative clause ("جو شخص")
# "provided" opens a condition only as "provided that" ("the evidence provided", "shall be provided" do not); "When
# did ...?" asks, it sets no condition; "even if" may be "چاہے"
_EN_IF = re.compile(r"\b(?:if|where|when|whenever|in\s+case|in\s+the\s+event|provided\s+(?:also\s+)?that|"
                    r"provided\s*,)\b", re.I)
_EN_ASKS_WHEN = re.compile(r"^\s*(?:when|where)\s+(?:did|does|do|was|were|is|are|will|would|should|can|could|has|have)\b",
                           re.I)
_UR_IF = re.compile(_w("اگر", "جب", "جہاں", "صورت", "بشرط", "بشرطیکہ", "اگرچہ", "جونہی", "جو", "جس", "جن", "جنہوں",
                       "جسے", "جنہیں", "چاہے"))
_EN_VOID = re.compile(r"\b(?:unlawful|unlawfully|illegal|illegally|invalid|void|voidable|null|nullity|annul\w*|"
                      r"illegitimate|unauthori[sz]ed)\b", re.I)
# a word with a negative's force in English: "prevent", "prohibit", "disapproving", "other than"
_EN_NEGATIVE_VERB = re.compile(r"\b(?:prevent\w*|prohibit\w*|disapprov\w*|forbid\w*|other\s+than|otherwise\s+than)\b",
                               re.I)
# a prohibition may be said in Urdu as a restraint: "روکتا ہے" (prohibits), "ممانعت" (the prohibition)
_UR_RESTRAINT = re.compile(r"(?<!\w)روک(?:تا|تی|تے|نا|نے|ا|ی|ے|یں)?(?!\w)|" + _w("ممانعت", "ممنوع"))
# a bound written as its Urdu idiom: "not less than" is "کم از کم" (at least), "not more than" "زیادہ سے زیادہ"
_EN_NOT_LESS = re.compile(r"\bnot\s+less\s+than\b", re.I)
_EN_NOT_MORE = re.compile(r"\bnot\s+(?:more\s+than|exceeding)\b", re.I)
_UR_AT_LEAST = re.compile(r"(?<!\w)کم\s+از\s+کم(?!\w)")
_UR_AT_MOST = re.compile(r"(?<!\w)زیادہ\s+سے\s+زیادہ(?!\w)")
# not negations: "کی بنا پر" (on the ground of; "بنا" alone is "without"), "کیا ... یا نہیں" (whether ... or not)
_UR_ON_GROUND = re.compile(r"(?<!\w)بنا\s+پر(?!\w)")
_UR_OR_NOT = re.compile(r"(?<!\w)یا\s+(?:نہیں|نہ)(?!\w)")
# "however light" is "کتنی ہی ہلکی کیوں نہ ہو": the "نہ" of "کیوں نہ" asks, it does not deny
_UR_RHETORICAL = re.compile(r"(?<!\w)کیوں\s+نہ\s+(?=ہو(?:ں)?(?!\w))")   # "show cause why ... کیوں نہ دیا جائے" denies
# bilingual/2: an English word with a negative's sense ("unauthorised" is "بغیر اجازت", "non-cognizable", "excluding" is
# "شامل نہیں", "rather than" is "نہ کہ", "aggrieved" is "راضی نہیں"); the Urdu may say as many negations, no more
_EN_NEG_SENSE = re.compile(r"\bun(?!der|til|ion|it|iform|iversit|less\b|ited|ique|animous|anim)[a-z]{4,}|\bnon-?[a-z]{3,}|"
                           r"\bdishonest\w*|\b[a-z]{3,}less(?:ly|ness)?\b|\bomi(?:t|ts|tted|tting|ssion|ssions)\b|"
                           r"\bexclud\w*|\bexclusive\s+of\b|\brather\s+than\b|\baggrieved\b|\bdissatisf\w*|"
                           r"\bwithout\b|\babsen\w+|\black\w*|\b(?:except|otherwise\s+than|other\s+than)\s+(?:in\s+)?"
                           r"(?:conformity|accordance)\b", re.I)
_EN_WHETHER = re.compile(r"\bwhether\b", re.I)
# a gloss the Urdu adds to explain a term, "(یعنی ...)": its words add no force ("غیر منقولہ (یعنی نقل نہ ہو سکنے والی)")
_UR_GLOSS = re.compile(r"\(\s*یعنی[^()]*\)|\(\s*[^()\sA-Za-z]+(?:\s+[^()\sA-Za-z]+){0,2}\s*\)")   # or a gloss of 3 words
_LATIN_RUN = re.compile(r"[A-Za-z][A-Za-z'’.\-]*(?:\s+[A-Za-z(][A-Za-z'’.()\-]*)+")
_UR_VOID = re.compile(_w("غیر قانونی", "غیرقانونی", "ناجائز", "باطل", "کالعدم", "غیر مؤثر", "غیر موثر", "خلاف قانون",
                         "غیر مجاز", "ناقابل"))
_UR_ADVICE = re.compile(r"(?<!\w)(?:آپ|تم|آپکو|تمہیں)(?!\w)(?:(?![۔.؛;])[\s\S]){0,80}?(?<!\w)چاہی(?:ے|ئے|یں)(?!\w)|" +
                        _w("مشورہ دیا جاتا ہے", "بہتر ہوگا کہ آپ", "بہتر ہے کہ آپ"))
_ARABIC_LETTER = re.compile(r"[؀-ۿ]")
_LATIN_LETTER = re.compile(r"[A-Za-z]")
# bilingual/2: a reader of Urdu cannot read a word in a third script ("उधार", "要么"), and a word whose letters run
# from Urdu into English ("کارoba") is a broken word, not a name
_OTHER_SCRIPT = re.compile(r"[^\W\d_A-Za-z\u00C0-\u024F\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")
# bilingual/2: a place the English names is a jurisdiction; the Urdu names it too, in Urdu or kept in English (a place
# garbled into another word, "صندلی صوبے" for Sindh, is a different law)
_PLACES = [(re.compile(e, re.I), re.compile(_w(*u))) for e, u in [
    (r"\bSindh\b", ("سندھ",)), (r"\bPunjab\b", ("پنجاب",)),
    (r"\b(?:Khyber\s+Pakhtunkhwa|KP|KPK|N\.?W\.?F\.?P\.?)\b", ("خیبر", "پختونخوا", "پختونخواہ", "سرحد")),
    (r"\bBaloch?istan\b|\bBaluchistan\b", ("بلوچستان",)), (r"\bIslamabad\b", ("اسلام آباد", "اسلامآباد")),
    (r"\bGilgit\b|\bBaltistan\b", ("گلگت", "بلتستان")),
    (r"\bAzad\s+(?:Jammu|Kashmir)\b|\bAJK\b", ("آزاد", "کشمیر")),
    (r"\bKarachi\b", ("کراچی",)), (r"\bLahore\b", ("لاہور",)), (r"\bPeshawar\b", ("پشاور",)),
    (r"\bQuetta\b", ("کوئٹہ",)), (r"\bRawalpindi\b", ("راولپنڈی",)), (r"\bMultan\b", ("ملتان",)),
    (r"\bMardan\b", ("مردان",)), (r"\bHyderabad\b", ("حیدرآباد", "حیدر آباد")),
    (r"\bFaisalabad\b", ("فیصل آباد", "فیصلآباد")), (r"\bMuzaffarabad\b", ("مظفرآباد", "مظفر آباد")),
    (r"\bPakistan\b", ("پاکستان",)),
]]
# an English word of the sentence's own grammar left alone inside the Urdu ("سے زیادہ نہ exceeding جرمانہ") breaks
# the sentence; a term the Urdu keeps ("renew", "specific performance", "(retailer)", "انسانی/smuggling") does not
_STRAY_EN = re.compile(r"(?<![A-Za-z/][\s])(?<![A-Za-z/])\b([a-z]+(?:ing|ed)|not|and|or|the|of|to|shall|may|must|is|are|"
                       r"be|than|which|that)\b(?!\s*[A-Za-z)/])")
_UR_LETTERS = r"\u0621-\u064A\u0671-\u06D3\u06D5"                # Urdu letters (no punctuation, no digits)
_MIXED_WORD = re.compile(rf"[{_UR_LETTERS}A-Za-z]*(?:[{_UR_LETTERS}][A-Za-z]|[A-Za-z][{_UR_LETTERS}])"
                         rf"[{_UR_LETTERS}A-Za-z]*")


def parity(en: str, ur: str, question: bool = False) -> str | None:
    """the first way the Urdu text `ur` departs from the verified English `en` in legal force, or None. Each test
    reads markers, never meaning; a missed marker withholds an Urdu text that may well be right (the English is then
    shown), which is the safe side."""
    u = norm_ur(ur)
    if not u:
        return "empty"
    # bilingual/2: a law's English title kept in the Urdu ("Right of Access to Information Act کے تحت") is a name: its
    # words are no marker in the English, and its letters do not make the Urdu English
    shared = [m.group(0) for m in _LATIN_RUN.finditer(u)
              if m.group(0)[:1].isupper() and m.group(0).strip(" .()").lower() in en.lower()]
    en_named = en
    for run in sorted(shared, key=len, reverse=True):
        en_named = re.sub(re.escape(run.strip(" .()")), " ", en_named, flags=re.I)
    ar = len(_ARABIC_LETTER.findall(u))
    la_shared = sum(len(_LATIN_LETTER.findall(run)) for run in shared)
    la_own = len(_LATIN_LETTER.findall(u)) - la_shared
    if ar < max(8, la_own, la_shared // 2):
        return "not_urdu"
    other = _OTHER_SCRIPT.search(u)
    if other:
        return f"foreign_script: {other.group(0)!r}"
    en_words = {w.lower() for w in re.findall(r"[A-Za-z]+", en)}
    for m in _MIXED_WORD.finditer(u):          # "کیspecific" is a space left out before a term the English has
        if any(w.lower() not in en_words for w in re.findall(r"[A-Za-z]+", m.group(0))):
            return f"garbled: {m.group(0)!r}"
    stray = _STRAY_EN.search(re.sub(r"\([^()]*\)", " ", u))
    if stray:
        return f"garbled: {stray.group(0)!r}"
    why = t0.forbidden(ur) or t0.forbidden(u)          # as written (bidi and control characters), then normalised
    if why:
        return "inv1: " + why
    why = _numbers(en, u)
    if why:
        return why
    if _UR_ADVICE.search(u):
        return "advice"
    if question and en.rstrip().endswith("?") and not re.search(r"[?؟]\s*$", u):
        return "question_not_kept"
    en = en_named                                         # the markers are read past the law's names (bilingual/2)
    for e_place, u_place in _PLACES:
        place = e_place.search(en)
        if place and not (u_place.search(u) or e_place.search(u)):
            return f"place_lost: {place.group(0)!r}"
    # a gloss the Urdu adds to explain a term adds no force: the "added" tests read the Urdu without it; the "lost"
    # tests read all of it
    ua = _UR_GLOSS.sub(" ", u)
    # negation, with "جب تک ... نہ" (unless) and "نہ صرف" (not only) read as what they are; "کی بنا پر" (on the ground
    # of) and a whether-question's "یا نہیں" (or not) are no negation
    def neg_bare(s):
        s = _UR_RHETORICAL.sub(" ", _UR_ON_GROUND.sub(" ", _UR_NOT_ONLY.sub(" ", _UR_UNLESS.sub(" ", s))))
        return _UR_OR_NOT.sub(" ", s) if _EN_WHETHER.search(en) else s

    def neg_in(s):
        return _UR_NEG.search(neg_bare(s))
    u_neg, ua_neg = neg_in(u), neg_in(ua)
    # a bound said as its Urdu idiom carries the English "not": "not less than" / "کم از کم"
    en_bounds = re.sub(r"\bor\s+not\b", " ", en, flags=re.I) if _EN_WHETHER.search(en) else en   # "whether X or not"
    if _UR_AT_LEAST.search(u):
        en_bounds = _EN_NOT_LESS.sub(" ", en_bounds)
    if _UR_AT_MOST.search(u):
        en_bounds = _EN_NOT_MORE.sub(" ", en_bounds)
    e_neg = _EN_NEG.search(_EN_HARMLESS.sub(" ", en_bounds))
    e_exc = _EN_EXCEPT.search(en)
    # "cannot be evicted except in accordance with X" said as "can be evicted only in accordance with X"
    only_for_neg_except = bool(e_neg and e_exc and _UR_STRONG_ONLY.search(u))
    if e_neg and not u_neg and not (_EN_NOT_ONLY.search(en) and _UR_NOT_ONLY.search(u)) and not only_for_neg_except \
            and not (_EN_NEGATIVE_VERB.search(en) and _UR_RESTRAINT.search(u)):
        return f"negation_lost: {e_neg.group(0)!r}"
    if ua_neg and not _EN_NEG.search(_EN_HARMLESS.sub(" ", en)) and not _EN_FAILS.search(en) \
            and not _EN_NEGATIVE_VERB.search(en) \
            and len(_UR_NEG.findall(neg_bare(ua))) > len(_EN_NEG_SENSE.findall(en)):
        return f"negation_added: {ua_neg.group(0)!r}"
    # "void" may be "مؤثر نہیں" in Urdu, but only where the English has no negation of its own to supply that "نہیں"
    # ("A marriage without consent is void": "بغیر" is the "without", and the "void" still needs its word)
    if _EN_VOID.search(en) and not (_UR_VOID.search(u) or (u_neg and not e_neg)):
        return f"invalidity_lost: {_EN_VOID.search(en).group(0)!r}"
    if _UR_VOID.search(ua) and not (_EN_VOID.search(en) or e_neg or _EN_FAILS.search(en)):
        return f"invalidity_added: {_UR_VOID.search(ua).group(0)!r}"
    # duty and permission (docs/05 §12.2: "strengthens duty"). A prohibition ("No person shall give", "no wage period
    # shall exceed") is a negated duty: the Urdu negation carries it ("نہ دے", "نہیں ہو سکتا")
    e_duty = _EN_DUTY.search(_EN_DUTY_LIABLE.sub(" ", en) if _UR_LIABLE.search(u) else en)
    if e_duty and not (_UR_DUTY.search(u) or ((_EN_DUTY_NOT.search(en) or e_neg) and u_neg)
                       or (_UR_SUBJ_DUTY.search(u) and not _UR_PERMIT.search(u))):
        return f"duty_lost: {e_duty.group(0)!r}"
    s_duty = _UR_STRONG_DUTY.search(_UR_DUE.sub(" ", ua))
    if s_duty and not (e_duty or _EN_OWED.search(en)):
        return f"duty_added: {s_duty.group(0)!r}"
    e_perm = _EN_PERMIT.search(_EN_MAY_FORMULA.sub(" ", _EN_MAY_EXTEND.sub(" ", en) if _UR_UP_TO.search(u) else en))
    if e_perm and not _UR_PERMIT.search(u) and not (e_neg and u_neg):
        return f"permission_lost: {e_perm.group(0)!r}"
    # exceptions, "only" and conditions (docs/05 §12.2: "removes exception")
    if e_exc and not (_UR_EXCEPT.search(u) or _UR_UNLESS.search(u) or only_for_neg_except
                      or (_EN_OTHER_THAN.search(e_exc.group(0)) and _UR_ANY_OTHER.search(u))
                      or (_EN_SUBJECT_TO_TERMS.search(en) and _UR_TERMS.search(u))
                      or (_EN_EXCEPT_CONFORMING.search(en) and u_neg)):
        return f"exception_lost: {e_exc.group(0)!r}"
    e_only = _EN_ONLY.search(_EN_NOT_ONLY.sub(" ", en))
    if e_only and not (_UR_ONLY.search(u) or _UR_UNLESS.search(u)):
        return f"only_lost: {e_only.group(0)!r}"
    s_exc = _UR_STRONG_EXCEPT.search(ua)
    if s_exc and not (e_exc or e_only or e_neg):
        return f"exception_added: {s_exc.group(0)!r}"
    s_only = _UR_STRONG_ONLY.search(_UR_NOT_ONLY.sub(" ", ua))
    if s_only and not (e_only or e_exc or e_neg):
        return f"only_added: {s_only.group(0)!r}"
    e_if = _EN_IF.search(_EN_ASKS_WHEN.sub(" ", en) if en.rstrip().endswith("?") else en)
    if e_if and not (_UR_IF.search(u) or _UR_UNLESS.search(u) or _UR_EXCEPT.search(u)):
        return f"condition_lost: {e_if.group(0)!r}"
    return None
