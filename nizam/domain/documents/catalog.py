"""Read template packs from the data folder. There is no database: the files are the source of truth."""
from __future__ import annotations

import json
import logging
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import yaml

logger = logging.getLogger(__name__)

LAWYER_NOTICE = ("This document is usually drafted, signed and filed by an advocate. "
                 "Use it as a draft and have it reviewed.")


@dataclass(frozen=True)
class Template:
    folder: Path
    meta: dict

    @property
    def id(self) -> str:
        return self.meta["id"]

    @property
    def category(self) -> str:
        return self.meta["category"]

    @property
    def status(self) -> str:
        return self.meta["review"]["status"]

    @property
    def document_kind(self) -> str:
        return self.meta.get("document_kind", "form")

    @property
    def needs_lawyer(self) -> bool:
        return bool(self.meta.get("needs_lawyer", False))

    @property
    def area(self) -> str | None:
        """the one province or territory whose law the paper is written for; None for a paper good anywhere (D-473)"""
        return self.meta.get("area")

    @property
    def lawyer_notice(self) -> str | None:
        """Shown before the form, so the user knows the document is normally an advocate's work."""
        return LAWYER_NOTICE if self.needs_lawyer else None

    @property
    def docx(self) -> Path:
        return self.folder / "template.docx"

    def sample(self) -> dict:
        return json.loads((self.folder / "sample.json").read_text(encoding="utf-8"))


def category_name(category_id: str) -> str:
    """Display name from the folder name: banking_and_finance -> Banking & Finance."""
    words = category_id.replace("-", "_").replace("_and_", "_&_").split("_")
    return " ".join(w if w == "&" else w.capitalize() for w in words)


def kind_label(kind: str) -> str:
    return kind.replace("_", " ")


class Catalog:
    """Templates under ``<data_dir>/templates/<category>/<id>/``.

    The folder is the interface for adding and changing documents, so a change must show without a restart. The
    parsed list is kept until a template file's size or modification time changes, or one is added or removed.
    """

    def __init__(self, data_dir: Path):
        self.data_dir = Path(data_dir)
        self._lock = threading.Lock()
        self._signature: tuple | None = None
        self._templates: list[Template] = []
        self._looked = float("-inf")

    @property
    def templates_dir(self) -> Path:
        return self.data_dir / "templates"

    def _paths(self) -> list[Path]:
        return sorted(self.templates_dir.glob("*/*/template.json"))

    @staticmethod
    def _stamp(path: Path) -> tuple:
        try:
            a, b = path.stat(), (path.parent / "template.docx").stat()
            return (str(path), a.st_mtime_ns, a.st_size, b.st_mtime_ns, b.st_size)
        except OSError:
            return (str(path), None)

    # looking at 88 files for a change took 0.4 s on a mounted drive, and one message to the assistant looks several times
    LOOK_EVERY_S = 1.0

    def all(self) -> list[Template]:
        with self._lock:
            if time.monotonic() - self._looked < self.LOOK_EVERY_S:
                return list(self._templates)
        paths = self._paths()
        signature = tuple(self._stamp(p) for p in paths)
        with self._lock:
            if signature == self._signature:
                self._looked = time.monotonic()
                return list(self._templates)
            found = []
            for meta_path in paths:
                try:
                    meta = json.loads(meta_path.read_text(encoding="utf-8"))
                    template = Template(meta_path.parent, meta)
                    template.id, template.category, template.status, meta["fields"]
                except (OSError, ValueError, KeyError, TypeError):
                    logger.warning("skipping unreadable template metadata: %s", meta_path)
                    continue
                if template.docx.exists():
                    found.append(template)
            self._signature, self._templates, self._looked = signature, found, time.monotonic()
            return list(found)

    def changed(self) -> None:
        """a template was installed, reviewed or removed here: look again at once"""
        self._looked = float("-inf")

    def _category_details(self) -> dict:
        try:
            details = (yaml.safe_load((self.data_dir / "categories.yaml").read_text(encoding="utf-8")) or {}).get("categories")
            return details if isinstance(details, dict) else {}
        except (OSError, yaml.YAMLError, AttributeError):
            return {}

    def category_icon(self, category_id: str) -> str:
        entry = self._category_details().get(category_id)
        return str((entry.get("icon") if isinstance(entry, dict) else None) or "folder")

    def category_order(self) -> dict[str, int]:
        """the order categories.yaml lists them in (D-468); one it does not name comes after, by its id"""
        return {str(key): n for n, key in enumerate(self._category_details())}

    def get(self, template_id: str) -> Template | None:
        # Looked up by comparison, never by building a path from the request.
        return next((t for t in self.all() if t.id == template_id), None)
