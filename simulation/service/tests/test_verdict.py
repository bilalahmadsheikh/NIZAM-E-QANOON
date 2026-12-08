import asyncio

import pytest
from fastapi.testclient import TestClient

from service.app.config import Settings
from service.app.diary import CaseDiary, Hearing
from service.app.issues import IssueChange, IssueState
from service.app.llm import LLMClient, LLMResult, LLMUnavailable
from service.app.main import create_app
from service.app.monitoring import ExecutionMonitor
from service.app.packet import CasePacket, PacketError
from service.app.register import ArgumentEntry
from service.app.verdict import DecisionRules, ReasonsData, VerdictWriter, decide

SETTINGS = Settings(llm_mode="scripted", voice_enabled=False, monitor_enabled=False)
PACKET = CasePacket.load(SETTINGS.packet_dir)
RULES = DecisionRules.load(SETTINGS.decision_rules_dir, PACKET)
MONITOR = ExecutionMonitor(SETTINGS.monitor_dir, False, False, "")
IDENTIFICATION = ("Sana Tariq's section 161 statement recorded that poor lighting prevented facial identification, "
                  "and she identified Ahmed for the first time at trial.")


@pytest.mark.parametrize("statuses, outcome", [
    ({"identification": "not_established"}, "acquittal"),
    ({"identification": "established", "recovery": "established", "chain": "not_established"}, "acquittal"),
    ({}, "dismissal"),                                                        # nothing shown wrong: no ground to interfere
    ({"identification": "established", "recovery": "established", "chain": "established"}, "dismissal"),
    ({"reasonable_doubt": "not_established"}, "dismissal"),                   # not a material issue in this case's rules
])
def test_outcome_follows_the_rules_over_material_issues(statuses, outcome):
    assert decide(RULES, statuses)["outcome"] == outcome


def test_rules_are_checked_against_the_case(tmp_path):
    assert RULES.material_issues == ["identification", "recovery", "chain"] and RULES.outcomes["acquittal"]["provision"] == "section 423(1)(b) CrPC"
    (tmp_path / "criminal_appeal_s423.yaml").write_text((SETTINGS.decision_rules_dir / "criminal_appeal_s423.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "cases.yaml").write_text("ahmed_appeal:\n  rules: criminal_appeal_s423\n  material_issues: [identification, alibi]\n", encoding="utf-8")
    with pytest.raises(PacketError):
        DecisionRules.load(tmp_path, PACKET)
    (tmp_path / "cases.yaml").write_text("other_case:\n  rules: criminal_appeal_s423\n  material_issues: []\n", encoding="utf-8")
    assert DecisionRules.load(tmp_path, PACKET) is None


class ReasonsClient(LLMClient):
    mode, provider, model = "live", "ollama", "fake"

    def __init__(self, paragraphs=None, fail=False): self.paragraphs, self.fail = paragraphs, fail

    async def ready(self): return True, "fake", "ok"

    async def generate(self, system, payload, schema):
        if self.fail: raise LLMUnavailable("writer missing")
        return LLMResult(ReasonsData.model_validate({"paragraphs": self.paragraphs}), "fake", "fake")


def _decided_diary():
    diary = CaseDiary(diary_id="0" * 32, user_side="appellant", hearings=[Hearing(number=1, opened_at="t")], created_at="t", updated_at="t")
    diary.arguments.append(ArgumentEntry(id="A-1", side="appellant", issue_id="identification", claim=IDENTIFICATION, quote=IDENTIFICATION,
                                         authority_ids=["CRPC-161-162"], turn=0, hearing=1, method="model"))
    diary.issues = [IssueState(issue_id=issue_id, question=issue["question"]) for issue_id, issue in PACKET.issues.items()]
    diary.issues[1].status = "not_established"  # identification
    diary.issues[1].history.append(IssueChange(turn=0, hearing=1, from_status="open", to_status="not_established", argument_ids=["A-1"],
                                               record_refs=["record.identification"], authority_ids=["CRPC-161-162"],
                                               reason="Poor lighting and no parade on the record.", method="model"))
    return diary


def test_each_reason_paragraph_is_validated_and_bad_ones_are_rebuilt_from_the_record():
    writer = VerdictWriter(PACKET, ReasonsClient([
        {"issue_id": "identification", "text": "The identification is unsafe (A-1); her [CRPC-161-162] statement recorded poor lighting."},
        {"issue_id": "recovery", "text": "The appeal must be dismissed on recovery."},              # contradicts the outcome
        {"issue_id": "chain", "text": "As (A-9) showed, the chain is broken."},                    # cites an argument never made
    ]), MONITOR, RULES, "system")
    verdict = asyncio.run(writer.deliver(_decided_diary()))
    assert verdict.outcome == "acquittal" and verdict.rule == "any_material_not_established"
    methods = {paragraph.issue_id: paragraph.method for paragraph in verdict.reasons}
    assert methods == {"identification": "model", "recovery": "record", "chain": "record"}
    assert [paragraph.issue_id for paragraph in verdict.reasons] == ["identification", "recovery", "chain"]
    assert "No submission supported by the record moved this issue" in verdict.reasons[1].text


def test_a_paragraph_must_cite_the_arguments_its_finding_rests_on():
    writer = VerdictWriter(PACKET, ReasonsClient([{"issue_id": "identification", "text": "The identification is unsafe on this record."}]), MONITOR, RULES, "system")
    identification = asyncio.run(writer.deliver(_decided_diary())).reasons[0]
    assert identification.method == "record" and "(A-1)" in identification.text and IDENTIFICATION in identification.text


def test_writer_failure_still_delivers_a_reasoned_verdict():
    verdict = asyncio.run(VerdictWriter(PACKET, ReasonsClient(fail=True), MONITOR, RULES, "system").deliver(_decided_diary()))
    assert verdict.outcome == "acquittal" and {paragraph.method for paragraph in verdict.reasons} == {"record"}


def _argue(http, diary_id, texts):
    for text in texts:
        response = http.post(f"/diaries/{diary_id}/turns", json={"text": text})
        assert response.status_code == 200, response.text
    return http.get(f"/diaries/{diary_id}?wait=true").json()


APPEAL = ["The appellant seeks acquittal because the circumstantial chain is incomplete.",
          IDENTIFICATION,
          "The knife was recovered from a storeroom shared by the building and the blood was never matched to the deceased.",
          "The State's reliance on motive cannot cure a missing link in identification.",
          "The appellant asks the Court to allow the appeal and acquit him."]


def test_a_full_appeal_is_argued_closed_and_decided_from_the_record(tmp_path):
    with TestClient(create_app(Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path, monitor_enabled=False))) as http:
        diary_id = http.post("/diaries", json={"user_side": "appellant"}).json()["diary_id"]
        assert http.post(f"/diaries/{diary_id}/verdict").status_code == 409                 # not before closing submissions
        diary = _argue(http, diary_id, APPEAL)
        assert diary["status"] == "arguments_closed"
        decided = http.post(f"/diaries/{diary_id}/verdict").json()
        verdict = decided["verdict"]
        assert decided["status"] == "decided" and verdict["outcome"] == "acquittal"
        assert verdict["order"].startswith("The appeal is allowed") and verdict["provision"] == "section 423(1)(b) CrPC"
        findings = {finding["issue_id"]: finding for finding in verdict["findings"]}
        assert findings["identification"]["status"] == "not_established" and findings["identification"]["basis"]
        argued = {finding["issue_id"] for finding in verdict["findings"] if finding["basis"]}
        assert {p["issue_id"]: p["method"] for p in verdict["reasons"]} == {f["issue_id"]: ("scripted" if f["issue_id"] in argued else "record") for f in verdict["findings"]}
        assert any(item.startswith("Issues decided in your favour") and "Identification" in item for item in verdict["feedback"])
        assert "Draft pending legal review" in verdict["review_status"]
        again = http.post(f"/diaries/{diary_id}/verdict").json()["verdict"]
        assert again["delivered_at"] == verdict["delivered_at"]                             # delivered once
        assert http.post(f"/diaries/{diary_id}/turns", json={"text": "One more point."}).status_code == 409


def test_an_unargued_appeal_is_dismissed_and_says_why(tmp_path):
    with TestClient(create_app(Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path, monitor_enabled=False))) as http:
        diary_id = http.post("/diaries", json={"user_side": "appellant"}).json()["diary_id"]
        _argue(http, diary_id, ["My client is innocent and the judgment is plainly wrong in every respect."] * 5)
        verdict = http.post(f"/diaries/{diary_id}/verdict").json()["verdict"]
        assert verdict["outcome"] == "dismissal" and verdict["order"].startswith("The appeal is dismissed")
        assert any(item.startswith("Material issues no supported submission moved") for item in verdict["feedback"])


def test_counsel_for_the_state_cannot_win_an_issue_for_the_appellant(tmp_path):
    with TestClient(create_app(Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path, monitor_enabled=False))) as http:
        diary_id = http.post("/diaries", json={"user_side": "state"}).json()["diary_id"]
        diary = _argue(http, diary_id, APPEAL)                                              # the State's counsel making appellant-style points
        assert all(issue["status"] != "not_established" for issue in diary["issues"])      # State submissions cannot un-establish
        assert http.post(f"/diaries/{diary_id}/verdict").json()["verdict"]["outcome"] == "dismissal"
