"""Where one area's own later Act has changed a unit, or taken it out of the law there (D-496, D-497).

Section 101 of the Code of Civil Procedure is law in Sindh and not in Khyber Pakhtunkhwa, and section 96 stands there in other
words. The federal print is what is shown, so the reader must be told. Every word of a notice comes from the records: the area, the
Act, and that Act's own provision to open. Two records are read: provision_repeal (0102; operative_provision stops serving
the unit in that area) and provision_area_amendment (0164; told only, the area's own words are not built).
"""
from __future__ import annotations

from datetime import date


def area_changes(cur, unit_ids, as_of: date, territory: str | None = None) -> dict[str, dict[str, list[dict]]]:
    """{unit id: {'withdrawn_in': [...], 'changed_in': [...]}} for the units one area has changed at `as_of`, the unit itself
    or one it stands in; each entry names the area, the Act and its provision, and a change says whether the words are
    changed or new units follow. Newest Act first. With a `territory`, that area alone. `cur` may return tuples or dicts."""
    ids = list({str(u) for u in unit_ids if u})
    if not ids:
        return {}
    rows = cur.execute("""
        WITH asked AS (SELECT id, instrument_id, path FROM provision WHERE id = ANY(%(ids)s::uuid[])),
        found AS (
            SELECT a.id AS unit, v.territory, 'removed' AS effect, v.repealing_instrument_id AS law_id,
                   v.repealing_relative_path AS at, v.effective_from
              FROM asked a JOIN v_provision_repeal_current v ON v.repealed_instrument_id = a.instrument_id AND a.path <@ v.provision_path
             WHERE v.territory IS NOT NULL
            UNION ALL
            SELECT a.id, v.territory, v.effect, v.amending_instrument_id, v.amending_relative_path, v.effective_from
              FROM asked a JOIN v_provision_area_amendment_current v
                ON v.amended_instrument_id = a.instrument_id
               AND (a.path = v.provision_path OR (v.effect <> 'added_after' AND a.path <@ v.provision_path)))
        SELECT DISTINCT ON (f.unit, f.territory, f.law_id)
               f.unit::text, f.territory, f.effect, f.law_id::text, coalesce(nullif(i.display_title, ''), i.short_title) AS law,
               b.id::text AS provision_id, f.effective_from
          FROM found f JOIN instrument i ON i.id = f.law_id
          LEFT JOIN provision b ON b.instrument_id = f.law_id AND b.is_active AND nlevel(b.path) > 3
                               AND subpath(b.path, 3)::text = f.at
         WHERE f.effective_from <= %(day)s AND (%(area)s::text IS NULL OR f.territory = %(area)s)
         ORDER BY f.unit, f.territory, f.law_id, array_position(ARRAY['removed', 'changed', 'added_after'], f.effect), b.ordinal""",
                       dict(ids=ids, day=as_of, area=territory)).fetchall()
    rows = [tuple(r.values()) if isinstance(r, dict) else tuple(r) for r in rows]
    out: dict[str, dict[str, list[dict]]] = {}
    for unit, area, effect, law_id, law, pid, _ in sorted(rows, key=lambda r: (r[6], r[4]), reverse=True):
        kept = out.setdefault(unit, {"withdrawn_in": [], "changed_in": []})
        entry = dict(territory=area, law=law, law_id=law_id, provision_id=pid)
        if effect == "removed":
            kept["withdrawn_in"].append(entry)
        else:
            kept["changed_in"].append(dict(entry, effect=effect))
    for kept in out.values():                            # a unit an area has dropped has no other words there
        gone = {e["territory"] for e in kept["withdrawn_in"]}
        kept["changed_in"] = [e for e in kept["changed_in"] if e["territory"] not in gone]
    return out
