from __future__ import annotations

import io
import os
import subprocess
import tempfile
import threading
import wave
from dataclasses import dataclass, field
from pathlib import Path

import httpx
from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response
from pydantic import BaseModel, Field

from .config import Settings
from .monitoring import ExecutionMonitor
from .speech_reader import SpeechReader, SpeechResult, sounds_empty, spoken_call
from . import speech_chunks
from .accent import in_devanagari
from .court_language import CourtLanguage
from .live_voice import LiveVoice
from .voice_pack import VoicePack
from .urdu_numbers import spell_out_numbers
from .voice_cast import KOKORO, URDU_FEMALE, URDU_MALE, add_room, blend, casting_for, is_urdu, shift_pitch, speakable


class TtsRequest(BaseModel):
    characterId: str = Field(min_length=1, max_length=64)
    text: str = Field(min_length=1, max_length=6000)
    voice: str = Field(min_length=1, max_length=128)
    language: str = Field(default="en-PK", max_length=32)
    whole: bool = False   # the whole line, if it was recorded; otherwise nothing, and the client asks by sentence (D-434)


def to_wav(audio, rate: int) -> bytes:
    """Mono float samples as a 16-bit WAV."""
    import numpy as np

    output = io.BytesIO()
    with wave.open(output, "wb") as wav:
        wav.setframerate(rate)
        wav.setsampwidth(2)
        wav.setnchannels(1)
        wav.writeframes((np.clip(audio, -1.0, 1.0) * 32767.0).astype("<i2").tobytes())
    return output.getvalue()


def wav_samples(audio: bytes, rate: int = 16000):
    """A PCM WAV as mono float samples at the recogniser's rate. Read here rather than by faster-whisper, whose own reader
    stopped working when PyAV changed its interface (D-429: every recording failed with a TypeError)."""
    import numpy as np

    try:
        with wave.open(io.BytesIO(audio)) as wav:
            channels, width, source = wav.getnchannels(), wav.getsampwidth(), wav.getframerate()
            frames = wav.readframes(wav.getnframes())
    except (wave.Error, EOFError) as exc:
        raise ValueError("not a WAV recording") from exc
    if width != 2:
        raise ValueError("expected 16-bit PCM")
    samples = np.frombuffer(frames, dtype="<i2").astype(np.float32) / 32768.0
    if channels > 1:
        samples = samples[: samples.size // channels * channels].reshape(-1, channels).mean(axis=1)
    if source != rate and samples.size:
        if source > rate:   # take out what the lower rate cannot hold, so it does not fold back as noise
            size = 1 << (samples.size - 1).bit_length()
            spectrum = np.fft.rfft(samples, size)
            spectrum[int(size * (rate / 2) / source):] = 0
            samples = np.fft.irfft(spectrum, size)[: samples.size]
        wanted = int(samples.size * rate / source)
        samples = np.interp(np.arange(wanted) * source / rate, np.arange(samples.size), samples).astype(np.float32)
    return samples


@dataclass
class LocalVoiceService:
    settings: Settings
    tongue: CourtLanguage | None = None   # how the court's Roman Urdu captions are said (D-435)
    _piper: dict[str, object] = field(default_factory=dict)
    _kokoro: object | None = None
    _lock: threading.Lock = field(default_factory=threading.Lock)
    _kokoro_lock: threading.Lock = field(default_factory=threading.Lock)   # one line at a time has the whole CPU
    _fixed: frozenset[tuple[str, str]] = frozenset()                       # (part, piece) the case file fixes (D-415)
    _making: dict[str, threading.Event] = field(default_factory=dict)       # pieces being made now, by cache key
    _making_lock: threading.Lock = field(default_factory=threading.Lock)
    _warming: int = 0                                                      # the thread that warms, while it does

    def __post_init__(self) -> None:
        self.reader = SpeechReader(self.settings)
        self.pack = VoicePack(self.settings.voice_pack_dir)
        speakers = {part: voice["speaker"] for part, voice in self.pack.manifest.get("voices", {}).items() if voice.get("speaker")}
        self.live = LiveVoice(self.settings.voice_dir / "mio", self.settings.voice_live_server, speakers,
                              far=self.settings.voice_live_url, token=self.settings.voice_stt_token)

    @property
    def default_voice_path(self) -> Path:
        return self.settings.voice_dir / "en_US-lessac-medium.onnx"

    def ready(self) -> dict[str, object]:
        return {
            "enabled": self.settings.voice_enabled,
            "stt_model": self.settings.voice_stt_model,
            "stt_model_loaded": self.reader.loaded,
            "stt_language": self.settings.voice_stt_language,
            "stt_gpu_configured": bool(self.settings.voice_stt_url),
            "tts_default_voice_present": self.default_voice_path.is_file(),
            "tts_english_cast_present": all((self.settings.voice_dir / name).is_file() for name in (f"{KOKORO}.onnx", "voices-v1.0.bin")),
            "voice_dir": str(self.settings.voice_dir),
            "recorded_lines": len(self.pack),
            "live_voice": self.live.ready("judge_01"),
            "live_voice_gpu": self.live.on_gpu,
            "urdu_tts_configured": bool(self.settings.elevenlabs_api_key),
            "urdu_tts_offline": all((self.settings.voice_dir / f"{model}.onnx").is_file() for model in (URDU_MALE, URDU_FEMALE)),
        }

    def keep(self, lines: list[tuple[str, str]]) -> None:
        """The lines the case file fixes, each with its part (D-415). Their sentences, split as the client splits them,
        are the only audio ever kept; a line the player or a model writes is made fresh and never stored (docs/11)."""
        self._fixed = frozenset((part, piece) for part, text in lines for piece in speech_chunks.split(text))

    def warm(self, lines: list[tuple[str, str]] = (), far_only: bool = False) -> dict[str, int]:
        """Loads the English voice, then makes every sentence of the fixed lines not yet kept, in the order a hearing
        reaches them, so the court never waits for one (D-415). A missing voice is left for the first request to report.
        `far_only`: stop once no GPU session is speaking; this machine is not kept busy with cases nobody has opened (D-475)."""
        counts = {"pieces": 0, "made": 0}
        self._warming = threading.get_ident()   # what this thread makes gives way to a line somebody is waiting for
        try:   # the recogniser first: loading it costs several seconds, and the first thing counsel says should not wait (D-431)
            self.reader.model()
        except Exception:  # noqa: BLE001 - not installed or not downloaded: the first recording reports it
            pass
        try:
            self._render_cast(TtsRequest(characterId="judge_01", voice="cast", text="Tashreef rakhiye." if self.tongue else "The court is in session."), False)
            for part, text in lines:
                if self.pack.has(part, text):
                    continue   # recorded: nothing to make (D-434)
                for piece in speech_chunks.split(text):
                    if far_only and not self.live.on_gpu:
                        return counts
                    counts["pieces"] += 1
                    counts["made"] += self._kept(TtsRequest(characterId=part, voice="cast", text=piece), False)[1]
        except FileNotFoundError:
            pass
        finally:
            self._warming = 0
        return counts

    def transcribe(self, audio: bytes, language: str | None = None, partial: bool = False) -> SpeechResult:
        if not audio:
            raise ValueError("empty audio")
        return self.reader.read(audio, wav_samples(audio), language or self.settings.voice_stt_language, partial)

    def recorded(self, request: TtsRequest) -> bytes | None:
        """The line's recording from the pack, with the part's share of the room, or None (D-434)."""
        found = self.pack.samples(request.characterId, request.text)
        if found is None:
            return None
        samples, rate = found
        return to_wav(add_room(samples, rate, casting_for(request.characterId, False).room), rate)

    def synthesize(self, request: TtsRequest, urdu: bool = False) -> bytes:
        # A request naming an installed voice file gets that voice as it is; otherwise the part's casting (D-411).
        if self._voice_file(request.voice) is not None:
            voice = self._get_piper(request.voice)
            chunks = list(voice.synthesize(request.text))
            if not chunks:
                raise ValueError("no speech audio generated")
            output = io.BytesIO()
            with wave.open(output, "wb") as wav:
                first = chunks[0]
                wav.setframerate(first.sample_rate)
                wav.setsampwidth(first.sample_width)
                wav.setnchannels(first.sample_channels)
                for chunk in chunks:
                    wav.writeframes(chunk.audio_int16_bytes)
            return output.getvalue()
        return self._synthesize_cast(request, urdu)

    def _synthesize_cast(self, request: TtsRequest, urdu: bool) -> bytes:
        """A sentence of a line the case file fixes is made once and kept (D-415); every other line is made fresh and
        never stored."""
        if (request.characterId, request.text) not in self._fixed:
            return self._render_cast(request, urdu)
        return self._kept(request, urdu)[0]

    def _kept(self, request: TtsRequest, urdu: bool) -> tuple[bytes, int]:
        """The kept audio of one fixed piece, made now if it is not on disk; (audio, 1 if made here). A piece asked for
        while another thread makes it waits for that one rather than making it twice."""
        import dataclasses
        import hashlib
        import json

        # the key is everything that shapes the sound: the casting (model, speaker, pace, pitch, room), the language, and
        # the words as said, so a change to how a number or a name is read makes that line again
        roman = self._roman(request.text, urdu)
        casting = casting_for(request.characterId, urdu or roman)
        said = self.tongue.spoken(request.text) if roman else spell_out_numbers(request.text) if urdu else speakable(request.text)
        key = hashlib.sha256(json.dumps([dataclasses.asdict(casting), urdu, said] + (["live"] if self.live.ready(request.characterId) else []), sort_keys=True).encode("utf-8")).hexdigest()
        path = self.settings.voice_cache_dir / f"{key}.wav"
        while True:
            if path.is_file():
                return path.read_bytes(), 0
            with self._making_lock:
                making = self._making.get(key)
                if making is None:
                    making = self._making[key] = threading.Event()
                    break
            making.wait(timeout=120)   # made by another thread; if that failed, the file is absent and this one makes it
        try:
            audio = self._render_cast(request, urdu)
            path.parent.mkdir(parents=True, exist_ok=True)
            partial = path.with_suffix(f".{os.getpid()}.{threading.get_ident()}.part")
            partial.write_bytes(audio)
            os.replace(partial, path)   # a reader never sees half a file
            return audio, 1
        finally:
            with self._making_lock:
                self._making.pop(key, None)
            making.set()

    def _render_cast(self, request: TtsRequest, urdu: bool) -> bytes:
        import numpy as np
        from piper import SynthesisConfig

        roman = self._roman(request.text, urdu)
        casting = casting_for(request.characterId, urdu or roman)
        if self.live.ready(request.characterId):   # the voice the part's recorded lines have (D-434)
            try:   # Roman Urdu and English are both given to it in Devanagari: in Latin letters it loses the accent (accent.py)
                said = self.tongue.spoken(request.text) if roman else spell_out_numbers(request.text) if urdu else in_devanagari(speakable(request.text, respell=False))
                samples, rate = self.live.say(request.characterId, said, ahead=threading.get_ident() == self._warming)
                return to_wav(add_room(samples, rate, casting.room), rate)
            except (ValueError, RuntimeError, OSError, httpx.HTTPError):
                pass   # it did not start, or did not say the line: the voices that need less
        if casting.model == KOKORO:
            return self._render_kokoro(request, casting)
        if roman:   # the older Urdu voices read only Urdu script
            request, urdu = request.model_copy(update={"text": self.tongue.in_script(request.text)}), True
        if urdu and self._voice_file(casting.model) is None:
            raise FileNotFoundError(f"Urdu voice model is missing: {casting.model}")  # never read Urdu with an English voice
        voice = self._get_piper(casting.model)
        speaker = (voice.config.speaker_id_map or {}).get(casting.speaker) if casting.speaker else None
        ratio = 2.0 ** (casting.semitones / 12.0)
        config = SynthesisConfig(speaker_id=speaker, length_scale=casting.length_scale * ratio, noise_scale=casting.noise_scale, noise_w_scale=casting.noise_w)
        text = spell_out_numbers(request.text) if urdu else speakable(request.text)
        chunks = list(voice.synthesize(text, syn_config=config))
        if not chunks:
            raise ValueError("no speech audio generated")
        rate = chunks[0].sample_rate
        audio = add_room(shift_pitch(np.concatenate([chunk.audio_float_array for chunk in chunks]), casting.semitones), rate, casting.room)
        return to_wav(audio, rate)

    def _roman(self, text: str, urdu: bool) -> bool:
        """Whether the line is one of the court's Roman Urdu captions."""
        return not urdu and self.tongue is not None and self.tongue.is_spoken_urdu(text)

    def _render_kokoro(self, request: TtsRequest, casting) -> bytes:
        """An English line in the part's Kokoro voice (D-415): paced by the casting, shifted only where it asks, with
        the room mixed in as for every other voice."""
        import numpy as np

        kokoro = self._get_kokoro()
        ratio = 2.0 ** (casting.semitones / 12.0)
        voices = blend(casting.speaker)
        voice = voices[0][0] if len(voices) == 1 else sum(kokoro.get_voice_style(name) * share for name, share in voices)
        language = "en-gb" if casting.speaker.startswith("b") else "en-us"   # Kokoro's British voices read British
        with self._kokoro_lock:
            samples, rate = kokoro.create(speakable(request.text), voice=voice, speed=1.0 / (casting.length_scale * ratio), lang=language)
        if samples is None or len(samples) == 0:
            raise ValueError("no speech audio generated")
        audio = add_room(shift_pitch(np.asarray(samples, dtype=np.float32), casting.semitones), rate, casting.room)
        return to_wav(audio, rate)

    def _get_kokoro(self):
        with self._lock:
            if self._kokoro is None:
                model, voices = self.settings.voice_dir / f"{KOKORO}.onnx", self.settings.voice_dir / "voices-v1.0.bin"
                if not (model.is_file() and voices.is_file()):
                    raise FileNotFoundError(f"English cast voice is missing: {model.name} and {voices.name} (python setup_local_voice.py)")
                from kokoro_onnx import Kokoro

                self._kokoro = Kokoro(str(model), str(voices))
            return self._kokoro

    def _voice_file(self, name: str) -> Path | None:
        path = self.settings.voice_dir / (name if name.endswith(".onnx") else f"{name}.onnx")
        return path if path.is_file() else None

    async def synthesize_elevenlabs(self, request: TtsRequest) -> tuple[bytes, int]:
        """ElevenLabs TTS for Urdu. Returns (wav bytes, characters sent) so the caller can log usage against the
        account's quota. Raises FileNotFoundError if no key is configured (mirrors the missing-Piper-voice case)."""
        if not self.settings.elevenlabs_api_key:
            raise FileNotFoundError("NQ_ELEVENLABS_API_KEY is not configured")
        text = spell_out_numbers(request.text)
        async with httpx.AsyncClient(timeout=self.settings.elevenlabs_timeout_seconds) as client:
            response = await client.post(
                f"https://api.elevenlabs.io/v1/text-to-speech/{self.settings.elevenlabs_voice_id}",
                headers={"xi-api-key": self.settings.elevenlabs_api_key},
                json={
                    "text": text,
                    "model_id": self.settings.elevenlabs_model_id,
                    "voice_settings": {"stability": 0.5, "similarity_boost": 0.75},
                },
            )
        if response.status_code != 200:
            raise RuntimeError(f"ElevenLabs request failed ({response.status_code}): {response.text[:300]}")
        return await run_in_threadpool(self._mp3_to_wav, response.content), len(text)

    @staticmethod
    def _mp3_to_wav(mp3_bytes: bytes) -> bytes:
        """Unity's TTS client always requests AudioType.WAV, so every engine's output is converted to WAV here."""
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as mp3_file:
            mp3_file.write(mp3_bytes)
            mp3_path = Path(mp3_file.name)
        wav_path = mp3_path.with_suffix(".wav")
        try:
            result = subprocess.run(
                ["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", str(mp3_path), "-ar", "22050", "-ac", "1", str(wav_path)],
                capture_output=True, timeout=30,
            )
            if result.returncode != 0:
                raise RuntimeError(f"ffmpeg could not convert the ElevenLabs reply to WAV: {result.stderr.decode(errors='replace')[-300:]}")
            return wav_path.read_bytes()
        finally:
            mp3_path.unlink(missing_ok=True)
            wav_path.unlink(missing_ok=True)

    def _get_piper(self, requested_voice: str):
        with self._lock:
            voice_name = requested_voice if requested_voice.endswith(".onnx") else f"{requested_voice}.onnx"
            path = self.settings.voice_dir / voice_name
            if not path.is_file():
                path = self.default_voice_path
            if not path.is_file():
                raise FileNotFoundError(f"Piper voice model is missing: {path}")
            key = str(path)
            if key not in self._piper:
                from piper import PiperVoice

                self._piper[key] = PiperVoice.load(str(path))
            return self._piper[key]


def create_voice_router(service: LocalVoiceService, monitor: ExecutionMonitor) -> APIRouter:
    router = APIRouter(prefix="/voice", tags=["voice"])

    @router.get("/ready")
    async def ready() -> dict[str, object]:
        state = service.ready()
        monitor.record("voice.readiness.checked", **state)
        return state

    @router.post("/stt")
    async def stt(request: Request, language: str = Query(default="", pattern="^(auto|en|ur|)$"), partial: bool = False, judge: bool = False, ground: bool = False) -> dict[str, object]:
        """The words of a recording, the language heard, and the objection or ruling it calls out, if it is one (D-431).
        `partial` is a recording still being made: quick, dropped when the recogniser is busy, and never an error."""
        if not service.settings.voice_enabled:
            monitor.record("voice.listen.rejected", reason="voice_disabled")
            raise HTTPException(503, "Local voice is disabled")
        if request.headers.get("content-type", "").split(";", 1)[0] != "audio/wav":
            monitor.record("voice.listen.rejected", reason="invalid_content_type", content_type=request.headers.get("content-type"))
            raise HTTPException(415, "Expected audio/wav")
        audio = await request.body()
        if len(audio) > service.settings.voice_max_audio_bytes:
            monitor.record("voice.listen.rejected", reason="audio_too_large", audio_bytes=len(audio))
            raise HTTPException(413, "Audio exceeds local voice limit")
        model_was_loaded = service.reader.loaded
        monitor.record("voice.listen.started", audio_bytes=len(audio), partial=partial, language=language or service.settings.voice_stt_language, model=service.settings.voice_stt_model, model_preloaded=model_was_loaded)
        if not model_was_loaded:
            monitor.record("voice.listen.model_load.started", model=service.settings.voice_stt_model, device="cpu", compute_type="int8")
        monitor.record("voice.listen.transcription.started", audio_bytes=len(audio), vad_filter=True, beam_size=1)
        try:
            heard = await run_in_threadpool(service.transcribe, audio, language or None, partial)
            text = "" if sounds_empty(heard.text) else heard.text
        except ValueError as exc:
            monitor.record("voice.listen.failed", reason="no_speech", error=str(exc))
            raise HTTPException(422, "No speech was received") from exc
        except Exception as exc:
            monitor.record("voice.listen.failed", reason="recognition_unavailable", error=f"{type(exc).__name__}: {exc}")
            if partial:
                return {"text": "", "language": "", "engine": "", "seconds": 0, "call": ""}
            raise HTTPException(503, "Speech recognition is unavailable") from exc
        if not model_was_loaded:
            monitor.record("voice.listen.model_load.completed", model=service.settings.voice_stt_model)
        details: dict[str, object] = {"text_length": len(text), "word_count": len(text.split()), "model_loaded": service.reader.loaded, "language": heard.language, "engine": heard.engine, "seconds": round(heard.seconds, 2)}
        if monitor.include_voice_text:
            details["text"] = text
        monitor.record("voice.listen.completed", **details)
        # Urdu is shown as the captions show it, in Roman letters (D-435); what was heard is kept beside it
        return {"text": service.tongue.in_roman(text) if service.tongue else text, "script": text, "language": heard.language, "engine": heard.engine, "seconds": round(heard.seconds, 2),
                "call": "" if partial else spoken_call(text, judge, ground)}

    @router.post("/tts", response_class=Response)
    async def tts(request: TtsRequest) -> Response:
        if not service.settings.voice_enabled:
            monitor.record("voice.speak.rejected", reason="voice_disabled")
            raise HTTPException(503, "Local voice is disabled")
        # Urdu, by the request's language or by the line's own script, is read by Piper's Urdu voices offline
        # (D-411); ElevenLabs is used instead only when its key is configured (config.py).
        urdu = is_urdu(request.text)   # by its script: the captions' Roman Urdu is told apart by its words
        if not urdu or request.whole:
            recording = await run_in_threadpool(service.recorded, request)
            if recording is not None:
                monitor.record("voice.speak.completed", audio_bytes=len(recording), voice=request.voice, engine="recorded")
                return Response(content=recording, media_type="audio/wav")
            if request.whole:   # not an error: the client asks for it a sentence at a time
                return Response(status_code=204)
        is_urdu_cloud = urdu and bool(service.settings.elevenlabs_api_key)
        named_file = service._voice_file(request.voice) is not None
        engine = ("elevenlabs" if is_urdu_cloud else "piper" if named_file else "live" if service.live.ready(request.characterId)
                  else "kokoro" if casting_for(request.characterId, urdu or service._roman(request.text, urdu)).model == KOKORO else "piper")
        monitor.record("voice.speak.started", character_id=request.characterId, voice=request.voice, language=request.language, text_length=len(request.text), engine=engine)
        monitor.record("voice.speak.synthesis.started", voice=request.voice, engine=engine, default_voice_present=service.default_voice_path.is_file())
        try:
            if is_urdu_cloud:
                audio, characters_sent = await service.synthesize_elevenlabs(request)
                monitor.record("voice.speak.elevenlabs_usage", characters_sent=characters_sent, model_id=service.settings.elevenlabs_model_id)
            else:
                audio = await run_in_threadpool(service.synthesize, request, urdu)
        except FileNotFoundError as exc:
            monitor.record("voice.speak.failed", reason="urdu_voice_missing" if urdu else "voice_model_missing", error=str(exc))
            raise HTTPException(503, "Urdu text-to-speech is not configured" if urdu else "Text-to-speech voice model is unavailable") from exc
        except Exception as exc:
            monitor.record("voice.speak.failed", reason="synthesis_unavailable", error=f"{type(exc).__name__}: {exc}")
            raise HTTPException(503, "Text-to-speech is unavailable") from exc
        monitor.record("voice.speak.completed", audio_bytes=len(audio), voice=request.voice, engine=engine)
        return Response(content=audio, media_type="audio/wav")

    return router
