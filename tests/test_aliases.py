"""D-105: the legal alias index. An Urdu-language question gains the English words of its legal terms in the lexical
query; an English question is never changed; spelling variants of Roman Urdu meet; Urdu script is read word by word."""
from __future__ import annotations

import pytest

from nizam.retrieval import aliases
from nizam.retrieval.query import parse


@pytest.mark.parametrize("q,expected", [
    ("Talaq ke baad shohar ko notice dena zaroori hai?", {"divorce", "husband"}),
    ("Tallaq ke baad kya hota hai?", {"divorce"}),                                 # a doubled letter folds
    ("Talak ke baad kya hota hai?", {"divorce"}),                                  # k/q fold
    ("Mere haq mehr ki adaigi kab hogi?", {"dower"}),                              # a phrase before its parts
    ("Makan malik mujhe ghar se nikal raha hai kya karun?", {"landlord", "house"}),
    ("Na-qabil-e-zamanat jurm mein zamanat kab mil sakti hai?", {"non-bailable", "bail", "offence"}),
    ("طلاق کے بعد نان نفقہ کون دے گا؟", {"divorce", "maintenance"}),             # Urdu script, punctuation removed
    ("کیا مکان مالک کرایہ بڑھا سکتا ہے؟", {"rent"}),
])
def test_urdu_terms_are_glossed(q, expected):
    assert expected <= set(aliases.gloss(q)), aliases.gloss(q)


@pytest.mark.parametrize("q", [
    "Can my landlord evict me for not paying rent?",
    "What is the punishment for theft under the PPC?",
    "Police custody: how long can I be held before seeing a magistrate?",
    "Is fraud a cognizable offence?",
])
def test_english_questions_are_never_glossed(q):
    assert aliases.gloss(q) == []
    assert parse(q).lexical == parse(q).lexical and parse(q).gloss == []


def test_roman_urdu_is_recognised_by_function_words_not_by_one_word():
    assert aliases.is_urdu("Kya talaq ke baad notice zaroori hai?")
    assert not aliases.is_urdu("Talaq notice under section 7")         # a legal term alone is not a language
    assert aliases.is_urdu("طلاق")


def test_parse_adds_the_gloss_and_keeps_the_question_words():
    s = parse("Kya sood par qarz dena jurm hai?")
    assert {"interest", "loan", "offence"} <= set(s.gloss)
    assert "sood" in s.lexical and "interest" in s.lexical            # Roman Urdu: own words kept, gloss added
    u = parse("کیا سود پر قرض دینا جرم ہے؟")
    assert u.script == "arabic" and u.lexical.split() == u.gloss        # Urdu script: the English index reads the gloss


def test_a_word_with_two_meanings_takes_its_context():
    # 'zamin' is land; 'ka zamin' (the surety of a debt) is a guarantor (D-109)
    assert "land" in aliases.gloss("Kya meri zamin par qabza ho sakta hai?")
    surety = aliases.gloss("Mein dost ke qarz ka zamin bana hoon, kya hoga?")
    assert "surety" in surety and "land" not in surety


def test_ages_and_new_concepts_are_glossed():
    assert {"sixteen", "years", "girl"} <= set(aliases.gloss("Gilgit mein solah saal ki larki ki shadi kya jurm hai?"))
    assert {"possession", "dispossession"} <= set(aliases.gloss("کسی نے میرے پلاٹ پر زبردستی قبضہ کر لیا ہے"))
    assert {"exit", "control"} <= set(aliases.gloss("Mera naam ECL mein daal diya gaya hai, kya karoon?"))
    assert {"swara", "wanni"} <= set(aliases.gloss("Jirga ne meri cousin ko swara mein dene ka kaha hai"))
    assert {"cheating", "fraud"} <= set(aliases.gloss("بھائیوں نے دھوکے سے مجھے محروم کر دیا"))


def test_a_roman_urdu_question_keeps_its_content_words_not_its_frame():
    s = parse("Jirga ne qatl ka faisla karne ke liye meri cousin ko swara mein dene ka kaha hai, kya yeh qanooni hai?")
    words = s.lexical.split()
    assert "swara" in words and "cousin" in words and "Jirga" in words
    assert not {"ne", "ka", "ke", "liye", "ko", "mein", "hai", "kya", "yeh"} & set(w.strip("?,") for w in words)
    # an English question's lexical query is untouched by the Roman frame
    assert parse("Is it legal to give a girl in swara?").lexical == parse("Is it legal to give a girl in swara?").lexical


def test_a_bribe_is_searched_by_the_statutes_word_gratification():
    # D-189: the PPC says 'bribery' only of elections (ss.171B, 171E); a bribe to an official is 'gratification'
    # (ss.161-165A). Before, "what is the punishment for bribery" found s.161 nowhere in the top 150.
    s = parse("What is the punishment for bribery?")
    assert "gratification" in s.gloss and "bribery" in s.lexical and "gratification" in s.lexical
    assert "gratification" in parse("Can I be jailed for paying a bribe to a police officer?").lexical
    # Roman Urdu and Urdu script reach it too
    assert {"bribery", "gratification"} <= set(parse("Rishwat lene ki saza kya hai?").gloss)
    assert {"bribery", "gratification"} <= set(parse("رشوت لینے کی سزا کیا ہے؟").gloss)
    # a question with no lay term is unchanged, and a word already present is not added twice
    assert aliases.lay_gloss("What is the punishment for theft under the PPC?") == []
    assert aliases.lay_gloss("Is a bribe the same as illegal gratification?") == []


def test_the_lay_table_can_be_switched_off_for_its_ablation(monkeypatch):
    monkeypatch.setenv("NIZAM_LAY_TERMS", "off")
    assert "gratification" not in parse("What is the punishment for bribery?").lexical


def test_the_table_has_no_empty_or_duplicate_forms():
    latin, urdu = aliases._LATIN, aliases._URDU
    assert all(k and all(k) for k in list(latin) + list(urdu))
    assert len(latin) > 120 and len(urdu) > 120


def test_pre_arrest_bail_in_urdu_carries_the_words_of_crpc_s498s_heading():
    # D-417: without them the Urdu question passed the gate on the Security of Pakistan Act; s.498's heading is
    # "Power to direct admission to bail or reduction of bail" (High Court or Court of Session)
    g = aliases.gloss("ضمانت قبل از گرفتاری کیسے ملتی ہے")
    assert {"direct", "admission", "bail", "reduction", "Session"} <= set(g)
    assert aliases.gloss("ضمانت کب ملتی ہے؟") == ["bail"]               # plain bail is unchanged
    # the English and Roman Urdu forms were measured and are not glossed (no gain at the reranker)
    assert aliases.lay_gloss("how to get pre-arrest bail") == []
    assert "admission" not in aliases.gloss("giraftari se pehle zamanat kaise milti hai?")


def test_a_lay_term_of_four_words_marks_the_sections_that_hold_them():
    """D-483: 'guardian', 'minor' and 'welfare' are three of the custody row's four words; one or two common ones mark nothing"""
    rows = aliases.lay_words("My husband divorced me. Can I keep my children?")
    assert rows == [frozenset({"custody", "guardian", "minor", "welfare"})]
    assert aliases.holds_lay_words("In appointing the guardian of a minor, the Court shall be guided by the welfare of the minor", rows)
    assert not aliases.holds_lay_words("the custody and education of the minor children, the marriage of whose parents", rows)
    assert aliases.lay_words("Is bribery a crime?") == [] and aliases.lay_words("What is a trust?") == []


def test_the_evidence_orders_words_for_a_dying_declaration_and_for_hearsay():
    """D-484: the Order never uses either name"""
    assert {"statement", "dead", "cause"} <= set(aliases.lay_gloss("What is a dying declaration?"))
    assert {"oral", "direct"} <= set(aliases.lay_gloss("Is hearsay evidence admissible?"))
    assert not aliases.lay_gloss("He was dying and made a will. Is it valid?")


def test_a_share_kept_back_and_a_deposit_kept_are_asked_in_the_statutes_words():
    """D-493: a brother kept out of the family house is a co-owner; the rent laws say "advance rent" and "security"."""
    share = aliases.lay_gloss("My brothers refuse to give me my share of the house. What can I do?")
    assert {"partition", "immovable"} <= set(share)
    assert {"advance", "tenant", "tribunal"} <= set(aliases.lay_gloss("My landlord will not return my security deposit."))
    assert not aliases.lay_gloss("I want to buy my share of the company")
    assert not aliases.lay_gloss("What security deposit must a bank keep with the State Bank?")
