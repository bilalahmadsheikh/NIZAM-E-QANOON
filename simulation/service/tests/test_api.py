import copy
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from show_monitor import verify

from service.app.config import SIMULATION_ROOT, Settings
from service.app.llm import KaggleTunnelClient, LLMClient, LLMUnavailable, _google_schema
from service.app.main import SCRIPTED_BANNER, _prompt_payload, create_app
from service.app.models import AgentReplyData, SessionRequest
from service.app.packet import CasePacket
from service.app.voice import LocalVoiceService
from service.app.speech_reader import SpeechResult


REQUEST = {
    "case_id": "ahmed_appeal",
    "user_side": "appellant",
    "round": "grounds",
    "prompt_version": "judge_v1",
    "transcript": [
        {
            "speaker": "student",
            "text": "The CDR covers a broad area and does not place Ahmed inside the office.",
        }
    ],
}


class BrokenClient(LLMClient):
    mode = "live"
    provider = "ollama"
    model = "broken"

    async def ready(self):
        return False, None, "model missing"

    async def generate(self, system, payload, schema):
        raise LLMUnavailable("model missing")


def test_judge_does_not_seek_a_new_question_once_every_material_issue_is_resolved():
    packet = CasePacket.load(SIMULATION_ROOT / "legal" / "cases" / "ahmed_appeal")
    body = SessionRequest.model_validate({
        **REQUEST,
        "case_memory": {"issues": [
            {"issue_id": "identification", "status": "not_established"},
            {"issue_id": "recovery", "status": "established"},
        ]},
    })
    _, payload = _prompt_payload(packet, body, Settings(llm_mode="scripted"))
    assert "Do not end with a question" in payload["mandatory_action"]
    assert "never describe it as unresolved" in payload["mandatory_action"]
    assert "aim your closing question" not in payload["mandatory_action"]


def test_health_is_distinct_from_readiness():
    with TestClient(create_app(llm_client=BrokenClient())) as client:
        assert client.get("/health").json() == {"status": "ok"}
        readiness = client.get("/ready").json()
        assert readiness["ready"] is False
        assert readiness["detail"] == "model missing"


def test_voice_readiness_is_local_and_disabled_voice_rejects_audio():
    settings = Settings(llm_mode="scripted", voice_enabled=False)
    with TestClient(create_app(settings=settings)) as client:
        readiness = client.get("/voice/ready")
        rejected = client.post("/voice/stt", content=b"RIFF", headers={"content-type": "audio/wav"})
    assert readiness.status_code == 200
    assert readiness.json()["enabled"] is False
    assert rejected.status_code == 503


def test_voice_stt_requires_the_unity_wav_contract_before_loading_a_model():
    with TestClient(create_app(settings=Settings(llm_mode="scripted"))) as client:
        response = client.post("/voice/stt", content=b"not wav", headers={"content-type": "text/plain"})
    assert response.status_code == 415


@pytest.mark.parametrize("voice", ["en_US-lessac-medium", "en_US-amy-medium", "en_US-ryan-medium"])
def test_voice_tts_returns_wav_for_every_configured_voice(monkeypatch, voice):
    received = []

    def synthesize(self, request, urdu=False):
        received.append(request.voice)
        return b"RIFFvoice-contract"

    monkeypatch.setattr(LocalVoiceService, "synthesize", synthesize)
    with TestClient(create_app(settings=Settings(llm_mode="scripted", voice_enabled=True))) as client:
        response = client.post("/voice/tts", json={
            "characterId": "judge_01", "voice": voice, "language": "en-PK", "text": "Counsel, proceed."
        })
    assert response.status_code == 200
    assert response.headers["content-type"] == "audio/wav"
    assert response.content == b"RIFFvoice-contract"
    assert received == [voice]


def test_voice_tts_routes_urdu_to_elevenlabs_with_numbers_spelled_out(monkeypatch):
    received = []

    async def synthesize_elevenlabs(self, request):
        received.append((request.language, request.text))
        return b"RIFFurdu-contract", 42

    monkeypatch.setattr(LocalVoiceService, "synthesize_elevenlabs", synthesize_elevenlabs)
    with TestClient(create_app(settings=Settings(llm_mode="scripted", voice_enabled=True, elevenlabs_api_key="test-key"))) as client:
        response = client.post("/voice/tts", json={
            "characterId": "judge_01", "voice": "ur", "language": "ur-PK", "text": "اپیل نمبر 247/2026",
        })
    assert response.status_code == 200
    assert response.content == b"RIFFurdu-contract"
    assert received == [("ur-PK", "اپیل نمبر 247/2026")]  # spelling-out happens inside synthesize_elevenlabs itself


def test_voice_tts_english_path_is_unaffected_by_urdu_routing(monkeypatch):
    def synthesize(self, request, urdu=False):
        assert urdu is False
        return b"RIFFenglish-contract"

    monkeypatch.setattr(LocalVoiceService, "synthesize", synthesize)
    with TestClient(create_app(settings=Settings(llm_mode="scripted", voice_enabled=True))) as client:
        response = client.post("/voice/tts", json={
            "characterId": "judge_01", "voice": "en_US-lessac-medium", "language": "en-PK", "text": "Counsel, proceed.",
        })
    assert response.status_code == 200
    assert response.content == b"RIFFenglish-contract"


def test_voice_tts_reads_urdu_offline_without_an_elevenlabs_key(monkeypatch):
    received = []

    def synthesize(self, request, urdu=False):
        received.append((request.characterId, urdu))
        return b"RIFFurdu-offline"

    monkeypatch.setattr(LocalVoiceService, "synthesize", synthesize)
    with TestClient(create_app(settings=Settings(llm_mode="scripted", voice_enabled=True))) as client:
        # Marked English by the client, but the line is Urdu: the script decides (D-411).
        response = client.post("/voice/tts", json={"characterId": "witness_01", "voice": "witness_01", "language": "en-PK", "text": "میں نے اس کا چہرہ نہیں دیکھا۔"})
    assert response.status_code == 200 and response.content == b"RIFFurdu-offline"
    assert received == [("witness_01", True)]


def test_voice_tts_returns_503_for_urdu_without_any_urdu_voice(tmp_path):
    with TestClient(create_app(settings=Settings(llm_mode="scripted", voice_enabled=True, voice_dir=tmp_path))) as client:  # no key, no Urdu model
        response = client.post("/voice/tts", json={
            "characterId": "judge_01", "voice": "ur", "language": "ur-PK", "text": "تشریف رکھیے۔",
        })
    assert response.status_code == 503
    assert "Urdu" in response.json()["detail"]


def test_voice_ready_reports_whether_urdu_tts_is_configured():
    with TestClient(create_app(settings=Settings(llm_mode="scripted", voice_enabled=True))) as client:
        assert client.get("/voice/ready").json()["urdu_tts_configured"] is False
    with TestClient(create_app(settings=Settings(llm_mode="scripted", voice_enabled=True, elevenlabs_api_key="test-key"))) as client:
        assert client.get("/voice/ready").json()["urdu_tts_configured"] is True


def test_live_failure_is_visible_and_never_scripted():
    with TestClient(create_app(llm_client=BrokenClient())) as client:
        response = client.post("/session/respond", json=REQUEST)
    assert response.status_code == 503
    assert "model missing" in response.json()["detail"]
    assert SCRIPTED_BANNER not in response.text


def test_scripted_mode_is_prominently_labelled():
    settings = Settings(llm_mode="scripted")
    with TestClient(create_app(settings=settings)) as client:
        response = client.post("/session/respond", json=REQUEST)
    assert response.status_code == 200
    assert response.json()["mode"] == "scripted"
    assert response.json()["banner"] == SCRIPTED_BANNER


def test_scripted_judge_explains_the_packet_limit_relevant_to_the_submission():
    """The demo courtroom must teach from its packet instead of repeating a stock question."""
    with TestClient(create_app(settings=Settings(llm_mode="scripted"))) as client:
        response = client.post("/session/respond", json=REQUEST)
    assert response.status_code == 200
    text = response.json()["text"]
    assert "Broad-area CDR coverage does not identify Ahmed's exact location" in text
    assert "Explain precisely how that fact" in text


def test_scorecard_quotes_transcript_and_uses_packet_reference():
    settings = Settings(llm_mode="scripted")
    with TestClient(create_app(settings=settings)) as client:
        response = client.post("/session/scorecard", json=REQUEST)
    assert response.status_code == 200
    item = response.json()["items"][0]
    assert item["transcript_quote"] == REQUEST["transcript"][0]["text"]
    assert item["reference_id"] == "SC-NAVEED-2021"


def test_case_packet_references_are_closed_and_review_gate_is_hard():
    directory = SIMULATION_ROOT / "legal" / "cases" / "ahmed_appeal"
    packet = CasePacket.load(directory)
    assert packet.case_id == "ahmed_appeal"
    assert packet.reviewer_approved(directory) is False
    assert packet.context_for_round("bench")["standing_burden"]["bearer"] == "State"


def test_state_counsel_cannot_be_used_against_state_student():
    body = REQUEST | {"user_side": "state", "prompt_version": "state_v1"}
    with TestClient(create_app(settings=Settings(llm_mode="scripted"))) as client:
        response = client.post("/session/respond", json=body)
    assert response.status_code == 422


def test_a_refused_request_is_not_read_back():
    body = REQUEST | {"prompt_version": "MY-SECRET-FACTS"}
    with TestClient(create_app(settings=Settings(llm_mode="scripted"))) as client:
        response = client.post("/session/respond", json=body)
    assert response.status_code == 422 and "MY-SECRET-FACTS" not in response.text
    assert response.json()["detail"][0]["loc"] and response.json()["detail"][0]["msg"]


def test_google_schema_preserves_named_properties():
    schema = _google_schema({"type": "object", "properties": {"speaker": {"type": "string"}}})
    assert schema["properties"]["speaker"] == {"type": "string"}


def test_kaggle_tunnel_requires_a_url_and_secret():
    # Explicit empties: a developer's service/.env (loaded into the environment at import) may hold a live tunnel's
    # URL and secret, which would otherwise make the defaults non-empty and this test fail on that machine only.
    with pytest.raises(ValueError, match="NQ_KAGGLE_TUNNEL_URL"):
        Settings(llm_mode="kaggle_tunnel", kaggle_tunnel_url="", kaggle_tunnel_token="")
    with pytest.raises(ValueError, match="NQ_KAGGLE_TUNNEL_URL"):
        Settings(llm_mode="kaggle_tunnel", kaggle_tunnel_url="https://demo.trycloudflare.com", kaggle_tunnel_token="")


@pytest.mark.asyncio
async def test_kaggle_tunnel_validates_json_before_it_reaches_courtroom_code(monkeypatch):
    calls = []

    class Response:
        def raise_for_status(self): pass
        def json(self): return {"content": '{"speaker":"judge","text":"Counsel, proceed."}', "model": "Qwen/Qwen3-14B", "digest": "kaggle:test"}

    class Client:
        def __init__(self, **kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def post(self, url, headers, json):
            calls.append((url, headers, json))
            return Response()

    monkeypatch.setattr("service.app.llm.httpx.AsyncClient", Client)
    result = await KaggleTunnelClient("https://demo.trycloudflare.com", "x" * 32, "Qwen/Qwen3-14B", 10).generate(
        "system", {"generation": {"num_predict": 20}}, AgentReplyData
    )
    assert result.data.speaker == "judge"
    assert calls[0][0] == "https://demo.trycloudflare.com/v1/generate"
    assert calls[0][1]["Authorization"] == "Bearer " + "x" * 32


def test_packet_exposes_closed_record_reference_set():
    packet = CasePacket.load(SIMULATION_ROOT / "legal" / "cases" / "ahmed_appeal")
    assert "record.recovery" in packet.record_references
    assert "record.cdr" in packet.record_references


def test_state_selector_uses_minimal_closed_context():
    settings = Settings(llm_mode="scripted")
    packet = CasePacket.load(settings.packet_dir)
    body = SessionRequest.model_validate(
        REQUEST | {"round": "response_rebuttal", "prompt_version": "state_v1"}
    )
    system, payload = _prompt_payload(packet, body, settings)
    assert "Select exactly one `id`" in system
    assert "do not generate response prose" in payload["mandatory_action"]
    assert {item["id"] for item in payload["allowed_state_arguments"]} == {
        "motive_and_timing",
        "identification_weight",
        "cumulative_subject_to_links",
        "recovery_limited_weight",
        "appellate_disposition",
    }
    assert "record_excerpt" not in payload
    assert "transcript" not in payload
    assert payload["latest_student_submission"] == REQUEST["transcript"][0]["text"]


def test_scripted_state_response_is_rendered_from_packet_argument():
    body = REQUEST | {"round": "response_rebuttal", "prompt_version": "state_v1"}
    with TestClient(create_app(settings=Settings(llm_mode="scripted"))) as client:
        response = client.post("/session/respond", json=body)
    assert response.status_code == 200
    data = response.json()
    assert data["speaker"] == "state_counsel"
    assert data["text"].startswith("The State submits")
    assert "cannot mutually convert an unproved link into proof" in data["text"]
    assert [citation["id"] for citation in data["citations"]] == ["SC-NAVEED-2021"]


def test_runtime_monitor_records_courtroom_and_voice_events(tmp_path, monkeypatch):
    monkeypatch.setattr(LocalVoiceService, "transcribe", lambda self, audio, language=None, partial=False: SpeechResult("I heard the witness clearly", "en", "local", .1))
    settings = Settings(
        llm_mode="scripted",
        voice_enabled=True,
        trial_runtime_dir=tmp_path / "trial",
        monitor_dir=tmp_path / "monitor",
        monitor_hmac_key="test-monitor-signing-key",
    )
    with TestClient(create_app(settings=settings)) as client:
        assert client.post("/session/respond", json=REQUEST).status_code == 200
        session_id = client.post("/sessions").json()["session_id"]
        assert client.post(f"/sessions/{session_id}/actions", json={"type": "EXAMINE_EVIDENCE", "evidence_id": "cdr"}).status_code == 200
        assert client.post("/voice/stt", content=b"RIFF", headers={"content-type": "audio/wav"}).status_code == 200

    log = next((tmp_path / "monitor").glob("courtroom-*.jsonl"))
    entries = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
    assert verify([entry.copy() for entry in entries], "test-monitor-signing-key") is True
    altered_entries = copy.deepcopy(entries)
    next(entry for entry in altered_entries if entry["event"] == "packet.loaded")["case_id"] = "altered_case"
    with pytest.raises(AssertionError, match="event content has changed"):
        verify(altered_entries, "test-monitor-signing-key")
    with pytest.raises(AssertionError, match="HMAC signature is invalid"):
        verify([entry.copy() for entry in entries], "wrong-monitor-signing-key")
    events = {entry["event"] for entry in entries}
    assert {
        "service.started", "http.started", "http.completed", "appellate.response.received",
        "appellate.prompt.built", "appellate.generation.started", "appellate.generation.completed",
        "appellate.reply.normalized", "appellate.response.completed", "trial.action.received",
        "trial.action.validated", "trial.action.completed", "trial.persistence.completed",
        "voice.listen.started", "voice.listen.transcription.started", "voice.listen.completed", "service.stopped",
    } <= events
    assert "text" not in next(entry for entry in entries if entry["event"] == "voice.listen.completed")
    response_events = [entry for entry in entries if entry["event"].startswith("appellate.")]
    assert len({entry["request_id"] for entry in response_events}) == 1


def test_authority_lookup_returns_real_packet_text():
    settings = Settings(llm_mode="scripted")
    with TestClient(create_app(settings=settings)) as client:
        response = client.get("/cases/ahmed_appeal/authorities/SC-NAVEED-2021")
        assert response.status_code == 200
        body = response.json()
        assert body["id"] == "SC-NAVEED-2021"
        assert body["title"] and body["citation"] and body["proposition"]
        assert response.json() != {"id": "SC-NAVEED-2021", "title": "", "citation": "", "proposition": ""}


def test_authority_lookup_rejects_unknown_id_and_case():
    settings = Settings(llm_mode="scripted")
    with TestClient(create_app(settings=settings)) as client:
        assert client.get("/cases/ahmed_appeal/authorities/NOT-A-REAL-ID").status_code == 404
        assert client.get("/cases/some_other_case/authorities/SC-NAVEED-2021").status_code == 404
