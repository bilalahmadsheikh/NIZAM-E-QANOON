# Nizam-e-Qanoon — Virtual Courtroom (Flutter + Voice Agent)

A courtroom simulation where law students argue cases against an AI judge (Justice Malik), AI opponent (Barrister Zara Jehangir), and AI witness (Dr. Sohail Raza) — with **voice input/output** powered by open-source models.

## Architecture

```
┌─────────────────────────────────────────────────┐
│  Flutter App (Android / iOS)                     │
│  ┌───────────┐ ┌───────────┐ ┌───────────────┐  │
│  │ Case      │ │ Briefing  │ │ Courtroom     │  │
│  │ Selection │→│ (tabs)    │→│ Visual Novel  │  │
│  └───────────┘ └───────────┘ │ + Voice I/O   │  │
│                               └───────┬───────┘  │
│                                       │          │
│  Push-to-talk ──────────────────── record WAV    │
│  Play spoken lines ←──────────── play WAV        │
└───────────────────────────────────┬──────────────┘
                                    │ HTTP
┌───────────────────────────────────▼──────────────┐
│  Python Backend (FastAPI)                         │
│                                                   │
│  /voice/stt  → faster-whisper (STT)               │
│  /agent/*    → Ollama (LLM: Llama 3.1 / Qwen2.5) │
│  /voice/tts  → Piper (TTS, per-character voice)   │
└───────────────────────────────────────────────────┘
```

## Prerequisites

| Component | Version | Notes |
|-----------|---------|-------|
| Flutter   | 3.22+   | `flutter doctor` should pass |
| Python    | 3.10+   | For the backend |
| Ollama    | 0.3+    | Local LLM server |

## Quick Start

### 1. Backend

```bash
cd flutter/backend

# Install Python deps
pip install fastapi uvicorn faster-whisper piper-tts httpx python-multipart

# Pull an Ollama model
ollama pull llama3.1
# (or: ollama pull qwen2.5)

# Download Piper voices (English)
mkdir -p voices
# Download from https://github.com/rhasspy/piper/blob/master/VOICES.md
# Recommended:
#   en_US-lessac-medium.onnx      (judge — deep male)
#   en_US-amy-medium.onnx         (opponent — female)
#   en_US-ryan-medium.onnx        (witness — male neutral)
# Place .onnx + .onnx.json files in the voices/ directory.

# Start the server
uvicorn server:app --host 0.0.0.0 --port 8000 --reload
```

Verify: `curl http://localhost:8000/health`

### 2. Flutter App

```bash
cd flutter/nizam_e_qanoon

# Get dependencies
flutter pub get

# Run on a connected device or emulator
flutter run
```

> **Android Emulator note:** The app uses `http://10.0.2.2:8000` to reach the host machine's localhost. For a **physical device**, update the base URL in `lib/services/agent_service.dart` to your machine's LAN IP.

> **iOS note:** Add microphone permission to `ios/Runner/Info.plist`:
> ```xml
> <key>NSMicrophoneUsageDescription</key>
> <string>Nizam-e-Qanoon needs the microphone for push-to-talk courtroom arguments.</string>
> ```

## Project Structure

```
flutter/
├── backend/
│   ├── server.py          # FastAPI voice-agent backend
│   └── voices/            # Piper .onnx voice models (you download)
│
└── nizam_e_qanoon/
    ├── pubspec.yaml
    ├── assets/img/         # Character sprites + courtroom backdrop
    └── lib/
        ├── main.dart                  # App entry, shell, routing
        ├── theme.dart                 # Design system (colors, type, radii)
        ├── models/models.dart         # Data classes
        ├── data/
        │   ├── cases.dart             # 5 cases + Case 1 deep content
        │   └── characters.dart        # Expression → asset mapping
        ├── engine/
        │   └── trial_engine.dart      # State machine (ChangeNotifier)
        ├── services/
        │   ├── agent_service.dart     # HTTP client to backend
        │   └── voice_service.dart     # Mic recording + TTS playback
        ├── widgets/
        │   └── widgets.dart           # Reusable: cameo, dialogue box, etc.
        └── screens/
            ├── case_selection_screen.dart
            ├── briefing_screen.dart
            ├── courtroom_screen.dart
            └── verdict_screen.dart
```

## How It Works

### Trial Flow (5 Rounds)
1. **Opening Statements** — Judge opens, opponent argues, you respond
2. **Substantive Arguments** — You argue, opponent rebuts, judge probes
3. **Arguments & Judicial Probing** — Judge asks targeted questions
4. **Witness Examination** — Cross-examine the forensic expert (Dr. Raza)
5. **Closing Statements** — Both sides close, judge deliberates

### Voice Integration
- **Push-to-talk:** Hold the mic button → speaks into `faster-whisper` → transcribed text fills the input field
- **Character speech:** Every AI line (judge, opponent, witness) is synthesized via Piper with a **distinct voice per character** and played through `just_audio`
- **Fallback:** If the backend is unreachable, the app falls back to text-only mode (empty audio bytes are silently ignored)

### AI Characters
| Character | Personality | Voice |
|-----------|------------|-------|
| **Justice Malik** | Patient but razor-sharp. Dry humour. Hates repetition. | Deep male (lessac) |
| **Btr. Zara Jehangir** | Calm, surgical. Structures in threes. Always has a precedent. | Female professional (amy) |
| **Dr. Sohail Raza** | Professional forensic analyst. Concedes custody gap under precise questioning. | Male neutral (ryan) |

### Language
- **EN · UR toggle** in the app bar: English, bilingual (both), or Urdu
- All AI responses include an Urdu translation (`text_ur` field)
- Persisted via SharedPreferences

### Theme
- Light (warm cream paper) / Dark (navy) toggle
- Persisted via SharedPreferences

## Customisation

### Change the LLM model
Edit `OLLAMA_MODEL` in `backend/server.py`. Any Ollama-compatible model works. Larger models (70B) give better legal reasoning but need more VRAM.

### Add more cases
1. Add a `CaseSummary` to `kCases` in `lib/data/cases.dart` with `playable: true`
2. Create a `CaseDetail` constant with facts, law, evidence, strategy, and a witness
3. The trial engine's `kScript` currently hardcodes the Case 1 flow — extend it to be case-parameterised

### Add more witnesses
Add entries to `kWitnessExprs` in `characters.dart` and drop new sprite PNGs in `assets/img/`. The witness prompt in `server.py` accepts a `witness_id` — add routing for different witness briefs.

### Swap TTS engine
Replace the `synthesize()` function in `server.py`. Any engine that produces WAV bytes works — Coqui, Bark, edge-tts, etc.

## Known Limitations
- Only Case 1 (murder, S.302 PPC) is fully playable; the other 4 show "Coming soon"
- Urdu TTS quality depends on the Piper voice model — English voices are used by default
- The trial script flow is linear (5 fixed rounds); future versions could support dynamic branching
- No real-time streaming — each turn is a full request/response cycle

## License
Educational use. The case content, legal references, and character designs are fictional.
