"""The law of the online blackmail trial (cases/saleem_online), copied from the corpus (D-492).

Two files, in the forms the courtroom already reads: evidence/online_law.yaml (the Prevention of Electronic Crimes Act, 2016 as it
stands after its 2025 amendment, and the judgment paragraphs on phones, SIMs, seals and who sat at the screen) and
sentencing/online_trial.yaml (what the judgment is written on). Nothing is typed by hand or by a model (INV-1); each provision is read
as at a date (INV-5). The general provisions and judgments are taken from the files the murder trial already uses, not read twice.

A paragraph that names a complainant was left out, whatever it decides: the reader needs the rule and not the person.

Run from WSL at the repository root, with the database up:
    python3 simulation/legal/build_online_law.py [--as-of 2027-01-02] [--show]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_courtroom_law import clean, read_paragraphs, read_provisions  # noqa: E402
from build_narcotics_law import GENERAL_CASES, GENERAL_LAW  # noqa: E402
from build_sentencing_law import OUT as MURDER  # noqa: E402

LEGAL = Path(__file__).resolve().parent
PECA = "fcc36a75-71ad-48dc-9123-687d3508679d"
WANTED = {PECA: ("PECA", "Prevention of Electronic Crimes Act, 2016", "section", {k: k for k in "20 24 29 33 35 40 43 44 45 47".split()})}
# id -> (paragraph id, the point it decides in a few words)
PARAGRAPHS = {
    "J-UNSEALED": ("73f2898c-8645-46b2-b46a-43f8f61c7b6c", "A phone sent unsealed, and its SIM never checked"),
    "J-SENDER": ("dfd87a41-ede1-443c-b465-46a78d7921d9", "What is on a phone does not by itself show who sent it"),
    "J-SIMLINK": ("e8b4c2c3-62c0-41a7-9a62-df601728bfb4", "The report left out the SIM that would join the phone to the accused"),
    "J-SEALTIME": ("a80e4634-ba4a-4738-8fc0-99dc153058e4", "Devices neither sent at once nor sealed"),
    "J-DIGITAL": ("b3c27afb-7a44-4d97-91ef-b3df98491f8f", "Evidence from modern devices is tested with caution"),
    "J-FORENSIC": ("ee76f8ea-6c37-4e6c-a2c6-2517168b637f", "Messages that no expert examined"),
    "J-EXCLUSIVE": ("981f723b-38ad-4338-bd12-31c2869079c1", "A phone in the accused's own use, joined to the act by its contents"),
    "J-TRAIL": ("2f263c14-ec87-489b-aef6-14fbca64d10a", "Number and internet address as one chain, and small gaps in it"),
    "J-NOEYES": ("04e6ab44-adb3-4acc-97e1-d3216b33651c", "Digital proof can be enough without an eyewitness"),
    "J-ALIBI": ("57507580-0a3e-493d-b86b-89d3ec185481", "An alibi that rests on people and not on records"),
}
# The judgment's own authorities: id -> the paragraph above that says what it is cited for.
CITED = {"HC-DEVICE-2026": "J-UNSEALED", "HC-SENDER-2026": "J-SENDER"}


def write(path: Path, source: str, as_of: str, provisions: list, judgments: list) -> None:
    document = {"source": f"Nizam-e-Qanoon corpus ({source}), read by simulation/legal/build_online_law.py", "as_of": as_of, "provisions": provisions, "judgments": judgments}
    path.write_text(yaml.safe_dump(document, allow_unicode=True, sort_keys=False, width=110), encoding="utf-8")
    print(f"wrote {len(provisions)} provisions and {len(judgments)} judgments to {path.relative_to(LEGAL)}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--as-of", default="2027-01-02")
    parser.add_argument("--show", action="store_true", help="print each judgment paragraph whole, to be read")
    args = parser.parse_args()
    provisions = read_provisions(WANTED, args.as_of)
    judgments = read_paragraphs(PARAGRAPHS, args.show)
    write(LEGAL / "evidence" / "online_law.yaml", "operative_provision, judgment_paragraph", args.as_of, provisions, judgments)

    murder = yaml.safe_load(MURDER.read_text(encoding="utf-8"))
    general, cases = {item["id"]: item for item in murder["provisions"]}, {item["id"]: item for item in murder["judgments"]}
    paragraphs = {item["id"]: item for item in judgments}
    own = []
    for key, paragraph in CITED.items():
        item = paragraphs[paragraph]
        if not item["decided"]:
            raise SystemExit(f"{key}: the record of {paragraph} has no date to cite it by")
        # A High Court judgment no reporter has printed is cited by its number, court and date, all from its record.
        own.append({"id": key, "title": item["parties"] or item["case_no"], "court": item["court"], "citation": item["citation"] or item["court"], "case_no": item["case_no"],
                    "decided": item["decided"], "proposition": clean(item["text"]), "judgment_id": item["judgment_id"]})
    mine = {item["id"]: item for item in provisions}
    write(LEGAL / "sentencing" / "online_trial.yaml", "operative_provision, v_release_judgment", args.as_of,
          [*(mine[f"PECA-{number}"] for number in ("20", "24", "45", "47")), *(general[key] for key in GENERAL_LAW)], [*(cases[key] for key in GENERAL_CASES), *own])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
