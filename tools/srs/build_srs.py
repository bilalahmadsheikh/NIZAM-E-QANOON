"""Build the SRS (D-342): fill the official IEEE template from docs/srs/SRS.md, then let Word refresh the contents and
list of figures and export a PDF.

    python tools/srs/build_srs.py            # docx + pdf (Word on Windows refreshes the fields)
    python tools/srs/build_srs.py --no-word  # docx only, fields not refreshed

The template (docs/srs/template-ieee.docx) is the course's .doc saved as .docx by Word, unchanged. Its title page is replaced by the v1.1 SRS's cover;
its contents and revision history are kept and filled; its body of placeholder text is replaced by SRS.md. Styles are the
template's own: Heading 1/2 (auto-numbered), "level 4" for 4.x.y, "requirement", "bullet", "TOCEntry" for appendices.
"""
from __future__ import annotations

import re
import struct
import sys
from copy import deepcopy
from pathlib import Path

import docx
import docx.opc.constants
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "docs/srs/SRS.md"
TEMPLATE = ROOT / "docs/srs/template-ieee.docx"
OUT = ROOT / "docs/srs/Nizam-e-Qanoon-SRS-v2.0.docx"

# the cover, laid out as the v1.1 SRS's first page: (text, size in pt, bold, space after in pt); None marks the table
COVER = [
    ("Ghulam Ishaq Khan Institute of Engineering Sciences and Technology (GIKI)", 13, True, 40),
    ("Software Requirements Specification", 26, True, 6),
    ("for", 14, False, 6),
    ("Nizam-e-Qanoon: AI Intelligent Legal Infrastructure", 18, True, 24),
    ("Version 2.0", 12, False, 36),
    ("Prepared by", 12, True, 6),
    None,
    ("", 12, False, 6),
    ("Advisor: Dr. Muhammad Hanif", 12, False, 6),
    ("Co-Advisor: Mr Ahsan Shah", 12, False, 30),
    ("Bachelor of Science in Artificial Intelligence (2023–2027)", 12, False, 6),
    ("Faculty of Computer Science and Engineering (FCSE)", 12, False, 6),
    ("9 December 2026", 12, False, 6),
]
SIGNATURES = [("Dr. Muhammad Hanif", "Advisor"), ("Mr Ahsan Shah", "Co-Advisor")]
SIGNATURE_GAP = 140   # points above the signature lines, so they sit at the foot of the cover
TEAM = [
    ("Bilal Ahmad Sheikh", "2023162"),
    ("Muhammad Ammar", "2023375"),
    ("Muhammad Muzzammil Idrees", "2023481"),
    ("Wali Mohammad Khan", "2023756"),
]
REVISIONS = [
    ("Team", "20 Nov 2026", "First complete draft", "0.9"),
    ("Team", "5 Dec 2026", "Final version for Presentation II", "1.0"),
    ("Team", "7 Dec 2026", "System models as the ten diagram kinds; List of Figures", "1.1"),
    ("Team", "9 Dec 2026", "Rewritten on the IEEE template from the database, code and docs; scope by the owner "
                           "(D-342); real screenshots and generated diagrams; models tested, requirement gathering, "
                           "work breakdown", "2.0"),
]
# A diagram is drawn as large as its page allows: the body's text area is 6.7 x 9 in (0.9 in side margins), less a
# caption; a wide diagram that prints at least 15% larger on its side gets a landscape page (9.2 x 6.5 in). PlantUML
# renders at 220 dpi, so a picture placed at its pixel width / 220 shows the diagram's 12 px text at 9 pt; no diagram
# is blown up past 1.1 times that.
PORTRAIT_BOX = (6.7, 8.0)     # leaves room for the caption, and a heading above it
LANDSCAPE_BOX = (9.2, 5.7)
DIAGRAM_DPI, MAX_ZOOM = 220, 1.1
WIREFRAME_W = 1.78                           # three phone screenshots a row, two rows a page


def png_size(path: Path) -> tuple[int, int]:
    with path.open("rb") as f:
        head = f.read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"not a PNG: {path}")
    return struct.unpack(">II", head[16:24])


LINK = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)")


def plain(text: str) -> str:
    """the text a reader sees: no ** marks, a link shown by its text"""
    return LINK.sub(lambda m: m.group(1), re.sub(r"\*\*", "", text))


def add_link(par, text: str, url: str, bold: bool = False) -> None:
    """a clickable hyperlink run (blue, underlined) to an outside address"""
    rid = par.part.relate_to(url, docx.opc.constants.RELATIONSHIP_TYPE.HYPERLINK, is_external=True)
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), rid)
    run = par.add_run(text)
    run.font.color.rgb = RGBColor(0x05, 0x63, 0xC1)
    run.font.underline = True
    run.bold = bold or None
    link.append(run._r)
    par._p.append(link)


def add_runs(par, text: str) -> None:
    """**bold** spans become bold runs, [text](https://...) spans become links; everything else is plain."""
    for i, part in enumerate(re.split(r"\*\*(.+?)\*\*", text)):
        if not part:
            continue
        pieces = LINK.split(part)                    # plain, link text, address, plain, ...
        for j in range(0, len(pieces), 3):
            if pieces[j]:
                par.add_run(pieces[j]).bold = bool(i % 2)
            if j + 2 < len(pieces):
                add_link(par, pieces[j + 1], pieces[j + 2], bool(i % 2))


def add_field(par, instr: str, placeholder: str = "") -> None:
    """a Word field (SEQ, TOC); Word fills it in when fields are updated"""
    def fld(kind):
        el = OxmlElement("w:fldChar")
        el.set(qn("w:fldCharType"), kind)
        r = OxmlElement("w:r")
        r.append(el)
        return r
    par._p.append(fld("begin"))
    r = OxmlElement("w:r")
    t = OxmlElement("w:instrText")
    t.set(qn("xml:space"), "preserve")
    t.text = f" {instr} "
    r.append(t)
    par._p.append(r)
    par._p.append(fld("separate"))
    par.add_run(placeholder)
    par._p.append(fld("end"))


def add_bullet(doc, text: str, level: int = 0) -> None:
    """a bullet in the body font: the template's "bullet" style lost its list numbering when the .doc was converted"""
    par = doc.add_paragraph(style="Normal")
    pf = par.paragraph_format
    left = 0.3 + 0.3 * level
    pf.left_indent, pf.first_line_indent, pf.space_after = Inches(left), Inches(-0.2), Pt(3)
    par.add_run("•	" if level == 0 else "–	")
    pf.tab_stops.add_tab_stop(Inches(left))
    add_runs(par, text)


def caption_style(doc):
    try:
        return doc.styles["Caption"]
    except KeyError:
        st = doc.styles.add_style("Caption", WD_STYLE_TYPE.PARAGRAPH)
        st.base_style = doc.styles["Normal"]
        st.font.size = Pt(9.5)
        st.font.italic = True
        st.font.color.rgb = RGBColor(0x33, 0x33, 0x33)
        st.paragraph_format.space_before = Pt(3)
        st.paragraph_format.space_after = Pt(10)
        st.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
        return st


def add_caption(container, doc, text: str) -> None:
    par = container.add_paragraph(style=caption_style(doc))
    par.add_run("Figure ")
    add_field(par, "SEQ Figure \\* ARABIC", "0")
    par.add_run(f": {text}")


def borders(table) -> None:
    tbl_pr = table._tbl.tblPr
    b = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement(f"w:{edge}")
        e.set(qn("w:val"), "single")
        e.set(qn("w:sz"), "4")
        e.set(qn("w:color"), "999999")
        b.append(e)
    tbl_pr.append(b)


def shade(cell, hexcolor: str) -> None:
    sh = OxmlElement("w:shd")
    sh.set(qn("w:val"), "clear")
    sh.set(qn("w:color"), "auto")
    sh.set(qn("w:fill"), hexcolor)
    cell._tc.get_or_add_tcPr().append(sh)


def add_table(doc, rows: list[list[str]]) -> None:
    header, body = rows[0], rows[1:]
    t = doc.add_table(rows=1 + len(body), cols=len(header))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    borders(t)
    for r, row in enumerate([header] + body):
        if len(row) != len(header):
            raise ValueError(f"table row has {len(row)} cells, header {len(header)}: {row}")
        for c, text in enumerate(row):
            cell = t.cell(r, c)
            par = cell.paragraphs[0]
            par.paragraph_format.space_after = Pt(2)
            add_runs(par, text)
            for run in par.runs:
                run.font.size = Pt(9.5)
                if r == 0:
                    run.bold = True
            if r == 0:
                shade(cell, "E4ECE8")
    # every column first gets room for its longest word (so "R10" or "Requirements" never breaks inside a word), then
    # the rest of the 6.5 in is shared by how much text each column holds (a description column grows, an ID does not)
    def longest(c):
        return max(len(w) for row in rows for w in (plain(row[c]).split() or [""]))
    floor = [min(1.4, longest(c) * 0.072 + 0.18) for c in range(len(header))]   # a long path may break; a word not
    if sum(floor) > 6.5:
        floor = [f * 6.5 / sum(floor) for f in floor]
    text = [min(60.0, sum(len(plain(row[c])) for row in rows) / len(rows)) for c in range(len(header))]
    spare = 6.5 - sum(floor)
    width = [f + spare * x / sum(text) for f, x in zip(floor, text)]
    t.autofit = False
    for c, w in enumerate(width):
        for row in t.rows:
            row.cells[c].width = Inches(w)
    doc.add_paragraph()


def fit(w: int, h: int, box: tuple[float, float]) -> float:
    """the width in inches a w x h picture takes inside box, never past MAX_ZOOM of its own size"""
    return min(box[0], box[1] * w / h, MAX_ZOOM * w / DIAGRAM_DPI)


def new_section(doc, landscape: bool) -> None:
    """a page break into a new section of the given orientation; page numbers run on, the header follows the page"""
    sec = doc.add_section(WD_SECTION.NEW_PAGE)
    num = sec._sectPr.find(qn("w:pgNumType"))
    if num is not None and num.get(qn("w:start")):
        del num.attrib[qn("w:start")]       # the copied section would restart at page 1
    long_side, short_side = max(sec.page_width, sec.page_height), min(sec.page_width, sec.page_height)
    sec.orientation = WD_ORIENT.LANDSCAPE if landscape else WD_ORIENT.PORTRAIT
    sec.page_width, sec.page_height = (long_side, short_side) if landscape else (short_side, long_side)
    # each new section carries its own copy of the body's header (doc.sections[2]), so a landscape page's moved
    # page-number tab never leaks onto the portrait pages after it
    sec.header.is_linked_to_previous = False
    hdr = sec.header._element
    for el in list(hdr):
        hdr.remove(el)
    for el in doc.sections[2].header._element:
        hdr.append(deepcopy(el))
    if landscape:                           # the page number goes to the landscape page's right margin
        text_w = sec.page_width - sec.left_margin - sec.right_margin
        for hp in sec.header.paragraphs:
            ts = hp.paragraph_format.tab_stops
            ts.clear_all()                  # the header's own right stop (6.69 in) and the style's (3.25, 6.5 in)
            ts.add_tab_stop(Inches(3.25), WD_TAB_ALIGNMENT.CLEAR)
            ts.add_tab_stop(Inches(6.5), WD_TAB_ALIGNMENT.CLEAR)
            ts.add_tab_stop(text_w, WD_TAB_ALIGNMENT.RIGHT)


def add_diagram(doc, path: Path, caption: str) -> None:
    w, h = png_size(path)
    width = fit(w, h, PORTRAIT_BOX)
    landscape = False          # every page portrait, the same size (owner, 9 Dec): no landscape pages
    if "/screens/" in path.as_posix():       # a landscape app screenshot: the full text width, on a portrait page
        width, landscape = min(6.5, PORTRAIT_BOX[1] * w / h), False
    if landscape:
        width = fit(w, h, LANDSCAPE_BOX)
        new_section(doc, landscape=True)
    par = doc.add_paragraph()
    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    par.paragraph_format.keep_with_next = True
    par.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE   # Normal is exactly 12 pt: it clips pictures
    par.add_run().add_picture(str(path), width=Inches(width))
    add_caption(doc, doc, caption)
    if landscape:
        new_section(doc, landscape=False)


def add_wireframes(doc, shots: list[tuple[Path, str]]) -> None:
    """phone screenshots three to a row, each with its own caption"""
    t = doc.add_table(rows=(len(shots) + 2) // 3, cols=3)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, (path, caption) in enumerate(shots):
        cell = t.cell(i // 3, i % 3)
        par = cell.paragraphs[0]
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        par.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
        par.add_run().add_picture(str(path), width=Inches(WIREFRAME_W))
        add_caption(cell, doc, caption)
    for row in t.rows:                          # a row of two phones never splits across pages
        tr_pr = row._tr.get_or_add_trPr()
        cant = OxmlElement("w:cantSplit")
        tr_pr.append(cant)
    doc.add_paragraph()


def cover_line(par, text: str, size: float, bold: bool, after: float) -> None:
    pf = par.paragraph_format
    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf.line_spacing_rule = WD_LINE_SPACING.SINGLE          # Normal is exactly 12 pt: it would clip the large lines
    pf.space_before, pf.space_after = Pt(0), Pt(after)
    pf.left_indent = pf.first_line_indent = Inches(0)
    if text:
        run = par.add_run(text)
        run.font.name, run.font.size, run.bold = "Times New Roman", Pt(size), bold


def fill_cover(doc) -> None:
    """replace the template's title page (paragraphs before its first section break) with the v1.1 SRS's cover"""
    paras = doc.paragraphs
    brk = next(i for i, p in enumerate(paras)
               if p._p.pPr is not None and p._p.pPr.find(qn("w:sectPr")) is not None)
    anchor = paras[brk]
    for p in paras[:brk]:
        p._p.getparent().remove(p._p)
    for item in COVER:
        if item is None:
            t = doc.add_table(rows=len(TEAM), cols=2)
            t.alignment = WD_TABLE_ALIGNMENT.CENTER
            t.autofit = False
            for r, (name, reg) in enumerate(TEAM):
                for c, (text, w) in enumerate(((name, 2.4), (reg, 1.0))):
                    cell = t.cell(r, c)
                    cell.width = Inches(w)
                    cover_line(cell.paragraphs[0], text, 11, False, 4)
                    cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.LEFT
            anchor._p.addprevious(t._tbl)
            continue
        cover_line(anchor.insert_paragraph_before(style="Normal"), *item)
    # signature lines at the foot of the cover: advisor on the left, co-advisor on the right
    t = doc.add_table(rows=1, cols=2)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    for c, (name, role) in enumerate(SIGNATURES):
        cell = t.cell(0, c)
        cell.width = Inches(3.25)
        align = WD_ALIGN_PARAGRAPH.LEFT if c == 0 else WD_ALIGN_PARAGRAPH.RIGHT
        for i, text in enumerate(("_" * 28, name, role)):
            par = cell.paragraphs[0] if i == 0 else cell.add_paragraph()
            cover_line(par, text, 11, False, 2)
            par.alignment = align
            if i == 0:
                par.paragraph_format.space_before = Pt(SIGNATURE_GAP)
    anchor._p.addprevious(t._tbl)
    # the cover's footer carried the template author's copyright line; the v1.1 cover has none
    for fp in doc.sections[0].footer.paragraphs:
        for r in fp.runs:
            r.text = ""


def fill_front(doc) -> None:
    fill_cover(doc)
    paras = doc.paragraphs
    for sec in doc.sections:
        for hp in sec.header.paragraphs:
            for r in hp.runs:
                if "<Project>" in r.text:
                    r.text = r.text.replace("<Project>", "Nizam-e-Qanoon")
            # the longer name passes the centre tab stop: one tab to the right-hand stop, not two
            tabs = [r for r in hp.runs if r.text == "	"]
            if "Nizam-e-Qanoon" in hp.text and tabs:
                tabs[0].text = ""
    t = next(t for t in doc.tables if t.rows[0].cells[0].text.strip() == "Name")   # the revision history
    while len(t.rows) < 1 + len(REVISIONS):
        t._tbl.append(deepcopy(t.rows[-1]._tr))
    for r, row in enumerate(REVISIONS, start=1):
        for c, text in enumerate(row):
            cell = t.cell(r, c)
            cell.paragraphs[0].text = text
    # a list of figures after the contents, before the revision history
    rev = next(p for p in paras if p.style.name == "TOCEntry" and p.text.strip() == "Revision History")
    lof_head = rev.insert_paragraph_before("List of Figures", style="TOCEntry")
    lof = rev.insert_paragraph_before()
    add_field(lof, 'TOC \\h \\z \\c "Figure"', "Right-click and update field to build the list of figures.")
    lof_after = rev.insert_paragraph_before()
    lof_after.add_run().add_break(docx.enum.text.WD_BREAK.PAGE)
    del lof_head


def clear_body(doc) -> None:
    """remove the template's placeholder body: everything after the paragraph holding the second section break"""
    body = doc.element.body
    marker = None
    for p in doc.paragraphs:
        ppr = p._p.pPr
        if ppr is not None and ppr.find(qn("w:sectPr")) is not None:
            marker = p._p                     # the last such paragraph ends the front matter
    if marker is None:
        raise RuntimeError("template changed: no section break before the body")
    remove, seen = [], False
    for el in body:
        if el is marker:
            seen = True
            continue
        if seen and el.tag != qn("w:sectPr"):
            remove.append(el)
    for el in remove:
        body.remove(el)


def build(src: Path = SRC) -> Path:
    doc = docx.Document(str(TEMPLATE))
    fill_front(doc)
    clear_body(doc)
    lines = re.sub(r"<!--.*?-->", "", src.read_text(encoding="utf-8"), flags=re.S).splitlines()
    h1 = h2 = h3 = 0
    para: list[str] = []
    table: list[list[str]] = []
    shots: list[tuple[Path, str]] = []

    def flush():
        nonlocal para, table, shots
        if para:
            par = doc.add_paragraph(style="Normal")
            par.paragraph_format.space_after = Pt(6)
            add_runs(par, " ".join(s.strip() for s in para))
            para = []
        if table:
            add_table(doc, table)
            table = []
        if shots:
            add_wireframes(doc, shots)
            shots = []

    bullet: list[str] | None = None
    bullet_level = 0
    for raw in lines + [""]:
        line = raw.rstrip()
        if bullet is not None and line.startswith("  ") and line.strip() and not line.lstrip().startswith("- "):
            bullet.append(line.strip())       # continuation of a bullet
            continue
        if bullet is not None:
            add_bullet(doc, " ".join(bullet), bullet_level)
            bullet = None
        m_img = re.match(r"!\[(.+)\]\((.+)\)$", line.strip())
        if m_img:
            path = ROOT / m_img.group(2)
            if not path.exists():
                raise FileNotFoundError(path)
            if "/wireframes/" in m_img.group(2):
                if para or table:
                    flush()
                shots.append((path, m_img.group(1)))
            else:
                flush()
                add_diagram(doc, path, m_img.group(1))
            continue
        if shots and line.strip():
            flush()
        if not line.strip():
            if not shots:
                flush()
            continue
        if line.startswith("#A "):
            flush()
            doc.add_paragraph(line[3:].strip(), style="TOCEntry")
        elif line.startswith("### "):
            flush()
            h3 += 1
            doc.add_paragraph(f"{h1}.{h2}.{h3}\t{line[4:].strip()}", style="level 4")
        elif line.startswith("## "):
            flush()
            h2, h3 = h2 + 1, 0
            doc.add_paragraph(line[3:].strip(), style="Heading 2")
        elif line.startswith("# "):
            flush()
            h1, h2, h3 = h1 + 1, 0, 0
            doc.add_paragraph(line[2:].strip(), style="Heading 1")
        elif line.startswith("REQ "):
            flush()
            ident, _, text = line[4:].partition(":")
            add_runs(doc.add_paragraph(style="requirement"), f"**{ident.strip()}:**\t{text.strip()}")
        elif line.startswith("|"):
            if para:
                flush()
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if all(re.fullmatch(r":?-{3,}:?", c) for c in cells):
                continue                      # the header rule
            table.append(cells)
        elif re.match(r"\d+\. ", line):
            flush()
            bullet_level = 0
            bullet = [re.sub(r"^\d+\. ", "", line)]
        elif line.lstrip().startswith("- "):
            flush()
            bullet_level = 1 if line.startswith("  ") else 0
            bullet = [line.lstrip()[2:]]
        else:
            if table:
                flush()
            para.append(line)
    flush()
    doc.save(str(OUT))
    return OUT


def refresh_and_export(path: Path) -> Path:
    """Word updates the contents, the list of figures and the figure numbers, then saves and exports a PDF"""
    # Word's COM object through PowerShell (no pywin32 needed)
    import subprocess

    pdf = path.with_suffix(".pdf")
    script = f"""
$ErrorActionPreference = 'Stop'
$w = New-Object -ComObject Word.Application
$w.Visible = $false; $w.DisplayAlerts = 0
try {{
  $d = $w.Documents.Open('{path}')
  [void]$d.Fields.Update()
  foreach ($t in $d.TablesOfContents) {{ $t.Update() }}
  foreach ($t in $d.TablesOfFigures) {{ $t.Update() }}
  [void]$d.Fields.Update()
  $d.Save()
  $d.ExportAsFixedFormat('{pdf}', 17)
  $d.Close($false)
}} finally {{ $w.Quit() }}
"""
    subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], check=True)
    return pdf


if __name__ == "__main__":
    out = build()
    print("built", out)
    if "--no-word" not in sys.argv:
        print("exported", refresh_and_export(out))
