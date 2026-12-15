"""urdu_eval.py: measure the Urdu step (D-367) on real verified answers, with the model that serves it.

    urdu_eval.py prompts PROMPTS_JSON RESULTS_JSON OUT_DIR [--alias tuned] [--level citizen]
        Every reply of RESULTS_JSON (a gen_smoke_kernel.py run over PROMPTS_JSON) under the alias is graded through
        the production checks (tools/finetune/grading.py: T0, the renderer against the database, T1, T4); each one
        that is a VerifiedAnswer gives one Urdu prompt, exactly as nizam.generation.urdu.explain() sends it.
        Writes OUT_DIR/prompts.json (gen_smoke_kernel.py's format: request_id, messages, json_schema, max_tokens) and
        OUT_DIR/sources.json ({request_id: [[id, English], ...]}).
    urdu_eval.py grade OUT_DIR RESULTS_JSON
        Each Urdu reply is read and judged by nizam.generation.urdu (read_reply, judge_items: parity()), as a served
        answer is. Writes OUT_DIR/report.json (items passed, answers with every item passed, the reasons, finish,
        seconds, tokens) and OUT_DIR/pairs.md (every English beside its Urdu and verdict, for a bilingual reader).

The kernel config runs the writer's BASE model (no "lora"), as the Urdu step is served (D-367).
"""
from __future__ import annotations

import collections
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from nizam.generation import t0, t1, t4, urdu  # noqa: E402
from nizam.generation.contracts import Draft, GenerationRequest, ProviderCompletion  # noqa: E402
from nizam.generation.draft import propose  # noqa: E402
from nizam.generation.packet import from_record  # noqa: E402
from nizam.generation.providers.fake import ScriptedProvider  # noqa: E402
from nizam.generation.render import render  # noqa: E402


def verified(packet, request_id: str, text: str, finish: str, reader):
    """the VerifiedAnswer a stored reply makes through the production checks, or None (T2 off, as served: D-201)"""
    req = GenerationRequest(request_id=request_id, task="legal_answer", packet=packet)
    d = propose(req, ScriptedProvider(ProviderCompletion(text=text or "", finish=finish or "stop", model="stored")))
    if not isinstance(d, Draft):
        return None
    out = t4.gate(t4.register(t1.apply(render(d, packet, reader), packet)), packet)
    return out if isinstance(out, t4.VerifiedAnswer) else None


def cmd_prompts(prompts_json: Path, results_json: Path, out: Path, alias: str, level: str) -> int:
    from nizam.generation.render import DatabaseReader
    reader = DatabaseReader()
    prompts = {p["request_id"]: p for p in json.loads(prompts_json.read_text(encoding="utf-8"))}
    res = json.loads(results_json.read_text(encoding="utf-8"))
    rows = [r for r in res.get("replies", []) if (r.get("alias") or r.get("model")) == alias and not r.get("error")]
    out.mkdir(parents=True, exist_ok=True)
    made, sources, skipped = [], {}, collections.Counter()
    for r in rows:
        p = prompts.get(r["request_id"])
        if p is None or p.get("task", "legal_answer") != "legal_answer":
            skipped["not a legal answer prompt"] += 1
            continue
        ans = verified(from_record(p["packet"]), r["request_id"], r.get("text") or "", r.get("finish") or "stop",
                       reader)
        if ans is None:
            skipped["not verified"] += 1
            continue
        items = urdu.sources(ans)
        ids = [i for i, _ in items]
        made.append(dict(request_id=r["request_id"], messages=list(urdu.messages(items, level)),
                         json_schema=urdu.schema(ids), max_tokens=urdu.URDU_MAX_TOKENS,
                         prompt_sha256=urdu.prompt_sha256(urdu.messages(items, level), urdu.schema(ids))))
        sources[r["request_id"]] = items
    (out / "prompts.json").write_text(json.dumps(made, ensure_ascii=False), encoding="utf-8")
    (out / "sources.json").write_text(json.dumps(sources, ensure_ascii=False, indent=1), encoding="utf-8")
    n_items = sum(len(v) for v in sources.values())
    print(json.dumps(dict(replies=len(rows), urdu_prompts=len(made), items=n_items, skipped=dict(skipped),
                          policy=urdu.URDU_POLICY_VERSION), ensure_ascii=False))
    return 0


def cmd_grade(out: Path, results_json: Path) -> int:
    sources = json.loads((out / "sources.json").read_text(encoding="utf-8"))
    res = json.loads(results_json.read_text(encoding="utf-8"))
    reasons, finish = collections.Counter(), collections.Counter()
    secs, toks, rows, md = [], [], [], ["# Urdu step: every English beside its Urdu (D-367)\n"]
    items_total = items_pass = answers_all = answers = 0
    for r in res.get("replies", []):
        src = sources.get(r["request_id"])
        if src is None:
            continue
        answers += 1
        items = [(i, en) for i, en in src]
        finish[r.get("finish") or r.get("error", "error")[:40]] += 1
        if r.get("error") or r.get("finish") != "stop":
            judged = [urdu.UrduItem(i, en, None, "reject", "no_reply" if r.get("error") else f"finish {r.get('finish')}")
                      for i, en in items]
        else:
            try:
                refused: dict = {}
                got = urdu.read_reply(r.get("text") or "", [i for i, _ in items], refused)
                judged = list(urdu.judge_items(items, got, refused))
            except t0.T0Error as e:
                judged = [urdu.UrduItem(i, en, None, "reject", e.code) for i, en in items]
        secs.append(r.get("seconds") or 0)
        toks.append((r.get("usage") or {}).get("completion_tokens") or 0)
        ok = [j for j in judged if j.verdict == "pass"]
        items_total += len(judged)
        items_pass += len(ok)
        answers_all += len(ok) == len(judged)
        for j in judged:
            if j.verdict != "pass":
                reasons[(j.reason or "").split(":")[0]] += 1
        rows.append(dict(request_id=r["request_id"], items=len(judged), passed=len(ok), seconds=r.get("seconds"),
                         judged=[dict(id=j.id, en=j.en, ur=j.ur, verdict=j.verdict, reason=j.reason) for j in judged]))
        md.append(f"\n## {r['request_id']}  ({len(ok)}/{len(judged)} passed, {r.get('seconds')} s)\n")
        for j in judged:
            md.append(f"- **{j.id}** {j.verdict}{' (' + j.reason + ')' if j.reason else ''}\n  - EN: {j.en}\n"
                      f"  - UR: {j.ur or '-'}\n")
    report = dict(policy=urdu.URDU_POLICY_VERSION, check=urdu.BILINGUAL_VERSION, answers=answers,
                  answers_every_item_passed=answers_all, items=items_total, items_passed=items_pass,
                  item_pass_rate=round(items_pass / items_total, 4) if items_total else None,
                  reasons=dict(reasons.most_common()), finish=dict(finish),
                  seconds_median=statistics.median(secs) if secs else None,
                  seconds_p90=sorted(secs)[int(0.9 * (len(secs) - 1))] if secs else None,
                  output_tokens_median=statistics.median(toks) if toks else None, detail=rows)
    (out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "pairs.md").write_text("".join(md), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "detail"}, ensure_ascii=False))
    return 0


def main(argv: list[str]) -> int:
    if len(argv) >= 4 and argv[0] == "prompts":
        alias = argv[argv.index("--alias") + 1] if "--alias" in argv else "tuned"
        level = argv[argv.index("--level") + 1] if "--level" in argv else "citizen"
        return cmd_prompts(Path(argv[1]), Path(argv[2]), Path(argv[3]), alias, level)
    if len(argv) >= 3 and argv[0] == "grade":
        return cmd_grade(Path(argv[1]), Path(argv[2]))
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
