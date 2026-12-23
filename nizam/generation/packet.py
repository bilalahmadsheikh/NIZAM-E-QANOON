"""The sealed evidence packet L4 reads (docs/05 §3; ANSWER-COMPOSITION §5 stage 4), and its request-local handles.

A packet is built from a passing GroundingContext only. An Abstention cannot become one (INV-2: abstention never
enters L4). Law evidence comes in the assembly's legal order (docs/04 §7); judgment paragraphs are added by L5
(nizam.domain.precedent.packet_items), from a precedent context that passed its own gate. L4 never calls L5: the
items are handed in.

Every item gets a handle E1..En in packet order. A handle is a request-local alias, never a public id (docs/05 §6):
the model cites handles, and the database renders what they name. The model reads each item's record label (e.g.
"Pakistan Penal Code, 1860, s. 161") as context, but may never write one.
"""
from __future__ import annotations

import hashlib
import re
import json
from dataclasses import dataclass, field
from datetime import date

from nizam.retrieval.gate import GroundingContext

KINDS = ("provision", "judgment_paragraph")
PROVISION_ROLES = ("governing", "qualification", "definition", "reference", "schedule")
# interpretation: the paragraph where the court read or applied the law (the one search matched); facts: the
# judgment's opening paragraphs, usually who the parties were and what happened (D-280: a judgment is explained with
# its situation, which one matched paragraph alone does not give)
# paragraph: one paragraph of a judgment being summarised, in reading order (D-288)
JUDGMENT_ROLES = ("interpretation", "facts", "paragraph")
# a sanity ceiling, not a selection (D-209): assembly caps whole units at 20, but in-scope definitions only by its
# 50,000-character budget (D-107), and they are short (one passing context held 56, the shortest 56 characters).
# 60 refused a passing context of 72 items; the prompt's size is bounded by the budget, not by this count
MAX_ITEMS = 250


@dataclass(frozen=True)
class PacketItem:
    kind: str                        # provision | judgment_paragraph
    role: str                        # PROVISION_ROLES or JUDGMENT_ROLES
    key: str                         # the citable node the item IS: a provision id or a judgment paragraph id (INV-4)
    label: str                       # the record's own citation, rendered from records (INV-1); read, never written
    text: str                        # the operative words, as served at as_of (provisions) or as shown (judgments)
    heading: str | None = None
    unit_id: str | None = None       # provisions: the unit (section, article) the node belongs to
    judgment_id: str | None = None
    version_ids: tuple = ()          # provisions: the versions the text was read from (INV-5)
    facts: tuple = ()                # ((name, value), ...) from records: the law's or the court's facts
    notes: tuple = ()                # printed amendment footnotes, verbatim
    node_ids: tuple = ()             # provisions: the nodes whose versions those are, same order
    source: tuple = ()               # ((name, value), ...): the official source url, its sha256, the pages
    # judgments (D-282): the unit ids of THIS packet's provisions the judgment cites, from records (its resolved
    # statute citations). The "applies" check reads it; empty for provisions, and then absent from the digest and the
    # record, so a statute-only packet digests and compiles exactly as before
    reads: tuple = ()
    # provisions (D-354, A1): the Parts and Chapters the unit sits in, top down, ((kind, label, heading), ...), from
    # records (assembly's Evidence.divisions). The writer reads them, so "this Chapter" in a provision's words is
    # understood, and the citation shows them. Empty for judgments and for units in no division, and then absent from
    # the digest and the record, as `reads` is
    divisions: tuple = ()

    def __post_init__(self):
        if self.kind not in KINDS:
            raise ValueError(f"packet item kind {self.kind!r}")
        roles = PROVISION_ROLES if self.kind == "provision" else JUDGMENT_ROLES
        if self.role not in roles:
            raise ValueError(f"{self.kind} item role {self.role!r}")
        if not self.key or not self.text:
            raise ValueError("a packet item needs its node id and its text")


@dataclass(frozen=True)
class EvidencePacket:
    question: str
    as_of: date
    territory: str | None
    jurisdictions: tuple
    items: tuple                     # PacketItem, packet order
    conflicts: tuple = ()            # {prevails, over, kind}: keys of items, statutory precedence (docs/04 §7)
    coverage: dict = field(default_factory=dict)
    precedent_coverage: tuple = ()   # the courts and years held, when judgment items are present

    @property
    def handles(self) -> tuple:
        return tuple(f"E{i}" for i in range(1, len(self.items) + 1))

    def item(self, handle: str) -> PacketItem:
        """the item a handle names; KeyError for a handle this packet did not issue"""
        if not (handle[:1] == "E" and handle[1:].isdigit()):
            raise KeyError(handle)
        i = int(handle[1:])
        if not 1 <= i <= len(self.items) or handle != f"E{i}":
            raise KeyError(handle)
        return self.items[i - 1]

    def handle_of(self, key: str) -> str | None:
        for h, it in zip(self.handles, self.items):
            if it.key == key:
                return h
        return None

    def digest(self) -> str:
        """sha256 of the packet's canonical form: what the prompt was built from (INV-3)"""
        body = dict(
            question=self.question, as_of=self.as_of.isoformat(), territory=self.territory,
            jurisdictions=list(self.jurisdictions),
            items=[dict(kind=i.kind, role=i.role, key=i.key, label=i.label, heading=i.heading, unit_id=i.unit_id,
                        judgment_id=i.judgment_id, version_ids=list(i.version_ids), node_ids=list(i.node_ids),
                        source=[list(s) for s in i.source], facts=[list(f) for f in i.facts],
                        notes=list(i.notes), text_sha256=hashlib.sha256(i.text.encode("utf-8")).hexdigest(),
                        **({"reads": list(i.reads)} if i.reads else {}),
                        **({"divisions": [list(d) for d in i.divisions]} if i.divisions else {}))
                   for i in self.items],
            conflicts=[dict(sorted(c.items())) for c in self.conflicts], coverage=self.coverage,
            precedent_coverage=list(self.precedent_coverage))
        return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False, default=str)
                              .encode("utf-8")).hexdigest()


def to_record(p: EvidencePacket) -> dict:
    """the packet as stored with its run (INV-3): everything, texts included, so a replay reads what the model read"""
    return dict(question=p.question, as_of=p.as_of.isoformat(), territory=p.territory,
                jurisdictions=list(p.jurisdictions),
                items=[dict(kind=i.kind, role=i.role, key=i.key, label=i.label, text=i.text, heading=i.heading,
                            unit_id=i.unit_id, judgment_id=i.judgment_id, version_ids=list(i.version_ids),
                            node_ids=list(i.node_ids), facts=[list(f) for f in i.facts], notes=list(i.notes),
                            source=[list(s) for s in i.source], **({"reads": list(i.reads)} if i.reads else {}),
                            **({"divisions": [list(d) for d in i.divisions]} if i.divisions else {}))
                       for i in p.items],
                # JSON-safe as the digest reads them (default=str), so a stored packet keeps its digest
                conflicts=_json_safe([dict(c) for c in p.conflicts]), coverage=_json_safe(p.coverage),
                precedent_coverage=_json_safe(list(p.precedent_coverage)))


def _json_safe(x):
    return json.loads(json.dumps(x, ensure_ascii=False, default=str))


def from_record(d: dict) -> EvidencePacket:
    items = tuple(PacketItem(kind=i["kind"], role=i["role"], key=i["key"], label=i["label"], text=i["text"],
                             heading=i.get("heading"), unit_id=i.get("unit_id"), judgment_id=i.get("judgment_id"),
                             version_ids=tuple(i.get("version_ids") or ()), node_ids=tuple(i.get("node_ids") or ()),
                             facts=tuple(tuple(f) for f in i.get("facts") or ()),
                             notes=tuple(i.get("notes") or ()), source=tuple(tuple(s) for s in i.get("source") or ()),
                             reads=tuple(i.get("reads") or ()),
                             divisions=tuple(tuple(x) for x in i.get("divisions") or ()))
                  for i in d["items"])
    return EvidencePacket(question=d["question"], as_of=date.fromisoformat(d["as_of"]), territory=d.get("territory"),
                          jurisdictions=tuple(d.get("jurisdictions") or ()), items=items,
                          conflicts=tuple(dict(c) for c in d.get("conflicts") or ()), coverage=d.get("coverage") or {},
                          precedent_coverage=tuple(d.get("precedent_coverage") or ()))


_HEAD_EDGE = re.compile(r"^[\s_\-\u2013\u2014.:]+|[\s_\-\u2013\u2014:]+$")


# D-417 (E2E check finding 9): a division heading printed in capitals that the segmenter ran on into the words after
# it -- the Punjab Penal Code's "OF OFFENCES AFFECTING THE HUMAN BODY of offences Affecting Life" (its cross-heading),
# "FIXED-TAXED SERVICES The services enumerated below, shall be ..." (the next sentence). Four released headings have
# this shape; the capitals are the heading, so only they are shown. A heading not wholly or mainly in capitals is
# never cut.
_RUN_ON = re.compile(r"^([A-Z][A-Z0-9 ,:&()'\-]{8,}[A-Z)])\s+(?=(?:of|Of|the|The|and|for|in)\s+[a-z]).*$")


def _divisions(divs) -> tuple:
    """((kind, label, heading), ...) as records give them, whitespace folded and the printed rule marks around a
    heading ("__", "—", "- ") removed. A division is kept only with its label AND its printed heading (D-354): 36% of
    Part and Chapter records have no heading (7,760 of 21,476 on 14 Dec), and a headless one can be the wrong
    division -- CrPC ss. 265A-265N sit in a headless "Chapter XXII" because the Chapter XXII-A heading was lost in
    segmentation, so "Chapter XXII" beside s. 265K would be a wrong citation from a wrong record"""
    out = []
    for d in divs or ():
        kind, label, heading = (tuple(d) + (None, None, None))[:3]
        label = " ".join(str(label or "").split())
        heading = _HEAD_EDGE.sub("", " ".join(str(heading or "").split()))
        heading = _RUN_ON.sub(r"\1", heading)
        if kind and label and heading:
            out.append((str(kind), label, heading))
    return tuple(out)


def division_name(kind: str, label: str, heading: str | None) -> str:
    """'Chapter XXII-A (Of the trial before High Courts and Courts of Session)': the record's label and heading"""
    name = f"{'Chapter' if kind == 'chapter' else 'Part'} {label}"
    return name + (f" ({heading})" if heading else "")


def division_names(divisions: tuple) -> tuple:
    return tuple(division_name(*d) for d in divisions)


def _scalar_facts(d: dict | None) -> tuple:
    """the record facts a model may read: scalar values only, stable order"""
    out = []
    for k, v in sorted((d or {}).items()):
        if isinstance(v, (str, int, float, bool)) and v != "":
            out.append((str(k), v))
        elif isinstance(v, date):
            out.append((str(k), v.isoformat()))
    return tuple(out)


def from_grounding(context: GroundingContext, extra_items: tuple = (), precedent_coverage: tuple = ()
                   ) -> EvidencePacket:
    """The packet for a passing statute context, with any judgment paragraphs L5 hands in. TypeError for anything
    that is not a GroundingContext: an Abstention never becomes a packet (INV-2)."""
    if not isinstance(context, GroundingContext):
        raise TypeError(f"a packet is built from a passing GroundingContext, not {type(context).__name__}")
    if not context.evidence:
        raise ValueError("the context passed its gate but holds no evidence: nothing to generate from")
    items = []
    for e in context.evidence:
        pinned = [(n[0], n[1]) for n in e.nodes if len(n) > 1 and n[1]]
        src = dict(e.source or {})
        pages = src.pop("pages", None) or (None, None)
        items.append(PacketItem(
            kind="provision", role=e.role, key=e.provision_id, label=e.citation, text=e.text, heading=e.heading,
            unit_id=e.unit_id, version_ids=tuple(v for _, v in pinned), node_ids=tuple(p for p, _ in pinned),
            facts=_scalar_facts(e.law), notes=tuple(e.amendments),
            source=_scalar_facts({**src, "page_first": pages[0], "page_last": pages[-1]}),
            divisions=_divisions(getattr(e, "divisions", ()))))
    for x in extra_items:
        if not isinstance(x, PacketItem) or x.kind != "judgment_paragraph":
            raise TypeError("extra items are judgment paragraphs from a gated precedent context (L5)")
        items.append(x)
    if len(items) > MAX_ITEMS:
        raise ValueError(f"{len(items)} items exceed the packet's {MAX_ITEMS}")
    keys = [i.key for i in items]
    if len(set(keys)) != len(keys):
        raise ValueError("a node appears twice in the packet")
    # statutory precedence, by item key: a conflict names units; it is carried when both units are items
    unit_key = {}
    for i in items:
        if i.kind == "provision":
            unit_key.setdefault(i.unit_id, i.key)
    conflicts = tuple(dict(prevails=unit_key[c["prevails"]], over=unit_key[c["over"]], kind=c.get("kind"))
                      for c in context.conflicts
                      if c.get("prevails") in unit_key and c.get("over") in unit_key)
    f = context.filters
    return EvidencePacket(
        question=context.query.text, as_of=f.as_of, territory=getattr(f, "territory", None),
        jurisdictions=tuple(getattr(f, "jurisdictions", None) or ()), items=tuple(items), conflicts=conflicts,
        coverage=dict(context.coverage or {}), precedent_coverage=tuple(precedent_coverage))


def judgments_only(p: EvidencePacket) -> bool:
    """D-359 (B3): a legal answer from judgments alone, the precedent route (ANSWER-COMPOSITION stage 1): no provision
    passed the law gate, and the precedent gate (D-174) passed the judgments for the question itself"""
    return bool(p.items) and all(i.kind == "judgment_paragraph" for i in p.items)


def from_precedent(question: str, as_of, territory: str | None, jurisdictions: tuple, items: tuple,
                   precedent_coverage: tuple) -> EvidencePacket:
    """D-359 (B3): the packet for a precedent-route answer: the judgment paragraphs of a GATED precedent context
    (nizam.domain.precedent.packet.packet_items over a context_for(gate=True) PrecedentContext) and nothing else.
    INV-2: the caller holds a passed precedent gate; an abstention never becomes a packet."""
    if not items:
        raise ValueError("a precedent packet needs the gated context's judgment paragraphs")
    for x in items:
        if not isinstance(x, PacketItem) or x.kind != "judgment_paragraph":
            raise TypeError("a precedent packet holds judgment paragraphs from a gated precedent context only")
    if len(items) > MAX_ITEMS:
        raise ValueError(f"{len(items)} items exceed the packet's {MAX_ITEMS}")
    if len({i.key for i in items}) != len(items):
        raise ValueError("a node appears twice in the packet")
    return EvidencePacket(question=question, as_of=as_of, territory=territory, jurisdictions=tuple(jurisdictions or ()),
                          items=tuple(items), precedent_coverage=tuple(precedent_coverage))
