"""D-459: page readings for numbers inside sentences, and footnotes, that opened false sections (18 laws, read 2 Jan 2027).

    python tools/evidence/build_false_section_readings.py      # renders each page, writes patch-DOC.json beside it

Each reading was read on the rendered page first. A joined number ("the age of \\n18. On A's death") changes only the line
break before it; a footnote block is set aside whole (source_apparatus_blocks). The files are recorded with
tools/record_curation_patch.py --readings FILE --apply.
"""
import hashlib
import json
import pathlib
import sys

import pymupdf

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from nizam.storage import legal_write  # noqa: E402
from nizam.storage.db import connect  # noqa: E402

OUT = ROOT / "tools/evidence/false-sections-2027-01-02"
DATA = pathlib.Path("/mnt/e/nizam-data")
JOIN, MARK = "a number inside a sentence opened a false section", "a footnote mark inside the text opened a false section"
# rows of a printed table whose serial numbers were read as sections: page -> the blocks that open them
ROWS = {5413: {19: [1115280, 1115281], 20: [1115306], 21: [1115328, 1115338, 1115345, 1115355], 22: [1115358, 1115372, 1115381],
               23: [1115396, 1115398, 1115400, 1115401, 1115418], 24: [1115441],
               27: [1115508, 1115511, 1115514, 1115517, 1115520, 1115523, 1115525],
               28: [1115528, 1115530, 1115533, 1115550, 1115552, 1115554, 1115555], 47: [1115800, 1115802, 1115804]}}
# document: [(page, before, after, a fragment naming the block when it is not `before`, defect)] or (page, block id)
PLAN = {
    3620: [(6, 428475)],
    4052: [(27, "Registration Act\n37. B", "Registration Act 37. B", None, MARK),
           (32, "43. A works his mine", ". A works his mine", None, MARK),
           (33, "45. The Court may grant an", ". The Court may grant an", None, MARK)],
    4215: [(45, "first March, \n1984. The", "first March, 1984. The", None, JOIN)],
    4290: [(62, 663943), (63, 663955)],
    4337: [(16, "Evidence Act, \n1872. (I", "Evidence Act, 1872. (I", None, JOIN),
           (43, "value of £ \n200. C fails", "value of £ 200. C fails", None, JOIN)],
    4351: [(45, "value of £ \n200. C fails", "value of £ 200. C fails", None, JOIN), (51, 696608), (55, 696658), (65, 696808)],
    4379: [(51, "attain the age of \n \n18. B is entitled", "attain the age of 18. B is entitled", None, JOIN),
           (60, "attaining the age of \n18. On A", "attaining the age of 18. On A", None, JOIN),
           (60, "die under the age of \n18. D has", "die under the age of 18. D has", None, JOIN)],
    4419: [(119, 773630)],
    4463: [(19, 828079), (20, 828092), (25, 828172), (26, 828184)],
    4486: [(160, "provided in section \n242. ", "provided in section 242. ", None, JOIN)],
    4501: [(189, "9 10[562. Power", "10[562. Power", "years of age is convicted of an offence punishable", MARK),
           (139, "under section \n562. Where", "under section 562. Where", None, JOIN), (167, 921893),
           (190, "3.4[(1A) Conviction", "4[(1A) Conviction", None, MARK)],
}


def flat(s: str) -> str:
    return " ".join(s.split())


def tight(s: str) -> str:
    return "".join(s.split())


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with connect() as conn, conn.cursor() as cur:
        for doc, readings in PLAN.items():
            cur.execute("SELECT b.object_key FROM document d JOIN blob b ON b.sha256 = d.sha256 WHERE d.id = %s", (doc,))
            pdf = pymupdf.open(DATA / cur.fetchone()[0])
            blocks = legal_write.blocks_for(doc)
            out = []
            for r in readings:
                page = r[0]
                on_page = [b for b in blocks if b["page_no"] == page]
                png = OUT / f"{doc}-p{page}.png"
                if not png.exists():
                    pdf[page - 1].get_pixmap(dpi=75, colorspace=pymupdf.csGRAY).save(png)
                printed = tight(pdf[page - 1].get_text())
                row = {"document_id": doc, "page_no": page, "render": png.relative_to(ROOT).as_posix(),
                       "render_sha256": hashlib.sha256(png.read_bytes()).hexdigest()}
                if len(r) == 2:
                    (block,) = [b for b in on_page if b["id"] == r[1]]
                    assert tight(block["text"])[:60] in printed, (doc, page, block["text"][:80])
                    # the locator names the page: a fragment printed once on it (a bare note number is too short)
                    for b in [block, *on_page]:
                        frag = b["text"].strip().split("\n")[0].strip()[:60]
                        if len(frag) >= 12 and sum(x["text"].lower().count(frag.lower()) for x in on_page) == 1:
                            break
                    else:
                        raise SystemExit(f"no locator on {doc} p{page}")
                    row |= {"source_apparatus_blocks": [r[1]], "match_text": frag, "before_text": frag, "after_text": frag,
                            "defect": "footnote text below the page rule read into law text, opening a false section",
                            "observed": f"Page {page} prints '{flat(block['text'])[:220]}' as a footnote below the page rule"
                                        f" (block {r[1]}). It is an amendment or reference note, not law text."}
                else:
                    _p, before, after, match, defect = r
                    (block,) = [b for b in on_page if before in b["text"]]
                    assert tight(before) in printed, (doc, page, before)
                    at = block["text"].index(before)
                    near = flat(block["text"][max(0, at - 90):at + len(before) + 90])
                    row |= {"match_text": match or before, "before_text": before, "after_text": after, "defect": defect,
                            "observed": f"Page {page} prints '{near}'. The number before the stop is "
                                        + ("a footnote mark" if defect == MARK else "part of the sentence, wrapped to a new line")
                                        + "; no section opens there."}
                out.append(row)
            (OUT / f"patch-{doc}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            print(doc, len(out))
        for doc, pages in ROWS.items():
            cur.execute("SELECT b.object_key FROM document d JOIN blob b ON b.sha256 = d.sha256 WHERE d.id = %s", (doc,))
            pdf = pymupdf.open(DATA / cur.fetchone()[0])
            blocks = {b["id"]: b for b in legal_write.blocks_for(doc)}
            out = []
            for page, ids in pages.items():
                png = OUT / f"{doc}-p{page}.png"
                if not png.exists():
                    pdf[page - 1].get_pixmap(dpi=75, colorspace=pymupdf.csGRAY).save(png)
                printed = tight(pdf[page - 1].get_text())
                for i in ids:
                    assert blocks[i]["page_no"] == page and tight(blocks[i]["text"])[:60] in printed, (doc, page, i)
                on_page = [b for b in blocks.values() if b["page_no"] == page]
                frag = next(f for b in [blocks[i] for i in ids] + on_page for f in [b["text"].strip().split("\n")[0].strip()[:60]]
                            if len(f) >= 12 and sum(x["text"].lower().count(f.lower()) for x in on_page) == 1)
                out.append({"document_id": doc, "page_no": page, "render": png.relative_to(ROOT).as_posix(),
                            "render_sha256": hashlib.sha256(png.read_bytes()).hexdigest(), "source_table_row_blocks": ids,
                            "match_text": frag, "before_text": frag, "after_text": frag,
                            "defect": "serial numbers of a printed table read as sections",
                            "observed": f"Page {page} prints rows of a table of rates or tariff headings; "
                                        + "; ".join(f"'{flat(blocks[i]['text'])[:60]}'" for i in ids)[:600]
                                        + ". The numbers are the table's serial numbers, not sections of the Act."})
            (OUT / f"patch-{doc}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            print(doc, len(out))


if __name__ == "__main__":
    main()
