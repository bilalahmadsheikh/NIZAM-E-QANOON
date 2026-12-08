from __future__ import annotations

import re
from dataclasses import dataclass

from .packet import CasePacket


@dataclass(frozen=True)
class RecordChunk:
    case_id: str
    reference_id: str
    section: str
    text: str


class CaseRag:
    """Small immutable retrieval index for one loaded case packet."""

    _record_refs = (
        "record.death", "record.motive", "record.cdr", "record.cctv", "record.recovery", "record.identification",
        "record.absences", "record.trial_finding", "record.appeal_grounds", "record.state_position",
    )
    _synonyms = {
        "see": {"identify", "identification", "lighting", "face", "sana"},
        "clearly": {"identify", "identification", "lighting", "face"},
        "recognize": {"identify", "identification", "face", "lighting"},
        "recognise": {"identify", "identification", "face", "lighting"},
        "face": {"identify", "identification", "lighting"},
        "phone": {"cdr", "tower", "mobile"},
        "cdr": {"phone", "tower", "mobile"},
        "call": {"cdr", "tower", "mobile"},
        "camera": {"cctv", "sedan", "driver"},
        "car": {"cctv", "sedan", "driver"},
        "knife": {"recovery", "storeroom", "fingerprints", "blood"},
    }
    _stopwords = {"a", "an", "and", "are", "be", "can", "could", "did", "do", "does", "for", "how", "i", "in", "is", "it", "of", "or", "the", "to", "was", "were", "what", "where", "who", "why", "you"}
    # ponytail: interrogative filler that survives _stopwords but carries no topic. A lone match on
    # one of these must not make a question "relevant"; grow this list rather than the retrieval logic.
    _generic_terms = {"show", "shows", "showed", "tell", "told", "say", "said", "give", "given", "get",
                      "see", "seen", "know", "known", "about", "there", "here", "this", "these", "those",
                      "then", "that", "like", "any", "some", "your", "me", "us", "please", "would"}
    # A record entity mentioned only in passing (a location, an object in an incidental clause).
    # On its own this makes a question "relevant" even when it asks for an attribute the record
    # never states (dimensions, colour, ownership). Only counts against relevance together with
    # _attribute_words below, so ordinary references ("near the building") are unaffected.
    _stop_entities = {"building", "car", "road", "street", "storeroom"}
    _attribute_words = {"tall", "height", "colour", "color", "make", "model", "old", "long", "far",
                         "big", "size", "weight", "which"}

    def __init__(self, packet: CasePacket) -> None:
        self.case_id = packet.case_id
        self.chunks = tuple(self._build(packet))

    @staticmethod
    def _lines(text: str) -> list[str]:
        return [line.strip(" -\t") for line in text.splitlines() if line.strip() and not line.startswith("#")]

    def _build(self, packet: CasePacket) -> list[RecordChunk]:
        chunks = [RecordChunk(packet.case_id, "case.scope", "case overview", " ".join(self._lines(packet.overview)))]
        record_lines = [line.strip()[2:] for line in packet.record.splitlines() if line.strip().startswith("- ")]
        for index, line in enumerate(record_lines):
            reference_id = self._record_refs[min(index, len(self._record_refs) - 1)]
            chunks.append(RecordChunk(packet.case_id, reference_id, "agreed record", line))
        active_reference = None
        section_lines: list[str] = []
        headings = {"trial finding": "record.trial_finding", "grounds of appeal": "record.appeal_grounds", "state position": "record.state_position"}
        for raw_line in packet.record.splitlines() + ["## END"]:
            if raw_line.startswith("## "):
                if active_reference and section_lines:
                    chunks.append(RecordChunk(packet.case_id, active_reference, "agreed record", " ".join(section_lines)))
                active_reference = headings.get(raw_line[3:].casefold())
                section_lines = []
            elif active_reference and raw_line.strip():
                section_lines.append(raw_line.strip(" -\t"))
        for issue in packet.issues.values():
            chunks.append(RecordChunk(packet.case_id, f"issue.{issue['id']}", "disputed issue", " ".join([issue["question"], *issue["evidentiary_limits"]])))
        for reference_id, text in (
            ("record.cdr", "Mobile CDR summary: Ahmed's phone connected to a broad-area tower between 7:58 p.m. and 8:42 p.m.; it does not place him inside Bilal's office."),
            ("record.cctv", "CCTV still description: a dark sedan entered at 8:06 p.m. and left at 8:39 p.m.; neither registration nor driver is visible."),
            ("record.recovery", "Knife recovery report: recovered from a shared storeroom; human blood was not identified as the deceased's and no usable fingerprints were recovered."),
        ):
            chunks.append(RecordChunk(packet.case_id, reference_id, "available evidence", text))
        return chunks

    @staticmethod
    def _terms(text: str) -> set[str]:
        return {term for term in re.findall(r"[a-z0-9]+", text.casefold()) if term not in CaseRag._stopwords}

    def retrieve(self, case_id: str, question: str, top_k: int = 3) -> tuple[list[RecordChunk], bool]:
        if case_id != self.case_id:
            raise ValueError("retrieval requested for a case outside this index")
        query_terms = self._terms(question)
        expanded = set(query_terms)
        for term in query_terms:
            expanded.update(self._synonyms.get(term, set()))
        ranked = []
        for chunk in self.chunks:
            terms = self._terms(chunk.text)
            score = len(query_terms & terms) * 3 + len(expanded & terms)
            ranked.append((score, chunk))
        ranked.sort(key=lambda item: item[0], reverse=True)
        top = [chunk for score, chunk in ranked if score > 0][:top_k]
        # A nonzero score can come from a single interrogative-filler collision ("show", "that"),
        # which previously marked plainly off-topic questions ("How tall is the building?") relevant
        # and left the strict unsupported-answer guard in _validate_witness_reply unreachable.
        # Require a returned passage to share a real content word, or a synonym-expansion hit.
        content_terms = {term for term in query_terms if len(term) >= 3 and term not in self._generic_terms}
        synonym_terms = expanded - query_terms
        # The overview describes the case and is never a source of facts, so a word shared only with it is not on topic.
        facts = [chunk for chunk in top if chunk.reference_id != "case.scope"]
        on_topic = any(
            (content_terms & self._terms(chunk.text)) or (synonym_terms & self._terms(chunk.text))
            for chunk in facts
        )
        # A question naming a real record entity but asking for an unrecorded attribute
        # ("how tall is the building?") still matches on the entity word alone. If every match
        # is a bare stop-entity term (no synonym hit, no other distinctive content word) and the
        # question itself asks for an attribute/identity ("tall", "which", "what colour"), treat
        # it as off-topic instead. Cheap, keyword-only; a full semantic check is still tracked in
        # service/WITNESS_GROUNDING_FOLLOWUPS.md for entity questions this does not cover.
        if on_topic and (self._attribute_words & query_terms):
            has_distinctive_match = any(
                ((content_terms & self._terms(chunk.text)) - self._stop_entities)
                or (synonym_terms & self._terms(chunk.text))
                for chunk in top
            )
            if not has_distinctive_match:
                on_topic = False
        # The overview is a case-scoped citation for an explicit unsupported answer, never a source of facts.
        return (top, True) if (top and on_topic) else ([self.chunks[0]], False)


def record_passages(packet: CasePacket) -> dict[str, str]:
    """Agreed-record passages by reference id: tagged lines for user-built packets, the positional index for Ahmed."""
    return packet.tagged_record or {chunk.reference_id: chunk.text for chunk in CaseRag(packet).chunks if chunk.reference_id.startswith("record.")}
