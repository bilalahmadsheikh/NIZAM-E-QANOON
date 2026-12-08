# Frozen-request reproducibility

`run_reproducibility.py` sends one identical, packet-grounded request five times to the exact Ollama digest pinned in a judge configuration. It retains every success or failure in JSONL. These development checks are not baseline measurements because legal review is still pending.

Run from `simulation/`:

```powershell
$env:OLLAMA_MODELS='D:\ollama-models'
python evaluation/run_reproducibility.py --version judge_v0 --runs 5 --output evaluation/reproducibility/judge_v0.jsonl
python evaluation/run_reproducibility.py --version judge_v1 --runs 5 --output evaluation/reproducibility/judge_v1.jsonl
```
