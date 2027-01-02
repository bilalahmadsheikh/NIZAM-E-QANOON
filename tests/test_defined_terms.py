"""D-484: a question that asks only what a word means finds the sections that define it; a difference asks two such questions."""
from __future__ import annotations

import pytest

from nizam.retrieval.query import defined_term, search_parts, two_terms


@pytest.mark.parametrize("said,term", [
    ("What is a cognizable offence?", "cognizable offence"), ("what is meant by First Information Report", "first information report"),
    ("Define decree", "decree"), ("What does wrongful gain mean?", "wrongful gain"), ("Who is a holder in due course?", "holder in due course"),
    ("What is the meaning of dishonestly under the Penal Code?", "dishonestly"), ("What is good faith under the Penal Code?", "good faith"),
    ("What is a 'summons-case'?", "summons-case"),
    ("How do I get bail?", None), ("What is the law on bail and who can grant it in Sindh now?", None), ("My salary was not paid. What can I do?", None)])
def test_only_a_question_about_a_meaning_names_a_term(said, term):
    assert defined_term(said) == term


def test_a_difference_is_asked_as_two_meanings():
    assert two_terms("What is the difference between a void and a voidable contract?") == ["What is a void contract?", "What is a voidable contract?"]
    assert two_terms("difference between an offer and an acceptance") == ["What is an offer?", "What is an acceptance?"]
    assert two_terms("What is the difference between inquiry and investigation under the CrPC?") == [
        "What is an inquiry under the CrPC?", "What is an investigation under the CrPC?"]
    assert two_terms("What is a lease?") == [] and two_terms("What is the difference in the fee?") == []


def test_a_text_with_several_questions_is_split_as_before():
    assert search_parts("My rent is late. Can he evict me? What is the notice?") == ["My rent is late. Can he evict me?", "My rent is late. What is the notice?"]
    assert search_parts("Can he evict me?") == []
