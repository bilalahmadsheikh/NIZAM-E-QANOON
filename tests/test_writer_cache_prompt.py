"""D-390: the writer's requests leave the server's prompt cache at its default (D-389 turned it off; timed live it saved
nothing); the switch still turns it off; the judge's requests are as they were."""
from __future__ import annotations


def test_a_writer_request_keeps_the_server_default_and_thinking_off(monkeypatch):
    monkeypatch.delenv("NIZAM_WRITER_CACHE_PROMPT", raising=False)
    from nizam.api import answers
    assert answers.writer_extra_body() == {"chat_template_kwargs": {"enable_thinking": False}}
    for base in (False, True):                                    # the answer and the Urdu step alike
        monkeypatch.setenv("NIZAM_WRITER_URL", "http://writer.test")
        assert "cache_prompt" not in answers.writer(base=base).extra_body


def test_the_cache_can_still_be_turned_off(monkeypatch):
    monkeypatch.setenv("NIZAM_WRITER_CACHE_PROMPT", "off")
    from nizam.api import answers
    assert answers.writer_extra_body()["cache_prompt"] is False


def test_the_judge_is_unchanged(monkeypatch):
    monkeypatch.setenv("NIZAM_WRITER_URL", "http://writer.test")
    from nizam.api import answers
    provider, _ = answers.judge()
    assert provider.extra_body == {"chat_template_kwargs": {"enable_thinking": False}}
