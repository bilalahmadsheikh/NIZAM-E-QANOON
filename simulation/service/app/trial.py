from __future__ import annotations

import json
import re
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Body, HTTPException

from .case_rag import CaseRag
from .llm import LLMClient, LLMUnavailable
from .models import ActionOption, ConsistencyCheckData, CreateSessionRequest, CustomExhibit, Difficulty, EvidenceItem, Objective, PerformanceMetric, PlayerAction, RecordSupportCheckData, TrialEvent, TrialState, WitnessReplyData
from .monitoring import ExecutionMonitor
from .packet import CasePacket, PacketError


OBJECTIONS = ["LEADING", "HEARSAY", "IRRELEVANT", "SPECULATION", "ARGUMENTATIVE"]
MAX_STORED_SESSIONS = 12
UNSUPPORTED_WITNESS_ANSWER = "The agreed record does not establish the requested fact."


class WitnessResponseUnavailable(RuntimeError):
    pass


class TrialStore:
    """Backend-owned local persistence for the single-player educational trial."""
    def __init__(self, runtime_dir: Path, packet: CasePacket, llm: LLMClient, monitor: ExecutionMonitor) -> None:
        self.path = runtime_dir / "trial_sessions.json"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.packet = packet
        self.rag = CaseRag(packet)
        self.llm = llm
        self.monitor = monitor
        self.sessions = self._load()

    def create(self, difficulty: Difficulty = "medium") -> TrialState:
        state = TrialState(session_id=str(uuid4()), case_id="ahmed_appeal", difficulty=difficulty, stage="preparation", current_turn="player", available_actions=[], objectives=self._objectives(), evidence=self._evidence(), witness_state="waiting", score=0, performance=self._performance(), events=[])
        self._refresh(state); self.sessions[state.session_id] = state; self._prune(); self._save(); return state

    def get(self, session_id: str) -> TrialState:
        if session_id not in self.sessions: raise KeyError(session_id)
        return self.sessions[session_id]

    async def act(self, session_id: str, action: PlayerAction) -> TrialState:
        state = self.get(session_id)
        if action.type not in {item.type for item in state.available_actions}: raise ValueError("action is not available in the current backend state")
        if action.type in {"ASK_QUESTION", "SUBMIT_CLOSING"} and not action.text:
            raise ValueError("this action requires a response")
        if action.type in {"PRESENT_EVIDENCE", "EXAMINE_EVIDENCE"} and not action.evidence_id:
            raise ValueError("this action requires an evidence item")
        if action.type == "PRESENT_CUSTOM_EXHIBIT" and not (action.text and action.filename):
            raise ValueError("this action requires a filename and a caption")
        if action.type == "CALL_WITNESS":
            state.feedback = None
            state.stage = "examination"; state.witness_state = "under_examination"; state.events = [TrialEvent(type="WitnessCalled", speaker_id="judge_01", text="Call Sana Tariq to the witness stand."), TrialEvent(type="WitnessSpeak", speaker_id="witness_01", text="My Lord, I saw a man of Ahmed's general build leaving the building, but poor lighting prevented me from identifying his face.")]
        elif action.type == "ASK_QUESTION":
            reply, references, contradiction = await self._witness_reply(state, action.text or "")
            state.feedback = None
            eligible = reply.answerable and "record.identification" in reply.record_refs
            delta = self._score_once(state, "question:record.identification", "Questioning", 2) if eligible else 0
            state.events = [TrialEvent(type="StudentSpeak", speaker_id="defence_01", text=action.text), TrialEvent(type="WitnessSpeak", speaker_id="witness_01", text=reply.answer, metadata={"record_refs": ",".join(reply.record_refs), "answerable": str(reply.answerable).lower()})]
            if contradiction is not None and contradiction.contradicts:
                state.witness_flagged = True
                state.witness_flag_reason = contradiction.explanation
                state.events.append(TrialEvent(type="WitnessFlagged", speaker_id="judge_01", text=f"The Court notes an inconsistency for the record: {contradiction.explanation}"))
            state.feedback = TrialEvent(type="Feedback", text="The witness answer was generated only from the retrieved case record.", metadata={"score_delta": str(delta), "category": "Questioning", "record_refs": ",".join(reply.record_refs)})
            if delta == 0: state.feedback.text += " No new questioning credit was earned; each credited topic scores once."
        elif action.type == "OBJECTION":
            state.feedback = None
            if action.subtype not in OBJECTIONS: raise ValueError("objection subtype is not recognised")
            sustained = self._objection_sustained(state.difficulty, action.subtype)
            penalty = self._objection_penalty(state.difficulty)
            delta = self._score_once(state, "objection:" + action.subtype, "Procedure", 2 if sustained else penalty)
            state.events = [TrialEvent(type="Objection", speaker_id="defence_01", text=f"Objection, {action.subtype.lower()}!"), TrialEvent(type="JudgeRuling", speaker_id="judge_01", text="Objection sustained." if sustained else "Objection overruled.")]
            state.feedback = TrialEvent(type="Feedback", text=("Objection sustained. The selected objection applies to the current fixed examination state. Tip: keep challenging testimony that goes beyond the witness's recorded basis." if sustained else "Objection overruled. The selected objection did not apply to the current fixed examination state. Tip: match the objection subtype to the specific question or answer."), metadata={"score_delta": str(delta), "category": "Procedure"})
            if delta == 0: state.feedback.text += " This subtype was already scored in this fixed exercise; retrying does not change your score."
        elif action.type in {"PRESENT_EVIDENCE", "EXAMINE_EVIDENCE"}:
            state.feedback = None
            item = next((e for e in state.evidence if e.id == action.evidence_id), None)
            if item is None: raise ValueError("evidence does not belong to this case")
            if action.type == "PRESENT_EVIDENCE":
                delta = 0 if item.presented else 1
                item.presented = True; self._add_score(state, "Evidence Handling", delta)
                state.events = [TrialEvent(type="EvidencePresented", speaker_id="defence_01", text=f"Defence presents {item.title}.", metadata={"evidence_id": item.id})]
                state.feedback = TrialEvent(type="Feedback", text="The exhibit is now before the educational court." if delta else "This exhibit was already presented. Presenting it again adds no action points.", metadata={"score_delta": str(delta), "category": "Evidence Handling"})
            else:
                delta = 0 if item.inspected else 1
                item.inspected = True; self._add_score(state, "Evidence Handling", delta)
                state.events = [TrialEvent(type="EvidenceExamined", text=item.summary, metadata={"evidence_id": item.id, **item.metadata})]
                state.feedback = TrialEvent(type="Feedback", text="The exhibit details are limited to the fixed record." if delta else "Review the exhibit as often as needed. Its inspection point has already been awarded.", metadata={"score_delta": str(delta), "category": "Evidence Handling"})
        elif action.type == "PRESENT_CUSTOM_EXHIBIT":
            # A player-authored prop, never a new case fact: only the filename and the player's own
            # caption are stored. Nothing here reaches an LLM prompt or the packet - the player's own
            # argument is what has to do the work of connecting it to the case, exactly like a real
            # advocate narrating a physical exhibit.
            state.feedback = None
            key = f"custom_exhibit:{action.filename}:{action.text}"
            already_presented = any(item.filename == action.filename and item.caption == action.text for item in state.custom_exhibits)
            delta = 0 if already_presented else self._score_once(state, key, "Evidence Handling", 1)
            if not already_presented:
                state.custom_exhibits.append(CustomExhibit(filename=action.filename, caption=action.text))
            state.events = [TrialEvent(type="CustomExhibitPresented", speaker_id="defence_01", text=action.text, metadata={"filename": action.filename})]
            state.feedback = TrialEvent(type="Feedback", text="Your exhibit is now before the educational court; its evidentiary weight depends on how you connect it to the record in your own argument, not on anything the system has verified about the file itself." if delta else "This exhibit was already presented. Presenting it again adds no action points.", metadata={"score_delta": str(delta), "category": "Evidence Handling"})
        elif action.type == "END_EXAMINATION":
            state.feedback = None
            state.stage = "closing"; state.witness_state = "finished"; state.events = [TrialEvent(type="WitnessReturned", speaker_id="witness_01", text="The witness returns to the waiting area."), TrialEvent(type="JudgeSpeak", speaker_id="judge_01", text="The witness may step down. Counsel may make a closing submission.")]
        else:
            state.feedback = None
            state.stage = "complete"; state.current_turn = "court"
            delta = self._closing_credit(state)
            self._add_score(state, "Argumentation", delta)
            feedback_text = "Performance feedback is based on the backend action record."
            if state.difficulty == "hard" and delta < 5:
                feedback_text += " Full closing credit on Hard difficulty requires inspecting and presenting every exhibit and earning the identification-question credit first - this is a procedural completeness check, not a judgment of your argument's wording."
            reviewed = sum(item.inspected for item in state.evidence)
            presented = sum(item.presented for item in state.evidence)
            missing = [item.title for item in state.evidence if not item.presented]
            feedback_text += f" You reviewed {reviewed}/{len(state.evidence)} exhibits and presented {presented}/{len(state.evidence)}."
            feedback_text += " Revisit: " + ", ".join(missing) + "." if missing else " All fixed-record exhibits were presented."
            decision = f"Practice complete: {reviewed}/{len(state.evidence)} exhibits reviewed, {presented}/{len(state.evidence)} presented. Review your closing and the case record in Case File. This exercise records procedure; it does not decide guilt or grade legal reasoning."
            state.events = [TrialEvent(type="StudentSpeak", speaker_id="defence_01", text=action.text), TrialEvent(type="Verdict", speaker_id="judge_01", text=decision), TrialEvent(type="Feedback", text=feedback_text, metadata={"score_delta": str(delta), "category": "Argumentation"})]
            state.feedback = TrialEvent(type="Feedback", text=feedback_text, metadata={"score_delta": str(delta), "category": "Argumentation"})
        state.history.extend(event.model_copy(deep=True) for event in state.events)
        # ponytail: bounded local transcript; use paged storage for hearings over 500 events.
        if len(state.history) > 500:
            state.history = state.history[-500:]
            state.history_truncated = True
        self._refresh(state); self._save(); return state

    async def _witness_reply(self, state: TrialState, question: str) -> tuple[WitnessReplyData, set[str], ConsistencyCheckData | None]:
        passages, relevant = self.rag.retrieve(state.case_id, question)
        references = {passage.reference_id for passage in passages}
        payload = {"case_id": state.case_id, "question": question, "retrieved_passages": [{"reference_id": passage.reference_id, "section": passage.section, "text": passage.text} for passage in passages], "retrieval_relevant": relevant, "generation": {"temperature": 0, "num_predict": 220}}
        self.monitor.record("trial.witness.retrieval.completed", session_id=state.session_id, case_id=state.case_id, question=question, relevant=relevant, record_refs=sorted(references), passage_count=len(passages))
        system = "You are Sana Tariq, a witness in a fictional educational courtroom. Answer only from retrieved_passages. Do not make legal conclusions, decide guilt, or name facts outside those passages. Do not describe how, where, or to whom you gave a statement, and do not name police procedures, ranks, documents, or dates that are not quoted in retrieved_passages. Return concise neutral testimony and cite only record_refs supplied in retrieved_passages. When retrieval_relevant is false, answer exactly that the agreed record does not establish the requested fact and set answerable false."
        async def generate_checked(instruction: str):
            result = await self.llm.generate(instruction, payload, WitnessReplyData)
            reply = WitnessReplyData.model_validate(result.data)
            self._validate_witness_reply(reply, references, relevant)
            ungrounded = self._ungrounded_terms(reply, passages, question)
            if len(ungrounded) >= 4 and reply.answerable:
                support = await self._check_record_support(state, reply.answer, passages)
                if not support.supported:
                    raise PacketError("witness answer contains details not supported by the retrieved record: " + support.explanation)
            return result, reply, ungrounded

        try:
            result, reply, ungrounded = await generate_checked(system)
        except PacketError as exc:
            # A validator rejection is often a small-model citation/format slip, not an unusable
            # answer. Re-prompt once with the specific violation named; only a repeat failure (of
            # any kind) surfaces as a 503. Bounded to one retry, provider-agnostic.
            self.monitor.record("trial.witness.generation.retrying", session_id=state.session_id, case_id=state.case_id, violation=str(exc))
            retry_system = system + f" Your previous answer was rejected for this reason: {exc}. Correct only that specific problem and answer again."
            try:
                result, reply, ungrounded = await generate_checked(retry_system)
            except (LLMUnavailable, PacketError, ValueError, TypeError) as retry_exc:
                self.monitor.record("trial.witness.generation.failed", session_id=state.session_id, case_id=state.case_id, error=f"{type(retry_exc).__name__}: {retry_exc}", retried=True)
                raise WitnessResponseUnavailable("Witness response is unavailable. Your question is still saved in the draft; please retry.") from retry_exc
        except (LLMUnavailable, ValueError, TypeError) as exc:
            self.monitor.record("trial.witness.generation.failed", session_id=state.session_id, case_id=state.case_id, error=f"{type(exc).__name__}: {exc}", retried=False)
            raise WitnessResponseUnavailable("Witness response is unavailable. Your question is still saved in the draft; please retry.") from exc
        if not relevant:
            # off-topic question: the model only has to decline (answerable=False, checked above);
            # the backend owns the wording so a small local model's phrasing variance is not a 503.
            reply = reply.model_copy(update={"answer": UNSUPPORTED_WITNESS_ANSWER})
        self.monitor.record("trial.witness.generation.validated", session_id=state.session_id, case_id=state.case_id, model=result.model, model_digest=result.digest, answerable=reply.answerable, record_refs=reply.record_refs, answer_characters=len(reply.answer), ungrounded_term_count=len(ungrounded), ungrounded_terms=ungrounded)
        contradiction: ConsistencyCheckData | None = None
        if reply.answerable:
            if state.witness_answer_log:
                contradiction = await self._check_consistency(state, reply.answer, passages)
            state.witness_answer_log.append(reply.answer)
            if len(state.witness_answer_log) > 50: state.witness_answer_log = state.witness_answer_log[-50:]
        return reply, references, contradiction

    async def _check_record_support(self, state: TrialState, answer: str, passages: list) -> RecordSupportCheckData:
        """Ask the configured provider to compare a high-novelty answer against only its retrieved passages.

        This is intentionally bounded to answers that the existing novelty signal marks as high-risk.
        A negative result is a validation failure and is retried once by `_witness_reply`; it is not a
        substitute for packet review or a general legal correctness decision.
        """
        system = ("You are a strict factual-grounding checker for a fictional educational courtroom. "
                  "Decide whether every factual detail in ANSWER is supported by RETRIEVED_PASSAGES alone. "
                  "Do not use general knowledge or infer missing police procedure, people, places, dates, or events. "
                  "Set supported false if any factual detail lacks support, and name the first unsupported detail briefly.")
        payload = {
            "answer": answer,
            "retrieved_passages": [{"reference_id": passage.reference_id, "text": passage.text} for passage in passages],
            "generation": {"temperature": 0, "num_predict": 120},
        }
        result = await self.llm.generate(system, payload, RecordSupportCheckData)
        check = RecordSupportCheckData.model_validate(result.data)
        self.monitor.record("trial.witness.record_support.completed", session_id=state.session_id, supported=check.supported, explanation=check.explanation, model=result.model, model_digest=result.digest)
        return check

    async def _check_consistency(self, state: TrialState, new_answer: str, passages: list) -> ConsistencyCheckData | None:
        """One extra same-provider LLM call comparing a new witness answer against everything she has
        already said plus the retrieved record. A heuristic single-model judgment, not a proof - it can
        be wrong in both directions. Never blocks the answer or changes scoring; failure here is
        swallowed so a flaky check never turns into a 503 for an otherwise-good witness reply. This is
        the two-stage design service/WITNESS_GROUNDING_FOLLOWUPS.md proposed and never shipped, not a
        new mechanism: the lexical ungrounded-term signal already recorded above is the first stage,
        this confirmatory check is the second, run every turn rather than only above a threshold since
        there is no calibrated K yet - narrowing to "only when ungrounded_term_count is high" is the
        natural next tightening once real flag/no-flag data exists to calibrate against.
        """
        system = ("You are checking a witness's testimony for internal consistency in a fictional educational courtroom. "
                  "Compare NEW_ANSWER against PRIOR_ANSWERS (the same witness's earlier testimony this hearing) and RETRIEVED_PASSAGES (the case record). "
                  "Reply whether NEW_ANSWER contradicts something the witness already said or something stated in the record. "
                  "A paraphrase, an elaboration, or an answer to a different question is not a contradiction - only flag a genuine factual conflict. "
                  "If contradicts is true, name the conflicting prior statement or record fact in one plain sentence; otherwise leave explanation empty.")
        payload = {
            "new_answer": new_answer,
            "prior_answers": state.witness_answer_log,
            "retrieved_passages": [{"reference_id": passage.reference_id, "text": passage.text} for passage in passages],
            "generation": {"temperature": 0, "num_predict": 120},
        }
        try:
            result = await self.llm.generate(system, payload, ConsistencyCheckData)
            check = ConsistencyCheckData.model_validate(result.data)
        except (LLMUnavailable, ValueError, TypeError) as exc:
            self.monitor.record("trial.witness.consistency_check.failed", session_id=state.session_id, error=f"{type(exc).__name__}: {exc}")
            return None
        self.monitor.record("trial.witness.consistency_check.completed", session_id=state.session_id, contradicts=check.contradicts, explanation=check.explanation)
        return check

    @staticmethod
    def _sentence_count(text: str) -> int:
        # ponytail: count a sentence-final terminator (one that ends the string, or precedes whitespace
        # then a capital/quote/digit), not every '.', so a faithful answer citing record clock times
        # like "7:58 p.m." is not mis-flagged as verbose. Over-counts before a capitalised abbreviation
        # ("Dr. Khan"); swap for a real sentence segmenter if witness answers ever get longer.
        return len(re.findall(r"[.!?]+(?=\s+[\"'(\[]?[A-Z0-9]|\s*$)", text))

    @staticmethod
    def _ungrounded_terms(reply: WitnessReplyData, passages: list, question: str) -> list[str]:
        """Significant answer words found in neither the retrieved passages nor the question.

        A 4-char prefix match absorbs inflection ("light" vs "lighting") so honest paraphrase is
        not flagged. Recorded on every reply as a review signal. It is NOT a validation gate: live
        calibration (gemini-3.6-flash, qwen3:4b) showed faithful paraphrase and subtle provenance
        fabrication overlap on this count, so no threshold separates them — a reliable check needs
        sentence-level entailment. See service/WITNESS_GROUNDING_FOLLOWUPS.md.
        """
        if not reply.answerable:
            return []
        allowed = CaseRag._terms(question).union(*(CaseRag._terms(p.text) for p in passages)) if passages else CaseRag._terms(question)
        allowed_prefixes = {term[:4] for term in allowed}
        return sorted(t for t in CaseRag._terms(reply.answer)
                      if t.isalpha() and len(t) >= 4 and t not in allowed and t[:4] not in allowed_prefixes)

    @staticmethod
    def _validate_witness_reply(reply: WitnessReplyData, references: set[str], relevant: bool) -> None:
        if not set(reply.record_refs).issubset(references): raise PacketError("witness cited a record reference that was not retrieved")
        if TrialStore._sentence_count(reply.answer) > 3: raise PacketError("witness answer is not concise")
        if re.search(r"\b(guilty|convict(?:ion|ed)?|acquit|liable|legal conclusion)\b", reply.answer, re.I): raise PacketError("witness answer contains a legal conclusion")
        if not relevant and reply.answerable: raise PacketError("unsupported question was answered instead of declined")

    def _refresh(self, state: TrialState) -> None:
        if state.stage == "preparation": state.available_actions = [ActionOption(type="EXAMINE_EVIDENCE", label="Inspect evidence"), ActionOption(type="PRESENT_EVIDENCE", label="Present evidence"), ActionOption(type="PRESENT_CUSTOM_EXHIBIT", label="Present your own exhibit"), ActionOption(type="CALL_WITNESS", label="Call witness")]
        elif state.stage == "examination": state.available_actions = [ActionOption(type="ASK_QUESTION", label="Ask witness question"), ActionOption(type="OBJECTION", label="Objection", subtypes=OBJECTIONS), ActionOption(type="EXAMINE_EVIDENCE", label="Inspect evidence"), ActionOption(type="PRESENT_CUSTOM_EXHIBIT", label="Present your own exhibit"), ActionOption(type="END_EXAMINATION", label="End examination")]
        elif state.stage == "closing": state.available_actions = [ActionOption(type="SUBMIT_CLOSING", label="Submit closing")]
        else: state.available_actions = []
        for objective in state.objectives:
            objective.complete = (objective.id == "review" and any(e.inspected for e in state.evidence)) or (objective.id == "present" and any(e.presented for e in state.evidence)) or (objective.id == "witness" and state.witness_state != "waiting") or (objective.id == "closing" and state.stage == "complete")

    @staticmethod
    def _objectives() -> list[Objective]: return [Objective(id="review", text="Review an item of evidence", complete=False), Objective(id="present", text="Present an exhibit", complete=False), Objective(id="witness", text="Examine Sana Tariq", complete=False), Objective(id="closing", text="Deliver a closing submission", complete=False)]
    @staticmethod
    def _performance() -> list[PerformanceMetric]: return [PerformanceMetric(category=category, score=0) for category in ("Questioning", "Evidence Handling", "Procedure", "Argumentation")]
    @staticmethod
    def _evidence() -> list[EvidenceItem]:
        return [EvidenceItem(id="cdr", title="Mobile CDR summary", kind="document", summary="Ahmed's phone connected to a broad-area tower between 7:58 p.m. and 8:42 p.m.; it does not place him inside Bilal's office.", metadata={"source": "Agreed record", "type": "Document"}, metadata_text="Source: Agreed record | Type: Document"), EvidenceItem(id="cctv", title="CCTV still description", kind="image", summary="A dark sedan entered at 8:06 p.m. and left at 8:39 p.m.; neither registration nor driver is visible.", metadata={"source": "Agreed record", "type": "Image"}, metadata_text="Source: Agreed record | Type: Image"), EvidenceItem(id="recovery", title="Knife recovery report", kind="document", summary="The knife was recovered from a shared storeroom; human blood was not identified as the deceased's and no usable fingerprints were recovered.", metadata={"source": "Agreed record", "type": "Document"}, metadata_text="Source: Agreed record | Type: Document")]
    def _save(self) -> None:
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps({key: value.model_dump() for key, value in self.sessions.items()}), encoding="utf-8")
        temporary.replace(self.path)

    def _prune(self) -> None:
        # ponytail: retain a small recent-recovery window; replace with per-user expiry when sessions become multi-user.
        while len(self.sessions) > MAX_STORED_SESSIONS:
            del self.sessions[next(iter(self.sessions))]

    def _load(self) -> dict[str, TrialState]:
        if not self.path.is_file():
            return {}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            sessions: dict[str, TrialState] = {}
            for key, value in data.items():
                try:
                    if "performance" not in value:
                        value["performance"] = [item.model_dump() for item in self._performance()]
                    if "history" not in value:
                        value["history"] = value.get("events", [])
                        value["history_truncated"] = bool(value["history"])
                    sessions[key] = TrialState.model_validate(value)
                except (ValueError, TypeError):
                    continue
            return sessions
        except (OSError, ValueError, TypeError):
            return {}

    def _score_once(self, state: TrialState, key: str, category: str, delta: int) -> int:
        # ponytail: one credited topic and five objection subtypes in this fixed exercise.
        # Expand keys alongside authored scoring opportunities when adding cases.
        if key in state.scored_actions:
            return 0
        state.scored_actions.append(key)
        self._add_score(state, category, delta)
        return delta

    @staticmethod
    def _add_score(state: TrialState, category: str, delta: int) -> None:
        state.score += delta
        metric = next(item for item in state.performance if item.category == category)
        metric.score += delta

    @staticmethod
    def _objection_sustained(difficulty: Difficulty, subtype: str) -> bool:
        # Low forgives any subtype so newcomers still see a positive ruling; Medium and Hard keep the
        # deterministic fixed-exercise rule (only SPECULATION applies to this record) unchanged.
        if difficulty == "low":
            return True
        return subtype == "SPECULATION"

    @staticmethod
    def _objection_penalty(difficulty: Difficulty) -> int:
        return -2 if difficulty == "hard" else -1

    @staticmethod
    def _closing_credit(state: TrialState) -> int:
        # Deliberately a procedural-completeness check, not content grading: whether every exhibit was
        # reviewed/presented and the identification weakness was actually raised, not how well the
        # closing text is phrased. Content-based grading of free text has repeatedly proven unreliable
        # for this project (see service/WITNESS_GROUNDING_FOLLOWUPS.md Concern 1) - this avoids that
        # class of problem entirely while still rewarding a genuinely thorough defence on Hard.
        if state.difficulty != "hard":
            return 5
        all_inspected = all(item.inspected for item in state.evidence)
        all_presented = all(item.presented for item in state.evidence)
        identification_credited = "question:record.identification" in state.scored_actions
        return 5 if all_inspected and all_presented and identification_credited else 2


def create_trial_router(store: TrialStore, monitor: ExecutionMonitor) -> APIRouter:
    router = APIRouter(prefix="/sessions", tags=["trial"])
    @router.get("/history")
    async def practice_history() -> dict[str, str]:
        # Local single-player service: expose summaries, never other transcripts or invented XP.
        completed = [state for state in store.sessions.values() if state.stage == "complete"]
        lines = [f"{index + 1}. {state.difficulty.title()} difficulty — {state.score} procedure points" for index, state in enumerate(reversed(completed))]
        return {"summary": "Recent completed practice on this device (within the last 12 saved sessions). Points measure completed actions, not legal ability.\n\n" + ("\n".join(lines) or "No completed practice yet.")}
    @router.post("", response_model=TrialState, status_code=201)
    async def create_session(request: CreateSessionRequest | None = Body(default=None)) -> TrialState:
        difficulty = request.difficulty if request else "medium"
        monitor.record("trial.session.create.started", difficulty=difficulty)
        state = store.create(difficulty)
        monitor.record("trial.session.created", session_id=state.session_id, stage=state.stage, difficulty=state.difficulty, score=state.score, actions=[item.type for item in state.available_actions], persisted_path=str(store.path))
        return state
    @router.get("/{session_id}", response_model=TrialState)
    async def get_session(session_id: str) -> TrialState:
        try:
            state = store.get(session_id)
        except KeyError as exc:
            monitor.record("trial.session.read.rejected", session_id=session_id, reason="session_not_found")
            raise HTTPException(404, "Trial session not found") from exc
        monitor.record("trial.session.read", session_id=session_id, stage=state.stage, score=state.score, available_actions=[item.type for item in state.available_actions])
        return state
    @router.post("/{session_id}/actions", response_model=TrialState)
    async def submit_action(session_id: str, action: PlayerAction) -> TrialState:
        monitor.record("trial.action.received", session_id=session_id, action=action.type, subtype=action.subtype, evidence_id=action.evidence_id, text_length=len(action.text or ""))
        try:
            before = store.get(session_id)
            stage_before, score_before = before.stage, before.score
            monitor.record("trial.action.validated", session_id=session_id, action=action.type, stage=stage_before, available_actions=[item.type for item in before.available_actions])
            state = await store.act(session_id, action)
        except KeyError as exc:
            monitor.record("trial.action.rejected", session_id=session_id, action=action.type, reason="session_not_found")
            raise HTTPException(404, "Trial session not found") from exc
        except ValueError as exc:
            monitor.record("trial.action.rejected", session_id=session_id, action=action.type, reason=str(exc))
            raise HTTPException(422, str(exc)) from exc
        except WitnessResponseUnavailable as exc:
            monitor.record("trial.action.retry_required", session_id=session_id, action=action.type, reason=str(exc))
            raise HTTPException(503, str(exc)) from exc
        monitor.record(
            "trial.action.completed", session_id=session_id, action=action.type, subtype=action.subtype,
            evidence_id=action.evidence_id, text_length=len(action.text or ""), stage_before=stage_before,
            stage_after=state.stage, score_before=score_before, score_after=state.score,
            events=[event.type for event in state.events], feedback=state.feedback.type if state.feedback else None,
        )
        monitor.record("trial.persistence.completed", session_id=session_id, path=str(store.path), stored_bytes=store.path.stat().st_size)
        return state
    return router
