import asyncio
import json

import pytest
from fastapi.testclient import TestClient

from service.app.config import Settings
from service.app.diary import CaseDiary, DiaryTurn, Hearing
from service.app.llm import LLMClient, LLMResult, LLMUnavailable, ScriptedClient
from service.app.main import _prompt_payload, create_app
from service.app.models import AgentReplyData, SessionRequest, StateReplyData
from service.app.monitoring import ExecutionMonitor
from service.app.packet import CasePacket
from service.app.register import ArgumentEntry, ArgumentRegister, RegisterExtractionData, case_memory

SETTINGS = Settings(llm_mode="scripted", voice_enabled=False, monitor_enabled=False)
PACKET = CasePacket.load(SETTINGS.packet_dir)


class FakeClient(LLMClient):
    """Returns a fixed extraction and records every payload it receives."""
    mode, provider, model = "live", "ollama", "fake"

    def __init__(self, extraction=None, fail=False):
        self.extraction, self.fail, self.payloads = extraction, fail, []

    async def ready(self):
        return True, "fake", "ok"

    async def generate(self, system, payload, schema):
        self.payloads.append(payload)
        if schema is RegisterExtractionData:
            if self.fail: raise LLMUnavailable("extraction model missing")
            return LLMResult(RegisterExtractionData.model_validate(self.extraction), "fake", "fake")
        if schema is StateReplyData:
            return LLMResult(StateReplyData(speaker="state_counsel", argument_id="identification_weight"), "fake", "fake")
        return LLMResult(AgentReplyData(speaker="judge", text="Counsel, what in the record connects the knife to the deceased?"), "fake", "fake")


def _register(client):
    return ArgumentRegister(PACKET, client, ExecutionMonitor(SETTINGS.monitor_dir, False, False, ""), "system")


def _diary(user_side="appellant"):
    return CaseDiary(diary_id="0" * 32, user_side=user_side, hearings=[Hearing(number=1, opened_at="2026-09-27T00:00:00+00:00")],
                     created_at="2026-09-27T00:00:00+00:00", updated_at="2026-09-27T00:00:00+00:00")


def _add_turn(diary, speaker, text):
    diary.turns.append(DiaryTurn(speaker=speaker, kind="submission" if speaker == "student" else "reply", text=text, round="grounds", hearing=1, at="t"))
    return len(diary.turns) - 1


SUBMISSION = ("The first in-court identification is unsafe because her section 161 statement recorded that poor lighting "
              "prevented facial identification. The knife was recovered from a shared storeroom and the blood was never matched.")


def test_packet_state_arguments_map_to_their_issues():
    register = _register(ScriptedClient())
    issues = {argument_id: register.issue_for(PACKET.render_state_reply(argument_id)[0], PACKET.state_arguments[argument_id]["authority_refs"])
              for argument_id in PACKET.state_arguments}
    assert issues == {"motive_and_timing": "chain", "identification_weight": "identification", "cumulative_subject_to_links": "chain",
                      "recovery_limited_weight": "recovery", "appellate_disposition": "relief"}


@pytest.mark.parametrize("text, issue", [
    ("The first in-court identification is unsafe without a test-identification parade.", "identification"),
    ("The recovery from a shared storeroom does not connect Ahmed; there was no DNA match.", "recovery"),
    ("Relief: the appeal should be allowed and the appellant acquitted under section 423 CrPC.", "relief"),
])
def test_counsel_sentences_are_filed_under_the_right_issue(text, issue):
    register = _register(ScriptedClient())
    assert register.issue_for(text, register.cited_authorities(text)) == issue


def test_model_items_are_validated_against_the_submission_and_packet():
    diary = _diary()
    diary.arguments.append(ArgumentEntry(id="S-1", side="state", issue_id="identification", claim="State relies on Sana.", quote="x" * 20, turn=0, hearing=1, method="packet"))
    diary.arguments.append(ArgumentEntry(id="S-2", side="state", issue_id="relief", claim="State on relief.", quote="z" * 20, turn=0, hearing=1, method="packet"))
    client = FakeClient({"arguments": [
        {"sentences": [1], "issue_id": "identification", "responds_to": ["S-1", "S-99", "A-1"]},
        {"sentences": [9], "issue_id": "recovery", "responds_to": ["S-2"]},          # no such sentence
        {"sentences": [2], "issue_id": "no_such_issue", "responds_to": []},
    ]})
    arguments, _ = asyncio.run(_register(client).index_turn(diary, _add_turn(diary, "student", SUBMISSION)))
    assert [entry.id for entry in arguments] == ["A-1", "A-2"]                      # the out-of-range group was dropped
    assert arguments[0].quote == SUBMISSION.split(". ")[0] + "."                       # cut from counsel's own text
    assert arguments[0].authority_ids == ["CRPC-161-162"] and arguments[0].method == "model"
    assert arguments[1].issue_id == "recovery"                                         # unknown issue re-filed from the quote
    assert diary.arguments[0].status == "answered" and diary.arguments[0].answered_by == ["A-1"]
    assert diary.arguments[1].status == "unanswered"                                   # S-2 was only named by the dropped group


def test_sentences_the_model_skips_are_still_indexed():
    diary = _diary()
    client = FakeClient({"arguments": [{"sentences": [1], "issue_id": "identification", "responds_to": []}]})
    arguments, _ = asyncio.run(_register(client).index_turn(diary, _add_turn(diary, "student", "My lord, briefly. " + SUBMISSION)))
    assert [(entry.method, entry.issue_id) for entry in arguments] == [("heuristic", "identification"), ("heuristic", "recovery")]
    # Sentence 1 ("My lord, briefly.") is too short to be an argument, so the model's only group was dropped and both
    # substantive sentences were indexed deterministically instead.
    client = FakeClient({"arguments": [{"sentences": [2], "issue_id": "identification", "responds_to": []}]})
    diary = _diary()
    arguments, _ = asyncio.run(_register(client).index_turn(diary, _add_turn(diary, "student", "My lord, briefly. " + SUBMISSION)))
    assert [(entry.method, entry.issue_id) for entry in arguments] == [("model", "identification"), ("heuristic", "recovery")]


def test_extraction_failure_falls_back_to_deterministic_indexing():
    diary = _diary()
    arguments, _ = asyncio.run(_register(FakeClient(fail=True)).index_turn(diary, _add_turn(diary, "student", SUBMISSION)))
    assert [entry.method for entry in arguments] == ["heuristic", "heuristic"]
    assert [entry.issue_id for entry in arguments] == ["identification", "recovery"]
    assert all(entry.quote in SUBMISSION for entry in arguments)


def test_state_counsel_reply_is_registered_from_the_packet_with_its_concessions():
    diary = _diary()
    diary.arguments.append(ArgumentEntry(id="A-1", side="appellant", issue_id="identification", claim="Unsafe identification.", quote="y" * 20, turn=0, hearing=1, method="model"))
    text, _ = PACKET.render_state_reply("identification_weight")
    client = FakeClient()
    arguments, concessions = asyncio.run(_register(client).index_turn(diary, _add_turn(diary, "state_counsel", text)))
    assert client.payloads == []                                                       # no model call for packet arguments
    assert arguments[0].id == "S-1" and arguments[0].method == "packet" and arguments[0].issue_id == "identification"
    assert arguments[0].authority_ids == ["CRPC-161-162", "SC-NAVEED-2021"]
    assert diary.arguments[0].status == "answered" and diary.arguments[0].answered_by == ["S-1"]
    assert [item.side for item in concessions] == ["state"]
    assert concessions[0].quote.startswith("It accepts that poor lighting prevented facial identification")


@pytest.mark.parametrize("sentence, conceded", [
    ("We concede that motive is established on the record.", True),
    ("The appellant accepts that the CDR places him near the office.", True),
    ("Admittedly, the debt dispute is documented.", True),
    ("The appellant does not accept that the recovery is connected.", False),
    ("We never concede that the chain is complete.", False),
    ("The identification is unsafe.", False),
])
def test_concessions_come_only_from_explicit_admissions(sentence, conceded):
    assert bool(_register(ScriptedClient()).concessions_in(sentence)) is conceded


def test_case_memory_reaches_the_judge_but_not_the_frozen_study_payload(tmp_path):
    client = FakeClient({"arguments": [{"sentences": [1], "issue_id": "identification", "responds_to": []}]})
    app = create_app(Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path, monitor_enabled=False), llm_client=client)
    first_sentence = SUBMISSION.split(". ")[0] + "."
    with TestClient(app) as http:
        diary_id = http.post("/diaries", json={}).json()["diary_id"]
        update = http.post(f"/diaries/{diary_id}/turns", json={"text": SUBMISSION + " We concede that the debt dispute is documented."}).json()
        assert update["indexing_pending"] is True and update["new_arguments"] == []   # the judge's reply is not held up
        stored = http.get(f"/diaries/{diary_id}?wait=true").json()                   # settles the background indexing
        assert [entry["id"] for entry in stored["arguments"]][:2] == ["A-1", "A-2"] and stored["indexed_turns"] == [0, 1]
        assert stored["arguments"][0]["quote"] == first_sentence and stored["arguments"][1]["issue_id"] == "recovery"
        assert stored["concessions"][0]["side"] == "appellant"
        http.post(f"/diaries/{diary_id}/turns", json={"text": "The recovery memo does not name the deceased's blood group at all."})
        judge_payload = next(payload for payload in reversed(client.payloads) if "case_memory" in payload)
        assert judge_payload["case_memory"]["arguments"][0]["claim"] == first_sentence  # the next reply reads the register
        assert judge_payload["case_memory"]["concessions"][0]["side"] == "appellant"
        assert "never contradict a recorded concession" in judge_payload["mandatory_action"]
    study = SessionRequest(case_id="ahmed_appeal", user_side="appellant", round="grounds", prompt_version="judge_v1",
                           transcript=[{"speaker": "student", "text": SUBMISSION}])
    _, payload = _prompt_payload(PACKET, study, SETTINGS)
    assert "case_memory" not in payload and "case_memory" not in payload["mandatory_action"]


def test_scripted_hearing_builds_the_register_and_state_answers_open_points(tmp_path):
    app = create_app(Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path, monitor_enabled=False))
    with TestClient(app) as http:
        diary_id = http.post("/diaries", json={"user_side": "appellant"}).json()["diary_id"]
        for text in ("The appellant seeks acquittal under section 423 CrPC because the chain of circumstances is incomplete.",
                     "The first in-court identification is unsafe without a test-identification parade.",
                     "Each material link must be proved before circumstances can be assessed cumulatively."):
            update = http.post(f"/diaries/{diary_id}/turns", json={"text": text}).json()
        diary = update["diary"]
        state = [entry for entry in diary["arguments"] if entry["side"] == "state"]
        assert len(state) == 2 and all(entry["method"] == "packet" for entry in state)
        assert all(entry["status"] == "answered" for entry in diary["arguments"] if entry["side"] == "appellant" and entry["issue_id"] in {item["issue_id"] for item in state})
        assert any(item["side"] == "state" for item in diary["concessions"])          # State's packet admissions are on record
        http.post(f"/diaries/{diary_id}/adjourn", json={})
        recap = http.post(f"/diaries/{diary_id}/resume").json()["new_turns"][0]["text"]
        assert "concession(s) are recorded" in recap


@pytest.mark.parametrize("text, marked", [
    ("Her section 161 CrPC statement is limited.", "Her [CRPC-161-162] statement is limited."),
    ("Relief lies under section 423(1)(b) of the Code of Criminal Procedure.", "Relief lies under [CRPC-423]."),
    ("Articles 117 and 122 QSO govern the burden.", "[QSO-117-122] govern the burden."),
    ("Section 999 does not exist in the packet.", "Section 999 does not exist in the packet."),
])
def test_bare_statute_sections_resolve_to_packet_markers(text, marked):
    assert PACKET.mark_statute_sections(text) == marked


class PlainCitationJudge(FakeClient):
    def __init__(self, text):
        super().__init__({"arguments": []}); self.text = text

    async def generate(self, system, payload, schema):
        if schema is AgentReplyData:
            self.payloads.append(payload)
            return LLMResult(AgentReplyData(speaker="judge", text=self.text), "fake", "fake")
        return await super().generate(system, payload, schema)


def test_diary_accepts_a_resolvable_plain_section_but_the_study_stays_strict(tmp_path):
    reply = "Counsel, the section 161 CrPC statement recorded poor lighting. What else identifies Ahmed?"
    settings = Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path, monitor_enabled=False)
    with TestClient(create_app(settings, llm_client=PlainCitationJudge(reply))) as http:
        diary_id = http.post("/diaries", json={}).json()["diary_id"]
        update = http.post(f"/diaries/{diary_id}/turns", json={"text": SUBMISSION})
        assert update.status_code == 200
        judge = update.json()["new_turns"][-1]
        assert "[CRPC-161-162]" in judge["text"] and judge["citations"] == ["CRPC-161-162"]
        study = {"case_id": "ahmed_appeal", "user_side": "appellant", "round": "grounds", "prompt_version": "judge_v1",
                 "transcript": [{"speaker": "student", "text": SUBMISSION}]}
        assert http.post("/session/respond", json=study).status_code == 503   # frozen study validation unchanged
    with TestClient(create_app(settings, llm_client=PlainCitationJudge("Counsel, section 999 decides this. Why not?"))) as http:
        diary_id = http.post("/diaries", json={}).json()["diary_id"]
        assert http.post(f"/diaries/{diary_id}/turns", json={"text": SUBMISSION}).status_code == 503  # unresolvable: still rejected
        assert http.get(f"/diaries/{diary_id}").json()["turns"] == []


def test_turns_left_unindexed_by_a_crash_are_caught_up_after_restart(tmp_path):
    settings = Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path, monitor_enabled=False)
    with TestClient(create_app(settings)) as http:
        diary_id = http.post("/diaries", json={}).json()["diary_id"]
        http.post(f"/diaries/{diary_id}/turns", json={"text": SUBMISSION})
        http.get(f"/diaries/{diary_id}?wait=true")
    path = tmp_path / "diaries" / f"{diary_id}.json"
    crashed = json.loads(path.read_text(encoding="utf-8"))
    crashed["arguments"], crashed["concessions"], crashed["indexed_turns"] = [], [], []  # as if the process died mid-indexing
    path.write_text(json.dumps(crashed), encoding="utf-8")
    with TestClient(create_app(settings)) as http:
        assert http.get(f"/diaries/{diary_id}").json()["arguments"] == []
        adjourned = http.post(f"/diaries/{diary_id}/adjourn", json={}).json()          # settles before adjourning
        assert adjourned["indexed_turns"] == [0, 1] and adjourned["arguments"][0]["id"] == "A-1"


def test_a_register_fault_does_not_block_the_hearing(tmp_path, monkeypatch):
    settings = Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path, monitor_enabled=False)
    async def broken(self, diary, turn_index): raise RuntimeError("register bug")
    monkeypatch.setattr(ArgumentRegister, "index_turn", broken)
    with TestClient(create_app(settings)) as http:
        diary_id = http.post("/diaries", json={}).json()["diary_id"]
        assert http.post(f"/diaries/{diary_id}/turns", json={"text": SUBMISSION}).status_code == 200
        assert http.post(f"/diaries/{diary_id}/turns", json={"text": "A second submission on the recovery evidence."}).status_code == 200
        diary = http.get(f"/diaries/{diary_id}?wait=true").json()
        assert len(diary["turns"]) == 6 and diary["indexed_turns"] == []            # hearing continued; turns await a retry
    monkeypatch.undo()
    with TestClient(create_app(settings)) as http:                                   # once fixed, the backlog is indexed
        assert http.get(f"/diaries/{diary_id}?wait=true").json()["indexed_turns"] == [0, 1, 3, 4]


def test_diaries_saved_before_the_register_still_load(tmp_path):
    legacy = json.loads(_diary().model_dump_json()); legacy.pop("arguments"); legacy.pop("concessions")
    (tmp_path / "diaries").mkdir(); (tmp_path / "diaries" / f"{'0' * 32}.json").write_text(json.dumps(legacy), encoding="utf-8")
    app = create_app(Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path, monitor_enabled=False))
    with TestClient(app) as http:
        loaded = http.get(f"/diaries/{'0' * 32}").json()
        assert loaded["arguments"] == [] and loaded["concessions"] == []


def test_case_memory_is_bounded():
    diary = _diary()
    diary.arguments = [ArgumentEntry(id=f"A-{index}", side="appellant", issue_id="chain", claim="c", quote="q" * 20, turn=0, hearing=1, method="model") for index in range(50)]
    assert len(case_memory(diary)["arguments"]) == 30 and case_memory(diary)["arguments"][-1]["id"] == "A-49"
