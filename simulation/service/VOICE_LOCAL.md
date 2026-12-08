# Local voice service

The active FastAPI service owns local STT/TTS. Unity sends only WAV audio/text to `http://127.0.0.1:8100/voice`; it has no provider key.

## Installation

```powershell
cd D:\fyp\simulation
python -m pip install -r service\requirements.txt
python service\setup_local_voice.py
$env:NQ_LLM_MODE = 'scripted' # optional: keep the existing deterministic backend demo
python -m uvicorn service.app.main:app --host 127.0.0.1 --port 8100
```

The first `/voice/stt` request downloads the `base` faster-whisper model to the standard Hugging Face cache and loads it on CPU as INT8. `setup_local_voice.py` downloads Piper's `en_US-lessac-medium`, `en_US-amy-medium`, and `en_US-ryan-medium` voices into `service/voice_models`; Unity maps judge, defence, prosecution, and witness IDs to these model names in `VoiceConfig.json`, with the judge voice as the safe fallback. On this machine, the generated-audio self-check measured 5.780 s for first model load in a process, 1.006 s warm STT, and 0.100 s warm TTS; the transcript changed `Counsel` to `Council`, so student transcripts must remain reviewable. The actual active HTTP sequence measured 0.916 s warm STT, 0.214 s warm TTS, and 0.013 s scripted-backend time (1.143 s sum, excluding recording/playback).

Check availability with `http://127.0.0.1:8100/voice/ready`. `POST /voice/stt` accepts `audio/wav` and returns `{ "text": "..." }`; `POST /voice/tts` accepts the Unity speech request and returns `audio/wav`.

This is English-first. Pakistani English, Urdu, and Roman Urdu must be measured using [../../unity/VOICE_TEST_SET.md](../../unity/VOICE_TEST_SET.md) before making quality claims. The CPU configuration is intentional for this laptop; see the `ponytail:` comment in `app/voice.py` before changing it.

## Urdu TTS (ElevenLabs)

Piper has no Urdu voice at all. `ml/urdu_tts_eval/FINDINGS.md` (2026-10) compared the free local MMS-TTS model
against ElevenLabs on the same eight courtroom lines: MMS was intelligible but, on a listen, noticeably
non-native-accented; ElevenLabs (`eleven_multilingual_v2`) scored better on an objective Whisper round-trip
check (0.05 vs 0.13 mean character difference) and sounded clearly better to the user. `/voice/tts` now routes
any request with `language` starting `ur` to ElevenLabs instead of Piper; everything else is unchanged.

- Configure `NQ_ELEVENLABS_API_KEY` (see `.env.example`) to turn it on. Without a key, a request for an Urdu
  voice gets a 503, same as a missing Piper voice model — English is never affected.
- `app/urdu_numbers.py` spells out every digit run as Urdu words before the text is sent (`247/2026` ->
  `دو سو سینتالیس، دو ہزار چھبیس`): both engines read raw digits as nonsense or dropped them silently.
- The reply (MP3) is converted to WAV with `ffmpeg` before it reaches Unity, since `HttpTextToSpeechService`
  always requests `AudioType.WAV` — `ffmpeg` on `PATH` is required for Urdu speech, same as the corpus pipeline.
- Each call is logged with its character count (`voice.speak.elevenlabs_usage`) so usage against the account's
  plan is visible in the monitor's run log.
