"""G1a, the database renderer (docs/05 §6; D-192): "the database, not the model, names the law".

    rendered = render(draft, packet, DatabaseReader())          # -> RenderedDraft

For every handle a draft uses, the renderer re-reads the record and proves it is the same evidence the model read:
  * a provision: every version the packet pinned is still law at the packet's date and place. Versions are immutable,
    so a version still returned is the same words, and the record label the packet carries is the record's (INV-1,
    INV-5);
  * a judgment paragraph: still released, and its shown text (withheld names replaced, D-131) equal to the packet's.
A handle that fails is a drift: every claim citing it is rejected, with the reason, and the drift is reported as a
defect (docs/05 §11: "citation resolution mismatch: material claim fails; defect alert"). Which claims are material
is T4's (G2); the renderer rejects, it never repairs.

A quotation is the record's exact words: the span the model asked for, sliced from the item's text. A span that
starts or ends inside a word is rejected (a cut word is not the law's word). The model never writes a quotation.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Protocol

from nizam.generation.contracts import Draft
from nizam.generation.packet import EvidencePacket, PacketItem, division_names
from nizam.shared.reader_heading import reader_heading


@dataclass(frozen=True)
class Quote:
    handle: str
    start: int
    end: int
    text: str                        # item.text[start:end], exactly


@dataclass(frozen=True)
class ResolvedCitation:
    """docs/05 §6 ResolvedCitation, as rendered: every field from records"""
    handle: str
    kind: str                        # provision | judgment_paragraph
    key: str                         # the provision node or the judgment paragraph (INV-4)
    label: str                       # the record's own citation
    heading: str | None
    unit_id: str | None
    judgment_id: str | None
    as_of: date
    territory: str | None
    version_ids: tuple
    source_url: str | None
    source_sha256: str | None
    pages: tuple | None              # (first, last)
    facts: tuple
    divisions: tuple = ()            # D-354 (A1): 'Chapter XXII-A (heading)', top down, from records; provisions only


@dataclass(frozen=True)
class RenderedClaim:
    block_id: str
    block_kind: str
    claim_id: str
    text: str
    citations: tuple                 # handles, in the order the claim gives them
    quotes: tuple                    # Quote
    status: str                      # rendered | rejected
    reason: str | None = None


@dataclass(frozen=True)
class RenderedDraft:
    draft: Draft
    citations: dict                  # {handle: ResolvedCitation}, for every handle the draft uses and that held
    claims: tuple                    # RenderedClaim, draft order
    missing_facts: tuple             # ((fact id, question, (handles...)), ...) with only handles that held
    defects: tuple                   # ((handle, reason), ...): drifts, for the defect alert
    verdicts: tuple = ()             # ((claim id, tier, pass | reject, reason), ...): every check, in order (INV-3)


class RenderReader(Protocol):
    def live_versions(self, packet: EvidencePacket, version_ids: list[str]) -> set[str]: ...

    def paragraphs(self, keys: list[str]) -> dict: ...      # {paragraph id: {text, source_url}}


class DatabaseReader:
    """the renderer's reads, through L2: operative_provision for provisions, the released views for judgments"""

    def __init__(self, connect_fn=None, judgments=None):
        self.connect_fn = connect_fn
        self.judgments = judgments           # an open JudgmentRead to reuse (the API's pool); else one per call

    def live_versions(self, packet: EvidencePacket, version_ids: list[str]) -> set[str]:
        from nizam.storage import evidence_read
        from nizam.storage.lexical import Filters
        f = Filters(as_of=packet.as_of, territory=packet.territory, jurisdictions=tuple(packet.jurisdictions) or None)
        kwargs = {"connect_fn": self.connect_fn} if self.connect_fn else {}
        with evidence_read.session(f, **kwargs) as s:
            return s.live_versions(version_ids)

    def paragraphs(self, keys: list[str]) -> dict:
        from nizam.storage.judgment_read import JudgmentRead
        repo, own = (self.judgments, False) if self.judgments is not None else (JudgmentRead(), True)
        if own:
            repo.open()
        try:
            with repo.transaction() as conn:
                hits = JudgmentRead.paragraph_hits(conn, keys)
                urls = JudgmentRead.source_urls(conn, list({str(h["judgment_id"]) for h in hits.values()}))
        finally:
            if own:
                repo.close()
        return {str(k): dict(text=h["text"], source_url=urls.get(str(h["judgment_id"])))
                for k, h in hits.items()}


def _cuts_a_word(text: str, start: int, end: int) -> bool:
    inside = lambda i: 0 < i < len(text) and text[i - 1].isalnum() and text[i].isalnum()   # noqa: E731
    return inside(start) or inside(end)


def _resolved(handle: str, it: PacketItem, packet: EvidencePacket, source_url: str | None = None) -> ResolvedCitation:
    # D-419: the heading the reader sees, without print marks; the writer read the record as it is
    src = dict(it.source)
    pages = (src.get("page_first"), src.get("page_last")) if src.get("page_first") else None
    return ResolvedCitation(
        handle=handle, kind=it.kind, key=it.key, label=it.label, heading=reader_heading(it.heading), unit_id=it.unit_id,
        judgment_id=it.judgment_id, as_of=packet.as_of, territory=packet.territory, version_ids=it.version_ids,
        source_url=source_url or src.get("url"), source_sha256=src.get("sha256"), pages=pages, facts=it.facts,
        divisions=division_names(it.divisions))


def render(draft: Draft, packet: EvidencePacket, reader: RenderReader) -> RenderedDraft:
    if draft.packet_digest != packet.digest():
        raise ValueError("the draft was proposed from another packet")
    used: list[str] = []
    for b in draft.blocks:
        for c in b.claims:
            used += [s.handle for s in c.support]
    for f in draft.missing_facts:
        used += list(f.turns_on)
    used = list(dict.fromkeys(used))
    prov = [h for h in used if packet.item(h).kind == "provision"]
    paras = [h for h in used if packet.item(h).kind == "judgment_paragraph"]

    defects: list[tuple] = []
    held: dict[str, ResolvedCitation] = {}
    pinned = [v for h in prov for v in packet.item(h).version_ids]
    live = reader.live_versions(packet, pinned) if pinned else set()
    for h in prov:
        it = packet.item(h)
        gone = [v for v in it.version_ids if v not in live]
        if not it.version_ids or gone:
            defects.append((h, "no pinned version" if not it.version_ids else
                            f"{len(gone)} of {len(it.version_ids)} pinned versions no longer law at "
                            f"{packet.as_of.isoformat()}"))
        else:
            held[h] = _resolved(h, it, packet)
    shown = reader.paragraphs([packet.item(h).key for h in paras]) if paras else {}
    for h in paras:
        it = packet.item(h)
        rec = shown.get(it.key)
        if rec is None:
            defects.append((h, "the paragraph is no longer released"))
        elif rec["text"] != it.text:
            defects.append((h, "the paragraph's shown text changed"))
        else:
            held[h] = _resolved(h, it, packet, rec.get("source_url"))

    drifted = {h for h, _ in defects}
    claims = []
    for b in draft.blocks:
        for c in b.claims:
            handles = tuple(dict.fromkeys(s.handle for s in c.support))
            bad = [h for h in handles if h in drifted]
            quotes, reason = [], None
            if bad:
                reason = f"CITATION_DRIFT: {', '.join(bad)}"
            else:
                for s in c.support:
                    if s.span is None:
                        continue
                    text = packet.item(s.handle).text
                    a, z = s.span
                    if _cuts_a_word(text, a, z):
                        reason = f"QUOTE_SPLITS_A_WORD: {s.handle} {a}-{z}"
                        break
                    quotes.append(Quote(s.handle, a, z, text[a:z]))
            claims.append(RenderedClaim(
                block_id=b.block_id, block_kind=b.kind, claim_id=c.claim_id, text=c.text, citations=handles,
                quotes=tuple(quotes) if reason is None else (), status="rejected" if reason else "rendered",
                reason=reason))
    # D-350: a missing-fact question cut at its length limit is not asked (it would be shown half-written); it is
    # dropped with its verdict, in the record (INV-3). The claims are the answer and are judged on their own
    from nizam.generation.t0 import cut_question
    cut = {f.fact_id for f in draft.missing_facts if cut_question(f.question)}
    facts = tuple((f.fact_id, f.question, tuple(h for h in f.turns_on if h in held)) for f in draft.missing_facts
                  if f.fact_id not in cut)
    verdicts = tuple((c.claim_id, "render", "reject" if c.status == "rejected" else "pass", c.reason) for c in claims)
    verdicts += tuple((f.fact_id, "render", "reject", "QUESTION_CUT_OFF: the question reaches its length limit")
                      for f in draft.missing_facts if f.fact_id in cut)
    return RenderedDraft(draft=draft, citations={h: held[h] for h in used if h in held}, claims=tuple(claims),
                         missing_facts=facts, defects=tuple(defects), verdicts=verdicts)
