"""Issue record and bench notes for the case diary (step 3 of obsidian-vault/raw/Courtroom-Adjudication.md).

Issue record: every packet issue starts "open". A status changes only on a registered argument that carries verifiable
support, a packet authority it cites or real overlap with the agreed-record passage for that issue, and only in the
direction its side can move it: the State carries the burden, so its arguments can establish an issue and the
appellant's can show it is not established. Every change is logged with its basis.

How a supported argument is assessed:
1. Appellant arguments that raise one of the issue's reviewed evidentiary limits (the packet's own statement of what
   the record cannot prove) show the issue is not established; the reason is quoted from the packet, no model call.
2. Otherwise the model answers one yes/no question: does the argument, on the quoted record, show a material gap in
   the State's proof (appellant) / prove the issue despite its limits (State)? Small local models proved unreliable at
   open-ended "what is the status" judgements (they kept every issue open) but answer a focused question well.
Unsupported submissions never reach the model; a failed or invalid answer changes nothing.
An Urdu argument is compared and assessed through its checked English rendering (ArgumentEntry.english, D-406); the
English record has no Urdu words to share, so before D-406 every Urdu submission read as unsupported.

Bench notes: each judge reply's question (or explicit direction to counsel, "Counsel, identify ...") is recorded, filed
under an issue, and marked answered only by a later argument on that issue.
"""
from __future__ import annotations

import re
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, Field

from .case_rag import record_passages
from .llm import LLMClient, LLMUnavailable
from .models import Side
from .monitoring import ExecutionMonitor
from .packet import CasePacket, PacketError
from .register import ArgumentEntry, ArgumentRegister, _words

if TYPE_CHECKING:
    from .diary import CaseDiary

IssueStatus = Literal["open", "established", "not_established"]
MIN_RECORD_OVERLAP = 3  # shared content words with a record passage before an argument counts as record support
MIN_LIMIT_OVERLAP = 3   # shared content words with a reviewed evidentiary limit before an argument counts as raising it
GENERATION = {"temperature": 0, "seed": 7, "num_predict": 160}
TARGET: dict[Side, IssueStatus] = {"state": "established", "appellant": "not_established"}
# Party and courtroom labels occur in nearly every submission and limit ("the appellant's photograph", "the complainant
# was shown ..."), so they never count towards an overlap: a live run filed "the parade identification ... cannot
# sustain the conviction" as raising the photograph limit on "appellant" + "parade" + "identification" alone.
GENERIC_STEMS = {"appel", "compl", "accus", "state", "court", "prose", "respo", "couns", "learn", "submi", "trial", "recor", "convi"}


def _stems(text: str) -> set[str]:
    """Content words cut to a 5-letter stem, so "recovered" meets "recovery" and "identified" meets "identification"."""
    return {word[:5] for word in _words(text)} - GENERIC_STEMS


DIRECTION = re.compile(r"^Counsel,\s+(?:please\s+)?(?:identify|explain|address|show|tell|state|point|clarify|confirm|indicate|answer|deal with|take the court)\b", re.I)


class IssueChange(BaseModel):
    turn: int
    hearing: int
    from_status: IssueStatus
    to_status: IssueStatus
    argument_ids: list[str]
    record_refs: list[str] = []
    authority_ids: list[str] = []
    reason: str
    method: Literal["packet", "model", "scripted"]


class IssueState(BaseModel):
    issue_id: str
    question: str
    status: IssueStatus = "open"
    history: list[IssueChange] = []


class BenchQuestion(BaseModel):
    id: str
    issue_id: str
    text: str
    turn: int
    hearing: int
    status: Literal["open", "answered"] = "open"
    answered_by: list[str] = []


class IssueJudgement(BaseModel):
    answer: bool                      # appellant: a material gap is shown; State: the issue is proved despite its limits
    argument_ids: list[str] = Field(default=[], max_length=8)
    reason: str = Field(default="", max_length=500)


def pending_direction(text: str) -> str | None:
    """The bench's last question, or failing that an explicit direction to counsel ("Counsel, identify ...").
    A "Counsel, your submission is supported ..." assessment is not a question and is not recorded."""
    sentences = [sentence.strip() for sentence in re.split(r"(?<=[.?!])\s+", text) if sentence.strip()]
    questions = [sentence for sentence in sentences if sentence.endswith("?")]
    if questions: return questions[-1]
    return next((sentence for sentence in sentences if DIRECTION.match(sentence)), None)


class IssueAssessor:
    def __init__(self, packet: CasePacket, client: LLMClient, monitor: ExecutionMonitor, register: ArgumentRegister, system_prompt: str,
                 assessable: list[str] | None = None) -> None:
        self.packet = packet; self.client = client; self.monitor = monitor; self.register = register; self.system_prompt = system_prompt
        # Only the links the case's decision rules rest on are argued to a status ("reasonable_doubt" and "relief" follow from them).
        self.assessable = [issue_id for issue_id in packet.issues if assessable is None or issue_id in assessable]
        self.record = record_passages(packet)

    # ---- setup -------------------------------------------------------------------------------------------------------
    def ensure_issues(self, diary: "CaseDiary") -> None:
        known = {issue.issue_id for issue in diary.issues}
        diary.issues += [IssueState(issue_id=issue_id, question=self.packet.issues[issue_id]["question"]) for issue_id in self.assessable if issue_id not in known]

    # ---- bench notes -------------------------------------------------------------------------------------------------
    def record_question(self, diary: "CaseDiary", turn_index: int) -> BenchQuestion | None:
        turn = diary.turns[turn_index]; text = pending_direction(turn.english or turn.text)  # an Urdu reply's checked English (D-406)
        if not text: return None
        if any(" ".join(question.text.split()).casefold() == " ".join(text.split()).casefold() for question in diary.bench_questions):
            return None  # the bench repeating itself is not a new question
        question = BenchQuestion(id=f"Q-{len(diary.bench_questions) + 1}", issue_id=self.register.issue_for(text, self.register.cited_authorities(text)),
                                 text=text, turn=turn_index, hearing=turn.hearing)
        diary.bench_questions.append(question)
        return question

    @staticmethod
    def mark_answered(diary: "CaseDiary", arguments: list[ArgumentEntry]) -> list[BenchQuestion]:
        answered = []
        for question in diary.bench_questions:
            if question.status != "open": continue
            replies = [entry.id for entry in arguments if entry.issue_id == question.issue_id and entry.turn > question.turn]
            if replies: question.status = "answered"; question.answered_by += replies; answered.append(question)
        return answered

    # ---- issue record ------------------------------------------------------------------------------------------------
    def support(self, entry: ArgumentEntry) -> tuple[list[str], list[str]]:
        """(record refs, authorities) that an argument verifiably relies on for its own issue."""
        issue = self.packet.issues[entry.issue_id]; stems = _stems(entry.english or entry.quote)
        refs = [reference for reference in issue["record_refs"] if len(stems & _stems(self.record.get(reference, ""))) >= MIN_RECORD_OVERLAP]
        return refs, list(entry.authority_ids)

    def raised_limit(self, entry: ArgumentEntry) -> str | None:
        """The issue's reviewed evidentiary limit that the argument raises, if any (best vocabulary match)."""
        stems = _stems(entry.english or entry.quote)
        scored = [(len(stems & _stems(limit)), limit) for limit in self.packet.issues[entry.issue_id].get("evidentiary_limits", [])]
        best = max(scored, default=(0, None))
        return best[1] if best[0] >= MIN_LIMIT_OVERLAP else None

    async def assess(self, diary: "CaseDiary", arguments: list[ArgumentEntry], turn_index: int) -> list[IssueChange]:
        self.ensure_issues(diary)
        changes = []
        for issue_id in dict.fromkeys(entry.issue_id for entry in arguments):
            if issue_id not in self.assessable: continue
            supported = {entry.id: self.support(entry) for entry in arguments if entry.issue_id == issue_id}
            supported = {argument_id: basis for argument_id, basis in supported.items() if basis[0] or basis[1]}
            if not supported: continue  # nothing verifiable was said on this issue: its status cannot move
            candidates = [entry for entry in arguments if entry.id in supported]
            state = next(issue for issue in diary.issues if issue.issue_id == issue_id)
            target = TARGET[candidates[0].side]  # one turn = one speaker
            if state.status == target: continue  # already where this side can move it
            change = self._packet_limit(diary, state, candidates, supported, turn_index) if target == "not_established" else None
            if change is None: change = await self._ask(diary, state, candidates, supported, turn_index, target)
            if change: changes.append(change)
        return changes

    def _packet_limit(self, diary: "CaseDiary", state: IssueState, candidates: list[ArgumentEntry], supported: dict, turn_index: int) -> IssueChange | None:
        raising = [(entry, limit) for entry in candidates if (limit := self.raised_limit(entry))]
        if not raising: return None
        used = [entry.id for entry, _ in raising]
        return self._apply(diary, state, "not_established", used, supported, turn_index, f"On the fixed record: {raising[0][1]}", "packet")

    async def _ask(self, diary: "CaseDiary", state: IssueState, candidates: list[ArgumentEntry], supported: dict, turn_index: int, target: IssueStatus) -> IssueChange | None:
        issue_id = state.issue_id; packet_issue = self.packet.issues[issue_id]; burden = self.packet.burden_map["issues"].get(issue_id, {})
        side = candidates[0].side
        question = ("Read strictly against the quoted record, the evidentiary limits and the standing burden: do these arguments show a "
                    "material gap in the State's proof on this issue that the State has not filled?") if side == "appellant" else (
                   "Read strictly against the quoted record and the evidentiary limits: do these arguments prove this issue beyond "
                   "reasonable doubt despite its evidentiary limits?")
        payload = {
            "task": "assess_issue",
            "issue": {"id": issue_id, "question": packet_issue["question"], "must_establish": burden.get("must_establish"),
                      "failure_consequence": burden.get("failure_consequence"), "evidentiary_limits": packet_issue.get("evidentiary_limits", [])},
            "standing_burden": self.packet.burden_map["standing_burden"]["rule"],
            "arguments": [{"id": entry.id, "side": entry.side, "quote": entry.quote, **({"english_rendering": entry.english} if entry.english else {}),
                           "authority_ids": supported[entry.id][1],
                           "record": {reference: self.record[reference] for reference in supported[entry.id][0]}} for entry in candidates],
            "concessions_on_issue": [{"side": item.side, "quote": item.quote} for item in diary.concessions if item.issue_id == issue_id],
            "question": question,
            "generation": GENERATION,
            "mandatory_action": ("Answer the question with answer true or false. List the argument ids you relied on and give a reason of one "
                                 "sentence tied to a named record fact. Confidence and repetition are not evidence."),
        }
        try:
            result = await self.client.generate(self.system_prompt, payload, IssueJudgement)
            judgement = IssueJudgement.model_validate(result.data)
        except (LLMUnavailable, ValueError) as exc:
            self.monitor.record("issues.model.failed", diary_id=diary.diary_id, issue_id=issue_id, error=f"{type(exc).__name__}: {exc}")
            return None  # safe default: no change without a checked assessment
        used = [argument_id for argument_id in dict.fromkeys(judgement.argument_ids) if argument_id in supported] or list(supported)
        reason = self._clean_reason(judgement.reason)
        if not judgement.answer or not reason:
            self.monitor.record("issues.judgement.no_change", diary_id=diary.diary_id, issue_id=issue_id, answer=judgement.answer,
                                reason="question answered no" if not judgement.answer else "reason missing or cites outside the packet")
            return None
        return self._apply(diary, state, target, used, supported, turn_index, reason, "scripted" if self.client.mode == "scripted" else "model")

    def _apply(self, diary: "CaseDiary", state: IssueState, to_status: IssueStatus, used: list[str], supported: dict, turn_index: int,
               reason: str, method: str) -> IssueChange:
        change = IssueChange(turn=turn_index, hearing=diary.turns[turn_index].hearing, from_status=state.status, to_status=to_status,
                             argument_ids=used, record_refs=sorted({ref for argument_id in used for ref in supported[argument_id][0]}),
                             authority_ids=sorted({ref for argument_id in used for ref in supported[argument_id][1]}), reason=reason, method=method)
        state.status = to_status; state.history.append(change)
        self.monitor.record("issues.changed", diary_id=diary.diary_id, issue_id=state.issue_id, from_status=change.from_status,
                            to_status=change.to_status, argument_ids=used, method=method)
        return change

    def _clean_reason(self, reason: str) -> str | None:
        if not reason.strip(): return None
        try: return self.packet.normalize_reply(self.packet.mark_statute_sections(reason.strip()))[0]
        except PacketError: return None


def issue_memory(diary: "CaseDiary") -> dict:
    return {"issues": [{"id": issue.issue_id, "status": issue.status} for issue in diary.issues],
            "open_bench_questions": [{"id": question.id, "issue_id": question.issue_id, "text": question.text}
                                     for question in diary.bench_questions if question.status == "open"][-5:]}
