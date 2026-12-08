# Voice integration

Voice is an optional adapter around the existing text turn path. The player can always type, review an STT transcript, and submit it through the same backend request used by the keyboard UI. It never changes court state directly. The checked-in development configuration targets the active local FastAPI service; installation is in [../simulation/service/VOICE_LOCAL.md](../simulation/service/VOICE_LOCAL.md).

`Assets/Resources/VoiceConfig.json` contains no credentials and targets only localhost by default. Deployments set `NQ_UNITY_STT_URL`, `NQ_UNITY_TTS_URL`, and optionally `NQ_UNITY_STT_LANGUAGE`; authentication belongs behind those server-side endpoints. Blank URLs deliberately disable the matching feature and preserve text-only play.

## Endpoint contract

`POST $NQ_UNITY_STT_URL` receives `audio/wav` (16 kHz PCM16) and returns JSON `{ "text": "recognised submission" }`. Unity may send the non-secret `X-Nizam-Speech-Model` routing hint from `NQ_UNITY_STT_MODEL`.

`POST $NQ_UNITY_TTS_URL` receives JSON `{ "characterId", "text", "voice", "language" }` and returns a WAV audio body. It may receive the non-secret `X-Nizam-Speech-Model` routing hint from `NQ_UNITY_TTS_MODEL`. The Unity client plays it through the dialogue channel and keeps the speaking character in the `Speak` animation until playback ends.

The current default language is `en-PK`, with local Whisper STT and configured Piper voices. The capture window is 120 seconds; the configuration loader raises the request timeout to at least that window. The phrase set in [VOICE_TEST_SET.md](VOICE_TEST_SET.md) includes earlier endpoint and English microphone checks; Pakistani English legal terminology, long arguments, noise, Urdu and Roman Urdu remain pending physical trials. Record recognition accuracy, p50/p95 latency and name-transcription errors before claiming those conditions are validated.

## Manual test checklist

1. Configure server-side STT/TTS endpoints and launch the simulation.
2. On the player turn, tap **Speak**, speak for at least one second, tap **Stop & transcribe**, then review and submit the returned text.
3. Confirm the normal student event, backend reply, camera focus, animation, subtitle, and character TTS playback occur in that order.
4. Deny microphone permission, disconnect the network, submit a short recording, and run while it is not the player's turn. Each case must retain the text fallback and show a player-facing message.

The development HUD reports enabled services and most recent latency/error. It is omitted from non-development players.
