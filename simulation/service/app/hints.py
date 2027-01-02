"""Hints (D-429): which laws can be used now, and what for, when the player asks.

The first layer is rules over the hearing's own state: whose turn it is, who is in the box, what is already on the record and
what is not. It needs no model and answers at once. Its texts are the case's (trial/hints.yaml) and its laws are records.
The second is a model's reading of the same position, asked for separately; it may only choose among the laws and the points
it is given, and a reply that names anything else is refused (INV-1).
"""
from __future__ import annotations

from pathlib import Path

import yaml

from .law_cards import LawCards
from .models import Hint, HintSheet, StrategyData, TrialState
from .objections import MARKER, NAMED_AUTHORITY

# What to listen for in the question now before the witness. On low the hint points at what is wrong; above it, at the rule.
LISTEN = {"LEADING": ("Listen to how it ends. Does the question already hold its answer?", ["QSO-136", "QSO-137"]),
          "HEARSAY": ("Whose eyes and ears does this answer come from?", ["QSO-71"]),
          "SPECULATION": ("Could the witness know this, or only guess it?", ["QSO-71"]),
          "IRRELEVANT": ("What would the answer prove about the charge?", ["QSO-133", "QSO-131"]),
          "ARGUMENTATIVE": ("Is this asked to learn something, or to wound?", ["QSO-148"]),
          "INADMISSIBLE": ("Is this something the law lets anyone prove at all?", ["QSO-38", "QSO-39"]),
          "BEYOND_SCOPE": ("Did the cross-examination ever raise this?", ["QSO-133"]),
          "NONE": ("Nothing need be wrong with a question for it to hurt. An objection that does not lie costs you the Judge's patience.", ["QSO-131"])}
CHECKLIST = "Leading? Second-hand? A guess? Beside the point? An insult? Barred by law? If it is none of these, let it run."
SHOWN = {"low": 5, "medium": 4, "hard": 3}
# The laws the adviser is given whatever the moment.
ALWAYS = {"defence": ["J-CHAIN", "J-DOUBT", "J-DOCK"], "prosecution": ["J-CHAIN-STATE", "J-MINOR", "J-SOLE"], "judge": ["J-DOUBT", "J-CHAIN", "CRPC-367"]}

STRATEGY_SYSTEM = (
    "You advise {who} in a fictional Pakistani Sessions trial used only for advocacy practice. You are given where the hearing stands, the points already "
    "on the record for and against, the exhibits, and LAWS, each with an id and what it is about. Say how the position can best be used now. Give two to "
    "four steps. Each step has TEXT, one or two plain sentences about this case using only the points given, and LAW_IDS, the ids of the laws it rests on, "
    "chosen only from LAWS. Say what the law allows and what it would gain; do not write any section, article, case name or citation in TEXT, and do not "
    "add any fact. Return only JSON matching the supplied schema.")


class HintBook:
    def __init__(self, path: Path, cards: LawCards, always: dict[str, list[str]] | None = None) -> None:
        self.cards = cards
        self.always = ALWAYS | (always or {})   # a case may name its own (D-466)
        self.hints = yaml.safe_load(path.read_text(encoding="utf-8"))["hints"]
        for item in self.hints:
            missing = [key for key in item["law"] if not cards.has(key)]
            if missing:
                raise ValueError(f"hint {item['id']}: laws not in the courtroom's records: {missing}")

    @staticmethod
    def _at(state: TrialState) -> str:
        return state.examination_phase if state.stage == "examination" else state.stage

    def sheet(self, state: TrialState, variables: dict[str, str], pending_flaw: str = "", may_move: bool = False) -> HintSheet:
        """The hints that fit this moment, those tied to the witness and the record before the general ones."""
        said = {entry.fact_id for entry in state.testimony}
        given_up = any(member.state == "given_up" for member in state.cast)
        fitting = []
        for order, item in enumerate(self.hints):
            if state.role not in item["roles"] or self._at(state) not in item["at"]:
                continue
            if state.stage == "examination" and item.get("witness", state.witness_id) != state.witness_id:
                continue
            if any(variables.get(key) != value for key, value in (item.get("when") or {}).items()):
                continue
            if item.get("has") and not said & set(item["has"]) or item.get("lacks") and said & set(item["lacks"]):
                continue
            if item.get("given_up") and not given_up or item.get("move") and not may_move:
                continue
            fitting.append((-sum(bool(item.get(key)) for key in ("witness", "has", "when", "lacks")), order, item))
        offered = {question.id: question for question in state.suggestions}
        hints = [self._pending(state, pending_flaw)] if pending_flaw and state.role != "judge" else []
        for _rank, _order, item in sorted(fitting, key=lambda entry: entry[:2]):
            question = offered.get(item.get("ask", "")) if state.difficulty != "hard" else None
            hints.append(Hint(id=item["id"], title=item["title"], text=item["text"], law=[self.cards.card(key) for key in item["law"]], question=question))
        return HintSheet(hints=hints[:SHOWN[state.difficulty]])

    def _pending(self, state: TrialState, flaw: str) -> Hint:
        text, law = LISTEN[flaw] if state.difficulty == "low" else (CHECKLIST, ["QSO-131", "QSO-137", "QSO-71", "QSO-148"])
        return Hint(id="pending", title="The question now before the witness", text=text, law=[self.cards.card(key) for key in law])

    # ---- the model's reading ------------------------------------------------------------------------------------

    def strategy_payload(self, state: TrialState, sheet: HintSheet, points_for: list[str], points_against: list[str]) -> dict:
        laws = {card.id: card for hint in sheet.hints for card in hint.law}
        for key in self.always[state.role]:
            laws.setdefault(key, self.cards.card(key))
        about = lambda card: self.cards.point(card.id) if card.id in self.cards.paragraphs else card.detail
        return {"stage": self._at(state), "witness": next((m.name for m in state.cast if m.id == state.witness_id), ""), "points_for": points_for[:12], "points_against": points_against[:12],
                "exhibits": [item.summary for item in state.evidence], "laws": [{"id": card.id, "about": about(card)} for card in laws.values()],
                "generation": {"temperature": 0, "num_predict": 500}}

    def check_strategy(self, data: StrategyData, allowed: set[str]) -> list[Hint]:
        """A step that names a law in its own words, or an id it was not given, is dropped; nothing is mended."""
        steps = []
        for number, step in enumerate(data.steps, start=1):
            if set(step.law_ids) <= allowed and step.law_ids and not NAMED_AUTHORITY.search(step.text) and not MARKER.search(step.text):
                steps.append(Hint(id=f"strategy.{number}", title=f"Step {len(steps) + 1}", text=step.text.strip(), law=[self.cards.card(key) for key in step.law_ids]))
        return steps

