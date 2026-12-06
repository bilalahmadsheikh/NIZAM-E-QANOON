"""Judgment paragraphs into L4's evidence packet (ANSWER-COMPOSITION §5 stage 4; D-190).

    items = packet_items(ctx)                       # ctx: a PrecedentContext the precedent gate passed (S2, D-174)
    packet = from_grounding(law_context, extra_items=items, precedent_coverage=coverage_of(ctx))

L5 imports L4's packet type (L5 may call L4; L4 never calls L5, docs/05 §2.1). Only a gated context may be cited
(INV-2), so an ungated one is refused here, not filtered later. A paragraph's text is the one the reader showed:
withheld names are already replaced (D-131). Machine-read negative treatments awaiting review are never facts
(docs/06 §5.1): they do not enter the packet.
"""
from __future__ import annotations

from nizam.domain.precedent.context import PrecedentContext
from nizam.generation.packet import PacketItem


def packet_items(ctx: PrecedentContext) -> tuple:
    if not isinstance(ctx, PrecedentContext):
        raise TypeError(f"judgment items come from a PrecedentContext, not {type(ctx).__name__}")
    if not ctx.gated:
        raise ValueError("this precedent context did not pass the precedent gate: it is discovery, not evidence")
    out = []
    for it in ctx.items:
        facts = [("court", it.court)]
        if it.decided_on:
            facts.append(("decided_on", it.decided_on.isoformat()))
        elif it.decided_no_later_than:
            facts.append(("decided_no_later_than", it.decided_no_later_than.isoformat()))
        else:
            facts.append(("decided_on", "undated"))
        facts.append(("authority_for_this_forum", (it.authority or {}).get("status") or "not_recorded"))
        if it.interprets:
            facts.append(("reads_provisions_in_this_packet", len(it.interprets)))
            # D-285: the court read a text of the provision since replaced (version notes, D-173 step 5): the writer
            # is told, so the answer says so instead of presenting an old reading as the law today
            if any(v == "earlier_text" for v in it.interprets.values()):
                facts.append(("decided_on_an_earlier_text", True))
        if it.names_withheld:
            facts.append(("names_withheld", True))
        # D-280: the judgment's opening paragraphs first (its situation), then the paragraph that reads the law; each a
        # citable paragraph with its own record citation. A paragraph already in the packet is not added twice.
        reads = tuple(sorted(it.interprets))           # the packet's units this judgment cites (records, D-282)
        seen = {x.key for x in out}
        for op in getattr(it, "opening", ()) or ():
            if op["paragraph_id"] not in seen and op["paragraph_id"] != it.paragraph_id and op.get("text"):
                out.append(PacketItem(kind="judgment_paragraph", role="facts", key=op["paragraph_id"],
                                      label=op["citation"], text=op["text"], judgment_id=it.judgment_id,
                                      facts=tuple(facts), reads=reads))
                seen.add(op["paragraph_id"])
        if it.paragraph_id not in seen:
            out.append(PacketItem(kind="judgment_paragraph", role="interpretation", key=it.paragraph_id,
                                  label=it.citation, text=it.text, judgment_id=it.judgment_id, facts=tuple(facts),
                                  reads=reads))
    return tuple(out)


def coverage_of(ctx: PrecedentContext) -> tuple:
    """the courts and years the library holds, as the context reported them"""
    return tuple(str(c) if not isinstance(c, (str, int, float)) else c for c in (ctx.coverage or []))
