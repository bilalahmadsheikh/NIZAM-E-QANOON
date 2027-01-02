"""D-459 (2 Jan 2027): a number that is a figure, and a lettered insertion read as the unit before it."""
from __future__ import annotations

import pytest

from nizam.corpus import segment as S


@pytest.mark.parametrize("text", [
    "2.5% of the amount standing to the credit of an account at the commencement of the day",   # Zakat and Ushr Acts
    "1.5% of the capital gains \nderived during the quarter:",                                  # ITO 2001, s. 147(5B)
    "19.5%", "10.00% At per unit supply rate", "1[2.5% of the value of the asset", "7.5 per cent of the value",
])
def test_a_decimal_rate_opens_no_unit(text):
    assert S.classify(text) is None
    assert S._classify_body(text, {}) is None


@pytest.mark.parametrize("text,label", [
    ("2. 5% of the face value shall be paid", "2"),             # a space after the stop: item 2, whose text is 5%
    ("3. Charge and collection of Zakat.- (1) Subject to", "3"),
])
def test_a_numbered_item_still_opens(text, label):
    kind, got, _rest = S.classify(text)
    assert kind == "section" and got == label


def test_a_lettered_insertion_is_not_stripped_to_one_already_read():
    # rule 36-A after rule 36, where the contents print 6-A (read) and not 36-A (doc 4420); ITO 116A (doc 4489)
    toc = {"6": "x", "6-A": "y", "36": "z"}
    assert S._repair_label("36-A", toc, {"6", "6-A", "35", "36"}).replace("-", "") == "36A"
    # a true marker: the number before the letter was never read, so the contents decide
    assert S._repair_label("16-A", toc, {"5", "6"}).replace("-", "") == "6A"


def _b(i, text, y):
    return {"id": i, "page_no": 1, "y0": y, "page_height": 792.0, "x0": 126.0, "x1": 206.0, "text": text}


def test_an_earlier_reading_of_a_cut_rate_counts_as_reached():
    # doc 4497's readings called the false units its quota rates opened ("section 8" of '8.2%') text. The rates open
    # nothing now, so those readings have nothing left to correct; one that names a number not printed is still refused.
    blocks = [_b(1, "10.  Seniority.- The seniority shall be fixed by the Government. \n", 60.0), _b(2, "8.2% \n", 90.0)]

    def read(label):
        return S.segment(blocks, structural_overrides={
            "source_text_units": [{"source_block_id": 2, "kind": "section", "label": label}]})

    assert [n.label for n in read("8").flatten() if n.kind == "section"] == ["10"]
    with pytest.raises(ValueError, match="not reached"):
        read("9")


def test_a_refused_build_leaves_no_rules_behind():
    before = S._ACTIVE_PROFILE_RULES.get()
    with pytest.raises(ValueError):
        S.segment([dict(text="1. Short title.", page_no=1, y0=10.0, page_height=800.0, id=1)], profile="unreleased-v4",
                  structural_overrides={"source_contents_marker_blocks": [99]})
    assert S._ACTIVE_PROFILE_RULES.get() == before
