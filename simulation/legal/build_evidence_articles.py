"""Copy the Qanun-e-Shahadat articles that govern the examination of witnesses into the courtroom, verbatim.

The courtroom's objection rulings cite these articles (D-409). Their text is never written by hand or by a
model: this builder reads it from the corpus through `operative_provision` as at a date (INV-1, INV-5) and
writes `evidence/qso_examination.yaml`, with each article's provision id so a ruling traces to its record.

Run from WSL at the repository root, with the database up:
    python3 -I simulation/legal/build_evidence_articles.py [--as-of 2026-12-23]
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "evidence" / "qso_examination.yaml"
QSO_FEDERAL = "b2502aba-f871-45e3-a96f-80b4a7b51412"  # Qanun-e-Shahadat Order, 1984 (P.O. No. X of 1984), federal text
# The articles an objection during examination turns on, and the ground each one carries in the game.
ARTICLES = {
    "71": "Oral evidence must be direct: a witness speaks to what she perceived (hearsay; speculation)",
    "133": "Order of examinations; questions must relate to relevant facts; re-examination explains matters raised in cross",
    "136": "What a leading question is",
    "137": "Leading questions barred in chief and re-examination if objected to; allowed on introductory or undisputed matters",
    "138": "Leading questions may be asked in cross-examination",
    "148": "Questions intended to insult or annoy, or needlessly offensive in form, are forbidden",
    "161": "The Judge may ask any question; no objection lies to it",
}

# Every unit under each section or Article, at any depth: a proviso under a sub-section and the clauses under it are
# part of the text (D-414: CrPC section 340(2)'s proviso and PPC section 302's sat two levels down and were cut off
# when only one level was read). Asked by ids, never by a join through the view, whose plan took ten minutes.
SECTION_IDS_SQL = """
select json_agg(json_build_object('section', s.label, 'id', p.id, 'root', p.id = s.id, 'heading', s.heading))
from provision s join provision p on p.instrument_id = s.instrument_id and p.path <@ s.path and p.is_active
where s.instrument_id = '{instrument}' and s.is_active and s.kind::text = 'section' and s.label = any(array[{labels}]);
"""
UNITS_SQL = """
begin;
set local nzq.as_of = '{as_of}';
select json_build_object(
  'units', (select json_agg(json_build_object('id', o.provision_id, 'parent', o.parent_id, 'ordinal', o.ordinal,
                   'label', o.label, 'heading', o.heading, 'text', o.text_en))
            from operative_provision o where o.provision_id = any(array[{ids}]::uuid[])),
  'instrument', (select json_build_object('short_title', short_title, 'number', number, 'year', year, 'source_url', source_url)
                 from v_release_instrument where id = '{instrument}'));
commit;
"""


def psql(sql: str) -> dict | list | None:
    """One statement's JSON line, as `./nz psql` runs it but with -T: without it `docker compose exec` waits on a
    terminal when stdin is a pipe (D-414)."""
    command = ["docker", "compose", "-f", str(ROOT / "infra" / "compose.yaml"), "exec", "-T", "postgres", "psql", "-U",
               os.environ.get("POSTGRES_USER", "nizam"), "-d", os.environ.get("NIZAM_TARGET_DB", "nizam_clean"), "-At", "-q"]
    result = subprocess.run(command, input=sql, text=True, capture_output=True, cwd=ROOT, check=True)
    return json.loads(next(line for line in result.stdout.splitlines() if line.startswith(("{", "[", "null"))))


def read_sections(instrument: str, labels: list[str], as_of: str) -> tuple[dict[str, dict], dict]:
    """Each section's operative units as at `as_of`, in document order: its own text, then each child by ordinal,
    depth first, so a proviso's clauses follow the proviso. A unit not operative at the date is absent. A section
    whose text sits wholly in its sub-sections (QSO Article 137) has no unit of its own and is kept by its children;
    a section with no operative unit at all is missing from the result. Returns (sections by label, the
    instrument's record)."""
    members = psql(SECTION_IDS_SQL.format(instrument=instrument, labels=",".join(f"'{label}'" for label in labels))) or []
    data = psql(UNITS_SQL.format(as_of=as_of, instrument=instrument, ids=",".join(f"'{item['id']}'" for item in members)))
    units = data["units"] or []
    by_id = {unit["id"]: unit for unit in units}
    children: dict[str, list[dict]] = {}
    for unit in units:
        children.setdefault(unit["parent"], []).append(unit)
    for siblings in children.values():
        siblings.sort(key=lambda unit: (unit["ordinal"] is None, unit["ordinal"] or 0))
    sections = {}
    for member in members:
        if not member["root"]:
            continue
        unit = by_id.get(member["id"])
        parts = [{"clause": None, "text": unit["text"]}] if unit else []
        stack = list(reversed(children.get(member["id"], [])))
        while stack:
            child = stack.pop()
            parts.append({"clause": child["label"], "text": child["text"]})
            stack.extend(reversed(children.get(child["id"], [])))
        if parts:
            sections[member["section"]] = {"label": member["section"], "heading": unit["heading"] if unit else member["heading"],
                                           "provision_id": member["id"], "parts": parts}
    return sections, data["instrument"]


def _text(parts: list[dict]) -> str:
    pieces = []
    for part in parts or []:
        body = " ".join((part["text"] or "").split())
        if not body:
            continue
        clause = part["clause"]
        if clause and clause.casefold().startswith("provided"):
            body = f"{clause} {body}"  # a proviso's label is its opening word, not a number
        elif clause and not body.startswith("("):
            body = f"({clause}) {body}"
        pieces.append(body)
    return " ".join(pieces)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--as-of", default="2026-12-23")
    args = parser.parse_args()
    found, instrument = read_sections(QSO_FEDERAL, list(ARTICLES), args.as_of)
    missing = sorted(set(ARTICLES) - set(found), key=int)
    if missing:
        print(f"articles not found as at {args.as_of}: {missing}", file=sys.stderr)
        return 1
    articles = []
    for label, purpose in ARTICLES.items():
        item = found[label]
        text = _text(item["parts"])
        if not text:
            print(f"Article {label} has no operative text as at {args.as_of}", file=sys.stderr)
            return 1
        articles.append({
            "id": f"QSO-{label}",
            "title": f"Qanun-e-Shahadat Order, 1984, Article {label}",
            "heading": item["heading"],
            "text": text,
            "purpose": purpose,
            "provision_id": item["provision_id"],
        })
    document = {
        "source": "Nizam-e-Qanoon corpus (operative_provision), read by simulation/legal/build_evidence_articles.py",
        "instrument": instrument["short_title"],
        "instrument_id": QSO_FEDERAL,
        "citation": f"P.O. No. {instrument['number']} of {instrument['year']}",
        "source_url": instrument["source_url"],
        "as_of": args.as_of,
        "articles": articles,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(yaml.safe_dump(document, allow_unicode=True, sort_keys=False, width=110), encoding="utf-8")
    print(f"wrote {len(articles)} articles to {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
