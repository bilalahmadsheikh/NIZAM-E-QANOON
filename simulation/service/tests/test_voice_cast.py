import io
import wave

import numpy as np
import pytest

from app.config import Settings
from app.voice import LocalVoiceService, TtsRequest
from app.voice_cast import CAST, URDU_FEMALE, URDU_MALE, add_room, casting_for, is_urdu, shift_pitch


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
HAVE_CAST = all((VOICE_DIR / f"{model}.onnx").is_file() for model in ("en_US-l2arctic-medium", URDU_MALE, URDU_FEMALE))


@pytest.mark.skipif(not HAVE_CAST, reason="cast voices not downloaded (python setup_local_voice.py)")
@pytest.mark.parametrize("part", sorted(CAST))
@pytest.mark.parametrize("text", ["My Lord, the witness may step down.", "گواہ کٹہرے سے اتر سکتی ہے۔"])
def test_each_part_speaks_both_languages(part, text):
    service = LocalVoiceService(Settings(voice_enabled=True))
    audio = service.synthesize(TtsRequest(characterId=part, voice=part, text=text), urdu=is_urdu(text))
    with wave.open(io.BytesIO(audio)) as wav:
        assert (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) == (1, 2, 22050)
        seconds = wav.getnframes() / wav.getframerate()
    assert 1.0 < seconds < 12.0
