"""review_eval.py REVIEW.md ASSEMBLY GRADED_DIR [...] : the checks scored against a lawyer-style review (D-316).

REVIEW.md is a review of a lawyer sheet (docs/finetune-review/), its quick table one row per unfaithful claim:
"| E9 | tq-00630 | C1 | WRONG | <kind> | <problem> |". Every claim of a reviewed answer not in that table was judged
faithful. Each reviewed answer is graded again by today's checks (tools/finetune/grading.py: T0, render, T1, T4) from
its stored packet and reply; a claim the checks now reject is "caught". Prints, per check: the unfaithful claims it
catches (recall) and the faithful ones it rejects (false rejections), with every case listed.
"""
from __future__ import annotations

import collections
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from nizam.generation.packet import from_record  # noqa: E402
from tools.finetune.grading import grade  # noqa: E402

ROW = re.compile(r"^\|\s*E(\d+)\s*\|\s*([\w+\-]+)\s*\|\s*(C\d+)\s*\|\s*(WRONG|PARTLY)\s*\|\s*([^|]+?)\s*\|")
ANSWER = re.compile(r"^\|\s*E(\d+)\s*\(([\w+\-]+)\)")


def main() -> int:
    review, asm, graded = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3:]
    bad, answers = {}, set()
    for line in review.read_text(encoding="utf-8").splitlines():
        m = ROW.match(line)
        if m:
            bad[(m.group(2), m.group(3))] = (m.group(4), m.group(5))
        m = ANSWER.match(line)
        if m:
            answers.add(m.group(2))
    replies = {}
    for x in open(asm / "train.jsonl", encoding="utf-8"):
        r = json.loads(x)
        if r["qid"] in answers:
            replies[r["qid"]] = r["messages"][-1]["content"]
    packets = {}
    for d in graded:
        p = Path(d) / "prompts.jsonl"
        if p.exists():
            for x in open(p, encoding="utf-8"):
                r = json.loads(x)
                if r["qid"] in answers and r.get("packet"):
                    packets[r["qid"]] = r["packet"]
    from nizam.generation.render import DatabaseReader
    reader = DatabaseReader()
    caught = collections.defaultdict(list)       # reason class -> [(qid, claim, label)]
    total_claims, missing = 0, sorted(answers - set(replies) - set(packets))
    for qid in sorted(answers):
        if qid not in replies or qid not in packets:
            continue
        task = "judgment_summary" if qid.startswith("sm-") else "legal_answer"
        g = grade(from_record(packets[qid]), qid, replies[qid], "stop", reader, task=task)
        total_claims += g.claims
        for cid, reason in g.rejected:
            cls = (reason or "?").split(":")[0]
            caught[cls].append((qid, cid, "UNFAITHFUL" if (qid, cid) in bad else "faithful", reason))
    n_bad = len(bad)
    hit = {(q, c) for v in caught.values() for q, c, lab, _ in v if lab == "UNFAITHFUL"}
    false = [(q, c, cls, r) for cls, v in caught.items() for q, c, lab, r in v if lab == "faithful"]
    print(json.dumps(dict(answers=len(answers), graded=len(answers) - len(missing), claims=total_claims,
                          unfaithful_labelled=n_bad, caught=len(hit), false_rejections=len(false),
                          by_check={k: dict(unfaithful=sum(1 for x in v if x[2] == "UNFAITHFUL"),
                                            faithful=sum(1 for x in v if x[2] == "faithful")) for k, v in caught.items()},
                          not_caught=sorted(f"{q} {c} ({bad[(q, c)][0]}, {bad[(q, c)][1]})" for q, c in set(bad) - hit),
                          missing=missing), indent=1))
    def claim_of(qid, cid):
        try:
            d = json.loads(replies[qid])
        except ValueError:
            return "", []
        for b in d.get("blocks") or ():
            for cl in b.get("claims") or ():
                if cl.get("claim_id") == cid:
                    return f"[{b.get('kind')}] {cl.get('text')}", [s.get("quote") for s in cl.get("support") or ()
                                                                 if s.get("quote")]
        return "", []
    print("\nFALSE REJECTIONS (faithful claims the checks reject):")
    for q, c, cls, r in false:
        text, quotes = claim_of(q, c)
        print(f"  {q} {c}: {r[:120]}\n      CLAIM {text[:300]}\n      QUOTE {(quotes or [''])[0][:300]}")
    print("\nCAUGHT:")
    for cls, v in caught.items():
        for q, c, lab, r in v:
            if lab == "UNFAITHFUL":
                print(f"  {q} {c} [{bad[(q, c)][0]}, {bad[(q, c)][1]}]: {r[:160]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
