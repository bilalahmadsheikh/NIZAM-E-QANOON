"""L4's typed contracts (docs/05 §3, §5; ANSWER-COMPOSITION §5 stage 5, §9; D-187, D-190).

The model's reply is a claim graph, never prose: typed blocks of atomic claims, each supported by the packet's
handles, plus the facts it needs from the user (`missing_facts`). One pydantic model is both the JSON Schema handed
to the provider for constrained decoding (draft 2020-12) and the validator its reply must pass; the handle field is
narrowed per request to that packet's own handles, so the model cannot cite a handle it was not given.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, create_model

from nizam.generation.packet import EvidencePacket

SCHEMA_VERSION = "nizam.draft/2"      # /2 (D-202): a support may carry the words it quotes; support precedes text

# G0 builds the legal answer only. procedure_walkthrough and document_fill (D-187) are added with their L5 producers;
# provision_explainer with its own slice. A task that is not built is refused, not stubbed.
# judgment_summary (D-288, docs/JUDGMENT-SUMMARY.md): its own block kinds, schema and policy; the legal answer's
# schema and policy are untouched by it.
TASKS = ("legal_answer", "judgment_summary")
SUMMARY_SCHEMA_VERSION = "nizam.summary/1"
SummaryBlockKind = Literal["case_facts", "issues", "arguments", "holding", "reasoning", "observations", "law_applied",
                           "outcome"]
# every summary claim quotes the judgment (or, in law_applied, the provision) before it is written
SUMMARY_QUOTE_REQUIRED = ("case_facts", "issues", "arguments", "holding", "reasoning", "observations", "law_applied",
                          "outcome")
LANGUAGES = ("en", "ur")
# D-308 (owner): the reader's audience. Each writes the same grounded payload in its own register (prompt.AUDIENCE_*).
READING_LEVELS = ("citizen", "lawyer", "judge", "student")
# before D-308: accepted only so a recorded run replays byte-identically (they compile no audience section)
LEGACY_READING_LEVELS = ("plain", "professional")
# D-309 (owner): the training set's prompts carry NO audience section; the four modes come from the served prompt
# only. Every training tool compiles with this level, so every training example's prompt is the same kind.
TRAINING_READING_LEVEL = "plain"

BlockKind = Literal["short_answer", "rule", "interpretation", "conditional_application", "qualification", "conflict",
                    "procedure", "coverage_limit"]
SupportRole = Literal["primary", "definition", "qualification", "counterauthority"]
Epistemic = Literal["source_stated", "conditional_inference", "uncertain"]
RiskTag = Literal["deadline", "liberty", "custody", "eviction", "family_status", "authority", "conflict",
                  "irreversible_transfer", "eligibility", "liability"]

# bounds (docs/05 §5.2: normal output is 4-7 atomic claims, ~600 output tokens; these are ceilings, not targets)
MAX_BLOCKS = 8
MAX_CLAIMS_PER_BLOCK = 6
MAX_CLAIMS = 20
MAX_SUPPORT = 4
MAX_CLAIM_CHARS = 400
MAX_FACTS = 3
MAX_QUESTION_CHARS = 200
MAX_SPAN_CHARS = 600
MIN_QUOTE_WORDS = 3
# attribute first (D-202; Slobodkin et al., ACL 2024): a claim in these blocks names the exact words of the law it
# rests on before it is written; T0 proves those words are in the cited item, and T1 reads the claim against them
QUOTE_REQUIRED = ("rule", "qualification", "conditional_application", "procedure", "interpretation", "conflict")


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class Span(_Strict):
    """an exact span of the cited item's text, requested for quotation; the renderer slices it (docs/05 §6)"""
    start: int = Field(ge=0)
    end: int = Field(ge=1)


def output_model(handles: tuple[str, ...], task: str = "legal_answer") -> type[BaseModel]:
    """The reply's model for one packet: `handle` may only be one of `handles` (docs/05 §3, dynamic allow-list).
    `task`: judgment_summary has its own block kinds and no missing_facts (D-288); legal_answer is as before."""
    if not handles:
        raise ValueError("a packet with no handles cannot be answered from")
    if task == "judgment_summary":
        return _summary_model(handles)
    H = Literal.__getitem__(tuple(handles))           # noqa: N806 -- a type built per request
    # field order is generation order under constrained decoding: the handle, then the quoted words, then the claim
    support = create_model("Support", __base__=_Strict, handle=(H, ...), role=(SupportRole, ...),
                           quote=(str | None, Field(default=None, min_length=1, max_length=MAX_SPAN_CHARS)),
                           span=(Span | None, None))
    claim = create_model(
        "Claim", __base__=_Strict,
        claim_id=(str, Field(pattern=r"^C[1-9][0-9]?$")),
        support=(list[support], Field(max_length=MAX_SUPPORT)),
        text=(str, Field(min_length=1, max_length=MAX_CLAIM_CHARS)),
        epistemic=(Epistemic, ...),
        risk_tags=(list[RiskTag], Field(default_factory=list, max_length=4)))
    block = create_model(
        "Block", __base__=_Strict,
        block_id=(str, Field(pattern=r"^B[1-9]$")),
        kind=(BlockKind, ...),
        claims=(list[claim], Field(min_length=1, max_length=MAX_CLAIMS_PER_BLOCK)))
    fact = create_model(
        "MissingFact", __base__=_Strict,
        fact_id=(str, Field(pattern=r"^F[1-9]$")),
        question=(str, Field(min_length=1, max_length=MAX_QUESTION_CHARS)),
        turns_on=(list[H], Field(min_length=1, max_length=MAX_SUPPORT)))
    return create_model(
        "Draft", __base__=_Strict,
        blocks=(list[block], Field(min_length=1, max_length=MAX_BLOCKS)),
        missing_facts=(list[fact], Field(default_factory=list, max_length=MAX_FACTS)))


def _summary_model(handles: tuple[str, ...]) -> type[BaseModel]:
    H = Literal.__getitem__(tuple(handles))           # noqa: N806 -- a type built per request
    support = create_model("SummarySupport", __base__=_Strict, handle=(H, ...),
                           role=(Literal["primary", "definition", "qualification"], ...),
                           quote=(str, Field(min_length=1, max_length=MAX_SPAN_CHARS)))
    claim = create_model(
        "SummaryClaim", __base__=_Strict,
        claim_id=(str, Field(pattern=r"^C[1-9][0-9]?$")),
        support=(list[support], Field(min_length=1, max_length=MAX_SUPPORT)),
        text=(str, Field(min_length=1, max_length=MAX_CLAIM_CHARS)))
    block = create_model(
        "SummaryBlock", __base__=_Strict,
        block_id=(str, Field(pattern=r"^B[1-9]$")),
        kind=(SummaryBlockKind, ...),
        claims=(list[claim], Field(min_length=1, max_length=MAX_CLAIMS_PER_BLOCK)))
    return create_model("Summary", __base__=_Strict,
                        blocks=(list[block], Field(min_length=1, max_length=MAX_BLOCKS)))


def output_schema(handles: tuple[str, ...], task: str = "legal_answer") -> dict:
    """the JSON Schema (draft 2020-12) a provider decodes against"""
    s = output_model(handles, task).model_json_schema()
    s["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    s["$id"] = SUMMARY_SCHEMA_VERSION if task == "judgment_summary" else SCHEMA_VERSION
    return s


@dataclass(frozen=True)
class GenerationRequest:
    request_id: str
    task: str
    packet: EvidencePacket
    language: str = "en"
    reading_level: str = "citizen"
    anonymous: bool = False
    register: str = "legal_information"
    schema_version: str = SCHEMA_VERSION

    def __post_init__(self):
        if self.task not in TASKS:
            raise ValueError(f"task {self.task!r} is not built (built: {', '.join(TASKS)})")
        if self.task == "judgment_summary" and self.schema_version == SCHEMA_VERSION:
            object.__setattr__(self, "schema_version", SUMMARY_SCHEMA_VERSION)
        if self.task == "judgment_summary":
            if not any(i.kind == "judgment_paragraph" for i in self.packet.items):
                raise ValueError("a judgment summary's packet holds the judgment's paragraphs")
        if self.language not in LANGUAGES or self.reading_level not in READING_LEVELS + LEGACY_READING_LEVELS:
            raise ValueError(f"language must be en|ur and reading level {'|'.join(READING_LEVELS)}")
        if not isinstance(self.packet, EvidencePacket):
            raise TypeError("a generation request carries a sealed EvidencePacket")


# ------------------------------------------------------------------------------------------------ the provider port

@dataclass(frozen=True)
class ProviderRequest:
    messages: tuple                  # ({role, content}, ...)
    json_schema: dict
    schema_version: str
    model_snapshot: str | None = None
    max_tokens: int = 1200
    temperature: float = 0.0
    deadline_s: float = 30.0
    prefix_cache_key: str | None = None


@dataclass(frozen=True)
class ProviderCompletion:
    text: str                        # the raw reply, verbatim (INV-3 stores it)
    finish: str                      # stop | length | refusal
    model: str
    usage: dict = field(default_factory=dict)


FAILURE_CODES = frozenset({
    "PROVIDER_UNAVAILABLE",          # timeout, transport, overload, no recorded completion (replay)
    "PROVIDER_REFUSAL",
    "TRUNCATED",                     # the reply hit its token limit
    "SCHEMA_INVALID",                # not JSON, duplicate keys, a field or bound the schema forbids, a foreign handle
    "FORBIDDEN_CONTENT",             # a citation-shaped string, URL, markup, date, quotation or authority word
    "SUPPORT_INVALID",               # a claim without support, a span outside its item, a block citing the wrong kind
})


@dataclass(frozen=True)
class ProviderFailure:
    code: str
    detail: str = ""


class LLMProvider(Protocol):
    """ILLMProvider (docs/05 §5). Vendor and engine imports live only in nizam.generation.providers (ADR-2)."""

    def complete(self, req: ProviderRequest) -> ProviderCompletion | ProviderFailure: ...

    def capabilities(self) -> dict: ...


# ------------------------------------------------------------------------------------------------ L4's outputs

@dataclass(frozen=True)
class SupportRef:
    handle: str
    role: str
    span: tuple | None               # (start, end) in the item's text: asked for, or located from the quote
    quote: str | None = None         # the words the model copied (D-202); the record's own slice is item.text[span]


@dataclass(frozen=True)
class Claim:
    claim_id: str
    text: str
    support: tuple                   # SupportRef
    epistemic: str
    risk_tags: tuple


@dataclass(frozen=True)
class Block:
    block_id: str
    kind: str
    claims: tuple


@dataclass(frozen=True)
class MissingFact:
    fact_id: str
    question: str
    turns_on: tuple                  # handles: the provisions or paragraphs whose application the fact decides


@dataclass(frozen=True)
class Draft:
    """A reply that crossed T0. Not yet a verified answer: G1+ render citations and verify claims (docs/05 §7)."""
    request_id: str
    blocks: tuple
    missing_facts: tuple
    packet_digest: str
    prompt_sha256: str
    completion: ProviderCompletion
    # D-395, D-457: claims withheld at T0, each (claim id, judgment ids, reason); empty when none was
    withheld: tuple = ()
    # D-424: quotes put right from the record at T0, each (claim id, what was done)
    mended: tuple = ()


@dataclass(frozen=True)
class GenerationFailure:
    """A typed failure: nothing of the reply crosses (docs/05 §7, §11). Never retried with a repair prompt."""
    code: str
    detail: str
    request_id: str
    prompt_sha256: str | None = None
    completion: ProviderCompletion | None = None

    def __post_init__(self):
        if self.code not in FAILURE_CODES:
            raise ValueError(f"{self.code!r} is not a generation failure code")
