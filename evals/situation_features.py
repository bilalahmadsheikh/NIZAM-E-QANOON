"""situation_features.py OUT [--bundle DIR] : the situation gate's local features for OUT/pairs.jsonl (D-277).

All in the GPU profile's spaces (the main serving choice): the question's 8B vector (replayed from the corpus run's
Kaggle encoding, --bundle) against
  dense_para      the matched paragraph's best chunk (4096 - Hamming distance, over 4096 sign bits)
  dense_facts     the judgment's first three body paragraphs' best chunk (its facts)
  dense_best      the judgment's best chunk anywhere
  dense_top3      the mean of its three best chunks
and the law the answer rests on:
  cites_law       1 if the judgment cites a unit (or a node inside one) among the question's first 10 units in the
                  statutes' 8B space (dense_only: the GPU profile's dense slate), else 0
  cites_law_n     how many of those 10 units it cites
plus what the pair already records: rank, the search's fused score, binding, supreme_court, script.
The Qwen3-Reranker-8B scores are joined later from Kaggle (rerank/), the labels from the writer's reading (judge/).
-> OUT/features.jsonl, one row per pid.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "evals"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--bundle", type=Path, default=Path("/mnt/e/nizam-data/finetune/q8bundle-lawdev"))
    a = ap.parse_args()
    from precomputed_encoder import PrecomputedEncoder
    from nizam.retrieval.candidates import dense_only
    from nizam.storage.db import connect
    from nizam.storage.lexical import Filters
    enc = PrecomputedEncoder.from_bundle(a.bundle, vectors="q.npy", questions="questions.json")
    rows = [json.loads(x) for x in open(a.out / "pairs.jsonl", encoding="utf-8")]
    by_case: dict = {}
    for r in rows:
        by_case.setdefault(r["case"], []).append(r)
    n = 0
    with open(a.out / "features.jsonl", "w", encoding="utf-8") as f, connect() as conn:
        for case, rs in by_case.items():
            r0 = rs[0]
            q = r0["question"]
            bits = enc.bits(q, 4096)
            terr = r0["territory"]
            juris = ("fed",) if terr in (None, "ict", "fed") else (terr, "fed")
            flt = Filters(as_of=date.fromisoformat(r0["as_of"]), territory=terr if terr not in (None, "fed") else None,
                          jurisdictions=juris)
            units = [h.unit_id for h in dense_only(q, flt, k=10, encoder=enc).candidates][:10]
            for r in rs:
                d = conn.execute("""
                    WITH ch AS (
                      SELECT c.paragraph_id, 4096 - (e.bits <~> %(b)s::bit(4096)) AS sim
                        FROM judgment_chunk c JOIN judgment_chunk_embedding_gpu e ON e.chunk_id = c.id
                       WHERE c.judgment_id = %(j)s::uuid),
                         facts AS (
                      SELECT id FROM (SELECT p.id, row_number() OVER (ORDER BY p.ordinal) AS n
                                        FROM v_release_judgment_paragraph p
                                       WHERE p.judgment_id = %(j)s::uuid AND p.kind = 'body') x WHERE n <= 3)
                    SELECT (SELECT max(sim) FROM ch WHERE paragraph_id = %(p)s::uuid) AS dense_para,
                           (SELECT max(sim) FROM ch WHERE paragraph_id IN (SELECT id FROM facts)) AS dense_facts,
                           (SELECT max(sim) FROM ch) AS dense_best,
                           (SELECT avg(sim) FROM (SELECT sim FROM ch ORDER BY sim DESC LIMIT 3) t) AS dense_top3""",
                                 dict(b=bits, j=r["judgment_id"], p=r["paragraph_id"])).fetchone()
                d = dict(zip(("dense_para", "dense_facts", "dense_best", "dense_top3"), d))
                cited = r.get("cited_provision_ids") or []
                hit = conn.execute("""
                    SELECT count(DISTINCT u.id) AS n FROM provision u JOIN provision p
                      ON p.instrument_id = u.instrument_id AND p.path <@ u.path
                     WHERE u.id = ANY(%s::uuid[]) AND p.id = ANY(%s::uuid[])""", (units, cited)).fetchone()[0] \
                    if units and cited else 0
                f.write(json.dumps(dict(pid=r["pid"], case=case, rank=r["rank"], score=r["score"],
                                        binding=1 if r["authority"] == "binding" else 0,
                                        supreme_court=1 if r["supreme_court"] else 0, script=r.get("script"),
                                        stratum=r.get("stratum"),
                                        dense_para=d["dense_para"], dense_facts=d["dense_facts"],
                                        dense_best=d["dense_best"],
                                        dense_top3=float(d["dense_top3"]) if d["dense_top3"] is not None else None,
                                        cites_law=1 if hit else 0, cites_law_n=hit, law_units=len(units))) + "\n")
                n += 1
            print(case, len(rs), flush=True)
    print(json.dumps(dict(pairs=n, cases=len(by_case))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
