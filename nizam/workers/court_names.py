"""Build provision_court_name: the names the courts give what is done under a provision (D-420; D-418 finding F5).

    .venv/bin/python -m nizam.workers.court_names            # report: what would be written
    .venv/bin/python -m nizam.workers.court_names --apply    # rebuild the table whole, in one transaction

CrPC s.498's heading never says "pre-arrest", yet that is what the courts, and the people who ask, call it. The
judgments the corpus holds name the thing sought under a section in the words just before the citation: "a petition
for pre-arrest bail under section 498 Cr.P.C.", "a private complaint under section 200". This worker reads those
words for every resolved statute reference (judgment_statute_reference, built by nizam.workers.judgment_links) and
keeps a phrase for a provision only when all of these hold (the measured prototype of 25 Dec 2026, D-420):

  * POSITION: the words end right before a connector to the citation ("under", "u/s", "in terms of", "as envisaged
    under", "contemplated by", "within the meaning of"), optionally followed by "section"/"Article"/"rule";
  * FORM: two or three lowercase words (a capital or a digit is a name, a party or a number, never a term); no
    word ending in -ed or -ing (a name is a noun phrase: "statements recorded", "rights guaranteed" are not names);
    neither edge a function word (STOP);
  * RECURRENCE: in at least MIN_JUDGMENTS distinct judgments from at least MIN_COURTS courts;
  * NOT A TEMPLATE: the distinct windows are at least MIN_DIVERSITY of the judgments (one bench's repeated
    paragraph is one voice, not usage);
  * DISTINCTIVE: its share of the provision's citing judgments is at least MIN_RATE and at least MIN_LIFT times its
    share among the same law's other provisions ("criminal procedure" names the Code, not a section);
  * NEW WORDS: it is not already in the provision's own heading or text, which the reranker reads anyway.

At most MAX_PER_PROVISION names per provision, the most-used first. The table is derived: every run replaces it
whole under BUILDER. Run it after the judgment relink (tools/evidence/ocr-garble-2026-12-02/after_repair.sh step 3).
Only released judgment paragraphs are read (v_release_judgment_paragraph), and only lowercase words are kept, so no
party's name can become a provision's name.
"""
from __future__ import annotations

import argparse
import collections
import re
import sys
import time

from nizam.storage.db import connect

BUILDER = "nizam.court_names/1"
MIN_JUDGMENTS, MIN_COURTS, MIN_DIVERSITY, MIN_RATE, MIN_LIFT = 10, 2, 0.5, 0.05, 3.0
MAX_PER_PROVISION, SAMPLES, WINDOW = 3, 5, 90

CONNECTOR = re.compile(
    r"([A-Za-z][A-Za-z'\- ]{2,60}?)\s+(?:under|u/s\.?|u/ss\.?|in terms of|as envisaged (?:under|in|by)|"
    r"as provided (?:under|in|by)|contemplated (?:under|by|in)|within the meaning of)\s*(?:the\s+)?"
    r"(?:sections?|ss?\.|sec\.?|articles?|arts?\.|rules?|r\.)?\s*$", re.I)
WORD = re.compile(r"[a-z][a-z'\-]+")
STOP = frozenset("""
a an the of to in on at by for with from and or as is was be been are were this that these those it its his her their
which who whom whose any all has have had may can shall will would could should not no such said also into upon than
then there being per vide see filed file instant present case matter learned counsel petitioner petitioners respondent
respondents appellant appellants accused applicant applicants state court mr ms him them he she they we our you your
one two three made granted dismissed allowed moved preferred sought seeking claimed passed issued registered lodged
booked charged convicted sentenced punishable punished offence offences liable guilty committed action against
further within between same order orders section sections article articles provision provisions act ordinance law
code rules requires initiate own bar
""".split())


def names_before(window: str | None) -> list[str]:
    """the candidate names in the words before a citation: the 2- and 3-word endings of what precedes its
    connector, when they pass FORM; [] when no connector ends the window"""
    m = CONNECTOR.search(window or "")
    if not m:
        return []
    toks = m.group(1).split()[-4:]
    out = []
    for n in (2, 3):
        if len(toks) < n:
            continue
        g = toks[-n:]
        if not all(WORD.fullmatch(t) for t in g):
            continue
        if g[0] in STOP or g[-1] in STOP or any(len(t) < 3 for t in g):
            continue
        if any(t.endswith(("ed", "ing")) for t in g):
            continue
        out.append(" ".join(g))
    return out


def keep(k: int, citing: int, other_share: float, courts: int, windows: int, own_words: str, phrase: str) -> float | None:
    """the phrase's lift when it passes RECURRENCE, NOT A TEMPLATE, DISTINCTIVE and NEW WORDS; else None"""
    if k < MIN_JUDGMENTS or courts < MIN_COURTS or windows < MIN_DIVERSITY * k:
        return None
    rate = k / citing
    lift = rate / max(other_share, 1e-3)
    if rate < MIN_RATE or lift < MIN_LIFT:
        return None
    if f" {phrase} " in f" {own_words} ":
        return None
    return lift


def build(cur) -> tuple[list[tuple], collections.Counter]:
    counts: collections.Counter = collections.Counter()
    cur.execute(f"""
        SELECT r.dst_provision_id, r.dst_instrument_id, r.judgment_id, j.court_code, r.paragraph_id,
               substr(p.text, greatest(1, r.char_start - {WINDOW}), greatest(least(r.char_start - 1, {WINDOW}), 0))
          FROM judgment_statute_reference r
          JOIN v_release_judgment_paragraph p ON p.id = r.paragraph_id AND p.decided_on = r.decided_on
          JOIN v_release_judgment j ON j.id = r.judgment_id AND j.decided_on = r.decided_on
         WHERE r.resolution = 'resolved' AND r.dst_provision_id IS NOT NULL""")
    unit_j: dict = collections.defaultdict(set)
    law_j: dict = collections.defaultdict(set)
    unit_law: dict = {}
    seen_j: dict = collections.defaultdict(set)
    seen_courts: dict = collections.defaultdict(set)
    seen_windows: dict = collections.defaultdict(set)
    samples: dict = collections.defaultdict(list)
    law_phrase: dict = collections.defaultdict(set)
    for unit, law, j, court, para, win in cur:
        counts["references"] += 1
        unit_j[unit].add(j)
        law_j[law].add(j)
        unit_law[unit] = law
        for g in names_before(win):
            key = (unit, g)
            seen_j[key].add(j)
            seen_courts[key].add(court)
            seen_windows[key].add(" ".join((win or "").lower().split())[-60:])
            if len(samples[key]) < SAMPLES and para not in samples[key]:
                samples[key].append(para)
            law_phrase[(law, g)].add((j, unit))
    hopeful = sorted({u for (u, g), js in seen_j.items() if len(js) >= MIN_JUDGMENTS}, key=str)
    cur.execute("""SELECT p.id, lower(coalesce(p.heading, '') || ' ' || coalesce(string_agg(v.text_en, ' '), ''))
                     FROM provision p LEFT JOIN provision_version v ON v.provision_id = p.id
                    WHERE p.id = ANY(%s::uuid[]) GROUP BY p.id, p.heading""", (hopeful,))
    own = {pid: " ".join(re.findall(r"[a-z][a-z'\-]*", words or "")) for pid, words in cur.fetchall()}
    per_unit: dict = collections.defaultdict(list)
    for (unit, g), js in seen_j.items():
        if unit not in own:
            continue
        law = unit_law[unit]
        others = {jj for jj, u in law_phrase[(law, g)] if u != unit}
        share = len(others) / (len(law_j[law] - unit_j[unit]) or 1)
        lift = keep(len(js), len(unit_j[unit]), share, len(seen_courts[(unit, g)]), len(seen_windows[(unit, g)]),
                    own[unit], g)
        if lift is None:
            continue
        per_unit[unit].append((unit, g, len(js), len(unit_j[unit]), len(seen_courts[(unit, g)]), round(lift, 2),
                               samples[(unit, g)]))
    rows = []
    for unit, cands in per_unit.items():
        cands.sort(key=lambda r: (-r[2], r[1]))
        chosen: list[tuple] = []
        for r in cands:                                 # "bail" inside "pre-arrest bail application": keep the shorter
            if any(r[1] in c[1] or c[1] in r[1] for c in chosen):
                continue
            chosen.append(r)
            if len(chosen) == MAX_PER_PROVISION:
                break
        rows.extend(chosen)
    counts["provisions"] = len({r[0] for r in rows})
    counts["names"] = len(rows)
    return rows, counts


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    t0 = time.time()
    with connect() as conn, conn.cursor() as cur:
        rows, counts = build(cur)
        cur.execute("""SELECT r.id, coalesce(i.display_title, i.short_title), p.label FROM unnest(%s::uuid[]) r(id)
                        JOIN provision p ON p.id = r.id JOIN instrument i ON i.id = p.instrument_id""",
                    (list({r[0] for r in rows}),))
        where = {pid: f"{(t or '')[:40]} {lab}" for pid, t, lab in cur.fetchall()}
        for unit, g, k, citing, courts, lift, _ in sorted(rows, key=lambda r: -r[2]):
            print(f"  {where.get(unit, unit)[:52]:52} | {g:28} | {k:4}/{citing:5} judgments, {courts} courts, x{lift}")
        print(f"references read {counts['references']:,}; {counts['names']} names for {counts['provisions']} provisions")
        if a.apply:
            cur.execute("DELETE FROM provision_court_name")
            cur.executemany(
                """INSERT INTO provision_court_name (provision_id, phrase, judgments, citing_judgments, courts, lift,
                                                     sample_paragraphs, builder) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
                [(u, g, k, citing, courts, lift, s, BUILDER) for u, g, k, citing, courts, lift, s in rows])
            conn.commit()
            print(f"applied in {time.time() - t0:.0f}s ({BUILDER})")
        else:
            print("report only (nothing written); pass --apply")
    return 0


if __name__ == "__main__":
    sys.exit(main())
