"""D-395 (owner, 19 Dec 2026; measured offline in D-394): a judgment claim that fails T0 is withheld and the rest of the
answer stands, only when every T0 error is a judgment claim's. Everything else still rejects the whole reply
(docs/05 §T0). A withheld claim takes every claim about the same judgment with it, is kept in the INV-3 record,
is told to the reader, and is never training data."""
from __future__ import annotations

import json

from test_generation_g0 import PARA, QUOTE_C3, _packet, _reply, _req, _run

from nizam.generation import t0
from nizam.generation.contracts import Draft, GenerationFailure, GenerationRequest
from nizam.generation.draft import propose
from nizam.generation.packet import EvidencePacket, PacketItem
from nizam.generation.providers.fake import ScriptedProvider

MISQUOTE = "anyone and everyone who commits such an offence was made liable"          # not in PARA (S2-U04's kind)


def _packet2():
    """the G0 packet with a second paragraph of the same judgment (E4) and a paragraph of another judgment (E5)"""
    p = _packet()
    extra = (PacketItem(kind="judgment_paragraph", role="interpretation", key="para2", label="LHC/CRLA/1/2020 para 8",
                        text="The accused was a public servant at the time.", judgment_id="j1",
                        facts=(("court", "LHC"),), reads=("u161",)),
             PacketItem(kind="judgment_paragraph", role="interpretation", key="para9", label="SC/CA/2/2021 para 3",
                        text=PARA, judgment_id="j2", facts=(("court", "SC"),), reads=("u161",)))
    return EvidencePacket(question=p.question, as_of=p.as_of, territory=p.territory, jurisdictions=p.jurisdictions,
                          items=p.items + extra)


def _claim(cid, handle, quote, text="A court has held that the offence is complete once the payment is accepted."):
    return {"claim_id": cid, "text": text, "support": [{"handle": handle, "role": "primary", "quote": quote}],
            "epistemic": "source_stated", "risk_tags": []}


def test_a_misquoted_judgment_claim_is_withheld_and_the_law_stands():
    d = _reply()
    d["blocks"][2]["claims"][0]["support"][0]["quote"] = MISQUOTE
    out = _run(d)
    assert isinstance(out, Draft)
    assert [(w[0], w[1]) for w in out.withheld] == [("C3", ("j1",))]
    assert "C3:" in out.withheld[0][2]
    assert [b.kind for b in out.blocks] == ["short_answer", "conditional_application"]      # empty block gone


def test_every_claim_about_the_same_judgment_goes_with_it_and_no_other():
    p = _packet2()
    d = _reply()
    d["blocks"][2]["claims"] = [_claim("C3", "E3", MISQUOTE),
                                _claim("C4", "E4", "a public servant at the time", "The person was an official then."),
                                _claim("C5", "E5", QUOTE_C3, "Another court has held the same of acceptance.")]
    out = _run(d, p)
    assert isinstance(out, Draft), out
    assert [(w[0], w[1]) for w in out.withheld] == [("C3", ("j1",)), ("C4", ("j1",))]
    assert out.withheld[1][2] == "about the same judgment as a withheld claim"
    assert [c.claim_id for b in out.blocks for c in b.claims] == ["C1", "C2", "C5"]        # j2's claim stays


def test_an_error_outside_judgment_claims_still_refuses_the_whole_reply():
    d = _reply()
    d["blocks"][2]["claims"][0]["support"][0]["quote"] = MISQUOTE
    d["missing_facts"][0]["question"] = "Was it paid on 12 March 2020?"                     # a date: not a judgment claim
    out = _run(d)
    assert isinstance(out, GenerationFailure) and out.code == "FORBIDDEN_CONTENT" and out.detail.startswith("F1")


def test_a_law_claims_support_error_refuses_with_the_same_detail_as_before():
    d = _reply()
    d["blocks"][2]["claims"][0]["support"][0]["quote"] = MISQUOTE
    d["blocks"][1]["claims"][0]["support"][0]["quote"] = "words that are nowhere in the section at all"
    out = _run(d)
    assert isinstance(out, GenerationFailure) and out.code == "SUPPORT_INVALID"
    assert out.detail.startswith("C2:") and "C3:" in out.detail                            # every support error, in order


def test_nothing_left_after_withholding_refuses():
    d = _reply(blocks=[{"block_id": "B3", "kind": "interpretation", "claims": [_claim("C3", "E3", MISQUOTE)]}],
               missing_facts=[])
    out = _run(d)
    assert isinstance(out, GenerationFailure) and out.code == "SUPPORT_INVALID"


def test_a_judgment_summary_is_never_cut_down():
    p = _packet()
    req = GenerationRequest(request_id="r1", task="judgment_summary", packet=p)
    d = {"blocks": [{"block_id": "B1", "kind": "holding", "claims": [_claim("C1", "E3", MISQUOTE)]}]}
    out = propose(req, ScriptedProvider(json.dumps(d)))
    assert isinstance(out, GenerationFailure)


def test_a_claim_citing_a_judgment_and_a_provision_is_not_a_judgment_claim():
    p = _packet()
    d = _reply()
    d["blocks"][2]["claims"][0]["support"] = [{"handle": "E3", "role": "primary", "quote": MISQUOTE},
                                              {"handle": "E1", "role": "primary"}]
    assert t0.judgment_claims(d, p) == set()
    assert isinstance(_run(d), GenerationFailure)


def test_the_reader_is_told_and_a_judgment_still_cited_keeps_its_card():
    from types import SimpleNamespace

    from nizam.api.answers import withheld_out
    w = (("C3", ("j1",), "C3: the quoted words are not in E3"),)
    gone = withheld_out(w, {"E1": SimpleNamespace(judgment_id=None)})
    assert gone["judgments"] == 1 and gone["claims"] == 1 and "one of the judgments found" in gone["note"]
    kept = withheld_out(w, {"E4": SimpleNamespace(judgment_id="j1")})
    assert kept["judgments"] == 0
    assert withheld_out((), {}) is None


def test_a_withheld_reply_is_never_clean_training_data():
    from tools.finetune.grading import Grade
    g = Grade(True, "VERIFIED", cites_rule=True)
    assert g.clean
    assert not Grade(True, "VERIFIED", cites_rule=True, withheld=(("C3", ("j1",), "x"),)).clean


def test_the_inv3_record_keeps_what_was_withheld():
    from nizam.generation.generate import withheld_record
    d = _reply()
    d["blocks"][2]["claims"][0]["support"][0]["quote"] = MISQUOTE
    out = _run(d)
    rec = withheld_record(out)
    assert rec[0]["claim"] == "C3" and rec[0]["judgments"] == ["j1"] and rec[0]["reason"].startswith("C3:")
    assert json.loads(json.dumps(rec)) == rec                                                # stored as JSON, compared on replay
    assert propose(_req(), ScriptedProvider(json.dumps(d))).withheld == out.withheld        # deterministic: replays agree


def test_a_rule_claim_resting_on_a_judgment_alone_is_shown_with_its_case():
    """D-485: custody of a son until seven, in the court's own words, was filed as a rule and lost"""
    d = _reply()
    d["blocks"].append({"block_id": "B9", "kind": "rule", "claims": [
        _claim("C9", "E3", QUOTE_C3, "The offence is complete once the payment is accepted by the officer.")]})
    out = _run(d)
    assert isinstance(out, Draft), out
    assert out.withheld == () and [m[0] for m in out.mended] == ["C9"]
    assert [b.kind for b in out.blocks for c in b.claims if c.claim_id == "C9"] == ["interpretation"]
    assert len({b.block_id for b in out.blocks}) == len(out.blocks)
    for b in d["blocks"]:                                   # with no such block in the reply, one is made for it
        b["claims"] = [c for c in b["claims"] if b["kind"] != "interpretation"]
    d["blocks"] = [b for b in d["blocks"] if b["claims"]]
    out = _run(d)
    assert [b.kind for b in out.blocks for c in b.claims if c.claim_id == "C9"] == ["interpretation"]


def test_a_rule_claim_citing_a_judgment_beside_a_section_is_withheld():
    d = _reply()
    mixed = _claim("C9", "E3", QUOTE_C3, "The offence is complete once the payment is accepted by the officer.")
    mixed["support"].append({"handle": "E1", "role": "definition", "quote": None})
    d["blocks"].append({"block_id": "B9", "kind": "rule", "claims": [mixed]})
    out = _run(d)
    assert isinstance(out, Draft), out
    assert "C9" in [w[0] for w in out.withheld] and all(c.claim_id != "C9" for b in out.blocks for c in b.claims)


# D-453 (owner, 31 Dec 2026): a fault of the writing alone (cut at the limit, a stray foreign character) takes only its
# own claim; the judgment's other claims stand unless they point back to it
def _slip(first, second="The court held that the offence is complete once the payment is accepted.", quote=QUOTE_C3):
    d = _reply()
    d["blocks"][2]["claims"] = [_claim("C3", "E3", quote, first),
                                _claim("C4", "E4", "a public servant at the time", second)]
    return _run(d, _packet2())


CUT = ("The court held that a payment taken by an officer " * 9)[:400]
STRAY = "The court held that the officer is liable once a payment is accepted或"


def test_a_cut_or_stray_character_claim_goes_alone():
    assert len(CUT) == 400
    for text in (CUT, STRAY):
        out = _slip(text)
        assert isinstance(out, Draft), out
        assert [w[0] for w in out.withheld] == ["C3"], out.withheld
        assert [c.claim_id for b in out.blocks for c in b.claims] == ["C1", "C2", "C4"]


def test_a_later_claim_that_points_back_goes_too():
    for text in ("It also held that the officer was liable.", "The act was not an offence when it was done.",
                 "The court held that such a person cannot be charged.", "This makes the officer liable."):
        out = _slip(STRAY, text)
        assert [w[0] for w in out.withheld] == ["C3", "C4"], text
        assert out.withheld[1][2].startswith("points back")
    for text in ("In that case, the court held that the offence is complete.", "The Supreme Court held the officer liable.",
                 "A court observed that acceptance completes the offence."):
        assert [w[0] for w in _slip(STRAY, text).withheld] == ["C3"], text


def test_a_slip_beside_a_wrong_statement_still_takes_the_whole_judgment():
    for first, quote in ((STRAY, MISQUOTE), (CUT, MISQUOTE), ("The ruling is binding once accepted或", QUOTE_C3)):
        out = _slip(first, quote=quote)
        assert [w[0] for w in out.withheld] == ["C3", "C4"], first


def test_a_cut_law_claim_still_refuses_the_whole_reply():
    d = _reply()
    d["blocks"][1]["claims"][0]["text"] = CUT
    out = _run(d, _packet2())
    assert isinstance(out, GenerationFailure) and "cut off" in out.detail


def test_the_note_is_right_when_the_judgment_is_still_shown():
    from types import SimpleNamespace

    from nizam.api.answers import withheld_out
    kept = withheld_out((("C3", ("j1",), "cut"),), {"E4": SimpleNamespace(judgment_id="j1")})
    assert "Part of what the writer said about a judgment shown here" in kept["note"]


# ------------------------------------------------------------------------------ D-457: a faulty claim about the LAW alone

QUOTE_161B = "shall be punished with imprisonment"
NOWHERE = "words that are nowhere in the section at all"


def _law(cid, text, quote=QUOTE_161B, handle="E1", **over):
    return {"claim_id": cid, "text": text, "support": [{"handle": handle, "role": "primary", "quote": quote}],
            "epistemic": "source_stated", "risk_tags": [], **over}


def _law_reply(*rules, short=None, more=()):
    d = _reply(missing_facts=[])
    d["blocks"] = [{"block_id": "B1", "kind": "short_answer", "claims": [
                        short or _law("C1", "A public servant who accepts such a payment can be imprisoned.")]},
                   {"block_id": "B2", "kind": "rule", "claims": list(rules)}, *more]
    return d


GOOD = (_law("C2", "A public servant who takes a reward for an official act is punished with imprisonment."),
        _law("C3", "The punishment can be a term of up to three years, a fine, or both.",
             "for a term which may extend to three years, or with fine, or with both"))


def _quote_exists():
    assert QUOTE_161B in _packet().item("E1").text, _packet().item("E1").text


def test_a_misquoted_rule_goes_alone_and_the_answer_stands():
    _quote_exists()
    for bad in (_law("C4", "A person who abets it is punished as well.", NOWHERE), _law("C4", CUT)):
        out = _run(_law_reply(*GOOD, bad))
        assert isinstance(out, Draft), out
        assert [(w[0], w[1]) for w in out.withheld] == [("C4", ())]
        assert [c.claim_id for b in out.blocks for c in b.claims] == ["C1", "C2", "C3"]


def test_a_later_claim_that_leans_on_it_goes_too_and_the_gap_note_stays():
    out = _run(_law_reply(*GOOD, _law("C4", "A person who abets it is punished as well.", NOWHERE),
                          _law("C5", "It also covers a payment made to another person."),
                          _law("C6", "The offence covers a reward for an official act."),
                          _law("C8", "A public servant is punished for taking a reward."),
                          more=({"block_id": "B3", "kind": "coverage_limit", "claims": [
                              _law("C7", "The evidence does not hold the rules on how the case is started.")]},)))
    assert isinstance(out, Draft), out
    assert [w[0] for w in out.withheld] == ["C4", "C5"]
    assert "C7" in [c.claim_id for b in out.blocks for c in b.claims]


def test_a_misquoted_short_answer_still_refuses():
    out = _run(_law_reply(*GOOD, short=_law("C1", "A person who pays a bribe can be imprisoned.", NOWHERE)))
    assert isinstance(out, GenerationFailure) and out.code == "SUPPORT_INVALID"


def test_a_short_answer_that_was_only_cut_is_stood_in_for_by_the_first_rule():
    d = _law_reply(*GOOD, _law("C4", "An official act includes a favour shown to a person."), short=_law("C1", CUT))
    out = _run(d)
    assert isinstance(out, Draft), out
    assert out.blocks[0].kind == "short_answer" and out.blocks[0].claims[0].text == GOOD[0]["text"]
    assert [w[2] for w in out.withheld][1] == t0.STANDS_IN
    other = _law("C2", "A person who bribes a voter is punished.", _packet().item("E2").text, "E2")
    assert isinstance(_run(_law_reply(other, GOOD[1], short=_law("C1", CUT))), GenerationFailure)    # another provision


def test_a_lost_exception_or_an_invented_citation_or_half_the_law_still_refuses():
    exception = {"block_id": "B3", "kind": "qualification", "claims": [_law("C4", "A private person is not covered.", NOWHERE)]}
    assert isinstance(_run(_law_reply(*GOOD, more=(exception,))), GenerationFailure)
    assert isinstance(_run(_law_reply(*GOOD, _law("C4", "Section 165 punishes the same act."))), GenerationFailure)
    assert isinstance(_run(_law_reply(GOOD[0], _law("C3", "Two.", NOWHERE), _law("C4", "Three.", NOWHERE))), GenerationFailure)


def test_the_reader_is_told_of_a_withheld_statement_of_law_and_not_of_a_second_copy():
    from nizam.api.answers import withheld_out
    one = withheld_out((("C4", (), "C4: misquote"), ("C2", (), t0.STANDS_IN)), {})
    assert one["claims"] == 1 and one["note"].startswith("One statement about the law did not pass the checks, so it is not")
    both = withheld_out((("C4", (), "x"), ("C5", (), "y"), ("C3", ("j1",), "z")), {})
    assert both["claims"] == 3 and both["judgments"] == 1
    assert both["note"].startswith("2 statements about the law") and "one of the judgments found" in both["note"]
    assert "The rest of the answer" not in both["note"]
    assert withheld_out((("C4", (), t0.REPEATED),), {}) is None


def test_a_reference_copied_from_the_cited_section_loses_its_number_and_an_invented_one_still_refuses():
    """D-485, D-489: "How can I see my child?" lost seven good statements to one that said "matters listed in Part I of the
    Schedule", as the Family Courts Act's own section does. It is said without the number, which is the record's to show"""
    import dataclasses
    p = _packet()
    printed = "The Court hears matters specified in Part I of the Schedule."
    e1 = dataclasses.replace(p.items[0], text=p.items[0].text + " " + printed)
    p = dataclasses.replace(p, items=(e1, *p.items[1:]))

    def graded(text, quote=printed):
        return _run(_law_reply(*GOOD, _law("C4", text, quote)), p)

    out = graded("A court hears the matters listed in Part I of the Schedule.")
    assert isinstance(out, Draft), out
    assert out.withheld == () and [m[0] for m in out.mended] == ["C4"]
    said = {c.claim_id: c for b in out.blocks for c in b.claims}["C4"]
    assert said.text == "A court hears the matters listed in the part of the Schedule the provision names."
    assert said.support[0].quote == printed                                                   # the law's words are not touched
    assert "Part I" not in " ".join(c.text for b in out.blocks for c in b.claims)             # INV-1: still never shown
    a_list = graded("A court hears the matters listed in Part I and II of the Schedule.")      # never half put right: it goes alone
    assert [w[0] for w in a_list.withheld] == ["C4"] and a_list.mended == ()
    for bad in ("A court hears the matters listed in Part II of the Schedule.",               # not what the section prints
                "A court hears the matters listed in Part I of the Family Courts Act, 1964."):  # a law named with its year
        assert isinstance(graded(bad), GenerationFailure), bad
