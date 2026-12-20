"""D-399: the writer's reply streamed for progress. What is guarded:
  * the streamed reply is the same text, finish, model and usage (with the server's timings) as the plain one, and the
    request is the plain request plus the streaming switches only;
  * progress is counts and the packet's own records: a handle names a unit only through the packet, a judgment or an
    unissued handle names nothing, and no word of the reply is in what progress returns;
  * a stream cut by the transport is resent once, identical and not streamed, within the window; after it, or on a
    server error, a missing finish or a tool call, the outcome is a typed failure as for a plain request."""
from __future__ import annotations

import json

import httpx
import pytest

from nizam.generation.contracts import Draft
from nizam.generation.draft import propose
from nizam.generation.progress import drafted
from nizam.generation.providers import openai_compat
from nizam.generation.providers.openai_compat import OpenAICompatProvider

from test_generation_g0 import _packet, _reply, _req

MODEL = "nizam-gen-qwen4-q4km@rev1"
TIMINGS = {"prompt_n": 900, "prompt_ms": 1000.5, "predicted_n": 40, "predicted_ms": 1100.0, "cache_n": 0}


def _chunk(content=None, finish=None, **extra):
    ch = {"index": 0, "delta": {} if content is None else {"content": content}, "finish_reason": finish}
    return {"model": MODEL, "object": "chat.completion.chunk", "choices": [ch], **extra}


def _sse(objs, done=True) -> bytes:
    out = b"".join(b"data: " + json.dumps(o).encode() + b"\n\n" for o in objs)
    return out + (b"data: [DONE]\n\n" if done else b"")


def _stream_of(text: str, pieces: int = 7):
    step = max(1, len(text) // pieces)
    parts = [text[i:i + step] for i in range(0, len(text), step)]
    progress = [{"choices": [], "model": MODEL, "prompt_progress": {"total": 900, "cache": 0, "processed": n,
                                                                       "time_ms": n}} for n in (300, 600, 900)]
    return (progress + [_chunk(p) for p in parts] + [_chunk(None, "stop")]
            + [{"choices": [], "model": MODEL, "usage": {"prompt_tokens": 900, "completion_tokens": 40},
                "timings": TIMINGS}])


class Cut(httpx.SyncByteStream):
    def __init__(self, head: bytes):
        self.head = head

    def __iter__(self):
        yield self.head
        raise httpx.ReadError("TLS EOF mid-reply")


def _server(text, seen, stream_body=None, plain_status=200):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/models":
            return httpx.Response(200, json={"data": [{"id": MODEL}]})
        body = json.loads(request.content)
        seen.append(body)
        if body.get("stream"):
            content = stream_body if stream_body is not None else _sse(_stream_of(text))
            if isinstance(content, httpx.SyncByteStream):
                return httpx.Response(200, headers={"Content-Type": "text/event-stream"}, stream=content)
            return httpx.Response(200, headers={"Content-Type": "text/event-stream"}, content=content)
        return httpx.Response(plain_status, json={
            "model": MODEL, "usage": {"prompt_tokens": 900, "completion_tokens": 40}, "timings": TIMINGS,
            "choices": [{"index": 0, "message": {"role": "assistant", "content": text}, "finish_reason": "stop"}]})
    return httpx.MockTransport(handler)


def _provider(text, seen, **kw):
    return OpenAICompatProvider("http://gpu-host:8000", MODEL, transport=_server(text, seen, **kw))


def test_the_streamed_reply_is_the_plain_reply_and_the_request_differs_only_by_the_switches():
    text = json.dumps(_reply())
    seen, events = [], []
    plain = propose(_req(), _provider(text, seen))
    streamed = propose(_req(), _provider(text, seen), on_stream=lambda k, v: events.append((k, v)))
    assert isinstance(plain, Draft) and isinstance(streamed, Draft)
    assert streamed.completion.text == plain.completion.text == text
    assert streamed.completion.finish == plain.completion.finish and streamed.completion.model == plain.completion.model
    assert streamed.completion.usage["timings"] == plain.completion.usage["timings"] == TIMINGS
    assert streamed.completion.usage["prompt_tokens"] == 900
    info = streamed.completion.usage["stream"]
    assert info["text_chunks"] >= 2 and info["first_text_ms"] is not None and info["end_ms"] >= info["first_text_ms"]
    p, s = seen
    assert {k: v for k, v in s.items() if k not in ("stream", "stream_options", "return_progress")} == p
    assert s["stream"] is True and s["stream_options"] == {"include_usage": True} and s["return_progress"] is True
    kinds = [k for k, _ in events]
    assert kinds[:3] == ["reading"] * 3 and events[2][1]["processed"] == 900 and kinds[-1] == "text"
    assert events[-1][1] == text                       # the text so far, ending as the whole reply
    assert streamed.blocks == plain.blocks and streamed.missing_facts == plain.missing_facts


def test_without_a_callback_nothing_is_streamed():
    seen = []
    propose(_req(), _provider(json.dumps(_reply()), seen))
    assert "stream" not in seen[0]


def test_a_cut_stream_is_resent_once_identical_and_not_streamed():
    text = json.dumps(_reply())
    seen = []
    cut = Cut(_sse(_stream_of(text)[:5], done=False))
    p = _provider(text, seen, stream_body=cut)
    openai_compat.RESEND_PAUSE_S, pause = 0.0, openai_compat.RESEND_PAUSE_S
    try:
        out = propose(_req(), p, on_stream=lambda k, v: None)
    finally:
        openai_compat.RESEND_PAUSE_S = pause
    assert isinstance(out, Draft) and out.completion.text == text
    assert out.completion.usage["stream"]["resent_after"] == "ReadError"
    first, second = seen
    assert "stream" not in second and second == {k: v for k, v in first.items()
                                                 if k not in ("stream", "stream_options", "return_progress")}


def test_a_cut_after_the_window_is_the_writer_being_down(monkeypatch):
    monkeypatch.setattr(openai_compat, "RESEND_S", 0.0)
    seen = []
    out = propose(_req(), _provider(json.dumps(_reply()), seen, stream_body=Cut(b"data: {\"choices\": []}\n\n")),
                  on_stream=lambda k, v: None)
    assert out.code == "PROVIDER_UNAVAILABLE" and "stream cut" in out.detail and len(seen) == 1


@pytest.mark.parametrize("objs,done,detail", [
    ([_chunk('{"blo')], False, "without a finish reason"),
    ([{"error": {"message": "slot  crashed"}}], True, "the server stopped the stream (slot crashed)"),
    ([{"model": MODEL, "choices": [{"index": 0, "delta": {"tool_calls": [{"id": "t"}]}}]}], True, "tool call"),
])
def test_a_broken_stream_is_a_typed_failure_never_partial_text(objs, done, detail):
    out = propose(_req(), _provider("{}", [], stream_body=_sse(objs, done=done)), on_stream=lambda k, v: None)
    assert out.code == "PROVIDER_UNAVAILABLE" and detail in out.detail and out.completion is None


def test_a_stream_from_another_model_is_refused():
    objs = [dict(_chunk("{}", "stop"), model="other-model")]
    out = propose(_req(), _provider("{}", [], stream_body=_sse(objs)), on_stream=lambda k, v: None)
    assert out.code == "PROVIDER_UNAVAILABLE" and "MODEL_NOT_PINNED" in out.detail


def test_progress_names_only_the_packets_own_units_and_never_a_word():
    p = _packet()
    handles = {h: p.item(h) for h in p.handles}
    prov = [h for h, it in handles.items() if it.kind == "provision" and it.unit_id]
    judg = [h for h, it in handles.items() if it.kind != "provision"]
    assert prov and judg
    text = ('{"blocks":[{"block_id":"B1","kind":"rule","claims":[{"claim_id":"C1","support":[{"handle":"%s",'
            '"role":"states"}],"text":"Whoever secretly takes a bribe is punished","epistemic":"stated"},'
            '{"claim_id":"C2","support":[{"handle":"E99","role":"states"},{"handle":"%s","role":"applies"}],'
            '"text":"A court held the same' % (prov[0], judg[0]))
    d = drafted(text, p)
    assert d == dict(points=2, words=12, sections=[handles[prov[0]].unit_id], current=handles[prov[0]].unit_id)
    assert set(d) == {"points", "words", "sections", "current"}
    assert not any("bribe" in str(v) or "court" in str(v) for v in d.values())
    assert drafted('{"blocks":[{"block_id":"B1","kind":"rule","claims":[{"claim_id":"C1","support":[{"handle":"E',
                   p) == dict(points=1, words=0, sections=[], current=None)      # a partial handle names nothing


def test_the_apis_own_writer_passes_the_stream_callback_through(monkeypatch):
    """D-399 live: the API's deadline wrapper dropped on_stream and every streamed answer failed (TypeError)."""
    import inspect
    from nizam.api import answers
    monkeypatch.setenv("NIZAM_WRITER_URL", "http://127.0.0.1:9")
    w = answers.writer()
    assert "on_stream" in inspect.signature(w.complete).parameters
    assert "on_stream" in inspect.signature(answers.writer(base=True).complete).parameters
