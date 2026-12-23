"""Find released laws held twice: the same law landed from two uploads, both released (D-417, 24 Dec 2026).

The end-to-end check of 23 Dec (docs/E2E-CHECK-2026-12-23.md, finding 7) found the AJK Rented Premises Buildings
(Inspection and Security) Act, 2016 released twice (documents 10037 and 10083, portal uploads of May 2023 and March
2024): the library listed it twice and search could show both. 334 titles are held more than once in one place,
607 laws of them in AJK, where the portal re-uploaded much of its statute book. Most are distinct laws that share a
title (several amendment Ordinances of one year); some are the same text twice.

Two released laws are recorded as copies only when ALL of these hold:
  * the same place, kind and year, and the same title (record_statutory_repeals.title_key);
  * the same provision tree: every unit's relative path in one is in the other, and no more;
  * every unit's heading and current text the same, word for word, except FURNITURE inserted or deleted on one
    side: a bare page number (one to three digits standing alone, not after a reference word nor before a unit of
    time, money or measure), a signature mark ("Sd/-") or a punctuation mark (. , ; : or a dash); or words that differ
    only by a space ("this Act" / "thisAct"). A replaced word, a changed number, or any other inserted or deleted word
    makes them different laws (or different texts) and they are left alone;
  * neither is a consolidated twin of the other (0075 links those);
  * nothing points at the copy: no judgment's statute reference, no law alias, no answer's evidence (INV-3), no golden
    case. The copy is the text that does not stay released; the canonical is the one with less furniture (the cleaner
    text), then the one a golden case or record already cites, then the lower document id.

It REPORTS only. Linking a released copy takes it out of the release views, and migration 0062's trigger refuses that
for any released observation by design ("this route never withdraws a released tree"), with an owner decision-review
card per pair. So the pairs go to the owner (--out writes them as JSON); recording them is that decision's work.

    python tools/find_released_copies.py              # report the groups, the pairs and why
    python tools/find_released_copies.py --out FILE   # and write the pairs for the owner's decision
"""
from __future__ import annotations

import argparse
import collections
import difflib
import glob
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from record_statutory_repeals import title_key  # noqa: E402

# (punctuation: "Power to make rules.-" against "rules-" in the two AJK Rented Premises texts; a lost mark changes
# no word and no number: "1.5" against "15" is a replaced token, never a deleted one)
FURNITURE = re.compile(r"^(?:\d{1,3}|sd/-?|[.,;:\-\u2013\u2014])$", re.I)
# a bare number is a page number only when it is not a reference or an amount: nothing that numbers a unit stands
# before it, and no unit of time, money or measure after it (a number an OCR pass dropped is a real difference)
REF_BEFORE = frozenset("""section sections s ss article articles art clause clauses sub rule rules schedule part
chapter paragraph para item items no number regulation regulations order form rs rupees of under""".split())
# after a joining word a number continues a list or range only when a number or reference word stands before it
# ("sections 5 and 6", "1 to 10"); "hotel or 143 hostel" is a page number set mid-sentence
JOIN = frozenset({"and", "or", "to"})
UNIT_AFTER = frozenset("""day days month months year years rupee rupees rs percent per hours hour minutes acres
kanal kanals marla marlas feet metres meters kilometres kilograms grams""".split())
_TOKEN = re.compile(r"\w+(?:/-?)?|[^\w\s]")


def tokens(text: str | None) -> list[str]:
    """words and single punctuation marks; footnote-marker brackets and case kept (they are text)"""
    return _TOKEN.findall(text or "")


def furniture_only(a: list[str], b: list[str]) -> tuple[bool, int, int]:
    """(same but for furniture, furniture tokens only in a, only in b). A replace, or any other inserted or deleted
    token, is a difference."""
    if a == b:
        return True, 0, 0
    fa = fb = 0
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        if op == "replace" and "".join(a[i1:i2]) == "".join(b[j1:j2]):
            # only the spaces differ ("this Act" / "thisAct", words run together by extraction): the run-together
            # text is the worse one
            if i2 - i1 < j2 - j1:
                fa += 1
            else:
                fb += 1
            continue
        if op != "delete" and op != "insert":
            return False, fa, fb
        seq, k1, k2 = (a, i1, i2) if op == "delete" else (b, j1, j2)
        run = seq[k1:k2]
        if not all(FURNITURE.match(t) for t in run):
            return False, fa, fb
        before = seq[k1 - 1].lower() if k1 > 0 else ""
        after = seq[k2].lower() if k2 < len(seq) else ""
        before2 = seq[k1 - 2].lower() if k1 > 1 else ""
        joined = before in JOIN and (before2.isdigit() or before2 in REF_BEFORE or before2 == ")")
        if any(t.isdigit() for t in run) and (before in REF_BEFORE or after in UNIT_AFTER or before == "(" or joined):
            return False, fa, fb
        if op == "delete":
            fa += len(run)
        else:
            fb += len(run)
    return True, fa, fb


def compare(tree_a: dict, tree_b: dict) -> tuple[bool, str, int, int]:
    """tree: relative path -> (heading, text). (copies?, why, furniture in a, furniture in b)"""
    if set(tree_a) != set(tree_b):
        only = sorted(set(tree_a) ^ set(tree_b))
        return False, f"different trees ({len(only)} units in one only, e.g. {only[0]})", 0, 0
    fa = fb = 0
    for rel in sorted(tree_a):
        for part, (x, y) in (("heading", (tree_a[rel][0], tree_b[rel][0])), ("text", (tree_a[rel][1], tree_b[rel][1]))):
            ok, da, db = furniture_only(tokens(x), tokens(y))
            if not ok:
                return False, f"{rel} {part} differs", fa, fb
            fa, fb = fa + da, fb + db
    return True, "same tree and text but for furniture", fa, fb


def plan(groups: dict, trees: dict, pinned: set, twins: frozenset, golden: set) -> tuple[list[dict], collections.Counter]:
    """groups: key -> [(instrument id, document id)]; trees: instrument id -> tree; pinned: instrument ids something
    points at (judgments, aliases, answers); golden: instrument ids a golden case cites.
    Returns the copy rows {copy, canonical, ...} and the reasons pairs were left alone."""
    stats, rows = collections.Counter(), []
    for key, members in sorted(groups.items()):
        members = sorted(members, key=lambda m: m[1])
        seen = set()
        for i, (ia, da) in enumerate(members):
            for ib, db in members[i + 1:]:
                if ia in seen or ib in seen:
                    continue
                if frozenset((ia, ib)) in twins:
                    stats["left: consolidated twins"] += 1; continue
                same, why, fa, fb = compare(trees[ia], trees[ib])
                if not same:
                    stats["left: different trees" if why.startswith("different") else "left: a unit differs"] += 1
                    continue
                # the canonical: less furniture, then the one golden or a record cites, then the lower document id
                cand = sorted([(fa, ia not in golden, ia not in pinned, da, ia), (fb, ib not in golden, ib not in pinned, db, ib)])
                keep, drop = cand[0][-1], cand[1][-1]
                if drop in pinned or drop in golden:
                    stats["left: both texts are cited"] += 1; continue
                seen.add(drop)
                stats["copy"] += 1
                rows.append(dict(key=key, canonical=keep, copy=drop,
                                 canonical_document=da if keep == ia else db, copy_document=db if keep == ia else da,
                                 furniture={str(da): fa, str(db): fb}, units=len(trees[ia]), why=why))
    return rows, stats


def golden_instruments() -> set:
    root = Path(__file__).resolve().parents[1] / "evals" / "golden"
    found = set()
    for f in glob.glob(str(root / "*.jsonl")):
        for line in open(f, encoding="utf-8"):
            found.update(re.findall(r'"instrumentId":\s*"([0-9a-f-]{36})"', line))
    return found


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", help="write the pairs as JSON for the owner's decision")
    ap.add_argument("--show", type=int, default=40, help="pairs to print")
    a = ap.parse_args()
    from nizam.storage.db import connect
    with connect() as conn, conn.cursor() as cur:
        cur.execute("SET statement_timeout = 0")
        cur.execute("""SELECT i.id::text, i.document_id, i.jurisdiction::text, i.kind::text, i.year,
                              coalesce(i.display_title, i.short_title), i.source_observation_id
                         FROM v_release_instrument r JOIN instrument i ON i.id = r.id""")
        groups, obs, title = collections.defaultdict(list), {}, {}
        for iid, doc, jur, kind, year, t, ob in cur.fetchall():
            groups[(jur, kind, year, title_key(t))].append((iid, doc))
            obs[iid], title[iid] = ob, t
        groups = {k: v for k, v in groups.items() if len(v) > 1}
        ids = [i for v in groups.values() for i, _d in v]
        cur.execute("""SELECT p.instrument_id::text, subpath(p.path, 3)::text, p.heading, v.text_en
                         FROM provision p JOIN provision_version v ON v.provision_id = p.id AND upper_inf(v.validity)
                        WHERE p.is_active AND p.instrument_id = ANY(%s::uuid[]) AND nlevel(p.path) > 3""", (ids,))
        trees = collections.defaultdict(dict)
        for iid, rel, head, text in cur.fetchall():
            trees[iid][rel] = (head, text)
        cur.execute("""SELECT DISTINCT dst_instrument_id::text FROM judgment_statute_reference
                        WHERE dst_instrument_id = ANY(%s::uuid[])
                       UNION SELECT i.id::text FROM law_alias l JOIN instrument i ON i.document_id = l.document_id
                        WHERE i.id = ANY(%s::uuid[]) AND l.withdrawn_at IS NULL
                       UNION SELECT p.instrument_id::text FROM answer_claim_evidence e JOIN provision p ON p.id = e.node_id
                        WHERE p.instrument_id = ANY(%s::uuid[])""", (ids, ids, ids))
        pinned = {r[0] for r in cur.fetchall()}
        cur.execute("SELECT as_made_instrument_id::text, consolidated_instrument_id::text FROM v_consolidated_twin_current")
        twins = frozenset(frozenset(r) for r in cur.fetchall())
        rows, stats = plan(groups, trees, pinned, twins, golden_instruments())
        print(json.dumps(dict(groups=len(groups), laws=len(ids), **dict(stats.most_common())), indent=1))
        for r in rows[:a.show]:
            print(f"  [{r['key'][0]}] doc {r['copy_document']} -> {r['canonical_document']}  {title[r['copy']][:70]!r}"
                  f"  ({r['units']} units; furniture {r['furniture']})")
        report = [dict(r, copy_title=title[r['copy']], canonical_title=title[r['canonical']],
                       key=list(r['key'])) for r in rows]
        if a.out:
            Path(a.out).write_text(json.dumps(dict(stats=dict(stats), pairs=report), indent=1, ensure_ascii=False),
                                   encoding='utf-8')
        print(f"{len(rows)} released copies found; nothing written to the database (see the module's note)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
