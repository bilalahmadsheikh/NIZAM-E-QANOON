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
BILINGUAL_VERSION = "nizam.bilingual/1"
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


def read_reply(text: str, ids: list[str]) -> dict:
    """{id: Urdu} from the reply; raises t0.T0Error on anything the schema forbids"""
    obj = t0.parse(text)
    if set(obj) != {"items"} or not isinstance(obj["items"], list):
        raise t0.T0Error("SCHEMA_INVALID", "the reply is not {items: [...]}")
    got: dict[str, str] = {}
    for it in obj["items"]:
        if not isinstance(it, dict) or set(it) != {"id", "ur"} or not isinstance(it["ur"], str):
            raise t0.T0Error("SCHEMA_INVALID", "an item is not {id, ur}")
        if it["id"] not in ids:
            raise t0.T0Error("SCHEMA_INVALID", f"unknown id {it['id']!r}")
        if it["id"] in got:
            raise t0.T0Error("SCHEMA_INVALID", f"id {it['id']!r} twice")
        if not it["ur"].strip() or len(it["ur"]) > MAX_URDU_CHARS:
            raise t0.T0Error("SCHEMA_INVALID", f"{it['id']}: empty or longer than {MAX_URDU_CHARS}")
        got[it["id"]] = it["ur"]
    return got


def judge_items(items: list[tuple[str, str]], got: dict) -> tuple:
    out = []
    for i, en in items:
        ur = got.get(i)
        if ur is None:
            out.append(UrduItem(i, en, None, "reject", "not_written"))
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
    try:
        got = read_reply(out.text, ids)
    except t0.T0Error as e:
        return withheld(e.code, e.detail, out, ms)
    return UrduResult(items=judge_items(items, got), prompt_sha256=sha, completion=out, ms=ms)


def rejudge(recorded: dict) -> list[tuple]:
    """replay: the recorded reply re-read and every item re-judged by today's parity(); [(id, verdict, reason)]"""
    items = [(i["id"], i["en"]) for i in recorded.get("items") or ()]
    c = recorded.get("completion")
    if recorded.get("failure") or not c:
        return [(i, "reject", recorded.get("failure")) for i, _ in items]
    try:
        got = read_reply(c["text"], [i for i, _ in items])
    except t0.T0Error as e:
        return [(i, "reject", e.code) for i, _ in items]
    return [(x.id, x.verdict, x.reason) for x in judge_items(items, got)]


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
_UR_SCALES = {"سو": 100, "ہزار": 1_000, "لاکھ": 100_000, "کروڑ": 10_000_000, "ارب": 1_000_000_000}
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
            while j < len(toks) and toks[j] in _UR_SCALES:
                value *= _UR_SCALES[toks[j]]
                j += 1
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
    # a number the English needs may be spelt as a word anywhere ("دو یا زیادہ افراد"); an ADDED number is read only
    # from digits and from words before a scale or unit, so "ایک شخص" (a person) adds nothing
    spelt = {round(float(_UR_ONES[w]), 4) for w in _TOKEN.findall(norm_ur(ur)) if w in _UR_ONES}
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
_UR_NEG = re.compile(_w("نہیں", "نہ", "مت", "بغیر", "بنا", "ممنوع", "منع", "ہرگز", "ناممکن"))
_UR_UNLESS = re.compile(r"(?<!\w)جب\s+تک(?:(?![۔.؛;])[\s\S]){0,120}?(?<!\w)نہ(?!\w)")
_UR_NOT_ONLY = re.compile(r"(?<!\w)نہ\s+صرف(?!\w)")
_EN_NOT_ONLY = re.compile(r"\bnot\s+only\b", re.I)
_EN_HARMLESS = t1._NEG_HARMLESS          # "whether or not", "not only", "not limited to"

_EN_DUTY = re.compile(t1._OBLIGATION.pattern + r"|\b(?:required|necessary|compulsory|obliged|obligat\w+|duty|duties|"
                      r"needs?\s+to|essential|bound\s+to)\b", re.I)
_EN_DUTY_NOT = re.compile(r"\b(?:shall|must|is\s+bound\s+to|are\s+bound\s+to)\s+not\b", re.I)
_UR_DUTY = re.compile(_w("لازم", "لازمی", "ضروری", "پابند", "واجب", "فرض", "ہوگا", "ہوگی", "ہونگے", "ہوں گے",
                         "لازماً", "لازما", "ذمہ داری", "ذمہ دار") + r"|(?:گا|گی|گے)(?!\w)")
_UR_STRONG_DUTY = re.compile(_w("لازم", "لازمی", "ضروری", "پابند", "واجب", "لازماً", "لازما"))
_EN_PERMIT = re.compile(t1._PERMISSION.pattern + r"|\b(?:right|rights|allowed|permitted|permissible|authori[sz]ed|"
                        r"discretion|option|valid|legal|lawfully)\b", re.I)
_UR_PERMIT = re.compile(r"(?<!\w)سک(?:تا|تی|تے|یں|ے|ا|ی)?(?!\w)|" +
                        _w("اختیار", "حق", "مجاز", "جائز", "اجازت", "حقدار", "قانونی", "درست", "صحیح", "مؤثر", "موثر"))

_EN_EXCEPT = re.compile(t1._EXCLUSION.pattern + r"|\bprovided\s+(?:also\s+)?that\b|\bsubject\s+to\b|\bbut\s+not\b", re.I)
_UR_EXCEPT = re.compile(_w("سوائے", "ماسوائے", "علاوہ", "بجز", "مستثنی", "مستثنیٰ", "استثنا", "استثنی", "بشرطیکہ", "بشرط",
                           "تابع", "باوجود", "البتہ", "لیکن", "مگر", "ماسوا"))
_UR_STRONG_EXCEPT = re.compile(_w("سوائے", "ماسوائے", "بجز", "مستثنی", "مستثنیٰ", "بشرطیکہ", "ماسوا"))
_EN_ONLY = re.compile(r"\b(?:only|solely|exclusively|sole)\b", re.I)
_UR_ONLY = re.compile(_w("صرف", "محض", "فقط", "ہی", "تنہا", "سوائے", "بجز", "ماسوائے"))
_UR_STRONG_ONLY = re.compile(_w("صرف", "محض", "فقط"))
# a condition: "where" and "when" open one in a statute; Urdu keeps it as a condition or as a relative clause ("جو شخص")
_EN_IF = re.compile(r"\b(?:if|where|when|whenever|in\s+case|in\s+the\s+event|provided)\b", re.I)
_UR_IF = re.compile(_w("اگر", "جب", "جہاں", "صورت", "بشرط", "بشرطیکہ", "اگرچہ", "جونہی", "جو", "جس", "جن", "جنہوں",
                       "جسے", "جنہیں"))
_EN_VOID = re.compile(r"\b(?:unlawful|illegal|invalid|void|voidable|null|illegitimate|unauthori[sz]ed)\b", re.I)
_UR_VOID = re.compile(_w("غیر قانونی", "غیرقانونی", "ناجائز", "باطل", "کالعدم", "غیر مؤثر", "غیر موثر", "خلاف قانون",
                         "غیر مجاز", "ناقابل"))
_UR_ADVICE = re.compile(r"(?<!\w)(?:آپ|تم|آپکو|تمہیں)(?!\w)(?:(?![۔.؛;])[\s\S]){0,80}?(?<!\w)چاہی(?:ے|ئے|یں)(?!\w)|" +
                        _w("مشورہ دیا جاتا ہے", "بہتر ہوگا کہ آپ", "بہتر ہے کہ آپ"))
_ARABIC_LETTER = re.compile(r"[؀-ۿ]")
_LATIN_LETTER = re.compile(r"[A-Za-z]")


def parity(en: str, ur: str, question: bool = False) -> str | None:
    """the first way the Urdu text `ur` departs from the verified English `en` in legal force, or None. Each test
    reads markers, never meaning; a missed marker withholds an Urdu text that may well be right (the English is then
    shown), which is the safe side."""
    u = norm_ur(ur)
    if not u:
        return "empty"
    ar, la = len(_ARABIC_LETTER.findall(u)), len(_LATIN_LETTER.findall(u))
    if ar < max(8, la):
        return "not_urdu"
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
    # negation, with "جب تک ... نہ" (unless) and "نہ صرف" (not only) read as what they are
    u_neg = _UR_NEG.search(_UR_NOT_ONLY.sub(" ", _UR_UNLESS.sub(" ", u)))
    e_neg = _EN_NEG.search(_EN_HARMLESS.sub(" ", en))
    if e_neg and not u_neg and not (_EN_NOT_ONLY.search(en) and _UR_NOT_ONLY.search(u)):
        return f"negation_lost: {e_neg.group(0)!r}"
    if u_neg and not e_neg and not _EN_FAILS.search(en):
        return f"negation_added: {u_neg.group(0)!r}"
    # "void" may be "مؤثر نہیں" in Urdu, but only where the English has no negation of its own to supply that "نہیں"
    # ("A marriage without consent is void": "بغیر" is the "without", and the "void" still needs its word)
    if _EN_VOID.search(en) and not (_UR_VOID.search(u) or (u_neg and not e_neg)):
        return f"invalidity_lost: {_EN_VOID.search(en).group(0)!r}"
    if _UR_VOID.search(u) and not (_EN_VOID.search(en) or e_neg or _EN_FAILS.search(en)):
        return f"invalidity_added: {_UR_VOID.search(u).group(0)!r}"
    # duty and permission (docs/05 §12.2: "strengthens duty")
    e_duty = _EN_DUTY.search(en)
    if e_duty and not (_UR_DUTY.search(u) or (_EN_DUTY_NOT.search(en) and u_neg)):
        return f"duty_lost: {e_duty.group(0)!r}"
    s_duty = _UR_STRONG_DUTY.search(u)
    if s_duty and not e_duty:
        return f"duty_added: {s_duty.group(0)!r}"
    e_perm = _EN_PERMIT.search(en)
    if e_perm and not _UR_PERMIT.search(u) and not (e_neg and u_neg):
        return f"permission_lost: {e_perm.group(0)!r}"
    # exceptions, "only" and conditions (docs/05 §12.2: "removes exception")
    e_exc = _EN_EXCEPT.search(en)
    if e_exc and not (_UR_EXCEPT.search(u) or _UR_UNLESS.search(u)):
        return f"exception_lost: {e_exc.group(0)!r}"
    e_only = _EN_ONLY.search(_EN_NOT_ONLY.sub(" ", en))
    if e_only and not (_UR_ONLY.search(u) or _UR_UNLESS.search(u)):
        return f"only_lost: {e_only.group(0)!r}"
    s_exc = _UR_STRONG_EXCEPT.search(u)
    if s_exc and not (e_exc or e_only or e_neg):
        return f"exception_added: {s_exc.group(0)!r}"
    s_only = _UR_STRONG_ONLY.search(_UR_NOT_ONLY.sub(" ", u))
    if s_only and not (e_only or e_exc or e_neg):
        return f"only_added: {s_only.group(0)!r}"
    e_if = _EN_IF.search(en)
    if e_if and not (_UR_IF.search(u) or _UR_UNLESS.search(u) or _UR_EXCEPT.search(u)):
        return f"condition_lost: {e_if.group(0)!r}"
    return None
