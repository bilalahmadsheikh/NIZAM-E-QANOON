"""generate_candidates.py DIR --base-url URL --model ID [--k 4] [--temperature 0.7] : candidate replies (D-207).

Runs where the writer is served (the rented bf16 GPU, D-206; or Kaggle's llama-server for a small test), through the
production adapter (pinned model, inlined schema, thinking off, no tools). For each prompt in DIR/prompts.jsonl, K
replies at the given temperature are written to DIR/candidates.jsonl (appending, resumable by qid): {qid, k, text,
finish, model, usage, seconds}. Nothing is judged here; select_examples.py grades every candidate.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from nizam.generation.contracts import TRAINING_READING_LEVEL, GenerationRequest  # noqa: E402
from nizam.generation.draft import propose  # noqa: E402
from nizam.generation.packet import from_record  # noqa: E402
from nizam.generation.providers.openai_compat import OpenAICompatProvider  # noqa: E402

THINKING_OFF = {"chat_template_kwargs": {"enable_thinking": False}}       # D-199, from the model card


def run(prompts: list[dict], provider, k: int, temperature: float, sink, done: set) -> int:
    n = 0
    for p in prompts:
        if p["qid"] in done:
            continue
        packet = from_record(p["packet"])
        req = GenerationRequest(request_id=p["qid"], task="legal_answer", packet=packet, reading_level=TRAINING_READING_LEVEL)
        for j in range(k):
            t = time.time()
            out = propose(req, provider, temperature=temperature if k > 1 else 0.0)
            c = out.completion
            sink.write(json.dumps(dict(qid=p["qid"], k=j, text=c.text if c else "", finish=c.finish if c else None,
                                       model=c.model if c else None, usage=c.usage if c else {},
                                       failure=None if c else getattr(out, "code", None),
                                       seconds=round(time.time() - t, 1)), ensure_ascii=False) + "\n")
            sink.flush()
            n += 1
    return n


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("dir", type=Path)
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--k", type=int, default=4)
    ap.add_argument("--temperature", type=float, default=0.7)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    prompts = [json.loads(x) for x in open(a.dir / "prompts.jsonl", encoding="utf-8")][: a.limit or None]
    cand = a.dir / "candidates.jsonl"
    done = {json.loads(x)["qid"] for x in open(cand, encoding="utf-8")} if cand.exists() else set()
    provider = OpenAICompatProvider(a.base_url, a.model, extra_body=THINKING_OFF, timeout_s=900)
    with open(cand, "a", encoding="utf-8") as sink:
        n = run(prompts, provider, a.k, a.temperature, sink, done)
    print(json.dumps(dict(candidates_written=n, prompts=len(prompts), already=len(done))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
