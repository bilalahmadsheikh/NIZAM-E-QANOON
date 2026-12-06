"""model_compare_grade.py PROMPTS_DIR RESULTS_JSON : grade a multi-model run (D-212) through the production checks.

PROMPTS_DIR holds prompts.json (tools/kaggle/gen_smoke_export.py); RESULTS_JSON is the kernel's results.json from
gen_smoke_kernel.py with config "models". Every reply is graded by tools/finetune/grading.py (T0 with quotes located,
the renderer against the database, T1, T4), the same path as a served answer. Prints, per model: answered (no error),
verified, clean (D-211), claims rendered of claims made, the T0 refusal codes, seconds and output tokens; writes the
table and every reply's grade to RESULTS_JSON's folder as compare.json.
"""
from __future__ import annotations

import collections
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from nizam.generation.packet import from_record  # noqa: E402
from tools.finetune.grading import grade  # noqa: E402


def unfence(text: str) -> str:
    """a model run without the schema grammar ("grammar": false) may wrap its JSON in a ```json fence; the fence is
    removed before grading so the comparison judges the answer, not the wrapping. A grammar-bound reply has none."""
    t = text.strip()
    if t.startswith("```"):
        t = t.split("\n", 1)[1] if "\n" in t else ""
        if t.rstrip().endswith("```"):
            t = t.rstrip()[:-3]
    return t if t != text.strip() else text


def main() -> int:
    prompts_dir, results = Path(sys.argv[1]), Path(sys.argv[2])
    from nizam.generation.render import DatabaseReader
    prompts = {p["request_id"]: p for p in json.loads((prompts_dir / "prompts.json").read_text(encoding="utf-8"))}
    res = json.loads(results.read_text(encoding="utf-8"))
    reader = DatabaseReader()
    by_model = collections.defaultdict(list)
    for r in res.get("replies", []):
        by_model[r.get("alias") or r.get("model") or "?"].append(r)
    table, detail = {}, []
    for alias, rows in by_model.items():
        verified = clean = answered = claims = rendered = 0
        refusals, secs, toks = collections.Counter(), [], []
        for r in rows:
            p = prompts.get(r["request_id"])
            if p is None:
                continue
            if r.get("error"):
                refusals["NO_REPLY: " + r["error"][:60]] += 1
                detail.append(dict(model=alias, request_id=r["request_id"], outcome="NO_REPLY", reason=r["error"][:200]))
                continue
            answered += 1
            g = grade(from_record(p["packet"]), r["request_id"], unfence(r.get("text") or ""), r.get("finish") or "stop",
                      reader, task=p.get("task", "legal_answer"))
            verified += g.verified
            clean += g.clean
            claims += g.claims
            rendered += g.rendered
            if not g.verified:
                refusals[g.outcome] += 1
            secs.append(r.get("seconds") or 0)
            toks.append((r.get("usage") or {}).get("completion_tokens") or 0)
            detail.append(dict(model=alias, request_id=r["request_id"], outcome=g.outcome, clean=g.clean,
                               reason=g.reason, claims=g.claims, rendered=g.rendered, rejected=list(g.rejected),
                               scope_missing=list(g.scope_missing), seconds=r.get("seconds"),
                               finish=r.get("finish"), text=(r.get("text") or "")[:4000]))
        table[alias] = dict(prompts=len(rows), answered=answered, verified=verified, clean=clean,
                            claims_rendered=f"{rendered}/{claims}", refusals=dict(refusals),
                            seconds_median=round(statistics.median(secs), 1) if secs else None,
                            output_tokens_median=statistics.median(toks) if toks else None)
    out = results.parent / "compare.json"
    out.write_text(json.dumps(dict(table=table, detail=detail), indent=1, ensure_ascii=False), encoding="utf-8")
    for alias, t in table.items():
        print(alias, json.dumps(t, ensure_ascii=False))
    print("->", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
