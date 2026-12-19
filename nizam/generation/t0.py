"""T0 (docs/05 §7): the structural boundary every reply crosses, or does not. No repair, no partial acceptance: one
violation rejects the whole completion with a typed code.

  parse(text)           strict JSON: one object, no duplicate keys, no NaN/Infinity
  forbidden(text)       INV-1 in words: no citation-shaped string, URL, markup, date, quotation or authority word
  support_errors(...)   every claim supported, spans inside their items, blocks citing the right kind of evidence
"""
from __future__ import annotations

import json
import re

from nizam.generation.contracts import (MAX_CLAIM_CHARS, MAX_CLAIMS, MAX_QUESTION_CHARS, MAX_SPAN_CHARS, MIN_QUOTE_WORDS,
                                        QUOTE_REQUIRED,
                                        SUMMARY_QUOTE_REQUIRED)
from nizam.generation.packet import EvidencePacket
from nizam.generation.prompt import _BIDI, _CONTROL


class T0Error(Exception):
    def __init__(self, code: str, detail: str):
        super().__init__(detail)
        self.code, self.detail = code, detail


def _no_dupes(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise T0Error("SCHEMA_INVALID", f"duplicate key {k!r}")
        d[k] = v
    return d


def _no_constant(c):
    raise T0Error("SCHEMA_INVALID", f"non-finite number {c}")


def parse(text: str) -> dict:
    try:
        obj = json.loads(text, object_pairs_hook=_no_dupes, parse_constant=_no_constant)
    except T0Error:
        raise
    except (ValueError, TypeError) as e:
        raise T0Error("SCHEMA_INVALID", f"not JSON: {e}") from None
    if not isinstance(obj, dict):
        raise T0Error("SCHEMA_INVALID", "the reply is not one JSON object")
    return obj


_MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
_AMOUNT_AFTER = r"(?!\s*(?:rupees|rs\b|pkr|/-|days|months|years|persons|people|members|acres|kanals?|marlas?|units))"
_RULES = [
    ("url", re.compile(r"https?://|\bwww\.|\b[\w-]+\.(?:gov|com|org|net|edu)(?:\.pk)?\b", re.I)),
    ("markup", re.compile(r"<\s*/?\s*[a-z!]|\[[^\]]*\]\(|```|\*\*", re.I)),
    # a provision reference: a unit word with its number, a numbered sub-part, a roman-numbered Order/Part/Chapter
    ("provision_reference", re.compile(
        r"\b(?:s|ss|sec|secs|section|sections|art|arts|article|articles|rules?|clauses?|cl|paras?|paragraphs?|"
        r"sub-?sections?|sub-?clauses?|schedules?|entry|entries|items?|regulations?|reg|provisos?)\.?\s*\(?\s*\d", re.I)),
    # 302(b), 5(1)(iv); not "2 (two) years"
    ("provision_reference", re.compile(r"\b\d+[A-Z]?\s*\(\s*(?:[0-9]{1,3}|[a-z]{1,2}|[ivx]{1,5})\s*\)")),
    ("provision_reference", re.compile(r"\b(?:order|part|chapter|schedule|division)\s+[IVXLC]+\b", re.I)),
    ("provision_reference", re.compile(r"(?:دفعہ|دفعات|آرٹیکل|شق|قاعدہ)\s*[0-9۰-۹٠-٩]")),
    # a law named with its year or number
    ("law_title_with_year", re.compile(
        r"\b(?:act|ordinance|order|code|regulations?|rules|constitution|amendment)\W{0,3}(?:no\.?\s*\w+\s*)?"
        r"(?:of\s+)?(?:1[6-9]|20)\d\d\b", re.I)),
    ("law_number", re.compile(r"\(\s*[IVXLC]+\s+of\s+\d{4}\s*\)|\bact\s+no\b", re.I)),
    # a judgment: a law report, a case number, a case name
    ("law_report", re.compile(r"\b(?:PLD|SCMR|YLR|MLD|CLC|PLC|PTD|CLD|NLR|KLR|PLJ|SBLR|GBLR|YLJ)\b|"
                              r"\bP\s?\.?\s?Cr\.?\s?L\.?\s?J\b")),
    ("case_number", re.compile(r"\b\d+\s*/\s*(?:19|20)\d\d\b|\b(?:SC|LHC|SHC|PHC|BHC|IHC|FSC|FCC)\s*/", re.I)),
    ("case_number", re.compile(r"\b(?:c\.?\s?p\.?\s?l\.?\s?a|crl\.?\s?a|w\.?\s?p|writ petition|civil appeal|"
                               r"criminal appeal|petition no|appeal no)\b\.?\s*(?:no\.?\s*)?\d", re.I)),
    ("case_name", re.compile(r"\s(?:v|vs|versus)\.?\s+(?:the\s+)?(?:state|federation|province|[A-Z])")),
    # a date
    ("date", re.compile(rf"\b\d{{1,2}}(?:st|nd|rd|th)?\s+(?:of\s+)?{_MONTH},?\s+\d{{4}}\b|\b{_MONTH}\s+\d{{1,2}},?\s+\d{{4}}\b",
                        re.I)),
    ("date", re.compile(r"\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}\b")),
    ("date", re.compile(rf"\b(?:in|since|from|of|on|dated|until|till|before|after|year)\s+(?:1[89]|20)\d\d\b{_AMOUNT_AFTER}",
                        re.I)),
    # a quotation: the renderer prints exact words from a requested span (docs/05 §6)
    # D-204: a defined term named in quotation marks ('legal remuneration', “public servant”) is how law is written
    # about; a run of five or more quoted words is a quotation, which only the renderer prints
    # D-216: an apostrophe inside or after a word ("Women's", "parties'") opens no quotation; a straight or curly
    # single mark opens one only after a non-word character and closes one only before a non-word character
    ("quotation", re.compile(r"(?:[\"“”«»„‘]|(?<!\w)')(?:[^\"“”«»„'‘’\s]+\s+){4,}[^\"“”«»„'‘’]*"
                             r"(?:[\"“”«»„]|['’](?!\w))")),
    # a judgment's treatment is rendered from records (ANSWER-COMPOSITION §5): words that only describe a judgment
    ("authority_word", re.compile(r"\b(?:persuasive|overrul\w*|good law|bad law|per incuriam)\b", re.I)),
    # D-306 (training-set audit): an evidence handle is the packet's label, meaningless to a reader ("as cited in E23",
    # "(E2, applying E11)", written by summaries); the renderer shows the record's citation beside the claim
    ("handle_in_text", re.compile(r"\bE[1-9]\d{0,2}\b")),
    # D-306: Chinese, Japanese or Korean characters in an English claim are a decoding fault (26 clean training replies
    # carried one, most at a claim cut off at its limit: "the Code of Criminal它")
    ("foreign_script", re.compile(r"[぀-ヿ㐀-䶿一-鿿가-힯豈-﫿]")),
]
# words a statute uses too ("the award shall be binding"), forbidden only where a claim speaks of a judgment
_AUTHORITY_OF_A_JUDGMENT = re.compile(r"\b(?:binding|binds|bound by|controlling|followed|not followed)\b", re.I)


def forbidden(text: str, about_a_judgment: bool = False) -> str | None:
    """the first INV-1 rule a text breaks, with the words, or None. about_a_judgment: the claim cites a judgment
    paragraph or sits in an interpretation block, so its authority words are the records' to render."""
    if _CONTROL.search(text) or _BIDI.search(text):
        return "control_or_bidi_character"
    for name, rx in _RULES:
        m = rx.search(text)
        if m:
            return f"{name}: {m.group(0).strip()!r}"
    if about_a_judgment:
        m = _AUTHORITY_OF_A_JUDGMENT.search(text)
        if m:
            return f"authority_word: {m.group(0).strip()!r}"
    return None


# D-204: the printed record carries amendment markers ("sub-section 2[(3)]", "1[...]") and curly quotation marks around
# defined terms; a model copying the law's words rightly leaves them out. They are ignored on both sides when locating.
# D-225 (pilot3): the OCR also reads a marker's "1[" as "l[" (PPC s.419 "may extend to l[seven] years"), and the
# record keeps zero-width spaces, which no reader sees, and soft hyphens where the page printed a hyphen
# ("the Chairman, ex­officio" is printed "ex-officio"): a soft hyphen reads as a hyphen.
# D-296: Unicode private-use characters (U+E000-U+F8FF) are symbol-font glyphs a PDF's text layer kept (706 released
# judgments, a third of the AJK High Court's: 'marks are to be "   " obtained'). They carry no words; a
# writer quoting the court skips them. Ignored on both sides like quotation marks; the span stays in the record's text.
# D-350: the record also prints low and reversed quotation marks („B‟ in the Passports Rules 2021, s. 22; ‚ ‛): marks
# like the others
_IGNORABLE = re.compile(r"\d{1,2}\[|(?<!\w)l\[|[\[\]*“”‘’„‟‚‛\"'​-]")
# D-217: the record prints a clause's lead-in dash as "___", "—" or "⸻" ("unless___\n (a) such nomination"); a model
# copying the words writes "unless (a) such nomination". A dash run reads as a space on both sides.
_DASH_RUN = re.compile(r"_{2,}|[—–⸻]+")
# D-234 (pilot3: 12 of 59 refused quotes were the law's own words): the record prints a hyphen as U+2010/U+2011 (the
# non-breaking hyphen of "bye‑law", "house‑breaking"), U+2012 or U+2212, and a model copies "-"; they read as "-".
# A list item's label ("(i) consider the annual report", "; or (ii) come to an agreement") is layout, not words: a
# model quoting across or after it leaves it out. So does a law's number after its title ("the Insurance Act, 1938
# (IV of 1938)"): it identifies the law the words already name. A quote holding NEITHER is located a second time
# against the record with them left out; a quote that keeps a label keeps the record's label ("unless (b) such
# nomination" never matches "(a)", D-217). Only a label opening an item is left out: one after a word, a bracket or a
# reference word ("5(a)", "sub-section (3)", "clauses (a) and (b)") is a number the words give and always counts.
# The span returned is still the record's own text, so the reader sees the label and the number printed.
_HYPHENS = "‐‑‒−"
_ACT_NUMBER = re.compile(r"\((?:[IVXLC]+|\d{1,4})\s+of\s+\d{4}\)")
_ITEM_LABEL = re.compile(r"\((?:[a-z]{1,2}|[ivxlc]{1,6}|\d{1,3}[A-Za-z]{0,2})\)(?=\s|$)", re.I)
_REFERENCE_BEFORE = re.compile(
    r"\b(?:clauses?|sub-?clauses?|sub-?sections?|sections?|paragraphs?|sub-?paragraphs?|items?|rules?|sub-?rules?|"
    r"articles?|regulations?|entry|entries|schedules?)\s*(?:\([^()]{1,6}\)\s*(?:,|and|or|to)?\s*)*$", re.I)


def _skip_at(s: str, i: int) -> int | None:
    """the end of an ignorable bracket at i (a law's number, or a label opening a list item), or None"""
    m = _ACT_NUMBER.match(s, i)
    if m:
        return m.end()
    if i > 0 and (s[i - 1].isalnum() or s[i - 1] in ")]"):
        return None
    m = _ITEM_LABEL.match(s, i)
    before = s[max(0, i - 60):i]
    if m and not _REFERENCE_BEFORE.search(before) and not re.search(r"\d\w*\s*$", before):   # "section 282B (2)"
        return m.end()
    return None


def _view(s: str, lenient: bool = False) -> tuple[str, list[int]]:
    """s without ignorable marks, with dash runs read as spaces and whitespace runs collapsed, and the index in s of
    every kept character. lenient: also without item labels and laws' numbers (D-234)"""
    out, pos = [], []
    i = 0
    while i < len(s):
        m = _IGNORABLE.match(s, i)
        if m:
            i = m.end()
            continue
        if lenient and s[i] == "(":
            end = _skip_at(s, i)
            if end is not None:
                i = end
                continue
        d = _DASH_RUN.match(s, i)
        ch = " " if d else "-" if s[i] == "­" or s[i] in _HYPHENS else s[i]
        if ch.isspace():
            if out and out[-1] == "-" and not d:        # D-225: a word broken at a line's hyphen ("powers-of- attorney")
                i += 1
                continue
            if not d and out and out[-1].isalpha():     # D-243: an extraction space BEFORE a word's hyphen ("re -enacted",
                j = i                                    # GCA 1897 s.24; 2,714 units in 900 laws) is no space either
                while j < len(s) and s[j] in " \t":
                    j += 1
                if (j < len(s) - 1 and (s[j] == "-" or s[j] in _HYPHENS or s[j] == "­")
                        and s[j + 1].isalpha()):
                    i = j
                    continue
            if out and out[-1] != " ":
                out.append(" ")
                pos.append(i)
            i = d.end() if d else i + 1
            continue
        out.append(ch)
        pos.append(i)
        i += 1
    return "".join(out), pos


# D-350 (golden dev, 4 refused replies whose quotes hold the law's exact words): the record's own extraction joins or
# splits words where the page did not ("enforce attendanceof any person and examine himon oath", AJK harassment Act
# s. 5; "they have.been living separately", Hindu Marriage Act s. 15; "al- though", Contract Act s. 148) and glues a
# footnote's number to a word ("may by order2 make provision", Foreigners Act s. 3). A quote that is found neither way
# above is located a last time on letters and digits alone: spaces and punctuation are left out on both sides, except a
# point or comma between two digits ("5.00" is never "500"), and a 1-2 digit footnote number glued to the end of a word
# of three or more small letters is left out of the record's side only (a quote's own number always counts). The words
# must still start and end where the record's words do, and the span is the record's own text.
_GLUED_NOTE = re.compile(r"(?<=[a-z][a-z][a-z])\d{1,2}(?![\w])")


def _letters(s: str, record: bool) -> tuple[str, list[int]]:
    out, pos = [], []
    i = 0
    while i < len(s):
        m = _IGNORABLE.match(s, i) or (_GLUED_NOTE.match(s, i) if record else None)
        if m:
            i = m.end()
            continue
        ch = s[i]
        if ch == "-" or ch in _HYPHENS or ch == "­":
            # a hyphen is still a hyphen (D-225: "powers of attorney" is not "powers-of-attorney"), except the record's
            # hyphen that ends a line inside a word ("al- though")
            if not (record and i + 1 < len(s) and s[i + 1].isspace() and i > 0 and s[i - 1].isalpha()):
                out.append("-")
                pos.append(i)
        elif ch.isalnum() or (ch in ".," and 0 < i < len(s) - 1 and s[i - 1].isdigit() and s[i + 1].isdigit()):
            out.append(ch)
            pos.append(i)
        i += 1
    return "".join(out), pos


def _locate_letters(quote: str, text: str) -> tuple[int, int] | None:
    q, _ = _letters(quote, record=False)
    if len(q) < 12:                                  # a few letters alone could stand anywhere
        return None
    for record in (False, True):                     # the record's glued numbers kept ("Article25"), then left out
        t, pos = _letters(text, record=record)
        for cand in dict.fromkeys((q, q[0].swapcase() + q[1:])):
            i = t.find(cand)
            while i >= 0:
                a, z = pos[i], pos[i + len(cand) - 1] + 1
                if not (a > 0 and text[a - 1].isalnum()) and not (z < len(text) and text[z].isalnum()):
                    return a, z
                i = t.find(cand, i + 1)
    return None


def locate(quote: str, text: str) -> tuple[int, int] | None:
    """where the quoted words stand in the item's text: the same words, in order, any whitespace between them;
    amendment markers and quotation marks ignored on both sides (D-204). None when the item does not hold them.
    Case and other punctuation count, except the quote's first letter: a quote begun mid-sentence starts in lower
    case where the record's sentence or heading starts in capitals, and the reverse (D-225). The span returned is in
    the record's own text."""
    q, _ = _view(quote or "")
    q = q.strip()
    if not q:
        return None
    passes = [False]
    if _view(quote, lenient=True)[0].strip() == q:      # the quote holds no item label and no law's number (D-234)
        passes.append(True)
    for lenient in passes:
        t, pos = _view(text, lenient)
        i = t.find(q)
        if i < 0 and q[0].isalpha():
            i = t.find(q[0].swapcase() + q[1:])
        if i >= 0:
            return pos[i], pos[i + len(q) - 1] + 1
    return _locate_letters(quote, text)                 # D-350: the record's own joins and splits


_SENTENCE_END = (".", "?", "!", ")", "\"", "'", "”", "’", ";")
_A_WORD = re.compile(r"[^\W\d_]{3,}")                   # D-350: a short quote must hold a word of three letters


def _whole_item(quote: str, text: str) -> bool:
    """D-373 (golden dev S1-P06): a short quote that is ALL the item's words ("184. [Omitted]", an Article's whole
    record) is not too little to rest on: there is nothing more to quote. Markers, brackets and asterisks ignored on both
    sides, as when locating; the quote must still hold a word"""
    q = " ".join(_view(quote)[0].split())
    return bool(q) and bool(_A_WORD.search(q)) and q == " ".join(_view(text)[0].split())


def _cut_off(text: str, limit: int) -> bool:
    """D-306: the decoder stops a string at the schema's maxLength, which counts a few characters differently from
    Python (escapes, soft hyphens): claims were cut at 398-399 characters as well as 400. A text at the limit, or within
    3 characters of it without ending a sentence, was cut ("... the Islamabad Healthcare Regula")"""
    return len(text) >= limit or (len(text) >= limit - 3 and not text.rstrip().endswith(_SENTENCE_END))


def support_errors(draft: dict, packet: EvidencePacket) -> list[str]:
    """What T0 checks beyond the schema: ids unique, every claim supported, spans inside their items, each block
    citing its kind of evidence (rule and qualification: provisions; interpretation: at least one judgment)."""
    errs: list[str] = []
    seen_claims, seen_blocks, seen_texts = set(), set(), set()
    total = 0
    for b in draft["blocks"]:
        if b["block_id"] in seen_blocks:
            errs.append(f"block id {b['block_id']} repeated")
        seen_blocks.add(b["block_id"])
        for c in b["claims"]:
            total += 1
            if c["claim_id"] in seen_claims:
                errs.append(f"claim id {c['claim_id']} repeated")
            seen_claims.add(c["claim_id"])
            # D-306 (training-set audit): the schema caps a claim at MAX_CLAIM_CHARS and schema-bound decoding stops
            # the string there, mid-word ("under the Press and Publica-t"): 276 clean training replies held one. A cut
            # claim can lose the very condition that qualifies it ("except under a licence issued"); it is refused
            if _cut_off(c["text"], MAX_CLAIM_CHARS):
                errs.append(f"{c['claim_id']}: the claim reaches the {MAX_CLAIM_CHARS}-character limit (cut off)")
            # D-306: the same claim twice in one reply (22 clean training replies) teaches padding
            norm = " ".join(c["text"].lower().split())
            # D-373 (golden dev S7-P06, S5-U04): a one-rule answer's short answer IS the rule, word for word; that is
            # no padding. A repeat between two claims that are not the short answer still is
            key = (norm, b["kind"] == "short_answer")
            if key in seen_texts:
                errs.append(f"{c['claim_id']}: the same claim text is repeated")
            seen_texts.add(key)
            if not c["support"] and b["kind"] != "coverage_limit":
                errs.append(f"{c['claim_id']}: no support")
            kinds = []
            quoted = False
            # D-350: a short quote is a pointer, not the claim's ground: a table's cell ("Three years", "Dower",
            # "Maintenance.") or a phrase beside the sentence quoted in full ("shall not"). It is accepted where the same
            # claim quotes words of MIN_QUOTE_WORDS or more that are found, and it is still found itself and holds a
            # word ("No. " never). Alone, it remains too little to rest a claim on (D-200)
            anchored = any(s.get("quote") is not None and len(s["quote"].split()) >= MIN_QUOTE_WORDS
                           and locate(s["quote"], packet.item(s["handle"]).text) is not None for s in c["support"])
            for s in c["support"]:
                it = packet.item(s["handle"])
                kinds.append(it.kind)
                q = s.get("quote")
                if q is not None:
                    if len(q.split()) < MIN_QUOTE_WORDS and not (anchored and _A_WORD.search(q)) \
                            and not _whole_item(q, it.text):
                        errs.append(f"{c['claim_id']}: a quote of fewer than {MIN_QUOTE_WORDS} words")
                    elif locate(q, it.text) is None:
                        errs.append(f"{c['claim_id']}: the quoted words are not in {s['handle']}")   # invented law
                    else:
                        quoted = True
                        if s.get("span") is not None and (s["span"]["start"], s["span"]["end"]) != locate(q, it.text):
                            errs.append(f"{c['claim_id']}: span and quote disagree for {s['handle']}")
                sp = s.get("span")
                if sp is not None:
                    if not (0 <= sp["start"] < sp["end"] <= len(it.text)):
                        errs.append(f"{c['claim_id']}: span {sp['start']}-{sp['end']} outside {s['handle']}")
                    elif sp["end"] - sp["start"] > MAX_SPAN_CHARS:
                        errs.append(f"{c['claim_id']}: span longer than {MAX_SPAN_CHARS}")
            if (b["kind"] in QUOTE_REQUIRED or b["kind"] in SUMMARY_QUOTE_REQUIRED) and c["support"] and not quoted:
                errs.append(f"{c['claim_id']}: a {b['kind']} claim must first quote the words it rests on")
            # judgment summaries (D-288/D-289): law_applied cites a provision the judgment cites (the packet's
            # provisions are exactly those); every other summary claim rests on the judgment's own paragraphs
            if b["kind"] == "law_applied" and "provision" not in kinds:
                errs.append(f"{c['claim_id']}: a law_applied claim cites no provision")
            if b["kind"] in SUMMARY_QUOTE_REQUIRED and b["kind"] != "law_applied" \
                    and "judgment_paragraph" not in kinds:
                errs.append(f"{c['claim_id']}: a {b['kind']} claim cites none of the judgment's paragraphs")
            if b["kind"] in ("rule", "qualification") and "judgment_paragraph" in kinds:
                errs.append(f"{c['claim_id']}: a {b['kind']} claim cites a judgment (provisions only)")
            if b["kind"] == "interpretation" and "judgment_paragraph" not in kinds:
                errs.append(f"{c['claim_id']}: an interpretation claim cites no judgment paragraph")
    if total > MAX_CLAIMS:
        errs.append(f"{total} claims exceed {MAX_CLAIMS}")
    seen_facts = set()
    for f in draft.get("missing_facts", []):
        if f["fact_id"] in seen_facts:
            errs.append(f"fact id {f['fact_id']} repeated")
        seen_facts.add(f["fact_id"])
        # D-306 refused the whole reply for a question cut at its limit. D-350: a missing-fact question asks the reader
        # something and states no law; the renderer drops a cut one with its verdict (cut_question), the claims stand
    return errs


def cut_question(question: str) -> bool:
    """D-350: a missing-fact question the decoder cut at its limit (D-306), which the renderer drops"""
    return _cut_off(question, MAX_QUESTION_CHARS)


def texts(draft: dict, packet: EvidencePacket):
    """(where, text, about a judgment) for every string the model wrote that a reader could see"""
    for b in draft["blocks"]:
        for c in b["claims"]:
            judged = b["kind"] == "interpretation" or any(
                packet.item(s["handle"]).kind == "judgment_paragraph" for s in c["support"])
            yield c["claim_id"], c["text"], judged
    for f in draft.get("missing_facts", []):
        yield f["fact_id"], f["question"], False


# D-395 (owner, 19 Dec 2026): a judgment claim that fails T0 is withheld and the rest of the reply goes on, when every
# T0 error of the reply sits in judgment claims. Measured first (D-394): golden dev 74 -> 78 of 82 replies verified,
# every withheld claim wrong. Anything else - a law claim's error, a block's, a missing-fact question's, a repeated id, a
# schema error - still rejects the whole completion. Every claim about a judgment a failing claim cites is withheld with
# it, so no kept claim leans on a withheld one ("the act", "the person": D-394's S2-P05).
_CLAIM_ERR = re.compile(r"^(?P<cid>[A-Za-z]+\d+): ")


def judgment_claims(draft: dict, packet: EvidencePacket) -> set:
    """the claim ids of judgment claims: claims in an interpretation block whose every support item is a judgment
    paragraph"""
    out = set()
    for b in draft["blocks"]:
        if b["kind"] != "interpretation":
            continue
        for c in b["claims"]:
            sup = c.get("support") or []
            try:
                if sup and all(packet.item(s["handle"]).kind == "judgment_paragraph" for s in sup):
                    out.add(c["claim_id"])
            except (KeyError, ValueError):
                pass
    return out


def all_errors(draft: dict, packet: EvidencePacket) -> list:
    """every T0 error of a parsed, schema-valid reply as (claim or fact id, or None; code; message): each forbidden hit,
    then each support error. The first decides the whole-reply failure exactly as before D-395."""
    errs = []
    for where, text, judged in texts(draft, packet):
        why = forbidden(text, about_a_judgment=judged)
        if why:
            errs.append((where, "FORBIDDEN_CONTENT", f"{where}: {why}"))
    for e in support_errors(draft, packet):
        m = _CLAIM_ERR.match(e)
        errs.append((m.group("cid") if m else None, "SUPPORT_INVALID", e))
    return errs


def withhold(draft: dict, packet: EvidencePacket, errs: list):
    """(the reply without its failing judgment claims, ((claim id, judgment ids, reason), ...)) when every error is a
    judgment claim's and something is left; None otherwise (the whole reply is rejected, as docs/05 §T0 had it)"""
    jc = judgment_claims(draft, packet)
    if not errs or not all(cid is not None and cid in jc for cid, _, _ in errs):
        return None
    claims = {c["claim_id"]: c for b in draft["blocks"] for c in b["claims"]}

    def judgments(cid):
        return tuple(sorted({str(packet.item(s["handle"]).judgment_id) for s in claims[cid]["support"]}))

    failing = {cid for cid, _, _ in errs}
    bad = {j for cid in failing for j in judgments(cid)}
    why = {}
    for cid, _, msg in errs:
        why.setdefault(cid, []).append(msg)
    out = []
    for cid in claims:
        if cid in failing:
            out.append((cid, judgments(cid), "; ".join(why[cid])[:300]))
        elif cid in jc and set(judgments(cid)) & bad:
            out.append((cid, judgments(cid), "about the same judgment as a withheld claim"))
    ids = {w[0] for w in out}
    blocks = [dict(b, claims=[c for c in b["claims"] if c["claim_id"] not in ids]) for b in draft["blocks"]]
    kept = dict(draft, blocks=[b for b in blocks if b["claims"]])
    if not kept["blocks"]:
        return None
    return kept, tuple(out)
