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
from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response
from pydantic import BaseModel, Field

from .config import Settings
from .monitoring import ExecutionMonitor
from . import speech_chunks
from .urdu_numbers import spell_out_numbers
from .voice_cast import KOKORO, URDU_FEMALE, URDU_MALE, add_room, casting_for, is_urdu, shift_pitch, speakable


class TtsRequest(BaseModel):
    characterId: str = Field(min_length=1, max_length=64)
    text: str = Field(min_length=1, max_length=6000)
    voice: str = Field(min_length=1, max_length=128)
    language: str = Field(default="en-PK", max_length=32)


@dataclass
class LocalVoiceService:
    settings: Settings
    _whisper: object | None = None
    _piper: dict[str, object] = field(default_factory=dict)
    _kokoro: object | None = None
    _lock: threading.Lock = field(default_factory=threading.Lock)
    _kokoro_lock: threading.Lock = field(default_factory=threading.Lock)   # one line at a time has the whole CPU
    _fixed: frozenset[tuple[str, str]] = frozenset()                       # (part, piece) the case file fixes (D-415)
    _making: dict[str, threading.Event] = field(default_factory=dict)       # pieces being made now, by cache key
    _making_lock: threading.Lock = field(default_factory=threading.Lock)

    @property
    def default_voice_path(self) -> Path:
        return self.settings.voice_dir / "en_US-lessac-medium.onnx"

    def ready(self) -> dict[str, object]:
        return {
            "enabled": self.settings.voice_enabled,
            "stt_model": self.settings.voice_stt_model,
            "stt_model_loaded": self._whisper is not None,
            "tts_default_voice_present": self.default_voice_path.is_file(),
            "tts_english_cast_present": all((self.settings.voice_dir / name).is_file() for name in (f"{KOKORO}.onnx", "voices-v1.0.bin")),
            "voice_dir": str(self.settings.voice_dir),
            "urdu_tts_configured": bool(self.settings.elevenlabs_api_key),
            "urdu_tts_offline": all((self.settings.voice_dir / f"{model}.onnx").is_file() for model in (URDU_MALE, URDU_FEMALE)),
        }

    def keep(self, lines: list[tuple[str, str]]) -> None:
        """The lines the case file fixes, each with its part (D-415). Their sentences, split as the client splits them,
        are the only audio ever kept; a line the player or a model writes is made fresh and never stored (docs/11)."""
        self._fixed = frozenset((part, piece) for part, text in lines for piece in speech_chunks.split(text))

    def warm(self, lines: list[tuple[str, str]] = ()) -> dict[str, int]:
        """Loads the English voice, then makes every sentence of the fixed lines not yet kept, in the order a hearing
        reaches them, so the court never waits for one (D-415). A missing voice is left for the first request to report."""
        counts = {"pieces": 0, "made": 0}
        try:
            self._render_cast(TtsRequest(characterId="judge_01", voice="cast", text="The court is in session."), False)
            for part, text in lines:
                for piece in speech_chunks.split(text):
                    counts["pieces"] += 1
                    counts["made"] += self._kept(TtsRequest(characterId=part, voice="cast", text=piece), False)[1]
        except FileNotFoundError:
            pass
        return counts

    def transcribe(self, audio: bytes) -> str:
        if not audio:
            raise ValueError("empty audio")
        model = self._get_whisper()
        path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temporary:
                temporary.write(audio)
                path = Path(temporary.name)
            segments, _ = model.transcribe(
                str(path), language=self.settings.voice_stt_language, beam_size=1, best_of=1, vad_filter=True
            )
            return " ".join(segment.text.strip() for segment in segments).strip()
        finally:
            if path is not None:
                path.unlink(missing_ok=True)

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
        casting = casting_for(request.characterId, urdu)
        said = spell_out_numbers(request.text) if urdu else speakable(request.text)
        key = hashlib.sha256(json.dumps([dataclasses.asdict(casting), urdu, said], sort_keys=True).encode("utf-8")).hexdigest()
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

        casting = casting_for(request.characterId, urdu)
        if casting.model == KOKORO:
            return self._render_kokoro(request, casting)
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
        output = io.BytesIO()
        with wave.open(output, "wb") as wav:
            wav.setframerate(rate)
            wav.setsampwidth(2)
            wav.setnchannels(1)
            wav.writeframes((np.clip(audio, -1.0, 1.0) * 32767.0).astype("<i2").tobytes())
        return output.getvalue()

    def _render_kokoro(self, request: TtsRequest, casting) -> bytes:
        """An English line in the part's Kokoro voice (D-415): paced by the casting, shifted only where it asks, with
        the room mixed in as for every other voice."""
        import numpy as np

        kokoro = self._get_kokoro()
        ratio = 2.0 ** (casting.semitones / 12.0)
        language = "en-gb" if casting.speaker.startswith("b") else "en-us"   # Kokoro's British voices read British
        with self._kokoro_lock:
            samples, rate = kokoro.create(speakable(request.text), voice=casting.speaker, speed=1.0 / (casting.length_scale * ratio), lang=language)
        if samples is None or len(samples) == 0:
            raise ValueError("no speech audio generated")
        audio = add_room(shift_pitch(np.asarray(samples, dtype=np.float32), casting.semitones), rate, casting.room)
        output = io.BytesIO()
        with wave.open(output, "wb") as wav:
            wav.setframerate(rate)
            wav.setsampwidth(2)
            wav.setnchannels(1)
            wav.writeframes((np.clip(audio, -1.0, 1.0) * 32767.0).astype("<i2").tobytes())
        return output.getvalue()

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

    def _get_whisper(self):
        with self._lock:
            if self._whisper is None:
                from faster_whisper import WhisperModel

                # ponytail: CPU INT8 is the deliberate laptop ceiling; upgrade by setting a CUDA model only after measurement.
                self._whisper = WhisperModel(self.settings.voice_stt_model, device="cpu", compute_type="int8", cpu_threads=4)
            return self._whisper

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
    async def stt(request: Request) -> dict[str, str]:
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
        model_was_loaded = service._whisper is not None
        monitor.record("voice.listen.started", audio_bytes=len(audio), language=service.settings.voice_stt_language, model=service.settings.voice_stt_model, model_preloaded=model_was_loaded)
        if not model_was_loaded:
            monitor.record("voice.listen.model_load.started", model=service.settings.voice_stt_model, device="cpu", compute_type="int8")
        monitor.record("voice.listen.transcription.started", audio_bytes=len(audio), vad_filter=True, beam_size=1)
        try:
            text = await run_in_threadpool(service.transcribe, audio)
        except ValueError as exc:
            monitor.record("voice.listen.failed", reason="no_speech", error=str(exc))
            raise HTTPException(422, "No speech was received") from exc
        except Exception as exc:
            monitor.record("voice.listen.failed", reason="recognition_unavailable", error=f"{type(exc).__name__}: {exc}")
            raise HTTPException(503, "Speech recognition is unavailable") from exc
        if not model_was_loaded:
            monitor.record("voice.listen.model_load.completed", model=service.settings.voice_stt_model)
        details: dict[str, object] = {"text_length": len(text), "word_count": len(text.split()), "model_loaded": service._whisper is not None}
        if monitor.include_voice_text:
            details["text"] = text
        monitor.record("voice.listen.completed", **details)
        return {"text": text}

    @router.post("/tts", response_class=Response)
    async def tts(request: TtsRequest) -> Response:
        if not service.settings.voice_enabled:
            monitor.record("voice.speak.rejected", reason="voice_disabled")
            raise HTTPException(503, "Local voice is disabled")
        # Urdu, by the request's language or by the line's own script, is read by Piper's Urdu voices offline
        # (D-411); ElevenLabs is used instead only when its key is configured (config.py).
        urdu = is_urdu(request.text, request.language)
        is_urdu_cloud = urdu and bool(service.settings.elevenlabs_api_key)
        named_file = service._voice_file(request.voice) is not None
        engine = "elevenlabs" if is_urdu_cloud else "kokoro" if not named_file and casting_for(request.characterId, urdu).model == KOKORO else "piper"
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
