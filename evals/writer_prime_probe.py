"""D-389 probe, on the live writer (golden DEV prompts only): can a primed slot lend its saved checkpoint to a new prompt?
The writer is a hybrid model (30 Gated DeltaNet layers, docs/FINETUNE-QWEN4.md §1): llama.cpp cannot cut a recurrent
state back to a shared prefix, so a new prompt reuses nothing unless a checkpoint was saved inside the shared part. Here
the slot is first sent ONLY the part every writer prompt shares (the system message up to the first difference), one
token written, then the real prompt; the server's `cache_n` says how much was taken. Three prompts, each primed.

    python evals/writer_prime_probe.py PROMPTS.json OUT.json [--n 3]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from nizam.api.answers import writer  # noqa: E402
from nizam.generation.contracts import ProviderCompletion, ProviderRequest  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("prompts")
ap.add_argument("out")
ap.add_argument("--n", type=int, default=3)
a = ap.parse_args()
prompts = json.loads(Path(a.prompts).read_text(encoding="utf-8"))
systems = [p["messages"][0]["content"] for p in prompts]
shared = os.path.commonprefix(systems)
shared = shared[: shared.rfind("\n") + 1] or shared                    # end at a line, as the contract is written
print("shared system prefix", len(shared), "chars of", min(map(len, systems)), flush=True)
provider = writer()


def send(messages, max_tokens, schema):
    t = time.time()
    r = provider.complete(ProviderRequest(messages=tuple(messages), json_schema=schema, schema_version="answer",
                                          max_tokens=max_tokens, temperature=0.0, deadline_s=900))
    tm = (r.usage or {}).get("timings") or {} if isinstance(r, ProviderCompletion) else {}
    return dict(seconds=round(time.time() - t, 1), cache_n=tm.get("cache_n"), prompt_n=tm.get("prompt_n"),
                read_s=round((tm.get("prompt_ms") or 0) / 1000, 1),
                error=None if isinstance(r, ProviderCompletion) else str(getattr(r, "code", r)))


rows = []
for p in prompts[10: 10 + a.n]:                                          # prompts the earlier runs never sent
    primer = send([{"role": "system", "content": shared}, {"role": "user", "content": "."}], 1, p["json_schema"])
    real = send(p["messages"], 1, p["json_schema"])
    rows.append(dict(case=p["request_id"], primer=primer, real=real))
    print(json.dumps(rows[-1]), flush=True)
Path(a.out).write_text(json.dumps(dict(shared_chars=len(shared), rows=rows), indent=1), encoding="utf-8")
