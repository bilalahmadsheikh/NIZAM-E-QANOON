"""Which sections of a law the federation prints a province has changed for itself (D-497; migration 0164).

Khyber Pakhtunkhwa's 2020 Act rewrote section 96 of the Code of Civil Procedure for that province. The corpus holds the
federal Code and the province's Act, and a reader in Peshawar was shown the federal words with nothing said. This
records the change so that it is told beside the section, with the Act to open. It builds no text and moves nothing in serving.

Read: 'In the <law>, <year> (<citation>)[, hereinafter referred to as the said Act][, in its application to the
Province of ...], in | for | after section N ...' and, later in the same Act, 'In the said Act, in section N ...'.
Rules, all of them:
  * the amending law is a province's, an Act (an Ordinance can lapse), current, and made for that province: its title names the
    province, or the clause or its preamble says 'application to the Province of ...'. A federal Act found on a
    province's portal is not its change, nor is a West Pakistan Act (1955 to 1970), nor a Bill;
  * the amended law is one held federal text, and the province holds no copy of its own (that copy carries its own changes);
  * 'the said Act' is the nearest law named before it as the one being amended; a unit is recorded only when it is exactly one held provision;
  * words inside inverted commas are the new text, not the command, and are not read.
Dry run by default; --apply writes rows not already standing; --clauses prints each.

    python tools/record_area_amendments.py [--clauses] [--skipped] [--apply]
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]

from record_provision_repeals import LAW_NAMED, label_key, resolve_units  # noqa: E402
from record_statutory_repeals import title_key  # noqa: E402

METHOD = "nizam.area_amendment_text/1"
PLACE = {"sindh": r"Sindh?", "punjab": r"Punjab", "balochistan": r"Ba?luchistan|Balochistan",
         "kp": r"Khyber[\s-]*Pakhtunkhwa|Khyber[\s-]*Pakhtoonkhwa|North[\s-]*West\s+Frontier\s+Province|N\.?W\.?F\.?P"}
SAID = r"(?i:\bin\s+the\s+said\s+(?:Act|Ordinance|Code|Order|Regulation))"
# between the law and the unit: 'hereinafter referred to as the said Act', 'in its application to the Province of Sindh'
ASIDE = (r"(?:\s*,?\s*(?i:here\s*in\s*-?\s*after|for\s+brevity)[^.;:“\"]{0,70}?\bsaid\s+(?i:Act|Ordinance|Code|Order|Regulation)\b"
         r"|\s*,?\s*(?i:(?:in|for)\s+(?:its|is|the)\s+application\s+(?:to|in)\s+)[^.;:,“\"]{0,70})*")
LABEL = r"\d{1,4}\s*-?\s*[A-Z]{0,2}\b(?!\s*\()"
UNITS = (r"(?P<word>(?i:sections?|articles?))\s*-?\s*(?P<labels>" + LABEL + r"(?:\s*(?:,|and|&|,\s*and)\s*" + LABEL + r")*)")
SCHED = r"(?:(?i:in)\s+(?P<sched>(?i:the\s+(?:First|Second|Third)\s+Schedule|(?:the\s+)?Schedule\s*-?\s*[IVX\d]*))\s*,?\s*(?:(?i:in\s+Part)\s*-?\s*[IVX]+\s*,?\s*)?)?"
HOW = r"(?:(?P<how>(?i:in|for|after|to|before))\s+)?(?:(?i:the\s+(?:existing\s+)?))?"
COMMAND = re.compile(r"(?:" + LAW_NAMED + r"|" + SAID + r")" + ASIDE + r"\s*[,\-–—:]*\s*" + SCHED + HOW + UNITS + r"(?P<after>[^“\"]{0,160})", re.S)
NAMES = re.compile(LAW_NAMED + ASIDE, re.S)
GONE = re.compile(r"^\s*,?\s*shall\s+be\s+(?:omitted|deleted)\b(?![^.;]*\b(?:substitut|insert|following|replac))", re.I)
BILL = re.compile(r"\bBill\b", re.I)
QUOTED = re.compile(r"[“\"][^“”\"]{25,}?[”\"]|[“\"][^“”\"]{25,}$", re.S)


def unquoted(text: str) -> str:
    """the text with a long quotation (the new words themselves) taken out; short quoted words stay"""
    return QUOTED.sub("“…”", " ".join((text or "").split()))


def commands(texts: list[str]) -> list[tuple[int, dict]]:
    """Every unit an amending law changes, given its provisions' texts in printed order: (which text, {title, year, schedule,
    word, labels, effect, clause})."""
    found, said = [], None
    for i, raw in enumerate(texts):
        t = unquoted(raw)
        # a law mentioned in passing ('as defined in the Factories Act, 1934') is not the one being amended: only a naming that says
        # 'the said Act', or one that goes straight on to a unit, sets it
        marks = sorted([(m.start(), 0, m) for m in NAMES.finditer(t) if re.search(r"\bsaid\s+\w+\s*$", m.group(0))]
                       + [(m.start(), 1, m) for m in COMMAND.finditer(t)], key=lambda x: x[:2])
        for _, what, m in marks:
            if what == 0:
                said = m
                continue
            if m.group("title"):
                said = m
            law = said
            if law is None:
                continue
            labels = [label_key(x) for x in re.findall(LABEL, m.group("labels"))]
            how = (m.group("how") or "").lower()
            effect = ("removed" if not how and GONE.search(m.group("after")) else "added_after" if how in ("after", "before") else "changed")
            found.append((i, dict(title=law.group("title").strip(), year=int(law.group("year")), schedule=m.group("sched"),
                                  word=m.group("word").lower().rstrip("s"), labels=labels, effect=effect, clause=m.group(0).strip()[:600])))
    return found


def made_for(place: str, title: str, texts: list[str]) -> bool:
    """the Act is one province's own: its title names the province, or its preamble or first clauses say so"""
    name = re.compile(r"\b(?:" + PLACE[place] + r")\b", re.I)
    if name.search(title or ""):
        return True
    return bool(re.search(r"application\s+(?:to|in)\s+(?:the\s+)?(?:Province\s+of\s+)?(?:the\s+)?(?:" + PLACE[place] + r")\b",
                          " ".join(" ".join((x or "").split()) for x in texts[:8]), re.I))


def units_of(cmd: dict, held: list[tuple]) -> list[tuple[str, str]]:
    """[(relative path, unit as printed)]: each named unit that is exactly one held provision. An Article, or a unit named in a
    Schedule, is looked for in the Schedules; a section never is."""
    if cmd["word"] == "section" and not cmd["schedule"]:
        hits, _, _ = resolve_units([{"kind": "section", "label": x} for x in cmd["labels"]], held)
        return hits or []
    out = []
    for label in cmd["labels"]:
        at = [p for p, kind, lab, _ in held if p.startswith("sch") and kind in ("article", "clause") and label_key(lab) == label]
        if len(at) == 1:
            out.append((at[0], f"{cmd['word']} {label}"))
    return out


def plan(instruments, laws, held_of, skipped=None) -> tuple[list[dict], dict]:
    """instruments: (id, jurisdiction, kind, title, year, observation, ordinal, display title) of every released law;
    laws: amending law id -> [(relative path, first block, text)] in printed order."""
    meta, by_key = {}, collections.defaultdict(list)
    for iid, jur, kind, title, year, obs, ordinal, display in instruments:
        meta[iid] = (jur, kind, display or title, year, obs, ordinal)
        for t in {title_key(title), title_key(display) if display else ""}:
            if t and iid not in by_key[(jur, t, year)]:
                by_key[(jur, t, year)].append(iid)
    stats, rows, seen = collections.Counter(), [], set()

    def skip(why, cmd):
        stats["skipped: " + why] += 1
        if skipped is not None:
            skipped.append((why, cmd["clause"]))

    for iid, units in laws.items():
        jur, kind, title, year, obs, ordinal = meta[iid]
        texts = [u[2] for u in units]
        if kind != "act" or jur not in PLACE or BILL.search(title) or 1955 <= (year or 0) < 1970 or not made_for(jur, title, texts):
            continue
        for i, cmd in commands(texts):
            stats["clauses"] += 1
            key = (title_key(cmd["title"]), cmd["year"])
            if by_key.get((jur, *key)):
                skip("the province holds its own copy", cmd); continue
            hits = [h for h in by_key.get(("fed", *key), []) if h != iid]
            if len(hits) != 1:
                skip("the law is not one held federal text", cmd); continue
            target = hits[0]
            found = units_of(cmd, held_of(target))
            if not found:
                skip("the unit is not in the held text", cmd); continue
            for path, printed in found:
                k = (target, path, jur, iid, units[i][0], cmd["effect"])
                if k in seen:
                    continue
                seen.add(k)
                rows.append(dict(amended=target, path=path, printed=printed, amending=iid, amending_path=units[i][0], block=units[i][1],
                                 territory=jur, effect=cmd["effect"], clause=cmd["clause"], title=cmd["title"], year=cmd["year"],
                                 by=f"{title}", law=meta[target][2]))
    stats["units"], stats["laws changed"] = len(rows), len({r["amended"] for r in rows})
    stats["Acts"] = len({r["amending"] for r in rows})
    return rows, dict(stats)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--clauses", action="store_true", help="print every row's clause")
    ap.add_argument("--skipped", action="store_true", help="print every skipped clause with why")
    a = ap.parse_args()
    from nizam.storage.db import connect
    with connect() as conn, conn.cursor() as cur:
        cur.execute("SET statement_timeout = 0")
        cur.execute("""SELECT i.id::text, i.jurisdiction::text, i.kind::text, i.short_title, i.year, i.source_observation_id,
                              i.expression_ordinal, i.display_title
                         FROM v_release_instrument r JOIN instrument i ON i.id = r.id""")
        instruments = cur.fetchall()
        cur.execute("""SELECT i.id::text, subpath(p.path, 3)::text, p.first_block, v.text_en
                         FROM v_release_instrument r JOIN instrument i ON i.id = r.id
                         JOIN mv_instrument_serving s ON s.instrument_id = i.id AND s.currency = 'current'
                         JOIN provision p ON p.instrument_id = i.id AND p.is_active AND nlevel(p.path) > 3
                         JOIN provision_version v ON v.provision_id = p.id AND upper_inf(v.validity)
                        WHERE i.kind = 'act' AND i.jurisdiction IN ('punjab', 'sindh', 'kp', 'balochistan')
                          AND concat_ws(' ', i.short_title, i.display_title) ~* 'amend' AND p.first_block IS NOT NULL
                        ORDER BY i.id, p.ordinal""")
        laws = collections.defaultdict(list)
        for iid, rel, block, text in cur.fetchall():
            laws[iid].append((rel, block, text))
        cache: dict = {}

        def held_of(target):
            if target not in cache:
                cur.execute("""SELECT subpath(p.path, 3)::text, p.kind::text, p.label, v.text_en
                                 FROM provision p LEFT JOIN provision_version v ON v.provision_id = p.id AND upper_inf(v.validity)
                                WHERE p.instrument_id = %s AND p.is_active AND nlevel(p.path) > 3""", (target,))
                cache[target] = cur.fetchall()
            return cache[target]
        skipped: list = []
        rows, stats = plan(instruments, laws, held_of, skipped)
        print(json.dumps(stats, indent=1))
        if a.clauses:
            for r in sorted(rows, key=lambda r: (r["law"], r["territory"], r["path"])):
                print(f"  [{r['territory']}] {r['law'][:60]} | {r['path']} | {r['effect']} <- {r['by'][:70]} {r['amending_path']}\n      {r['clause'][:230]}")
        if a.skipped:
            for why, clause in skipped:
                print(f"  SKIP {why}: {clause[:200]}")
        if a.apply:
            at = {i[0]: (i[5], i[6]) for i in instruments}
            new = 0
            for r in rows:
                key = (*at[r["amended"]], r["path"], r["territory"], *at[r["amending"]], r["amending_path"], r["effect"])
                cur.execute("""SELECT 1 FROM v_provision_area_amendment_current
                                WHERE amended_observation_id = %s AND amended_expression_ordinal = %s AND amended_relative_path = %s
                                  AND territory = %s AND amending_observation_id = %s AND amending_expression_ordinal = %s
                                  AND amending_relative_path = %s AND effect = %s""", key)
                if cur.fetchone():
                    continue
                cur.execute("""INSERT INTO provision_area_amendment
                       (amended_observation_id, amended_expression_ordinal, amended_relative_path, territory, amending_observation_id,
                        amending_expression_ordinal, amending_relative_path, effect, amending_source_block_id, clause_text,
                        matched_title, matched_year, assertion, method, evidence, recorded_by)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'recorded',%s,%s,'record_area_amendments')""",
                            (*key, r["block"], r["clause"], r["title"], r["year"], METHOD,
                             json.dumps({"reviewer_type": "rule", "unit_as_printed": r["printed"],
                                         "rule": "a province's own current Act; the law one held federal text; the unit one held provision"})))
                new += 1
            conn.commit()
            print(f"recorded {new} area amendment row(s); {len(rows)} found")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
