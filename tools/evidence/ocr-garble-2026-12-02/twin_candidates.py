"""twin_candidates.py OUT.json : for every served law with a garbled provision (docs/text-quality/garble-register.csv)
whose text is an as-made Gazette issue (drs.molaw), the released Pakistan Code laws of the same jurisdiction, kind and
year, with the evidence to decide whether they are one law (D-240). Read-only.

Evidence per pair: the act number each text PRINTS (read from its first pages: 'ACT No. XXVIII OF 1973', 'ORDINANCE NO.
X OF 1980'; the stored number is often missing), the title-word overlap, and the long title's word overlap. A pair is
'proposed' only when both texts print the same number, or (no number on one side) the long titles agree at 0.8 or
more; every other candidate is listed, never proposed. tools/record_consolidated_twins.py records only reviewed pairs."""
import csv
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, "/mnt/e/Nizam_e_Qanoon")
from nizam.storage.db import connect  # noqa: E402

STOP = {"the", "of", "and", "act", "ordinance", "order", "regulation", "regulations", "rules", "in", "for", "to",
        "on", "a", "an", "s", "west", "pakistan"}
NUM = re.compile(r"\b(ACT|ORDINANCE|ORDER|REGULATION|P\.?\s*O\.?)\s*N[Oo0]\.?\s*([IVXLC]+|\d+)\s*(?:OF|0F)\s*(1[89]\d\d|20\d\d)",
                 re.I)


def words(t):
    t = re.sub(r",?\s*\(?\d{4}\)?.*$", "", t or "")
    return {w for w in re.findall(r"[a-z]+", t.lower()) if w not in STOP and len(w) > 2}


def lwords(t):
    return {w for w in re.findall(r"[a-z]+", (t or "").lower()) if w not in STOP and len(w) > 2}


def ov(a, b):
    return len(a & b) / min(len(a), len(b)) if a and b else 0.0


def printed_numbers(cur, doc, year, pages=3):
    cur.execute("SELECT string_agg(text, ' ' ORDER BY page_no, block_no) FROM text_block t "
                "JOIN document d ON d.id=t.document_id AND d.is_active WHERE t.document_id=%s AND t.page_no<=%s",
                (doc, pages))
    t = cur.fetchone()[0] or ""
    return sorted({m.group(2).upper() for m in NUM.finditer(t) if m.group(3) == str(year)})


def main():
    reg = list(csv.DictReader(open("/mnt/e/Nizam_e_Qanoon/docs/text-quality/garble-register.csv", encoding="utf-8")))
    want = {r["instrument_id"] for r in reg
            if r["served"] == "True" and int(r.get("misread", r.get("garbled", "0"))) > 0}
    out = []
    with connect() as c, c.cursor() as cur:
        cur.execute("""SELECT i.id::text, i.document_id, i.jurisdiction::text, i.kind::text, i.year,
                              coalesce(nullif(x.display_title,''), x.short_title), i.long_title, i.source_url
                         FROM v_release_instrument i JOIN instrument x ON x.id=i.id""")
        rows = cur.fetchall()
        cons = {}
        for r in rows:
            if r[7] and "pakistancode" in r[7]:
                cons.setdefault((r[2], r[3], r[4]), []).append(r)
        for r in rows:
            if r[0] not in want or not (r[7] and "drs.molaw" in r[7]):
                continue
            cands = cons.get((r[2], r[3], r[4]), [])
            if not cands:
                continue
            a_num = printed_numbers(cur, r[1], r[4])
            best = []
            for c2 in cands:
                t_ov = ov(words(r[5]), words(c2[5]))
                l_ov = ov(lwords(r[6]), lwords(c2[6]))
                if t_ov < 0.34 and l_ov < 0.6:
                    continue
                c_num = printed_numbers(cur, c2[1], c2[4], pages=4)
                same_num = bool(set(a_num) & set(c_num))
                proposed = same_num or ((not a_num or not c_num) and l_ov >= 0.8 and t_ov >= 0.5)
                best.append(dict(as_made_doc=r[1], cons_doc=c2[1], as_made=r[5], consolidated=c2[5],
                                 year=r[4], kind=r[3], printed=[a_num, c_num], title_ov=round(t_ov, 2),
                                 long_title_ov=round(l_ov, 2), proposed=proposed,
                                 conflict=bool(a_num and c_num and not same_num)))
            if best:
                out.append(best)
    json.dump(out, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    prop = [p for grp in out for p in grp if p["proposed"]]
    print(f"as-made garbled laws with candidates: {len(out)}; proposed pairs: {len(prop)}; "
          f"as-made laws with >1 proposed: {sum(1 for g in out if sum(p['proposed'] for p in g) > 1)}")


if __name__ == "__main__":
    main()
