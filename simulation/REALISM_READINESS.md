# Courtroom realism and release readiness

## Meaning of “realistic” in this project

This project can become a **high-fidelity educational moot-court practice
simulator**. It cannot become a real court: it has no judicial authority, does
not receive evidence under law, cannot bind parties, and must never issue legal
advice or a legal outcome.

Every public screen, report, and release must retain the existing labels:
fictional educational case, practice only, and not legal advice.

## Hard gates

| Gate | Current state | What closes it |
| --- | --- | --- |
| Fixed record and packet boundary | Implemented | Keep every displayed authority and fact traceable to the approved packet. |
| Packet-only demo counsel | Implemented | Keep `NQ_COUNSEL_FREEFORM=0` as the default. |
| Automated engineering gate | Implemented | CI must pass service tests, candidate regressions, scripted flow, Flutter analysis and Flutter tests. |
| Candidate-gold model evaluation | `v0.10` baseline completed; free-form failed substantive checks | `v0.11` preserves every observed failure as a regression. Run the fresh benchmark and keep free-form opt-in until independently reviewed held-out evidence supports a change. |
| Independent legal review | **Blocked externally** | A qualified Pakistani criminal-law reviewer completes `legal/cases/ahmed_appeal/reviewer_signoff.md`. Developers and models cannot self-approve this. |
| Held-out legal evaluation | Blocked by review gate | Run only after legal sign-off; retain blinded ratings and errors. |
| Witness factual grounding | Partially implemented | High-novelty live witness answers now receive a bounded retrieved-passage support check, are retried once, and fail closed when unsupported. Calibrate it against a reviewer-labelled adversarial probe set before treating it as a reliable entailment gate. |
| Data governance and institutional use | Not started | Institution defines consent, retention, privacy, accessibility, incident handling, and human supervision before any real-person use. |
| Judicial authority | Not applicable | Only a legally constituted court can decide a real case. This software must not claim that role. |

## Release rule

No version may be called “real-court ready”, “legally correct”, “court
approved”, or equivalent. A release may be called **educational moot-court
practice** only when it truthfully reports which gates above are open.

## Next engineering sequence

1. The 16-case `v0.11` run is done and failed substantive checks (run 4). Rerun
   only against the current `v0.12` set if free-form mode is still being pursued.
2. Add every newly observed failure to the next candidate version and rerun the
   full CI gate.
3. Implement and test a bounded witness-entailment verifier against the fixed
   record; do not use a lexical novelty threshold as a proxy for truth.
4. Freeze the resulting packet, prompts, model settings, datasets, and reports
   under the next planned semantic version.
5. Submit that frozen evidence bundle to the external legal reviewer; only then
   enable the held-out evaluation process.
