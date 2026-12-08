# Frozen-request reproducibility

## Scope

This is a pre-baseline engineering check, not a legal rating and not part of the held-out comparison. Legal review remains pending. One identical packet-grounded request was sent five times to each prompt version using `qwen3:4b` at digest `359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7`, temperature `0.0`, seed `2472026`, and token limit `500`.

Every JSONL row retains the request, response, HTTP status, elapsed time, model/config fields, Git SHA, dirty-worktree flag, and SHA-256 hashes for the prompt, config, and packet.

## Results

| Version | Successful runs | Unique response texts | Timing |
|---|---:|---:|---|
| `judge_v0` | 5/5 | 2 | 35.687-164.618 s; median 35.943 s |
| `judge_v1` | 5/5 | 2 | 32.089-182.151 s; median 32.594 s |

Each version produced two response texts. In both files, the cold first response differs from the four byte-identical warmed responses. The variation is retained rather than hidden. Every response accepted the record-supported CDR limitation, kept the State's burden active, and asked a focused appellate question.

The 165-182-second first call for each exact prompt demonstrates a prompt-specific warm-up cost on the current hardware. Demonstrations should warm both exact prompt versions and retain the warm-up outputs.

## Artifacts

- `evaluation/reproducibility/judge_v0.jsonl`
- `evaluation/reproducibility/judge_v1.jsonl`
- `evaluation/FREEZE_MANIFEST.json`
- Earlier failed and intermediate development attempts remain beside the final files and are not baseline-eligible.
