# Nomosphere

Nomosphere is the courtroom part of Nizam-e-Qanoon (Aim 10): an evidence-grounded virtual appellate courtroom.

Educational research prototype for the fictional appeal **Ahmed Khan v. The State**, Criminal Appeal No. 247/2026, before the Lahore High Court.

This software is not legal advice and is not a validated institutional examination tool. Case facts are fictional. Legal propositions available to the model are limited to the curated packet in `legal/cases/ahmed_appeal/`; formal Pakistani legal review is still pending.

> **Start here (28 Dec 2026).** What is played today is the live trial in the Unity client: `LIVE-TRIAL.md` (the parts, the
> lengths, the law on screen, hints), `../unity/README.md` (building and controls), `../docs/COURT-VOICES.md` and
> `service/VOICE_LOCAL.md` (how the court speaks and listens). The court is bilingual by default, with full Urdu or English
> by choice (D-435). The sections below describe the original appellate prototype and its research runs.

> **In this repository (8 Dec 2026):** the paths below (`D:\fyp\…`) are the original developer's. Here the service is
> started by `tools/kaggle/nq_connect.sh` (from the repository root, in WSL), which points it at the shared Qwen4 session
> through a local relay and serves it on `0.0.0.0:8100`; the app reaches it from the Simulation tab (D-333, D-336). The
> test dependencies are `service/requirements-test.txt` (pytest-asyncio included).

## Runtime versus Kaggle

Kaggle is normally an **offline workshop**, used for corpus/index preparation,
model experiments, fine-tuning, and retained evaluation. The supported
runtime remains the local service and courtroom app with packet-only State
counsel by default; if the optional law corpus is unavailable, it fails closed
rather than silently searching the web or starting a Kaggle job.

For a supervised presentation there is also an experimental `kaggle_tunnel`
mode: an already-running Kaggle GPU notebook can serve Qwen inference through
a token-protected, temporary outbound tunnel while the local FastAPI service
continues to enforce packet, citation, record, and audit controls. It is not
always-on hosting: Kaggle sessions expire and the temporary URL changes at
restart. Setup, readiness checks, and rollback are in
[`live_backend/README.md`](../ml/courtroom_corpus/kaggle/live_backend/README.md).

## Run

```powershell
cd D:\fyp\simulation
python -m uvicorn service.app.main:app --host 127.0.0.1 --port 8100

cd D:\fyp\simulation\courtroom_app
flutter run -d windows --dart-define=NQ_BASE_URL=http://127.0.0.1:8100 --dart-define=NQ_RESPONSE_TIMEOUT_SECONDS=700
```

## Before other people can reach it

| Setting | Default | What it does |
|---|---|---|
| `NQ_REQUIRE_DEVICE` | off | `on` refuses callers that send no player key. Turn it on for any server more than one person uses |
| `NQ_LIMITS` | on | `off` stops counting requests (a test machine) |
| `NQ_LIMITS_SCALE` | 1 | multiplies every limit |
| `NQ_TRUSTED_PROXIES` | none | networks whose `X-Forwarded-For` is believed, e.g. `127.0.0.1/32`. Behind a proxy, set it: otherwise all players count as one |
| `NQ_MAX_SESSIONS` | 600 | hearings kept in all; each is deleted 30 days after it was last played, and a player keeps 12 |

A hearing, a diary and a written case answer only to the player who made them (D-467).

## Runtime monitoring

Every service run writes an append-only JSONL timeline to `service/runtime/monitor/`. It records lifecycle, HTTP result, appellate round, scorecard, trial action/state transition, and voice listening/speaking events. Each event has a timestamp, run ID, sequence number, duration where applicable, and failure detail when a step fails.

The log never holds what anyone said in court (D-467): a question or a checker's remark is kept as its length, and an error keeps its kind and place without the words it refused.

Every Unity Play click also starts a separate JSONL session log before the courtroom scene loads. It captures every Unity Console message (including rendering, backend, and exception output) and each dispatched courtroom event. The Unity Console prints its exact path at startup; on Windows it is normally under `%USERPROFILE%\AppData\LocalLow\<CompanyName>\<ProductName>\courtroom-monitor\`.

Voice logs include audio size, recognizer configuration, transcript length, and outcome. They deliberately exclude transcribed words by default. Set `NQ_MONITOR_INCLUDE_VOICE_TEXT=true` only for a controlled local debugging session when retaining spoken text is appropriate. Set `NQ_MONITOR_ENABLED=false` to disable runtime log creation.

For tamper-evident audit logs, inject `NQ_MONITOR_HMAC_KEY` from your deployment secret store before starting the service. Never commit that key. Signed logs require the same key when verified, and cannot be rewritten with valid signatures by someone who only has the log files.

```powershell
Get-ChildItem service\runtime\monitor | Sort-Object LastWriteTime -Descending | Select-Object -First 1
Get-Content service\runtime\monitor\courtroom-*.jsonl
python show_monitor.py --latest --verify
# Signed audit: set NQ_MONITOR_HMAC_KEY in this shell, then require the signature.
python show_monitor.py --latest --verify --require-signature
```

The checked-in default is live Ollama and it never falls back to scripted text. A local ignored `service/.env` can temporarily select Google AI Studio for development:

```text
NQ_LLM_MODE=google
GOOGLE_API_KEY=your-temporary-key
NQ_GOOGLE_MODEL=gemini-3.6-flash
```

Google mode is for interactive development only; the frozen `judge_v0`/`judge_v1` research comparison remains pinned to the recorded Ollama digest, and the evaluation runner rejects non-Ollama responses. To run the visibly labelled test/demo mode:

```powershell
$env:NQ_LLM_MODE='scripted'
python -m uvicorn service.app.main:app --host 127.0.0.1 --port 8100
```

For a retained, development-only live Ollama smoke session across all five rounds and the scorecard:

```powershell
python evaluation\run_live_smoke.py --output evaluation\runs\live_ollama_full_session.json --timeout 700
```

On this measured local hardware, use a backend `NQ_LLM_TIMEOUT=650` and the Flutter `NQ_RESPONSE_TIMEOUT_SECONDS=700` define. These limits preserve slow live Ollama responses as live inference; failures still remain visible and retryable.

The State turn is live but closed: Ollama selects one packet argument ID, and the service renders its curated packet text and citations, still pending formal legal review. By default it never displays free-form State factual propositions (`NQ_COUNSEL_FREEFORM=1` is an experimental opt-in).

See `METHODOLOGY.md`, `RESULTS.md`, `DEMO.md`, `VERIFICATION.md`, and `COMPLETION_AUDIT.md` for evaluation, demonstration, and current gate status.

On Windows, Flutter also requires Visual Studio's **Desktop development with C++** workload. This machine has the workload selected but its previous installation was cancelled. From an **Administrator PowerShell**, resume it with:

```powershell
& 'C:\Program Files (x86)\Microsoft Visual Studio\Installer\setup.exe' modify `
  --installPath 'C:\Program Files\Microsoft Visual Studio\2022\Community' `
  --add Microsoft.VisualStudio.Workload.NativeDesktop `
  --includeRecommended --passive --norestart
```

Then run `flutter doctor -v` and `flutter build windows`.

If the installer registration is still incomplete but the MSVC compiler and CMake are present, the checked Windows runner can be built without falsifying that state. From `courtroom_app`, open a Developer Command Prompt or run:

```powershell
cmd.exe /d /s /c 'call "C:\Program Files\Microsoft Visual Studio\2022\Community\Common7\Tools\VsDevCmd.bat" -arch=x64 -host_arch=x64 >nul && cmake -S windows -B build\windows\manual-ninja-x64 -G Ninja && cmake --build build\windows\manual-ninja-x64 && cmake --install build\windows\manual-ninja-x64'
```

The runnable bundle is `build\windows\manual-ninja-x64\runner\courtroom_app.exe`. This uses the installed MSVC compiler and Flutter's normal CMake backend; it is a fallback until the Visual Studio installer is repaired.
