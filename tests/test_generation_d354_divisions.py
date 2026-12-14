"""D-354 (A1): the Parts and Chapters a provision sits in reach the writer and the citation, from records.

The D-349 open question: CrPC s. 265K's item said "this Chapter" with no Chapter named, and the writer denied a
Court of Session's power to acquit (golden dev S6-P06). Assembly already reads the divisions (Evidence.divisions);
the packet dropped them.
"""
from __future__ import annotations

from datetime import date
from types import SimpleNamespace

from nizam.generation.packet import (EvidencePacket, PacketItem, division_name, division_names, from_grounding,
                                     from_record, to_record)
from nizam.generation.prompt import compile_prompt
from nizam.generation.contracts import GenerationRequest
from nizam.retrieval.assembly import EvidenceItem
from nizam.retrieval.gate import GroundingContext

S265K = ("If, upon taking the evidence for the prosecution and examining the accused, the Court considers that there "
         "is no evidence that the accused committed the offence, the Court shall record an order of acquittal.")
CH = (("chapter", "XXII-A", "Trial before High Courts and Courts of Session"),)


def _evidence(divisions=CH):
    return EvidenceItem(
        unit_id="u265k", provision_id="p265k", instrument_id="crpc", role="governing", inclusion_reason="rank 1",
        citation="Code of Criminal Procedure, 1898, s. 265K", heading="Power of Court to acquit accused at any stage",
        text=S265K, nodes=(("p265k", "v265k", "section", "265K"),), divisions=divisions,
        law={"title": "Code of Criminal Procedure, 1898", "year": 1898, "jurisdiction": "fed"}, amendments=(),
        delegated=(), source={"url": "https://example.invalid/crpc.pdf", "pages": (120, 121)},
        as_of=date(2026, 12, 14), territory=None, rank=1)


def _ctx(*ev):
    return GroundingContext(query=SimpleNamespace(text="Can a Court of Session acquit before the defence?"),
                            filters=SimpleNamespace(as_of=date(2026, 12, 14), territory=None, jurisdictions=("fed",)),
                            items=(), confidence=0.9, threshold=0.5, gate={}, trace={}, evidence=tuple(ev))


def test_the_packet_carries_the_divisions_from_the_evidence():
    p = from_grounding(_ctx(_evidence()))
    assert p.items[0].divisions == CH
    assert division_names(p.items[0].divisions) == ("Chapter XXII-A (Trial before High Courts and Courts of Session)",)


def test_the_writer_reads_where_the_unit_sits():
    p = from_grounding(_ctx(_evidence()))
    pr = compile_prompt(GenerationRequest(request_id="r", task="legal_answer", packet=p))
    user = pr.messages[-1]["content"]
    assert "In: Chapter XXII-A (Trial before High Courts and Courts of Session)" in user


def test_a_part_and_a_chapter_are_named_top_down():
    two = (("part", "VI", "Proceedings in Prosecutions"), ("chapter", "XXII-A", "Trial before Courts of Session"))
    p = from_grounding(_ctx(_evidence(two)))
    user = compile_prompt(GenerationRequest(request_id="r", task="legal_answer", packet=p)).messages[-1]["content"]
    assert "In: Part VI (Proceedings in Prosecutions) > Chapter XXII-A (Trial before Courts of Session)" in user
    assert division_name("chapter", "XXII-A", None) == "Chapter XXII-A"


def test_a_headless_division_is_never_shown():
    """the CrPC record: ss. 265A-265N sit in a headless 'Chapter XXII' (the XXII-A heading was lost); naming it
    beside s. 265K would be a wrong citation. Printed rule marks around a heading are removed."""
    divs = (("part", "VI", "PROCEEDINGS IN PROSECUTIONS"), ("chapter", "XXII", None), ("chapter", "I", "  "),
            ("chapter", "IX", "\u2014TRIAL BY COURT-MARTIAL"), ("chapter", "", "No label"))
    p = from_grounding(_ctx(_evidence(divs)))
    assert p.items[0].divisions == (("part", "VI", "PROCEEDINGS IN PROSECUTIONS"),
                                    ("chapter", "IX", "TRIAL BY COURT-MARTIAL"))


def test_a_unit_in_no_division_is_compiled_and_digested_as_before():
    no = from_grounding(_ctx(_evidence(())))
    assert no.items[0].divisions == ()
    assert "divisions" not in to_record(no)["items"][0]
    user = compile_prompt(GenerationRequest(request_id="r", task="legal_answer", packet=no)).messages[-1]["content"]
    assert "\nIn: " not in user
    # the same packet built without the field at all digests identically (statute packets of earlier runs keep theirs)
    it = no.items[0]
    bare = PacketItem(kind=it.kind, role=it.role, key=it.key, label=it.label, text=it.text, heading=it.heading,
                      unit_id=it.unit_id, version_ids=it.version_ids, facts=it.facts, notes=it.notes,
                      node_ids=it.node_ids, source=it.source)
    assert EvidencePacket(**{**no.__dict__, "items": (bare,)}).digest() == no.digest()


def test_divisions_enter_the_digest_and_survive_the_record():
    with_ = from_grounding(_ctx(_evidence()))
    without = from_grounding(_ctx(_evidence(())))
    assert with_.digest() != without.digest()            # the writer read them, so the record says so (INV-3)
    back = from_record(to_record(with_))
    assert back.items[0].divisions == CH and back.digest() == with_.digest()


def test_the_rendered_citation_names_the_chapter():
    from nizam.generation.render import _resolved
    from nizam.api.answers import citation_out
    p = from_grounding(_ctx(_evidence()))
    c = _resolved("E1", p.items[0], p)
    assert c.label == "Code of Criminal Procedure, 1898, s. 265K"           # the citation itself is unchanged
    assert c.divisions == ("Chapter XXII-A (Trial before High Courts and Courts of Session)",)
    assert citation_out(c)["divisions"] == ["Chapter XXII-A (Trial before High Courts and Courts of Session)"]


def test_a_judgment_item_has_no_divisions():
    j = PacketItem(kind="judgment_paragraph", role="interpretation", key="para1", label="LHC, Crl. A. 1/2020, para 7",
                   text="The court may acquit at any stage.", judgment_id="j1")
    assert j.divisions == ()
