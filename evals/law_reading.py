"""D-471: what searching a declined English question once more, in a statute's words, changes on the live models.

Three sets: the questions the app's own starting points offer (no gold: read by hand), golden dev's English questions (gold
known) and golden dev's unanswerable questions in English, which the gate must still refuse. Each text is searched and gated
alone; the reading is made, and searched, only for a question the gate declined for want of evidence, as serving would.

    (with the API's environment) python evals/law_reading.py run OUT.json offered|unanswerable|nothing|answerable     resumes
                                 python evals/law_reading.py report OUT.json
"""
from __future__ import annotations

import json
import re
import sys
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "evals")]

from gate_features import all_cases, propositions  # noqa: E402

from nizam.generation.reading import law_reading  # noqa: E402
from nizam.retrieval import gate as G  # noqa: E402
from nizam.retrieval.query import parse  # noqa: E402
from nizam.storage.lexical import Filters  # noqa: E402
from nizam.storage.unit_citation import unit_citations  # noqa: E402


def offered() -> list[dict]:
    t = (ROOT / "apps/mobile/lib/domain/starting_points.dart").read_text(encoding="utf-8")
    out = []
    for m in re.finditer(r"questions:\s*\[(.*?)\]", t, re.S):
        out += [dict(id=f"offered:{q}", q=q, gold=None, expected="answer", juris=None, as_of=date.today().isoformat())
                for q in (x.replace("\\'", "'") for x in re.findall(r"'((?:[^'\\]|\\.)*)'", m.group(1)))]
    return list({r["id"]: r for r in out}.values())


# No statute answers these, and nothing in their words says so to the vetoes that run before the search: golden dev's
# unanswerable questions are nearly all stopped there (27 of 29), so they hardly test the reading at all.
NOTHING = ["What is the best way to study for the bar exam?", "Which lawyer in Lahore is good for divorce cases?",
           "How much does a lawyer charge for a bail application?", "My brother does not talk to me since our father died. How can we make up?",
           "How long does a murder trial usually take?", "What should I wear to court?", "How do I write a CV for a law firm?",
           "Does the judge in my case take bribes?", "How do I treat an acid burn at home?", "Which bank gives the cheapest car loan?",
           "Can a surrogate mother keep the baby?", "Who owns a picture made by a computer program?",
           "Can I make a search engine forget me?", "Is a taxi with no driver allowed on the roads?", "What does it mean to dream of a snake in court?",
           "How do I repair a leaking roof in a rented house?", "My landlord's dog barks all night. How do I train it?",
           "What did my lawyer file yesterday?", "How do I calm my mother before her hearing?", "Why are court cases so slow?"]


def nothing() -> list[dict]:
    return [dict(id=f"nothing:{q}", q=q, gold=None, expected="abstain", juris=None, as_of=date.today().isoformat()) for q in NOTHING]


def golden(abstain: bool) -> list[dict]:
    out = []
    for d in all_cases("dev"):
        if (d["expectedOutcome"] == "abstain") != abstain or d["stratum"] == "urdu":
            continue
        j = d["scope"]["jurisdiction"]
        out.append(dict(id=d["caseId"], q=d["question"]["text"], gold=d, expected=d["expectedOutcome"], as_of=d["scope"]["asOf"],
                        juris=("fed",) if j in ("fed", "foreign") else (j, "fed")))
    return out


def one(cur, text: str, c: dict) -> dict:
    f = Filters(as_of=date.fromisoformat(c["as_of"]), **({"jurisdictions": tuple(c["juris"])} if c["juris"] else {}))
    t0 = time.perf_counter()
    r = G.retrieve(parse(text), f, assemble=False, territory_check=bool(c["juris"]))      # D-337: no area chosen
    g, ok = r.gate or {}, isinstance(r, G.GroundingContext)
    units = [i.unit_id for i in (r.items if ok else r.nearest or ())][:G.BUNDLE]
    cur.execute("SELECT id::text, path::text FROM provision WHERE id = ANY(%s::uuid[])", (units,))
    paths, cites = dict(cur.fetchall()), unit_citations(cur, units)
    row = dict(text=text, passed=ok, p=g.get("p"), stage=g.get("stage"), code=getattr(r, "code", None),
               top=[cites.get(u) for u in units][:4], s=round(time.perf_counter() - t0, 1))
    if c["gold"]:
        need = {u["provisionId"]: u["path"] for u in c["gold"]["retrievalGold"].get("necessaryUnits") or []}
        hit = {u for u, p in need.items() if any(x == p or x.startswith(p + ".") for x in paths.values())}
        props = propositions(c["gold"])
        row["right"] = bool(props) and all(any(u in hit for u in p) for p in props)
    return row


def run(path: Path, which: str, most: int | None = None) -> None:
    from nizam.api.answers import writer
    from nizam.storage.db import connect
    w = writer(base=True)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    cases = offered() if which == "offered" else nothing() if which == "nothing" else golden(which == "unanswerable")
    with connect() as conn, conn.cursor() as cur:
        for c in cases[:most]:
            row = out.setdefault(c["id"], dict(set=which, q=c["q"], expected=c["expected"]))
            if "asked" not in row:
                row["asked"] = one(cur, c["q"], c)
            if row["asked"]["code"] == "INSUFFICIENT_EVIDENCE" and "law" not in row:
                r = law_reading(c["q"], w)
                row["reading"] = dict(text=r.text, why=r.reason, ms=r.ms, reply=r.completion.text if r.completion else None)
                row["law"] = one(cur, r.text, c) if r.text else None
                a, b = row["asked"], row["law"] or {}
                print(f"{c['id'][:60]} | {a['p']} -> {b.get('p')} {'PASS' if b.get('passed') else '-'} {b.get('right', '')} | "
                      f"{r.text or 'NONE ' + str(r.reason)} | {b.get('top')}", flush=True)
            path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


def report(path: Path) -> None:
    out = json.loads(path.read_text(encoding="utf-8"))
    for which in ("offered", "answerable", "unanswerable", "nothing"):
        rows = [r for r in out.values() if r["set"] == which and "asked" in r]
        a = sum(r["asked"]["passed"] for r in rows)
        b = sum(r["asked"]["passed"] or bool((r.get("law") or {}).get("passed")) for r in rows)
        line = f"{which}: n={len(rows)}  passed {a} -> {b}"
        if which == "answerable":
            line += f"   passed and right {sum(bool(r['asked']['passed'] and r['asked'].get('right')) for r in rows)} -> " \
                    f"{sum(any(x.get('passed') and x.get('right') for x in (r['asked'], r.get('law') or {})) for r in rows)}"
        print(line)


if __name__ == "__main__":
    run(Path(sys.argv[2]), sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else None) if sys.argv[1] == "run" else report(Path(sys.argv[2]))
