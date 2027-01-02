"""Objections during the examination of a witness, ruled live (D-409)."""
import json

import pytest
from fastapi.testclient import TestClient

from service.app.config import Settings
from service.app.llm import LLMClient, LLMResult, LLMUnavailable, ScriptedClient
from service.app.main import create_app
from service.app.models import ObjectionRulingData, StateObjectionData
from service.app.objections import (CHIEF_GROUNDS, GROUND_ARTICLE, ExaminationPlan, ObjectionCheckError, check_ruling,
                                    check_state_objection, load_articles, render_markers)
from service.app.trial import RESERVED_RULING

SETTINGS = Settings(voice_enabled=False)
ARTICLES = load_articles(SETTINGS.evidence_articles)
PLAN = ExaminationPlan.load(SETTINGS.packet_dir, ARTICLES)


def _app(tmp_path, client: LLMClient | None = None):
    settings = Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path)
    return create_app(settings, client) if client else create_app(settings)


def _act(client, session_id, **action):
    return client.post(f"/sessions/{session_id}/actions", json=action)


# ---- the law, as copied from the corpus ------------------------------------------------------------------

def test_every_ground_rests_on_an_article_copied_from_the_corpus_with_its_provision_id():
    for article_id in set(GROUND_ARTICLE.values()) | {"QSO-136", "QSO-138", "QSO-161"}:
        article = ARTICLES[article_id]
        assert article.text and article.heading and len(article.provision_id) == 36
    # The two rules the game turns on are read in the statute's own words, not paraphrased.
    assert "if objected to by the adverse party" in ARTICLES["QSO-137"].text
    assert "introductory or undisputed" in ARTICLES["QSO-137"].text
    assert ARTICLES["QSO-138"].text == "Leading questions may be asked in cross-examination."
    assert "neither the parties nor their agents shall be entitled to make any objection" in ARTICLES["QSO-161"].text


def test_markers_render_from_the_record_and_never_stay_as_markers():
    text = render_markers("The witness may only speak to what she saw [QSO-71].", ARTICLES)
    assert "[QSO-71]" not in text and "Qanun-e-Shahadat Order, 1984, Article 71" in text


# ---- the examination plan ----------------------------------------------------------------------------------

def test_every_flawed_question_rests_on_the_article_for_its_ground_and_can_be_cured():
    for question in PLAN.questions.values():
        if question.flaw != "NONE":
            assert question.article == GROUND_ARTICLE[question.flaw]
            assert question.sustained and (question.rephrase or question.withdraw)
        if question.asked_by == "judge":
            assert question.flaw == "NONE" and question.article == "QSO-161"


@pytest.mark.parametrize("difficulty", ["low", "medium", "hard"])
def test_the_introduction_opens_chief_and_each_session_draws_its_own_order(difficulty):
    first = PLAN.draw_chief(difficulty, "session-a")
    assert first == PLAN.draw_chief(difficulty, "session-a")  # replayable from the session id
    assert first[0] == "chief.introduction"
    rule = PLAN.draw_rules[difficulty]
    assert len(first) == 1 + rule["proper"] + rule["flawed"] + rule["court"]
    assert sum(PLAN.questions[qid].flaw != "NONE" for qid in first) == rule["flawed"]
    orders = {tuple(PLAN.draw_chief(difficulty, f"session-{n}")) for n in range(20)}
    assert len(orders) > 1


def test_a_leading_question_on_disputed_identity_is_sustained_only_on_the_leading_ground():
    question = PLAN.questions["chief.identity_leading"]
    assert PLAN.rule(question, "LEADING", []).outcome == "sustained"
    wrong = PLAN.rule(question, "HEARSAY", [])
    assert wrong.outcome == "wrong_ground" and wrong.flaw == "LEADING" and wrong.text.startswith("Overruled")


def test_leading_on_an_introductory_matter_is_permitted():
    ruling = PLAN.rule(PLAN.questions["chief.introduction"], "LEADING", [])
    assert ruling.outcome == "overruled" and ruling.article == "QSO-137" and "introductory" in ruling.text


def test_no_objection_lies_to_the_courts_own_question():
    for ground in CHIEF_GROUNDS:
        ruling = PLAN.rule(PLAN.questions["chief.court_question"], ground, [])
        assert ruling.outcome == "overruled" and ruling.article == "QSO-161"


def test_re_examination_is_new_matter_unless_cross_examination_reached_it():
    question = PLAN.questions["re.police_statement"]
    assert PLAN.effective(question, [])[0] == "BEYOND_SCOPE"
    assert PLAN.rule(question, "BEYOND_SCOPE", []).outcome == "sustained"
    assert PLAN.effective(question, ["record.identification"])[0] == "NONE"
    assert PLAN.rule(question, "BEYOND_SCOPE", ["record.identification"]).outcome == "overruled"


# ---- the player's objections in the hearing ---------------------------------------------------------------

def test_objecting_on_the_ground_that_lies_is_always_sustained_and_proper_questions_are_let_stand(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        session_id = client.post("/sessions", json={"difficulty": "hard"}).json()["session_id"]
        state = _act(client, session_id, type="CALL_WITNESS").json()
        assert state["pending_question"]["window_seconds"] == 0  # no clock: she answers when the question has been heard (D-429)
        sustained, let_stand = 0, 0
        while state["pending_question"] is not None:
            question = PLAN.questions[state["pending_question"]["id"]]
            flaw = PLAN.effective(question, state["cross_topics"])[0]
            if flaw == "NONE":
                # What lay is said only when it can no longer be taken, so the note comes with the next act (D-429).
                state = _act(client, session_id, type="NO_OBJECTION").json()
                assert state["last_question"]["id"] == question.id
                let_stand += 1
                continue
            state = _act(client, session_id, type="OBJECTION", subtype=flaw).json()
            kinds = [event["type"] for event in state["events"]]
            assert kinds[:2] == ["Objection", "JudgeRuling"]
            assert state["events"][1]["metadata"]["outcome"] == "sustained"
            assert state["feedback"]["metadata"]["score_delta"] == "2"
            assert state["feedback"]["metadata"]["authority_id"] == question.article
            assert state["feedback"]["metadata"]["provision_id"] == ARTICLES[question.article].provision_id
            # Counsel rephrases and the witness answers the cured question, or the question is withdrawn.
            assert kinds[2] == "LawyerSpeak"
            assert ("WitnessSpeak" in kinds) == bool(question.rephrase)
            sustained += 1
        assert state["examination_phase"] == "cross" and sustained == PLAN.draw_rules["hard"]["flawed"] and let_stand
        assert not any(entry["outcome"] == "missed" for entry in state["objection_record"])
        assert next(item for item in state["objectives"] if item["id"] == "objection")["complete"] is True
        assert {action["type"] for action in state["available_actions"]} == {
            "OBJECTION", "ASK_QUESTION", "EXAMINE_EVIDENCE", "PRESENT_EVIDENCE", "PRESENT_CUSTOM_EXHIBIT", "END_EXAMINATION"}


def test_a_leading_question_let_pass_on_hard_costs_a_point_and_is_recorded_as_missed(tmp_path):
    # The draw is seeded by the session id, so a session may draw no leading question: take sessions until one does.
    with TestClient(_app(tmp_path)) as client:
        for _ in range(40):
            session_id = client.post("/sessions", json={"difficulty": "hard"}).json()["session_id"]
            state = _act(client, session_id, type="CALL_WITNESS").json()
            while state["pending_question"] is not None and state.get("examination_phase") != "cross":
                question = PLAN.questions[state["pending_question"]["id"]]
                state = _act(client, session_id, type="NO_OBJECTION").json()
                if question.flaw == "LEADING":
                    assert state["feedback"] is None or "An objection lay" not in state["feedback"]["text"] or question.why not in state["feedback"]["text"]  # not given away while it can still be taken
                    assert "WitnessSpeak" in [event["type"] for event in state["events"]]
                    state = _act(client, session_id, type="NO_OBJECTION" if state["pending_question"] else "END_EXAMINATION").json()
                    assert state["feedback"]["metadata"]["score_delta"] == "-1"
                    assert "silence let it in" in state["feedback"]["text"]
                    assert state["objection_record"][-1]["outcome"] == "missed"
                    return
    pytest.fail("forty hard sessions drew no leading question")  # pragma: no cover


def test_a_meritless_objection_is_overruled_and_costs_more_on_hard(tmp_path):
    for difficulty, cost in (("medium", "-1"), ("hard", "-2")):
        with TestClient(_app(tmp_path / difficulty)) as client:
            session_id = client.post("/sessions", json={"difficulty": difficulty}).json()["session_id"]
            state = _act(client, session_id, type="CALL_WITNESS").json()
            assert state["pending_question"]["id"] == "chief.introduction"
            state = _act(client, session_id, type="OBJECTION", subtype="HEARSAY").json()
            assert state["events"][1]["metadata"]["outcome"] == "overruled"
            assert state["feedback"]["metadata"]["score_delta"] == cost


def test_objection_grounds_follow_the_phase(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        session_id = client.post("/sessions").json()["session_id"]
        state = _act(client, session_id, type="CALL_WITNESS").json()
        objection = next(item for item in state["available_actions"] if item["type"] == "OBJECTION")
        assert "BEYOND_SCOPE" not in objection["subtypes"]
        assert _act(client, session_id, type="OBJECTION", subtype="BEYOND_SCOPE").status_code == 422
        while state["pending_question"] is not None:
            state = _act(client, session_id, type="NO_OBJECTION").json()
        state = _act(client, session_id, type="END_EXAMINATION").json()
        objection = next(item for item in state["available_actions"] if item["type"] == "OBJECTION")
        assert "BEYOND_SCOPE" in objection["subtypes"]
        assert state["pending_question"]["phase"] == "re"


# ---- State counsel's live objections in cross ---------------------------------------------------------------

def _cross(client, difficulty="medium"):
    session_id = client.post("/sessions", json={"difficulty": difficulty}).json()["session_id"]
    state = _act(client, session_id, type="CALL_WITNESS").json()
    while state["pending_question"] is not None:
        state = _act(client, session_id, type="NO_OBJECTION").json()
    return session_id


def test_state_counsel_objects_to_hearsay_in_cross_and_the_witness_does_not_answer(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        session_id = _cross(client)
        state = _act(client, session_id, type="ASK_QUESTION", text="What did the other neighbours tell you about the man?").json()
    kinds = [event["type"] for event in state["events"]]
    assert kinds == ["StudentSpeak", "Objection", "JudgeRuling"]
    assert state["events"][1]["speaker_id"] == "prosecutor_01"
    assert state["events"][2]["text"].startswith("Sustained")
    assert state["feedback"]["metadata"]["score_delta"] == "-1"
    assert "[QSO-71]" not in state["feedback"]["text"] and "Qanun-e-Shahadat Order, 1984, Article 71" in state["feedback"]["text"]
    assert state["objection_record"][-1]["by"] == "prosecution" and state["objection_record"][-1]["outcome"] == "sustained"


def test_a_proper_cross_question_draws_no_objection_and_low_difficulty_never_does(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        session_id = _cross(client)
        state = _act(client, session_id, type="ASK_QUESTION", text="Could you identify the face in poor lighting?").json()
        assert [event["type"] for event in state["events"]] == ["StudentSpeak", "WitnessSpeak"]
        session_id = _cross(client, "low")
        state = _act(client, session_id, type="ASK_QUESTION", text="What did the other neighbours tell you about the man?").json()
        assert "Objection" not in [event["type"] for event in state["events"]]


class _LiveCourtDouble(LLMClient):
    """The scripted demo for everything, except the two live objection turns, which return what the test sets."""
    mode = "live"
    provider = "google"

    def __init__(self, objection=None, ruling=None, unavailable=False) -> None:
        self.scripted, self.objection, self.ruling, self.unavailable = ScriptedClient(), objection, ruling, unavailable

    async def ready(self):
        return True, "double", "ready"

    async def generate(self, system, payload, schema):
        if schema is StateObjectionData and self.unavailable:
            raise LLMUnavailable("down")
        if schema is StateObjectionData and self.objection is not None:
            return LLMResult(data=self.objection, model="double", digest="double")
        if schema is ObjectionRulingData and self.ruling is not None:
            return LLMResult(data=self.ruling, model="double", digest="double")
        return await self.scripted.generate(system, payload, schema)


def test_a_ruling_that_fails_its_checks_reserves_the_objection_for_final_arguments(tmp_path):
    bad = ObjectionRulingData(sustained=True, ruling="Overruled. Proceed.", reason="Mismatched words [QSO-71].", authority_ids=["QSO-71"])
    objection = StateObjectionData(objects=True, ground="SPECULATION", line="Objection, my Lord; that calls for speculation.")
    with TestClient(_app(tmp_path, _LiveCourtDouble(objection, bad))) as client:
        session_id = _cross(client)
        state = _act(client, session_id, type="ASK_QUESTION", text="Could you identify the face in poor lighting?").json()
        kinds = [event["type"] for event in state["events"]]
        assert kinds == ["StudentSpeak", "Objection", "JudgeRuling", "WitnessSpeak"]
        assert state["events"][2]["text"] == RESERVED_RULING
        assert state["objection_record"][-1]["outcome"] == "reserved"
        state = _act(client, session_id, type="END_EXAMINATION").json()
        state = _act(client, session_id, type="NO_OBJECTION").json()
        complete = _act(client, session_id, type="SUBMIT_CLOSING", text="The identification is unsafe.").json()
    assert "1 reserved for final arguments" in complete["feedback"]["text"]


def test_an_objection_that_fails_its_checks_is_not_taken(tmp_path):
    objection = StateObjectionData(objects=True, ground="HEARSAY", line="Objection; see Article 71 and PLD 2021 SC 600.")
    with TestClient(_app(tmp_path, _LiveCourtDouble(objection))) as client:
        session_id = _cross(client)
        state = _act(client, session_id, type="ASK_QUESTION", text="Could you identify the face in poor lighting?").json()
    assert [event["type"] for event in state["events"]] == ["StudentSpeak", "WitnessSpeak"]


def test_a_model_that_does_not_answer_stops_the_question_without_changing_the_hearing(tmp_path):
    with TestClient(_app(tmp_path, _LiveCourtDouble(unavailable=True))) as client:
        session_id = _cross(client)
        before = client.get(f"/sessions/{session_id}").json()
        response = _act(client, session_id, type="ASK_QUESTION", text="Could you identify the face in poor lighting?")
        after = client.get(f"/sessions/{session_id}").json()
    assert response.status_code == 503
    assert after["events"] == before["events"] and after["score"] == before["score"]


# ---- the checks on the two live turns -------------------------------------------------------------------------

def test_state_counsel_may_not_object_that_a_cross_question_is_leading_or_cite_anything():
    with pytest.raises(ObjectionCheckError):
        check_state_objection(StateObjectionData(objects=True, ground="IRRELEVANT", line="Objection, counsel is leading the witness."))
    with pytest.raises(ObjectionCheckError):
        check_state_objection(StateObjectionData(objects=True, ground="HEARSAY", line="Objection under Article 71."))
    with pytest.raises(ObjectionCheckError):
        check_state_objection(StateObjectionData(objects=True, ground="NONE", line="Objection."))
    assert check_state_objection(StateObjectionData(objects=False, ground="NONE", line="stray")).line == ""
    with pytest.raises(ValueError):
        StateObjectionData(objects=True, ground="LEADING", line="Objection, leading.")


@pytest.mark.parametrize("ruling, reason", [
    ("Sustained. But overruled.", "Words disagree [QSO-71]."),
    ("Sustained under Article 71.", "Citation in the ruling [QSO-71]."),
    ("Sustained.", "Article 71 says the evidence must be direct."),
    ("Sustained.", "It rests on another provision [QSO-140]."),
    ("Sustained.", "It rests only on the order of examination [QSO-133]."),
])
def test_a_ruling_is_refused_when_its_words_or_citations_break_the_rules(ruling, reason):
    data = ObjectionRulingData(sustained=True, ruling=ruling, reason=reason, authority_ids=["QSO-71"] if "QSO-133" not in reason else ["QSO-133"])
    with pytest.raises(ObjectionCheckError):
        check_ruling(data, "HEARSAY", ARTICLES, {"QSO-71", "QSO-133", "QSO-138"})


def test_a_sound_ruling_passes_and_its_citations_are_collected():
    data = ObjectionRulingData(sustained=False, ruling="Overruled. The witness may answer.",
                               reason="Leading questions may be put in cross-examination [QSO-138].", authority_ids=["QSO-138"])
    checked = check_ruling(data, "HEARSAY", ARTICLES, {"QSO-71", "QSO-133", "QSO-138"})
    assert checked.authority_ids == ["QSO-138"]


def test_a_session_saved_before_d409_resumes_in_cross_examination(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        session_id = client.post("/sessions").json()["session_id"]
        _act(client, session_id, type="CALL_WITNESS")
    kept = tmp_path / "trial_sessions" / "ahmed_appeal" / f"{session_id}.json"; path = tmp_path / "trial_sessions.json"   # then one file, now one each (D-467)
    data = {session_id: json.loads(kept.read_text(encoding="utf-8"))}; kept.unlink()
    for key in ("examination_phase", "pending_question", "chief_queue", "cross_topics", "objection_record"):
        data[session_id].pop(key)
    path.write_text(json.dumps(data), encoding="utf-8")
    with TestClient(_app(tmp_path)) as client:
        state = client.get(f"/sessions/{session_id}").json()
    assert state["examination_phase"] == "cross" and state["pending_question"] is None
