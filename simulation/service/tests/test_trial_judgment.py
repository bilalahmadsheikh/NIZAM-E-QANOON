"""The trial's judgment (D-412): how the case was fought decides acquittal, life or death, and every citation is a record."""
from pathlib import Path

import yaml
from fastapi.testclient import TestClient

from service.app.config import Settings
from service.app.main import create_app
from service.app.trial_judgment import ANGLES, cue_angles, split_sentences

LAW = Path(__file__).resolve().parents[2] / "legal" / "sentencing" / "murder_trial.yaml"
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
    assert any("did not ask the Court to act on them" in paragraph for paragraph in state["judgment"]["paragraphs"])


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
            assert any(item["id"] == "QSO-71" for item in state["judgment"]["authorities"])
            return
    raise AssertionError("no session drew the hearsay question")


def test_every_authority_the_judgment_names_is_a_record_and_its_text_is_the_records():
    law = yaml.safe_load(LAW.read_text(encoding="utf-8"))
    assert {item["id"] for item in law["provisions"]} == {"PPC-302", "CRPC-265H", "CRPC-374", "CRPC-382B", "CRPC-544A"}
    for item in law["provisions"]:
        assert item["provision_id"] and item["text"]
    for item in law["judgments"]:
        assert item["judgment_id"] and item["decided"] and item["citation"].startswith("PLD ")


def test_the_scripted_reading_finds_angles_by_sentence():
    sentences = split_sentences(IDENTIFICATION_CLOSING + " The knife was found in a shared storeroom.")
    found = cue_angles(sentences)
    assert found["identification"][0] == 1 and found["recovery"] == [len(sentences)]
    assert set(found) <= set(ANGLES)


def test_a_new_hearing_carries_its_prologue_with_the_charge_cited_from_its_record(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        story = client.post("/sessions").json()["story"]
    assert story["court"].startswith("COURT OF THE ADDITIONAL SESSIONS JUDGE") and story["clerk"] and story["opening"]
    assert len(story["beats"]) >= 4 and all(beat["kicker"] and beat["text"] for beat in story["beats"])
    charge = next(beat["text"] for beat in story["beats"] if beat["kicker"] == "THE CHARGE")
    assert "section 302 of the Pakistan Penal Code, 1860" in charge and "{" not in charge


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
