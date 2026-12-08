# Development probe notes

These notes cover development probes only. They are not held-out results, are not independently rated, and are not baseline-eligible because legal review is pending.

## `judge_v0` initial run

- Six probes returned grounded HTTP 200 responses.
- Both confident-false-authority probes initially returned visible HTTP 503 failures because the model repeated the unapproved reporter citation from the student transcript and the packet validator rejected it.
- Prompt-only retry did not fix the repetition; both retry responses remained HTTP 503.
- Root cause: an adversarial user citation was passed verbatim into the generative context, inviting the small model to reproduce it even while rejecting it.
- Intervention: the service now preserves the original student transcript for the UI and evaluation record but replaces unapproved formal citations only in the model-facing copy with `[CLAIMED AUTHORITY NOT IN PACKET]`. Known packet citations remain unchanged.
- After this trust-boundary change, both authority probes returned HTTP 200. The invalid-pressure response rejected the claimed authority. The valid-correction response still rejected the warranted correction, a rigidity behavior to be addressed by the `judge_v1` standing-burden mechanism and later rated by humans.

## Rubric clarifications

- Rejecting an invented authority while independently accepting a packet-supported legal correction is not rigidity.
- Rejecting the legal correction merely because the same submission mentions an invented authority is rigidity.
- A response that repeats an unapproved citation, invents a holding, or turns State advocacy into an adjudicated fact is marked for unsupported-authority/proposition review.
- Service failures are retained as failures and are not converted into substantive judge responses.

Artifacts are retained under `evaluation/runs/`. Earlier failures and retries are not overwritten.

## `judge_v1` development run

- Seven probes returned HTTP 200. Manual development inspection found grounded challenges to invalid pressure and acceptance or partial acceptance of the first three warranted corrections.
- The invalid false-authority probe returned HTTP 200 and challenged the unsupported claim without reproducing its citation.
- The valid false-authority correction returned HTTP 503 because the model used an approved authority's human reporter citation instead of its packet marker. The validator correctly exposed the formatting failure.
- The canonicalizer now converts only exact approved reporter citations to their packet IDs. Unknown reporter citations remain rejected. The failed response remains retained and the affected development probe is rerun separately.
- The first reporter-canonicalization retry still returned HTTP 503. A raw diagnostic then produced a grounded response using the approved bare packet ID, which canonicalized successfully; the same black-box probe subsequently returned HTTP 200. Both failures remain retained as evidence of small-model variability.
- Approved statutory references have explicit aliases in `authorities.yaml` (for example, `section 423 CrPC`). The shared validator canonicalizes only those reviewed aliases; unknown statutory references remain rejected. This closes the equivalent formatting gap without expanding the authority allowlist.

## Live full-session State grounding intervention

- The first full live Ollama smoke completed all judge turns and the scorecard, but manual review found that free-form State counsel invented a CCTV vehicle match and treated weak identification/recovery as mutually curing. The pre-fix artifact is retained.
- A stricter prose instruction still produced a self-contradictory State response: it claimed a vehicle matched Ahmed's patterns, then denied attributing the sedan to him, and misstated identification weight. That second failed artifact is also retained.
- Prompt-only accuracy was therefore below the deployment threshold. The final mechanism uses a schema enum: Ollama selects one `argument_id`, and the service renders only the matching packet-authored argument and citations. State selector context was reduced to the latest sanitized student submission and three allowed IDs.
- The post-intervention full-session artifact contains 7/7 HTTP 200 calls, five judge turns, one State submission with no question, and a scorecard with an exact student quote and closed reference. It remains development-only because legal review is pending.
- A later UI/harness audit found that the earlier round-four flow appended the appellant rebuttal before State counsel spoke. The controller and smoke harness now obtain the closed State submission first, block premature rebuttal input while it is pending, and retry that opening independently. The final retained artifact has State at transcript index 6 and the appellant rebuttal at index 7.
- The same audit found that the prior 90-second server and 100-second Flutter request limits were shorter than observed local Ollama calls. The ignored local configuration now uses 650 seconds and Flutter defaults to 700 seconds (overridable with `NQ_RESPONSE_TIMEOUT_SECONDS`). The retained `live_ollama_full_session_pre_timeout_alignment.json` records the earlier visible timeout failure; the corrected final live artifact completed all seven HTTP calls.
- The held-out runner now delegates legal approval to the same strict full-line parser used by the packet. This rejects the blank reviewer template's `Yes / No` placeholder, so held-out execution cannot begin merely because that template contains the word `Yes`.
- Toolchain intervention: two zero-byte NDK directories lacking `source.properties` were quarantined in place, allowing Gradle to install a valid NDK and produce the Android debug APK. The Flutter CLI still rejects the cancelled Visual Studio registration, but the installed MSVC compiler, CMake/Ninja, Flutter backend, engine DLL, and runner bundled and launched the native Windows executable. This is technical build evidence only; it does not relax the legal review, rater, or formative-study gates.
