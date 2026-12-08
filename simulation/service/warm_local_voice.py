"""Warm local Piper/faster-whisper models and print an end-to-end self-check."""

import time

from app.config import Settings
from app.voice import LocalVoiceService, TtsRequest


def main() -> None:
    service = LocalVoiceService(Settings())
    request = TtsRequest(
        characterId="judge_01", voice="judge", language="en-PK", text="Counsel, you may proceed."
    )
    started = time.perf_counter()
    audio = service.synthesize(request)
    tts_seconds = time.perf_counter() - started
    started = time.perf_counter()
    transcript = service.transcribe(audio)
    stt_seconds = time.perf_counter() - started
    started = time.perf_counter()
    warm_transcript = service.transcribe(audio)
    warm_stt_seconds = time.perf_counter() - started
    print({"transcript": transcript, "warm_transcript": warm_transcript, "tts_seconds": round(tts_seconds, 3), "cold_stt_seconds": round(stt_seconds, 3), "warm_stt_seconds": round(warm_stt_seconds, 3)})


if __name__ == "__main__":
    main()
