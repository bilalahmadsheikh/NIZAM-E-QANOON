import base64
import copy
import io
import zipfile

import pytest
from fastapi.testclient import TestClient

from service.app.cases import official_url
from service.app.config import Settings
from service.app.drafting import CaseDraftData, paragraphs_of
from service.app.llm import LLMClient, LLMResult, LLMUnavailable, ScriptedClient
from service.app.main import create_app
from service.app.packet import CasePacket, PacketError

# A fictional practice appeal, entered through the guided form.
FORM = {
    "title": "Rashid Ali v. The State (robbery appeal)",
    "appellant": "Rashid Ali",
    "summary": "Rashid Ali appeals his conviction for robbery of a mobile phone near Anarkali Bazaar, resting on a parade identification and a recovery.",
    "facts": [
        {"key": "robbery", "text": "On 3 March 2026 the complainant Usman was robbed of his mobile phone at knife point near Anarkali Bazaar after sunset."},
        {"key": "photograph", "text": "Before the identification parade the investigating officer showed Usman a photograph of the appellant at the police station."},
        {"key": "parade", "text": "At the identification parade held on 20 March 2026 Usman picked out the appellant as the robber."},
        {"key": "recovery", "text": "A mobile phone of the same make was recovered from the appellant's shop on 25 March 2026; no independent witness signed the recovery memo."},
    ],
    "trial_finding": "The trial court relied on the parade identification and the recovery and convicted the appellant under section 392 PPC.",
    "grounds": ["The parade identification is worthless because the complainant had already seen the appellant's photograph.",
                "The recovery was not witnessed by any independent person and the phone was never matched to the complainant's."],
    "state_position": "The State submits that the complainant had ample opportunity to see the robber and that the recovery corroborates the identification.",
    "issues": [
        {"id": "identification", "question": "Is the parade identification safe after the complainant was shown the appellant's photograph?",
         "record_keys": ["photograph", "parade"],
         "evidentiary_limits": ["The complainant was shown the appellant's photograph before the identification parade."]},
        {"id": "recovery", "question": "Does the recovery of a phone of the same make connect the appellant to the robbery?",
         "record_keys": ["recovery"],
         "evidentiary_limits": ["No independent witness signed the recovery memo and the phone was never matched to the complainant's."]},
    ],
    "state_arguments": [
        {"issue_id": "identification", "text": "The State submits that the complainant saw the robber face to face and the parade only confirmed what he already knew. The State accepts that the legal burden stays on the prosecution.",
         "authority_ids": ["SC-RAJA-KHURRAM-2020"]},
        {"issue_id": "recovery", "text": "The State submits that the recovery from the appellant's own shop corroborates the identification, read with section 423 CrPC on what the court may do."},
    ],
    "authority_ids": ["SC-ASIA-BIBI-2019"],
}


def _app(runtime_dir, client=None):
    return create_app(Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=runtime_dir, monitor_enabled=False), llm_client=client)


def _create(client, form=FORM):
    response = client.post("/user-cases", json=form)
    assert response.status_code == 200, response.text
    return response.json()


def _submit(client, diary_id, text):
    response = client.post(f"/diaries/{diary_id}/turns", json={"text": text})
    assert response.status_code == 200, response.text
    return response.json()


def test_a_form_becomes_an_unreviewed_practice_case(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        meta = _create(client)
        assert meta["case_id"].startswith("user_") and meta["rules_id"] == "criminal_appeal_s423"
        assert meta["material_issues"] == ["identification", "recovery"]
        listed = client.get("/cases").json()
        assert listed[0]["case_id"] == "ahmed_appeal" and listed[0]["builtin"]
        user_cases = [item for item in listed if item["case_id"].startswith("user_")]
        assert [item["case_id"] for item in user_cases] == [meta["case_id"]]
        assert "Unreviewed practice case" in user_cases[0]["review_status"]
        summary = client.get(f"/cases/{meta['case_id']}").json()
        assert summary["reviewer_approved"] is False and not summary["builtin"]
        assert any("fewer than five approved submissions" in warning for warning in summary["practice_warnings"])
        assert "[record.photograph]" in summary["record"] and "Unreviewed practice case" in summary["overview"]
        # The case type's authorities are always present; the user's pick is added; nothing else.
        assert {item["id"] for item in summary["authorities"]} == {"CRPC-423", "QSO-117-122", "SC-RAJA-KHURRAM-2020", "SC-ASIA-BIBI-2019"}
        assert [issue["id"] for issue in summary["issues"]] == ["identification", "recovery", "relief"]
        state = CasePacket.load(tmp_path / "user_cases" / meta["case_id"], study=False).state_arguments
        # "section 423 CrPC" in counsel's own words is resolved to the case's authority marker.
        assert state["s2_recovery"]["authority_refs"] == ["CRPC-423"] and "[CRPC-423]" in state["s2_recovery"]["text"]
        assert client.get(f"/cases/{meta['case_id']}/authorities/CRPC-423").status_code == 200
        assert client.get(f"/cases/{meta['case_id']}/authorities/SC-NAVEED-2021").status_code == 404


def test_the_form_is_checked_and_every_problem_reported(tmp_path):
    form = copy.deepcopy(FORM)
    form["issues"][0]["record_keys"].append("confession")
    form["issues"][1]["material"] = True
    form["state_arguments"][1]["text"] = "The State relies on section 999 of an unnamed act to save the recovery."
    form["authority_ids"].append("SC-INVENTED-2024")
    form["custom_authorities"] = [{"kind": "judgment", "title": "Some blog summary", "citation": "2024 BLOG 1", "proposition": "Anything at all.",
                                   "source_url": "https://example.com/case.pdf", "user_confirmed": False}]
    with TestClient(_app(tmp_path)) as client:
        response = client.post("/user-cases", json=form)
        assert response.status_code == 422
        errors = " | ".join(response.json()["detail"]["errors"])
        assert "confession" in errors and "SC-INVENTED-2024" in errors and "State argument 2" in errors
        assert "confirm that you checked it" in errors and "official host" in errors
        assert not [item for item in client.get("/cases").json() if item["case_id"].startswith("user_")]
        # Nothing half-built is left behind; fictional benchmark packets remain available.
        assert not [path for path in (tmp_path / "user_cases").iterdir()]


def test_no_material_issue_or_no_state_argument_is_refused(tmp_path):
    form = copy.deepcopy(FORM)
    for issue in form["issues"]: issue["material"] = False
    with TestClient(_app(tmp_path)) as client:
        assert "material" in " ".join(client.post("/user-cases", json=form).json()["detail"]["errors"])
        assert client.post("/user-cases", json={**FORM, "state_arguments": []}).status_code == 422


def test_an_official_source_confirmed_by_the_user_can_be_added(tmp_path):
    form = copy.deepcopy(FORM)
    form["custom_authorities"] = [{"kind": "judgment", "title": "Kashif Ali v. The State", "citation": "Criminal Appeal No. 1 of 2019 (2019)",
                                   "proposition": "An identification parade held after the witness saw the accused's photograph has little value.",
                                   "source_url": "https://www.supremecourt.gov.pk/downloads_judgements/crl.a._1_2019.pdf", "user_confirmed": True}]
    form["issues"][0]["authority_ids"] = ["J-KASHIF-2019"]
    with TestClient(_app(tmp_path)) as client:
        meta = _create(client, form)
        authority = next(item for item in client.get(f"/cases/{meta['case_id']}").json()["authorities"] if item["id"] == "J-KASHIF-2019")
        assert authority["origin"] == "user-confirmed" and authority["kind"] == "judgment"
    assert official_url("https://pakistancode.gov.pk/x.pdf") and official_url("https://www.lhc.gov.pk/judgments/1")
    assert not official_url("http://pakistancode.gov.pk/x.pdf") and not official_url("https://pakistancode.gov.pk.evil.com/x")
    assert not official_url("https://notpakistancode.gov.pk/x")


def test_a_user_case_is_argued_remembered_and_decided_by_the_rules(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        case_id = _create(client)["case_id"]
        diary = client.post("/diaries", json={"user_side": "appellant", "case_id": case_id}).json()
        assert diary["case_id"] == case_id and [issue["issue_id"] for issue in diary["issues"]] == ["identification", "recovery"]
        diary_id = diary["diary_id"]
        _submit(client, diary_id, "The appellant seeks acquittal because the parade identification and the recovery cannot sustain the conviction.")
        first = _submit(client, diary_id, "The complainant was shown the appellant's photograph at the police station before the identification parade, "
                                          "so his choice at the parade proves nothing.")
        assert first["new_turns"][1]["speaker"] == "state_counsel"
        assert first["new_turns"][2]["speaker"] == "judge" and "[SC-NAVEED-2021]" not in first["new_turns"][2]["text"]
        response = _submit(client, diary_id, "Nothing connects the recovered phone to the complainant's phone.")
        state = response["new_turns"][1]
        assert state["speaker"] == "state_counsel" and state["text"].startswith("The State submits")
        _submit(client, diary_id, "The State has not answered the photograph point.")
        closed = _submit(client, diary_id, "The appeal should be allowed and the appellant acquitted.")
        assert closed["diary"]["status"] == "arguments_closed"
        decided = client.post(f"/diaries/{diary_id}/verdict").json()
        verdict = decided["verdict"]
        identification = next(finding for finding in verdict["findings"] if finding["issue_id"] == "identification")
        assert identification["status"] == "not_established" and identification["basis"]
        assert verdict["outcome"] == "acquittal" and verdict["rules_id"] == "criminal_appeal_s423"
        assert decided["status"] == "decided" and {item["case_id"] for item in client.get("/diaries").json()} == {case_id}

    with TestClient(_app(tmp_path)) as client:  # a restarted backend still knows the case and its decided diary
        assert client.get(f"/diaries/{diary_id}").json()["verdict"]["outcome"] == "acquittal"


def test_deleting_a_case_removes_its_hearings_and_unknown_cases_are_not_found(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        case_id = _create(client)["case_id"]
        diary_id = client.post("/diaries", json={"case_id": case_id}).json()["diary_id"]
        ahmed = client.post("/diaries", json={}).json()["diary_id"]
        assert client.delete(f"/user-cases/{case_id}").json() == {"deleted": case_id, "diaries_removed": 1}
        assert client.get(f"/diaries/{diary_id}").status_code == 404 and client.get(f"/diaries/{ahmed}").status_code == 200
        assert client.get(f"/cases/{case_id}").status_code == 404 and client.delete(f"/user-cases/{case_id}").status_code == 404
        response = client.post("/diaries", json={"case_id": "user_000000000000"})
        assert response.status_code == 404 and response.json()["detail"] == "Case not found"
        assert client.post("/diaries", json={"case_id": "../etc"}).status_code == 422
        assert client.delete("/user-cases/ahmed_appeal").status_code == 404  # the built-in case cannot be deleted


def test_the_frozen_study_endpoint_still_accepts_only_the_ahmed_appeal(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        case_id = _create(client)["case_id"]
        body = {"case_id": case_id, "user_side": "appellant", "round": "opening", "prompt_version": "judge_v1",
                "transcript": [{"speaker": "student", "text": "The conviction is unsafe."}]}
        assert client.post("/session/respond", json=body).status_code == 422
        assert client.post("/session/respond", json={**body, "case_id": "ahmed_appeal"}).status_code == 200
        assert client.get("/cases/ahmed_appeal").json()["case_id"] == "ahmed_appeal"


def test_the_study_packet_is_still_held_to_its_fixed_state_arguments(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        case_id = _create(client)["case_id"]
    with pytest.raises(PacketError, match="State argument IDs"):
        CasePacket.load(tmp_path / "user_cases" / case_id)  # study=True


CASE_FILE = """IN THE LAHORE HIGH COURT

Criminal Appeal: Rashid Ali v. The State

BRIEF FACTS

On 3 March 2026 the complainant Usman was robbed of his mobile phone at knife point near Anarkali Bazaar after sunset.

Before the identification parade the investigating officer showed Usman a photograph of the appellant at the police station.

A mobile phone of the same make was recovered from the appellant's shop; no independent witness signed the recovery memo.

IMPUGNED JUDGMENT

The trial court convicted the appellant under section 392 PPC on the parade identification and the recovery.

GROUNDS OF APPEAL

1. The parade identification is worthless because the complainant had already seen the appellant's photograph.

2. The recovery was not witnessed by any independent person.

STATE'S CASE

The State submits that the recovery corroborates the identification.
"""


def _upload(client, text=CASE_FILE, filename="rashid_appeal.txt", data=None):
    content = base64.b64encode(data if data is not None else text.encode("utf-8")).decode("ascii")
    return client.post("/user-cases/draft", json={"filename": filename, "content_base64": content})


def test_an_uploaded_case_file_is_drafted_into_the_form_from_its_own_words(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        response = _upload(client)
        assert response.status_code == 200, response.text
        draft = response.json(); form = draft["form"]
        assert draft["method"] == "heuristic" and form["source"] == "upload"
        assert form["title"] == "Criminal Appeal: Rashid Ali v. The State"
        assert form["appellant"] == "Rashid Ali" and form["respondent"] == "The State"
        paragraphs = paragraphs_of(CASE_FILE)
        assert len(form["facts"]) == 3 and all(fact["text"] in paragraphs for fact in form["facts"])  # verbatim
        assert form["grounds"][0].startswith("The parade identification is worthless") and len(form["grounds"]) == 2
        assert "section 392 PPC" in form["trial_finding"] and "corroborates" in form["state_position"]
        assert len(form["issues"]) == 2 and all(issue["record_keys"] for issue in form["issues"])
        # Nothing is stored by drafting: the user must still confirm the form.
        assert not [item for item in client.get("/cases").json() if item["case_id"].startswith("user_")]
        assert _upload(client, filename="case.exe").status_code == 422
        assert _upload(client, text="one line only").status_code == 422


def test_word_files_are_read(tmp_path):
    buffer = io.BytesIO()
    paragraphs = "".join(f"<w:p><w:r><w:t>{line}</w:t></w:r></w:p>" for line in CASE_FILE.replace("'", "&apos;").split("\n\n"))
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("word/document.xml", f'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>{paragraphs}</w:body></w:document>')
    with TestClient(_app(tmp_path)) as client:
        draft = _upload(client, filename="appeal.docx", data=buffer.getvalue()).json()
        assert len(draft["form"]["facts"]) == 3 and len(draft["form"]["grounds"]) == 2


class DraftingModel(LLMClient):
    mode = "live"; provider = "ollama"

    def __init__(self, provider="ollama"):
        self.provider = provider; self.calls = 0; self.fallback = ScriptedClient()

    async def ready(self): return True, "test", "ok"

    async def generate(self, system, payload, schema):
        if schema is not CaseDraftData: return await self.fallback.generate(system, payload, schema)
        self.calls += 1
        if self.provider == "google": raise AssertionError("a case file must never reach the cloud model")
        return LLMResult(CaseDraftData.model_validate({"title": "Rashid Ali appeal", "facts": [
            {"key": "photo_shown", "paragraphs": [4]}, {"key": "recovery", "paragraphs": [5]}, {"key": "invented", "paragraphs": [99]},
            {"key": "Bad Key!", "paragraphs": [3]}, {"key": "recovery_again", "paragraphs": [5]}],
            "issues": [{"question": "Is the identification safe after the photograph was shown?", "fact_keys": ["photo_shown", "invented"],
                        "evidentiary_limits": ["The photograph was shown before the parade."]}]}), "test", "test")


def test_the_local_model_only_picks_paragraphs_and_the_cloud_model_never_sees_the_file(tmp_path):
    local = DraftingModel()
    with TestClient(_app(tmp_path / "local", local)) as client:
        draft = _upload(client).json()
        paragraphs = paragraphs_of(CASE_FILE)
        assert draft["method"] == "model" and local.calls == 1 and draft["form"]["title"] == "Rashid Ali appeal"
        assert [fact["key"] for fact in draft["form"]["facts"]] == ["photo_shown", "recovery", "bad_key"]
        assert all(fact["text"] in paragraphs for fact in draft["form"]["facts"])  # paragraph 99 does not exist; paragraph 5 is used once
        issue = draft["form"]["issues"][0]
        assert issue["record_keys"][0] == "photo_shown" and "invented" not in issue["record_keys"]
        assert issue["evidentiary_limits"] == []  # a model's limits are never pre-filled: they decide issues in the hearing
    cloud = DraftingModel("google")
    with TestClient(_app(tmp_path / "cloud", cloud)) as client:
        draft = _upload(client).json()
        assert cloud.calls == 0 and draft["method"] == "heuristic" and "never sent to the cloud model" in draft["notes"][0]


class FailingDraft(DraftingModel):
    async def generate(self, system, payload, schema):
        if schema is CaseDraftData: raise LLMUnavailable("down")
        return await super().generate(system, payload, schema)


def test_a_failed_draft_falls_back_to_the_headings(tmp_path):
    with TestClient(_app(tmp_path, FailingDraft())) as client:
        draft = _upload(client).json()
        assert draft["method"] == "heuristic" and len(draft["form"]["facts"]) == 3


def test_round_issues_must_cover_every_round(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        case_id = _create(client)["case_id"]
    folder = tmp_path / "user_cases" / case_id
    issues = (folder / "disputed_issues.yaml").read_text(encoding="utf-8")
    (folder / "disputed_issues.yaml").write_text(issues.replace("  bench:", "  benchx:"), encoding="utf-8")
    with pytest.raises(PacketError, match="round_issues"):
        CasePacket.load(folder, study=False)


def test_party_labels_alone_do_not_raise_an_evidentiary_limit(tmp_path):
    # From the live qwen3:4b run: the opening sentence shares only "appellant", "parade" and "identification" with the
    # photograph limit and must not decide the issue; the photograph argument itself must.
    from service.app.issues import IssueAssessor
    from service.app.monitoring import ExecutionMonitor
    from service.app.register import ArgumentEntry, ArgumentRegister
    with TestClient(_app(tmp_path)) as client:
        case_id = _create(client)["case_id"]
    packet = CasePacket.load(tmp_path / "user_cases" / case_id, study=False)
    monitor = ExecutionMonitor(tmp_path / "monitor", enabled=False)
    assessor = IssueAssessor(packet, ScriptedClient(), monitor, ArgumentRegister(packet, ScriptedClient(), monitor, ""), "")
    entry = lambda quote: ArgumentEntry(id="A-1", side="appellant", issue_id="identification", claim=quote, quote=quote, turn=0, hearing=1, method="model")
    opening = entry("The appellant seeks acquittal under section 423 CrPC: the parade identification and the recovery cannot sustain the conviction for robbery.")
    photograph = entry("The complainant was shown the appellant's photograph at the police station before the identification parade, so his choice at the parade proves only that he remembered the photograph.")
    assert assessor.raised_limit(opening) is None
    assert assessor.raised_limit(photograph) == "The complainant was shown the appellant's photograph before the identification parade."


class CloudModel(DraftingModel):
    """Stands in for the Google client: records whether any case content reached it."""
    def __init__(self):
        super().__init__("google"); self.payloads = []

    async def generate(self, system, payload, schema):
        self.payloads.append(payload)
        return await self.fallback.generate(system, payload, schema)


def test_a_real_clients_case_never_reaches_the_cloud_model(tmp_path):
    cloud = CloudModel()
    with TestClient(_app(tmp_path, cloud)) as client:
        real = _create(client, {**FORM, "real_case": True})["case_id"]
        fictional = _create(client)["case_id"]
        real_diary = client.post("/diaries", json={"case_id": real}).json()["diary_id"]
        response = client.post(f"/diaries/{real_diary}/turns", json={"text": "The complainant was shown the appellant's photograph before the parade."})
        assert response.status_code == 503 and "real client's facts" in response.json()["detail"]
        assert cloud.payloads == [] and client.get(f"/diaries/{real_diary}").json()["turns"] == []  # nothing sent, nothing half-saved
        fictional_diary = client.post("/diaries", json={"case_id": fictional}).json()["diary_id"]
        assert client.post(f"/diaries/{fictional_diary}/turns", json={"text": "The parade identification is unsafe."}).status_code == 200
        assert cloud.payloads  # an ordinary practice case may use the configured model
