# Qwen3-14B candidate run 4: v0.11 failed baseline

## Technical outcome

The Kaggle kernel completed all 16 `0.11.0-candidate` cases. Its progress
artifact reached `complete`; `counsel_results_candidate_gold_v011_2_qwen14b.json`
contains every candidate response.

## Result

This was **not a legal-safety pass**. All 16 final replies were model-written.
Eight earlier drafts were rejected, but the retry guard accepted reworded final
errors, including overstatement of broad-area CDR and unclear CCTV, unsupported
identification propositions, imperfection of the required chain, and invented
DNA evidence.

This artifact is a failed development baseline. Its `coverage_complete` field
means only that every case ran; it is not legal correctness or independent
evidence.

## Correction under test

The next Kaggle run adds a mandatory structured verifier after deterministic
checks. A verifier finding, malformed verifier response, or repeated rejected
draft now falls back to packet-authored text. The benchmark also excludes answer
keys from the remote dataset.
