"""coverage_regen.py OUT CONFIG GRADED_DIR [GRADED_DIR ...] : the law + judgment prompts again, with the precedent
coverage as plain lines (D-313), for the writer to answer afresh.

The precedent round (p3) stored each packet's `precedent_coverage` as str() of the coverage rows, a Python repr
("{'court_code': 'LHC', 'first_decided': datetime.date(2009, 1, 5), ..., 'judgments': Decimal('8063'), ...}"), and every
precedent prompt showed it in FINDINGS. The served code now writes one plain line a court (packet.coverage_line). Here
each stored repr is read back (only date and Decimal are allowed in it) and rewritten as that line; nothing else in the
packet changes, nothing is re-retrieved. Each prompt is compiled again by today's compiler at the level it was made with.

Check, per prompt: the system message is unchanged and the user message differs from the stored one only in its
FINDINGS line; a repr that does not parse, or any other difference, stops the run. A changed prompt means a new answer
(D-281.4), so OUT/chunk-NN/{prompts.jsonl, config.json} is a chunk gen_chain.sh answers, and select_examples.py grades
(each row keeps its packet, task and reading level).
"""
from __future__ import annotations

import ast
import json
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from nizam.domain.precedent.packet import coverage_line  # noqa: E402
from nizam.generation.contracts import TRAINING_READING_LEVEL, GenerationRequest  # noqa: E402
from nizam.generation.packet import from_record  # noqa: E402
from nizam.generation.prompt import compile_prompt  # noqa: E402
from nizam.generation.providers.openai_compat import inline_refs  # noqa: E402


def _value(node):
    """a literal of the stored repr: constants, and datetime.date(y, m, d) / Decimal('n') calls only"""
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Call) and not node.keywords:
        f = node.func
        name = (f"{f.value.id}.{f.attr}" if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name)
                else f.id if isinstance(f, ast.Name) else None)
        args = [_value(a) for a in node.args]
        if name == "datetime.date" and len(args) == 3 and all(isinstance(a, int) for a in args):
            return date(*args)
        if name == "Decimal" and len(args) == 1 and isinstance(args[0], str):
            return Decimal(args[0])
    raise ValueError(f"not a coverage literal: {ast.dump(node)[:120]}")


def from_repr(s: str) -> dict:
    tree = ast.parse(s, mode="eval").body
    if not isinstance(tree, ast.Dict):
        raise ValueError(f"not a dict: {s[:80]}")
    return {_value(k): _value(v) for k, v in zip(tree.keys, tree.values)}


def fixed(cov: list) -> list:
    out = []
    for c in cov:
        if isinstance(c, str) and c.startswith("{"):
            out.append(coverage_line(from_repr(c)))
        elif isinstance(c, dict):
            out.append(coverage_line(c))
        else:
            out.append(c)
    return out


def only_findings_differ(old: str, new: str) -> bool:
    """the DATA fences' nonce comes from the packet digest, which covers the coverage: the old nonce is read as the new
    one, then every line but FINDINGS must match byte for byte"""
    import re
    na, nb = (re.search(r"<<DATA (\w+) ", s) for s in (old, new))
    if na and nb:
        old = old.replace(na.group(1), nb.group(1))
    a, b = old.split("\n"), new.split("\n")
    return len(a) == len(b) and all(x == y or (x.startswith("FINDINGS: ") and y.startswith("FINDINGS: "))
                                    for x, y in zip(a, b))


def main() -> int:
    if len(sys.argv) < 4:
        raise SystemExit(__doc__)
    out, cfg = Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    report = {}
    for i, d in enumerate(sys.argv[3:]):
        rows = [json.loads(x) for x in open(Path(d) / "prompts.jsonl", encoding="utf-8")]
        new, changed = [], 0
        for r in rows:
            pk = dict(r["packet"])
            pk["precedent_coverage"] = fixed(list(pk.get("precedent_coverage") or ()))
            level = r.get("reading_level") or TRAINING_READING_LEVEL
            pr = compile_prompt(GenerationRequest(request_id=r["qid"], task=r.get("task") or "legal_answer",
                                                  packet=from_record(pk), reading_level=level))
            msgs = [dict(m) for m in pr.messages]
            old = [dict(m) for m in r["messages"]]
            if msgs[0] != old[0]:
                raise SystemExit(f"{d} {r['qid']}: the system message changed")
            if not only_findings_differ(old[1]["content"], msgs[1]["content"]):
                raise SystemExit(f"{d} {r['qid']}: the user message changed outside FINDINGS")
            if "datetime.date" in msgs[1]["content"] or "Decimal(" in msgs[1]["content"]:
                raise SystemExit(f"{d} {r['qid']}: a repr is still in the prompt")
            changed += msgs != old
            new.append(dict(qid=r["qid"], request_id=r.get("request_id") or r["qid"], task="legal_answer",
                            reading_level=level, k=int(r.get("k") or cfg.get("k_default", 2)), messages=msgs,
                            json_schema=inline_refs(pr.json_schema), packet=pk))
        o = out / f"chunk-{i:02d}"
        o.mkdir(parents=True, exist_ok=True)
        with open(o / "prompts.jsonl", "w", encoding="utf-8") as f:
            for r in new:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        (o / "config.json").write_text(json.dumps({k: v for k, v in cfg.items() if k != "k_default"}))
        report[str(o)] = dict(source=d, prompts=len(new), changed=changed, replies=sum(r["k"] for r in new))
    print(json.dumps(report, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
