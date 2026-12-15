"""answer_layer_eval.py questions|run|grade OUT : B3 (D-359), C1 (D-361) and multi-part questions (D-369) on the served GPU path.

Two question sets, with the 8B encoder and the 8B reranker (NF4) run on Kaggle and replayed into the real retrieve()
(as gpu_e2e.py does; the laptop's CPU models are never used, owner D-338):

  P  precedent dev cases (split-precedent-v1 dev families) that take the precedent route (route_of, with the
     statute search's own source finding): the law gate, then context_for(gate=True) -- the precedent gate (D-174)
     -- scored against the case's necessary gold judgments ("sufficient": one among the first five presented); every
     passing case becomes a writer prompt (law + gated judgments, or the judgments alone through from_precedent).
  F  follow-up pairs from golden dev families: the family's earlier answerable case, then the next one. Each pair is
     asked twice: the bare follow-up ("FB:") and the composed turn ("F:", nizam.api.answers.asked: the earlier
     question as words, never its answer). Measured: the law gate's decision and the gold units' recall in the bundle
     and the evidence; passing composed turns become writer prompts.

  1. answer_layer_eval.py questions OUT     -> OUT/items.jsonl, OUT/q-kaggle/{questions.json, dev.json}
  2. Kaggle KG_REV=<encoder rev> kg.sh q8push -> OUT/q/;  gpu_e2e.py pairs OUT;  KG_QUANT=nf4 rrpush -> OUT/rr/
  3. answer_layer_eval.py run OUT           -> OUT/report.json, OUT/gen/{prompts.json, config.json}
Supreme Court paragraphs may appear: this is evaluation, not training (ai-train=no governs training sets only).
"""
from __future__ import annotations

import argparse
import collections
import json
import shutil
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "evals"))

from tools.finetune.gpu_import import DEV_CHECK, encoder_for, gpu_reranker_info  # noqa: E402
from tools.kaggle.gpu_e2e import GEN_CONFIG, _filters, golden_items  # noqa: E402

GOLDEN = ROOT / "evals/golden"


def _jur(terr):
    return ["fed"] if terr in (None, "fed", "ict", "foreign") else [terr, "fed"]


def precedent_items() -> list[dict]:
    import precedent_eval as PE
    from nizam.domain.precedent.route import route_of
    from nizam.retrieval.scope import source_veto
    split = json.loads(PE.SPLIT.read_text(encoding="utf-8"))
    out = []
    for c in PE.cases():
        if c["familyId"] not in split["dev"] and c["caseId"] not in split["dev"]:
            continue
        q = " ".join(c["question"]["text"].split())
        route, why = route_of(q)
        if route != "precedent" and source_veto(q):
            route, why = "precedent", "source"
        if route != "precedent":
            continue
        terr = c["scope"].get("territory")
        out.append(dict(request_id=f"P:{c['caseId']}", set="P", question=q, as_of=c["scope"]["asOf"],
                        territory=None, jurisdictions=_jur(terr),
                        forum_territory=terr if terr not in (None, "fed") else None,   # as precedent_e2e.py
                        expected=c["expectedOutcome"], stratum=c["stratum"], route_why=why,
                        gold_docs=[u["judgmentDocumentId"] for u in c["precedentGold"]["necessaryJudgments"]]))
    return out


def followup_items() -> list[dict]:
    from gate_features import all_cases
    from nizam.api.answers import AnswerIn, asked
    gold = {}
    for d in all_cases("dev"):
        gold[d["caseId"]] = sorted({u["provisionId"] for u in d["retrievalGold"].get("necessaryUnits") or []})
    fams = collections.defaultdict(list)
    for it in golden_items("dev"):
        if it["expected"] == "answer":
            fams[it["family"]].append(it)
    out = []
    for fam, its in sorted(fams.items()):
        its.sort(key=lambda x: x["request_id"])
        for prev, nxt in zip(its, its[1:]):
            base = dict(as_of=nxt["as_of"], territory=None, jurisdictions=nxt["jurisdictions"], family=fam,
                        previous=prev["request_id"], gold_units=gold.get(nxt["request_id"], []), expected="answer")
            composed = asked(AnswerIn(q=nxt["question"], follow_up={"previous": prev["question"]}))
            out.append(dict(base, request_id=f"F:{nxt['request_id']}", set="F", question=composed))
            out.append(dict(base, request_id=f"FB:{nxt['request_id']}", set="FB", question=nxt["question"]))
    return out


M_PAIRS = 48


def multipart_items(n: int = M_PAIRS) -> list[dict]:
    """M (gap 10, D-369): two golden dev questions asked as one, each part keeping its own necessary units. Pairs share
    the date and the place (the same jurisdictions), come from different families, and the joined text splits into
    exactly the two questions (query.sub_questions, D-110). Deterministic: the cases in id order, each scope group
    paired first with its middle, so a pair never joins near-duplicate neighbours. A synthetic stress set over
    text-checked gold, labelled as such; never a test split (docs/10 §4: variants stay in their cases' components)."""
    from gate_features import all_cases
    from nizam.retrieval.query import sub_questions
    gold = {}
    for d in all_cases("dev"):
        gold[d["caseId"]] = sorted({u["provisionId"] for u in d["retrievalGold"].get("necessaryUnits") or []})
    groups = collections.defaultdict(list)
    for it in golden_items("dev"):
        if it["expected"] == "answer" and it["script"] == "latin" and gold.get(it["request_id"]) \
                and it["question"].rstrip().endswith("?") and len(sub_questions(it["question"])) <= 1:
            groups[(tuple(it["jurisdictions"]), it["as_of"])].append(it)
    def pair(a, b, kind):
        q = f"{a['question']} {b['question']}"
        if len(sub_questions(q)) != 2:
            return None
        return dict(request_id=f"M:{a['request_id']}+{b['request_id']}", set="M", kind=kind, question=q,
                    as_of=a["as_of"], territory=None, jurisdictions=a["jurisdictions"], expected="answer",
                    parts=[dict(case=x["request_id"], text=x["question"], gold_units=gold[x["request_id"]])
                           for x in (a, b)])

    # the law each case's gold units are in (a family is one question in its scripts, so it gives paraphrases, not parts)
    from nizam.storage.db import connect
    units = sorted({u for g in gold.values() for u in g})
    with connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT id::text, instrument_id::text FROM provision WHERE id = ANY(%s::uuid[])", (units,))
        law_of = dict(cur.fetchall())

    def laws(it):
        return {law_of[u] for u in gold[it["request_id"]] if u in law_of}

    related, unrelated = [], []
    for key in sorted(groups):
        its = sorted(groups[key], key=lambda x: x["request_id"])
        # related: two questions answered from one law, in one scope (one matter's two parts, as a reader asks them)
        used = set()
        for i, a in enumerate(its):
            if a["request_id"] in used:
                continue
            for b in its[i + 1:]:
                if b["request_id"] not in used and b["family"] != a["family"] and laws(a) & laws(b):
                    related.append(pair(a, b, "related"))
                    used |= {a["request_id"], b["request_id"]}
                    break
        # unrelated: the group paired with its middle, no shared law (one search must serve two matters)
        half = len(its) // 2
        for a, b in zip(its[:half], its[half:]):
            if a["family"] != b["family"] and not laws(a) & laws(b):
                unrelated.append(pair(a, b, "unrelated"))

    def spread(xs, k):                                  # over every scope group, not the first ones only
        xs = [x for x in xs if x]
        return xs[::max(1, len(xs) // k)][:k]
    return spread(related, n // 2) + spread(unrelated, n - n // 2)


def golden_multi_items() -> list[dict]:
    """MD (D-376): golden dev's own answerable questions that ask two or more things (query.search_parts), with their
    necessary units: the per-part search must not lose what the one search found for them"""
    from gate_features import all_cases
    from nizam.retrieval.query import search_parts
    gold = {d["caseId"]: sorted({u["provisionId"] for u in d["retrievalGold"].get("necessaryUnits") or []})
            for d in all_cases("dev")}
    return [dict(it, request_id=f"MD:{it['request_id']}", set="MD", gold_units=gold.get(it["request_id"], []))
            for it in golden_items("dev")
            if it["expected"] == "answer" and len(search_parts(it["question"])) >= 2]


def searched_texts(it: dict, parts: bool = True) -> list[str]:
    """the texts an item's retrieval searches: the question, and with D-376 each of its parts (M and MD only)"""
    from nizam.retrieval.query import search_parts
    return [it["question"]] + (search_parts(it["question"]) if parts and it["set"] in ("M", "MD") else [])


def cmd_questions(a) -> int:
    import nizam.retrieval.rerank as RR
    from nizam.retrieval.candidates import dense_text
    from nizam.retrieval.query import parse
    sets = set(a.sets.split(","))
    items = (precedent_items() if "P" in sets else []) + (followup_items() if "F" in sets else []) + \
        (multipart_items() if "M" in sets else []) + (golden_multi_items() if "MD" in sets else [])
    a.out.mkdir(parents=True, exist_ok=True)
    with open(a.out / "items.jsonl", "w", encoding="utf-8") as f:
        for it in items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")
    k = a.out / "q-kaggle"
    k.mkdir(exist_ok=True)
    texts = []
    for it in items:
        for t in searched_texts(it):
            texts += [t, " ".join(dense_text(parse(t), windows=RR.SLATE_WINDOWS["gpu"]).split())]
    (k / "questions.json").write_text(json.dumps(list(dict.fromkeys(texts)), ensure_ascii=False), encoding="utf-8")
    shutil.copy(DEV_CHECK, k / "dev.json")
    (a.out / "config.json").write_text(json.dumps(dict(built=date.today().isoformat())))
    print(json.dumps(dict(collections.Counter(i["set"] for i in items)), indent=None),
          json.dumps(dict(texts=len(set(texts)))))
    return 0


def cmd_pairs(a) -> int:
    """the rerank pairs of every text the items search (each M/MD question's parts too, D-376)"""
    from tools.kaggle.gpu_e2e import write_pairs
    items = [json.loads(x) for x in open(a.out / "items.jsonl", encoding="utf-8")]
    return write_pairs(a.out, [(t, it) for it in items for t in searched_texts(it)])


def cmd_run(a) -> int:
    from precomputed_reranker import PrecomputedReranker
    import precedent_eval as PE
    from nizam.domain.precedent import context_for, seed_from
    from nizam.domain.precedent import gate as PG
    from nizam.domain.precedent.context import PrecedentContext
    from nizam.domain.precedent.packet import coverage_of, packet_items
    from nizam.domain.precedent.route import route_of
    from nizam.generation.contracts import GenerationRequest
    from nizam.generation.packet import from_grounding, from_precedent, to_record
    from nizam.generation.prompt import compile_prompt
    from nizam.generation.providers.openai_compat import inline_refs
    from nizam.retrieval import gate as G
    from nizam.storage.authority import Subordinate
    from nizam.storage.judgment_read import JudgmentRead
    enc = encoder_for(a.out)
    rr = PrecomputedReranker(gpu_reranker_info(), a.out / "rr-kaggle" / "pairs.jsonl", a.out / "rr" / "scores-qwen3-8b.npy")
    items = [json.loads(x) for x in open(a.out / "items.jsonl", encoding="utf-8")]
    kinds = {it["request_id"]: it.get("kind") for it in items}
    repo = JudgmentRead()
    repo.open()
    with repo.transaction() as conn:
        to_j = PE._doc_to_judgment(conn, {d for it in items for d in it.get("gold_docs") or ()})
    rows, prompts = [], []
    for it in items:
        parts = searched_texts(it, a.parts)[1:]           # D-376: the --parts arm searches each question too
        law = G.retrieve(it["question"], _filters(it), encoder=enc, reranker=rr, **({"parts": parts} if parts else {}))
        passed = isinstance(law, G.GroundingContext)
        row = dict(request_id=it["request_id"], set=it["set"], law="PASS" if passed else law.code,
                   degraded=getattr(law, "degraded", None) if passed else None,
                   rerank=((law.trace.get("rerank") or {}).get("precision") if passed else None),
                   searches=[dict(search=r["search"], decision=r["decision"], p=r["p"])
                             for r in (law.gate.get("parts") or [])],
                   evidence_chars=(law.coverage or {}).get("used_chars") if passed else None)
        extra, cov = (), ()
        if it["set"] == "MD":
            gold = set(it["gold_units"])
            evidence = {e.unit_id for e in law.evidence} if passed else set()
            row.update(gold=len(gold), in_evidence=len(gold & evidence))
            if not passed:
                rows.append(row)
                continue
        elif it["set"] == "M":
            # D-369: each part's own necessary units in the one search's bundle and evidence
            bundle = {i.unit_id for i in law.items} if passed else set()
            evidence = {e.unit_id for e in law.evidence} if passed else set()
            row["parts"] = [dict(case=p["case"], gold=len(p["gold_units"]),
                                 in_bundle=len(set(p["gold_units"]) & bundle),
                                 in_evidence=len(set(p["gold_units"]) & evidence)) for p in it["parts"]]
            row["sub_questions"] = len(((law.coverage or {}).get("sub_questions") or [])) if passed else None
            if not passed:
                rows.append(row)
                continue
        elif it["set"] in ("F", "FB"):
            gold = set(it["gold_units"])
            bundle = {i.unit_id for i in law.items} if passed else set()
            evidence = {e.unit_id for e in law.evidence} if passed else set()
            row.update(gold=len(gold), in_bundle=len(gold & bundle), in_evidence=len(gold & evidence))
            if not passed or it["set"] == "FB":
                rows.append(row)
                continue
        else:
            route, why = route_of(it["question"], law)
            forum = Subordinate(it["forum_territory"]) if it.get("forum_territory") else None
            prec = context_for(it["question"], as_of=date.fromisoformat(it["as_of"]), forum=forum, gate=True,
                               encoder=enc, repo=repo, **seed_from(law))
            gold = {to_j[d] for d in it["gold_docs"] if d in to_j}
            ok = isinstance(prec, PrecedentContext)
            shown = [i.judgment_id for i in (prec.items if ok else prec.nearest)][:PG.PRESENTED]
            row.update(route=route, route_why=why, stratum=it["stratum"], expected=it["expected"],
                       precedent="PASS" if ok else prec.code, gate=(prec.trace or {}).get("gate"),
                       sufficient=bool(it["expected"] != "abstain" and gold & set(shown)),
                       gold_rank=next((n for n, j in enumerate(shown, 1) if j in gold), None))
            if not ok:
                rows.append(row)
                continue
            extra, cov = packet_items(prec), coverage_of(prec)
        # D-374, as served (nizam/api/answers.py): a question naming a case by number is answered from the judgment
        # alone once the precedent gate passed it
        case_alone = it["set"] == "P" and passed and route == "precedent" and why == "case" and bool(extra)
        row["case_alone"] = case_alone
        if passed and not case_alone:
            packet = from_grounding(law, extra_items=extra, precedent_coverage=cov)
        else:
            f = _filters(it)
            packet = from_precedent(it["question"], f.as_of, None, tuple(f.jurisdictions or ()), extra, cov)
        pr = compile_prompt(GenerationRequest(request_id=it["request_id"], task="legal_answer", packet=packet))
        row.update(items=len(packet.items), judgment_items=len(extra), policy=pr.policy_version)
        rows.append(row)
        prompts.append(dict(request_id=it["request_id"], question=it["question"], messages=list(pr.messages),
                            json_schema=inline_refs(pr.json_schema), prompt_sha256=pr.sha256,
                            policy=pr.policy_version, packet=to_record(packet)))
    repo.close()
    g = a.out / f"gen{_arm(a)}"
    g.mkdir(exist_ok=True)
    (g / "prompts.json").write_text(json.dumps(prompts, ensure_ascii=False), encoding="utf-8")
    cfg = dict(GEN_CONFIG, models=[dict(GEN_CONFIG["models"][0], ctx=65536)])
    (g / "config.json").write_text(json.dumps(cfg, indent=1), encoding="utf-8")

    def summary(rs):
        return dict(n=len(rs), law=dict(collections.Counter(r["law"] for r in rs)),
                    gold=sum(r.get("gold", 0) for r in rs), in_bundle=sum(r.get("in_bundle", 0) for r in rs),
                    in_evidence=sum(r.get("in_evidence", 0) for r in rs))
    P = [r for r in rows if r["set"] == "P"]
    rep = dict(
        P=dict(n=len(P), law=dict(collections.Counter(r["law"] for r in P)),
               precedent=dict(collections.Counter(r["precedent"] for r in P)),
               passed_sufficient=sum(1 for r in P if r["precedent"] == "PASS" and r["sufficient"]),
               passed=sum(1 for r in P if r["precedent"] == "PASS"),
               sufficient=sum(1 for r in P if r["sufficient"]),
               by_stratum=dict(collections.Counter((r["stratum"], r["precedent"]) for r in P).most_common())),
        F=summary([r for r in rows if r["set"] == "F"]), FB=summary([r for r in rows if r["set"] == "FB"]),
        M=dict(n=sum(r["set"] == "M" for r in rows),
               law=dict(collections.Counter(r["law"] for r in rows if r["set"] == "M")),
               parts=sum(len(r.get("parts") or ()) for r in rows if r["set"] == "M"),
               parts_in_bundle=sum(1 for r in rows if r["set"] == "M" for p in r.get("parts") or () if p["in_bundle"]),
               parts_in_evidence=sum(1 for r in rows if r["set"] == "M" for p in r.get("parts") or ()
                                     if p["in_evidence"]),
               both_parts_in_evidence=sum(1 for r in rows if r["set"] == "M" and r.get("parts")
                                          and all(p["in_evidence"] for p in r["parts"])),
               by_kind={k: dict(parts_in_evidence=sum(1 for r in rows if r["set"] == "M" and kinds[r["request_id"]] == k
                                                      for p in r.get("parts") or () if p["in_evidence"]),
                                both=sum(1 for r in rows if r["set"] == "M" and kinds[r["request_id"]] == k
                                         and r.get("parts") and all(p["in_evidence"] for p in r["parts"])))
                        for k in ("related", "unrelated")},
               evidence_chars_median=_median([r.get("evidence_chars") for r in rows if r["set"] == "M"])),
        MD=dict(n=sum(r["set"] == "MD" for r in rows), law=dict(collections.Counter(r["law"] for r in rows
                                                                                 if r["set"] == "MD")),
                gold=sum(r.get("gold", 0) for r in rows if r["set"] == "MD"),
                in_evidence=sum(r.get("in_evidence", 0) for r in rows if r["set"] == "MD")),
        prompts=len(prompts), degraded=sum(1 for r in rows if r.get("degraded") or
                                           (r["law"] == "PASS" and r.get("rerank") != "nf4")))
    rep["by_stratum"] = {f"{k[0]}|{k[1]}": v for k, v in rep["P"].pop("by_stratum").items()}
    (a.out / f"report{_arm(a)}.json").write_text(json.dumps(dict(report=rep, rows=rows), ensure_ascii=False,
                                                            indent=1, default=str), encoding="utf-8")
    print(json.dumps(rep, indent=1, default=str))
    return 0


def cmd_grade(a) -> int:
    """D-369: the writer's replies to M through the production checks (T0, render, T1, T4). Per part: covered when the
    verified answer cites one of that part's gold units (or a unit holding one: a cited section's sub-unit is gold too);
    else the answer either states a coverage limit (a coverage_limit claim) or is silent on the part."""
    from nizam.generation.packet import from_record
    from nizam.generation.render import DatabaseReader
    from tools.kaggle.urdu_eval import verified
    items = {json.loads(x)["request_id"]: json.loads(x) for x in open(a.out / "items.jsonl", encoding="utf-8")}
    prompts = {p["request_id"]: p for p in json.loads((a.out / f"gen{_arm(a)}" / "prompts.json").read_text(encoding="utf-8"))}
    res = json.loads(a.results.read_text(encoding="utf-8"))
    reader = DatabaseReader()
    rows, tally = [], collections.Counter()
    for r in res.get("replies", []):
        it, p = items.get(r["request_id"]), prompts.get(r["request_id"])
        if it is None or p is None or it["set"] not in ("M", "MD") or r.get("error"):
            continue
        ans = verified(from_record(p["packet"]), r["request_id"], r.get("text") or "", r.get("finish") or "stop",
                       reader)
        if it["set"] == "MD":                              # golden dev's own multi-question cases: verified or not
            tally["md_answers"] += 1
            tally["md_verified"] += ans is not None
            rows.append(dict(request_id=r["request_id"], verified=ans is not None))
            continue
        tally["answers"] += 1
        if ans is None:
            tally["not_verified"] += 1
            rows.append(dict(request_id=r["request_id"], verified=False))
            continue
        tally["verified"] += 1
        cited = {c.unit_id for c in ans.citations.values() if c.unit_id}
        limit = any(b.kind == "coverage_limit" for b in ans.blocks)
        parts = []
        for part in it["parts"]:
            hit = bool(cited & set(part["gold_units"]))
            parts.append(dict(case=part["case"], covered=hit, limit_stated=limit and not hit))
            tally["parts"] += 1
            tally["parts_covered" if hit else ("parts_limit_stated" if limit else "parts_silent")] += 1
        tally["both_covered"] += all(x["covered"] for x in parts)
        rows.append(dict(request_id=r["request_id"], verified=True, parts=parts, coverage_limit=limit))
    out = dict(tally=dict(tally), rows=rows)
    (a.out / f"grade-m{_arm(a)}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(dict(tally), indent=1))
    return 0


def _arm(a) -> str:
    """the output suffix of the D-376 arm: '' for the one search, '-parts' for the whole and each part"""
    return "-parts" if getattr(a, "parts", False) else ""


def _median(xs):
    xs = sorted(x for x in xs if x is not None)
    return xs[len(xs) // 2] if xs else None


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("questions", "pairs", "run", "grade"):
        s = sub.add_parser(name)
        s.add_argument("out", type=Path)
        if name == "questions":
            s.add_argument("--sets", default="P,F", help="P (precedent), F (follow-ups), M (multi-part, D-369), "
                                                        "MD (golden dev's own multi-question cases, D-376)")
        if name in ("run", "grade"):
            s.add_argument("--parts", action="store_true", help="D-376: M and MD also searched one question at a time "
                                                                "(outputs report-parts.json, gen-parts/, grade-m-parts.json)")
        if name == "grade":
            s.add_argument("results", type=Path, help="the writer kernel's results.json over OUT/gen*/prompts.json")
    a = ap.parse_args()
    return {"questions": cmd_questions, "pairs": cmd_pairs, "run": cmd_run, "grade": cmd_grade}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
