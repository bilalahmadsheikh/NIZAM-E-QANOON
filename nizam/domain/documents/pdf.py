"""DOCX to PDF with LibreOffice headless."""
from __future__ import annotations

import atexit
import logging
import os
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path

from docx import Document

logger = logging.getLogger(__name__)

_WINDOWS_DEFAULTS = (
    r"C:\Program Files\LibreOffice\program\soffice.com",
    r"C:\Program Files\LibreOffice\program\soffice.exe",
)


class PdfUnavailable(RuntimeError):
    pass


def find_soffice() -> str | None:
    """SOFFICE_PATH, then PATH, then the usual Windows install folder."""
    configured = os.environ.get("SOFFICE_PATH")
    if configured:
        return configured if Path(configured).exists() else None
    return shutil.which("soffice") or next((p for p in _WINDOWS_DEFAULTS if Path(p).exists()), None)


def _long(path: Path) -> str:
    # LibreOffice nests deeply: without this prefix Windows cannot handle paths past 260 characters.
    return f"\\\\?\\{path.resolve()}" if os.name == "nt" else str(path)


def _remove(folder: Path) -> None:
    """Delete a working folder, retrying while Windows still holds a handle."""
    target = _long(folder)
    for attempt in range(10):
        shutil.rmtree(target, ignore_errors=True)
        if not folder.exists():
            return
        time.sleep(0.2 * (attempt + 1))
    logger.error("could not delete temporary folder %s", folder)


def _run(soffice: str, profile: Path, docx: Path, out_dir: Path) -> None:
    subprocess.run(
        [soffice, f"-env:UserInstallation={profile.as_uri()}", "--headless",
         "--convert-to", "pdf", "--outdir", str(out_dir), str(docx)],
        capture_output=True, check=True, timeout=180,
    )


_base_lock = threading.Lock()
_base: Path | None = None


def _base_profile(soffice: str) -> Path | None:
    """A ready-made LibreOffice profile, built once from a blank page.

    Starting from a copy of it is much faster than letting LibreOffice build a profile for every
    request. It never sees a user's document: only copies of it do, and those are deleted.
    """
    global _base
    with _base_lock:
        if _base is not None and os.path.isdir(_long(_base)):
            return _base
        folder = Path(tempfile.mkdtemp(prefix="lo-base-"))
        try:
            blank = folder / "blank.docx"
            Document().save(blank)
            _run(soffice, folder / "profile", blank, folder)
        except (OSError, subprocess.SubprocessError):
            logger.warning("could not prepare a LibreOffice profile; conversions will be slower")
            _remove(folder)
            return None
        atexit.register(_remove, folder)
        _base = folder / "profile"
        return _base


def docx_to_pdf(docx: Path, out_dir: Path) -> Path:
    """Convert one file. A private profile per call lets conversions run side by side."""
    soffice = find_soffice()
    if soffice is None:
        raise PdfUnavailable("LibreOffice was not found")
    out_dir.mkdir(parents=True, exist_ok=True)
    base = _base_profile(soffice)
    profile = Path(tempfile.mkdtemp(prefix="lo-profile-"))
    try:
        if base is not None:
            shutil.copytree(_long(base), _long(profile), dirs_exist_ok=True)
        _run(soffice, profile, docx, out_dir)
    finally:
        _remove(profile)
    pdf = out_dir / f"{docx.stem}.pdf"
    if not pdf.exists():
        raise RuntimeError("LibreOffice produced no PDF")
    return pdf


def page_images(pdf: bytes, dpi: int = 110, max_pages: int = 12) -> tuple[list[bytes], int]:
    """The first pages of a PDF as PNG images, and how many pages it has. Nothing touches the disk."""
    try:
        import pymupdf
    except ImportError:
        raise PdfUnavailable("PyMuPDF is not installed") from None
    with pymupdf.open(stream=pdf, filetype="pdf") as document:
        shown = min(len(document), max_pages)
        return [document[n].get_pixmap(dpi=dpi).tobytes("png") for n in range(shown)], len(document)


def convert_bytes(docx: bytes) -> bytes:
    """Convert a filled document held in memory. It exists on disk only for the conversion, under
    a fixed name, and is deleted before returning."""
    work = Path(tempfile.mkdtemp(prefix="render-"))
    try:
        source = work / "document.docx"
        source.write_bytes(docx)
        return docx_to_pdf(source, work).read_bytes()
    finally:
        _remove(work)
