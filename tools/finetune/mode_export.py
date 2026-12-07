"""mode_export.py OUT [--statute] [--precedent] [--summary] [--situations DIR] : the training prompts under audiences (D-308).

Every training prompt is compiled again from its stored packet with ONE audience (citizen, lawyer, judge, student),
assigned deterministically (md5 of the qid) with weights by the question's kind:

  situation (a person's facts, English, Urdu or Roman Urdu)   citizen .55  lawyer .15  judge .15  student .15
  template, lookup or definition question                     citizen .10  lawyer .35  judge .20  student .35
  law + judgment answer (P3)                                  citizen .20  lawyer .30  judge .25  student .25
  judgment summary                                            citizen .30  lawyer .25  judge .20  student .25

The template cap (D-308: at most 15% of statute examples) is applied BEFORE generation, so no GPU time goes to answers
the assembly would drop: every non-template prompt; one template per law taught by templates only (breadth); then
templates at random up to 15% of what is generated. Each prompt keeps its reply count `k` (FINETUNE-PLAN §3:
easy 1, medium 2, hard 4); law + judgment prompts take 2 and summaries 3, as generated before.
Replies are never cut (owner): answers may run to 4,000 tokens, summaries 8,000; every slot is 64k.

Writes OUT/<task>/chunk-NN/{prompts.jsonl, config.json} for gen_smoke_kernel.py (packets included, for grading) and
OUT/manifest.json (counts by task, mode, kind; the template selection).
"""
from __future__ import annotations

import argparse
import collections
import glob
import hashlib
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from nizam.generation.contracts import TRAINING_READING_LEVEL  # noqa: E402
from tools.finetune.assemble import is_template  # noqa: E402
from tools.kaggle.gpu_e2e import GEN_CONFIG  # noqa: E402

F = Path("/mnt/e/nizam-data/finetune")
WEIGHTS = {
    "situation": (("citizen", .55), ("lawyer", .15), ("judge", .15), ("student", .15)),
    "lookup": (("citizen", .10), ("lawyer", .35), ("judge", .20), ("student", .35)),
    "precedent": (("citizen", .20), ("lawyer", .30), ("judge", .25), ("student", .25)),
    "summary": (("citizen", .30), ("lawyer", .25), ("judge", .20), ("student", .25)),
}
CHUNK = {"statute": 324, "precedent": 250, "summary": 100, "situations": 324}
MAX_TOKENS = {"legal_answer": 4000, "judgment_summary": 8000}


def kind_of(question: str) -> str:
    q = question or ""
    if is_template(q) or re.match(r"(?i)\s*what (?:does|is) .{0,60}\bmean", q) or re.search(r"(?i)\bdefin", q[:60]):
        return "lookup"
    return "situation"


def mode_for(qid: str, kind: str) -> str:
    x = int(hashlib.md5(f"aud1|{qid}".encode()).hexdigest(), 16) % 10_000 / 10_000
    acc = 0.0
    for mode, w in WEIGHTS[kind]:
        acc += w
        if x < acc:
            return mode
    return WEIGHTS[kind][-1][0]


def statute_rows() -> list[dict]:
    """the statute export's prompts (each with its k) joined to the graded packets"""
    packets = {}
    for d in glob.glob(str(F / "full1q4/graded/chunk-*")):
        for x in open(Path(d) / "prompts.jsonl", encoding="utf-8"):
            r = json.loads(x)
            packets[r["qid"]] = r["packet"]
    out = []
    for d in sorted(glob.glob(str(F / "full1q4/chunk-*"))):
        for x in open(Path(d) / "prompts.jsonl", encoding="utf-8"):
            r = json.loads(x)
            if r["qid"] in packets:
                out.append(dict(qid=r["qid"], k=int(r.get("k") or 1), packet=packets[r["qid"]]))
    return out


def select_templates(rows: list[dict], cap: float, seed: int) -> tuple[list[dict], dict]:
    law = lambda r: next((dict(i.get("facts") or []).get("instrument_id") for i in r["packet"]["items"]
                          if i["kind"] == "provision"), None)
    tmpl = [r for r in rows if is_template(r["packet"]["question"])]
    rest = [r for r in rows if not is_template(r["packet"]["question"])]
    taught = {law(r) for r in rest}
    keep, seen = [], set()
    for r in tmpl:                                          # breadth: one template per law not otherwise taught
        lw = law(r)
        if lw not in taught and lw not in seen:
            keep.append(r)
            seen.add(lw)
    others = [r for r in tmpl if r not in keep]
    random.Random(seed).shuffle(others)
    budget = max(0, int(cap * (len(rest) + len(keep)) / (1 - cap)) - len(keep))
    keep += others[:budget]
    return rest + keep, dict(templates=len(tmpl), kept=len(keep), protected=len(seen), dropped=len(tmpl) - len(keep),
                             non_template=len(rest))


def compile_rows(task_name: str, rows: list[dict], task: str, kind_fixed: str | None, k_default: int,
                 legacy: bool = False):
    from nizam.generation.contracts import GenerationRequest
    from nizam.generation.packet import from_record
    from nizam.generation.prompt import compile_prompt
    from nizam.generation.providers.openai_compat import inline_refs
    out = []
    for r in rows:
        packet = from_record(r["packet"])
        kind = kind_fixed or kind_of(packet.question)
        # D-309 (owner): --legacy compiles every prompt at the training level (no audience section), as every other
        # training example; the modes then come from the served prompt only
        mode = TRAINING_READING_LEVEL if legacy else mode_for(r["qid"], kind)
        pr = compile_prompt(GenerationRequest(request_id=r["qid"], task=task, packet=packet, reading_level=mode))
        out.append(dict(qid=r["qid"], request_id=r["qid"], task=task, reading_level=mode, kind=kind,
                        k=int(r.get("k") or k_default), messages=list(pr.messages),
                        json_schema=inline_refs(pr.json_schema), prompt_sha256=pr.sha256, policy=pr.policy_version,
                        packet=r["packet"]))
    return out


def write(out: Path, task_name: str, prompts: list[dict], task: str):
    cfg = dict(GEN_CONFIG, k=1, temperature=0.7, time_budget_s=36000, parallel=4, max_tokens=MAX_TOKENS[task],
               models=[dict(GEN_CONFIG["models"][0], ctx=65536)])
    size = CHUNK[task_name]
    for n, i in enumerate(range(0, len(prompts), size)):
        ch = out / task_name / f"chunk-{n:02d}"
        ch.mkdir(parents=True, exist_ok=True)
        with open(ch / "prompts.jsonl", "w", encoding="utf-8", newline="\n") as f:
            for p in prompts[i:i + size]:
                f.write(json.dumps(p, ensure_ascii=False) + "\n")
        (ch / "config.json").write_text(json.dumps(cfg), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--statute", action="store_true")
    ap.add_argument("--precedent", action="store_true")
    ap.add_argument("--summary", action="store_true")
    ap.add_argument("--situations", type=Path, help="a rewrite import's prompts.jsonl directory (rw2)")
    ap.add_argument("--template-cap", type=float, default=0.15)
    ap.add_argument("--seed", type=int, default=308)
    ap.add_argument("--legacy", action="store_true", help="D-309: compile at the training level, no audience section")
    a = ap.parse_args()
    manifest: dict = {}
    if a.statute:
        rows, sel = select_templates(statute_rows(), a.template_cap, a.seed)
        p = compile_rows("statute", rows, "legal_answer", None, 1)
        write(a.out, "statute", p, "legal_answer")
        manifest["statute"] = dict(prompts=len(p), replies=sum(x["k"] for x in p), templates=sel)
    if a.precedent:
        rows = [json.loads(x) for f in sorted(glob.glob(str(F / "p3/packets/chunk-*.jsonl")))
                for x in open(f, encoding="utf-8")]
        p = compile_rows("precedent", rows, "legal_answer", "precedent", 2)
        write(a.out, "precedent", p, "legal_answer")
        manifest["precedent"] = dict(prompts=len(p), replies=sum(x["k"] for x in p))
    if a.summary:
        rows = [json.loads(x) for f in sorted(glob.glob(str(F / "sumtrain1/chunk-*/prompts.jsonl")) +
                                                glob.glob(str(F / "sumtrain2/chunk-*/prompts.jsonl")))
                for x in open(f, encoding="utf-8")]
        p = compile_rows("summary", rows, "judgment_summary", "summary", 3)
        write(a.out, "summary", p, "judgment_summary")
        manifest["summary"] = dict(prompts=len(p), replies=sum(x["k"] for x in p))
    if a.situations:
        rows = [json.loads(x) for x in open(a.situations / "prompts.jsonl", encoding="utf-8")]
        p = compile_rows("situations", rows, "legal_answer", "situation", 2, legacy=a.legacy)
        write(a.out, "situations", p, "legal_answer")
        manifest["situations"] = dict(prompts=len(p), replies=sum(x["k"] for x in p))
    for t in list(manifest):
        ps = [json.loads(x) for f in glob.glob(str(a.out / t / "chunk-*/prompts.jsonl")) for x in open(f, encoding="utf-8")]
        manifest[t]["modes"] = dict(collections.Counter(x["reading_level"] for x in ps))
        manifest[t]["kinds"] = dict(collections.Counter(x["kind"] for x in ps))
        manifest[t]["chunks"] = len(glob.glob(str(a.out / t / "chunk-*")))
    prev = a.out / "manifest.json"
    old = json.loads(prev.read_text(encoding="utf-8")) if prev.exists() else {}
    old.update(manifest)
    prev.write_text(json.dumps(old, indent=1), encoding="utf-8")
    print(json.dumps(manifest, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
