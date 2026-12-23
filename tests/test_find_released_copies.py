"""tools/find_released_copies.py (D-417): two released texts are copies only when they differ by page furniture."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from find_released_copies import compare, furniture_only, tokens  # noqa: E402


def same(a, b):
    return furniture_only(tokens(a), tokens(b))[0]


def test_page_numbers_and_signature_marks_mid_sentence_are_furniture():
    # the two AJK Rented Premises Buildings Act, 2016 texts (documents 10037 and 10083)
    assert same(", hotel or 143 hostel or provide", ", hotel or hostel or provide")
    assert same("is hereby repealed. Sd/- (Ch.", "is hereby repealed. (Ch.")
    assert same("Power to make rules.- Government may", "Power to make rules- Government may")
    assert same("conferred under this Act.", "conferred under thisAct.")


def test_a_number_that_is_a_reference_or_an_amount_is_law():
    assert not same("under section 5 of this Act", "under section of this Act")
    assert not same("within 30 days of", "within days of")
    assert not same("sections 5 and 6 apply", "sections 5 and apply")
    assert not same("a fine of 500 rupees", "a fine of 5000 rupees")


def test_any_changed_word_is_a_difference():
    assert not same("shall be punished", "may be punished")
    assert not same("the Government may", "the Government may not")


def test_trees_must_hold_the_same_units():
    a = {"s_1": (None, "Short title."), "s_2": (None, "Definitions.")}
    assert compare(a, {"s_1": (None, "Short title.")})[0] is False
    assert compare(a, {"s_1": (None, "Short title. 12"), "s_2": (None, "Definitions.")})[:2] == \
        (True, "same tree and text but for furniture")
