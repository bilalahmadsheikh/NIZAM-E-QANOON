"""Add, replace, review and remove template packs without a code change.

What arrives is checked, never trusted:

* A package is a ``.docx`` (a template with ``{{ placeholders }}``) or a ``.zip`` holding ``template.docx`` and
  ``template.json`` (and optionally ``sample.json`` and ``process.yaml``). Members are read by name, never extracted.
* Whatever its content says, an uploaded template arrives with ``review.status = "draft"``. Only ``set_review``
  changes that, and a replaced template goes back to draft (an approval covered the old wording).
* A change is written to a staging folder and moved into place, and what it replaces or removes is moved to
  ``_backups/``, not deleted.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import secrets
import shutil
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping
from zoneinfo import ZoneInfo

import jsonschema
import yaml

from nizam.domain.documents.catalog import Catalog, Template
from nizam.domain.documents.errors import DocumentError
from nizam.domain.documents.rendering import placeholders, render_docx
from nizam.domain.documents.validation import DEFAULT_VALIDATION, MAX_PATTERN_LENGTH, validate_values

ID = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
CATEGORY = re.compile(r"^[a-z][a-z0-9]*(_[a-z0-9]+)*$")
PROFILE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
KEY = re.compile(r"\{\{\s*([a-z][a-z0-9_]*)")
REVIEW_STATUSES = ("draft", "approved", "rejected")
KINDS = ("affidavit", "declaration_undertaking", "agreement", "application_or_letter", "legal_notice",
         "petition_or_pleading", "complaint", "form")
DEFAULT_BLANK = "........................"
DEFAULT_ESTAMP_MM = 90
MAX_UNPACKED = 60_000_000          # a .docx is a zip: refuse one that would unpack to more than this
MAX_MEMBERS = 2_000
# A Word file may point at a template or an object elsewhere. Those would be fetched by whoever opens the file.
_RISKY_RELATION = re.compile(r"/(attachedTemplate|oleObject|subDocument|frame)\"", re.I)


class PackageError(DocumentError):
    """A template package or a management request was refused. ``status`` is the HTTP status the API uses."""


@dataclass
class Package:
    meta: dict
    docx: bytes
    sample: dict
    process: dict | None = None
    warnings: list[str] = field(default_factory=list)


def _today() -> str:
    return datetime.now(ZoneInfo("Asia/Karachi")).date().isoformat()


def _json_bytes(value: Any) -> bytes:
    return (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def _humanise(key: str) -> str:
    return key.replace("_", " ").strip().capitalize()


def _guess_type(key: str) -> str:
    if "cnic" in key:
        return "cnic"
    if any(word in key for word in ("phone", "mobile", "cell")):
        return "phone"
    if key.endswith("date") or key.startswith("date_") or key.endswith("_dob"):
        return "date"
    return "text"


def _field_for(key: str) -> dict:
    kind = _guess_type(key)
    return {"key": key, "label": _humanise(key), "type": kind, "required": True,
            "validation": dict(DEFAULT_VALIDATION.get(kind, {}))}


def _sample_value(field_def: Mapping[str, Any]) -> str:
    return {"cnic": "12345-1234567-1", "phone": "03001234567", "date": "2026-01-01", "number": "1",
            "multiline": "First line\nSecond line"}.get(field_def["type"], "Sample text")


# --- reading a package ------------------------------------------------------------------------------------------

def _check_zip(archive: zipfile.ZipFile) -> None:
    members = archive.infolist()
    if len(members) > MAX_MEMBERS or sum(m.file_size for m in members) > MAX_UNPACKED:
        raise PackageError("package_too_large", "The file unpacks to more than is allowed.")


def _check_docx(raw: bytes) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            _check_zip(archive)
            names = archive.namelist()
            if any("vbaproject" in n.lower() or "activex" in n.lower() for n in names):
                raise PackageError("macros_not_allowed", "Word files with macros or ActiveX controls are refused.")
            for name in names:
                if not name.endswith(".rels"):
                    continue
                text = archive.read(name).decode("utf-8", "replace")
                for relation in re.findall(r"<Relationship\b[^>]*>", text):
                    if 'TargetMode="External"' in relation and _RISKY_RELATION.search(relation):
                        raise PackageError("external_content", "The file links to an external template or object.")
    except zipfile.BadZipFile:
        raise PackageError("not_a_package", "The file is not a Word (.docx) file.") from None


def _read_member(archive: zipfile.ZipFile, name: str, limit: int = 2_000_000) -> bytes | None:
    try:
        info = archive.getinfo(name)
    except KeyError:
        return None
    if info.file_size > limit and name != "template.docx":
        raise PackageError("package_too_large", f"{name} is too large.")
    return archive.read(name)


def _load_json(raw: bytes, name: str) -> Any:
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise PackageError("invalid_json", f"{name} is not valid JSON.") from None


def _order(raw: bytes, keys: set[str]) -> list[str]:
    """Placeholder names in the order they first appear in the document, the rest alphabetically after them."""
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            text = archive.read("word/document.xml").decode("utf-8", "replace")
    except (KeyError, zipfile.BadZipFile):
        text = ""
    seen: list[str] = []
    for key in KEY.findall(text):
        if key in keys and key not in seen:
            seen.append(key)
    return seen + sorted(keys - set(seen))


def read_package(raw: bytes, filename: str, form: Mapping[str, Any] | None = None,
                 schema_path: Path | None = None) -> Package:
    """Turn an uploaded file (and the form's metadata, for a bare .docx) into a checked Package.

    Raises PackageError. Nothing is written here.
    """
    form = dict(form or {})
    sample: dict | None = None
    process: dict | None = None
    try:
        archive = zipfile.ZipFile(io.BytesIO(raw))
    except zipfile.BadZipFile:
        raise PackageError("not_a_package", "Upload a Word (.docx) file or a .zip template package.") from None
    with archive:
        _check_zip(archive)
        names = set(archive.namelist())
        if "word/document.xml" in names:
            docx, supplied = raw, None
        elif {"template.docx", "template.json"} <= names:
            docx = _read_member(archive, "template.docx") or b""
            supplied = _load_json(_read_member(archive, "template.json") or b"", "template.json")
            if not isinstance(supplied, dict):
                raise PackageError("invalid_json", "template.json must be an object.")
            if (extra := _read_member(archive, "sample.json")) is not None:
                sample = _load_json(extra, "sample.json")
            if (extra := _read_member(archive, "process.yaml")) is not None:
                try:
                    process = yaml.safe_load(extra.decode("utf-8"))
                except (UnicodeDecodeError, yaml.YAMLError):
                    raise PackageError("invalid_yaml", "process.yaml is not valid YAML.") from None
        else:
            raise PackageError("not_a_package", "The .zip must hold template.docx and template.json.")
    _check_docx(docx)
    try:
        used = placeholders(docx)
    except Exception:                                                        # noqa: BLE001
        raise PackageError("unreadable_docx", "The Word file could not be read as a template.") from None

    digest = hashlib.sha256(docx).hexdigest()
    source_file = re.sub(r"[^A-Za-z0-9._ -]", "_", Path(filename or "upload").name)[:120] or "upload"
    if supplied is None:
        meta = _meta_from_form(form, used, docx, source_file, digest)
    else:
        meta = supplied
        meta["review"] = {"status": "draft", "reviewed_by": None, "reviewed_on": None, "note": None, "edited": False}
        meta["source"] = {**(meta.get("source") if isinstance(meta.get("source"), dict) else {}),
                          "file": source_file, "sha256": digest}
        meta["source"].setdefault("origin", "Uploaded through the document management API")
        meta["source"].setdefault("licence", "unknown")
    if form.get("profile") and process is None:
        process = {"profile": form["profile"]}
    warnings = _check_meta(meta, used, schema_path)
    if sample is not None and not isinstance(sample, dict):
        raise PackageError("invalid_json", "sample.json must be an object.")
    if sample is None:
        sample = {f["key"]: _sample_value(f) for f in meta["fields"]}
    return Package(meta=meta, docx=docx, sample=sample, process=process, warnings=warnings)


def _meta_from_form(form: dict, used: set[str], docx: bytes, source_file: str, digest: str) -> dict:
    missing = [k for k in ("title", "category") if not str(form.get(k) or "").strip()]
    if missing:
        raise PackageError("metadata_required", "A bare .docx needs a title and a category.",
                           [{"field": k, "message": "This is required."} for k in missing])
    title = " ".join(str(form["title"]).split())
    slug = re.sub(r"[^a-z0-9]+", "-", str(form.get("id") or title).lower()).strip("-")
    declared = form.get("fields")
    if declared is not None:
        fields = declared
    else:
        fields = [_field_for(k) for k in _order(docx, used)]
    return {
        "schema_version": 1, "id": slug, "category": str(form["category"]).strip(), "language": form.get("language") or "en",
        "title": title, "purpose": " ".join(str(form.get("purpose") or title).split()),
        "keywords": [str(k) for k in form.get("keywords") or []],
        "source": {"file": source_file,
                   "origin": str(form.get("origin") or "Uploaded through the document management API"),
                   "licence": str(form.get("licence") or "unknown"), "sha256": digest},
        "document_kind": form.get("document_kind") or "form",
        "needs_lawyer": bool(form.get("needs_lawyer", False)),
        **({"needs_lawyer_reason": str(form["needs_lawyer_reason"])} if form.get("needs_lawyer_reason") else {}),
        "fields": fields,
        "execution": form.get("execution") or {"signature_lines": 1, "thumb_impression_space": False,
                                                "witness_spaces": 0, "attestation_block_printed": False},
        "layout": {"estamp_top_margin_mm": form.get("estamp_top_margin_mm", DEFAULT_ESTAMP_MM)},
        "blank_text": str(form.get("blank_text") or DEFAULT_BLANK),
        "review": {"status": "draft", "reviewed_by": None, "reviewed_on": None, "note": None, "edited": False},
    }


def _check_meta(meta: dict, used: set[str], schema_path: Path | None) -> list[str]:
    """Raise PackageError with every problem found, or return warnings."""
    problems: list[dict] = []
    schema = json.loads(schema_path.read_text(encoding="utf-8")) if schema_path and schema_path.exists() else None
    if schema is not None:
        for error in sorted(jsonschema.Draft202012Validator(schema).iter_errors(meta), key=lambda e: list(e.absolute_path)):
            where = ".".join(str(p) for p in error.absolute_path) or "template.json"
            problems.append({"field": where, "message": error.message[:200]})
    if not ID.match(str(meta.get("id", ""))):
        problems.append({"field": "id", "message": "Use lower-case words joined by hyphens."})
    if not CATEGORY.match(str(meta.get("category", ""))):
        problems.append({"field": "category", "message": "Use lower-case words joined by underscores, e.g. civil_law."})
    if meta.get("document_kind") not in KINDS:
        problems.append({"field": "document_kind", "message": "Not a known kind of document."})
    keys = [f.get("key") for f in meta.get("fields", []) if isinstance(f, dict)]
    if len(keys) != len(set(keys)):
        problems.append({"field": "fields", "message": "Field keys must be unique."})
    for item in meta.get("fields", []):
        pattern = (item.get("validation") or {}).get("pattern") if isinstance(item, dict) else None
        if pattern:
            try:
                if len(pattern) > MAX_PATTERN_LENGTH:
                    raise ValueError
                re.compile(pattern, re.ASCII)
            except (re.error, ValueError):
                problems.append({"field": f"fields.{item.get('key')}", "message": "The pattern is not usable."})
    undeclared = sorted(used - set(keys))
    if undeclared:
        problems.append({"field": "template.docx",
                         "message": "Placeholders without a field: " + ", ".join(undeclared)})
    if problems:
        raise PackageError("invalid_package", "The template package has problems.", problems)
    unused = sorted(set(keys) - used)
    return [f"Field '{k}' is not used by the template." for k in unused]


# --- the store ----------------------------------------------------------------------------------------------------

class TemplateStore:
    """The folder operations behind the management routes. ``catalog`` re-reads on change by itself."""

    def __init__(self, data_dir: Path, catalog: Catalog):
        self.data_dir = Path(data_dir)
        self.catalog = catalog
        self.templates = self.data_dir / "templates"
        self.backups = self.data_dir / "_backups"
        self.staging = self.data_dir / "_incoming"

    # -- helpers

    def _inside(self, path: Path) -> Path:
        resolved = path.resolve()
        if self.templates.resolve() not in resolved.parents:
            raise PackageError("bad_path", "Not a valid template location.", status=400)
        return resolved

    def _profile_exists(self, name: str) -> bool:
        return bool(PROFILE.match(name)) and (self.data_dir / "process" / "profiles" / f"{name}.yaml").is_file()

    def _backup(self, source: Path, label: str) -> Path:
        self.backups.mkdir(parents=True, exist_ok=True)
        target = self.backups / f"{label}-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}-{secrets.token_hex(2)}"
        shutil.move(str(source), str(target))
        return target

    @staticmethod
    def _write(path: Path, data: bytes) -> None:
        temporary = path.with_name(path.name + ".tmp")
        temporary.write_bytes(data)
        os.replace(temporary, path)

    # -- operations

    def install(self, package: Package, replace: bool = False) -> Template:
        meta = package.meta
        template_id, category = meta["id"], meta["category"]
        existing = self.catalog.get(template_id)
        if existing is not None and not replace:
            raise PackageError("already_exists", "A template with this id exists. Upload again with replace to change it.",
                               status=409)
        # The document must render before it can be kept: a broken placeholder is found now, not by a citizen.
        errors = validate_values(meta["fields"], package.sample)
        if errors:
            raise PackageError("sample_invalid", "The sample values do not pass the template's own validation.",
                               [{"field": e["field"], "message": e["message"]} for e in errors])
        try:
            render_docx(package.docx, meta, package.sample)
        except Exception:                                                    # noqa: BLE001
            raise PackageError("render_failed", "The template could not be filled with its sample values.") from None
        process = package.process
        if process is not None:
            profile = Path(str(process.get("profile", ""))).name
            if not self._profile_exists(profile):
                raise PackageError("unknown_profile", "No process profile has that name.",
                                   [{"field": "profile", "message": "Not found in data/documents/process/profiles."}])
            process = {"template_id": template_id, "category": category, "profile": profile,
                       "overrides": process.get("overrides") or {}, "open_questions": process.get("open_questions") or []}

        destination = self.templates / category / template_id
        self._inside(destination)
        self.staging.mkdir(parents=True, exist_ok=True)
        work = self.staging / f"{template_id}-{secrets.token_hex(4)}"
        work.mkdir()
        try:
            (work / "template.docx").write_bytes(package.docx)
            (work / "template.json").write_bytes(_json_bytes(meta))
            (work / "sample.json").write_bytes(_json_bytes(package.sample))
            if existing is not None:
                self._backup(existing.folder, f"replaced-{template_id}")
            destination.parent.mkdir(parents=True, exist_ok=True)
            os.replace(work, destination)
        finally:
            shutil.rmtree(work, ignore_errors=True)
        if process is not None:
            mapping = self.data_dir / "process" / f"{template_id}.yaml"
            if mapping.exists():
                self.backups.mkdir(parents=True, exist_ok=True)
                shutil.copy2(mapping, self.backups / f"process-{template_id}-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.yaml")
            self._write(mapping, yaml.safe_dump(process, sort_keys=False, allow_unicode=True).encode("utf-8"))
        self.catalog.changed()
        return self.catalog.get(template_id)  # type: ignore[return-value]

    def set_review(self, template_id: str, status: str, reviewer: str | None, note: str | None) -> Template:
        template = self.catalog.get(template_id)
        if template is None:
            raise PackageError("not_found", "No such template.", status=404)
        if status not in REVIEW_STATUSES:
            raise PackageError("bad_status", "Status must be draft, approved or rejected.")
        reviewer = " ".join((reviewer or "").split())
        if status == "approved":
            if not reviewer:
                raise PackageError("reviewer_required", "Say who approved this template.",
                                   [{"field": "reviewer", "message": "This is required."}])
            try:
                sample = template.sample()
            except (OSError, ValueError):
                sample = {f["key"]: _sample_value(f) for f in template.meta["fields"]}
            try:
                render_docx(template.docx, template.meta, sample)
            except Exception:                                                # noqa: BLE001
                raise PackageError("render_failed", "This template does not fill with its sample values; it cannot be approved.") from None
        meta = json.loads((template.folder / "template.json").read_text(encoding="utf-8"))
        meta["review"] = {**meta["review"], "status": status, "reviewed_by": reviewer or None,
                          "reviewed_on": _today() if status != "draft" else None,
                          "note": " ".join((note or "").split())[:500] or None}
        self._write(template.folder / "template.json", _json_bytes(meta))
        self.catalog.changed()
        return self.catalog.get(template_id)  # type: ignore[return-value]

    def remove(self, template_id: str) -> Path:
        template = self.catalog.get(template_id)
        if template is None:
            raise PackageError("not_found", "No such template.", status=404)
        self._inside(template.folder)
        saved = self._backup(template.folder, f"removed-{template_id}")
        mapping = self.data_dir / "process" / f"{template_id}.yaml"
        if mapping.exists():
            shutil.move(str(mapping), str(saved / "process.yaml"))
        self.catalog.changed()
        return saved
