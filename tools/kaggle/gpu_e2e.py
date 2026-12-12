"""gpu_e2e.py : the comparison questions answered end to end on the GPU profile -- search, gate, packet, writer (D-239).

The writer comparisons so far (the 39 of legalcmp3, pol5ab, pol7ab) answered packets built on this host's CPU
profile (bge-m3, int8 mMiniLM, the `cpu` gate). The served setup is the GPU host's: Qwen3-Embedding-8B question
vectors, Qwen3-Reranker-8B in NF4 at 800 x 50 and the `gpu-nf4` gate (D-180, D-232). This builds the same questions'
packets on that path, with the two 8B models run on Kaggle and replayed here (evals/precomputed_encoder.py,
precomputed_reranker.py), as gpu_import.py does for training data:

  1. gpu_e2e.py questions SRC_PROMPTS_JSON OUT
       each prompt's question and scope (its packet's as_of, territory, jurisdictions) -> OUT/items.jsonl;
       OUT/q-kaggle/{questions.json, dev.json} (texts only: a private Kaggle dataset)
  2. Kaggle: KG_REV=<GPU space> kg.sh q8push NAME DATASET -> OUT/q/{q.npy, dev_q.npy, questions.json, latency.json}
  3. gpu_e2e.py pairs OUT      the space check, then each question's GPU slate and passages -> OUT/rr-kaggle/pairs.jsonl
  4. Kaggle: KG_QUANT=nf4 kg.sh rrpush NAME DATASET qwen3-8b -> OUT/rr/{scores-qwen3-8b.npy, latency-*.json, run.json}
  5. gpu_e2e.py packets OUT
       the real retrieve() with both replayed: the gate decision, assembly, the packet, the prompt under the current
       policy -> OUT/gen/{prompts.json, config.json} for gen_smoke_kernel.py, and OUT/retrieval.json: per question the
       gate's mode, p and tau, the abstention code, the packet's laws and size, every local stage's time, and the
       overlap with the CPU packet the same question was answered from
  6. Kaggle: kg.sh smokepush NAME DATASET gen_smoke_kernel.py -> results.json; model_compare_grade.py grades it
  7. gpu_e2e.py report OUT RESULTS_DIR CPU_COMPARE_JSON
       accuracy (verified, clean, refusal codes, claims rendered) against the CPU-packet replies under the same
       policy, time per stage (encoder, reranker and writer on the T4; database stages here) and space (GPU memory,
       prompt and answer sizes) -> OUT/report.json

Statute text and the comparison questions only: no judgment text, no user data. The as-of date is fixed in step 1.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import statistics
import sys
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "evals"))

from tools.finetune.gpu_import import DEV_CHECK, encoder_for, gpu_reranker_info, space_check  # noqa: E402

# the writer (D-278, owner 6 Dec: Qwen4-35B-A3B replaces Qwen3.8-27B for everything), as served
GEN_CONFIG = {"k": 1, "temperature": 0.0, "llama_cpp": "8b8de44c287ae2390adbb7a6d7e251f514602c43",
              "models": [{"repo": "ggml-org/Qwen4-35B-A3B-GGUF", "file": "Qwen4-35B-A3B-Q4_K_M-00001-of-00003.gguf",
                          "extra_files": ["Qwen4-35B-A3B-Q4_K_M-00002-of-00003.gguf",
                                          "Qwen4-35B-A3B-Q4_K_M-00003-of-00003.gguf"],
                          "rev": "06c1bf24df22f0045948928730f4ac8169a81f30", "alias": "qwen4-35b-a3b-q4km",
                          "ctx": 32768, "flags": "-ot per_layer_token_embd=CPU", "merge_system": False}]}
WRITER_ALIAS = GEN_CONFIG["models"][0]["alias"]


def _filters(it):
    from nizam.storage.lexical import Filters
    j = tuple(it["jurisdictions"]) if it.get("jurisdictions") else None
    return Filters(as_of=date.fromisoformat(it["as_of"]), territory=it.get("territory"), jurisdictions=j)


def golden_items(split: str) -> list[dict]:
    """every golden case of the split (answerable and abstain alike), scoped as the gate was calibrated on it
    (evals/gate_features.py: the case's as-of date, its place plus federal law, no territory)"""
    from gate_features import all_cases
    items = []
    for d in all_cases(split):
        j = d["scope"]["jurisdiction"]
        items.append(dict(request_id=d["caseId"], question=" ".join(d["question"]["text"].split()),
                          as_of=d["scope"]["asOf"], territory=None,
                          jurisdictions=["fed"] if j in ("fed", "foreign") else [j, "fed"],
                          expected=d["expectedOutcome"], stratum=d["stratum"], family=d["familyId"],
                          script=d["question"].get("script", "latin"), cpu_units=[]))
    return items


def cmd_questions(a) -> int:
    a.out.mkdir(parents=True, exist_ok=True)
    if a.golden:
        items = golden_items(a.golden)
    else:
        items = []
        for p in json.loads(a.src.read_text(encoding="utf-8")):
            pk = p["packet"]
            items.append(dict(request_id=p["request_id"], question=" ".join(pk["question"].split()),
                              as_of=pk["as_of"], territory=pk.get("territory"), jurisdictions=pk.get("jurisdictions"),
                              cpu_units=[i.get("unit_id") or i.get("id") for i in pk.get("items") or []]))
    with open(a.out / "items.jsonl", "w", encoding="utf-8") as f:
        for it in items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")
    (a.out / "config.json").write_text(json.dumps(dict(src=f"golden:{a.golden}" if a.golden else str(a.src),
                                                       built=date.today().isoformat())))
    k = a.out / "q-kaggle"
    k.mkdir(exist_ok=True)
    # the dense generator embeds dense_text(spec), not the raw question: the query's own glosses (a lay word's statute
    # word, D-189; place and concept glosses) are part of it. Encoding only the raw text left glossed questions without
    # a vector on replay, and they fell back to lexical (D-278's rerun). Both are encoded, so either can be replayed.
    import nizam.retrieval.rerank as RR
    from nizam.retrieval.candidates import dense_text
    from nizam.retrieval.query import parse
    texts = []
    for it in items:
        texts += [it["question"], " ".join(dense_text(parse(it["question"]), windows=RR.SLATE_WINDOWS["gpu"]).split())]
    (k / "questions.json").write_text(json.dumps(list(dict.fromkeys(texts)), ensure_ascii=False), encoding="utf-8")
    shutil.copy(DEV_CHECK, k / "dev.json")
    print(json.dumps(dict(questions=len(items), kaggle=str(k))))
    return 0


def cmd_pairs(a) -> int:
    import nizam.retrieval.rerank as RR
    from nizam.retrieval.candidates import candidates
    from nizam.retrieval.query import parse
    from nizam.storage import unit_search
    worst = space_check(a.out)
    if worst < 0.99:
        raise SystemExit(f"space check failed: min cosine {worst:.4f} < 0.99")
    enc = encoder_for(a.out)
    chars, depth = RR.RERANK_INPUT["gpu"]
    rows, seen, degraded = [], set(), 0
    for it in (json.loads(x) for x in open(a.out / "items.jsonl", encoding="utf-8")):
        r = candidates(parse(it["question"]), _filters(it), 50, encoder=enc, windows=RR.SLATE_WINDOWS["gpu"])
        if r.degraded or r.trace.get("dense_generation") != 2:
            degraded += 1
            continue
        head = r.candidates[:depth]
        with unit_search.session(r.filters) as s:
            texts = s.unit_passages([(c.unit_id, c.version_id) for c in head], max_chars=chars)
        for c in head:
            key = (it["question"], texts[c.unit_id])
            if key not in seen:
                seen.add(key)
                rows.append(dict(pid=len(rows), q=it["question"], p=texts[c.unit_id]))
    k = a.out / "rr-kaggle"
    k.mkdir(exist_ok=True)
    with open(k / "pairs.jsonl", "w", encoding="utf-8") as f:
        for r_ in rows:
            f.write(json.dumps(r_, ensure_ascii=False) + "\n")
    print(json.dumps(dict(space_check_min_cosine=round(worst, 4), degraded=degraded, pairs=len(rows))))
    return 0


def _stage_ms(trace: dict) -> dict:
    """the local stages' times from a retrieve() trace (INV-3's record): what this host did; the encoder's and the
    reranker's model time is the T4's, reported from Kaggle's own timings"""
    out = {}
    for k in ("ms", "encode_ms"):
        if k in trace:
            out[k] = trace[k]
    for k, v in (trace.get("stage_ms") or {}).items():
        out[f"lexical.{k}"] = v
    for k, v in (trace.get("dense_stage_ms") or {}).items():
        if isinstance(v, (int, float)):
            out[f"dense.{k}"] = v
    rr = trace.get("rerank") or {}
    for k in ("passages_ms", "score_ms"):
        if k in rr:
            out[f"rerank.{k}"] = rr[k]
    for k in ("assembly_ms", "gate_ms"):
        if k in trace:
            out[k] = trace[k]
    return out


def cmd_packets(a) -> int:
    from precomputed_reranker import PrecomputedReranker
    from nizam.generation.contracts import GenerationRequest
    from nizam.generation.packet import from_grounding, to_record
    from nizam.generation.prompt import POLICY_VERSION, compile_prompt
    from nizam.generation.providers.openai_compat import inline_refs
    from nizam.retrieval import gate as G
    from tools.finetune.build_prompts import no_supreme_court_text
    enc = encoder_for(a.out)
    rr = PrecomputedReranker(gpu_reranker_info(), a.out / "rr-kaggle" / "pairs.jsonl", a.out / "rr" / "scores-qwen3-8b.npy")
    prompts, report = [], []
    for it in (json.loads(x) for x in open(a.out / "items.jsonl", encoding="utf-8")):
        t = time.perf_counter()
        ctx = G.retrieve(it["question"], _filters(it), encoder=enc, reranker=rr)
        wall = round((time.perf_counter() - t) * 1000)
        row = dict(request_id=it["request_id"], question=it["question"][:160], retrieve_wall_ms=wall,
                   **{k: it[k] for k in ("expected", "stratum", "family", "script") if k in it})
        if not isinstance(ctx, G.GroundingContext):
            row.update(outcome="ABSTAIN", code=ctx.code, gate=ctx.gate, stage_ms=_stage_ms(ctx.trace))
            report.append(row)
            continue
        trr = ctx.trace.get("rerank") or {}
        row.update(outcome="PASS", degraded=ctx.degraded, precision=trr.get("precision"), gate=ctx.gate,
                   stage_ms=_stage_ms(ctx.trace))
        if ctx.degraded or trr.get("precision") != "nf4":
            row["outcome"] = "GPU_PATH_DEGRADED"
            report.append(row)
            continue
        packet = from_grounding(ctx)
        if not no_supreme_court_text(packet):
            row["outcome"] = "SUPREME_COURT_TEXT"
            report.append(row)
            continue
        rec = to_record(packet)
        units = [i.get("unit_id") or i.get("id") for i in rec.get("items") or []]
        laws = sorted({dict(i.facts).get("title") or dict(i.facts).get("instrument_id") for i in packet.items})
        cpu = set(it.get("cpu_units") or [])
        pr = compile_prompt(GenerationRequest(request_id=it["request_id"], task="legal_answer", packet=packet))
        user = pr.messages[-1]["content"]
        row.update(items=len(units), laws=laws[:8], laws_n=len(laws), packet_chars=len(json.dumps(rec)),
                   prompt_chars=sum(len(m["content"]) for m in pr.messages),
                   cpu_overlap=dict(cpu_items=len(cpu), shared=len(cpu & set(units)),
                                    jaccard=round(len(cpu & set(units)) / max(1, len(cpu | set(units))), 3)),
                   user_chars=len(user))
        report.append(row)
        prompts.append(dict(request_id=it["request_id"], question=it["question"], messages=list(pr.messages),
                            json_schema=inline_refs(pr.json_schema), prompt_sha256=pr.sha256, policy=POLICY_VERSION,
                            packet=rec))
    g = a.out / "gen"
    g.mkdir(exist_ok=True)
    (g / "prompts.json").write_text(json.dumps(prompts, ensure_ascii=False), encoding="utf-8")
    (g / "config.json").write_text(json.dumps(GEN_CONFIG, indent=1), encoding="utf-8")
    (a.out / "retrieval.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    c = {}
    for r_ in report:
        c[r_["outcome"]] = c.get(r_["outcome"], 0) + 1
    print(json.dumps(dict(policy=POLICY_VERSION, outcomes=c, prompts=len(prompts))))
    return 0


def _pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(q * (len(xs) - 1))))] if xs else None


def cmd_report(a) -> int:
    ret = json.loads((a.out / "retrieval.json").read_text(encoding="utf-8"))
    gpu = {d["request_id"]: d for d in json.loads((a.results / "compare.json").read_text(encoding="utf-8"))["detail"]}
    cpu = {d["request_id"]: d for d in json.loads(a.cpu_compare.read_text(encoding="utf-8"))["detail"]
           if d.get("model", WRITER_ALIAS) == WRITER_ALIAS}     # the same writer's CPU-packet replies
    rep = {"policy_note": "both arms answered under the same prompt policy; only the search that built the packet differs"}
    passed = [r for r in ret if r["outcome"] == "PASS"]
    rep["search"] = {"questions": len(ret), "outcomes": {o: sum(r["outcome"] == o for r in ret) for o in
                                                         sorted({r["outcome"] for r in ret})},
                     "abstained": [dict(request_id=r["request_id"], code=r.get("code")) for r in ret
                                   if r["outcome"] == "ABSTAIN"],
                     "packet_items_median": statistics.median(r["items"] for r in passed) if passed else None,
                     "laws_median": statistics.median(r["laws_n"] for r in passed) if passed else None,
                     "cpu_overlap_jaccard_median": statistics.median(r["cpu_overlap"]["jaccard"] for r in passed)
                     if passed else None}
    ids = sorted(set(gpu) & set(cpu))

    def tally(src):
        t = {"n": len(ids), "verified": sum(src[i]["outcome"] == "VERIFIED" for i in ids),
             "clean": sum(bool(src[i].get("clean")) for i in ids), "refusals": {}}
        for i in ids:
            if src[i]["outcome"] != "VERIFIED":
                t["refusals"][src[i]["outcome"]] = t["refusals"].get(src[i]["outcome"], 0) + 1
        t["claims_rendered"] = f'{sum(src[i].get("rendered", 0) for i in ids)}/{sum(src[i].get("claims", 0) for i in ids)}'
        return t
    rep["accuracy_same_questions"] = {"gpu_packets": tally(gpu), "cpu_packets": tally(cpu)}
    rep["accuracy_gpu_all_answered"] = {"n": len(gpu), "verified": sum(d["outcome"] == "VERIFIED" for d in gpu.values()),
                                        "clean": sum(bool(d.get("clean")) for d in gpu.values())}
    rep["moved"] = [dict(request_id=i, cpu=[cpu[i]["outcome"], cpu[i].get("clean")],
                         gpu=[gpu[i]["outcome"], gpu[i].get("clean")], gpu_reason=(gpu[i].get("reason") or "")[:120])
                    for i in ids if (cpu[i]["outcome"], bool(cpu[i].get("clean"))) !=
                    (gpu[i]["outcome"], bool(gpu[i].get("clean")))]
    # time
    local = [r["retrieve_wall_ms"] for r in ret]
    tm = {"local_retrieve_wall_ms": {"p50": _pct(local, .5), "p95": _pct(local, .95),
                                     "note": "this host: database stages, gate, assembly; the 8B models replayed"}}
    for name, f in (("encoder_t4", a.out / "q" / "latency.json"),):
        if f.exists():
            tm[name] = json.loads(f.read_text(encoding="utf-8"))
    for f in sorted((a.out / "rr").glob("latency-*.json")):
        tm["reranker_t4"] = json.loads(f.read_text(encoding="utf-8"))
    secs = [d.get("seconds") for d in gpu.values() if d.get("seconds")]
    tm["writer_t4_seconds"] = {"p50": _pct(secs, .5), "p95": _pct(secs, .95), "max": max(secs) if secs else None}
    rep["time"] = tm
    # space
    sp = {"prompt_chars_median": statistics.median(r["prompt_chars"] for r in passed) if passed else None,
          "prompt_chars_max": max((r["prompt_chars"] for r in passed), default=None)}
    log = a.results / "run.log"
    if log.exists():
        used = [int(m.group(1)) for m in re.finditer(r",\s*(\d+) MiB,\s*\d+ MiB", log.read_text(errors="ignore"))]
        sp["writer_gpu_mib_max"] = max(used) if used else None
        tot = re.search(r",\s*\d+ MiB,\s*(\d+) MiB", log.read_text(errors="ignore"))
        sp["gpu_mib_total"] = int(tot.group(1)) if tot else None
    for f in (a.out / "rr" / "run.json",):
        if f.exists():
            sp["reranker_run"] = {k: v for k, v in json.loads(f.read_text(encoding="utf-8")).items()
                                  if "mem" in k or "vram" in k or "gib" in k.lower() or k in ("gpu", "quant")}
    toks = [d.get("output_tokens") for d in gpu.values() if d.get("output_tokens")]
    sp["answer_tokens_median"] = statistics.median(toks) if toks else None
    rep["space"] = sp
    (a.out / "report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    q = sub.add_parser("questions")
    q.add_argument("src", type=Path, help="a prompts.json whose packets give the questions and scopes, or '-' with --golden")
    q.add_argument("out", type=Path)
    q.add_argument("--golden", choices=("dev", "test"), help="the golden split's cases instead (FINETUNE-PLAN §0.5)")
    p = sub.add_parser("pairs")
    p.add_argument("out", type=Path)
    k = sub.add_parser("packets")
    k.add_argument("out", type=Path)
    r = sub.add_parser("report")
    r.add_argument("out", type=Path)
    r.add_argument("results", type=Path)
    r.add_argument("cpu_compare", type=Path)
    a = ap.parse_args()
    return {"questions": cmd_questions, "pairs": cmd_pairs, "packets": cmd_packets, "report": cmd_report}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
