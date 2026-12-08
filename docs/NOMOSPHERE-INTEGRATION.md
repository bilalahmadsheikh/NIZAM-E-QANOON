# Running Nomosphere from the Nizam-e-Qanoon app

Nomosphere is the courtroom part of Nizam-e-Qanoon (Aim 10). The Flutter app is how a user reaches it: the
**Simulation** tab in the footer and the **Continue to Nomosphere** button on Discover open the courtroom (the 3D Unity
app when it is installed, otherwise the in-app hearing screen; D-336).

This page is for whoever clones this repository to integrate the courtroom with the rest of the app and run both.

## What a clone gives you, and what it does not

| Piece | In the clone? | What you do |
|---|---|---|
| Courtroom service (`simulation/service/`, FastAPI, port 8100) | Yes, the code | Install requirements, add a `.env`, start it |
| Unity courtroom project (`unity/`) | Yes, the code and art | Open with Unity **6000.0.25f1** (with Android Build Support) |
| Flutter app (`apps/mobile/`) with the Nomosphere button | Yes | `flutter run` |
| Android build script for the courtroom | Yes (`unity/Assets/Editor/BuildNomosphereAndroid.cs`) | Run it to make the APK |
| The courtroom APK (`pk.nizam.nomosphere`) | **No** (builds are git-ignored) | Build it, then install it on the phone |
| `simulation/service/.env` (model settings and keys) | **No** (git-ignored; see `.env.example`) | Create it |
| Piper voice models (`simulation/service/voice_models/`) | **No** | Run `python service/setup_local_voice.py` |
| A live language model | **No** | Choose one below |
| Unity `Library/` folder | **No** (regenerates) | The first open of the project takes a while |

## 1. Start the courtroom service

```powershell
cd simulation
python -m pip install -r service\requirements.txt
python service\setup_local_voice.py          # downloads the Piper voices
copy service\.env.example service\.env       # then edit it, see below
python -m uvicorn service.app.main:app --host 127.0.0.1 --port 8100
```

Check `http://127.0.0.1:8100/ready`. The service keeps the legal packet, citation and audit rules itself; the model
only writes the replies.

Choose the model in `service/.env` (the repository does not contain any keys):

- **Google AI Studio** (`NQ_LLM_MODE=google` plus your own `GOOGLE_API_KEY`): for interactive development only.
- **Local Ollama** (`qwen3:4b`): the default for runs that need to be repeatable.
- **Scripted** (`NQ_LLM_MODE=scripted`): fixed replies for demos. It is always labelled as scripted on screen.
- **Kaggle GPU tunnel — what the project runs (D-333):** the courtroom uses the project's writer, Qwen4-35B-A3B, on a
  Kaggle session it shares with the grounded answers. `bash tools/kaggle/nq_live.sh push` starts it (private kernel,
  ~20 min to load) and `bash tools/kaggle/nq_connect.sh` writes this `.env` (`NQ_LLM_MODE=kaggle_tunnel`, the local
  relay `http://127.0.0.1:8899`, the token from `~/.nq/`) and starts the service on `0.0.0.0:8100`. The original
  Qwen3-14B launcher (`ml/courtroom_corpus/kaggle/live_backend/README.md`) is kept. The token never goes in the
  repository.

## 2. Build and install the courtroom app (Android)

Close the Unity editor first. Then, from the repository root:

```powershell
$env:NQ_ANDROID_SDK = "C:\path\to\Android\Sdk"
$env:NQ_ANDROID_NDK = "C:\path\to\Android\Sdk\ndk\23.1.7779620"
$env:NQ_ANDROID_JDK = "C:\path\to\Unity\6000.0.25f1\Editor\Data\PlaybackEngines\AndroidPlayer\OpenJDK"
& "C:\path\to\Unity\6000.0.25f1\Editor\Unity.exe" -batchmode -quit -projectPath unity -buildTarget Android -executeMethod BuildNomosphereAndroid.Build
adb install -r unity\Builds\nomosphere.apk
adb reverse tcp:8100 tcp:8100                # the phone reaches the service on this computer
```

The build needs roughly 4.5 GB of free disk space. `adb reverse` has to be run again each time the phone is
reconnected.

## 3. Run the Flutter app

```powershell
cd apps\mobile
flutter run -d <device>
```

On **Android with the courtroom app installed**, the button opens it. Everywhere else (Chrome, or a phone without the
courtroom app) it opens the in-app text hearing instead, which needs the service from step 1 and nothing from Unity.

## Where the integration lives

- `apps/mobile/lib/presentation/discover.dart`: the Nomosphere intro (moving picture and the Continue button).
- `apps/mobile/lib/data/courtroom_launcher.dart`: asks Android to open the courtroom app.
- `apps/mobile/android/.../MainActivity.kt` and `AndroidManifest.xml`: the Android side of that call. The courtroom's
  package name is `pk.nizam.nomosphere`; the Flutter app's is `pk.nizam.nizam_app`.
- `simulation/service/`: the courtroom API that both the Unity app and the in-app hearing talk to.

## Known limits

- The Nizam app and the courtroom app are two Android apps. The Nizam app does not log the user in to the courtroom.
- The courtroom has been run on one Samsung phone and on Windows. It has not been run on other devices.
- The legal packet has not had a lawyer's sign-off, and the hearing says so on screen.
