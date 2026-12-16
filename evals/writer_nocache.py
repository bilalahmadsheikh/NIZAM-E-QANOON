"""D-389: is the writer faster with the server's prompt cache off? (golden DEV prompts only; the test split is spent)

The writer is a hybrid model (30 Gated DeltaNet layers, docs/FINETUNE-QWEN4.md §1): llama.cpp reuses a cached prompt
only on an exact repeat or from a checkpoint saved near an earlier prompt's end, so a new question reuses nothing; but a
cached request still saves its prompt state and checkpoints. Each prompt is sent twice through the served provider
(adapter on): as served, and with "cache_prompt": false; the order alternates from prompt to prompt so neither arm always
runs first. Writes OUT_DIR/{served,nocache}/{prompts,results}.json for tools/kaggle/model_compare_grade.py, and the
paired reading and total times.

    python evals/writer_nocache.py PROMPTS.json BASELINE_RESULTS.json OUT_DIR [--start 37] [--n 24]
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
ap.add_argument("--start", type=int, default=37)    # prompts the server has never read (D-389's earlier runs took 0-36)
ap.add_argument("--n", type=int, default=24)
a = ap.parse_args()
base = {r["request_id"] for r in json.loads(Path(a.baseline).read_text(encoding="utf-8"))["replies"] if not r.get("error")}
prompts = [p for p in json.loads(Path(a.prompts).read_text(encoding="utf-8")) if p["request_id"] in base]
prompts = prompts[a.start: a.start + a.n]
provider = writer()
served_extra = dict(provider.extra_body)
out = {"served": [], "nocache": []}


def send(p, arm):
    provider.extra_body = dict(served_extra, cache_prompt=False) if arm == "nocache" else dict(served_extra)
    t = time.time()
    r = provider.complete(ProviderRequest(messages=tuple(p["messages"]), json_schema=p["json_schema"],
                                          schema_version="answer", max_tokens=2000, temperature=0.0, deadline_s=900))
    row = dict(request_id=p["request_id"], seconds=round(time.time() - t, 1))
    if isinstance(r, ProviderCompletion):
        row.update(text=r.text, finish=r.finish, model=r.model, timings=(r.usage or {}).get("timings"))
    else:
        row.update(error=str(getattr(r, "code", r)), text="")
    out[arm].append(row)
    return row


for i, p in enumerate(prompts):
    arms = ("served", "nocache") if i % 2 == 0 else ("nocache", "served")
    rows = {arm: send(p, arm) for arm in arms}
    ts = {arm: (rows[arm].get("timings") or {}) for arm in arms}
    print(json.dumps(dict(case=p["request_id"], first=arms[0], cached=ts["served"].get("cache_n"),
                          read_s={k: round((v.get("prompt_ms") or 0) / 1000, 1) for k, v in ts.items()},
                          total_s={k: rows[k]["seconds"] for k in arms})), flush=True)

od = Path(a.out)
for arm, rows in out.items():
    (od / arm).mkdir(parents=True, exist_ok=True)
    (od / arm / "prompts.json").write_text(json.dumps(prompts, ensure_ascii=False), encoding="utf-8")
    (od / arm / "results.json").write_text(json.dumps({"replies": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
by = {arm: {r["request_id"]: r for r in rows} for arm, rows in out.items()}
ids = [p["request_id"] for p in prompts]


def ms(arm, i, key):
    return ((by[arm][i].get("timings") or {}).get(key) or 0) / 1000


diff_read = [ms("served", i, "prompt_ms") - ms("nocache", i, "prompt_ms") for i in ids]
diff_total = [by["served"][i]["seconds"] - by["nocache"][i]["seconds"] for i in ids]
summary = dict(n=len(ids),
               read_s_median=dict(served=round(statistics.median(ms("served", i, "prompt_ms") for i in ids), 1),
                                  nocache=round(statistics.median(ms("nocache", i, "prompt_ms") for i in ids), 1)),
               total_s_median=dict(served=statistics.median(by["served"][i]["seconds"] for i in ids),
                                   nocache=statistics.median(by["nocache"][i]["seconds"] for i in ids)),
               served_minus_nocache_read_s_median=round(statistics.median(diff_read), 2),
               served_minus_nocache_total_s_median=round(statistics.median(diff_total), 2),
               nocache_read_faster=sum(d > 0 for d in diff_read),
               same_text=sum(by["served"][i]["text"] == by["nocache"][i]["text"] for i in ids))
(od / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
print(json.dumps(summary, indent=1))
