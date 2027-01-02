"""D-474: the time-limit page offered beneath an answer is offered only when the question plainly says so."""
import pytest

pytest.importorskip("psycopg")
from nizam.domain.limitation.related import _RULES, related
from nizam.domain.limitation.service import table


def keys(q):
    return [r["key"] for r in related(q)]


def test_every_rule_names_a_situation_of_the_page():
    assert {k for k, _ in _RULES} <= set(table()["by_key"])


@pytest.mark.parametrize("q,want", [
    ("My employer has not paid my salary for three months. What can I do?", "wages"),
    ("Mere malik ne teen mahine se tankhwah nahi di", "wages"),
    ("میرے مالک نے تین ماہ سے تنخواہ نہیں دی", "wages"),
    ("A cheque given to me has bounced. What can I do?", "cheque"),
    ("Dost ne udhaar wapas nahi kiya", "money_lent"),
    ("The Rent Controller in Karachi ordered my eviction. How long do I have to appeal?", "rent_appeal"),
    ("میرا کرایہ دار کرایہ نہیں دے رہا", "rent"),
    ("I was dismissed from my job without notice", "grievance"),
    ("I was injured by a machine at the factory where I work. Does my employer have to compensate me?", "work_injury"),
    ("My father died in an accident at work. What can we claim?", "work_injury"),
    ("Factory mein kaam karte hue haadsa ho gaya, muawza milega?", "work_injury"),
    ("کام کے دوران میرا ہاتھ زخمی ہو گیا", "work_injury"),
])
def test_the_page_for_a_plain_trouble(q, want):
    assert keys(q)[0] == want


@pytest.mark.parametrize("q", [
    "How can a wife get khula?",
    "Is that wage allowed?",                                                       # "allowed" holds "owed"
    "My landlord in Lahore wants me out of the house I rent.",                     # the page for a landlord's claim
    "I could not repay the loan secured on my shop. Can the lender sell it?",      # the page for a lender's claim
    "In a cheque dishonour case, does a large amount bring it within the prohibitory clause for bail?",
    "Qabza mukhalifana (adverse possession) se zameen ki milkiyat kab milti hai?",
    "",
])
def test_silent_when_the_page_is_not_theirs(q):
    assert keys(q) == []


def test_it_says_the_page_and_nothing_about_a_period():
    assert all(set(r) == {"key", "say", "say_ur"} for r in related("The civil court decided ex parte. Can I appeal?"))
    assert len(related("The civil court decided against me ex parte on a loan not returned. Can I appeal?")) == 2


def test_the_answer_reads_the_readers_words_then_their_english_then_the_question_it_follows():
    pytest.importorskip("fastapi")
    from nizam.api.answers import AnswerIn, time_limits_about
    def of(q, english=None, **kw):
        return [t["key"] for t in time_limits_about(AnswerIn(q=q, **kw), english)]
    assert of("My employer has not paid my salary.") == ["wages"]
    assert of("Seth ne paisay rok liye hain", "The employer has withheld the worker's wages.") == ["wages"]
    assert of("And in Sindh?", follow_up={"previous": "My employer has not paid my salary."}) == ["wages"]
    assert of("How can a wife get khula?") == []
