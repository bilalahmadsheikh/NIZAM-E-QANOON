"""D-458: what searching an English reading beside an Urdu or Roman Urdu question changes, on the live models.

Cases: golden dev's Urdu and Roman Urdu questions (gold known), and golden dev's unanswerable questions put into Roman Urdu by
the writer (the gate must still refuse them). Each text is searched and gated alone, as serving does; the result is the union.

    (with the API's environment) uv run --no-sync python evals/english_reading.py readings OUT.json
                                 uv run --no-sync python evals/english_reading.py search OUT.json     resumes; one search at a time
                                 uv run --no-sync python evals/english_reading.py report OUT.json
"""
from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "evals")]

from gate_features import all_cases, propositions  # noqa: E402

from nizam.generation.contracts import ProviderRequest  # noqa: E402
from nizam.generation.reading import english_reading  # noqa: E402
from nizam.retrieval import gate as G  # noqa: E402
from nizam.retrieval.query import parse, search_parts  # noqa: E402
from nizam.storage.lexical import Filters  # noqa: E402

TO_ROMAN = ("Write this question in Roman Urdu, as a Pakistani would type it on a phone. Same question, nothing added. Reply with JSON "
            'only: {"roman": "..."}')
S = {"type": "object", "additionalProperties": False, "required": ["roman"], "properties": {"roman": {"type": "string", "maxLength": 800}}}


def readings(path: Path) -> None:
    from nizam.api.answers import writer
    w = writer(base=True)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    todo = [d for d in all_cases("dev") if (d["stratum"] == "urdu" or d["expectedOutcome"] == "abstain") and d["caseId"] not in out]

    def one(d):
        q = d["question"]["text"]
        if d["stratum"] != "urdu":
            r = w.complete(ProviderRequest(messages=(dict(role="system", content=TO_ROMAN), dict(role="user", content=q)), json_schema=S,
                                           schema_version="eval/1", max_tokens=400))
            q = json.loads(r.text)["roman"]
        e = english_reading(q, w)
        return d["caseId"], dict(asked=q, original=d["question"]["text"], expected=d["expectedOutcome"], english=e.text, why=e.reason,
                                 reply=e.completion.text if e.completion else None, ms=e.ms)
    with ThreadPoolExecutor(3) as ex:
        for cid, row in ex.map(one, todo):
            out[cid] = row
            print(cid, row["ms"], "|", row["asked"], "->", row["english"] or f"REFUSED {row['why']}: {row['reply']}", flush=True)
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


def search(path: Path) -> None:
    from nizam.storage.db import connect
    out = json.loads(path.read_text(encoding="utf-8"))
    gold = {d["caseId"]: d for d in all_cases("dev")}
    with connect() as conn, conn.cursor() as cur:
        for cid, row in out.items():
            d = gold[cid]
            j = d["scope"]["jurisdiction"]
            f = Filters(as_of=date.fromisoformat(d["scope"]["asOf"]), jurisdictions=("fed",) if j in ("fed", "foreign") else (j, "fed"))
            texts = {"asked": [row["asked"]], "english": (search_parts(row["english"]) or [row["english"]]) if row["english"] else []}
            for arm, ts in texts.items():
                if arm in row.get("runs", {}):
                    continue
                got = []
                for t in ts:
                    t0 = time.perf_counter()
                    r = G.retrieve(parse(t), f, assemble=False)
                    g = r.gate or {}
                    ok = isinstance(r, G.GroundingContext)
                    units = [i.unit_id for i in (r.items if ok else r.nearest or ())][:G.BUNDLE]
                    cur.execute("SELECT id::text, path::text FROM provision WHERE id = ANY(%s::uuid[])", (units,))
                    paths = list(dict(cur.fetchall()).values())
                    need = {u["provisionId"]: u["path"] for u in d["retrievalGold"].get("necessaryUnits") or []}
                    hit = {u for u, p in need.items() if any(x == p or x.startswith(p + ".") for x in paths)}
                    props = propositions(d)
                    got.append(dict(text=t, passed=ok, p=g.get("p"), stage=g.get("stage"), code=getattr(r, "code", None),
                                    right=bool(props) and all(any(u in hit for u in p) for p in props), hit=sorted(hit),
                                    s=round(time.perf_counter() - t0, 1)))
                row.setdefault("runs", {})[arm] = got
                print(cid, d["expectedOutcome"], arm, [(x["passed"], x["p"], x["right"], x["code"], x["s"]) for x in got], flush=True)
                path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


def report(path: Path) -> None:
    out = json.loads(path.read_text(encoding="utf-8"))
    for name, keep in (("Roman Urdu", lambda r: r["expected"] != "abstain" and r["asked"].isascii()),
                       ("Urdu script", lambda r: r["expected"] != "abstain" and not r["asked"].isascii()),
                       ("unanswerable, in Roman Urdu", lambda r: r["expected"] == "abstain")):
        rows = [r for r in out.values() if keep(r) and "asked" in r.get("runs", {})]
        arm = lambda r, a, k: any(x["passed"] and (k is None or x[k]) for x in r["runs"].get(a, []))       # noqa: E731
        both = lambda r, k: arm(r, "asked", k) or arm(r, "english", k)                                     # noqa: E731
        print(f"{name}: n={len(rows)}  passed {sum(arm(r, 'asked', None) for r in rows)} -> {sum(both(r, None) for r in rows)}"
              f"   passed and right {sum(arm(r, 'asked', 'right') for r in rows)} -> {sum(both(r, 'right') for r in rows)}"
              f"   english alone {sum(arm(r, 'english', None) for r in rows)} / {sum(arm(r, 'english', 'right') for r in rows)}")
        # an English reading the scope rules veto declines the whole question (nizam/api/answers.py)
        veto = lambda r: any((x["stage"] or "").startswith("veto") for x in r["runs"].get("english", []))  # noqa: E731
        print(f"    as served, the English vetoes applied: passed {sum(both(r, None) and not veto(r) for r in rows)}"
              f"   vetoed {sum(map(veto, rows))}")
        for r in rows:
            if both(r, None) != arm(r, "asked", None) or both(r, "right") != arm(r, "asked", "right"):
                print("   ", r["asked"][:80], "|", r["english"], [(x["p"], x["passed"], x["right"]) for a in ("asked", "english") for x in r["runs"].get(a, [])])


if __name__ == "__main__":
    {"readings": readings, "search": search, "report": report}[sys.argv[1]](Path(sys.argv[2]))
