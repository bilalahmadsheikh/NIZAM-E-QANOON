"""G1a (docs/05 §6; D-192): the database renderer. Citations and quotations come from records; a handle whose record
changed since retrieval rejects the claims citing it, and is reported; a quotation is the record's exact words and
never a cut word."""
from __future__ import annotations

import json
from dataclasses import replace

import pytest

from nizam.generation.contracts import Draft
from nizam.generation.draft import propose
from nizam.generation.providers.fake import ScriptedProvider
from nizam.generation.render import render

from test_generation_g0 import PARA, S161, _packet, _reply, _req


class FakeReader:
    def __init__(self, live=None, paragraphs=None):
        self.live = live
        self.paras = paragraphs
        self.asked = []

    def live_versions(self, packet, version_ids):
        self.asked.append(tuple(version_ids))
        return set(version_ids) if self.live is None else set(self.live)

    def paragraphs(self, keys):
        if self.paras is not None:
            return self.paras
        return {"para1": {"text": PARA, "source_url": "https://court.example/j1.pdf"}}


def _draft(reply=None, packet=None):
    out = propose(_req(packet), ScriptedProvider(json.dumps(reply or _reply())))
    assert isinstance(out, Draft), out
    return out


def _whole_words():
    d = _reply()
    d["blocks"][1]["claims"][0]["support"][0]["quote"] = "Whoever, being or expecting to be a"   # located at 0-35
    return d


def test_every_used_handle_renders_from_its_record_and_quotes_are_exact_slices():
    p = _packet()
    r = render(_draft(_whole_words()), p, FakeReader())
    assert set(r.citations) == {"E1", "E2", "E3"} and not r.defects
    c1 = r.citations["E1"]
    assert c1.label == "Pakistan Penal Code, 1860, s. 161" and c1.version_ids == ("v161",) and c1.kind == "provision"
    assert r.citations["E3"].source_url == "https://court.example/j1.pdf"
    quoted = [q for cl in r.claims for q in cl.quotes]
    assert quoted and quoted[0].text == S161[0:35] == "Whoever, being or expecting to be a"
    assert all(cl.status == "rendered" for cl in r.claims)


def test_a_provision_no_longer_law_rejects_every_claim_citing_it_and_is_a_defect():
    r = render(_draft(_whole_words()), _packet(), FakeReader(live=set()))       # no pinned version is law any more
    by = {c.claim_id: c for c in r.claims}
    assert by["C1"].status == "rejected" and by["C1"].reason.startswith("CITATION_DRIFT")
    assert by["C2"].status == "rejected" and by["C3"].status == "rendered"       # C3 cites the judgment only
    assert {h for h, _ in r.defects} == {"E1", "E2"} and "E1" not in r.citations
    assert r.missing_facts[0][2] == ()                             # the fact's handles that no longer hold are dropped


def test_a_judgment_paragraph_that_changed_or_left_the_release_is_a_drift():
    changed = render(_draft(), _packet(), FakeReader(paragraphs={"para1": {"text": PARA + " (edited)"}}))
    assert ("E3", "the paragraph's shown text changed") in changed.defects
    gone = render(_draft(), _packet(), FakeReader(paragraphs={}))
    assert ("E3", "the paragraph is no longer released") in gone.defects
    assert {c.claim_id: c.status for c in gone.claims}["C3"] == "rejected"


@pytest.mark.parametrize("span,ok", [((0, 40), False),           # "...a publ|ic": ends inside a word
                                     ((0, 35), True),            # "...to be a"
                                     ((3, 20), False),           # starts inside "Whoever"
                                     ((0, 7), True)])            # "Whoever"
def test_a_quote_that_cuts_a_word_is_rejected(span, ok):
    # a span asked for directly (a short answer needs no quote), cut through a word or not
    d = _reply()
    d["blocks"][0]["claims"][0]["support"][0]["span"] = {"start": span[0], "end": span[1]}
    r = render(_draft(d), _packet(), FakeReader())
    c1 = {c.claim_id: c for c in r.claims}["C1"]
    assert (c1.status == "rendered") is ok, c1
    if ok:
        assert c1.quotes[0].text == S161[span[0]:span[1]]


def test_a_quoted_part_word_is_located_and_still_refused_as_a_cut_word():
    d = _reply()
    d["blocks"][1]["claims"][0]["support"][0]["quote"] = "eing or expecting to be a public"     # "b|eing": a start is never guessed (D-491 carries an end to its word)
    r = render(_draft(d), _packet(), FakeReader())
    assert {c.claim_id: c for c in r.claims}["C2"].reason.startswith("QUOTE_SPLITS_A_WORD")


def test_a_draft_from_another_packet_is_refused():
    other = replace(_packet(), question="Something else?")
    with pytest.raises(ValueError):
        render(_draft(), other, FakeReader())


def test_the_reader_is_asked_once_for_every_pinned_version():
    reader = FakeReader()
    render(_draft(), _packet(), reader)
    assert reader.asked == [("v161", "v171e")]
