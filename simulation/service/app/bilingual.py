"""Urdu in the case diary (D-406): the hearing benchmark found an Urdu hearing lost whatever was argued, and the bench
always answered in English.

1. English renderings for assessment. The register and the issue assessor compare counsel's words with the English
   record (shared content words), so an Urdu submission never counted as supported. Each Urdu sentence now gets an
   English rendering from the model, aligned sentence by sentence. The rendering is used only to file, support and
   assess the argument; the quote on record stays counsel's own Urdu, verbatim, and nothing shows the rendering as
   counsel's words. A rendering that changes a number or an [AUTHORITY-ID] marker, or is not English, is dropped,
   and that sentence is read as before.
2. The bench's reply in Urdu. When counsel wrote in Urdu, the judge's reply is drafted and checked in English exactly
   as before (every marker resolved, every check passed), then translated, the pattern of the answer layer's D-367.
   The translation must be Urdu, hold no letter of a third script (the model writes "fact" as 事实 and "proposition"
   as 命题; the prompt's glossary names their Urdu words), and keep every marker and every number (a digit may stand
   for a number the English spells out); otherwise the checked English stands. The English is kept on the turn, and
   the bench reads its own earlier replies in English.
3. The recap and the verdict in Urdu (D-407). They are built in English exactly as before (the recap from the record,
   the verdict by the rules, its reasons checked) and each piece is translated the same way; a piece whose translation
   fails stays English. Counsel's own Urdu words inside the English (a quoted submission, an argument's claim) never
   pass through the model: each run is masked as [QUOTE-n], the marker check holds it, and it is put back verbatim.
   Record ids (A-1, S-2, C-1, Q-1) must come back unchanged, as markers and numbers must.
"""
from __future__ import annotations

import re
from collections import Counter

from pydantic import BaseModel, Field

from .llm import LLMClient, LLMUnavailable
from .monitoring import ExecutionMonitor
from .packet import WESTERN_DIGITS

ARABIC = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")
MARKER = re.compile(r"\[[A-Z][A-Z0-9-]+\]")
RENDER_GENERATION = {"temperature": 0, "seed": 7}
LENGTH_RATIO = (0.4, 2.5)  # Urdu characters per English character outside this range is a dropped or added passage


def is_urdu(text: str) -> bool:
    """More than half the letters are Arabic-script (counsel.is_urdu's rule)."""
    letters = [character for character in text if character.isalpha()]
    return bool(letters) and sum(1 for character in letters if ARABIC.match(character)) / len(letters) > 0.5


def numbers(text: str) -> Counter:
    """Every number in the text, Urdu and Arabic-Indic digits read as Western."""
    return Counter(re.findall(r"[0-9]+", text.translate(WESTERN_DIGITS)))


UNITS = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
         "seventeen eighteen nineteen").split()
TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}
SPELLED = re.compile(r"\b(%s)(?:-(%s))?\b|\b(%s)\b" % ("|".join(TENS), "|".join(UNITS[1:10]), "|".join(UNITS)), re.I)
RECORD_ID = re.compile(r"\b[A-Z]-[0-9]+\b")  # argument, State argument, concession and bench-question ids
URDU_LETTER = "\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF"
URDU_RUN = re.compile(rf"[{URDU_LETTER}](?:[{URDU_LETTER}\s0-9,.:;()\-]*[{URDU_LETTER}])?")
FOREIGN_LETTER = re.compile(r"[^\W\d_a-zA-Z\u00C0-\u024F\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")


def spelled_numbers(text: str) -> Counter:
    """Cardinals the English spells out (seven, ten-day, twenty-one), as Western digits. The translation may write
    them as digits (D-406: every rejected translation in the rerun was "three sheets" -> "3")."""
    found = Counter()
    for tens, unit, single in SPELLED.findall(text):
        value = TENS[tens.lower()] + (UNITS.index(unit.lower()) if unit else 0) if tens else UNITS.index(single.lower())
        found[str(value)] += 1
    return found


def markers(text: str) -> Counter:
    return Counter(MARKER.findall(text))


def mask_urdu(text: str) -> tuple[str, dict[str, str]]:
    """Each run of Urdu inside English text (counsel's own words) as a [QUOTE-n] marker, with the runs to put back."""
    spans: dict[str, str] = {}

    def keep(match: re.Match) -> str:
        marker = f"[QUOTE-{len(spans) + 1}]"; spans[marker] = match.group(0); return marker

    return URDU_RUN.sub(keep, text), spans


def unmask(text: str, spans: dict[str, str]) -> str:
    for marker, span in spans.items(): text = text.replace(marker, span)
    return text


class EnglishRendering(BaseModel):
    sentences: list[str] = Field(max_length=80)


class UrduRendering(BaseModel):
    text: str = Field(min_length=1, max_length=16000)


async def render_english(client: LLMClient, system: str, sentences: list[str], monitor: ExecutionMonitor,
                         diary_id: str | None = None) -> list[str | None] | None:
    """One English rendering per Urdu sentence, aligned by position; None for a sentence whose rendering failed a
    check, and None overall when the model is down or returned a different number of sentences."""
    payload = {
        "task": "render_english",
        "sentences": [{"n": number, "text": sentence} for number, sentence in enumerate(sentences, 1)],
        "generation": {**RENDER_GENERATION, "num_predict": min(4096, 160 + 2 * sum(len(sentence) for sentence in sentences))},
        "mandatory_action": ("Return sentences: one plain English rendering for each numbered sentence, in the same order, exactly "
                             f"{len(sentences)} items. Render faithfully and completely; add, drop or improve nothing. Keep every "
                             "number in Western digits, every name, and every [AUTHORITY-ID] marker exactly as written."),
    }
    try:
        result = await client.generate(system, payload, EnglishRendering)
        rendered = EnglishRendering.model_validate(result.data).sentences
    except (LLMUnavailable, ValueError) as exc:
        monitor.record("bilingual.render.failed", diary_id=diary_id, error=f"{type(exc).__name__}: {exc}")
        return None
    if len(rendered) != len(sentences):
        monitor.record("bilingual.render.misaligned", diary_id=diary_id, sentences=len(sentences), renderings=len(rendered))
        return None
    checked: list[str | None] = []
    for source, english in zip(sentences, rendered):
        english = " ".join(english.split())
        good = bool(english) and not is_urdu(english) and numbers(english) == numbers(source) and markers(english) == markers(source)
        checked.append(english if good else None)
    dropped = sum(item is None for item in checked)
    monitor.record("bilingual.rendered", diary_id=diary_id, sentences=len(sentences), dropped=dropped)
    return checked


def translation_fault(english: str, urdu: str) -> str | None:
    """Why an Urdu translation of a checked English reply cannot stand, or None."""
    if not is_urdu(MARKER.sub("", urdu)): return "not Urdu"
    if FOREIGN_LETTER.search(urdu): return "letters of another script"
    if markers(urdu) != markers(english): return "authority markers changed"
    if Counter(RECORD_ID.findall(urdu)) != Counter(RECORD_ID.findall(english)): return "record ids changed"
    # every figure the English writes in digits stays; a digit in the Urdu must be one the English wrote, in digits or
    # spelled out, counted one for one, so a changed or added figure is still refused
    if numbers(english) - numbers(urdu) or numbers(urdu) - (numbers(english) + spelled_numbers(english)):
        return "numbers changed"
    ratio = len(urdu) / max(1, len(english))
    if not LENGTH_RATIO[0] <= ratio <= LENGTH_RATIO[1]: return f"length ratio {ratio:.2f}"
    return None


async def translate_reply(client: LLMClient, system: str, english: str, monitor: ExecutionMonitor, diary_id: str | None = None) -> str | None:
    """Checked English from the bench (a reply, the recap, a piece of the verdict) in Urdu, or None (the English then
    stands). Urdu already inside the English is masked and comes back verbatim."""
    english, spans = mask_urdu(english)
    payload = {
        "task": "translate_reply",
        "text": english,
        "generation": {**RENDER_GENERATION, "num_predict": min(4096, 256 + 2 * len(english))},
        "mandatory_action": ("Translate text into Urdu, in Urdu script, completely and faithfully: add, drop or soften nothing, and "
                             "do not answer it. Keep every bracketed marker such as [AUTHORITY-ID] or [QUOTE-1] and every record id such "
                             "as A-1 exactly as written, and every number in Western digits. A question stays a question. Urdu script only, never Chinese characters; a field name "
                             "such as record.fact stays as written."),
    }
    try:
        result = await client.generate(system, payload, UrduRendering)
        urdu = " ".join(UrduRendering.model_validate(result.data).text.split())
    except (LLMUnavailable, ValueError) as exc:
        monitor.record("bilingual.translate.failed", diary_id=diary_id, error=f"{type(exc).__name__}: {exc}")
        return None
    fault = translation_fault(english, urdu)
    if fault:
        monitor.record("bilingual.translate.rejected", diary_id=diary_id, reason=fault)
        return None
    monitor.record("bilingual.translated", diary_id=diary_id, english_characters=len(english), urdu_characters=len(urdu), kept_runs=len(spans))
    return unmask(urdu, spans)
