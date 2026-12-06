"""Configuration of the document factory, read from environment variables (see .env.example)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

# nizam/domain/documents/settings.py -> repository root is three levels above the package folder
DEFAULT_DATA_DIR = Path(__file__).resolve().parents[3] / "data" / "documents"


def _flag(value: str | None, default: bool = False) -> bool:
    if value is None or value.strip() == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _int(value: str | None, default: int) -> int:
    try:
        return int(value) if value not in (None, "") else default
    except ValueError:
        return default


@dataclass(frozen=True)
class DocumentSettings:
    data_dir: Path = DEFAULT_DATA_DIR
    # Unreviewed (draft) templates are served only when this is on: local testing and demos.
    allow_drafts: bool = False
    # Management (upload, approve, remove) is off unless a token is set. The token is never logged or returned.
    admin_token: str | None = None
    # LibreOffice conversions that may run at once.
    pdf_workers: int = 2
    # Largest JSON body a render request may carry.
    max_body_bytes: int = 200_000
    # Largest template upload (.docx or .zip package).
    max_upload_bytes: int = 5_000_000

    @property
    def management_enabled(self) -> bool:
        return bool(self.admin_token)

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "DocumentSettings":
        env = os.environ if env is None else env
        folder = env.get("NIZAM_DOCUMENTS_DIR")
        token = (env.get("NIZAM_DOCUMENTS_ADMIN_TOKEN") or "").strip()
        return cls(
            data_dir=Path(folder) if folder else DEFAULT_DATA_DIR,
            allow_drafts=_flag(env.get("NIZAM_DOCUMENTS_ALLOW_DRAFTS")),
            admin_token=token or None,
            pdf_workers=max(1, _int(env.get("NIZAM_DOCUMENTS_PDF_WORKERS"), 2)),
            max_body_bytes=_int(env.get("NIZAM_DOCUMENTS_MAX_BODY_BYTES"), 200_000),
            max_upload_bytes=_int(env.get("NIZAM_DOCUMENTS_MAX_UPLOAD_BYTES"), 5_000_000),
        )
