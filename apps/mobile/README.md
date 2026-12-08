# Nizam-e-Qanoon · Flutter library preview

Open **this directory**, not `android/`, in Android Studio. A research preview over real data: the law
library, judgments, grounded answers, documents and the Nomosphere courtroom. Not a production legal-advice
application.

Verified (8 Dec 2026): `flutter analyze` clean, 66 Flutter tests passing; a debug APK built and run on the Pixel 8a
emulator (Android 16) against the live services: search, answers, the courtroom, documents. Release signing is not
configured yet, so a release APK installs only once signed. The 17 Nov measurements (release APK 8.2 MB for one ABI,
frame timings) and open items are in [MOBILE-LIBRARY-PREVIEW.md](../../docs/MOBILE-LIBRARY-PREVIEW.md).

Frame-timing benchmark (needs the API running and a device):

```powershell
flutter drive --profile --driver=test_driver/perf_driver.dart `
  --target=integration_test/scroll_perf_test.dart --dart-define=API_BASE_URL=http://<WSL-IP>:8080
```

## Start the services

In WSL, from the repository root (needs the Kaggle sessions, see [SETUP.md](../../SETUP.md#what-exists-today-8-dec-2026)):

```bash
./nz up
bash tools/kaggle/nq_connect.sh      # the API on :8080 with the writer and the 8B retrieval; Nomosphere on :8100
hostname -I                          # the WSL address the app uses
```

Without the Kaggle sessions the API still serves the library, judgments and documents; search runs on BM25 alone
(marked) and answers say the writer is not connected. The laptop's own encoder and reranker are not used (D-338).
This binds to the development network: **do not expose it to the internet**. DB credentials remain server-side in
`infra/.env`.

## Android Studio

1. Open `E:/Nizam_e_Qanoon/apps/mobile`.
2. Enable the Flutter and Dart IDE plugins if needed; use the installed Flutter
   SDK (`D:/downloads/flutter` on this machine).
3. Run `flutter pub get` and select an emulator or connected Android device.
4. Add `--dart-define=API_BASE_URL=http://<WSL-IP>:8080 --dart-define=NOMOSPHERE_BASE_URL=http://<WSL-IP>:8100`
   to the Flutter run configuration's **Additional run args**, then Run.

From this directory, the equivalent is:

```powershell
flutter run --dart-define=API_BASE_URL=http://<WSL-IP>:8080 --dart-define=NOMOSPHERE_BASE_URL=http://<WSL-IP>:8100
```

For an API running directly on Windows, the Android emulator normally uses
`http://10.0.2.2:8080` (the app default). A physical phone needs a reachable
development-server address; the WSL private address may not be reachable from it.
Never put a database password in a Dart define.

The checked SDK is Flutter 3.29.2 / Dart 3.7.2, with Android Studio 2024.3 and
Android SDK 35 installed. This work does not upgrade the global SDK. Doctor
reported some unaccepted Android licences; review them yourself with
`flutter doctor --android-licenses` if requested by the build.

If the Flutter launcher stalls fetching SDK tags, invoke its installed tool
without a version check:

```powershell
& D:/downloads/flutter/bin/cache/dart-sdk/bin/dart.exe D:/downloads/flutter/bin/cache/flutter_tools.snapshot --no-version-check run --dart-define=API_BASE_URL=http://<WSL-IP>:8080
```

For web development: `flutter run -d chrome --web-port=5173` with the same Dart
define. API development CORS allows `http://localhost:5173`. Android debug builds
permit HTTP; release builds do not. HTTPS and production signing are required
before distribution; release builds are intentionally unsigned, not debug-signed.
The Android URL-launcher implementation is pinned to 6.3.16 to stay on the
installed Gradle toolchain. Upgrade it together with Flutter/Android build tools.

## Implemented (8 Dec 2026)

- **Footer:** Discover · Library · Judgments · Simulation · Documents (Heritage is reached from Discover).
- **Discover:** Ask Nizam (the chat), the Nomosphere intro (a 720p loop played only while on screen; the poster under
  reduced motion), the Constitution, documents, most-consulted laws, title search, jurisdictions, the craft of the day.
- **Ask (chat):** an area filter remembered on the device; the sections found shown in seconds; the grounded answer in
  plain prose with numbered sources; abstentions in their own words with the areas to ask again (D-336, D-337).
- **Header search** on every tab: laws from the combined retrieval, judgments, and a written answer on request (D-334).
- **Library and reader:** title search, jurisdiction/type filters, cursor-paged instruments, child units, breadcrumbs,
  selected-date source text and source details; reader size; held Urdu text, no machine substitute.
- **Judgments:** precedent search, courts, judgments with cited-by and history (D-150, D-159).
- **Documents:** the document factory (D-320–D-322; [FEATURE_DOCUMENTATION.md](../../docs/FEATURE_DOCUMENTATION.md)).
- **Simulation:** the Nomosphere courtroom on the shared Qwen4 (D-323 onwards, D-333); the 3D Unity courtroom opens
  when installed.
- Stamp-paper light and dark themes, bundled fonts, glass navigation, skeleton loading, reduced-motion springs;
  preview, unknown-status, missing-version, offline and retired-record states.
- Tests: `flutter test` 66 passing, 5 skipped (8 Dec).

CPEC currently means disclosed title discovery, not an invented curated collection.
Unavailable Constitution editions remain unavailable; the UI does not bypass gates.
Test-only recorded API responses are in `test/fixtures/`, never bundled as runtime law.

## Verify

```powershell
flutter analyze
flutter test
flutter build web --dart-define=API_BASE_URL=http://<WSL-IP>:8080
```

From WSL at the repository root:

```bash
uv run --extra api pytest tests/test_library_api.py
uv run --extra api python tools/generate_library_contract.py --check
uv run --extra api python tools/smoke_library_api.py
```

Regenerate the OpenAPI/Dart DTOs with `tools/generate_library_contract.py` after
intentional schema changes. Do not hand-edit generated contract files.
See [architecture, evidence and remaining work](../../docs/MOBILE-LIBRARY-PREVIEW.md).
