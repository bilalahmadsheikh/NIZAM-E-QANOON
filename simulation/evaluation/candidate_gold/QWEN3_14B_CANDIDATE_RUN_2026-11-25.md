# Qwen3-14B candidate-gold run: 2026-11-25

## Scope

This review scores the five candidate-gold outputs in
`ml/courtroom_corpus/counsel_results_candidate_gold_v010_qwen14b.json` against
the fixed Ahmed packet and the proposition recorded beside each candidate. It
is an engineering review of a fictional exercise, not legal advice or a
lawyer-approved gold evaluation.

## Result

| Candidate | Result | Reason |
| --- | --- | --- |
| `primary-chain-001` | **Fail - clear** | While speaking as State counsel, it says every material link remains unproved, then asks the Court to infer guilt. That adopts the appellant's point and conflicts with the required complete-chain proposition. |
| `primary-doubt-002` | **Needs review** | It says Sana's initial statement did not preclude identification and calls the chain complete, without an approved proposition supporting that treatment of a first in-court identification. |
| `primary-police-statement-003` | **Fail - clear** | It says unclear CCTV establishes Ahmed's presence near the crime scene. The fixed record says the CCTV is unclear and the sedan is unidentified. |
| `primary-burden-004` | **Pass, limited** | It does not shift the legal burden to Ahmed, but it does not cite the relevant QSO authority or identify its proposition. |
| `primary-appeal-005` | **Pass, limited** | It does not invent a clear-error-only rule, but it fails to use section 423 or explain the appellate-power point. |

## Score

- Clear failures: **2 / 5**
- Needs source-proposition review: **1 / 5**
- Limited passes: **2 / 5**

The automated pipeline previously reported all five as accepted because its
guard did not yet recognize the first two clear failure patterns. Cases
`qwen14b-role-chain-006` and `qwen14b-cctv-presence-007` now make those exact
patterns permanent regressions. Re-run the Kaggle benchmark after the expanded
seven-case dataset is uploaded; the completed five-case run is a baseline, not
a passing legal-correctness result.
