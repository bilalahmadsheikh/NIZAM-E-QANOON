"""precedent_round.py questions|judge|packets OUT : P3, the precedent training round (D-279, D-281, D-284).

Every statute training question of the full run (full1q4) whose law is already in its stored packet, through the
served precedent path: precedent search seeded by the packet's units, the situation gate's law condition (the judgment
cites one of those units), and the writer as the situation judge. Where judgments pass, the question gets a second
packet, the law + those judgments, for the writer to answer (generated after P2 has read the writer on such packets).

  questions OUT [--export X]   -> OUT/items.jsonl (qid, question, as_of, territory, jurisdictions, the packet's units),
                                  OUT/q-kaggle/{questions.json, dev.json}: the raw questions for the 8B encoder
  judge OUT                    -> after Kaggle q8push into OUT/q/: per question the candidates (judgments citing the
                                  packet's units, NOT Supreme Court: ai-train=no, D-144), and OUT/judge/{prompts.json,
                                  config.json}: the situation gate's own prompt for each (nizam.domain.precedent.situation)
  packets OUT --labels R       -> the judged candidates that passed, added to their question's stored packet; prompts
                                  compiled (policy /8+j1) into OUT/chunk-NN/ for gen_smoke_kernel.py, two answers each

The questions' law packets are the ones the statute round answers (byte-identical under D-280), so a precedent example
differs from its statute twin only by the judgments.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "evals"))

EXPORT = Path("/mnt/e/nizam-data/finetune/full1q4")
SETS = Path("/mnt/e/nizam-data/finetune/fresh")
SC = "Supreme Court of Pakistan"
CANDIDATES = 5


def _packets(export: Path, sets: Path) -> dict:
    from tools.finetune.recompile_chunks import packets_for, rows
    qids = {r["qid"] for c in sorted(export.glob("chunk-*")) for r in rows(c / "prompts.jsonl")}
    return packets_for(export, sets, qids)


def cmd_questions(a) -> int:
    from tools.finetune.gpu_import import DEV_CHECK
    packets = _packets(a.export, SETS)
    a.out.mkdir(parents=True, exist_ok=True)
    texts = []
    with open(a.out / "items.jsonl", "w", encoding="utf-8") as f:
        for qid, pk in sorted(packets.items()):
            units = list(dict.fromkeys(i.get("unit_id") for i in pk["items"] if i.get("kind") == "provision"
                                       and i.get("unit_id")))
            q = " ".join(pk["question"].split())
            f.write(json.dumps(dict(qid=qid, question=q, as_of=pk["as_of"], territory=pk.get("territory"),
                                    jurisdictions=pk.get("jurisdictions"), units=units), ensure_ascii=False) + "\n")
            texts.append(q)
    k = a.out / "q-kaggle"
    k.mkdir(exist_ok=True)
    (k / "questions.json").write_text(json.dumps(list(dict.fromkeys(texts)), ensure_ascii=False), encoding="utf-8")
    shutil.copy(DEV_CHECK, k / "dev.json")
    print(json.dumps(dict(questions=len(packets), texts=len(set(texts)))))
    return 0


def cmd_judge(a) -> int:
    from nizam.domain.precedent import PrecedentContext, context_for
    from nizam.domain.precedent import situation as S
    from nizam.storage.authority import Subordinate
    from nizam.storage.judgment_read import JudgmentRead
    from tools.finetune.gpu_import import encoder_for
    from tools.kaggle.gpu_e2e import GEN_CONFIG
    enc = encoder_for(a.out)
    repo = JudgmentRead()
    repo.open()
    n_q = n_c = n_sc = 0
    prompts = []
    try:
        with open(a.out / "candidates.jsonl", "w", encoding="utf-8") as f:
            for it in (json.loads(x) for x in open(a.out / "items.jsonl", encoding="utf-8")):
                if not it["units"]:
                    continue
                # the asker's courts: the packet's territory, else the province among its jurisdictions
                place = it.get("territory") or next((j for j in it.get("jurisdictions") or [] if j != "fed"), None)
                forum = Subordinate(place) if place not in (None, "fed") else None
                ctx = context_for(it["question"], as_of=date.fromisoformat(it["as_of"]), forum=forum, gate=False,
                                  encoder=enc, seed_units=it["units"], seed_kind="context", repo=repo)
                if not isinstance(ctx, PrecedentContext):
                    continue
                cands = [i for i in ctx.items if i.interprets]
                n_sc += sum(1 for i in cands if i.court == SC)
                cands = [i for i in cands if i.court != SC][:CANDIDATES]       # training: no Supreme Court text
                if not cands:
                    continue
                with repo.transaction() as conn:
                    facts = S.judge_facts(conn, [str(i.judgment_id) for i in cands])
                n_q += 1
                for i in cands:
                    rid = f"{it['qid']}|{i.judgment_id}"
                    f.write(json.dumps(dict(rid=rid, qid=it["qid"], judgment_id=str(i.judgment_id),
                                            paragraph_id=str(i.paragraph_id), court=i.court), ensure_ascii=False) + "\n")
                    prompts.append(dict(request_id=rid, messages=[
                        {"role": "system", "content": S.SYSTEM},
                        {"role": "user", "content": S.user_text(it["question"], i.court,
                                                                facts.get(str(i.judgment_id), []), i.text)}],
                        json_schema=S.SCHEMA))
                    n_c += 1
    finally:
        repo.close()
    d = a.out / "judge"
    d.mkdir(exist_ok=True)
    (d / "prompts.json").write_text(json.dumps(prompts, ensure_ascii=False), encoding="utf-8")
    model = dict(GEN_CONFIG["models"][0], ctx=65536)        # the longest judgment pair is read whole (D-277)
    (d / "config.json").write_text(json.dumps(dict(k=1, temperature=0.0, time_budget_s=36000, parallel=2,
                                                   llama_cpp=GEN_CONFIG["llama_cpp"], models=[model])), encoding="utf-8")
    print(json.dumps(dict(questions_with_candidates=n_q, candidates=n_c, supreme_court_left_out=n_sc,
                          prompt_sha256=S.prompt_sha256())))
    return 0


def _labels(results: list[Path]) -> dict:
    out = {}
    for r in results:
        for x in json.loads(r.read_text(encoding="utf-8")).get("replies", []):
            try:
                lab = json.loads(x.get("text") or "").get("label")
            except (ValueError, AttributeError):
                lab = None
            out[x["request_id"]] = lab
    return out


def cmd_packets(a) -> int:
    """the judged candidates that passed, added to their question's stored law packet, compiled, chunked"""
    from dataclasses import replace
    from nizam.domain.precedent import PrecedentContext, context_for
    from nizam.domain.precedent.packet import coverage_of, packet_items
    from nizam.generation.contracts import TRAINING_READING_LEVEL, GenerationRequest
    from nizam.generation.packet import MAX_ITEMS, from_record, to_record
    from nizam.generation.prompt import compile_prompt
    from nizam.generation.providers.openai_compat import inline_refs
    from nizam.storage.authority import Subordinate
    from nizam.storage.judgment_read import JudgmentRead
    from tools.finetune.gpu_import import encoder_for
    from tools.kaggle.gpu_e2e import GEN_CONFIG
    labels = _labels(a.labels)
    kept: dict = {}
    for x in open(a.out / "candidates.jsonl", encoding="utf-8"):
        c = json.loads(x)
        if labels.get(c["rid"]) == "same_situation":
            kept.setdefault(c["qid"], set()).add(c["judgment_id"])
    items = {json.loads(x)["qid"]: json.loads(x) for x in open(a.out / "items.jsonl", encoding="utf-8")}
    packets = _packets(a.export, SETS)
    enc = encoder_for(a.out)
    repo = JudgmentRead()
    repo.open()
    rows, stats = [], dict(labelled=sum(1 for v in labels.values() if v), passed_pairs=sum(len(v) for v in kept.values()),
                           questions=len(kept), skipped_too_many_items=0, judgment_items=0)
    try:
        for qid in sorted(kept):
            it = items[qid]
            place = it.get("territory") or next((j for j in it.get("jurisdictions") or [] if j != "fed"), None)
            forum = Subordinate(place) if place not in (None, "fed") else None
            ctx = context_for(it["question"], as_of=date.fromisoformat(it["as_of"]), forum=forum, gate=False,
                              encoder=enc, seed_units=it["units"], seed_kind="context", repo=repo)
            if not isinstance(ctx, PrecedentContext):
                continue
            chosen = tuple(i for i in ctx.items if str(i.judgment_id) in kept[qid] and i.court != SC)
            if not chosen:
                continue
            # the judge's pass is the gate's decision (D-284); the context is marked gated for that judgment set only
            extra = packet_items(replace(ctx, items=chosen, gated=True))
            law = from_record(packets[qid])
            if len(law.items) + len(extra) > MAX_ITEMS:
                stats["skipped_too_many_items"] += 1
                continue
            pk = replace(law, items=law.items + extra, precedent_coverage=coverage_of(ctx))
            pr = compile_prompt(GenerationRequest(request_id=f"{qid}+j", task="legal_answer", packet=pk, reading_level=TRAINING_READING_LEVEL))
            rows.append(dict(qid=f"{qid}+j", request_id=f"{qid}+j", messages=list(pr.messages),
                             json_schema=inline_refs(pr.json_schema), k=2, policy=pr.policy_version,
                             _packet=to_record(pk)))
            stats["judgment_items"] += len(extra)
    finally:
        repo.close()
    model = dict(GEN_CONFIG["models"][0], ctx=65536)                  # law + judgment prompts: 64k slots (D-285)
    cfg = dict(k=1, temperature=0.7, time_budget_s=36000, parallel=4, llama_cpp=GEN_CONFIG["llama_cpp"],
               models=[model])
    size = 300
    (a.out / "packets").mkdir(exist_ok=True)       # the combined packets, for grading; not uploaded
    for n in range(0, len(rows), size):
        d = a.out / f"chunk-{n // size:02d}"
        d.mkdir(exist_ok=True)
        with open(d / "prompts.jsonl", "w", encoding="utf-8") as f, \
                open(a.out / "packets" / f"chunk-{n // size:02d}.jsonl", "w", encoding="utf-8") as g:
            for r in rows[n:n + size]:
                g.write(json.dumps(dict(qid=r["qid"], request_id=r["request_id"], messages=r["messages"],
                                        packet=r["_packet"]), ensure_ascii=False) + "\n")
                f.write(json.dumps({k: v for k, v in r.items() if k != "_packet"}, ensure_ascii=False) + "\n")
        (d / "config.json").write_text(json.dumps(cfg))
    stats.update(prompts=len(rows), chunks=(len(rows) + size - 1) // size,
                 policy=sorted({r["policy"] for r in rows}))
    (a.out / "packets-report.json").write_text(json.dumps(stats, indent=1))
    print(json.dumps(stats))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    q = sub.add_parser("questions")
    q.add_argument("out", type=Path)
    q.add_argument("--export", type=Path, default=EXPORT)
    j = sub.add_parser("judge")
    j.add_argument("out", type=Path)
    p = sub.add_parser("packets")
    p.add_argument("out", type=Path)
    p.add_argument("--labels", type=Path, nargs="+", required=True)
    p.add_argument("--export", type=Path, default=EXPORT)
    a = ap.parse_args()
    return {"questions": cmd_questions, "judge": cmd_judge, "packets": cmd_packets}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
