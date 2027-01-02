"""Server-side case diary: one appeal argued over several hearings, remembered by the backend.

The frozen study endpoint (/session/respond) stays stateless; the diary stores every turn of every hearing, runs the
same judge / State-counsel pipeline over it, and lets a case adjourn and resume like a real appeal. Step 1 of
obsidian-vault/raw/Courtroom-Adjudication.md: later steps add the argument register, concessions, issue record and
a rule-based verdict on top of this store.
"""
from __future__ import annotations

import asyncio
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Awaitable, Callable, Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, field_validator

from . import owners
from .bilingual import is_urdu
from .cases import CaseEngine, CaseNotFound
from .models import AgentReply, DiarySessionRequest, RoundId, Side, Speaker, TranscriptTurn
from .monitoring import ExecutionMonitor
from .issues import BenchQuestion, IssueState, issue_memory, pending_direction
from .register import ArgumentEntry, Concession, case_memory
from .verdict import Verdict, VerdictEnglish

ROUNDS: list[RoundId] = ["opening", "grounds", "bench", "response_rebuttal", "closing_order"]
ROUND_LABELS = {"opening": "opening submissions", "grounds": "grounds of appeal", "bench": "questions from the bench",
                "response_rebuttal": "the State's response and rebuttal", "closing_order": "closing submissions"}
# The models read the case memory (argument register, concessions) plus the most recent turns, so early points of a
# long, multi-hearing case are not lost to the transcript window (SessionRequest caps a transcript at 60 turns).
MODEL_WINDOW = 24

Reply = Callable[[DiarySessionRequest, CaseEngine], Awaitable[AgentReply]]
# (diary, checked English reply) -> the reply in Urdu, or None when the translation fails its checks (bilingual.py)
Translate = Callable[["CaseDiary", str], Awaitable[str | None]]

REPEAT_SHARE = 0.5  # this much of a reply copied from earlier bench replies counts as repeating itself
REPEAT_NOTE = ("Your previous draft repeated an earlier bench reply. Answer only what counsel's latest submission actually says; "
               "do not rebut claims it did not make.")
NOTHING_NEW = ("Counsel, the bench has nothing to add to its earlier observations. Identify the record fact or packet authority "
               "in your latest submission on which you rely.")


def _repeats(text: str, earlier: list[str]) -> bool:
    """True when most of a reply is sentences the bench has already spoken, word for word."""
    split = lambda value: [" ".join(part.split()).casefold() for part in re.split(r"(?<=[.?!;])\s+", value) if part.strip()]
    said = {sentence for reply in earlier for sentence in split(reply)}
    sentences = split(text)
    return bool(sentences) and sum(len(item) for item in sentences if item in said) >= REPEAT_SHARE * sum(len(item) for item in sentences)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class DiaryTurn(BaseModel):
    speaker: Speaker
    kind: Literal["submission", "reply", "recap"]
    text: str
    round: RoundId
    hearing: int
    at: str
    citations: list[str] = []
    speaker_name: str | None = None
    english: str | None = None  # a judge reply or recap shown in Urdu: the checked English it was translated from (D-406, D-407)


class CounselAssignment(BaseModel):
    """Named practice-team slot. Identity is supplied by the client, not treated as authentication."""
    name: str = Field(min_length=2, max_length=80)
    side: Side
    role: Literal["lead", "second"] = "lead"

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = " ".join(value.split())
        if not value: raise ValueError("counsel name cannot be blank")
        return value


class Hearing(BaseModel):
    number: int
    opened_at: str
    closed_at: str | None = None
    adjournment_note: str | None = None


class CaseDiary(BaseModel):
    diary_id: str
    owner: str = ""  # whose device began it (D-467): a hash, never the key
    case_id: str = "ahmed_appeal"  # the built-in appeal or a user-built practice case (cases.py)
    user_side: Side
    status: Literal["in_hearing", "adjourned", "arguments_closed", "decided"] = "in_hearing"
    round: RoundId = "opening"
    hearings: list[Hearing]
    turns: list[DiaryTurn] = []
    arguments: list[ArgumentEntry] = []
    concessions: list[Concession] = []
    indexed_turns: list[int] = []  # counsel turns already on the argument register
    issues: list[IssueState] = []
    bench_questions: list[BenchQuestion] = []
    verdict: Verdict | None = None
    team: list[CounselAssignment] = []
    turn_seconds: int = Field(default=300, ge=30, le=1800)
    turn_deadline: str | None = None
    created_at: str
    updated_at: str


class DiarySummary(BaseModel):
    diary_id: str
    case_id: str = "ahmed_appeal"
    user_side: Side
    status: str
    round: RoundId
    hearing_count: int
    turn_count: int
    updated_at: str


class CreateDiaryRequest(BaseModel):
    user_side: Side = "appellant"
    case_id: str = Field(default="ahmed_appeal", pattern=r"^[a-z0-9_]{3,40}$")
    team: list[CounselAssignment] = Field(default=[], max_length=4)
    turn_seconds: int = Field(default=300, ge=30, le=1800)


class SubmitTurnRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    advance: bool = True  # False keeps the exchange going within the current round
    speaker_name: str | None = Field(default=None, max_length=80)

    @field_validator("text")
    @classmethod
    def no_blank_text(cls, value: str) -> str:
        if not value.strip(): raise ValueError("text cannot be blank")
        return value.strip()

    @field_validator("speaker_name")
    @classmethod
    def clean_speaker_name(cls, value: str | None) -> str | None:
        return " ".join(value.split()) if value and value.strip() else None


class AdjournRequest(BaseModel):
    note: str | None = Field(default=None, max_length=500)


class DiaryUpdate(BaseModel):
    diary: CaseDiary
    new_turns: list[DiaryTurn]
    new_arguments: list[ArgumentEntry] = []
    new_concessions: list[Concession] = []
    indexing_pending: bool = False  # the submission is being added to the register in the background


def _shorten(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "…"


def recap(diary: CaseDiary, previous: Hearing) -> str:
    """Deterministic recap from the stored record only (no model call, so nothing can be invented)."""
    last_submission = next((turn.text for turn in reversed(diary.turns) if turn.speaker == "student"), None)
    last_judge = next((turn.english or turn.text for turn in reversed(diary.turns) if turn.speaker == "judge" and turn.kind == "reply"), None)
    opened = (previous.closed_at or previous.opened_at)[:10]
    parts = [f"Hearing {len(diary.hearings)}. When the Court last rose on {opened}, the appeal was at the stage of {ROUND_LABELS[diary.round]}."]
    if last_submission: parts.append(f"Learned counsel had submitted: “{_shorten(last_submission, 220)}”")
    open_questions = [question for question in diary.bench_questions if question.status == "open"]
    if open_questions:
        for question in open_questions[-2:]:
            kind = "question" if question.text.endswith("?") else "direction"
            parts.append(f"The Court's {kind} on {question.issue_id.replace('_', ' ')} remains pending: “{question.text}”")
    elif not diary.bench_questions:  # diaries from before bench notes
        pending = pending_direction(last_judge) if last_judge else None
        if pending: parts.append(f"The Court's {'question' if pending.endswith('?') else 'direction'} remains pending: “{pending}”")
    if previous.adjournment_note: parts.append(f"The matter was adjourned {previous.adjournment_note.rstrip('.')}.")
    open_arguments = [entry for entry in diary.arguments if entry.status == "unanswered"]
    if open_arguments:
        listed = "; ".join(f"{entry.id} ({entry.issue_id.replace('_', ' ')}): {_shorten(entry.claim, 90)}" for entry in open_arguments[-3:])
        parts.append(f"Unanswered submissions on record: {listed}.")
    if diary.concessions: parts.append(f"{len(diary.concessions)} concession(s) are recorded and bind the party that made them.")
    assessed = [issue for issue in diary.issues if issue.status != "open"]
    if assessed:
        labels = {"established": "established", "not_established": "not established"}
        parts.append("On the issues so far: " + "; ".join(f"{issue.issue_id.replace('_', ' ')}: {labels[issue.status]}" for issue in assessed) + ".")
    parts.append("Counsel may continue.")
    return " ".join(parts)


class DiaryStore:
    def __init__(self, directory: Path, reply: Reply, monitor: ExecutionMonitor, engines: Callable[[str], CaseEngine],
                 translate: Translate | None = None) -> None:
        """engines(case_id) gives the case's packet, register, assessor and verdict writer (raises CaseNotFound);
        translate puts the bench's checked English (a reply, the recap, the verdict's pieces) into Urdu when counsel last
        wrote in Urdu (None: the bench speaks English)."""
        self.directory = directory; self.directory.mkdir(parents=True, exist_ok=True)
        self.reply = reply; self.monitor = monitor; self.engines = engines; self.translate = translate
        self.locks: dict[str, asyncio.Lock] = {}; self.pending: dict[str, asyncio.Task] = {}

    def _path(self, diary_id: str) -> Path:
        if not re.fullmatch(r"[0-9a-f]{32}", diary_id): raise KeyError(diary_id)
        return self.directory / f"{diary_id}.json"

    def get(self, diary_id: str) -> CaseDiary:
        path = self._path(diary_id)
        if not path.is_file(): raise KeyError(diary_id)
        diary = CaseDiary.model_validate_json(path.read_text(encoding="utf-8"))
        if not owners.reachable(diary.owner): raise KeyError(diary_id)  # another's diary is not found either
        self.engines(diary.case_id).assessor.ensure_issues(diary)  # diaries from before the issue record get every issue as "open"
        return diary

    def _save(self, diary: CaseDiary) -> None:
        diary.updated_at = _now(); path = self._path(diary.diary_id); temporary = path.with_suffix(".tmp")
        temporary.write_text(diary.model_dump_json(indent=1), encoding="utf-8"); os.replace(temporary, path)  # atomic

    def list(self) -> list[DiarySummary]:
        diaries = []
        for path in sorted(self.directory.glob("*.json")):
            try: diary = CaseDiary.model_validate_json(path.read_text(encoding="utf-8"))
            except ValueError: continue
            if diary.owner != owners.caller(): continue
            diaries.append(DiarySummary(diary_id=diary.diary_id, case_id=diary.case_id, user_side=diary.user_side, status=diary.status, round=diary.round,
                                        hearing_count=len(diary.hearings), turn_count=len(diary.turns), updated_at=diary.updated_at))
        return sorted(diaries, key=lambda item: item.updated_at, reverse=True)

    @staticmethod
    def _deadline(seconds: int) -> str:
        return (datetime.now(timezone.utc) + timedelta(seconds=seconds)).isoformat(timespec="seconds")

    def create(self, user_side: Side, case_id: str = "ahmed_appeal", team: list[CounselAssignment] | None = None,
               turn_seconds: int = 300) -> CaseDiary:
        engine = self.engines(case_id); now = _now()
        team = team or [CounselAssignment(name=f"Lead {user_side} counsel", side=user_side, role="lead"),
                        CounselAssignment(name=f"Second {user_side} counsel", side=user_side, role="second")]
        names = [member.name.casefold() for member in team]
        if len(names) != len(set(names)): raise ValueError("each practice-team counsel needs a distinct name")
        if not any(member.side == user_side for member in team): raise ValueError("the practice team must include counsel for the selected side")
        diary = CaseDiary(diary_id=uuid4().hex, owner=owners.caller(), case_id=case_id, user_side=user_side, hearings=[Hearing(number=1, opened_at=now)],
                          team=team, turn_seconds=turn_seconds, turn_deadline=self._deadline(turn_seconds), created_at=now, updated_at=now)
        engine.assessor.ensure_issues(diary); self._save(diary)
        self.monitor.record("diary.created", diary_id=diary.diary_id, case_id=case_id, user_side=user_side)
        return diary

    def delete_for_case(self, case_id: str) -> int:
        """Remove every diary of a deleted user case (its hearings cannot run without the case)."""
        removed = 0
        for path in self.directory.glob("*.json"):
            try: diary = CaseDiary.model_validate_json(path.read_text(encoding="utf-8"))
            except ValueError: continue
            if diary.case_id == case_id: path.unlink(); self.pending.pop(diary.diary_id, None); removed += 1
        return removed

    def _turn(self, diary: CaseDiary, speaker: Speaker, kind: str, text: str, citations: list[str] | None = None,
              speaker_name: str | None = None, english: str | None = None) -> DiaryTurn:
        return DiaryTurn(speaker=speaker, kind=kind, text=text, round=diary.round, hearing=diary.hearings[-1].number, at=_now(),
                         citations=citations or [], speaker_name=speaker_name, english=english)

    @staticmethod
    def _counsel_in_urdu(diary: CaseDiary) -> bool:
        """The bench answers in the language counsel last used (D-406, D-407)."""
        return is_urdu(next((turn.text for turn in reversed(diary.turns) if turn.speaker == "student"), ""))

    async def _verdict_in_urdu(self, diary: CaseDiary) -> None:
        """Each piece of the verdict, decided and checked in English, shown in Urdu; a piece whose translation fails its
        checks stays English. The outcome, findings and provision are untouched (D-407)."""
        verdict = diary.verdict
        english = VerdictEnglish(order=verdict.order, explanation=verdict.explanation, review_status=verdict.review_status,
                                 reasons=[reason.text for reason in verdict.reasons], feedback=list(verdict.feedback))
        pieces = [english.order, english.explanation, english.review_status, *english.reasons, *english.feedback]
        urdu = await asyncio.gather(*(self.translate(diary, piece) for piece in pieces))
        shown = [translated or piece for translated, piece in zip(urdu, pieces)]
        verdict.order, verdict.explanation, verdict.review_status = shown[:3]
        for reason, text in zip(verdict.reasons, shown[3:3 + len(english.reasons)]): reason.text = text
        verdict.feedback = shown[3 + len(english.reasons):]
        verdict.english = english
        self.monitor.record("verdict.translated", diary_id=diary.diary_id, pieces=len(pieces), translated=sum(item is not None for item in urdu))

    async def _ask(self, diary: CaseDiary, prompt_version: str) -> DiaryTurn:
        # The bench drafts in English, so it reads its own earlier Urdu replies in the English they were checked in.
        window = [TranscriptTurn(speaker=turn.speaker, text=turn.english or turn.text) for turn in diary.turns[-MODEL_WINDOW:]]
        memory = {**case_memory(diary), **issue_memory(diary)}

        async def ask(transcript: list[TranscriptTurn], case: dict) -> tuple[AgentReply, str]:
            reply = await self.reply(DiarySessionRequest(case_id=diary.case_id, user_side=diary.user_side, round=diary.round, transcript=transcript,
                                                         prompt_version=prompt_version, case_memory=case), self.engines(diary.case_id))
            return reply, reply.text.replace("**", "")  # the local model sometimes bolds words in Markdown; the courtroom shows plain speech

        reply, text = await ask(window, memory)
        citations = [citation.id for citation in reply.citations]
        earlier = [turn.english or turn.text for turn in diary.turns if turn.speaker == "judge" and turn.kind == "reply"]
        # Judge only: State counsel speaks reviewed packet arguments, which are fixed text.
        if reply.speaker == "judge" and _repeats(text, earlier):
            self.monitor.record("diary.reply.repeated", diary_id=diary.diary_id, attempt=1)
            # Generation is deterministic and copies its own earlier replies, so retry without them in view.
            reply, text = await ask([turn for turn in window if turn.speaker != "judge"],
                                    {**memory, "open_bench_questions": [{"id": item["id"], "issue_id": item["issue_id"]} for item in memory["open_bench_questions"]],
                                     "note": REPEAT_NOTE})
            citations = [citation.id for citation in reply.citations]
            if _repeats(text, earlier):
                self.monitor.record("diary.reply.repeated", diary_id=diary.diary_id, attempt=2)
                text, citations = NOTHING_NEW, []
        if reply.speaker == "judge" and self.translate is not None and self._counsel_in_urdu(diary) and not is_urdu(text):
            urdu = await self.translate(diary, text)  # None: the translation failed its checks and the English stands
            if urdu: return self._turn(diary, reply.speaker, "reply", urdu, citations, english=text)
        return self._turn(diary, reply.speaker, "reply", text, citations)

    # ---- register indexing ------------------------------------------------------------------------------------------
    # Indexing a submission is a model call about as slow as a judge reply on modest hardware, so counsel gets the judge's
    # reply first and the turn is indexed in the background. Every later operation on the diary (next submission,
    # adjournment, a GET with wait=true) first settles any pending indexing, and after a restart any unindexed counsel
    # turn is caught up, so the register is always complete before anything reads it.
    def _lock(self, diary_id: str) -> asyncio.Lock:
        return self.locks.setdefault(diary_id, asyncio.Lock())

    @staticmethod
    def _unindexed(diary: CaseDiary) -> list[int]:
        return [index for index, turn in enumerate(diary.turns) if turn.speaker in ("student", "state_counsel") and index not in diary.indexed_turns]

    async def _index(self, diary: CaseDiary, turn_index: int) -> None:
        engine = self.engines(diary.case_id)
        arguments, _ = await engine.register.index_turn(diary, turn_index)
        engine.assessor.mark_answered(diary, arguments)
        # The opponent's packet reply can answer an argument, but must not itself rewrite a judicial issue finding.
        # Assessment follows the student's supported submission and remains constrained by the packet record.
        if diary.turns[turn_index].speaker == "student": await engine.assessor.assess(diary, arguments, turn_index)
        diary.indexed_turns.append(turn_index)

    async def settle(self, diary_id: str) -> CaseDiary:
        """Wait for background indexing, then index anything still missing (e.g. after a restart); returns the diary."""
        task = self.pending.get(diary_id)
        if task is not None: await task
        async with self._lock(diary_id):
            diary = self.get(diary_id)
            missing, caught_up = self._unindexed(diary), []
            for turn_index in missing:
                try:
                    await self._index(diary, turn_index); caught_up.append(turn_index)
                except Exception as exc:  # never let a register fault block the hearing; the turn stays unindexed for a later retry
                    self.monitor.record("diary.register.index_failed", diary_id=diary_id, turn=turn_index, error=f"{type(exc).__name__}: {exc}")
            if caught_up: self._save(diary); self.monitor.record("diary.register.caught_up", diary_id=diary_id, turns=caught_up)
            return diary

    async def _index_in_background(self, diary_id: str) -> None:
        try:
            async with self._lock(diary_id):
                diary = self.get(diary_id)
                for turn_index in self._unindexed(diary): await self._index(diary, turn_index)
                self._save(diary)
        except Exception as exc:  # the next settle() retries; the hearing itself is already saved
            self.monitor.record("diary.register.background_failed", diary_id=diary_id, error=f"{type(exc).__name__}: {exc}")
        finally:
            self.pending.pop(diary_id, None)

    # ---- hearing operations ------------------------------------------------------------------------------------------
    async def submit(self, diary_id: str, request: SubmitTurnRequest) -> DiaryUpdate:
        await self.settle(diary_id)
        async with self._lock(diary_id):
            diary = self.get(diary_id)
            if diary.status == "adjourned": raise ValueError("the case is adjourned; resume it before submitting")
            if diary.status in ("arguments_closed", "decided"): raise ValueError("arguments are closed in this case")
            if diary.turn_deadline and datetime.now(timezone.utc) > datetime.fromisoformat(diary.turn_deadline):
                raise ValueError("the oral-submission time limit has expired; adjourn or begin a new practice hearing")
            permitted = [member.name for member in diary.team if member.side == diary.user_side]
            prior_submissions = sum(turn.speaker == "student" for turn in diary.turns)
            speaker_name = request.speaker_name or permitted[prior_submissions % len(permitted)]
            if speaker_name not in permitted: raise ValueError("speaker_name is not assigned to the selected practice side")
            # Work on the loaded copy; nothing is saved unless every judge / State-counsel call succeeds.
            start, arguments_before, concessions_before = len(diary.turns), len(diary.arguments), len(diary.concessions)
            diary.turns.append(self._turn(diary, "student", "submission", request.text, speaker_name=speaker_name))
            # An appellant should face an actual opposing advocate in every round, including closing submissions.
            # state_v1 selects only a packet-authored State argument; it cannot invent facts or authorities.
            if diary.user_side == "appellant":
                diary.turns.append(await self._ask(diary, "state_v1"))
            diary.turns.append(await self._ask(diary, "judge_v1"))
            self.engines(diary.case_id).assessor.record_question(diary, len(diary.turns) - 1)
            if request.advance:
                if diary.round == ROUNDS[-1]: diary.status = "arguments_closed"
                else:
                    diary.round = ROUNDS[ROUNDS.index(diary.round) + 1]
            # Model latency is not student speaking time. Start the next clock only after the Court has replied.
            diary.turn_deadline = None if diary.status == "arguments_closed" else self._deadline(diary.turn_seconds)
            self._save(diary)
            background = bool(self._unindexed(diary))
            self.monitor.record("diary.turn", diary_id=diary_id, round=diary.round, status=diary.status, new_turns=len(diary.turns) - start,
                                total_turns=len(diary.turns), new_arguments=len(diary.arguments) - arguments_before, indexing_in_background=background)
        if background: self.pending[diary_id] = asyncio.create_task(self._index_in_background(diary_id))
        return DiaryUpdate(diary=diary, new_turns=diary.turns[start:], new_arguments=diary.arguments[arguments_before:],
                           new_concessions=diary.concessions[concessions_before:], indexing_pending=background)

    async def adjourn(self, diary_id: str, note: str | None) -> CaseDiary:
        await self.settle(diary_id)
        async with self._lock(diary_id):
            diary = self.get(diary_id)
            if diary.status != "in_hearing": raise ValueError("only a case in hearing can be adjourned")
            diary.hearings[-1].closed_at = _now(); diary.hearings[-1].adjournment_note = note; diary.status = "adjourned"
            self._save(diary); self.monitor.record("diary.adjourned", diary_id=diary_id, hearing=diary.hearings[-1].number)
            return diary

    async def resume(self, diary_id: str) -> DiaryUpdate:
        await self.settle(diary_id)  # the recap lists the register, so it must be complete
        async with self._lock(diary_id):
            diary = self.get(diary_id)
            if diary.status != "adjourned": raise ValueError("only an adjourned case can be resumed")
            previous = diary.hearings[-1]
            diary.hearings.append(Hearing(number=previous.number + 1, opened_at=_now())); diary.status = "in_hearing"
            diary.turn_deadline = self._deadline(diary.turn_seconds)
            text = recap(diary, previous); english = None
            if self.translate is not None and self._counsel_in_urdu(diary):
                urdu = await self.translate(diary, text)  # counsel's quoted Urdu comes back verbatim; None: the English stands
                if urdu: text, english = urdu, text
            start = len(diary.turns); diary.turns.append(self._turn(diary, "judge", "recap", text, english=english))
            self._save(diary); self.monitor.record("diary.resumed", diary_id=diary_id, hearing=diary.hearings[-1].number)
            return DiaryUpdate(diary=diary, new_turns=diary.turns[start:])

    async def deliver_verdict(self, diary_id: str) -> CaseDiary:
        """Decide the appeal once arguments are closed: rules over the complete issue record, then reasons."""
        await self.settle(diary_id)  # the verdict must see every argument and issue change
        async with self._lock(diary_id):
            diary = self.get(diary_id)
            if diary.verdict is not None: return diary  # delivered once; asking again returns the same judgment
            if diary.status != "arguments_closed": raise ValueError("the verdict is delivered only after closing submissions")
            writer = self.engines(diary.case_id).writer
            if writer.rules is None: raise ValueError(f"no decision rules are configured for case {diary.case_id}")
            diary.verdict = await writer.deliver(diary); diary.status = "decided"
            if self.translate is not None and self._counsel_in_urdu(diary): await self._verdict_in_urdu(diary)
            self._save(diary)
            return diary


def create_diary_router(store: DiaryStore) -> APIRouter:
    router = APIRouter(prefix="/diaries", tags=["case diary"])

    async def guarded(operation):
        try: return await operation()
        except CaseNotFound: raise HTTPException(404, "Case not found")
        except KeyError: raise HTTPException(404, "Case diary not found")
        except ValueError as exc: raise HTTPException(409, str(exc))

    async def read(diary_id: str) -> CaseDiary: return store.get(diary_id)

    @router.post("", response_model=CaseDiary)
    async def create(body: CreateDiaryRequest) -> CaseDiary:
        async def make() -> CaseDiary: return store.create(body.user_side, body.case_id, body.team, body.turn_seconds)
        return await guarded(make)

    @router.get("", response_model=list[DiarySummary])
    async def list_diaries() -> list[DiarySummary]: return store.list()

    @router.get("/{diary_id}", response_model=CaseDiary)
    async def get(diary_id: str, wait: bool = False) -> CaseDiary:
        """wait=true returns only once the argument register includes every turn so far."""
        return await guarded(lambda: store.settle(diary_id) if wait else read(diary_id))

    @router.post("/{diary_id}/turns", response_model=DiaryUpdate)
    async def submit(diary_id: str, body: SubmitTurnRequest) -> DiaryUpdate: return await guarded(lambda: store.submit(diary_id, body))

    @router.post("/{diary_id}/adjourn", response_model=CaseDiary)
    async def adjourn(diary_id: str, body: AdjournRequest) -> CaseDiary: return await guarded(lambda: store.adjourn(diary_id, body.note))

    @router.post("/{diary_id}/verdict", response_model=CaseDiary)
    async def verdict(diary_id: str) -> CaseDiary: return await guarded(lambda: store.deliver_verdict(diary_id))

    @router.post("/{diary_id}/resume", response_model=DiaryUpdate)
    async def resume(diary_id: str) -> DiaryUpdate: return await guarded(lambda: store.resume(diary_id))

    return router
