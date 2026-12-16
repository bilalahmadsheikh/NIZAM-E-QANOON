"""D-388: the escalation notice before and after the evidence check on the writer's tags, on stored golden DEV replies
(no model runs: the replies are re-graded through the production checks, as tools/kaggle/model_compare_grade.py does).

    python evals/escalation_check.py RUN_DIR [RUN_DIR ...] OUT.json

RUN_DIR holds prompts.json and results.json (e.g. /mnt/e/nizam-data/finetune/golddev-cmp/d384-post-a). For every
verified answer: the tags the writer set, the tags its cited records speak of, whether the notice shows before and
after, and whether the question's own words escalate it. Every answer whose notice changes is listed with its question,
so each can be read.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from nizam.generation import t1, t4  # noqa: E402
from nizam.generation.contracts import Draft, GenerationRequest, ProviderCompletion  # noqa: E402
from nizam.generation.draft import propose  # noqa: E402
from nizam.generation.packet import from_record  # noqa: E402
from nizam.generation.render import DatabaseReader, render  # noqa: E402
from nizam.generation.providers.fake import ScriptedProvider  # noqa: E402
from tools.kaggle.model_compare_grade import unfence  # noqa: E402

runs, out_path = [Path(p) for p in sys.argv[1:-1]], Path(sys.argv[-1])
reader = DatabaseReader()
rows = []
for run in runs:
    prompts = {p["request_id"]: p for p in json.loads((run / "prompts.json").read_text(encoding="utf-8"))}
    for r in json.loads((run / "results.json").read_text(encoding="utf-8")).get("replies", []):
        p = prompts.get(r["request_id"])
        if p is None or r.get("error") or p.get("task", "legal_answer") != "legal_answer":
            continue
        packet = from_record(p["packet"])
        req = GenerationRequest(request_id=r["request_id"], task="legal_answer", packet=packet)
        d = propose(req, ScriptedProvider(ProviderCompletion(text=unfence(r.get("text") or ""), finish=r.get("finish")
                                                             or "stop", model="candidate")))
        if not isinstance(d, Draft):
            continue
        rendered = t4.register(t1.apply(render(d, packet, reader), packet))
        final = t4.gate(rendered, packet)
        if not isinstance(final, t4.VerifiedAnswer):
            continue
        passed = [c for c in rendered.claims if c.status == "rendered"]
        raw = sorted({t for c in passed for t in t4._risk_tags(rendered, c.claim_id)} & t4.ESCALATING_TAGS)
        kept = sorted({t for c in passed for t in t4.supported_tags(rendered, packet, c)})
        by_q = bool(t4._ESCALATING_QUESTION.search(packet.question))
        rows.append(dict(run=run.name, request_id=r["request_id"], question=packet.question, writer_tags=raw,
                         supported=kept, dropped=sorted(set(raw) - set(kept)), by_question=by_q,
                         before=bool(raw) or by_q, after=bool(kept) or by_q,
                         cited=[packet.item(h).citation if hasattr(packet.item(h), "citation") else h
                                for h in sorted({h for c in passed for h in c.citations})][:8]))
n = len(rows)
summary = dict(verified_answers=n, notice_before=sum(r["before"] for r in rows), notice_after=sum(r["after"] for r in rows),
               by_question=sum(r["by_question"] for r in rows),
               tag_counts_before={}, tag_counts_after={})
for r in rows:
    for t in r["writer_tags"]:
        summary["tag_counts_before"][t] = summary["tag_counts_before"].get(t, 0) + 1
    for t in r["supported"]:
        summary["tag_counts_after"][t] = summary["tag_counts_after"].get(t, 0) + 1
changed = [r for r in rows if r["before"] != r["after"] or r["dropped"]]
out_path.write_text(json.dumps(dict(summary=summary, changed=changed, rows=rows), indent=1, ensure_ascii=False),
                    encoding="utf-8")
print(json.dumps(summary, indent=1))
for r in changed:
    print(f"- [{r['run']}] notice {'kept' if r['after'] else 'GONE'}; dropped {r['dropped']}; kept {r['supported']}; "
          f"q-words {r['by_question']}: {r['question'][:150]}")
