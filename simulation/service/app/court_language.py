"""The language the court speaks (D-435): bilingual as Pakistani courts are, or full Urdu, or English.

Everything the courtroom decides (what a question is worth, what the witness said, the judgment) is worked out in English, the
language of the record. This module is the last step before a line is shown or spoken: it says the same line as it would be
said in the court the player chose.

  mixed  Urdu with English legal words, the way counsel and the bench in Lahore speak: "Objection, my Lord! Yeh leading question
         hai." Witnesses answer in everyday Urdu.
  ur     court Urdu throughout: "Aitraaz hai, janab-e-wala!"
  en     the English of the record.

Every line of the case is written out by hand in both (legal/cases/<case>/spoken.yaml), never translated while a hearing runs.
Captions are in Roman Urdu, as the owner asked. Citations are not in that file at all: a line there holds the marks §1 (a
section) or ©1 (a case), and each is filled from the English line, which has it from the record (INV-1). A line with no rendering
stays in English.

A voice does not read Roman Urdu well, because the spelling does not say which t or how long an a. So the same line is
given to the voices in Devanagari, which does (`spoken`), and to the older offline Urdu voices in Urdu script (`in_script`). The
words come from legal/roman_urdu.txt; that list, read the other way, also turns dictated Urdu into the Roman spelling of the
captions (`in_roman`).
"""
from __future__ import annotations

import re
from copy import copy
from functools import lru_cache
from pathlib import Path

import yaml

from .speech_chunks import sentences

LANGUAGES = ("mixed", "ur", "en")
DEFAULT = "mixed"

_LAW = re.compile(r"\b(?P<kind>section|Article) (?P<number>\d{1,3}(?:-?[A-Z]{1,2})?(?:\(\w{1,4}\))*),? (?:of the |, )?(?P<law>Pakistan Penal Code, 1860|Code of Criminal Procedure, 1898|Qanun-e-Shahadat Order, 1984|Control of Narcotic Substances Act, 1997|Prevention of Electronic Crimes Act, 2016)")
_CASE = re.compile(r"\(([^()]*(?:\([^()]*\)[^()]*)*\bdecided \d{1,2} [A-Z][a-z]+ \d{4})\)")
_SHORT = {"Pakistan Penal Code, 1860": ("PPC", "taazeerat-e-Pakistan"), "Code of Criminal Procedure, 1898": ("CrPC", "zabta-e-faujdari"),
          "Qanun-e-Shahadat Order, 1984": ("Qanoon-e-Shahadat", "qanoon-e-shahadat"),
          "Control of Narcotic Substances Act, 1997": ("CNSA", "insdaad-e-manshiyat act"),
          "Prevention of Electronic Crimes Act, 2016": ("PECA", "insdaad-e-electronic jaraim act")}
_MARK = re.compile(r"([§©])(\d)")
_RUN = re.compile(r"\{([^{}]*)\}")
_WORD = re.compile(r"[A-Za-z]+(?:['’\-][A-Za-z]+)*")
_URDU_WORD = re.compile(r"[\u0620-\u065F\u066E-\u06D3\u06D5-\u06EF\u06FA-\u06FF]+")
_HERE = frozenset("عدالت سوال بات گواہ مقدمے مقدمہ کیس لیے طرح جواب کورٹ بیان رسید چھری تصویر وقت دونوں سب".split())   # "this", when it comes before these
# Words that are spelled alike in Roman Urdu and English; which one is meant is read from the words around them.
_BOTH = frozenset("is us do in hi main par din sun band bas log mere her are to me so an jail tang rang test tower phone am the per ham mat mail".split())


def skeleton(english: str) -> tuple[str, dict[str, str]]:
    """The line with each law and case it cites replaced by a mark, and what each mark stood for, as rendered from the record."""
    cited: dict[str, str] = {}

    def mark(sign: str):
        def replace(match: re.Match) -> str:
            name = f"{sign}{sum(key[0] == sign for key in cited) + 1}"
            cited[name] = match.group(0)
            return name
        return replace
    return _LAW.sub(mark("§"), _CASE.sub(mark("©"), " ".join(english.split()))), cited


def _cited(name: str, text: str, language: str) -> str:
    """A citation as it is said in the chosen language: its number exactly as the record has it, the law by its court name."""
    if name[0] == "©":
        return "{" + text + "}"
    found = _LAW.fullmatch(text)
    mixed, urdu = _SHORT[found["law"]]
    if language == "ur":
        return f"{urdu} {'ke article' if found['kind'] == 'Article' else 'ki dafa'} {{{found['number']}}}"
    return f"{{{found['kind']} {found['number']}{',' if found['kind'] == 'Article' else ''} {mixed}}}"


class CourtLanguage:
    def __init__(self, lines: Path | list[Path] | None, words: Path, speakers: dict[str, str] | None = None) -> None:
        self.speakers = SPEAKERS | (speakers or {})   # who each part is in this case, for a line a model puts into Urdu
        self.lines: dict[str, dict[str, str]] = {}
        for path in [lines] if isinstance(lines, Path) else lines or []:   # a line two cases share is written once, in the first of them
            for item in yaml.safe_load(path.read_text(encoding="utf-8")) if path.is_file() else []:
                self.lines.setdefault(item["en"], {"mixed": item["mixed"], "ur": item.get("ur", item["mixed"])})
        self.sounds: dict[str, str] = {}
        self.script: dict[str, str] = {}
        self.roman: dict[str, str] = {}
        for row in words.read_text(encoding="utf-8").splitlines():
            if row and not row.startswith("#"):
                roman, sound, urdu = row.split("\t")
                if sound:
                    self.sounds.setdefault(roman, sound)
                    self.script.setdefault(roman, urdu)
                self.roman.setdefault(_plain(urdu), roman)
        self._guessed: dict[str, str] = {}
        self.names: set[str] = set()       # words the captions write with a capital wherever they stand
        for renderings in self.lines.values():
            for text in renderings.values():
                self.names |= {word.lower() for word in re.findall(r"(?<=[a-z,] )[A-Z][a-z]+", _RUN.sub("", text))}
        self._marked: dict[str, str] = {}   # a caption, or a sentence of one, with its English runs still marked
        for renderings in self.lines.values():
            for text in renderings.values():
                self._keep(text)

    def told_of(self, speakers: dict[str, str]) -> "CourtLanguage":
        """The same book, and the same captions kept, for a court where these people speak."""
        other = copy(self)
        other.speakers = SPEAKERS | speakers
        return other

    def _keep(self, marked: str) -> None:
        self._marked.setdefault(_RUN.sub(r"\1", marked), marked)

    # ---- what is shown ----
    def marked(self, english: str, language: str) -> str | None:
        """The line in the court's language with its English runs in braces, or None when some of it has no rendering."""
        text, cited = skeleton(english)
        found = self._whole(text, language)
        if found is None:
            pieces, parts, start = _units(text), [], 0
            while start < len(pieces):
                for end in range(len(pieces), start, -1):
                    item = self._whole(" ".join(pieces[start:end]), language)
                    if item is not None:
                        parts.append(item)
                        start = end
                        break
                else:
                    return None
            if not parts:
                return None
            found = " ".join(parts)
        # the marks were numbered over the whole line; a rendering kept by sentence numbers its own from 1, in the same order
        order = {sign: iter([name for name in cited if name[0] == sign]) for sign in "§©"}
        line = _MARK.sub(lambda mark: _cited(name := next(order[mark[1]]), cited[name], language), found)
        return re.sub(r"((?:^|[.?!:]\s+)\{?)([a-z])", lambda start: start[1] + start[2].upper(), line)   # a sentence that opens with a citation

    def _whole(self, text: str, language: str) -> str | None:
        item = self.lines.get(_renumbered(text))
        return item[language] if item else None

    def shown(self, english: str, language: str) -> str:
        """The caption: the line in the chosen language, or the English where it has no rendering there."""
        if language not in ("mixed", "ur") or not english.strip():
            return english
        marked = self.marked(english, language)
        if marked is None:
            return self.in_roman(english)
        self._keep(marked)
        return _RUN.sub(r"\1", marked)

    def made(self, marked: str) -> str:
        """The caption of a line a model wrote with its English in braces. Outside them every word is Urdu, so one the list
        does not hold is given a sound from its spelling."""
        self._keep(marked)
        for word in _WORD.findall(_RUN.sub(" ", marked)):
            if word.lower() not in self.sounds and word.lower() not in self._guessed:
                self._guessed[word.lower()] = by_spelling(word.lower())
        return _RUN.sub(r"\1", marked)

    # ---- what the voices are given ----
    def is_spoken_urdu(self, caption: str) -> bool:
        """Whether a caption in Latin letters is Urdu, in whole or in good part. A name is neither: "Call Sana Tariq to the
        witness stand." is English, though half its words are in the list of Urdu ones."""
        if caption in self._marked:
            return True
        words = [word.lower() for word in _WORD.findall(caption) if not (word[0].isupper() and word.lower() in self.names)]
        sure = [word for word in words if word not in _BOTH and word in self.sounds]
        return len(sure) >= max(1, .25 * len(words))

    def runs(self, caption: str) -> list[tuple[str, bool]]:
        """The caption cut into Urdu (True) and English (False) runs, its punctuation and spaces kept."""
        marked = self._marked.get(caption)
        if marked is None:   # a line put together from kept ones
            pieces = _units(caption)
            known = [self._marked.get(piece) for piece in pieces]
            marked = " ".join(known) if len(pieces) > 1 and all(known) else caption
        found: list[tuple[str, bool]] = []
        for index, part in enumerate(re.split(r"\{([^{}]*)\}", marked)):
            if index % 2:
                found.append((part, False))
                continue
            words = list(_WORD.finditer(part))
            urdu = [self._urdu(words, place) for place in range(len(words))]
            position = 0
            for match, is_urdu in zip(words, urdu):
                found += [(part[position:match.start()], True)] if match.start() > position else []
                found.append((match.group(), is_urdu))
                position = match.end()
            if position < len(part):
                found.append((part[position:], True))
        return found

    def _urdu(self, words: list[re.Match], place: int) -> bool:
        word = words[place].group().lower()
        if word not in self.sounds:
            return word in self._guessed
        if word not in _BOTH:
            return True
        near = [words[index].group().lower() for index in range(max(0, place - 3), min(len(words), place + 4)) if index != place]
        near = [item for item in near if item not in _BOTH]
        return not near or sum(item in self.sounds for item in near) * 2 >= len(near)

    def spoken(self, caption: str, latin: bool = False) -> str:
        """The caption in Devanagari for a voice, an English word spelled as it is said here (or, with `latin`, left as it is)."""
        from .accent import in_devanagari
        from .voice_cast import speakable

        said = []
        for text, urdu in self.runs(caption):
            if urdu:
                said.append(self.sounds.get(text.lower()) or self._guessed.get(text.lower(), text))
            else:
                english = speakable(text, respell=False)
                said.append(english if latin else in_devanagari(english))
        line = re.sub(r"\s*\((\S{1,3})\)", r" \1", "".join(said))   # the (b) of "302(b)"
        line = re.sub(r",\s*([,.?!])", r"\1", re.sub(r"\s+([,.?!])", r"\1", line))
        return re.sub(r"\b(\d+)\b", lambda number: _hindi_number(int(number[1])), line)

    def in_script(self, caption: str) -> str:
        """The caption in Urdu script, for a voice that reads only that; an English word is written by its sounds."""
        from .accent import in_devanagari
        from .voice_cast import speakable

        said = [self.script.get(text.lower(), text) if urdu else _urdu_letters(in_devanagari(speakable(text, respell=False))) for text, urdu in self.runs(caption)]
        return "".join(said).replace("?", "؟").replace(",", "،").replace(".", "۔")

    # ---- what the player says ----
    def in_roman(self, text: str) -> str:
        """Urdu script in the captions' Roman spelling; Latin letters and digits are left as they are."""
        if not _URDU_WORD.search(text):
            return text
        text = text.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789"))
        words = _URDU_WORD.findall(text)
        out, position, place = [], 0, 0
        spans = [match.span() for match in _URDU_WORD.finditer(text)]
        while place < len(spans):
            for length in (3, 2, 1):   # "بے گناہ" is one word in Roman
                if place + length > len(spans) or (length > 1 and any(text[spans[place + step][1]:spans[place + step + 1][0]].strip() for step in range(length - 1))):
                    continue
                known = self.roman.get(_plain(" ".join(words[place:place + length])))
                if known:
                    follows = words[place + length] if place + length < len(words) else ""
                    begins = place == 0 or bool(re.search(r"[۔؟!.?،,]", text[spans[place - 1][1]:spans[place][0]])) or words[place - 1] in ("کہ", "اور", "تو", "جب")
                    known = _meant(known, words[place - 1] if place else "", follows, begins)
                if known or length == 1:
                    start, end = spans[place][0], spans[place + length - 1][1]
                    said = known or _letters(words[place])
                    out += [text[position:start], said.capitalize() if said in self.names else said]
                    position, place = end, place + length
                    break
        out.append(text[position:])
        roman = re.sub(r"\s+([,.?!])", r"\1", "".join(out).replace("۔", ".").replace("؟", "?").replace("،", ","))
        return re.sub(r"(^\s*|[.?!]\s+)([a-z])", lambda match: match[1] + match[2].upper(), roman)


def _meant(roman: str, before: str, after: str, begins: bool) -> str:
    """Urdu script writes some pairs alike that Roman does not: this and that, what and did, I and in."""
    if roman in _THAT:   # what is asked about in court is mostly past, so "that" unless the word after says otherwise
        return roman if after in _HERE else _THAT[roman]
    if roman in ("kya", "kiya"):
        did = after in ("ہے", "ہیں", "تھا", "گیا", "ہو", "ہوا", "جا", "جاتا", "جائے", "") and not begins and before not in ("نام", "وجہ", "رشتہ", "تعلق", "مطلب", "کا")
        return "kiya" if did else "kya"
    if roman in ("main", "mein"):
        return "main" if begins or after == "نے" else "mein"
    return roman


_THAT = {"is": "us", "in": "un", "isay": "usay", "iska": "uska", "iski": "uski", "iske": "uske", "isi": "usi"}


def _renumbered(text: str) -> str:
    """Marks numbered from 1 within this piece of a line."""
    seen: dict[str, dict[str, int]] = {"§": {}, "©": {}}
    return _MARK.sub(lambda mark: f"{mark[1]}{seen[mark[1]].setdefault(mark[2], len(seen[mark[1]]) + 1)}", text)


def _units(text: str) -> list[str]:
    from .voice_pack import units
    return units(text) if text else sentences(text)


def _plain(urdu: str) -> str:
    """Urdu letters without vowel marks, and with the Arabic forms a recogniser sometimes writes made Urdu."""
    return re.sub(r"[\u064B-\u0652\u0670\u200c]", "", urdu).translate(str.maketrans("يكةهۀ", "یکہہہ")).replace("\u0654", "")


# A word the list does not hold is written letter by letter: readable, not exact, since Urdu leaves its short vowels out.
_BY_LETTER = {"ا": "a", "آ": "aa", "ب": "b", "پ": "p", "ت": "t", "ٹ": "t", "ث": "s", "ج": "j", "چ": "ch", "ح": "h", "خ": "kh", "د": "d", "ڈ": "d", "ذ": "z", "ر": "r", "ڑ": "r", "ز": "z",
              "ژ": "zh", "س": "s", "ش": "sh", "ص": "s", "ض": "z", "ط": "t", "ظ": "z", "ع": "a", "غ": "gh", "ف": "f", "ق": "q", "ک": "k", "گ": "g", "ل": "l", "م": "m", "ن": "n", "ں": "n",
              "و": "o", "ہ": "h", "ھ": "h", "ء": "", "ئ": "i", "ی": "i", "ے": "e", "ؤ": "o", "أ": "a"}


@lru_cache(maxsize=4096)
def _letters(word: str) -> str:
    out = ""
    for index, letter in enumerate(_plain(word)):
        sound = _BY_LETTER.get(letter, "")
        if letter in "وی" and index == 0:
            sound = "w" if letter == "و" else "y"
        if out and sound and out[-1] not in "aeiou" and sound[0] not in "aeiouh" and index < len(word):   # a short vowel stands unwritten between two consonants
            out += "a"
        out += sound
    return out


_SPELT = [("chh", "छ"), ("kh", "ख"), ("gh", "ग़"), ("ch", "च"), ("jh", "झ"), ("th", "थ"), ("dh", "ध"), ("ph", "फ"), ("bh", "भ"), ("sh", "श"), ("zh", "ज़"), ("b", "ब"), ("p", "प"), ("t", "त"), ("j", "ज"), ("h", "ह"), ("d", "द"), ("r", "र"),
          ("z", "ज़"), ("s", "स"), ("f", "फ़"), ("q", "क़"), ("k", "क"), ("g", "ग"), ("l", "ल"), ("m", "म"), ("n", "न"), ("w", "व"), ("v", "व"), ("y", "य"), ("x", "क्स"), ("c", "क")]
_SPELT_VOWELS = [("aayi", "ाई", "आई"), ("aa", "ा", "आ"), ("ai", "ै", "ऐ"), ("ay", "े", "ए"), ("au", "ौ", "औ"), ("ee", "ी", "ई"), ("ei", "े", "ए"), ("oo", "ू", "ऊ"), ("ou", "ो", "ओ"), ("a", "", "अ"), ("i", "ि", "इ"), ("u", "ु", "उ"), ("e", "े", "ए"), ("o", "ो", "ओ")]


@lru_cache(maxsize=4096)
def by_spelling(roman: str) -> str:
    """A Roman Urdu word's sound in Devanagari from its letters alone: near enough to be understood, for a word no list holds."""
    out, rest, consonant = "", re.sub(r"[^a-z]", "", roman.lower()), False
    while rest:
        for letters, sign, letter in _SPELT_VOWELS:
            if rest.startswith(letters):
                rest = rest[len(letters):]
                if not rest and letters in ("a", "i"):   # a word's last a and i are long
                    sign, letter = {"a": ("ा", "आ"), "i": ("ी", "ई")}[letters]
                out, consonant = out + (sign if consonant else letter), False
                break
        else:
            letters, letter = next(((a, b) for a, b in _SPELT if rest.startswith(a)), (rest[0], ""))
            if consonant and letter:
                out += "्"
            out, rest, consonant = out + letter, rest[len(letters):], bool(letter) or consonant
    return out


_DEVANAGARI = {"क़": "ق", "ख़": "خ", "ग़": "غ", "ज़": "ز", "फ़": "ف", "ड़": "ڑ", "ढ़": "ڑھ", "क": "ک", "ख": "کھ", "ग": "گ", "घ": "گھ", "च": "چ", "छ": "چھ", "ज": "ج", "झ": "جھ", "ट": "ٹ", "ठ": "ٹھ", "ड": "ڈ", "ढ": "ڈھ",
               "त": "ت", "थ": "تھ", "द": "د", "ध": "دھ", "न": "ن", "प": "پ", "फ": "پھ", "ब": "ب", "भ": "بھ", "म": "م", "य": "ی", "र": "ر", "ल": "ل", "व": "و", "श": "ش", "स": "س", "ह": "ہ", "ा": "ا", "ि": "ِ", "ी": "ی",
               "ु": "ُ", "ू": "و", "े": "ے", "ै": "ی", "ो": "و", "ौ": "و", "ॉ": "ا", "ं": "ن", "ँ": "ں", "्": "", "अ": "ا", "आ": "آ", "इ": "اِ", "ई": "ای", "उ": "اُ", "ऊ": "او", "ए": "اے", "ऐ": "اے", "ओ": "او", "औ": "او", "ऑ": "آ"}


def _urdu_letters(devanagari: str) -> str:
    out, index = "", 0
    while index < len(devanagari):
        pair = devanagari[index:index + 2]
        if len(pair) == 2 and pair[1] == "़":
            out, index = out + _DEVANAGARI.get(pair, _DEVANAGARI.get(pair[0], "")), index + 2
            continue
        letter, before = devanagari[index], devanagari[index - 1] if index else " "
        after_vowel = before in "ािीुूेैोौॉआइईएऐओऔऑअ"
        if letter in "एऐ" and index + 1 < len(devanagari) and "\u0900" <= devanagari[index + 1] <= "\u097f":
            out, index = out + ("ئی" if after_vowel else "ای"), index + 1
            continue
        if letter in "इई" and after_vowel:
            out, index = out + ("ئی" if letter == "ई" else "ئ"), index + 1
            continue
        joined = letter == "े" and index + 1 < len(devanagari) and "\u0900" <= devanagari[index + 1] <= "\u097f"   # ے only ends a word
        out += "ی" if joined else _DEVANAGARI.get(letter, letter)
        index += 1
    return out


_UNDER_100 = ("शून्य एक दो तीन चार पाँच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस बीस इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस "
              "चालीस इकतालीस बयालीस तैंतालीस चवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास पचास इक्यावन बावन तिरपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ साठ इकसठ बासठ तिरसठ चौंसठ पैंसठ छियासठ सड़सठ अड़सठ उनहत्तर सत्तर इकहत्तर बहत्तर "
              "तिहत्तर चौहत्तर पचहत्तर छिहत्तर सतहत्तर अठहत्तर उनासी अस्सी इक्यासी बयासी तिरासी चौरासी पचासी छियासी सत्तासी अट्ठासी नवासी नब्बे इक्यानवे बानवे तिरानवे चौरानवे पचानवे छियानवे सत्तानवे अट्ठानवे निन्यानवे").split()


def _hindi_number(number: int) -> str:
    parts = []
    for size, name in ((10_000_000, "करोड़"), (100_000, "लाख"), (1000, "हज़ार"), (100, "सौ")):
        count, number = divmod(number, size)
        if count:
            parts.append(f"{_hindi_number(count)} {name}")
    return " ".join(parts + ([_UNDER_100[number]] if number or not parts else []))


# ---- a hearing as the player's court speaks it ---------------------------------------------------------------------------
UNSAID = frozenset({"Feedback"})   # the coach's notes stay in the language of the screen


def present(state, tongue: CourtLanguage, language: str):
    """The hearing with everything spoken in it put in the court's language. The hearing itself is untouched: it stays in
    English, so the player can change the language at any moment and nothing the court decided moves. Each changed line keeps
    its English in metadata["english"]. Law cards, exhibits and the written judgment stay as the record has them."""
    shown = state.model_copy(deep=True)
    said, shown.renderings = state.renderings, {}

    def put(text: str) -> str:
        marked = said.get(f"{language}|{text}")
        return tongue.made(marked) if marked else tongue.shown(text, language)

    for event in [*shown.events, *shown.history]:
        if event.type in UNSAID or not event.text:
            continue
        text = put(event.metadata.get("english") or event.text) if language != "en" else event.text
        if language != "en" and event.metadata.get("english") and text == event.metadata["english"]:
            text = tongue.in_roman(event.text)   # a witness who already answered in Urdu
        text = tongue.in_roman(text)
        if text != event.text:   # what was said in Urdu script keeps it beside the Roman caption; a line of the court's keeps its English
            event.metadata.setdefault("script" if _URDU_WORD.search(event.text) else "english", event.text)
            event.text = text
    if shown.pending_question is not None:
        shown.pending_question.text = put(shown.pending_question.text)
    if shown.ruling_request is not None:
        shown.ruling_request.line = put(shown.ruling_request.line)
    for item in [*shown.suggestions, *(choice for action in shown.available_actions for choice in action.choices)]:
        item.text = put(item.text)
    if shown.judgment is not None:
        shown.judgment.order = put(shown.judgment.order)
    if shown.story is not None:
        shown.story = story_in(shown.story, tongue, language)
    return shown


def story_in(story, tongue: CourtLanguage, language: str):
    """The prologue and the opening of court in the court's language; the case file the player reads stays in English."""
    told = story.model_copy(deep=True)
    for beat in told.beats:
        beat.text = tongue.shown(beat.text, language)
    for name in ("clerk", "opening", "charge", "plea", "plea_recorded", "resumed"):
        setattr(told, name, tongue.shown(getattr(told, name), language))
    return told


# ---- a line nobody wrote beforehand ---------------------------------------------------------------------------------------
SPEAKERS = {"judge_01": "the Judge, a man", "prosecutor_01": "State counsel, a man", "defence_01": "defence counsel, a woman", "accused_01": "the accused, a man"}
STYLES = {"mixed": "the everyday mix of a Lahore courtroom: Urdu sentences with the English words lawyers really use (objection, sustained, statement, evidence, record, cross, leading question, my Lord); a witness speaks plain Urdu with only common English words",
          "ur": "court Urdu throughout: aitraaz, gawah, bayan, shahadat, istighasa, safai, jirah, janab-e-wala; an English word only where Urdu has none"}


# D-455: words of law a translator gives their everyday sense: a judgment said "the identification is unsafe" as "pehchaan
# khatarnak hai" (dangerous). Sent only with a line that uses them, so every other line is asked for as before
COURT_TERMS = ((r"\bunsafe\b", "unsafe (of an identification or a conviction)", "mehfooz nahi"), (r"\bidentification\b", "identification", "shanakht"),
               (r"\bbenefit\s+of\s+(?:the\s+)?doubt\b", "benefit of the doubt", "shak ka faida"), (r"\baccused\b", "the accused", "mulzim"),
               (r"\bacquit", "acquit, acquittal", "bari karna, bariyat"), (r"\brecovery\b", "recovery (of a weapon)", "baramadgi"))


def court_terms(texts: list[str]) -> dict[str, str]:
    return {name: urdu for pattern, name, urdu in COURT_TERMS if any(re.search(pattern, text, re.I) for text in texts)}


async def say_in_court(client, system: str, lines: list[tuple[str, str]], language: str, tongue: CourtLanguage, monitor, session_id: str) -> dict[str, str]:
    """Lines a model or the engine wrote during the hearing, in the court's language, by the model, each checked: {key: marked
    line}. A line that fails a check, or a model that is down, leaves the English to stand."""
    from .bilingual import RENDER_GENERATION, EnglishRendering
    from .llm import LLMUnavailable

    if language not in STYLES or not lines or client.mode != "live":
        return {}
    payload = {"task": "say_in_court", "style": STYLES[language], "lines": [{"n": number, "speaker": tongue.speakers.get(part, "counsel"), "text": text} for number, (part, text) in enumerate(lines, 1)],
               "generation": {**RENDER_GENERATION, "num_predict": min(3000, 200 + 2 * sum(len(text) for _, text in lines))},
               "mandatory_action": f"Return sentences: exactly {len(lines)} items, one for each numbered line, in the same order."}
    if terms := court_terms([text for _, text in lines]):
        payload["court_terms"] = terms
        payload["mandatory_action"] += " Use court_terms for those words of law."
    try:
        result = await client.generate(system, payload, EnglishRendering)
        found = EnglishRendering.model_validate(result.data).sentences
    except (LLMUnavailable, ValueError) as exc:
        monitor.record("court_language.failed", session_id=session_id, error=f"{type(exc).__name__}: {exc}")
        return {}
    if len(found) != len(lines):
        monitor.record("court_language.misaligned", session_id=session_id, lines=len(lines), returned=len(found))
        return {}
    kept = {}
    for (_, english), said in zip(lines, found):
        fault = said_fault(english, said := " ".join(said.split()), tongue)
        if fault:
            monitor.record("court_language.rejected", session_id=session_id, reason=fault)
        else:
            kept[f"{language}|{english}"] = said
    monitor.record("court_language.said", session_id=session_id, lines=len(lines), kept=len(kept))
    return kept


def said_fault(english: str, said: str, tongue: CourtLanguage) -> str:
    """Why a model's Roman Urdu line cannot stand for the English one, or ""."""
    plain = _RUN.sub(r"\1", said)
    if said.count("{") != said.count("}") or re.search(r"[{}\[\]<>]", plain) and not re.search(r"[\[\]<>]", english):
        return "marks"
    if re.search(r"[^\x00-\x7F‘’“”–—…]", plain):
        return "letters of another script"
    digits = lambda text: sorted(re.findall(r"\d+", text))
    if not set(digits(plain)) <= set(digits(english)) or (_LAW.search(english) or _CASE.search(english)) and digits(plain) != digits(english):
        return "numbers changed"
    if not .5 <= len(plain) / max(1, len(english)) <= 2.2:
        return "length"
    words = [word.lower() for word in _WORD.findall(_RUN.sub(" ", said))]
    if len(words) >= 3 and sum(word in tongue.sounds for word in words) < .4 * len(words):
        return "not Urdu"
    if english.rstrip().endswith("?") != plain.rstrip().endswith("?"):
        return "a question changed"
    if re.search(r"\bunsafe\b", english, re.I) and re.search(r"\bkh?atar?nak\b", plain, re.I):
        return "unsafe said as dangerous"
    return ""
