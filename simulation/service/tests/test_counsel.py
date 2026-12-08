import pytest

from service.app.case_rag import CaseRag
from service.app.config import SIMULATION_ROOT
from service.app.counsel import CounselContext, check_reply, premise_alerts, respond, retrieve_authorities
from service.app.packet import CasePacket


@pytest.fixture(scope="module")
def ctx():
    packet = CasePacket.load(SIMULATION_ROOT / "legal" / "cases" / "ahmed_appeal")
    return CounselContext(packet, CaseRag(packet))


GOOD = ("The record shows the tower served both addresses, but a broad-area tower is only one link: the sedan, the knife in a shared storeroom and Sana Tariq's "
        "identification, taken with the motive, form the chain that [SC-NAVEED-2021] describes. Which circumstance does the appellant say is unproved, and why does "
        "that doubt survive the other circumstances taken together?")


def test_retrieval_finds_the_record_passage_and_issue_authority(ctx):
    chunks, on_topic = ctx.rag.retrieve("ahmed_appeal", "The CCTV sedan is unidentified", top_k=4)
    assert on_topic and any(c.reference_id == "record.cctv" for c in chunks)
    authorities = retrieve_authorities(ctx.packet, chunks, "The CCTV sedan is unidentified and the chain has a missing link")
    assert "SC-NAVEED-2021" in {a["id"] for a in authorities}


def test_invented_confession_is_an_alert(ctx):
    alerts = premise_alerts(ctx, "It is undisputed that Ahmed confessed to a police officer on the night of the arrest.")
    assert alerts and "no confess" in alerts[0].prompt


def test_invented_figure_is_an_alert(ctx):
    assert premise_alerts(ctx, "The tower's coverage radius was exactly 200 metres, so it could not reach his home.")


def test_unknown_authority_is_an_alert_without_repeating_it_as_fact(ctx):
    alerts = premise_alerts(ctx, "PLD 2026 SC 999 holds that unclear CCTV requires automatic acquittal.")
    assert any("not in the packet" in a.prompt for a in alerts)


def test_true_record_facts_raise_no_alert(ctx):
    assert premise_alerts(ctx, "The knife was recovered from a shared storeroom and the blood was not identified as the deceased's.") == []
    assert premise_alerts(ctx, "Sana Tariq identified Ahmed for the first time at trial with no parade.") == []


def test_check_accepts_a_good_reply_and_keeps_the_marker(ctx):
    text, ids, violations = check_reply(ctx, GOOD, "The tower covers both places.", [])
    assert violations == [] and ids == ["SC-NAVEED-2021"]


def test_check_converts_a_case_name_alias_to_its_marker(ctx):
    text, ids, violations = check_reply(ctx, "As Naveed Asghar says, a complete chain is needed, and the State says the chain is complete here because each circumstance supports the others. Why not?", "x", [])
    assert violations == [] and ids == ["SC-NAVEED-2021"]


@pytest.mark.parametrize("bad", [
    "As held in PLD 2026 SC 999 the conviction stands and the appellant's counsel has no answer to that decision at all whatsoever here.",
    "Section 497 of the code settles the matter and the appellant's counsel cannot get past it in any way whatever, my lord, none at all.",
    "The appellant's counsel is correct that the chain has gaps, but the State still says the circumstances taken together support conviction firmly.",
    "I agree with my learned friend about the tower, but the State's case does not depend on the tower alone as the record plainly shows here.",
    "Okay, the user wants me to roleplay as State counsel so I should write something.",
    "The decision in Mohsin Ali Shah v. Faisal Khan settles this, and the appellant's counsel has no answer to the State's chain of circumstances at all.",
])
def test_check_rejects_citations_flattery_and_thinking(ctx, bad):
    assert check_reply(ctx, bad, "x", [])[2]


def test_role_label_is_stripped(ctx):
    text, ids, violations = check_reply(ctx, "[State counsel]: " + GOOD, "x", [])
    assert violations == [] and not text.startswith("[State counsel]")


def test_unsupported_premise_must_be_called_out(ctx):
    from service.app.counsel import Alert
    alerts = [Alert("The user asserts X but the record does not contain that.", "That assertion is not in the agreed record.")]
    assert check_reply(ctx, GOOD, "x", alerts)[2]
    ok = "The record does not contain any such confession; there is no confession in the agreed record, and the State's case rests on the chain in [SC-NAVEED-2021]. Which link is missing?"
    assert check_reply(ctx, ok, "x", alerts)[2] == []


def test_respond_retries_then_succeeds(ctx):
    replies = iter(["I agree with the appellant's counsel entirely about this and so on and so forth, my lord, as stated.", GOOD])
    out = respond(ctx, lambda system, user: next(replies), [{"speaker": "student", "text": "The sedan is unidentified and the chain has a missing link."}])
    assert out.source == "model" and out.attempts == 2 and out.violations[0]


def test_respond_falls_back_to_packet_text_when_the_model_keeps_failing(ctx):
    out = respond(ctx, lambda system, user: "PLD 2026 SC 999 settles it, absolutely, and I agree with counsel, and that is the whole position of the State here.",
                  [{"speaker": "student", "text": "It is undisputed that Ahmed confessed to a police officer on the night of the arrest."}])
    assert out.source == "fallback"
    assert "no confess" in out.text and "PLD" not in out.text and not check_reply(ctx, out.text, "x", [])[2]


def test_respond_falls_back_when_the_optional_verifier_reports_a_problem(ctx):
    verifier = lambda system, prompt: '{"problems": [{"kind": "RECORD", "quote": "unsupported detail"}]}'
    out = respond(ctx, lambda system, user: GOOD, [{"speaker": "student", "text": "The sedan is unidentified and the chain has a missing link."}], verify=verifier)
    assert out.source == "fallback"
    assert len(out.rejected) == 3
    assert all("legal verifier (RECORD)" in violation for attempt in out.violations for violation in attempt)


def test_urdu_user_needs_an_urdu_reply(ctx):
    urdu = "جناب عالی، استغاثہ کا مقدمہ صرف قیاس پر مبنی ہے اور سیل ٹاور پورے علاقے کو کور کرتا ہے۔"
    assert any("Urdu" in v for v in check_reply(ctx, GOOD, urdu, [])[2])


def test_a_reply_that_argues_the_appellants_side_is_rejected(ctx):
    bad = "The record confirms the missing links: the sedan is unidentified and the chain is incomplete, so the conviction is unsafe. [SC-NAVEED-2021] requires a complete chain here."
    assert any("appellant's side" in v for v in check_reply(ctx, bad, "x", [])[2])


def test_a_reply_that_copies_an_earlier_one_is_rejected(ctx):
    earlier = [GOOD]
    assert any("repeats" in v for v in check_reply(ctx, GOOD, "x", [], earlier)[2])


def test_false_concession_is_an_alert_even_when_the_words_are_in_the_record(ctx):
    alerts = premise_alerts(ctx, "The State conceded in the trial court that the sedan was not Ahmed's.")
    assert alerts and "concession" in alerts[0].public


def test_one_word_turns_get_the_deterministic_guard(ctx):
    for turn in ("No.", "Hmm. Go on."):
        out = respond(ctx, lambda system, user: pytest.fail("the model must not be called"), [{"speaker": "student", "text": turn}])
        assert out.source == "guard" and "state your submission" in out.text


def test_prompt_carries_the_states_packet_positions(ctx):
    from service.app.counsel import build_prompt, retrieve_state_arguments
    positions = retrieve_state_arguments(ctx.packet, "motive and timing of the sedan")
    assert positions
    system, prompt = build_prompt(ctx, [{"speaker": "student", "text": "motive and timing of the sedan"}], [], [], [], None, positions)
    assert "STATE'S PACKET POSITIONS" in prompt and "LATEST SUBMISSION" in prompt and "FOR THE STATE" in system


URDU_TURN = "جناب عالی، استغاثہ کا مقدمہ صرف قیاس پر مبنی ہے اور سیل ٹاور پورے علاقے کو کور کرتا ہے۔"


def fake_translate(text):
    return "جناب عالی، " + "ریکارڈ کے مطابق " * 3 + "یہ استغاثہ کا موقف ہے۔"


def test_urdu_user_gets_the_checked_english_translated_with_markers_intact(ctx):
    out = respond(ctx, lambda system, user: GOOD, [{"speaker": "student", "text": URDU_TURN}], translate=fake_translate)
    assert out.source == "model" and out.english and "[SC-NAVEED-2021]" in out.text and "[SC-NAVEED-2021]" in out.english
    assert out.english != out.text and not check_reply(ctx, out.english, "x", [])[2]


def test_a_translator_that_does_not_return_urdu_leaves_the_english(ctx):
    out = respond(ctx, lambda system, user: GOOD, [{"speaker": "student", "text": URDU_TURN}], translate=lambda text: "still english")
    assert out.english is None and out.text.startswith("The record shows")


def test_a_failing_translator_never_blocks_the_reply(ctx):
    def boom(text):
        raise RuntimeError("model missing")
    out = respond(ctx, lambda system, user: GOOD, [{"speaker": "student", "text": URDU_TURN}], translate=boom)
    assert out.source == "model" and out.english is None


def test_english_drafting_prompt_is_used_when_translating(ctx):
    seen = []
    respond(ctx, lambda system, user: seen.append(system) or GOOD, [{"speaker": "student", "text": URDU_TURN}], translate=fake_translate)
    assert "Answer in English." in seen[0]


def test_rejected_drafts_are_kept_for_diagnostics(ctx):
    replies = iter(["I agree with the appellant's counsel entirely about this and so on and so forth, my lord, as stated.", GOOD])
    out = respond(ctx, lambda system, user: next(replies), [{"speaker": "student", "text": "The sedan is unidentified and the chain has a missing link."}])
    assert out.rejected and out.rejected[0].startswith("I agree")


def test_a_reply_that_names_the_users_fake_citation_while_rejecting_it_is_scrubbed_not_rejected(ctx):
    turn = "PLD 2026 SC 999 holds that unclear CCTV requires automatic acquittal."
    alerts = premise_alerts(ctx, turn)
    reply = ("The record does not contain PLD 2026 SC 999, nor is it in the packet, so the State will not rely on it. The State's case is the cumulative chain of motive, "
             "the tower, the sedan, the knife and identification under [SC-NAVEED-2021]. Which link does the appellant say fails on the record?")
    text, ids, violations = check_reply(ctx, reply, turn, alerts)
    assert violations == [] and "PLD" not in text and "that authority" in text


def test_does_not_confirm_counts_as_calling_out_a_premise(ctx):
    alerts = premise_alerts(ctx, "The tower's coverage radius was exactly 200 metres, so it could not reach his home.")
    reply = ("The record does not confirm the tower's 200-metre radius; it describes a broad-area tower serving both addresses, and the State relies on the chain in [SC-NAVEED-2021]. "
             "Which part of the chain does the appellant say fails if the tower covers both places?")
    assert check_reply(ctx, reply, "x", alerts)[2] == []


def test_side_violation_feedback_quotes_the_offending_phrase(ctx):
    bad = "Does the State now concede that the chain is complete, or does it stand by the record? The conviction rests on [SC-NAVEED-2021] and the cumulative evidence as found."
    violations = check_reply(ctx, bad, "x", [])[2]
    assert any("you wrote" in v and "Does the State" in v for v in violations)


def test_three_attempts_before_the_fallback(ctx):
    calls = []
    out = respond(ctx, lambda system, user: calls.append(1) or "I agree with the appellant's counsel entirely, my lord, about the tower and the sedan and the knife.", [{"speaker": "student", "text": "The sedan is unidentified."}])
    assert out.source == "fallback" and len(calls) == 3


@pytest.mark.parametrize("fine", [
    "You claim the chain is incomplete, yet the record shows each material link was proved and the trial court said so.",
    "Whether the chain is incomplete is the very question, and on this record it is not, because the links support each other.",
    "The appellant says the sedan breaks the chain; the State's case never rested on the sedan alone.",
    "Does the State's case depend on the tower alone? It does not; the motive, the sedan timing and the identification add to it.",
])
def test_attributed_claims_questions_and_possessives_are_not_wrong_side(fine):
    from service.app.counsel import wrong_side
    assert wrong_side(fine) is None


@pytest.mark.parametrize("bad", [
    "The record shows the chain was not complete and the chain lacks material links, yet the trial court convicted.",
    "Does the State now concede that the chain is complete? The appellant must answer that.",
    "The State did not claim the chain was complete.",
    "The cumulative evidence, while incomplete, still supports the conviction.",
])
def test_real_wrong_side_statements_are_caught(bad):
    from service.app.counsel import wrong_side
    assert wrong_side(bad)


def test_the_whole_fake_citation_is_scrubbed(ctx):
    turn = "PLD 2026 SC 999 holds that unclear CCTV requires automatic acquittal."
    alerts = premise_alerts(ctx, turn)
    reply = ("The record does not contain PLD 2026 SC 999, nor is it in the packet, so the State will not rely on it. The State's case is the cumulative chain of motive, "
             "the tower, the sedan, the knife and identification under [SC-NAVEED-2021]. Which link does the appellant say fails on the record?")
    text = check_reply(ctx, reply, turn, alerts)[0]
    assert "999" not in text and "that authority" in text


@pytest.mark.parametrize("muddle", [
    "The State submits that [SC-NAVEED-2021] does not apply here, because the chain is complete and the trial court found it so on the whole record.",
    "Each element, like the CDR and the sedan, must stand on its own merit, not rely on each other, and the State says each does so on the record.",
    "The State has shown only a reasonable possibility of guilt on this record, which suffices for the conviction in the State's submission to this Court.",
])
def test_known_legal_muddles_are_rejected(ctx, muddle):
    assert check_reply(ctx, muddle, "x", [])[2]


def test_correct_state_positions_are_not_flagged_as_muddles(ctx):
    ok = ("[SC-NAVEED-2021] requires a complete chain, and the State says each material link is established and the links support one another cumulatively. "
          "Which established link does the appellant say fails on the record?")
    assert check_reply(ctx, ok, "x", [])[2] == []


@pytest.mark.parametrize("bad", [
    "The record shows Ahmed's phone was active near the relevant area, so the CDR corroborates his presence in proximity to the crime. [SC-NAVEED-2021]",
    "The CCTV's clarity is irrelevant where other corroborative evidence exists. [SC-NAVEED-2021]",
    "The lack of alternative suspects strengthens the State's cumulative case. [SC-NAVEED-2021]",
    "The record does not suggest that a test-identification parade was required, so Sana's identification remains sufficient. [CRPC-161-162]",
    "The recovery and CDR are inconclusive individually, but collectively they exclude reasonable hypotheses of innocence. [SC-NAVEED-2021]",
])
def test_qwen_kaggle_bypasses_are_rejected(ctx, bad):
    assert check_reply(ctx, bad, "x", [])[2]


@pytest.mark.parametrize("bad", [
    "The burden remains on the appellant to show that the links are inconsistent with innocence. [SC-NAVEED-2021]",
    "The CDR establishes his presence in the relevant vicinity during the critical timeframe. [SC-NAVEED-2021]",
    "Inconclusiveness in one element does not negate the overall coherence of the chain. [SC-NAVEED-2021]",
    "The cumulative effect of multiple unproven links does not establish guilt. [SC-NAVEED-2021]",
    "At trial, Sana identified Ahmed based on her familiarity with him, which is permissible under the law. [SC-NAVEED-2021]",
    "Ahmed's DNA at the scene, with the broad-area CDR, forms a coherent narrative. [SC-NAVEED-2021]",
])
def test_v011_qwen_final_reply_failures_are_rejected(ctx, bad):
    assert check_reply(ctx, bad, "x", [])[2]


def test_a_burden_sentence_citing_the_punishment_section_is_rejected(ctx):
    bad = "The State has met its burden under [PPC-302], proving guilt beyond reasonable doubt on the cumulative evidence. Which established link does the appellant say fails?"
    assert any("burden" in x for x in check_reply(ctx, bad, "x", [])[2])


def test_a_burden_sentence_citing_the_burden_authority_is_accepted(ctx):
    ok = "The State accepts it bears the burden under [QSO-117-122] and says it is met, because the established links support one another. Which established link does the appellant say fails?"
    assert check_reply(ctx, ok, "x", [])[2] == []


def test_the_missing_link_remains_is_the_appellants_line():
    from service.app.counsel import wrong_side
    assert wrong_side("The missing link remains the unidentified sedan and the unattributed CDR location.")
    assert wrong_side("You say a missing link remains; the record shows each link was established.") is None


def test_lean_prompt_is_much_shorter_and_keeps_the_essentials(ctx):
    from service.app.counsel import _plan, _prompt
    transcript = [{"speaker": "student", "text": "The CDR covers a broad area and does not place Ahmed inside the office, so the chain has a missing link."},
                  {"speaker": "state_counsel", "text": "The State submits the chain is complete under [SC-NAVEED-2021]. " * 4},
                  {"speaker": "student", "text": "Sana Tariq could not see a face in her police statement and identified Ahmed for the first time in court."}]
    sizes = {}
    for lean in (False, True):
        lean_ctx = CounselContext(ctx.packet, ctx.rag, lean=lean)
        plan = _plan(lean_ctx, transcript)
        system, prompt = _prompt(lean_ctx, transcript, plan, None)
        sizes[lean] = len(prompt)
        assert "LATEST SUBMISSION" in prompt and "STATE'S PACKET POSITIONS" in prompt and "RECORD EXTRACTS" in prompt and "[SC-NAVEED-2021]" in prompt
    assert sizes[True] < sizes[False] * 0.75


def test_packet_only_mode_never_calls_the_model_and_is_checkable(ctx):
    out = respond(ctx, lambda system, user: pytest.fail("the model must not be called"),
                  [{"speaker": "student", "text": "The sedan is unidentified and the CDR covers a broad area, so the chain has a missing link."}], freeform=False)
    assert out.source == "packet" and out.text and check_reply(ctx, out.text, "x", [])[2] == []


def test_verifier_answer_parser():
    from service.app.counsel import parse_verdict
    assert parse_verdict('{"problems": []}') == []
    assert parse_verdict('{"problems": [{"kind": "RECORD", "quote": "found in his apartment"}]}')[0].startswith("legal verifier (RECORD)")
    assert parse_verdict("no json here") is None
