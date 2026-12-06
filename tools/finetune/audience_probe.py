"""audience_probe.py export|grade OUT : D-308's probe -- does the writer change register by audience, and still pass?

  export OUT [--seed s308]  40 statute training questions (20 English situations, 10 template questions, 10 Urdu or
                            Roman Urdu), from the statute export's stored packets, each compiled in all four modes
                            (citizen, lawyer, judge, student): 160 prompts, one Kaggle chunk (temperature 0, one reply
                            each, 64k slots, 8,000-token replies)
  grade OUT                 every reply through the served checks (T0, render, T1, T4); per mode: verified, clean, the
                            refusal codes, the law's terms kept (D-233), words per claim and the share of long claims;
                            then the same question's short answer in the four modes, for the author to read

The questions come from the training export, so they are never the golden exam's (D-211). The probe decides whether
the full regeneration under audiences (D-308 step 4) goes ahead and how modes are assigned.
"""
from __future__ import annotations

import argparse
import collections
import glob
import json
import random
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.kaggle.gpu_e2e import GEN_CONFIG  # noqa: E402

F = Path("/mnt/e/nizam-data/finetune")
MODES = ("citizen", "lawyer", "judge", "student")


def kind(q: str) -> str:
    if re.search("[؀-ۿ]", q) or re.search(r"(?i)\b(main|mera|meri|kya|hai|mein)\b", q):
        return "urdu"
    if re.match(r"(?i)what does (?:the law|section|the .{3,120}? say about)", q) or re.match(r"(?i)what is the (?:punishment|penalty)", q):
        return "template"
    if len(q) > 90:
        return "scenario"
    return "other"


def cmd_export(a) -> int:
    from nizam.generation.contracts import GenerationRequest
    from nizam.generation.packet import from_record
    from nizam.generation.prompt import compile_prompt
    from nizam.generation.providers.openai_compat import inline_refs
    rows = []
    for d in sorted(glob.glob(str(F / "full1q4/graded/chunk-*"))):
        rows += [json.loads(x) for x in open(Path(d) / "prompts.jsonl", encoding="utf-8")]
    rng = random.Random(a.seed)
    rng.shuffle(rows)
    want = {"scenario": 20, "template": 10, "urdu": 10}
    pick = []
    for r in rows:
        k = kind(r["packet"]["question"])
        if want.get(k, 0) > 0:
            want[k] -= 1
            pick.append((k, r))
    prompts = []
    for k, r in pick:
        packet = from_record(r["packet"])
        for mode in MODES:
            pr = compile_prompt(GenerationRequest(request_id=f"{r['qid']}@{mode}", task="legal_answer", packet=packet,
                                                  reading_level=mode))
            prompts.append(dict(qid=f"{r['qid']}@{mode}", request_id=f"{r['qid']}@{mode}", task="legal_answer",
                                reading_level=mode, form=k, messages=list(pr.messages),
                                json_schema=inline_refs(pr.json_schema), prompt_sha256=pr.sha256,
                                policy=pr.policy_version, packet=r["packet"]))
    ch = a.out / "chunk-00"
    ch.mkdir(parents=True, exist_ok=True)
    with open(ch / "prompts.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for p in prompts:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
    cfg = dict(GEN_CONFIG, parallel=4, max_tokens=8000, models=[dict(GEN_CONFIG["models"][0], ctx=65536)])
    (ch / "config.json").write_text(json.dumps(cfg), encoding="utf-8")
    print(json.dumps(dict(questions=len(pick), prompts=len(prompts), forms=dict(collections.Counter(k for k, _ in pick)),
                          policies=dict(collections.Counter(p["policy"] for p in prompts)))))
    return 0


def cmd_grade(a) -> int:
    from nizam.generation.packet import from_record
    from nizam.generation.render import DatabaseReader
    from tools.finetune.grading import grade
    prompts = {json.loads(x)["qid"]: json.loads(x) for x in open(a.out / "chunk-00" / "prompts.jsonl", encoding="utf-8")}
    reader = DatabaseReader()
    by = collections.defaultdict(lambda: collections.Counter())
    words = collections.defaultdict(list)
    retention = collections.defaultdict(list)
    shorts = collections.defaultdict(dict)
    for r in (json.loads(x) for x in open(a.out / "replies" / "chunk-00.jsonl", encoding="utf-8")):
        p = prompts[r["qid"]]
        mode, base = p["reading_level"], r["qid"].split("@")[0]
        c = by[mode]
        c["replies"] += 1
        if r.get("failure") or not r.get("text"):
            c["no_reply"] += 1
            continue
        g = grade(from_record(p["packet"]), r["qid"], r["text"], r.get("finish") or "stop", reader)
        c["verified"] += g.verified
        c["clean"] += g.clean
        c[g.outcome if not g.verified else ("VERIFIED_CLEAN" if g.clean else "VERIFIED_WITH_DROPS")] += 1
        retention[mode].append(g.term_retention)
        try:
            d = json.loads(r["text"])
        except ValueError:
            continue
        for b in d.get("blocks") or ():
            for cl in b.get("claims") or ():
                words[mode].append(len(cl.get("text", "").split()))
                if b.get("kind") == "short_answer":
                    shorts[base].setdefault(mode, cl.get("text"))
        shorts[base]["_q"] = p["packet"]["question"]
    out = {}
    for m in MODES:
        w = words[m]
        out[m] = dict(by[m], words_per_claim=round(statistics.mean(w), 1) if w else None,
                      long_claims_over_30_words=round(sum(x > 30 for x in w) / len(w), 3) if w else None,
                      term_retention=round(statistics.mean(retention[m]), 3) if retention[m] else None)
    (a.out / "graded.json").write_text(json.dumps(dict(modes=out, shorts=shorts), indent=1, ensure_ascii=False),
                                       encoding="utf-8")
    print(json.dumps(out, indent=1))
    for base, s in list(shorts.items())[:a.show]:
        print(f"\nQ: {s.get('_q', '')[:220]}")
        for m in MODES:
            print(f"  [{m}] {s.get(m)}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("export")
    e.add_argument("out", type=Path)
    e.add_argument("--seed", default="s308")
    g = sub.add_parser("grade")
    g.add_argument("out", type=Path)
    g.add_argument("--show", type=int, default=6)
    a = ap.parse_args()
    return cmd_export(a) if a.cmd == "export" else cmd_grade(a)


if __name__ == "__main__":
    raise SystemExit(main())
