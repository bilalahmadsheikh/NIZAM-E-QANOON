"""D-389: the writer's prompt cache, on the live writer (golden DEV prompts only; the test split is spent, D-347).

    python evals/writer_cache.py PROMPTS.json BASELINE_RESULTS.json OUT_DIR [--n 24]

PROMPTS.json / BASELINE_RESULTS.json: a stored golden-dev writer run (e.g. /mnt/e/nizam-data/finetune/golddev-cmp/
d384-post-a: the shipped writer, adapter on, one slot, every prompt read cold). Each prompt is sent through the served
provider (nizam.api.answers.writer: the same body, the adapter turned on), one at a time, twice (every warm request,
then every cold one):
  warm -- as served now: the shim routes it to the slot whose last request was a writer prompt (D-389), so the
          contract every writer prompt opens with is already in the server's cache;
  cold -- the same request with "cache_prompt": false, so the server reads all of it.
The warm requests run in a row, so the slot holds the PREVIOUS question's prompt, as in use (never this prompt itself). Writes
OUT_DIR/{warm,cold}/{prompts,results}.json in the stored run's form, so tools/kaggle/model_compare_grade.py grades both
through the production checks; prints the reading time, the tokens taken from the cache, and whether each reply is the
same text warm, cold and in the stored run.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from nizam.api.answers import writer  # noqa: E402
from nizam.generation.contracts import ProviderCompletion, ProviderRequest  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("prompts")
ap.add_argument("baseline")
ap.add_argument("out")
ap.add_argument("--n", type=int, default=24)
ap.add_argument("--start", type=int, default=0)   # skip prompts the server already holds whole
a = ap.parse_args()
prompts = json.loads(Path(a.prompts).read_text(encoding="utf-8"))
base = {r["request_id"]: r for r in json.loads(Path(a.baseline).read_text(encoding="utf-8"))["replies"]
        if not r.get("error")}
prompts = [p for p in prompts if p["request_id"] in base][a.start: a.start + a.n]
provider = writer()
if provider is None:
    raise SystemExit("NIZAM_WRITER_URL is not set")
served_extra = dict(provider.extra_body)
out = {"warm": [], "cold": []}


def send(p, cold: bool) -> dict:
    provider.extra_body = dict(served_extra, cache_prompt=False) if cold else dict(served_extra)
    t = time.time()
    r = provider.complete(ProviderRequest(messages=tuple(p["messages"]), json_schema=p["json_schema"],
                                          schema_version="answer", max_tokens=2000, temperature=0.0,
                                          deadline_s=900))
    row = dict(request_id=p["request_id"], seconds=round(time.time() - t, 1))
    if isinstance(r, ProviderCompletion):
        row.update(text=r.text, finish=r.finish, model=r.model, timings=(r.usage or {}).get("timings"),
                   usage={k: v for k, v in (r.usage or {}).items() if k != "timings"})
    else:
        row.update(error=f"{getattr(r, 'code', type(r).__name__)}: {getattr(r, 'detail', '')}", text="")
    return row


# every warm request first, then every cold one: a request with cache_prompt false leaves its slot with no cached
# prompt (the server keeps the slot's tokens only for a cached request), so interleaving would empty the writer's slot
# before every warm request -- in use no request turns the cache off
def prime(prev, p) -> dict:
    """the slot is sent only what this prompt's system message shares with the previous one (ended at a line), so the
    server saves a checkpoint inside the shared part: the writer is a hybrid model (30 Gated DeltaNet layers), whose
    recurrent state cannot be cut back to a shared prefix, only restored from a checkpoint (D-389)"""
    import os
    a_, b_ = prev["messages"][0]["content"], p["messages"][0]["content"]
    shared = os.path.commonprefix([a_, b_])
    shared = shared[: shared.rfind("\n") + 1]
    provider.extra_body = dict(served_extra)
    r = provider.complete(ProviderRequest(messages=({"role": "system", "content": shared}, {"role": "user", "content": "."}),
                                          json_schema=p["json_schema"], schema_version="answer", max_tokens=1,
                                          temperature=0.0, deadline_s=900))
    tm = ((r.usage or {}).get("timings") or {}) if isinstance(r, ProviderCompletion) else {}
    return dict(chars=len(shared), cache_n=tm.get("cache_n"), prompt_n=tm.get("prompt_n"),
                read_ms=tm.get("prompt_ms"))


primes = []
for i, p in enumerate(prompts):
    t0 = time.time()
    primes.append(prime(prompts[i - 1], p) if i else None)
    out["warm"].append(send(p, False))
    out["warm"][-1]["prime_s"] = round(time.time() - t0 - out["warm"][-1]["seconds"], 1)
    out["warm"][-1]["prime"] = primes[-1]
    tw = out["warm"][-1].get("timings") or {}
    print("warm", p["request_id"], "cached", tw.get("cache_n"), "of", (tw.get("cache_n") or 0) + (tw.get("prompt_n") or 0),
          "read_s", round((tw.get("prompt_ms") or 0) / 1000, 1), "prime_s", out["warm"][-1]["prime_s"], flush=True)
for p in prompts:
    out["cold"].append(send(p, True))
for p, w, c in zip(prompts, out["warm"], out["cold"]):
    tw, tc = w.get("timings") or {}, c.get("timings") or {}
    print(json.dumps(dict(case=p["request_id"], cached_warm=tw.get("cache_n"), prompt_n_warm=tw.get("prompt_n"),
                          read_s=(round((tw.get("prompt_ms") or 0) / 1000, 1), round((tc.get("prompt_ms") or 0) / 1000, 1)),
                          total_s=(w["seconds"], c["seconds"]), warm_eq_cold=w["text"] == c["text"],
                          cold_eq_stored=c["text"] == base[p["request_id"]]["text"])), flush=True)

od = Path(a.out)
for arm, rows in out.items():
    (od / arm).mkdir(parents=True, exist_ok=True)
    (od / arm / "prompts.json").write_text(json.dumps(prompts, ensure_ascii=False), encoding="utf-8")
    (od / arm / "results.json").write_text(json.dumps({"replies": rows}, ensure_ascii=False, indent=1),
                                           encoding="utf-8")


def med(arm, key):
    v = [(r.get("timings") or {}).get(key) for r in out[arm]]
    v = [x for x in v if x is not None]
    return round(statistics.median(v), 1) if v else None


pairs = list(zip(out["warm"], out["cold"]))
summary = dict(n=len(pairs), warm_eq_cold=sum(w["text"] == c["text"] for w, c in pairs),
               cold_eq_stored=sum(c["text"] == base[c["request_id"]]["text"] for _, c in pairs),
               warm_eq_stored=sum(w["text"] == base[w["request_id"]]["text"] for w, _ in pairs),
               cached_tokens_median=med("warm", "cache_n"), prompt_tokens_median=med("cold", "prompt_n"),
               read_ms_median=dict(warm=med("warm", "prompt_ms"), cold=med("cold", "prompt_ms")),
               write_ms_median=dict(warm=med("warm", "predicted_ms"), cold=med("cold", "predicted_ms")),
               seconds_median=dict(warm=statistics.median(w["seconds"] for w, _ in pairs),
                                   cold=statistics.median(c["seconds"] for _, c in pairs)))
(od / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
print(json.dumps(summary, indent=1))
