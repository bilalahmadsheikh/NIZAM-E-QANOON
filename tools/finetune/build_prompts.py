"""build_prompts.py DIR [--limit N] : each training question through the real retrieve(), as production (D-207).

Reads DIR/questions.jsonl; writes DIR/prompts.jsonl (appending, resumable: a qid already written is skipped), one line
per question whose retrieval passed: {qid, request_id, question, messages, json_schema (inlined, as the adapter sends
it), prompt_sha256, policy, packet}. A question that abstains is recorded in DIR/abstained.jsonl: training answers
only what production would answer. A packet holding a Supreme Court paragraph is refused (its site says ai-train=no,
D-144); statute packets hold none.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("NIZAM_DENSE_PROFILE", "cpu")
os.environ.setdefault("NIZAM_RERANK_PROFILE", "cpu")

from nizam.generation.contracts import TRAINING_READING_LEVEL, GenerationRequest  # noqa: E402
from nizam.generation.packet import from_grounding, to_record  # noqa: E402
from nizam.generation.prompt import POLICY_VERSION, compile_prompt  # noqa: E402
from nizam.generation.providers.openai_compat import inline_refs  # noqa: E402
from nizam.retrieval import gate as G  # noqa: E402
from nizam.storage.lexical import Filters  # noqa: E402


def no_supreme_court_text(packet) -> bool:
    return not any(i.kind == "judgment_paragraph" and dict(i.facts).get("court") == "SC" for i in packet.items)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("dir", type=Path)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--gpu", type=Path, help="D-248: a gpu_import.py template OUT dir: retrieve on the GPU profile with "
                                             "its 8B question vectors and NF4 reranker scores replayed (as "
                                             "rewrite_import.py --gpu does for rewrites); DIR is then the NEW dir")
    ap.add_argument("--src", type=Path, help="with --gpu: the dir whose questions.jsonl is retrieved again")
    ap.add_argument("--rerank-scores", type=Path, help="with --gpu: the Kaggle scores for OUT/rr-kaggle/pairs.jsonl")
    ap.add_argument("--need-seed-unit", action="store_true",
                    help="lw1's rule: a law-word question is kept only if its packet holds the provision that defines "
                         "the word (its seed_provision); else SEED_UNIT_NOT_RETRIEVED")
    a = ap.parse_args()
    enc = rr = None
    as_of = date.today()
    if a.gpu:
        from tools.finetune.gpu_import import encoder_for, gpu_reranker_info
        sys.path.insert(0, str(ROOT / "evals"))
        from precomputed_reranker import PrecomputedReranker
        enc = encoder_for(a.gpu)
        rr = PrecomputedReranker(gpu_reranker_info(), a.gpu / "rr-kaggle" / "pairs.jsonl", a.rerank_scores)
        as_of = date.fromisoformat(json.loads((a.gpu / "config.json").read_text())["as_of"])
        a.dir.mkdir(parents=True, exist_ok=True)
        src_q = (a.src or a.dir) / "questions.jsonl"
        if not (a.dir / "questions.jsonl").exists():
            (a.dir / "questions.jsonl").write_text(src_q.read_text(encoding="utf-8"), encoding="utf-8")
    done = set()
    for name in ("prompts.jsonl", "abstained.jsonl"):
        p = a.dir / name
        if p.exists():
            done |= {json.loads(x)["qid"] for x in open(p, encoding="utf-8")}
    qs = [json.loads(x) for x in open(a.dir / "questions.jsonl", encoding="utf-8")]
    todo = [q for q in qs if q["qid"] not in done][: a.limit or None]
    kept = abst = 0
    with open(a.dir / "prompts.jsonl", "a", encoding="utf-8") as out, \
            open(a.dir / "abstained.jsonl", "a", encoding="utf-8") as ab:
        for q in todo:
            juris = ("fed",) if q["jurisdiction"] == "fed" else (q["jurisdiction"], "fed")
            ctx = G.retrieve(" ".join(q["question"].split()), Filters(as_of=as_of, jurisdictions=juris),
                             encoder=enc, reranker=rr)
            if not isinstance(ctx, G.GroundingContext):
                ab.write(json.dumps(dict(qid=q["qid"], code=ctx.code)) + "\n")
                abst += 1
                continue
            if a.gpu and (ctx.degraded or (ctx.trace.get("rerank") or {}).get("precision") != "nf4"):
                # a missing vector or score is a degraded mode with its own calibration, not the GPU path (D-236)
                ab.write(json.dumps(dict(qid=q["qid"], code="GPU_PATH_DEGRADED", degraded=ctx.degraded)) + "\n")
                abst += 1
                continue
            try:
                packet = from_grounding(ctx)
            except ValueError as exc:       # a passing context L4 cannot take is a production defect: kept for review
                with open(a.dir / "errors.jsonl", "a", encoding="utf-8") as er:
                    er.write(json.dumps(dict(qid=q["qid"], error=str(exc))) + "\n")
                continue
            if not no_supreme_court_text(packet):
                ab.write(json.dumps(dict(qid=q["qid"], code="SUPREME_COURT_TEXT")) + "\n")
                continue
            record = to_record(packet)
            # the seed must be an item's own unit (a mention inside another item's text does not count): this is the
            # rule lw1 was built with, and it agrees with lw1's seed_not_retrieved.jsonl on all 671 packets
            if a.need_seed_unit and q.get("seed_provision") and \
                    not any(i.unit_id == q["seed_provision"] for i in packet.items):
                ab.write(json.dumps(dict(qid=q["qid"], code="SEED_UNIT_NOT_RETRIEVED")) + "\n")
                abst += 1
                continue
            pr = compile_prompt(GenerationRequest(request_id=q["qid"], task="legal_answer", packet=packet, reading_level=TRAINING_READING_LEVEL))
            out.write(json.dumps(dict(qid=q["qid"], request_id=q["qid"], question=q["question"],
                                      messages=list(pr.messages), json_schema=inline_refs(pr.json_schema),
                                      prompt_sha256=pr.sha256, policy=POLICY_VERSION, packet=record),
                                 ensure_ascii=False) + "\n")
            out.flush()
            kept += 1
            if kept % 25 == 0:
                print(f"{kept} kept, {abst} abstained", flush=True)
    print(json.dumps(dict(kept=kept, abstained=abst, already=len(done))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
