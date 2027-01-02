"""D-467: a hearing, a case diary and a practice case belong to the device that made them."""
from __future__ import annotations

import importlib.util
import json
import os
import time
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import trial as trial_module
from app.config import Settings
from app.main import create_app
from app.owners import owner_of

A, B = ({"X-Nomosphere-Device": letter * 64} for letter in "ab")


@pytest.fixture()
def app(tmp_path):
    return create_app(settings=replace(Settings(), llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path))


def _form() -> dict:
    spec = importlib.util.spec_from_file_location("built_case", Path(__file__).with_name("test_user_cases.py"))
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return json.loads(json.dumps(module.FORM))


def test_a_list_shows_only_the_callers_own_and_another_players_hearing_is_not_found(app):
    with TestClient(app) as client:
        mine = client.post("/sessions", json={"difficulty": "medium"}, headers=A).json()["session_id"]
        for headers in (B, {}):
            assert client.get(f"/sessions/{mine}", headers=headers).status_code == 404
            assert client.get(f"/sessions/{mine}/hints", headers=headers).status_code == 404
            assert client.post(f"/sessions/{mine}/actions", json={"type": "CALL_WITNESS"}, headers=headers).status_code == 404
        assert client.get(f"/sessions/{mine}", headers=A).status_code == 200
        diary = client.post("/diaries", json={"user_side": "appellant"}, headers=A).json()["diary_id"]
        assert [item["diary_id"] for item in client.get("/diaries", headers=A).json()] == [diary]
        assert client.get("/diaries", headers=B).json() == client.get("/diaries").json() == []
        assert client.get(f"/diaries/{diary}", headers=B).status_code == client.post(f"/diaries/{diary}/verdict", headers=B).status_code == 404


def test_a_practice_case_holding_a_clients_facts_is_read_listed_and_deleted_by_its_owner_alone(app):
    with TestClient(app) as client:
        made = client.post("/user-cases", json=_form() | {"real_case": True}, headers=A)
        assert made.status_code == 200, made.text
        case = made.json()["case_id"]
        assert "owner" not in made.json()
        for headers in (B, {}):
            assert case not in client.get("/cases", headers=headers).text
            assert client.get(f"/cases/{case}", headers=headers).status_code == client.get(f"/user-cases/{case}", headers=headers).status_code == 404
            assert client.post("/diaries", json={"user_side": "appellant", "case_id": case}, headers=headers).status_code == 404
            assert client.delete(f"/user-cases/{case}", headers=headers).status_code == 404
        assert case in client.get("/cases", headers=A).text and client.get(f"/user-cases/{case}", headers=A).json()["real_case"] is True
        assert client.delete(f"/user-cases/{case}", headers=A).status_code == 200


def test_one_players_hearings_never_push_out_anothers(app, monkeypatch):
    monkeypatch.setattr(trial_module, "MAX_STORED_SESSIONS", 3)
    with TestClient(app) as client:
        first = client.post("/sessions", headers=A).json()["session_id"]
        many = [client.post("/sessions", headers=B).json()["session_id"] for _ in range(5)]
        assert client.get(f"/sessions/{first}", headers=A).status_code == 200
        assert [client.get(f"/sessions/{item}", headers=B).status_code for item in many] == [404, 404, 200, 200, 200]
        kept = {path.stem for path in app.state.trial_store.path.glob("*.json")}
        assert kept == {first, *many[2:]}


def test_hearings_outlive_a_restart_and_the_key_is_never_kept(app, tmp_path):
    with TestClient(app) as client:
        mine = client.post("/sessions", headers=A).json()["session_id"]
        old = client.post("/sessions", headers=A).json()["session_id"]
    long_ago = time.time() - 31 * 86400
    os.utime(app.state.trial_store.path / f"{old}.json", (long_ago, long_ago))
    again = create_app(settings=replace(Settings(), llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path))
    with TestClient(again) as client:
        assert client.get(f"/sessions/{mine}", headers=A).status_code == 200 and client.get(f"/sessions/{mine}", headers=B).status_code == 404
        assert client.get(f"/sessions/{old}", headers=A).status_code == 404 and not (again.state.trial_store.path / f"{old}.json").exists()   # 30 days, as a question
    for path in tmp_path.rglob("*.json*"):
        assert A["X-Nomosphere-Device"] not in path.read_text(encoding="utf-8")


def test_the_one_file_of_earlier_hearings_is_taken_apart_once(app, tmp_path):
    with TestClient(app) as client:
        mine = client.post("/sessions").json()["session_id"]
    store = app.state.trial_store; path = store.path / f"{mine}.json"
    value = json.loads(path.read_text(encoding="utf-8")); value.pop("owner"); path.unlink()
    (tmp_path / "trial_sessions.json").write_text(json.dumps({mine: value, "bad": "not a hearing"}), encoding="utf-8")
    with TestClient(create_app(settings=replace(Settings(), llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path))) as client:
        assert client.get(f"/sessions/{mine}", headers=A).status_code == 200     # begun before there were owners: its own id still opens it
    assert path.is_file() and not (tmp_path / "trial_sessions.json").exists()


def test_a_shared_server_refuses_a_caller_with_no_key_and_still_tells_what_there_is_to_play(tmp_path, monkeypatch):
    monkeypatch.setenv("NQ_REQUIRE_DEVICE", "on")
    with TestClient(create_app(settings=replace(Settings(), llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path))) as client:
        for bad in ({}, {"X-Nomosphere-Device": "short"}):
            assert client.post("/sessions", headers=bad).status_code == client.get("/diaries", headers=bad).status_code == client.get("/user-cases/user_000000000000", headers=bad).status_code == 400
        assert client.post("/sessions", headers=A).status_code == 201
        for path in ("/health", "/sessions/cases", "/sessions/story", "/sessions/options", "/user-cases/catalogue", "/builder"):
            assert client.get(path).status_code == 200, path
    assert owner_of("a" * 64) != owner_of("b" * 64) and owner_of("a b" * 20) == owner_of(None) == ""


def test_the_case_builder_runs_its_own_script_only_and_cannot_be_framed(app):
    with TestClient(app) as client:
        page, again = client.get("/builder"), client.get("/builder")
    policy = page.headers["content-security-policy"]
    nonce = policy.split("'nonce-")[1].split("'")[0]
    assert f'<script nonce="{nonce}">' in page.text and page.text.count("<script") == 1 and nonce not in again.text
    assert "default-src 'none'" in policy and "frame-ancestors 'none'" in policy and page.headers["referrer-policy"] == "no-referrer"
    assert "fetch(" not in page.text.replace("=> fetch(path", "")   # every request carries the key


def test_too_much_at_once_is_refused_before_it_is_read(tmp_path, monkeypatch):
    monkeypatch.setenv("NQ_LIMITS", "on")          # the other tests run without the limits (conftest)
    guarded = create_app(settings=replace(Settings(), llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path))
    with TestClient(guarded) as client:
        reply = client.post("/voice/tts", content=b"x" * 40_000, headers={"Content-Type": "application/json"})
        assert reply.status_code == 413 and isinstance(reply.json()["detail"], str)
