"""D-419: the scorecard's output budget is read from its schema (D-418 F3: a 700-token reply was cut mid-string), and a
tunnelled session names where it runs (D-418 F8: a Modal backend was called "Kaggle")."""
import pytest
from fastapi.testclient import TestClient

from service.app.config import Settings
from service.app.llm import KaggleTunnelClient, LLMClient, LLMResult, LLMUnavailable
from service.app.main import create_app, scorecard_token_budget
from service.app.models import AgentReplyData, ScorecardData

REQUEST = {
    "case_id": "ahmed_appeal", "user_side": "appellant", "round": "grounds", "prompt_version": "judge_v1",
    "transcript": [{"speaker": "student", "text": "The CDR covers a broad area and does not place Ahmed inside the office."}],
}


def test_the_budget_covers_a_scorecard_at_its_longest():
    longest = ScorecardData.model_json_schema()
    # six items and five rubric rows, every text at its maximum: 34,200 characters
    assert scorecard_token_budget() >= 34_200 // 3
    assert scorecard_token_budget() <= 16_384      # one request never takes the writer's whole 65,536-token pool
    assert longest["properties"]["items"]["maxItems"] == 6


def test_the_scorecard_asks_the_writer_for_that_budget_not_the_bench_turn_limit():
    seen = {}

    class Capturing(LLMClient):
        mode, provider, model = "live", "kaggle", "Qwen/Qwen4-35B-A3B"

        async def ready(self):
            return True, "kaggle:test", "ready"

        async def generate(self, system, payload, schema, adapter=None):
            seen["num_predict"] = payload["generation"]["num_predict"]
            raise LLMUnavailable("stop here")

    app = create_app(settings=Settings(llm_mode="scripted"))
    with TestClient(app) as client:
        app.state.llm_client = Capturing()
        assert client.post("/session/scorecard", json=REQUEST).status_code == 503
    assert seen["num_predict"] == scorecard_token_budget()


def test_a_cut_reply_still_fails_rather_than_passing_half_a_scorecard():
    with pytest.raises(Exception):
        ScorecardData.model_validate_json('{\n  "items": [\n    {\n "transcript_quote": "The CDR')


def test_the_tunnel_host_is_checked_and_named():
    with pytest.raises(ValueError, match="NQ_TUNNEL_HOST"):
        Settings(llm_mode="scripted", tunnel_host="colab")
    modal = KaggleTunnelClient("http://tunnel", "t" * 32, "Qwen/Qwen4-35B-A3B", 5, host="modal")
    assert modal.host == "modal" and modal._where == "Modal"
    assert KaggleTunnelClient("http://tunnel", "t" * 32, "Qwen/Qwen4-35B-A3B", 5)._where == "Kaggle"


@pytest.mark.asyncio
async def test_a_failed_reply_names_the_host_it_came_from(monkeypatch):
    class Response:
        def raise_for_status(self): pass
        def json(self): return {"content": '{"speaker":"judge","text":"Counsel', "model": "m", "digest": "kaggle:x"}

    class Client:
        def __init__(self, **kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def post(self, url, headers, json): return Response()

    monkeypatch.setattr("service.app.llm.httpx.AsyncClient", Client)
    with pytest.raises(LLMUnavailable, match="^Modal response failed validation"):
        await KaggleTunnelClient("http://tunnel", "t" * 32, "m", 5, host="modal").generate(
            "system", {"generation": {"num_predict": 20}}, AgentReplyData)


def test_readiness_reports_the_host():
    class Ready(LLMClient):
        mode, provider, model, host = "live", "kaggle", "Qwen/Qwen4-35B-A3B", "modal"

        async def ready(self):
            return True, "kaggle:x", "Modal GPU model is ready"

        async def generate(self, *a, **k):
            return LLMResult(None, "m", "d")

    app = create_app(settings=Settings(llm_mode="scripted"))
    with TestClient(app) as client:
        app.state.llm_client = Ready()
        body = client.get("/ready").json()
    assert body["host"] == "modal" and body["provider"] == "kaggle"
    with TestClient(create_app(settings=Settings(llm_mode="scripted"))) as client:
        assert client.get("/ready").json()["host"] is None
