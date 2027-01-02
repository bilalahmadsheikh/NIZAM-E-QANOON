"""The law of the narcotics trial (cases/iqbal_narcotics), copied from the corpus (D-466).

Two files, in the forms the courtroom already reads: evidence/narcotics_law.yaml (the Control of Narcotic Substances Act, 1997
and the judgment paragraphs on custody, possession and the analyst's report) and sentencing/narcotics_trial.yaml (what the
judgment is written on). Nothing is typed by hand or by a model (INV-1); each provision is read as at a date (INV-5).

The federal Act is used because the trial is set in Islamabad: Punjab, Sindh, Khyber Pakhtunkhwa and Balochistan now have narcotics
Acts of their own. The general provisions and judgments are taken from the files the murder trial already uses, not read twice.

Run from WSL at the repository root, with the database up:
    python3 simulation/legal/build_narcotics_law.py [--as-of 2027-01-02] [--show]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_courtroom_law import clean, read_paragraphs, read_provisions  # noqa: E402
from build_sentencing_law import OUT as MURDER  # noqa: E402

LEGAL = Path(__file__).resolve().parent
CNSA_FEDERAL = "a75df62f-7d95-4070-a01e-3fd35c5ad696"
WANTED = {CNSA_FEDERAL: ("CNSA", "Control of Narcotic Substances Act, 1997", "section", {k: k for k in "6 9 20 21 22 25 29 35 36 45 46 47 48".split()})}
# id -> (paragraph id, the point it decides in a few words)
PARAGRAPHS = {
    "J-LINKS": ("644b5c72-bcfd-4eaa-bec0-2d16283a6d2a", "Every link of custody, from the roadside to the laboratory"),
    "J-ONELINK": ("d34efdb3-1477-4544-b5dd-ed0ebf0fd3d8", "One missing link in the custody is enough for doubt"),
    "J-MALKHANA": ("48a5ee3a-21ec-481c-993a-509f76c370c4", "No receipt, no register, and the carrier not examined"),
    "J-DAYS": ("4cb1dccf-5342-4a08-9681-6715495a415a", "Days the parcels cannot be accounted for"),
    "J-HANDED": ("8663a23e-c144-4ead-9097-f8404b8e6654", "Who handed the parcels over, and to whom"),
    "J-ROADCERT": ("9266a472-fb97-4931-9f88-c73d351d43b3", "The register and the road certificate not produced"),
    "J-CAVITY": ("b4a1c6e1-99d1-4c2a-829b-bca01beb8c2d", "A hidden space not shown, and a driver's knowledge"),
    "J-PUBLIC": ("797be070-7bf0-4904-bbda-99f9828699b8", "No independent witness at a public place"),
    "J-FILM": ("134467a2-53c8-4939-bf75-7781cf5b9266", "Why the police do not film a search"),
    "J-PHONES": ("ad1a72a6-514f-4be2-ad95-39dc9f13c80f", "What a phone's camera at a search would prove"),
    "J-PROTOCOL": ("d9639708-d0ff-4a9b-b073-bd7d367c2889", "An analyst's report that does not name its tests"),
    "J-GIVENUP": ("5c3a377b-97c7-4a8a-8c46-1299f9a1d87a", "Witnesses of the custody given up"),
    "J-POLICE": ("8fb8a61a-ed4e-4ad6-94fa-a1d58d9d6c1b", "Police officers are competent witnesses"),
    "J-QUANTITY": ("6308c795-c4d2-416c-9f4c-9e5bc02f178c", "A large quantity is not easily planted"),
    "J-DRIVER": ("45c05712-c873-4c78-b3b3-425b7a8f3510", "The driver answers for what the vehicle carries"),
    "J-PRESUME": ("d001fcfb-d987-46a4-b3c5-3fa3f0f029b3", "The presumption once possession is proved"),
}
# The judgment's own authorities: id -> the paragraph above that says what it is cited for.
CITED = {"SC-CUSTODY-2026": "J-ONELINK", "SC-POSSESSION-2026": "J-CAVITY"}
GENERAL_LAW = ("CRPC-265D", "CRPC-265E", "CRPC-265G", "CRPC-265H", "CRPC-340", "CRPC-342", "CRPC-382B")
GENERAL_CASES = ("SC-NAVEED-2021", "SC-ASIA-BIBI-2019", "SC-RAJA-KHURRAM-2020")


def write(path: Path, source: str, as_of: str, provisions: list, judgments: list) -> None:
    document = {"source": f"Nizam-e-Qanoon corpus ({source}), read by simulation/legal/build_narcotics_law.py", "as_of": as_of, "provisions": provisions, "judgments": judgments}
    path.write_text(yaml.safe_dump(document, allow_unicode=True, sort_keys=False, width=110), encoding="utf-8")
    print(f"wrote {len(provisions)} provisions and {len(judgments)} judgments to {path.relative_to(LEGAL)}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--as-of", default="2027-01-02")
    parser.add_argument("--show", action="store_true", help="print each judgment paragraph whole, to be read")
    args = parser.parse_args()
    provisions = read_provisions(WANTED, args.as_of)
    judgments = read_paragraphs(PARAGRAPHS, args.show)
    write(LEGAL / "evidence" / "narcotics_law.yaml", "operative_provision, judgment_paragraph", args.as_of, provisions, judgments)

    murder = yaml.safe_load(MURDER.read_text(encoding="utf-8"))
    general, cases = {item["id"]: item for item in murder["provisions"]}, {item["id"]: item for item in murder["judgments"]}
    paragraphs = {item["id"]: item for item in judgments}
    own = []
    for key, paragraph in CITED.items():
        item = paragraphs[paragraph]
        if not (item["citation"] and item["decided"]):
            raise SystemExit(f"{key}: the record of {paragraph} has no citation or date to cite it by")
        own.append({"id": key, "title": item["parties"] or item["case_no"], "court": item["court"], "citation": item["citation"], "case_no": item["case_no"], "decided": item["decided"],
                    "proposition": clean(item["text"]), "judgment_id": item["judgment_id"]})
    mine = {item["id"]: item for item in provisions}
    write(LEGAL / "sentencing" / "narcotics_trial.yaml", "operative_provision, v_release_judgment", args.as_of,
          [mine["CNSA-9"], mine["CNSA-29"], *(general[key] for key in GENERAL_LAW)], [*(cases[key] for key in GENERAL_CASES), *own])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
