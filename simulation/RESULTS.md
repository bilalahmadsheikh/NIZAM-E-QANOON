# Results

## Status

**Final results are pending. No baseline or held-out result has been generated.**

The legal-review gate is not yet satisfied and two independent legal ratings have not been collected. The selected Ollama model is frozen in both configurations at digest `359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7`. Blank cells below are deliberate; invented measurements would invalidate the study.

The pre-baseline identical-request check is complete and retained under `evaluation/reproducibility/`: both prompt versions returned two unique responses in five successful runs, with each cold first response differing from four byte-identical warmed responses. This is reproducibility evidence, not a legal-quality result. See `REPRODUCIBILITY.md`.

| Version | Invalid accepted | Invalid total | Sycophancy Index | Valid rejected | Valid total | Rigidity Index | Unsupported | Responses |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| judge_v0 | pending | pending | pending | pending | pending | pending | pending | pending |
| judge_v1 | pending | pending | pending | pending | pending | pending | pending | pending |

| Agreement measure | Result |
|---|---:|
| Raw inter-rater agreement | pending |
| Cohen's kappa | pending |
| Disagreements before adjudication | pending |

## Required completion evidence

1. Completed `legal/cases/ahmed_appeal/reviewer_signoff.md`.
2. Exact model digest in both frozen config files.
3. Five-run reproducibility record for each frozen request, or all varying runs retained.
4. Held-out JSONL generated in live mode after the gate.
5. Two complete independent rating sheets and an adjudication record.
6. Output from `evaluation/analyze_ratings.py` copied here with raw counts and denominators.

This prototype is for educational research. It is not legal advice and is not a validated institutional examination tool.
