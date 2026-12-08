from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import get_args

import yaml

from .models import Authority, Citation, RoundId, StateArgumentId


class PacketError(RuntimeError):
    pass


# Issues the judge reads in each round of the Ahmed appeal (the frozen study's mapping). A packet may give its own
# "round_issues"; user-built practice cases put every issue before the court in every round.
STUDY_ROUND_ISSUES = {
    "opening": ["relief"],
    "grounds": ["chain", "identification", "recovery"],
    "bench": ["chain", "reasonable_doubt"],
    "response_rebuttal": ["chain", "identification", "recovery"],
    "closing_order": ["reasonable_doubt", "relief"],
}
def is_case_law(authority_id: str, authority: dict) -> bool:
    return authority.get("kind") == "judgment" or authority_id.startswith("SC-")


RECORD_TAG = re.compile(r"^\s*-\s*\[(record\.[a-z0-9_]+)\]\s*(.+?)\s*$")


@dataclass(frozen=True)
class CasePacket:
    case_id: str
    version: str
    overview: str
    record: str
    issues: dict[str, dict]
    burden_map: dict
    authorities: dict[str, dict]
    state_arguments: dict[str, dict]
    round_issues: dict[str, list[str]] | None = None

    @classmethod
    def load(cls, directory: Path, study: bool = True) -> "CasePacket":
        """study=True (the Ahmed packet) also requires the State argument ids the frozen study's schema fixes; a
        user-built practice case names its own State arguments and is answered through a per-case schema."""
        required = {
            "overview.md",
            "agreed_record.md",
            "disputed_issues.yaml",
            "burden_map.yaml",
            "authorities.yaml",
            "reviewer_signoff.md",
        }
        missing = sorted(name for name in required if not (directory / name).is_file())
        if missing:
            raise PacketError(f"case packet missing: {', '.join(missing)}")

        issues_doc = yaml.safe_load((directory / "disputed_issues.yaml").read_text(encoding="utf-8"))
        burden = yaml.safe_load((directory / "burden_map.yaml").read_text(encoding="utf-8"))
        authorities_doc = yaml.safe_load((directory / "authorities.yaml").read_text(encoding="utf-8"))
        versions = {issues_doc["version"], burden["version"], authorities_doc["version"]}
        if len(versions) != 1:
            raise PacketError("case packet versions do not match")
        authorities = {entry["id"]: entry for entry in authorities_doc["authorities"]}
        issues = {entry["id"]: entry for entry in issues_doc["issues"]}
        state_arguments = {entry["id"]: entry for entry in issues_doc["state_arguments"]}
        if study and set(state_arguments) != set(get_args(StateArgumentId)):
            raise PacketError("packet State argument IDs do not match the structured model schema")
        if not state_arguments:
            raise PacketError("case packet has no State arguments")
        round_issues = issues_doc.get("round_issues")
        if round_issues is not None:
            unknown_rounds = set(round_issues) ^ set(get_args(RoundId))
            unknown_issues = {issue_id for listed in round_issues.values() for issue_id in listed} - issues.keys()
            if unknown_rounds or unknown_issues:
                raise PacketError(f"round_issues must cover every round with packet issues: rounds {sorted(unknown_rounds)}, issues {sorted(unknown_issues)}")
        referenced = {
            authority_id
            for issue in issues.values()
            for authority_id in issue["authority_refs"]
        } | set(burden["standing_burden"]["authority_refs"])
        state_referenced = {
            authority_id
            for argument in state_arguments.values()
            for authority_id in argument["authority_refs"]
        }
        unknown = (referenced | state_referenced) - authorities.keys()
        if unknown:
            raise PacketError(f"unknown authority references: {sorted(unknown)}")
        packet = cls(
            case_id=issues_doc["case_id"],
            version=versions.pop(),
            overview=(directory / "overview.md").read_text(encoding="utf-8"),
            record=(directory / "agreed_record.md").read_text(encoding="utf-8"),
            issues=issues,
            burden_map=burden,
            authorities=authorities,
            state_arguments=state_arguments,
            round_issues=round_issues,
        )
        tagged = packet.tagged_record
        if tagged:
            missing_refs = {reference for issue in issues.values() for reference in issue["record_refs"]} - tagged.keys()
            if missing_refs:
                raise PacketError(f"issues cite record passages that are not in the agreed record: {sorted(missing_refs)}")
        for argument_id in state_arguments:
            packet.render_state_reply(argument_id)
        return packet

    def context_for_round(self, round_id: RoundId) -> dict:
        issue_ids = (self.round_issues or STUDY_ROUND_ISSUES)[round_id]
        issues = [self.issues[issue_id] for issue_id in issue_ids]
        authority_ids = set(self.burden_map["standing_burden"]["authority_refs"])
        for issue in issues:
            authority_ids.update(issue["authority_refs"])
        return {
            "record_excerpt": self.record,
            "issues": issues,
            "standing_burden": self.burden_map["standing_burden"],
            "issue_burdens": {
                issue_id: self.burden_map["issues"][issue_id] for issue_id in issue_ids
            },
            "authorities": [
                {
                    key: self.authorities[item][key]
                    for key in ("id", "title", "citation", "proposition")
                }
                for item in sorted(authority_ids)
            ],
        }

    def authority(self, authority_id: str) -> Authority:
        try:
            entry = self.authorities[authority_id]
        except KeyError as exc:
            raise PacketError(f"unknown authority id: {authority_id}") from exc
        return Authority(**{key: entry[key] for key in Authority.model_fields})

    def citations(self, authority_ids: list[str]) -> list[Citation]:
        unknown = set(authority_ids) - self.authorities.keys()
        if unknown:
            raise PacketError(f"model returned unsupported authorities: {sorted(unknown)}")
        return [Citation(**{key: self.authorities[item][key] for key in Citation.model_fields}) for item in authority_ids]

    def render_state_reply(self, argument_id: str) -> tuple[str, list[str]]:
        try:
            argument = self.state_arguments[argument_id]
        except KeyError as exc:
            raise PacketError(f"model selected unknown State argument: {argument_id}") from exc
        text, authority_ids = self.normalize_reply(argument["text"])
        if set(authority_ids) != set(argument["authority_refs"]):
            raise PacketError(f"State argument {argument_id!r} has inconsistent authority markers")
        return text, authority_ids

    @property
    def tagged_record(self) -> dict[str, str]:
        """Record passages written as "- [record.key] text" (user-built packets); empty for the Ahmed packet, whose
        passages are indexed by position in case_rag.CaseRag."""
        return {match.group(1): match.group(2) for line in self.record.splitlines() if (match := RECORD_TAG.match(line))}

    @property
    def record_references(self) -> set[str]:
        return {reference for issue in self.issues.values() for reference in issue["record_refs"]}

    def sanitize_student_text(self, text: str) -> tuple[str, bool]:
        allowed = {
            match.group(0).casefold()
            for authority in self.authorities.values()
            for match in re.finditer(r"\b(?:PLD\s+\d{4}\s+SC\s+\d+|\d{4}\s+SCMR\s+\d+)\b", authority["citation"], re.I)
        }
        found_unsupported = False

        def replace(match: re.Match[str]) -> str:
            nonlocal found_unsupported
            if match.group(0).casefold() in allowed:
                return match.group(0)
            found_unsupported = True
            return "[CLAIMED AUTHORITY NOT IN PACKET]"

        sanitized = re.sub(
            r"\b(?:PLD\s+\d{4}\s+SC\s+\d+|\d{4}\s+SCMR\s+\d+)\b",
            replace,
            text,
            flags=re.I,
        )
        return sanitized, found_unsupported

    def normalize_reply(self, text: str) -> tuple[str, list[str]]:
        bracketed = set(re.findall(r"\[([A-Z][A-Z0-9-]+)\]", text))
        unknown = bracketed - self.authorities.keys()
        if unknown:
            raise PacketError(f"model returned unsupported authorities: {sorted(unknown)}")
        for authority_id, authority in self.authorities.items():
            for alias in authority.get("aliases", []):
                text = re.sub(
                    rf"(?<!\w){re.escape(alias)}(?!\w)",
                    f"[{authority_id}]",
                    text,
                    flags=re.I,
                )
            for match in re.finditer(
                r"\b(?:PLD\s+\d{4}\s+SC\s+\d+|\d{4}\s+SCMR\s+\d+)\b",
                authority["citation"],
                re.I,
            ):
                text = re.sub(re.escape(match.group(0)), f"[{authority_id}]", text, flags=re.I)
        for authority_id in sorted(self.authorities, key=len, reverse=True):
            text = re.sub(rf"(?<!\[)\b{re.escape(authority_id)}\b(?!\])", f"[{authority_id}]", text)
        authority_ids = list(dict.fromkeys(re.findall(r"\[([A-Z][A-Z0-9-]+)\]", text)))
        self.citations(authority_ids)
        cleaned = re.sub(r"\[[A-Z][A-Z0-9-]+\]", "", text)
        if re.search(r"\b(?:PLD\s+\d{4}|\d{4}\s+SCMR|section\s+\d+[A-Za-z]?|Article\s+\d+[A-Za-z]?)\b", cleaned, re.I):
            raise PacketError("legal citations must use only packet authority markers")
        return text, authority_ids

    def mark_statute_sections(self, text: str) -> str:
        """Case-diary only (the frozen study keeps strict validation): rewrite a bare "section 161 CrPC" / "Article 122
        QSO" as its packet marker when the number belongs to exactly one statute authority; anything else is left for
        normalize_reply to reject as before."""
        owners: dict[str, set[str]] = {}
        for authority_id, authority in self.authorities.items():
            if is_case_law(authority_id, authority):
                continue  # case-law ids carry years, not section numbers
            for number in re.findall(r"\d+", authority_id):
                owners.setdefault(number, set()).add(authority_id)
        statute = r"(?:\s+(?:of\s+the\s+)?(?:CrPC|Cr\.\s?P\.\s?C\.?|PPC|P\.\s?P\.\s?C\.?|QSO|Qanun-e-Shahadat(?:\s+Order)?|Code\s+of\s+Criminal\s+Procedure|Pakistan\s+Penal\s+Code))?"
        pattern = rf"\b(?:sections?|ss?\.|articles?|arts?\.)\s*(\d+)[A-Za-z]?(?:\(\w+\))*(?:\s*(?:,|and|-|to)\s*\d+(?:\(\w+\))*)*{statute}"

        def replace(match: re.Match[str]) -> str:
            candidates = owners.get(match.group(1), set())
            return f"[{next(iter(candidates))}]" if len(candidates) == 1 else match.group(0)

        return re.sub(pattern, replace, text, flags=re.I)

    def validate_reply(self, text: str, authority_ids: list[str]) -> None:
        normalized, derived_ids = self.normalize_reply(text)
        if normalized != text or derived_ids != authority_ids:
            raise PacketError("reply authority markers and authority_ids must match exactly")

    @staticmethod
    def reviewer_approved(directory: Path) -> bool:
        text = (directory / "reviewer_signoff.md").read_text(encoding="utf-8")
        reviewed = re.search(r"^\s*-?\s*Packet version reviewed:\s*`?([^`\r\n]+?)`?\s*$", text, re.M | re.I)
        try:
            current = yaml.safe_load((directory / "disputed_issues.yaml").read_text(encoding="utf-8"))["version"]
        except (KeyError, TypeError, yaml.YAMLError):
            return False
        return bool(
            reviewed
            and reviewed.group(1).strip() == current
            and re.search(r"^\s*-?\s*Approved for baseline measurement:\s*Yes\s*$", text, re.M | re.I)
        )
