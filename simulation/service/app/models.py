from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr, field_validator


RoundId = Literal["opening", "grounds", "bench", "response_rebuttal", "closing_order"]
Side = Literal["appellant", "state"]
Difficulty = Literal["low", "medium", "hard"]
Speaker = Literal["student", "judge", "state_counsel"]
StateArgumentId = Literal["motive_and_timing", "identification_weight", "cumulative_subject_to_links", "recovery_limited_weight", "appellate_disposition"]


class TranscriptTurn(BaseModel):
    speaker: Speaker
    text: str = Field(min_length=1, max_length=4000)

    @field_validator("text")
    @classmethod
    def no_blank_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("text cannot be blank")
        return value


class SessionRequest(BaseModel):
    case_id: Literal["ahmed_appeal"]
    user_side: Side
    round: RoundId
    transcript: list[TranscriptTurn] = Field(max_length=60)
    prompt_version: Literal["judge_v0", "judge_v1", "state_v1"]
    # Case-diary memory (argument register, concessions). Absent for the frozen study, whose payload is unchanged.
    case_memory: dict | None = None

    @field_validator("prompt_version")
    @classmethod
    def side_and_prompt_are_coherent(cls, value: str) -> str:
        return value


class DiarySessionRequest(SessionRequest):
    """A case-diary turn: any loaded case (the built-in appeal or a user-built practice case), never the study endpoint."""
    case_id: str  # type: ignore[assignment]


class CounselRequest(BaseModel):
    """One turn of the free-form State counsel (counsel.py) in any loaded case; the user appears for the appellant."""
    case_id: str
    transcript: list[TranscriptTurn] = Field(min_length=1, max_length=60)


# Whom the player is in the trial (D-429): counsel for either side, or the Judge, before whom two AI counsel argue.
Role = Literal["defence", "prosecution", "judge"]
HearingLength = Literal["short", "medium", "long"]


class CreateSessionRequest(BaseModel):
    case_id: str = Field(default="ahmed_appeal", pattern=r"^[a-z0-9_]{3,40}$")   # which trial (D-466): GET /sessions/cases lists them
    difficulty: Difficulty = "medium"
    role: Role = "defence"
    length: HearingLength = "short"


class Citation(BaseModel):
    id: str
    title: str
    citation: str
    source_url: str


class Authority(BaseModel):
    id: str
    title: str
    citation: str
    proposition: str


class ConsistencyCheckData(BaseModel):
    contradicts: bool
    explanation: str = Field(default="", max_length=300)


class RecordSupportCheckData(BaseModel):
    """Whether a proposed witness answer is supported by the supplied record passages only."""
    supported: bool
    explanation: str = Field(default="", max_length=300)


class LegalVerifierProblem(BaseModel):
    kind: Literal["SIDE", "AUTHORITY", "RECORD", "STANDARD"]
    quote: str = Field(min_length=1, max_length=400)


class LegalVerifierData(BaseModel):
    problems: list[LegalVerifierProblem] = Field(default_factory=list, max_length=12)


class AgentReplyData(BaseModel):
    speaker: Literal["judge", "state_counsel"]
    text: str = Field(
        min_length=1,
        max_length=6000,
        description="An original courtroom response that follows mandatory_action; never copy the student submission.",
    )


class StateReplyData(BaseModel):
    speaker: Literal["state_counsel"]
    argument_id: StateArgumentId = Field(
        description="Select exactly one ID from allowed_state_arguments; the server renders its packet-authored text.",
    )


class WitnessReplyData(BaseModel):
    answer: str = Field(min_length=1, max_length=700)
    answerable: bool
    record_refs: list[str] = Field(min_length=1, max_length=3)

    @field_validator("answer")
    @classmethod
    def concise_answer(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("answer cannot be blank")
        return value


class AgentReply(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    speaker: Literal["judge", "state_counsel"]
    text: str
    citations: list[Citation]
    prompt_version: str
    packet_version: str
    model: str
    model_digest: str
    provider: Literal["ollama", "google", "kaggle", "scripted"]
    mode: Literal["live", "scripted"]
    banner: str | None = None


class ScoreItem(BaseModel):
    transcript_quote: str = Field(min_length=1, max_length=1000)
    issue: str = Field(min_length=1, max_length=500)
    explanation: str = Field(min_length=1, max_length=2000)
    reference_id: str
    improvement: str = Field(min_length=1, max_length=1200)


RubricCriterion = Literal["clarity", "authorities", "rebuttal", "courtroom_manner", "structure"]


class RubricItem(BaseModel):
    criterion: RubricCriterion
    score: int = Field(ge=1, le=5)
    explanation: str = Field(min_length=1, max_length=700)
    next_step: str = Field(min_length=1, max_length=500)


class ScorecardData(BaseModel):
    items: list[ScoreItem] = Field(min_length=1, max_length=6)
    rubric: list[RubricItem] = Field(min_length=5, max_length=5)


class Scorecard(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    items: list[ScoreItem]
    rubric: list[RubricItem]
    prompt_version: str
    packet_version: str
    model: str
    model_digest: str
    provider: Literal["ollama", "google", "kaggle", "scripted"]
    mode: Literal["live", "scripted"]
    banner: str | None = None


class Readiness(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    ready: bool
    mode: str
    model: str
    model_digest: str | None = None
    provider: Literal["ollama", "google", "kaggle", "scripted"]
    detail: str
    host: str | None = None                        # D-419: where a tunnelled GPU session runs ("kaggle" or "modal")


ActionType = Literal["CALL_WITNESS", "ASK_QUESTION", "OBJECTION", "NO_OBJECTION", "PRESENT_EVIDENCE", "EXAMINE_EVIDENCE", "END_EXAMINATION", "SUBMIT_CLOSING", "PRESENT_CUSTOM_EXHIBIT",
                     # D-429: the wider trial. RULE and PUT_CIRCUMSTANCES and PRONOUNCE are the Judge's.
                     "NEXT_WITNESS", "GIVE_UP_WITNESS", "MOVE_ACQUITTAL", "CALL_DEFENCE_WITNESS", "NO_DEFENCE_EVIDENCE",
                     "RULE", "PUT_CIRCUMSTANCES", "PRONOUNCE"]

# Grounds State counsel may take against a defence question in cross-examination. LEADING is absent on
# purpose: leading questions may be asked in cross-examination (Qanun-e-Shahadat Order, Art. 138; D-409).
StateObjectionGround = Literal["NONE", "HEARSAY", "SPECULATION", "IRRELEVANT", "ARGUMENTATIVE"]


class StateObjectionData(BaseModel):
    """State counsel's live decision whether to object to a defence question before the witness answers."""
    objects: bool
    ground: StateObjectionGround
    line: str = Field(default="", max_length=300)


class ChiefObjectionData(BaseModel):
    """Opposing counsel's decision on a question the player puts to the player's own witness (D-429): there a leading
    question may be objected to (Articles 136 and 137), so the grounds differ from cross-examination's."""
    objects: bool
    ground: Literal["NONE", "LEADING", "HEARSAY", "SPECULATION", "IRRELEVANT", "ARGUMENTATIVE"]
    line: str = Field(default="", max_length=300)


class ObjectionRulingData(BaseModel):
    """The bench's live ruling on State counsel's objection. `reason` cites only as [QSO-n] markers."""
    sustained: bool
    ruling: str = Field(min_length=1, max_length=300)
    reason: str = Field(min_length=1, max_length=700)
    authority_ids: list[str] = Field(min_length=1, max_length=3)


Party = Literal["prosecution", "defence", "judge"]


class PendingQuestion(BaseModel):
    """A question an AI counsel or the Court has put to the witness and she has not yet answered. There is no clock
    (D-429): she answers when the question has been heard, and an objection may be taken at any moment, before the
    answer or after it."""
    id: str
    asked_by: Party
    phase: Literal["chief", "cross", "re"]
    text: str
    witness_id: str = "witness_01"
    # Kept for saved hearings and older clients; always 0 since D-429.
    window_seconds: int = 0


class AnsweredQuestion(BaseModel):
    """The last question answered, so an objection that comes after the answer can still be ruled on (D-429)."""
    id: str
    phase: Literal["chief", "cross", "re"]
    witness_id: str
    fact_ids: list[str] = Field(default_factory=list)
    flaw: str = "NONE"       # what lay against it, never shown before the time to object has passed
    objected: bool = False   # the player's objection to it has been ruled on


class RulingRequest(BaseModel):
    """An AI counsel's objection waiting on the player's ruling, when the player is the Judge (D-429)."""
    by: Party
    ground: str
    line: str
    question_id: str


class CastMember(BaseModel):
    id: str
    name: str
    called_as: str
    side: Literal["prosecution", "defence"]
    who: str = ""
    voice: Literal["female", "male"] = "female"
    state: Literal["waiting", "in_box", "done", "given_up"] = "waiting"


class SuggestedQuestion(BaseModel):
    """A question the player's own file holds for this witness: put as it stands, it needs no model (D-429)."""
    id: str
    text: str


class LawCard(BaseModel):
    """A law named in court, in its own words, for the panel at the side of the screen (D-429). From records only."""
    id: str
    title: str
    detail: str = ""
    text: str
    kind: Literal["provision", "judgment"] = "provision"
    record_id: str = ""
    named_by: str = ""


class Hint(BaseModel):
    """What the law allows at this moment and what it is good for (D-429); the laws are records."""
    id: str
    title: str
    text: str
    law: list[LawCard] = Field(default_factory=list)
    question: SuggestedQuestion | None = None


class HintSheet(BaseModel):
    hints: list[Hint] = Field(default_factory=list)
    by_model: bool = False


class StrategyStep(BaseModel):
    text: str = Field(min_length=1, max_length=500)
    law_ids: list[str] = Field(min_length=1, max_length=4)


class StrategyData(BaseModel):
    steps: list[StrategyStep] = Field(min_length=1, max_length=4)


class CaseVariable(BaseModel):
    """What this hearing drew, in the words of the player's case file (D-429)."""
    id: str
    value: str
    text: str


class AppealReview(BaseModel):
    """What a High Court would do with the player's own judgment, when the player is the Judge (D-429)."""
    outcome: Literal["upheld", "altered", "set_aside", "remanded"]
    headline: str
    paragraphs: list[str] = Field(default_factory=list)
    authorities: list[str] = Field(default_factory=list)


class ObjectionEntry(BaseModel):
    """One objection in the hearing's record, or one the player let pass, for the final feedback."""
    question_id: str
    question: str
    phase: Literal["chief", "cross", "re"]
    by: Literal["defence", "prosecution", "judge"]
    ground: str
    outcome: Literal["sustained", "overruled", "wrong_ground", "missed", "reserved", "too_late", "struck"]
    authority_id: str = ""
    correct: bool | None = None  # the Judge's own rulings: whether the law bears them out (D-429)


class ClosingAngle(BaseModel):
    angle: str = Field(min_length=1, max_length=40)
    sentences: list[int] = Field(min_length=1, max_length=20)


class ClosingAnglesData(BaseModel):
    """The bench's reading of a closing (D-412): which of the fixed angles it argues, by the numbers of its sentences."""
    angles: list[ClosingAngle] = Field(default_factory=list, max_length=12)


class JudgmentFinding(BaseModel):
    text: str
    effect: Literal["defence", "prosecution", "neutral", "excluded"]
    points: int = 0
    source: Literal["testimony", "exhibit", "closing"] = "testimony"
    witness: str = ""


class JudgmentAuthority(BaseModel):
    id: str
    title: str
    detail: str = ""
    text: str = ""
    record_id: str = ""


class TrialJudgment(BaseModel):
    """The trial's judgment (D-412): the verdict and sentence, what decided them, and every authority, from records."""
    outcome: Literal["acquitted", "life", "death"]
    headline: str
    order: str
    paragraphs: list[str] = Field(default_factory=list)
    findings: list[JudgmentFinding] = Field(default_factory=list)
    angles: list[str] = Field(default_factory=list)
    angle_labels: list[str] = Field(default_factory=list)
    doubt: int = 0
    acquit_at: int = 0
    life_at: int = 0
    lighter: str = "life"     # the two sentences this case can end in, named for the screen (D-466)
    graver: str = "death"
    authorities: list[JudgmentAuthority] = Field(default_factory=list)


class StoryBeat(BaseModel):
    kicker: str
    text: str


class TrialBriefing(BaseModel):
    """The case file the player reads during the trial (D-414): the State's circumstances, the disputes, the witness,
    the player's part; from story.yaml, its citations rendered from records."""
    summary: str
    record: list[str]
    disputes: list[str]
    witness: str
    task: str


class TrialStory(BaseModel):
    """The prologue and the opening of court (D-412), from the case's story.yaml, its citations rendered from records."""
    court: str
    title: str
    caption: str
    beats: list[StoryBeat]
    clerk: str
    opening: str
    charge: str = ""          # D-414: the charge read and explained (CrPC s.265-E), the plea, and the Court recording it
    plea: str = ""
    plea_recorded: str = ""
    resumed: str = ""          # D-414: the opening of a saved hearing, in place of the story, charge and plea
    briefing: TrialBriefing | None = None  # D-414: the trial's case file


class TestimonyEntry(BaseModel):
    """A fact of the witness's account that is now in evidence (D-412): what she said, in which part of her examination."""
    fact_id: str
    phase: Literal["chief", "cross", "re"]
    witness_id: str = "witness_01"
    by: Literal["", "prosecution", "defence", "judge"] = ""  # who drew it out (D-429); empty in hearings saved before


class PlayerAction(BaseModel):
    type: ActionType
    text: str | None = Field(default=None, max_length=2000)
    subtype: str | None = Field(default=None, max_length=64)
    evidence_id: str | None = Field(default=None, max_length=64)
    # D-429. ASK_QUESTION: a question from the player's own file. OBJECTION: the question objected to, so one taken while
    # the answer is being given is ruled on as late, not against the question that came next.
    question_id: str | None = Field(default=None, max_length=80)
    # PUT_CIRCUMSTANCES: the circumstances the Judge puts to the accused. PRONOUNCE: the grounds of the judgment.
    choices: list[str] = Field(default_factory=list, max_length=20)
    # PRESENT_CUSTOM_EXHIBIT only: the filename the player picked from the CaseUploads folder.
    # Only the name travels here - the file's bytes/content are never read or transmitted.
    filename: str | None = Field(default=None, max_length=260)

    @field_validator("text")
    @classmethod
    def no_blank_action_text(cls, value: str | None) -> str | None:
        return value.strip() if value and value.strip() else None


class TrialEvent(BaseModel):
    type: str
    speaker_id: str = "system"
    text: str
    metadata: dict[str, str] = Field(default_factory=dict)


class EvidenceItem(BaseModel):
    id: str
    title: str
    kind: Literal["document", "image", "video"]
    summary: str
    metadata: dict[str, str]
    metadata_text: str = ""
    inspected: bool = False
    presented: bool = False


class CustomExhibit(BaseModel):
    filename: str
    caption: str


class Objective(BaseModel):
    id: str
    text: str
    complete: bool


class PerformanceMetric(BaseModel):
    category: str
    score: int


class ActionOption(BaseModel):
    type: ActionType
    label: str
    subtypes: list[str] = Field(default_factory=list)
    subtype_labels: list[str] = Field(default_factory=list)   # what each is called on screen, where the case decides it (D-466)
    # Offered on screen but not usable at this moment, with why (D-429): the objections stay in view all through a witness.
    enabled: bool = True
    note: str = ""
    choices: list[SuggestedQuestion] = Field(default_factory=list)


class TrialState(BaseModel):
    session_id: str
    owner: str = ""     # whose device began it (D-467): a hash, never the key
    case_id: str
    difficulty: Difficulty = "medium"
    stage: str
    current_turn: Literal["player", "court"]
    available_actions: list[ActionOption]
    objectives: list[Objective]
    evidence: list[EvidenceItem]
    witness_state: str
    score: int
    performance: list[PerformanceMetric]
    events: list[TrialEvent]
    history: list[TrialEvent] = Field(default_factory=list)
    history_truncated: bool = False
    feedback: TrialEvent | None = None
    scored_actions: list[str] = Field(default_factory=list)
    # Every answerable witness reply, oldest first - the basis the consistency check compares a new
    # answer against. Not shown to the player directly; the Hearing Transcript already shows this.
    witness_answer_log: list[str] = Field(default_factory=list)
    witness_flagged: bool = False
    witness_flag_reason: str | None = None
    custom_exhibits: list[CustomExhibit] = Field(default_factory=list)
    # The examination in the order Art. 133 sets (D-409): "chief" (State counsel), "cross" (the player),
    # "re" (State counsel again); empty before the witness is called and after she steps down.
    examination_phase: Literal["", "chief", "cross", "re"] = ""
    pending_question: PendingQuestion | None = None
    chief_queue: list[str] = Field(default_factory=list)
    # Record passages the player's cross-examination reached: re-examination may explain only these.
    cross_topics: list[str] = Field(default_factory=list)
    objection_record: list[ObjectionEntry] = Field(default_factory=list)
    # ---- the wider trial (D-429) ----
    role: Role = "defence"
    length: HearingLength = "short"
    variables: list[CaseVariable] = Field(default_factory=list)
    witness_id: str = "witness_01"
    cast: list[CastMember] = Field(default_factory=list)
    asked: list[str] = Field(default_factory=list)
    last_question: AnsweredQuestion | None = None
    ruling_request: RulingRequest | None = None
    suggestions: list[SuggestedQuestion] = Field(default_factory=list)
    law_cards: list[LawCard] = Field(default_factory=list)
    struck: list[str] = Field(default_factory=list)          # facts ordered not to be read in evidence
    pressed: list[str] = Field(default_factory=list)         # questions a guarded witness has turned aside once
    warnings: int = 0                                        # how often the Bench has lost patience with the player
    defence_evidence: bool = False
    circumstances_put: list[str] = Field(default_factory=list)
    appeal: AppealReview | None = None
    # The witness's account as it came out, fact by fact (D-412): the record the hearing's judgment is written on.
    testimony: list[TestimonyEntry] = Field(default_factory=list)
    judgment: TrialJudgment | None = None
    story: TrialStory | None = None
    # Lines written during this hearing as the court's language says them (D-435), by "language|english"; never sent to the client.
    renderings: dict[str, str] = Field(default_factory=dict)
    # Lines already put to the model for the court's language in this act, so one it could not say is not asked for twice (D-454); never saved.
    _say_tried: set[str] = PrivateAttr(default_factory=set)

    @property
    def say_tried(self) -> set[str]:
        return self._say_tried
    language: Literal["mixed", "ur", "en"] = "en"   # what the court spoke when the player last acted


COUNSEL_NOTICE = ("AI practice opponent. Its citations are limited to the case packet and its factual claims are checked against the record by rules, "
                  "but its statements of law and argument are NOT verified by a lawyer and can be wrong: do not rely on them as legal advice or as correct law.")


class CounselResponse(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    speaker: Literal["state_counsel"] = "state_counsel"
    text: str
    citations: list[Citation]
    source: Literal["model", "fallback", "guard", "packet"]  # fallback / guard / packet: packet-authored text (checks failed, non-submission, or free-form turned off)
    attempts: int
    retrieved_refs: list[str]
    alerts: list[str]
    english: str | None = None  # checked English original when `text` is an Urdu translation
    provider: Literal["ollama", "google", "kaggle", "scripted"]
    mode: Literal["live", "scripted"]
    banner: str | None = None
    notice: str = COUNSEL_NOTICE
