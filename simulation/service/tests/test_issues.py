import asyncio
import json

import pytest
from fastapi.testclient import TestClient

from service.app.config import Settings
from service.app.diary import CaseDiary, DiaryTurn, Hearing
from service.app.issues import IssueAssessor, IssueJudgement
from service.app.llm import LLMClient, LLMResult, LLMUnavailable, ScriptedClient
from service.app.main import create_app
from service.app.models import AgentReplyData, StateReplyData
from service.app.monitoring import ExecutionMonitor
from service.app.packet import CasePacket
from service.app.register import ArgumentEntry, ArgumentRegister, RegisterExtractionData

SETTINGS = Settings(llm_mode="scripted", voice_enabled=False, monitor_enabled=False)
PACKET = CasePacket.load(SETTINGS.packet_dir)
MONITOR = ExecutionMonitor(SETTINGS.monitor_dir, False, False, "")
SUPPORTED = ("Sana Tariq's section 161 statement recorded that poor lighting prevented facial identification, "
             "no test-identification parade was held, and she identified Ahmed for the first time at trial.")


class JudgementClient(LLMClient):
    mode, provider, model = "live", "ollama", "fake"

    def __init__(self, judgement=None, fail=False):
        self.judgement, self.fail, self.calls = judgement, fail, []

    async def ready(self): return True, "fake", "ok"

    async def generate(self, system, payload, schema):
        self.calls.append(payload)
        if self.fail: raise LLMUnavailable("assessor missing")
        return LLMResult(IssueJudgement.model_validate(self.judgement), "fake", "fake")


def _assessor(client):
    return IssueAssessor(PACKET, client, MONITOR, ArgumentRegister(PACKET, client, MONITOR, "system"), "system")


def _diary():
    diary = CaseDiary(diary_id="0" * 32, user_side="appellant", hearings=[Hearing(number=1, opened_at="t")], created_at="t", updated_at="t")
    diary.turns.append(DiaryTurn(speaker="student", kind="submission", text=SUPPORTED, round="grounds", hearing=1, at="t"))
    return diary


def _argument(id_, side, quote, issue="identification", authorities=("CRPC-161-162",)):
    return ArgumentEntry(id=id_, side=side, issue_id=issue, claim=quote, quote=quote, authority_ids=list(authorities), turn=0, hearing=1, method="model")


def _status(diary, issue_id):
    return next(issue for issue in diary.issues if issue.issue_id == issue_id)


# Supported (authority + record overlap) but does not raise the packet's identification limit on its own wording.
RECORD_ONLY = "Sana Tariq's section 161 statement recorded that poor lighting prevented facial identification."


def test_record_support_needs_real_overlap_with_the_issue_record():
    assessor = _assessor(ScriptedClient())
    refs, authorities = assessor.support(_argument("A-1", "appellant", SUPPORTED))
    assert refs == ["record.identification"] and authorities == ["CRPC-161-162"]
    assert assessor.support(_argument("A-2", "appellant", "The appellant is plainly innocent and the conviction is simply wrong.", authorities=())) == ([], [])


def test_unsupported_arguments_never_reach_the_model():
    client = JudgementClient({"answer": True, "argument_ids": ["A-1"], "reason": "x"})
    diary = _diary()
    changes = asyncio.run(_assessor(client).assess(diary, [_argument("A-1", "appellant", "The conviction is obviously wrong and must go.", authorities=())], 0))
    assert changes == [] and client.calls == [] and _status(diary, "identification").status == "open"


def test_raising_a_reviewed_evidentiary_limit_decides_the_issue_from_the_packet():
    client = JudgementClient(fail=True)  # the model must not be needed
    diary = _diary()
    [change] = asyncio.run(_assessor(client).assess(diary, [_argument("A-1", "appellant", SUPPORTED)], 0))
    assert client.calls == [] and change.method == "packet" and _status(diary, "identification").status == "not_established"
    assert change.reason == "On the fixed record: " + PACKET.issues["identification"]["evidentiary_limits"][0]
    assert change.argument_ids == ["A-1"] and change.record_refs == ["record.identification"] and change.authority_ids == ["CRPC-161-162"]


def test_otherwise_the_model_answers_one_yes_no_question():
    client = JudgementClient({"answer": True, "argument_ids": ["A-1"], "reason": "Her section 161 CrPC statement recorded poor lighting."})
    diary = _diary()
    [change] = asyncio.run(_assessor(client).assess(diary, [_argument("A-1", "appellant", RECORD_ONLY)], 0))
    assert change.method == "model" and change.to_status == "not_established" and "[CRPC-161-162]" in change.reason
    asked = client.calls[0]
    assert "material gap in the State's proof" in asked["question"] and asked["arguments"][0]["record"]["record.identification"]


@pytest.mark.parametrize("judgement, why", [
    ({"answer": False, "argument_ids": ["A-1"], "reason": "No gap."}, "the model said no"),
    ({"answer": True, "argument_ids": ["A-1"], "reason": "As held in PLD 2099 SC 1."}, "citation outside the packet"),
    ({"answer": True, "argument_ids": ["A-1"], "reason": ""}, "no reason"),
])
def test_a_no_or_an_invalid_answer_changes_nothing(judgement, why):
    diary = _diary()
    assert asyncio.run(_assessor(JudgementClient(judgement)).assess(diary, [_argument("A-1", "appellant", RECORD_ONLY)], 0)) == [], why
    assert _status(diary, "identification").status == "open"


def test_unknown_argument_ids_in_an_answer_fall_back_to_the_supported_arguments():
    client = JudgementClient({"answer": True, "argument_ids": ["A-9"], "reason": "Poor lighting on the record."})
    [change] = asyncio.run(_assessor(client).assess(_diary(), [_argument("A-1", "appellant", RECORD_ONLY)], 0))
    assert change.argument_ids == ["A-1"]


def test_the_state_asks_whether_the_issue_is_proved_and_can_only_establish():
    client = JudgementClient({"answer": True, "argument_ids": ["S-1"], "reason": "Corroborated identification."})
    diary = _diary()
    state = ("The State relies on Sana Tariq's identification of Ahmed at trial despite poor lighting in her section 161 statement "
             "because facial identification is corroborated.")
    [change] = asyncio.run(_assessor(client).assess(diary, [_argument("S-1", "state", state)], 0))
    assert change.to_status == "established" and "prove this issue beyond reasonable doubt" in client.calls[0]["question"]


def test_assessor_failure_changes_nothing():
    diary = _diary()
    assert asyncio.run(_assessor(JudgementClient(fail=True)).assess(diary, [_argument("A-1", "appellant", RECORD_ONLY)], 0)) == []
    assert _status(diary, "identification").status == "open"


def test_status_can_be_revised_by_the_other_side_with_a_full_history():
    diary = _diary()
    asyncio.run(_assessor(JudgementClient(fail=True)).assess(diary, [_argument("A-1", "appellant", SUPPORTED)], 0))  # packet limit
    state = ("The State relies on Sana Tariq's identification of Ahmed at trial despite poor lighting in her section 161 statement "
             "because facial identification is corroborated.")
    asyncio.run(_assessor(JudgementClient({"answer": True, "argument_ids": ["S-1"], "reason": "Corroborated identification."}))
                .assess(diary, [_argument("S-1", "state", state)], 0))
    issue = _status(diary, "identification")
    assert issue.status == "established" and [(c.from_status, c.to_status, c.method) for c in issue.history] == [
        ("open", "not_established", "packet"), ("not_established", "established", "model")]


@pytest.mark.parametrize("reply, recorded", [
    ("Counsel, that is noted. What does the record show about the recovery from the shared storeroom?", "What does the record show about the recovery from the shared storeroom?"),
    ("Counsel, identify the precise record fact that connects the knife to the deceased.", "Counsel, identify the precise record fact that connects the knife to the deceased."),
    ("Counsel, your submission on the recovery is supported by the record.", None),  # an assessment, not a question
])
def test_only_real_questions_and_directions_become_bench_questions(reply, recorded):
    assessor = _assessor(ScriptedClient()); diary = _diary()
    diary.turns.append(DiaryTurn(speaker="judge", kind="reply", round="grounds", hearing=1, at="t", text=reply))
    question = assessor.record_question(diary, 1)
    assert (question.text if question else None) == recorded


def test_bench_questions_are_filed_and_answered_only_by_later_arguments_on_their_issue():
    assessor = _assessor(ScriptedClient()); diary = _diary()
    diary.turns.append(DiaryTurn(speaker="judge", kind="reply", round="grounds", hearing=1, at="t",
                                 text="Counsel, that is noted. What does the record show about the recovery from the shared storeroom?"))
    question = assessor.record_question(diary, 1)
    assert question.id == "Q-1" and question.issue_id == "recovery" and question.text.endswith("storeroom?")
    earlier = _argument("A-1", "appellant", "The storeroom recovery is weak.", issue="recovery")                 # turn 0: before the question
    other = _argument("A-2", "appellant", SUPPORTED); other.turn = 2                                             # later, other issue
    assert assessor.mark_answered(diary, [earlier, other]) == [] and question.status == "open"
    reply = _argument("A-3", "appellant", "The knife came from a shared storeroom.", issue="recovery"); reply.turn = 2
    assessor.mark_answered(diary, [reply])
    assert question.status == "answered" and question.answered_by == ["A-3"]


class HearingClient(LLMClient):
    """Judge asks about recovery; register files counsel's sentence under the issue it names; assessor follows the rules."""
    mode, provider, model = "live", "ollama", "fake"

    def __init__(self): self.payloads = []

    async def ready(self): return True, "fake", "ok"

    async def generate(self, system, payload, schema):
        self.payloads.append(payload)
        if schema is RegisterExtractionData:
            return LLMResult(RegisterExtractionData.model_validate({"arguments": [{"sentences": [1], "issue_id": "identification"}]}), "fake", "fake")
        if schema is IssueJudgement:
            return LLMResult(IssueJudgement(answer=True, argument_ids=[payload["arguments"][0]["id"]], reason="Poor lighting and no parade on the record."), "fake", "fake")
        if schema is StateReplyData:
            return LLMResult(StateReplyData(speaker="state_counsel", argument_id="identification_weight"), "fake", "fake")
        return LLMResult(AgentReplyData(speaker="judge", text="Counsel, noted. What connects the knife from the shared storeroom to the deceased?"), "fake", "fake")


def test_the_judge_reads_issue_statuses_and_open_questions_and_the_recap_reports_them(tmp_path):
    client = HearingClient()
    app = create_app(Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path, monitor_enabled=False), llm_client=client)
    with TestClient(app) as http:
        diary_id = http.post("/diaries", json={}).json()["diary_id"]
        created = http.get(f"/diaries/{diary_id}").json()
        assert [issue["issue_id"] for issue in created["issues"]] == ["chain", "identification", "recovery"]  # material links only
        assert {issue["status"] for issue in created["issues"]} == {"open"}
        http.post(f"/diaries/{diary_id}/turns", json={"text": SUPPORTED, "advance": False})
        diary = http.get(f"/diaries/{diary_id}?wait=true").json()
        identification = next(issue for issue in diary["issues"] if issue["issue_id"] == "identification")
        assert identification["status"] == "not_established" and identification["history"][0]["argument_ids"] == ["A-1"]
        assert diary["bench_questions"][0]["issue_id"] == "recovery" and diary["bench_questions"][0]["status"] == "open"
        http.post(f"/diaries/{diary_id}/turns", json={"text": "The knife came from a storeroom shared by the whole building, never matched.", "advance": False})
        judge = [payload for payload in client.payloads if "case_memory" in payload][-1]
        assert {"id": "identification", "status": "not_established"} in judge["case_memory"]["issues"]
        assert judge["case_memory"]["open_bench_questions"][0]["issue_id"] == "recovery"
        assert "aim your closing question at the most important issue whose status is still open" in judge["mandatory_action"]
        http.post(f"/diaries/{diary_id}/adjourn", json={})
        recap = http.post(f"/diaries/{diary_id}/resume").json()["new_turns"][0]["text"]
        assert "On the issues so far: identification: not established" in recap
        assert "remains pending: “What connects the knife" in recap


def test_scripted_demo_moves_an_issue_only_with_record_support(tmp_path):
    app = create_app(Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path, monitor_enabled=False))
    with TestClient(app) as http:
        diary_id = http.post("/diaries", json={}).json()["diary_id"]
        http.post(f"/diaries/{diary_id}/turns", json={"text": "The conviction is plainly wrong and my client is innocent of everything alleged.", "advance": False})
        assert all(issue["status"] == "open" for issue in http.get(f"/diaries/{diary_id}?wait=true").json()["issues"])
        http.post(f"/diaries/{diary_id}/turns", json={"text": SUPPORTED, "advance": False})
        issues = {issue["issue_id"]: issue for issue in http.get(f"/diaries/{diary_id}?wait=true").json()["issues"]}
        assert issues["identification"]["status"] == "not_established" and issues["identification"]["history"][0]["method"] == "packet"  # raised the reviewed limit


def test_diaries_saved_before_the_issue_record_load_with_every_issue_open(tmp_path):
    legacy = json.loads(CaseDiary(diary_id="1" * 32, user_side="appellant", hearings=[Hearing(number=1, opened_at="t")], created_at="t", updated_at="t").model_dump_json())
    legacy.pop("issues"); legacy.pop("bench_questions")
    (tmp_path / "diaries").mkdir(); (tmp_path / "diaries" / f"{'1' * 32}.json").write_text(json.dumps(legacy), encoding="utf-8")
    with TestClient(create_app(Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path, monitor_enabled=False))) as http:
        issues = http.get(f"/diaries/{'1' * 32}").json()["issues"]
        assert len(issues) == 3 and {issue["status"] for issue in issues} == {"open"}


def test_word_forms_match_so_a_recovery_argument_raises_the_recovery_limit():
    recovery = ("Secondly, the knife was recovered two days later from a storeroom shared by the whole building, "
                "and the serology report never identified the deceased's blood.")
    diary = _diary()
    [change] = asyncio.run(_assessor(JudgementClient(fail=True)).assess(diary, [_argument("A-1", "appellant", recovery, issue="recovery", authorities=())], 0))
    assert change.method == "packet" and _status(diary, "recovery").status == "not_established" and change.record_refs == ["record.recovery"]


def test_a_repeated_bench_question_is_recorded_once():
    assessor = _assessor(ScriptedClient()); diary = _diary()
    for _ in range(2):
        diary.turns.append(DiaryTurn(speaker="judge", kind="reply", round="grounds", hearing=1, at="t", text="Counsel, noted. What connects the knife to the deceased?"))
        assessor.record_question(diary, len(diary.turns) - 1)
    assert [question.id for question in diary.bench_questions] == ["Q-1"]


def test_derived_issues_are_not_argued_to_a_status():
    assessor = IssueAssessor(PACKET, JudgementClient(fail=True), MONITOR, ArgumentRegister(PACKET, ScriptedClient(), MONITOR, "system"), "system",
                             ["identification", "recovery", "chain"])
    diary = _diary()
    relief = "For these reasons the appellant asks the Court to allow the appeal under section 423 CrPC and acquit him."
    assert asyncio.run(assessor.assess(diary, [_argument("A-1", "appellant", relief, issue="relief", authorities=("CRPC-423",))], 0)) == []
    assert [issue.issue_id for issue in diary.issues] == ["chain", "identification", "recovery"]
