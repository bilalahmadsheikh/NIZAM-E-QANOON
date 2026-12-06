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


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    q = sub.add_parser("questions")
    q.add_argument("out", type=Path)
    q.add_argument("--export", type=Path, default=EXPORT)
    j = sub.add_parser("judge")
    j.add_argument("out", type=Path)
    a = ap.parse_args()
    return cmd_questions(a) if a.cmd == "questions" else cmd_judge(a)


if __name__ == "__main__":
    raise SystemExit(main())
