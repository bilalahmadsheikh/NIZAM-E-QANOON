from start_live import SIMULATION, write_env


def test_write_env_replaces_url_and_token_together(tmp_path):
    env = tmp_path / ".env"
    env.write_text("OTHER=1\nNQ_LLM_MODE=google\nNQ_KAGGLE_TUNNEL_TOKEN=old\n", encoding="utf-8")
    write_env(env, "https://a-b.trycloudflare.com", "new-token")
    lines = env.read_text(encoding="utf-8").splitlines()
    assert "OTHER=1" in lines
    assert "NQ_KAGGLE_TUNNEL_TOKEN=new-token" in lines and "NQ_KAGGLE_TUNNEL_TOKEN=old" not in lines
    assert "NQ_LLM_MODE=kaggle_tunnel" in lines and "NQ_LLM_MODE=google" not in lines


def test_simulation_folder_is_found():
    assert (SIMULATION / "service" / "app" / "main.py").is_file()


def test_ensure_does_not_launch_when_already_connected(monkeypatch):
    import start_live

    monkeypatch.setattr("sys.argv", ["start_live.py", "--ensure"])
    monkeypatch.setattr(start_live, "service_ready", lambda port: True)
    monkeypatch.setattr(start_live.subprocess, "run", lambda *a, **k: (_ for _ in ()).throw(AssertionError("launched")))
    start_live.main()
