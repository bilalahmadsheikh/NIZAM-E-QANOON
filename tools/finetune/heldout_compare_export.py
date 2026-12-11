"""heldout_compare_export.py OUT [--heldout FILE] [--search DIR] : the held-out examples as prompts for the base 4-bit
writer and the tuned one (FINETUNE-PLAN §0.5, D-344).

The held-out examples (assemble.py step 5: laws whose md5 % 10 == 0, summaries by their judgment's id) were never trained
on. Each keeps its full prompt; its packet is in the graded chunk the example came from (prompts.jsonl, keyed by qid).
A prompt is matched only when the stored messages equal the held-out example's prompt messages exactly, and it is
compiled again from its packet (the schema and hash are the compiler's) and must still equal them, so both writers
answer exactly what the training set held out. Nothing is trimmed.

Writes OUT/prompts.json [{request_id, qid, task, question, messages, json_schema, prompt_sha256, packet}] in the shape
tools/kaggle/gen_smoke_kernel.py reads and tools/kaggle/model_compare_grade.py grades (task = the grader's task), and
OUT/references.json {qid: the trained target reply}. Exit 1 if any held-out example has no matching prompt or no longer
compiles to it.
"""
from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from nizam.generation.contracts import TRAINING_READING_LEVEL, GenerationRequest  # noqa: E402
from nizam.generation.packet import from_record  # noqa: E402
from nizam.generation.prompt import compile_prompt  # noqa: E402

DATA = Path("/mnt/e/nizam-data/finetune")
TASK_OF = {"statute": "legal_answer", "precedent": "legal_answer", "summary": "judgment_summary"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--heldout", type=Path, default=DATA / "assembly-6" / "heldout.jsonl")
    ap.add_argument("--search", type=Path, default=DATA)
    a = ap.parse_args()
    held = [json.loads(x) for x in open(a.heldout, encoding="utf-8")]
    want = {h["qid"]: h for h in held}
    found: dict = {}
    for p in sorted(x for x in a.search.rglob("prompts.jsonl") if x.is_file()):
        if "withdrawn" in str(p):
            continue
        for line in open(p, encoding="utf-8"):
            head = line[:300]                           # qid is the record's first field: skip the rest unparsed
            if not any(f'"{q}"' in head for q in want):
                continue
            r = json.loads(line)
            h = want.get(r.get("qid"))
            if h is None or r["qid"] in found or "packet" not in r:   # a Kaggle export copy holds no packet
                continue
            if [dict(m) for m in r["messages"]] == [dict(m) for m in h["messages"][:-1]]:
                found[r["qid"]] = (r, str(p.parent))
    missing = [q for q in want if q not in found]
    rows, refs, changed = [], {}, []
    for h in held:
        if h["qid"] not in found:
            continue
        r, _ = found[h["qid"]]
        # compiled again from the packet, as assemble.py's step 1 does: the schema and hash are the compiler's, and the
        # messages must still equal the held-out prompt byte for byte (a summary's stored row holds no schema)
        pr = compile_prompt(GenerationRequest(request_id=h["qid"], task=TASK_OF[h["task"]],
                                              packet=from_record(r["packet"]),
                                              reading_level=r.get("reading_level") or TRAINING_READING_LEVEL))
        if [dict(m) for m in pr.messages] != [dict(m) for m in h["messages"][:-1]]:
            changed.append(h["qid"])
            continue
        rows.append(dict(request_id=h["qid"], qid=h["qid"], task=TASK_OF[h["task"]], question=r.get("question"),
                         messages=[dict(m) for m in pr.messages], json_schema=pr.json_schema, prompt_sha256=pr.sha256,
                         packet=r["packet"]))
        refs[h["qid"]] = h["messages"][-1]["content"]
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "prompts.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    (a.out / "references.json").write_text(json.dumps(refs, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(dict(heldout=len(held), prompts=len(rows), missing=missing, prompt_changed=changed,
                          tasks=collections.Counter(h["task"] for h in held),
                          from_dirs=collections.Counter(d for _, d in found.values()))))
    return 1 if missing or changed else 0


if __name__ == "__main__":
    sys.exit(main())
