"""Build the answers to the evaluation panel's Presentation I questions from docs/srs/PANEL-RESPONSES.md, as a Word
document and a PDF beside the SRS.

    python tools/srs/build_panel.py            # docx + pdf (Word on Windows exports the PDF)
    python tools/srs/build_panel.py --no-word  # docx only

The markdown syntax is the SRS's: "# " heading, "## " sub-heading, "> " the panel's words (quoted), "- " bullet
("  - " second level), "| |" table, **bold**, [text](https://...) link. The table, bullet, link and PDF helpers are
build_srs.py's own, so the two documents look alike.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_srs import ROOT, add_bullet, add_field, add_runs, add_table, refresh_and_export  # noqa: E402

SRC = ROOT / "docs/srs/PANEL-RESPONSES.md"
OUT = ROOT / "docs/srs/Nizam-e-Qanoon-Panel-Responses.docx"

TITLE = [
    ("Nizam-e-Qanoon: AI Intelligent Legal Infrastructure", 20, True),
    ("Responses to the evaluation panel's questions from Presentation I", 14, False),
    ("Prepared for Presentation II, 9 December 2026", 11, False),
]
TEAM = "Bilal Ahmad Sheikh (2023162) · Muhammad Ammar (2023375) · Muhammad Muzzammil Idrees (2023481) · " \
       "Wali Mohammad Khan (2023756)"
ADVISORS = "Advisor: Dr. Muhammad Hanif · Co-Advisor: Mr Ahsan Shah · Faculty of Computer Science and Engineering, GIKI"
INK = RGBColor(0x17, 0x35, 0x2E)


def setup(doc) -> None:
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Inches(8.5), Inches(11)          # the SRS's page size
    sec.left_margin = sec.right_margin = sec.top_margin = sec.bottom_margin = Inches(1)
    normal = doc.styles["Normal"]
    normal.font.name, normal.font.size = "Times New Roman", Pt(11)
    for name, size in (("Heading 1", 15), ("Heading 2", 12.5)):
        st = doc.styles[name]
        st.font.name, st.font.size, st.font.bold = "Times New Roman", Pt(size), True
        st.font.color.rgb = INK
        fonts = st.element.get_or_add_rPr().get_or_add_rFonts()   # the default theme pins headings to Calibri Light
        for a in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
            fonts.attrib.pop(qn(a), None)
        fonts.set(qn("w:ascii"), "Times New Roman")
        fonts.set(qn("w:hAnsi"), "Times New Roman")
        st.paragraph_format.space_before, st.paragraph_format.space_after = Pt(14), Pt(6)
        st.paragraph_format.keep_with_next = True
    foot = sec.footer.paragraphs[0]
    foot.alignment = WD_ALIGN_PARAGRAPH.CENTER
    foot.add_run("Nizam-e-Qanoon · Responses to the panel · page ")
    add_field(foot, "PAGE", "1")
    for run in foot.runs:
        run.font.size = Pt(9)


def title_block(doc) -> None:
    for text, size, bold in TITLE:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(4)
        r = p.add_run(text)
        r.font.size, r.bold = Pt(size), bold
        if bold:
            r.font.color.rgb = INK
    for text in (TEAM, ADVISORS):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(2)
        p.add_run(text).font.size = Pt(9.5)
    doc.add_paragraph().paragraph_format.space_after = Pt(6)


def add_quote(doc, text: str) -> None:
    """the panel's question, set apart: indented, italic, a rule down its left edge"""
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.left_indent, pf.right_indent, pf.space_after = Inches(0.35), Inches(0.35), Pt(8)
    ppr = p._p.get_or_add_pPr()
    bdr = OxmlElement("w:pBdr")
    left = OxmlElement("w:left")
    for k, v in (("w:val", "single"), ("w:sz", "18"), ("w:space", "8"), ("w:color", "B8873C")):
        left.set(qn(k), v)
    bdr.append(left)
    ppr.append(bdr)
    r = p.add_run("Panel: ")
    r.bold = True
    r = p.add_run(text)
    r.italic = True


def build(src: Path = SRC) -> Path:
    doc = docx.Document()
    setup(doc)
    title_block(doc)
    lines = re.sub(r"<!--.*?-->", "", src.read_text(encoding="utf-8"), flags=re.S).splitlines()
    para: list[str] = []
    quote: list[str] = []
    table: list[list[str]] = []
    bullet: list[str] | None = None
    level = 0

    def flush():
        nonlocal para, quote, table, bullet
        if bullet is not None:
            add_bullet(doc, " ".join(bullet), level)
            bullet = None
        if quote:
            add_quote(doc, " ".join(quote))
            quote = []
        if para:
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(6)
            add_runs(p, " ".join(para))
            para = []
        if table:
            add_table(doc, table)
            table = []

    for raw in lines + [""]:
        line = raw.rstrip()
        stripped = line.strip()
        if bullet is not None and line.startswith("  ") and stripped and not stripped.startswith("- "):
            bullet.append(stripped)                 # a bullet's continuation line
            continue
        if not stripped:
            flush()
        elif line.startswith("## "):
            flush()
            doc.add_paragraph(line[3:].strip(), style="Heading 2")
        elif line.startswith("# "):
            flush()
            doc.add_paragraph(line[2:].strip(), style="Heading 1")
        elif line.startswith(">"):
            if not quote:
                flush()
            quote.append(line.lstrip("> ").strip())
        elif line.startswith("|"):
            if not table:
                flush()
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            if not all(re.fullmatch(r":?-{3,}:?", c) for c in cells):
                table.append(cells)
        elif stripped.startswith("- "):
            flush()
            level = 1 if line.startswith("  ") else 0
            bullet = [stripped[2:]]
        else:
            if table or quote:
                flush()
            para.append(stripped)
    flush()
    doc.save(str(OUT))
    return OUT


if __name__ == "__main__":
    out = build()
    print("built", out)
    if "--no-word" not in sys.argv:
        print("exported", refresh_and_export(out))
