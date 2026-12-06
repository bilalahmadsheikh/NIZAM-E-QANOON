"""D-234: the checks' false refusals found in pilot3 (12 of 59 refused quotes were the law's own words; T1 read
"two- thirds", "with power ... to" and "may extend up to" wrongly). Each fix is tested both ways: the law's words now
pass, and the error the check exists for is still refused."""
from __future__ import annotations

import pytest

from nizam.generation import t0, t1


# --- the quote locator ------------------------------------------------------------------------------------------------

def test_a_printed_non_breaking_hyphen_is_a_hyphen():
    rec = "Any bye‑law made by a Board under this Act may provide that a contravention thereof shall be punishable"
    a, z = t0.locate("Any bye-law made by a Board under this Act may provide", rec)
    assert rec[a:z].startswith("Any bye‑law")                     # the span is the record's own text
    assert t0.locate("commits “house-breaking” who", "commits “house‑breaking” who commits") is not None
    assert t0.locate("Any byelaw made by a Board", rec) is None    # a hyphen still is not nothing


def test_a_space_before_a_words_hyphen_is_no_space():
    # D-243: GCA 1897 s.24 as extracted reads "the provisions re -enacted"; the writer quoted the law's own words
    rec = ("shall, so far as it is not inconsistent with the provisions re -enacted, continue in force, and be "
           "deemed to have been made or issued under the provisions so re-enacted")
    q = "so far as it is not inconsistent with the provisions re-enacted, continue in force"
    a, z = t0.locate(q, rec)
    assert rec[a:z].endswith("continue in force") and "re -enacted" in rec[a:z]   # the span is the record's own text
    assert t0.locate("the provisions reenacted, continue in force", rec) is None  # a hyphen still is not nothing
    assert t0.locate("the provisions re enacted, continue in force", rec) is None # nor a space
    # a dash standing between words (spaced both sides, or a dash run) is not touched
    assert t0.locate("shall be paid - in advance", "shall be paid - in advance") is not None
    assert t0.locate("shall be paid in advance", "shall be paid - in advance") is None


def test_a_label_opening_a_list_item_is_layout_not_words():
    rec = ("The Forest Settlement-officer may (i) exclude such land from the limits of the proposed forest; or "
           "(ii) come to an agreement with the owner thereof for the surrender of his rights; or (iii) proceed")
    q = "exclude such land from the limits of the proposed forest; or come to an agreement with the owner"
    a, z = t0.locate(q, rec)
    assert "(ii)" in rec[a:z]                                       # the reader still sees the label
    assert t0.locate("(i) exclude such land from the limits", rec) is not None   # a quote may keep it, too
    assert t0.locate("to come to an agreement with the owner", rec) is None      # an added word still refuses


@pytest.mark.parametrize("quote,record", [
    ("until the period mentioned in sub-section (4) or the pregnancy",
     "until the period mentioned in sub-section (3) or the pregnancy"),
    ("as provided in clauses (a) and (c) of this section", "as provided in clauses (a) and (b) of this section"),
    ("under section 5(b) of the Act", "under section 5(a) of the Act"),
])
def test_a_label_the_words_refer_to_still_counts(quote, record):
    assert t0.locate(quote, record) is None
    assert t0.locate(record, record) is not None


def test_a_laws_number_after_its_title_identifies_the_law_the_words_name():
    rec = ("to be approved securities and approved investments for the purposes of the Insurance Act, 1938 (IV of "
           "1938) and section 282B (2) of the Companies Act, 1913 (VII of 1913)")
    a, z = t0.locate("for the purposes of the Insurance Act, 1938 and section 282B (2) of the Companies Act", rec)
    assert "(IV of 1938)" in rec[a:z]
    assert t0.locate("for the purposes of the Insurance Act, 1939 and section", rec) is None   # the year still counts


# --- T1 ---------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("source", [
    "when the lawful charges of the finder amount to two- thirds of its value",       # broken at a line's hyphen
    "which shall be two third of the total annual expenses of the Institute",          # the singular
    "amount to two-thirds of its value",
])
def test_two_thirds_is_read_in_every_printed_form(source):
    assert t1.check("The finder may sell it when the charges reach two-thirds of its value.", [source + " may"],
                    {"fed"}, None) is None
    assert t1.check("The charges must reach three-fourths of its value.", [source + " shall"], {"fed"},
                    None).startswith("T1_QUANTITY")


def test_an_ordinal_is_not_a_fraction():
    assert t1.quantities("a third party or the Fourth Schedule") == set()


def test_a_power_granted_without_may_supports_a_claim_of_power():
    src = ["The Commission shall be a body corporate having perpetual succession and a common seal with power, "
           "subject to the provisions of this Ordinance, to acquire and hold property, both movable and immovable"]
    assert t1.check("The Commission has the power to acquire and hold property.", src, {"fed"}, None) is None
    # a duty still never becomes a permission
    duty = ["The Board shall exercise the powers conferred on it by this Act."]
    assert t1.check("The Board may exercise these powers.", duty, {"fed"}, None).startswith("T1_MODALITY")


def test_a_ceiling_is_not_a_permission():
    src = ["shall be punishable with fine not exceeding one hundred rupees for each such offence"]
    assert t1.check("The fine for each such offence may extend up to one hundred rupees.", src, {"fed"}, None) is None
    # a permission the source does not grant is still refused
    assert t1.check("The court may waive the fine.", src, {"fed"}, None).startswith("T1_MODALITY")
    # and without a ceiling in the source, "may extend" is still a permission to check
    flat = ["shall be punishable with a fine of one hundred rupees"]
    assert t1.check("The fine may extend to one hundred rupees.", flat, {"fed"}, None).startswith("T1_MODALITY")


def test_a_quote_steps_over_private_use_glyphs_and_the_span_is_the_records_text():
    """D-296: a PDF's symbol-font glyphs (U+E000-U+F8FF) carry no words; a quote of the court's words skipping them is
    located, and the span returned still covers the record's own characters"""
    from nizam.generation.t0 import locate
    text = 'Half the marks are to be "   " obtained from 75 marks of Part-B, which, stand calculated.'
    span = locate("marks are to be obtained from 75 marks of Part-B", text)
    assert span is not None and text[span[0]:span[1]].startswith("marks are to be") \
        and text[span[0]:span[1]].endswith("Part-B")
    assert locate("marks are to be found from 75 marks", text) is None        # other words are still refused
