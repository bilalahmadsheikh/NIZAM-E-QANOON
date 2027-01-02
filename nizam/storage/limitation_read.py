"""Reads for the limitation engine (docs/06 §7): the First Schedule's rows, the sections it applies, and the special laws' own
periods, each as the law stands on a date (INV-5) and with its citation rendered from the record (INV-1)."""
from __future__ import annotations

import re
from datetime import date

from nizam.storage.unit_citation import unit_citations

_ROW = """SELECT provision_id, path::text AS path, provision_kind::text AS kind, label, heading, text_en, instrument_title,
                 instrument_year, instrument_kind::text AS instrument_kind, document_id, instrument_id, currency, source_url"""
_LAW = "(SELECT id FROM instrument WHERE document_id = %s AND is_active AND duplicate_of IS NULL ORDER BY id LIMIT 1)"


def _cited(conn, rows: list[dict]) -> list[dict]:
    names = unit_citations(conn, [str(r["provision_id"]) for r in rows])
    return [{k: v for k, v in r.items() if k != "text_en"}
            | {"provision_id": str(r["provision_id"]), "citation": names.get(str(r["provision_id"])),
               "text": " ".join((r["text_en"] or "").split())} for r in rows]


def schedule(conn, document: int, *, as_of: date) -> list[dict]:
    """The Articles of the Act's First Schedule in printed order, with the Division each stands in ('FIRST', 'SECOND', 'THIRD')"""
    conn.execute("SELECT set_config('nzq.as_of', %s, true)", (as_of.isoformat(),))
    rows = conn.execute(f"{_ROW} FROM operative_provision WHERE instrument_id = {_LAW} AND path ~ '*.sch_FIRST_SCHEDULE.*' "
                        "ORDER BY ordinal, path", (document,)).fetchall()
    return [r | {"division": (re.search(r"\.div_(\w+?)_DIVISION\.", r["path"]) or [None, ""])[1]}
            for r in _cited(conn, [r for r in rows if r["kind"] == "article"])]


def units(conn, document: int, suffixes: list[str], *, as_of: date, clauses: bool = False) -> dict[str, dict]:
    """Units of one law by the end of their path ('s_12.ss_1'); with `clauses`, the lettered parts under each are joined to it"""
    conn.execute("SELECT set_config('nzq.as_of', %s, true)", (as_of.isoformat(),))
    rows = conn.execute(f"{_ROW} FROM operative_provision WHERE instrument_id = {_LAW} AND path::text ~ %s ORDER BY ordinal, path",
                        (document, r"\.(%s)(\.cl_[^.]+)?$" % "|".join(s.replace(".", r"\.") for s in suffixes))).fetchall()
    out: dict[str, dict] = {}
    heads = {s: next((r for r in rows if r["path"].endswith("." + s)), None) for s in suffixes}
    cited = {u["provision_id"]: u for u in _cited(conn, [h for h in heads.values() if h])}
    for s, head in heads.items():
        if head is None:
            continue
        unit = dict(cited[str(head["provision_id"])])
        if clauses:
            unit["clauses"] = [{"label": r["label"], "text": " ".join((r["text_en"] or "").split())} for r in rows
                               if r["path"].startswith(head["path"] + ".cl_")]
        out[s] = unit
    return out
