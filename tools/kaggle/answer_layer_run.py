"""answer_layer_run.py build|split : the D-354/D-355 golden-dev measurement in one or two Kaggle writer sessions.

    build OUT --a1 A1_GEN --lora GGUF [--judge UNLABELLED_JSON ...] [--halves 2]
        OUT/run-{a,b}/{prompts.json, config.json, <lora>}: the A1 prompts (Chapter and Part lines, arm "tuned"), the
        same packets with those lines removed (request id "<id>~nodiv", arm "nodiv": the paired control, so the
        comparison isolates the lines and nothing else), and the situation judge's missing labels (arm "judge", the
        BASE writer: lora_scale 0, max_tokens 400, as calibrated, D-284). The shipped adapter is the server's lora;
        every arm is a request-level scale (gen_smoke_kernel.py, D-344). OUT/grade/prompts.json holds both answer
        sets for model_compare_grade.py.
    split OUT RESULTS_JSON [RESULTS_JSON ...]
        OUT/grade/results.json (answers, both arms) and OUT/labels.json (judge replies, request id CASE|JUDGMENT, for
        precedent_e2e.py packets --more-labels).

8B GPU retrieval only (owner): the A1 packets were built from the 8B encoder's and the 8B reranker's Kaggle scores
replayed into retrieve() (gpu_e2e.py). Nothing here trims a prompt or an output.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

NODIV = "~nodiv"
# the head line of an evidence item, then the D-354 division line under it
IN_LINE = re.compile(r"(\nE\d+ [^\n]*)\nIn: [^\n]*")


def strip_divisions(messages: list) -> tuple[list, int]:
    out, n = [], 0
    for m in messages:
        if m["role"] == "user":
            text, k = IN_LINE.subn(r"\1", m["content"])
            n += k
            m = dict(m, content=text)
        out.append(m)
    return out, n


def cmd_build(a) -> int:
    a1 = json.loads((a.a1 / "prompts.json").read_text(encoding="utf-8"))
    cfg = json.loads((a.a1 / "config.json").read_text(encoding="utf-8"))
    rows, grade, removed = [], [], 0
    for p in a1:
        rows.append(dict(p, arms=[{"alias": "tuned", "lora_scale": 1.0}]))
        msgs, n = strip_divisions(p["messages"])
        removed += n
        ctl = dict(p, request_id=p["request_id"] + NODIV, messages=msgs,
                   prompt_sha256=hashlib.sha256(json.dumps(msgs, ensure_ascii=False).encode()).hexdigest(),
                   arms=[{"alias": "nodiv", "lora_scale": 1.0}])
        rows.append(ctl)
        grade += [p, ctl]
    judge = []
    for j in a.judge or []:
        judge += json.loads(j.read_text(encoding="utf-8"))
    seen = set()
    judge = [x for x in judge if not (x["request_id"] in seen or seen.add(x["request_id"]))]
    # interleave so each half carries its share of both arms and of the labels
    halves = [[] for _ in range(a.halves)]
    pairs = [rows[i:i + 2] for i in range(0, len(rows), 2)]
    for i, pr in enumerate(pairs):
        halves[i % a.halves] += pr
    for i, x in enumerate(judge):
        halves[i % a.halves].append(x)
    model = dict(cfg["models"][0], ctx=65536)               # a law + judgment packet can pass 32k (D-285)
    run_cfg = dict(cfg, models=[model], lora=a.lora.name, parallel=2, max_tokens=8000, time_budget_s=34200)
    run_cfg.pop("arms", None)
    a.out.mkdir(parents=True, exist_ok=True)
    for i, h in enumerate(halves):
        d = a.out / f"run-{'abcdefgh'[i]}"
        d.mkdir(exist_ok=True)
        (d / "prompts.json").write_text(json.dumps(h, ensure_ascii=False), encoding="utf-8")
        (d / "config.json").write_text(json.dumps(run_cfg, indent=1), encoding="utf-8")
        if not (d / a.lora.name).exists():
            shutil.copy2(a.lora, d / a.lora.name)
    g = a.out / "grade"
    g.mkdir(exist_ok=True)
    (g / "prompts.json").write_text(json.dumps(grade, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(dict(a1=len(a1), control=len(a1), division_lines_removed=removed, judge=len(judge),
                          halves=[len(h) for h in halves]), indent=1))
    return 0


def cmd_split(a) -> int:
    answers, labels, meta = [], [], {}
    for r in a.results:
        res = json.loads(r.read_text(encoding="utf-8"))
        meta[str(r)] = {k: v for k, v in res.items() if k != "replies"}
        for x in res.get("replies", []):
            (labels if x.get("alias") == "judge" else answers).append(x)
    g = a.out / "grade"
    g.mkdir(parents=True, exist_ok=True)
    (g / "results.json").write_text(json.dumps(dict(replies=answers, runs=meta), ensure_ascii=False, indent=1),
                                    encoding="utf-8")
    (a.out / "labels.json").write_text(json.dumps(dict(replies=labels, runs=meta), ensure_ascii=False, indent=1),
                                       encoding="utf-8")
    print(json.dumps(dict(answers=len(answers), labels=len(labels),
                          errors=sum(1 for x in answers + labels if x.get("error"))), indent=1))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("out", type=Path)
    b.add_argument("--a1", type=Path, required=True)
    b.add_argument("--lora", type=Path, required=True)
    b.add_argument("--judge", type=Path, action="append")
    b.add_argument("--halves", type=int, default=2)
    s = sub.add_parser("split")
    s.add_argument("out", type=Path)
    s.add_argument("results", type=Path, nargs="+")
    a = ap.parse_args()
    return cmd_build(a) if a.cmd == "build" else cmd_split(a)


if __name__ == "__main__":
    raise SystemExit(main())
