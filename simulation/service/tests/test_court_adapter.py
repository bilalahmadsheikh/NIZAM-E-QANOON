"""D-401: the courtroom adapter is asked for on case-diary bench turns only, and only when switched on."""
from __future__ import annotations

import asyncio

import httpx
import pytest

from service.app import llm
from service.app.main import court_adapter_for
from service.app.models import AgentReplyData, DiarySessionRequest, SessionRequest

TURN = [{"speaker": "student", "text": "My Lord, the conviction rests on one witness."}]


def _diary(prompt="judge_v1", memory=True):
    return DiarySessionRequest(case_id="ahmed_appeal", user_side="appellant", round="bench", transcript=TURN,
                               prompt_version=prompt, case_memory={"issues": []} if memory else None)


@pytest.fixture()
def kaggle():
    return llm.KaggleTunnelClient("http://tunnel", "t" * 32, "Qwen/Qwen4-35B-A3B", 30)


def test_off_by_default_until_the_comparison_passes(monkeypatch, kaggle):
    monkeypatch.delenv("NQ_COURT_ADAPTER", raising=False)
    assert court_adapter_for(kaggle, _diary()) == {}


def test_on_for_a_diary_bench_turn_on_the_kaggle_model(monkeypatch, kaggle):
    monkeypatch.setenv("NQ_COURT_ADAPTER", "on")
    assert court_adapter_for(kaggle, _diary()) == {"adapter": "court"}


def test_never_for_the_frozen_study_state_counsel_or_another_model(monkeypatch, kaggle):
    monkeypatch.setenv("NQ_COURT_ADAPTER", "on")
    study = SessionRequest(case_id="ahmed_appeal", user_side="appellant", round="bench", transcript=TURN,
                           prompt_version="judge_v1")
    assert court_adapter_for(kaggle, study) == {}                       # the frozen study stays on the base
    assert court_adapter_for(kaggle, _diary(prompt="state_v1")) == {}
    assert court_adapter_for(llm.ScriptedClient(), _diary()) == {}


def test_the_client_sends_the_adapter_only_when_asked(monkeypatch, kaggle):
    sent = []

    def handler(request: httpx.Request) -> httpx.Response:
        import json
        sent.append(json.loads(request.content))
        return httpx.Response(200, json={"content": '{"speaker": "judge", "text": "Counsel, which witness?"}',
                                         "model": "Qwen/Qwen4-35B-A3B", "digest": "kaggle:x+court:y"})

    real = httpx.AsyncClient
    monkeypatch.setattr(llm.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    r = asyncio.run(kaggle.generate("s", {"generation": {}}, AgentReplyData, adapter="court"))
    asyncio.run(kaggle.generate("s", {"generation": {}}, AgentReplyData))
    assert sent[0]["adapter"] == "court" and "adapter" not in sent[1]
    assert r.digest == "kaggle:x+court:y"
