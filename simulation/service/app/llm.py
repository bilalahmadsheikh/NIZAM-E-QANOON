from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

import httpx
from pydantic import BaseModel, ValidationError

from .models import AgentReplyData, ConsistencyCheckData, RecordSupportCheckData, RubricItem, ScoreItem, ScorecardData, StateReplyData, WitnessReplyData


class LLMUnavailable(RuntimeError):
    """The requested model response could not be obtained or validated."""


@dataclass(frozen=True)
class LLMResult:
    data: BaseModel
    model: str
    digest: str


class LLMClient(ABC):
    mode: str
    provider: str

    @abstractmethod
    async def ready(self) -> tuple[bool, str | None, str]: ...

    @abstractmethod
    async def generate(self, system: str, payload: dict[str, Any], schema: type[BaseModel]) -> LLMResult: ...


class OllamaClient(LLMClient):
    mode = "live"
    provider = "ollama"

    def __init__(self, base_url: str, model: str, timeout: float, expected_digest: str | None = None) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self.expected_digest = expected_digest

    async def ready(self) -> tuple[bool, str | None, str]:
        try:
            async with httpx.AsyncClient(timeout=3) as client:
                response = await client.get(f"{self.base_url}/api/tags")
                response.raise_for_status()
            models = response.json().get("models", [])
            selected = next((item for item in models if item.get("name") == self.model), None)
            if not selected:
                return False, None, f"Ollama is running but model {self.model!r} is not installed"
            digest = selected.get("digest")
            if self.expected_digest and digest != self.expected_digest:
                return False, digest, "installed model digest does not match the frozen configuration"
            return True, digest, "Ollama and selected model are ready"
        except (httpx.HTTPError, ValueError) as exc:
            return False, None, f"Ollama is unavailable: {exc}"

    async def generate(self, system: str, payload: dict[str, Any], schema: type[BaseModel]) -> LLMResult:
        ready, digest, detail = await self.ready()
        if not ready or not digest:
            raise LLMUnavailable(detail)
        body = {
            "model": self.model,
            "stream": False,
            "think": False,
            "format": schema.model_json_schema(),
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
            ],
            "options": payload["generation"],
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(f"{self.base_url}/api/chat", json=body)
                response.raise_for_status()
            content = response.json()["message"]["content"]
            return LLMResult(schema.model_validate_json(content), self.model, digest)
        except (httpx.HTTPError, KeyError, ValueError, ValidationError) as exc:
            raise LLMUnavailable(f"Ollama response failed validation: {type(exc).__name__}: {exc}") from exc


class LocalOnlyGuard(LLMClient):
    """Stands in for a cloud client on a case that holds a real client's facts: every model call is refused, so nothing
    from the case leaves this machine. The deterministic parts of the case diary (register coverage, packet limits, record
    reasons) still work; judge and State-counsel turns need the local model (NQ_LLM_MODE=ollama)."""
    mode = "live"
    REASON = "This practice case holds a real client's facts, so it runs only on the local model; restart the service with NQ_LLM_MODE=ollama."

    def __init__(self, wrapped: LLMClient) -> None:
        self.provider = wrapped.provider; self.model = getattr(wrapped, "model", "cloud")

    async def ready(self) -> tuple[bool, str | None, str]:
        return False, None, self.REASON

    async def generate(self, system: str, payload: dict[str, Any], schema: type[BaseModel]) -> LLMResult:
        raise LLMUnavailable(self.REASON)


class ScriptedClient(LLMClient):
    mode = "scripted"
    provider = "scripted"
    banner = "SCRIPTED DEMONSTRATION — NOT LIVE AI"

    async def ready(self) -> tuple[bool, str | None, str]:
        return True, "scripted-demo", self.banner

    @staticmethod
    def _judge_text(payload: dict[str, Any]) -> str:
        """Make the deterministic judge explain the packet issue it is testing."""
        words = lambda text: set(re.findall(r"[a-z]{4,}", text.casefold()))
        submission = words(payload.get("latest_student_submission", ""))
        issues = payload.get("issues", [])
        issue = max(issues, key=lambda item: len(submission & words(
            " ".join([item.get("question", ""), *item.get("evidentiary_limits", [])])
        )), default={})
        question = issue.get("question", "the material issue before the Court")
        limit = (issue.get("evidentiary_limits") or [question])[0]
        authorities = payload.get("allowed_authorities", [])
        marker = f" [{authorities[0]['id']}]" if authorities else ""
        if payload.get("round") == "closing_order":
            return (f"Counsel, closing submissions are complete. The Court will decide whether {question.casefold()} "
                    f"on the fixed record, including this stated limit: {limit} The burden remains with the State.{marker}")
        return (f"Counsel, identify how your submission bears on this issue: {question} The fixed packet records this limit: {limit} "
                f"Explain precisely how that fact leaves the State unable to prove the issue beyond reasonable doubt.{marker}")

    async def generate(self, system: str, payload: dict[str, Any], schema: type[BaseModel]) -> LLMResult:
        del system
        if schema is ScorecardData:
            student_turns = [turn["text"] for turn in payload["transcript"] if turn["speaker"] == "student"]
            quote = student_turns[-1] if student_turns else "No student submission was recorded."
            data = ScorecardData(items=[ScoreItem(
                transcript_quote=quote,
                issue="Connect each submission to a decisive appellate issue.",
                explanation="The court must test the claimed evidentiary link against the fixed record and standing burden.",
                reference_id="SC-NAVEED-2021",
                improvement="Name the missing link, quote the relevant record fact, and state the precise appellate relief requested.",
            )], rubric=[RubricItem(criterion="clarity", score=3, explanation="The submission states a position but should identify its decisive issue sooner.", next_step="Lead with the issue and relief."),
                        RubricItem(criterion="authorities", score=3, explanation="The packet authority is available but should be applied expressly.", next_step="State the authority proposition and connect it to one record fact."),
                        RubricItem(criterion="rebuttal", score=3, explanation="A response should meet the opposing link directly.", next_step="Name the opposing point before answering it."),
                        RubricItem(criterion="courtroom_manner", score=4, explanation="The practice submission is professional and concise.", next_step="Use a respectful transition before replying to the bench."),
                        RubricItem(criterion="structure", score=3, explanation="The submission needs a clearer issue-rule-application-relief sequence.", next_step="Close each point with the order sought.")])
        elif schema is StateReplyData:
            allowed = [item["id"] for item in payload.get("allowed_state_arguments", [])]
            chosen = "cumulative_subject_to_links" if "cumulative_subject_to_links" in allowed else allowed[0]
            data = StateReplyData(speaker="state_counsel", argument_id=chosen)
        elif schema.__name__ == "CaseStateReplyData":
            # User-built case: the case's own State argument whose when_to_use shares most words with the submission.
            words = lambda text: set(re.findall(r"[a-z]{4,}", text.casefold()))
            submission = words(payload.get("latest_student_submission", ""))
            chosen = max(payload["allowed_state_arguments"], key=lambda item: len(words(item["when_to_use"]) & submission))
            data = schema.model_validate({"speaker": "state_counsel", "argument_id": chosen["id"]})
        elif schema.__name__ == "ReasonsData":
            # Deterministic demo reasons: each finding restated from its recorded basis.
            data = schema.model_validate({"paragraphs": [
                {"issue_id": finding["issue_id"],
                 "text": " ".join([f"({item['id']})" for item in finding["basis_arguments"]]
                                  + [finding["recorded_reason"] or "No supported submission moved this issue during the hearing."])}
                for finding in payload["findings"]]})
        elif schema.__name__ == "IssueJudgement":
            # Deterministic demo assessment: a supported appellant argument shows a gap; the State never proves past the limits.
            issue, arguments = payload["issue"], payload["arguments"]
            appellant = bool(arguments) and arguments[0]["side"] == "appellant"
            limit = (issue["evidentiary_limits"] or [issue["question"]])[0]
            data = schema.model_validate({"answer": appellant, "argument_ids": [item["id"] for item in arguments],
                                          "reason": f"On the fixed record: {limit}" if appellant else "The record's limits remain."})
        elif schema.__name__ == "RegisterExtractionData":
            # Deterministic demo indexing: the first substantive sentence, filed under the issue sharing most words.
            words = lambda text: set(re.findall(r"[a-z]{4,}", text.casefold()))
            first = next((item for item in payload["sentences"] if len(item["text"]) >= 40), None)
            arguments = []
            if first:
                issue = max(payload["issues"], key=lambda item: len(words(item["question"]) & words(first["text"])))
                arguments.append({"sentences": [first["n"]], "issue_id": issue["id"], "responds_to": []})
            data = schema.model_validate({"arguments": arguments})
        elif schema.__name__ == "EnglishRendering":
            # The demo cannot translate: it returns the Urdu unchanged, which bilingual.render_english drops (not English).
            data = schema.model_validate({"sentences": [item["text"] for item in payload["sentences"]]})
        elif schema.__name__ == "UrduRendering":
            # Likewise: the English comes back unchanged, fails the Urdu check, and the bench's English reply stands.
            data = schema.model_validate({"text": payload["text"]})
        elif schema is WitnessReplyData:
            # The demo witness says her matched facts as written (D-412): a planned question's drawn facts in full, a free
            # question's best match, the fact she has not yet given first. Nothing matched: she does not know.
            facts = {item["id"]: item["text"] for item in payload["witness_account"]}
            best = payload["best_match"] if payload.get("drawn") else payload["best_match"][:1]
            if best:
                data = WitnessReplyData(answer=" ".join(facts[fact_id] for fact_id in best), answerable=True, record_refs=best)
            else:
                data = WitnessReplyData(answer="I don't know.", answerable=False, record_refs=["case.scope"])
        elif schema.__name__ == "ClosingAnglesData":
            # The demo bench reads a closing by cue words (D-412); live, the model reads it sentence by sentence.
            from .case_rules import DEFAULT_CASE, rules_for
            from .trial_judgment import cue_angles
            rules = rules_for(payload.get("case_id", DEFAULT_CASE))
            offered = {item["id"] for item in payload["angles"]}
            found = cue_angles([item["text"] for item in payload["sentences"]], {key: rule for key, rule in (rules.angles | rules.state_angles).items() if key in offered})
            data = schema.model_validate({"angles": [{"angle": angle, "sentences": numbers} for angle, numbers in found.items()]})
        elif schema.__name__ in {"StateObjectionData", "ChiefObjectionData"}:
            # Deterministic demo prosecutor: objects only to the plain forms of the three grounds a cross question can bear.
            question = payload["question"].casefold()
            ground = ("HEARSAY" if re.search(r"\b(told you|tell you|said to you|did (?:he|she|they|anyone|someone) (?:say|tell)|heard from)\b", question)
                      else "SPECULATION" if re.search(r"\b(why do you think|do you think|guess|imagine)\b", question)
                      else "ARGUMENTATIVE" if re.search(r"\b(liar|lying|ashamed)\b", question)
                      else "LEADING" if schema.__name__ == "ChiefObjectionData" and re.search(r"(n't (?:it|he|she|they|you|there)|\bright|\bcorrect|is that so)\s*\?$", question) else "NONE")
            line = {"LEADING": "Objection, my Lord; counsel is leading the witness.", "HEARSAY": "Objection, my Lord; counsel is asking for hearsay.", "SPECULATION": "Objection, my Lord; that calls for speculation.",
                    "ARGUMENTATIVE": "Objection, my Lord; counsel is badgering the witness."}.get(ground, "")
            data = schema.model_validate({"objects": ground != "NONE", "ground": ground, "line": line})
        elif schema.__name__ == "ObjectionRulingData":
            ground = payload["objection"]["ground"]
            article = {"LEADING": "QSO-137", "HEARSAY": "QSO-71", "SPECULATION": "QSO-71", "IRRELEVANT": "QSO-133", "ARGUMENTATIVE": "QSO-148"}[ground]
            data = schema.model_validate({"sustained": True, "ruling": "Sustained. Put your question another way, counsel.",
                                          "reason": f"The question falls under the ground taken, so the witness will not answer it [{article}].",
                                          "authority_ids": [article]})
        elif schema.__name__ == "StrategyData":
            # The demo adviser says back the two strongest points it was given, each beside a law it was given.
            points = payload["points_for"][:2] or ["Nothing helpful is on the record yet, so the next question matters most."]
            data = schema.model_validate({"steps": [{"text": point, "law_ids": [payload["laws"][number % len(payload["laws"])]["id"]]} for number, point in enumerate(points)]})
        elif schema is ConsistencyCheckData:
            # Scripted mode is a deterministic demo, not a live consistency check - never flags.
            data = ConsistencyCheckData(contradicts=False, explanation="")
        elif schema is RecordSupportCheckData:
            # The scripted witness answer is authored from the fixed record.
            data = RecordSupportCheckData(supported=True, explanation="")
        else:
            actor = "state_counsel" if payload["prompt_version"] == "state_v1" else "judge"
            if actor == "state_counsel":
                text = "The State relies on the circumstances cumulatively, but accepts that motive and opportunity cannot replace a missing link in identification. Address why the recovery and CDR do not corroborate one another. [SC-NAVEED-2021]"
            else:
                text = self._judge_text(payload)
            data = AgentReplyData(speaker=actor, text=text)
        return LLMResult(data=data, model="scripted-demo", digest="scripted-demo")


def _google_schema(value: Any) -> Any:
    if isinstance(value, list):
        return [_google_schema(item) for item in value]
    if not isinstance(value, dict):
        return value
    allowed = {
        "$defs", "$ref", "type", "format", "title", "description", "enum", "items",
        "minItems", "maxItems", "minLength", "maxLength", "minimum", "maximum", "anyOf",
        "oneOf", "properties", "additionalProperties", "required",
    }
    cleaned: dict[str, Any] = {}
    for key, item in value.items():
        if key not in allowed:
            continue
        if key in {"properties", "$defs"}:
            cleaned[key] = {name: _google_schema(schema) for name, schema in item.items()}
        else:
            cleaned[key] = _google_schema(item)
    if "const" in value:
        cleaned["enum"] = [value["const"]]
    return cleaned


class GoogleClient(LLMClient):
    mode = "live"
    provider = "google"

    def __init__(self, api_key: str, model: str, timeout: float) -> None:
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        self.base_url = "https://generativelanguage.googleapis.com/v1beta"

    @property
    def _headers(self) -> dict[str, str]:
        return {"x-goog-api-key": self.api_key, "Content-Type": "application/json"}

    async def ready(self) -> tuple[bool, str | None, str]:
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                response = await client.get(f"{self.base_url}/models/{self.model}", headers=self._headers)
                response.raise_for_status()
            version = response.json().get("version", self.model)
            return True, f"google:{version}", "Google AI Studio model is ready"
        except (httpx.HTTPError, ValueError) as exc:
            return False, None, f"Google AI Studio is unavailable: {type(exc).__name__}: {exc}"

    async def generate(self, system: str, payload: dict[str, Any], schema: type[BaseModel]) -> LLMResult:
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": json.dumps(payload, ensure_ascii=False)}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "responseJsonSchema": _google_schema(schema.model_json_schema()),
                "maxOutputTokens": payload["generation"]["num_predict"],
                "thinkingConfig": {"thinkingLevel": "minimal"},
            },
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    f"{self.base_url}/models/{self.model}:generateContent",
                    headers=self._headers,
                    json=body,
                )
                response.raise_for_status()
            result = response.json()
            text = result["candidates"][0]["content"]["parts"][0]["text"]
            version = response.headers.get("x-goog-model-version", self.model)
            return LLMResult(schema.model_validate_json(text), self.model, f"google:{version}")
        except (httpx.HTTPError, KeyError, IndexError, ValueError, ValidationError) as exc:
            raise LLMUnavailable(f"Google response failed validation: {type(exc).__name__}: {exc}") from exc


class KaggleTunnelClient(LLMClient):
    """Talk to the short-lived, token-protected Qwen server started in a Kaggle GPU notebook.

    This is deliberately an inference transport only.  Packet validation, citations, and all
    courtroom endpoints remain in the local FastAPI service, so a tunnel cannot bypass them.
    """

    mode = "live"
    provider = "kaggle"

    def __init__(self, base_url: str, token: str, model: str, timeout: float, host: str = "kaggle") -> None:
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.model = model
        self.timeout = timeout
        self.host = host                           # D-419: "kaggle" or "modal", for what the reader is told

    @property
    def _where(self) -> str:
        return "Modal" if self.host == "modal" else "Kaggle"

    @property
    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"}

    async def ready(self) -> tuple[bool, str | None, str]:
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                response = await client.get(f"{self.base_url}/ready", headers=self._headers)
                response.raise_for_status()
            body = response.json()
            if not body.get("ready"):
                return False, body.get("digest"), body.get("detail", f"{self._where} model is not ready")
            return True, body.get("digest"), body.get("detail", f"{self._where} GPU model is ready")
        except (httpx.HTTPError, ValueError) as exc:
            return False, None, f"{self._where} live session is unavailable: {type(exc).__name__}: {exc}"

    async def generate(self, system: str, payload: dict[str, Any], schema: type[BaseModel], adapter: str | None = None) -> LLMResult:
        """adapter: "court" turns on the courtroom adapter for this request (D-401); the session refuses it (409) when it
        does not hold it, which fails the turn rather than answering from the base model under the adapter's name"""
        body = {"system": system, "payload": payload, "schema": schema.model_json_schema()}
        if adapter:
            body["adapter"] = adapter
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    f"{self.base_url}/v1/generate",
                    headers=self._headers,
                    json=body,
                )
                response.raise_for_status()
            body = response.json()
            return LLMResult(schema.model_validate_json(body["content"]), body["model"], body["digest"])
        except (httpx.HTTPError, KeyError, ValueError, ValidationError) as exc:
            raise LLMUnavailable(f"{self._where} response failed validation: {type(exc).__name__}: {exc}") from exc
