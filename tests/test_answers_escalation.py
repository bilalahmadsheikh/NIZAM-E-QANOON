"""D-365: T4's escalation reaches the reader. The verified claims' risk tags and the question's words become plain
words above the answer, with one note; nothing of it is the writer's. Tied to T4's own wording, so a change there
breaks this test rather than the app."""
from __future__ import annotations

from dataclasses import replace

from nizam.api import answers
from nizam.generation import t4

from test_generation_g2_t4 import _d as _draft, _packet, _verify


def _d(tags=None):
    """the T4 test draft with no risk tags but the ones given (its block 1 claim carries "liberty" by default)"""
    return _draft(tags={(1, 0): [], **(tags or {})})


def test_every_escalating_tag_has_plain_words():
    assert set(answers.ESCALATION_WORDS) == t4.ESCALATING_TAGS
    assert all("_" not in w for w in answers.ESCALATION_WORDS.values())


def test_t4s_reasons_become_the_readers_words():
    out, _ = _verify(_d(tags={(0, 0): ["liberty", "deadline"]}))
    e = answers.escalation_out(out.escalation)
    assert e["about"] == ["a time limit", "arrest or detention"] and e["question"] is False
    assert e["note"] == answers.ESCALATION_NOTE and "advocate" in e["note"]


def test_a_question_about_arrest_escalates_without_a_tag():
    q = replace(_packet(), question="Can the police arrest me without a warrant for bribery?")
    out, _ = _verify(_d(), packet=q)
    e = answers.escalation_out(out.escalation)
    assert e["question"] is True and e["about"] == []


def test_no_escalation_is_none():
    out, _ = _verify(_d())
    assert out.escalation == () and answers.escalation_out(out.escalation) is None


def test_the_answer_carries_it():
    out, _ = _verify(_d(tags={(0, 0): ["liberty"]}))
    body = answers.answer_out(out, scope={}, mode={})
    assert body["escalate"]["about"] == ["arrest or detention"] and body["escalation"] == list(out.escalation)


def test_a_tag_the_cited_law_does_not_bear_out_does_not_escalate():
    """D-388: the writer tagged `liberty` on half its answers, a civil servant's dismissal included (D-383); a tag stands
    only where the cited records speak of it. The test packet cites the bribery section (imprisonment, a term of years):
    "liberty" and "deadline" are borne out, "eviction" and "custody" are not"""
    out, _ = _verify(_d(tags={(0, 0): ["eviction", "custody"]}))
    assert out.escalation == () and answers.escalation_out(out.escalation) is None
    out, _ = _verify(_d(tags={(0, 0): ["eviction", "liberty"]}))
    assert answers.escalation_out(out.escalation)["about"] == ["arrest or detention"]
