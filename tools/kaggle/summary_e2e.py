"""summary_e2e.py sample|grade OUT : S-4 of the judgment-summary task (D-288, D-292) -- Qwen4 summarises a dev sample of
non-Supreme-Court judgments on Kaggle, and every reply is graded through the served checks.

  1. summary_e2e.py sample OUT [--per-band 2] [--seed s4-dev]
       a stratified sample: per court other than the Supreme Court, up to --per-band judgments in each length band of
       body text (short < 15k characters, medium < 50k, long <= 150k, the one-pass ceiling), chosen by md5(seed||id),
       so the same seed gives the same sample and a later test sample (another seed) excludes this one's judgments.
       Each judgment's packet is summary_packet(id) (S-1, D-291: the provisions as the court read them); its prompt is
       compile_prompt(task judgment_summary). -> OUT/sample.json (id, court, band, characters, packet sizes),
       OUT/chunk-00/{prompts.jsonl, config.json} for gen_smoke_kernel.py (64k a slot; max_tokens 8000: never cut)
  2. tools/finetune/chains/gen_chain.sh ACCOUNT OUT sm 00      -> OUT/replies/chunk-00.jsonl
  1b. summary_e2e.py sample OUT --long : S-6 (D-295) -- every released judgment over one pass from courts other than
       the Supreme Court, each as its sections (summary_sections), one prompt per section (qid sm-<id>-s<k>). A
       judgment with a paragraph longer than a section (a segmentation defect) is listed as refused, never cut.
  3. summary_e2e.py grade OUT -> OUT/graded.json: per reply T0 code or VERIFIED, claims rendered of made, the rejected
       claims with reasons, the blocks verified, output tokens and seconds; and the records' outcome against the
       writer's outcome claim (T1_OUTCOME). Prints the table by court and band.

The Supreme Court is excluded: its text never enters a training set (ai-train=no, D-144), and S-4's replies are the
first summary candidates. Evaluation of SC summaries in service is a separate, later sample.
"""
from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.kaggle.gpu_e2e import GEN_CONFIG  # noqa: E402

BANDS = (("short", 0, 15_000), ("medium", 15_000, 50_000), ("long", 50_000, 150_000))
MAX_TOKENS = 8000


def cmd_sample(a) -> int:
    if a.long:
        return cmd_sample_long(a)
    from nizam.domain.precedent.summary import MAX_ONE_PASS_CHARS, SummaryRefusal, summary_packet
    from nizam.generation.contracts import GenerationRequest
    from nizam.generation.packet import to_record
    from nizam.generation.prompt import compile_prompt
    from nizam.generation.providers.openai_compat import inline_refs
    from nizam.storage.judgment_read import JudgmentRead
    assert BANDS[-1][2] == MAX_ONE_PASS_CHARS
    repo = JudgmentRead()
    repo.open()
    with repo.transaction() as conn:
        conn.execute("SET LOCAL statement_timeout = '600s'")
        rows = conn.execute("""
            WITH body AS (SELECT p.judgment_id, sum(length(p.text)) AS chars
                            FROM v_release_judgment_paragraph p WHERE p.kind = 'body' GROUP BY 1)
            SELECT j.id::text AS id, j.court_code, b.chars, md5(%s || j.id::text) AS h
              FROM v_release_judgment j JOIN body b ON b.judgment_id = j.id
             WHERE j.court_code <> 'SC' AND b.chars > 0 AND b.chars <= %s""",
                            (a.seed, MAX_ONE_PASS_CHARS)).fetchall()
    exclude = set()
    for f in a.exclude or ():
        exclude |= {r["id"] for r in json.loads(Path(f).read_text(encoding="utf-8"))}
    pick = collections.defaultdict(list)
    for r in sorted(rows, key=lambda r: r["h"]):
        if r["id"] in exclude:
            continue
        band = next(n for n, lo, hi in BANDS if lo < r["chars"] <= hi or (lo == 0 and r["chars"] <= hi))
        if len(pick[(r["court_code"], band)]) < a.per_band:
            pick[(r["court_code"], band)].append(dict(id=r["id"], court=r["court_code"], band=band, chars=r["chars"]))
    sample, prompts = [], []
    for key in sorted(pick):
        for s in pick[key]:
            p = summary_packet(s["id"], repo=repo)
            if isinstance(p, SummaryRefusal):
                s.update(refused=p.code)
                sample.append(s)
                continue
            pr = compile_prompt(GenerationRequest(request_id=f"sm-{s['id']}", task="judgment_summary", packet=p))
            s.update(items=len(p.items), provisions=p.coverage["provisions_cited"], disposition=p.coverage["disposition"],
                     prompt_chars=sum(len(m["content"]) for m in pr.messages), policy=pr.policy_version)
            sample.append(s)
            prompts.append(dict(qid=f"sm-{s['id']}", request_id=f"sm-{s['id']}", task="judgment_summary",
                                messages=list(pr.messages), json_schema=inline_refs(pr.json_schema),
                                prompt_sha256=pr.sha256, policy=pr.policy_version, packet=to_record(p)))
    repo.close()
    # D-297: training candidates run k replies a prompt (the first at temperature 0, the rest at --temperature, as the
    # statute chunks) and split into chunks of --chunk-size prompts, one Kaggle session each; S-4 is k=1, one chunk
    cfg = dict(GEN_CONFIG, parallel=4, max_tokens=MAX_TOKENS, models=[dict(GEN_CONFIG["models"][0], ctx=65536)])
    if a.k > 1:
        cfg.update(k=a.k, temperature=a.temperature, time_budget_s=36000)
    size = a.chunk_size or len(prompts) or 1
    for n, i in enumerate(range(0, len(prompts), size)):
        ch = a.out / f"chunk-{n:02d}"
        ch.mkdir(parents=True, exist_ok=True)
        with open(ch / "prompts.jsonl", "w", encoding="utf-8", newline="\n") as f:
            for p in prompts[i:i + size]:
                f.write(json.dumps(p, ensure_ascii=False) + "\n")
        (ch / "config.json").write_text(json.dumps(cfg), encoding="utf-8")
    (a.out / "sample.json").write_text(json.dumps(sample, indent=1), encoding="utf-8")
    by = collections.Counter((s["court"], s["band"]) for s in sample if "refused" not in s)
    print(json.dumps(dict(prompts=len(prompts), refused=[s for s in sample if "refused" in s],
                          courts=len({c for c, _ in by}), by_band=dict(collections.Counter(b for _, b in by.elements())),
                          max_prompt_chars=max(s.get("prompt_chars", 0) for s in sample)), indent=1))
    return 0


def cmd_sample_long(a) -> int:
    from nizam.domain.precedent.summary import MAX_ONE_PASS_CHARS, SummaryRefusal, summary_sections
    from nizam.generation.contracts import GenerationRequest
    from nizam.generation.packet import to_record
    from nizam.generation.prompt import compile_prompt
    from nizam.generation.providers.openai_compat import inline_refs
    from nizam.storage.judgment_read import JudgmentRead
    repo = JudgmentRead()
    repo.open()
    with repo.transaction() as conn:
        conn.execute("SET LOCAL statement_timeout = '600s'")
        rows = conn.execute("""
            WITH body AS (SELECT p.judgment_id, sum(length(p.text)) AS chars
                            FROM v_release_judgment_paragraph p WHERE p.kind = 'body' GROUP BY 1)
            SELECT j.id::text AS id, j.court_code, b.chars FROM v_release_judgment j JOIN body b ON b.judgment_id = j.id
             WHERE j.court_code <> 'SC' AND b.chars > %s ORDER BY j.court_code, j.id""",
                            (MAX_ONE_PASS_CHARS,)).fetchall()
    sample, prompts = [], []
    for r in rows:
        s_ = dict(id=r["id"], court=r["court_code"], band="sections", chars=r["chars"])
        packets = summary_sections(r["id"], repo=repo)
        if isinstance(packets, SummaryRefusal):
            s_.update(refused=packets.code, detail=packets.detail)
            sample.append(s_)
            continue
        s_.update(sections=len(packets), disposition=packets[0].coverage["disposition"], prompt_chars=[])
        for p in packets:
            k = p.coverage["section"]
            pr = compile_prompt(GenerationRequest(request_id=f"sm-{r['id']}-s{k}", task="judgment_summary", packet=p))
            s_["prompt_chars"].append(sum(len(m["content"]) for m in pr.messages))
            prompts.append(dict(qid=f"sm-{r['id']}-s{k}", request_id=f"sm-{r['id']}-s{k}", task="judgment_summary",
                                messages=list(pr.messages), json_schema=inline_refs(pr.json_schema),
                                prompt_sha256=pr.sha256, policy=pr.policy_version, packet=to_record(p)))
        sample.append(s_)
    repo.close()
    ch = a.out / "chunk-00"
    ch.mkdir(parents=True, exist_ok=True)
    with open(ch / "prompts.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for p in prompts:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
    cfg = dict(GEN_CONFIG, parallel=4, max_tokens=MAX_TOKENS, models=[dict(GEN_CONFIG["models"][0], ctx=65536)])
    (ch / "config.json").write_text(json.dumps(cfg), encoding="utf-8")
    (a.out / "sample.json").write_text(json.dumps(sample, indent=1), encoding="utf-8")
    print(json.dumps(dict(judgments=len(sample), prompts=len(prompts), refused=[s for s in sample if "refused" in s],
                          max_prompt_chars=max((c for s in sample for c in s.get("prompt_chars", [])), default=0),
                          sections=dict(collections.Counter(s.get("sections") for s in sample if "sections" in s))),
                     indent=1))
    return 0


def cmd_grade(a) -> int:
    from nizam.generation import t1, t4
    from nizam.generation.contracts import Draft, GenerationRequest, ProviderCompletion
    from nizam.generation.draft import propose
    from nizam.generation.packet import from_record
    from nizam.generation.providers.fake import ScriptedProvider
    from nizam.generation.render import DatabaseReader, render
    prompts = {json.loads(x)["qid"]: json.loads(x) for x in open(a.out / "chunk-00" / "prompts.jsonl", encoding="utf-8")}
    sample = {f"sm-{s['id']}": s for s in json.loads((a.out / "sample.json").read_text(encoding="utf-8"))}
    from nizam.domain.precedent.summary import combine
    sections: dict = collections.defaultdict(list)          # judgment qid -> [(section, packet, final outcome)]
    reader = DatabaseReader()
    rows, table = [], collections.defaultdict(collections.Counter)
    for r in (json.loads(x) for x in open(a.out / "replies" / "chunk-00.jsonl", encoding="utf-8")):
        p = prompts[r["qid"]]
        jq, _, sec = r["qid"].partition("-s") if r["qid"].count("-") > 5 else (r["qid"], "", "")
        s = sample[jq]
        row = dict(qid=r["qid"], court=s["court"], band=s["band"], chars=s["chars"], disposition=s.get("disposition"),
                   finish=r.get("finish"), seconds=r.get("seconds"),
                   output_tokens=(r.get("usage") or {}).get("completion_tokens"))
        if r.get("failure") or not r.get("text"):
            row.update(outcome="NO_REPLY", reason=(r.get("failure") or "empty")[:200])
        else:
            packet = from_record(p["packet"])
            req = GenerationRequest(request_id=r["qid"], task="judgment_summary", packet=packet)
            d = propose(req, ScriptedProvider(ProviderCompletion(text=r["text"], finish=r.get("finish") or "stop",
                                                                 model="qwen4")))
            if not isinstance(d, Draft):
                row.update(outcome=f"T0 {d.code}", reason=d.detail[:300])
            else:
                rendered = t4.register(t1.apply(render(d, packet, reader), packet))
                final = t4.gate(rendered, packet)
                if sec:
                    sections[jq].append((int(sec), packet, final))
                rej = [(c.claim_id, c.block_kind, c.reason) for c in rendered.claims if c.status != "rendered"]
                row.update(outcome="VERIFIED" if isinstance(final, t4.VerifiedAnswer) else final.code,
                           reason="" if isinstance(final, t4.VerifiedAnswer) else "; ".join(final.reasons)[:300],
                           claims=len(rendered.claims), rendered=len(rendered.claims) - len(rej), rejected=rej,
                           blocks=[b.kind for b in d.blocks],
                           clean=isinstance(final, t4.VerifiedAnswer) and not rej,
                           outcome_check=[c[2] for c in rej if (c[2] or "").startswith("T1_OUTCOME")])
        row["text"] = (r.get("text") or "")[:12000]
        rows.append(row)
        table[s["court"]][row["outcome"]] += 1
        table[s["band"]][row["outcome"]] += 1
    joined = {}
    for jq, s in sample.items():
        if s.get("sections"):
            got = sorted(sections.get(jq, []), key=lambda x: x[0])
            if len(got) != s["sections"]:
                joined[jq] = dict(outcome="SECTION_MISSING_OR_T0", court=s["court"], sections=s["sections"],
                                  graded_sections=len(got))
                continue
            j = combine([(pk, out) for _, pk, out in got])
            joined[jq] = dict(outcome=j["outcome"], court=s["court"], sections=s["sections"],
                              reasons=j.get("reasons", [])[:6], blocks=[b["kind"] for b in j.get("blocks") or []],
                              claims=sum(len(b["claims"]) for b in j.get("blocks") or []))
    tot = collections.Counter(r["outcome"] for r in rows)
    summary = dict(replies=len(rows), outcomes=dict(tot), clean=sum(bool(r.get("clean")) for r in rows),
                   claims=sum(r.get("claims", 0) for r in rows), rendered=sum(r.get("rendered", 0) for r in rows),
                   reasons=dict(collections.Counter((c[2] or "").split(":")[0] for r in rows
                                                    for c in r.get("rejected", ()))),
                   by=dict((k, dict(v)) for k, v in sorted(table.items())),
                   joined=dict(collections.Counter(v["outcome"] for v in joined.values())) if joined else None)
    (a.out / "graded.json").write_text(json.dumps(dict(summary=summary, rows=rows, joined=joined), indent=1,
                                                   ensure_ascii=False, default=str),
                                       encoding="utf-8")
    print(json.dumps(summary, indent=1))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sample")
    s.add_argument("out", type=Path)
    s.add_argument("--per-band", type=int, default=2)
    s.add_argument("--seed", default="s4-dev")
    s.add_argument("--exclude", nargs="*", help="sample.json files whose judgments this sample leaves out")
    s.add_argument("--long", action="store_true", help="S-6: every non-SC judgment over one pass, in sections")
    s.add_argument("--k", type=int, default=1, help="replies a prompt (training candidates: 3)")
    s.add_argument("--temperature", type=float, default=0.7, help="for replies after the first (k > 1)")
    s.add_argument("--chunk-size", type=int, default=0, help="prompts a chunk (0: one chunk)")
    g = sub.add_parser("grade")
    g.add_argument("out", type=Path)
    a = ap.parse_args()
    return cmd_sample(a) if a.cmd == "sample" else cmd_grade(a)


if __name__ == "__main__":
    raise SystemExit(main())
