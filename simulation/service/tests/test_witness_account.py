"""The witness's own account (D-412): she answers question by question from fixed facts, never one line on repeat."""
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from service.app.case_rag import CaseRag
from service.app.config import Settings
from service.app.main import create_app
from service.app.objections import ExaminationPlan, load_articles
from service.app.witness import WitnessAccount

CASE = Path(__file__).resolve().parents[2] / "legal" / "cases" / "ahmed_appeal"
ARTICLES = Path(__file__).resolve().parents[2] / "legal" / "evidence" / "qso_examination.yaml"
ACCOUNT = WitnessAccount.load(CASE, set(CaseRag._record_refs))


def _app(runtime_dir):
    return create_app(Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=runtime_dir))


def test_every_planned_question_draws_facts_the_account_holds():
    plan = ExaminationPlan.load(CASE, load_articles(ARTICLES))
    for question in plan.questions.values():
        assert plan.account.get(question.draws), question.id
        if question.rephrase:
            assert plan.account.get(question.rephrase_draws), question.id


def test_the_account_refuses_hearsay_open_to_free_questions_and_unknown_record_links():
    data = yaml.safe_load((CASE / "witness_pw1.yaml").read_text(encoding="utf-8"))
    hearsay = next(item for item in data["facts"] if item["kind"] == "hearsay")
    with pytest.raises(ValueError, match="hearsay and opinion"):
        WitnessAccount({**data, "facts": [{**hearsay, "planned": False, "terms": ["told"]}]})
    with pytest.raises(ValueError, match="not in the agreed record"):
        WitnessAccount({**data, "facts": [{**data["facts"][1], "links": ["record.nowhere"]}]}, set(CaseRag._record_refs))


@pytest.mark.parametrize("question, expected", [
    ("Could you see his face?", "witness.no_face"),
    ("How was the lighting at the gate?", "witness.lighting"),
    ("How far away were you?", "witness.distance"),
    ("For how long did you see him?", "witness.duration"),
    ("Did you see his photograph on television before today?", "witness.photo"),
    ("Were you asked to pick him out at an identification parade?", "witness.no_parade"),
    ("Are you related to the deceased's wife?", "witness.relationship"),
    ("Why did you not name Ahmed to the police?", "witness.why_not_named"),
    ("Was he carrying a knife?", "witness.nothing_in_hands"),
])
def test_a_free_question_finds_the_fact_it_asks_about(question, expected):
    assert ACCOUNT.find(question)[0].id == expected


def test_a_second_question_on_the_same_point_draws_out_the_next_fact():
    first = ACCOUNT.find("Could you see his face clearly in that light?")[0]
    second = ACCOUNT.find("Could you see his face clearly in that light?", said=[first.id])[0]
    assert first.id != second.id


def test_planned_hearsay_and_opinion_never_answer_a_free_question():
    for question in ("What did the residents tell you?", "Why do you think he went there?"):
        assert all(not fact.planned for fact in ACCOUNT.find(question))


def test_she_answers_each_question_in_chief_with_its_own_facts_and_they_go_on_the_record(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        session_id = client.post("/sessions", json={"difficulty": "hard"}).json()["session_id"]
        url = f"/sessions/{session_id}/actions"
        state = client.post(url, json={"type": "CALL_WITNESS"}).json()
        answers = []
        while state["pending_question"] is not None:
            state = client.post(url, json={"type": "NO_OBJECTION"}).json()
            answers += [event["text"] for event in state["events"] if event["type"] == "WitnessSpeak"]
        assert len(answers) >= 5 and len(set(answers)) == len(answers), answers
        assert {entry["phase"] for entry in state["testimony"]} == {"chief"}
        cross = [client.post(url, json={"type": "ASK_QUESTION", "text": text}).json()
                 for text in ("Could you see his face?", "Could you see his face?", "Did you see his photograph on the news?")]
    said = [next(event["text"] for event in reply["events"] if event["type"] == "WitnessSpeak") for reply in cross]
    assert len(set(said)) == 3, said
    assert "witness.photo" in {entry["fact_id"] for entry in cross[-1]["testimony"] if entry["phase"] == "cross"}


def test_hearsay_let_in_goes_on_the_record_and_a_sustained_objection_keeps_it_out(tmp_path):
    def chief_until(client, url, target, action):
        state = client.post(url, json={"type": "CALL_WITNESS"}).json()
        while state["pending_question"] is not None:
            state = client.post(url, json=action if state["pending_question"]["id"] == target else {"type": "NO_OBJECTION"}).json()
        return state

    for action, heard in (({"type": "NO_OBJECTION"}, True), ({"type": "OBJECTION", "subtype": "HEARSAY"}, False)):
        for seed in range(40):  # find a session that draws the hearsay question
            with TestClient(_app(tmp_path / f"{seed}-{heard}")) as client:
                session_id = client.post("/sessions", json={"difficulty": "hard"}).json()["session_id"]
                url = f"/sessions/{session_id}/actions"
                state = chief_until(client, url, "chief.residents_hearsay", action)
                asked = any(entry["question_id"] == "chief.residents_hearsay" for entry in state["objection_record"]) or \
                    any(event.get("metadata", {}).get("question_id") == "chief.residents_hearsay" for event in state["history"])
                if not asked:
                    continue
                facts = {entry["fact_id"] for entry in state["testimony"]}
                assert ("witness.residents_said" in facts) is heard
                break
        else:
            pytest.fail("no session drew the hearsay question")
