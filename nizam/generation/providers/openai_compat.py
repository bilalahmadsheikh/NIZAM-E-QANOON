"""The self-hosted generator's adapter (D-187, D-195): an OpenAI-compatible chat-completions server (vLLM, llama.cpp's
llama-server) decoding against the request's JSON Schema.

    provider = OpenAICompatProvider("http://gpu-host:8000", model="<the pinned model id>")
    propose(request, provider)

What it does, and what it refuses (docs/05 §5):
  * one POST to /v1/chat/completions with `response_format: {type: json_schema, json_schema: {name, schema, strict}}`.
    The schema's $refs are inlined first: llama.cpp converts only a subset of JSON Schema to its grammar. Decoding to
    the schema is an aid, never trust: T0 still validates every reply (nizam.generation.t0);
  * the model is PINNED. The server must report exactly the configured model id (GET /v1/models, checked once per
    provider and on every reply's `model` field); a different or "latest" model is a failure, never a silent swap;
  * no retry and no repair: a timeout, a transport error, an overloaded or failing server is PROVIDER_UNAVAILABLE; a
    reply cut at its token limit is `length` (TRUNCATED in propose); a refusal or content filter is `refusal`;
  * no tools, no functions, no network for the model: the request carries messages and the schema only (docs/05 §4.1).
Plain HTTP (httpx); no vendor SDK is imported (.importlinter provider-port).
"""
from __future__ import annotations

import copy

import httpx

from nizam.generation.contracts import ProviderCompletion, ProviderFailure, ProviderRequest


def inline_refs(schema: dict) -> dict:
    """the schema with every local $ref replaced by its definition and $defs dropped"""
    defs = schema.get("$defs") or {}

    def walk(x, seen=()):
        if isinstance(x, dict):
            ref = x.get("$ref")
            if isinstance(ref, str) and ref.startswith("#/$defs/"):
                name = ref.split("/")[-1]
                if name in seen:
                    raise ValueError(f"recursive schema reference {name}")
                return walk(copy.deepcopy(defs[name]), seen + (name,))
            return {k: walk(v, seen) for k, v in x.items() if k != "$defs"}
        if isinstance(x, list):
            return [walk(v, seen) for v in x]
        return x

    return walk(schema)


class OpenAICompatProvider:
    # request fields that would hand the model a tool or change what it answers to: never accepted as extra settings
    FORBIDDEN_EXTRA = frozenset({"tools", "tool_choice", "functions", "function_call", "messages", "model",
                                 "response_format", "stream"})

    def __init__(self, base_url: str, model: str, api_key: str | None = None, timeout_s: float = 60.0,
                 transport: httpx.BaseTransport | None = None, extra_body: dict | None = None):
        """extra_body: fixed per deployment, sent with every request. The writer's thinking is turned off with
        {"chat_template_kwargs": {"enable_thinking": False}} (D-199: thinking off; the writer is Qwen4-35B-A3B
        since D-278, whose served Jinja template reads the same switch, measured in qwen4p8)."""
        if not model:
            raise ValueError("the generator's model id is pinned (docs/05 §5): give the exact served id")
        bad = set(extra_body or {}) & self.FORBIDDEN_EXTRA
        if bad:
            raise ValueError(f"extra_body may not set {sorted(bad)}: the model holds no tools (docs/05 §4.1)")
        self.extra_body = dict(extra_body or {})
        self.base_url = base_url.rstrip("/")
        self.model = model
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self._client = httpx.Client(base_url=self.base_url, headers=headers, timeout=timeout_s, transport=transport)
        self._served: bool | None = None

    def _check_served(self) -> ProviderFailure | None:
        if self._served:
            return None
        try:
            r = self._client.get("/v1/models")
            r.raise_for_status()
            ids = [m.get("id") for m in (r.json().get("data") or [])]
        except (httpx.HTTPError, ValueError) as e:
            return ProviderFailure("PROVIDER_UNAVAILABLE", f"model list unreadable: {type(e).__name__}")
        if self.model not in ids:
            return ProviderFailure("MODEL_NOT_PINNED", f"the server serves {ids}, not {self.model!r}")
        self._served = True
        return None

    def complete(self, req: ProviderRequest) -> ProviderCompletion | ProviderFailure:
        if req.model_snapshot and req.model_snapshot != self.model:
            return ProviderFailure("MODEL_NOT_PINNED", f"asked for {req.model_snapshot!r}, pinned {self.model!r}")
        bad = self._check_served()
        if bad:
            return bad
        body = {
            "model": self.model,
            "messages": [dict(m) for m in req.messages],
            "max_tokens": req.max_tokens,
            "temperature": req.temperature,
            "response_format": {"type": "json_schema",
                                "json_schema": {"name": "draft", "schema": inline_refs(req.json_schema),
                                                "strict": True}},
            **self.extra_body,
        }
        try:
            r = self._client.post("/v1/chat/completions", json=body, timeout=req.deadline_s)
        except httpx.TimeoutException:
            return ProviderFailure("TIMEOUT", f"no reply in {req.deadline_s} s")
        except httpx.HTTPError as e:
            return ProviderFailure("PROVIDER_UNAVAILABLE", f"transport: {type(e).__name__}")
        if r.status_code >= 500 or r.status_code == 429:
            return ProviderFailure("PROVIDER_UNAVAILABLE", f"HTTP {r.status_code}")
        if r.status_code >= 400:
            return ProviderFailure("PROVIDER_UNAVAILABLE", f"HTTP {r.status_code}: the request was refused")
        try:
            d = r.json()
            choice = d["choices"][0]
            msg = choice.get("message") or {}
        except (ValueError, KeyError, IndexError, TypeError):
            return ProviderFailure("PROVIDER_UNAVAILABLE", "the reply is not a chat completion")
        served = d.get("model")
        if served and served != self.model:
            return ProviderFailure("MODEL_NOT_PINNED", f"replied as {served!r}, pinned {self.model!r}")
        reason = choice.get("finish_reason")
        if msg.get("refusal") or reason == "content_filter":
            finish = "refusal"
        elif reason == "length":
            finish = "length"
        elif reason in ("stop", "eos", None):
            finish = "stop"
        else:
            finish = str(reason)
        if msg.get("tool_calls"):
            return ProviderFailure("PROVIDER_UNAVAILABLE", "the model attempted a tool call; it has no tools")
        return ProviderCompletion(text=msg.get("content") or "", finish=finish, model=served or self.model,
                                  usage=dict(d.get("usage") or {}))

    def capabilities(self) -> dict:
        return dict(schema="json_schema_2020_12 (inlined)", snapshot=self.model, retention="self-hosted",
                    region="self-hosted", max_context=None)

    def close(self):
        self._client.close()
