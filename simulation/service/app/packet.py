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

# ---- case-diary repairs and masks (D-406) --------------------------------------------------------------------------
# Western digits for Urdu (Extended Arabic-Indic) and Arabic-Indic digits, so "دفعہ ۷۳" and "section 73" compare.
WESTERN_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
# The case memory's own ids (arguments A-n / S-n, concessions C-n, bench questions Q-n): the judge reads them in
# case_memory and was told to refer to arguments by claim; written as a bracketed citation they are not authorities.
MEMORY_MARKER = re.compile(r"\s*\[(?:A|S|C|Q)-\d+\]")
OUTSIDE_AUTHORITY = "[CLAIMED AUTHORITY NOT IN PACKET]"
# A section or Article reference, with an optional "of the <statute>" tail ("Section 73 of the Contract Act").
_STATUTE_WORD = r"(?:Act|Ordinance|Order|Code|Rules|Regulations|Laws?|Constitution)"
SECTION_REFERENCE = re.compile(
    rf"\b(?:sections?|ss?\.|articles?|arts?\.)\s*(\d+)[A-Za-z]?(?:\(\w+\))*"
    rf"(?:\s+of\s+(?:the\s+)?(?:[A-Za-z][\w'-]*\s+){{0,4}}{_STATUTE_WORD}(?:,?\s*\d{{4}})?)?", re.I)
# A statute named by title: capitalised words ending in a statute word ("the Contract Act", "Banking Ordinance 1979").
# "Order" is left out here: "the trial court's Order" is not an authority, and the packet's Orders resolve by alias.
STATUTE_NAME = re.compile(r"\b(?:[Tt]he\s+)?(?:[A-Z][\w'-]*\s+){1,5}(?:Act|Ordinance|Code|Rules|Regulations|Laws?)\b(?:,?\s*\d{4})?")
# A rule claimed from a body of law named in lower case ("the family-law notice rule", "the labour law requirement"):
# STATUTE_NAME needs capitals, so D-406 left these alone and the bench repeated one. "case law" is precedent in
# general, not a body of law, and is never masked.
GENERAL_LAW_RULE = re.compile(
    r"\b(?:the\s+)?(?!(?:case|the|this|that|a|an|any|of|our|its|their|same|such|which|what)[- ]laws?\b)"
    r"([a-z][a-z']*(?:-[a-z][a-z']*)*?)[- ]laws?(?:\s+[a-z][a-z'-]*){0,2}?\s+"
    r"(?:rules?|principles?|doctrines?|requirements?|provisions?|tests?)\b", re.I)
URDU_SECTION = re.compile(r"(?:دفعات|دفعہ|آرٹیکلز|آرٹیکل)\s*([0-9۰-۹٠-٩]+)[A-Za-z]?(?:\(\w+\))*")
# An Urdu statute title: one or two words before ایکٹ (Act), آرڈیننس (Ordinance) or لاء (law), never a particle.
URDU_PARTICLES = {"کا", "کی", "کے", "کو", "نے", "میں", "سے", "پر", "اور", "یا", "یہ", "وہ", "اس", "ان", "کہ", "ہے", "ہیں", "تحت", "جو", "بھی", "تو"}
URDU_STATUTE_NAME = re.compile(r"((?:[\u0600-\u06FF]+\s+){1,2})(?:ایکٹ|آرڈیننس|لاء)(?![\u0600-\u06FF])")
URDU_SENTENCE = re.compile(r"[^۔؟.?!]*[۔؟.?!]+|[^۔؟.?!]+")  # covers every character, so the pieces rejoin exactly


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
        owners = self.statute_owners()
        statute = r"(?:\s+(?:of\s+the\s+)?(?:CrPC|Cr\.\s?P\.\s?C\.?|PPC|P\.\s?P\.\s?C\.?|QSO|Qanun-e-Shahadat(?:\s+Order)?|Code\s+of\s+Criminal\s+Procedure|Pakistan\s+Penal\s+Code))?"
        pattern = rf"\b(?:sections?|ss?\.|articles?|arts?\.)\s*(\d+)[A-Za-z]?(?:\(\w+\))*(?:\s*(?:,|and|-|to)\s*\d+(?:\(\w+\))*)*{statute}"

        def replace(match: re.Match[str]) -> str:
            candidates = owners.get(match.group(1), set())
            return f"[{next(iter(candidates))}]" if len(candidates) == 1 else match.group(0)

        return re.sub(pattern, replace, text, flags=re.I)

    def statute_owners(self) -> dict[str, set[str]]:
        """Section / Article number -> the packet statute authorities whose id carries it."""
        owners: dict[str, set[str]] = {}
        for authority_id, authority in self.authorities.items():
            if is_case_law(authority_id, authority):
                continue  # case-law ids carry years, not section numbers
            for number in re.findall(r"\d+", authority_id):
                owners.setdefault(number, set()).add(authority_id)
        return owners

    def repair_markers(self, text: str) -> tuple[str, list[str]]:
        """Case-diary only (D-406): two slips that refused whole bench turns in the hearing benchmark, repaired only where
        the repair is certain; anything else is left for normalize_reply to reject as before.
        - a case-memory id written as a citation ("[A-2]", "[C-1]") is dropped: it names the diary's own record, not an
          authority, and the judge's prose already refers to the argument by its claim;
        - an id with a doubled prefix ("[CONST-CONST-10A]") becomes the packet id it collapses to, when that id exists.
        Returns the text and the repairs made (for the monitor)."""
        repairs: list[str] = []

        def memory(match: re.Match[str]) -> str:
            marker = match.group(0).strip()
            if marker[1:-1] in self.authorities:
                return match.group(0)
            repairs.append(marker)
            return ""

        def doubled(match: re.Match[str]) -> str:
            identifier = match.group(1)
            if identifier in self.authorities:
                return match.group(0)
            parts = identifier.split("-")
            collapsed = "-".join(part for index, part in enumerate(parts) if index == 0 or part != parts[index - 1])
            if collapsed != identifier and collapsed in self.authorities:
                repairs.append(f"[{identifier}] -> [{collapsed}]")
                return f"[{collapsed}]"
            return match.group(0)

        text = MEMORY_MARKER.sub(memory, text)
        if repairs:
            text = re.sub(r"\(\s*\)", "", text)  # "(see [A-2])" leaves "(see )"; a bare "()" goes
        text = re.sub(r"\[([A-Z][A-Z0-9-]+)\]", doubled, text)
        return text, repairs

    def mask_outside_authorities(self, text: str) -> tuple[str, bool]:
        """Case-diary only (D-406): before the bench reads counsel's text, hide every statute reference that does not
        resolve to this packet, so the judge cannot repeat or cite it (it named the outside authority in 13 of 29
        benchmark turns, although judge_v1 forbids it). sanitize_student_text already does this for PLD / SCMR reports.
        Kept: [ID] markers; a section / Article number that belongs to exactly one packet statute; a title whose words
        all occur in one packet authority's title, citation or aliases. Urdu: "دفعہ / آرٹیکل N" by number, and a
        one- or two-word title before ایکٹ / آرڈیننس / لاء unless its sentence cites a packet number.
        Returns the masked text and whether anything was masked."""
        owners = self.statute_owners()
        vocabularies = [set(re.findall(r"[a-z0-9]+", " ".join([entry["title"], entry["citation"], *entry.get("aliases", [])]).casefold()))
                        for entry in self.authorities.values()]
        found = False

        def resolves(number: str) -> bool:
            return len(owners.get(number.translate(WESTERN_DIGITS), ())) == 1

        def section(match: re.Match[str]) -> str:
            nonlocal found
            if resolves(match.group(1)):
                return match.group(0)
            found = True
            return OUTSIDE_AUTHORITY

        def title(match: re.Match[str]) -> str:
            nonlocal found
            words = set(re.findall(r"[a-z0-9]+", re.sub(r"^the\s+", "", match.group(0), flags=re.I).casefold()))
            if any(words <= vocabulary for vocabulary in vocabularies):
                return match.group(0)
            found = True
            return OUTSIDE_AUTHORITY

        def general_rule(match: re.Match[str]) -> str:
            nonlocal found
            # Only the words naming the body of law must belong to one packet authority ("rule" never does).
            words = set(re.findall(r"[a-z0-9]+", match.group(1).casefold()))
            if words and any(words <= vocabulary for vocabulary in vocabularies):
                return match.group(0)
            found = True
            return OUTSIDE_AUTHORITY

        def urdu_titles(sentence: str) -> str:
            nonlocal found
            if any(resolves(number) for number in URDU_SECTION.findall(sentence)):
                return sentence  # "کنٹریکٹ ایکٹ کی دفعہ 73" with 73 a packet section: the title is the packet's

            def replace(match: re.Match[str]) -> str:
                nonlocal found
                words = match.group(1).split()
                particles = []
                while words and words[0] in URDU_PARTICLES:
                    particles.append(words.pop(0))
                if not words:
                    return match.group(0)  # "اس ایکٹ" (this Act) refers back; it names nothing new
                found = True
                return " ".join([*particles, OUTSIDE_AUTHORITY])

            return URDU_STATUTE_NAME.sub(replace, sentence)

        pieces = re.split(r"(\[[^\]]*\])", text)  # markers (and an earlier mask) are never touched
        for index in range(0, len(pieces), 2):
            piece = URDU_SECTION.sub(section, "".join(urdu_titles(part) for part in URDU_SENTENCE.findall(pieces[index])))
            piece = SECTION_REFERENCE.sub(section, piece)
            piece = STATUTE_NAME.sub(title, piece)
            pieces[index] = GENERAL_LAW_RULE.sub(general_rule, piece)
        return "".join(pieces), found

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
