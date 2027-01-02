"""The trial's judgment (D-412): how the case was fought decides acquittal, life or death, and every citation is a record."""
import re
from pathlib import Path

import yaml
from fastapi.testclient import TestClient

from service.app.config import Settings
from service.app.main import create_app
from service.app.case_rules import rules_for
from service.app.trial_judgment import cue_angles, split_sentences

ANGLES = rules_for("ahmed_appeal").angles

LAW = Path(__file__).resolve().parents[2] / "legal" / "sentencing" / "murder_trial.yaml"
CASE = Path(__file__).resolve().parents[2] / "legal" / "cases" / "ahmed_appeal"
APP = Path(__file__).resolve().parents[1] / "app"
CROSS = ("Could you see his face?", "What did you tell the police the next morning?", "Did you see his photograph on the television news?",
         "Were you asked to pick him out at an identification parade?", "How was the lighting at the gate?", "Are you related to the deceased's wife?")
IDENTIFICATION_CLOSING = ("My Lord, the identification is unsafe. She never saw his face, she told the police the light was poor, she saw his "
                          "photograph on the news, and no identification parade was held. That single doubt entitles the accused to acquittal.")


def _app(runtime_dir):
    return create_app(Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=runtime_dir))


def _hearing(tmp_path, difficulty, cross=(), closing="", object_to_leading=False, present=()):
    with TestClient(_app(tmp_path)) as client:
        session_id = client.post("/sessions", json={"difficulty": difficulty}).json()["session_id"]
        url = f"/sessions/{session_id}/actions"
        for exhibit in present:
            client.post(url, json={"type": "EXAMINE_EVIDENCE", "evidence_id": exhibit})
            client.post(url, json={"type": "PRESENT_EVIDENCE", "evidence_id": exhibit})
        state = client.post(url, json={"type": "CALL_WITNESS"}).json()
        while state["pending_question"] is not None:
            leading = "leading" in state["pending_question"]["id"]
            action = {"type": "OBJECTION", "subtype": "LEADING"} if object_to_leading and leading else {"type": "NO_OBJECTION"}
            state = client.post(url, json=action).json()
        for question in cross:
            assert client.post(url, json={"type": "ASK_QUESTION", "text": question}).status_code == 200
        client.post(url, json={"type": "END_EXAMINATION"})
        state = client.post(url, json={"type": "NO_OBJECTION"}).json()
        assert state["stage"] == "closing"
        return client.post(url, json={"type": "SUBMIT_CLOSING", "text": closing or "The State has not proved its case."}).json()


def test_a_defence_that_raised_nothing_is_sentenced_to_death_subject_to_confirmation(tmp_path):
    state = _hearing(tmp_path, "medium", closing="My client is innocent.")
    judgment = state["judgment"]
    assert judgment["outcome"] == "death"
    assert "section 374 of the Code of Criminal Procedure" in judgment["order"] and "confirmed" in judgment["order"]
    assert state["events"][-2]["type"] == "Verdict"


def test_a_thorough_cross_and_an_identification_closing_win_an_acquittal(tmp_path):
    state = _hearing(tmp_path, "medium", cross=CROSS, closing=IDENTIFICATION_CLOSING, object_to_leading=True)
    judgment = state["judgment"]
    assert judgment["outcome"] == "acquitted", judgment["findings"]
    assert "identification" in judgment["angles"]
    assert "section 265-H(1) of the Code of Criminal Procedure, 1898" in judgment["order"]
    assert any("PLD 2019 SC 64" in item["detail"] for item in judgment["authorities"])


def test_the_same_cross_without_the_closing_arguing_it_does_not_acquit(tmp_path):
    state = _hearing(tmp_path, "medium", cross=CROSS, closing="I leave it to the Court.", object_to_leading=True)
    assert state["judgment"]["outcome"] != "acquitted"
    assert any("did not ask the Court to act on them" in paragraph for paragraph in state["judgment"]["paragraphs"]), state["judgment"]


def test_mitigation_spares_the_death_sentence(tmp_path):
    state = _hearing(tmp_path, "medium", closing="If the Court convicts, I ask for leniency: a life imprisonment, not death, for a young man whose family depends on him.")
    assert state["judgment"]["outcome"] == "life"
    assert "section 382-B" in state["judgment"]["order"] and "section 544-A" in state["judgment"]["order"]


def test_a_concession_placing_the_accused_at_the_scene_costs_the_defence(tmp_path):
    # Each session draws its own questions in chief, so the concession is measured inside one hearing: it is the only
    # finding that counts against the defence's own closing, and the doubt is the sum of the findings' points.
    conceded = _hearing(tmp_path, "low", cross=CROSS[:3], closing=IDENTIFICATION_CLOSING + " He was there, but it was self-defence.")
    against = [item for item in conceded["judgment"]["findings"] if item["source"] == "closing" and item["effect"] == "prosecution"]
    assert [item["points"] for item in against] == [-2]
    assert "concession" in conceded["judgment"]["angles"]


def test_an_argument_with_nothing_on_the_record_behind_it_carries_no_weight(tmp_path):
    state = _hearing(tmp_path, "medium", closing="The chain is broken: the CDR tower covers a broad area and the CCTV sedan is unidentified.")
    assert "chain" not in state["judgment"]["angles"]  # no CDR or CCTV exhibit was put before the Court
    assert any(item["source"] == "closing" and item["points"] == 0 for item in state["judgment"]["findings"])
    presented = _hearing(tmp_path / "p", "medium", present=("cdr", "cctv"),
                         closing="The chain is broken: the CDR tower covers a broad area and the CCTV sedan is unidentified.")
    assert "chain" in presented["judgment"]["angles"]


def test_hearsay_let_in_is_excluded_from_the_judgment_under_article_71(tmp_path):
    for seed in range(30):
        state = _hearing(tmp_path / str(seed), "hard")
        if any(entry["fact_id"] == "witness.residents_said" for entry in state["testimony"]):
            excluded = [item for item in state["judgment"]["findings"] if item["effect"] == "excluded"]
            assert excluded and all(item["points"] == 0 for item in excluded)
            assert all(item["text"][:1].isupper() and item["text"].endswith(".") for item in excluded)
            assert any(item["id"] == "QSO-71" for item in state["judgment"]["authorities"])
            return
    raise AssertionError("no session drew the hearsay question")


def test_what_the_court_drew_out_is_not_credited_to_a_cross_examination_that_never_happened(tmp_path):
    # D-414: a hearing with no cross-examination, where the Court's own question in chief drew out that she did not see
    # the face. The judgment must not say "confronted in cross-examination" or that "the defence established" it.
    for seed in range(30):
        state = _hearing(tmp_path / str(seed), "hard")
        drawn = {entry["fact_id"] for entry in state["testimony"]}
        judgment = state["judgment"]
        text = " ".join(judgment["paragraphs"])
        assert ".." not in text and "section 342 of the Code of Criminal Procedure, 1898" in text  # the accused's examination
        assert any(item["id"] == "CRPC-342" for item in judgment["authorities"])
        assert all(entry["phase"] != "cross" for entry in state["testimony"])
        if "witness.lighting_conceded" in drawn and drawn & {"witness.no_face", "witness.police_statement"}:
            assert "Confronted in cross-examination" not in text and "The defence established" not in text
            assert "though the defence did not draw it out" in text
            return
    raise AssertionError("no session drew both the leading answer and the Court's question")


def test_every_authority_the_judgment_names_is_a_record_and_its_text_is_the_records():
    law = yaml.safe_load(LAW.read_text(encoding="utf-8"))
    held = {item["id"] for item in law["provisions"]}
    cited = set()  # every {ID} the hearing's scripted lines render, and every section the judgment cites
    for name in ("story.yaml", "statement_342.yaml", "trial/rules.yaml"):
        cited |= set(re.findall(r"\{((?:PPC|CRPC)-[A-Z0-9]+)(?:\([^)]*\))*\}", (CASE / name).read_text(encoding="utf-8")))
    cited |= set(re.findall(r"cite\('((?:PPC|CRPC)-[A-Z0-9]+)'", (APP / "trial_judgment.py").read_text(encoding="utf-8")))
    assert {"PPC-302", "CRPC-265H", "CRPC-342"} <= cited and cited <= held
    for item in law["provisions"]:
        assert item["provision_id"] and item["text"]
        assert not item["text"].rstrip().endswith((":", "__", "unless", "unless__")), item["id"]  # no section cut short (D-414)
    for item in law["judgments"]:
        assert item["judgment_id"] and item["decided"] and item["citation"].startswith("PLD ")


def test_the_scripted_reading_finds_angles_by_sentence():
    sentences = split_sentences(IDENTIFICATION_CLOSING + " The knife was found in a shared storeroom.")
    found = cue_angles(sentences, ANGLES)
    assert found["identification"][0] == 1 and found["recovery"] == [len(sentences)]
    assert set(found) <= set(ANGLES)


def test_a_new_hearing_carries_its_prologue_with_the_charge_cited_from_its_record(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        story = client.post("/sessions").json()["story"]
    assert story["court"].startswith("COURT OF THE ADDITIONAL SESSIONS JUDGE") and story["clerk"] and story["opening"]
    assert len(story["beats"]) >= 4 and all(beat["kicker"] and beat["text"] for beat in story["beats"])
    charge = next(beat["text"] for beat in story["beats"] if beat["kicker"] == "THE CHARGE")
    assert "section 302 of the Pakistan Penal Code, 1860" in charge and "{" not in charge
    assert story["resumed"] and "{" not in story["resumed"]  # D-414: a saved hearing opens without the story again
    brief = story["briefing"]  # D-414: the trial's own case file, not the appeal's brief
    assert brief["summary"] and brief["record"] and brief["disputes"] and brief["witness"] and brief["task"]
    assert "section 302 of the Pakistan Penal Code, 1860" in brief["summary"] and "appeal" not in str(brief).lower()
    assert not any("{" in text for value in brief.values() for text in (value if isinstance(value, list) else [value]))


def test_the_prologue_is_served_before_any_hearing_exists(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        story = client.get("/sessions/story").json()
        assert story == client.post("/sessions").json()["story"]


def test_every_closing_angle_reads_as_a_clause_in_the_judgment():
    # The judgment says "The closing argued that <claim>": each angle carries its own clause, never its label bent to fit.
    for name, rule in ANGLES.items():
        claim = rule["claim"]
        assert claim and (claim[0].islower() or claim.startswith("PW-")) and not claim.endswith("."), name
        assert not claim.lower().startswith(("a ", "an ")), name


def test_a_conviction_never_says_the_defence_was_borne_out_and_says_what_carries_the_case(tmp_path):
    # D-419 (D-418 F2): the live hearing of 24 Dec -- a short cross on the face and the light, an identification and
    # chain closing, no exhibit put -- read "the record bears it out" and then convicted for "the weight" of the doubts
    state = _hearing(tmp_path, "medium", cross=("Could you see his face?", "How was the lighting at the gate?"),
                     closing="My Lord, the identification is unsafe: she never saw his face and the lamp was out. "
                             "The chain of circumstances is broken. The accused is entitled to the benefit of the doubt.")
    judgment = state["judgment"]
    assert judgment["outcome"] in ("life", "death"), judgment["findings"]
    text = " ".join(judgment["paragraphs"])
    assert "bears it out" not in text
    assert "the record supports that so far as it goes" in text
    assert "would not be safe to convict on" in text
    assert "the call data" in text and "the CCTV" in text and "the recovery" in text and "unchallenged" in text
    if judgment["outcome"] == "death":
        assert "weighed in the sentence" not in text


def test_an_acquittal_still_says_the_record_bears_the_argument_out(tmp_path):
    state = _hearing(tmp_path, "medium", cross=CROSS, closing=IDENTIFICATION_CLOSING, object_to_leading=True)
    assert state["judgment"]["outcome"] == "acquitted"
    assert any("and the record bears it out" in p for p in state["judgment"]["paragraphs"])
