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

SQL = """
begin;
set local nzq.as_of = '{as_of}';
with article as (
  select p.id, p.label, p.heading, p.path
  from provision p
  where p.instrument_id = '{instrument}' and p.is_active and p.kind::text = 'section' and p.label = any(array[{labels}])
), part as (
  select a.label, 0 as depth, a.path as path, null::text as clause, o.text_en
  from article a join operative_provision o on o.provision_id = a.id
  union all
  select a.label, 1, o.path, o.label, o.text_en
  from article a join operative_provision o on o.parent_id = a.id
)
select json_build_object(
  'articles', (select json_agg(json_build_object(
      'label', a.label, 'heading', a.heading, 'provision_id', a.id,
      'parts', (select json_agg(json_build_object('clause', p.clause, 'text', p.text_en) order by p.depth, p.path)
                from part p where p.label = a.label)) order by a.label::int) from article a),
  'instrument', (select json_build_object('short_title', short_title, 'number', number, 'year', year, 'source_url', source_url)
                 from v_release_instrument where id = '{instrument}'));
commit;
"""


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
    labels = ",".join(f"'{label}'" for label in ARTICLES)
    sql = SQL.format(as_of=args.as_of, instrument=QSO_FEDERAL, labels=labels)
    result = subprocess.run([str(ROOT / "nz"), "psql", "-At", "-q"], input=sql, text=True, capture_output=True, cwd=ROOT, check=True)
    line = next(line for line in result.stdout.splitlines() if line.startswith("{"))
    data = json.loads(line)
    instrument = data["instrument"]
    found = {item["label"]: item for item in data["articles"] or []}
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
