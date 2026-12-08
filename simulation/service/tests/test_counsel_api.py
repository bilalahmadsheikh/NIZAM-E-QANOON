import pytest
from fastapi.testclient import TestClient

from service.app.config import Settings
from service.app.llm import LLMClient, LLMResult, LLMUnavailable
from service.app.main import create_app
from service.app.models import AgentReplyData, LegalVerifierData, LegalVerifierProblem

GOOD = ("The record shows the tower served both addresses, but a broad-area tower is only one link: the sedan, the knife in a shared storeroom and Sana Tariq's "
        "identification, taken with the motive, form the chain that [SC-NAVEED-2021] describes. Which circumstance does the appellant say is unproved?")


class FakeClient(LLMClient):
    mode = "live"
    provider = "ollama"
    model = "fake"

    def __init__(self, replies):
        self.replies, self.calls = list(replies), []

    async def ready(self):
        return True, "digest", "ok"

    async def generate(self, system, payload, schema):
        if schema is LegalVerifierData:
            return LLMResult(LegalVerifierData(), "fake", "digest")
        assert schema is AgentReplyData
        self.calls.append(payload["task"])
        return LLMResult(AgentReplyData(speaker="state_counsel", text=self.replies.pop(0)), "fake", "digest")


class DownClient(FakeClient):
    async def generate(self, system, payload, schema):
        raise LLMUnavailable("model missing")


class RejectingVerifierClient(FakeClient):
    async def generate(self, system, payload, schema):
        if schema is LegalVerifierData:
            return LLMResult(LegalVerifierData(problems=[LegalVerifierProblem(kind="RECORD", quote="unsupported detail")]), "fake", "digest")
        return await super().generate(system, payload, schema)


def turn(text):
    return {"case_id": "ahmed_appeal", "transcript": [{"speaker": "student", "text": text}]}


def freeform_app(client):
    return create_app(settings=Settings(counsel_freeform=True), llm_client=client)


def test_counsel_endpoint_returns_a_checked_model_reply_with_citations():
    fake = FakeClient([GOOD])
    with TestClient(freeform_app(fake)) as client:
        body = client.post("/session/counsel", json=turn("The CDR covers a broad area and the sedan is unidentified, so the chain has a missing link.")).json()
    assert body["source"] == "model" and body["attempts"] == 1
    assert [c["id"] for c in body["citations"]] == ["SC-NAVEED-2021"]
    assert "STATE'S PACKET POSITIONS" in fake.calls[0] and "LATEST SUBMISSION" in fake.calls[0]


def test_counsel_endpoint_falls_back_to_packet_text_for_an_invented_citation():
    bad = "PLD 2026 SC 999 settles this completely and I agree with counsel on every point, which is the whole position of the State in this appeal."
    with TestClient(freeform_app(FakeClient([bad, bad, bad]))) as client:
        body = client.post("/session/counsel", json=turn("PLD 2026 SC 999 holds that unclear CCTV requires automatic acquittal.")).json()
    assert body["source"] == "fallback" and "PLD" not in body["text"]
    assert body["alerts"]


def test_counsel_endpoint_falls_back_when_the_verifier_rejects_every_draft():
    fake = RejectingVerifierClient([GOOD, GOOD, GOOD])
    with TestClient(freeform_app(fake)) as client:
        body = client.post("/session/counsel", json=turn("The CDR covers a broad area and the sedan is unidentified, so the chain has a missing link.")).json()
    assert body["source"] == "fallback" and body["attempts"] == 3


def test_counsel_endpoint_answers_a_non_submission_without_calling_the_model():
    fake = FakeClient([])
    with TestClient(create_app(llm_client=fake)) as client:
        body = client.post("/session/counsel", json=turn("No.")).json()
    assert body["source"] == "guard" and fake.calls == []


def test_counsel_endpoint_reports_an_unavailable_model():
    with TestClient(freeform_app(DownClient([]))) as client:
        assert client.post("/session/counsel", json=turn("The CDR covers a broad area and does not place Ahmed in the office.")).status_code == 503


def test_counsel_endpoint_rejects_an_unknown_case():
    with TestClient(create_app(llm_client=FakeClient([GOOD]))) as client:
        assert client.post("/session/counsel", json={"case_id": "nope", "transcript": [{"speaker": "student", "text": "The CDR covers a broad area."}]}).status_code == 404


def test_counsel_response_always_carries_the_unverified_law_notice():
    with TestClient(create_app(llm_client=FakeClient([GOOD]))) as client:
        body = client.post("/session/counsel", json=turn("The CDR covers a broad area and the sedan is unidentified, so the chain has a missing link.")).json()
    assert "NOT verified by a lawyer" in body["notice"]


def test_freeform_off_returns_packet_text_without_calling_the_model(monkeypatch):
    monkeypatch.setenv("NQ_COUNSEL_FREEFORM", "0")
    fake = FakeClient([])
    with TestClient(create_app(llm_client=fake)) as client:
        body = client.post("/session/counsel", json=turn("The CDR covers a broad area and the sedan is unidentified, so the chain has a missing link.")).json()
    assert body["source"] == "packet" and fake.calls == []
