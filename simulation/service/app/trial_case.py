"""The trial's case (D-429): who is called, at what length, and what changes from one hearing to the next.

Everything is authored in legal/cases/<case>/trial/ and fixed. A hearing's variables are drawn from its session id, so
two hearings differ and either can be replayed; nothing is drawn that the player's case file does not state.
"""
from __future__ import annotations

import random
from pathlib import Path

import yaml

from .case_rag import CaseRag
from .case_rules import CaseRules
from .models import CaseVariable, CastMember
from .objections import Article, ExaminationPlan
from .witness import WitnessAccount

def _lines(side: str, name: str, called_as: str) -> dict[str, str]:
    caller, opponent = ("The State", "Defence counsel") if side == "prosecution" else ("The defence", "Mr. Prosecutor")
    pronoun = "the State" if side == "prosecution" else "the defence"
    return {"call": f"My Lord, {pronoun} calls {name}, {called_as}.",
            "sworn": f"{name} takes the oath and enters the witness box.",
            "cross_invitation": f"Examination-in-chief is closed. {opponent}, you may cross-examine.",
            "re_invitation": f"Cross-examination is closed. Does {pronoun} wish to re-examine?",
            "step_down": f"The witness may step down. {caller} may proceed."}


class TrialCase:
    def __init__(self, case_dir: Path, plan: ExaminationPlan, rules: CaseRules) -> None:
        folder = case_dir / "trial"
        data = yaml.safe_load((folder / "cast.yaml").read_text(encoding="utf-8"))
        self.articles: dict[str, Article] = plan.articles
        self.cast = {item["id"]: item for item in data["witnesses"]}
        self.lengths = data["lengths"]
        self.witness_variables = rules.witness_variables
        self.defence_witness = next((item["id"] for item in data["witnesses"] if item["side"] == "defence"), "")
        self.variables: dict[str, dict[str, str]] = data["variables"]
        refs = set(rules.record_refs or CaseRag._record_refs)
        # PW-1's own plan, with the defence's questions and more of the State's; the caller's plan is left as it was given.
        first = ExaminationPlan(yaml.safe_load((case_dir / "examination.yaml").read_text(encoding="utf-8")), self.articles)
        first.attach(plan.account)
        first.add(yaml.safe_load((folder / "pw1_cross.yaml").read_text(encoding="utf-8"))["questions"])
        self.plans = {"witness_01": first}
        for key, item in self.cast.items():
            if key == "witness_01":
                continue
            source = yaml.safe_load((case_dir / item["file"]).read_text(encoding="utf-8"))
            source |= {"case_id": data["case_id"], **_lines(item["side"], item["name"], item["called_as"])}
            built = ExaminationPlan(source, self.articles, item["side"])
            built.attach(WitnessAccount(source, refs))
            self.plans[key] = built
        self._validate()

    def _validate(self) -> None:
        for name, length in self.lengths.items():
            if any(self.cast[key]["side"] != "prosecution" for key in length["witnesses"]):
                raise ValueError(f"length {name}: only the State's witnesses are listed; the defence chooses to call its own")
        known = {(name, value) for name, values in self.variables.items() for value in values}
        for plan in self.plans.values():
            used = {pair for fact in plan.account.facts.values() for pair in fact.when} | {pair for q in plan.questions.values() for pair in q.when}
            if used - known:
                raise ValueError(f"case variables not in the cast file: {sorted(used - known)}")
            # A question exists only in hearings where the facts it draws can be said.
            for question in plan.questions.values():
                for fact in plan.account.get(f"{question.draws} {question.rephrase_draws}".strip()):
                    if set(fact.when) - set(question.when):
                        raise ValueError(f"{question.id}: draws {fact.id}, which some hearings do not hold")
        first = ids = [key for plan in self.plans.values() for key in plan.questions]
        if len(set(ids)) != len(first):
            raise ValueError("two witnesses share a question id")

    # ---- one hearing ------------------------------------------------------------------------------------

    def draw(self, session_id: str, difficulty: str) -> dict[str, str]:
        """Every variable of one hearing. What makes the hearing harder leans with the difficulty; the rest is even."""
        rng = random.Random(session_id + ":case")
        lean = {"low": 0.15, "medium": 0.5, "hard": 0.85}[difficulty]
        drawn = {}
        for name, values in self.variables.items():
            options = list(values)
            harder = {"prosecutor": "senior", "bench": "strict", "composure": "guarded"}.get(name)
            roll = rng.random()
            drawn[name] = harder if harder and roll < lean else next(v for v in options if v != harder) if harder else options[int(roll * len(options))]
        return drawn

    def shown(self, drawn: dict[str, str], length: str) -> list[CaseVariable]:
        rule = self.lengths[length]
        called = list(rule["witnesses"]) + ([self.defence_witness] if rule["defence_witness"] else [])
        names = [name for key in called for name in self.witness_variables.get(key, ())] + ["prosecutor", "bench"]
        if length != "short":
            names.append("composure")
        return [CaseVariable(id=name, value=drawn[name], text=self.variables[name][drawn[name]]) for name in self.variables if name in names]

    def members(self, length: str) -> list[CastMember]:
        return [self.member(key) for key in self.lengths[length]["witnesses"]]

    def member(self, key: str) -> CastMember:
        item = self.cast[key]
        return CastMember(**{name: item[name] for name in ("id", "name", "called_as", "side", "who", "voice")})
