"""Copy the law the trial's judgment is written on into the courtroom, verbatim (D-412).

The trial exercise ends in a judgment: acquittal or conviction under section 265-H CrPC and, on conviction, a
sentence under section 302 PPC, with the period in custody under section 382-B, compensation under section 544-A and
a death sentence submitted for confirmation under section 374. Their text is never written by hand or by a model:
this builder reads it from the corpus through `operative_provision` as at a date (INV-1, INV-5). The judgment also
cites three Supreme Court decisions; their reported citation, case number and date of decision are read here from
the judgment records, and their names and propositions come from the reviewed case packet (authorities.yaml).

Run from WSL at the repository root, with the database up:
    python3 -I simulation/legal/build_sentencing_law.py [--as-of 2026-12-23]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_evidence_articles import _text, psql as _psql, read_sections  # noqa: E402  (the same reading of operative_provision)

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "sentencing" / "murder_trial.yaml"
PACKET = Path(__file__).resolve().parent / "cases" / "ahmed_appeal" / "authorities.yaml"
PPC_FEDERAL = "c65987e1-c501-42d4-ac5a-6e0d7c4a3332"   # Pakistan Penal Code, 1860, federal text
CRPC_FEDERAL = "3a25fccf-dbdd-4b26-9d27-d7f39ccd30a4"  # Code of Criminal Procedure, 1898, federal text
# id in the courtroom -> (instrument, label in the corpus, printed label, short name, what the judgment uses it for)
SECTIONS = {
    "PPC-302": (PPC_FEDERAL, "302", "302", "Pakistan Penal Code, 1860", "The punishments for qatl-i-amd"),
    "CRPC-265D": (CRPC_FEDERAL, "265D", "265-D", "Code of Criminal Procedure, 1898", "The Court frames in writing a charge against the accused"),
    "CRPC-265E": (CRPC_FEDERAL, "265E", "265-E", "Code of Criminal Procedure, 1898", "The charge is read and explained, and the accused is asked his plea"),
    "CRPC-265G": (CRPC_FEDERAL, "265G", "265-G", "Code of Criminal Procedure, 1898", "Where the accused leads no evidence the prosecutor sums up and the accused replies"),
    "CRPC-265H": (CRPC_FEDERAL, "265H", "265-H", "Code of Criminal Procedure, 1898", "The Court of Session records acquittal or conviction and passes sentence"),
    "CRPC-340": (CRPC_FEDERAL, "340", "340", "Code of Criminal Procedure, 1898", "The accused may give evidence on oath in disproof of the charge"),
    "CRPC-342": (CRPC_FEDERAL, "342", "342", "Code of Criminal Procedure, 1898", "The Court questions the accused generally on the case, without oath"),
    "CRPC-374": (CRPC_FEDERAL, "374", "374", "Code of Criminal Procedure, 1898", "A sentence of death is submitted to the High Court and not executed until confirmed"),
    "CRPC-382B": (CRPC_FEDERAL, "382-B", "382-B", "Code of Criminal Procedure, 1898", "The period of detention is taken into account in the sentence"),
    "CRPC-544A": (CRPC_FEDERAL, "544A", "544-A", "Code of Criminal Procedure, 1898", "Compensation to the heirs of the person killed"),
}
# Supreme Court decisions the packet's reviewer approved, by their judgment record.
JUDGMENTS = {
    "SC-NAVEED-2021": "ce4ca3e5-0589-45f1-8cbd-ddabad9788a3",
    "SC-ASIA-BIBI-2019": "9741e9ad-91f8-4609-abf5-2acf8cfd73f4",
    "SC-RAJA-KHURRAM-2020": "26458975-eab7-4dbe-8ea2-2851d0c03bdd",
}
JUDGMENT_SQL = """
select json_agg(json_build_object('id', j.id, 'court', j.court_code, 'case_no', j.case_no_printed, 'decided', j.decision_date,
       'reported', (select string_agg(r.printed, '; ' order by r.series, r.year) from reporter_citation r where r.judgment_id = j.id)))
from v_release_judgment j where j.id = any(array[{ids}]::uuid[]);
"""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--as-of", default="2026-12-23")
    args = parser.parse_args()
    provisions = []
    for instrument in (PPC_FEDERAL, CRPC_FEDERAL):
        wanted = {key: value for key, value in SECTIONS.items() if value[0] == instrument}
        found, instrument_record = read_sections(instrument, [value[1] for value in wanted.values()], args.as_of)
        for key, (_instrument, label, printed, short, purpose) in wanted.items():
            item = found.get(label)
            text = _text(item["parts"]) if item else ""
            if not text:
                print(f"{key}: no operative text as at {args.as_of}", file=sys.stderr)
                return 1
            provisions.append({"id": key, "title": f"{short}, section {printed}", "heading": item["heading"], "text": text,
                               "purpose": purpose, "provision_id": item["provision_id"], "source_url": instrument_record["source_url"]})
    packet = {item["id"]: item for item in yaml.safe_load(PACKET.read_text(encoding="utf-8"))["authorities"]}
    records = {item["id"]: item for item in _psql(JUDGMENT_SQL.format(ids=",".join(f"'{value}'" for value in JUDGMENTS.values()))) or []}
    judgments = []
    for key, judgment_id in JUDGMENTS.items():
        record = records.get(judgment_id)
        if not record or not record["reported"] or not record["decided"]:
            print(f"{key}: judgment record {judgment_id} is not released with a reported citation and a date", file=sys.stderr)
            return 1
        judgments.append({"id": key, "title": packet[key]["title"], "court": "Supreme Court of Pakistan" if record["court"] == "SC" else record["court"],
                          "citation": record["reported"], "case_no": " ".join(record["case_no"].split()), "decided": record["decided"],
                          "proposition": packet[key]["proposition"], "judgment_id": judgment_id})
    order = list(SECTIONS)
    provisions.sort(key=lambda item: order.index(item["id"]))
    document = {"source": "Nizam-e-Qanoon corpus (operative_provision, v_release_judgment, reporter_citation), read by "
                          "simulation/legal/build_sentencing_law.py; propositions from the reviewed packet authorities.yaml",
                "as_of": args.as_of, "provisions": provisions, "judgments": judgments}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(yaml.safe_dump(document, allow_unicode=True, sort_keys=False, width=110), encoding="utf-8")
    print(f"wrote {len(provisions)} provisions and {len(judgments)} judgments to {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
