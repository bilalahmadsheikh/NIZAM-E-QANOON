"""rewrite_import.py REWRITE_DIR RESULTS_JSON OUT_DIR [--limit N] : the coverage set's questions and prompts (D-230).

Reads the writer's rewrites (rewrite_export.py's seeds, gen_smoke_kernel.py's results.json) and builds training prompts:
  1. each reply is checked: three non-empty questions; situation_en and roman_urdu in Latin letters, urdu mostly in
     Arabic script; none breaks T0's citation rules (INV-1: a training question must not teach the model a citation);
  2. situation_en goes through the real retrieve() at today's date, as build_prompts.py does. An abstention is
     recorded and not trained. The packet must hold the seed's law (else the rewrite drifted to another law), and no
     Supreme Court text (D-144);
  3. three prompts are compiled from that packet with the production compiler: the English situation (form
     "scenario"), and the same evidence asked in Urdu script and in Roman Urdu.

Why the Urdu questions take the English situation's packet: the writer only ever sees a packet that passed the gate,
and these are the same question. Whether Urdu questions pass the gate as asked is L3's problem (C8), measured there;
the writer must learn to answer an Urdu question from passing evidence. The serving path always retrieves for the
question as asked (C2).

OUT_DIR gets questions.jsonl, prompts.jsonl and abstained.jsonl in the shape of finetune/v1; every row carries
seed_qid and lang (en, ur, roman). Resumable: request ids already written are skipped.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import replace
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

URDU = re.compile(r"[؀-ۿ]")
LATIN = re.compile(r"[A-Za-z]")


def check(reply: dict) -> str | None:
    """why a rewrite is not used, or None"""
    from nizam.generation import t0
    for k in ("situation_en", "urdu", "roman_urdu"):
        v = (reply.get(k) or "").strip()
        if len(v) < 15:
            return f"{k} empty"
        bad = t0.forbidden(v)
        if bad:
            return f"{k}: {bad}"
    if URDU.search(reply["situation_en"]) or URDU.search(reply["roman_urdu"]):
        return "Urdu script outside urdu"
    letters = URDU.findall(reply["urdu"]) + LATIN.findall(reply["urdu"])
    if not letters or len(URDU.findall(reply["urdu"])) / len(letters) < 0.8:
        return "urdu is not in Urdu script"
    return None


# the hard families asked in Urdu and Roman Urdu as well (FINETUNE-PLAN §3.5c, H9); H6 and H7 stay English
TWINNED = {"H1", "H2", "H3", "H4"}


def needs_missing(seed: dict, packet) -> list[str]:
    """the seed's need_units (hard_export.py) that the packet does not hold, by unit id"""
    have = {i.unit_id for i in packet.items if i.unit_id}
    return [u for u in seed.get("need_units") or () if u not in have]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("rewrite_dir", type=Path)
    ap.add_argument("results", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--gpu", type=Path, help="D-236: a gpu_import.py OUT dir: retrieve on the GPU profile, its 8B "
                                             "question vectors (OUT/q) and NF4 reranker scores replayed")
    ap.add_argument("--rerank-scores", type=Path, help="with --gpu: the Kaggle scores for OUT/rr-kaggle/pairs.jsonl")
    ap.add_argument("--as-of", help="the date retrieved at (with --gpu: OUT/config.json's, the slates' date)")
    ap.add_argument("--only-kept", type=Path, help="only the rewrites this finished import dir kept (D-248: rewrite1's "
                                                   "CPU-built situations, retrieved again on the GPU profile)")
    a = ap.parse_args()
    only_kept = ({json.loads(x)["seed_request"] for x in open(a.only_kept / "questions.jsonl", encoding="utf-8")}
                 if a.only_kept else None)
    enc = rr = None
    as_of = date.fromisoformat(a.as_of) if a.as_of else date.today()
    if a.gpu:
        from tools.finetune.gpu_import import encoder_for, gpu_reranker_info
        sys.path.insert(0, str(ROOT / "evals"))
        from precomputed_reranker import PrecomputedReranker
        enc = encoder_for(a.gpu)
        rr = PrecomputedReranker(gpu_reranker_info(), a.gpu / "rr-kaggle" / "pairs.jsonl", a.rerank_scores)
        as_of = date.fromisoformat(a.as_of or json.loads((a.gpu / "config.json").read_text())["as_of"])
    from nizam.generation.contracts import TRAINING_READING_LEVEL, GenerationRequest
    from nizam.generation.packet import from_grounding, to_record
    from nizam.generation.prompt import POLICY_VERSION, compile_prompt
    from nizam.generation.providers.openai_compat import inline_refs
    from nizam.retrieval import gate as G
    from nizam.storage.lexical import Filters
    from tools.finetune.build_prompts import no_supreme_court_text
    seeds = {json.loads(x)["request_id"]: json.loads(x) for x in open(a.rewrite_dir / "seeds.jsonl", encoding="utf-8")}
    # D-235: a coverage question records its v1 seed section, so difficulty.py and trim_examples.py read the right unit
    v1q = Path("/mnt/e/nizam-data/finetune/v1/questions.jsonl")
    seed_sections = ({json.loads(x)["qid"]: json.loads(x).get("seed_provision") for x in open(v1q, encoding="utf-8")}
                     if v1q.exists() else {})
    replies = json.loads(a.results.read_text(encoding="utf-8")).get("replies", [])
    a.out.mkdir(parents=True, exist_ok=True)
    done = set()
    for name in ("questions.jsonl", "abstained.jsonl"):
        p = a.out / name
        if p.exists():
            done |= {json.loads(x)["seed_request"] for x in open(p, encoding="utf-8")}
    stats = dict(kept=0, abstained=0, rejected=0, drifted=0, skipped=len(done))
    with open(a.out / "questions.jsonl", "a", encoding="utf-8") as qf, \
            open(a.out / "prompts.jsonl", "a", encoding="utf-8") as pf, \
            open(a.out / "abstained.jsonl", "a", encoding="utf-8") as af:
        for r in replies[: a.limit or None]:
            rid = r["request_id"]
            s = seeds.get(rid)
            if s is None or rid in done or (only_kept is not None and rid not in only_kept):
                continue
            try:
                reply = json.loads(r.get("text") or "")
            except ValueError:
                reply = {}
            why = check(reply) if reply else "not JSON"
            if why:
                af.write(json.dumps(dict(seed_request=rid, code="REWRITE_REJECTED", why=why), ensure_ascii=False) + "\n")
                stats["rejected"] += 1
                continue
            juris = ("fed",) if s["place"] == "fed" else (s["place"], "fed")
            ctx = G.retrieve(reply["situation_en"], Filters(as_of=as_of, jurisdictions=juris), encoder=enc,
                             reranker=rr)
            if not isinstance(ctx, G.GroundingContext):
                af.write(json.dumps(dict(seed_request=rid, code=ctx.code, profile="gpu" if a.gpu else "cpu")) + "\n")
                stats["abstained"] += 1
                continue
            if a.gpu and (ctx.degraded or (ctx.trace.get("rerank") or {}).get("precision") != "nf4"):
                # a missing vector or score falls back to a degraded mode with its own calibration: a served mode,
                # but not the GPU path these packets are meant to come from (D-236)
                af.write(json.dumps(dict(seed_request=rid, code="GPU_PATH_DEGRADED", degraded=ctx.degraded)) + "\n")
                stats["degraded"] = stats.get("degraded", 0) + 1
                continue
            packet = from_grounding(ctx)
            if not no_supreme_court_text(packet):
                af.write(json.dumps(dict(seed_request=rid, code="SUPREME_COURT_TEXT")) + "\n")
                continue
            if not any(dict(i.facts).get("instrument_id") == s["law"] for i in packet.items):
                af.write(json.dumps(dict(seed_request=rid, code="SEED_LAW_NOT_RETRIEVED")) + "\n")
                stats["drifted"] += 1
                continue
            # D-235, the hard families: the question is hard only if its packet holds what makes it so (both
            # conflicting units, the section with its proviso, the offence and its penalty ...)
            missing = needs_missing(s, packet)
            if missing:
                af.write(json.dumps(dict(seed_request=rid, code="NEED_UNIT_NOT_RETRIEVED", missing=missing)) + "\n")
                stats["drifted"] += 1
                continue
            fam = s.get("family")
            n = rid.split("-", 1)[1]
            langs = (("en", "situation_en", "sc"), ("ur", "urdu", "ur"), ("roman", "roman_urdu", "ro"))
            if fam and fam not in TWINNED:
                langs = langs[:1]
            # D-309: a later round's rewrite ids ("rw2-0001") give their round to the qid ("sc2-0001"): round 1's qids
            # ("sc-0001", from "rw-0001") are in the training set, and the same qid twice would overwrite an example
            head = rid.split("-", 1)[0]
            round_tag = head[2:] if head.startswith("rw") else ""
            for lang, key, prefix in langs:
                qid = f"{prefix}{round_tag}-{n}"
                pk = packet if lang == "en" else replace(packet, question=reply[key].strip())
                pr = compile_prompt(GenerationRequest(request_id=qid, task="legal_answer", packet=pk, reading_level=TRAINING_READING_LEVEL))
                q = dict(qid=qid, question=reply[key].strip(), jurisdiction=s["place"], form="scenario", lang=lang,
                         seed_qid=s.get("seed_qid"), seed_request=rid, law=s["law"],
                         seed_provision=(s.get("need_units") or [None])[0] or seed_sections.get(s.get("seed_qid")),
                         family=fam, profile="gpu" if a.gpu else "cpu", as_of=as_of.isoformat())
                qf.write(json.dumps(q, ensure_ascii=False) + "\n")
                pf.write(json.dumps(dict(qid=qid, request_id=qid, question=q["question"], messages=list(pr.messages),
                                         json_schema=inline_refs(pr.json_schema), prompt_sha256=pr.sha256,
                                         policy=pr.policy_version, packet=to_record(pk)), ensure_ascii=False) + "\n")
            stats["kept"] += 1
            qf.flush()
            pf.flush()
    print(json.dumps(stats))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
