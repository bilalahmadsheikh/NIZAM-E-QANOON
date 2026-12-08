"""Generate the SRS entity-relationship diagrams from the live schema (D-342).

    uv run python tools/srs/erd.py          writes docs/srs/diagrams/04*-erd-*.puml; then render_diagrams.py 04

Tables, keys and relationships are read from the database catalog (primary keys, foreign keys, column types and
nullability), so the diagrams cannot drift from the schema. Only the column list per table is chosen here: every
primary-key and foreign-key column is always shown, plus the few named columns that say what the table holds.
Partitions of a partitioned table are skipped; their parent stands for them.
"""
from __future__ import annotations

from pathlib import Path

from nizam.storage.db import connect

OUT = Path(__file__).resolve().parents[2] / "docs" / "srs" / "diagrams"

GROUPS = {
    "04a-erd-laws": ("Entity-Relationship Diagram 1: Laws and Search Storage", {
        "source_observation": ["canonical_url", "fetched_at"],
        "document": ["extractor", "lane", "is_active"],
        "instrument": ["short_title", "jurisdiction", "kind", "year", "status"],
        "provision": ["path", "kind", "label", "heading"],
        "provision_version": ["validity", "text_en"],
        "provision_reference": ["kind", "label"],
        "chunk": ["char_start", "char_end"],
        "chunk_embedding_gpu": ["bits"],
    }),
    "04b-erd-judgments": ("Entity-Relationship Diagram 2: Judgments", {
        "court": ["name", "court_class", "territory"],
        "judgment_document": ["extractor", "lane"],
        "judgment": ["case_number", "disposition"],
        "judicial_case": ["case_number", "case_year"],
        "judgment_case": [],
        "judgment_paragraph": ["ordinal", "text"],
        "judgment_statute_reference": ["raw", "resolution"],
        "judgment_chunk": ["char_start", "char_end"],
        "judgment_chunk_embedding_gpu": ["bits"],
    }),
    "04c-erd-answers": ("Entity-Relationship Diagram 3: The Answer Record (replay)", {
        "prompt_artifact": ["policy_version"],
        "generation_run": ["question", "as_of", "retrieval", "model", "outcome"],
        "provider_completion": ["model", "finish"],
        "answer_claim": ["text"],
        "answer_claim_evidence": ["handle", "role"],
        "verification_result": ["tier", "verdict"],
    }),
}

# where a relationship line runs sideways rather than down: a long chain of tables drawn straight down prints too
# small on a page, so a few tables sit beside their parent instead (layout only; the relationships are the catalog's)
SIDEWAYS = {
    ("source_observation", "instrument"): "right",
    ("provision_version", "chunk"): "left",
    ("provision_version", "provision_reference"): "right",
    ("chunk", "chunk_embedding_gpu"): "left",
    ("court", "judgment_document"): "right",
    ("judgment_chunk", "judgment_chunk_embedding_gpu"): "right",
}

SHORT = {"timestamp with time zone": "timestamptz", "character varying": "varchar"}

COLUMNS = """
SELECT a.attname, format_type(a.atttypid, a.atttypmod), a.attnotnull
  FROM pg_attribute a WHERE a.attrelid = %s::regclass AND a.attnum > 0 AND NOT a.attisdropped ORDER BY a.attnum"""
KEYS = """
SELECT c.contype, c.conrelid::regclass::text, c.confrelid::regclass::text,
       array(SELECT attname FROM pg_attribute WHERE attrelid = c.conrelid AND attnum = ANY(c.conkey)
             ORDER BY array_position(c.conkey, attnum))
  FROM pg_constraint c JOIN pg_class r ON r.oid = c.conrelid
 WHERE c.contype IN ('p', 'f') AND c.conrelid = ANY(%s::regclass[]) AND NOT r.relispartition"""


def diagram(cur, name: str, title: str, tables: dict[str, list[str]]) -> str:
    cur.execute(KEYS, (list(tables),))
    pk: dict[str, list[str]] = {}
    fks = []
    for kind, child, parent, cols in cur.fetchall():
        if kind == "p":
            pk[child] = cols
        elif parent in tables and child in tables:
            fks.append((child, parent, cols))
    fk_cols = {t: {c for ch, _, cols in fks if ch == t for c in cols} for t in tables}
    lines = [f"@startuml {name}", "!include style.iuml", f"title {title}", "hide circle", "skinparam linetype ortho",
             "skinparam EntityBorderColor #333333", "skinparam EntityBackgroundColor #FFFFFF",
             "skinparam EntityHeaderBackgroundColor #EEF3F1", ""]
    nullable: dict[tuple[str, str], bool] = {}
    for table, wanted in tables.items():
        cur.execute(COLUMNS, (table,))
        cols = {n: (SHORT.get(t, t), nn) for n, t, nn in cur.fetchall()}
        keys = pk.get(table, [])
        body = [f"  * {c} : {cols[c][0]} <<PK>>" for c in keys]
        body.append("  --")
        shown = [c for c in cols if c in fk_cols[table] and c not in keys]
        shown += [c for c in wanted if c in cols and c not in keys and c not in shown]
        missing = [c for c in wanted if c not in cols]
        if missing:
            raise SystemExit(f"{table}: no column {missing}; fix GROUPS")
        for c in shown:
            t, nn = cols[c]
            tag = " <<FK>>" if c in fk_cols[table] else ""
            body.append(f"  {'* ' if nn else ''}{c} : {t}{tag}")
            nullable[(table, c)] = not nn
        lines += [f"entity {table} {{", *body, "}", ""]
    drawn = set()
    for child, parent, cols in fks:
        opt = any(nullable.get((child, c), False) for c in cols)
        if child == parent or (parent, child) in drawn:
            continue                     # self-references are columns; one line per table pair (its FKs are listed)
        drawn.add((parent, child))
        way = SIDEWAYS.get((parent, child))
        line = f"-{way}-" if way else "--"
        lines.append(f"{parent} {'|o' if opt else '||'}{line}o{{ {child}")
    lines.append("@enduml")
    return "\n".join(lines) + "\n"


def main() -> None:
    with connect() as conn, conn.cursor() as cur:
        for name, (title, tables) in GROUPS.items():
            (OUT / f"{name}.puml").write_text(diagram(cur, name, title, tables), encoding="utf-8")
            print(f"{name}.puml: {len(tables)} tables")


if __name__ == "__main__":
    main()
