"""Spell out digits as Urdu number words before text reaches a TTS engine.

Urdu numbers 1-99 are each a distinct word (not built from a tens + ones pattern the way English is), so this
table is a fixed lookup, cross-checked against a public Urdu-numerals reference (not reproduced verbatim here,
just the number names themselves, which are not copyrightable facts). 100+ is built by the regular South Asian
place-value pattern: سو (hundred), ہزار (thousand), لاکھ (lakh, 10^5), کروڑ (crore, 10^7).

Needed because both TTS engines tried for the courtroom read raw digits as nonsense or silently drop them
(ml/urdu_tts_eval/FINDINGS.md): "247/2026" must reach the engine as "دو سو سینتالیس / دو ہزار چھبیس", not "247/2026".
"""
from __future__ import annotations

import re

_ONES_TO_99: dict[int, str] = {
    1: "ایک", 2: "دو", 3: "تین", 4: "چار", 5: "پانچ", 6: "چھ", 7: "سات", 8: "آٹھ", 9: "نو", 10: "دس",
    11: "گیارہ", 12: "بارہ", 13: "تیرہ", 14: "چودہ", 15: "پندرہ", 16: "سولہ", 17: "سترہ", 18: "اٹھارہ", 19: "انیس", 20: "بیس",
    21: "اکیس", 22: "بائیس", 23: "تئیس", 24: "چوبیس", 25: "پچیس", 26: "چھبیس", 27: "ستائیس", 28: "اٹھائیس", 29: "انتیس", 30: "تیس",
    31: "اکتیس", 32: "بتیس", 33: "تینتیس", 34: "چونتیس", 35: "پینتیس", 36: "چھتیس", 37: "سینتیس", 38: "اڑتیس", 39: "انتالیس", 40: "چالیس",
    41: "اکتالیس", 42: "بیالیس", 43: "تینتالیس", 44: "چوالیس", 45: "پینتالیس", 46: "چھیالیس", 47: "سینتالیس", 48: "اڑتالیس", 49: "انچاس", 50: "پچاس",
    51: "اکیاون", 52: "باون", 53: "تریپن", 54: "چون", 55: "پچپن", 56: "چھپن", 57: "ستاون", 58: "اٹھاون", 59: "انسٹھ", 60: "ساٹھ",
    61: "اکسٹھ", 62: "باسٹھ", 63: "تریسٹھ", 64: "چوسٹھ", 65: "پینسٹھ", 66: "چھیاسٹھ", 67: "سڑسٹھ", 68: "اڑسٹھ", 69: "انہتر", 70: "ستر",
    71: "اکہتر", 72: "بہتر", 73: "تہتر", 74: "چوہتر", 75: "پچہتر", 76: "چھہتر", 77: "ستہتر", 78: "اٹھہتر", 79: "انیاسی", 80: "اسی",
    81: "اکیاسی", 82: "بیاسی", 83: "تراسی", 84: "چوراسی", 85: "پچاسی", 86: "چھیاسی", 87: "ستاسی", 88: "اٹھاسی", 89: "نواسی", 90: "نوے",
    91: "اکانوے", 92: "بانوے", 93: "ترانوے", 94: "چورانوے", 95: "پچانوے", 96: "چھیانوے", 97: "ستانوے", 98: "اٹھانوے", 99: "ننانوے",
}
_ZERO = "صفر"
_HUNDRED, _THOUSAND, _LAKH, _CRORE = "سو", "ہزار", "لاکھ", "کروڑ"
_DIGITS = re.compile(r"\d+")


def _join(head: str, rest: str) -> str:
    return f"{head} {rest}" if rest else head


def _under_100(n: int) -> str:
    return _ONES_TO_99[n] if n else ""


def _under_1000(n: int) -> str:
    if n < 100:
        return _under_100(n)
    hundreds, rest = divmod(n, 100)
    head = _HUNDRED if hundreds == 1 else f"{_ONES_TO_99[hundreds]} {_HUNDRED}"
    return _join(head, _under_100(rest))


def _under_lakh(n: int) -> str:
    if n < 1000:
        return _under_1000(n)
    thousands, rest = divmod(n, 1000)
    return _join(f"{_under_1000(thousands)} {_THOUSAND}", _under_1000(rest))


def _under_crore(n: int) -> str:
    if n < 100_000:
        return _under_lakh(n)
    lakhs, rest = divmod(n, 100_000)
    return _join(f"{_under_1000(lakhs)} {_LAKH}", _under_lakh(rest))


def number_to_urdu_words(n: int) -> str:
    """Any non-negative integer as Urdu words, South Asian grouping (lakh = 10^5, crore = 10^7)."""
    if n < 0:
        raise ValueError("number_to_urdu_words does not take negative numbers")
    if n == 0:
        return _ZERO
    if n < 10_000_000:
        return _under_crore(n)
    crores, rest = divmod(n, 10_000_000)
    return _join(f"{_under_1000(crores)} {_CRORE}", _under_crore(rest))


def spell_out_numbers(text: str) -> str:
    """Every run of digits in text replaced by its Urdu words (leading zeros read individually: "007" stays exact)."""
    def replace(match: re.Match[str]) -> str:
        digits = match.group(0)
        if len(digits) > 1 and digits[0] == "0":
            return " ".join(_ZERO if digit == "0" else _ONES_TO_99[int(digit)] for digit in digits)
        return number_to_urdu_words(int(digits))

    spelled = _DIGITS.sub(replace, text)
    # A citation slash ("247/2026") now sits between two Urdu phrases; read it as a short pause, not the character.
    return re.sub(r"\s*/\s*", "، ", spelled)
