import io
import wave

import numpy as np
import pytest

from app.config import Settings
from app.voice import LocalVoiceService, TtsRequest
from app.voice_cast import CAST, URDU_FEMALE, URDU_MALE, add_room, casting_for, is_urdu, shift_pitch


def test_section_numbers_and_years_are_said_as_counsel_say_them():
    from app.voice_cast import speakable

    assert speakable("framed under section 265-D of the Code of Criminal Procedure, 1898.") == \
        "framed under section two sixty-five D of the Code of Criminal Procedure, eighteen ninety-eight."
    assert speakable("s.302 PPC and Arts. 133 to 138") == "section three-oh-two PPC and Articles one thirty-three to one thirty-eight"
    assert speakable("section 100 and 105, Art. 71") == "section one hundred and one-oh-five, Article 71"
    assert speakable("Rs. 1500 on 14 January 2026") == "Rs. 1500 on 14 January 2026"   # an amount and a date are left to the voice


def test_every_part_has_its_own_voice_in_each_language():
    for language in ("en", "ur"):
        voices = [(parts[language].model, parts[language].speaker, parts[language].semitones, parts[language].length_scale) for parts in CAST.values()]
        assert len(set(voices)) == len(voices), f"two parts share one {language} voice"
    assert {casting_for(part, True).model for part in CAST} <= {URDU_MALE, URDU_FEMALE}


def test_urdu_is_known_by_its_script_as_well_as_by_the_language_flag():
    assert is_urdu("میں نے اس کا چہرہ نہیں دیکھا۔")
    assert is_urdu("Objection", "ur-PK")
    assert not is_urdu("Objection, my Lord. The question is leading.")
    assert not is_urdu("Section 302 PPC، my Lord")  # one Urdu comma does not make a line Urdu
    assert not is_urdu("12345")


def test_a_pitch_shift_changes_length_by_the_ratio_and_nothing_else():
    tone = np.sin(np.arange(22050) * 2 * np.pi * 200 / 22050).astype(np.float32)
    assert shift_pitch(tone, 0.0) is tone
    lower = shift_pitch(tone, -2.0)
    assert abs(lower.size - tone.size * 2 ** (2 / 12)) <= 2  # resampled; the caller lengthens synthesis to match
    assert np.max(np.abs(lower)) <= 1.0


def test_the_room_keeps_the_tail_and_never_raises_the_peak():
    rng = np.random.default_rng(1)
    dry = (rng.standard_normal(8000) * .3).astype(np.float32)
    wet = add_room(dry, 22050)
    assert wet.size > dry.size  # the decay is kept, no word cut short
    assert np.max(np.abs(wet)) == pytest.approx(np.max(np.abs(dry)), rel=1e-5)
    assert np.array_equal(add_room(dry, 22050), wet)  # the same every time


VOICE_DIR = Settings().voice_dir
HAVE_CAST = all((VOICE_DIR / name).is_file() for name in ("kokoro-v1.0.onnx", "voices-v1.0.bin", f"{URDU_MALE}.onnx", f"{URDU_FEMALE}.onnx"))


@pytest.mark.skipif(not HAVE_CAST, reason="cast voices not downloaded (python setup_local_voice.py)")
@pytest.mark.parametrize("part", sorted(CAST))
@pytest.mark.parametrize("text", ["My Lord, the witness may step down.", "گواہ کٹہرے سے اتر سکتی ہے۔"])
def test_each_part_speaks_both_languages(part, text):
    service = LocalVoiceService(Settings(voice_enabled=True))
    audio = service.synthesize(TtsRequest(characterId=part, voice=part, text=text), urdu=is_urdu(text))
    with wave.open(io.BytesIO(audio)) as wav:
        # Kokoro speaks English at 24 kHz, Piper's Urdu voices at 22.05 kHz; the Unity client reads either
        assert (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) == (1, 2, 22050 if is_urdu(text) else 24000)
        seconds = wav.getnframes() / wav.getframerate()
    assert 1.0 < seconds < 12.0


def test_a_fixed_line_is_made_once_and_the_players_words_are_never_kept(tmp_path, monkeypatch):
    service = LocalVoiceService(Settings(voice_enabled=True, voice_cache_dir=tmp_path))
    service.keep([("narrator_01", "Lahore. A winter evening."), ("judge_01", "Call Sana Tariq to the witness stand.")])
    made = []
    monkeypatch.setattr(service, "_render_cast", lambda request, urdu: made.append(request.text) or f"RIFF{request.text}".encode())
    line = TtsRequest(characterId="narrator_01", voice="narrator_01", text="Lahore. A winter evening.")
    assert service.synthesize(line) == service.synthesize(line) == b"RIFFLahore. A winter evening."
    assert made == ["Lahore. A winter evening."]                      # the second time came from disk
    assert len(list(tmp_path.glob("*.wav"))) == 1 and not list(tmp_path.glob("*.part"))
    service.synthesize(TtsRequest(characterId="narrator_01", voice="narrator_01", text="Lahore. A winter evening."), urdu=True)
    assert len(made) == 2                                              # another language is another recording

    for part in ("defence_01", "judge_01", "prosecutor_01", "witness_01"):
        service.synthesize(TtsRequest(characterId=part, voice=part, text="My Lord, I object."))
        service.synthesize(TtsRequest(characterId=part, voice=part, text="My Lord, I object."))
    assert len(made) == 10 and len(list(tmp_path.glob("*.wav"))) == 2  # made fresh each time, nothing written
    # a part that speaks fixed lines keeps only those: the judge's ruling on the player's question is never stored
    service.synthesize(TtsRequest(characterId="judge_01", voice="judge_01", text="Call Sana Tariq to the witness stand."))
    service.synthesize(TtsRequest(characterId="judge_01", voice="judge_01", text="Overruled. The witness may answer."))
    assert len(list(tmp_path.glob("*.wav"))) == 3


def test_warming_makes_every_sentence_of_the_fixed_lines_once_in_hearing_order(tmp_path, monkeypatch):
    service = LocalVoiceService(Settings(voice_enabled=True, voice_cache_dir=tmp_path))
    lines = [("narrator_01", "Lahore, a winter evening. A man is found dead in his office."), ("clerk_01", "Court! All rise.")]
    service.keep(lines)
    made = []
    monkeypatch.setattr(service, "_render_cast", lambda request, urdu: made.append((request.characterId, request.text)) or b"RIFF")
    assert service.warm(lines) == {"pieces": 3, "made": 3}
    assert made[1:] == [("narrator_01", "Lahore, a winter evening."), ("narrator_01", "A man is found dead in his office."), ("clerk_01", "Court! All rise.")]
    assert service.warm(lines) == {"pieces": 3, "made": 0}   # a second start finds them kept


def test_a_piece_asked_for_while_it_is_being_made_is_made_once(tmp_path, monkeypatch):
    import threading
    import time

    service = LocalVoiceService(Settings(voice_enabled=True, voice_cache_dir=tmp_path))
    service.keep([("clerk_01", "Court! All rise.")])
    made = []
    monkeypatch.setattr(service, "_render_cast", lambda request, urdu: (made.append(request.text), time.sleep(.3))[0] or b"RIFF")
    request = TtsRequest(characterId="clerk_01", voice="clerk_01", text="Court! All rise.")
    results = []
    threads = [threading.Thread(target=lambda: results.append(service.synthesize(request))) for _ in range(3)]
    for thread in threads: thread.start()
    for thread in threads: thread.join()
    assert made == ["Court! All rise."] and results == [b"RIFF"] * 3


def test_the_server_splits_a_line_exactly_as_the_courtroom_does():
    import json
    from pathlib import Path

    from app import speech_chunks

    fixture = json.loads((Path(__file__).parent / "fixtures" / "speech_chunks.json").read_text(encoding="utf-8"))
    for case in fixture["cases"]:   # unity/Assets/Tests/EditMode/SpeechChunksTests.cs holds the client to the same pieces
        assert speech_chunks.split(case["text"]) == case["pieces"], case["text"]


def test_every_fixed_line_of_the_trial_is_said_by_a_cast_part_and_none_is_the_players(tmp_path):
    from app.main import create_app
    from app.voice_cast import CAST

    app = create_app(Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path))
    lines = app.state.trial_store.fixed_lines()
    story = app.state.trial_store.story
    assert lines[0] == ("narrator_01", story.beats[0].text) and ("judge_01", story.charge) in lines
    assert {part for part, _ in lines} <= set(CAST) - {"defence_01"}
    assert all(text == text.strip() and "{" not in text for _, text in lines)   # rendered from records, as the client receives them
