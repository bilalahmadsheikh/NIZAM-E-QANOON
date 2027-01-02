from __future__ import annotations

import json
import os
import queue
import secrets
import threading
from contextlib import asynccontextmanager
from time import perf_counter
from pathlib import Path
from typing import Any
from uuid import uuid4

import base64
import binascii

import yaml
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse

from .config import Settings
from .llm import GoogleClient, KaggleTunnelClient, LLMClient, LLMUnavailable, LocalOnlyGuard, OllamaClient, ScriptedClient
from pydantic import BaseModel

from .models import AgentReply, AgentReplyData, Authority, CounselRequest, CounselResponse, LegalVerifierData, Readiness, RubricItem, Scorecard, ScorecardData, ScoreItem, SessionRequest, StateReplyData
from .monitoring import ExecutionMonitor
from .packet import CasePacket, PacketError
from .case_rag import CaseRag
from .case_rules import rules_for, trial_cases
from .counsel import CounselContext, arespond
from .law_library import NOT_IN_CORPUS, LawLibraryRag, LawLibraryUnavailable, quote_statute
from .translate import nllb_translator
from .bilingual import translate_reply
from .cases import CaseBuildError, CaseEngine, CaseForm, CaseLibrary, CaseNotFound, load_catalogue
from .diary import DiaryStore, create_diary_router
from .drafting import DraftRequest, UnreadableFile, draft_case
from .issues import IssueAssessor
from .register import ArgumentRegister
from .verdict import DecisionRules, VerdictWriter
from .limits import COURT, Limits
from .objections import ExaminationPlan, load_articles
from .owners import Owners
from .trial import TrialStore, TrialStores, create_trial_router
from .voice import LocalVoiceService, create_voice_router


SCRIPTED_BANNER = "SCRIPTED DEMONSTRATION — NOT LIVE AI"


def _load_generation(settings: Settings, prompt_version: str) -> dict[str, Any]:
    config_name = "judge_v1" if prompt_version == "state_v1" else prompt_version
    config = yaml.safe_load((settings.config_dir / f"{config_name}.yaml").read_text(encoding="utf-8"))
    return {
        "temperature": config["temperature"],
        "seed": config["seed"],
        "num_predict": config["token_limit"],
    }


def scorecard_token_budget() -> int:
    """D-419: the scorecard's output budget, read from its own schema: every text field at its longest, at three
    characters a token, plus 1,024 for keys, numbers and punctuation. The bench's 700 (judge_v1) cut a scorecard off
    mid-string on 24 Dec (D-418 F3), and a cut reply only fails validation; the writer stops when the JSON closes."""
    def longest(model: type[BaseModel]) -> int:
        total = 0
        for field in model.model_fields.values():
            total += max((getattr(m, "max_length", 0) or 0) for m in field.metadata) if field.metadata else 0
        return total
    items = ScorecardData.model_fields["items"]
    rubric = ScorecardData.model_fields["rubric"]
    count = lambda f: max(getattr(m, "max_length", 0) or 0 for m in f.metadata)
    chars = count(items) * longest(ScoreItem) + count(rubric) * longest(RubricItem)
    return -(-chars // 3) + 1024


def court_adapter_for(active: LLMClient, body: SessionRequest) -> dict[str, str]:
    """D-401: {"adapter": "court"} for a case-diary bench turn on the Kaggle model when NQ_COURT_ADAPTER=on; else {}.
    The frozen study (no case memory), State counsel, the checks, the verdict and every other call stay on the base."""
    on = os.getenv("NQ_COURT_ADAPTER", "off").lower() == "on"
    if on and isinstance(active, KaggleTunnelClient) and body.prompt_version == "judge_v1" and body.case_memory is not None:
        return {"adapter": "court"}
    return {}


def masked_memory(packet: CasePacket, memory: dict[str, Any]) -> dict[str, Any]:
    """The case memory as the bench reads it: argument claims and concession quotes are counsel's own words, so an
    outside authority in them is masked as in the transcript (D-406)."""
    masked = dict(memory)
    for key, field in (("arguments", "claim"), ("concessions", "quote")):
        if key in memory:
            masked[key] = [{**item, field: packet.mask_outside_authorities(item[field])[0]} if field in item else item for item in memory[key]]
    return masked


def _prompt_payload(
    packet: CasePacket,
    body: SessionRequest,
    settings: Settings,
    prompt_name: str | None = None,
) -> tuple[str, dict[str, Any]]:
    prompt = (settings.prompt_dir / f"{prompt_name or body.prompt_version}.txt").read_text(encoding="utf-8")
    context = packet.context_for_round(body.round)
    is_state_counsel = body.prompt_version == "state_v1"
    actor = "State counsel" if is_state_counsel else "the appellate judge"
    model_transcript: list[dict[str, str]] = []
    unsupported_authority_claim_present = False
    diary = body.case_memory is not None
    for turn in body.transcript:
        text = turn.text
        if turn.speaker == "student":
            text, found = packet.sanitize_student_text(text)
            unsupported_authority_claim_present |= found
        if diary and turn.speaker != "state_counsel":
            # D-406: a case-diary bench never reads an outside statute's name or number (student turns, and a judge
            # recap that quotes them); State counsel speaks packet text only. The frozen study is unchanged.
            text, found = packet.mask_outside_authorities(text)
            unsupported_authority_claim_present |= found and turn.speaker == "student"
        model_transcript.append({"speaker": turn.speaker, "text": text})
    latest_student = next((turn["text"] for turn in reversed(model_transcript) if turn["speaker"] == "student"), "")
    payload = {
        "case_id": body.case_id,
        "user_side": body.user_side,
        "round": body.round,
        "record_excerpt": context["record_excerpt"],
        "issues": context["issues"],
        "standing_burden": context["standing_burden"],
        "issue_burdens": context["issue_burdens"],
        "allowed_authorities": context["authorities"],
        "transcript": model_transcript,
        "latest_student_submission": latest_student,
        "unsupported_authority_claim_present": unsupported_authority_claim_present,
        "prompt_version": body.prompt_version,
        "packet_version": packet.version,
        "generation": _load_generation(settings, body.prompt_version),
        "mandatory_action": (
            (
                "Select exactly one allowed_state_arguments ID that answers the latest student submission. "
                "Return only speaker and argument_id; do not generate response prose."
                if is_state_counsel
                else "Respond now as the appellate judge. Begin text with 'Counsel,'. State whether the latest "
                "submission is supported, unsupported, or only partly supported; give a reason tied to a named "
                "record fact, issue, or standing burden; and end with one focused appellate question."
            )
            + " The response text must not equal, repeat, or merely paraphrase latest_student_submission."
        ),
    }
    if body.case_memory is not None:
        payload["case_memory"] = masked_memory(packet, body.case_memory)
        payload["mandatory_action"] += (" Use case_memory: engage with arguments still marked unanswered and never contradict a "
                                        "recorded concession; refer to arguments by their claim, not by id.")
        if "issues" in body.case_memory:
            has_open_issue = any(issue.get("status") == "open" for issue in body.case_memory["issues"])
            payload["mandatory_action"] += (
                " Do not repeat a question listed in open_bench_questions; aim your closing question at the "
                "most important issue whose status is still open."
                if has_open_issue else
                " Every material issue already has a recorded status. Do not end with a question; give a concise "
                "judicial direction that accurately states what remains for the final decision. Treat each recorded "
                "status as settled for this exchange; never describe it as unresolved or ask the parties to relitigate it."
            )
        if is_state_counsel:
            payload["mandatory_action"] += (" Prefer an unused State argument when it directly answers the latest "
                                            "submission; do not repeat an earlier State argument unless it is the only packet answer.")
    if is_state_counsel:
        # The State reply is rendered verbatim from the packet. Excluding already spoken entries until the
        # repertoire is exhausted makes a five-round exchange varied without ever asking the model to invent law.
        rendered = {argument_id: packet.render_state_reply(argument_id)[0] for argument_id in packet.state_arguments}
        previously_used = {argument_id for argument_id, text in rendered.items()
                           if any(turn.speaker == "state_counsel" and turn.text == text for turn in body.transcript)}
        choices = [item for item in packet.state_arguments.values() if item["id"] not in previously_used]
        if not choices: choices = list(packet.state_arguments.values())
        payload["allowed_state_arguments"] = [
            {"id": item["id"], "when_to_use": item["when_to_use"]}
            for item in choices
        ]
        payload = {
            key: payload[key]
            for key in (
                "case_id",
                "user_side",
                "round",
                "latest_student_submission",
                "unsupported_authority_claim_present",
                "prompt_version",
                "packet_version",
                "generation",
                "mandatory_action",
                "allowed_state_arguments",
                "case_memory",
            )
            if key in payload
        }
    return prompt, payload


def create_app(settings: Settings | None = None, llm_client: LLMClient | None = None) -> FastAPI:
    settings = settings or Settings()
    monitor = ExecutionMonitor(settings.monitor_dir, settings.monitor_enabled, settings.monitor_include_voice_text, settings.monitor_hmac_key)
    packet = CasePacket.load(settings.packet_dir)
    monitor.record("packet.loaded", case_id=packet.case_id, version=packet.version, issue_ids=sorted(packet.issues), authority_ids=sorted(packet.authorities), state_argument_ids=sorted(packet.state_arguments))
    frozen_digests = {
        yaml.safe_load((settings.config_dir / f"{version}.yaml").read_text(encoding="utf-8"))["model_digest"]
        for version in ("judge_v0", "judge_v1")
    }
    if len(frozen_digests) != 1:
        raise ValueError("judge_v0 and judge_v1 must use the same frozen model digest")
    expected_digest = frozen_digests.pop()
    if llm_client is not None:
        client = llm_client
    elif settings.llm_mode == "scripted":
        client = ScriptedClient()
    elif settings.llm_mode == "google":
        client = GoogleClient(settings.google_api_key, settings.google_model, settings.request_timeout_seconds)
    elif settings.llm_mode == "kaggle_tunnel":
        client = KaggleTunnelClient(settings.kaggle_tunnel_url, settings.kaggle_tunnel_token, settings.kaggle_model, settings.request_timeout_seconds, settings.tunnel_host)
    else:
        client = OllamaClient(settings.ollama_url, settings.model, settings.request_timeout_seconds, expected_digest)

    law_library, trials = LawLibraryRag(settings.law_library_url, 30), {}
    for case_id in trial_cases():   # every case with a trial written for it (D-466); the built-in one comes first
        rules = rules_for(case_id)
        folder = settings.packet_dir if case_id == packet.case_id else rules.folder
        plan = ExaminationPlan.load(folder, load_articles(settings.evidence_articles, rules.law_files), rules.record_refs)
        trials[case_id] = TrialStore(settings.trial_runtime_dir, client, monitor, plan, library=law_library, case_id=case_id)
    trial_stores = TrialStores(trials)
    trial_store = trial_stores.first
    voice_service = LocalVoiceService(settings, trial_store.tongue)
    fixed = {(case_id, language): [(part, trial_store.tongue.shown(text, language)) for part, text in store.fixed_lines()]
             for case_id, store in trials.items() for language in ("mixed", "en", "ur")}
    in_every_language = list(dict.fromkeys(line for lines in fixed.values() for line in lines))
    voice_service.keep(in_every_language)   # D-415: only the case file's own lines are ever kept as audio

    to_make: queue.SimpleQueue[tuple[str, str] | None] = queue.SimpleQueue()   # the cases players have opened, each in its language

    def warm_voice() -> None:
        """Every case's lines where a GPU speaks them; otherwise a case's own when a player opens it. This machine once spent
        two hours of its processor and a gigabyte and a half on a case nobody had opened (D-475)."""
        monitor.record("voice.warm.started")
        monitor.record("voice.warm.completed", **voice_service.warm(in_every_language, far_only=True))
        made: set[tuple[str, str]] = set()
        while (opened := to_make.get()) is not None:
            if opened in fixed and opened not in made:
                made.add(opened)
                monitor.record("voice.case.completed", case_id=opened[0], language=opened[1], **voice_service.warm(fixed[opened]))

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        if settings.voice_enabled and settings.voice_warm_on_start:
            trial_stores.opened = lambda case_id, language: to_make.put((case_id, language))
            threading.Thread(target=warm_voice, name="voice-warm", daemon=True).start()
        application.state.packet = packet
        application.state.llm_client = client
        application.state.monitor = monitor
        monitor.record("service.ready", provider=client.provider, mode=client.mode, packet_version=packet.version)
        yield
        to_make.put(None)
        voice_service.live.close()
        monitor.record("service.stopped")

    application = FastAPI(
        title="Nomosphere (Nizam-e-Qanoon)",
        version="1.0.0",
        lifespan=lifespan,
    )
    application.add_middleware(Owners)   # D-467: whose hearing it is
    if os.getenv("NQ_LIMITS", "on").lower() != "off":
        application.add_middleware(Limits, rules=COURT, proxies=os.getenv("NQ_TRUSTED_PROXIES", ""), scale=float(os.getenv("NQ_LIMITS_SCALE", "1")), plain=True)
    application.include_router(create_voice_router(voice_service, monitor))
    application.include_router(create_trial_router(trial_stores, monitor))
    application.state.trial_store = trial_store
    application.state.trial_stores = trial_stores

    @application.exception_handler(RequestValidationError)
    async def refused(request: Request, exc: RequestValidationError):
        # Where and why, never what was typed: a case somebody wrote is theirs (docs/07 §8, D-494).
        return JSONResponse(status_code=422, content={"detail": [{key: error[key] for key in ("type", "loc", "msg")} for error in exc.errors()]})

    @application.middleware("http")
    async def monitor_http(request: Request, call_next):
        started = perf_counter()
        request_id = uuid4().hex
        with monitor.request(request_id):
            monitor.record("http.started", method=request.method, path=request.url.path, request_bytes=request.headers.get("content-length"))
            try:
                response = await call_next(request)
            except Exception as exc:
                monitor.record("http.failed", method=request.method, path=request.url.path, error=f"{type(exc).__name__}: {exc}", elapsed_seconds=round(perf_counter() - started, 3))
                raise
            monitor.record("http.completed", method=request.method, path=request.url.path, status_code=response.status_code, request_bytes=request.headers.get("content-length"), elapsed_seconds=round(perf_counter() - started, 3))
            return response

    @application.get("/health")
    async def health() -> dict[str, str]:
        monitor.record("health.checked")
        return {"status": "ok"}

    @application.get("/ready", response_model=Readiness)
    async def ready(request: Request) -> Readiness:
        active: LLMClient = request.app.state.llm_client
        is_ready, digest, detail = await active.ready()
        model = active.model if isinstance(active, (OllamaClient, GoogleClient, KaggleTunnelClient)) else "scripted-demo"
        monitor.record("readiness.checked", ready=is_ready, provider=active.provider, mode=active.mode, model=model, model_digest=digest, detail=detail)
        return Readiness(ready=is_ready, mode=active.mode, model=model, model_digest=digest, provider=active.provider, detail=detail,
                         host=getattr(active, "host", None))

    @application.get("/cases/ahmed_appeal")
    async def case_summary() -> dict[str, Any]:
        monitor.record("case.summary.read", case_id=packet.case_id, packet_version=packet.version, issue_count=len(packet.issues), authority_count=len(packet.authorities), reviewer_approved=packet.reviewer_approved(settings.packet_dir))
        return {
            "case_id": packet.case_id,
            "packet_version": packet.version,
            "overview": packet.overview,
            "record": packet.record,
            "issues": list(packet.issues.values()),
            "authorities": list(packet.authorities.values()),
            "reviewer_approved": packet.reviewer_approved(settings.packet_dir),
        }

    @application.get("/cases/{case_id}/authorities/{authority_id}", response_model=Authority)
    async def authority_lookup(case_id: str, authority_id: str) -> Authority:
        try:
            case_packet = library.engine(case_id).packet
        except CaseNotFound:
            raise HTTPException(404, "Case not found")
        try:
            result = case_packet.authority(authority_id)
        except PacketError as exc:
            raise HTTPException(404, str(exc)) from exc
        monitor.record("case.authority.read", case_id=case_id, authority_id=authority_id)
        return result

    def make_engine(case_packet: CasePacket, rules: DecisionRules | None, title: str, builtin: bool, review_status: str,
                    real_case: bool = False) -> CaseEngine:
        """The register, assessor and verdict writer for one case packet (the built-in appeal or a user-built case). A case
        holding a real client's facts never reaches a cloud model: its calls go to a guard that refuses them."""
        case_client: LLMClient = LocalOnlyGuard(client) if real_case and client.provider != "ollama" else client
        register = ArgumentRegister(case_packet, case_client, monitor, (settings.prompt_dir / "register_v1.txt").read_text(encoding="utf-8"),
                                    (settings.prompt_dir / "render_english_v1.txt").read_text(encoding="utf-8"))
        assessor = IssueAssessor(case_packet, case_client, monitor, register, (settings.prompt_dir / "issues_v1.txt").read_text(encoding="utf-8"),
                                 rules.material_issues if rules else None)
        writer = VerdictWriter(case_packet, case_client, monitor, rules, (settings.prompt_dir / "verdict_v1.txt").read_text(encoding="utf-8"))
        return CaseEngine(case_id=case_packet.case_id, title=title, builtin=builtin, review_status=review_status, packet=case_packet,
                          register=register, assessor=assessor, writer=writer, rules=rules, client=None if case_client is client else case_client)

    builtin_engine = make_engine(packet, DecisionRules.load(settings.decision_rules_dir, packet), "Ahmed Khan v. The State (criminal appeal)", True,
                                 "Fictional teaching case; packet draft pending legal review.")
    library = CaseLibrary(settings.trial_runtime_dir / "user_cases", builtin_engine, load_catalogue(settings.authority_catalogue),
                          settings.decision_rules_dir, make_engine, DecisionRules.for_case)
    # Fictional multi-track packets are real selectable diary cases too.  Their
    # one merits issue uses a deliberately generic educational outcome rule;
    # it is not presented as a statement of substantive law.
    from evaluation.multicase_suite import CASES as BENCHMARK_CASES, materialize as materialize_benchmarks
    benchmark_folders = materialize_benchmarks(settings.trial_runtime_dir / "benchmark_cases")
    for benchmark in BENCHMARK_CASES:
        if benchmark["case_id"] == packet.case_id:
            continue
        case_packet = CasePacket.load(benchmark_folders[benchmark["case_id"]], study=False)
        authority_id = next(iter(case_packet.authorities))
        rules = DecisionRules(id="benchmark_merits", title="Educational packet merits rule", version="1.0.0-candidate",
                              review_status="Fictional benchmark outcome; not legal advice.", authority_refs=[authority_id],
                              standard="The party advancing relief must establish its packet proposition on the fixed record.", material_issues=["merits"],
                              outcomes={"allowed": {"order": "The requested educational relief is allowed.", "provision": "packet merits rule"},
                                        "dismissed": {"order": "The requested educational relief is dismissed.", "provision": "packet merits rule"}},
                              rules=[{"when": "any_material_not_established", "outcome": "allowed", "explanation": "The fixed record did not establish a material proposition."},
                                     {"when": "otherwise", "outcome": "dismissed", "explanation": "No material proposition was shown unestablished."}])
        library.register_benchmark(benchmark_folders[benchmark["case_id"]], f"{benchmark['track'].title()} benchmark: {benchmark['case_id'].replace('_', ' ').title()}", rules,
                                   "Fictional educational benchmark; packet-only practice, not legal advice.")

    async def generate_reply(body: SessionRequest, engine: CaseEngine | None = None) -> AgentReply:
        """One judge / State-counsel turn; shared by the stateless study endpoint (built-in packet, unchanged) and the case diary."""
        engine = engine or builtin_engine
        packet = engine.packet
        monitor.record("appellate.response.received", round=body.round, prompt_version=body.prompt_version, user_side=body.user_side, transcript_turns=len(body.transcript), transcript_characters=sum(len(turn.text) for turn in body.transcript))
        if body.prompt_version == "state_v1" and body.user_side != "appellant":
            monitor.record("appellate.response.rejected", round=body.round, prompt_version=body.prompt_version, reason="state_counsel_requires_appellant")
            raise HTTPException(422, "State counsel is only the opponent when the user appears for the appellant")
        system, payload = _prompt_payload(packet, body, settings)
        monitor.record("appellate.prompt.built", round=body.round, prompt_version=body.prompt_version, system_characters=len(system), payload_keys=sorted(payload), issue_ids=[issue["id"] for issue in payload.get("issues", [])], unsupported_authority_claim_present=payload.get("unsupported_authority_claim_present", False))
        active: LLMClient = engine.client or application.state.llm_client
        try:
            schema = (engine.state_schema or StateReplyData) if body.prompt_version == "state_v1" else AgentReplyData
            monitor.record("appellate.generation.started", round=body.round, provider=active.provider, mode=active.mode, schema=schema.__name__)
            result = await active.generate(system, payload, schema, **court_adapter_for(active, body))
            monitor.record("appellate.generation.completed", round=body.round, provider=active.provider, model=result.model, model_digest=result.digest)
            if body.prompt_version == "state_v1":
                data = schema.model_validate(result.data)
                monitor.record("appellate.state_argument.selected", round=body.round, argument_id=data.argument_id)
                text, authority_ids = packet.render_state_reply(data.argument_id)
            else:
                data = AgentReplyData.model_validate(result.data)
                # Case-diary turns (they carry case_memory) accept a bare "section 161" that resolves to one packet
                # statute; the frozen study keeps its strict marker-only validation.
                raw = data.text
                if body.case_memory is not None:
                    raw, repairs = packet.repair_markers(packet.mark_statute_sections(raw))
                    if repairs: monitor.record("appellate.reply.markers_repaired", round=body.round, repairs=repairs)
                text, authority_ids = packet.normalize_reply(raw)
                monitor.record("appellate.reply.normalized", round=body.round, response_characters=len(text), authority_ids=authority_ids)
            reply = AgentReply(
                speaker=data.speaker,
                text=text,
                citations=packet.citations(authority_ids),
                prompt_version=body.prompt_version,
                packet_version=packet.version,
                model=result.model,
                model_digest=result.digest,
                provider=active.provider,
                mode=active.mode,
                banner=SCRIPTED_BANNER if active.mode == "scripted" else None,
            )
            monitor.record("appellate.response.completed", round=body.round, prompt_version=body.prompt_version, transcript_turns=len(body.transcript), speaker=reply.speaker, citation_ids=[citation.id for citation in reply.citations], provider=reply.provider, mode=reply.mode, model_digest=reply.model_digest)
            return reply
        except (LLMUnavailable, PacketError) as exc:
            monitor.record("appellate.response.failed", round=body.round, prompt_version=body.prompt_version, error=f"{type(exc).__name__}: {exc}")
            raise HTTPException(503, str(exc)) from exc

    @application.post("/session/respond", response_model=AgentReply)
    async def respond(body: SessionRequest) -> AgentReply:
        return await generate_reply(body)

    urdu_translator = nllb_translator()

    @application.post("/session/counsel", response_model=CounselResponse)
    async def counsel_turn(body: CounselRequest) -> CounselResponse:
        """Free-form State counsel: retrieve, generate, check, retry, fall back to packet text (counsel.py). Not part of the frozen study."""
        try: engine = library.engine(body.case_id)
        except CaseNotFound: raise HTTPException(404, "Case not found")
        active: LLMClient = engine.client or application.state.llm_client
        ctx = CounselContext(engine.packet, CaseRag(engine.packet), lean=os.getenv("NQ_COUNSEL_LEAN", "1") != "0")

        async def generate(system: str, prompt: str) -> str:
            result = await active.generate(system + ' Return JSON: {"speaker": "state_counsel", "text": "<your reply>"}.',
                                           {"task": prompt, "generation": {"temperature": 0.7, "top_p": 0.9, "num_predict": 400, "seed": 7}}, AgentReplyData)
            return result.data.text

        async def verify(system: str, prompt: str) -> str:
            result = await active.generate(system, {"task": prompt, "generation": {"temperature": 0, "num_predict": 260, "seed": 7}}, LegalVerifierData)
            return json.dumps(result.data.model_dump())

        monitor.record("counsel.turn.received", case_id=body.case_id, transcript_turns=len(body.transcript))
        try:
            reply = await arespond(ctx, generate, [turn.model_dump() for turn in body.transcript], translate=urdu_translator, freeform=settings.counsel_freeform,
                                   verify=verify if settings.counsel_freeform else None)
        except LLMUnavailable as exc:
            monitor.record("counsel.turn.failed", error=str(exc))
            raise HTTPException(503, str(exc)) from exc
        monitor.record("counsel.turn.completed", source=reply.source, attempts=reply.attempts, authority_ids=reply.authority_ids, alerts=len(reply.alerts))
        return CounselResponse(text=reply.text, citations=engine.packet.citations(reply.authority_ids), source=reply.source, attempts=reply.attempts,
                               retrieved_refs=reply.retrieved_refs, alerts=reply.alerts, english=reply.english, provider=active.provider, mode=active.mode,
                               banner=SCRIPTED_BANNER if active.mode == "scripted" else None)

    quoted: dict[str, list[dict[str, str]]] = {}  # corpus wording per statute title; filled on first use

    @application.get("/cases/{case_id}/authorities/{authority_id}/text")
    async def authority_text(case_id: str, authority_id: str) -> dict[str, Any]:
        """A cited statute in the corpus's own words. Nothing is paraphrased or filled in from elsewhere."""
        try:
            authority = library.engine(case_id).packet.authority(authority_id)
        except (CaseNotFound, PacketError):
            raise HTTPException(404, "Unknown case or authority")
        if authority.title not in quoted:
            try:
                passages = await quote_statute(LawLibraryRag(settings.law_library_url, 90), authority.title)
            except (LawLibraryUnavailable, ValueError) as exc:
                raise HTTPException(503, str(exc)) from exc
            if not passages:
                return {"id": authority_id, "title": authority.title, "in_corpus": False, "passages": [], "notice": NOT_IN_CORPUS}
            quoted[authority.title] = passages
        return {"id": authority_id, "title": authority.title, "in_corpus": True, "passages": quoted[authority.title],
                "notice": "Quoted from the corpus. Check the official source."}

    @application.get("/legal-rag/search")
    async def legal_rag_search(q: str, limit: int = 4) -> dict[str, Any]:
        """Return exact passages from the configured Nizam corpus; never generates legal advice."""
        try:
            sources = await LawLibraryRag(settings.law_library_url).search(q, limit)
        except (LawLibraryUnavailable, ValueError) as exc:
            raise HTTPException(503, str(exc)) from exc
        return {"query": q, "sources": [source.__dict__ for source in sources],
                "generation_policy": "Retrieved text is research-only. A human reviewer must add it to the case packet before courtroom counsel may cite it."}

    translate_prompt = (settings.prompt_dir / "translate_urdu_v1.txt").read_text(encoding="utf-8")

    async def translate_bench_reply(diary_record, english: str) -> str | None:
        """D-406: an Urdu-speaking counsel hears the bench in Urdu; the case's own client (a real case's local guard) translates."""
        engine = library.engine(diary_record.case_id)
        return await translate_reply(engine.client or application.state.llm_client, translate_prompt, english, monitor, diary_record.diary_id)

    diaries = DiaryStore(settings.trial_runtime_dir / "diaries", generate_reply, monitor, library.engine, translate_bench_reply)
    application.include_router(create_diary_router(diaries))

    # ---- user-built practice cases (cases.py, drafting.py) ----------------------------------------------------------------
    @application.get("/cases")
    async def list_cases() -> list[dict[str, Any]]:
        return [listing.model_dump() for listing in library.list()]

    @application.get("/cases/{case_id}")
    async def case_detail(case_id: str) -> dict[str, Any]:
        try: return library.summary(case_id)
        except CaseNotFound: raise HTTPException(404, "Case not found")

    @application.get("/user-cases/catalogue")
    async def case_catalogue() -> dict[str, Any]:
        return library.public_catalogue()

    @application.post("/user-cases")
    async def create_case(body: CaseForm) -> dict[str, Any]:
        try: meta = library.create(body)
        except CaseBuildError as exc:
            monitor.record("cases.build.rejected", error_count=len(exc.errors))
            raise HTTPException(422, {"errors": exc.errors})
        monitor.record("cases.created", case_id=meta.case_id, source=meta.source, real_case=meta.real_case, material_issues=meta.material_issues)
        return meta.model_dump(exclude={"owner"})

    @application.get("/user-cases/{case_id}")
    async def read_case(case_id: str) -> dict[str, Any]:
        try: engine = library.engine(case_id)
        except CaseNotFound: raise HTTPException(404, "Case not found")
        if engine.meta is None: raise HTTPException(404, "Built-in cases are not user cases")
        return engine.meta.model_dump(exclude={"owner"})

    @application.delete("/user-cases/{case_id}")
    async def delete_case(case_id: str) -> dict[str, Any]:
        try: library.delete(case_id)
        except CaseNotFound: raise HTTPException(404, "Case not found")
        removed = diaries.delete_for_case(case_id)
        monitor.record("cases.deleted", case_id=case_id, diaries_removed=removed)
        return {"deleted": case_id, "diaries_removed": removed}

    @application.post("/user-cases/draft")
    async def draft_from_file(body: DraftRequest) -> dict[str, Any]:
        try: data = base64.b64decode(body.content_base64, validate=True)
        except (binascii.Error, ValueError): raise HTTPException(422, "content_base64 is not valid base64")
        try: draft = await draft_case(client, monitor, (settings.prompt_dir / "draft_case_v1.txt").read_text(encoding="utf-8"), body.filename, data)
        except UnreadableFile as exc: raise HTTPException(422, str(exc))
        return draft.model_dump()

    @application.get("/builder", response_class=HTMLResponse)
    async def case_builder() -> HTMLResponse:
        # the page runs its own script and nothing else's, talks to this service only, and no other site can frame it
        nonce = secrets.token_urlsafe(16)
        page = (Path(__file__).parent / "static" / "case_builder.html").read_text(encoding="utf-8").replace("<script>", f'<script nonce="{nonce}">')
        return HTMLResponse(page, headers={
            "Content-Security-Policy": f"default-src 'none'; script-src 'nonce-{nonce}'; style-src 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
            "Referrer-Policy": "no-referrer", "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"})

    @application.post("/session/scorecard", response_model=Scorecard)
    async def scorecard(body: SessionRequest, request: Request) -> Scorecard:
        monitor.record("appellate.scorecard.received", transcript_turns=len(body.transcript), transcript_characters=sum(len(turn.text) for turn in body.transcript))
        system, payload = _prompt_payload(packet, body, settings, "scorecard_v1")
        payload["task"] = "scorecard"
        payload["generation"] = {**payload["generation"], "num_predict": scorecard_token_budget()}
        monitor.record("appellate.scorecard.prompt.built", system_characters=len(system), payload_keys=sorted(payload))
        active: LLMClient = request.app.state.llm_client
        try:
            monitor.record("appellate.scorecard.generation.started", provider=active.provider, mode=active.mode)
            result = await active.generate(system, payload, ScorecardData)
            monitor.record("appellate.scorecard.generation.completed", provider=active.provider, model=result.model, model_digest=result.digest)
            data = ScorecardData.model_validate(result.data)
            expected_rubric = {"clarity", "authorities", "rebuttal", "courtroom_manner", "structure"}
            if {item.criterion for item in data.rubric} != expected_rubric:
                raise PacketError("scorecard rubric must assess each required advocacy criterion exactly once")
            for item in data.items:
                if item.reference_id not in packet.authorities and item.reference_id not in packet.record_references:
                    raise PacketError(f"unsupported scorecard reference: {item.reference_id}")
                if not any(item.transcript_quote in turn.text for turn in body.transcript if turn.speaker == "student"):
                    raise PacketError("scorecard quote is not an exact student transcript excerpt")
            monitor.record("appellate.scorecard.validated", item_count=len(data.items), reference_ids=[item.reference_id for item in data.items])
            response = Scorecard(
                items=data.items,
                rubric=data.rubric,
                prompt_version=body.prompt_version,
                packet_version=packet.version,
                model=result.model,
                model_digest=result.digest,
                provider=active.provider,
                mode=active.mode,
                banner=SCRIPTED_BANNER if active.mode == "scripted" else None,
            )
            monitor.record("appellate.scorecard.completed", transcript_turns=len(body.transcript), item_count=len(response.items), reference_ids=[item.reference_id for item in response.items], provider=response.provider, mode=response.mode, model_digest=response.model_digest)
            return response
        except (LLMUnavailable, PacketError) as exc:
            monitor.record("appellate.scorecard.failed", transcript_turns=len(body.transcript), error=f"{type(exc).__name__}: {exc}")
            raise HTTPException(503, str(exc)) from exc

    return application


app = create_app()
