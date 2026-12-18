"""D-394 (owner, 18 Dec 2026): measure, offline, what dropping a failing judgment claim would recover.

Today T0 refuses a whole reply when any claim fails it (docs/05 §T0), so one misquoted judgment loses the law answer
beside it (S2-U04, D-393). The rule measured here, NOT served:

  * a *judgment claim* is a claim in an `interpretation` block whose every support item is a judgment paragraph;
  * when EVERY T0 error of the reply is scoped to judgment claims (a support error "Cn: ..." or forbidden content in
    Cn), those claims are removed, and any block left empty with them; anything else (a law claim's error, a repeated
    id, a schema error) still refuses the whole reply, as today;
  * the rest goes through the production checks unchanged (tools/finetune/grading.py: T0, the database renderer, T1,
    T4), so a recovered reply is one the served path would verify.

Replies: the B1 golden-dev run (82 questions whose packets carry judgments, D-372) and every INV-3 record whose packet
holds a judgment paragraph (live batches), each distinct completion once.

    .venv/bin/python evals/judgment_drop.py [--b1 DIR] [--out FILE]
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from nizam.generation import t0  # noqa: E402
from nizam.generation.packet import from_record  # noqa: E402
from tools.finetune.grading import grade  # noqa: E402

_CLAIM_ERR = re.compile(r"^(?P<cid>[A-Za-z]+\d+): ")


def judgment_claims(d: dict, packet) -> set[str]:
    out = set()
    for b in d.get("blocks", []):
        if b.get("kind") != "interpretation":
            continue
        for c in b.get("claims", []):
            sup = c.get("support") or []
            try:
                if sup and all(packet.item(s["handle"]).kind == "judgment_paragraph" for s in sup):
                    out.add(c["claim_id"])
            except (KeyError, ValueError):
                pass
    return out


def t0_errors(d: dict, packet) -> list[tuple[str | None, str, str]]:
    """every T0 error of the reply as (claim id or None, kind, message): all forbidden-content hits, then the support
    errors (T0 itself stops at the first forbidden hit; here every one is collected to judge confinement)"""
    errs = []
    for where, text, judged in t0.texts(d, packet):
        why = t0.forbidden(text, about_a_judgment=judged)
        if why:
            errs.append((where, "FORBIDDEN_CONTENT", why))
    for e in t0.support_errors(d, packet):
        m = _CLAIM_ERR.match(e)
        errs.append((m.group("cid") if m else None, "SUPPORT_INVALID", e))
    return errs


def same_judgment(d: dict, packet, ids: set[str], jc: set[str]) -> set[str]:
    """the failing claims and every judgment claim that cites one of the judgments they cite"""
    def judgments(c):
        return {packet.item(s["handle"]).judgment_id for s in c.get("support") or []} - {None}
    claims = [c for b in d["blocks"] for c in b["claims"]]
    bad = set().union(*(judgments(c) for c in claims if c["claim_id"] in ids)) if ids else set()
    return ids | {c["claim_id"] for c in claims if c["claim_id"] in jc and judgments(c) & bad}


def drop(d: dict, ids: set[str]) -> dict:
    blocks = []
    for b in d["blocks"]:
        claims = [c for c in b["claims"] if c["claim_id"] not in ids]
        if claims:
            blocks.append(dict(b, claims=claims))
    return dict(d, blocks=blocks)


def replies(b1: Path | None):
    """(source, request_id, packet record, text, finish, task)"""
    if b1 is not None:
        prompts = {p["request_id"]: p for p in json.loads((b1 / "prompts.json").read_text(encoding="utf-8"))}
        res = json.loads((b1 / "results.json").read_text(encoding="utf-8"))
        for r in res.get("replies", []):
            p = prompts.get(r["request_id"])
            if p is not None and not r.get("error"):
                yield "b1", r["request_id"], p["packet"], r.get("text") or "", r.get("finish") or "stop", \
                    p.get("task", "legal_answer")
    from nizam.storage.db import connect
    with connect() as conn, conn.cursor() as cur:
        cur.execute("""SELECT r.id::text, r.packet, c.text, c.finish, r.task FROM generation_run r
                         JOIN provider_completion c ON c.run_id = r.id
                        WHERE r.task = 'legal_answer' AND r.packet::text LIKE '%%"judgment_paragraph"%%'
                        ORDER BY r.created_at""")
        for rid, packet, text, finish, task in cur.fetchall():
            yield "live", rid, packet, text or "", finish or "stop", task


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--b1", type=Path, default=Path("/mnt/e/nizam-data/finetune/b1run/grade-d378-d384"))
    ap.add_argument("--out", type=Path, default=ROOT / "evals/results/judgment-drop-d394-2026-12-18.json")
    ap.add_argument("--whole-judgment", action="store_true",
                    help="drop every judgment claim citing a judgment a failing claim cites, so no kept claim leans on "
                         "a dropped one ('the act', 'the person')")
    a = ap.parse_args()
    from nizam.generation.render import DatabaseReader
    reader = DatabaseReader()
    seen, rows = set(), []
    tally = collections.Counter()
    for src, rid, rec, text, finish, task in replies(a.b1 if a.b1.exists() else None):
        key = hashlib.sha256((json.dumps(rec, sort_keys=True, ensure_ascii=False) + text).encode()).hexdigest()
        if key in seen:
            continue
        seen.add(key)
        packet = from_record(rec)
        if not any(i.kind == "judgment_paragraph" for i in packet.items):
            continue
        tally[src, "replies"] += 1
        g0 = grade(packet, rid, text, finish, reader, task=task)
        row = dict(source=src, request_id=rid, before=g0.outcome, before_reason=g0.reason[:300], verified_before=g0.verified)
        if g0.verified:
            tally[src, "verified_before"] += 1
            rows.append(row)
            continue
        tally[src, "refused_before"] += 1
        try:
            d = t0.parse(text)
        except t0.T0Error:
            row.update(rule="not parsed")
            rows.append(row)
            continue
        errs = t0_errors(d, packet)
        jc = judgment_claims(d, packet)
        confined = bool(errs) and all(cid is not None and cid in jc for cid, _, _ in errs)
        row.update(errors=[f"{k}: {m}" for _, k, m in errs][:8], judgment_claims=sorted(jc), confined=confined)
        if not confined:
            row.update(rule="does not apply (an error outside judgment claims, or none at T0)")
            rows.append(row)
            continue
        ids = {cid for cid, _, _ in errs}
        if a.whole_judgment:
            ids = same_judgment(d, packet, ids, jc)
        d2 = drop(d, ids)
        tally[src, "rule_applies"] += 1
        if not d2["blocks"]:
            row.update(rule="applies; nothing left", dropped=sorted(ids))
            rows.append(row)
            continue
        g1 = grade(packet, rid, json.dumps(d2, ensure_ascii=False), finish, reader, task=task)
        tally[src, "recovered"] += int(g1.verified)
        left_j = [c["claim_id"] for b in d2["blocks"] if b["kind"] == "interpretation" for c in b["claims"]]
        row.update(rule="applies", dropped=sorted(ids), after=g1.outcome, after_reason=g1.reason[:300],
                   verified_after=g1.verified, claims_after=g1.claims, rendered_after=g1.rendered,
                   judgment_claims_left=left_j,
                   dropped_text=[c["text"] for b in d["blocks"] for c in b["claims"] if c["claim_id"] in ids],
                   draft_after=d2)
        rows.append(row)
    summary = {f"{s}:{k}": v for (s, k), v in sorted(tally.items())}
    a.out.write_text(json.dumps(dict(summary=summary, rows=rows), ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))
    for r in rows:
        if r.get("rule", "").startswith("applies"):
            print(r["source"], r["request_id"][:8], r["before"], "->", r.get("after"), r.get("dropped"),
                  "| left judgment claims:", r.get("judgment_claims_left"))
    print("->", a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
