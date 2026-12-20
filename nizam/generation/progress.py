"""What a reader may be told while the writer writes (D-399): counts, and the records it is citing. Never its words.

The writer's reply is JSON under the schema's grammar (contracts.output_model): claims, each with its support's
`handle` (E1, E2, ... issued by this request's packet) before its `text`. While it streams, `drafted()` reads the
text so far and returns:
  * points: claims begun (`claim_id`);
  * words: words written in the claims' `text` so far (a count only);
  * sections: the units of the packet's provisions cited so far, first citation first. A handle is resolved through
    the packet, so only a unit the gate passed and the reader can already see is named (INV-1: the identifier is the
    record's, never the model's); a handle the packet did not issue, a judgment paragraph or a partial handle names
    nothing;
  * current: the unit of the most recent cited provision, or None.
None of the reply's words leave this function: nothing is shown before the checks pass it (D-358), and a claim
that fails them is never seen. A section highlighted here may still not be cited by the answer that is shown.
"""
from __future__ import annotations

import re

_HANDLE = re.compile(r'"handle"\s*:\s*"(E[1-9][0-9]*)"')
_CLAIM = re.compile(r'"claim_id"\s*:\s*"C[1-9][0-9]?"')
_TEXT = re.compile(r'"text"\s*:\s*"((?:[^"\\]|\\.)*)')


def drafted(text: str, packet) -> dict:
    sections: list[str] = []
    current = None
    for h in _HANDLE.findall(text):
        try:
            item = packet.item(h)
        except KeyError:
            continue
        if item.kind != "provision" or not item.unit_id:
            continue
        current = item.unit_id
        if current not in sections:
            sections.append(current)
    words = sum(len(m.replace("\\n", " ").split()) for m in _TEXT.findall(text))
    return dict(points=len(_CLAIM.findall(text)), words=words, sections=sections, current=current)
