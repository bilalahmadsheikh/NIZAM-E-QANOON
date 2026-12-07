"""assemble.py OUT [--statute DIR ...] [--precedent DIR ...] [--summary DIR ...] : the training set, assembled once (D-281).

Each DIR is a graded chunk (select_examples.py output: prompts.jsonl, sft.jsonl, dpo.jsonl, questions.jsonl). The three
tasks the one fine-tune trains (D-279): statute answers, law + judgment answers, judgment summaries. Every example
passes again, against today's corpus and code:

  1. its prompt compiles byte-identical from its stored packet (D-281.4: a changed shared rule or packet means the
     answer is regenerated, never kept against a prompt the model did not read)        -> prompt_changed
  2. its reply is graded again through the served checks (T0, render against the database, T1, T4) and is still clean;
     a law + judgment example still keeps a rendered judgment claim (D-286)            -> failed_regrade
  3. no judgment of the Supreme Court is in its packet (ai-train=no, D-144)           -> supreme_court
  4. it does not rest on a golden gold unit (D-211: never the exam)                    -> cites_gold
  5. held out, never trained: a law whose md5 % 10 == 0 (trim_examples.held_out), in every task alike; a summary by
     its judgment's id the same way. Held-out examples keep their full prompt, for choosing the checkpoint -> heldout
  6. no law teaches more than --per-law examples within a task (D-235), base-failed and hard examples first -> law_cap
  7. no judgment whose names are withheld (D-131) is in its packet (D-313)            -> withheld_names
  8. at most --languages-per-situation (2) of one situation's English, Urdu and Roman Urdu versions with the same
     evidence, the language dropped rotated by situation (D-313)                    -> language_versions_capped
  9. with --drop-easy-passed, no easy question the base writer answered clean on every try (D-315)
                                                                                      -> easy_base_passed_dropped
 10. with --drop-medium-passed, no medium question the base answered clean on every try, but one per law that would
     otherwise have none (D-319)                          -> medium_base_passed_dropped, medium_base_passed_anchors
Nothing is trimmed (owner; FINETUNE-QWEN4 §4: full length, never trimmed). The report gives each task's token lengths,
so the Colab probe's ladder covers the longest example. The DPO pairs pass the same bars; the chosen reply must still
be clean and the rejected one still failing.

Writes OUT/train.jsonl {qid, task, messages} (shuffled, tasks interleaved), OUT/heldout.jsonl, OUT/dpo_train.jsonl
{qid, task, prompt, chosen, rejected, rejected_reason}, OUT/regenerate.jsonl (examples whose prompt changed) and
OUT/report.json (every count and share).
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import random
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from nizam.generation.contracts import TRAINING_READING_LEVEL, GenerationRequest  # noqa: E402
from nizam.generation.packet import from_record  # noqa: E402
from nizam.generation.prompt import compile_prompt  # noqa: E402
from tools.finetune.grading import grade  # noqa: E402
from tools.finetune.select_examples import apply_quota  # noqa: E402
from tools.finetune.trim_examples import CHARS_PER_TOKEN, PER_LAW_CAP, cites_gold, held_out  # noqa: E402

SC = "Supreme Court of Pakistan"
TASK_OF = {"statute": "legal_answer", "precedent": "legal_answer", "summary": "judgment_summary"}


_TEMPLATE = re.compile(r"(?i)^\s*(?:what does the law say about |what does section \S+ of |what does the .{3,160}? say about |"
                       r"what is the (?:punishment|penalty) for )")


def is_template(question: str | None) -> bool:
    """D-308: a question built from a heading by template (build_questions.py), not a person's situation"""
    return bool(_TEMPLATE.match(question or ""))


def rows(p: Path) -> list[dict]:
    return [json.loads(x) for x in open(p, encoding="utf-8")] if p.exists() else []


def held_out_judgment(judgment_id: str | None) -> bool:
    return bool(judgment_id) and int(hashlib.md5(judgment_id.encode()).hexdigest(), 16) % 10 == 0


def supreme_court(packet) -> bool:
    return any(i.kind == "judgment_paragraph" and dict(i.facts).get("court") == SC for i in packet.items)


def law_of(packet, q: dict) -> str | None:
    """the question's law (full_export.seed_law): a named law, else the seed provision's instrument, else the first
    provision's (a law + judgment question whose seed is not in its record)"""
    if q.get("law"):
        return q["law"]
    seed = next((i for i in packet.items if i.key == q.get("seed_provision")), None)
    first = seed or next((i for i in packet.items if i.kind == "provision"), None)
    return str(dict(first.facts).get("instrument_id")) if first and dict(first.facts).get("instrument_id") else None


def check(task: str, row: dict, messages: list, reply: str, reader, gold: frozenset, judged_required: bool):
    """(reason or None, packet, grade) for one reply to one stored prompt: steps 1-4 above"""
    packet = from_record(row["packet"])
    # D-309: compiled at the level the example was made with: its record's reading_level if it names one, else the
    # training level (no audience section). The compiler's default (citizen, D-308) would mark every example changed
    pr = compile_prompt(GenerationRequest(request_id=row["qid"], task=TASK_OF[task], packet=packet,
                                          reading_level=row.get("reading_level") or TRAINING_READING_LEVEL))
    if [dict(m) for m in pr.messages] != [dict(m) for m in messages]:
        return "prompt_changed", packet, None
    if supreme_court(packet):
        return "supreme_court", packet, None
    g = grade(packet, row["qid"], reply, "stop", reader, task=TASK_OF[task])
    if not g.clean or (judged_required and not g.judged_rendered):
        return "failed_regrade", packet, g
    if task != "summary" and cites_gold(packet, reply, gold):
        return "cites_gold", packet, g
    return None, packet, g


_VARIANT = re.compile(r"^(sc|ur|ro)(\d*)-(.+)$")
LANGS = ("sc", "ur", "ro")


def language_variants(eligible: list, per_situation: int) -> tuple[set, collections.Counter]:
    """D-313: a situation is asked in English (sc), Urdu (ur) and Roman Urdu (ro); the three prompts hold the same
    evidence and the writer answers each in English, so their replies are ~91% alike (median over 1,039 seeds). At most
    per_situation of one situation's language versions are kept, and only versions with identical evidence count as
    one situation. Which language goes is rotated by the situation (md5 of its id), so no language is taught less than
    another. Returns the indices to drop and the languages dropped."""
    groups = collections.defaultdict(list)
    for i, (ex, packet, _key) in enumerate(eligible):
        m = _VARIANT.match(ex["qid"])
        if m:
            groups[(m.group(2), m.group(3), tuple(it.key for it in packet.items))].append((m.group(1), i))
    drop, langs = set(), collections.Counter()
    for (rnd, rest, _), members in groups.items():
        if len(members) <= per_situation:
            continue
        start = int(hashlib.md5(f"{rnd}-{rest}".encode()).hexdigest(), 16) % len(LANGS)
        order = LANGS[start:] + LANGS[:start]           # the first languages in this order are the ones dropped
        members.sort(key=lambda li: order.index(li[0]) if li[0] in order else len(order))
        for lang, i in members[:len(members) - per_situation]:
            drop.add(i)
            langs[lang] += 1
    return drop, langs


def assemble(sources: dict, reader, gold: frozenset, per_law: int = PER_LAW_CAP, seed: int = 0,
             weights: dict | None = None, quota: bool = True, template_cap: float | None = 0.15,
             withheld: frozenset = frozenset(), languages_per_situation: int | None = 2,
             drop_easy_passed: bool = False, exclude: frozenset = frozenset(),
             drop_medium_passed: bool = False) -> dict:
    """sources {task: [graded dir, ...]} -> {train, heldout, dpo, regenerate, report}. weights {task: n}: each trained
    example of the task appears n times in the one pass (D-304: the two small tasks, so the writer meets them often
    enough); the copies are the same verified example, spread through the shuffled pass. Held-out, pairs: unweighted.
    withheld: judgment ids whose names are withheld (D-131); an example whose packet holds one is never trained (D-313:
    the redaction misses spelling variants of a withheld name, so the text may still carry it).
    languages_per_situation: at most this many language versions of one situation (D-313; None keeps all)"""
    train, heldout, dpo_out, regen = [], [], [], []
    report: dict = {}
    # every task's questions: a law + judgment question's own row holds only its qid; its law is its statute question's
    allq = {r["qid"]: r for dirs in sources.values() for d in dirs for r in rows(Path(d) / "questions.jsonl")}
    seen_prompts: set = set()
    for task, dirs in sources.items():
        c = collections.Counter()
        prompts, questions, tiers, sft, dpo = {}, {}, {}, [], []
        for d in dirs:
            d = Path(d)
            prompts.update({r["qid"]: r for r in rows(d / "prompts.jsonl")})
            questions.update({r["qid"]: r for r in rows(d / "questions.jsonl")})
            tiers.update({r["qid"]: r.get("tier") for r in rows(d / "difficulty.jsonl")})
            sft += rows(d / "sft.jsonl")
            dpo += rows(d / "dpo.jsonl")
        # a law + judgment question (qid "<base>+j") is the statute question <base> with judgments: its law is the same
        base = {q: allq.get(q.split("+")[0]) or questions.get(q, {}) for q in prompts}
        # D-235: within a law's cap, examples the base writer failed and hard ones come first
        sft.sort(key=lambda e: (not e.get("base_failed"), tiers.get(e["qid"]) != "hard", e["qid"]))
        per: collections.Counter = collections.Counter()
        tokens, kept_ids, shares = [], set(), collections.defaultdict(collections.Counter)
        eligible = []                                   # (example, packet, law key) that passed steps 1-5
        for ex in sft:
            c["examples"] += 1
            row = prompts[ex["qid"]]
            why, packet, _ = check(task, row, ex["messages"][:-1], ex["messages"][-1]["content"], reader, gold,
                                   judged_required=task == "precedent")
            if why:
                c[why] += 1
                if why == "prompt_changed":
                    regen.append(dict(qid=ex["qid"], task=task))
                continue
            if exclude and ex["qid"] in exclude:          # D-317: an answer a reviewer found unfaithful
                c["review_excluded"] += 1
                continue
            if withheld and any(i.judgment_id in withheld for i in packet.items if i.judgment_id):
                c["withheld_names"] += 1
                continue
            if task == "summary":
                jid = next(i.judgment_id for i in packet.items if i.kind == "judgment_paragraph")
                out_, key = held_out_judgment(jid), None
            else:
                key = law_of(packet, base.get(ex["qid"], {}))
                out_ = held_out(key)
            if out_:
                c["heldout"] += 1
                heldout.append(dict(qid=ex["qid"], task=task, messages=ex["messages"]))
                continue
            # D-306: one example per prompt. Two question sets can build the same question and the same packet (66
            # groups in assembly-1); the same prompt trained twice weighs it double for nothing
            ph = hashlib.md5((ex["messages"][0]["content"] + "\n" + ex["messages"][1]["content"]).encode()).hexdigest()
            if ph in seen_prompts:
                c["duplicate_prompt"] += 1
                continue
            seen_prompts.add(ph)
            eligible.append((ex, packet, key))
        if languages_per_situation and task != "summary":
            drop, langs = language_variants(eligible, languages_per_situation)
            if drop:
                c["language_versions_capped"] = len(drop)
                report.setdefault("language_versions", {})[task] = dict(dropped=len(drop), by_language=dict(langs))
                eligible = [e for i, e in enumerate(eligible) if i not in drop]
        # D-306: FINETUNE-PLAN §3's quota (D-233), never applied before: at least 40% of a task's examples from prompts
        # the base writer failed at least once, at least 35% from the medium and hard tiers; examples easy on both
        # counts are dropped at random until both hold. Hard examples are never padded
        # only a task with difficulty tiers (the statute export's difficulty.jsonl): without tiers every example reads
        # "easy" and the medium/hard share can never be met, so the quota would drop every example the base passed
        if quota and not tiers:
            report.setdefault("quota", {})[task] = "not applied: the task has no difficulty tiers"
        if quota and tiers:
            kept, q = apply_quota([dict(e[0], _i=i) for i, e in enumerate(eligible)], tiers)
            idx = {r["_i"] for r in kept}
            c["quota_dropped_easy"] = q["dropped_easy"]
            report.setdefault("quota", {})[task] = q
            eligible = [e for i, e in enumerate(eligible) if i in idx]
        if drop_easy_passed and tiers:
            # D-315 (owner: cut to save training time): an easy question the base writer already answered clean on
            # every try teaches the least; dropped after the quota, so its shares only rise
            keep = [e for e in eligible if not (tiers.get(e[0]["qid"]) == "easy" and not e[0].get("base_failed"))]
            if len(keep) < len(eligible):
                c["easy_base_passed_dropped"] = len(eligible) - len(keep)
            eligible = keep
        if drop_medium_passed and tiers:
            # D-319 (owner: 28 hours): a medium question the base writer answered clean on every try is trained on one of
            # its own clean replies, so it teaches little and costs a full step; dropped, except one per law that would
            # otherwise be left with no example (breadth kept)
            passed = [not e[0].get("base_failed") and tiers.get(e[0]["qid"]) == "medium" for e in eligible]
            kept_laws = {e[2] for e, p in zip(eligible, passed) if not p}
            anchored: set = set()
            keep = []
            for e, p in zip(eligible, passed):
                if p and (not e[2] or e[2] in kept_laws or e[2] in anchored):
                    continue
                if p:
                    anchored.add(e[2])
                keep.append(e)
            c["medium_base_passed_dropped"] = len(eligible) - len(keep)
            c["medium_base_passed_anchors"] = len(anchored)
            eligible = keep
            n = len(eligible) or 1
            report.setdefault("after_medium_drop", {})[task] = dict(
                examples=len(eligible), base_failed_share=round(sum(bool(e[0].get("base_failed")) for e in eligible) / n, 3),
                medium_hard_share=round(sum(tiers.get(e[0]["qid"]) in ("medium", "hard") for e in eligible) / n, 3))
        # D-308 (owner): template questions ("What does the law say about X?", "What does section N provide?") were
        # 41% of statute examples; real people describe their situation. At most template_cap of a task's examples are
        # templates; a template that is its law's only example is kept (breadth), the rest dropped at random
        if template_cap is not None and task != "summary":
            tmpl = [i for i, e in enumerate(eligible) if is_template(e[1].question)]
            others = collections.Counter(e[2] for i, e in enumerate(eligible) if i not in set(tmpl))
            sole = {i for i in tmpl if not others.get(eligible[i][2])}
            seen_sole: set = set()
            protected = set()
            for i in tmpl:                                  # one protected template per law not otherwise taught
                if i in sole and eligible[i][2] not in seen_sole:
                    protected.add(i)
                    seen_sole.add(eligible[i][2])
            droppable = [i for i in tmpl if i not in protected]
            random.Random(seed).shuffle(droppable)
            drop: set = set()
            while droppable and (len(tmpl) - len(drop)) > template_cap * (len(eligible) - len(drop)):
                drop.add(droppable.pop())
            if drop:
                c["template_capped"] = len(drop)
            report.setdefault("templates", {})[task] = dict(templates=len(tmpl) - len(drop), protected=len(protected),
                                                            dropped=len(drop), of=len(eligible) - len(drop))
            eligible = [e for i, e in enumerate(eligible) if i not in drop]
        for ex, packet, key in eligible:
            if key and per[key] >= per_law:
                c["law_cap"] += 1
                continue
            if key:
                per[key] += 1
            c["train"] += 1
            kept_ids.add(ex["qid"])
            train.append(dict(qid=ex["qid"], task=task, messages=ex["messages"]))
            tokens.append(round(sum(len(m["content"]) for m in ex["messages"]) / CHARS_PER_TOKEN))
            shares["tier"][tiers.get(ex["qid"]) or "unknown"] += 1
            shares["base_failed"][bool(ex.get("base_failed"))] += 1
            if task == "summary":
                shares["court"][dict(next(i for i in packet.items if i.kind == "judgment_paragraph").facts)
                                .get("court")] += 1
            else:
                q_ = base.get(ex["qid"], {})
                shares["form"][q_.get("form") or "unknown"] += 1
                shares["jurisdiction"][q_.get("jurisdiction") or "unknown"] += 1
                if task == "precedent":
                    for i in packet.items:
                        if i.kind == "judgment_paragraph":
                            shares["court"][dict(i.facts).get("court")] += 1
        for pr in dpo:
            c["pairs"] += 1
            if pr["qid"] not in kept_ids:                     # its example was held out, capped or refused: same bars
                c["pair_without_example"] += 1
                continue
            row = prompts[pr["qid"]]
            why, packet, _ = check(task, row, pr["prompt"], pr["chosen"], reader, gold, task == "precedent")
            if why:
                c[f"pair_{why}"] += 1
                continue
            g = grade(packet, pr["qid"], pr["rejected"], "stop", reader, task=TASK_OF[task])
            if g.clean and not (task == "precedent" and not g.judged_rendered):
                c["pair_rejected_now_clean"] += 1
                continue
            c["pairs_train"] += 1
            dpo_out.append(dict(qid=pr["qid"], task=task, prompt=pr["prompt"], chosen=pr["chosen"],
                                rejected=pr["rejected"], rejected_reason=pr.get("rejected_reason")))
        tok = sorted(tokens)
        shares = {k: {str(kk): vv for kk, vv in v.items()} for k, v in shares.items()}
        report[task] = dict(counts=dict(c), laws_capped=sum(1 for k, v in per.items() if k and v >= per_law),
                            tokens=dict(n=len(tok), median=statistics.median(tok) if tok else None,
                                        p90=tok[int(.9 * len(tok))] if tok else None, max=tok[-1] if tok else None),
                            shares={k: dict(sorted(v.items(), key=lambda kv: -kv[1])) for k, v in shares.items()})
    weights = weights or {}
    train = [dict(ex, copy=k) for ex in train for k in range(int(weights.get(ex["task"], 1)))]
    rng = random.Random(seed)
    rng.shuffle(train)
    rng.shuffle(dpo_out)
    total = len(train)
    seen = collections.Counter(ex["task"] for ex in train)
    report["mix"] = {t: dict(examples=report[t]["counts"].get("train", 0), weight=int(weights.get(t, 1)),
                             in_pass=seen[t], share=round(seen[t] / total, 4) if total else 0) for t in sources}
    report["total_train"] = total
    report["longest_tokens"] = max((report[t]["tokens"]["max"] or 0) for t in sources)
    return dict(train=train, heldout=heldout, dpo=dpo_out, regenerate=regen, report=report)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--statute", nargs="*", default=[])
    ap.add_argument("--precedent", nargs="*", default=[])
    ap.add_argument("--summary", nargs="*", default=[])
    ap.add_argument("--per-law", type=int, default=PER_LAW_CAP)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--weight", nargs="*", default=[], help="task=n: each example of the task n times (D-304)")
    ap.add_argument("--no-quota", action="store_true", help="skip FINETUNE-PLAN §3's quota (D-306: on by default)")
    ap.add_argument("--template-cap", type=float, default=0.15, help="template questions' share at most (D-308)")
    ap.add_argument("--languages-per-situation", type=int, default=2,
                    help="language versions of one situation kept at most (D-313); 0 keeps all")
    ap.add_argument("--exclude", help="D-317: a file of qids a reviewer found unfaithful (one a line, '#' comments)")
    ap.add_argument("--drop-easy-passed", action="store_true",
                    help="D-315: drop easy questions the base writer answered clean on every try")
    ap.add_argument("--drop-medium-passed", action="store_true",
                    help="D-319: drop medium questions the base answered clean on every try (one kept per law left bare)")
    a = ap.parse_args()
    from nizam.generation.render import DatabaseReader
    from nizam.storage.db import connect
    from tools.finetune.build_questions import gold_paths
    with connect() as c, c.cursor() as cur:
        cur.execute("""SELECT DISTINCT a.provision_id::text FROM provision_ancestor a
                         JOIN provision p ON p.id = a.provision_id AND p.is_active
                        WHERE a.ancestor_path = ANY(%s::ltree[])""", (sorted(gold_paths()),))
        gold = frozenset(r[0] for r in cur.fetchall())
        cur.execute("SELECT judgment_id::text FROM judgment_display WHERE redacted")
        withheld = frozenset(r[0] for r in cur.fetchall())
    sources = {t: d for t, d in (("statute", a.statute), ("precedent", a.precedent), ("summary", a.summary)) if d}
    weights = {k: int(v) for k, v in (w.split("=") for w in a.weight)}
    out = assemble(sources, DatabaseReader(), gold, a.per_law, a.seed, weights, quota=not a.no_quota,
                   template_cap=a.template_cap, withheld=withheld,
                   languages_per_situation=a.languages_per_situation or None, drop_easy_passed=a.drop_easy_passed,
                   drop_medium_passed=a.drop_medium_passed,
                   exclude=frozenset(x.split()[0] for x in open(a.exclude, encoding="utf-8") if x.strip()
                                     and not x.startswith("#")) if a.exclude else frozenset())
    a.out.mkdir(parents=True, exist_ok=True)
    for name, key in (("train.jsonl", "train"), ("heldout.jsonl", "heldout"), ("dpo_train.jsonl", "dpo"),
                      ("regenerate.jsonl", "regenerate")):
        with open(a.out / name, "w", encoding="utf-8") as f:
            for r in out[key]:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    out["report"]["gold_nodes"] = len(gold)
    (a.out / "report.json").write_text(json.dumps(out["report"], indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(out["report"], indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
