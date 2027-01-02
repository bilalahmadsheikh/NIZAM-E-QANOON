"""D-487: a slip of the press in an official copy is told beside the text and never corrected in it; a claim that copied one is put
right from another official text."""
from __future__ import annotations

import dataclasses

import pytest
from test_generation_g0 import _packet, _run
from test_judgment_drop import GOOD, _law, _law_reply

from nizam.generation.contracts import Draft
from nizam.generation.packet import from_record, to_record
from nizam.storage.printed_slips import Slip, holds, note, read_note, slips

SAID = note(Slip("a.b", "death for imprisonment for life", "death or imprisonment for life", "c.d"),
            "the official text of Punjab Prisons Rules, 1978, s. 175(b)")


def test_the_note_is_read_back_and_an_amendment_footnote_is_not_one():
    assert read_note(SAID) == ("death for imprisonment for life", "death or imprisonment for life")
    assert read_note("Subs. by Act II of 1997, s. 3, for “death”.") is None
    assert holds("punished with death 1[for imprisonment] for life, as ta'zir", "death for imprisonment for life")
    assert not holds("death or imprisonment for life", "death for imprisonment for life")


def test_every_entry_differs_and_names_two_texts():
    assert len({s.path for s in slips()} | {s.printed for s in slips()}) > len(slips())
    for s in slips():
        assert s.path != s.source and not holds(s.printed, s.right) and not holds(s.right, s.printed), s


def _slipped():
    p = _packet()
    e1 = dataclasses.replace(p.items[0], text=p.items[0].text + " It is punished with death for imprisonment for life.", notes=(SAID,))
    return dataclasses.replace(p, items=(e1, *p.items[1:]))


def test_a_claim_that_copied_the_slip_is_put_right_and_its_quotation_is_left_as_printed():
    printed = "It is punished with death for imprisonment for life."
    out = _run(_law_reply(*GOOD, _law("C4", "The offence carries death for imprisonment for life.", printed)), _slipped())
    assert isinstance(out, Draft), out
    c4 = next(c for b in out.blocks for c in b.claims if c.claim_id == "C4")
    assert c4.text == "The offence carries death or imprisonment for life."
    assert c4.support[0].quote == printed and "C4" in [m[0] for m in out.mended]
    plain = _run(_law_reply(*GOOD, _law("C4", "The offence carries death for imprisonment for life.")), _packet())
    assert "death for imprisonment" in next(c.text for b in plain.blocks for c in b.claims if c.claim_id == "C4")   # no note, no change


def test_the_record_keeps_the_note():
    p = _slipped()
    assert from_record(to_record(p)).items[0].notes == (SAID,)


def test_every_entry_still_holds_in_the_corpus():
    db = pytest.importorskip("nizam.storage.db")
    from nizam.storage.printed_slips import notes_for
    try:
        with db.connect() as probe:
            probe.execute("SELECT 1")
    except Exception:                                       # noqa: BLE001
        pytest.skip("no database")
    with db.connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT to_regclass('provision') IS NOT NULL AND EXISTS (SELECT 1 FROM provision WHERE path::text = "
                    "'fed.act.y1860_o147.ch_XVI.s_302')")
        if not cur.fetchone()[0]:
            pytest.skip("not the corpus")
        cur.execute("SELECT p.path::text, p.id::text, v.text_en FROM provision p JOIN provision_version v ON v.provision_id = p.id "
                    "WHERE p.is_active AND upper_inf(v.validity) AND p.path::text = ANY(%s)", ([s.path for s in slips()],))
        rows = cur.fetchall()
        ids = {path: pid for path, pid, _ in rows}
        said = notes_for(cur, {pid: text for _, pid, text in rows})
        assert notes_for(cur, {pid: "the older words" for _, pid, _t in rows}) == {}
        assert [s.path for s in slips() if ids.get(s.path) not in said] == []
