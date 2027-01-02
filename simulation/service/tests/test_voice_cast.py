import io
import re
import threading
import time
import wave
from pathlib import Path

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
    assert speakable("on 14 January 2026") == "on 14 January 2026"   # a date is left to the voice


@pytest.mark.parametrize("printed,said", [
    ("Rs. 500,000 as compensation", "five lakh rupees as compensation"), ("PKR 900,000", "nine lakh rupees"), ("Rs. 1500", "one thousand five hundred rupees"),
    ("Rs. 12,50,00,000", "twelve crore fifty lakh rupees"),
    ("a conviction unsafe (Naveed Asghar and two others v. The State, PLD 2021 SC 600, decided 7 December 2020).",
     "a conviction unsafe, Naveed Asghar and two others versus The State, P L D twenty twenty-one, Supreme Court, six hundred, decided 7 December 2020."),
    ("Mst. Asia Bibi v. The State, PLD 2019 SC 64", "Musammat Asia Bibi versus The State, P L D twenty nineteen, Supreme Court, sixty-four"),
    ("2008 SCMR 1103", "two thousand eight S C M R eleven oh-three"), ("PW-1 and DW-1", "P W one and D W one"),
    ("under section 302(b) of the Pakistan Penal Code, 1860", "under section three-oh-two b of the Pakistan Penal Code, eighteen sixty"),
    ("section 265-H(1)", "section two sixty-five H, sub-section one"),
])
def test_cases_money_and_witnesses_are_said_as_a_pakistani_court_says_them(printed, said):
    from app.voice_cast import speakable

    assert speakable(printed, respell=False) == said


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


def test_without_a_gpu_only_the_case_a_player_opens_is_made_ahead(tmp_path, monkeypatch):
    """D-475: at start-up this laptop made every line of every case in three languages, for hours, with nobody playing."""
    import time

    from fastapi.testclient import TestClient

    made = []
    monkeypatch.setattr(LocalVoiceService, "_render_cast", lambda self, request, urdu: made.append(request.text) or b"RIFF")
    monkeypatch.setattr("app.speech_reader.SpeechReader.model", lambda self: None)
    settings = Settings(llm_mode="scripted", voice_enabled=True, voice_warm_on_start=True, trial_runtime_dir=tmp_path / "t", voice_cache_dir=tmp_path / "c", voice_live_url="")
    from app.main import create_app
    app = create_app(settings=settings)
    with TestClient(app) as client:
        time.sleep(.5)
        assert len(made) == 1                                               # the voice itself is loaded, and no case's lines
        store = app.state.trial_stores.of_case("iqbal_narcotics")
        assert client.get("/sessions/story", params={"case": "iqbal_narcotics"}, headers={"X-Court-Language": "en"}).status_code == 200
        for _ in range(100):
            time.sleep(.1)
            if len(made) > 40: break
        assert len(made) > 40 and made[2] in store.fixed_lines()[0][1]      # its own lines, in the order a hearing reaches them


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
    assert {part for part, _ in lines} <= set(CAST)      # since D-429 defence counsel has planned lines of its own, for the player who sits elsewhere
    assert all(text == text.strip() and "{" not in text for _, text in lines)   # rendered from records, as the client receives them


def _wav(samples, rate, channels=1):
    output = io.BytesIO()
    with wave.open(output, "wb") as wav:
        wav.setframerate(rate); wav.setsampwidth(2); wav.setnchannels(channels)
        wav.writeframes((np.asarray(samples) * 32767).astype("<i2").tobytes())
    return output.getvalue()


@pytest.mark.parametrize("rate", [8000, 16000, 24000, 44100, 48000])
def test_a_recording_reaches_the_recogniser_at_its_own_rate(rate):
    from app.voice import wav_samples

    tone = .5 * np.sin(np.arange(rate) * 2 * np.pi * 440 / rate)
    heard = wav_samples(_wav(np.repeat(tone, 2), rate, 2))      # stereo in, mono out
    assert abs(heard.size - 16000) <= 1
    assert np.argmax(np.abs(np.fft.rfft(heard, 16000))) == pytest.approx(440, abs=2)


def test_what_a_lower_rate_cannot_hold_is_taken_out_not_folded_back():
    from app.voice import wav_samples

    hiss = .5 * np.sin(np.arange(48000) * 2 * np.pi * 11000 / 48000)
    assert np.max(np.abs(wav_samples(_wav(hiss, 48000))[200:-200])) < .02
    with pytest.raises(ValueError):
        wav_samples(b"not a recording")


def test_a_blend_names_each_voice_and_its_share():
    from app.voice_cast import blend

    assert blend("hm_omega") == [("hm_omega", 1.0)]
    for casting in CAST.values():
        if casting["en"].speaker:
            assert sum(share for _, share in blend(casting["en"].speaker)) == pytest.approx(1.0)


@pytest.mark.skipif(not HAVE_CAST, reason="cast voices not downloaded (python setup_local_voice.py)")
def test_the_recogniser_hears_a_spoken_line():
    """D-429: with the installed libraries, not a stand-in: the call itself had stopped working."""
    service = LocalVoiceService(Settings(voice_enabled=True))
    try:
        service.reader.model()
    except Exception as exc:
        pytest.skip(f"speech model not downloaded: {type(exc).__name__}")
    spoken = service.synthesize(TtsRequest(characterId="judge_01", voice="cast", text="Call the next witness to the stand."))
    assert "witness" in service.transcribe(spoken).text.lower()


# --- the recorded lines and their direction (D-434) ---

def _pack(folder, part, *texts, seconds=.5, rate=48000):
    """A pack of one speaker's lines, each a tone as Ogg Opus, listed in a manifest."""
    import json

    import av

    from app.voice_pack import key_of

    (folder / "lines").mkdir(parents=True, exist_ok=True)
    tone, lines = (np.sin(np.linspace(0, 400 * seconds * 6.28, int(rate * seconds))) * 12000).astype(np.int16), {}
    for text in texts:
        key = key_of(part, text)
        with av.open(str(folder / "lines" / f"{key}.ogg"), "w", format="ogg") as container:
            stream = container.add_stream("libopus", rate=rate, layout="mono")
            frame = av.AudioFrame.from_ndarray(tone[None], format="s16", layout="mono")
            frame.rate = rate
            for packet in [*stream.encode(frame), *stream.encode(None)]:
                container.mux(packet)
        lines[key] = {"part": part, "text": text, "file": f"lines/{key}.ogg"}
    (folder / "manifest.json").write_text(json.dumps({"lines": lines}), encoding="utf-8")


def test_a_judgment_is_put_together_from_recordings_of_its_parts(tmp_path):
    from app.voice_pack import VoicePack, units

    said = "The defence established the following: She did not see his face. No parade was held. He is acquitted."
    assert units(said) == ["The defence established the following:", "She did not see his face.", "No parade was held.", "He is acquitted."]
    assert units("It was 8:20 p.m. on the record: nothing more.") == ["It was 8:20 p.m. on the record: nothing more."]
    _pack(tmp_path, "judge_01", "The defence established the following:", "She did not see his face. No parade was held.", "No parade was held.", "He is acquitted.")
    pack = VoicePack(tmp_path)
    assert [item["text"] for item in pack.find("judge_01", said)] == ["The defence established the following:", "She did not see his face. No parade was held.", "He is acquitted."]
    samples, rate = pack.samples("judge_01", said)
    assert rate == 48000 and samples.size / rate == pytest.approx(3 * .5 + .16 + .34, abs=.06)
    assert pack.find("judge_01", said + " He may go.") is None   # one part never recorded: the whole line is left to the live voice


def test_a_recorded_line_is_served_whole_and_any_other_is_left_to_the_voice_on_this_machine(tmp_path, monkeypatch):
    _pack(tmp_path / "pack", "judge_01", "Sustained. Counsel will move on.")
    service = LocalVoiceService(Settings(voice_enabled=True, voice_cache_dir=tmp_path / "cache", voice_pack_dir=tmp_path / "pack"))
    audio = service.recorded(TtsRequest(characterId="judge_01", voice="judge_01", text="Sustained.  Counsel will move on. "))
    with wave.open(io.BytesIO(audio)) as wav:
        assert (wav.getnchannels(), wav.getframerate()) == (1, 48000) and .5 <= wav.getnframes() / wav.getframerate() < 1.0   # the room's tail is kept
    for part, text in (("prosecutor_01", "Sustained. Counsel will move on."), ("judge_01", "Sustained. Counsel will sit down.")):
        assert service.recorded(TtsRequest(characterId=part, voice=part, text=text)) is None   # another speaker, or other words: never this recording
    made = []
    monkeypatch.setattr(service, "_render_cast", lambda request, urdu: made.append(request.text) or b"RIFF")
    service.warm([("judge_01", "Sustained. Counsel will move on."), ("judge_01", "Call the next witness.")])
    assert made[1:] == ["Call the next witness."]   # nothing is made for a line already recorded


def test_every_fixed_line_has_a_direction_and_counsel_have_two_voices(tmp_path):
    from app import delivery
    from app.main import create_app

    store = create_app(Settings(llm_mode="scripted", voice_enabled=False, trial_runtime_dir=tmp_path)).state.trial_store
    lines = store.directed_lines()
    assert [(line.part, line.text) for line in lines] == store.fixed_lines()
    for line in lines:
        assert line.part in delivery.MANNER and line.moment in delivery.MOMENT, line
        assert len(line.note.split()) <= 18, line.note   # a voice follows a short note; a long one is averaged away
        spoken = delivery.phrased(line.text, line.moment)
        assert re.findall(r"\w+", spoken) == re.findall(r"\w+", line.text)   # only a pause may be written in, never a word
    assert delivery.phrased("You did not see that man's face, did you?", "strike") == "You did not see that man's face... did you?"
    assert delivery.phrased("No. I never heard Ahmed threaten him myself. He owed money.", "costly") == "No... I never heard Ahmed threaten him myself. He owed money."
    said = {(line.part, line.moment) for line in lines}
    assert {("prosecutor_01", "chief"), ("prosecutor_01", "cross"), ("defence_01", "chief"), ("defence_01", "strike")} <= said
    moment = {line.text: line.moment for line in lines}
    assert moment["I did not see his face. His head was down and the shawl was pulled up near his chin."] == "costly"
    assert moment["You are lying to this Court to please your husband's family, aren't you?"] == "attack"


def test_a_line_nobody_recorded_is_said_by_the_live_voice_and_falls_back_when_it_cannot(tmp_path, monkeypatch):
    service = LocalVoiceService(Settings(voice_enabled=True, voice_cache_dir=tmp_path, voice_pack_dir=tmp_path / "none"))
    assert not service.live.ready("judge_01")   # no voice pack, so no voice to speak in
    said = []
    monkeypatch.setattr(service.live, "ready", lambda part: part == "judge_01")
    monkeypatch.setattr(service.live, "say", lambda part, text, ahead: said.append(text) or (np.full(4410, .2, np.float32), 44100))
    monkeypatch.setattr(service, "_render_kokoro", lambda request, casting: b"kokoro")
    audio = service._render_cast(TtsRequest(characterId="judge_01", voice="judge_01", text="Pay Rs. 500,000 under section 302(b)."), False)
    assert audio[:4] == b"RIFF" and said == ["पे फ़ाइव लाख रूपीज़ अंडर सेक्शन थ्री-ओ-टू बी."]   # English too: Latin letters lose the accent (accent.py)
    assert service._render_cast(TtsRequest(characterId="witness_01", voice="witness_01", text="Yes."), False) == b"kokoro"

    def refuse(part, text, ahead):
        raise ValueError("the live voice did not say the line")
    monkeypatch.setattr(service.live, "say", refuse)
    assert service._render_cast(TtsRequest(characterId="judge_01", voice="judge_01", text="Yes."), False) == b"kokoro"


def test_a_reading_of_an_unlikely_length_is_not_taken():
    from app.live_voice import FRAMES, plausible

    line = "Counsel, that question has been asked and answered. Move on."
    assert plausible(line, int(3.6 * FRAMES))
    assert not plausible(line, int(.8 * FRAMES)) and not plausible(line, 20 * FRAMES)   # words dropped; a loop
    assert plausible("No.", FRAMES)


def test_a_line_made_ahead_gives_way_to_one_somebody_is_waiting_for(monkeypatch):
    from app.live_voice import FRAMES, LiveVoice

    live, order, begun = LiveVoice(Path("none"), "", {"judge_01": [0.0] * 128}), [], threading.Event()
    monkeypatch.setattr(live, "warm", lambda: None)
    monkeypatch.setattr(live, "_sound", lambda codes, voice: np.zeros(1, np.float32))

    def codes(text, seed):
        order.append(text)
        begun.set()
        time.sleep(.15)
        return [0] * int(FRAMES * 1.2)
    monkeypatch.setattr(live, "_codes", codes)
    ahead = threading.Thread(target=lambda: [live.say("judge_01", f"Ahead {n}.", ahead=True) for n in range(4)])
    ahead.start()
    begun.wait(2)
    asked = [threading.Thread(target=live.say, args=("judge_01", f"Asked {n}.")) for n in range(2)]
    for thread in asked:
        thread.start()
    for thread in [*asked, ahead]:
        thread.join(5)
    assert order[0] == "Ahead 0." and set(order[1:3]) == {"Asked 0.", "Asked 1."} and len(order) == 6


def test_a_gpu_makes_the_live_voice_and_this_machine_takes_over_when_it_does_not_answer(monkeypatch):
    import httpx

    from app.live_voice import FIRST_CODE, FRAMES, LiveVoice

    live, asked, warmed = LiveVoice(Path("none"), "", {"judge_01": [0.0] * 128}, far="http://gpu/", token="key"), [], []
    live._decoder, live._url = object(), "http://here"
    monkeypatch.setattr(live, "_sound", lambda codes, voice: np.zeros(len(codes), np.float32))
    plain = live.warm
    monkeypatch.setattr(live, "warm", lambda here=False: warmed.append(here) or plain(here))
    down = False

    def post(url, json, headers, timeout):
        asked.append((url, headers.get("Authorization")))
        if down and url.startswith("http://gpu"):
            raise httpx.ConnectError("away")
        return httpx.Response(200, json={"tokens": [FIRST_CODE] * int(FRAMES * 1.2)}, request=httpx.Request("POST", url))
    monkeypatch.setattr("app.live_voice.httpx.post", post)
    assert live.on_gpu and live.say("judge_01", "Yes.")[0].size == 30
    assert asked == [("http://gpu/completion", "Bearer key")] and warmed == [False]   # no model is started here
    down = True
    assert live.say("judge_01", "Yes.")[0].size == 30
    assert asked[1:] == [("http://gpu/completion", "Bearer key"), ("http://here/completion", None)] and True in warmed
    live.say("judge_01", "Yes.")
    assert asked[-1] == ("http://here/completion", None) and len(asked) == 4 and not live.on_gpu   # left alone for a while


def test_the_live_voices_model_stops_with_the_service(tmp_path, monkeypatch):
    """A service stopped by a signal never reaches Python's exit hooks: three stops left three models of a gigabyte running."""
    from fastapi.testclient import TestClient

    from app.live_voice import LiveVoice
    from app.main import create_app

    class Running:
        ended = False

        def poll(self):
            return 0 if self.ended else None

        def terminate(self):
            self.ended = True

    model, lives, made = Running(), [], LiveVoice.__init__
    monkeypatch.setattr(LiveVoice, "__init__", lambda self, *given, **named: (made(self, *given, **named), lives.append(self))[0])
    with TestClient(create_app(settings=Settings(llm_mode="scripted", voice_enabled=True, voice_warm_on_start=False, trial_runtime_dir=tmp_path))):
        lives[0]._process = model
        assert not model.ended
    assert model.ended
    lives[0]._decoder = object()   # as though the warm-up were still at work when the service stopped
    monkeypatch.setattr("app.live_voice.subprocess.Popen", lambda *given, **named: pytest.fail("a model was started after the service stopped"))
    with pytest.raises(RuntimeError):
        lives[0].warm()


def test_in_a_recorded_line_a_silence_too_long_for_its_moment_is_shortened_and_nothing_else_is():
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools" / "voices"))
    from build_pack import tighten

    rate = 48000
    word = np.sin(np.arange(rate) * 2 * np.pi * 200 / rate).astype(np.float32) * .5
    still = lambda seconds: np.zeros(int(rate * seconds), np.float32)
    line = np.concatenate([still(.1), word, still(1.4), word, still(.3), word, still(.2)])
    out = tighten(line, rate, .35)
    assert abs((line.size - out.size) / rate - .90) < .05                                       # 1.4 s becomes about half a second
    assert abs(float((out ** 2).sum()) / float((line ** 2).sum()) - 1) < .001                  # every word is whole
    assert np.array_equal(out[: int(rate * 1.1)], line[: int(rate * 1.1)]) and np.array_equal(out[-rate:], line[-rate:])
    assert np.array_equal(tighten(line, rate, 1.5), line)


def test_an_owners_s_is_said_by_the_sound_before_it():
    """"The State's evidence" was heard as "the status evidence": the letter before the s is an e, the sound is a t."""
    from app.accent import word

    assert word("State's") == "स्टेट्स" and word("court's") == "कोर्ट्स"
    assert word("lord's").endswith("ज़")
