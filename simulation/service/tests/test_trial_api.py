import json
from pathlib import Path

from fastapi.testclient import TestClient

from service.app.config import Settings
from service.app.case_rag import CaseRag
from service.app.llm import LLMClient, LLMResult, LLMUnavailable, ScriptedClient
from service.app.main import create_app
from service.app.models import ConsistencyCheckData, RecordSupportCheckData, WitnessReplyData
from service.app.packet import CasePacket


def _app(runtime_dir):
    return create_app(Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=runtime_dir))


class _CrossDouble(LLMClient):
    """State counsel's examination-in-chief runs on the scripted demo; the double under test answers from
    cross-examination on, so a witness test sees only the player's own questions (D-409)."""
    mode = "live"
    provider = "google"

    def __init__(self, inner: LLMClient) -> None:
        self.inner, self.scripted, self.cross = inner, ScriptedClient(), False

    async def ready(self):
        return await self.inner.ready()

    async def generate(self, system, payload, schema):
        return await (self.inner if self.cross else self.scripted).generate(system, payload, schema)


def _to_cross(client, session_id, double=None):
    """Call the witness and let every question in chief stand; returns the state at the start of cross."""
    url = f"/sessions/{session_id}/actions"
    state = client.post(url, json={"type": "CALL_WITNESS"}).json()
    while state["pending_question"] is not None:
        state = client.post(url, json={"type": "NO_OBJECTION"}).json()
    assert state["examination_phase"] == "cross"
    if double is not None:
        double.cross = True
    return state


def _conclude(client, session_id):
    """End cross-examination and let the re-examination question stand; returns the state at closing."""
    url = f"/sessions/{session_id}/actions"
    state = client.post(url, json={"type": "END_EXAMINATION"}).json()
    assert state["examination_phase"] == "re"
    state = client.post(url, json={"type": "NO_OBJECTION"}).json()
    assert state["stage"] == "closing"
    return state


def test_trial_actions_are_backend_authoritative(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        state = client.post("/sessions").json()
        session_id = state["session_id"]
        assert {action["type"] for action in state["available_actions"]} == {"EXAMINE_EVIDENCE", "PRESENT_EVIDENCE", "PRESENT_CUSTOM_EXHIBIT", "CALL_WITNESS"}
        assert client.post(f"/sessions/{session_id}/actions", json={"type": "ASK_QUESTION", "text": "Can you identify him?"}).status_code == 422

        state = client.post(f"/sessions/{session_id}/actions", json={"type": "EXAMINE_EVIDENCE", "evidence_id": "cdr"}).json()
        assert state["evidence"][0]["inspected"] is True
        assert state["performance"][1] == {"category": "Evidence Handling", "score": 1}
        state = client.post(f"/sessions/{session_id}/actions", json={"type": "CALL_WITNESS"}).json()
        assert [event["type"] for event in state["events"]][:3] == ["LawyerSpeak", "WitnessCalled", "SystemNotice"]
        assert state["pending_question"]["id"] == "chief.introduction"
        assert client.post(f"/sessions/{session_id}/actions", json={"type": "ASK_QUESTION", "text": "Can you identify him?"}).status_code == 422
        while state["pending_question"] is not None:
            state = client.post(f"/sessions/{session_id}/actions", json={"type": "NO_OBJECTION"}).json()
        state = client.post(f"/sessions/{session_id}/actions", json={"type": "ASK_QUESTION", "text": "Could you identify the face in poor lighting?"}).json()
        assert state["feedback"]["metadata"]["score_delta"] == "2"
        assert [event["type"] for event in state["events"]] == ["StudentSpeak", "WitnessSpeak"]
        state = _conclude(client, session_id)
        state = client.post(f"/sessions/{session_id}/actions", json={"type": "SUBMIT_CLOSING", "text": "The fixed record leaves reasonable doubt."}).json()
        assert state["stage"] == "complete"
        assert state["available_actions"] == []
        types = [event["type"] for event in state["events"]]
        assert types[0] == "StudentSpeak" and types[-2:] == ["Verdict", "Feedback"]  # the judgment comes before the verdict (D-412)
        assert state["judgment"]["outcome"] in {"acquitted", "life", "death"}


def test_after_the_evidence_the_court_examines_the_accused_and_the_state_sums_up_before_the_defence_replies(tmp_path):
    """CrPC ss.342, 340(2), 265-F(4) and 265-G(1), as read from the corpus (D-414)."""
    with TestClient(_app(tmp_path)) as client:
        session_id = client.post("/sessions").json()["session_id"]
        _to_cross(client, session_id)
        events = _conclude(client, session_id)["events"]
        speakers = [(event["type"], event["speaker_id"]) for event in events]
        returned = speakers.index(("WitnessReturned", "narrator_01"))
        accused = [index for index, item in enumerate(speakers) if item[1] == "accused_01"]
        assert len(accused) >= 8 and accused[0] > returned  # six circumstances, the oath and the defence evidence
        assert all(speakers[index - 1] == ("JudgeSpeak", "judge_01") for index in accused)  # each answers the Court's question
        summing = [index for index, event in enumerate(events) if event["metadata"].get("beat") == "summing_up"]
        assert speakers[summing[1]] == ("LawyerSpeak", "prosecutor_01") and summing[1] > accused[-1]
        assert speakers[-1] == ("JudgeSpeak", "judge_01") and "reply" in events[-1]["text"].lower()
        text = " ".join(event["text"] for event in events)
        assert "{" not in text and "section 342 of the Code of Criminal Procedure" in text.replace("Code of Criminal Procedure, 1898", "Code of Criminal Procedure")
        complete = client.post(f"/sessions/{session_id}/actions", json={"type": "SUBMIT_CLOSING", "text": "The identification is unsafe."}).json()
    reply = [(event["type"], event["speaker_id"]) for event in complete["events"]]
    assert reply[0] == ("StudentSpeak", "defence_01") and ("LawyerSpeak", "prosecutor_01") not in reply  # the defence has the last word


def test_the_charge_is_read_and_the_plea_recorded_before_the_evidence(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        story = client.get("/sessions/story").json()
    assert "qatl-i-amd" in story["charge"] and "Pakistan Penal Code" in story["charge"] and "{" not in story["charge"]
    assert "not guilty" in story["plea"].lower() and "265-E" in story["plea_recorded"] and "265-D" in story["opening"]


def test_trial_session_recovers_after_backend_restart(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        state = client.post("/sessions").json()
        session_id = state["session_id"]
        client.post(f"/sessions/{session_id}/actions", json={"type": "CALL_WITNESS"})
    with TestClient(_app(tmp_path)) as client:
        recovered = client.get(f"/sessions/{session_id}")
    assert recovered.status_code == 200
    assert recovered.json()["stage"] == "examination"


def test_unused_unity_text_field_is_accepted_for_a_non_text_action(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        state = client.post("/sessions").json()
        response = client.post(f"/sessions/{state['session_id']}/actions", json={"type": "EXAMINE_EVIDENCE", "text": "", "evidence_id": "cdr"})
    assert response.status_code == 200


def test_trial_reaches_verdict_with_backend_owned_feedback(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        session_id = client.post("/sessions").json()["session_id"]
        action_url = f"/sessions/{session_id}/actions"
        client.post(action_url, json={"type": "EXAMINE_EVIDENCE", "evidence_id": "cdr"})
        client.post(action_url, json={"type": "PRESENT_EVIDENCE", "evidence_id": "cdr"})
        _to_cross(client, session_id)
        client.post(action_url, json={"type": "ASK_QUESTION", "text": "Could you identify the face in poor lighting?"})
        closing = _conclude(client, session_id)
        assert [event["type"] for event in closing["events"]][-2:] == ["LawyerSpeak", "JudgeSpeak"]  # the State sums up, then the reply
        complete = client.post(action_url, json={"type": "SUBMIT_CLOSING", "text": "The record does not identify Ahmed."}).json()
    assert complete["stage"] == "complete"
    assert complete["score"] == 9  # evidence 2 + identification question 2 + closing 5; a missed objection costs nothing on medium
    assert "Your objections:" in complete["feedback"]["text"]
    assert complete["feedback"]["metadata"]["category"] == "Argumentation"


def _as_kept_before(tmp_path: Path, session_id: str) -> dict:
    """The hearing out of its own file (D-467), for a test to put back the way an older build kept it: in the one shared file."""
    path = tmp_path / "trial_sessions" / "ahmed_appeal" / f"{session_id}.json"
    data = json.loads(path.read_text(encoding="utf-8")); path.unlink(); del data["owner"]
    return data


def test_trial_store_migrates_sessions_created_before_performance_metrics(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        state = client.post("/sessions").json()
    path = tmp_path / "trial_sessions.json"
    stored = _as_kept_before(tmp_path, state["session_id"])
    stored.pop("performance")
    path.write_text(json.dumps({state["session_id"]: stored}), encoding="utf-8")
    with TestClient(_app(tmp_path)) as client:
        recovered = client.get(f"/sessions/{state['session_id']}")
    assert recovered.status_code == 200
    assert len(recovered.json()["performance"]) == 4


def test_trial_session_store_has_bounded_local_retention(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        session_ids = [client.post("/sessions").json()["session_id"] for _ in range(13)]
        assert client.get(f"/sessions/{session_ids[0]}").status_code == 404
        assert client.get(f"/sessions/{session_ids[-1]}").status_code == 200

    assert {path.stem for path in (tmp_path / "trial_sessions" / "ahmed_appeal").glob("*.json")} == set(session_ids[1:])


def _rag() -> CaseRag:
    # resolve the packet the way the app does, so the test passes from any working directory
    return CaseRag(CasePacket.load(Settings(voice_enabled=False).packet_dir))


def test_case_retrieval_is_case_scoped_for_witness_topics():
    rag = _rag()
    expected = {
        "Could Sana clearly see or identify the person?": "record.identification",
        "What did the CDR show?": "record.cdr",
        "What did CCTV show?": "record.cctv",
        "Where was the knife recovered?": "record.recovery",
    }
    for question, reference in expected.items():
        passages, relevant = rag.retrieve("ahmed_appeal", question)
        assert relevant is True
        assert reference in {passage.reference_id for passage in passages}
        assert {passage.case_id for passage in passages} == {"ahmed_appeal"}


def test_off_topic_questions_are_not_marked_relevant():
    # Concern 2: a lone interrogative-filler collision ("show", "that") must not read as on-topic,
    # so the strict unsupported-answer guard in _validate_witness_reply stays reachable.
    rag = _rag()
    for question in (
        "What was the weather like that evening?",
        "Was it raining outside?",
        "What is your favourite colour?",
        "Do you like tea or coffee?",
        "What is the capital of France?",
    ):
        _, relevant = rag.retrieve("ahmed_appeal", question)
        assert relevant is False, question


def test_unsupported_witness_question_is_explicit_and_persisted(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        session_id = client.post("/sessions").json()["session_id"]
        action_url = f"/sessions/{session_id}/actions"
        _to_cross(client, session_id)
        state = client.post(action_url, json={"type": "ASK_QUESTION", "text": "What was the weather?"}).json()
    witness = state["events"][1]
    assert witness["text"] == "I don't know. I can only tell the Court what I saw myself."
    assert witness["metadata"] == {"record_refs": "case.scope", "answerable": "false"}


class _UnavailableWitnessClient(LLMClient):
    mode = "live"
    provider = "google"

    async def ready(self):
        return False, None, "offline"

    async def generate(self, system, payload, schema):
        raise LLMUnavailable("offline")


def test_unavailable_witness_model_does_not_advance_or_persist_action(tmp_path):
    settings = Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path)
    with TestClient(create_app(settings, _UnavailableWitnessClient())) as client:
        session_id = client.post("/sessions").json()["session_id"]
        action_url = f"/sessions/{session_id}/actions"
        before = _to_cross(client, session_id)  # State counsel's questions are answered from the file, with no model (D-429)
        response = client.post(action_url, json={"type": "ASK_QUESTION", "text": "Could you see his face?"})
        after = client.get(f"/sessions/{session_id}").json()
    assert response.status_code == 503
    assert after["pending_question"] == before["pending_question"]
    assert after["score"] == before["score"]
    assert after["events"] == before["events"]


class _FixedWitnessClient(LLMClient):
    mode = "live"
    provider = "google"

    def __init__(self, answer: str, record_refs=("witness.phone_unknown",), answerable: bool = True, record_supported: bool = True) -> None:
        self._reply = WitnessReplyData(answer=answer, answerable=answerable, record_refs=list(record_refs))
        self._record_supported = record_supported

    async def ready(self):
        return True, "fixed", "ready"

    async def generate(self, system, payload, schema):
        if schema is RecordSupportCheckData:
            return LLMResult(data=RecordSupportCheckData(supported=self._record_supported, explanation="unsupported procedural detail" if not self._record_supported else ""), model="fixed", digest="fixed")
        return LLMResult(data=self._reply, model="fixed", digest="fixed")


def _low_session(client):
    return client.post("/sessions", json={"difficulty": "low"}).json()["session_id"]


def _ask(client, session_id, question, double):
    _to_cross(client, session_id, double)
    return client.post(f"/sessions/{session_id}/actions", json={"type": "ASK_QUESTION", "text": question})


def test_sentence_count_ignores_abbreviations_and_decimals_but_sees_real_boundaries():
    from service.app.trial import TrialStore

    count = TrialStore._sentence_count
    assert count("I could not see his face.") == 1
    assert count("The storeroom was shared. No prints were found.") == 2
    # "p.m."/"a.m." dots and decimals are not sentence ends; the real boundary after them is.
    assert count("The phone hit the tower between 7:58 p.m. and 8:42 p.m. It was a broad area.") == 2
    assert count("He left at 11 a.m. and returned at 9 p.m. that day.") == 1
    assert count("The blade was 12.7 cm and 0.3 kg.") == 1
    assert count("I saw someone... near the gate, but not clearly.") == 1
    # genuinely verbose answers are still caught, including when every sentence ends in "p.m."
    assert count("A here. B now. C too. D also. E last.") == 5
    assert count("He came at 7 p.m. She left at 8 p.m. They met at 9 p.m. Police came at 10 p.m.") == 4


def test_faithful_witness_answer_quoting_record_clock_times_is_not_rejected_as_verbose(tmp_path):
    # A grounded two-sentence CDR answer contains "p.m." twice; the conciseness check must count
    # sentences, not dots, or every truthful CDR/CCTV answer 503s (observed live with gemini-3.6-flash).
    answer = (
        "The CDR showed that Ahmed's mobile phone connected to a broad-area tower between "
        "7:58 p.m. and 8:42 p.m. It does not place him inside Bilal's office."
    )
    settings = Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path)
    double = _CrossDouble(_FixedWitnessClient(answer))
    with TestClient(create_app(settings, double)) as client:
        session_id = _low_session(client)
        response = _ask(client, session_id, "What did the CDR show about Ahmed's phone location?", double)
    assert response.status_code == 200
    events = response.json()["events"]
    assert events[1]["type"] == "WitnessSpeak"
    assert events[1]["text"] == answer


def test_genuinely_verbose_witness_answer_is_still_rejected_without_state_change(tmp_path):
    # Grounded content, but five sentences -> the conciseness check must still fire.
    answer = (
        "Ahmed's phone connected to the tower. The tower served a broad area. "
        "It did not place him inside. The office was not covered precisely. The record says only that."
    )
    settings = Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path)
    double = _CrossDouble(_FixedWitnessClient(answer))
    with TestClient(create_app(settings, double)) as client:
        session_id = _low_session(client)
        before = _to_cross(client, session_id, double)
        response = client.post(f"/sessions/{session_id}/actions", json={"type": "ASK_QUESTION", "text": "What did the CDR show?"})
        after = client.get(f"/sessions/{session_id}").json()
    assert response.status_code == 503
    assert after["events"] == before["events"]
    assert after["score"] == before["score"]
    assert "SCRIPTED" not in json.dumps(after)


def test_high_novelty_witness_answer_requires_record_support_before_display(tmp_path):
    # Novelty is only a trigger: the support checker permits a faithful paraphrase and rejects
    # fabricated procedural provenance. Both outcomes remain deterministic in this unit test.
    import json as _json

    q = "Could you identify the man's face in the poor lighting?"
    paraphrase = "The dim light stopped me identifying his face, though I saw a man of Ahmed's general build."
    fabrication = (
        "In my Section 161 statement recorded before the duty magistrate at the police station, I "
        "told the investigating inspector that poor lighting stopped me identifying his face."
    )
    monitor_dir = tmp_path / "mon"
    for answer, record_supported, expected_status in ((paraphrase, True, 200), (fabrication, False, 503)):
        settings = Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path, monitor_dir=monitor_dir)
        double = _CrossDouble(_FixedWitnessClient(answer, record_refs=("witness.police_statement",), record_supported=record_supported))
        with TestClient(create_app(settings, double)) as client:
            session_id = _low_session(client)
            response = _ask(client, session_id, q, double)
        assert response.status_code == expected_status, answer
    events = [
        _json.loads(line)
        for path in monitor_dir.glob("*.jsonl")
        for line in path.read_text(encoding="utf-8").splitlines()
    ]
    validated = [e for e in events if e["event"] == "trial.witness.generation.validated" and e["model"] == "fixed"]
    assert validated and all("ungrounded_term_count" in e for e in validated)
    counts = sorted(e["ungrounded_term_count"] for e in validated)
    assert counts[0] <= 2  # faithful paraphrase
    support_checks = [e for e in events if e["event"] == "trial.witness.record_support.completed"]
    assert support_checks and any(e["supported"] is False for e in support_checks)


def test_evidence_points_are_awarded_once_per_item_and_action_after_restart(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        session_id = client.post("/sessions").json()["session_id"]
        url = f"/sessions/{session_id}/actions"
        for action_type in ("EXAMINE_EVIDENCE", "PRESENT_EVIDENCE"):
            response = client.post(url, json={"type": action_type, "evidence_id": "cdr"})
            assert response.status_code == 200
            assert response.json()["feedback"]["metadata"]["score_delta"] == "1"
        assert response.json()["score"] == 2

    with TestClient(_app(tmp_path)) as client:
        for action_type in ("EXAMINE_EVIDENCE", "PRESENT_EVIDENCE"):
            for _ in range(3):
                response = client.post(url, json={"type": action_type, "evidence_id": "cdr"})
                assert response.status_code == 200
                state = response.json()
                assert state["score"] == 2
                assert state["performance"][1]["score"] == 2
                assert state["feedback"]["metadata"]["score_delta"] == "0"
                assert state["events"], "Repeat review must still return the exhibit event."
        for action_type in ("EXAMINE_EVIDENCE", "PRESENT_EVIDENCE"):
            response = client.post(url, json={"type": action_type, "evidence_id": "cctv"})
            assert response.json()["feedback"]["metadata"]["score_delta"] == "1"
        assert response.json()["score"] == 4


def test_question_topic_and_objection_credit_cannot_be_farmed_after_restart(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        session_id = client.post("/sessions", json={"difficulty": "low"}).json()["session_id"]
        url = f"/sessions/{session_id}/actions"
        _to_cross(client, session_id)
        response = client.post(url, json={"type": "ASK_QUESTION", "text": "Could you identify the face in poor lighting?"})
        assert response.json()["feedback"]["metadata"]["score_delta"] == "2"
        score = response.json()["score"]

    with TestClient(_app(tmp_path)) as client:
        for _ in range(3):
            response = client.post(url, json={"type": "ASK_QUESTION", "text": "Were you able to identify his face?"})
            assert response.status_code == 200
            state = response.json()
            assert state["feedback"]["metadata"]["score_delta"] == "0"
            assert state["score"] == score
            assert state["events"]
        _conclude(client, session_id)
        complete = client.post(url, json={"type": "SUBMIT_CLOSING", "text": "QA completion check."}).json()
        assert complete["stage"] == "complete"
        assert complete["score"] == score + 5


def test_named_entity_question_with_attribute_word_is_not_marked_relevant():
    # Residual from Concern 2 (WITNESS_GROUNDING_FOLLOWUPS.md): "building" is a real record token
    # ("leaving the building"), so a question about its height matched on that word alone even
    # though the record never states a dimension. Only questions that also ask for an attribute
    # ("tall", "which", "what colour") are affected; plain references to the entity are not.
    rag = _rag()
    _, relevant = rag.retrieve("ahmed_appeal", "How tall is the building?")
    assert relevant is False
    # Regression guards: the canonical topics and the already-fixed clean off-topic case must
    # still work, and a question that merely mentions a stop-entity without an attribute word
    # (or that also carries a distinctive/synonym hit) must stay unaffected.
    _, relevant = rag.retrieve("ahmed_appeal", "What did CCTV show about the car?")
    assert relevant is True
    _, relevant = rag.retrieve("ahmed_appeal", "Could Sana clearly see or identify the person?")
    assert relevant is True


class _RetryingWitnessClient(LLMClient):
    """Fails validation on the first call (bad citation), returns a good reply on the second."""
    mode = "live"
    provider = "google"

    def __init__(self) -> None:
        self.calls = 0

    async def ready(self):
        return True, "retrying", "ready"

    async def generate(self, system, payload, schema):
        if schema is ConsistencyCheckData:  # the witness now has answers from chief to compare against
            return LLMResult(data=ConsistencyCheckData(contradicts=False, explanation=""), model="retrying", digest="retrying")
        self.calls += 1
        if self.calls == 1:
            return LLMResult(data=WitnessReplyData(answer="Not in the retrieved passages.", answerable=True, record_refs=["record.not_retrieved"]), model="retrying", digest="retrying")
        return LLMResult(data=WitnessReplyData(answer="I know nothing about his phone.", answerable=True, record_refs=["witness.phone_unknown"]), model="retrying", digest="retrying")


class _AlwaysBadWitnessClient(LLMClient):
    """Fails validation on every call (bad citation), to prove the retry is bounded to one attempt."""
    mode = "live"
    provider = "google"

    def __init__(self) -> None:
        self.calls = 0

    async def ready(self):
        return True, "always-bad", "ready"

    async def generate(self, system, payload, schema):
        self.calls += 1
        return LLMResult(data=WitnessReplyData(answer="Not in the retrieved passages.", answerable=True, record_refs=["record.not_retrieved"]), model="always-bad", digest="always-bad")


def test_witness_validator_rejection_is_retried_once_before_failing(tmp_path):
    settings = Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path)
    client_double = _RetryingWitnessClient()
    double = _CrossDouble(client_double)
    with TestClient(create_app(settings, double)) as client:
        session_id = _low_session(client)
        response = _ask(client, session_id, "What did the CDR show about Ahmed's phone location?", double)
    assert response.status_code == 200
    assert client_double.calls == 2
    events = response.json()["events"]
    assert events[1]["text"] == "I know nothing about his phone."


def test_witness_retry_still_fails_after_a_second_bad_answer(tmp_path):
    settings = Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path)
    client_double = _AlwaysBadWitnessClient()
    double = _CrossDouble(client_double)
    with TestClient(create_app(settings, double)) as client:
        session_id = _low_session(client)
        before = _to_cross(client, session_id, double)
        response = client.post(f"/sessions/{session_id}/actions", json={"type": "ASK_QUESTION", "text": "What did the CDR show?"})
        after = client.get(f"/sessions/{session_id}").json()
    assert response.status_code == 503
    assert client_double.calls == 2
    assert after["events"] == before["events"]
    assert after["score"] == before["score"]


def test_invalid_difficulty_is_rejected(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        response = client.post("/sessions", json={"difficulty": "extreme"})
    assert response.status_code == 422


def test_hard_difficulty_gives_reduced_closing_credit_when_incomplete(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        session_id = client.post("/sessions", json={"difficulty": "hard"}).json()["session_id"]
        url = f"/sessions/{session_id}/actions"
        _to_cross(client, session_id)
        _conclude(client, session_id)
        response = client.post(url, json={"type": "SUBMIT_CLOSING", "text": "The State has not proven its case."}).json()
    assert response["feedback"]["metadata"]["score_delta"] == "2"
    assert "requires inspecting and presenting every exhibit" in response["feedback"]["text"]


def test_hard_difficulty_gives_full_closing_credit_when_procedurally_complete(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        session_id = client.post("/sessions", json={"difficulty": "hard"}).json()["session_id"]
        url = f"/sessions/{session_id}/actions"
        for evidence_id in ("cdr", "cctv", "recovery"):
            client.post(url, json={"type": "EXAMINE_EVIDENCE", "evidence_id": evidence_id})
            client.post(url, json={"type": "PRESENT_EVIDENCE", "evidence_id": evidence_id})
        _to_cross(client, session_id)
        client.post(url, json={"type": "ASK_QUESTION", "text": "Could you identify the face in poor lighting?"})
        _conclude(client, session_id)
        response = client.post(url, json={"type": "SUBMIT_CLOSING", "text": "The identification is unreliable and every exhibit was tested."}).json()
    assert response["feedback"]["metadata"]["score_delta"] == "5"


def test_present_custom_exhibit_scores_once_and_stores_only_filename_and_caption(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        session_id = client.post("/sessions").json()["session_id"]
        url = f"/sessions/{session_id}/actions"
        action = {"type": "PRESENT_CUSTOM_EXHIBIT", "filename": "lock_photo.jpg", "text": "Exhibit A - the storeroom lock"}
        first = client.post(url, json=action).json()
        assert first["feedback"]["metadata"]["score_delta"] == "1"
        assert first["custom_exhibits"] == [{"filename": "lock_photo.jpg", "caption": "Exhibit A - the storeroom lock"}]
        assert first["events"][0]["type"] == "CustomExhibitPresented"
        second = client.post(url, json=action).json()
        assert second["feedback"]["metadata"]["score_delta"] == "0"
        assert len(second["custom_exhibits"]) == 1


def test_present_custom_exhibit_requires_filename_and_caption(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        session_id = client.post("/sessions").json()["session_id"]
        url = f"/sessions/{session_id}/actions"
        assert client.post(url, json={"type": "PRESENT_CUSTOM_EXHIBIT", "filename": "a.jpg"}).status_code == 422
        assert client.post(url, json={"type": "PRESENT_CUSTOM_EXHIBIT", "text": "caption only"}).status_code == 422


class _ScriptableConsistencyClient(LLMClient):
    """Answers witness questions with a fixed reply and answers the consistency check with a
    pre-scripted verdict, so the flagging path can be tested without a real model."""
    mode = "live"
    provider = "google"

    def __init__(self, answer: str, consistency: ConsistencyCheckData) -> None:
        self._answer = answer
        self._consistency = consistency

    async def ready(self):
        return True, "fixed", "ready"

    async def generate(self, system, payload, schema):
        if schema is ConsistencyCheckData:
            return LLMResult(data=self._consistency, model="fixed", digest="fixed")
        if schema is RecordSupportCheckData:
            return LLMResult(data=RecordSupportCheckData(supported=True, explanation=""), model="fixed", digest="fixed")
        return LLMResult(data=WitnessReplyData(answer=self._answer, answerable=True, record_refs=["witness.phone_unknown"]), model="fixed", digest="fixed")


def test_witness_consistency_check_flags_a_real_contradiction(tmp_path):
    settings = Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path)
    contradiction = ConsistencyCheckData(contradicts=True, explanation="She first said there was no CDR record placing her at the location, then said the record placed her there.")
    client_double = _CrossDouble(_ScriptableConsistencyClient("The record does show I was there after all.", contradiction))
    with TestClient(create_app(settings, client_double)) as client:
        session_id = _low_session(client)
        url = f"/sessions/{session_id}/actions"
        _to_cross(client, session_id, client_double)
        # First answer: nothing to compare against yet, so no consistency check should fire.
        first = client.post(url, json={"type": "ASK_QUESTION", "text": "What did the CDR show about Ahmed's phone location?"}).json()
        # Second answer: compared against the first - the scripted client says it contradicts.
        second = client.post(url, json={"type": "ASK_QUESTION", "text": "What did the CDR show about Ahmed's phone location that evening?"}).json()
    assert second["witness_flagged"] is True
    assert second["witness_flag_reason"] == contradiction.explanation
    assert any(event["type"] == "WitnessFlagged" for event in second["events"])


def test_witness_consistency_check_does_not_flag_a_genuine_paraphrase(tmp_path):
    settings = Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path)
    consistent = ConsistencyCheckData(contradicts=False, explanation="")
    client_double = _CrossDouble(_ScriptableConsistencyClient("The phone connected to a broad-area tower, consistent with what I said before.", consistent))
    with TestClient(create_app(settings, client_double)) as client:
        session_id = _low_session(client)
        url = f"/sessions/{session_id}/actions"
        _to_cross(client, session_id, client_double)
        client.post(url, json={"type": "ASK_QUESTION", "text": "What did the CDR show?"})
        second = client.post(url, json={"type": "ASK_QUESTION", "text": "What did the CDR show about the phone location?"}).json()
    assert second["witness_flagged"] is False
    assert second["witness_flag_reason"] is None
    assert not any(event["type"] == "WitnessFlagged" for event in second["events"])


def test_witness_consistency_check_failure_does_not_break_the_answer(tmp_path):
    class _FailingConsistencyClient(_ScriptableConsistencyClient):
        async def generate(self, system, payload, schema):
            if schema is ConsistencyCheckData:
                raise LLMUnavailable("consistency check backend down")
            return await super().generate(system, payload, schema)

    settings = Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path)
    client_double = _CrossDouble(_FailingConsistencyClient("A faithful answer.", ConsistencyCheckData(contradicts=False, explanation="")))
    with TestClient(create_app(settings, client_double)) as client:
        session_id = _low_session(client)
        url = f"/sessions/{session_id}/actions"
        _to_cross(client, session_id, client_double)
        client.post(url, json={"type": "ASK_QUESTION", "text": "What did the CDR show?"})
        response = client.post(url, json={"type": "ASK_QUESTION", "text": "What did the CDR show about the phone location?"})
    assert response.status_code == 200
    assert response.json()["witness_flagged"] is False


def test_transcript_survives_restart_and_get_does_not_duplicate_events(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        session_id = client.post("/sessions").json()["session_id"]
        url = f"/sessions/{session_id}"
        before = len(_to_cross(client, session_id)["history"])
        state = client.post(url + "/actions", json={"type": "ASK_QUESTION", "text": "Could you identify his face?"}).json()
        saved = state["history"]
        assert len(saved) == before + 2
        assert saved[before]["text"] == "Could you identify his face?"
        assert not state["history_truncated"]
        assert client.get(url).json()["history"] == saved
    with TestClient(_app(tmp_path)) as client:
        assert client.get(url).json()["history"] == saved


def test_legacy_transcript_reports_missing_earlier_events(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        session_id = client.post("/sessions").json()["session_id"]
        client.post(f"/sessions/{session_id}/actions", json={"type": "CALL_WITNESS"})
    path = tmp_path / "trial_sessions.json"
    data = _as_kept_before(tmp_path, session_id)
    del data["history"]
    del data["history_truncated"]
    path.write_text(json.dumps({session_id: data}))
    with TestClient(_app(tmp_path)) as client:
        state = client.get(f"/sessions/{session_id}").json()
        assert state["history_truncated"]
        assert state["history"] == state["events"]


def test_history_lists_only_completed_practice_and_survives_restart(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        session_id = client.post("/sessions").json()["session_id"]
        assert "No completed practice" in client.get("/sessions/history").json()["summary"]
        url = f"/sessions/{session_id}/actions"
        _to_cross(client, session_id)
        _conclude(client, session_id)
        response = client.post(url, json={"type": "SUBMIT_CLOSING", "text": "Consider the record."})
        assert response.status_code == 200
        assert "0/3 exhibits reviewed" in response.json()["feedback"]["text"]
    with TestClient(_app(tmp_path)) as client:
        summary = client.get("/sessions/history").json()["summary"]
        assert "Medium difficulty" in summary
        assert "procedure points" in summary
        assert "Consider the record" not in summary
