"""stress_memory.py : the L40S session's worst case, driven through the tunnels (D-420, D-418 finding F7).

On 24 Dec the whole stack peaked at 45,448 of 46,068 MiB, sampled every 15 s, with two reranker copies on the card.
This measures, with the second lane now on the reranker's own weights (D-420):

  1. identity   the same 50 passages scored by lane "first" and lane "second": the scores must be equal bit for bit
                (one set of weights; a lane is a stream and a lock, not a model);
  2. overlap    both lanes at once against one after the other: what the lane still buys on one card;
  3. worst case ROUNDS rounds of everything at once: the writer's four slots each with a WRITER_TOKENS-token prompt,
                both reranker lanes with 200 long passages (the service's limit), and the encoder with 32 texts.

After each phase the retrieval service's /health reports what PyTorch holds (allocated, reserved and their peaks,
D-419); the container samples each process's memory every 2 s (gpu_proc.csv on the Volume). The text is synthetic,
built from one sentence of the Pakistan Penal Code as printed: no user data, no judgment text.

    tools/modal/live_connect.sh          # relays :8899 (writer) and :8897 (GPU service)
    .venv/bin/python tools/modal/stress_memory.py --out evals/results/stress-l40s-2026-12-25.json
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import pathlib
import time
import urllib.request

WRITER, GPU = "http://127.0.0.1:8899", "http://127.0.0.1:8897"
SENTENCE = ("Whoever, intending to take dishonestly any movable property out of the possession of any person without "
            "that person's consent, moves that property in order to such taking, is said to commit theft. ")
ROUNDS, WRITER_TOKENS, PASSAGES = 3, 15_000, 200


def _post(url: str, token: str, body: dict, timeout: int = 900) -> tuple[int, dict | str, float]:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    t = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read()), time.perf_counter() - t
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="replace")[:300], time.perf_counter() - t


def _health(token: str) -> dict:
    req = urllib.request.Request(f"{GPU}/health", headers={"Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=60) as r:
        h = json.loads(r.read())
    return {k: (h.get(k) or {}).get("card_memory_gib") for k in ("reranker", "reranker_second")} | {
        "second_shares_weights": (h.get("reranker_second") or {}).get("shared_weights")}


def passages(n: int, chars: int) -> list[str]:
    return [(f"{i}. " + SENTENCE * (chars // len(SENTENCE) + 1))[:chars] for i in range(n)]


def rerank(tok: str, texts: list[str], lane: str) -> tuple[int, list | str, float]:
    return _post(f"{GPU}/rerank", tok, {"query": "Is taking property without consent theft?", "texts": texts,
                                        "lane": lane, "raw_scores": True})


def writer(tok: str, tokens: int) -> tuple[int, dict | str, float]:
    text = SENTENCE * int(tokens * 4.2 / len(SENTENCE))
    return _post(f"{WRITER}/v1/chat/completions", tok, {
        "messages": [{"role": "user", "content": text + "\n\nIn one sentence, what does this text define?"}],
        "max_tokens": 400, "temperature": 0.0, "lora": []})


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=pathlib.Path, required=True)
    a = ap.parse_args()
    toks = json.loads((pathlib.Path.home() / ".nq" / "modal_live.json").read_text())
    wt, gt = toks["writer"], toks["gpu"]
    res: dict = {"started": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "health_start": _health(gt)}

    # 1. identity: one set of weights, so the lanes must agree exactly
    p50 = passages(50, 3000)
    s1, r1, t1 = rerank(gt, p50, "first")
    s2, r2, t2 = rerank(gt, p50, "second")
    by1 = {x["index"]: x["score"] for x in r1} if s1 == 200 else {}
    by2 = {x["index"]: x["score"] for x in r2} if s2 == 200 else {}
    res["identity"] = {"status": [s1, s2], "equal": bool(by1) and by1 == by2,
                       "max_abs_diff": max((abs(by1[i] - by2[i]) for i in by1), default=None) if by2 else None,
                       "seconds": [round(t1, 2), round(t2, 2)]}
    print("identity", res["identity"], flush=True)

    # 2. overlap: both lanes at once against one after the other
    with cf.ThreadPoolExecutor(2) as ex:
        t = time.perf_counter()
        fs = [ex.submit(rerank, gt, p50, lane) for lane in ("first", "second")]
        statuses = [f.result()[0] for f in fs]
        both = time.perf_counter() - t
    res["overlap"] = {"status": statuses, "together_s": round(both, 2), "one_after_other_s": round(t1 + t2, 2)}
    print("overlap", res["overlap"], flush=True)

    # 3. the worst case, ROUNDS times
    long = passages(PASSAGES, 6000)
    rounds = []
    for i in range(ROUNDS):
        with cf.ThreadPoolExecutor(8) as ex:
            t = time.perf_counter()
            jobs = {f"writer{k}": ex.submit(writer, wt, WRITER_TOKENS) for k in range(4)}
            jobs["first"] = ex.submit(rerank, gt, long, "first")
            jobs["second"] = ex.submit(rerank, gt, long, "second")
            jobs["encoder"] = ex.submit(_post, f"{GPU}/v1/embeddings", gt, {"input": passages(32, 2000)})
            out = {k: f.result() for k, f in jobs.items()}
        row = {"seconds": round(time.perf_counter() - t, 1),
               "status": {k: v[0] for k, v in out.items()},
               "each_s": {k: round(v[2], 1) for k, v in out.items()},
               "errors": {k: v[1] for k, v in out.items() if v[0] != 200},
               "health": _health(gt)}
        for k in range(4):
            u = (out[f"writer{k}"][1] or {}).get("usage") if out[f"writer{k}"][0] == 200 else None
            row.setdefault("writer_prompt_tokens", []).append((u or {}).get("prompt_tokens"))
        rounds.append(row)
        print(f"round {i + 1}", json.dumps(row)[:600], flush=True)
    res["worst_case"] = rounds
    res["health_end"] = _health(gt)
    res["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print("written", a.out, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
