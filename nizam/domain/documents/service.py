"""The document factory's one entry point. The API calls this; it calls the parts."""
from __future__ import annotations

import logging
import threading
from typing import Any, Literal, Mapping

from nizam.domain.documents import pdf
from nizam.domain.documents.catalog import Catalog, Template, category_name, kind_label
from nizam.domain.documents.errors import DocumentError
from nizam.domain.documents.management import Package, TemplateStore, read_package
from nizam.domain.documents.process import ProcessData
from nizam.domain.documents.rendering import render_docx
from nizam.domain.documents.settings import DocumentSettings
from nizam.domain.documents.validation import validate_values

logger = logging.getLogger(__name__)

DOCX_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
PDF_TYPE = "application/pdf"


class DocumentService:
    def __init__(self, settings: DocumentSettings | None = None):
        self.settings = settings or DocumentSettings.from_env()
        data_dir = self.settings.data_dir
        self.catalog = Catalog(data_dir)
        self.process = ProcessData(data_dir)
        self.store = TemplateStore(data_dir, self.catalog)
        self._pdf_slots = threading.BoundedSemaphore(self.settings.pdf_workers)

    # -- what is served: approved templates only, unless drafts are allowed for local testing

    def served(self) -> list[Template]:
        allowed = {"approved", "draft"} if self.settings.allow_drafts else {"approved"}
        return [t for t in self.catalog.all() if t.status in allowed]

    def get(self, template_id: str) -> Template:
        for template in self.served():
            if template.id == template_id:
                return template
        # The same answer for "does not exist" and "not approved".
        raise DocumentError("not_found", "No such template.", status=404)

    @property
    def pdf_available(self) -> bool:
        return pdf.find_soffice() is not None

    def categories(self) -> list[dict]:
        counts: dict[str, int] = {}
        for template in self.served():
            counts[template.category] = counts.get(template.category, 0) + 1
        return [{"id": key, "name": category_name(key), "count": n, "icon": self.catalog.category_icon(key)}
                for key, n in sorted(counts.items(), key=self._place)]

    def _place(self, item: tuple[str, int]) -> tuple[int, str]:
        order = self.catalog.category_order()
        return (order.get(item[0], len(order)), item[0])

    def search(self, category: str | None, q: str | None) -> list[Template]:
        words = (q or "").lower().replace("’", "'").split()
        found = []
        for template in self.served():
            meta = template.meta
            text = " ".join([meta["title"], meta["purpose"], *meta["keywords"], category_name(template.category),
                             kind_label(template.document_kind)]).lower().replace("’", "'")
            if category and template.category != category:
                continue
            if all(w in text for w in words):
                found.append(template)
        # Matches in the title come first; a browser with nothing typed meets the most needed categories first (D-468).
        order = self.catalog.category_order() if not words else {}
        found.sort(key=lambda t: (not any(w in t.meta["title"].lower() for w in words),
                                  order.get(t.category, len(order)), t.meta["title"]))
        return found

    # -- fill

    def render(self, template: Template, values: Mapping[str, Any], fmt: Literal["docx", "pdf"],
               estamp_margin: bool = False, top_margin_mm: float | None = None,
               paper_size: str | None = None) -> tuple[bytes, str]:
        errors = validate_values(template.meta["fields"], values)
        if errors:
            raise DocumentError("validation_failed", "Some fields need attention.", errors)
        page = None
        if paper_size is not None:
            size = self.process.paper_sizes().get(paper_size)
            if size is None:
                raise DocumentError("validation_failed", "Some fields need attention.",
                                    [{"field": "paper_size", "message": "Choose one of the offered paper sizes."}])
            page = (size["width_mm"], size["height_mm"])
        margin = top_margin_mm
        if margin is None and estamp_margin:
            margin = template.meta["layout"]["estamp_top_margin_mm"]
        try:
            data = render_docx(template.docx, template.meta, values, top_margin_mm=margin, page_size_mm=page)
        except Exception as error:                                           # noqa: BLE001
            # Only the kind of error is logged, and the cause is not chained: a message or a traceback could
            # carry what the user typed.
            logger.error("render failed: %s", type(error).__name__)
            raise DocumentError("render_failed", "The document could not be made.", status=500) from None
        if fmt == "docx":
            return data, DOCX_TYPE
        try:
            with self._pdf_slots:
                return pdf.convert_bytes(data), PDF_TYPE
        except pdf.PdfUnavailable:
            raise DocumentError("pdf_unavailable", "PDF output is not available. Download the Word file.",
                                status=503) from None
        except Exception as error:                                           # noqa: BLE001
            logger.error("PDF conversion failed: %s", type(error).__name__)
            raise DocumentError("pdf_failed", "The PDF could not be made. Download the Word file.",
                                status=503) from None

    def preview(self, template: Template, values: Mapping[str, Any], estamp_margin: bool = False,
                top_margin_mm: float | None = None, paper_size: str | None = None) -> tuple[list[bytes], int]:
        """The filled document as page images, so it can be read on any phone without another app."""
        data, _ = self.render(template, values, "pdf", estamp_margin, top_margin_mm, paper_size)
        try:
            return pdf.page_images(data)
        except Exception as error:                                           # noqa: BLE001
            logger.error("preview failed: %s", type(error).__name__)
            raise DocumentError("preview_unavailable", "A preview is not available. Download the Word file.",
                                status=503) from None

    def checklist(self, template: Template, province: str) -> dict:
        return self.process.checklist(template, province)

    def before_you_start(self, template: Template) -> str | None:
        """what is known about the receiving office's own requirement ("NADRA lists only an application"), or None"""
        for step in self.process.checklist(template, "punjab")["steps"]:
            if step["id"] == "before":
                return step["detail"] if step["status"] == "sourced" else None
        return None

    # -- management (every call is guarded by the API's token check)

    def all_templates(self) -> list[Template]:
        return self.catalog.all()

    def read_upload(self, raw: bytes, filename: str, form: Mapping[str, Any] | None = None) -> Package:
        return read_package(raw, filename, form, self.settings.data_dir / "schema" / "template.json")

    def install(self, package: Package, replace: bool = False) -> Template:
        return self.store.install(package, replace)

    def review(self, template_id: str, status: str, reviewer: str | None, note: str | None) -> Template:
        return self.store.set_review(template_id, status, reviewer, note)

    def remove(self, template_id: str) -> None:
        self.store.remove(template_id)
