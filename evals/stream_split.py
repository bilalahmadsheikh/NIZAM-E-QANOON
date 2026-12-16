"""D-389, on the live GPU service (golden DEV only):

  S. the encoder's own high-priority stream. A load thread keeps the second reranker copy (card 0, the encoder's card)
     busy with chooser-sized batches while questions are encoded; arms: idle, load on the shared default stream (the
     old service), load on own streams (the new one). Reports encode time per arm and that the vectors are the same
     in every arm (largest absolute difference).
  P. the split: law ranking's 50 sections scored on one card (as served) against the same 50 split by length between
     the two copies, the halves at once. Per question: scores against the served ones, the bundle's order, the gate's
     features and decision (served calibration, tau unchanged), and the time. Also, on the first `--n-card` questions,
     the same 50 as one batch on the second copy (does the other card give the same numbers for the same batch?)
     and the two halves in turn on the first copy (does a different batch give the same numbers on the same card?).

    python evals/stream_split.py FEATURES.json OUT.json [--n-law 60] [--n-card 10] [--n-encode 20]
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import statistics
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "evals"))
from gate_features import all_cases  # noqa: E402

from nizam.retrieval import gate as G  # noqa: E402
from nizam.retrieval.candidates import candidates  # noqa: E402
from nizam.retrieval.query import parse  # noqa: E402
from nizam.retrieval.rerank import SLATE_WINDOWS, _load, rerank  # noqa: E402
from nizam.storage.lexical import Filters  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("features")
ap.add_argument("out")
ap.add_argument("--n-law", type=int, default=60)
ap.add_argument("--n-card", type=int, default=10)
ap.add_argument("--n-encode", type=int, default=20)
a = ap.parse_args()
feats = json.loads(Path(a.features).read_text(encoding="utf-8"))["cases"]
URL, TOKEN = os.environ["NIZAM_GPU_RERANKER_URL"], os.environ["NIZAM_GPU_TOKEN"]
OUT = Path(a.out)
out: dict = {}


def post(path, body, timeout=300):
    req = urllib.request.Request(URL + path, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "Authorization": "Bearer " + TOKEN})
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read())


h = json.loads(urllib.request.urlopen(urllib.request.Request(URL + "/health", headers={
    "Authorization": "Bearer " + TOKEN}), timeout=60).read())
out["health"] = {k: h.get(k) for k in ("encoder", "reranker", "reranker_second")}
print("health", json.dumps(out["health"])[:600], flush=True)
dev = [d for d in all_cases("dev") if d["caseId"] in feats and "gpu" in feats[d["caseId"]]["modes"]]

# ---- S. the encoder's stream ---------------------------------------------------------------------------------------
TEMPLATE = json.loads(Path(os.environ["NIZAM_GPU_ENCODER_DIR"], "encoder.json").read_text(encoding="utf-8"))[
    "query_template"]                                  # the client's own template (nizam.inference.remote)
qs = [TEMPLATE.format(q=" ".join(d["question"]["text"].split())) for d in dev[: a.n_encode]]
load_texts = [("Given a question, judge whether the paragraph applies. " + d["question"]["text"] + " ") * 30
              for d in dev[:30]]                       # ~30 texts of ~2,000+ characters: a chooser-sized request
stop = threading.Event()


def load(stream):
    while not stop.is_set():
        post("/rerank", {"query": "q", "texts": load_texts, "lane": "second", "stream": stream})


def encode_all(stream):
    times, vecs = [], []
    for q in qs:
        t = time.perf_counter()
        r = post("/v1/embeddings", {"input": [q], "stream": stream})
        times.append(round(time.perf_counter() - t, 2))
        vecs.append(r["data"][0]["embedding"])
    return times, vecs


arms = {}
arms["idle"] = encode_all("own")
for name, stream in (("load_shared", "shared"), ("load_own", "own")):
    stop.clear()
    th = threading.Thread(target=load, args=(stream,), daemon=True)
    th.start()
    time.sleep(3)
    arms[name] = encode_all(stream)
    stop.set()
    th.join()
ref = arms["idle"][1]
out["stream"] = {name: dict(median_s=statistics.median(t), max_s=max(t), times=t,
                            max_abs_diff_vs_idle=max(max(abs(x - y) for x, y in zip(v, r)) for v, r in zip(vs, ref)))
                 for name, (t, vs) in arms.items()}
print("S", json.dumps({k: {x: v[x] for x in v if x != "times"} for k, v in out["stream"].items()}), flush=True)
OUT.write_text(json.dumps(out, indent=1), encoding="utf-8")

# ---- P. the split --------------------------------------------------------------------------------------------------
real = _load("gpu")
cal = G.calibration()


class Recorder:
    supports_lane = True

    def __init__(self):
        self.last = None
        self.info = real.info                          # rerank() reads the device and passage size from it

    def score(self, question, passages, instruction=None, lane=None):
        t = time.perf_counter()
        s = real.score(question, passages, instruction=instruction)
        self.last = (question, list(passages), instruction, s, time.perf_counter() - t)
        return s


def split_scores(question, passages, instruction):
    order = sorted(range(len(passages)), key=lambda i: len(passages[i]))
    half = len(order) // 2
    lo, hi = order[:half], order[half:]
    t = time.perf_counter()
    with ThreadPoolExecutor(2) as pool:
        f1 = pool.submit(real.score, question, [passages[i] for i in lo], instruction=instruction, lane="first")
        f2 = pool.submit(real.score, question, [passages[i] for i in hi], instruction=instruction, lane="second")
        s1, s2 = f1.result(), f2.result()
    took = time.perf_counter() - t
    s = [0.0] * len(passages)
    for i, v in zip(lo, s1):
        s[i] = v
    for i, v in zip(hi, s2):
        s[i] = v
    return s, took


def with_scores(rr, base_scores, new_scores):
    """the served result with the split's scores put in place of the served ones, reordered as rerank orders"""
    by = {b: n for b, n in zip(base_scores, new_scores)}
    cands = [c if c.rerank_score is None else c.__class__(**{**c.__dict__, "rerank_score": by.get(c.rerank_score,
                                                                                                    c.rerank_score)})
             for c in rr.candidates]
    head = sorted([c for c in cands if c.rerank_score is not None], key=lambda c: -c.rerank_score)
    rest = [c for c in cands if c.rerank_score is None]
    r2 = copy.copy(rr)
    r2.candidates = head + rest
    return r2


def decide(rr):
    mode, m = G.mode_of(rr, cal)
    f = G.features(rr, mode, G.bundle_titles(rr))
    p = G.probability(f, m)
    return f, round(p, 6), p >= m["tau"]


rows = []
for k, d in enumerate(dev[: a.n_law]):
    j = d["scope"]["jurisdiction"]
    f = Filters(as_of=date.fromisoformat(d["scope"]["asOf"]), jurisdictions=("fed",) if j in ("fed", "foreign")
                else (j, "fed"))
    try:
        r = candidates(parse(d["question"]["text"]), f, 50, windows=SLATE_WINDOWS["gpu"])
        rec = Recorder()
        rr = rerank(copy.deepcopy(r), reranker=rec)
        q, passages, instr, served, served_s = rec.last
        split, split_s = split_scores(q, passages, instr)
    except Exception as exc:  # noqa: BLE001
        print(f"  P {d['caseId']} ERROR {type(exc).__name__}: {str(exc)[:160]}", flush=True)
        continue
    diff = max(abs(x - y) for x, y in zip(served, split))
    rr2 = with_scores(rr, served, split)
    f1, p1, d1 = decide(rr)
    f2, p2, d2 = decide(rr2)
    order_same = [c.unit_id for c in rr.candidates[:G.BUNDLE]] == [c.unit_id for c in rr2.candidates[:G.BUNDLE]]
    row = dict(case=d["caseId"], n=len(passages), served_s=round(served_s, 1), split_s=round(split_s, 1),
               max_score_diff=round(diff, 6), bundle_order_same=order_same, p=(p1, p2), decision=(d1, d2))
    if k < a.n_card:
        t = time.perf_counter()
        other = real.score(q, passages, instruction=instr, lane="second")
        row["other_card_s"] = round(time.perf_counter() - t, 1)
        row["other_card_max_diff"] = round(max(abs(x - y) for x, y in zip(served, other)), 6)
        order = sorted(range(len(passages)), key=lambda i: len(passages[i]))
        half = len(order) // 2
        s_lo = real.score(q, [passages[i] for i in order[:half]], instruction=instr, lane="first")
        s_hi = real.score(q, [passages[i] for i in order[half:]], instruction=instr, lane="first")
        same_card = [0.0] * len(passages)
        for i, v in zip(order[:half] + order[half:], s_lo + s_hi):
            same_card[i] = v
        row["halves_same_card_max_diff"] = round(max(abs(x - y) for x, y in zip(served, same_card)), 6)
    rows.append(row)
    print("  P", json.dumps(row), flush=True)
    out["split"] = dict(rows=rows)
    OUT.write_text(json.dumps(out, indent=1), encoding="utf-8")

out["split"] = dict(
    n=len(rows), served_s_median=statistics.median(r["served_s"] for r in rows),
    split_s_median=statistics.median(r["split_s"] for r in rows),
    max_score_diff=max(r["max_score_diff"] for r in rows),
    bundle_order_same=sum(r["bundle_order_same"] for r in rows),
    decisions_changed=sum(r["decision"][0] != r["decision"][1] for r in rows),
    other_card_max_diff=max((r["other_card_max_diff"] for r in rows if "other_card_max_diff" in r), default=None),
    halves_same_card_max_diff=max((r["halves_same_card_max_diff"] for r in rows if "halves_same_card_max_diff" in r),
                                  default=None),
    rows=rows)
OUT.write_text(json.dumps(out, indent=1), encoding="utf-8")
print("done", json.dumps({k: v for k, v in out["split"].items() if k != "rows"}), flush=True)
