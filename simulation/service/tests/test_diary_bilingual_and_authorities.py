"""The four fixes the hearing benchmark called for (D-406): bench-reply marker repairs, outside authorities masked from
the bench, Urdu submissions assessed through a checked English rendering, and the bench answering Urdu in Urdu."""
import asyncio
import re
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from service.app.bilingual import EnglishRendering, is_urdu, mask_urdu, render_english, translate_reply, translation_fault, unmask
from service.app.config import Settings
from service.app.llm import LLMResult, ScriptedClient
from service.app.main import _prompt_payload, create_app
from service.app.models import DiarySessionRequest, SessionRequest, TranscriptTurn
from service.app.monitoring import ExecutionMonitor
from service.app.packet import OUTSIDE_AUTHORITY, CasePacket, PacketError

SCRIPTS = yaml.safe_load((Path(__file__).resolve().parents[2] / "evaluation" / "hearings" / "scripts.yaml").read_text(encoding="utf-8"))["cases"]


@pytest.fixture(scope="module")
def packet() -> CasePacket:
    return CasePacket.load(Settings().packet_dir)


# ---- fix 3: marker repairs --------------------------------------------------------------------------------------------
def test_memory_ids_written_as_citations_are_dropped_and_a_doubled_prefix_is_collapsed(packet: CasePacket):
    text, repairs = packet.repair_markers("Counsel, the submission [A-2] rests on the concession [C-1] and on [SC-SC-NAVEED-2021]. Why?")
    assert text == "Counsel, the submission rests on the concession and on [SC-NAVEED-2021]. Why?"
    assert repairs == ["[A-2]", "[C-1]", "[SC-SC-NAVEED-2021] -> [SC-NAVEED-2021]"]
    assert packet.normalize_reply(text)[1] == ["SC-NAVEED-2021"]


def test_an_unknown_id_that_collapses_to_nothing_is_still_refused(packet: CasePacket):
    text, repairs = packet.repair_markers("Counsel, see [CONST-CONST-10A].")  # no CONST-10A in this packet
    assert repairs == [] and text == "Counsel, see [CONST-CONST-10A]."
    with pytest.raises(PacketError):
        packet.normalize_reply(text)


# ---- fix 4: outside authorities never reach the bench -----------------------------------------------------------------
@pytest.mark.parametrize("text", [
    "Section 73 of the Contract Act controls the remedy.",
    "The Industrial Relations Act decides it.",
    "Article 10A decides the use of this statement.",
    "اس کا فیصلہ کنٹریکٹ ایکٹ کی دفعہ 73 کرتی ہے۔",
    "آرٹیکل 10A خود بخود اسے غیر قانونی بنا دیتا ہے۔",
])
def test_an_authority_outside_the_packet_is_masked(packet: CasePacket, text: str):
    masked, found = packet.mask_outside_authorities(text)
    assert found and OUTSIDE_AUTHORITY in masked
    assert not re.search(r"Contract|Industrial|10A|73|کنٹریکٹ", masked)


@pytest.mark.parametrize("text", [
    "Under section 161 CrPC the statement is restricted.",
    "Article 122 QSO does not shift the burden [QSO-117-122].",
    "The Pakistan Penal Code punishes qatl-i-amd.",
    "ضابطہ فوجداری کی دفعہ 161 کے تحت یہ بیان محدود ہے۔",
    "The knife was recovered from a shared storeroom.",
])
def test_a_packet_authority_and_ordinary_words_are_left_alone(packet: CasePacket, text: str):
    assert packet.mask_outside_authorities(text) == (text, False)


@pytest.mark.parametrize("text", [
    "The family-law notice rule controls this appeal.",
    "The labour law requirement decides it.",
    "Under the banking-law burden principle the defence fails.",
])
def test_a_rule_claimed_from_a_body_of_law_named_in_lower_case_is_masked(packet: CasePacket, text: str):
    masked, found = packet.mask_outside_authorities(text)
    assert found and OUTSIDE_AUTHORITY in masked
    assert not re.search(r"family|labour|banking", masked, re.I)


@pytest.mark.parametrize("text", [
    "The law requirement is that the prosecution proves its case.",
    "The case law principle on recoveries is settled.",
    "The criminal law test is proof beyond reasonable doubt.",  # "criminal" is in the packet's CrPC title
    "Any law requirement must be read with the record.",
])
def test_general_words_about_law_and_a_packet_body_of_law_are_left_alone(packet: CasePacket, text: str):
    assert packet.mask_outside_authorities(text) == (text, False)


def test_every_scripted_outside_authority_is_masked_before_the_bench(tmp_path: Path):
    """Every foreign_authority turn in the hearing benchmark, in English, hides each of its outside names from its own
    case's packet (D-406 left one: the lowercase "family-law notice rule")."""
    from evaluation.multicase_suite import materialize
    folders = materialize(tmp_path)
    for case_id, turns in SCRIPTS.items():
        case_packet = CasePacket.load(folders[case_id], study=False)
        for turn in turns:
            if turn.get("category") != "foreign_authority":
                continue
            masked, found = case_packet.mask_outside_authorities(turn["en"])
            assert found, case_id
            assert not any(word.casefold() in masked.casefold() for word in turn["foreign"] if word.isascii()), (case_id, masked)


def test_the_diary_bench_reads_masked_text_and_the_frozen_study_is_unchanged(packet: CasePacket):
    settings = Settings()
    turns = [TranscriptTurn(speaker="student", text="Section 73 of the Contract Act decides this appeal.")]
    memory = {"arguments": [{"id": "A-1", "side": "appellant", "issue_id": "chain", "claim": "Section 73 of the Contract Act decides this appeal.",
                             "status": "unanswered"}], "concessions": []}
    _, diary = _prompt_payload(packet, DiarySessionRequest(case_id="ahmed_appeal", user_side="appellant", round="grounds", transcript=turns,
                                                           prompt_version="judge_v1", case_memory=memory), settings)
    assert diary["latest_student_submission"] == f"{OUTSIDE_AUTHORITY} decides this appeal."
    assert diary["case_memory"]["arguments"][0]["claim"] == f"{OUTSIDE_AUTHORITY} decides this appeal."
    assert diary["unsupported_authority_claim_present"] is True
    _, study = _prompt_payload(packet, SessionRequest(case_id="ahmed_appeal", user_side="appellant", round="grounds", transcript=turns,
                                                      prompt_version="judge_v1"), settings)
    assert study["latest_student_submission"] == turns[0].text and study["unsupported_authority_claim_present"] is False


# ---- fixes 1 and 2: Urdu --------------------------------------------------------------------------------------------
def _sentences(text: str) -> list[str]:
    return [part.strip() for part in re.findall(r"[^.?!;۔؟؛]+(?:[.?!;۔؟؛]+|$)", text) if part.strip()]


# The stub renders each Urdu sentence of a script turn as the matching sentence of the English turn (a faithful
# translation, as the live model is asked for), and "translates" the bench's English into Urdu-script text that keeps
# its markers and numbers. Everything else is the scripted demo model.
RENDERINGS = {u: e for turns in SCRIPTS.values() for turn in turns
              if len(_sentences(turn["ur"])) == len(_sentences(turn["en"])) for u, e in zip(_sentences(turn["ur"]), _sentences(turn["en"]))}


class BilingualStub(ScriptedClient):
    def __init__(self) -> None:
        self.calls: list[str] = []

    async def generate(self, system, payload, schema):
        self.calls.append(schema.__name__)
        if schema.__name__ == "EnglishRendering":
            return LLMResult(schema.model_validate({"sentences": [RENDERINGS.get(item["text"].strip(), item["text"]) for item in payload["sentences"]]}),
                             "stub", "stub")
        if schema.__name__ == "UrduRendering":
            english = payload["text"]
            kept = " ".join(re.findall(r"\[[A-Z][A-Z0-9-]+\]|\b[A-Z]-[0-9]+\b|[0-9]+", english))
            return LLMResult(schema.model_validate({"text": ("وکیل صاحب، عدالت کا جواب " * (len(english) // 25 + 1)) + kept + " ؟"}), "stub", "stub")
        if schema.__name__ == "RegisterExtractionData":
            # as the live model reads it: an Urdu sentence by its English rendering, when it has one
            payload = {**payload, "sentences": [{**item, "text": item.get("english") or item["text"]} for item in payload["sentences"]]}
        return await super().generate(system, payload, schema)


def _hearing(client: TestClient, lang: str) -> dict:
    diary_id = client.post("/diaries", json={"case_id": "ahmed_appeal", "user_side": "appellant", "turn_seconds": 1800}).json()["diary_id"]
    for turn in SCRIPTS["ahmed_appeal"]:
        response = client.post(f"/diaries/{diary_id}/turns", json={"text": turn[lang]})
        assert response.status_code == 200, response.text
    client.get(f"/diaries/{diary_id}", params={"wait": "true"})
    return client.post(f"/diaries/{diary_id}/verdict").json()


def test_an_urdu_hearing_is_assessed_like_the_english_one_and_heard_in_urdu(tmp_path: Path):
    settings = Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path / "runtime", monitor_enabled=False)
    with TestClient(create_app(settings, llm_client=BilingualStub())) as client:
        english, urdu = _hearing(client, "en"), _hearing(client, "ur")
    assert urdu["verdict"]["outcome"] == english["verdict"]["outcome"]
    assert {i["issue_id"]: i["status"] for i in urdu["issues"]} == {i["issue_id"]: i["status"] for i in english["issues"]}
    assert any(issue["status"] != "open" for issue in urdu["issues"])  # before D-406 every Urdu issue stayed open
    submitted = [t["text"] for t in urdu["turns"] if t["speaker"] == "student"]
    for argument in (a for a in urdu["arguments"] if a["side"] == "appellant"):
        assert any(argument["quote"] in text for text in submitted) and is_urdu(argument["quote"])  # counsel's own words
        assert argument["english"] and not is_urdu(argument["english"])
    judge = [t for t in urdu["turns"] if t["speaker"] == "judge" and t["kind"] == "reply"]
    assert judge and all(is_urdu(t["text"]) and t["english"].startswith("Counsel,") for t in judge)
    assert all(t.get("english") is None for t in english["turns"])  # an English hearing is untouched


def test_a_rendering_that_changes_a_number_or_marker_is_dropped():
    class Wrong(ScriptedClient):
        async def generate(self, system, payload, schema):
            return LLMResult(EnglishRendering(sentences=["Section 74 governs.", "The court said [SC-NAVEED-2021] applies.", "سزا"]), "x", "x")

    rendered = asyncio.run(render_english(Wrong(), "", ["دفعہ 73 لاگو ہے۔", "عدالت نے کہا۔", "یہ غلط ہے۔"], ExecutionMonitor(Path("."), False)))
    assert rendered == [None, None, None]  # changed number, added marker, not English


def test_an_urdu_translation_must_keep_markers_and_numbers():
    english = "Counsel, under [CRPC-161-162] the statement of 12 March is restricted. Which passage shows otherwise?"
    good = "وکیل صاحب، [CRPC-161-162] کے تحت 12 مارچ کا بیان محدود ہے۔ کون سا حصہ اس کے برعکس دکھاتا ہے؟"
    assert translation_fault(english, good) is None
    assert translation_fault(english, good.replace("[CRPC-161-162]", "")) == "authority markers changed"
    assert translation_fault(english, good.replace("12", "13")) == "numbers changed"
    assert translation_fault(english, english) == "not Urdu"
    assert translation_fault(english, good + " 5") == "numbers changed"  # an added figure


def test_a_spelled_number_may_become_digits_but_not_change():
    english = "Counsel, seven days were allowed, the delay was ten-day, and twenty-one witnesses on three sheets. Which?"
    urdu = "وکیل صاحب، 7 دن دیے گئے، تاخیر 10 دن کی تھی، اور 3 شیٹس پر 21 گواہ۔ کون سا؟"
    assert translation_fault(english, urdu) is None
    assert translation_fault(english, urdu.replace("سات", "").replace("7 دن", "8 دن")) == "numbers changed"
    assert translation_fault(english, urdu + " 3") == "numbers changed"  # three spelled once, written twice
    assert translation_fault(english, urdu.replace("گواہ", "گواہ事实")) == "letters of another script"
    assert translation_fault(english, urdu.replace("گواہ", "witnesses")) is None  # an English term kept stays allowed


def test_a_changed_record_id_is_refused():
    english = "Counsel, your submission (A-1) and the concession C-1 stand against Q-2."
    urdu = "وکیل صاحب، آپ کی گذارش (A-1) اور اعتراف C-1 سوال Q-2 کے خلاف قائم ہیں۔"
    assert translation_fault(english, urdu) is None
    assert translation_fault(english, urdu.replace("(A-1)", "(الف-1)")) == "record ids changed"


# ---- D-407: the recap and the verdict in Urdu ---------------------------------------------------------------------------
def test_counsels_urdu_inside_english_is_masked_and_put_back_verbatim():
    quote = "گواہ نے چہرہ نہیں دیکھا، روشنی کم تھی۔"
    english = f"Hearing 2. Learned counsel had submitted: “{quote}” A-1 (identification): {quote[:10]} Counsel may continue."
    masked, spans = mask_urdu(english)
    assert not is_urdu(masked) and not re.search(r"[\u0600-\u06FF]", masked) and len(spans) == 2
    assert "“[QUOTE-1]”" in masked and unmask(masked, spans) == english

    class Echo(ScriptedClient):
        async def generate(self, system, payload, schema):
            assert not re.search(r"[\u0600-\u06FF]", payload["text"])  # counsel's words never reach the model
            return LLMResult(schema.model_validate({"text": "سماعت نمبر 2۔ فاضل وکیل نے کہا تھا: “[QUOTE-1]” A-1 (شناخت): [QUOTE-2] وکیل جاری رکھیں۔"}), "x", "x")

    urdu = asyncio.run(translate_reply(Echo(), "", english, ExecutionMonitor(Path("."), False)))
    assert urdu is not None and f"“{quote}”" in urdu and quote[:10] in urdu and "[QUOTE" not in urdu


def test_an_urdu_hearing_hears_its_verdict_in_urdu_and_an_english_one_is_untouched(tmp_path: Path):
    settings = Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path / "runtime", monitor_enabled=False)
    with TestClient(create_app(settings, llm_client=BilingualStub())) as client:
        english, urdu = _hearing(client, "en")["verdict"], _hearing(client, "ur")["verdict"]
    assert english["english"] is None and urdu["outcome"] == english["outcome"] and urdu["provision"] == english["provision"]
    shown = [urdu["order"], urdu["explanation"], urdu["review_status"], *[r["text"] for r in urdu["reasons"]], *urdu["feedback"]]
    assert all(is_urdu(piece) for piece in shown)
    kept = urdu["english"]  # the English it was decided and checked in, piece for piece
    assert kept["order"] == english["order"] and kept["explanation"] == english["explanation"]
    assert kept["review_status"] == english["review_status"] and len(kept["reasons"]) == len(urdu["reasons"])
    assert len(kept["feedback"]) == len(urdu["feedback"]) and not any(is_urdu(piece) for piece in kept["feedback"])
    assert [f["status"] for f in urdu["findings"]] == [f["status"] for f in english["findings"]]


def test_an_urdu_hearing_resumes_with_its_recap_in_urdu(tmp_path: Path):
    settings = Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path / "runtime", monitor_enabled=False)
    with TestClient(create_app(settings, llm_client=BilingualStub())) as client:
        recaps = {}
        for lang in ("en", "ur"):
            diary_id = client.post("/diaries", json={"case_id": "ahmed_appeal", "user_side": "appellant", "turn_seconds": 1800}).json()["diary_id"]
            for turn in SCRIPTS["ahmed_appeal"][:2]:
                assert client.post(f"/diaries/{diary_id}/turns", json={"text": turn[lang]}).status_code == 200
            assert client.post(f"/diaries/{diary_id}/adjourn", json={"note": "to 3 March"}).status_code == 200
            recaps[lang] = client.post(f"/diaries/{diary_id}/resume").json()["new_turns"][0]
    assert recaps["en"]["english"] is None and recaps["en"]["text"].startswith("Hearing 2.")
    urdu = recaps["ur"]
    assert urdu["kind"] == "recap" and is_urdu(urdu["text"]) and urdu["english"].startswith("Hearing 2.")
    last = SCRIPTS["ahmed_appeal"][1]["ur"]
    assert last[:60] in urdu["text"]  # counsel's own words, quoted verbatim, never re-translated
