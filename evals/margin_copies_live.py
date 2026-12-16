"""D-388: the margin over copies on the live GPU path, for the questions D-386 left open: "punishment for murder" with
the lay row "murder -> qatl amd" off and on, in the golden case's federal scope and with no area (the app's default),
and the blood-money row. Each search is gated twice from the same reranked result: margin as before (no titles) and
over copies (the served rule). The calibration and tau are the served ones (INV-2).

    (GPU env as .scratch/par388.sh) python evals/margin_copies_live.py OUT.json
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from nizam.retrieval import aliases as A  # noqa: E402
from nizam.retrieval import gate as G  # noqa: E402
from nizam.storage.lexical import Filters  # noqa: E402

DAY = date(2026, 11, 16)
ROWS = {"murder": {("murder",): "qatl amd", ("murders",): "qatl amd", ("murdered",): "qatl amd"},
        "blood money": {("blood", "money"): "diyat"}}
QUESTIONS = [("murder", "What is the punishment for murder in Pakistan?"),
             ("blood money", "Do I have to pay blood money for killing someone by mistake?")]
SCOPES = {"federal": (Filters(as_of=DAY, jurisdictions=("fed",)), True),
          "no area": (Filters(as_of=DAY), False)}

cal = G.calibration()
seen = []
orig = G.gate


def capture(r, *a, **k):
    seen.append(r)
    return orig(r, *a, **k)


G.gate = capture
base = dict(A._LAY)
out = []
for row, q in QUESTIONS:
    for on in (False, True):
        A._LAY.clear()
        A._LAY.update(base)
        if on:
            A._LAY.update(ROWS[row])
        A._LAY_MAX = max(len(k) for k in A._LAY)
        for sname, (f, tc) in SCOPES.items():
            seen.clear()
            res = G.retrieve(q, f, assemble=False, territory_check=tc)
            r = seen[-1]
            mode, m = G.mode_of(r, cal)
            titles = G.bundle_titles(r)
            fo, fn = G.features(r, mode), G.features(r, mode, titles)
            po, pn = G.probability(fo, m), G.probability(fn, m)
            lead = max((c for c in r.candidates[:G.BUNDLE] if c.rerank_score is not None), key=lambda c: c.rerank_score)
            top3 = sorted((c for c in r.candidates[:G.BUNDLE] if c.rerank_score is not None),
                          key=lambda c: -c.rerank_score)[:3]
            rec = dict(row=row, row_on=on, question=q, scope=sname, mode=mode, tau=m["tau"],
                       top=fo["top"], margin_before=fo["margin"], margin_copies=fn["margin"],
                       p_before=round(po, 4), p_copies=round(pn, 4),
                       before="answered" if po >= m["tau"] else "declined",
                       copies="answered" if pn >= m["tau"] else "declined",
                       served=type(res).__name__,
                       lead=titles.get(lead.unit_id), top3=[[*titles.get(c.unit_id, ()), round(c.rerank_score, 3)]
                                                            for c in top3])
            out.append(rec)
            print(json.dumps(rec, ensure_ascii=False), flush=True)
Path(sys.argv[1]).write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
