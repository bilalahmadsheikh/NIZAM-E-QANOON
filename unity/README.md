# Unity courtroom prototype

This is the Phase 3 Unity client for the existing `simulation/service` API. The default local mode is a backend-authoritative educational trial: the student reviews fixed-record evidence, examines a witness, can object, and closes. The server, not Unity, decides available actions, witness answers, rulings, score changes, and feedback.

Set `NQ_UNITY_MODE=appellate` to use the earlier five-round appellate demonstration. The two modes are deliberately exclusive so their input/state machines never compete.

## Run

1. Start the existing backend in a separate PowerShell window:

   ```powershell
   cd <repository>\simulation
   $env:NQ_LLM_MODE = 'scripted' # visibly labelled local demo; live is the default
   python -m uvicorn service.app.main:app --host 127.0.0.1 --port 8100
   ```

2. Install/open Unity **6000.0.25f1** and open this repository's `unity` folder.
3. Open `Assets/Scenes/CourtroomPrototype.unity` and press Play. The bootstrap creates primitive courtroom furniture plus judge, defence lawyer, prosecutor, witness, and accused placeholders; default mode starts a session through `POST /sessions` and submits only server-approved actions to `POST /sessions/{id}/actions`.

For a desktop build or a non-default host, set `NQ_UNITY_BACKEND_URL`, for example `http://192.168.1.20:8100`. Set `NQ_UNITY_USER_SIDE` to `appellant` or `state` to choose the existing backend path. Development defaults are in `Assets/Resources/BackendConfig.json`; do not put production URLs or secrets in the project.

## Design

`BackendClient` owns HTTP; `CourtroomSimulation` retains client session state; `CourtroomEventAdapter` converts typed backend replies to presentation events; and `CourtroomEventDispatcher` is the only subscriber that routes each event to dialogue, camera, and animation. `CourtroomCharacterController` uses stable asset IDs (`judge_01`, `defence_01`, `prosecutor_01`, `witness_01`, `accused_01`), so replacing primitives with rigged Blender models leaves the event contract intact.

The event model supports `CourtStart`, `JudgeSpeak`, `LawyerSpeak`, `WitnessCalled`, `WitnessSpeak`, `Objection`, `JudgeRuling`, `EvidencePresented`, `ArgumentStarted`, `ArgumentEnded`, `Verdict`, `CourtAdjourned`, and `SystemNotice`. Its presentation-only animation actions are `Idle`, `Speak`, `Listen`, `Stand`, `Sit`, `Gesture`, `Walk`, `Gavel`, and `React`; its camera targets are judge, defence, prosecution, witness, wide courtroom, and evidence.

If initial case loading or a submitted turn returns an error, the Submit button becomes **Retry**. A failed turn repeats the same pending typed request; it never advances the round or adds a duplicate student turn.

The opening checks backend health before starting. Trial startup failures expose Retry without discarding the saved session. Trial transcripts are restored from the backend (up to 500 events; legacy/truncated histories are labelled). Camera cycling exits player-follow; manually using the camera button also releases a QA camera lock. Trial practice and appellate mode have distinct labels.

Completed appellate hearings request `/session/scorecard`; failed feedback can be retried without repeating the closing. Completed trial exercises also request qualitative argument feedback from the same endpoint using recorded student submissions. Feedback is AI practice advice with exact student quotes and packet reference IDs, not validated legal assessment. Trial points still measure procedural completion; the outcome reports completed evidence steps rather than inventing a judgment of guilt.

Case File > Practice History shows retained local completed sessions. Custom exhibits support local PNG/JPG/TXT previews (4 MB maximum; images up to 4096 pixels per side). Only filename/caption go to the trial service; document contents are neither uploaded nor analysed as case facts. The evidence prop is a labelled record summary, not a fabricated photograph of the underlying event.

The EditMode tests protect adapter mapping and retry behavior. `CourtroomEventFixtures.DemoSequence()` supplies a backend-independent flow (court start, judge/witness speech, objection, ruling, adjournment); the PlayMode dispatcher test verifies that it updates a character action, camera target, and dialogue event.

## Step 3 prototype

At runtime, `CourtroomBootstrap` creates a primitive courtroom: judge bench, independent defence and prosecution tables, witness stand, accused area, court entrance, gallery benches, evidence podium, and back wall. `CourtroomPositions` owns named marker transforms; characters never depend on hardcoded movement coordinates.

`CourtroomCharacterController` is shared by all five placeholder roles and exposes a stable ID, role, current named position, presentation state (`Seated`, `Standing`, `Walking`, `Speaking`, `Listening`, `Waiting`), and placeholder action. `WitnessCalled` moves the witness from `WitnessSeat` to `WitnessStand`; lawyer/student speech moves the appropriate advocate to their standing marker. `CourtroomCameraController` smoothly moves to fixed wide, judge, defence, prosecution, witness, or accused viewpoints while looking at the relevant character.

The HUD shows the available server-approved actions, dialogue history, score feedback, and submission controls. The development-only panel in Editor/development builds triggers the local fixture sequence without backend calls. The default trial mode enables witness, evidence, and objection actions only after the FastAPI state machine makes them available.

Empty `Assets/Art/*` and `Assets/Prefabs/*` folders reserve replaceable character, environment, prop, animation, and prefab locations for Blender assets.

The validated Blender 5.1 asset pipeline and exact rebuild command were documented in `BlenderProject/PIPELINE.md`, which is not in this repository (8 Dec 2026): the generated FBXs are committed under `Assets/Art`, but the Blender project and its scripts must be obtained from the Nomosphere author to rebuild them.

## Step 6 voice adapter

**Speak / Stop & transcribe** captures a player-turn microphone recording, requests a transcript from a configurable server-side STT endpoint, lets the player review it in the same text field, and uses the existing submission request. Character reply events can request WAV TTS and keep their `Speak` animation active during playback. Text input remains available whenever voice is unavailable or fails.

The checked-in configuration targets only `http://127.0.0.1:8100/voice` and contains no credentials. Configure `NQ_UNITY_STT_URL` and `NQ_UNITY_TTS_URL` for a different deployment; endpoint contract, privacy notes, language-validation limits, and manual hardware/network checks are in [VOICE.md](VOICE.md). The development HUD exposes the enabled state and last STT/TTS latency or error.

## Step 5 cast and environment

`BlenderProject/Scripts/create_courtroom_cast.py` (not in this repository; see above) generated original stylized FBXs for Defence Lawyer, Prosecutor, Witness, Accused, Court Clerk, Police Officer, and the courtroom/prop set. The primary four runtime roles now load from `Resources/Prefabs/Characters`; court clerk and police prefabs are staged for future events. The named anchors include clerk, accused-standing, and evidence-presentation locations.

`EvidencePresentationController` only makes the evidence prop visible after an `EvidencePresented` event; it does not evaluate admissibility. `CourtroomEventFixtures.DemoSequence()` is the full development walkthrough: opening, both counsel, witness, objection/ruling, evidence, response, verdict, and adjournment. Asset budgets and the measured headless baseline are in [PERFORMANCE.md](PERFORMANCE.md).

The PlayMode integration test starts from the same endpoints Unity uses. For its scripted local demonstration, start the service on port `8101`, set `NQ_UNITY_BACKEND_URL=http://127.0.0.1:8101`, then run **Window > General > Test Runner > PlayMode**. It proves the load-case → submit → mapped judge-event flow without inventing legal outcomes.
