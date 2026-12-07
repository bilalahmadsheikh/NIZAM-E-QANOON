"""rewrite_export.py OUT [--n 600] : seeds for the coverage set (D-230; PRODUCTION-READINESS-PLAN §5.2).

The built training questions (finetune/v1) are all templates in English ("What does the law say about X?"). Users
describe situations, and many write Urdu or Roman Urdu. This takes N built packets whose seed section is in the packet,
and asks the writer (on Kaggle, through gen_smoke_kernel.py, structured output) for:
  - situation_en: the question a person in Pakistan would ask about their own situation, which the seed section answers;
  - urdu: the same question in Urdu script;
  - roman_urdu: the same question in Roman Urdu, as people type it.
No citation, year or quotation in any of them (T0's rules are checked again on import, tools/finetune/rewrite_import.py).

Sampling: at most one seed per law; held-out laws never; the pilot's prompts skipped (they are already examples);
places filled to a floor first (GB, ICT, AJK are small), then round-robin over places and forms. Only statute text and
template questions leave the laptop; the reply is three questions.
OUT/prompts.json and OUT/config.json are a private Kaggle dataset for gen_smoke_kernel.py; OUT/seeds.jsonl stays here.
"""
from __future__ import annotations

import argparse
import collections
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from nizam.generation.prompt import clean, law_name  # noqa: E402
from tools.finetune.trim_examples import held_out  # noqa: E402

DATA = Path("/mnt/e/nizam-data")
PLACE = {"fed": "Pakistan (federal law)", "punjab": "Punjab", "sindh": "Sindh", "kp": "Khyber Pakhtunkhwa",
         "balochistan": "Balochistan", "ict": "Islamabad Capital Territory", "ajk": "Azad Jammu and Kashmir",
         "gb": "Gilgit-Baltistan"}
FLOOR = {"gb": 40, "ict": 60, "ajk": 60}
SYSTEM = """You write test questions for a Pakistani legal information service. You are given one provision of law.
Write the question a real person in Pakistan would ask about their OWN situation, which this provision answers.

Rules:
- Describe the person's facts in one to three plain sentences, then ask what the law says. First person ("I", "my
  brother", "our shop"). Ordinary words, the way people talk, not the provision's words.
- Never name a section, article, clause or number of the law; never write a law's year; never quote the provision.
  You may name the law in ordinary words if a person would ("the labour law", "the land revenue law"), or not at all.
- Ask for information, not for a strategy ("What does the law say about ...", "Can they ...", "Is it allowed ...").
- Make the situation one this provision really decides. If it is about an office or a procedure, the person is the
  one dealing with it (an applicant, an employee, a member, a shopkeeper).
- Then write the SAME question in Urdu script (urdu), and in Roman Urdu as Pakistanis type it on a phone, Latin
  letters, informal spelling (roman_urdu). Same facts, same question; natural, not word for word.
Return only the JSON object."""
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["situation_en", "urdu", "roman_urdu"],
          "properties": {"situation_en": {"type": "string", "maxLength": 600},
                         "urdu": {"type": "string", "maxLength": 600},
                         "roman_urdu": {"type": "string", "maxLength": 600}}}


def seed_item(row: dict, seed: str) -> dict | None:
    return next((i for i in row["packet"]["items"] if i["key"] == seed), None)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--n", type=int, default=600)
    ap.add_argument("--seed", type=int, default=20261201)
    ap.add_argument("--exclude", nargs="*", default=[], help="seeds.jsonl of earlier rounds: their seeds and laws are "
                    "not taken again (D-308: a second situation round)")
    ap.add_argument("--law-cap", type=int, default=1, help="seeds a law outside the small places (FLOOR) may give")
    ap.add_argument("--prefix", default="rw", help="request id prefix, distinct per round")
    a = ap.parse_args()
    v1 = DATA / "finetune/v1"
    qs = {json.loads(x)["qid"]: json.loads(x) for x in open(v1 / "questions.jsonl", encoding="utf-8")}
    pilot = {json.loads(x)["qid"] for x in open(DATA / "finetune/pilot3/prompts.jsonl", encoding="utf-8")}
    done_q, done_law = set(), collections.Counter()
    for f in a.exclude:                                     # an earlier round's seeds: never the same seed twice
        for x in open(f, encoding="utf-8"):
            d = json.loads(x)
            done_q.add(d["seed_qid"])
            done_law[d["law"]] += 1
    cands = collections.defaultdict(list)
    for x in open(v1 / "prompts.jsonl", encoding="utf-8"):
        r = json.loads(x)
        q = qs[r["qid"]]
        if r["qid"] in pilot or r["qid"] in done_q:
            continue
        it = seed_item(r, q["seed_provision"])
        if it is None:
            continue
        f = dict(it.get("facts") or [])
        law = f.get("instrument_id")
        if not law or held_out(law):
            continue
        cands[q["jurisdiction"]].append(dict(qid=r["qid"], place=q["jurisdiction"], form=q["form"], law=law,
                                             title=f.get("title"), heading=it.get("heading"), label=it["label"],
                                             text=it["text"]))
    rng = random.Random(a.seed)
    for v in cands.values():
        rng.shuffle(v)
    picked, laws, used = [], collections.Counter(), set()

    def take(place: str, k: int):
        cap = 4 if place in FLOOR else a.law_cap   # the small places have few laws: up to 4 seeds a law
        for c in cands[place]:
            if k <= 0 or len(picked) >= a.n:
                return
            if c["qid"] in used or laws[c["law"]] + done_law[c["law"]] >= cap:   # across every round
                continue
            laws[c["law"]] += 1
            used.add(c["qid"])
            picked.append(c)
            k -= 1

    for place, k in FLOOR.items():
        take(place, k)
    while len(picked) < a.n:
        before = len(picked)
        for place in sorted(cands, key=lambda p: -len(cands[p])):
            take(place, 1)
        if len(picked) == before:
            break
    rows = []
    for i, c in enumerate(picked):
        name = law_name(c["title"] or "") or "this law"
        user = (f"Place: {PLACE.get(c['place'], c['place'])}\nLaw: {name}\nHeading: {clean(c['heading'] or '')}\n"
                f"Provision:\n{clean(c['text'])[:1800]}")
        rows.append(dict(request_id=f"{a.prefix}-{i:04d}", seed_qid=c["qid"], messages=[
            {"role": "system", "content": SYSTEM}, {"role": "user", "content": user}], json_schema=SCHEMA))
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "prompts.json").write_text(json.dumps(
        [{k: r[k] for k in ("request_id", "messages", "json_schema")} for r in rows], ensure_ascii=False),
        encoding="utf-8")
    (a.out / "config.json").write_text(json.dumps(dict(k=1, temperature=0.7, time_budget_s=39000)))
    with open(a.out / "seeds.jsonl", "w", encoding="utf-8") as f:
        for r, c in zip(rows, picked):
            f.write(json.dumps(dict(request_id=r["request_id"], seed_qid=c["qid"], place=c["place"], form=c["form"],
                                    law=c["law"]), ensure_ascii=False) + "\n")
    print(json.dumps(dict(seeds=len(rows), by_place=collections.Counter(c["place"] for c in picked),
                          by_form=collections.Counter(c["form"] for c in picked))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
