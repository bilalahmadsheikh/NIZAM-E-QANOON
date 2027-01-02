"""The courtroom holds several trials (D-466): each is its own data, and the engine and the routes know none of them by name."""
from __future__ import annotations

import asyncio
import random
import re

import pytest
import yaml
from fastapi.testclient import TestClient

from app.case_rules import DEFAULT_CASE, rules_for, trial_cases
from app.main import app
from app.models import TestimonyEntry
from app.trial_judgment import decide
from evaluation import trial_balance

client = TestClient(app)
NARCOTICS = "iqbal_narcotics"
ONLINE = "saleem_online"


@pytest.mark.parametrize("case_id", trial_cases())
def test_every_name_in_a_cases_files_is_one_the_case_holds(case_id):
    store = trial_balance._build(case_id)
    rules, plans = store.rules, store.case.plans.values()
    facts = {fact for plan in plans for fact in plan.account.facts}
    questions = {question for plan in plans for question in plan.questions}
    exhibits = {item["id"] for item in rules.exhibits}
    for name, angle in (rules.angles | rules.state_angles).items():
        assert angle.get("needs_facts", set()) <= facts and angle.get("needs_exhibits", set()) <= exhibits, name
        assert angle.get("witness", "witness_01") in store.case.cast, name
        re.compile(angle["cues"])
    for table in (rules.tested_by, rules.circumstance_of):
        assert all(value <= facts for value in table.values())
    assert set(rules.untested) <= exhibits
    for hint in store.hints.hints:
        assert set(hint.get("has", [])) | set(hint.get("lacks", [])) <= facts, hint["id"]
        assert not hint.get("ask") or hint["ask"] in questions, hint["id"]
    for link in (rules.judgment.get("gap") or {}).get("links", ()):
        assert set(link["facts"]) | set(link["mended_by"]) <= facts
    for role, lengths in rules.limits.items():
        for length, levels in lengths.items():
            assert levels["low"][0] <= levels["medium"][0] <= levels["hard"][0], (role, length)
            assert all(acquit > life for acquit, life in levels.values())


def test_the_player_chooses_among_the_cases_and_each_hearing_keeps_its_own():
    listed = client.get("/sessions/cases").json()
    listed = listed.get("cases", listed) if isinstance(listed, dict) else listed
    assert [item["id"] if "id" in item else item["case_id"] for item in listed] == trial_cases() and len(listed) >= 2
    for item in listed:   # all the client's menu, scene and guide need to play a case it has never seen
        cast = rules_for(item["id"]).folder / "trial" / "cast.yaml"
        known = {row["id"] for row in yaml.safe_load(cast.read_text(encoding="utf-8"))["witnesses"]}
        assert [length["id"] for length in item["lengths"]] == ["short", "medium", "long"] and all(len(length["line"]) <= 62 for length in item["lengths"])
        assert item["accused"] and item["accused"].upper() in item["title"].upper() and set(item["guide"]) == {"leans_on", "ask_about", "exhibit_point"}
        assert client.get("/sessions/law", params={"ref": item["charge"]["id"]}).status_code in (200, 503) and item["charge"]["label"]   # 503: the law library is not running here
        assert {look["id"] for look in item["looks"]} <= known and all(look["look"] == "officer" for look in item["looks"])
        assert rules_for(item["id"]).sentence_label("life") != rules_for(item["id"]).sentence_label("death")
    made = {case: client.post("/sessions", json={"difficulty": "medium", "role": "defence", "length": "short", "case_id": case}).json() for case in trial_cases()}
    assert made[NARCOTICS]["case_id"] == NARCOTICS and made[DEFAULT_CASE]["case_id"] == DEFAULT_CASE
    assert client.get(f"/sessions/{made[NARCOTICS]['session_id']}").json()["case_id"] == NARCOTICS
    assert client.post("/sessions", json={"difficulty": "medium"}).json()["case_id"] == DEFAULT_CASE   # a caller that names no case is answered as before
    assert client.post("/sessions", json={"case_id": "no_such_case"}).status_code in (400, 404, 422)
    story = client.get("/sessions/story", params={"case": NARCOTICS}).json()
    assert "RASHID IQBAL" in str(story) and "Ahmed" not in str(story) and not any("{" in beat["text"] for beat in story["beats"])
    assert "AHMED KHAN" in str(client.get("/sessions/story").json())


def _hearing(facts: list[tuple[str, str, str]], angles: dict, level: str = "hard", case: str = NARCOTICS):
    """A long hearing in which these facts were said, and what the Court makes of them."""
    store = trial_balance._build(case)
    state = store.create(level, "defence", "long")
    state.testimony = [TestimonyEntry(fact_id=fact, phase="cross" if by == "defence" else "chief", witness_id=witness, by=by) for witness, fact, by in facts]
    return decide(state, {key: plan.account for key, plan in store.case.plans.items()}, store.law, angles)


GAP = [("witness_01", "witness.handed_over", "defence"), ("witness_02", "pw2.who_brought", "defence")]
AGAINST = [("witness_01", "witness.what_seen", "prosecution"), ("witness_03", "pw3.result", "prosecution"), ("witness_04", "pw4.five_weeks", "prosecution")]


def test_one_missing_link_in_the_custody_acquits_when_it_is_argued_and_nothing_mends_it():
    judgment = _hearing(AGAINST + GAP, {"custody": [1]})
    assert judgment.outcome == "acquitted" and judgment.doubt < judgment.thresholds["acquit"]
    assert any("from the road to the police station" in text for text in judgment.paragraphs)
    assert _hearing(AGAINST + GAP, {}).outcome != "acquitted"                 # the Court decides the case the defence argues
    assert _hearing(AGAINST + GAP[:1], {"custody": [1]}).outcome != "acquitted"   # one witness's silence is not yet a gap: the next may fill it


def test_a_conviction_over_a_mended_gap_says_so_and_where_it_can_be_challenged():
    judgment = _hearing(AGAINST + GAP + [("witness_02", "pw2.seals", "prosecution")], {"custody": [1]})
    assert judgment.outcome != "acquitted"
    said = " ".join(judgment.paragraphs)
    assert "seals were whole when they arrived" in said and "section 48 of the Control of Narcotic Substances Act, 1997" in said and "2026 SCP 197" in said


def test_the_burden_is_stated_as_this_statute_has_it():
    """Section 29 lets the Court presume, so the murder trial's sentence that the burden never shifts would misstate the law here."""
    said = " ".join(_hearing(AGAINST, {}).paragraphs)
    assert "never shifts" not in said and "section 29 of the Control of Narcotic Substances Act, 1997" in said
    assert "burden" not in rules_for(DEFAULT_CASE).judgment


def test_the_sentence_is_within_the_acts_own_range():
    judgment = _hearing(AGAINST, {})
    assert judgment.outcome == "death" and "imprisonment for life" in judgment.order and "death" not in judgment.order
    table = trial_balance._build(NARCOTICS).law.describe("CNSA-9")["text"]
    assert re.search(r"Charas.*10000\s+grams or\s+more\.\s+imprisonment which may extend to life imprisonment but shall not be less than twenty years", table, re.S)


def test_a_footnote_printed_after_a_section_is_not_shown_as_its_words():
    from app.law_cards import as_shown
    shown = as_shown("Such evidence shall, unless rebutted, be conclusive. 1Subs. by Ord. 66 of 2000, s.2. 2 Subs. & added by Act XX of 2022, s.13.")
    assert shown.endswith("be conclusive.")
    assert as_shown("Every report shall be signed.") == "Every report shall be signed."


TRACED = [("witness_01", "witness.what_seen", "prosecution"), ("witness_02", "pw2.number", "prosecution"), ("witness_03", "pw3.result", "prosecution")]


def test_an_unsealed_phone_weighs_for_the_accused_but_does_not_acquit_alone():
    """One missing link decides a narcotics case because the Supreme Court has said so; no court has said it of a phone (D-492)."""
    plain = _hearing(TRACED, {}, case=ONLINE)
    unsealed = _hearing(TRACED + [("witness_02", "pw2.unsealed", "defence")], {"device": [1]}, case=ONLINE)
    assert plain.outcome != "acquitted" and unsealed.outcome != "acquitted" and unsealed.doubt > plain.doubt


@pytest.mark.parametrize("facts", [TRACED, []])
def test_the_online_sentence_is_within_the_act_and_she_is_believed_either_way(facts):
    judgment = _hearing(facts, {}, case=ONLINE)
    law = trial_balance._build(ONLINE).law
    assert all("may extend to three years" in " ".join(law.describe(section)["text"].split()) for section in ("PECA-20", "PECA-24"))
    words = rules_for(ONLINE).judgment
    assert "three years" in words["sentence"]["death"] and "one year" in words["sentence"]["life"] and "was wronged" in words["acquittal"]
    assert "death" not in judgment.order and "life" not in judgment.order


@pytest.mark.parametrize("case_id", [NARCOTICS, ONLINE])
@pytest.mark.parametrize("player", ["careful", "idle"])
def test_a_careful_player_can_win_and_an_idle_one_does_not(player, case_id):
    store = trial_balance._build(case_id)
    won = [asyncio.run(trial_balance._play(store, "defence", "medium", "medium", player, random.Random(seed))).judgment.outcome == "acquitted" for seed in range(4)]
    assert all(won) if player == "careful" else not any(won)
