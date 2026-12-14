"""precedent_e2e.py questions|packets OUT : P2 (D-275, D-284) -- law + judgment answers end to end on the GPU profile.

The golden DEV law questions through the served path: the law (retrieve() with the 8B question vectors and the 8B
reranker in NF4, both run on Kaggle and replayed here, as tools/kaggle/gpu_e2e.py does), then precedent search seeded
by the passed context, then the situation gate (D-284), then one packet holding the law and the judgments that passed,
then the writer. Only questions whose judgments pass the gate make a prompt: P2 measures how the writer explains a
judgment, not the law alone (gpu_e2e measures that).

  1. precedent_e2e.py questions OUT    -> OUT/items.jsonl, OUT/q-kaggle/{questions.json, dev.json} (texts only)
  2. Kaggle q8push (KG_REV = the corpus run's) -> OUT/q/;  gpu_e2e.py pairs OUT;  Kaggle rrpush (KG_QUANT=nf4) -> OUT/rr/
  3. precedent_e2e.py packets OUT --labels RESULTS_JSON --pairs SITUATION_DIR
       the situation judge is REPLAYED from the writer's own labels of the same prompt (SITUATION_DIR/pairs.jsonl and
       the labelling run's results.json; evals/situation_pairs.py): identical prompts (1,265 of 1,265, D-284), so the
       served judge would read what was read. A candidate with no stored label is not passed (counted).
       -> OUT/gen/{prompts.json, config.json} for gen_smoke_kernel.py; OUT/precedent.json: per question the law's
       outcome, the gate's candidates, labels and kept judgments, the packet's sizes
  4. Kaggle smokepush -> results.json; tools/kaggle/model_compare_grade.py grades it (T1 includes the applies check)

Known differences from service, recorded: the GPU host's 8B paragraph chooser (D-176) is not configured here, so the
judge reads search's paragraph, as in the measured pairs.
Supreme Court paragraphs may appear: this is evaluation, not training (ai-train=no governs training sets only).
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

from tools.finetune.gpu_import import DEV_CHECK, encoder_for, gpu_reranker_info  # noqa: E402
from tools.kaggle.gpu_e2e import GEN_CONFIG, WRITER_ALIAS, _filters  # noqa: E402

GOLDEN = ROOT / "evals/golden"


def cmd_questions(a) -> int:
    import nizam.retrieval.rerank as RR
    from nizam.retrieval.candidates import dense_text
    from nizam.retrieval.query import parse
    from tools.kaggle.gpu_e2e import golden_items
    # D-355: the law is scoped exactly as gpu_e2e scopes it (the gate's calibration: the case's place plus federal
    # law, no territory), so B1's law packets are A1's and the 8B reranker's stored scores cover them; until 14 Dec
    # this set the territory too, which changed the candidates (214 of 254 RETRIEVAL_DEGRADED, every pair unscored).
    # The case's territory is still the precedent forum (the reader's courts).
    terr_of = {}
    for p in sorted(GOLDEN.glob("golden-pk-v1-set*.draft.jsonl")):
        for x in open(p, encoding="utf-8"):
            c = json.loads(x)
            terr_of[c["caseId"]] = c["scope"].get("territory")
    items = []
    for it in golden_items("dev"):
        if it["expected"] != "answer":
            continue
        terr = terr_of.get(it["request_id"])
        items.append(dict(it, forum_territory=terr if terr not in (None, "fed") else None))
    a.out.mkdir(parents=True, exist_ok=True)
    with open(a.out / "items.jsonl", "w", encoding="utf-8") as f:
        for it in items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")
    k = a.out / "q-kaggle"
    k.mkdir(exist_ok=True)
    texts = []
    for it in items:   # the raw question (precedent search embeds it) and the law search's dense text (glosses)
        texts += [it["question"], " ".join(dense_text(parse(it["question"]), windows=RR.SLATE_WINDOWS["gpu"]).split())]
    (k / "questions.json").write_text(json.dumps(list(dict.fromkeys(texts)), ensure_ascii=False), encoding="utf-8")
    shutil.copy(DEV_CHECK, k / "dev.json")
    (a.out / "config.json").write_text(json.dumps(dict(built=date.today().isoformat(), questions=len(items))))
    print(json.dumps(dict(questions=len(items), texts=len(set(texts)))))
    return 0


class ReplayJudge:
    """the situation judge replayed from the writer's stored labels of the identical prompt, by (question, judgment)"""

    def __init__(self, pairs_dir: Path, results: Path):
        sys.path.insert(0, str(ROOT / "evals"))
        from situation_gate_fit import labels_from
        labels = labels_from(results)
        self.by: dict = {}
        for x in open(pairs_dir / "pairs.jsonl", encoding="utf-8"):
            r = json.loads(x)
            if r["pid"] in labels:
                self.by[(r["case"], str(r["judgment_id"]))] = labels[r["pid"]]["label"]
        self.case = None
        self.missing = 0
        self.unlabelled: list = []

    def add(self, results: Path) -> None:
        """labels of a later labelling run (request ids "CASE|JUDGMENT", D-355): the same prompt, the base writer"""
        sys.path.insert(0, str(ROOT / "evals"))
        from situation_gate_fit import labels_from
        for rid, lab in labels_from(results).items():
            case, _, jid = str(rid).partition("|")
            if jid:
                self.by[(case, jid)] = lab["label"]

    def __call__(self, question, items, facts):
        from nizam.domain.precedent.situation import SCHEMA, SYSTEM, user_text
        out = []
        for it in items:
            lab = self.by.get((self.case, str(it.judgment_id)))
            if lab is None:
                self.missing += 1
                # D-355: the exact prompt the served judge would send, for a labelling run on the base writer
                self.unlabelled.append(dict(
                    request_id=f"{self.case}|{it.judgment_id}", json_schema=SCHEMA, max_tokens=400,
                    arms=[{"alias": "judge", "lora_scale": 0.0}],
                    messages=[{"role": "system", "content": SYSTEM},
                              {"role": "user", "content": user_text(question, it.court,
                                                                    facts.get(str(it.judgment_id), []), it.text)}]))
            out.append(lab)
        return out


def cmd_packets(a) -> int:
    from precomputed_reranker import PrecomputedReranker
    from nizam.domain.precedent import context_for, seed_from
    from nizam.domain.precedent.packet import coverage_of, packet_items
    from nizam.domain.precedent.situation import situation_gate
    from nizam.domain.precedent.context import PrecedentContext
    from nizam.generation.contracts import GenerationRequest
    from nizam.generation.packet import from_grounding, to_record
    from nizam.generation.prompt import compile_prompt
    from nizam.generation.providers.openai_compat import inline_refs
    from nizam.retrieval import gate as G
    from nizam.storage.authority import Subordinate
    enc = encoder_for(a.out)
    rr = PrecomputedReranker(gpu_reranker_info(), a.out / "rr-kaggle" / "pairs.jsonl", a.out / "rr" / "scores-qwen3-8b.npy")
    judge = ReplayJudge(a.pairs, a.labels)
    for extra in a.more_labels or []:
        judge.add(extra)
    prompts, report = [], []
    for it in (json.loads(x) for x in open(a.out / "items.jsonl", encoding="utf-8")):
        row = dict(request_id=it["request_id"], question=it["question"][:160])
        law = G.retrieve(it["question"], _filters(it), encoder=enc, reranker=rr)
        if not isinstance(law, G.GroundingContext):
            row.update(law="ABSTAIN", code=law.code)
            report.append(row)
            continue
        trr = law.trace.get("rerank") or {}
        if law.degraded or trr.get("precision") != "nf4":
            row.update(law="GPU_PATH_DEGRADED")
            report.append(row)
            continue
        row["law"] = "PASS"
        forum = Subordinate(it["forum_territory"]) if it.get("forum_territory") else None
        ungated = context_for(it["question"], as_of=date.fromisoformat(it["as_of"]), forum=forum, gate=False,
                              encoder=enc, **seed_from(law))
        judge.case = it["request_id"]
        prec = situation_gate(ungated, judge, judge_model=WRITER_ALIAS)
        tr = (getattr(prec, "trace", {}) or {}).get("situation") or {}
        row.update(precedent=type(prec).__name__ if isinstance(prec, PrecedentContext) else prec.code,
                   candidates=tr.get("candidates"), labels=tr.get("labels"), kept=tr.get("kept"))
        if not isinstance(prec, PrecedentContext):
            report.append(row)
            continue
        extra = packet_items(prec)
        packet = from_grounding(law, extra_items=extra, precedent_coverage=coverage_of(prec))
        pr = compile_prompt(GenerationRequest(request_id=it["request_id"], task="legal_answer", packet=packet))
        rec = to_record(packet)
        row.update(items=len(packet.items), judgment_items=len(extra), courts=sorted({i.court for i in prec.items}),
                   policy=pr.policy_version, prompt_chars=sum(len(m["content"]) for m in pr.messages))
        report.append(row)
        prompts.append(dict(request_id=it["request_id"], question=it["question"], messages=list(pr.messages),
                            json_schema=inline_refs(pr.json_schema), prompt_sha256=pr.sha256,
                            policy=pr.policy_version, packet=rec))
    g = a.out / "gen"
    g.mkdir(exist_ok=True)
    (g / "prompts.json").write_text(json.dumps(prompts, ensure_ascii=False), encoding="utf-8")
    # D-285: a law + judgment prompt can pass 32k tokens (P2: one HTTP 400); 64k a slot, never a trimmed packet
    cfg = dict(GEN_CONFIG, parallel=4, models=[dict(GEN_CONFIG["models"][0], ctx=65536)])
    (g / "config.json").write_text(json.dumps(cfg, indent=1), encoding="utf-8")
    (a.out / "precedent.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    c: dict = {}
    for r_ in report:
        k_ = f"law={r_.get('law')} precedent={r_.get('precedent')}"
        c[k_] = c.get(k_, 0) + 1
    if judge.unlabelled:      # D-355: what a labelling run must answer before these packets are final
        (a.out / "unlabelled.json").write_text(json.dumps(judge.unlabelled, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(dict(outcomes=c, prompts=len(prompts), unlabelled_candidates=judge.missing), indent=1))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    q = sub.add_parser("questions")
    q.add_argument("out", type=Path)
    k = sub.add_parser("packets")
    k.add_argument("out", type=Path)
    k.add_argument("--labels", type=Path, default=Path("/mnt/e/nizam-data/embed/out-situjudge/out/results.json"))
    k.add_argument("--pairs", type=Path, default=Path("/mnt/e/nizam-data/finetune/situation-dev"))
    k.add_argument("--more-labels", type=Path, action="append",
                   help="a later labelling run's results.json (request ids CASE|JUDGMENT; D-355)")
    a = ap.parse_args()
    return cmd_questions(a) if a.cmd == "questions" else cmd_packets(a)


if __name__ == "__main__":
    raise SystemExit(main())
