"""T4 (docs/05 §7, §8; D-197): the register guard on each claim, then the answer-level veto.

  register   a claim that tells the user what to do, recommends, or predicts an outcome is rejected (T4_REGISTER):
             the register is "the law provides", never "you should" (docs/05 §8.1)
  whole      after every tier, the answer must still hold a verified short answer and a verified governing rule; no
             qualification the model wrote may have been rejected (dropping a proviso misleads). Otherwise
             ANSWER_INCOMPLETE_AFTER_VERIFICATION: a collection of true fragments can still mislead (docs/05 §7).
             Background (interpretation, conditional_application, procedure, coverage_limit) may lose claims.
  conflicts  a statutory precedence between two units the answer cites ("subject to", "notwithstanding") is always
             disclosed: D-350 renders it from the link record as a ResolvedConflict (docs/05 §3.1), a fixed sentence
             filled with the records' citation labels. The model writes none of it, so nothing in it can be invented
             (INV-1). A verified conflict block the writer wrote is kept beside it; one is no longer required.
  escalate   a verified claim tagged liberty, deadline, custody, eviction, family_status or irreversible_transfer, or
             a question about arrest, bail, eviction, custody, a filing deadline or violence, sets escalation with its
             reasons (docs/05 §8.2). Contact routes are maintained data, never generated (L6/L7 render them).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, replace

from nizam.generation.packet import EvidencePacket
from nizam.generation.render import RenderedDraft

DISCLAIMER = "nizam.disclaimer/1"        # counsel-approved, versioned text rendered by L7; never model-authored

_DIRECTIVE = re.compile(
    r"\byou\s+(?:should|must|need to|have to|ought to|are advised to|had better)\b|\b(?:i|we)\s+(?:recommend|advise|"
    r"suggest|urge)\b|\bmy advice\b|\bin your (?:case|matter),?\s+(?:you|the court) will\b|\byou will (?:win|lose|get|"
    r"succeed)\b|\b(?:will|would) (?:certainly|definitely|surely)\b|\bbound to (?:win|succeed|fail)\b"
    # D-205: "guarantee" only where it promises an outcome; the Constitution's "equality guarantee", "rights
    # guaranteed by Article 25" are the law's own words (smoke run 3 refused one)
    r"|\b(?:conviction|acquittal|success|relief|bail|a win|victory|the outcome|your case)\s+(?:is|are)\s+guaranteed\b"
    r"|\bguarantee[sd]?\s+(?:that\s+)?(?:you|your|a\s+win|success|acquittal|conviction|the\s+outcome)\b",
    re.I)
REQUIRED_BLOCKS = ("short_answer", "rule")
# D-359 (B3): a precedent-route answer holds judgments only: what the courts said, and no rule block
PRECEDENT_REQUIRED_BLOCKS = ("short_answer", "interpretation")
ESCALATING_TAGS = {"liberty", "deadline", "custody", "eviction", "family_status", "irreversible_transfer"}
_ESCALATING_QUESTION = re.compile(
    r"\b(?:arrest\w*|bail|custody|remand|detain\w*|evict\w*|deadline|limitation|time.?barred|violence|threat\w*|"
    r"giraftar\w*|zamanat|hirasat|bedakhli)\b|گرفتار|ضمانت|حراست|بے دخلی", re.I)


@dataclass(frozen=True)
class VerifiedBlock:
    block_id: str
    kind: str
    claims: tuple                    # RenderedClaim, all verified


@dataclass(frozen=True)
class VerifiedAnswer:
    """docs/05 §3.1 VerifiedAnswer, as built: only claims that passed every tier, with records' citations"""
    request_id: str
    scope: dict                      # as_of, territory, jurisdictions: repeated, never rewritten by the model (INV-5)
    blocks: tuple                    # VerifiedBlock, the draft's order
    citations: dict                  # {handle: ResolvedCitation} for the handles the verified claims cite
    missing_facts: tuple             # (fact id, question, handles) the user may be asked
    conflicts: tuple                 # ResolvedConflict (D-350): statutory precedence among cited units, from records
    escalation: tuple               # reasons human review matters; empty when none
    disclaimer: str
    dropped: tuple                   # (claim id, reason): optional claims removed by verification
    urdu: object = None              # D-367: urdu.UrduResult when the reader asked for Urdu; each text checked by parity()


@dataclass(frozen=True)
class ResolvedConflict:
    """docs/05 §3.1 ResolvedConflict, as built (D-350): which of two cited units yields, from the link record that the
    one saying "subject to" or "notwithstanding" carries. `text` is a fixed sentence (CONFLICT_NOTE) filled with the two
    records' citation labels; `by_writer` says the writer also disclosed it in a verified conflict block."""
    prevails: str                    # handle
    over: str                        # handle
    kind: str                        # subject_to | notwithstanding
    said_by: str                     # handle of the unit whose words state the precedence
    text: str
    by_writer: bool
    words: str | None = None         # the record's own clause stating it, when exactly one names the other unit


CONFLICT_NOTE = "nizam.conflict_note/1"     # the sentences below, versioned like the disclaimer
_CONFLICT_SENTENCE = {
    "subject_to": "{over} is subject to {prevails}: where the two differ, {prevails} prevails.",
    "notwithstanding": "{prevails} applies notwithstanding {over}: where the two differ, {prevails} prevails.",
}


_PRECEDENCE = re.compile(r"\b(?:subject\s+to|notwithstanding)\b[^.;:]{0,240}", re.I)
_UNIT_NUMBER = re.compile(r"\b(?:s|ss|art|arts|r|reg|rule|section|article)\.?\s*(\d+[A-Z]{0,3})\b", re.I)


def precedence_words(said_text: str, other_label: str) -> str | None:
    """the clause of the record that states the precedence over (or under) the other unit: the one "subject to" or
    "notwithstanding" clause of `said_text` that names the other unit's number. Its scope shows with it ("where the
    accused forwarded ... is a female", CrPC s. 167). None unless exactly one clause names it. The record's words,
    never reworded (INV-1): only line breaks read as spaces, and a clause cut at 240 characters ends " …\""""
    nums = _UNIT_NUMBER.findall(other_label)
    if not nums:
        return None
    num = re.compile(rf"(?<![\w(]){re.escape(nums[-1])}(?![\w])")
    found = []
    for m in _PRECEDENCE.finditer(said_text):
        s = m.group(0)
        cut = m.end() - m.start() >= 240 and not said_text[m.end():m.end() + 1] in ".;:"
        if cut:
            s = s[:s.rfind(" ")] if " " in s else s          # never end inside a word
        s = " ".join(s.split()).rstrip(" ,:—–―‒-_")
        if num.search(s):
            found.append(s + (" …" if cut else ""))         # a clause cut short says so
    return found[0] if len(found) == 1 else None


def conflict_note(kind: str, prevails_label: str, over_label: str) -> str:
    """the disclosure of one statutory precedence, from the records' labels only; KeyError for an unknown kind (a new
    edge kind must get its own reviewed sentence, never a guessed one)"""
    return _CONFLICT_SENTENCE[kind].format(prevails=prevails_label, over=over_label)


@dataclass(frozen=True)
class AnswerIncomplete:
    code: str                        # ANSWER_INCOMPLETE_AFTER_VERIFICATION
    reasons: tuple
    request_id: str


def register(rendered: RenderedDraft) -> RenderedDraft:
    claims, verdicts = [], list(rendered.verdicts)
    for c in rendered.claims:
        if c.status != "rendered":
            claims.append(c)
            continue
        m = _DIRECTIVE.search(c.text)
        if m:
            why = f"T4_REGISTER: {m.group(0)!r}"
            verdicts.append((c.claim_id, "T4", "reject", why))
            claims.append(replace(c, status="rejected", reason=why, quotes=()))
        else:
            verdicts.append((c.claim_id, "T4", "pass", None))
            claims.append(c)
    out = replace(rendered, claims=tuple(claims), verdicts=tuple(verdicts))
    # a judgment summary's own claim rule (D-289), here so its verdicts are in the record with the others (INV-3)
    from nizam.generation.contracts import SUMMARY_QUOTE_REQUIRED
    if any(c.block_kind in SUMMARY_QUOTE_REQUIRED for c in out.claims):
        out = summary_rules(out)
    return out


SUMMARY_REQUIRED_BLOCKS = ("case_facts", "holding")            # D-289: a summary states what happened and the decision
_HELD = re.compile(r"\b(?:held|holds|holding that)\b", re.I)


def summary_rules(rendered: RenderedDraft) -> RenderedDraft:
    """judgment summaries (D-289): "held" belongs to the court's decision; a claim saying it outside the holding block
    turns a remark or an argument into the decision, and is rejected (T4_HELD_OUTSIDE_HOLDING)"""
    claims, verdicts = [], list(rendered.verdicts)
    for c in rendered.claims:
        if c.status == "rendered" and c.block_kind != "holding" and _HELD.search(c.text):
            why = f"T4_HELD_OUTSIDE_HOLDING: {c.block_kind} claim says {_HELD.search(c.text).group(0)!r}"
            verdicts.append((c.claim_id, "T4", "reject", why))
            claims.append(replace(c, status="rejected", reason=why, quotes=()))
        else:
            claims.append(c)
    return replace(rendered, claims=tuple(claims), verdicts=tuple(verdicts))


def gate(rendered: RenderedDraft, packet: EvidencePacket) -> VerifiedAnswer | AnswerIncomplete:
    from nizam.generation.contracts import SUMMARY_QUOTE_REQUIRED
    summary = any(c.block_kind in SUMMARY_QUOTE_REQUIRED for c in rendered.claims)
    if summary:
        rendered = summary_rules(rendered)            # idempotent: register() has normally applied it already
    by_block: dict[str, list] = {}
    kinds: dict[str, str] = {}
    for c in rendered.claims:
        by_block.setdefault(c.block_id, []).append(c)
        kinds[c.block_id] = c.block_kind
    passed = {b: [c for c in cs if c.status == "rendered"] for b, cs in by_block.items()}
    reasons = []
    # S-6 (D-295): one section of a long judgment need not hold its facts or decision; the joined summary must
    # (summary.combine). A section still needs one verified claim
    section = summary and "section" in (packet.coverage or {})
    from nizam.generation.packet import judgments_only
    required = (() if section else SUMMARY_REQUIRED_BLOCKS if summary else
                PRECEDENT_REQUIRED_BLOCKS if judgments_only(packet) else REQUIRED_BLOCKS)
    for need in required:
        if not any(kinds[b] == need and passed[b] for b in by_block):
            reasons.append(f"no verified {need} claim")
    if section and not any(passed.values()):
        reasons.append("no verified claim in this section")
    for b, cs in by_block.items():
        if kinds[b] == "qualification":
            for c in cs:
                if c.status != "rendered":
                    reasons.append(f"qualification {c.claim_id} failed verification: {c.reason}")
    cited = {h for b in passed.values() for c in b for h in c.citations}
    conflicts = []
    by_writer = any(kinds[b] == "conflict" and passed[b] for b in by_block)
    for k in packet.conflicts:
        hp, ho = packet.handle_of(k["prevails"]), packet.handle_of(k["over"])
        if hp in cited and ho in cited:
            # D-350: disclosed from the record whether or not the writer wrote a conflict block. A unit the renderer
            # could not hold has no citation; a verified claim citing it cannot exist (CITATION_DRIFT), so both are here
            kind = k.get("kind")
            lp, lo = rendered.citations[hp].label, rendered.citations[ho].label
            said, other = (hp, lo) if kind == "notwithstanding" else (ho, lp)
            conflicts.append(ResolvedConflict(prevails=hp, over=ho, kind=kind, said_by=said,
                                              text=conflict_note(kind, lp, lo), by_writer=by_writer,
                                              words=precedence_words(packet.item(said).text, other)))
    if reasons:
        return AnswerIncomplete("ANSWER_INCOMPLETE_AFTER_VERIFICATION", tuple(reasons), rendered.draft.request_id)
    esc = []
    tags = {t for b in passed.values() for c in b for t in _risk_tags(rendered, c.claim_id)} & ESCALATING_TAGS
    if tags:
        esc.append(f"the answer touches {', '.join(sorted(tags))}")
    if _ESCALATING_QUESTION.search(packet.question):
        esc.append("the question concerns liberty, safety, eviction, custody or a deadline")
    blocks = tuple(VerifiedBlock(b, kinds[b], tuple(passed[b])) for b in by_block if passed[b])
    dropped = tuple((c.claim_id, c.reason) for cs in by_block.values() for c in cs if c.status != "rendered")
    return VerifiedAnswer(
        request_id=rendered.draft.request_id,
        scope=dict(as_of=packet.as_of.isoformat(), territory=packet.territory, jurisdictions=list(packet.jurisdictions)),
        blocks=blocks, citations={h: rendered.citations[h] for h in sorted(cited) if h in rendered.citations},
        missing_facts=rendered.missing_facts, conflicts=tuple(conflicts), escalation=tuple(esc),
        disclaimer=DISCLAIMER, dropped=dropped)


def _risk_tags(rendered: RenderedDraft, claim_id: str) -> tuple:
    for b in rendered.draft.blocks:
        for c in b.claims:
            if c.claim_id == claim_id:
                return c.risk_tags
    return ()
