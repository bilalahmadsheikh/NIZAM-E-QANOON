"""select_examples.py DIR : grade every candidate through the production checks and keep the best (D-207).

Rejection sampling (arXiv 2402.04315: more efficient and effective than RL for attributable text). Every candidate in
DIR/candidates.jsonl is graded by tools/finetune/grading.py: T0 with quotes located, the renderer against the
database, T1, T4 (T2 only with --t2: on the smoke replies it rejected correct claims, a verbatim copy among
them, D-211). Per prompt:
  sft.jsonl    the best CLEAN candidate (verified, every claim passing, resting on a governing or qualifying
               provision): {qid, messages: [system, user, assistant]}, the chat format Unsloth and TRL read; a prompt
               with no clean candidate gives no example
  dpo.jsonl    the chosen (verified) reply against one that failed, with the failure's reason: the optional
               preference round (TrustNLP 2025: preference data improves citation quality)
  report.json  counts, the failure reasons, and how many prompts yielded an example
The lawyer spot-check samples from sft.jsonl before any training (D-187).
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import sys
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from nizam.generation.packet import from_record  # noqa: E402
from tools.finetune.grading import grade  # noqa: E402


UNDER_SHOWN = {"legal_answer": ("conditional_application", "procedure"), "judgment_summary": ("law_applied",)}


def rich_blocks(text: str | None, packet, task: str) -> int:
    """how many of the task's under-represented block kinds a reply carries (D-304); a summary's law_applied counts
    only where the packet holds a provision the judgment applied"""
    try:
        kinds = {b.get("kind") for b in json.loads(text or "{}").get("blocks") or ()}
    except (ValueError, AttributeError):
        return 0
    want = UNDER_SHOWN.get(task, ())
    if task == "judgment_summary" and not any(i.kind == "provision" for i in packet.items):
        want = ()
    return sum(k in kinds for k in want)


_NAMES_A_LAW = re.compile(r"\b(?:act|ordinance|order|code|rules|regulations|constitution|law)\s+of\b|\b(?:act|"
                          r"ordinance|order|code|rules|regulations|constitution)\b", re.I)


def names_its_law(text: str | None, packet, task: str) -> int:
    """D-306: a question naming no law ("What does the law say about budget?", D-207's citizen form) is answered from
    the law retrieval found; the reply should say which law it describes ("Under the Karachi Improvement Trust Act
    ...", "Several laws provide ..."), not state one Act's rule as "the law". 1 when the question names no law and the
    reply's short answer or rule claims name one of the packet's laws (or say "several laws"); else 0"""
    if task != "legal_answer" or _NAMES_A_LAW.search(packet.question or ""):
        return 0
    laws = {re.split(r",\s*(?:\d{4}|s\.|Art\.|r\.|para)", i.label or "")[0].strip().lower()
            for i in packet.items if i.kind == "provision" and i.label}
    try:
        said = " ".join(c.get("text", "") for b in json.loads(text or "{}").get("blocks") or ()
                        if b.get("kind") in ("short_answer", "rule") for c in b.get("claims") or ()).lower()
    except (ValueError, AttributeError):
        return 0
    return int(any(l and l[:30] in said for l in laws) or "several laws" in said or "different laws" in said)


LANGUAGE_GAP = 0.3       # D-235: a language pair needs the chosen reply to keep this much more of the law's terms


def select(prompts: dict, candidates: list[dict], reader, nli=None, t2_calibration=None, forms: dict | None = None
           ) -> tuple[list, list, dict]:
    """Per prompt, the best CLEAN candidate (grading.Grade.clean: verified with every claim passing, resting on a
    governing or qualifying provision). An open question (form "open", D-208) prefers a reply that asks the deciding
    fact or branches on it. nli: run T2 on every candidate (D-211)."""
    by_q = collections.defaultdict(list)
    for c in candidates:
        by_q[c["qid"]].append(c)
    sft, dpo, reasons = [], [], collections.Counter()
    graded = 0
    forms = forms or {}
    for qid, cs in by_q.items():
        p = prompts.get(qid)
        if p is None:
            continue
        packet = from_record(p["packet"])
        task = p.get("task", "legal_answer")
        # D-286 (owner D-279): a law + judgment answer is an example only if it keeps a rendered judgment claim -- a
        # reply that verifies by dropping every judgment claim would teach the writer to ignore the judgments
        judged = task == "legal_answer" and any(i.kind == "judgment_paragraph" for i in packet.items)
        scored = []
        for c in cs:
            g = grade(packet, qid, c.get("text") or "", c.get("finish") or "stop", reader, nli, t2_calibration,
                      task=task)
            if judged and g.clean and not g.judged_rendered:
                g = replace(g, outcome="VERIFIED_NO_JUDGMENT_CLAIM", reason="no judgment claim kept")
                ok = False
            else:
                ok = g.clean
            graded += 1
            reasons[g.outcome if not g.verified or ok or g.outcome == "VERIFIED_NO_JUDGMENT_CLAIM" else
                    "VERIFIED_WITH_REJECTED_CLAIM" if g.rejected else
                    "VERIFIED_SCOPE_NOT_NAMED" if g.scope_missing else
                    "VERIFIED_CONVENTION_BROKEN" if g.conventions else "VERIFIED_NO_RULE_CITED"] += 1
            scored.append((g, c, ok))
        open_q = forms.get(qid) == "open"
        # D-233: among clean replies, the one that keeps the law's own terms (legal_terms.py), to a tenth, before
        # the count of verified claims and quotes: the tuned writer should speak the statute book's language
        # D-304: rejection sampling keeps the blocks the base writer already gets right; among clean replies, prefer
        # the one carrying the blocks it under-represents (a summary's law_applied where the judgment applied a
        # provision; an answer's conditional_application and procedure), so the tuned writer does not learn to leave
        # them out. Every reply in this choice is clean: the preference costs no quality
        good = sorted((x for x in scored if x[2]),
                      key=lambda x: ((x[0].asks_facts if open_q else 0), rich_blocks(x[1].get("text"), packet, task),
                                     names_its_law(x[1].get("text"), packet, task),        # D-306
                                     round(x[0].term_retention, 1))
                      + x[0].score, reverse=True)
        bad = [x for x in scored if not x[2] and (x[1].get("text") or "").strip()]
        if not good:
            continue
        best = good[0][1]
        messages = list(p["messages"]) + [{"role": "assistant", "content": best["text"]}]
        # base_failed: the base writer failed this prompt at least once -- where training can teach (D-233)
        sft.append(dict(qid=qid, messages=messages, base_failed=bool(bad) or len(good) < len(scored)))
        if bad:
            g, c, _ = bad[0]
            why = g.reason or ("; ".join(f"{cid}: {r}" for cid, r in g.rejected) if g.rejected else "no rule cited")
            dpo.append(dict(qid=qid, prompt=list(p["messages"]), chosen=best["text"], rejected=c["text"],
                            rejected_reason=f"{g.outcome}: {why}"[:300], kind="failure"))
        elif len(good) >= 2:
            # D-235, a language pair: both replies are clean, but one keeps the law's own terms and the other swaps
            # them for looser words. The preference teaches the statute book's language where SFT alone cannot
            hi = good[0][0]
            lo_g, lo_c, _ = min(good[1:], key=lambda x: x[0].term_retention)
            if hi.term_retention - lo_g.term_retention >= LANGUAGE_GAP:
                dpo.append(dict(qid=qid, prompt=list(p["messages"]), chosen=best["text"], rejected=lo_c["text"],
                                rejected_reason=f"LANGUAGE: term retention {hi.term_retention:.2f} vs "
                                                f"{lo_g.term_retention:.2f}", kind="language"))
    report = dict(prompts_with_candidates=len(by_q), candidates_graded=graded, sft_examples=len(sft),
                  dpo_pairs=len(dpo), yield_rate=round(len(sft) / max(1, len(by_q)), 3), outcomes=dict(reasons),
                  t2=nli is not None)
    return sft, dpo, report


def apply_quota(sft: list[dict], tiers: dict, failed_share: float = 0.40, hard_share: float = 0.35,
                seed: int = 0) -> tuple[list[dict], dict]:
    """D-233: the set must not drift toward easy prompts. If prompts the base writer failed are under failed_share of
    the examples, or medium-and-hard tiers under hard_share, examples that are easy on BOTH counts (all candidates
    clean, easy tier) are dropped at random until both shares hold or none is left. Hard examples are never invented
    or duplicated: a short stratum is reported, and filled by generating more, not by padding."""
    import random
    rng = random.Random(seed)
    def shares(rows):
        n = max(1, len(rows))
        return (sum(r["base_failed"] for r in rows) / n,
                sum(tiers.get(r["qid"], "easy") != "easy" for r in rows) / n)
    rows = list(sft)
    easy = [r for r in rows if not r["base_failed"] and tiers.get(r["qid"], "easy") == "easy"]
    rng.shuffle(easy)
    dropped = 0
    while easy and any(s < t for s, t in zip(shares(rows), (failed_share, hard_share))):
        rows.remove(easy.pop())
        dropped += 1
    f, h = shares(rows)
    return rows, dict(examples=len(rows), dropped_easy=dropped, base_failed_share=round(f, 3),
                      medium_hard_share=round(h, 3), met=f >= failed_share and h >= hard_share)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("dir", type=Path)
    ap.add_argument("--t2", action="store_true", help="also run T2 (mDeBERTa NLI); off: it misreads legal exceptions (D-211)")
    ap.add_argument("--quota", action="store_true",
                    help="D-233: keep >=40%% of examples from prompts the base failed and >=35%% medium/hard "
                         "(DIR/difficulty.jsonl), by dropping examples that are easy on both counts")
    a = ap.parse_args()
    from nizam.generation import t2
    from nizam.generation.render import DatabaseReader
    prompts = {json.loads(x)["qid"]: json.loads(x) for x in open(a.dir / "prompts.jsonl", encoding="utf-8")}
    cands = [json.loads(x) for x in open(a.dir / "candidates.jsonl", encoding="utf-8")]
    forms = {json.loads(x)["qid"]: json.loads(x)["form"] for x in open(a.dir / "questions.jsonl", encoding="utf-8")}
    nli = None
    if a.t2:
        from nizam.inference.nli import nli as load_nli
        nli = load_nli()
    sft, dpo, report = select(prompts, cands, DatabaseReader(), nli, t2.calibration() if nli else None, forms)
    if a.quota:
        diff = a.dir / "difficulty.jsonl"
        tiers = {json.loads(x)["qid"]: json.loads(x)["tier"] for x in open(diff, encoding="utf-8")} if diff.exists() else {}
        sft, report["quota"] = apply_quota(sft, tiers)
    for name, rows in (("sft.jsonl", sft), ("dpo.jsonl", dpo)):
        with open(a.dir / name, "w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    (a.dir / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(json.dumps(report, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
