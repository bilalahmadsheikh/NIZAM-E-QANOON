"""How often each kind of player wins the trial (D-429): the figures the judgment's thresholds are set by.

Plays whole hearings against the scripted court, with no model, no voice and no disk, for each role, length and level:
  careful   reads each question: objects on the right ground nine times in ten, asks what helps, avoids what an objection
            would stop, and argues what the record holds;
  ordinary  sees the flaw about half the time, picks questions from the file without much thought, argues one or two points;
  idle      objects to nothing, asks one question of each witness, and says the accused is innocent (or guilty).
A level is fair when a careful player usually wins, an idle one seldom does, and each level is harder than the last.

    cd simulation && PYTHONPATH=service:. python evaluation/trial_balance.py [--case ahmed_appeal] [--games 40]
"""
from __future__ import annotations

import argparse
import asyncio
import random
import tempfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import yaml

from service.app.case_rules import DEFAULT_CASE, rules_for, trial_cases
from service.app.config import Settings
from service.app.llm import ScriptedClient
from service.app.models import PlayerAction
from service.app.objections import ExaminationPlan, load_articles
from service.app.trial import TrialStore
from service.app.trial_judgment import EXCLUDED, weigh, worth

SEES = {"careful": .9, "ordinary": .5, "idle": 0}


def argued(case_id: str) -> dict[str, dict[str, str]]:
    """What each kind of player says in closing, from the case's own folder: role -> player -> closing."""
    return yaml.safe_load((rules_for(case_id).folder / "trial" / "balance.yaml").read_text(encoding="utf-8"))


class _Silent:
    include_voice_text = False

    def record(self, *_args, **_fields) -> None: ...


class _Store(TrialStore):
    def _save(self, state) -> None: ...


def _build(case_id: str = DEFAULT_CASE) -> _Store:
    rules = rules_for(case_id)
    plan = ExaminationPlan.load(rules.folder, load_articles(Settings(voice_enabled=False).evidence_articles, rules.law_files), rules.record_refs)
    return _Store(Path(tempfile.mkdtemp()), ScriptedClient(), _Silent(), plan, case_id=case_id)


async def _play(store: _Store, role: str, length: str, level: str, player: str, rng: random.Random):
    state = store.create(level, role, length)
    sign, act = (1 if role == "defence" else -1), lambda **fields: store.act(state.session_id, PlayerAction(**fields))
    asked: Counter = Counter()
    for _ in range(400):
        kinds = {item.type: item for item in state.available_actions if item.enabled}
        plan = store.case.plans[state.witness_id]
        if state.stage == "complete":
            return state
        if role == "judge":
            if state.ruling_request is not None or state.stage in {"statement", "judgment"}:
                state = await _bench(store, state, act, player, rng)
            else:
                state = await act(type="CALL_WITNESS" if state.stage == "preparation" else "NO_OBJECTION")
            continue
        if state.stage == "preparation":
            if role == "defence":
                for item in state.evidence[:{"careful": 3, "ordinary": 1, "idle": 0}[player]]:
                    state = await act(type="PRESENT_EVIDENCE", evidence_id=item.id)
            state = await act(type="CALL_WITNESS")
        elif state.pending_question is not None:
            flaw = plan.effective(plan.questions[state.pending_question.id], state.cross_topics)[0]
            if flaw != "NONE" and rng.random() < SEES[player]:
                state = await act(type="OBJECTION", subtype=flaw)
            else:
                state = await act(type="NO_OBJECTION")
        elif "ASK_QUESTION" in kinds:
            choices = list(kinds["ASK_QUESTION"].choices)
            account = store._account(state)
            if player == "careful":  # the file's good questions, the best first, and none whose answer hurts
                value = lambda item: sum(worth(fact)[0] * sign for fact in account.get(plan.questions[item.id.split("#")[0]].draws) if fact.kind not in EXCLUDED)
                choices = [item for item in choices if (plan.questions[item.id.split("#")[0]].flaw == "NONE" or "#" in item.id) and value(item) >= 0]
                choices.sort(key=lambda item: -value(item))
            else:
                rng.shuffle(choices)
            where = (state.witness_id, state.examination_phase)
            limit = {"careful": 9, "ordinary": 3, "idle": 1}[player]
            must = state.examination_phase == "chief" and not any(entry.witness_id == state.witness_id for entry in state.testimony)
            if choices and asked[where] < limit or must:
                asked[where] += 1
                state = await act(type="ASK_QUESTION", question_id=(choices or kinds["ASK_QUESTION"].choices)[0].id)
            else:
                state = await act(type="END_EXAMINATION")
        elif "NEXT_WITNESS" in kinds:
            state = await act(type="NEXT_WITNESS")
        elif "CALL_DEFENCE_WITNESS" in kinds:
            good = store._drawn(state).items() >= store.rules.strong_defence.items()
            state = await act(type="CALL_DEFENCE_WITNESS" if (player == "careful" and good or player == "ordinary" and rng.random() < .5) else "NO_DEFENCE_EVIDENCE")
        else:
            state = await act(type="SUBMIT_CLOSING", text=argued(store.rules.case_id)[role][player])
    raise RuntimeError("a hearing did not end")


async def _bench(store, state, act, player, rng):
    """The Judge's three tasks: a careful one rules as the law requires and convicts or acquits by the record; an ordinary one is
    right half the time; an idle one overrules everything and always convicts."""
    if state.ruling_request is not None:
        plan, request = store.case.plans[state.witness_id], state.ruling_request
        lies = plan.rule(plan.questions[request.question_id], request.ground, state.cross_topics).outcome == "sustained"
        right = {"careful": True, "ordinary": rng.random() < .5, "idle": not lies}[player]
        return await act(type="RULE", subtype="SUSTAINED" if lies == right else "OVERRULED")
    if state.stage == "statement":
        every = store.statement["question_ids"]
        return await act(type="PUT_CIRCUMSTANCES", choices=every if player == "careful" else every[:3])
    choices = [item.id for item in next(item for item in state.available_actions if item.type == "PRONOUNCE").choices]
    limits, doubt = store.rules.thresholds(state.difficulty, state.length, "judge"), weigh(state, store._accounts(state)).doubt
    verdict = {"careful": "ACQUIT" if doubt >= limits["acquit"] else "LIFE" if doubt >= limits["life"] else "DEATH",
               "ordinary": rng.choice(["ACQUIT", "LIFE", "DEATH"]), "idle": "DEATH"}[player]
    return await act(type="PRONOUNCE", subtype=verdict, choices=choices[:4], text="Reasons.")


def _cell(job: tuple) -> tuple:
    role, length, level, player, games, case_id = job
    store, rng = _build(case_id), random.Random(f"{role}{length}{level}{player}")

    async def run():
        return [await _play(store, role, length, level, player, rng) for _ in range(games)]

    states = asyncio.run(run())
    outcomes = Counter(state.judgment.outcome for state in states)
    doubts = sorted(state.judgment.doubt for state in states)
    won = outcomes["acquitted"] if role == "defence" else games - outcomes["acquitted"]
    if role == "judge":  # a Judge wins when the judgment stands on appeal
        outcomes, won = Counter(f"{state.judgment.outcome}/{state.appeal.outcome}" for state in states), sum(state.appeal.outcome == "upheld" for state in states)
    return role, length, level, player, won / games, dict(outcomes), doubts[len(doubts) // 10], doubts[len(doubts) // 2], doubts[-1 - len(doubts) // 10], states[0].judgment.acquit_at


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--games", type=int, default=40)
    parser.add_argument("--roles", default="defence,prosecution,judge")
    parser.add_argument("--case", default=DEFAULT_CASE, choices=trial_cases())
    args = parser.parse_args()
    games, roles = args.games, args.roles.split(",")
    jobs = [(role, length, level, player, games, args.case) for role in roles for length in ("short", "medium", "long")
            for level in ("low", "medium", "hard") for player in ("careful", "ordinary", "idle")]
    print(f"{'role':12}{'length':8}{'level':8}{'player':10}{'wins':>6}  doubt p10/50/90 (acquits at)")
    with ProcessPoolExecutor(4) as pool:
        for role, length, level, player, won, outcomes, low, mid, high, line in pool.map(_cell, jobs):
            print(f"{role:12}{length:8}{level:8}{player:10}{won:6.0%}  {low}/{mid}/{high} ({line})  {outcomes}")


if __name__ == "__main__":
    main()
