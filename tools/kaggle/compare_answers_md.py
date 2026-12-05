"""compare_answers_md.py PROMPTS OUT.md RESULTS=ALIAS=NAME [RESULTS=ALIAS=NAME ...] : every answer, word for word (D-269).

For each prompt, each writer's reply exactly as the model wrote it, laid out to be read: the outcome the production
checks gave it (verified or the refusal and its reason; a dropped claim and why; a drafting convention flagged), then
every block and claim in the model's order with the claim's own text, its evidence handle and the record's label for
that handle (rendered from the packet, never from the model: INV-1), and the exact words it quoted. missing_facts
questions are listed as written. Nothing is paraphrased or shortened.

Run where the database is reachable (the grade reads records). Statute text and generated questions only.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from nizam.generation.packet import from_record  # noqa: E402
from nizam.generation.render import DatabaseReader  # noqa: E402
from tools.finetune.grading import grade  # noqa: E402
from tools.kaggle.model_compare_grade import unfence  # noqa: E402


def _claims(text: str, packet) -> list[str]:
    try:
        d = json.loads(text)
    except json.JSONDecodeError:
        return ["(the reply is not JSON; raw text follows)", "```", text, "```"]
    out = []
    for b in d.get("blocks", []):
        out.append(f"- **{b.get('kind')}** ({b.get('block_id')})")
        for c in b.get("claims", []):
            out.append(f"  - **{c.get('claim_id')}**: {c.get('text')}")
            for s in c.get("support", []):
                h = s.get("handle")
                try:
                    label = packet.item(h).label
                except Exception:                                     # noqa: BLE001
                    label = "(not a handle of this packet)"
                q = s.get("quote")
                out.append(f"    - {h} [{label}], {s.get('role')}" + (f': quote "{q}"' if q else ": no quote"))
    for f in d.get("missing_facts", []) or []:
        out.append(f"- **missing fact** {f.get('fact_id')}: {f.get('question')} (turns on {', '.join(f.get('turns_on', []))})")
    return out


def main() -> int:
    prompts = {p["request_id"]: p for p in json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))}
    runs = []
    for spec in sys.argv[3:]:
        path, alias, name = spec.split("=")
        res = json.loads(Path(path).read_text(encoding="utf-8"))
        runs.append((name, {r["request_id"]: r for r in res["replies"] if r.get("alias") == alias}))
    reader = DatabaseReader()
    lines = [f"# Every answer, word for word: {', '.join(n for n, _ in runs)}", "",
             f"{len(prompts)} prompts. Each answer is the model's reply exactly as written. The label in brackets is "
             "the record's citation for the handle the model gave (rendered from records, INV-1). Outcomes are the "
             "production checks' (T0, T1, conventions).", ""]
    for rid, p in prompts.items():
        packet = from_record(p["packet"])
        lines += [f"## {rid}: {p.get('question') or packet.question}", ""]
        for name, reps in runs:
            r = reps.get(rid)
            if r is None:
                lines += [f"### {name}: no reply", ""]
                continue
            g = grade(packet, rid, unfence(r.get("text") or ""), r.get("finish") or "stop", reader)
            verdict = "VERIFIED" if g.verified else g.outcome
            extra = []
            if g.verified and not g.clean:
                extra.append("not clean")
            if g.reason:
                extra.append(g.reason)
            for cid, why in g.rejected:
                extra.append(f"{cid} dropped: {why}")
            for cid, why in g.conventions:
                extra.append(f"{cid} convention: {why}")
            if g.verified and not g.cites_rule:
                extra.append("no claim rests on a governing or qualifying provision")
            if g.scope_missing:
                extra.append(f"never names the community its personal law is limited to: {', '.join(g.scope_missing)}")
            usage = r.get("usage") or {}
            lines += [f"### {name}: {verdict}" + (f" ({'; '.join(extra)})" if extra else ""),
                      f"{r.get('seconds')} s, {usage.get('completion_tokens')} output tokens", ""]
            lines += _claims(unfence(r.get("text") or ""), packet) + [""]
    Path(sys.argv[2]).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{sys.argv[2]}: {len(prompts)} prompts, {len(runs)} writers")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
