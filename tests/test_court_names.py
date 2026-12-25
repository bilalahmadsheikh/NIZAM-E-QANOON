"""The courts' names for a provision (D-420): which words before a citation are a name, and which names are kept."""
from __future__ import annotations

import pytest

from nizam.workers.court_names import keep, names_before


def test_the_words_right_before_the_connector_are_the_name():
    assert "pre-arrest bail" in names_before("the petitioner seeks pre-arrest bail under section ")
    assert "private complaint" in names_before("he filed a private complaint u/s ")
    assert "appeal against acquittal" in names_before("this is an appeal against acquittal under ")


def test_no_connector_no_name():
    assert names_before("the petitioner seeks pre-arrest bail and the State opposes") == []
    assert names_before(None) == []


def test_capitals_digits_participles_and_function_words_are_never_names():
    assert names_before("Muhammad Aslam filed under section ") == []          # a party's name
    assert names_before("statements recorded under section ") == []           # a participle, not a name
    assert names_before("the 2019 rules under section ") == []
    assert names_before("learned counsel under section ") == []               # function words at the edge


def test_a_name_is_kept_only_when_recurrent_diverse_distinctive_and_new():
    own = "power to direct admission to bail or reduction of bail"
    assert keep(57, 433, 0.001, 5, 60, own, "pre-arrest bail") == pytest.approx(57 / 433 / 0.001)
    assert keep(9, 433, 0.001, 5, 9, own, "pre-arrest bail") is None          # too few judgments
    assert keep(57, 433, 0.001, 1, 60, own, "pre-arrest bail") is None        # one court
    assert keep(57, 433, 0.001, 5, 20, own, "pre-arrest bail") is None        # one bench's template
    assert keep(57, 433, 0.12, 5, 60, own, "pre-arrest bail") is None         # as common elsewhere in the law
    assert keep(57, 433, 0.001, 5, 60, own, "reduction of bail") is None      # already the law's own words
