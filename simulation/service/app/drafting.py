"""Draft the guided case form from an uploaded case file (judgment, brief, FIR summary), for the user to review.

- The file is read in memory and never stored; only the form the user later confirms becomes a case (cases.py).
- Facts are always verbatim paragraphs of the file: the model (if used) only picks paragraph numbers and names them.
- Proposed issues, grounds and evidentiary limits are drafts marked for the user to check; nothing is accepted
  without the user submitting the form.
- Local-only: a client's case file is never sent to a cloud model. With the Google provider configured the draft is
  built by the deterministic heuristics alone.
"""
from __future__ import annotations

import io
import re
import zipfile
from typing import Literal
from xml.etree import ElementTree

from pydantic import BaseModel, Field

from .llm import LLMClient, LLMUnavailable
from .monitoring import ExecutionMonitor
from .register import _words

MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_PARAGRAPHS = 60
GENERATION = {"temperature": 0, "seed": 7, "num_predict": 600}
HEADINGS = {
    "facts": re.compile(r"\b(facts?|background|prosecution case|brief facts|record)\b", re.I),
    "grounds": re.compile(r"\b(grounds?(?: of appeal)?|contentions? of (?:the )?appellant|appellant'?s? (?:case|arguments?))\b", re.I),
    "finding": re.compile(r"\b(trial (?:court )?(?:finding|judgment)|conviction|impugned judgment|sentence)\b", re.I),
    "state": re.compile(r"\b(state(?:'s)? (?:position|case|arguments?)|respondent'?s? (?:case|arguments?)|prosecution'?s? arguments?)\b", re.I),
}


class DraftRequest(BaseModel):
    filename: str = Field(min_length=1, max_length=260)
    content_base64: str = Field(min_length=1, max_length=MAX_FILE_BYTES * 4 // 3 + 16)


class DraftFact(BaseModel):
    key: str = Field(max_length=30)
    paragraphs: list[int] = Field(min_length=1, max_length=3)


class DraftIssue(BaseModel):
    question: str = Field(max_length=400)
    fact_keys: list[str] = Field(default=[], max_length=6)
    evidentiary_limits: list[str] = Field(default=[], max_length=3)


class CaseDraftData(BaseModel):
    title: str = Field(default="", max_length=120)
    facts: list[DraftFact] = Field(default=[], max_length=14)
    issues: list[DraftIssue] = Field(default=[], max_length=5)


class CaseDraft(BaseModel):
    form: dict
    method: Literal["model", "heuristic"]
    notes: list[str]
    paragraph_count: int


class UnreadableFile(ValueError):
    pass


def extract_text(filename: str, data: bytes) -> str:
    if len(data) > MAX_FILE_BYTES: raise UnreadableFile("the file is larger than 5 MB")
    suffix = filename.rsplit(".", 1)[-1].casefold() if "." in filename else ""
    if suffix in ("txt", "md"):
        for encoding in ("utf-8-sig", "utf-16", "cp1252"):
            try: return data.decode(encoding)
            except UnicodeDecodeError: continue
        raise UnreadableFile("the text file's encoding was not recognised")
    if suffix == "pdf":
        try: from pypdf import PdfReader
        except ImportError as exc: raise UnreadableFile("PDF reading needs the pypdf package (pip install pypdf)") from exc
        try: text = "\n\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(data)).pages)
        except Exception as exc: raise UnreadableFile(f"the PDF could not be read: {type(exc).__name__}") from exc
        if not text.strip(): raise UnreadableFile("the PDF has no text layer (a scan); type the facts into the form instead")
        return text
    if suffix == "docx":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive: root = ElementTree.fromstring(archive.read("word/document.xml"))
        except (zipfile.BadZipFile, KeyError, ElementTree.ParseError) as exc: raise UnreadableFile("the Word file could not be read") from exc
        namespace = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        return "\n\n".join("".join(node.text or "" for node in paragraph.iter(f"{namespace}t")) for paragraph in root.iter(f"{namespace}p"))
    raise UnreadableFile("upload a .txt, .md, .pdf or .docx file")


def paragraphs_of(text: str) -> list[str]:
    """Paragraphs (blank-line separated, or one per line for list-like files), whitespace-normalised."""
    blocks = [block for block in re.split(r"\n\s*\n", text.replace("\r\n", "\n")) if block.strip()]
    if len(blocks) <= 3: blocks = [line for line in text.splitlines() if line.strip()]
    result = []
    for block in blocks:
        clean = " ".join(block.split())
        clean = re.sub(r"^(?:\d+[.)]|[-*•]|\(\w\))\s+", "", clean)
        if clean: result.append(clean[:1200])
    return result[:MAX_PARAGRAPHS]


def _is_heading(paragraph: str) -> bool:
    return len(paragraph) <= 60 and (paragraph.endswith(":") or paragraph.startswith("#") or paragraph.isupper() or not re.search(r"[.?!]$", paragraph))


def sections_of(paragraphs: list[str]) -> dict[str, list[int]]:
    """Paragraph indices under each recognised heading. Text before the first recognised heading is the preamble (court,
    title); a file with no recognised headings is read as facts throughout."""
    sections: dict[str, list[int]] = {name: [] for name in HEADINGS}; current: str | None = None; preamble: list[int] = []
    for index, paragraph in enumerate(paragraphs):
        if _is_heading(paragraph):
            label = paragraph.strip("#: ").strip()
            matched = next((name for name, pattern in HEADINGS.items() if pattern.search(label)), None)
            if matched: current = matched
            continue
        if len(paragraph) < 25: continue
        if current is None: preamble.append(index)
        else: sections[current].append(index)
    if not any(sections.values()): sections["facts"] = preamble
    return sections


def _title(paragraphs: list[str]) -> str:
    return next((paragraph.strip("#: ") for paragraph in paragraphs[:6] if re.search(r"\bv(?:s)?\.?\s", paragraph) and len(paragraph) <= 120),
                next((paragraph.strip("#: ") for paragraph in paragraphs[:3] if _is_heading(paragraph) and not any(p.search(paragraph) for p in HEADINGS.values())), ""))


def _key(text: str, taken: set[str]) -> str:
    words = [word for word in re.findall(r"[a-z]+", text.casefold()) if len(word) > 3 and word in _words(text)][:2]
    base = "_".join(words)[:24] or "fact"
    if not re.match(r"[a-z]", base): base = "fact"
    candidate, number = base, 2
    while candidate in taken or len(candidate) < 2: candidate = f"{base}_{number}"; number += 1
    return candidate


def heuristic_draft(paragraphs: list[str], filename: str) -> dict:
    sections = sections_of(paragraphs)
    title = _title(paragraphs)
    fact_indices = sections["facts"][:14] or list(range(min(len(paragraphs), 10)))
    taken: set[str] = set(); facts = []
    for index in fact_indices:
        key = _key(paragraphs[index], taken); taken.add(key); facts.append({"key": key, "text": paragraphs[index]})
    grounds = [paragraphs[index] for index in sections["grounds"]][:8]
    fact_words = {fact["key"]: _words(fact["text"]) for fact in facts}
    issues = []
    issue_ids: set[str] = {"relief"}
    for ground in grounds[:5]:
        ranked = sorted(fact_words, key=lambda key: len(fact_words[key] & _words(ground)), reverse=True)
        issue_id = _key(ground, issue_ids); issue_ids.add(issue_id)
        issues.append({"id": issue_id, "question": f"Is the following ground made out on the record: {ground.rstrip('.')}?"[:400],
                       "record_keys": [key for key in ranked[:2] if fact_words[key] & _words(ground)] or ranked[:1],
                       "evidentiary_limits": [], "authority_ids": [], "material": True})
    parties = re.search(r"(?:^|:\s*)([A-Z][^:]{1,78}?)\s+v(?:s)?\.?\s+(.{2,80}?)\s*(?:\(|$)", title)
    return {
        "title": (title or filename.rsplit(".", 1)[0].replace("_", " "))[:120],
        **({"appellant": parties.group(1).strip(), "respondent": parties.group(2).strip()} if parties else {}),
        "summary": " ".join(paragraphs[index] for index in fact_indices[:2])[:1500],
        "facts": facts,
        "trial_finding": " ".join(paragraphs[index] for index in sections["finding"][:2])[:1500],
        "grounds": grounds,
        "state_position": " ".join(paragraphs[index] for index in sections["state"][:2])[:1500],
        "issues": issues,
        "state_arguments": [],
        "source": "upload",
    }


async def draft_case(client: LLMClient, monitor: ExecutionMonitor, system_prompt: str, request_filename: str, data: bytes) -> CaseDraft:
    text = extract_text(request_filename, data)
    paragraphs = paragraphs_of(text)
    if len(paragraphs) < 2: raise UnreadableFile("the file has too little text to draft a case from")
    form = heuristic_draft(paragraphs, request_filename)
    notes = ["Every fact is quoted from your file; check each one and delete anything not agreed on the record.",
             "Write the evidentiary limits for each issue yourself: they are what the record cannot prove, and they decide issues in the hearing.",
             "Add at least one State argument per material issue, and choose authorities only from the official catalogue."]
    method: Literal["model", "heuristic"] = "heuristic"
    if client.provider == "google":
        notes.insert(0, "Drafted without a model: a case file is never sent to the cloud model. Use the local model for a fuller draft.")
    elif client.mode == "live":
        payload = {"task": "draft_case", "paragraphs": [{"n": number, "text": paragraph} for number, paragraph in enumerate(paragraphs, 1)],
                   "generation": GENERATION,
                   "mandatory_action": ("From the numbered paragraphs of a case file, return: a short title; facts as up to 14 entries, each a "
                                        "short snake_case key and the paragraph numbers that state that fact; and up to 5 disputed appellate "
                                        "issues, each a neutral question, the fact keys it rests on, and what the record cannot prove on it. "
                                        "Use only what the paragraphs say.")}
        try:
            result = await client.generate(system_prompt, payload, CaseDraftData)
            drafted = CaseDraftData.model_validate(result.data)
            facts, taken, used = [], set(), set()
            for fact in drafted.facts:
                numbers = [number for number in dict.fromkeys(fact.paragraphs) if 1 <= number <= len(paragraphs) and number not in used]
                key = re.sub(r"[^a-z0-9_]", "_", fact.key.casefold()).strip("_")[:30]
                if not numbers or not re.fullmatch(r"[a-z][a-z0-9_]{1,30}", key) or key in taken: continue  # each paragraph is one fact, once
                taken.add(key); used.update(numbers); facts.append({"key": key, "text": " ".join(paragraphs[number - 1] for number in numbers)[:1200]})
            if len(facts) >= 2:
                form["facts"] = facts
                words = {fact["key"]: _words(fact["text"]) for fact in facts}

                def keys_for(issue: DraftIssue) -> list[str]:
                    # The model's fact keys plus the fact sharing most words with the question (small models under-link).
                    best = max(words, key=lambda key: len(words[key] & _words(issue.question)))
                    return list(dict.fromkeys([key for key in issue.fact_keys if key in taken] + [best]))[:6]

                # Evidentiary limits decide issues in the hearing, so they are never pre-filled from a model's proposal: a
                # small model can invert the record ("the record does not show ...") and the user would inherit the error.
                form["issues"] = [{"question": issue.question.strip(), "record_keys": keys_for(issue), "evidentiary_limits": [],
                                   "authority_ids": [], "material": True}
                                  for issue in drafted.issues if len(issue.question.strip()) >= 10] or form["issues"]
                if drafted.title.strip(): form["title"] = drafted.title.strip()[:120]
                method = "model"
                notes.insert(0, "Drafted with the local model: the issues are its proposals; the facts are your file's own words. Evidentiary limits are left for you to write.")
        except (LLMUnavailable, ValueError) as exc:
            monitor.record("cases.draft.model_failed", error=f"{type(exc).__name__}: {exc}")
            notes.insert(0, "The local model could not draft this file, so the draft is from the file's headings alone.")
    monitor.record("cases.drafted", method=method, paragraphs=len(paragraphs), facts=len(form["facts"]), issues=len(form["issues"]))
    return CaseDraft(form=form, method=method, notes=notes, paragraph_count=len(paragraphs))
