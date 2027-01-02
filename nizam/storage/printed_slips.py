"""Slips of the press in the official copies, told beside the text and never corrected in it (D-487).

Pakistan Code prints PPC s.302(b) as "punished with death for imprisonment for life"; the Punjab Prisons Rules, setting out the same
clause, print "death or imprisonment for life". The corpus serves what is printed (docs/02), so the reader and the writer are told where
another official text in the corpus prints the words right. The list is printed_slips.yaml; the citation of the other text comes from
its record (INV-1), and an entry speaks only while both records hold the words it says they hold.
"""
from __future__ import annotations

import functools
import re
from dataclasses import dataclass
from pathlib import Path

import yaml

_FILE = Path(__file__).with_suffix(".yaml")
# the note's own form, read back by the generation layer (T0) from a packet's notes
_NOTE = re.compile(r"^This copy prints “(?P<printed>[^”]+)”; (?P<other>.+) prints “(?P<right>[^”]+)”\.")
_TOLD: dict[str, str] = {}              # a provision's note once worked out: a re-read law gets new provision ids, so none goes stale
_MARKS = re.compile(r"[\[\]\u00ad]|\b\d+(?=\[)")


@dataclass(frozen=True)
class Slip:
    path: str
    printed: str
    right: str
    source: str


@functools.lru_cache(maxsize=1)
def slips() -> tuple[Slip, ...]:
    return tuple(Slip(x["path"], x["printed"], x["right"], x["from"]) for x in yaml.safe_load(_FILE.read_text(encoding="utf-8")))


def _words(s: str) -> str:
    return " ".join(re.findall(r"[a-z]+|\d+", _MARKS.sub("", s or "").lower()))


def holds(text: str, words: str) -> bool:
    """the words stand in the text, whatever its commas, brackets and capitals"""
    return f" {_words(words)} " in f" {_words(text)} "


def note(slip: Slip, other: str) -> str:
    return f"This copy prints “{slip.printed}”; {other} prints “{slip.right}”. That is a slip of the press, not a difference in the law."


def read_note(text: str) -> tuple[str, str] | None:
    """(the words this copy prints, the words as the other official text has them), from a note of this module"""
    m = _NOTE.match(text or "")
    return (m["printed"], m["right"]) if m else None


def notes_for(cur, served: dict) -> dict[str, str]:
    """{provision id: its note} for the few of these provisions that have one. `served` is {provision id: the words being shown}: a
    note is given only beside words that hold the slip, so an older text at an older date has none (INV-5). `cur` may return
    tuples or dicts"""
    from nizam.storage.unit_citation import unit_citations
    served = {str(k): v for k, v in served.items()}
    asked = set(served)
    told, ids = {x: _TOLD[x] for x in asked if x in _TOLD and holds(served[x], read_note(_TOLD[x])[0])}, [
        x for x in asked if x not in _TOLD]
    by_path = {s.path: s for s in slips()}
    if not ids:
        return told

    def rows(sql, args):
        cur.execute(sql, args)
        return [tuple(r.values()) if isinstance(r, dict) else tuple(r) for r in cur.fetchall()]
    here = rows("SELECT id::text, path::text FROM provision WHERE id = ANY(%s::uuid[]) AND path::text = ANY(%s) AND is_active",
                (ids, list(by_path)))
    if not here:
        return told
    want = [by_path[path].source for _, path in here]
    there = {path: pid for pid, path in rows("SELECT id::text, path::text FROM provision WHERE path = ANY(%s::ltree[]) AND is_active", (want,))}
    texts = dict(rows("SELECT provision_id::text, text_en FROM provision_version WHERE provision_id = ANY(%s::uuid[]) AND upper_inf(validity)",
                      (list(there.values()),)))
    cites = unit_citations(cur, list(there.values()))
    out = {}
    for pid, path in here:
        s = by_path[path]
        src = there.get(s.source)
        if src and cites.get(src) and holds(served[pid], s.printed) and holds(texts.get(src, ""), s.right):
            place = {"fed": "the federal copy", "punjab": "Punjab’s copy", "sindh": "Sindh’s copy", "kp": "Khyber Pakhtunkhwa’s copy",
                     "balochistan": "Balochistan’s copy"}.get(s.source.split(".")[0], "another official copy")
            same = s.path.split(".")[-1] == s.source.split(".")[-1] and s.path.split(".")[1] == s.source.split(".")[1]
            out[pid] = note(s, f"{place} ({cites[src]})" if same else f"the official text of {cites[src]}")
    _TOLD.update(out)
    return {**told, **out}
