"""trim_examples.py DIR [--max-tokens 8192] [--seed 0] : training examples that fit the training sequence (D-209).

Real prompts run 12-23k tokens (smoke runs); training at that length costs memory and time (FINETUNE-PLAN §3.3).
Each verified reply in DIR/sft.jsonl says which items it cited, so its training packet keeps:
  - every cited item (a support's handle, or a missing fact's `turns_on`);
  - a random 30-50% of the other items, as distractors, so the model still learns to choose its evidence;
  - fewer distractors, dropped at random, until the compiled prompt and the reply fit --max-tokens.
Items stay whole and in packet order: a quote is located in its item's words, and the law is read in its own order.
Handles are renumbered for the smaller packet and the reply's handles rewritten to match; the prompt is compiled again
by the production compiler. The rewritten pair is graded again through the production checks (T0, the renderer
against the database, T1, T4), and kept only if it is still VERIFIED.

Never the exam (D-211): 12% of the built packets held a golden gold unit. An example whose reply cites one is dropped,
and no gold unit is ever kept as a distractor. No law gives more than --per-law examples (12), so the big codes do not
dominate. The regrade is the full selection bar (grading.Grade.clean; T2 only with --t2, D-211).

Held out by law, never trained on (FINETUNE-PLAN §5): a question whose seed section belongs to a law with
md5(law id) % 10 == 0. Its full production prompt is kept for choosing the checkpoint.
The per-law cap keeps a law's base-failed and hard examples first (D-235; DIR/difficulty.jsonl when present).
DIR/dpo.jsonl's preference pairs are cut to one packet with both replies' evidence, pass the same bars, and are
graded again: the chosen reply still clean, the rejected one still failing (D-235).
Writes DIR/train.jsonl {qid, messages}, DIR/heldout.jsonl {qid, messages}, DIR/dpo_train.jsonl {qid, prompt, chosen,
rejected, rejected_reason} and DIR/trim_report.json.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import random
import sys
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from nizam.generation.contracts import TRAINING_READING_LEVEL, Draft, GenerationRequest  # noqa: E402
from nizam.generation.draft import propose  # noqa: E402
from nizam.generation.packet import EvidencePacket, from_record  # noqa: E402
from nizam.generation.prompt import compile_prompt  # noqa: E402
from nizam.generation.providers.fake import ScriptedProvider  # noqa: E402
from tools.finetune.select_examples import LANGUAGE_GAP  # noqa: E402

# conservative (D-210): 3.4, the smoke prompts' average, let one trimmed example reach 8,632 tokens under the real
# tokenizer (statute text with numbers and citations is denser); the training script also skips anything over its SEQ
CHARS_PER_TOKEN = 3.1
DISTRACTORS = (0.30, 0.50)


def cited_handles(reply: dict) -> set[str]:
    hs = {s["handle"] for b in reply.get("blocks") or () for c in b.get("claims") or () for s in c.get("support") or ()}
    return hs | {h for f in reply.get("missing_facts") or () for h in f.get("turns_on") or ()}


def rewrite(reply: dict, mapping: dict) -> dict:
    out = copy.deepcopy(reply)
    for b in out.get("blocks") or ():
        for c in b.get("claims") or ():
            for s in c.get("support") or ():
                s["handle"] = mapping[s["handle"]]
    for f in out.get("missing_facts") or ():
        f["turns_on"] = [mapping[h] for h in f.get("turns_on") or ()]
    return out


def sub_packet(packet: EvidencePacket, keep: list[str]) -> tuple[EvidencePacket, dict]:
    """the packet with only the items whose handles are in `keep`, in packet order, renumbered E1..; old -> new"""
    kept = [h for h in packet.handles if h in set(keep)]
    mapping = {h: f"E{i}" for i, h in enumerate(kept, 1)}
    items = tuple(packet.item(h) for h in kept)
    keys = {i.key for i in items}
    conflicts = tuple(c for c in packet.conflicts if c.get("prevails") in keys and c.get("over") in keys)
    return replace(packet, items=items, conflicts=conflicts), mapping


def trim(packet: EvidencePacket, reply_text: str, qid: str, rng: random.Random, max_chars: int,
         exclude: frozenset = frozenset()):
    """-> (packet, prompt messages, reply text) that fit max_chars and still pass T0, or None.
    exclude: item keys that may never be a distractor (the golden sets' gold units, D-211)."""
    reply = json.loads(reply_text)
    cites = cited_handles(reply)
    if not cites or not cites <= set(packet.handles):
        return None
    rest = [h for h in packet.handles if h not in cites and packet.item(h).key not in exclude]
    rng.shuffle(rest)
    extra = rest[:round(len(rest) * rng.uniform(*DISTRACTORS))]
    while True:
        small, mapping = sub_packet(packet, sorted(cites) + extra)
        text = json.dumps(rewrite(reply, mapping), ensure_ascii=False)
        req = GenerationRequest(request_id=qid, task="legal_answer", packet=small, reading_level=TRAINING_READING_LEVEL)
        messages = [dict(m) for m in compile_prompt(req).messages]
        if sum(len(m["content"]) for m in messages) + len(text) <= max_chars:
            break
        if not extra:
            return None                                  # the cited items alone do not fit: no example
        extra = extra[:max(0, len(extra) - max(1, len(extra) // 4))]
    if not isinstance(propose(req, ScriptedProvider(text)), Draft):
        return None
    return small, messages, text


def trim_pair(packet: EvidencePacket, chosen: str, rejected: str, qid: str, rng: random.Random, max_chars: int,
              exclude: frozenset = frozenset()):
    """D-235: a preference pair cut to the same small packet. Both replies' cited items are kept (the rejected one's
    error must survive the cut: a quote from the wrong item stays wrong only if that item is still there), plus
    distractors as for SFT; both replies' handles are rewritten. A rejected reply that is not JSON, or that cites a
    handle the packet does not have, is kept verbatim (its failure is in its form, not in which items it reads).
    -> (packet, prompt messages, chosen text, rejected text) or None."""
    good = json.loads(chosen)
    try:
        bad = json.loads(rejected)
        bad_cites = cited_handles(bad) if isinstance(bad, dict) else None
    except (json.JSONDecodeError, TypeError, AttributeError):
        bad, bad_cites = None, None
    keep_bad = bad_cites is not None and bad_cites <= set(packet.handles)
    if keep_bad:
        try:
            rewrite(bad, {h: h for h in packet.handles})
        except (TypeError, AttributeError, KeyError):
            keep_bad = False                      # malformed blocks: kept verbatim, its failure is its form
    cites = cited_handles(good) | (bad_cites if keep_bad else set())
    if not cites or not cites <= set(packet.handles):
        return None
    rest = [h for h in packet.handles if h not in cites and packet.item(h).key not in exclude]
    rng.shuffle(rest)
    extra = rest[:round(len(rest) * rng.uniform(*DISTRACTORS))]
    while True:
        small, mapping = sub_packet(packet, sorted(cites) + extra)
        c_text = json.dumps(rewrite(good, mapping), ensure_ascii=False)
        r_text = json.dumps(rewrite(bad, mapping), ensure_ascii=False) if keep_bad else rejected
        req = GenerationRequest(request_id=qid, task="legal_answer", packet=small, reading_level=TRAINING_READING_LEVEL)
        messages = [dict(m) for m in compile_prompt(req).messages]
        if sum(len(m["content"]) for m in messages) + max(len(c_text), len(r_text)) <= max_chars:
            return small, messages, c_text, r_text
        if not extra:
            return None
        extra = extra[:max(0, len(extra) - max(1, len(extra) // 4))]


def cap_order(sft: list[dict], tiers: dict) -> list[dict]:
    """D-235: the per-law cap keeps a law's most useful examples, not its first ones: prompts the base writer failed,
    then hard, then medium, then easy (stable within each, so a run is reproducible)"""
    rank = {"hard": 0, "medium": 1, "easy": 2}
    return sorted(sft, key=lambda r: (not r.get("base_failed"), rank.get(tiers.get(r["qid"], "easy"), 2)))


def held_out(law_id: str | None) -> bool:
    return bool(law_id) and int(hashlib.md5(law_id.encode()).hexdigest(), 16) % 10 == 0


def cites_gold(packet: EvidencePacket, reply_text: str, gold: frozenset) -> bool:
    """the reply rests on a golden gold unit: training on it would teach the exam's evidence (docs/10; D-211)"""
    return any(packet.item(h).key in gold for h in cited_handles(json.loads(reply_text)) if h in packet.handles)


PER_LAW_CAP = 12             # no law teaches more than this many examples (the Penal Code led 44 packets of 2,540)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("dir", type=Path)
    ap.add_argument("--max-tokens", type=int, default=8192)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-law", type=int, default=PER_LAW_CAP)
    ap.add_argument("--t2", action="store_true")
    a = ap.parse_args()
    from nizam.generation import t2
    from nizam.generation.render import DatabaseReader
    from nizam.storage.db import connect
    from tools.finetune.build_questions import gold_paths
    from tools.finetune.grading import grade
    prompts = {json.loads(x)["qid"]: json.loads(x) for x in open(a.dir / "prompts.jsonl", encoding="utf-8")}
    qrows = [json.loads(x) for x in open(a.dir / "questions.jsonl", encoding="utf-8")]
    # D-235: a v3 or hard-family question names its law; a v1 question names its seed section
    seeds = {q["qid"]: q.get("seed_provision") for q in qrows}
    laws_named = {q["qid"]: q["law"] for q in qrows if q.get("law")}
    sft = [json.loads(x) for x in open(a.dir / "sft.jsonl", encoding="utf-8")]
    diff = a.dir / "difficulty.jsonl"
    tiers = ({json.loads(x)["qid"]: json.loads(x)["tier"] for x in open(diff, encoding="utf-8")}
             if diff.exists() else {})
    sft = cap_order(sft, tiers)
    dpo_path = a.dir / "dpo.jsonl"
    dpo = [json.loads(x) for x in open(dpo_path, encoding="utf-8")] if dpo_path.exists() else []
    with connect() as c, c.cursor() as cur:
        cur.execute("SELECT id::text, instrument_id::text FROM provision WHERE id = ANY(%s::uuid[])",
                    ([s for s in seeds.values() if s],))
        by_section = dict(cur.fetchall())
        law_of = {s: by_section.get(s) for s in seeds.values() if s}
        # every active node of a golden gold unit, its sub-sections and provisos included
        cur.execute("""SELECT DISTINCT a.provision_id::text FROM provision_ancestor a
                         JOIN provision p ON p.id = a.provision_id AND p.is_active
                        WHERE a.ancestor_path = ANY(%s::ltree[])""", (sorted(gold_paths()),))
        gold = frozenset(r[0] for r in cur.fetchall())
    nli = None
    if a.t2:
        from nizam.inference.nli import nli as load_nli
        nli = load_nli()
    cal = t2.calibration() if nli else None
    rng, reader = random.Random(a.seed), DatabaseReader()
    max_chars = int(a.max_tokens * CHARS_PER_TOKEN)
    per_law: dict = {}
    counts = dict(examples=len(sft), train=0, heldout=0, cites_gold=0, law_cap=0, too_long=0, failed_regrade=0,
                  gold_nodes=len(gold))
    with open(a.dir / "train.jsonl", "w", encoding="utf-8") as tr, \
            open(a.dir / "heldout.jsonl", "w", encoding="utf-8") as ho:
        for ex in sft:
            qid = ex["qid"]
            law = laws_named.get(qid) or law_of.get(seeds.get(qid))
            if held_out(law):
                ho.write(json.dumps(ex, ensure_ascii=False) + "\n")
                counts["heldout"] += 1
                continue
            packet = from_record(prompts[qid]["packet"])
            if cites_gold(packet, ex["messages"][-1]["content"], gold):
                counts["cites_gold"] += 1
                continue
            if per_law.get(law, 0) >= a.per_law:
                counts["law_cap"] += 1
                continue
            got = trim(packet, ex["messages"][-1]["content"], qid, rng, max_chars, exclude=gold)
            if got is None:
                counts["too_long"] += 1
                continue
            small, messages, text = got
            if not grade(small, qid, text, "stop", reader, nli, cal).clean:
                counts["failed_regrade"] += 1
                continue
            per_law[law] = per_law.get(law, 0) + 1
            tr.write(json.dumps(dict(qid=qid, messages=messages + [{"role": "assistant", "content": text}]),
                                ensure_ascii=False) + "\n")
            counts["train"] += 1
    # D-235: the preference pairs pass the same bars as the SFT examples (held-out laws, gold, the sequence), and are
    # graded again on the cut packet with today's checks: the chosen reply must still be clean and the rejected one
    # must still fail (a "failure" today's checks accept, D-234, would teach the writer to avoid a correct reply)
    trained = {json.loads(x)["qid"] for x in open(a.dir / "train.jsonl", encoding="utf-8")}
    pc = dict(pairs=len(dpo), train=0, heldout=0, cites_gold=0, too_long=0, chosen_not_clean=0, rejected_now_clean=0,
              no_sft_example=0)
    with open(a.dir / "dpo_train.jsonl", "w", encoding="utf-8") as out:
        for pr in dpo:
            qid = pr["qid"]
            if held_out(laws_named.get(qid) or law_of.get(seeds.get(qid))):
                pc["heldout"] += 1
                continue
            if qid not in trained:                # its SFT example was capped, too long or cites gold: same law bars
                pc["no_sft_example"] += 1
                continue
            packet = from_record(prompts[qid]["packet"])
            if cites_gold(packet, pr["chosen"], gold):
                pc["cites_gold"] += 1
                continue
            got = trim_pair(packet, pr["chosen"], pr["rejected"], qid, rng, max_chars, exclude=gold)
            if got is None:
                pc["too_long"] += 1
                continue
            small, messages, c_text, r_text = got
            if not grade(small, qid, c_text, "stop", reader, nli, cal).clean:
                pc["chosen_not_clean"] += 1
                continue
            rg = grade(small, qid, r_text, "stop", reader, nli, cal)
            if pr.get("kind") == "language":
                # both clean by design: the gap in the law's terms must still hold on the cut packet
                cg = grade(small, qid, c_text, "stop", reader, nli, cal)
                if not rg.clean or cg.term_retention - rg.term_retention < LANGUAGE_GAP:
                    pc["language_gap_lost"] = pc.get("language_gap_lost", 0) + 1
                    continue
            elif rg.clean:
                pc["rejected_now_clean"] += 1
                continue
            out.write(json.dumps(dict(qid=qid, prompt=messages, chosen=c_text, rejected=r_text,
                                      rejected_reason=pr.get("rejected_reason", ""),
                                      kind=pr.get("kind", "failure")), ensure_ascii=False) + "\n")
            pc["train"] += 1
    counts["dpo"] = pc
    counts.update(max_tokens=a.max_tokens, chars_per_token=CHARS_PER_TOKEN, seed=a.seed, per_law=a.per_law,
                  laws=len(per_law), t2=nli is not None)
    (a.dir / "trim_report.json").write_text(json.dumps(counts, indent=1), encoding="utf-8")
    print(json.dumps(counts))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
