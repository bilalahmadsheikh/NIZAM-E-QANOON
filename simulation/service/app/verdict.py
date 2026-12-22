"""Verdict for the case diary (step 4 of obsidian-vault/raw/Courtroom-Adjudication.md).

The outcome is computed, never generated: the case's decision rules (simulation/legal/decision_rules/, draft pending
legal review) are applied to the issue record built during the hearing. The operative order is a fixed template. The
model only writes the reasons, one paragraph per material issue; each paragraph must cite the arguments its finding
rests on by id, use packet authorities only, and not contradict the outcome, or it is replaced by a paragraph built
from the record itself. Feedback to counsel is derived deterministically from the register.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Literal

import yaml
from pydantic import BaseModel, Field

from .llm import LLMClient, LLMUnavailable
from .models import Side
from .monitoring import ExecutionMonitor
from .packet import CasePacket, PacketError

if TYPE_CHECKING:
    from .diary import CaseDiary

GENERATION = {"temperature": 0, "seed": 7, "num_predict": 700}
STATUS_LABELS = {"open": "not decided by any supported submission", "established": "established", "not_established": "not established"}
CONDITIONS = {"any_material_not_established", "all_material_established", "otherwise"}


class DecisionRules(BaseModel):
    id: str
    title: str
    version: str
    review_status: str
    authority_refs: list[str]
    standard: str
    outcomes: dict[str, dict[str, str]]
    rules: list[dict[str, str]]
    material_issues: list[str]

    @classmethod
    def load(cls, directory: Path, packet: CasePacket) -> "DecisionRules | None":
        cases = yaml.safe_load((directory / "cases.yaml").read_text(encoding="utf-8")) if (directory / "cases.yaml").is_file() else {}
        entry = (cases or {}).get(packet.case_id)
        if not entry: return None
        return cls.for_case(directory, packet, entry["rules"], entry["material_issues"])

    @classmethod
    def for_case(cls, directory: Path, packet: CasePacket, rules_id: str, material_issues: list[str]) -> "DecisionRules":
        """A rules template applied to one case's material issues (user-built cases name theirs in case.json)."""
        if not re.fullmatch(r"[a-z0-9_]+", rules_id) or not (directory / f"{rules_id}.yaml").is_file():
            raise PacketError(f"unknown decision rules: {rules_id!r}")
        rules = cls(**yaml.safe_load((directory / f"{rules_id}.yaml").read_text(encoding="utf-8")), material_issues=material_issues)
        unknown_issues = set(rules.material_issues) - packet.issues.keys()
        unknown_authorities = set(rules.authority_refs) - packet.authorities.keys()
        bad_rules = [rule for rule in rules.rules if rule["when"] not in CONDITIONS or rule["outcome"] not in rules.outcomes]
        if unknown_issues or unknown_authorities or bad_rules or not rules.material_issues or rules.rules[-1]["when"] != "otherwise":
            raise PacketError(f"decision rules {rules.id!r} do not fit case {packet.case_id!r}: issues {sorted(unknown_issues)}, "
                              f"authorities {sorted(unknown_authorities)}, rules {bad_rules}, last rule must be 'otherwise'")
        return rules


class IssueFinding(BaseModel):
    issue_id: str
    question: str
    status: str
    basis: list[str] = []          # argument ids the latest status change rests on
    record_refs: list[str] = []
    authority_ids: list[str] = []
    recorded_reason: str | None = None


class ReasonParagraph(BaseModel):
    issue_id: str
    text: str
    method: Literal["model", "scripted", "record"]


class VerdictEnglish(BaseModel):
    """The verdict's text as decided and checked in English, kept when it is shown in Urdu (D-407)."""
    order: str
    explanation: str
    review_status: str
    reasons: list[str]
    feedback: list[str]


class Verdict(BaseModel):
    outcome: str
    order: str
    provision: str
    authority_ids: list[str]
    rule: str
    explanation: str
    findings: list[IssueFinding]
    reasons: list[ReasonParagraph]
    feedback: list[str]
    rules_id: str
    rules_version: str
    review_status: str
    delivered_at: str
    english: VerdictEnglish | None = None  # set when counsel closed in Urdu and the verdict is shown in Urdu (D-407)


class ReasonDraft(BaseModel):
    issue_id: str = Field(max_length=40)
    text: str = Field(max_length=1400)


class ReasonsData(BaseModel):
    paragraphs: list[ReasonDraft] = Field(default=[], max_length=8)


def decide(rules: DecisionRules, statuses: dict[str, str]) -> dict[str, str]:
    material = [statuses.get(issue_id, "open") for issue_id in rules.material_issues]
    holds = {"any_material_not_established": "not_established" in material,
             "all_material_established": all(status == "established" for status in material), "otherwise": True}
    return next(rule for rule in rules.rules if holds[rule["when"]])


def _label(issue_id: str) -> str:
    return issue_id.replace("_", " ").capitalize()


class VerdictWriter:
    def __init__(self, packet: CasePacket, client: LLMClient, monitor: ExecutionMonitor, rules: DecisionRules | None, system_prompt: str) -> None:
        self.packet = packet; self.client = client; self.monitor = monitor; self.rules = rules; self.system_prompt = system_prompt

    def findings(self, diary: "CaseDiary") -> list[IssueFinding]:
        result = []
        for issue in diary.issues:
            if issue.issue_id not in self.rules.material_issues: continue
            last = issue.history[-1] if issue.history else None
            result.append(IssueFinding(issue_id=issue.issue_id, question=issue.question, status=issue.status,
                                       basis=last.argument_ids if last else [], record_refs=last.record_refs if last else [],
                                       authority_ids=last.authority_ids if last else [], recorded_reason=last.reason if last else None))
        return sorted(result, key=lambda finding: self.rules.material_issues.index(finding.issue_id))

    def record_paragraph(self, finding: IssueFinding, diary: "CaseDiary") -> ReasonParagraph:
        """A reason built only from the record of the hearing (used when the model's paragraph fails validation)."""
        text = f"{_label(finding.issue_id)}: {STATUS_LABELS[finding.status]}."
        quotes = {entry.id: entry.quote for entry in diary.arguments}
        if finding.basis:
            cited = "; ".join(f"({argument_id}) “{quotes[argument_id]}”" for argument_id in finding.basis if argument_id in quotes)
            text += f" The finding rests on {cited}."
            if finding.recorded_reason: text += f" {finding.recorded_reason}"
        else:
            text += " No submission supported by the record moved this issue during the hearing."
        return ReasonParagraph(issue_id=finding.issue_id, text=text, method="record")

    def _validate(self, draft: ReasonDraft, finding: IssueFinding, outcome: str, known_ids: set[str]) -> str | None:
        prose = draft.text.strip().replace("not_established", "not established")  # status tokens read as plain words
        try: text = self.packet.normalize_reply(self.packet.mark_statute_sections(prose))[0]
        except PacketError: return None
        if finding.basis and not any(f"({argument_id})" in text for argument_id in finding.basis): return None
        if set(re.findall(r"\b[AS]-\d+\b", text)) - known_ids: return None  # cites an argument that was never made
        if re.search(r"\bnull\b|basis[_ ]arguments|recorded[_ ]reason|\bpayload\b|\bschema\b", text, re.I): return None  # leaked plumbing
        contradiction = {"acquittal": r"\b(?:dismiss\w*|maintain\w*|uphold\w*)\b", "dismissal": r"\b(?:acquit\w*|set aside|allow\w* the appeal)\b"}.get(outcome)
        if contradiction and re.search(contradiction, text, re.I): return None
        return text

    async def reasons(self, diary: "CaseDiary", findings: list[IssueFinding], rule: dict[str, str]) -> list[ReasonParagraph]:
        quotes = {entry.id: entry for entry in diary.arguments}
        argued = [finding for finding in findings if finding.basis]  # an unargued issue's reason comes from the record alone
        if not argued: return [self.record_paragraph(finding, diary) for finding in findings]
        payload = {
            "task": "write_reasons",
            "outcome": rule["outcome"], "decision_rule": rule["explanation"], "standard": self.rules.standard,
            "findings": [{"issue_id": finding.issue_id, "question": finding.question, "status": finding.status,
                          "basis_arguments": [{"id": argument_id, "side": quotes[argument_id].side, "quote": quotes[argument_id].quote}
                                              for argument_id in finding.basis if argument_id in quotes],
                          "recorded_reason": finding.recorded_reason} for finding in argued],
            "concessions": [{"side": item.side, "issue_id": item.issue_id, "quote": item.quote} for item in diary.concessions],
            "allowed_authorities": [{"id": authority_id, "proposition": self.packet.authorities[authority_id]["proposition"]}
                                    for authority_id in sorted({ref for finding in argued for ref in finding.authority_ids} | set(self.rules.authority_refs))],
            "generation": GENERATION,
            "mandatory_action": ("Write one paragraph per finding, in the order given, explaining why the issue stands at its recorded status. "
                                 "Cite each basis argument by its id in parentheses, e.g. (A-1). Do not change any status, do not state or "
                                 "hint at a different outcome, and cite authorities only as [AUTHORITY-ID]."),
        }
        drafts: dict[str, ReasonDraft] = {}
        try:
            result = await self.client.generate(self.system_prompt, payload, ReasonsData)
            for draft in ReasonsData.model_validate(result.data).paragraphs: drafts.setdefault(draft.issue_id, draft)
        except (LLMUnavailable, ValueError) as exc:
            self.monitor.record("verdict.reasons.model_failed", diary_id=diary.diary_id, error=f"{type(exc).__name__}: {exc}")
        paragraphs = []
        method = "scripted" if self.client.mode == "scripted" else "model"
        for finding in findings:
            text = self._validate(drafts[finding.issue_id], finding, rule["outcome"], set(quotes)) if finding.basis and finding.issue_id in drafts else None
            if text is None:
                if finding.issue_id in drafts: self.monitor.record("verdict.reasons.paragraph_rejected", diary_id=diary.diary_id, issue_id=finding.issue_id)
                paragraphs.append(self.record_paragraph(finding, diary))
            else:
                paragraphs.append(ReasonParagraph(issue_id=finding.issue_id, text=text, method=method))
        return paragraphs

    @staticmethod
    def feedback(diary: "CaseDiary", findings: list[IssueFinding], side: Side) -> list[str]:
        items = []
        favourable = "not_established" if side == "appellant" else "established"
        won = [finding.issue_id for finding in findings if finding.status == favourable]
        lost = [finding.issue_id for finding in findings if finding.status not in (favourable, "open")]
        untouched = [finding.issue_id for finding in findings if finding.status == "open"]
        if won: items.append("Issues decided in your favour: " + ", ".join(_label(issue) for issue in won) + ".")
        if lost: items.append("Issues decided against you: " + ", ".join(_label(issue) for issue in lost) + ".")
        if untouched: items.append("Material issues no supported submission moved: " + ", ".join(_label(issue) for issue in untouched)
                                   + ". Tie your argument on each to a named record fact or a packet authority.")
        mine = [entry for entry in diary.arguments if entry.side == side]; theirs = [entry for entry in diary.arguments if entry.side != side]
        if mine:
            strong = [entry.id for entry in mine if entry.status == "unanswered"]
            if strong: items.append(f"Your submissions the other side never answered: {', '.join(strong)}.")
        ignored = [entry.id for entry in theirs if entry.status == "unanswered"]
        if ignored: items.append(f"Opposing submissions you left unanswered: {', '.join(ignored)}.")
        conceded = [item.id for item in diary.concessions if item.side == side]
        if conceded: items.append(f"Concessions you made, which bound you: {', '.join(conceded)}.")
        unanswered = [question.id for question in diary.bench_questions if question.status == "open"]
        if unanswered: items.append(f"Bench questions left unanswered: {', '.join(unanswered)}.")
        return items or ["No arguments were recorded; the outcome follows the rules on an unargued record."]

    async def deliver(self, diary: "CaseDiary") -> Verdict:
        findings = self.findings(diary)
        rule = decide(self.rules, {finding.issue_id: finding.status for finding in findings})
        outcome = self.rules.outcomes[rule["outcome"]]
        verdict = Verdict(outcome=rule["outcome"], order=outcome["order"], provision=outcome["provision"], authority_ids=self.rules.authority_refs,
                          rule=rule["when"], explanation=rule["explanation"], findings=findings, reasons=await self.reasons(diary, findings, rule),
                          feedback=self.feedback(diary, findings, diary.user_side), rules_id=self.rules.id, rules_version=self.rules.version,
                          review_status=self.rules.review_status, delivered_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
        self.monitor.record("verdict.delivered", diary_id=diary.diary_id, outcome=verdict.outcome, rule=verdict.rule,
                            statuses={finding.issue_id: finding.status for finding in findings}, reason_methods=[paragraph.method for paragraph in verdict.reasons])
        return verdict
