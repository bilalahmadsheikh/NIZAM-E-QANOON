from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import time
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from uuid import uuid4

import yaml

from fastapi import APIRouter, Body, Depends, Header, HTTPException, Query

from . import appeal, owners
from .case_rag import CaseRag, RecordChunk
from .case_rules import CASES, DEFAULT_CASE, rules_for, trial_cases
from .hints import STRATEGY_SYSTEM, HintBook
from .law_cards import LawCards, as_shown
from .law_library import LawLibraryRag, LawLibraryUnavailable, quote_statute
from .trial_case import TrialCase
from .trial_flow import OBJECTION_LINES, OTHER, SIDE_NAME, SPEAKER, TrialFlow
from .trial_judgment import SentencingLaw, Judgment, decide, open_angles, split_sentences, weigh
from .llm import LLMClient, LLMUnavailable
from .bilingual import render_english, translate_reply
from .court_language import LANGUAGES, UNSAID, CourtLanguage, present, say_in_court, story_in
from .delivery import Line, of_answer, of_question
from .gloss import gloss, language_of
from .models import (ChiefObjectionData, ClosingAnglesData, ConsistencyCheckData, CreateSessionRequest, CustomExhibit, Difficulty, EvidenceItem, HearingLength,
                     HintSheet, JudgmentAuthority, JudgmentFinding, LawCard, StrategyData, ObjectionEntry, ObjectionRulingData, PerformanceMetric, PlayerAction,
                     RecordSupportCheckData, Role, StateObjectionData, TrialEvent, TrialJudgment, TrialState, TrialStory, WitnessReplyData)
from .monitoring import ExecutionMonitor
from .objections import (CHIEF_RULING_SYSTEM, CHIEF_SCREEN_SYSTEM, FORM_GROUNDS, GROUND_ARTICLE, GROUND_WORDS, JUDGE_RULING_SYSTEM, JUDGE_TEMPERAMENT, STATE_SCREEN_SYSTEM,
                         STATE_TEMPERAMENT, ExaminationPlan, ObjectionCheckError, check_ruling, check_state_objection, render_markers,
                         ruling_payload, screen_payload, speaking_parts)
from .packet import PacketError


MAX_STORED_SESSIONS = 12     # of one player; the oldest goes first
MAX_ALL_SESSIONS = int(os.getenv("NQ_MAX_SESSIONS", "600"))   # of every player together, in each case
KEEP_DAYS = 30               # a hearing nobody has gone back to, as a saved question (D-427)
SPEAKING = frozenset({"judge_01", "prosecutor_01", "defence_01", "accused_01", "witness_01", "witness_02", "witness_03", "witness_04", "witness_05"})
UNSUPPORTED_WITNESS_ANSWER = "I don't know. I can only tell the Court what I saw myself."
# How the corpus names the codes a trial speaks of, for a law the courtroom's own files do not hold.
LAW_TITLES = {"PPC": "Pakistan Penal Code, 1860, section {}", "CRPC": "Code of Criminal Procedure, 1898, section {}",
              "QSO": "Qanun-e-Shahadat Order, 1984, Article {}", "CONST": "Constitution of the Islamic Republic of Pakistan, 1973, Article {}",
              "CNSA": "Control of Narcotic Substances Act, 1997, section {}", "PECA": "Prevention of Electronic Crimes Act, 2016, section {}"}
ROMAN_URDU = CASES.parent / "roman_urdu.txt"
CLOSING_ANGLES_SYSTEM = ("You read counsel's closing submission in {trial_kind} for a Sessions judge. For each angle in angles, list "
                         "the numbers of the sentences in sentences that argue it; leave out an angle no sentence argues. An angle is argued only "
                         "when the sentence makes that point, not when it merely mentions a word. Use only the angle ids given.")
WITNESS_SYSTEM = ("You are {name}, {called_as}, {standing} giving evidence in a Sessions Court in {city}, in a fictional training case. "
                  "Speak in the first person, as {manner} from the witness box: plain spoken words, short sentences, "
                  "no more than three. Answer only the question asked, using only the facts in witness_account; you may combine facts and put them "
                  "in your own words, but add no detail they do not contain: no new time, place, name, colour, number or event. The facts in "
                  "best_match are the likeliest to answer the question; when drawn is true, answer with exactly those facts. Under cross-examination "
                  "concede a fact in your account when it is put to you, but never volunteer more than is asked. If no fact answers the question, set "
                  "answerable false. Never state a legal conclusion such as guilt, conviction or acquittal. record_refs: the ids of the facts you used.")
# D-433: a question in Urdu is answered in Urdu. "I do not know" is a fixed line, so its Urdu is written here, by the speaker's gender.
# How a witness speaks to whoever is asking (D-454): this defence counsel is a woman, State counsel a man, and the Bench is the Bench.
ADDRESS = {"defence": "madam", "prosecution": "sir", "judge": "my Lord"}
# D-454: the Bench's remark is a fixed line, so it is always good Urdu; what the check found is told to the player in the notes.
INCONSISTENT = "The Court notes, for the record, that this answer does not agree with what the witness said earlier."
CONSISTENCY_SYSTEM = (
    "You are checking a witness's testimony for internal consistency in a fictional educational courtroom. "
    "Compare NEW_ANSWER against PRIOR_ANSWERS (the same witness's earlier testimony this hearing) and RETRIEVED_PASSAGES (the case record). "
    "contradicts is true only when one statement in NEW_ANSWER and one earlier statement cannot both be true of the same moment and the same thing. "
    "These are not contradictions: a paraphrase, an elaboration, an answer to a different question; knowing a person from before, and not seeing a "
    "face on that evening; pointing to a person in court now, and not having named him to the police then; giving a reason for something said before. "
    "If contradicts is true, name the two statements that cannot both be true in one plain sentence; otherwise leave explanation empty.")
UNSUPPORTED_URDU = {"f": "مجھے معلوم نہیں۔ میں عدالت کو صرف وہی بتا سکتی ہوں جو میں نے خود دیکھا۔", "m": "مجھے معلوم نہیں۔ میں عدالت کو صرف وہی بتا سکتا ہوں جو میں نے خود دیکھا۔"}
PROMPTS = Path(__file__).resolve().parents[1] / "prompts"
RESERVED_RULING = "Objection noted. It will be decided at final arguments; the witness may answer."
COURT_UNAVAILABLE = "The court is unavailable: the model did not respond. What you wrote is still in the draft; please retry."


@dataclass(frozen=True)
class Heard:
    """A line as counsel said it and, when that was in Urdu, how it reads in English (D-433)."""
    said: str
    english: str = ""   # the model's checked rendering
    words: str = ""     # the lexicon's words, there whenever the line is in Urdu

    @property
    def matched(self) -> str:
        return " ".join(part for part in (self.english, self.words) if part) or self.said


class WitnessResponseUnavailable(RuntimeError):
    pass


async def _nothing(value):
    return value


def addressed(answer: str, role: str) -> str:
    """The answer with counsel addressed as who they are: the model says "sir" to everyone (D-454)."""
    def right(match: re.Match) -> str:
        word = ADDRESS[role]
        return word[0].upper() + word[1:] if match[0][0].isupper() else word
    return re.sub(r"\b(?:sir|madam|ma'am)\b", right, answer, flags=re.IGNORECASE)


@lru_cache(maxsize=1)
def court_tongue() -> CourtLanguage:
    """What every case's court says, in one book (D-466): a ruling is the same words in every trial, and the voices are given a
    caption without being told whose it is."""
    return CourtLanguage([CASES / case_id / "spoken.yaml" for case_id in trial_cases()], ROMAN_URDU)


class TrialStore(TrialFlow):
    """One case's hearings: local persistence and the model's turns; how a hearing runs is trial_flow.py (D-429)."""
    def __init__(self, runtime_dir: Path, llm: LLMClient, monitor: ExecutionMonitor, plan: ExaminationPlan,
                 law: SentencingLaw | None = None, library: LawLibraryRag | None = None, case_id: str = DEFAULT_CASE) -> None:
        self.plan = plan
        self.rules = rules_for(case_id)
        folder = self.rules.folder
        self.law = law or SentencingLaw(self.rules.sentencing_law, plan.articles)
        self.stories = {role: self._load_story(folder / "story.yaml", role) for role in ("defence", "prosecution", "judge")}
        self.story = self.stories["defence"]
        self.statement = self._load_statement(folder / "statement_342.yaml")
        self.case = TrialCase(folder, plan, self.rules)
        self.cards = LawCards(self.law, *self.rules.law_files)
        self.hints = HintBook(folder / "trial" / "hints.yaml", self.cards, self.rules.strategy_laws)
        self.state_closing, self.argument, self.argument_cites = self.rules.state_closing, self.rules.argument, self.rules.argument_cites
        self.library = library
        self.tongue = court_tongue().told_of(self.rules.speakers)
        self.court_prompt = (PROMPTS / "say_in_court_v1.txt").read_text(encoding="utf-8")
        self._locks: dict[str, asyncio.Lock] = {}
        self.articles = plan.articles
        # one file a hearing (D-467): a move writes that hearing alone. The one file there used to be is taken apart once.
        self.path = runtime_dir / "trial_sessions" / case_id
        self.path.mkdir(parents=True, exist_ok=True)
        self._earlier = runtime_dir / ("trial_sessions.json" if case_id == DEFAULT_CASE else f"trial_sessions_{case_id}.json")
        self.llm = llm
        self.monitor = monitor
        self.sessions = self._load()
        self.render_prompt = (PROMPTS / "render_english_v1.txt").read_text(encoding="utf-8") + " Some sentences are in Roman Urdu, which is Urdu written in Latin letters: render those the same way."
        self.translate_prompt = (PROMPTS / "translate_urdu_v1.txt").read_text(encoding="utf-8")

    def create(self, difficulty: Difficulty = "medium", role: Role = "defence", length: HearingLength = "short") -> TrialState:
        session_id = str(uuid4())
        state = TrialState(session_id=session_id, owner=owners.caller(), case_id=self.rules.case_id, difficulty=difficulty, role=role, length=length, stage="preparation", current_turn="player",
                           available_actions=[], objectives=self._objectives_for(role, length), evidence=self._evidence(), witness_state="waiting", score=0,
                           performance=self._performance(), events=[], story=self.stories[role], cast=self.case.members(length),
                           variables=self.case.shown(self.case.draw(session_id, difficulty), length))
        self._refresh(state); self.sessions[state.session_id] = state; self._prune(state.owner); self._save(state); return state

    def get(self, session_id: str) -> TrialState:
        state = self.sessions.get(session_id)
        if state is None or not owners.reachable(state.owner): raise KeyError(session_id)   # another player's is not found either
        return state

    async def act(self, session_id: str, action: PlayerAction, language: str = "en") -> TrialState:
        """One act of the player's. It is worked out on a copy, which replaces the hearing only when it is whole: a model that
        fails, or an act the rules refuse, leaves the hearing exactly as it was. Two acts sent together are taken in turn."""
        self.get(session_id)
        async with self._locks.setdefault(session_id, asyncio.Lock()):
            state = self.get(session_id).model_copy(deep=True)
            self._check(state, action)
            state.events, state.language = [], language
            await self._dispatch(state, action)
            state.law_cards = self.cards.attach(state.events)
            state.history.extend(event.model_copy(deep=True) for event in state.events)
            # ponytail: bounded local transcript; use paged storage for hearings over 500 events.
            if len(state.history) > 500:
                state.history = state.history[-500:]
                state.history_truncated = True
            self._refresh(state)
            unwritten = list(dict.fromkeys((event.speaker_id, event.metadata.get("english") or event.text) for event in state.events
                                           if event.type not in UNSAID | {"StudentSpeak"} and event.speaker_id in SPEAKING and event.text not in state.say_tried
                                           and self.tongue.marked(event.metadata.get("english") or event.text, language) is None)) if language != "en" else []
            if unwritten:   # what a model said just now, in the court's language (D-435); its English is what the hearing keeps
                state.renderings.update(await say_in_court(self.llm, self.court_prompt, unwritten, language, self.tongue, self.monitor, session_id))
            self.sessions[session_id] = state
            self._save(state)
            return state

    @staticmethod
    def _check(state: TrialState, action: PlayerAction) -> None:
        option = next((item for item in state.available_actions if item.type == action.type), None)
        if option is None or not option.enabled:
            raise ValueError(option.note if option and option.note else "action is not available in the current backend state")
        if action.type == "ASK_QUESTION" and not (action.text or action.question_id) or action.type == "SUBMIT_CLOSING" and not action.text:
            raise ValueError("this action requires a response")
        if action.type in {"PRESENT_EVIDENCE", "EXAMINE_EVIDENCE"} and not action.evidence_id:
            raise ValueError("this action requires an evidence item")
        if action.type == "PRESENT_CUSTOM_EXHIBIT" and not (action.text and action.filename):
            raise ValueError("this action requires a filename and a caption")
        if action.type in {"RULE", "PRONOUNCE"} and action.subtype not in option.subtypes:
            raise ValueError("that decision is not open now")

    def _exhibit(self, state: TrialState, action: PlayerAction) -> None:
        state.feedback = None
        speaker = SPEAKER[state.role]
        if action.type == "PRESENT_CUSTOM_EXHIBIT":
            # A player-authored prop, never a new case fact: only the filename and the player's own
            # caption are stored. Nothing here reaches an LLM prompt or the packet - the player's own
            # argument is what has to do the work of connecting it to the case, exactly like a real
            # advocate narrating a physical exhibit.
            key = f"custom_exhibit:{action.filename}:{action.text}"
            already_presented = any(item.filename == action.filename and item.caption == action.text for item in state.custom_exhibits)
            delta = 0 if already_presented else self._score_once(state, key, "Evidence Handling", 1)
            if not already_presented:
                state.custom_exhibits.append(CustomExhibit(filename=action.filename, caption=action.text))
            state.events = [TrialEvent(type="CustomExhibitPresented", speaker_id=speaker, text=action.text, metadata={"filename": action.filename})]
            state.feedback = TrialEvent(type="Feedback", text="Your exhibit is now before the educational court; its evidentiary weight depends on how you connect it to the record in your own argument, not on anything the system has verified about the file itself." if delta else "This exhibit was already presented. Presenting it again adds no action points.", metadata={"score_delta": str(delta), "category": "Evidence Handling"})
            return
        item = next((e for e in state.evidence if e.id == action.evidence_id), None)
        if item is None: raise ValueError("evidence does not belong to this case")
        if action.type == "PRESENT_EVIDENCE":
            delta = 0 if item.presented else 1
            item.presented = True; self._add_score(state, "Evidence Handling", delta)
            state.events = [TrialEvent(type="EvidencePresented", speaker_id=speaker, text=f"Defence presents {item.title}.", metadata={"evidence_id": item.id})]
            state.feedback = TrialEvent(type="Feedback", text="The exhibit is now before the educational court." if delta else "This exhibit was already presented. Presenting it again adds no action points.", metadata={"score_delta": str(delta), "category": "Evidence Handling"})
        else:
            delta = 0 if item.inspected else 1
            item.inspected = True; self._add_score(state, "Evidence Handling", delta)
            state.events = [TrialEvent(type="EvidenceExamined", text=item.summary, metadata={"evidence_id": item.id, **item.metadata})]
            state.feedback = TrialEvent(type="Feedback", text="The exhibit details are limited to the fixed record." if delta else "Review the exhibit as often as needed. Its inspection point has already been awarded.", metadata={"score_delta": str(delta), "category": "Evidence Handling"})

    # ---- the end of a hearing ----------------------------------------------------------------------------------

    async def _submit_closing(self, state: TrialState, text: str) -> None:
        angles = await self._closing_angles(state, text)
        state.feedback = None
        delta = self._closing_credit(state)
        self._add_score(state, "Argumentation", delta)
        state.events.append(self._say(state.role, text, state.role))
        order = self._order(state)
        if order[-1] != state.role:  # the player spoke first, so the other side replies (s.265-G)
            other = OTHER[state.role]
            state.events.append(TrialEvent(type="JudgeSpeak", speaker_id="judge_01", text=self.statement["state_reply" if other == "prosecution" else "reply_invitation"], metadata={"beat": "summing_up"}))
            state.events.append(self._closing(state, other))
        mine, theirs = angles, {}
        if state.role == "prosecution":
            mine, theirs = self._ai_angles(state, "defence"), angles
        elif state.defence_evidence:
            theirs = {}
        decided = decide(state, self._accounts(state), self.law, mine, self.statement["in_judgment_led" if state.defence_evidence else "in_judgment"], theirs)
        limits = decided.thresholds
        view = self._judgment_view(decided)
        won = (decided.outcome == "acquitted") == (state.role == "defence")
        text = f"{view.headline}. " + (f"The defence raised {decided.doubt} point(s) of doubt; this level acquits at {limits['acquit']} when the closing argues it, "
                                       f"and passes the lighter sentence ({self.rules.sentence_names['life']}) rather than the graver ({self.rules.sentence_names['death']}) at {limits['life']}. " if state.role == "defence" else
                                       f"{'The charge is proved.' if won else 'The charge is not proved.'} {decided.doubt} point(s) of doubt were left; at {limits['acquit']} the accused walks free. ")
        text += self._objection_summary(state)
        if state.role == "defence":
            reviewed, presented = sum(item.inspected for item in state.evidence), sum(item.presented for item in state.evidence)
            text += f" Exhibits: {reviewed}/{len(state.evidence)} exhibits reviewed, {presented}/{len(state.evidence)} presented."
            if state.difficulty == "hard" and delta < 5:
                text += (" Full closing credit on Hard difficulty requires inspecting and presenting every exhibit and earning the "
                         f"{self.rules.first_credit_name}-question credit first - this is a procedural completeness check, not a judgment of your argument's wording.")
        self._finish(state, view, [TrialEvent(type="Feedback", text=text, metadata={"score_delta": str(delta), "category": "Argumentation"})])

    def _finish(self, state: TrialState, judgment: TrialJudgment, after: list[TrialEvent]) -> None:
        """The judgment read out, and the hearing over."""
        state.judgment, state.stage, state.current_turn = judgment, "complete", "court"
        beat = {"beat": "judgment"}
        if state.role != "judge":
            state.events.append(TrialEvent(type="JudgeSpeak", speaker_id="judge_01", text="I have heard both sides. The Court will now pronounce its judgment.", metadata=dict(beat)))
        state.events += [TrialEvent(type="JudgeSpeak", speaker_id="judge_01", text=paragraph, metadata=dict(beat)) for paragraph in judgment.paragraphs]
        state.events.append(TrialEvent(type="Verdict", speaker_id="judge_01", text=judgment.order,
                                       metadata={"outcome": judgment.outcome, "headline": judgment.headline, "doubt": str(judgment.doubt)}))
        state.events += after
        if after:
            state.feedback = after[-1].model_copy(deep=True)

    def _acquitted_early(self, state: TrialState, weighed) -> TrialJudgment:
        limits = self.rules.thresholds(state.difficulty, state.length, state.role)
        found = sorted((item for item in weighed.findings if item.effect == "defence" and item.source == "testimony"), key=lambda item: -abs(item.points))[:6]
        judgment = Judgment(outcome="acquitted", doubt=weighed.doubt, thresholds=limits, angles=[], findings=weighed.findings,
                            paragraphs=["The defence asks for acquittal before the trial has run its course. The power is there to be used where no conviction could follow.",
                                        "On the State's own evidence: " + " ".join(item.text for item in found)],
                            order=f"There is no probability of the accused being convicted of the offence. He is acquitted under {self.law.cite('CRPC-265K')}.",
                            authorities=["CRPC-265K"])
        return self._judgment_view(judgment)

    def _pronounce(self, state: TrialState, verdict: str, grounds: list[str], reasons: str) -> None:
        accounts = self._accounts(state)
        judgment = appeal.pronounce(state, accounts, self.law, verdict, grounds, reasons)
        state.appeal = appeal.review(state, accounts, self.law, judgment, grounds)
        delta = self._score_once(state, "judgment", "Argumentation", {"upheld": 5, "altered": 2}.get(state.appeal.outcome, 0))
        reviewed = [TrialEvent(type="AppealReview", speaker_id="narrator_01", text=paragraph, metadata={"beat": "appeal"}) for paragraph in state.appeal.paragraphs]
        mine = [entry for entry in state.objection_record if entry.by == "judge" and entry.correct is not None]
        text = f"{judgment.headline}. On appeal: {state.appeal.headline}. Your rulings: {sum(bool(entry.correct) for entry in mine)} of {len(mine)} followed the law."
        self._finish(state, judgment, reviewed + [TrialEvent(type="Feedback", text=text, metadata={"score_delta": str(delta), "category": "Argumentation"})])

    # ---- the player's own words, and the model's turns ------------------------------------------------------------

    def _authority(self, article_id: str) -> dict[str, str]:
        article = self.articles[article_id]
        return {"authority_id": article.id, "authority_title": article.title, "authority_heading": article.heading,
                "authority_text": article.text, "provision_id": article.provision_id}

    def _witness_events(self, state: TrialState, reply: WitnessReplyData, contradiction: ConsistencyCheckData | None, spoken: str | None = None) -> list[TrialEvent]:
        """The answer as the witness gives it: in Urdu (`spoken`) with the checked English kept beside it, or in English."""
        events = [TrialEvent(type="WitnessSpeak", speaker_id=state.witness_id, text=spoken or reply.answer, metadata={"record_refs": ",".join(reply.record_refs), "answerable": str(reply.answerable).lower(),
                                                                                                                 **({"english": reply.answer} if spoken else {})})]
        if contradiction is not None and contradiction.contradicts:
            state.witness_flagged = True
            state.witness_flag_reason = contradiction.explanation
            events.append(TrialEvent(type="WitnessFlagged", speaker_id="judge_01", text=INCONSISTENT))
        return events

    async def _heard(self, state: TrialState, sentences: list[str]) -> list[Heard]:
        """Each sentence as the record's language would put it (D-433): an English one as it is; one in Urdu or Roman Urdu as
        the court's model renders it, checked, with the lexicon's words beside it, or by those words alone when there is no
        sound rendering. Used to find what a line is about, never shown or kept as what counsel said."""
        if all(language_of(text) == "en" for text in sentences):
            return [Heard(text) for text in sentences]
        rendered = await render_english(self.llm, self.render_prompt, sentences, self.monitor, state.session_id) or [None] * len(sentences)
        rendered = [english if english and language_of(english) == "en" else None for english in rendered]
        self.monitor.record("trial.urdu.heard", session_id=state.session_id, sentences=len(sentences), rendered=sum(item is not None for item in rendered))
        return [Heard(text, english or "", gloss(text)) for text, english in zip(sentences, rendered)]

    async def _in_urdu(self, state: TrialState, reply: WitnessReplyData) -> str | None:
        """The witness's checked answer in Urdu, or None when the translation is unavailable or fails its checks: the English
        then stands, as the bench's does (D-406)."""
        woman = self.case.cast[state.witness_id]["voice"] == "female"
        if not reply.answerable:
            return UNSUPPORTED_URDU["f" if woman else "m"]
        who = "a woman; every first-person verb is feminine" if woman else "a man; every first-person verb is masculine"
        return await translate_reply(self.llm, self.translate_prompt, reply.answer, self.monitor, state.session_id,
                                     f"This is a witness speaking from the witness box in plain spoken Urdu; the speaker is {who}.")

    async def _free_question(self, state: TrialState, question: str) -> None:
        """A question in the player's own words, in English, Urdu or Roman Urdu. Opposing counsel hears it and may object; the
        witness answers from the account, in the language of the question."""
        heard = (await self._heard(state, [question]))[0]
        in_urdu = language_of(question) != "en"
        phase, court = state.examination_phase, state.role == "judge"
        found = self._account(state).find(heard.matched, [entry.fact_id for entry in state.testimony])
        evades = self._evades(state, [fact.id for fact in found])
        # Opposing counsel and the witness hear the question at the same moment, so both are asked at once (D-454). An answer to a
        # question the Court then disallows is never given: it is dropped here, and leaves no trace in the hearing.
        replying = None if evades else asyncio.create_task(self._witness_reply(state, question, phase, heard))
        try:
            objection, ruling, reserved = (None, None, False) if state.difficulty == "low" or court else await self._state_objection(state, question, heard)
            disallowed = ruling is not None and ruling.sustained
            answer = None if disallowed or replying is None else await replying
        finally:
            if replying is not None and not replying.done():
                replying.cancel()
            if replying is not None:
                await asyncio.gather(replying, return_exceptions=True)
        evades = evades and not disallowed
        if answer is not None and answer[0].answerable:
            state.witness_answer_log = [*state.witness_answer_log, answer[0].answer][-50:]
            state.renderings.update(answer[3])
        spoken = await self._in_urdu(state, answer[0]) if answer is not None and in_urdu and state.language == "en" else None   # otherwise the court's own language says it (D-435)
        self._close_last(state)
        state.feedback = None
        state.events.append(self._say(state.role, question, state.role))
        notes: list[str] = []
        metadata: dict[str, str] = {}
        if objection is not None:
            objector = OTHER[state.role]
            key = "state_objection:" + hashlib.sha256(question.casefold().encode("utf-8")).hexdigest()[:16]
            state.events.append(TrialEvent(type="Objection", speaker_id=SPEAKER[objector], text=objection.line, metadata={"ground": objection.ground}))
            article = GROUND_ARTICLE[objection.ground]
            if reserved:
                state.events.append(TrialEvent(type="JudgeRuling", speaker_id="judge_01", text=RESERVED_RULING, metadata={"outcome": "reserved", "ground": objection.ground}))
                notes.append(f"{SIDE_NAME[objector]} objected that your question was {GROUND_WORDS[objection.ground]}; the Court reserved it for final arguments.")
                self._score_once(state, key, "Questioning", 0)
                outcome = "reserved"
            else:
                state.events.append(TrialEvent(type="JudgeRuling", speaker_id="judge_01", text=ruling.ruling,
                                               metadata={"outcome": "sustained" if ruling.sustained else "overruled", "ground": objection.ground, "authority_id": ",".join(ruling.authority_ids)}))
                delta = self._score_once(state, key, "Questioning", -1 if ruling.sustained else 1)
                lead = (f"{SIDE_NAME[objector]}'s objection ({GROUND_WORDS[objection.ground]}) was sustained: the witness will not answer; rephrase or move on."
                        if ruling.sustained else f"You held your ground: {SIDE_NAME[objector]}'s objection ({GROUND_WORDS[objection.ground]}) was overruled.")
                notes.append(f"{lead} {render_markers(ruling.reason, self.articles)}")
                metadata["objection_score_delta"] = str(delta)
                outcome = "sustained" if ruling.sustained else "overruled"
                article = ruling.authority_ids[0] if not ruling.sustained else article
            state.objection_record.append(ObjectionEntry(question_id=key.split(":")[1], question=question, phase=phase, by=objector,
                                                         ground=objection.ground, outcome=outcome, authority_id=article))
            metadata.update(self._authority(article))
        delta = 0
        if evades:
            state.events.append(self._evasion(state, found[0].id))
            notes.append("She turned the question aside. Put it again: a witness must answer a relevant question.")
        elif answer is not None:
            reply, _references, contradiction, _said = answer
            before = {entry.fact_id for entry in state.testimony}
            if reply.answerable and any(ref in state.pressed and ref not in before for ref in reply.record_refs):
                state.events.append(self._say("judge", "The witness will answer the question."))
            state.events += self._witness_events(state, reply, contradiction, spoken)
            refs = [ref for ref in reply.record_refs if ref in self._account(state).facts] if reply.answerable else []
            self._put_on_record(state, refs, phase, state.role)
            delta = 0 if court else self._credit(state, refs)
            notes.append("The witness answered only from her own fixed account." if state.witness_id == "witness_01" else "The witness answered only from his own fixed account.")
            if refs and set(refs) <= before:
                state.events += self._patience(state, "You have asked that already, counsel. Move on.") if not court else []
            if delta == 0 and not court:
                notes.append("No new questioning credit was earned; each credited topic scores once.")
            metadata["record_refs"] = ",".join(reply.record_refs)
        total = delta + int(metadata.get("objection_score_delta", "0"))
        state.feedback = TrialEvent(type="Feedback", text=" ".join(notes), metadata={"score_delta": str(total), "category": "Questioning", **metadata})

    async def _state_objection(self, state: TrialState, question: str, heard: Heard | None = None) -> tuple[StateObjectionData | None, ObjectionRulingData | None, bool]:
        """State counsel decides, live, whether to object; if so the bench rules, live. A turn that fails its checks
        does not reach the player: a failed objection is not taken, a failed ruling reserves the objection for final
        arguments, as Pakistani trial courts record an objection and decide it with the case. A model that does not
        answer stops the hearing (no fallback while the models are down)."""
        cross, objector = state.examination_phase == "cross", OTHER[state.role]
        schema = StateObjectionData if cross else ChiefObjectionData
        words = speaking_parts(objector)
        system = (STATE_SCREEN_SYSTEM if cross else CHIEF_SCREEN_SYSTEM).format(temperament=STATE_TEMPERAMENT[state.difficulty], **words)
        english = heard.english if heard else ""
        payload = screen_payload(question, english=english) if cross else screen_payload(question, f"{'examination-in-chief' if state.examination_phase == 'chief' else 're-examination'} by the party that called the witness", english)
        try:
            result = await self.llm.generate(system, payload, schema)
            objection = check_state_objection(schema.model_validate(result.data), cross)
        except LLMUnavailable as exc:
            raise WitnessResponseUnavailable(COURT_UNAVAILABLE) from exc
        except (ValueError, TypeError) as exc:
            self.monitor.record("trial.state_objection.rejected", session_id=state.session_id, error=f"{type(exc).__name__}: {exc}")
            return None, None, False
        self.monitor.record("trial.state_objection.screened", session_id=state.session_id, objects=objection.objects, ground=objection.ground, model=result.model)
        if not objection.objects:
            return None, None, False
        payload = ruling_payload(f"{question} (in English: {english})" if english else question, objection, self.articles, cross)
        allowed = {item["id"] for item in payload["articles"]}
        try:
            result = await self.llm.generate((JUDGE_RULING_SYSTEM if cross else CHIEF_RULING_SYSTEM).format(temperament=JUDGE_TEMPERAMENT[state.difficulty], **words), payload, ObjectionRulingData)
            ruling = check_ruling(ObjectionRulingData.model_validate(result.data), objection.ground, self.articles, allowed)
        except LLMUnavailable as exc:
            raise WitnessResponseUnavailable(COURT_UNAVAILABLE) from exc
        except (ValueError, TypeError) as exc:
            self.monitor.record("trial.objection_ruling.rejected", session_id=state.session_id, ground=objection.ground, error=f"{type(exc).__name__}: {exc}")
            return objection, None, True
        self.monitor.record("trial.objection_ruling.completed", session_id=state.session_id, ground=objection.ground, sustained=ruling.sustained,
                            authority_ids=ruling.authority_ids, model=result.model)
        return objection, ruling, False

    async def _closing_angles(self, state: TrialState, text: str) -> dict[str, list[int]]:
        """Which of the fixed angles the closing argues, by sentence number (D-412). An entry naming an unknown angle or a
        sentence the closing does not have is dropped; a model that does not answer stops the hearing (no fallback)."""
        sentences = split_sentences(text)
        if not sentences:
            return {}
        sentences = [heard.matched for heard in await self._heard(state, sentences)]
        table = open_angles(state, self.rules.state_angles if state.role == "prosecution" else self.rules.angles)
        payload = {"sentences": [{"n": number, "text": sentence} for number, sentence in enumerate(sentences, start=1)],
                   "angles": [{"id": key, "label": rule["label"]} for key, rule in table.items()], "case_id": state.case_id,
                   "generation": {"temperature": 0, "num_predict": 300}}
        try:
            result = await self.llm.generate(CLOSING_ANGLES_SYSTEM.replace("{trial_kind}", self.rules.trial_kind), payload, ClosingAnglesData)
            data = ClosingAnglesData.model_validate(result.data)
        except LLMUnavailable as exc:
            raise WitnessResponseUnavailable(COURT_UNAVAILABLE) from exc
        except (ValueError, TypeError) as exc:
            self.monitor.record("trial.closing_angles.rejected", session_id=state.session_id, error=f"{type(exc).__name__}: {exc}")
            return {}
        angles: dict[str, list[int]] = {}
        for item in data.angles:
            numbers = sorted({number for number in item.sentences if 1 <= number <= len(sentences)})
            if item.angle in table and numbers:
                angles.setdefault(item.angle, [])
                angles[item.angle] = sorted(set(angles[item.angle]) | set(numbers))
        self.monitor.record("trial.closing_angles.read", session_id=state.session_id, angles=angles, model=result.model)
        return angles

    # ---- hints and the law asked for ------------------------------------------------------------------------------

    def hint_sheet(self, session_id: str) -> HintSheet:
        state = self.get(session_id)
        flaw = ""
        if state.pending_question is not None:
            flaw = self._plan(state).effective(self._plan(state).questions[state.pending_question.id], state.cross_topics)[0]
        return self.hints.sheet(state, self._drawn(state), flaw, self._may_move(state))

    async def strategy(self, session_id: str) -> HintSheet:
        """The model's reading of the position (D-429). It chooses among laws and points it is given; a step that names a law in
        its own words is dropped. While the model is down the caller is told so (D-364); the hints by rule still stand."""
        state = self.get(session_id)
        sheet = self.hint_sheet(session_id)
        weighed = weigh(state, self._accounts(state))
        texts = lambda effect: [item.text for item in weighed.findings if item.effect == effect]
        mine, theirs = ("prosecution", "defence") if state.role == "prosecution" else ("defence", "prosecution")
        payload = self.hints.strategy_payload(state, sheet, texts(mine), texts(theirs))
        who = {"defence": "defence counsel", "prosecution": "State counsel", "judge": "the trial Judge, who must decide fairly between the two sides,"}[state.role]
        try:
            result = await self.llm.generate(STRATEGY_SYSTEM.format(who=who), payload, StrategyData)
            steps = self.hints.check_strategy(StrategyData.model_validate(result.data), {item["id"] for item in payload["laws"]})
        except LLMUnavailable as exc:
            raise WitnessResponseUnavailable("The adviser is unavailable: the model did not respond. The hints are still open to you.") from exc
        except (ValueError, TypeError) as exc:
            self.monitor.record("trial.strategy.rejected", session_id=session_id, error=f"{type(exc).__name__}: {exc}")
            steps = []
        self.monitor.record("trial.strategy.read", session_id=session_id, steps=len(steps))
        return HintSheet(hints=steps or sheet.hints, by_model=bool(steps))

    async def law_card(self, ref: str) -> LawCard:
        """The words of a law named in court. One of the courtroom's own comes from its files; any other is read from the
        corpus; one the corpus does not hold is not quoted (INV-1)."""
        if self.cards.has(ref):
            return self.cards.card(ref)
        match = re.fullmatch(rf"({'|'.join(LAW_TITLES)})-(\d{{1,3}})([A-Z]{{0,2}})", ref)
        if match is None or self.library is None:
            raise KeyError(ref)
        title = LAW_TITLES[match.group(1)].format(match.group(2) + match.group(3))
        passages = await quote_statute(self.library, title)
        if not passages:
            raise KeyError(ref)
        found = passages[0]
        kind = "Article" if match.group(1) in {"QSO", "CONST"} else "section"
        return LawCard(id=ref, title=f"{found['law']}, {kind} {found['section']}", detail=found["heading"], text=as_shown(found["text"])[:6000], record_id=ref)

    def fixed_lines(self) -> list[tuple[str, str]]:
        """Every line the case file fixes, with the part that speaks it, in the order a hearing reaches them (D-415): the
        voice service makes their audio before a hearing asks, and keeps only these. A line the player writes, or a model
        writes, is never among them (docs/11). Since D-429 that includes every planned answer, word for word."""
        return [(line.part, line.text) for line in self.directed_lines()]

    def _seldom(self) -> list[tuple[str, str, str]]:
        """What the court says only when somebody does the unusual: strikes an answer out, objects late or too often, gives a
        witness up, asks for an acquittal before the end. A test holds this list to every line trial_flow.py can say."""
        judge, prosecutor, defence = "judge_01", "prosecutor_01", "defence_01"
        lines = [(judge, "That answer will not be read in evidence.", "order"), (judge, "Sustained. The answer will not be read in evidence.", "sustained"),
                 (judge, "The question has been answered, counsel. That objection should have been taken before.", "overruled"),
                 (judge, "Overruled. The answer stands.", "overruled"), (judge, "Overruled. The witness may answer.", "overruled"),
                 (judge, "Counsel, I will not have objections taken for the sake of taking them.", "order"),
                 (judge, "I do not allow that question. Move on, counsel.", "order"), (judge, "Sustained. Move on, counsel.", "sustained"),
                 (judge, "You have asked that already, counsel. Move on.", "order"), (judge, "And counsel will let the trial run its course.", "order"),
                 (defence, "My Lord, on this evidence there is no probability of a conviction. I move for acquittal at this stage.", "closing"),
                 (prosecutor, "The trial is not complete, my Lord. The Court should hear the whole of the evidence.", "repair"),
                 (judge, "At this stage I cannot say that there is no probability of a conviction. The request is declined, and the trial will go on.", "judgment"),
                 (judge, "The defence asks for acquittal before the trial has run its course. The power is there to be used where no conviction could follow.", "judgment"),
                 (judge, "On the State's own evidence:", "judgment"),
                 (judge, f"There is no probability of the accused being convicted of the offence. He is acquitted under {self.law.cite('CRPC-265K')}.", "pronounce"),
                 (prosecutor, "As my Lord pleases. Next question.", "withdraw"), (defence, "As my Lord pleases. Next question.", "withdraw"),
                 ("witness_01", UNSUPPORTED_WITNESS_ANSWER, "plain")]
        lines += [(judge, f"Overruled. The {what} is not {words}.{after}", "overruled") for words in GROUND_WORDS.values()
                  for what, after in (("answer", ""), ("question", " The witness may answer."))]
        for side in (prosecutor, defence):
            lines += [(side, f"Objection, my Lord. {said} {words}.", "objection") for words in GROUND_WORDS.values()
                      for said in ("The question is", "That answer should not be on the record: it is")]
            lines += [(side, f"Objection, my Lord. The question was {GROUND_WORDS[ground]}.", "objection") for ground in FORM_GROUNDS]
        for item in self.case.cast.values():
            if item["side"] == "prosecution" and item["called_as"] != "PW-1":
                lines += [(prosecutor, f"My Lord, the State gives up {item['called_as']} {item['name']} as unnecessary.", "withdraw"),
                          (judge, f"{item['called_as']} is given up. The State will bear the consequence, if any.", "order")]
        return lines

    def directed_lines(self) -> list[Line]:
        """The fixed lines with the moment each is said at, from which its delivery follows (D-434)."""
        story, line = self.story, self.statement
        judge, accused, prosecutor, defence, narrator = "judge_01", "accused_01", "prosecutor_01", "defence_01", "narrator_01"
        lines = [(narrator, beat.text, "tale") for beat in story.beats] + [("clerk_01", story.clerk, "opening")]
        lines += [(judge, story.opening, "opening"), (judge, story.resumed, "opening"), (judge, story.charge, "charge"),
                  (accused, story.plea, "plea"), (judge, story.plea_recorded, "record")]
        for role in ("prosecution", "judge"):
            lines += [(narrator, self.stories[role].beats[-1].text, "tale"), (judge, self.stories[role].plea_recorded, "record")]
        for key, plan in self.case.plans.items():
            item = self.case.cast[key]
            side = SPEAKER[item["side"]]
            lines += [(side, plan.lines["call"], "call"), (judge, f"Call {item['name']} to the witness stand.", "call"),
                      (narrator, plan.lines["sworn"], "stage"), (judge, plan.lines["cross_invitation"], "sum_up"), (judge, plan.lines["re_invitation"], "sum_up")]
            for question in plan.questions.values():
                asker = SPEAKER[question.asked_by]
                lines += [(asker, question.text, of_question(question)), (judge, question.sustained, "sustained"),
                          (judge, question.overruled, "overruled"), (asker, question.withdraw, "withdraw")]
                if question.rephrase:
                    lines += [(asker, question.rephrase, "rephrase"), (asker, f"I will rephrase, my Lord. {question.rephrase}", "rephrase")]
            lines += [(key, fact.text, of_answer(key, fact)) for fact in plan.account.facts.values()]
        lines += [(prosecutor, "Briefly, my Lord.", "call"), (judge, RESERVED_RULING, "reserved"), (judge, "The witness will answer the question.", "order")]
        lines += [(side, text, "objection") for text in OBJECTION_LINES.values() for side in (prosecutor, defence)]
        lines += [(prosecutor, line["evidence_closed"], "call"), (judge, line["step_down"], "call"), (judge, line["intro"], "opening")]
        for question, answer in line["questions"]:
            lines += [(judge, question, "bench_question"), (accused, answer, "denial")]
        lines += [(judge, line["oath_question"], "bench_question"), (accused, line["oath_answer"], "denial"), (judge, line["defence_question"], "bench_question"),
                  (accused, line["defence_answer"], "plain"), (accused, line["defence_answer_yes"], "plain"), (judge, line["summing_up"], "sum_up"),
                  (judge, line["summing_up_led"], "sum_up"), (prosecutor, self.state_closing, "closing"), (judge, line["reply_invitation"], "sum_up"),
                  (judge, line["state_reply"], "sum_up"), (judge, line["defence_first"], "sum_up"), (judge, line["state_first"], "sum_up"),
                  (judge, "I have heard both sides. The Court will now pronounce its judgment.", "charge")]
        lines += [(SPEAKER[side], text, "closing") for side, texts in self.argument.items() for text in texts]
        lines += self._seldom()
        found: dict[tuple[str, str], Line] = {}   # a line said twice is one recording, at the first moment it is said
        for part, text, moment in lines:
            if text and text.strip():
                found.setdefault((part, text.strip()), Line(part, text.strip(), moment, self.rules.manner.get(part, "")))
        return list(found.values())

    def _render(self, text: str) -> str:
        """Each {ID} rendered from its record; an ID the records do not hold is refused (INV-1)."""
        return self.law.render(text)

    def _load_story(self, path: Path, role: str = "defence") -> TrialStory:
        """The case's prologue, the opening of court, the charge and the plea, and the trial's case file."""
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        changed = (data.get("roles") or {}).get(role)
        if changed:  # the same case told to the State or the Judge (D-429): the last card, the opening's hand-over, the task
            data["beats"] = data["beats"][:-1] + [changed["beat"]]
            data["plea_recorded"] = changed["plea_recorded"]
            data["briefing"] = {**data["briefing"], "task": changed["task"]}
        brief = data.get("briefing")
        if brief:
            brief = {key: [self._render(item) for item in value] if isinstance(value, list) else self._render(value)
                     for key, value in brief.items()}
        data["beats"] = [{"kicker": beat["kicker"], "text": self._render(beat["text"])} for beat in data["beats"]]
        return TrialStory(**{key: data[key] for key in ("court", "title", "caption", "clerk")}, beats=data["beats"],
                          **{key: self._render(data.get(key, "")) for key in ("opening", "charge", "plea", "plea_recorded", "resumed")},
                          briefing=brief)

    def _load_statement(self, path: Path) -> dict:
        """The accused's examination under CrPC s.342 and the order of arguments (D-414), every line rendered."""
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        rendered = {key: self._render(value) for key, value in data.items() if isinstance(value, str)}
        rendered["question_ids"] = [item["id"] for item in data["questions"]]
        rendered["questions"] = [(self._render(item["question"]), self._render(item["answer"])) for item in data["questions"]]
        return rendered

    def _judgment_view(self, judgment) -> TrialJudgment:
        return TrialJudgment(outcome=judgment.outcome, headline=self.rules.judgment["headlines"][judgment.outcome], order=judgment.order, paragraphs=judgment.paragraphs,
                             findings=[JudgmentFinding(text=item.text, effect=item.effect, points=item.points, source=item.source, witness=item.witness) for item in judgment.findings],
                             angles=judgment.angles, angle_labels=[(self.rules.angles | self.rules.state_angles)[angle]["label"] for angle in judgment.angles],
                             doubt=judgment.doubt, acquit_at=judgment.thresholds["acquit"], life_at=judgment.thresholds["life"],
                             lighter=self.rules.sentence_label("life"), graver=self.rules.sentence_label("death"),
                             authorities=[JudgmentAuthority(**self.law.describe(authority)) for authority in judgment.authorities])

    def _objection_summary(self, state: TrialState) -> str:
        record, other = state.objection_record, OTHER.get(state.role, "prosecution")
        mine = [entry for entry in record if entry.by == state.role]
        theirs = [entry for entry in record if entry.by == other]
        count = lambda entries, outcome: sum(entry.outcome == outcome for entry in entries)
        parts = [f"Your objections: {count(mine, 'sustained')} sustained, {count(mine, 'wrong_ground')} on the wrong ground, "
                 f"{count(mine, 'overruled')} overruled; {count(mine, 'missed')} objection(s) that lay were not taken."]
        if count(mine, "struck") or count(mine, "too_late"):
            parts.append(f"{count(mine, 'struck')} answer(s) struck out after they were given; {count(mine, 'too_late')} objection(s) taken too late.")
        if theirs:
            parts.append(f"{SIDE_NAME[other]} objected {len(theirs)} time(s): {count(theirs, 'sustained')} sustained against you, "
                         f"{count(theirs, 'overruled')} overruled, {count(theirs, 'reserved')} reserved for final arguments.")
        return " ".join(parts)

    async def _witness_reply(self, state: TrialState, question: str, phase: str = "cross", heard: Heard | None = None) -> tuple[WitnessReplyData, set[str], ConsistencyCheckData | None, dict[str, str]]:
        """The witness answers a question in the player's own words from her own account (D-412): she is handed the whole of it, the
        facts the question most plainly asks about first, and answers from whichever facts answer it. The model phrases; the
        facts are fixed, and every one she uses is named in record_refs. A question from the file needs no model (D-429). The hearing
        itself is not touched here: the caller keeps the answer, or drops it when the question is disallowed (D-454)."""
        account, member = self._account(state), self._member(state)
        said = [entry.fact_id for entry in state.testimony if entry.witness_id == state.witness_id]
        chosen = account.find(heard.matched if heard else question, said)
        offered = chosen + [fact for fact in account.facts.values() if not fact.planned and fact not in chosen]
        told = self.rules.persona.get(member.id, {})
        system = WITNESS_SYSTEM.format(
            name=member.name, called_as=member.called_as, city=self.rules.city, manner=told.get("manner", "such a person does"),
            standing=told.get("as") or f"{member.who}, called by {SIDE_NAME[member.side].casefold().replace('state', 'State')},")
        if heard and heard.words:
            system += " The question was put in Urdu; write the answer in plain English, and it will be put into Urdu afterwards."
        passages = [RecordChunk(state.case_id, fact.id, "the witness's own account", fact.text) for fact in offered]
        references = {passage.reference_id for passage in passages} | {"case.scope"}
        payload = {"case_id": state.case_id, "question": question, **({"question_in_english": heard.english} if heard and heard.english else {}), "drawn": False,
                   "witness_account": [{"id": fact.id, "text": fact.text} for fact in offered],
                   "best_match": [fact.id for fact in chosen], "already_said": said[-8:],
                   "generation": {"temperature": 0, "num_predict": 220}}
        self.monitor.record("trial.witness.retrieval.completed", session_id=state.session_id, case_id=state.case_id, question=question,
                            drawn=False, best_match=payload["best_match"], offered=len(offered))
        limit = 3
        async def generate_checked(instruction: str):
            result = await self.llm.generate(instruction, payload, WitnessReplyData)
            reply = WitnessReplyData.model_validate(result.data)
            self._validate_witness_reply(reply, references, True, limit)
            cited = [passage for passage in passages if passage.reference_id in reply.record_refs]
            ungrounded = self._ungrounded_terms(reply, cited, f"{question} {heard.matched}" if heard else question)
            if len(ungrounded) >= 4 and reply.answerable:
                support = await self._check_record_support(state, reply.answer, cited)
                if not support.supported:
                    raise PacketError("witness answer contains details not in her account: " + support.explanation)
            return result, reply, ungrounded

        try:
            result, reply, ungrounded = await generate_checked(system)
        except PacketError as exc:
            # A validator rejection is often a small-model citation/format slip, not an unusable
            # answer. Re-prompt once with the specific violation named; only a repeat failure (of
            # any kind) surfaces as a 503. Bounded to one retry, provider-agnostic.
            self.monitor.record("trial.witness.generation.retrying", session_id=state.session_id, case_id=state.case_id, violation=str(exc))
            retry_system = system + f" Your previous answer was rejected for this reason: {exc}. Correct only that specific problem and answer again."
            try:
                result, reply, ungrounded = await generate_checked(retry_system)
            except (LLMUnavailable, PacketError, ValueError, TypeError) as retry_exc:
                self.monitor.record("trial.witness.generation.failed", session_id=state.session_id, case_id=state.case_id, error=f"{type(retry_exc).__name__}: {retry_exc}", retried=True)
                raise WitnessResponseUnavailable("Witness response is unavailable. Your question is still saved in the draft; please retry.") from retry_exc
        except (LLMUnavailable, ValueError, TypeError) as exc:
            self.monitor.record("trial.witness.generation.failed", session_id=state.session_id, case_id=state.case_id, error=f"{type(exc).__name__}: {exc}", retried=False)
            raise WitnessResponseUnavailable("Witness response is unavailable. Your question is still saved in the draft; please retry.") from exc
        if not reply.answerable:
            # She does not know: the backend owns the wording, so a model's phrasing of "I don't know" never varies.
            reply = reply.model_copy(update={"answer": UNSUPPORTED_WITNESS_ANSWER, "record_refs": ["case.scope"]})
        else:
            reply = reply.model_copy(update={"answer": addressed(reply.answer, state.role)})
        self.monitor.record("trial.witness.generation.validated", session_id=state.session_id, case_id=state.case_id, model=result.model, model_digest=result.digest, answerable=reply.answerable, record_refs=reply.record_refs, answer_characters=len(reply.answer), ungrounded_term_count=len(ungrounded), ungrounded_terms=ungrounded)
        contradiction: ConsistencyCheckData | None = None
        said: dict[str, str] = {}
        if reply.answerable:
            # the check and the answer in the court's language read the same finished answer: made together (D-454)
            cited = [passage for passage in passages if passage.reference_id in reply.record_refs]
            contradiction, said = await asyncio.gather(
                self._check_consistency(state, reply.answer, cited) if state.witness_answer_log else _nothing(None),
                say_in_court(self.llm, self.court_prompt, [(state.witness_id, reply.answer)], state.language, self.tongue, self.monitor, state.session_id)
                if state.language != "en" and self.tongue.marked(reply.answer, state.language) is None else _nothing({}))
            state.say_tried.add(reply.answer)
        return reply, references, contradiction, said

    async def _check_record_support(self, state: TrialState, answer: str, passages: list) -> RecordSupportCheckData:
        """Ask the configured provider to compare a high-novelty answer against only its retrieved passages.

        This is intentionally bounded to answers that the existing novelty signal marks as high-risk.
        A negative result is a validation failure and is retried once by `_witness_reply`; it is not a
        substitute for packet review or a general legal correctness decision.
        """
        system = ("You are a strict factual-grounding checker for a fictional educational courtroom. "
                  "Decide whether every factual detail in ANSWER is supported by RETRIEVED_PASSAGES alone. "
                  "Do not use general knowledge or infer missing police procedure, people, places, dates, or events. "
                  "Set supported false if any factual detail lacks support, and name the first unsupported detail briefly.")
        payload = {
            "answer": answer,
            "retrieved_passages": [{"reference_id": passage.reference_id, "text": passage.text} for passage in passages],
            "generation": {"temperature": 0, "num_predict": 120},
        }
        result = await self.llm.generate(system, payload, RecordSupportCheckData)
        check = RecordSupportCheckData.model_validate(result.data)
        self.monitor.record("trial.witness.record_support.completed", session_id=state.session_id, supported=check.supported, explanation=check.explanation, model=result.model, model_digest=result.digest)
        return check

    async def _check_consistency(self, state: TrialState, new_answer: str, passages: list) -> ConsistencyCheckData | None:
        """One extra same-provider LLM call comparing a new witness answer against everything she has
        already said plus the retrieved record. A heuristic single-model judgment, not a proof - it can
        be wrong in both directions. Never blocks the answer or changes scoring; failure here is
        swallowed so a flaky check never turns into a 503 for an otherwise-good witness reply. This is
        the two-stage design service/WITNESS_GROUNDING_FOLLOWUPS.md proposed and never shipped, not a
        new mechanism: the lexical ungrounded-term signal already recorded above is the first stage,
        this confirmatory check is the second, run every turn rather than only above a threshold since
        there is no calibrated K yet - narrowing to "only when ungrounded_term_count is high" is the
        natural next tightening once real flag/no-flag data exists to calibrate against.
        """
        payload = {
            "new_answer": new_answer,
            "prior_answers": state.witness_answer_log,
            "retrieved_passages": [{"reference_id": passage.reference_id, "text": passage.text} for passage in passages],
            "generation": {"temperature": 0, "num_predict": 120},
        }
        try:
            result = await self.llm.generate(CONSISTENCY_SYSTEM, payload, ConsistencyCheckData)
            check = ConsistencyCheckData.model_validate(result.data)
        except (LLMUnavailable, ValueError, TypeError) as exc:
            self.monitor.record("trial.witness.consistency_check.failed", session_id=state.session_id, error=f"{type(exc).__name__}: {exc}")
            return None
        self.monitor.record("trial.witness.consistency_check.completed", session_id=state.session_id, contradicts=check.contradicts, explanation=check.explanation)
        return check

    @staticmethod
    def _sentence_count(text: str) -> int:
        # ponytail: count a sentence-final terminator (one that ends the string, or precedes whitespace
        # then a capital/quote/digit), not every '.', so a faithful answer citing record clock times
        # like "7:58 p.m." is not mis-flagged as verbose. Over-counts before a capitalised abbreviation
        # ("Dr. Khan"); swap for a real sentence segmenter if witness answers ever get longer.
        return len(re.findall(r"[.!?]+(?=\s+[\"'(\[]?[A-Z0-9]|\s*$)", text))

    @staticmethod
    def _ungrounded_terms(reply: WitnessReplyData, passages: list, question: str) -> list[str]:
        """Significant answer words found in neither the retrieved passages nor the question.

        A 4-char prefix match absorbs inflection ("light" vs "lighting") so honest paraphrase is
        not flagged. Recorded on every reply as a review signal. It is NOT a validation gate: live
        calibration (gemini-3.6-flash, qwen3:4b) showed faithful paraphrase and subtle provenance
        fabrication overlap on this count, so no threshold separates them — a reliable check needs
        sentence-level entailment. See service/WITNESS_GROUNDING_FOLLOWUPS.md.
        """
        if not reply.answerable:
            return []
        allowed = CaseRag._terms(question).union(*(CaseRag._terms(p.text) for p in passages)) if passages else CaseRag._terms(question)
        allowed_prefixes = {term[:4] for term in allowed}
        return sorted(t for t in CaseRag._terms(reply.answer)
                      if t.isalpha() and len(t) >= 4 and t not in allowed and t[:4] not in allowed_prefixes)

    @staticmethod
    def _validate_witness_reply(reply: WitnessReplyData, references: set[str], relevant: bool, max_sentences: int = 3) -> None:
        if not set(reply.record_refs).issubset(references): raise PacketError("witness cited a record reference that was not retrieved")
        if TrialStore._sentence_count(reply.answer) > max_sentences: raise PacketError("witness answer is not concise")
        if re.search(r"\b(guilty|convict(?:ion|ed)?|acquit|liable|legal conclusion)\b", reply.answer, re.I): raise PacketError("witness answer contains a legal conclusion")
        if not relevant and reply.answerable: raise PacketError("unsupported question was answered instead of declined")

    @staticmethod
    def _performance() -> list[PerformanceMetric]: return [PerformanceMetric(category=category, score=0) for category in ("Questioning", "Evidence Handling", "Procedure", "Argumentation")]
    def _evidence(self) -> list[EvidenceItem]:
        return [EvidenceItem(**item) for item in self.rules.exhibits]

    def _save(self, state: TrialState) -> None:
        kept = self.path / f"{state.session_id}.json"; temporary = kept.with_suffix(".tmp")
        temporary.write_text(state.model_dump_json(), encoding="utf-8")
        temporary.replace(kept)

    def _prune(self, owner: str) -> None:
        """One player's hearings never push out another's, until there is no room for anyone's."""
        mine = [key for key, state in self.sessions.items() if state.owner == owner]
        for key in mine[:-MAX_STORED_SESSIONS] + list(self.sessions)[:max(0, len(self.sessions) - MAX_ALL_SESSIONS)]:
            self._forget(key)

    def _forget(self, session_id: str) -> None:
        self.sessions.pop(session_id, None); self._locks.pop(session_id, None)
        (self.path / f"{session_id}.json").unlink(missing_ok=True)

    def _stored(self) -> dict[str, dict]:
        """Every saved hearing as it lies on disk, oldest first, after the ones not touched for KEEP_DAYS are erased."""
        found, oldest = [], time.time() - KEEP_DAYS * 86400
        for path in self.path.glob("*.json"):
            touched = path.stat().st_mtime
            if touched < oldest:
                path.unlink(missing_ok=True); continue
            try:
                found.append((touched, path.stem, json.loads(path.read_text(encoding="utf-8"))))
            except ValueError:
                continue
        return {key: value for _touched, key, value in sorted(found, key=lambda item: item[:2])}

    def _load(self) -> dict[str, TrialState]:
        try:
            earlier = json.loads(self._earlier.read_text(encoding="utf-8")) if self._earlier.is_file() else {}
            data = {**(earlier if isinstance(earlier, dict) else {}), **self._stored()}
            sessions: dict[str, TrialState] = {}
            for key, value in data.items():
                try:
                    if "performance" not in value:
                        value["performance"] = [item.model_dump() for item in self._performance()]
                    if value.get("stage") == "examination" and not value.get("examination_phase"):
                        value["examination_phase"] = "cross"  # a session saved before D-409 was already in cross-examination
                    if not value.get("cast"):  # saved before D-429: one witness, and the defence was the player's
                        value["cast"] = [member.model_dump() for member in self.case.members("short")]
                        value["cast"][0]["state"] = {"waiting": "waiting", "under_examination": "in_box"}.get(value.get("witness_state"), "done")
                    if "history" not in value:
                        value["history"] = value.get("events", [])
                        value["history_truncated"] = bool(value["history"])
                    sessions[key] = TrialState.model_validate(value)
                    self._refresh(sessions[key])  # what can be done now is worked out, never read back from an older engine
                except (ValueError, TypeError, AttributeError):
                    continue
            if self._earlier.is_file():
                for state in sessions.values(): self._save(state)
                self._earlier.replace(self._earlier.with_suffix(".json.taken-apart"))
            return sessions
        except (OSError, ValueError, TypeError):
            return {}

    def _score_once(self, state: TrialState, key: str, category: str, delta: int) -> int:
        # ponytail: one credited topic and five objection subtypes in this fixed exercise.
        # Expand keys alongside authored scoring opportunities when adding cases.
        if key in state.scored_actions:
            return 0
        state.scored_actions.append(key)
        self._add_score(state, category, delta)
        return delta

    @staticmethod
    def _add_score(state: TrialState, category: str, delta: int) -> None:
        state.score += delta
        metric = next(item for item in state.performance if item.category == category)
        metric.score += delta

    def _closing_credit(self, state: TrialState) -> int:
        # Deliberately a procedural-completeness check, not content grading: whether every exhibit was
        # reviewed/presented and the identification weakness was actually raised, not how well the
        # closing text is phrased. Content-based grading of free text has repeatedly proven unreliable
        # for this project (see service/WITNESS_GROUNDING_FOLLOWUPS.md Concern 1) - this avoids that
        # class of problem entirely while still rewarding a genuinely thorough defence on Hard.
        if state.difficulty != "hard":
            return 5
        all_inspected = all(item.inspected for item in state.evidence)
        all_presented = all(item.presented for item in state.evidence)
        credited = f"question:{self.rules.first_credit}" in state.scored_actions
        return 5 if all_inspected and all_presented and credited else 2


def court_language(x_court_language: str = Header(default="en")) -> str:
    """The language the player's court speaks (D-435). The app always names one, bilingual unless the player changed it; a
    request that names none is answered in the English of the record."""
    return x_court_language if x_court_language in LANGUAGES else "en"


class TrialStores:
    """Every case a trial is written for (D-466), one store each. A hearing is found by its id, whatever case it is."""
    def __init__(self, stores: dict[str, TrialStore]) -> None:
        self.by_case = stores
        self.first = next(iter(stores.values()))
        self.opened = lambda case_id, language: None   # told when a player opens a case, so its voices can be made ahead (D-475)

    def of_case(self, case_id: str) -> TrialStore:
        if case_id not in self.by_case:
            raise HTTPException(404, "No trial is written for that case")
        return self.by_case[case_id]

    def at(self, session_id: str) -> TrialStore:
        """The store that holds this hearing; the first, which will say it is not found, when none does."""
        return next((store for store in self.by_case.values() if session_id in store.sessions), self.first)   # the store itself says whether this player may have it

    def recent(self) -> list[tuple[TrialStore, TrialState]]:
        """Completed hearings of every case, the latest of each first."""
        return [(store, state) for store in self.by_case.values() for state in reversed(store.sessions.values()) if state.stage == "complete" and state.owner == owners.caller()]


def create_trial_router(stores: TrialStores, monitor: ExecutionMonitor) -> APIRouter:
    router = APIRouter(prefix="/sessions", tags=["trial"])
    case_query = Query(default=DEFAULT_CASE, pattern=r"^[a-z0-9_]{3,40}$", alias="case")

    def in_court(store: TrialStore, sheet: HintSheet, language: str) -> HintSheet:
        """The advice stays in the language of the screen; the question it offers is one the player will ask in court."""
        sheet = sheet.model_copy(deep=True)
        for hint in sheet.hints:
            if hint.question is not None:
                hint.question.text = store.tongue.shown(hint.question.text, language)
        return sheet

    @router.get("/history")
    async def practice_history() -> dict[str, str]:
        # Local single-player service: expose summaries, never other transcripts or invented XP.
        completed = stores.recent()
        named = "" if len({store.rules.case_id for store, _state in completed}) < 2 else "{}: "   # the case is named once there is more than one
        lines = [f"{index + 1}. {named.format(store.rules.title)}{state.difficulty.title()} difficulty{'' if (state.role, state.length) == ('defence', 'short') else f', {state.role}, {state.length}'} — {state.score} procedure points" for index, (store, state) in enumerate(completed)]
        return {"summary": "Recent completed practice on this device (within the last 12 saved sessions). Points measure completed actions, not legal ability.\n\n" + ("\n".join(lines) or "No completed practice yet.")}
    @router.get("/cases")
    async def cases() -> dict[str, object]:
        """The trials there are to choose from, as each case file describes itself (D-466)."""
        return {"cases": [{"id": case_id, "title": store.rules.title, "about": store.rules.about, "caption": store.story.caption, "court": store.story.court,
                           "accused": store.rules.accused, "charge": store.rules.charged_under, "guide": store.rules.guide,
                           "lengths": [{"id": key, "line": item["card"]} for key, item in store.case.lengths.items()],
                           "looks": [{"id": key, "look": member["look"]} for key, member in store.case.cast.items() if member.get("look")]}
                          for case_id, store in stores.by_case.items()]}
    @router.get("/story", response_model=TrialStory)
    async def story(role: Role = "defence", case_id: str = case_query, language: str = Depends(court_language)) -> TrialStory:
        # The prologue plays before a hearing is created (D-412); only its last card and the task turn on the role (D-429).
        store = stores.of_case(case_id)
        stores.opened(case_id, language)
        return story_in(store.stories[role], store.tongue, language)
    @router.get("/options")
    async def options(case_id: str = case_query) -> dict[str, object]:
        """What a new hearing can be: the three roles and the three lengths, as the case file describes them (D-429)."""
        store = stores.of_case(case_id)
        return {"roles": [{"id": role, "task": story.briefing.task if story.briefing else ""} for role, story in store.stories.items()],
                "lengths": [{"id": key, "about": item["about"], "witnesses": [store.case.cast[name]["name"] for name in item["witnesses"]]}
                            for key, item in store.case.lengths.items()]}
    @router.get("/law", response_model=LawCard)
    async def law(ref: str = Query(min_length=4, max_length=16, pattern=r"^[A-Z]+-[0-9A-Z-]+$")) -> LawCard:
        try:
            return await next((store for store in stores.by_case.values() if store.cards.has(ref)), stores.first).law_card(ref)
        except KeyError as exc:
            raise HTTPException(404, "That law is not in the corpus, so its words are not shown") from exc
        except LawLibraryUnavailable as exc:
            raise HTTPException(503, "The law library is unavailable") from exc
    @router.post("", response_model=TrialState, status_code=201)
    async def create_session(request: CreateSessionRequest | None = Body(default=None), language: str = Depends(court_language)) -> TrialState:
        difficulty = request.difficulty if request else "medium"
        role, length = (request.role, request.length) if request else ("defence", "short")
        store = stores.of_case(request.case_id if request else DEFAULT_CASE)
        monitor.record("trial.session.create.started", case_id=store.rules.case_id, difficulty=difficulty, role=role, length=length)
        state = store.create(difficulty, role, length)
        stores.opened(store.rules.case_id, language)
        monitor.record("trial.session.created", session_id=state.session_id, stage=state.stage, difficulty=state.difficulty, score=state.score, actions=[item.type for item in state.available_actions], persisted_path=str(store.path))
        return present(state, store.tongue, language)
    @router.get("/{session_id}", response_model=TrialState)
    async def get_session(session_id: str, language: str = Depends(court_language)) -> TrialState:
        store = stores.at(session_id)
        try:
            state = store.get(session_id)
        except KeyError as exc:
            monitor.record("trial.session.read.rejected", session_id=session_id, reason="session_not_found")
            raise HTTPException(404, "Trial session not found") from exc
        monitor.record("trial.session.read", session_id=session_id, stage=state.stage, score=state.score, available_actions=[item.type for item in state.available_actions])
        return present(state, store.tongue, language)
    @router.get("/{session_id}/hints", response_model=HintSheet)
    async def hints(session_id: str, language: str = Depends(court_language)) -> HintSheet:
        store = stores.at(session_id)
        try:
            return in_court(store, store.hint_sheet(session_id), language)
        except KeyError as exc:
            raise HTTPException(404, "Trial session not found") from exc
    @router.post("/{session_id}/strategy", response_model=HintSheet)
    async def strategy(session_id: str, language: str = Depends(court_language)) -> HintSheet:
        store = stores.at(session_id)
        try:
            return in_court(store, await store.strategy(session_id), language)
        except KeyError as exc:
            raise HTTPException(404, "Trial session not found") from exc
        except WitnessResponseUnavailable as exc:
            raise HTTPException(503, str(exc)) from exc
    @router.post("/{session_id}/actions", response_model=TrialState)
    async def submit_action(session_id: str, action: PlayerAction, language: str = Depends(court_language)) -> TrialState:
        store = stores.at(session_id)
        monitor.record("trial.action.received", session_id=session_id, action=action.type, subtype=action.subtype, evidence_id=action.evidence_id, text_length=len(action.text or ""))
        try:
            before = store.get(session_id)
            stage_before, score_before = before.stage, before.score
            monitor.record("trial.action.validated", session_id=session_id, action=action.type, stage=stage_before, available_actions=[item.type for item in before.available_actions])
            state = await store.act(session_id, action, language)
        except KeyError as exc:
            monitor.record("trial.action.rejected", session_id=session_id, action=action.type, reason="session_not_found")
            raise HTTPException(404, "Trial session not found") from exc
        except ValueError as exc:
            monitor.record("trial.action.rejected", session_id=session_id, action=action.type, reason=str(exc))
            raise HTTPException(422, str(exc)) from exc
        except WitnessResponseUnavailable as exc:
            monitor.record("trial.action.retry_required", session_id=session_id, action=action.type, reason=str(exc))
            raise HTTPException(503, str(exc)) from exc
        monitor.record(
            "trial.action.completed", session_id=session_id, action=action.type, subtype=action.subtype,
            evidence_id=action.evidence_id, text_length=len(action.text or ""), stage_before=stage_before,
            stage_after=state.stage, score_before=score_before, score_after=state.score,
            events=[event.type for event in state.events], feedback=state.feedback.type if state.feedback else None,
        )
        monitor.record("trial.persistence.completed", session_id=session_id, path=str(store.path))
        return present(state, store.tongue, language)
    return router
