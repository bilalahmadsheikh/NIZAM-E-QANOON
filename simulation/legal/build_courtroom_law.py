"""Every provision and judgment paragraph the trial can show, cite or hint at, copied from the corpus (D-429).

The law panel shows a law's own words the moment anyone in court names it, and a hint says how a law could be used. Neither
may carry a word written by hand or by a model as if it were the law (INV-1), so this builder reads each provision through
operative_provision as at a date (INV-5), and each judgment paragraph from its record, into evidence/courtroom_law.yaml.
What a law is FOR in this trial (`use`) is ours and is kept apart, in cases/ahmed_appeal/trial/hints.yaml.

Run from WSL at the repository root, with the database up:
    python3 simulation/legal/build_courtroom_law.py [--as-of 2026-12-28] [--show]
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_evidence_articles import QSO_FEDERAL, _text, psql, read_sections  # noqa: E402
from build_sentencing_law import CRPC_FEDERAL, PPC_FEDERAL  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "evidence" / "courtroom_law.yaml"
CONSTITUTION = "40689a31-cc0e-45ae-bd7f-044ea05c8021"

# instrument -> (id prefix, short name, unit word, {label in the corpus: label as printed})
WANTED = {
    QSO_FEDERAL: ("QSO", "Qanun-e-Shahadat Order, 1984", "Article", {k: k for k in (
        "21 22 24 38 39 40 46-A 59 71 78-A 117 119 121 122 129 131 132 133 136 137 138 140 141 143 144 146 148 150 151 153 161 164").split()}),
    CRPC_FEDERAL: ("CRPC", "Code of Criminal Procedure, 1898", "section", {
        "103": "103", "154": "154", "161": "161", "162": "162", "164": "164", "173": "173", "265C": "265-C", "265D": "265-D", "265E": "265-E",
        "265F": "265-F", "265G": "265-G", "265H": "265-H", "265K": "265-K", "340": "340", "342": "342", "345": "345", "367": "367", "374": "374",
        "382-B": "382-B", "410": "410", "417": "417", "423": "423", "509": "509", "510": "510", "540": "540", "544A": "544-A"}),
    PPC_FEDERAL: ("PPC", "Pakistan Penal Code, 1860", "section", {k: k for k in "34 193 194 201 300 302 309 310 311".split()}),
    CONSTITUTION: ("CONST", "Constitution of the Islamic Republic of Pakistan, 1973", "Article", {k: k for k in "4 9 10 10A 13 14".split()}),
}
# id -> (paragraph id, or (judgment id, printed paragraph number)), the point it decides in a few words
PARAGRAPHS = {
    "J-CHAIN": ("60c4a74a-d804-4b79-b145-4474d7be4792", "Circumstantial evidence must be one unbroken chain"),
    "J-CHAIN-STATE": ("f405e2ca-4dc1-4451-8b17-1ad331a45e96", "A complete chain of circumstances is enough to convict"),
    "J-DOUBT": ("5fc1797c-c6e2-48fb-87ae-a8fe41d6681d", "One circumstance creating reasonable doubt is enough"),
    "J-DOCK": ("c6cf5bef-3d30-4d34-978d-175fdea24818", "First identification in court, with no parade before it"),
    "J-LIGHT": ("0766cbf3-23b9-4267-9d29-55895102fc11", "Identification at night needs a proved source of light"),
    "J-IMPROVE": ("ae487237-7f37-43d6-9f9f-af4371bd8f2e", "A witness who improves on her police statement"),
    "J-RELATED": ("7ce0c97c-7a07-425f-b79b-477bb1ce688f", "A related witness and the need for corroboration"),
    "J-SOLE": ("24f77686-795f-47ff-bb3e-39a788197d7a", "Conviction on the word of one witness"),
    "J-MINOR": ("29149bf9-3068-4c65-9526-9800b576a471", "Minor discrepancies do not break an account"),
    "J-FIR": ("1e6fe9a4-f8af-4b35-87d7-fab79dd90fd0", "Unexplained delay in the FIR"),
    "J-MOTIVE": ("c7eac11c-5ebf-4b66-8768-64abc629bb84", "Motive cuts both ways"),
    "J-COMMON": ("58edb21b-74bb-4a22-beef-f041be8c348c", "A recovery from a common area of a building"),
    "J-ART40": ("f6a52513-5766-4b7d-9c5b-3c87d4fa3d94", "What a recovery on the accused's disclosure must satisfy"),
    "J-CDR": ("287cb436-7960-4657-8703-3387bdb9787a", "Phone data without the calls themselves"),
    "J-CCTV": (("b89e0fdf-abc3-4171-b923-3fee80147330", "55"), "Footage whose source is not proved"),
    "J-MEDICAL": ("17faed53-d4de-4e91-b0d7-16e03010523d", "Medical evidence cannot name the attacker"),
    "J-342": ("d7b38b23-7dde-4068-bfbd-47a2384d4722", "A circumstance not put to the accused"),
    "J-WITHHELD": ("448bfa79-3e4e-45c3-9e06-24caa1f9df49", "A natural witness who was not produced"),
    "J-540": ("d908b1e5-ff1e-43eb-b1df-e4cc6db2410c", "The Court's power to call a witness itself"),
    "J-265K": ("f2fe0f0d-e0ee-4190-9dfa-378c3609afdc", "Acquittal at any stage where conviction is improbable"),
    "J-SENTENCE": ("262488e8-5a9b-4b12-a8e7-778717eeb03f", "Motive not proved and the sentence of death"),
    "J-LATE": (("b89e0fdf-abc3-4171-b923-3fee80147330", "51"), "An objection to form is taken in time; inadmissible evidence is always open to objection"),
    "J-LEADING": (("c561e801-6283-4566-8159-0fb323feae3d", "9"), "A leading question stands if no one objects"),
}
SQL = """
select json_agg(json_build_object('paragraph_id', p.id, 'judgment_id', j.id, 'no', p.printed_no, 'text', p.text, 'court', c.name, 'code', j.court_code,
   'case_no', j.case_no_printed, 'parties', coalesce(j.parties_display, ''), 'decided', v.decision_date, 'neutral', j.neutral_citation,
   'reported', (select string_agg(r.printed, '; ' order by r.series, r.year) from reporter_citation r where r.judgment_id = j.id)))
from judgment_paragraph p join judgment j on j.id = p.judgment_id and j.decided_on = p.decided_on and j.is_active
join v_release_judgment v on v.id = j.id left join court c on c.code = j.court_code
where p.id = any(array[{ids}]::uuid[]) or {pairs};
"""


def clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def case_no(text: str) -> str:
    """The case number as printed, without the words the caption ran into it; a year the scan split ("20 19") is joined."""
    text = re.sub(r"\s*(?:\[|\b[A-Z][a-z]+ [A-Z][a-z]+ Versus\b).*$", "", clean(text)).rstrip(".")
    return re.sub(r"(?i)(\bof (?:19|20)) (\d\d)\b", r"\1\2", text)


def read_provisions(wanted: dict, as_of: str) -> list[dict]:
    """Each provision asked for, whole, as it stood on the date; one the corpus does not hold ends the build."""
    provisions, missing = [], []
    for instrument, (prefix, short, unit, labels) in wanted.items():
        found, record = read_sections(instrument, list(labels), as_of)
        for label, printed in labels.items():
            item = found.get(label)
            text = _text(item["parts"]) if item else ""
            if not text:
                missing.append(f"{prefix}-{label}")
                continue
            provisions.append({"id": f"{prefix}-{label.replace('-', '')}", "title": f"{short}, {unit} {printed}", "heading": item["heading"], "text": text,
                               "provision_id": item["provision_id"], "source_url": record["source_url"]})
    if missing:
        raise SystemExit(f"no operative text as at {as_of}: {missing}")
    return provisions


def read_paragraphs(paragraphs: dict, show: bool = False) -> list[dict]:
    """Each judgment paragraph, whole, with its court, case number, date and citation from the record."""
    single = [ref for ref, _ in paragraphs.values() if isinstance(ref, str)]
    pairs = [ref for ref, _ in paragraphs.values() if isinstance(ref, tuple)]
    rows = psql(SQL.format(ids=",".join(f"'{i}'" for i in single),
                           pairs=" or ".join(f"(p.judgment_id = '{j}' and p.printed_no = '{n}')" for j, n in pairs) or "false")) or []
    by_id = {row["paragraph_id"]: row for row in rows} | {(row["judgment_id"], row["no"]): row for row in rows}
    judgments = []
    for key, (ref, point) in paragraphs.items():
        row = by_id.get(ref)
        if row is None:
            raise SystemExit(f"{key}: paragraph {ref} is not in a released judgment")
        judgments.append({"id": key, "point": point, "court": row["court"], "case_no": case_no(row["case_no"] or ""), "parties": clean(row["parties"]), "decided": row["decided"],
                          "citation": row["reported"] or row["neutral"] or "", "paragraph": row["no"] or "", "text": clean(row["text"]),
                          "judgment_id": row["judgment_id"], "paragraph_id": row["paragraph_id"]})
        if show:
            print(f"\n=== {key} | {row['court']} | {row['decided']} | {clean(row['case_no'] or '')} | {row['parties']} | {row['reported']} | {row['neutral']}\n{clean(row['text'])}")
    return judgments


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--as-of", default="2026-12-28")
    parser.add_argument("--show", action="store_true", help="print each judgment paragraph whole, to be read")
    args = parser.parse_args()
    provisions = read_provisions(WANTED, args.as_of)
    judgments = [{key: value for key, value in item.items() if key != "parties"} for item in read_paragraphs(PARAGRAPHS, args.show)]
    document = {"source": "Nizam-e-Qanoon corpus (operative_provision, judgment_paragraph), read by simulation/legal/build_courtroom_law.py",
                "as_of": args.as_of, "provisions": provisions, "judgments": judgments}
    OUT.write_text(yaml.safe_dump(document, allow_unicode=True, sort_keys=False, width=110), encoding="utf-8")
    print(f"\nwrote {len(provisions)} provisions and {len(judgments)} judgment paragraphs to {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
