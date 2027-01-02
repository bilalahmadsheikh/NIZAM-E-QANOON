"""Every sentence the court can say in the case, with who says it and how (D-434): the input of the voice render.

The case file's fixed lines come first (TrialStore.directed_lines). A judgment, an objection and a two-fact answer are put
together at the time from fixed sentences, so whole hearings are then played against the scripted court, in every role, length
and level, and each sentence spoken that is not yet on the list is added. What the pretend player argues is never taken: only
the courtroom's own words are recorded.

Each line is then given as the court says it in all three of its languages (D-435): the text is the caption, "say" is what the
voice is given (for Urdu, Devanagari with its pauses), "read" and "english" are what the check compares a take with.

    cd simulation && PYTHONPATH=service:. python ../tools/voices/court_lines.py --out lines.json [--case ahmed_appeal] [--games 4]
"""
from __future__ import annotations

import argparse
import asyncio
import json
import random
import re
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path

from app.accent import in_devanagari
from app.case_rules import DEFAULT_CASE, trial_cases
from app.court_language import LANGUAGES
from app.delivery import note, phrased
from app.trial_judgment import every_sentence
from app.voice_cast import speakable
from app.voice_pack import key_of, units
from evaluation import trial_balance

SILENT = {"StudentSpeak", "EvidencePresented", "WitnessReturned", "AppealReview", "Feedback"}   # the player's words, and what the client never voices
SPOKEN_BY = ("judge_01", "prosecutor_01", "defence_01", "witness_01", "witness_02", "witness_03", "witness_04", "witness_05", "accused_01", "narrator_01", "clerk_01")


def moment_of(part: str, kind: str, text: str) -> str:
    if part == "judge_01":
        if kind == "Verdict" or "acquitted" in text or "convicted" in text or "sentenced" in text:
            return "pronounce"
        if kind == "JudgeRuling":
            return "sustained" if text.startswith("Sustained") else "overruled" if text.startswith("Overruled") else "order"
        return "judgment"
    if part in ("prosecutor_01", "defence_01"):
        return "objection" if kind == "Objection" else "closing"
    return "costly"


def _hearings(job: tuple[str, str, str, str, int, str]) -> Counter:
    role, length, level, player, seed, case_id = job
    store, heard = trial_balance._build(case_id), Counter()
    act = store.act

    async def listen(session_id, action):
        state = await act(session_id, action)
        for event in state.events:
            if event.speaker_id in SPOKEN_BY and event.type not in SILENT:
                heard[(event.speaker_id, event.type, " ".join(event.text.split()))] += 1
        return state
    store.act = listen
    asyncio.run(trial_balance._play(store, role, length, level, player, random.Random(seed)))
    return heard


def collect(games: int, workers: int, case_id: str) -> list[dict]:
    store = trial_balance._build(case_id)
    argued = {" ".join(unit.split()) for side in trial_balance.argued(case_id).values() for text in side.values() for unit in units(text)}
    lines = {(line.part, " ".join(line.text.split())): line.moment for line in store.directed_lines()}
    accounts = [account for role, length in product(("defence", "prosecution", "judge"), ("short", "medium", "long")) for account in store._accounts(store.create("medium", role, length)).values()]
    for unit in dict.fromkeys(unit for texts in every_sentence(accounts, store.rules) for text in texts for unit in units(text)):
        lines.setdefault(("judge_01", unit), "judgment")
    known = {(part, unit) for part, text in lines for unit in units(text)}
    jobs = [(*job, seed, case_id) for job in product(("defence", "prosecution", "judge"), ("short", "medium", "long"), ("low", "medium", "hard"), ("careful", "ordinary", "idle")) for seed in range(games)]
    new_in, heard = Counter(), Counter()
    with ProcessPoolExecutor(workers) as pool:
        for number, found in enumerate(pool.map(_hearings, jobs, chunksize=4)):
            heard += found
            for (part, kind, text) in found:
                if (part, text) in lines:
                    continue
                for unit in units(text):
                    if (part, unit) not in known and unit not in argued:
                        known.add((part, unit))
                        lines[(part, unit)] = moment_of(part, kind, unit)
                        new_in[number * 10 // len(jobs)] += 1
    print("hearings", len(jobs), "| new sentences found in each tenth of them", [new_in[i] for i in range(10)])
    spoken: dict[str, dict] = {}   # a line said alike in two languages is recorded once
    for language, ((part, text), moment) in product(LANGUAGES, lines.items()):
        if line := said(store.tongue, part, text, moment, language, store.rules.manner.get(part, "")):
            spoken.setdefault(line["key"], line)
    return list(spoken.values())


def said(tongue, part: str, english: str, moment: str, language: str, manner: str = "") -> dict | None:
    """The line in one of the court's languages; None when the language has no words of its own for it."""
    text = tongue.shown(english, language)
    line = {"key": key_of(part, text), "part": part, "text": text, "language": language, "moment": moment}
    if not tongue.is_spoken_urdu(text):   # English in every language of the court ("Objection, my Lord.") is recorded once
        return {**line, "say": phrased(speakable(text, respell=False), moment), "note": note(part, moment, manner=manner)} if language == "en" or text != english else None
    words = {word.lower() for run, urdu in tongue.runs(text) if not urdu for word in re.findall(r"[A-Za-z]+", run)}
    return {**line, "lang": "hi", "say": phrased(tongue.spoken(text), moment), "read": tongue.spoken(text), "note": note(part, moment, language, manner),
            "english": {word: in_devanagari(speakable(word, respell=False)) for word in sorted(words)}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--games", type=int, default=4)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--case", default=DEFAULT_CASE, choices=trial_cases())
    args = parser.parse_args()
    found = collect(args.games, args.workers, args.case)
    args.out.write_text(json.dumps(found, ensure_ascii=False, indent=1), encoding="utf-8")
    for language in LANGUAGES:
        some = [line for line in found if line["language"] == language]
        print(language, len(some), "lines", sum(len(line["say"].split()) for line in some), "words", dict(Counter(line["part"] for line in some)))
