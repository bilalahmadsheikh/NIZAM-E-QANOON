import pytest

from service.app.urdu_numbers import number_to_urdu_words, spell_out_numbers


@pytest.mark.parametrize("number, words", [
    (0, "صفر"), (1, "ایک"), (9, "نو"), (10, "دس"), (19, "انیس"), (20, "بیس"),
    (26, "چھبیس"), (47, "سینتالیس"), (54, "چون"), (99, "ننانوے"),
    (100, "سو"), (101, "سو ایک"), (200, "دو سو"), (247, "دو سو سینتالیس"), (999, "نو سو ننانوے"),
    (1000, "ایک ہزار"), (2026, "دو ہزار چھبیس"), (10_000, "دس ہزار"), (99_999, "ننانوے ہزار نو سو ننانوے"),
    (100_000, "ایک لاکھ"), (900_000, "نو لاکھ"),  # the Ahmed packet's debt-dispute amount, PKR 900,000
])
def test_number_to_urdu_words_matches_the_standard_table(number, words):
    assert number_to_urdu_words(number) == words


def test_number_to_urdu_words_rejects_negative_numbers():
    with pytest.raises(ValueError):
        number_to_urdu_words(-1)


def test_spell_out_numbers_reads_a_case_citation_as_two_urdu_phrases():
    assert spell_out_numbers("اپیل نمبر 247/2026") == "اپیل نمبر دو سو سینتالیس، دو ہزار چھبیس"


def test_spell_out_numbers_leaves_non_digit_text_untouched():
    text = "عدالت! سب کھڑے ہو جائیں۔"
    assert spell_out_numbers(text) == text


def test_spell_out_numbers_reads_a_leading_zero_run_digit_by_digit():
    assert spell_out_numbers("007") == "صفر صفر سات"


def test_spell_out_numbers_leaves_no_digits_behind():
    import re
    sample = "دفعہ 423 کے تحت اپیل نمبر 247/2026 کی سماعت 2026 میں ہوئی۔"
    assert not re.search(r"\d", spell_out_numbers(sample))
