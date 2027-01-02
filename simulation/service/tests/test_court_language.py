"""The court speaks bilingually, in full Urdu or in English, and nothing it decides changes with the language (D-435)."""
from __future__ import annotations

import random
import re

import pytest
from fastapi.testclient import TestClient

from app.court_language import LANGUAGES, CourtLanguage, present, said_fault, skeleton
from app.main import app
from app.case_rules import trial_cases
from app.trial import court_tongue

TONGUE = court_tongue()
client = TestClient(app)
marks = lambda text: sorted(re.findall(r"[§©]\d", text))


@pytest.mark.parametrize("language", ["mixed", "ur"])
def test_every_line_keeps_its_citations_and_can_be_said_aloud(language):
    assert len(TONGUE.lines) > 500
    for english, said in TONGUE.lines.items():
        line = said[language]
        assert marks(line) == marks(english), english                       # a citation is neither lost nor added
        assert not re.search(r"\d", re.sub(r"\{[^}]*\}|[§©]\d|(?:PW|DW)-\d", "", line)) or re.search(r"\d", english), english
        assert line.count("{") == line.count("}"), english
        assert re.fullmatch(r"[\x00-\x7F§©’‘“”–—…]+", line), english          # Roman letters only
        heard = TONGUE.spoken(re.sub(r"[§©]\d", "", re.sub(r"[{}]", "", line)))
        assert not re.search(r"[A-Za-z]", heard), (english, heard)           # the voice is given nothing it would read with English sounds


def test_the_citation_is_the_records_own_in_each_language():
    for language, law in (("mixed", "Article 71, Qanoon-e-Shahadat"), ("ur", "qanoon-e-shahadat ke article 71")):
        shown = TONGUE.shown("The judgment rests in part on evidence the law does not admit (Article 71 of the Qanun-e-Shahadat Order, 1984).", language)
        assert law in shown and re.findall(r"\d+", shown) == ["71"]


def test_a_line_with_no_rendering_stays_in_english_and_english_is_untouched():
    line = "The kettle in the corridor was blue."
    assert TONGUE.shown(line, "mixed") == TONGUE.shown(line, "ur") == line
    assert TONGUE.shown("The witness may answer.", "en") == "The witness may answer."


def test_a_name_makes_no_line_urdu():
    """In a hearing held in English the Judge read "PW-1 Sana Tariq" with the number in Urdu: the names were counted as Urdu words."""
    for english in ("Call Sana Tariq to the witness stand.", "My Lord, the defence calls Imran Sadiq, DW-1.", "Yes. It was Ahmed Khan."):
        assert not TONGUE.is_spoken_urdu(english)
    for urdu in ("Jee, Ahmed Khan.", "Kya Sana Tariq ne dekha?", "Mr. Prosecutor, Kamran Hussain gawah hain."):
        assert TONGUE.is_spoken_urdu(urdu)


def test_what_the_player_says_in_urdu_is_captioned_in_roman():
    assert TONGUE.in_roman("کیا آپ نے ان کا چہرہ دیکھا؟") == "Kya aap ne unka chehra dekha?"
    assert TONGUE.in_roman("Objection, my Lord.") == "Objection, my Lord."
    assert not re.search(r"[\u0600-\u06ff]", TONGUE.in_roman("گواہ نے پولیس کو ۱۶۱ کا بیان دیا۔"))


@pytest.mark.parametrize(("english", "said", "fault"), [
    ("I did not see his face, my Lord.", "Main ne uska chehra nahi dekha, {my Lord}.", ""),
    ("I did not see his face, my Lord.", "میں نے چہرہ نہیں دیکھا۔", "letters of another script"),
    ("He came at 8.", "Woh 9 baje aaya tha.", "numbers changed"),
    ("Did you see his face?", "Aap ne uska chehra dekha.", "a question changed"),
    ("I did not see his face, my Lord.", "I never saw the face of him, my Lord.", "not Urdu"),
    ("I did not see his face, my Lord.", "Main ne uska chehra nahi dekha, {my Lord.", "marks"),
])
def test_a_models_line_is_checked_before_it_is_said(english, said, fault):
    assert said_fault(english, said, TONGUE) == fault


def test_the_route_answers_in_the_court_language_asked_for_and_changes_at_once():
    made = client.post("/sessions", json={"difficulty": "medium", "role": "defence", "length": "short"}, headers={"X-Court-Language": "mixed"})
    assert made.status_code in (200, 201), made.text
    session = made.json()
    for action in ("CALL_WITNESS", "NO_OBJECTION"):
        client.post(f"/sessions/{session['session_id']}/actions", json={"type": action}, headers={"X-Court-Language": "ur"})
    read = lambda language: client.get(f"/sessions/{session['session_id']}", headers={"X-Court-Language": language} if language else {}).json()
    spoken = {language: [event["text"] for event in read(language)["events"] or read(language)["history"] if event["type"] != "Feedback"] for language in LANGUAGES}
    assert spoken["mixed"] and spoken["mixed"] != spoken["en"] and spoken["ur"] != spoken["en"]
    english = read(None)
    assert [e["text"] for e in english["history"]] == [e["text"] for e in read("en")["history"]]   # a caller that names no language is answered as before
    for language in LANGUAGES:   # what was decided is the same in all of them
        state = read(language)
        assert {key: state[key] for key in ("stage", "score", "score_total", "phase") if key in state} == {key: english[key] for key in ("stage", "score", "score_total", "phase") if key in english}
    assert read("fr")["history"] == english["history"]


@pytest.mark.parametrize("case_id", trial_cases())
def test_whole_hearings_have_nothing_left_unsaid(case_id):
    """Every line the engine can put in someone's mouth has a rendering: hearings played through on every side and length."""
    import asyncio

    from evaluation import trial_balance

    store, missing = trial_balance._build(case_id), set()
    act = store.act

    async def listen(session_id, action, *rest):
        state = await act(session_id, action, *rest)
        for event in state.events:
            written = event.metadata.get("own_words") or event.type == "StudentSpeak" and "question_id" not in event.metadata   # the player's own closing and reasons
            if event.type != "Feedback" and event.text and not written and store.tongue.marked(event.text, "ur") is None:
                missing.add(f"{event.type} {event.speaker_id}: {event.text}")
        return state

    store.act = listen

    async def play():
        for role in ("defence", "prosecution", "judge"):
            for length in ("short", "medium", "long"):
                for seed, player in enumerate(("careful", "ordinary")):
                    await trial_balance._play(store, role, length, "medium", player, random.Random(seed))
    asyncio.run(play())
    assert not missing, "\n".join(sorted(missing)[:20])


def test_the_hearing_itself_stays_in_english():
    from evaluation import trial_balance
    import asyncio

    store = trial_balance._build()
    state = asyncio.run(trial_balance._play(store, "defence", "short", "medium", "careful", random.Random(1)))
    state = state if hasattr(state, "history") else next(iter(store.sessions.values()))
    before = state.model_dump()
    shown = present(state, store.tongue, "mixed")
    assert state.model_dump() == before
    assert shown.judgment is None or shown.judgment.paragraphs == state.judgment.paragraphs   # the written judgment is the record's


@pytest.mark.parametrize("case_id", trial_cases())
def test_every_sentence_the_case_and_its_judgment_can_hold_has_a_rendering(case_id):
    """Listed from the rules that write them, so a sentence no sampled hearing happened to reach is not missed."""
    from evaluation import trial_balance

    from app import trial_judgment as rules
    from app.court_language import _units

    store = trial_balance._build(case_id)
    tongue, missing = store.tongue, set()
    accounts = [account for role in ("defence", "prosecution", "judge") for length in ("short", "medium", "long")
                for account in store._accounts(store.create("medium", role, length)).values()]
    argued, findings = rules.every_sentence(accounts, store.rules)
    whole = [line.text for line in store.directed_lines()] + [fact.text for account in accounts for fact in account.facts.values()] + argued
    for text in whole:
        if text and tongue.marked(text, "ur") is None:
            missing.add(text)
    for text in findings:   # a judgment puts these together, so each sentence must stand on its own
        for unit in _units(skeleton(text)[0]):
            if tongue._whole(unit, "ur") is None:
                missing.add(unit)
    assert not missing, "\n".join(sorted(missing)[:20])


def test_every_line_the_flow_can_say_is_listed_to_be_worded_and_recorded():
    """Read from the code: a ruling only an unusual player brings about would otherwise be said in English by the slow voice."""
    import ast
    from pathlib import Path

    import app.trial_flow
    from evaluation import trial_balance

    store = trial_balance._build()
    listed = [line.text for line in store.directed_lines()]
    said = set()
    for file in (app.trial_flow.__file__, app.trial.__file__):
        for node in ast.walk(ast.parse(Path(file).read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call):
                name = getattr(node.func, "attr", getattr(node.func, "id", ""))
                keys = {word.arg: word.value for word in node.keywords}
                silent = isinstance(keys.get("type"), ast.Constant) and keys["type"].value in {"Feedback", "EvidencePresented", "CustomExhibitPresented", "WitnessReturned", "WitnessFlagged", "AppealReview"}
                spoken = [keys["text"]] if name == "TrialEvent" and "text" in keys and not silent else node.args[1:2] if name in ("_say", "_patience") else []
            elif isinstance(node, ast.Assign) and any("words" in ast.dump(target) for target in node.targets):
                spoken = [node.value]
            else:
                continue
            for value in spoken:
                for part in ast.walk(value):
                    if isinstance(part, ast.JoinedStr):
                        pieces = [re.escape(item.value) if isinstance(item, ast.Constant) else ".+" for item in part.values]
                        said.add("".join(pieces) if any(piece != ".+" for piece in pieces) else "")
                    elif isinstance(part, ast.Constant) and isinstance(part.value, str) and " " in part.value and part.value[0].isupper():
                        said.add(re.escape(part.value))
    said.discard("")
    assert len(said) > 20
    missing = [pattern for pattern in said if not any(re.search(pattern, line) for line in listed)]
    assert not missing, "\n".join(sorted(missing))
    for line in store._seldom():
        assert store.tongue.marked(line[1], "ur"), line[1]


def test_words_of_law_are_sent_only_with_a_line_that_uses_them():
    from app.court_language import court_terms
    line = "The identification is unsafe and the benefit of the doubt goes to the accused."
    assert set(court_terms([line]).values()) == {"mehfooz nahi", "shanakht", "shak ka faida", "mulzim"}
    assert court_terms(["How was the light at the gate that night?"]) == {}


def test_unsafe_is_never_said_as_dangerous():
    assert said_fault("The identification is unsafe.", "Yeh pehchaan khatarnak hai.", TONGUE) == "unsafe said as dangerous"
    assert said_fault("The identification is unsafe.", "Yeh shanakht mehfooz nahi hai.", TONGUE) == ""
