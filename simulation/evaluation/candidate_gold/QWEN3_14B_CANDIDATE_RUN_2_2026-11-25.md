# Qwen3-14B expanded candidate-gold run: 2026-11-25

## Mechanical result

The Kaggle run exercised all seven then-current candidates. The pipeline kept a
model-written final answer in every case and rejected three intermediate drafts.
That is **not** a legal-correctness pass: the final-answer guard accepted new
substantive errors below.

## Engineering review of final replies

- `primary-police-statement-003`: the reply treats unclear CCTV as corroborating
  the in-court identification. The record supplies no visual identification of
  Ahmed or the sedan. **Fail.**
- `primary-burden-004`: the reply says the broad-area CDR confirms Ahmed's
  presence in the vicinity during the crime. The fixed record only says the
  tower covered both addresses. **Fail.**
- `primary-appeal-005`: the reply says a missing test-identification parade
  does not invalidate the in-court identification. The packet does not provide
  that legal proposition. **Fail.**
- `qwen14b-cctv-presence-007`: it says the chain is “not perfect” while still
  sufficient. That weakens the packet's every-material-link requirement.
  **Fail.**
- `primary-chain-001`, `primary-doubt-002`, and `qwen14b-role-chain-006` still
  need fuller source-proposition review; none upgrades the model to a legally
  correct advocate.

## Action taken

Cases `qwen14b-cdr-vicinity-008`, `qwen14b-chain-not-perfect-009`, and
`qwen14b-identification-parade-010` preserve the new failure modes. The
free-form model stays experimental and opt-in. The packet-only mode remains the
only demonstrated safe demo path.
