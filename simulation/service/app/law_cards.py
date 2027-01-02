"""The law panel (D-429): whenever counsel, the Court or a witness names a law, its own words go beside the scene.

A card is a record from the courtroom's law files, all copied verbatim from the corpus (legal/evidence/*.yaml,
legal/sentencing/*.yaml, and a case's own: case_rules.py); nothing here writes law (INV-1). Reading is by rule, so it costs no model and no wait:
"section 302 PPC", "s. 342", "Article 71", "under 265-K", "دفعہ 302". A number is given a code only when the words say
which, or when exactly one of the held codes has that number; otherwise it is left alone rather than guessed.
"""
from __future__ import annotations

import re
from pathlib import Path

import yaml

from .models import LawCard, TrialEvent
from .trial_judgment import SentencingLaw

COURTROOM_LAW = Path(__file__).resolve().parents[2] / "legal" / "evidence" / "courtroom_law.yaml"
CODES = (
    ("PPC", r"pakistan penal code|penal code|\bp\.?\s?p\.?\s?c\b\.?|تعزیرات|\btazirat"),
    ("CRPC", r"code of criminal procedure|\bof the code\b|criminal procedure code|\bcr\.?\s?p\.?\s?c\b\.?|ضابطہ فوجداری|\bzabta faujdari"),
    ("QSO", r"qanun-?\s?e-?\s?shahadat|\bq\.?\s?s\.?\s?o\b\.?|evidence (?:order|act)|قانون شہادت"),
    ("CONST", r"constitution|آئین|\baain\b"),
    ("CNSA", r"control of narcotic substances|narcotics? act|\bc\.?\s?n\.?\s?s\.?\s?a\b\.?|منشیات ایکٹ|\bmanshiyat act"),
    ("PECA", r"prevention of electronic crimes|electronic crimes? act|cyber ?crimes? act|\bp\.?\s?e\.?\s?c\.?\s?a\b\.?|الیکٹرانک جرائم|سائبر کرائم ایکٹ|\belectronic jaraim"),
)
_NUMBER = r"(\d{1,3}(?:\s?-\s?[A-Z]{1,2}|[A-Z]{1,2})?)(?![\d,.]*\d)"
_NAMED = re.compile(r"\b(sections?|sec\.?|ss?\.|u/s|under|articles?|arts?\.?|dafa|dafah)\s*" + _NUMBER + r"((?:\s*(?:,|and|&|or)\s*" + _NUMBER + r")*)", re.I)
_URDU = re.compile(r"(دفعہ|آرٹیکل)\s*(\d{1,3})(?:\s?-?\s?([A-Z]{1,2}))?")
_BARE = re.compile(_NUMBER + r"\s*(?:\(\w{1,2}\)\s*)?(?=(?:p\.?p\.?c|cr\.?\s?p\.?c|q\.?s\.?o)\b)", re.I)
_EACH = re.compile(_NUMBER, re.I)
_STATEMENT = re.compile(r"\b(161|164|342)[- ](?=statements?\b)", re.I)  # how courts name them: "her 161 statement"
SECTIONS, ARTICLES = {"PPC", "CRPC", "CNSA", "PECA"}, {"QSO", "CONST"}


_NOTE = re.compile(r"(?<![\w.(-])(?<!section )(?<!sections )(?<!Article )(?<!clause )(?<!and )(?<!or )\d{1,3}(?=\[)")


# The print's own list of amendments, run on after the last word of a section ("... be conclusive. 1Subs. by Ord. 66 of 2000, s.2.").
_FOOTNOTE = re.compile(r"(?<=[.;:])\s*\d{1,2}\s?(?:Subs|Ins|Added|Omitted|Rep)\.\s*(?:by|&|and|ibid)\b.*$", re.S)


def as_shown(text: str) -> str:
    """The record as shown. Several source texts carry the print's long rule as underscores ("evidence.__ Where a"); it is
    drawn as the dash it stands for, and a leading one goes. The number of a footnote the card does not carry goes from before
    its bracket ("3[or any police-officer"); the bracket stays, since it marks what an amendment put in. No word of the law is
    touched, and the record keeps its own."""
    text = _NOTE.sub("", text)
    text = _FOOTNOTE.sub("", text)
    return re.sub(r"\s*_{2,}\s*", "\u2014 ", re.sub(r"^[\s_]+", "", text)).replace(" \u2014", "\u2014")


def _label(number: str) -> str:
    return re.sub(r"[\s-]", "", number).upper()


class LawCards:
    def __init__(self, law: SentencingLaw, *more: Path) -> None:
        """`more` is a case's own law, added to the courtroom's (D-466)."""
        self.law = law
        files = [yaml.safe_load(path.read_text(encoding="utf-8")) for path in (COURTROOM_LAW, *more)]
        self.paragraphs = {item["id"]: item for data in files for item in data["judgments"]}
        self.provisions = {item["id"]: item for data in files for item in data["provisions"]} | law.provisions
        self._codes_of: dict[str, list[str]] = {}
        for key in self.provisions:
            code, number = key.split("-", 1)
            self._codes_of.setdefault(_label(number), []).append(code)

    def has(self, card_id: str) -> bool:
        return card_id in self.provisions or card_id in self.paragraphs or card_id in self.law.judgments or card_id in self.law.articles

    def card(self, card_id: str, named_by: str = "") -> LawCard:
        if card_id in self.paragraphs:
            item = self.paragraphs[card_id]
            # An undated judgment says so: the corpus holds only a latest possible date for it, never shown as its date.
            when = f"decided {item['decided']}" if item.get("decided") else "date not recorded"
            detail = " · ".join(part for part in (item["case_no"], (item.get("citation") or "").split(";")[0], when, f"paragraph {item['paragraph']}") if part)
            return LawCard(id=card_id, title=item["court"], detail=detail, text=item["text"], kind="judgment", record_id=item["judgment_id"], named_by=named_by)
        if card_id in self.provisions:
            item = self.provisions[card_id]
            return LawCard(id=card_id, title=item["title"], detail=item["heading"], text=as_shown(item["text"]), record_id=item["provision_id"], named_by=named_by)
        found = self.law.describe(card_id)
        return LawCard(id=card_id, title=found["title"], detail=found["detail"], text=as_shown(found["text"]), record_id=found["record_id"], named_by=named_by,
                       kind="judgment" if card_id in self.law.judgments else "provision")

    def point(self, card_id: str) -> str:
        """The one-line point a judgment paragraph stands for, in the law file's words."""
        return self.paragraphs[card_id]["point"]

    def named_in(self, text: str) -> tuple[list[str], list[tuple[str, str]]]:
        """(ids of the held laws the text names, what it names that is not held as (code, number)), in the order named."""
        found: list[str] = []
        missing: list[tuple[str, str]] = []

        def add(number: str, code: str, among: set[str] = SECTIONS | ARTICLES) -> None:
            label = _label(number)
            codes = [item for item in dict.fromkeys(self._codes_of.get(label, [])) if item in among]
            if not code:
                if len(codes) != 1:
                    return
                code = codes[0]
            key = next((item for item in self.provisions if item.split("-", 1)[0] == code and _label(item.split("-", 1)[1]) == label), None)
            if key and key not in found:
                found.append(key)
            elif not key and (code, label) not in missing:
                missing.append((code, label))

        for match in _NAMED.finditer(text):
            word = match.group(1).casefold()
            numbers = [match.group(2)] + [item.group(1) for item in _EACH.finditer(match.group(3) or "")]
            code = self._code_near(text, match.start(), match.end())
            if word == "under" and not code and not re.search(r"[A-Z]", match.group(2)):
                continue  # "under 200 metres"
            among = ARTICLES if word.startswith("art") else SECTIONS if word.startswith("s") else SECTIONS | ARTICLES
            if not code and word.startswith("art"):  # an Article is the Evidence Order's in this court, unless only the Constitution has it
                code = "QSO" if "QSO" in self._codes_of.get(_label(numbers[0]), []) else ""
            for number in numbers:
                add(number, code, among)
        for match in _STATEMENT.finditer(text):
            add(match.group(1), "CRPC")
        for match in _URDU.finditer(text):
            add(match.group(2) + (match.group(3) or ""), self._code_near(text, match.start(), match.end()) or ("QSO" if match.group(1) == "آرٹیکل" else ""),
                ARTICLES if match.group(1) == "آرٹیکل" else SECTIONS)
        for match in _BARE.finditer(text):
            add(match.group(1), self._code_near(text, match.start(), match.end()))
        return found, missing

    @staticmethod
    def _code_near(text: str, start: int, end: int) -> str:
        """The code named beside a number: just after it ("section 302 of the Pakistan Penal Code") or, failing that, in the
        words before it ("Qanun-e-Shahadat Order, 1984, Article 71"). The nearest name wins; a full stop ends the search."""
        after = re.split(r"[;؛۔]|\.\s+[A-Z]|\b(?:sections?|articles?)\b", text[end:end + 60], flags=0)[0]
        hits = [(match.start(), code) for code, pattern in CODES if (match := re.search(pattern, after, re.I))]
        if hits:
            return min(hits)[1]
        before = re.split(r"[;؛۔]|\.\s+(?=[A-Z])", text[max(0, start - 60):start])[-1]
        hits = [(match.end(), code) for code, pattern in CODES for match in re.finditer(pattern, before, re.I)]
        return max(hits)[1] if hits else ""

    def attach(self, events: list[TrialEvent]) -> list[LawCard]:
        """Mark each event with the laws it names and return their cards, first named first. A ruling or an objection also
        carries the provision its record rests on, though the Judge does not say the number aloud."""
        cards: dict[str, LawCard] = {}
        for event in events:
            ids = [key for key in event.metadata.get("authority_id", "").split(",") if key and self.has(key)]
            ids += [key for key in event.metadata.get("cites", "").split(",") if key and self.has(key)]
            named, missing = self.named_in(event.text)
            ids = list(dict.fromkeys(ids + named))
            if ids:
                event.metadata["law_ids"] = ",".join(ids)
                for key in ids:
                    cards.setdefault(key, self.card(key, event.speaker_id))
            if missing:  # not among the courtroom's laws: the client asks the corpus for it (GET /sessions/law)
                event.metadata["law_lookup"] = ",".join(f"{code}-{number}" for code, number in missing)
        return list(cards.values())
