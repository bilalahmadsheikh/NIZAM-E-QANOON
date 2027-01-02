"""Build the papers this project wrote itself (D-464): data/documents/templates/<category>/<id>/ and data/documents/process/<id>.yaml
from the definitions in tools/papers/*_papers.py.

    python tools/papers/build.py            # write every paper that changed
    python tools/papers/build.py --law      # check each paper's sections against the released corpus (database needed)

Each paper names the sections it rests on and the words of those sections it relies on ("law"). --law reads the sections and
fails where one is missing or no longer says so; tests/test_papers_law_db.py runs the same check. A paper a person has
already reviewed (review.status other than draft) is not rewritten unless --replace-reviewed is given.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import io
import json
import re
import sys
import zipfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
DATA = ROOT / "data" / "documents"
MODULES = ("home_papers", "family_papers", "office_papers", "criminal_papers", "court_papers")
ORIGIN = "Written for this project from the law named in its process file"


def papers() -> list[dict]:
    found = [p for name in MODULES for p in importlib.import_module(name).PAPERS]
    ids = [p["id"] for p in found]
    assert len(ids) == len(set(ids)), "two papers share an id"
    return found


# --- the Word file -------------------------------------------------------------------------------------------------

def docx_of(paper: dict) -> bytes:
    """'# ' title, '## ' heading, '^ ' centred line, '| a | b' a table row, '---' space for a signature, else a paragraph.
    A run of lines without a blank between them is one paragraph with line breaks."""
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH as A
    from docx.oxml.ns import qn
    from docx.shared import Mm, Pt
    doc = Document()
    normal = doc.styles["Normal"]
    normal.font.name, normal.font.size = "Times New Roman", Pt(12)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    normal.paragraph_format.space_after = Pt(7)
    normal.paragraph_format.line_spacing = 1.15
    s = doc.sections[0]
    s.page_width, s.page_height = Mm(210), Mm(297)
    s.top_margin, s.bottom_margin, s.left_margin, s.right_margin = Mm(20), Mm(20), Mm(25), Mm(25)
    several_lines = {f[0] for f in paper["fields"] if f[2] == "multiline"}      # a justified line that ends in a break is stretched
    for block in re.split(r"\n[ \t]*\n", paper["body"].strip("\n")):
        lines = [line.strip() for line in block.strip().split("\n")]
        if all(line.startswith("|") for line in lines):
            rows = [[c.strip() for c in line.strip("| ").split("|")] for line in lines]
            table = doc.add_table(rows=len(rows), cols=len(rows[0]))
            table.style = "Table Grid"
            for cells, row in zip(rows, table.rows):
                for text, cell in zip(cells, row.cells):
                    cell.text = text
            doc.add_paragraph().paragraph_format.space_after = Pt(2)
            continue
        text = "\n".join(lines)
        p = doc.add_paragraph()
        if text.startswith("# "):
            p.alignment = A.CENTER
            run = p.add_run(text[2:])
            run.bold, run.font.size = True, Pt(14)
        elif text.startswith("## "):
            p.paragraph_format.keep_with_next = True
            p.add_run(text[3:]).bold = True
        elif text.startswith("^ "):
            p.alignment = A.CENTER
            p.add_run(text[2:])
        else:
            if text.startswith("---"):
                p.paragraph_format.space_before = Pt(22)
                p.paragraph_format.keep_together = True
                text = text[3:].lstrip("\n")
            elif "\n" not in text and not several_lines & set(re.findall(r"\{\{\s*(\w+)", text)):
                p.alignment = A.JUSTIFY
            p.add_run(text)
    buffer = io.BytesIO()
    doc.core_properties.author = doc.core_properties.last_modified_by = "Nizam-e-Qanoon"
    from datetime import datetime
    doc.core_properties.created = doc.core_properties.modified = datetime(2027, 1, 2)
    doc.save(buffer)
    return _stable(buffer.getvalue())


def _stable(raw: bytes) -> bytes:
    """the same paper always gives the same bytes: zip member times are fixed"""
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(raw)) as a, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as b:
        for info in a.infolist():
            b.writestr(zipfile.ZipInfo(info.filename, (2027, 1, 2, 0, 0, 0)), a.read(info.filename), zipfile.ZIP_DEFLATED)
    return out.getvalue()


# --- the record ----------------------------------------------------------------------------------------------------

def field(spec: tuple | dict) -> tuple[dict, object]:
    """(key, label, type, sample, {help, required, max, min, max_value}) -> the schema's field and its sample value"""
    key, label, kind, sample, *rest = spec
    extra = rest[0] if rest else {}
    validation: dict = {}
    if kind == "text":
        validation = {"max_length": extra.get("max", 200)}
    elif kind == "multiline":
        validation = {"max_length": extra.get("max", 3000)}
    elif kind == "number":
        validation = {"min": extra.get("min", 0), **({"max": extra["max_value"]} if "max_value" in extra else {})}
    elif kind == "cnic":
        validation = {"pattern": r"^\d{5}-\d{7}-\d$", "message": "Use the format 12345-1234567-1."}
    elif kind == "phone":
        validation = {"pattern": r"^(\+92|0)[0-9]{9,10}$", "message": "Use a number like 03001234567."}
    out = {"key": key, "label": label, "type": kind, "required": extra.get("required", True)}
    if extra.get("help"):
        out["help"] = extra["help"]
    return {**out, "validation": validation}, sample


def record(paper: dict, docx: bytes) -> tuple[dict, dict]:
    fields = [field(f) for f in paper["fields"]]
    printed = list(dict.fromkeys(re.findall(r"\{\{\s*(\w+)\s*\}\}", paper["body"])))
    assert set(printed) == {f["key"] for f, _ in fields}, (paper["id"], set(printed) ^ {f["key"] for f, _ in fields})
    meta = {
        "schema_version": 1, "id": paper["id"], "category": paper["category"], "language": "en", "title": paper["title"],
        "purpose": paper["purpose"], "keywords": paper["keywords"],
        "source": {"file": f"tools/papers ({paper['id']})", "origin": ORIGIN, "licence": "project's own text",
                   "sha256": hashlib.sha256(docx).hexdigest()},
        "document_kind": paper["kind"], **({"area": paper["area"]} if paper.get("area") else {}), "needs_lawyer": bool(paper.get("lawyer")),
        **({"needs_lawyer_reason": paper["lawyer"]} if paper.get("lawyer") else {}),
        "source_footer": None, "fields": [f for f, _ in fields],
        "execution": {"signature_lines": paper.get("signatures", 1), "thumb_impression_space": paper.get("thumb", False),
                      "witness_spaces": paper.get("witnesses", 0), "attestation_block_printed": paper.get("attested", False)},
        "layout": {"estamp_top_margin_mm": 90},
        "blank_text": "........................",
        "review": {"status": "draft", "reviewed_by": None, "reviewed_on": None,
                   "note": "Written from the statute on 2 January 2027; no person has reviewed it yet.", "edited": False},
    }
    return meta, {f["key"]: sample for f, sample in fields if sample is not None}


def process(paper: dict) -> dict:
    facts = dict(paper["facts"])
    if paper.get("stamp_rule"):
        facts["stamp_rule"] = paper["stamp_rule"]
    return {"template_id": paper["id"], "category": paper["category"], "profile": paper.get("profile", "statute-paper"),
            "overrides": {"provinces": {p: facts for p in paper.get("provinces", ["punjab"])}},
            "law": [{"document": d, "unit": unit, "says": says} for d, unit, says in paper["law"]],
            "open_questions": paper.get("open", [])}


def build(replace_reviewed: bool) -> list[str]:
    import jsonschema
    schema = json.loads((DATA / "schema" / "template.json").read_text(encoding="utf-8"))
    written = []
    for paper in papers():
        docx = docx_of(paper)
        meta, sample = record(paper, docx)
        jsonschema.Draft202012Validator(schema).validate(meta)
        folder = DATA / "templates" / paper["category"] / paper["id"]
        old = folder / "template.json"
        if old.exists() and not replace_reviewed:
            if json.loads(old.read_text(encoding="utf-8"))["review"]["status"] != "draft":
                print("reviewed, left alone:", paper["id"])
                continue
        files = {folder / "template.docx": docx,
                 old: (json.dumps(meta, ensure_ascii=False, indent=2) + "\n").encode(),
                 folder / "sample.json": (json.dumps(sample, ensure_ascii=False, indent=2) + "\n").encode(),
                 DATA / "process" / f"{paper['id']}.yaml":
                     yaml.dump(process(paper), Dumper=_Plain, allow_unicode=True, sort_keys=False, width=110).encode()}
        folder.mkdir(parents=True, exist_ok=True)
        for path, data in files.items():
            if not path.exists() or path.read_bytes() != data:
                path.write_bytes(data)
                written.append(str(path.relative_to(DATA)))
    return written


class _Plain(yaml.SafeDumper):
    def ignore_aliases(self, data):                        # the same facts for several provinces are written out for each
        return True


# --- the law it rests on -------------------------------------------------------------------------------------------

def _plain(text: str) -> str:
    text = re.sub(r"\d{0,2}\[|\]", " ", text.replace("‘", "'").replace("’", "'").replace("­", ""))
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def law_problems(conn, rows) -> list[str]:
    """rows of (paper id, document, unit label, words): what is missing or reads otherwise today"""
    problems = []
    for paper, document, unit, says in rows:
        found = conn.execute("""SELECT string_agg(coalesce(p.label,'')||' '||coalesce(p.heading,'')||' '||coalesce(v.text_en,''), ' ' ORDER BY p.ordinal, p.path)
            FROM provision top JOIN v_release_instrument i ON i.id = top.instrument_id
            JOIN provision p ON p.instrument_id = top.instrument_id AND p.is_active AND p.path <@ top.path
            JOIN LATERAL (SELECT text_en FROM provision_version v WHERE v.provision_id = p.id ORDER BY lower(validity) DESC LIMIT 1) v ON true
            WHERE i.document_id = %s AND top.is_active AND top.label = %s GROUP BY top.id""", (document, unit)).fetchall()
        if not found:
            problems.append(f"{paper}: document {document} has no released unit {unit!r}")
        elif not any(_plain(says) in _plain(text or "") for (text,) in found):
            problems.append(f"{paper}: document {document}, {unit}, does not read {says!r}")
    return problems


def main() -> int:
    args = argparse.ArgumentParser()
    args.add_argument("--law", action="store_true")
    args.add_argument("--replace-reviewed", action="store_true")
    args = args.parse_args()
    if args.law:
        from nizam.storage.db import connect
        with connect() as conn:
            bad = law_problems(conn, [(p["id"], *row) for p in papers() for row in p["law"]])
        print("\n".join(bad) or f"{sum(len(p['law']) for p in papers())} section readings, all as the corpus has them today")
        return bool(bad)
    done = build(args.replace_reviewed)
    print(f"{len(papers())} papers; {len(done)} files written")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
