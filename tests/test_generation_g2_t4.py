"""G2c, T4 and generate() (docs/05 §7, §8; D-197): the register guard, the whole-answer veto, escalation, and the full
pipeline recorded and replayed through every tier."""
from __future__ import annotations

import json
import uuid

import pytest

from nizam.generation import t1, t2, t4
from nizam.generation.draft import propose
from nizam.generation.generate import generate
from nizam.generation.providers.fake import ScriptedProvider
from nizam.generation.render import render

from test_generation_g0 import _packet, _reply, _req
from test_generation_g1_render import FakeReader
from test_generation_g2_t2 import CAL, FakeNLI

GOOD = {(0, 0): "whoever accepts any gratification shall be punished"}


def _d(texts=GOOD, kinds=None, tags=None):
    from test_generation_g0 import quote_whole_items
    d = quote_whole_items(_reply())               # T4 is under test here, not quoting: quote the whole items
    d["blocks"][1]["kind"] = "rule"                                   # B2 becomes the governing rule
    for (bi, ci), text in texts.items():
        d["blocks"][bi]["claims"][ci]["text"] = text
    d["blocks"][1]["claims"][0]["text"] = "whoever accepts any gratification shall be punished with fine"
    for (bi, kind) in (kinds or {}).items():
        d["blocks"][bi]["kind"] = kind
    for (bi, ci), t in (tags or {}).items():
        d["blocks"][bi]["claims"][ci]["risk_tags"] = t
    return d


def _verify(d, packet=None):
    p = packet or _packet()
    draft = propose(_req(p), ScriptedProvider(json.dumps(d)))
    r = t4.register(t2.apply(t1.apply(render(draft, p, FakeReader()), p), p, FakeNLI(), CAL))
    return t4.gate(r, p), r


@pytest.mark.parametrize("text", ["You should report the official to the police.",
                                  "I recommend that you file a complaint.",
                                  "You will win this case.",
                                  "The court will certainly convict the official.",
                                  "Conviction is guaranteed under this provision."])
def test_advice_and_predictions_are_refused_by_the_register(text):
    assert t4._DIRECTIVE.search(text), text                       # the register rule itself, whatever T2 says
    out, r = _verify(_d({(0, 0): "whoever accepts any gratification shall be punished", (2, 0): text}))
    c3 = {c.claim_id: c for c in r.claims}["C3"]
    assert c3.status == "rejected", c3


@pytest.mark.parametrize("text", ["The provision states that a public servant who accepts gratification shall be "
                                  "punished.", "The law provides imprisonment, a fine, or both.",
                                  "If the payment was legal remuneration, the provision does not apply.",
                                  # D-205: the law's own guarantee is not a promised outcome (smoke run 3)
                                  "The State may make special provisions for women, notwithstanding the equality "
                                  "guarantee.", "The rights guaranteed by the Constitution include equality."])
def test_the_laws_own_register_is_not_mistaken_for_advice(text):
    assert t4._DIRECTIVE.search(text) is None


def test_a_verified_answer_holds_only_verified_claims_with_record_citations():
    out, _ = _verify(_d())
    assert isinstance(out, t4.VerifiedAnswer), out
    kinds = [b.kind for b in out.blocks]
    assert kinds[:2] == ["short_answer", "rule"]
    assert out.scope["as_of"] == "2026-11-29" and out.disclaimer == t4.DISCLAIMER
    assert set(out.citations) >= {"E1"} and all(h in out.citations for b in out.blocks for c in b.claims
                                                for h in c.citations)
    assert ("C3", out.dropped[0][1]) == out.dropped[0] if out.dropped else True        # the unsupported claim dropped


def test_an_answer_without_its_short_answer_or_rule_is_incomplete():
    out, _ = _verify(_d({(0, 0): "the official must pay a tax on the payment"}))     # short answer unsupported
    assert isinstance(out, t4.AnswerIncomplete) and out.code == "ANSWER_INCOMPLETE_AFTER_VERIFICATION"
    assert "no verified short_answer claim" in out.reasons


def test_a_failed_note_on_a_law_nothing_shown_cites_goes_alone():
    """D-472, live 2 Jan: "Can I be dismissed without notice?" lost four verified statements on two labour laws to one note on the
    KP Assembly Secretariat Employees Act"""
    from dataclasses import replace as rep
    p = _packet()
    law = lambda p, doc: rep(p, items=tuple(rep(i, facts=(*[f for f in i.facts if f[0] != "document_id"],       # noqa: E731
                                                          ("document_id", doc(i)))) for i in p.items))
    laws = {p.handle_of(i.key): n for n, i in enumerate(p.items, 1)}
    d = _d({(0, 0): "whoever accepts any gratification shall be punished"})
    used = {s["handle"] for b in d["blocks"][:2] for c in b["claims"] for s in c["support"]}
    other = next(h for h in laws if h not in used)
    q = law(p, lambda i: laws[p.handle_of(i.key)])
    from types import SimpleNamespace as N
    failed, kept = N(citations=(other,)), [N(citations=tuple(used))]
    assert t4._stands_apart(failed, kept, q)
    assert not t4._stands_apart(failed, kept, law(p, lambda i: 7))            # the same law: it may narrow what is shown
    assert not t4._stands_apart(failed, kept, law(p, lambda i: None))         # not known: refuse, as before
    assert not t4._stands_apart(N(citations=()), kept, q)


def test_a_rejected_qualification_fails_the_whole_answer():
    d = _d({(0, 0): "whoever accepts any gratification shall be punished",
            (2, 0): "the offence needs the consent of the governor"}, kinds={2: "qualification"})
    d["blocks"][2]["claims"][0]["support"] = [{"handle": "E1", "role": "qualification",
                                               "quote": "other than legal remuneration"}]   # provisions only (T0)
    out, _ = _verify(d)
    assert isinstance(out, t4.AnswerIncomplete) and any("qualification C3" in r for r in out.reasons)


def test_a_conflict_between_cited_units_is_disclosed_from_the_record():
    """D-350: the precedence is disclosed from the link record, in a fixed sentence with the records' labels; the
    writer need not write a conflict block (golden dev: 7 answers were refused for want of one)"""
    from dataclasses import replace
    p = replace(_packet(), conflicts=({"prevails": "p161", "over": "p171e", "kind": "notwithstanding"},))
    out, _ = _verify(_d(), packet=p)
    assert isinstance(out, t4.VerifiedAnswer), out
    hp, ho = p.handle_of("p161"), p.handle_of("p171e")
    (c,) = out.conflicts
    assert (c.prevails, c.over, c.kind, c.said_by, c.by_writer) == (hp, ho, "notwithstanding", hp, False)
    lp, lo = out.citations[hp].label, out.citations[ho].label
    assert c.text == f"{lp} applies notwithstanding {lo}: where the two differ, {lp} prevails."
    # "subject to": the unit saying it yields, and it is the one that says so
    p2 = replace(_packet(), conflicts=({"prevails": "p161", "over": "p171e", "kind": "subject_to"},))
    (c2,) = _verify(_d(), packet=p2)[0].conflicts
    assert c2.said_by == ho and c2.text == f"{lo} is subject to {lp}: where the two differ, {lp} prevails."
    # a precedence with a unit the answer does not cite is not the answer's to disclose
    p3 = replace(_packet(), conflicts=({"prevails": "p161", "over": "nowhere", "kind": "subject_to"},))
    assert _verify(_d(), packet=p3)[0].conflicts == ()
    # an edge kind without its own reviewed sentence is never given a guessed one
    with pytest.raises(KeyError):
        t4.conflict_note("refers_to", lp, lo)


def test_liberty_and_deadline_answers_carry_escalation():
    out, _ = _verify(_d(tags={(0, 0): ["liberty"]}))
    assert isinstance(out, t4.VerifiedAnswer) and out.escalation and "liberty" in out.escalation[0]
    from dataclasses import replace
    q = replace(_packet(), question="Can the police arrest me without a warrant for bribery?")
    out2, _ = _verify(_d(), packet=q)
    assert isinstance(out2, t4.VerifiedAnswer) and any("liberty" in e for e in out2.escalation)


def test_generate_runs_every_tier_and_an_anonymous_request_is_not_recorded():
    from test_generation_g0 import _req as req0
    from nizam.generation.contracts import GenerationRequest
    anon = GenerationRequest(request_id="anon", task="legal_answer", packet=_packet(), anonymous=True)
    out = generate(anon, ScriptedProvider(json.dumps(_d())), retrieval={}, reader=FakeReader(), nli=FakeNLI(),
                   t2_calibration=CAL)                                # record=True, but anonymous: nothing written
    assert isinstance(out, t4.VerifiedAnswer)
    fail = generate(req0(), ScriptedProvider("not json"), retrieval={}, reader=FakeReader(), nli=FakeNLI(),
                    t2_calibration=CAL, record=False)
    assert getattr(fail, "code", None) == "SCHEMA_INVALID"


def test_t2_is_off_by_default_and_the_record_says_so(monkeypatch):
    # D-201 (owner, 30 Nov): no claim-checking model for now; the tiers up to T1, and T4's code rules, still run
    monkeypatch.delenv("NIZAM_T2", raising=False)

    class Boom:
        info = FakeNLI.info

        def tokens(self, t):
            raise AssertionError("T2 must not run")

        probabilities = tokens
    anon = __import__("nizam.generation.contracts", fromlist=["GenerationRequest"]).GenerationRequest(
        request_id="a", task="legal_answer", packet=_packet(), anonymous=True)
    out = generate(anon, ScriptedProvider(json.dumps(_d())), retrieval={}, reader=FakeReader(), nli=Boom())
    assert isinstance(out, t4.VerifiedAnswer)
    from nizam.generation.record import build
    draft = propose(_req(), ScriptedProvider(json.dumps(_d())))
    rendered = t4.register(t1.apply(render(draft, _packet(), FakeReader()), _packet()))
    assert not any(v[1] == "T2" for v in rendered.verdicts)
    monkeypatch.setenv("NIZAM_T2", "on")
    from nizam.generation.generate import t2_enabled
    assert t2_enabled()


def test_a_generated_run_is_recorded_and_replays_through_every_tier():
    try:
        from nizam.storage.db import connect
        with connect() as c, c.cursor() as cur:
            cur.execute("SELECT 1 FROM generation_run LIMIT 1")
    except Exception as exc:                                    # noqa: BLE001
        pytest.skip(f"generation record not reachable: {type(exc).__name__}")
    from nizam.generation.contracts import GenerationRequest
    from nizam.generation.record import replay
    from nizam.storage.generation_record import read_run
    from test_generation_g1_record import _erase, _reader, _uuid_packet
    rid = f"test-{uuid.uuid4()}"
    req = GenerationRequest(request_id=rid, task="legal_answer", packet=_uuid_packet())
    try:
        out = generate(req, ScriptedProvider(json.dumps(_d())), retrieval={"gate": {"decision": "pass"}},
                       reader=_reader(), nli=FakeNLI(), t2_calibration=CAL, t2_check=True)
        assert isinstance(out, t4.VerifiedAnswer), out
        run = read_run(rid)
        assert run["pipeline"]["t2"] == FakeNLI.info.key and run["pipeline"]["answer"] == "verified"
        assert set(run["pipeline"]["timing_ms"]) == {"writer", "checks", "reply"}   # D-366, D-423: kept with the run
        assert {v[1] for v in run["verdicts"]} >= {"render", "T1", "T2", "T4"}
        again = replay(rid, reader=_reader(), nli=FakeNLI(), t2_calibration=CAL)
        assert again.exact, again.mismatches
    finally:
        _erase(connect, rid)


def test_the_note_carries_the_records_own_clause_that_names_the_other_unit():
    """D-350: the clause shows the precedence's scope (CrPC s. 167: only where the accused is a female); it is a slice of
    the record, and given only when exactly one clause names the other unit"""
    s167 = ("(5) Notwithstanding anything contained in sections 60 and 61 or hereinbefore to the contrary, where the "
            "accused forwarded under sub-section (2) is a female, the Magistrate shall not authorise detention.")
    w = t4.precedence_words(s167, "Code of Criminal Procedure, 1898, s. 61")
    assert w and w.startswith("Notwithstanding anything contained in sections 60 and 61") and w in s167
    assert t4.precedence_words(s167, "Code of Criminal Procedure, 1898, s. 62") is None      # names it nowhere
    nadra = ("(2) issue, subject to every citizen who has attained the age of eighteen years and got himself registered "
             "under section 9, a card; (3) cards shall subject to sections 17, 18 and 30 remain valid till such period")
    assert t4.precedence_words(nadra, "National Database and Registration Authority Ordinance, 2000, s. 18") == \
        "subject to sections 17, 18 and 30 remain valid till such period"
    twice = "Subject to section 4, a person may apply. Subject to section 4, the court may hear."
    assert t4.precedence_words(twice, "Act, s. 4") is None                                    # which one: unknown
