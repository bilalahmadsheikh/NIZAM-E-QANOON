"""G2a (D-195): the self-hosted generator's adapter, an OpenAI-compatible server decoding against the schema. Tested
with httpx's mock transport: the model is pinned, nothing is retried, every outcome is typed, and the request carries
messages and an inlined schema only."""
from __future__ import annotations

import json

import httpx
import pytest

from nizam.generation.contracts import Draft, GenerationFailure, output_schema
from nizam.generation.draft import propose
from nizam.generation.providers.openai_compat import OpenAICompatProvider, inline_refs

from test_generation_g0 import _reply, _req

MODEL = "nizam-gen-qwen4-q4km@rev1"     # a pinned id as deployed (D-278: the writer is Qwen4-35B-A3B)


def _server(reply=None, models=(MODEL,), status=200, finish="stop", served=MODEL, raise_on_post=None, seen=None):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/models":
            return httpx.Response(200, json={"data": [{"id": m} for m in models]})
        if raise_on_post:
            raise raise_on_post
        body = json.loads(request.content)
        if seen is not None:
            seen.append(body)
        msg = {"role": "assistant", "content": json.dumps(reply if reply is not None else _reply())}
        if finish == "refusal":
            msg = {"role": "assistant", "content": None, "refusal": "I cannot help with that."}
        if finish == "tool":
            msg = {"role": "assistant", "content": None, "tool_calls": [{"id": "t1", "type": "function"}]}
        return httpx.Response(status, json={"model": served, "usage": {"prompt_tokens": 9, "completion_tokens": 3},
                                            "choices": [{"index": 0, "message": msg,
                                                         "finish_reason": "stop" if finish in ("refusal", "tool")
                                                         else finish}]})
    return httpx.MockTransport(handler)


def _provider(**kw):
    return OpenAICompatProvider("http://gpu-host:8000", MODEL, transport=_server(**kw))


def test_a_good_reply_crosses_into_a_draft_and_the_request_is_messages_and_schema_only():
    seen = []
    out = propose(_req(), _provider(seen=seen))
    assert isinstance(out, Draft) and out.completion.model == MODEL and out.completion.usage["prompt_tokens"] == 9
    (body,) = seen
    assert set(body) == {"model", "messages", "max_tokens", "temperature", "response_format"}     # no tools, ever
    assert "chat_template_kwargs" not in body                      # extra settings only when a deployment sets them
    rf = body["response_format"]
    assert rf["type"] == "json_schema" and rf["json_schema"]["strict"] is True
    assert "$ref" not in json.dumps(rf["json_schema"]["schema"]) and "$defs" not in rf["json_schema"]["schema"]
    assert body["temperature"] == 0.0 and body["messages"][0]["role"] == "system"


def test_inlining_keeps_the_schema_meaning():
    s = output_schema(("E1", "E2"))
    flat = inline_refs(s)
    assert "$ref" not in json.dumps(flat)
    assert '"E1"' in json.dumps(flat) and '"E3"' not in json.dumps(flat)


@pytest.mark.parametrize("kw,code,detail", [
    (dict(models=("some-other-model",)), "PROVIDER_UNAVAILABLE", "MODEL_NOT_PINNED"),     # a different model served
    (dict(served="latest"), "PROVIDER_UNAVAILABLE", "MODEL_NOT_PINNED"),                  # replied as another model
    (dict(finish="length"), "TRUNCATED", ""),
    (dict(finish="refusal"), "PROVIDER_REFUSAL", ""),
    (dict(finish="tool"), "PROVIDER_UNAVAILABLE", "tool call"),
    (dict(status=500), "PROVIDER_UNAVAILABLE", "HTTP 500"),
    (dict(status=429), "PROVIDER_UNAVAILABLE", "HTTP 429"),
    (dict(status=400), "PROVIDER_UNAVAILABLE", "refused"),
    (dict(raise_on_post=httpx.ReadTimeout("slow")), "PROVIDER_UNAVAILABLE", "TIMEOUT"),
    (dict(raise_on_post=httpx.ConnectError("down")), "PROVIDER_UNAVAILABLE", "transport"),
    (dict(reply={"answer": "free prose"}), "SCHEMA_INVALID", ""),       # decoding is an aid; T0 still validates
])
def test_every_failure_is_typed_and_nothing_is_retried(kw, code, detail):
    out = propose(_req(), _provider(**kw))
    assert isinstance(out, GenerationFailure) and out.code == code, out
    assert detail in out.detail


def test_thinking_is_turned_off_by_a_fixed_setting_and_no_tool_can_be_added():
    seen = []
    p = OpenAICompatProvider("http://gpu-host:8000", MODEL, transport=_server(seen=seen),
                             extra_body={"chat_template_kwargs": {"enable_thinking": False}})
    assert isinstance(propose(_req(), p), Draft)
    assert seen[0]["chat_template_kwargs"] == {"enable_thinking": False}
    for bad in ({"tools": []}, {"tool_choice": "auto"}, {"response_format": {}}, {"model": "other"}):
        with pytest.raises(ValueError):
            OpenAICompatProvider("http://gpu-host:8000", MODEL, extra_body=bad)


def test_the_model_id_is_mandatory_and_a_request_for_another_snapshot_is_refused():
    with pytest.raises(ValueError):
        OpenAICompatProvider("http://gpu-host:8000", "")
    out = propose(_req(), _provider(), model_snapshot="another-model")
    assert isinstance(out, GenerationFailure) and "MODEL_NOT_PINNED" in out.detail


def test_the_served_model_is_checked_once_per_provider():
    calls = []

    def handler(request):
        calls.append(request.url.path)
        if request.url.path == "/v1/models":
            return httpx.Response(200, json={"data": [{"id": MODEL}]})
        return httpx.Response(200, json={"model": MODEL, "choices": [
            {"message": {"content": json.dumps(_reply())}, "finish_reason": "stop"}]})
    p = OpenAICompatProvider("http://gpu-host:8000", MODEL, transport=httpx.MockTransport(handler))
    propose(_req(), p)
    propose(_req(), p)
    assert calls.count("/v1/models") == 1 and calls.count("/v1/chat/completions") == 2


# D-346: the fine-tuned writer is the base model plus a LoRA the server holds unapplied, pinned like the model
SHA = "25e15a176a4a3a836480c2bd4682694fa11b776027e1f07bc8cb7b2dc61647f2"
ADAPTER = {"file": "writer-lora-assembly6-step198.gguf", "sha256": SHA}


def _lora_server(held, seen):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/models":
            return httpx.Response(200, json={"data": [{"id": MODEL}]})
        if request.url.path == "/lora-adapters":
            return httpx.Response(200, json=[{"id": i, "path": p, "scale": 0.0} for i, p in enumerate(held)])
        seen.append(json.loads(request.content))
        return httpx.Response(200, json={"model": MODEL, "choices": [
            {"message": {"content": json.dumps(_reply())}, "finish_reason": "stop"}]})
    return httpx.MockTransport(handler)


def test_the_adapter_is_turned_on_by_its_id_and_recorded_with_the_model():
    seen = []
    held = ["/kaggle/input/other/x.gguf", "/kaggle/input/nizam-writer-lora/writer-lora-assembly6-step198.gguf"]
    p = OpenAICompatProvider("http://gpu-host:8000", MODEL, transport=_lora_server(held, seen), adapter=ADAPTER)
    out = propose(_req(), p)
    assert isinstance(out, Draft)
    assert seen[0]["lora"] == [{"id": 1, "scale": 1.0}]                     # this request only; others stay base
    assert out.completion.model == f"{MODEL}+writer-lora-assembly6-step198.gguf@{SHA[:16]}"      # INV-3
    assert p.capabilities()["snapshot"] == out.completion.model
    assert isinstance(propose(_req(), p, model_snapshot=out.completion.model), Draft)


@pytest.mark.parametrize("held", [[], ["/kaggle/input/x/writer-lora-other.gguf"],
                                  ["/a/writer-lora-assembly6-step198.gguf", "/b/writer-lora-assembly6-step198.gguf"]])
def test_a_server_without_exactly_the_pinned_adapter_is_refused(held):
    seen = []
    p = OpenAICompatProvider("http://gpu-host:8000", MODEL, transport=_lora_server(held, seen), adapter=ADAPTER)
    out = propose(_req(), p)
    assert isinstance(out, GenerationFailure) and "MODEL_NOT_PINNED" in out.detail and not seen


@pytest.mark.parametrize("path", ["/v1/models", "/lora-adapters"])
def test_one_failed_status_read_does_not_call_the_writer_down(path, monkeypatch):
    """D-470: beside a long prompt the adapter list failed once and a whole answer was refused as if the models were down"""
    from nizam.generation.providers import openai_compat as M
    monkeypatch.setattr(M, "RESEND_PAUSE_S", 0)
    seen, asked = [], []
    ok = _lora_server(["/a/writer-lora-assembly6-step198.gguf"], seen)

    def server(fail):
        def handler(request):
            if request.url.path == path:
                asked.append(path)
                if len(asked) <= len(fail):
                    if fail[len(asked) - 1] is None:
                        raise httpx.ReadTimeout("slow")
                    return httpx.Response(fail[len(asked) - 1], json={"detail": "busy"})
            return ok.handler(request)
        return OpenAICompatProvider("http://gpu-host:8000", MODEL, transport=httpx.MockTransport(handler), adapter=ADAPTER)
    assert isinstance(propose(_req(), server([503, None])), Draft) and len(asked) == 3
    asked.clear()
    out = propose(_req(), server([503, 503, 503]))                          # a server that stays down is still down
    assert isinstance(out, GenerationFailure) and len(asked) == 3
    asked.clear()
    out = propose(_req(), server([401]))                                    # a refusal is not asked again
    assert isinstance(out, GenerationFailure) and len(asked) == 1


def test_the_base_model_sends_no_adapter_and_an_adapter_needs_its_full_hash():
    seen = []
    assert isinstance(propose(_req(), _provider(seen=seen)), Draft) and "lora" not in seen[0]
    for bad in ({"file": "a.gguf", "sha256": SHA[:16]}, {"file": "", "sha256": SHA}, {"file": "a.gguf", "sha256": "Z" * 64}):
        with pytest.raises(ValueError):
            OpenAICompatProvider("http://gpu-host:8000", MODEL, adapter=bad)
    with pytest.raises(ValueError):
        OpenAICompatProvider("http://gpu-host:8000", MODEL, extra_body={"lora": []})    # only through the pin


def test_the_shipped_adapter_is_the_default_and_off_means_base():
    from nizam.generation.writer_adapter import SHIPPED, adapter_from_env
    assert adapter_from_env("") == SHIPPED and adapter_from_env("off") is None
    assert adapter_from_env(f"x.gguf@{SHA.upper()}") == {"file": "x.gguf", "sha256": SHA, "scale": 1.0}
    with pytest.raises(ValueError):
        adapter_from_env("x.gguf")


@pytest.mark.parametrize("body,said", [
    ({"error": {"code": 500, "message": "failed to find a free slot\n in the cache", "type": "server_error"}},
     "(failed to find a free slot in the cache)"),                        # llama-server's own shape
    ({"detail": "llama-server unavailable: timed out"}, "(llama-server unavailable: timed out)"),   # the Kaggle proxy
    ({"error": "x" * 500}, "(" + "x" * 200 + ")"),                        # capped
    ({}, ""),
])
def test_a_server_error_keeps_the_servers_own_words_short(body, said):
    """D-393: an HTTP 500 recorded as only "HTTP 500" could not be explained once the session was gone"""
    t = httpx.MockTransport(lambda request: httpx.Response(200, json={"object": "list", "data": [{"id": MODEL}]})
                            if request.url.path == "/v1/models" else httpx.Response(500, json=body))
    out = propose(_req(), OpenAICompatProvider("http://gpu-host:8000", MODEL, transport=t))
    assert isinstance(out, GenerationFailure) and out.code == "PROVIDER_UNAVAILABLE"
    assert out.detail.endswith("HTTP 500" + (" " + said if said else "")), out.detail


def test_a_server_error_that_is_not_json_keeps_its_first_words():
    t = httpx.MockTransport(lambda request: httpx.Response(200, json={"object": "list", "data": [{"id": MODEL}]})
                            if request.url.path == "/v1/models" else httpx.Response(502, text="Bad   Gateway"))
    out = propose(_req(), OpenAICompatProvider("http://gpu-host:8000", MODEL, transport=t))
    assert out.detail.endswith("HTTP 502 (Bad Gateway)"), out.detail
