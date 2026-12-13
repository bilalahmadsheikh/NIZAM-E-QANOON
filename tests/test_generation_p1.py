"""P1, prevention (D-202): quote first, then claim. A rule, qualification, conditional, procedure, interpretation or
conflict claim first copies the words it rests on; T0 proves they are in the item; T1 reads the claim against them.
The policy carries the statute book's drafting rules and a worked example that itself passes every check."""
from __future__ import annotations

import json
from datetime import date

import pytest

from nizam.generation import t0, t1
from nizam.generation.contracts import Draft, GenerationFailure, output_schema
from nizam.generation.draft import propose
from nizam.generation.packet import EvidencePacket, PacketItem
from nizam.generation.prompt import EXAMPLE_ITEM, EXAMPLE_REPLY, POLICY, compile_prompt
from nizam.generation.providers.fake import ScriptedProvider
from nizam.generation.render import render

from test_generation_g0 import S161, _packet, _reply, _req
from test_generation_g1_render import FakeReader


def _example_packet():
    item = PacketItem(kind="provision", role="governing", key="ex161", label="Pakistan Penal Code, 1860, s. 161",
                      text=EXAMPLE_ITEM, unit_id="u", version_ids=("v",), node_ids=("ex161",))
    return EvidencePacket(question="What is the punishment for bribery?", as_of=date(2026, 11, 30), territory=None,
                          jurisdictions=("fed",), items=(item,))


def test_the_policys_own_example_passes_t0_and_t1():
    p = _example_packet()
    out = propose(_req(p), ScriptedProvider(json.dumps(EXAMPLE_REPLY)))
    assert isinstance(out, Draft), out
    r = t1.apply(render(out, p, FakeReader()), p)
    assert all(c.status == "rendered" for c in r.claims), [(c.claim_id, c.reason) for c in r.claims]


def test_the_claim_is_generated_after_its_support():
    props = list(output_schema(("E1",))["$defs"]["Claim"]["properties"])
    assert props.index("support") < props.index("text")
    assert "quote" in output_schema(("E1",))["$defs"]["Support"]["properties"]


def test_a_quote_is_located_across_line_breaks_and_spacing_but_not_across_words():
    text = "shall be punished with\nimprisonment of either   description"
    assert t0.locate("punished with imprisonment of either description", text) == (9, len(text))
    assert t0.locate("punished with rigorous imprisonment", text) is None
    assert t0.locate("punished With", text) is None                          # case counts after the first letter


def test_the_first_letters_case_soft_hyphens_and_broken_words_do_not_hide_a_faithful_quote():
    # D-225, from pilot3: each of these quotes is the law's words, refused by the locator alone
    land = "75. Security for Payment of land-revenue (1) The land-revenue for the time being assessed"
    a, z = t0.locate("the land-revenue for the time being assessed", land)
    assert land[a:z] == "The land-revenue for the time being assessed"            # the record's own slice
    assert t0.locate("Powers and functions of the Authority", "2B. powers and functions of the Authority") is not None
    assert t0.locate("the Chairman, ex-officio", "the Chairman, ex­officio;") is not None
    assert t0.locate("general powers-of-attorney from", "general powers-of- attorney from") is not None
    ppc = "shall be punished with imprisonment of either description for a term which may extend to l[seven] years"
    assert t0.locate("a term which may extend to seven years", ppc) is not None
    assert t0.locate("a term which may extend to five years", ppc) is None       # the words still count
    assert t0.locate("powers of attorney", "general powers-of- attorney") is None  # a hyphen is still a hyphen
    assert t0.locate("fal powers", "fall[ powers") is None                       # "l[" only as a marker, never in a word


def test_amendment_markers_and_quotation_marks_in_the_record_do_not_hide_a_faithful_quote():
    # D-204, from the smoke test: the model rightly copied the law's words without the record's markup
    talaq = "talaq shall not be effective until the period mentioned in sub-section 2[(3)] or the pregnancy"
    a, z = t0.locate("until the period mentioned in sub-section (3) or the pregnancy", talaq)
    assert talaq[a:z] == "until the period mentioned in sub-section 2[(3)] or the pregnancy"   # the record's own slice
    defn = "(ee) “fasad-fil-arz” includes the past conduct of the offender"
    assert t0.locate("fasad-fil-arz includes the past conduct", defn) is not None
    assert t0.locate("fasad-fil-arz excludes the past conduct", defn) is None   # words still count


def test_a_clause_lead_in_dash_reads_as_a_space():
    # D-217 (legalcmp4 tq-00001): the Provident Funds Act s.5 prints "unless___" before clause (a)
    law = "as the case may be, unless___\n  (a) such nomination is at any time varied by another nomination"
    a, z = t0.locate("unless (a) such nomination is at any time varied", law)
    assert law[a:z] == "unless___\n  (a) such nomination is at any time varied"
    assert t0.locate("unless— (a) such nomination", law) is not None
    assert t0.locate("punishment—", "the punishment⸻ shall be") is not None
    assert t0.locate("unless (b) such nomination", law) is None                  # the clause letter still counts
    assert t0.locate("fasad-fil-arz", "(ee) fasad-fil-arz includes") is not None  # a hyphen is a hyphen


@pytest.mark.parametrize("quote,why", [
    ("shall be hanged forthwith", "not in E1"),                               # invented law
    ("three years", "fewer than 3 words"),
])
def test_an_invented_or_too_short_quote_refuses_the_reply(quote, why):
    d = _reply()
    d["blocks"][1]["claims"][0]["support"][0]["quote"] = quote
    out = propose(_req(), ScriptedProvider(json.dumps(d)))
    assert isinstance(out, GenerationFailure) and out.code == "SUPPORT_INVALID" and why in out.detail


@pytest.mark.parametrize("kind", ["rule", "qualification", "conditional_application", "procedure"])
def test_a_claim_of_these_kinds_must_quote_first(kind):
    d = _reply()
    d["blocks"][1]["kind"] = kind
    d["blocks"][1]["claims"][0]["support"][0].pop("quote")
    out = propose(_req(), ScriptedProvider(json.dumps(d)))
    assert isinstance(out, GenerationFailure) and "must first quote" in out.detail


def test_a_short_answer_may_cite_without_quoting():
    d = _reply()
    assert "quote" not in d["blocks"][0]["claims"][0]["support"][0]
    assert isinstance(propose(_req(), ScriptedProvider(json.dumps(d))), Draft)


def test_t1_reads_a_quoting_claim_against_its_whole_item_since_the_stem_carries_its_force():
    # D-204 (superseding D-202's narrower reading): "A landlord may seek eviction ... if-" then "(b) the tenant has
    # failed to pay": a claim quoting clause (b) rightly carries the stem's "may" and the item's "three years"
    d = _reply()
    d["blocks"][1]["claims"][0]["support"][0]["quote"] = "being or expecting to be a public servant"
    draft = propose(_req(), ScriptedProvider(json.dumps(d)))
    r = t1.apply(render(draft, _packet(), FakeReader()), _packet())
    assert {c.claim_id: c for c in r.claims}["C2"].status == "rendered"
    # a figure the item does not hold is still refused
    d["blocks"][1]["claims"][0]["text"] = "If a public servant accepted the payment, imprisonment up to seven years."
    r = t1.apply(render(propose(_req(), ScriptedProvider(json.dumps(d))), _packet(), FakeReader()), _packet())
    assert {c.claim_id: c for c in r.claims}["C2"].reason.startswith("T1_QUANTITY")


def test_the_prompt_shows_the_model_only_the_facts_that_bear_on_the_law(monkeypatch):
    # D-203: record facts (file hash, url, ids, tracking fields) stay in the packet for the record, not in the prompt
    from dataclasses import replace
    p = _packet()
    noisy = ("source_sha256", "e2cd2bb9" * 8), ("source_url", "https://pakistancode.gov.pk/x.pdf"), \
            ("instrument_id", "c65987e1"), ("commencement_coverage", "not_tracked"), ("currency", "current"), \
            ("year", 1860)
    item = replace(p.items[0], facts=noisy)
    q = replace(p, items=(item,) + p.items[1:])
    user = compile_prompt(_req(q)).messages[1]["content"]
    assert "currency: current" in user and "year: 1860" in user
    for leak in ("e2cd2bb9", "pakistancode.gov.pk", "c65987e1", "not_tracked"):
        assert leak not in user, leak
    assert item.facts == noisy                                       # the packet still holds every record fact


def test_the_policy_states_the_drafting_rules_and_quote_first():
    for rule in ("may extend to", "not less than", "Provided that", "notwithstanding", "includes", "shall be deemed",
                 "as may be prescribed", "previous sanction", "within N days", "Quote first", "not evidence"):
        assert rule in POLICY, rule
    # a statute-only prompt is policy /8; one whose packet holds a judgment adds the judgment section (D-275, D-280)
    # D-308: the default audience (citizen) adds its section last
    assert compile_prompt(_req(_packet(with_judgment=False))).policy_version == "nizam.policy/10" + f"+{__import__('nizam.generation.prompt', fromlist=['x']).AUDIENCE_VERSION}-citizen"
    from nizam.generation.prompt import JUDGMENT_SECTION_VERSION
    assert compile_prompt(_req()).policy_version == f"nizam.policy/10+{JUDGMENT_SECTION_VERSION}" + f"+{__import__('nizam.generation.prompt', fromlist=['x']).AUDIENCE_VERSION}-citizen"
    assert "the law's own language" in POLICY and "gratification (a bribe)" in POLICY                # D-233
    for lesson in ("with its year", "ONLY for items of kind", "At most 8 claims",          # D-204, the smoke test's
                   "under another's handle",                                              # D-205
                   "as LAWS names it", "citation the QUESTION gives", "an item's words give",  # D-228
                   "ONE unbroken run", 'Never join two places with "..."', "a short_answer alone is refused",  # D-234
                   "stays \"after giving three days' notice\"", "write \"both\" or \"each\"",  # D-351 /10 "anywhere but a coverage_limit claim",
                   "each missing_facts question", '"Section 12 provides"', "Part, Chapter or Schedule",  # D-269
                   "A quote of one or two words", "one claim per law", "A condition written as a duty",
                   "Before you end the reply"):
        assert lesson in POLICY, lesson
    assert "Never quote." not in POLICY      # D-234: rule 3 no longer contradicts "Quote first"
    # D-351 (policy/10): the prompt never teaches the "only if" that T1_EXCLUSIVE refuses (D-306)
    assert "applies only if" not in POLICY and "is \"only after" not in POLICY
    assert 'never "only if" unless' in POLICY


@pytest.mark.parametrize("title, name", [
    ("Patents Ordinance, 2000", "the Patents Ordinance"),
    ("The Income-Tax Ordinance, 1979", "the Income-Tax Ordinance"),
    ("Pakistan Penal Code (XLV of 1860)", "the Pakistan Penal Code"),
    ("The SALES TAX RULES, 2006 Updated Upto", "the Sales Tax Rules"),
    ("S.R.O. 296 (I)-2017 - The Public Offering Regulations, 2017", "the Public Offering Regulations"),
    ("SRO 89 (I)/2017 (Insurance Rules, 2017)", "the Insurance Rules"),
    ("Constitution of the Islamic Republic of Pakistan", "the Constitution of the Islamic Republic of Pakistan"),
    # a title that still cites once its year is gone gives no name: the model writes "this law"
    ("SRO 1300 (I)/2018-Notification under section 66 of the Companies Act, 2017 – Issue of securities", None),
])
def test_a_law_is_named_without_its_year_number_or_sro(title, name):
    from nizam.generation.prompt import law_name
    assert law_name(title) == name
    assert name is None or t0.forbidden(name) is None


def _law_item(key, title, year, iid):
    return PacketItem(kind="provision", role="governing", key=key, label=f"{title}, s. 1", text="Some words of law.",
                      unit_id="u" + key, version_ids=("v",), node_ids=(key,),
                      facts=(("title", title), ("year", year), ("instrument_id", iid)))


def test_laws_names_each_law_once_and_tells_two_of_one_name_apart():
    from nizam.generation.prompt import laws_block
    items = (_law_item("a", "The Income-Tax Ordinance, 1979", 1979, "i79"),
             _law_item("b", "Income Tax Ordinance, 2001", 2001, "i01"),
             _law_item("c", "The Income-Tax Ordinance, 1979", 1979, "i79"),
             _law_item("d", "Finance Act, 2019", 2019, "f19"), _law_item("e", "Finance Act, 2021", 2021, "f21"),
             _law_item("f", "Finance Act, 2024", 2024, "f24"), _law_item("g", "General Clauses Act, 1897", 1897, "g"))
    p = EvidencePacket(question="q?", as_of=date(2026, 12, 1), territory=None, jurisdictions=("fed",), items=items)
    lines = laws_block(p)
    assert lines[0] == '"the earlier Income-Tax Ordinance": E1, E3'
    assert lines[1] == '"the later Income Tax Ordinance": E2'
    assert lines[2].startswith('"the Finance Act" (3 laws share this name') and lines[2].endswith(": E4; E5; E6")
    assert lines[3] == '"the General Clauses Act": E7'
    assert all(t0.forbidden(x.split('"')[1]) is None for x in lines)
    user = compile_prompt(_req(p)).messages[1]["content"]
    assert "LAWS (the only names a claim may give a law" in user and lines[0] in user
