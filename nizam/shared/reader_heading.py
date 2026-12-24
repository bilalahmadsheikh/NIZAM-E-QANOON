"""A unit's heading as a reader is shown it (D-419, D-418 F6).

The record keeps a heading as the source prints it. Two print marks in it are not the law's words, so they are left
out of what a reader sees. The record itself is unchanged, so INV-1 still holds: every heading shown comes from the
record, without the marks.

- An amendment marker: the footnote number and bracket a Pakistan Code print sets around amended words, in
  "4[Rent of immoveable] property" or "Powers of the 4[Ombudsperson]." 441 released headings carried one on
  24 Dec 2026. The words stay; "4[" and its closing "]" go, and so does a closing bracket left with no opening one
  ("Deleted]"). Brackets the law itself prints stay: an opening bracket with no number before it, and its partner.
- A Gazette page's running head taken as a Part's heading, as in "] THE GAZETTE OF PAKISTAN, EXTRA., JUNE 30, 2021
  331". There were 2,851 such headings in 372 laws on 24 Dec 2026. The page head is not the Part's heading, so none
  is shown. The rows wait for a corpus repair (D-419); a page head is never presented as law.
"""
from __future__ import annotations

import re
from typing import Annotated

from pydantic import BeforeValidator

# glued to its bracket, as the print sets it ("4["); "section 3 [as amended]" and "26.1[" are not markers
_MARKER = re.compile(r"(?<![\w\[.])\d{1,4}[a-z]?\[")
_GAZETTE_HEAD = re.compile(r"^[^A-Za-z]*THE\s+GAZETTE\s+OF\s+PAKISTAN\b", re.I)


def reader_heading(heading: str | None) -> str | None:
    """the heading without amendment markers, or None for a Gazette page head (see the module docstring)"""
    if heading is None:
        return None
    if _GAZETTE_HEAD.match(heading):
        return None
    if "[" not in heading and "]" in heading:
        # the closing bracket of a marker whose number and opening bracket fell before the heading ("Deleted]")
        return " ".join(heading.replace("]", " ").split()) or None
    if not _MARKER.search(heading):
        return heading
    out: list[str] = []
    stack: list[bool] = []                 # for each open bracket: was it a marker's?
    i = 0
    while i < len(heading):
        m = _MARKER.match(heading, i)
        if m and (i == 0 or not (heading[i - 1].isalnum() or heading[i - 1] in "[.")):
            stack.append(True)
            i = m.end()
            continue
        ch = heading[i]
        if ch == "[":
            stack.append(False)
        elif ch == "]" and stack:
            if stack.pop():
                i += 1
                continue
        out.append(ch)
        i += 1
    text = " ".join("".join(out).split())
    return text or None


ReaderHeading = Annotated[str | None, BeforeValidator(reader_heading)]
