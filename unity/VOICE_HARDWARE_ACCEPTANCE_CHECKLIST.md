# Voice / input hardware acceptance checklist

Physical microphone, speaker and keyboard checks for the integrated voice/input fixes
(timeout split, disable/destroy cancellation, speech-queue cleanup, clip ownership,
`Microphone.Start` exception guard, delayed-transcription draft protection, recording limit).

Automated PlayMode/EditMode suites use **synthetic** audio and input only. This checklist is the
part that a person must do on real hardware. It is **not** passed until every "Actual result"
below is filled in by a human operator on the target Windows machine.

## Rules

- **Do not record the microphone without explicit authorization from the person being recorded.**
  Capture consent, date, device, OS audio device names, backend mode (`scripted` / `ollama` /
  `gemini`), and language for every row that involves speech.
- Run STT/TTS only through the configured local service (`http://127.0.0.1:8100/voice/*`).
  No provider token in Unity. Do not commit recorded audio.
- Use the standalone build only if the recorded standalone-launch restriction has been lifted;
  otherwise run these in the Editor Play mode and say so in the results.
- Config under test: `unity/Assets/Resources/VoiceConfig.json` — `recordingSeconds` (mic window,
  default 15, env `NQ_UNITY_RECORDING_SECONDS`, clamped 1–120) and `timeoutSeconds` (STT/TTS HTTP
  timeout, default 45). Record the effective values shown in the Unity voice diagnostics line.

## Environment captured before testing

| Field | Value |
|---|---|
| Date / operator | |
| Build or Editor (version, path) | |
| CPU / GPU / RAM | |
| Windows input device (mic) | |
| Windows output device (speaker/headset) | |
| Backend mode + model | |
| `recordingSeconds` / `timeoutSeconds` in effect | |
| Consent recorded (who, how) | |

## A. Speaker / TTS output

| # | Step | Expected result | Actual result |
|---|---|---|---|
| A1 | Start a hearing, let the judge speak the opening. | Audible speech on the selected Windows output device; `is_npc_speaking` true during playback, false after; lips/body speak animation plays. | |
| A2 | Change master/voice volume in Settings mid-line. | Playing line's volume follows the slider; no restart, no clipping. | |
| A3 | Queue several NPC lines back to back (objection ruling + judge follow-up). | Lines play in order, no overlap; player turn unlocks only after the **last** line finishes. | |
| A4 | Unplug / switch the output device while a line is playing. | No crash or stuck `is_npc_speaking`; either audio moves to the new default device or the line ends cleanly and the turn still unlocks. | |

## B. Microphone / STT input (consent required before any recording)

| # | Step | Expected result | Actual result |
|---|---|---|---|
| B1 | On the player's turn, press Speak, say one short sentence (~3 s), press Stop. | "Transcribing…" then the transcript appears in the draft; STT latency shown; draft is editable. | |
| B2 | Press Speak and stay silent for the full `recordingSeconds` window. | Recording auto-stops at the limit; empty/again message, no spurious "could not reach the service", turn still usable. | |
| B3 | Press Speak, speak past `recordingSeconds`. | Recording stops at the limit and transcribes the captured window; no hang; UI recoverable. | |
| B4 | Type a correction in the draft **while** an STT request is still in flight, then let it return. | The in-flight transcript is **discarded**; the typed text is kept. | |
| B5 | Press Speak, then before Stop, trigger the court's turn (e.g. objection auto-ruling). | Recording is cancelled and the buffer released; status says the court's turn changed; no transcript lands in the new turn. | |
| B6 | Cold STT: restart the backend so Whisper is unloaded, then B1. | First transcription completes within `timeoutSeconds` (observed cold ≈ 10 s); no timeout error. | |
| B7 | Disconnect the network / stop the backend, then B1. | Clear "could not reach the service" message; draft preserved; player can type and submit; retry works after the service is back. | |
| B8 | Remove / disable the microphone in Windows, then press Speak. | "No microphone was found" (or permission message); no exception; typing still works. | |
| B9 | Deny microphone permission (fresh Windows privacy setting), then press Speak. | Permission message, graceful fallback to typing, no crash. | |
| B10 | Press Speak repeatedly (double / triple tap) on one turn. | Only one recording session; no duplicate transcripts; no stuck recording state. | |

## C. Keyboard-only navigation

| # | Step | Expected result | Actual result |
|---|---|---|---|
| C1 | With no mouse, Tab / Shift+Tab through the frontmost panel. | Focus stays inside the active panel and cycles; selected control is visibly tinted. | |
| C2 | Tab to Speak / Stop / Submit and activate with Enter / Space. | Each control fires exactly once; Speak starts recording, Stop ends it, Submit sends the draft. | |
| C3 | Press Escape with a panel open, then on the home menu. | Escape routes through Close/Continue or dismisses the panel; Escape on the home menu does **not** quit the app. | |
| C4 | Open Settings from a panel, adjust a slider with arrow keys, return. | Slider moves by keyboard; returning restores the previous panel selection. | |

## D. Turn integrity under failure (combined)

| # | Step | Expected result | Actual result |
|---|---|---|---|
| D1 | Force a TTS failure (stop backend) during an NPC line. | "Court audio could not play" message; `is_npc_speaking` clears; player turn becomes available; no stuck queue. | |
| D2 | Disable the voice component (or scene object) mid NPC speech, then re-enable. | Audio stops, queue cleared, `IsNpcSpeaking` false, synthesis clip released; player turn available after re-enable. | |
| D3 | Complete the hearing while a Speak request is pending. | Late transcript is dropped; completed-turn input stays locked; HEARING COMPLETE labels; Practise Again resets score and transcript. | |

## Sign-off

- [ ] All rows above have an Actual result recorded by a named operator on real hardware.
- [ ] Any failure has a linked defect / follow-up.
- [ ] Consent and raw notes retained **outside** the repo; only this filled table is committed.

Operator: __________________  Date: __________  Result (pass / pass-with-notes / fail): __________
