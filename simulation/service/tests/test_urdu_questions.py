"""Counsel may speak Urdu or Roman Urdu to the witness and to the Court, typed or spoken (D-433)."""
import asyncio
from pathlib import Path

import pytest
import yaml

from service.app.gloss import gloss, language_of
from service.app.llm import LLMResult, ScriptedClient
from service.app.case_rules import rules_for
from service.app.trial_judgment import cue_angles
from service.app.witness import WitnessAccount

from .test_trial_roles import _act, _new, _store, _until, client  # noqa: F401  (client is the module's fixture)

ROOT = Path(__file__).resolve().parents[2]
CASE = ROOT / "legal" / "cases" / "ahmed_appeal"


def _accounts():
    files = [CASE / "witness_pw1.yaml", *(CASE / "trial" / f"witness_{name}.yaml" for name in ("pw2", "pw3", "pw4", "dw1"))]
    return {str(n): WitnessAccount(yaml.safe_load(path.read_text(encoding="utf-8"))) for n, path in enumerate(files, 1)}


@pytest.mark.parametrize("name,first", [("dev", .9), ("test", .9)])
def test_an_urdu_question_finds_the_fact_it_asks_about(name, first):
    accounts, best, near, total = _accounts(), 0, 0, 0
    for line in (ROOT / "evaluation" / f"urdu_questions_{name}.txt").read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        witness, fact, question = (part.strip() for part in line.split("|"))
        found = [item.id.split(".", 1)[1] for item in accounts[witness].find(gloss(question))]
        total, best, near = total + 1, best + (found[:1] == [fact]), near + (fact in found)
    assert best >= first * total and near >= .95 * total, (best, near, total)


@pytest.mark.parametrize("text,language", [
    ("کیا آپ نے اس کا چہرہ دیکھا؟", "ur"), ("آپ نے CCTV دیکھی؟", "ur"), ("Kya aap ne us ka chehra dekha tha?", "roman"),
    ("Did you see his face?", "en"), ("My Lord, the qatal was at night.", "en"), ("", "en"), ("302", "en"),
])
def test_the_language_of_a_line(text, language):
    assert language_of(text) == language


def test_no_english_line_of_the_case_is_taken_for_urdu():
    def lines(node):
        if isinstance(node, dict):
            for value in node.values(): yield from lines(value)
        elif isinstance(node, list):
            for value in node: yield from lines(value)
        elif isinstance(node, str): yield node
    for path in [*(file for file in CASE.glob("*.yaml") if file.name != "spoken.yaml"), *(CASE / "trial").glob("*.yaml")]:
        for text in lines(yaml.safe_load(path.read_text(encoding="utf-8"))):
            if not any("\u0600" <= c <= "\u06FF" for c in text):
                assert language_of(text) == "en", text
                assert gloss(text) == ""


@pytest.mark.parametrize("question", ["کیا آپ نے اس کا چہرہ دیکھا تھا؟", "Kya aap ne us ka chehra dekha tha?"])
def test_the_witness_answers_an_urdu_question_from_her_account(client, question):
    state = _until(client, _new(client, difficulty="low"), lambda s: s["examination_phase"] == "cross")
    state = _act(client, state, type="ASK_QUESTION", text=question)
    said = [event for event in state["events"] if event["type"] == "WitnessSpeak"][-1]
    assert said["metadata"]["record_refs"] == "witness.no_face"
    # the record holds counsel's own words; the caption shows them in Roman letters (D-435)
    assert any(question in (event["text"], event["metadata"].get("script")) for event in state["events"])


def test_an_urdu_closing_argues_the_same_points():
    closing = ["جناب والا، شناخت مشکوک ہے، گواہ نے ملزم کا چہرہ نہیں دیکھا۔", "ٹاور ملزم کے گھر کو بھی کور کرتا ہے، حالات کی کڑی ٹوٹ گئی ہے۔",
               "Chaku ki baramdagi kisi ko jurm se nahi jorti."]
    found = cue_angles([gloss(text) for text in closing], rules_for("ahmed_appeal").angles)
    assert {"identification", "chain", "recovery"} <= set(found)
    assert found["identification"][0] == 1 and 2 in found["chain"] and 3 in found["recovery"]


class _Bilingual(ScriptedClient):
    """The scripted court with a model's two translations."""
    english, urdu = "Did you see his face?", "میں نے اس کا چہرہ نہیں دیکھا۔ اس کا سر جھکا ہوا تھا اور چادر ٹھوڑی تک تھی۔"

    async def generate(self, system, payload, schema):
        if schema.__name__ == "EnglishRendering":
            self.heard = payload
            return LLMResult(data=schema.model_validate({"sentences": [self.english]}), model="test", digest="test")
        if schema.__name__ == "UrduRendering":
            self.spoken = payload
            return LLMResult(data=schema.model_validate({"text": self.urdu}), model="test", digest="test")
        return await super().generate(system, payload, schema)


@pytest.mark.parametrize("urdu,shown", [(_Bilingual.urdu, True), ("我没有看到他的脸", False)])
def test_with_a_model_the_answer_is_in_urdu_with_its_english_kept(client, urdu, shown):
    store = _store(client)
    before, store.llm = store.llm, _Bilingual()
    store.llm.urdu = urdu
    try:
        state = _until(client, _new(client, difficulty="low"), lambda s: s["examination_phase"] == "cross")
        state = _act(client, state, type="ASK_QUESTION", text="کیا آپ نے اس کا چہرہ دیکھا تھا؟")
        said = [event for event in state["events"] if event["type"] == "WitnessSpeak"][-1]
        assert said["metadata"]["record_refs"] == "witness.no_face"
        assert (said["metadata"].get("script") == urdu) == shown
        assert said["text"].startswith("Main ne uska chehra nahi dekha.") == shown
        assert ("english" in said["metadata"]) == shown                         # a translation that fails its checks: the English stands
        assert "feminine" in store.llm.spoken["mandatory_action"]
    finally:
        store.llm = before
