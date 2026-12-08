# Verification status

Last checked: 2026-09-12.

## Passed

- `python -m pytest simulation/service/tests -q` (from repo root): 44 tests passed. Run from
  `simulation/`, `test_case_retrieval_is_case_scoped_for_witness_topics` fails on a hard-coded
  `Path("simulation/legal/cases/ahmed_appeal")` that only resolves from the repo root; this is a
  test-harness path bug, present before the change below, unrelated to it.
- `python verify.py`: packet, probe cardinality, scope cuts, assets, and platform-scaffolding checks passed.
- `flutter analyze` from `courtroom_app`: no issues.
- `flutter test` from `courtroom_app`: 11 tests passed, covering the five-round appellant and State-side paths, State-before-rebuttal ordering, pre-rebuttal Retry, response-schema failures, scorecard mapping, and readiness failure visibility.
- `flutter build apk --debug` from `courtroom_app`: passed after Gradle installed a valid NDK; `build/app/outputs/flutter-apk/app-debug.apk` was produced.
- Native Windows fallback: CMake/Ninja configured and built `runner/courtroom_app.exe` using the installed MSVC 19.43 compiler, then installed the Flutter engine DLL, ICU data, and assets. A five-second launch check passed. This is a real native build path, not a scripted substitute.
- Google AI Studio readiness: `gemini-3.6-flash` reported ready in temporary development mode.
- Live Google judge request: HTTP contract, structured response, packet citation, provider metadata, and visible live mode passed.
- Live Google scorecard: exact student transcript quotations and closed authority/record references passed.
- Scripted five-round black-box HTTP flow: passed with the required `SCRIPTED DEMONSTRATION - NOT LIVE AI` label.
- Ollama: `qwen3:4b` is installed under `D:\ollama-models`; a basic generation passed; frozen digest is `359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7`.
- Frozen-request development check: five successful identical requests per judge version are retained. Both versions produced one cold variant followed by four byte-identical warmed responses. Prompt/config/packet hashes and dirty-worktree disclosure are recorded per row.
- Live Ollama full-session smoke: all five judge turns, the round-four State turn, and the scorecard returned HTTP 200 at the frozen digest. The retained artifact has seven calls and 11 transcript turns; its packet-rendered, non-interrogative State submission is turn 6 and precedes the appellant's rebuttal at turn 7. It also contains an exact student quote and a closed packet reference. It is explicitly development-only and not baseline-eligible.
- State grounding boundary: Ollama selects one enum-constrained argument ID; the server displays only the corresponding packet-authored submission and citations. Two earlier free-form State grounding failures are retained rather than overwritten.
- Held-out gate integrity: the probe runner delegates reviewer approval to the shared strict parser; the blank `Yes / No` template is rejected and cannot write a held-out artifact.
- Source rescue: the OneDrive source hashes were unchanged after copying, and the read-only legacy snapshots are retained under `prototype/`.
- Live-AI hearing (witness `ASK_QUESTION` path), verified 2026-09-11 against a real provider —
  Google AI Studio `gemini-3.6-flash`, in-process `TestClient` with `Settings(llm_mode="google")`
  reading `simulation/service/.env` (`NQ_LLM_MODE=google`); no shared uvicorn/Unity service was
  running or restarted. Retrieval, generation, `WitnessReplyData` validation, objection rulings and
  phase transitions all returned correctly. Model unavailable / HTTP 429 / malformed / validation-
  failing replies each surface as a recoverable HTTP 503 with the question preserved, never advance
  stage, never mutate score, never persist a partial action, and are never replaced by scripted
  text (confirmed live and by fault injection). Deterministic objection/phase paths are unaffected
  by a model outage.
- Fixed defect: `_validate_witness_reply` counted every `.`/`!`/`?`, so record clock times
  (`7:58 p.m.` etc.) pushed faithful CDR/CCTV answers past the "concise" limit → HTTP 503 on every
  live attempt for those topics (masked by scripted mode). Now counts sentence boundaries via
  `TrialStore._sentence_count`, checked independently against a.m./p.m., decimals,
  ordinary/question/exclamation endings, ellipsis, and genuinely overlong answers (including ones
  whose sentences end in "p.m."); the one known ceiling — over-count before ≥3 stacked capitalised
  abbreviations — is documented in the code and fails safe. Live re-check: the CDR question that
  used to 503 now returns HTTP 200 with a grounded, `record.cdr`-cited answer.
- Retrieval relevance gate (CONCERN 2) fixed: `CaseRag.retrieve` now requires a real content-word
  or synonym hit, not any nonzero lexical overlap, so off-topic questions ("What was the weather…",
  "Was it raining…") return `relevant=False` and the unsupported-answer path is reachable; the four
  canonical witness topics still return `relevant=True`. The strict unsupported branch was relaxed
  to require only `answerable=False` — the backend now owns the wording (`UNSUPPORTED_WITNESS_ANSWER`),
  so `qwen3:4b`'s phrasing variance no longer forces a 503. Residual: a question naming a real record
  entity but asking an unrecorded attribute ("how tall is the building") still reads as on-topic —
  needs a semantic check.
- Grounding signal (CONCERN 1): a lexical "ungrounded terms" count is now recorded on every witness
  reply (`trial.witness.generation.validated`). It is **not** a validation gate — live calibration
  (`gemini-3.6-flash`, `qwen3:4b`) showed faithful paraphrase and subtle provenance fabrication
  overlap on this count, so no threshold separates them. Interim mitigation: the witness system
  prompt now forbids naming statements, procedures, ranks, documents or dates not in the passages.
- Local-model smoke: `qwen3:4b` at the frozen digest (`359d7dd4…`) answered a grounded
  identification question through the same `/sessions/.../actions` path (HTTP 200, `record.identification`,
  ~180 s on CPU — `NQ_LLM_TIMEOUT` default 650 accommodates this). Full local calibration was not
  run (CPU latency); the code path is provider-agnostic.

- Two of the three witness-grounding follow-ups from `service/WITNESS_GROUNDING_FOLLOWUPS.md` are
  now fixed, per its own "smallest intervention" scoping: (1) the retrieval-layer stop-entity +
  attribute-word check ("How tall is the building?" now returns `relevant=False`, without breaking
  the four canonical topics or the already-fixed clean off-topic case); (2) the validation-layer
  bounded retry-once on a `PacketError` (a small model's citation/format slip gets one re-prompt
  naming the specific violation before a 503 is surfaced). `python -m pytest simulation/service/tests -q`
  from the repo root: 48 passed (up from 44), including four new tests covering both fixes. The
  generation-layer fabrication check (Concern 1 — sentence-level entailment / NLI) is intentionally
  untouched: it needs a calibrated threshold and a reviewer-checked prompt, neither of which exists
  yet, and remains open below.

## Open — witness answer accuracy (needs the packet reviewer + an NLI check)

See `service/WITNESS_GROUNDING_FOLLOWUPS.md`. **Live-AI hearing quality is not complete.** Reliable
detection of ungrounded factual additions needs sentence-level entailment of each answer clause
against the retrieved passages — a modelling task, not a validator tweak — and the packet reviewer
must check witness-answer accuracy before this module is called done.

## External gates still open

- Legal packet approval is pending in `legal/cases/ahmed_appeal/reviewer_signoff.md`. Baseline and held-out evaluation must not proceed before approval.
- Two independent legally trained ratings, adjudication, agreement, Cohen's kappa, and final v0/v1 metrics are pending.
- Formative evaluation with approximately five target users and one faculty member or practitioner is pending.
- Flutter CLI still reports the cancelled Visual Studio 2022 installation as incomplete, so `flutter build windows` itself remains unavailable. The installed MSVC compiler and CMake/Ninja successfully built and launched the same Windows runner directly; completing the installer remains recommended to restore the normal Flutter CLI path.

No pending result is replaced by fabricated data. The implementation is an educational research prototype, not legal advice or a validated examination tool.
