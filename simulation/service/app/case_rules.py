"""What one trial turns on (D-466): its exhibits, the arguments open to counsel, the lines its verdicts are drawn at, and the
sentences its judgment is written in.

All of it is the case's own data (legal/cases/<case>/trial/rules.yaml). The engine that weighs a hearing knows no case: a new
trial is a folder, not code. Every law is written {ID} there and rendered from its record (INV-1).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import yaml

LEGAL = Path(__file__).resolve().parents[2] / "legal"
CASES = LEGAL / "cases"
DEFAULT_CASE = "ahmed_appeal"
_SETS = ("needs_facts", "needs_exhibits")


def _angles(table: dict[str, dict]) -> dict[str, dict]:
    return {key: {name: set(value) if name in _SETS else value for name, value in rule.items()} for key, rule in table.items()}


@dataclass(frozen=True)
class CaseRules:
    case_id: str
    city: str
    trial_kind: str                     # "a murder trial": what the model that reads a closing is told it reads
    sentencing_law: Path
    exhibits: list[dict]
    angles: dict[str, dict]
    state_angles: dict[str, dict]
    doubt_angles: set[str]
    limits: dict                        # role -> length -> level -> (acquit, life)
    untested: dict[str, str]
    tested_by: dict[str, set[str]]
    circumstance_of: dict[str, set[str]]
    bare: int
    witness_variables: dict[str, tuple[str, ...]]
    strong_defence: dict[str, str]
    first_credit: str
    first_credit_name: str
    speakers: dict[str, str]
    persona: dict[str, dict[str, str]]
    state_closing: str
    argument: dict[str, tuple[str, str]]
    argument_cites: dict[str, str]
    judgment: dict
    accused: str                        # as the screen names the person in the dock
    charged_under: dict[str, str]       # the law of the charge, as the case file's button opens it: id, label
    guide: dict[str, str]               # what the client's guide says of this case: leans_on, ask_about, exhibit_point
    title: str = ""                     # the case as the player chooses it
    about: str = ""
    order: int = 99                     # where it stands in that list
    record_refs: tuple[str, ...] = ()   # the passages of the agreed record a witness's fact may bear on; empty: the appeal packet's own
    law_files: tuple[Path, ...] = ()    # the case's own law beside the courtroom's, each copied from the corpus by a builder
    sentence_names: dict[str, str] = field(default_factory=lambda: {"life": "life", "death": "death"})  # the two sentences, lighter and graver
    strategy_laws: dict[str, list[str]] = field(default_factory=dict)   # what the adviser is always given, by role
    manner: dict[str, str] = field(default_factory=dict)   # how a witness of this case speaks, where the part's usual manner does not fit
    evasions: tuple[str, ...] = ()      # what a guarded first witness says before a question that hurts is pressed

    @property
    def folder(self) -> Path:
        return CASES / self.case_id

    def sentence_label(self, key: str) -> str:
        """The sentence as a button or a band on the screen names it: "twenty years", "life"."""
        return self.sentence_names[key].removeprefix("imprisonment for ")

    def thresholds(self, difficulty: str, length: str = "short", role: str = "defence") -> dict[str, int]:
        acquit, life = self.limits[role][length][difficulty]
        return {"acquit": acquit, "life": life}


@lru_cache(maxsize=None)
def rules_for(case_id: str) -> CaseRules:
    path = CASES / case_id / "trial" / "rules.yaml"
    if not path.is_file():
        raise KeyError(f"no trial is written for case {case_id}")
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    sets = lambda table: {key: set(value) for key, value in table.items()}
    limits = data.pop("thresholds")
    rules = CaseRules(**data | {
        "limits": limits, "sentencing_law": LEGAL / data["sentencing_law"], "angles": _angles(data["angles"]), "state_angles": _angles(data["state_angles"]),
        "record_refs": tuple(data.get("record_refs") or ()), "law_files": tuple(LEGAL / name for name in data.get("law_files") or ()),
        "evasions": tuple(data["evasions"]),
        "doubt_angles": set(data["doubt_angles"]), "tested_by": sets(data["tested_by"]), "circumstance_of": sets(data["circumstance_of"]),
        "witness_variables": {key: tuple(value) for key, value in data["witness_variables"].items()},
        "argument": {key: tuple(value) for key, value in data["argument"].items()}})
    if rules.case_id != case_id:
        raise ValueError(f"{path}: names case {rules.case_id}")
    if rules.doubt_angles - set(rules.angles) or set(rules.untested) - set(rules.tested_by) or set(rules.angles) & set(rules.state_angles):
        raise ValueError(f"{path}: an angle or an exhibit is named that the file does not hold")
    return rules


def trial_cases() -> list[str]:
    """Every case that has a trial written for it, the built-in one first."""
    found = sorted(item.parent.parent.name for item in CASES.glob("*/trial/rules.yaml"))
    return sorted(found, key=lambda name: (name != DEFAULT_CASE, rules_for(name).order, name))
