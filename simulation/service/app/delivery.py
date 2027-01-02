"""How each line of the hearing is said (D-434): the director's note a voice is given with the words.

What was read (docs/COURT-VOICES.md) comes down to four things a flat reading lacks:
  - each speaker fights in his own way and keeps to it: State counsel presses, defence counsel is quiet and exact, the Judge
    says little and is never hurried;
  - the same counsel has two voices, one for his own witness and a harder one for the other side's;
  - the pause does the work: before the question that matters, and after the answer that hurts;
  - a witness is not a performer: plain when sure, slower and lower when the answer costs something.
So a line's note is who is speaking and what is happening at that moment. The words are never touched: a note changes how a
line is said, not what the record shows. Notes are short because the voice model follows a short one best.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

MANNER = {   # how each part always speaks, whatever the moment
    "judge_01": "measured, deep, unhurried",
    "prosecutor_01": "firm, resonant, controlled",
    "defence_01": "calm, precise, low",
    "narrator_01": "intimate, grave, unhurried storyteller",
    "clerk_01": "loud, ceremonial, carrying across a hall",
    "accused_01": "tired, quiet, sincere",
    "witness_01": "soft, ordinary, a little nervous",
    "witness_02": "thick with grief, bitter",
    "witness_03": "dry, exact, clinical",
    "witness_04": "gruff, flat, official",
    "witness_05": "friendly, ordinary, eager to help",
}

MOMENT = {   # what is happening when the line is said
    # the bench
    "opening": "formal, opening the court",
    "charge": "solemn, reading a grave charge slowly",
    "record": "plain, noting it for the record",
    "call": "brisk and formal",
    "sustained": "short, final",
    "overruled": "short, slightly impatient",
    "reserved": "thoughtful, putting it off",
    "order": "stern, a quiet command",
    "bench_question": "patient, probing, wanting a straight answer",
    "sum_up": "formal, inviting counsel",
    "judgment": "grave, reading out the judgment, weighing each finding",
    "pronounce": "solemn, final, slow, the whole room silent",
    # counsel
    "chief": "conversational, helpful, leading the story gently",
    "suggest": "smooth, a little too confident",
    "cross": "slow, pointed, closing one door at a time",
    "strike": "quiet, deliberate, a pause before the last words",
    "attack": "hard, fast, accusing",
    "repair": "reassuring, steady",
    "withdraw": "graceful, unbothered",
    "rephrase": "patient, starting again",
    "objection": "sharp, sudden, on the feet",
    "closing": "building slowly, conviction, a pause before the end",
    # those who answer
    "plain": "plain, sure of it",
    "recall": "remembering, choosing the words",
    "costly": "slower, lower, reluctant, admitting it",
    "opinion": "heated, certain without proof",
    "plea": "low, steady, meaning it",
    "denial": "quiet, pained, direct",
    # the storyteller
    "tale": "drawing the listener in",
    "stage": "quiet, brief",
}

TONGUE = {   # how the language itself is carried (D-435); English is what the notes above were written for
    "mixed": "talking, not reading, at the easy pace of a Lahore courtroom",
    "ur": "courtly Urdu, rounded and unhurried",
}
_ORDINARY = "everyday Urdu, talking, not reading"   # those in the witness box and the dock, whatever the court speaks

# A question that insults more than it asks; the plans name them so.
_ATTACKS = ("liar", "insult", "bribe")
_CALLED_BY = {"witness_05": "defence"}   # every other witness is the State's
_EXPERT = "witness_03"                   # the doctor has no side: what he can say and what he cannot cost him the same


@dataclass(frozen=True)
class Line:
    part: str
    text: str
    moment: str
    manner: str = ""   # how this case's witness speaks, where the part's usual manner does not fit (D-466)

    @property
    def note(self) -> str:
        return note(self.part, self.moment, manner=self.manner)


def note(part: str, moment: str, language: str = "en", manner: str = "") -> str:
    """The direction for one line: the part's own manner, the moment, then the language it is carried in. Unknown names give
    what is known."""
    return ", ".join(words for words in (manner or MANNER.get(part, ""), MOMENT.get(moment, ""), _ORDINARY if language in TONGUE and part.startswith(("witness", "accused")) else TONGUE.get(language, "")) if words)


_TAG = re.compile(r",\s+((?:is|isn't|was|wasn't|did|didn't|do|don't|had|hadn't|has|hasn't|could|couldn't|would|wouldn't|are|aren't|have|haven't)\s+(?:he|she|it|you|they|that)(?: not)?\?)$")


# In Urdu the turn comes as a short last sentence ("Sach ho ya jhoot. Hai na?"), and a voice is given it in Devanagari.
_TURN = re.compile(r"(?<=[A-Za-z\u0900-\u097F]{2})(?<!Mr)(?<!Mrs)(?<!Ms)(?<!Dr)(?<!Mst)\.\s+(?=[^.?!]{2,40}\?$)")
_FIRST = re.compile(r"(?<=[\u0900-\u097F])\.\s+(?=\S)")


def phrased(say: str, moment: str) -> str:
    """The spoken text with its pauses written in, no word added or taken away: a voice model reads "..." as a held pause.
    Counsel waits before the last words of the question that matters; a witness stops after the first thing it cost to say."""
    if moment in ("strike", "attack"):
        return _TURN.sub("... ", _TAG.sub(r"... \1", say))
    if moment == "costly":
        if _FIRST.search(say):
            return _FIRST.sub("... ", say, count=1)
        return re.sub(r"(?<=[A-Za-z]{2})(?<!Mr)(?<!Mrs)(?<!Ms)(?<!Dr)(?<!Mst)\.\s+(?=[A-Z])", "... ", say, count=1)
    return say


def of_question(question) -> str:
    """The moment of a planned question, from its place in the examination, its flaw and how much it is worth."""
    if question.asked_by == "judge":
        return "bench_question"
    if question.id.rsplit(".", 1)[-1] in _ATTACKS:
        return "attack"
    if question.flaw == "LEADING":
        return "suggest"
    if question.phase == "cross":
        return "strike" if question.value >= 5 else "cross"
    return "repair" if question.phase == "re" else "chief"


def of_answer(witness_id: str, fact) -> str:
    """The moment of a witness's answer: an answer that helps the side that did not call him is given up, not offered."""
    if witness_id == _EXPERT:
        return "recall" if fact.excluded_as else "plain"
    if fact.excluded_as:
        return "opinion"
    against = "prosecution" if _CALLED_BY.get(witness_id, "prosecution") == "defence" else "defence"
    if fact.effect == against:
        return "costly"
    return "recall" if fact.effect != "neutral" and len(fact.text) > 120 else "plain"
