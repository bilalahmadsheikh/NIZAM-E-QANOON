# Witness-answer grounding — investigation outcomes

Follows the live-AI hearing review. Covers two grounding weaknesses in the witness
`ASK_QUESTION` path (`app/trial.py`, `app/case_rag.py`). Calibrated against real
`gemini-3.6-flash` and `qwen3:4b` output on 2026-09-11.

Legal correctness of witness testimony still needs the packet reviewer. **Live-AI
hearing quality is not marked complete.**

---

## CONCERN 2 — off-topic questions bypassed the unsupported-answer guard — FIXED

### Was

`CaseRag.retrieve` set `relevant=True` whenever any chunk had nonzero lexical
overlap. `score = 3·|exact ∩| + |expanded ∩|`, so one interrogative-filler
collision ("show", "that", "evening") was enough. Measured on the loaded packet:
"What was the weather like that evening?", "How tall is the building?" and
"Tell me about your children." all returned `relevant=True`, so the strict branch
in `_validate_witness_reply` (`if not relevant …`) never ran and the model was
free to free-form a "not in the record" answer that nothing checked.

### Fix

1. `CaseRag.retrieve` now requires a returned passage to share a **content term**
   (`len ≥ 3`, not in the new `_generic_terms` filler list) or a synonym-expansion
   hit. Verified: the four canonical witness topics stay `relevant=True`; a set of
   plainly off-topic questions now return `relevant=False`.
2. `_validate_witness_reply`'s unsupported branch was `answer must equal the exact
   canonical string`. A small local model rarely reproduces it byte-for-byte, so
   correctly routing more questions to `relevant=False` was turning into HTTP 503s
   (`qwen3:4b` did exactly this in the smoke run). It now only requires
   `answerable=False`; `_witness_reply` substitutes the backend-owned
   `UNSUPPORTED_WITNESS_ANSWER` for display. A model that answers an unsupported
   question (`answerable=True`) still fails.

Tests: `test_off_topic_questions_are_not_marked_relevant`,
`test_case_retrieval_is_case_scoped_for_witness_topics` (now CWD-independent),
`test_unsupported_witness_question_is_explicit_and_persisted` (unchanged).

### Residual — partially fixed 2026-09-12

The documented "smallest intervention" below was implemented: `CaseRag._stop_entities`
(`building`, `car`, `road`, `street`, `storeroom`) and `_stop_entities`-check
`_attribute_words` (`tall`, `height`, `colour`/`color`, `make`, `model`, `old`, `long`,
`far`, `big`, `size`, `weight`, `which`). When every on-topic match is a bare
stop-entity term — no synonym hit, no other distinctive content word — **and** the
question itself asks for an attribute/identity, `retrieve` now returns
`relevant=False`. "How tall is the building?" is fixed:
`test_named_entity_question_with_attribute_word_is_not_marked_relevant` (`tests/test_trial_api.py`).

This is keyword-only and intentionally narrow, exactly as scoped: it does not cover
every named-entity question, only ones carrying an explicit attribute/identity word.
"What car do you drive?" is **not** caught (no "which"/"tall"/"colour"-class word present)
and still reads as on-topic — this was flagged as out of scope for the cheap fix, not an
oversight. The model still self-declines these in practice (observed), and Concern 1's
monitor signal covers a fabricated answer. A full fix for the remaining cases still
belongs with the NLI work below.

---

## CONCERN 1 — witness answers can add ungrounded detail — INVESTIGATED, partial mitigation, still open

### Symptom

`gemini-3.6-flash`, question about identification, answered: *"In my Section 161
CrPC statement, I recorded that poor lighting prevented me from making a facial
identification…"* — a fabricated procedural provenance. `_validate_witness_reply`
checks citation IDs and format, not whether the content is entailed by the passage.

### What was tried and rejected

A lexical gate: reject an answer with more than *N* significant words
(`len ≥ 4`, 4-char-prefix match to absorb inflection) absent from both the passages
and the question. Calibrated against real output:

| answer | novel-term count | note |
|---|---|---|
| faithful CDR paraphrase ("…do not pinpoint … they only show that between 7:58 p.m. …") | **4** (`only, pinpoint, show, they`) | must pass |
| honest identification paraphrase | 2 | must pass |
| the "Section 161 CrPC / duty magistrate / investigating inspector" fabrication | **5** (`duty, inspector, investigating, magistrate, stopped`) | should fail |
| `qwen3:4b` identification answer | 2 (`agreed, initial`) | must pass |

The fabrication (5) sits **below** a faithful paraphrase's worst case, and the
subtle "Section 161" version reuses record vocabulary and scores even lower. **No
threshold separates paraphrase from fabrication.** A budget of 3 rejected a real
faithful answer; a budget of 6 let the fabrication through. The gate was removed.

### Shipped instead

1. **Prompt hardening** (`_witness_reply` system prompt): *"Do not describe how,
   where, or to whom you gave a statement, and do not name police procedures,
   ranks, documents, or dates that are not quoted in retrieved_passages."*
2. **Monitor signal**: `_ungrounded_terms` is computed on every reply and recorded
   on `trial.witness.generation.validated` as `ungrounded_term_count` /
   `ungrounded_terms`. Non-blocking — for offline review and drift detection, and
   for a legal rater to spot-check flagged answers.

### Shipped follow-up — bounded record-support check

Answers with four or more ungrounded significant terms now receive one
same-provider `RecordSupportCheckData` pass against the retrieved passages
only. A negative response becomes a validator failure, so the existing bounded
retry asks the witness model to correct itself once; a second unsupported answer
is withheld with the existing visible retry error. Unit tests cover a faithful
answer passing and fabricated procedural provenance being withheld.

This is a conservative mitigation, not a proof of truth: the same model can be
wrong in both generation and checking. It must be calibrated against a
reviewer-labelled adversarial set before it is used as a formal legal-quality
gate.

### Still open — needs independent validation

Reliable detection requires **sentence-level entailment** of each answer clause
against the retrieved passages and calibration against independently labelled
answers. The shipped checker is an LLM-as-checker with the passages as the only
allowed evidence; it is a modelling component, not an independently validated
oracle. Scope calibration with the packet reviewer, who must in any case check
witness-answer accuracy before this module is called done.

---

---

## Remaining AI work — failure taxonomy and the smallest evidence-backed intervention

Retained reproduction set: `service/witness_grounding_probes.json` (5 probes, sanitised
interactive-dev output — **not** the barred baseline/held-out sets). Separated by the layer that
fails:

### Retrieval layer — `CaseRag.retrieve`

- **Symptom:** off-topic question that names a real record entity ("how tall is the building?",
  "what car do you drive?") returns `relevant=True`, so the enforced unsupported-answer path is
  skipped. Clean off-topic ("weather", "raining") is already fixed by the `_generic_terms` gate.
- **Smallest intervention (no semantics):** additionally require the matched content term to be
  *distinctive* — present in at most half of the index chunks — and require the top chunk score to
  clear a small floor (e.g. `>= 6`, one exact multi-term or synonym-dense hit). "building" appears
  in only 1–2 chunks so this alone will not fix it; pair it with a short **stop-entity list**
  (building, car, road, street, storeroom) that only counts when the question also contains a
  measurement/identity word ("how tall", "which", "what colour"). Cheap, unit-testable against the
  four canonical topics + the probe set. Evidence: measured scores in `WITNESS_GROUNDING_FOLLOWUPS`
  Concern 2 table.

### Generation layer — the model adds unsupported content

- **Symptom:** `gen-unsupported-provenance` probe. Lexical novelty cannot separate this from a
  faithful paraphrase (`gen-faithful-must-pass`, novelty 4 ≥ the fabrication's 3–5).
- **Smallest intervention (two weak signals, neither trusted alone):** keep the non-blocking
  `ungrounded_term_count`; when it is `>= K` (K from calibration, ~4), make **one** cheap
  same-provider check — "Is every factual statement in ANSWER supported by PASSAGES? Reply yes/no
  and name the first unsupported clause." — and reject only if that check says no. This runs on the
  small fraction of answers the lexical signal flags, so cost is bounded. It is **not** a
  standalone entailment model and is **not** lexical-only; it still needs (a) K calibrated on a
  retained labelled set and (b) the checker prompt reviewed by the legal reviewer, who must inspect
  witness-answer accuracy regardless.

### Validation layer — `_validate_witness_reply` — retry shipped 2026-09-12

- The validators (citation ⊆ retrieved, sentence count, no legal conclusion, `answerable` on
  irrelevant) are **correct**. `val-ollama-citation` is the guard working — a `qwen3:4b` citation
  slip → HTTP 503.
- **Shipped:** `TrialStore._witness_reply` now catches `PacketError` from `_validate_witness_reply`
  and re-prompts the same model **once**, appending the specific violation message to the system
  prompt ("Your previous answer was rejected for this reason: …"). A 503 is only surfaced if the
  retry also fails (any exception type). Bounded to one retry, provider-agnostic (uses the existing
  `LLMClient.generate` interface), does not weaken any guard — the retried answer still goes through
  the same `_validate_witness_reply` call.
- Tests: `test_witness_validator_rejection_is_retried_once_before_failing` (fake client fails
  validation on call 1, succeeds on call 2 — asserts `calls == 2` and the second answer is used)
  and `test_witness_retry_still_fails_after_a_second_bad_answer` (fake client always fails — asserts
  exactly `calls == 2`, a 503, and no state mutation) in `tests/test_trial_api.py`.

### Gate

None of the above may run the frozen `judge_v0`/`judge_v1` baseline or the held-out probes — those
stay barred until `legal/cases/ahmed_appeal/reviewer_signoff.md` is approved. Calibration uses the
retained interactive-dev probe set only.

---

## Note

`CaseRag` and the trial changes are part of the same uncommitted working set as the
rest of the witness path (`git status: ?? simulation/service/app/case_rag.py`).
Fold these into that batch.
