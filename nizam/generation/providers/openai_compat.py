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
  * no tools, no functions, no network for the model: the request carries messages and the schema only (docs/05 §4.1);
  * a fine-tuned writer is the base model plus a LoRA adapter the server holds unapplied (llama-server --lora FILE
    --lora-init-without-apply, D-346). The adapter is PINNED like the model: the server must list exactly that file
    (GET /lora-adapters, checked with the model), every request turns it on by its id at the given scale, and the
    model this provider reports (and so the INV-3 record) is `<model>+<file>@<sha256[:16]>`. A request without the
    adapter is the base model: the same server answers the courtroom unchanged.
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


SERVER_SAID_CHARS = 200


def server_said(r: httpx.Response) -> str:
    """the server's own error message, short, for the failure's detail and so the INV-3 record (D-393): a 500 recorded
    as only "HTTP 500" could not be explained once the session was gone. llama-server answers {"error": {"message"}},
    the Kaggle proxy (serve_qwen4.py) {"detail"}; anything else is its first characters. Whitespace collapsed, capped;
    nothing is shown to the reader, who is told only that the models are down (D-364)."""
    try:
        d = r.json()
        msg = (d.get("error") or {}).get("message") if isinstance(d.get("error"), dict) else d.get("error")
        msg = msg or d.get("detail")
        msg = msg if isinstance(msg, str) else (str(msg) if msg else "")
    except (ValueError, AttributeError):
        msg = r.text if isinstance(r.text, str) else ""
    msg = " ".join(msg.split())[:SERVER_SAID_CHARS]
    return f" ({msg})" if msg else ""


class OpenAICompatProvider:
    # request fields that would hand the model a tool or change what it answers to: never accepted as extra settings
    FORBIDDEN_EXTRA = frozenset({"tools", "tool_choice", "functions", "function_call", "messages", "model",
                                 "response_format", "stream", "lora"})

    def __init__(self, base_url: str, model: str, api_key: str | None = None, timeout_s: float = 60.0,
                 transport: httpx.BaseTransport | None = None, extra_body: dict | None = None,
                 adapter: dict | None = None):
        """extra_body: fixed per deployment, sent with every request. The writer's thinking is turned off with
        {"chat_template_kwargs": {"enable_thinking": False}} (D-199: thinking off; the writer is Qwen4-35B-A3B
        since D-278, whose served Jinja template reads the same switch, measured in qwen4p8).
        adapter: {"file", "sha256", "scale" (default 1.0)} -- the fine-tuned writer's LoRA as the server holds it
        (D-346); None is the base model."""
        if not model:
            raise ValueError("the generator's model id is pinned (docs/05 §5): give the exact served id")
        bad = set(extra_body or {}) & self.FORBIDDEN_EXTRA
        if bad:
            raise ValueError(f"extra_body may not set {sorted(bad)}: the model holds no tools (docs/05 §4.1)")
        if adapter is not None:
            sha = str(adapter.get("sha256") or "")
            if not adapter.get("file") or len(sha) != 64 or any(c not in "0123456789abcdef" for c in sha):
                raise ValueError("an adapter is pinned by its file name and full sha256 (D-346)")
            adapter = dict(file=str(adapter["file"]), sha256=sha, scale=float(adapter.get("scale", 1.0)))
        self.adapter = adapter
        self.extra_body = dict(extra_body or {})
        self.base_url = base_url.rstrip("/")
        self.model = model
        # what this provider answers as, recorded with every reply (INV-3): the base model, or the base and its adapter
        self.snapshot = model if adapter is None else f"{model}+{adapter['file']}@{adapter['sha256'][:16]}"
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self._client = httpx.Client(base_url=self.base_url, headers=headers, timeout=timeout_s, transport=transport)
        self._served: bool | None = None
        self._adapter_id: int | None = None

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
        if self.adapter is not None:
            try:
                r = self._client.get("/lora-adapters")
                r.raise_for_status()
                held = [(a.get("id"), str(a.get("path") or "").replace("\\", "/").rsplit("/", 1)[-1]) for a in r.json()]
            except (httpx.HTTPError, ValueError, AttributeError, TypeError) as e:
                return ProviderFailure("PROVIDER_UNAVAILABLE", f"adapter list unreadable: {type(e).__name__}")
            match = [i for i, name in held if name == self.adapter["file"] and isinstance(i, int)]
            if len(match) != 1:
                return ProviderFailure("MODEL_NOT_PINNED",
                                       f"the server holds adapters {[n for _, n in held]}, not {self.adapter['file']!r}")
            self._adapter_id = match[0]
        self._served = True
        return None

    def complete(self, req: ProviderRequest) -> ProviderCompletion | ProviderFailure:
        if req.model_snapshot and req.model_snapshot not in (self.model, self.snapshot):
            return ProviderFailure("MODEL_NOT_PINNED", f"asked for {req.model_snapshot!r}, pinned {self.snapshot!r}")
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
        if self.adapter is not None:
            body["lora"] = [{"id": self._adapter_id, "scale": self.adapter["scale"]}]
        try:
            r = self._client.post("/v1/chat/completions", json=body, timeout=req.deadline_s)
        except httpx.TimeoutException:
            return ProviderFailure("TIMEOUT", f"no reply in {req.deadline_s} s")
        except httpx.HTTPError as e:
            return ProviderFailure("PROVIDER_UNAVAILABLE", f"transport: {type(e).__name__}")
        if r.status_code >= 500 or r.status_code == 429:
            return ProviderFailure("PROVIDER_UNAVAILABLE", f"HTTP {r.status_code}{server_said(r)}")
        if r.status_code >= 400:
            return ProviderFailure("PROVIDER_UNAVAILABLE",
                                   f"HTTP {r.status_code}: the request was refused{server_said(r)}")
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
        return ProviderCompletion(text=msg.get("content") or "", finish=finish,
                                  model=self.snapshot if self.adapter is not None else (served or self.model),
                                  usage=_usage(d))

    def capabilities(self) -> dict:
        return dict(schema="json_schema_2020_12 (inlined)", snapshot=self.snapshot, retention="self-hosted",
                    region="self-hosted", max_context=None)

    def close(self):
        self._client.close()


def _usage(d: dict) -> dict:
    """the reply's token counts, and (D-366) the server's own timings when it reports them (llama.cpp: prompt_n,
    prompt_ms, predicted_n, predicted_ms, cache_n), so the INV-3 record says how long reading and writing took"""
    u = dict(d.get("usage") or {})
    tm = d.get("timings")
    if isinstance(tm, dict):
        u["timings"] = {k: tm[k] for k in ("prompt_n", "prompt_ms", "predicted_n", "predicted_ms", "cache_n")
                        if isinstance(tm.get(k), (int, float))}
    return u
