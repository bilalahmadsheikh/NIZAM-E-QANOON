"""The sentences a line is spoken in (D-415): the same split as the courtroom's SpeechChunks.cs, so the pieces the server
prepares ahead of a hearing are the pieces the client asks for. Both are held to tests/fixtures/speech_chunks.json.

Never splits after a legal or courtesy abbreviation ("s.", "Art.", "Mr.", "v."), before a number or a lower-case word, or
into a piece too short to say; a sentence longer than LONGEST_PIECE is said in its clauses."""
from __future__ import annotations

import re
import unicodedata

SHORTEST_PIECE = 20   # characters; a shorter piece ("Yes.", "No, sir.") joins its neighbour
LONGEST_PIECE = 140   # a longer sentence is cut at the clause boundary nearest this

_SENTENCE_END = re.compile(r"(?<=[.!?۔؟])[\"'”’)]*\s+")
_CLAUSE_END = re.compile(r"(?<=[,;:—–])\s+")
_ABBREVIATIONS = frozenset({
    "mr.", "mrs.", "ms.", "dr.", "no.", "nos.", "s.", "ss.", "art.", "arts.", "v.", "vs.", "st.", "rs.", "pw.", "cr.",
    "p.c.", "cr.p.c.", "i.e.", "e.g.", "etc.", "para.", "paras.", "sub.", "cl.", "ord.", "sec.", "o.", "r.", "j.", "c.j.",
})


def split(text: str) -> list[str]:
    if not text or not text.strip():
        return []
    pieces: list[str] = []
    start = 0
    for match in _SENTENCE_END.finditer(text):
        end = match.end()
        sentence = text[start:match.start()].strip()
        following = text[end] if end < len(text) else " "
        if _ends_with_abbreviation(sentence) or unicodedata.category(following) in ("Nd", "Ll"):
            continue   # not a sentence end
        if sentence:
            pieces.append(sentence)
        start = end
    last = text[start:].strip()
    if last:
        pieces.append(last)

    joined: list[str] = []   # pieces too short to say on their own join forward, and the last one back
    for piece in pieces:
        if joined and len(joined[-1]) < SHORTEST_PIECE:
            joined[-1] += " " + piece
        else:
            joined.append(piece)
    if len(joined) > 1 and len(joined[-1]) < SHORTEST_PIECE:
        last = joined.pop()
        joined[-1] += " " + last
    return [part for piece in joined for part in _clauses(piece)]


def _clauses(sentence: str) -> list[str]:
    parts, rest = [], sentence
    while len(rest) > LONGEST_PIECE:
        cut = -1
        for boundary in _CLAUSE_END.finditer(rest):
            if boundary.start() < SHORTEST_PIECE * 2 or len(rest) - boundary.end() < SHORTEST_PIECE:
                continue
            if boundary.start() <= LONGEST_PIECE or cut < 0:
                cut = boundary.start()
            if boundary.start() > LONGEST_PIECE:
                break
        if cut < 0:
            break
        parts.append(rest[:cut].strip())
        rest = rest[cut:].strip()
    if rest:
        parts.append(rest)
    return parts


def _ends_with_abbreviation(sentence: str) -> bool:
    word = sentence[sentence.rfind(" ") + 1:].lstrip("(\"'")
    if word.lower() in _ABBREVIATIONS:
        return True
    return len(word) == 2 and unicodedata.category(word[0]) == "Lu" and word[1] == "."   # an initial: "A. Khan"
