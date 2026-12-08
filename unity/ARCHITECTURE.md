# Phase 3 integration decision

## Existing contract consumed by Unity

| Endpoint | Use |
| --- | --- |
| `POST /sessions` | Creates the default local trial session. |
| `POST /sessions/{id}/actions` | Applies one typed, server-authorized trial action and returns the new state/events. |
| `GET /sessions/{id}` | Recovers a local trial session after a service restart. |
| `POST /voice/stt` / `POST /voice/tts` | Optional local WAV STT/TTS adapters; Unity holds no provider key. |
| `GET /cases/ahmed_appeal`, `POST /session/respond`, `POST /session/scorecard` | Earlier appellate demonstration, selected only with `NQ_UNITY_MODE=appellate`. |
| `GET /ready` | Existing model readiness check; recommended before a production launch screen. |

The service owns the legal packet, state progression rules, LLM/RAG grounding, citations, evaluation, and scorecard. Unity never determines a legal result. It maps the typed response to a `CourtroomEvent`, then `CourtroomEventDispatcher` routes the event to the generic character-action, camera, and dialogue presenters.

## Event-system flow

`BackendClient` -> `CourtroomSimulation` -> `CourtroomEventAdapter` -> `CourtroomEvent` -> `CourtroomEventDispatcher` -> animation, camera, dialogue UI.

The event contains an event kind, stable `speakerId`, legal text unchanged from the response, a presentation action, a camera target, and extensible metadata. The dispatcher has no legal branching and does not parse response text. `CourtroomEventFixtures.DemoSequence()` independently provides trial-style placeholder events for exercising the presentation layer before a future trial backend supports them.

## Current repository boundary

`simulation/service` is a standalone FastAPI service with typed LLM clients and a closed appellate case packet; no LangGraph workflow is present in that service. The separate `backend/` application contains the broader legal RAG/API product. This prototype deliberately consumes the active courtroom service only, rather than coupling Unity to unrelated Phase 1/2 routes.

## Trial boundary

The current JSON API is sufficient for this first client proof. A backend event endpoint should be added only when more than one client needs stable event/animation metadata. At that point, return events alongside—not instead of—the current reply schema, version the field, and preserve the Flutter contract.

## Deliberate scope boundary

Default mode is a fixed-record educational trial with server-generated witness, objection, evidence, and verdict events. It is distinct from the original packet-grounded appellate demonstration and makes no claim of legal correctness beyond its curated fictional record. Audio is a local adapter: the server owns STT/TTS models and Unity holds no credentials.

## Step 3 scene boundary

`CourtroomBootstrap` builds temporary primitives and delegates all spatial names to `CourtroomPositions`. Generic `CourtroomCharacterController` components receive stable IDs, role metadata, and named starting positions. The dispatcher maps presentation semantics only: witness-call events request witness movement; advocate speech requests their standing position; all legal decisions remain in the backend simulation. `CourtroomCameraController` uses independent camera anchors, allowing a final Blender environment to replace props and characters without changing event contracts or rules.
