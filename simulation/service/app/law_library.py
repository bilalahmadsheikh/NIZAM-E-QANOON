"""Read-only RAG adapter for the supplied Nizam-e-Qanoon legal library.

This is deliberately retrieval-only.  A retrieved provision is research material,
not an automatically approved authority for the fictional appeal.  A reviewer must
put any proposition used in court into that case's packet before the model can cite it.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
import json
import re
from urllib.parse import urlparse
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen


class LawLibraryUnavailable(RuntimeError):
    """The local corpus service cannot be read; callers must not substitute web law."""


@dataclass(frozen=True)
class LawSource:
    provision_id: str
    instrument_id: str
    title: str
    section: str
    text: str
    source_url: str | None
    source_hash: str
    jurisdiction: str
    status: str
    as_of: str
    notice: str


class LawLibraryRag:
    """Fetch exact, provenance-carrying provision text from one configured corpus only."""

    def __init__(self, base_url: str, timeout_seconds: float = 15) -> None:
        parsed = urlparse(base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc or parsed.username or parsed.password:
            raise ValueError("NQ_LAW_LIBRARY_URL must be an absolute HTTP(S) URL without credentials")
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    async def _get(self, path: str, params: dict[str, object] | None = None) -> dict:
        query = f"?{urlencode(params)}" if params else ""
        try:
            def fetch() -> dict:
                with urlopen(f"{self.base_url}{path}{query}", timeout=self.timeout_seconds) as response:  # nosec B310: base URL is an operator setting
                    return json.load(response)
            payload = await asyncio.to_thread(fetch)
        except (HTTPError, URLError, OSError, TimeoutError, ValueError, json.JSONDecodeError) as exc:
            raise LawLibraryUnavailable("The configured legal corpus is unavailable; no outside law was used.") from exc
        if not isinstance(payload, dict):
            raise LawLibraryUnavailable("The configured legal corpus returned an invalid response.")
        return payload

    async def search(self, query: str, limit: int = 4) -> list[LawSource]:
        query = query.strip()
        if len(query) < 2:
            return []
        if not 1 <= limit <= 10:
            raise ValueError("limit must be between 1 and 10")
        page = await self._get("/v1/law/search", {"q": query, "limit": min(limit * 2, 20)})
        candidates: list[tuple[dict, dict]] = []
        for hit in page.get("items", []):
            if not isinstance(hit, dict) or not isinstance(hit.get("instrument"), dict):
                continue
            for unit in hit.get("units", []):
                if isinstance(unit, dict) and unit.get("id"):
                    candidates.append((hit["instrument"], unit))
                    if len(candidates) == limit:
                        break
            if len(candidates) == limit:
                break
        payloads = await asyncio.gather(*(self._get(f"/v1/law/provisions/{unit['id']}/text") for _, unit in candidates))
        sources: list[LawSource] = []
        for (instrument, unit), payload in zip(candidates, payloads):
            item = payload.get("item")
            if not isinstance(item, dict):
                continue
            # The library serves a unit's words in `nodes` (the unit and its sub-units, in printed order).
            nodes = [node for node in payload.get("nodes") or [] if isinstance(node, dict)]
            text = chr(10).join(" ".join(str(part) for part in (node.get("label") if node.get("depth") else None,
                                                           node.get("text_en") or node.get("text_ur")) if part)
                             for node in nodes if node.get("text_en") or node.get("text_ur"))
            text = text or item.get("text_en") or item.get("text_ur") or ""
            if not isinstance(text, str) or not text.strip():
                continue
            sources.append(LawSource(
                provision_id=str(unit["id"]), instrument_id=str(instrument.get("id", "")), title=str(instrument.get("title") or "Untitled instrument"),
                section=" ".join(part for part in (str(unit.get("kind") or "").title(), str(unit.get("label") or ""), str(unit.get("heading") or "")) if part),
                text=text[:4000], source_url=instrument.get("source_url"), source_hash=str(instrument.get("source_hash") or ""),
                jurisdiction=str(instrument.get("jurisdiction") or ""), status=str(instrument.get("status") or ""),
                as_of=str(payload.get("as_of") or page.get("as_of") or ""), notice=str(payload.get("notice") or page.get("notice") or ""),
            ))
        return sources


NOT_IN_CORPUS = "Not in the corpus, so its wording is not quoted here."


def statute_reference(title: str) -> tuple[str, str | None, list[str]] | None:
    """(law name, year, section numbers) from a packet title such as "Code of Criminal Procedure, 1898, sections 161-162".
    None for anything that is not a statute citation (judgments), which the corpus does not hold."""
    match = re.match(r"^(?P<name>[^,]+), (?P<year>\d{4}), (?:sections?|Articles?) (?P<numbers>.+)$", title.strip())
    if not match:
        return None
    # "(1)" names a sub-section of the same section; "161-162" and "117 and 122" each name both ends.
    numbers = re.findall(r"\d+[A-Z]?", re.sub(r"\([^)]*\)", "", match["numbers"]))
    return re.sub(r"\s+Order$", "", match["name"]), match["year"], numbers


async def quote_statute(library: LawLibraryRag, title: str) -> list[dict[str, str]]:
    """The corpus's own words for each section named in the title. Empty if the title is not a statute."""
    reference = statute_reference(title)
    if not reference:
        return []
    name, year, numbers = reference
    laws = (await library._get("/v1/law/instruments", {"q": name, "limit": 10})).get("items", [])
    law = next((item for item in laws if str(item.get("title", "")).casefold().startswith(name.casefold())
                and str(item.get("year")) == year), None)
    if law is None:
        return []
    found: dict[str, dict] = {}
    after = None
    for _ in range(60):  # section index pages; the largest code here needs about ten
        page = await library._get(f"/v1/law/instruments/{law['id']}/sections", {"limit": 100, **({"after": after} if after else {})})
        for unit in page.get("items", []):
            label = str(unit.get("label", "")).strip(". ")
            if label in numbers and unit.get("kind") in ("section", "article"):
                found.setdefault(label, unit)
        after = page.get("next_cursor")
        if not after or len(found) == len(set(numbers)):
            break
    passages = []
    for number in numbers:
        if number not in found:
            continue
        payload = await library._get(f"/v1/law/provisions/{found[number]['id']}/text")
        text = "\n".join(node.get("text_en") or node.get("text_ur") or "" for node in payload.get("nodes") or []).strip()
        if text:
            passages.append({"section": number, "heading": str(found[number].get("heading") or ""), "text": text,
                             "law": str(law["title"]), "source_url": str(law.get("source_url") or ""), "as_of": str(payload.get("as_of") or "")})
    return passages

