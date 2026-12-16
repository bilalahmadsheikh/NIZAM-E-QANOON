"""D-389: the writer's requests turn the server's prompt cache off (the writer is a hybrid model: a new question reuses
nothing, and a cached request reads its prompt more slowly, the text the same); the judge's are left as they were."""
from __future__ import annotations


def test_a_writer_request_asks_for_no_prompt_cache_and_keeps_thinking_off(monkeypatch):
    monkeypatch.delenv("NIZAM_WRITER_CACHE_PROMPT", raising=False)
    from nizam.api import answers
    body = answers.writer_extra_body()
    assert body == {"chat_template_kwargs": {"enable_thinking": False}, "cache_prompt": False}
    for base in (False, True):                                    # the answer and the Urdu step alike
        monkeypatch.setenv("NIZAM_WRITER_URL", "http://writer.test")
        assert answers.writer(base=base).extra_body["cache_prompt"] is False


def test_the_cache_can_be_turned_back_on(monkeypatch):
    monkeypatch.setenv("NIZAM_WRITER_CACHE_PROMPT", "on")
    from nizam.api import answers
    assert "cache_prompt" not in answers.writer_extra_body()


def test_the_judge_is_unchanged(monkeypatch):
    monkeypatch.setenv("NIZAM_WRITER_URL", "http://writer.test")
    from nizam.api import answers
    provider, _ = answers.judge()
    assert provider.extra_body == {"chat_template_kwargs": {"enable_thinking": False}}
