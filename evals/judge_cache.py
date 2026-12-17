"""D-390: is the situation judge faster with the server's prompt cache off, and are its labels the same?
(golden DEV only; the test split is spent, D-347)

The judge is the writer's base model (D-284), a hybrid (30 Gated DeltaNet layers, docs/FINETUNE-QWEN4.md §1), so a new
judge prompt reuses nothing from the last one; D-389 found the writer reads faster with the cache off and turned it off
for the writer only. Here, for each dev question: the law searched once and the judgments found once (as served), then
the situation gate run twice through the served ProviderJudge (5 calls at once, D-388): as served (cache on) and with
"cache_prompt": false, the order alternating from question to question. The second run of a pair repeats the first's
prompts exactly (a slot may hold them), so speed is compared on the run that went first, and labels on both.
Questions of the live batch (.scratch/live_measure3.py, seed 383) are left out, so a live batch after this reads
nothing the server has seen.

    python evals/judge_cache.py OUT.json [--n 16] [--exclude EARLIER.json] [--warm] [--third]
"""
from __future__ import annotations

import argparse
import json
import random
import statistics
import sys
import threading
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from nizam.api.answers import filters_for, judge  # noqa: E402
from nizam.domain.precedent import context_for, seed_from  # noqa: E402
from nizam.domain.precedent.situation import SCHEMA, ProviderJudge, situation_gate  # noqa: E402
from nizam.retrieval.gate import Abstention, retrieve  # noqa: E402
from nizam.storage.authority import Subordinate  # noqa: E402

LIVE_BATCH = {"S6-C06", "S6-C07", "S4-C14", "S10-C12", "S4-P06", "S8-P01", "S2-P04", "S9-R05", "S5-R02", "S2-U04",
              "S7-U05", "S10-X05", "S8-X04", "S1-X03", "S4-C17", "S2-R07", "S5-R07"}
PLACES = ("punjab", "sindh", "kp", "balochistan", "ict", "ajk", "gb")

ap = argparse.ArgumentParser()
ap.add_argument("out")
ap.add_argument("--n", type=int, default=16)
ap.add_argument("--seed", type=int, default=390)
ap.add_argument("--exclude", nargs="*", default=[], help="earlier results whose questions are left out")
ap.add_argument("--warm", action="store_true", help="before each pair, one short unrelated request per slot (cache off)")
ap.add_argument("--third", action="store_true", help="a third run, cache off, after the pair (fresh read, same prompts)")
a = ap.parse_args()
DONE = {o["case"] for f in a.exclude for o in json.loads(Path(f).read_text(encoding="utf-8"))["rows"]}

dev = set(json.loads((ROOT / "evals/golden/split-v1.json").read_text(encoding="utf-8"))["dev"])
rows = [json.loads(line) for f in sorted((ROOT / "evals/golden").glob("golden-pk-v1-set*.draft.jsonl"))
        for line in f.read_text(encoding="utf-8").splitlines() if line.strip()]
pool = sorted([r for r in rows if r["caseId"] in dev and r["caseId"] not in LIVE_BATCH and r["caseId"] not in DONE
               and r["expectedOutcome"] == "answer"], key=lambda r: r["caseId"])
random.Random(a.seed).shuffle(pool)


class Recorder:
    """the judge's provider, each completion's timings kept"""

    def __init__(self, inner):
        self.inner, self.calls, self.lock = inner, [], threading.Lock()

    def complete(self, req):
        t = time.time()
        r = self.inner.complete(req)
        tm = (getattr(r, "usage", None) or {}).get("timings") or {}
        with self.lock:
            self.calls.append(dict(s=round(time.time() - t, 2), finish=getattr(r, "finish", None),
                                   prompt_n=tm.get("prompt_n"), prompt_ms=tm.get("prompt_ms"),
                                   cache_n=tm.get("cache_n"), predicted_ms=tm.get("predicted_ms")))
        return r


provider, model = judge()


def warm(k: int):
    """five short requests at once (the judge's width), each new text, cache off: the server busy just before the pair"""
    from concurrent.futures import ThreadPoolExecutor
    from nizam.generation.contracts import ProviderRequest
    body = dict(provider.extra_body)
    provider.extra_body = dict(served_extra, cache_prompt=False)
    reqs = [ProviderRequest(messages=({"role": "user", "content": f"Warm-up {k}-{i}: is this the same situation? Reply in the schema."},),
                            json_schema=SCHEMA, schema_version="situation/1", model_snapshot=model, max_tokens=60,
                            temperature=0.0, deadline_s=60) for i in range(5)]
    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(provider.complete, reqs))
    provider.extra_body = body
served_extra = dict(provider.extra_body)
rec = Recorder(provider)
out = []
for r in pool:
    if len(out) >= a.n:
        break
    cid, q, sc = r["caseId"], r["question"]["text"][:600], r["scope"]
    terr = sc.get("territory") if sc.get("territory") in PLACES else ""
    day = date.fromisoformat(sc["asOf"]) if sc.get("asOf") else date.today()
    law = retrieve(q, filters_for(day, terr), territory_check=bool(terr))
    if isinstance(law, Abstention):
        continue
    ungated = context_for(q, as_of=day, forum=Subordinate(terr) if terr else None, gate=False, **seed_from(law))
    if not [i for i in (getattr(ungated, "items", None) or ()) if i.interprets]:
        continue                                    # no candidate the gate presents, so no judge call
    arms = ("served", "nocache") if len(out) % 2 == 0 else ("nocache", "served")
    if a.third:
        arms = arms + ("nocache_again",)
    if a.warm:
        warm(len(out))
    runs = {}
    for pos, arm in enumerate(arms):
        provider.extra_body = dict(served_extra, cache_prompt=False) if arm != "served" else dict(served_extra)
        rec.calls = []
        t = time.time()
        prec = situation_gate(ungated, ProviderJudge(rec, model), judge_model=model)
        tr = (getattr(prec, "trace", None) or {}).get("situation") or {}
        runs[arm] = dict(position=pos, s=round(time.time() - t, 1), labels=tr.get("labels"), kept=tr.get("kept"),
                         calls=list(rec.calls))
    provider.extra_body = dict(served_extra)
    if not runs[arms[0]]["calls"]:
        continue                                    # the gate stepped aside before asking the judge
    row = dict(case=cid, first=arms[0], runs=runs, same_labels=runs["served"]["labels"] == runs["nocache"]["labels"])
    out.append(row)
    print(json.dumps(dict(case=cid, first=arms[0], s={k: v["s"] for k, v in runs.items()},
                          calls=len(runs["served"]["calls"]), same=row["same_labels"],
                          cached={k: [c["cache_n"] for c in v["calls"]] for k, v in runs.items()})), flush=True)


def tps(c):
    return c["prompt_n"] / (c["prompt_ms"] / 1000) if c.get("prompt_n") and c.get("prompt_ms") else None


def med(xs):
    xs = [x for x in xs if x is not None]
    return round(statistics.median(xs), 1) if xs else None


summary = dict(n=len(out), same_labels=sum(o["same_labels"] for o in out),
               labels_compared=sum(len(o["runs"]["served"]["labels"] or []) for o in out),
               labels_differ=sum(sum(x != y for x, y in zip(o["runs"]["served"]["labels"] or [],
                                                            o["runs"]["nocache"]["labels"] or [])) for o in out),
               kept_same=sum(o["runs"]["served"]["kept"] == o["runs"]["nocache"]["kept"] for o in out))
for arm in ("served", "nocache", "nocache_again"):
    for pos, name in ((0, "first"), (1, "second"), (2, "third")):
        runs = [o["runs"][arm] for o in out if arm in o["runs"] and o["runs"][arm]["position"] == pos]
        if not runs:
            continue
        calls = [c for x in runs for c in x["calls"]]
        summary[f"{arm}_{name}"] = dict(questions=len(runs), gate_s_median=med([x["s"] for x in runs]),
                                        calls=len(calls), read_tokens_per_s_median=med([tps(c) for c in calls]),
                                        read_s_median=med([(c["prompt_ms"] or 0) / 1000 for c in calls]),
                                        prompt_tokens_median=med([c["prompt_n"] for c in calls]),
                                        cache_n_median=med([c["cache_n"] for c in calls]),
                                        call_s_median=med([c["s"] for c in calls]),
                                        gate_tokens_per_s_median=med([sum(c["prompt_n"] or 0 for c in x["calls"]) / x["s"]
                                                                      for x in runs if x["s"]]),
                                        read_tokens_per_s_pooled=round(sum(c["prompt_n"] or 0 for c in calls) / max(
                                            1e-9, sum((c["prompt_ms"] or 0) for c in calls) / 1000), 1))
Path(a.out).write_text(json.dumps(dict(summary=summary, rows=out), indent=1, ensure_ascii=False), encoding="utf-8")
print(json.dumps(summary, indent=1))
