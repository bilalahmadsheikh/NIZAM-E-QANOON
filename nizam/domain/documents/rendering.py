"""Fill a template.docx with values. Nothing is written to disk."""
from __future__ import annotations

import io
import re
from datetime import date
from pathlib import Path
from typing import Any, Mapping

from docx.shared import Emu, Mm
from docxtpl import DocxTemplate
from jinja2.sandbox import SandboxedEnvironment

# Control characters that are not allowed inside a Word XML document.
_ILLEGAL_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff￾￿]")


def _display(value: Any, field_type: str) -> str:
    if field_type == "date":
        return date.fromisoformat(str(value).strip()).strftime("%d-%m-%Y")
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    text = _ILLEGAL_XML.sub("", str(value))
    if field_type == "multiline":
        return text.replace("\r\n", "\n").replace("\r", "\n").strip()
    return " ".join(text.split())


def build_context(meta: Mapping[str, Any], values: Mapping[str, Any]) -> dict[str, str]:
    """Empty fields print as the original dotted line so they can be completed by hand."""
    context = {}
    for item in meta["fields"]:
        value = values.get(item["key"])
        empty = value is None or str(value).strip() == ""
        context[item["key"]] = meta["blank_text"] if empty else _display(value, item["type"])
    return context


def placeholders(template: Path | bytes) -> set[str]:
    """The variable names a template uses (``{{ name }}``), read without rendering."""
    source = io.BytesIO(template) if isinstance(template, bytes) else template
    return set(DocxTemplate(source).get_undeclared_template_variables(SandboxedEnvironment(autoescape=True)))


def render_docx(
    template: Path | bytes,
    meta: Mapping[str, Any],
    values: Mapping[str, Any],
    top_margin_mm: float | None = None,
    page_size_mm: tuple[float, float] | None = None,
) -> bytes:
    """Return the filled document.

    top_margin_mm leaves that much room at the top of the first page only, for the printed header of e-stamp
    paper. Later pages keep the normal margin. page_size_mm (width, height) sets the paper every section is
    laid out and printed on; margins are kept, so the wording reflows without changing.
    """
    document = DocxTemplate(io.BytesIO(template) if isinstance(template, bytes) else template)
    # autoescape: user text is data, never markup or template code.
    document.render(build_context(meta, values), SandboxedEnvironment(autoescape=True))
    if page_size_mm is not None:
        for section in document.docx.sections:
            section.page_width, section.page_height = Mm(page_size_mm[0]), Mm(page_size_mm[1])
    if top_margin_mm is not None:
        normal = document.docx.sections[0].top_margin or Emu(0)
        extra = int(Mm(top_margin_mm)) - int(normal)
        if extra > 0 and document.docx.paragraphs:
            first = document.docx.paragraphs[0].paragraph_format
            first.space_before = Emu(int(first.space_before or 0) + extra)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()
