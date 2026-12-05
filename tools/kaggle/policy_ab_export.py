"""policy_ab_export.py OUT [--sets DIR ...] : the same prompts recompiled under the current policy, for an A/B (D-228).

A policy change is measured on prompts whose replies under the old policy are already graded:
  - the 39 comparison prompts (`legalcmp3-20261130/prompts.json`, the set legalcmp4 and writercmp3 answered), and
  - the 200 pilot prompts (`finetune/pilot3/prompts.jsonl`, the full build with packets; their k=0 replies were at
    temperature 0).
Each packet is recompiled by `compile_prompt` (the production compiler) with the same request id and task. Before a
row is written, the user message is checked: with the LAWS block taken out it must equal the stored one, word for word,
so the A/B changes the policy and the LAWS block and nothing else. OUT/prompts.json has the shape gen_smoke_kernel.py
reads and model_compare_grade.py grades; OUT/config.json asks one reply per prompt at temperature 0.
Statute text and generated questions only: no judgment text, no user data.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from nizam.generation.contracts import GenerationRequest  # noqa: E402
from nizam.generation.packet import from_record  # noqa: E402
from nizam.generation.prompt import POLICY_VERSION, compile_prompt  # noqa: E402
from nizam.generation.providers.openai_compat import inline_refs  # noqa: E402

DATA = Path("/mnt/e/nizam-data")
# the LAWS block (policy /5): its header line and its quoted-name lines, wherever it stands. D-269: prompts built under
# /7 (the held-out laws of full1) have it, but not always just before EVIDENCE, so it is matched by its own lines and
# set aside on BOTH sides; prompts built before /5 have none, and for them this is a no-op
LAWS = re.compile(r'\n\nLAWS \(the only names[^\n]*(?:\n"[^\n]*)*')
NONCE = re.compile(r"<<(DATA|END) [0-9a-f]{16}")
TIMINGS = re.compile(r'"\w+_ms": (?:-?[\d.]+|\{[^{}]*\}), ')


FINDINGS = re.compile(r"FINDINGS: [^\n]*")
COUNTED = ("omitted", "continued_definitions")          # D-233: counts now, provision ids before


def _findings(user: str) -> dict:
    """the FINDINGS line's object without the keys policy /6 turned into counts, nor any timing"""
    m = FINDINGS.search(user)
    if not m:
        return {}
    d = json.loads(m.group(0)[len("FINDINGS: "):])

    def strip(x):
        if isinstance(x, dict):
            return {k: strip(v) for k, v in x.items() if k not in COUNTED and not k.endswith("_ms")}
        return x
    return strip(d)


def rows_of(path: Path) -> list[dict]:
    if path.suffix == ".json":
        return json.loads(path.read_text(encoding="utf-8"))
    return [json.loads(x) for x in open(path, encoding="utf-8")]


def recompile(row: dict) -> dict:
    rid = row.get("request_id") or row["qid"]
    packet = from_record(row["packet"])
    pr = compile_prompt(GenerationRequest(request_id=rid, task="legal_answer", packet=packet))
    new_user, old_user = pr.messages[1]["content"], row["messages"][1]["content"]
    # D-216 changed two things after these prompts were built: the delimiter's nonce is derived differently, and the
    # assembly timings left FINDINGS. Neither is a change of policy, so both are left out of the comparison.
    # D-233 (policy /6) gave the model FINDINGS' omitted units and continued definitions as counts, not provision ids:
    # that line is compared with those two keys set aside, every other finding word for word
    new_f, old_f = _findings(new_user), _findings(TIMINGS.sub("", old_user))
    if new_f != old_f:
        raise SystemExit(f"{rid}: FINDINGS changed beyond the omitted counts")
    if NONCE.sub("<<\\1>>", FINDINGS.sub("", LAWS.sub("", new_user))) != \
            NONCE.sub("<<\\1>>", FINDINGS.sub("", TIMINGS.sub("", LAWS.sub("", old_user)))):
        raise SystemExit(f"{rid}: the user message changed beyond the LAWS block and FINDINGS' counts")
    return dict(request_id=rid, question=row.get("question") or packet.question, messages=list(pr.messages),
                json_schema=inline_refs(pr.json_schema), prompt_sha256=pr.sha256, packet=row["packet"])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--sets", nargs="+", type=Path,
                    default=[DATA / "embed/legalcmp3-20261130/prompts.json", DATA / "finetune/pilot3/prompts.jsonl"])
    a = ap.parse_args()
    rows, seen = [], set()
    for s in a.sets:
        for r in rows_of(s):
            x = recompile(r)
            if x["request_id"] not in seen:
                seen.add(x["request_id"])
                rows.append(x)
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "prompts.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    (a.out / "config.json").write_text(json.dumps(dict(k=1, temperature=0.0, time_budget_s=37800)))
    print(json.dumps(dict(policy=POLICY_VERSION, prompts=len(rows), sets=[str(s) for s in a.sets])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
