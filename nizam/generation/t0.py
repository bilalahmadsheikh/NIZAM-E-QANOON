"""T0 (docs/05 §7): the structural boundary every reply crosses, or does not. No repair, no partial acceptance: one
violation rejects the whole completion with a typed code.

  parse(text)           strict JSON: one object, no duplicate keys, no NaN/Infinity
  forbidden(text)       INV-1 in words: no citation-shaped string, URL, markup, date, quotation or authority word
  support_errors(...)   every claim supported, spans inside their items, blocks citing the right kind of evidence
"""
from __future__ import annotations

import json
import re

from nizam.generation.contracts import (MAX_BLOCKS, MAX_CLAIM_CHARS, MAX_CLAIMS, MAX_CLAIMS_PER_BLOCK,
                                        MAX_QUESTION_CHARS, MAX_SPAN_CHARS, MIN_QUOTE_WORDS, QUOTE_REQUIRED,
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
                errs.append(f"{c['claim_id']}: the claim reaches the {MAX_CLAIM_CHARS}{CUT_OFF}")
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
                        # invented law, or a misprint the writer corrected ("How ever" -> "Whoever"): the record keeps
                        # the words, so which of the two it was can be told afterwards (D-455)
                        errs.append(f"{c['claim_id']}: the quoted words are not in {s['handle']}"
                                    f" ({' '.join(q.split())[:160]!r})")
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


REPEATED = "the same claim text is repeated"


def drop_repeats(draft: dict, errs: list):
    """D-423: (the reply without the second copy of a claim stated twice, ((claim id, (), reason), ...)) when repeats
    are the reply's only T0 errors; None otherwise. The first copy stays and is checked like any claim, so the reader
    loses nothing and nothing unchecked is shown; any other error still rejects the whole reply, as before."""
    if not errs or not all(cid is not None and msg == f"{cid}: {REPEATED}" for cid, _, msg in errs):
        return None
    ids = {cid for cid, _, _ in errs}
    blocks = [dict(b, claims=[c for c in b["claims"] if c["claim_id"] not in ids]) for b in draft["blocks"]]
    return dict(draft, blocks=[b for b in blocks if b["claims"]]), tuple((i, (), REPEATED) for i in sorted(ids))


# t0/5 (D-424): the small words a copyist drops; none of them carries a number, a negation, a duty or a condition
_SMALL = frozenset("the a an his her its their such said that".split())
MEND_WORDS, MEND_EDITS = 12, 2
_PINPOINT = re.compile(r",\s*(?:s|ss|art|arts|r|rr|reg|regs|o|sch|para)\.?\s", re.I)


def _snapped(quote: str, text: str) -> str | None:
    """the law's own words where the quote differs from them only by at most two small words ("in the course of
    employment" for "in the course of his employment"); None otherwise"""
    q = quote.split()
    small = lambda w: w.lower().strip(".,;:()\"'") in _SMALL                                       # noqa: E731
    want = [w for w in q if not small(w)]
    at = [(m.start(), m.end(), m.group(0)) for m in re.finditer(r"\S+", text)]
    held = [i for i, x in enumerate(at) if not small(x[2])]
    for k in range(len(held) - len(want) + 1):
        if all(at[held[k + j]][2] == want[j] or (j in (0, len(want) - 1) and
               at[held[k + j]][2].lower().rstrip(".,;:") == want[j].lower().rstrip(".,;:")) for j in range(len(want))):
            a, b = held[k], held[k + len(want) - 1]
            got = [x[2] for x in at[a:b + 1]]
            mine = q[next(i for i, w in enumerate(q) if not small(w)):]
            while mine and small(mine[-1]):
                mine = mine[:-1]
            n1, n2 = [w.lower() for w in got if small(w)], [w.lower() for w in mine if small(w)]
            edits = sum(abs(n1.count(w) - n2.count(w)) for w in set(n1) | set(n2))
            if edits <= MEND_EDITS:
                return text[at[a][0]:at[b][1]]
    return None


def _plain_name(law: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", re.sub(r"^the\s+", "", law.lower())))


def mend_quotes(draft: dict, packet: EvidencePacket):
    """(the reply with its slips of copying put right from the record, ((claim id, what was done), ...)); the second is
    empty when nothing was. Two slips only, each of a quote of MEND_WORDS words or more from a provision:
      * the words stand word for word in exactly one other section of the same law (or of its other print, D-493) in the packet: the claim cites that
        section, the one that says them ("E5" written for the E6 beside it);
      * they differ from the cited section's by at most two small words: the section's own words are taken.
    The quote is then the law's, as T0 demands, and every check of T0, T1 and T4 runs on what it now cites."""
    done = []

    def mend(c, s):
        q = s.get("quote")
        if not q or len(q.split()) < MEND_WORDS or s["handle"] not in packet.handles:
            return s
        it = packet.item(s["handle"])
        if it.kind != "provision" or locate(q, it.text) is not None:
            return s
        law = _PINPOINT.split(it.label or "")[0]
        holds = [(h, _PINPOINT.split(i.label or "")[0]) for h, i in zip(packet.handles, packet.items)
                 if h != s["handle"] and i.kind == "provision" and locate(q, i.text) is not None]
        # D-493: two official prints of one Act, named with other capitals ("Anti-Terrorism", "Anti-terrorism"), word a proviso differently
        others = [h for h, name in holds if name == law] or [h for h, name in holds if _plain_name(name) == _plain_name(law)]
        if len(others) == 1:
            done.append((c["claim_id"], f"the quoted words are in {others[0]}, not {s['handle']}"))
            return dict(s, handle=others[0], span=None)
        law_words = _snapped(q, it.text) if not others else None
        if law_words:
            done.append((c["claim_id"], f"the quote from {s['handle']} takes the law's own words"))
            return dict(s, quote=law_words, span=None)
        return s
    blocks = [dict(b, claims=[dict(c, support=[mend(c, s) for s in c["support"]]) for c in b["claims"]])
              for b in draft["blocks"]]
    return (dict(draft, blocks=blocks) if done else draft), tuple(done)


def mend_slips(draft: dict, packet: EvidencePacket):
    """D-487: (the reply with a slip of the press it copied put right, ((claim id, what was done), ...)). Pakistan Code prints PPC
    s.302(b) as "death for imprisonment for life", and an answer explained it as "death in lieu of imprisonment for life". Only the
    claim's own words change, to those another official text prints (storage/printed_slips); a quotation stays as its source has it."""
    from nizam.storage.printed_slips import read_note
    slips = {h: [s for s in map(read_note, it.notes) if s] for h, it in zip(packet.handles, packet.items)}
    if not any(slips.values()):
        return draft, ()
    done = []

    def put_right(c):
        text = c["text"]
        for h in dict.fromkeys(s["handle"] for s in c.get("support") or []):
            for printed, right in slips.get(h, ()):
                rx = re.compile(r"(?<!\w)" + r"[\W_]+".join(map(re.escape, re.findall(r"\w+", printed))) + r"(?!\w)", re.I)
                new = rx.sub(lambda m: right[0].upper() + right[1:] if m.group(0)[0].isupper() else right, text)
                if new != text and len(new) <= MAX_CLAIM_CHARS:
                    done.append((c["claim_id"], f"“{printed}” is a slip of this copy; written “{right}”"))
                    text = new
        return dict(c, text=text)
    blocks = [dict(b, claims=[put_right(c) for c in b["claims"]]) for b in draft["blocks"]]
    return (dict(draft, blocks=blocks) if done else draft), tuple(done)


def whole_words(draft: dict, packet: EvidencePacket):
    """D-491: (the reply with each quotation that stops inside a word carried to the end of that word, ((claim id, what was done),
    ...)). "can be made only by a registered ins": the writer's copy stopped at its limit, and a true statement was refused for
    it. The added letters are the record's own; a quotation that STARTS inside a word is left, and refused as before."""
    done = []

    def put(c, s):
        q = s.get("quote")
        if not q or s["handle"] not in packet.handles:
            return s
        text = packet.item(s["handle"]).text
        at = locate(q, text)
        if at is None or not (0 < at[1] < len(text) and text[at[1] - 1].isalnum() and text[at[1]].isalnum()):
            return s
        end = at[1] + re.match(r"\w*", text[at[1]:]).end()
        if end - at[1] > 24 or end - at[0] > MAX_SPAN_CHARS:
            return s
        done.append((c["claim_id"], f"the quote from {s['handle']} is carried to the end of its last word"))
        return dict(s, quote=text[at[0]:end], span=None)
    blocks = [dict(b, claims=[dict(c, support=[put(c, s) for s in c.get("support") or []]) for c in b["claims"]])
              for b in draft["blocks"]]
    return (dict(draft, blocks=blocks) if done else draft), tuple(done)


def refile(draft: dict, packet: EvidencePacket):
    """D-485: (the reply with each rule or qualification claim that rests on judgment paragraphs alone moved to the
    interpretation block, ((claim id, what was done), ...)). "The mother has custody of a son until seven", quoted word for word
    from a judgment, was filed as a rule and withheld, and a question on custody lost the five sentences that answered it. What
    a court said is shown under its case, as the policy has it; not one word changes, and every check then runs on it there."""
    def court_only(c):
        sup = c.get("support") or []
        if not sup or any(s["handle"] not in packet.handles or packet.item(s["handle"]).kind != "judgment_paragraph" for s in sup):
            return False
        quoted = [s for s in sup if s.get("quote")]         # where it was filed is its only fault: its words are the court's
        return bool(quoted) and all(locate(s["quote"], packet.item(s["handle"]).text) is not None for s in quoted)
    moved = [(b["kind"], c) for b in draft["blocks"] if b["kind"] in ("rule", "qualification") for c in b["claims"]
             if court_only(c)]
    if not moved:
        return draft, ()
    ids = {c["claim_id"] for _, c in moved}
    blocks = [dict(b, claims=[c for c in b["claims"] if b["kind"] not in ("rule", "qualification") or c["claim_id"] not in ids])
              for b in draft["blocks"]]
    blocks = [b for b in blocks if b["claims"]]
    todo = [c for _, c in moved]
    for b in blocks:
        if b["kind"] == "interpretation":
            room = MAX_CLAIMS_PER_BLOCK - len(b["claims"])
            b["claims"], todo = b["claims"] + todo[:room], todo[room:]
    free = [f"B{n}" for n in range(1, 10) if f"B{n}" not in {b["block_id"] for b in blocks}]
    at = 1 + max((i for i, b in enumerate(blocks) if b["kind"] in ("short_answer", "rule")), default=-1)
    while todo:
        if len(blocks) >= MAX_BLOCKS or not free:
            return draft, ()
        blocks.insert(at, dict(block_id=free.pop(0), kind="interpretation", claims=todo[:MAX_CLAIMS_PER_BLOCK]))
        todo, at = todo[MAX_CLAIMS_PER_BLOCK:], at + 1
    return dict(draft, blocks=blocks), tuple((c["claim_id"], f"a {k} claim of a judgment's words, shown with its case")
                                             for k, c in moved)


# D-453 (owner, 31 Dec 2026): two faults are of the writing, not of what is said about the judgment: a claim the decoder
# cut at its limit, and a stray Chinese, Japanese or Korean character. Such a claim is withheld alone.
CUT_OFF = "-character limit (cut off)"
_FOREIGN = next(rx for name, rx in _RULES if name == "foreign_script")
# a claim that points back ("Such a person ...", "The act was ...") may lean on the withheld one (D-394's S2-P05); the
# court and "that case" are how the policy names any judgment, so they point at the claim's own card
_POINTS_BACK = re.compile(
    r"^\W*(?:it|its|he|she|his|her|they|their|also|therefore|thus|hence|so|accordingly|consequently|however|but|further"
    r"(?:more)?|moreover|similarly|likewise|the\s+(?!(?:supreme|high|federal|shariat|appellate|trial|sessions|same\s+court|"
    r"courts?|judges?|judgments?|bench|law)\b)\w+)\b"
    r"|\b(?:such|this|these|those|the same|the said|that)\s+(?!(?:case|court|judgment)\b)(?=(?:an?\s+)?(?:act|person|"
    r"offence|order|rule|right|conduct|condition|ground|reason|requirement|principle|provision|section|matter|property|"
    r"agreement|application|bail|accused|party|parties|period|power|view|finding)s?\b)"
    r"|^\W*(?:such|this|that|these|those)\b(?!\s+(?:case|court|judgment)\b)", re.I)


def _fault_of_writing(claim: dict, msgs: list) -> bool:
    """every T0 error of this claim is a cut at the limit or a foreign character, and nothing else is hidden behind it
    (forbidden() names only the first rule a text breaks)"""
    return all(m.endswith(CUT_OFF) or m.startswith(f"{claim['claim_id']}: foreign_script: ") for m in msgs) \
        and forbidden(_FOREIGN.sub(" ", claim["text"]), about_a_judgment=True) is None


_REFERENCE = [rx for name, rx in _RULES if name == "provision_reference"]


def _copied_reference(claim: dict, packet: EvidencePacket, anywhere: bool = False) -> bool:
    """D-485: every provision reference this claim prints stands in the words of a provision it cites ("matters specified in
    Part I of the Schedule"), and nothing else in it is forbidden. It is still never shown (INV-1: references come from records);
    but it was copied, not made up, so the claim goes alone and does not take the answer with it. `anywhere`: in the words of
    any provision of the packet, for a statement of what was not found, which cites none for it."""
    at = packet.handles if anywhere else [s["handle"] for s in claim.get("support") or [] if s["handle"] in packet.handles]
    law = " ".join(" ".join(packet.item(h).text.split()) for h in at if packet.item(h).kind != "judgment_paragraph").lower()
    text, copied = claim["text"], False
    for rx in _REFERENCE:
        for m in rx.finditer(claim["text"]):
            if not re.search(rf"(?<!\w){re.escape(' '.join(m.group(0).split()).lower())}(?!\w)", law):
                return False
            copied = True
        text = rx.sub(" ", text)
    return copied and forbidden(text, about_a_judgment=True) is None


_UNIT = re.compile(r"\b(?:the\s+)?(?P<unit>section|article|rule|clause|paragraph|sub-?section|sub-?clause|schedule|entry|item|regulation|order|part|"
                   r"chapter|division)\s+(?P<no>\d{1,4}[A-Z]{0,2}|[IVXLC]+)(?P<sub>(?:\s*\(\s*[0-9a-zA-Z]{1,5}\s*\))*)(?![\w(])"
                   r"(?P<of>\s+of\s+(?:the|that|this)\s+(?:\w+\s+)?(?:schedule|act|ordinance|order|code|chapter|part|constitution)\b)?", re.I)
_MORE_NUMBERS = re.compile(r"\s*(?:,|and|or|to|read with|[-\u2013&/])\s*\(?(?:\d|[IVXLC]+\b)")


def mend_references(draft: dict, packet: EvidencePacket):
    """D-489: (the reply with each reference a claim copied from the words of the provision it cites put into words without its
    number, ((claim id, what was done), ...)). Section 4 of the Workmen's Compensation Act says "the amount shown in the second
    column of Schedule IV"; the short answer and both rules said it after the section, and the whole answer was lost. The claim
    now says "the schedule the provision names". The number is the record's to show (INV-1), in the quotation and the citation;
    one the cited words do not print is left as it is, and refused. One or two in a claim, never a list of them."""
    done = []

    def put(c, kind):
        unfound = kind == "coverage_limit"                   # "the laws found do not include Schedule 8", which one of them names
        if forbidden(c["text"], about_a_judgment=True) is None or not _copied_reference(c, packet, unfound):
            return c
        found = list(_UNIT.finditer(c["text"]))
        if not 0 < len(found) <= 2 or any(_MORE_NUMBERS.match(c["text"], m.end()) for m in found):
            return c
        own = {(packet.item(s["handle"]).label or "").lower() for s in c["support"] if s["handle"] in packet.handles}

        def words(m):
            itself = any(x.endswith(f", {m['unit']} {m['no']}".lower()) for x in own) and not m["sub"]
            said = f"the {m['unit'].lower()}{m['of'] or ''} " + ("cited" if itself else "the law found names" if unfound else "the provision names")
            return "T" + said[1:] if m.start() == 0 else said
        text = _UNIT.sub(words, c["text"])
        if len(text) > MAX_CLAIM_CHARS or forbidden(text, about_a_judgment=True) is not None:
            return c
        done.append((c["claim_id"], "a reference copied from the law is said without its number: "
                     + ", ".join(" ".join(m.group(0).split()) for m in found)))
        return dict(c, text=text)
    blocks = [dict(b, claims=[put(c, b["kind"]) for c in b["claims"]]) for b in draft["blocks"]]
    return (dict(draft, blocks=blocks) if done else draft), tuple(done)


def _has_rule(draft: dict, packet: EvidencePacket) -> bool:
    from nizam.generation.packet import judgments_only
    return judgments_only(packet) or any(b["kind"] == "rule" and b["claims"] for b in draft["blocks"])


# the block kinds that narrow another claim: losing one can leave a rule standing wider than the law has it
_NARROWS = ("qualification", "conflict")
STANDS_IN = "stands as the short answer"
# of the law, "The punishment ..." or "The court ..." names its own subject; only these lean on an earlier claim
_LEANS = re.compile(r"^\W*(?:it|its|he|she|his|her|they|their|also|therefore|thus|hence|so|accordingly|consequently|however"
                    r"|but|further(?:more)?|moreover|similarly|likewise|such|this|these|those|the\s+(?:same|said))\b", re.I)


def _withhold_law(draft: dict, packet: EvidencePacket, why: dict, jc: set):
    """D-457 (owner, 2 Jan 2027): (the reply without its failing claims about the LAW, ((claim id, (), reason), ...)), or None
    to refuse the whole reply as before. 13 of 281 live answers in two weeks were lost to one such claim (cut at 400
    characters, or a misquote). `why` is {claim id: its T0 errors}. Every kept claim is checked on its own, as always; what
    is refused still is a reply in which

      * the short answer misquotes: what is left may answer another question (read live: "do I have to file a return?"
        would have opened with the rule about 1000 CC cars);
      * a failing claim narrows a kept one (an exception or a conflict about a provision a kept claim cites), unless the
        record itself discloses that conflict (T4, D-350), or is the note of what the evidence does not hold;
      * half or more of the claims about the law go, or no rule is left.

    A later claim on the same provision that leans on a withheld one goes with it. A short answer that was only cut at the
    limit is stood in for, word for word, by the rule the writer put first, where that rule is on the same provision
    (D-373 lets a rule be the short answer)."""
    claims = [(b["kind"], c) for b in draft["blocks"] for c in b["claims"]]
    of = {c["claim_id"]: {s["handle"] for s in c.get("support") or [] if s["handle"] in packet.handles} for _, c in claims}
    gone, behind = {}, set()
    for kind, c in claims:
        cid = c["claim_id"]
        if cid in why:
            if kind == "coverage_limit":
                return None
            gone[cid] = "; ".join(why[cid])[:300]
            behind |= of[cid]
        elif cid not in jc and kind != "coverage_limit" and of[cid] & behind and _LEANS.search(c["text"]):
            gone[cid] = "leans on a withheld claim about the same provision"
    law = [c["claim_id"] for kind, c in claims if c["claim_id"] not in jc and kind != "coverage_limit"]
    if 2 * len(gone) >= len(law):
        return None
    kept_units = set().union(*(of[c["claim_id"]] for _, c in claims if c["claim_id"] not in gone))
    told = [{packet.handle_of(k["prevails"]), packet.handle_of(k["over"])} for k in packet.conflicts]
    for kind, c in claims:
        units = of[c["claim_id"]]
        if c["claim_id"] in gone and kind in _NARROWS and units & kept_units and not (
                kind == "conflict" and any(pair <= units and pair <= kept_units for pair in told)):
            return None
    blocks = [dict(b, claims=[c for c in b["claims"] if c["claim_id"] not in gone]) for b in draft["blocks"]]
    left = dict(draft, blocks=[b for b in blocks if b["claims"]])
    if not _has_rule(left, packet):
        return None
    out = [(cid, (), r) for cid, r in gone.items()]
    was = next((b for b in draft["blocks"] if b["kind"] == "short_answer"), None)
    if was is not None and not any(b["kind"] == "short_answer" for b in left["blocks"]):
        first = next((c for kind, c in claims if kind == "rule"), None)
        if (len(was["claims"]) != 1 or first is None or first["claim_id"] in gone
                or not of[first["claim_id"]] & of[was["claims"][0]["claim_id"]]
                or not _fault_of_writing(was["claims"][0], why.get(was["claims"][0]["claim_id"], [""]))):
            return None
        # it keeps the withheld claim's id, so no new one is made up
        left["blocks"] = [dict(was, claims=[dict(first, claim_id=was["claims"][0]["claim_id"])])] + left["blocks"]
        out.append((first["claim_id"], (), STANDS_IN))
    return left, tuple(out)


def withhold(draft: dict, packet: EvidencePacket, errs: list):
    """(the reply without its failing claims, ((claim id, judgment ids, reason), ...)) when every error is a claim's own and
    something is left; None otherwise (the whole reply is rejected, as docs/05 §T0 had it). A claim about the law goes by
    _withhold_law (D-457), one about a judgment as below (D-395)"""
    # t0/5 (D-424): a rule or qualification claim that cites a judgment is one too. "Provisions only" had sunk a whole
    # answer (a refused FIR, live, 27 Dec) for one such claim. Only where that is all that is wrong with it: a rule
    # claim that also misquotes, or quotes nothing, still refuses the reply
    wrong = {cid for cid, _, m in errs if not m.endswith("cites a judgment (provisions only)")}
    jc = judgment_claims(draft, packet) | {
        c["claim_id"] for b in draft["blocks"] if b["kind"] in ("rule", "qualification") for c in b["claims"]
        if c["claim_id"] not in wrong and any(s["handle"] in packet.handles
                                              and packet.item(s["handle"]).kind == "judgment_paragraph"
                                              for s in c.get("support") or [])}
    claims = {c["claim_id"]: c for b in draft["blocks"] for c in b["claims"]}
    if not errs or not all(cid is not None and cid in claims for cid, _, _ in errs):
        return None
    law = {cid for cid, _, _ in errs} - jc
    if law:                                                # D-457: what is said of the law is set aside by its own rule
        said = {cid: [m for c, _, m in errs if c == cid] for cid in law}
        invented = {c for c, code, _ in errs if c in law and code == "FORBIDDEN_CONTENT"}
        without = None if any(
            not _fault_of_writing(claims[c], said[c]) and not _copied_reference(claims[c], packet) for c in invented) else \
            _withhold_law(draft, packet, said, jc)         # a citation or advice of the writer's own refuses the reply
        if without is None:
            return None
        left, gone = without
        standing = {c["claim_id"] for b in left["blocks"] for c in b["claims"]} - law     # a stand-in keeps a withheld id
        rest = [e for e in errs if e[0] in standing]
        if not rest:
            return left, gone
        after = withhold(left, packet, rest)
        return None if after is None or not _has_rule(after[0], packet) else (after[0], gone + after[1])

    def judgments(cid):
        return tuple(sorted({str(packet.item(s["handle"]).judgment_id) for s in claims[cid]["support"]
                             if packet.item(s["handle"]).kind == "judgment_paragraph"}))

    failing = {cid for cid, _, _ in errs}
    why = {}
    for cid, _, msg in errs:
        why.setdefault(cid, []).append(msg)
    # D-453: a judgment is set aside whole only where something said about it was wrong; after a fault of the writing
    # its other claims stand, except a later one that points back
    slips = {cid for cid in failing if _fault_of_writing(claims[cid], why[cid])}
    bad = {j for cid in failing - slips for j in judgments(cid)}
    slipped, out = set(), []
    for cid in claims:
        if cid in failing:
            out.append((cid, judgments(cid), "; ".join(why[cid])[:300]))
            if cid in slips:
                slipped |= set(judgments(cid))
        elif cid in jc and set(judgments(cid)) & bad:
            out.append((cid, judgments(cid), "about the same judgment as a withheld claim"))
        elif cid in jc and set(judgments(cid)) & slipped and _POINTS_BACK.search(claims[cid]["text"]):
            out.append((cid, judgments(cid), "points back to a withheld claim about the same judgment"))
    ids = {w[0] for w in out}
    blocks = [dict(b, claims=[c for c in b["claims"] if c["claim_id"] not in ids]) for b in draft["blocks"]]
    kept = dict(draft, blocks=[b for b in blocks if b["claims"]])
    if not kept["blocks"]:
        return None
    return kept, tuple(out)
