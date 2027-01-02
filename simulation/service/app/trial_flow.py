"""How a Sessions trial runs (D-429): who asks, who objects, who rules, and what comes next.

The order is the Code's and the Evidence Order's, not the game's. The party that calls a witness examines in chief, the
other side cross-examines, the first may re-examine (Art. 133); the State's evidence comes first (s.265-F), then the accused
is examined (s.342) and asked whether he leads evidence; where he does, the defence sums up first and the State has the last
word (s.265-G). The player is counsel for either side, or the Judge.

Nothing here waits on a clock. A question from the file is answered from the witness's own account word for word, so it
needs no model and comes at once; an objection may be taken while the question is being put, while it is being answered, or
after. What it can still do then is the law's own distinction (Lahore High Court, courtroom_law.yaml J-LATE): an objection
to the form of a question is waived once the answer is in; evidence the law shuts out may be objected to at any stage.
"""
from __future__ import annotations

import random

from .models import (ActionOption, AnsweredQuestion, ObjectionEntry, Objective, PendingQuestion, PlayerAction, RulingRequest,
                     SuggestedQuestion, TestimonyEntry, TrialEvent, TrialJudgment, TrialState)
from .objections import CHIEF_GROUNDS, FORM_GROUNDS, GROUND_WORDS, RE_GROUNDS, ExaminationPlan, ExamQuestion
from .trial_judgment import EXCLUDED, open_angles, supported, weigh, worth
from .witness import WitnessAccount

SPEAKER = {"prosecution": "prosecutor_01", "defence": "defence_01", "judge": "judge_01"}
OTHER = {"prosecution": "defence", "defence": "prosecution"}
SIDE_NAME = {"prosecution": "State counsel", "defence": "Defence counsel"}
# How likely opposing counsel is to take an objection that lies, and one that does not, at each level; a senior takes more
# of the first, a junior fewer.
TAKES = {"low": .35, "medium": .7, "hard": .95}
IDLE = {"low": .0, "medium": .06, "hard": .12}
OBJECTION_LINES = {"LEADING": "Objection, my Lord. Counsel is leading the witness.", "HEARSAY": "Objection, my Lord. Counsel is asking for hearsay.",
                   "SPECULATION": "Objection, my Lord. That calls for a guess.", "IRRELEVANT": "Objection, my Lord. That has nothing to do with this charge.",
                   "ARGUMENTATIVE": "Objection, my Lord. Counsel is badgering the witness.", "INADMISSIBLE": "Objection, my Lord. The law does not allow that to be proved.",
                   "BEYOND_SCOPE": "Objection, my Lord. That does not arise out of the cross-examination."}
# How many of the file's own questions the player is shown: proper ones, then ones an objection would stop.
SHOWN = {"low": (9, 1), "medium": (5, 2), "hard": (2, 2)}
CLOSING_POINTS = {"low": 2, "medium": 4, "hard": 7}
AI_ANGLES = {"low": 1, "medium": 3, "hard": 9}
PATIENCE = {"strict": 2, "patient": 4}
REPHRASED = "#rephrased"


class TrialFlow:
    """The flow of a hearing. The store (trial.py) holds the case, the law, the model turns and the saved sessions."""

    # ---- what this hearing is ------------------------------------------------------------------------------

    def _drawn(self, state: TrialState) -> dict[str, str]:
        return self.case.draw(state.session_id, state.difficulty)

    def _plan(self, state: TrialState) -> ExaminationPlan:
        return self.case.plans[state.witness_id]

    def _account(self, state: TrialState, witness_id: str = "") -> WitnessAccount:
        return self.case.plans[witness_id or state.witness_id].account.drawn(self._drawn(state))

    def _accounts(self, state: TrialState) -> dict[str, WitnessAccount]:
        return {key: self._account(state, key) for key in self.case.plans}

    def _member(self, state: TrialState, witness_id: str = ""):
        return next(item for item in state.cast if item.id == (witness_id or state.witness_id))

    def _asker(self, state: TrialState) -> str:
        return self._plan(state).examiner(state.examination_phase) if state.examination_phase else ""

    def _players_turn(self, state: TrialState) -> bool:
        return state.stage == "examination" and state.pending_question is None and self._asker(state) == state.role

    def _chance(self, state: TrialState, key: str) -> float:
        return random.Random(f"{state.session_id}:{key}").random()

    def _skill(self, state: TrialState, side: str) -> float:
        base = TAKES[state.difficulty]
        if side == "prosecution":
            base += .1 if self._drawn(state)["prosecutor"] == "senior" else -.2
        return base

    @staticmethod
    def _say(side: str, text: str, player: str = "", **metadata: str) -> TrialEvent:
        kind = "JudgeSpeak" if side == "judge" else "StudentSpeak" if side == player else "LawyerSpeak"
        return TrialEvent(type=kind, speaker_id=SPEAKER[side], text=text, metadata=metadata)

    # ---- calling witnesses and moving through an examination ------------------------------------------------

    def _call(self, state: TrialState, witness_id: str) -> None:
        plan, member = self.case.plans[witness_id], self._member(state, witness_id)
        state.stage, state.witness_id, state.witness_state = "examination", witness_id, "under_examination"
        member.state = "in_box"
        state.cross_topics, state.last_question, state.pending_question, state.witness_answer_log = [], None, None, []
        state.events += [TrialEvent(type="LawyerSpeak", speaker_id=SPEAKER[member.side], text=plan.lines["call"]),
                         TrialEvent(type="WitnessCalled", speaker_id="judge_01", text=f"Call {member.name} to the witness stand.", metadata={"witness_id": witness_id}),
                         TrialEvent(type="SystemNotice", text=plan.lines["sworn"], metadata={"witness_id": witness_id})]
        self._open_phase(state, "chief")

    def _open_phase(self, state: TrialState, phase: str) -> None:
        plan, asker = self._plan(state), ""
        state.examination_phase, state.pending_question, state.chief_queue = phase, None, []
        asker = plan.examiner(phase)
        if phase == "cross":
            state.events.append(self._say("judge", plan.lines["cross_invitation"]))
        elif phase == "re":
            state.events.append(self._say("judge", plan.lines["re_invitation"]))
        if asker == state.role:
            return
        seed = f"{state.session_id}" if state.witness_id == "witness_01" else f"{state.session_id}:{state.witness_id}"
        if phase == "cross" and asker == "defence":
            self._ai_exhibits(state)
        if phase == "chief":
            state.chief_queue = plan.draw_chief(state.difficulty, seed, self._drawn(state))
        elif phase == "cross":
            state.chief_queue = plan.draw_cross(state.difficulty, seed, self._drawn(state))
        else:
            state.events.append(self._say(asker, "Briefly, my Lord."))
            state.chief_queue = [plan.draw_re(seed)]
        self._advance(state)

    def _advance(self, state: TrialState) -> None:
        """After an AI counsel's question is disposed of: the next one, or the next part of the examination."""
        state.pending_question = None
        if state.chief_queue:
            self._pose(state, state.chief_queue.pop(0))
        elif state.examination_phase in {"chief", "cross"}:
            self._open_phase(state, "cross" if state.examination_phase == "chief" else "re")
        else:
            self._witness_done(state)

    def _pose(self, state: TrialState, question_id: str) -> None:
        question = self._plan(state).questions[question_id]
        state.pending_question = PendingQuestion(id=question.id, asked_by=question.asked_by, phase=question.phase, text=question.text, witness_id=state.witness_id)
        event = self._say(question.asked_by, question.text, question_id=question.id, phase=question.phase, awaiting="objection")
        state.events.append(event)
        if state.role == "judge" and question.asked_by != "judge":  # the other side decides whether to object; the player rules
            flaw = self._plan(state).effective(question, state.cross_topics)[0]
            objector, roll = OTHER[question.asked_by], self._chance(state, f"object:{question.id}")
            ground = flaw if flaw != "NONE" and roll < self._skill(state, objector) else "NONE"
            if flaw == "NONE" and question.order != "first" and roll < IDLE[state.difficulty] * 2:
                ground = "LEADING" if question.phase == "cross" else "IRRELEVANT"  # the idle objections courts hear most
            if ground != "NONE":
                self._objection_raised(state, objector, ground, question.id)

    def _objection_raised(self, state: TrialState, objector: str, ground: str, question_id: str) -> None:
        line = OBJECTION_LINES[ground]
        state.ruling_request = RulingRequest(by=objector, ground=ground, line=line, question_id=question_id)
        state.events.append(TrialEvent(type="Objection", speaker_id=SPEAKER[objector], text=line,
                                       metadata={"ground": ground, "question_id": question_id, "awaiting": "ruling"}))

    def _witness_done(self, state: TrialState) -> None:
        member = self._member(state)
        member.state, state.witness_state = "done", "finished"
        state.examination_phase, state.pending_question = "", None
        state.events.append(TrialEvent(type="WitnessReturned", speaker_id="narrator_01", text="The witness returns to the waiting area.", metadata={"witness_id": member.id}))
        if member.side == "defence":
            self._arguments(state)
            return
        waiting = [item for item in state.cast if item.side == "prosecution" and item.state == "waiting"]
        if not waiting:
            self._state_evidence_closed(state)
        elif state.role == "prosecution":
            state.stage = "between"
        else:
            self._call(state, waiting[0].id)

    # ---- the end of the State's evidence, the accused, the defence ------------------------------------------

    def _state_evidence_closed(self, state: TrialState) -> None:
        line = self.statement
        state.events += [TrialEvent(type="LawyerSpeak", speaker_id="prosecutor_01", text=line["evidence_closed"]), self._say("judge", line["step_down"])]
        if state.role == "judge":
            state.stage = "statement"
            return
        self._examine_accused(state, line["question_ids"])
        self._defence_choice(state)

    def _examine_accused(self, state: TrialState, put: list[str]) -> None:
        """CrPC s.342: the circumstances put to the accused, his answers, the oath (s.340(2)) (D-414)."""
        line = self.statement
        accused = lambda text: TrialEvent(type="WitnessSpeak", speaker_id="accused_01", text=text, metadata={"beat": "statement_342"})
        court = lambda text: self._say("judge", text, beat="statement_342")
        state.events.append(court(line["intro"]))
        for key, (question, answer) in zip(line["question_ids"], line["questions"]):
            if key in put:
                state.events += [court(question), accused(answer)]
        state.events += [court(line["oath_question"]), accused(line["oath_answer"]), court(line["defence_question"])]
        state.circumstances_put = list(put)

    def _defence_choice(self, state: TrialState) -> None:
        """s.265-F: whether the defence leads evidence. Its price is the last word (s.265-G(2))."""
        may_call = self.case.lengths[state.length]["defence_witness"]
        if may_call and state.role == "defence":
            state.stage = "defence_evidence"
            return
        strong = self._drawn(state).items() >= self.rules.strong_defence.items()
        calls = may_call and {"low": True, "medium": self._chance(state, "dw") < .5 or strong, "hard": strong}[state.difficulty]
        if calls:
            self._defence_calls(state)
        else:
            state.events.append(TrialEvent(type="WitnessSpeak", speaker_id="accused_01", text=self.statement["defence_answer"], metadata={"beat": "statement_342"}))
            self._arguments(state)

    def _defence_calls(self, state: TrialState) -> None:
        state.events.append(TrialEvent(type="WitnessSpeak", speaker_id="accused_01", text=self.statement["defence_answer_yes"], metadata={"beat": "statement_342"}))
        state.defence_evidence = True
        state.cast.append(self.case.member(self.case.defence_witness))
        self._call(state, self.case.defence_witness)

    # ---- the arguments -------------------------------------------------------------------------------------

    def _order(self, state: TrialState) -> list[str]:
        return ["defence", "prosecution"] if state.defence_evidence else ["prosecution", "defence"]

    def _arguments(self, state: TrialState) -> None:
        line, order = self.statement, self._order(state)
        court = lambda key: self._say("judge", line[key], beat="summing_up")
        state.events.append(court("summing_up_led" if state.defence_evidence else "summing_up"))
        if state.role == "judge":
            state.events += [self._closing(state, order[0]), court("state_reply" if state.defence_evidence else "reply_invitation"), self._closing(state, order[1])]
            state.stage = "judgment"
            return
        if order[0] == state.role:
            state.events.append(court("defence_first" if state.role == "defence" else "state_first"))
        else:
            state.events += [self._closing(state, order[0]), court("reply_invitation" if state.role == "defence" else "state_reply")]
        state.stage = "closing"

    def _ai_angles(self, state: TrialState, side: str) -> dict[str, list[int]]:
        """What an AI counsel argues: the angles the record bears out, the best of them first, as many as its level manages."""
        weighed = weigh(state, self._accounts(state))
        given_up = any(member.state == "given_up" for member in state.cast)
        table = open_angles(state, self.rules.angles if side == "defence" else self.rules.state_angles)
        sign = 1 if side == "defence" else -1
        open_ = [key for key, rule in table.items() if rule["points"] * sign > 0 and supported(rule, weighed.said, weighed.presented, weighed.doubt, given_up, self.rules.tested_by)]
        open_.sort(key=lambda key: -abs(table[key]["points"]))
        return {key: [1] for key in open_[:AI_ANGLES[state.difficulty]]}

    def _closing(self, state: TrialState, side: str) -> TrialEvent:
        """An AI counsel's closing: the record's own points for that side, the strongest first; nothing outside the record."""
        if side == "prosecution" and state.length == "short" and state.role == "defence":
            text = self.state_closing
        else:
            effect = "defence" if side == "defence" else "prosecution"
            found = [item for item in weigh(state, self._accounts(state)).findings if item.effect == effect and item.source == "testimony"]
            found.sort(key=lambda item: -abs(item.points))
            points = " ".join(item.text for item in found[:CLOSING_POINTS[state.difficulty]])
            opening, ending = self.argument[side]
            text = " ".join(part for part in (opening, points, ending) if part)
        return TrialEvent(type="LawyerSpeak", speaker_id=SPEAKER[side], text=text, metadata={"beat": "summing_up", "cites": self.argument_cites[side]})

    # ---- answers from the file ------------------------------------------------------------------------------

    def _put_on_record(self, state: TrialState, fact_ids: list[str], phase: str, by: str) -> None:
        account = self._account(state)
        for fact_id in fact_ids:
            if fact_id in account.facts and not any(entry.fact_id == fact_id and entry.phase == phase for entry in state.testimony):
                state.testimony.append(TestimonyEntry(fact_id=fact_id, phase=phase, witness_id=state.witness_id, by=by))
        if phase == "cross":  # re-examination may explain only what the cross-examination reached (Art. 133(3))
            links = {link for fact_id in fact_ids if fact_id in account.facts for link in account.facts[fact_id].links}
            state.cross_topics = sorted(set(state.cross_topics) | links)

    def _answer(self, state: TrialState, draws: str, phase: str, by: str, question_id: str = "") -> tuple[TrialEvent, list[str]]:
        """A planned question's answer: the witness's own words from the account, as authored (D-429)."""
        facts = self._account(state).get(draws)
        ids = [fact.id for fact in facts]
        self._put_on_record(state, ids, phase, by)
        text = " ".join(fact.text for fact in facts)
        state.witness_answer_log = (state.witness_answer_log + [text])[-50:]
        metadata = {"record_refs": ",".join(ids), "answerable": "true"} | ({"question_id": question_id} if question_id else {})
        return TrialEvent(type="WitnessSpeak", speaker_id=state.witness_id, text=text, metadata=metadata), ids

    def _note(self, state: TrialState, text: str, delta: int, category: str, article: str = "", **metadata: str) -> None:
        extra = self._authority(article) if article else {}
        if article:
            text += f" See {extra['authority_title']} ({extra['authority_heading']})."
        state.feedback = TrialEvent(type="Feedback", text=text, metadata={"score_delta": str(delta), "category": category, **extra, **metadata})

    def _patience(self, state: TrialState, line: str) -> list[TrialEvent]:
        """The Bench's patience: a strict Judge says so sooner. Losing it costs a point each time after the first warning."""
        state.warnings += 1
        limit = PATIENCE[self._drawn(state)["bench"]]
        if state.warnings < limit:
            return []
        if state.warnings > limit:
            self._add_score(state, "Procedure", -1)
        return [self._say("judge", line, beat="warning")]

    # ---- an AI counsel's question: let it be answered, object, or rule ---------------------------------------

    def _close_last(self, state: TrialState) -> str:
        """The time to object to the last answer has passed: say now what lay, never while it could still be taken."""
        last, state.last_question = state.last_question, None
        if last is None or last.objected:
            return ""
        question = self.case.plans[last.witness_id].questions[last.id]
        article, why = (self.case.plans[last.witness_id].effective(question, state.cross_topics)[1:] if last.flaw != "BEYOND_SCOPE"
                        else ("QSO-133", question.beyond_scope_why))
        key, hard = f"objection:{question.id}", state.difficulty == "hard"
        if last.flaw == "NONE":
            self._score_once(state, key, "Procedure", 0)
            if state.role == "judge":
                return ""
            self._note(state, f"Rightly let it stand: no objection lay. {why}", 0, "Procedure", article)
            return ""
        if state.role == "judge":
            if last.flaw in FORM_GROUNDS:  # no one objected, and the form of a question is for the parties to object to
                return ""
            delta = self._score_once(state, key, "Procedure", 0)
            text = f"No one objected, but the answer was {GROUND_WORDS[last.flaw]}. {why} You may still leave it out of the judgment."
        else:
            delta = self._score_once(state, key, "Procedure", -1 if hard else 0)
            text = f"An objection lay and was not taken: the question was {GROUND_WORDS[last.flaw]}. {why}"
            if last.flaw == "LEADING":
                text += " A leading question in chief or re-examination is barred only if the adverse party objects, so your silence let it in."
        state.objection_record.append(ObjectionEntry(question_id=question.id, question=question.text, phase=last.phase, by=state.role, ground=last.flaw,
                                                     outcome="missed", authority_id=article))
        self._note(state, text, delta, "Procedure", article)
        return text

    def _let_it_run(self, state: TrialState) -> None:
        """The question stands and the witness answers. The answer is still open to a late objection until the next act."""
        pending = state.pending_question
        if pending is None:
            raise ValueError("no question is waiting on an answer")
        if state.ruling_request is not None:
            raise ValueError("an objection is waiting on your ruling")
        self._close_last(state)
        question = self._plan(state).questions[pending.id]
        flaw = self._plan(state).effective(question, state.cross_topics)[0]
        event, ids = self._answer(state, question.draws, pending.phase, question.asked_by, question.id)
        state.events.append(event)
        state.last_question = AnsweredQuestion(id=question.id, phase=pending.phase, witness_id=state.witness_id, fact_ids=ids, flaw=flaw)
        self._advance(state)

    def _object(self, state: TrialState, ground: str, question_id: str | None) -> None:
        pending, last = state.pending_question, state.last_question
        late = last is not None and not last.objected and (question_id == last.id or (pending is None and not question_id))
        if late:
            self._object_late(state, ground, last)
            return
        if pending is None or (question_id and question_id != pending.id):
            raise ValueError("there is no question before the witness to object to")
        if ground not in (RE_GROUNDS if pending.phase == "re" else CHIEF_GROUNDS):
            raise ValueError("objection subtype is not recognised")
        earlier = self._close_last(state)
        plan = self._plan(state)
        question = plan.questions[pending.id]
        ruling = plan.rule(question, ground, state.cross_topics)
        key, hard = f"objection:{question.id}", state.difficulty == "hard"
        state.events += [TrialEvent(type="Objection", speaker_id=SPEAKER[state.role], text=f"Objection, my Lord. The question is {GROUND_WORDS[ground]}.",
                                    metadata={"ground": ground, "question_id": question.id}),
                         TrialEvent(type="JudgeRuling", speaker_id="judge_01", text=ruling.text,
                                    metadata={"outcome": ruling.outcome, "ground": ground, "question_id": question.id, "authority_id": ruling.article})]
        if ruling.outcome == "sustained":
            delta, text = self._score_once(state, key, "Procedure", 2), f"Objection sustained. {ruling.why}"
        elif ruling.outcome == "wrong_ground":
            delta = self._score_once(state, key, "Procedure", 0)
            text = f"Right instinct, wrong ground: the question was {GROUND_WORDS[ruling.flaw]}, not {GROUND_WORDS[ground]}. {ruling.why}"
        else:
            delta, text = self._score_once(state, key, "Procedure", -2 if hard else -1), f"Objection overruled. {ruling.why}"
            state.events += self._patience(state, "Counsel, I will not have objections taken for the sake of taking them.")
        state.objection_record.append(ObjectionEntry(question_id=question.id, question=question.text, phase=pending.phase, by=state.role, ground=ground,
                                                     outcome=ruling.outcome, authority_id=ruling.article))
        self._after_ruling(state, question, ruling.outcome == "sustained")
        self._note(state, text + (f" Before that: {earlier[:1].lower()}{earlier[1:]}" if earlier else ""), delta, "Procedure", ruling.article)
        self.monitor.record("trial.objection.resolved", session_id=state.session_id, question_id=question.id, phase=pending.phase, ground=ground,
                            flaw=ruling.flaw, outcome=ruling.outcome, score_delta=delta)
        self._advance(state)

    def _after_ruling(self, state: TrialState, question: ExamQuestion, sustained: bool) -> None:
        """A sustained objection: counsel rephrases or moves on. An overruled one: the witness answers."""
        phase = state.pending_question.phase
        if not sustained:
            event, ids = self._answer(state, question.draws, phase, question.asked_by, question.id)
            state.events.append(event)
            flaw = self._plan(state).effective(question, state.cross_topics)[0]
            state.last_question = AnsweredQuestion(id=question.id, phase=phase, witness_id=state.witness_id, fact_ids=ids, flaw=flaw, objected=True)
            return
        if question.rephrase:
            state.events.append(self._say(question.asked_by, f"I will rephrase, my Lord. {question.rephrase}"))
            event, _ids = self._answer(state, question.rephrase_draws, phase, question.asked_by)
            state.events.append(event)
        else:
            state.events.append(self._say(question.asked_by, question.withdraw or "As my Lord pleases. Next question."))
        state.last_question = None

    def _object_late(self, state: TrialState, ground: str, last: AnsweredQuestion) -> None:
        """An objection after the answer. To the form of the question it comes too late; evidence the law shuts out is taken off
        the record whenever it is pointed out."""
        plan = self.case.plans[last.witness_id]
        question = plan.questions[last.id]
        if ground not in (RE_GROUNDS if last.phase == "re" else CHIEF_GROUNDS):
            raise ValueError("objection subtype is not recognised")
        article, why = (("QSO-133", question.beyond_scope_why) if last.flaw == "BEYOND_SCOPE" else (question.article, question.why))
        last.objected = True
        key = f"objection:{question.id}"
        state.events.append(TrialEvent(type="Objection", speaker_id=SPEAKER[state.role], text=f"Objection, my Lord. That answer should not be on the record: it is {GROUND_WORDS[ground]}."
                                       if ground not in FORM_GROUNDS else f"Objection, my Lord. The question was {GROUND_WORDS[ground]}.",
                                       metadata={"ground": ground, "question_id": question.id, "late": "true"}))
        if ground == last.flaw and ground not in FORM_GROUNDS:
            outcome, delta = "struck", self._score_once(state, key, "Procedure", 1)
            self._strike(state, last)
            words = "Sustained. The answer will not be read in evidence."
            text = f"Taken after the answer, and still in time: evidence the law shuts out may be objected to at any stage, so it was struck out. {why}"
            cites = "J-LATE"
        elif ground == last.flaw:
            outcome, delta = "too_late", self._score_once(state, key, "Procedure", 0)
            words = "The question has been answered, counsel. That objection should have been taken before."
            text = f"Right, but too late: an objection to the form of a question is lost once the answer is in. {why}"
            cites = "J-LEADING" if ground == "LEADING" else "J-LATE"
        elif last.flaw != "NONE":
            outcome, delta = "wrong_ground", self._score_once(state, key, "Procedure", 0)
            words, cites = f"Overruled. The answer is not {GROUND_WORDS[ground]}.", ""
            text = f"Right instinct, wrong ground: it was {GROUND_WORDS[last.flaw]}, not {GROUND_WORDS[ground]}. {why}"
        else:
            outcome, delta = "overruled", self._score_once(state, key, "Procedure", -2 if state.difficulty == "hard" else -1)
            words, cites = "Overruled. The answer stands.", ""
            text = f"Objection overruled: nothing was wrong with it. {why}"
        state.events.append(TrialEvent(type="JudgeRuling", speaker_id="judge_01", text=words,
                                       metadata={"outcome": outcome, "ground": ground, "question_id": question.id, "authority_id": article, "cites": cites, "late": "true"}))
        if outcome == "overruled":
            state.events += self._patience(state, "Counsel, I will not have objections taken for the sake of taking them.")
        state.objection_record.append(ObjectionEntry(question_id=question.id, question=question.text, phase=last.phase, by=state.role, ground=ground,
                                                     outcome=outcome, authority_id=article))
        self._note(state, text, delta, "Procedure", article)

    def _strike(self, state: TrialState, last: AnsweredQuestion) -> None:
        state.testimony = [entry for entry in state.testimony
                           if not (entry.witness_id == last.witness_id and entry.phase == last.phase and entry.fact_id in last.fact_ids)]
        state.struck += [fact_id for fact_id in last.fact_ids if fact_id not in state.struck]

    # ---- the Judge's rulings ----------------------------------------------------------------------------------

    def _rule(self, state: TrialState, decision: str) -> None:
        """The player on the Bench. The hearing follows the ruling whether or not the law bears it out; the note says which."""
        pending, request, last = state.pending_question, state.ruling_request, state.last_question
        if decision == "STRIKE":
            if last is None or last.objected:
                raise ValueError("there is no answer to strike out")
            question = self.case.plans[last.witness_id].questions[last.id]
            correct = last.flaw not in FORM_GROUNDS and last.flaw != "NONE"
            last.objected = True
            self._strike(state, last)
            state.events.append(TrialEvent(type="JudgeRuling", speaker_id="judge_01", text="That answer will not be read in evidence.",
                                           metadata={"outcome": "struck", "question_id": question.id, "authority_id": question.article, "cites": "J-LATE"}))
            text = ("Right: a court leaves out evidence the law excludes whether or not anyone objects. " if correct else
                    "The law did not call for that: the answer was admissible, and it is now lost to the record. ") + question.why
            self._ruled(state, question, last.flaw if last.flaw != "NONE" else "", "struck", correct, text, question.article, last.phase)
            return
        if pending is None:
            raise ValueError("no question is before the witness")
        plan = self._plan(state)
        question = plan.questions[pending.id]
        flaw, article, why = plan.effective(question, state.cross_topics)
        self._close_last(state)
        if request is None:
            if decision != "DISALLOWED":
                raise ValueError("no objection is waiting on a ruling")
            sustained, correct, ground = True, flaw != "NONE", flaw if flaw != "NONE" else ""
            text = (f"Right to stop it: the question was {GROUND_WORDS[flaw]}. {why}" if correct else f"The question was proper, and its answer is now lost. {why}")
            words = question.sustained if correct and question.sustained else "I do not allow that question. Move on, counsel."
        else:
            if decision not in {"SUSTAINED", "OVERRULED"}:
                raise ValueError("a ruling sustains or overrules the objection")
            ruling = plan.rule(question, request.ground, state.cross_topics)
            sustained, ground = decision == "SUSTAINED", request.ground
            correct = sustained == (ruling.outcome == "sustained")
            words = (question.sustained if sustained else ruling.text) if correct else ("Sustained. Move on, counsel." if sustained else "Overruled. The witness may answer.")
            words = words or ("Sustained." if sustained else "Overruled. The witness may answer.")
            article = ruling.article
            text = f"{'The law bears you out.' if correct else 'The law does not bear that out.'} {ruling.why}"
        state.events.append(TrialEvent(type="JudgeRuling", speaker_id="judge_01", text=words, metadata={
            "outcome": "sustained" if sustained else "overruled", "ground": ground, "question_id": question.id, "authority_id": article}))
        state.ruling_request = None
        self._after_ruling(state, question, sustained)
        self._ruled(state, question, ground, "sustained" if sustained else "overruled", correct, text, article, pending.phase)
        self._advance(state)

    def _ruled(self, state: TrialState, question: ExamQuestion, ground: str, outcome: str, correct: bool, text: str, article: str, phase: str) -> None:
        delta = self._score_once(state, f"ruling:{question.id}:{outcome}", "Procedure", 2 if correct else -1)
        state.objection_record.append(ObjectionEntry(question_id=question.id, question=question.text, phase=phase, by="judge", ground=ground or "NONE",
                                                     outcome=outcome, authority_id=article, correct=correct))
        self._note(state, text, delta, "Procedure", article)
        self.monitor.record("trial.ruling.given", session_id=state.session_id, question_id=question.id, ground=ground, outcome=outcome, correct=correct)

    # ---- the player's own questions from the file ---------------------------------------------------------------

    def _planned(self, state: TrialState, question_id: str) -> tuple[ExamQuestion, str, str, str]:
        """(question, its words, the facts it draws, the objection that lies) for a question of the player's own file."""
        plan = self._plan(state)
        rephrased = question_id.endswith(REPHRASED)
        question = plan.questions.get(question_id.removesuffix(REPHRASED))
        offered = {item.id for item in state.suggestions}
        if question is None or question_id not in offered:
            raise ValueError("that question is not in your file for this witness now")
        if rephrased:
            return question, question.rephrase, question.rephrase_draws, "NONE"
        return question, question.text, question.draws, plan.effective(question, state.cross_topics)[0]

    def _evades(self, state: TrialState, fact_ids: list[str]) -> bool:
        """A guarded PW-1 turns aside, once, a defence question whose answer hurts the State (composure: guarded)."""
        if state.length == "short" or state.witness_id != "witness_01" or state.examination_phase != "cross" or state.role != "defence":
            return False
        if self._drawn(state)["composure"] != "guarded" or not fact_ids or fact_ids[0] in state.pressed:
            return False
        return self._account(state).facts[fact_ids[0]].effect == "defence"

    def _evasion(self, state: TrialState, fact_id: str) -> TrialEvent:
        line = self.rules.evasions[len(state.pressed) % len(self.rules.evasions)]
        state.pressed.append(fact_id)
        return TrialEvent(type="WitnessSpeak", speaker_id=state.witness_id, text=line, metadata={"record_refs": "case.scope", "answerable": "true", "evasive": "true"})

    def _ask_planned(self, state: TrialState, question_id: str) -> None:
        question, words, draws, flaw = self._planned(state, question_id)
        plan, phase, court = self._plan(state), state.examination_phase, state.role == "judge"
        self._close_last(state)
        state.events.append(self._say(state.role, words, state.role, question_id=question_id, phase=phase))
        if court:  # no objection lies to the Court's own question (Art. 161)
            event, ids = self._answer(state, draws, phase, "judge")
            state.events.append(event)
            state.asked.append(question_id)
            delta = self._score_once(state, "court:" + ids[0], "Questioning", 1)
            self._note(state, "You put the Court's own question. A Judge may ask any question, in any form, at any time, and no party may object to it.", delta, "Questioning", "QSO-161")
            return
        objector = OTHER[state.role]
        notes, delta, metadata = [], 0, {}
        roll = self._chance(state, "object:" + question_id)
        ground = flaw if flaw != "NONE" and roll < self._skill(state, objector) else "NONE"
        if flaw == "NONE" and question.order != "first" and roll < IDLE[state.difficulty]:
            ground = "LEADING" if phase == "cross" else "IRRELEVANT"
        if ground != "NONE":
            ruling = plan.rule(question, ground, state.cross_topics)
            sustained = ruling.outcome == "sustained"
            state.events += [TrialEvent(type="Objection", speaker_id=SPEAKER[objector], text=OBJECTION_LINES[ground], metadata={"ground": ground, "question_id": question_id}),
                             TrialEvent(type="JudgeRuling", speaker_id="judge_01", text=ruling.text,
                                        metadata={"outcome": "sustained" if sustained else "overruled", "ground": ground, "question_id": question_id, "authority_id": ruling.article})]
            state.objection_record.append(ObjectionEntry(question_id=question_id, question=words, phase=phase, by=objector, ground=ground,
                                                         outcome="sustained" if sustained else "overruled", authority_id=ruling.article))
            delta = self._score_once(state, "their_objection:" + question_id, "Questioning", -1 if sustained else 1)
            metadata = self._authority(ruling.article) | {"objection_score_delta": str(delta)}
            if sustained:
                state.asked.append(question_id)
                self._note(state, f"{SIDE_NAME[objector]}'s objection ({GROUND_WORDS[ground]}) was sustained: the witness will not answer. {ruling.why}", delta, "Questioning", ruling.article)
                return
            notes.append(f"You held your ground: {SIDE_NAME[objector]}'s objection ({GROUND_WORDS[ground]}) was overruled. {ruling.why}")
        ids = draws.split()
        if self._evades(state, ids):
            state.events.append(self._evasion(state, ids[0]))
            self._note(state, "She turned the question aside. Put it again: a witness must answer a relevant question.", delta, "Questioning", "", **metadata)
            return
        if ids[0] in state.pressed and ids[0] not in {entry.fact_id for entry in state.testimony}:
            state.events.append(self._say("judge", "The witness will answer the question."))
        event, ids = self._answer(state, draws, phase, state.role)
        state.events.append(event)
        state.asked.append(question_id)
        earned = self._credit(state, ids)
        if flaw != "NONE" and ground == "NONE":
            notes.append(f"No one objected, but the question was {GROUND_WORDS[flaw]}. {question.why}")
        notes.append(self._drawn_note(state, ids, earned))
        self._note(state, " ".join(note for note in notes if note), delta + earned, "Questioning", "", record_refs=",".join(ids), **metadata)

    def _credit(self, state: TrialState, fact_ids: list[str]) -> int:
        """Questioning credit: once for the identification, as before (D-409); and in the longer hearings, or for the State, once
        for each other point that helps the player's own case."""
        account = self._account(state)
        facts = [account.facts[key] for key in fact_ids if key in account.facts]
        sign = 1 if state.role == "defence" else -1
        if state.role == "defence" and state.witness_id == "witness_01":
            return self._score_once(state, f"question:{self.rules.first_credit}", "Questioning", 2) \
                if any(self.rules.first_credit in fact.links and fact.effect == "defence" for fact in facts) else 0
        return sum(self._score_once(state, "fact:" + fact.id, "Questioning", 1) for fact in facts if worth(fact)[0] * sign > 0 and fact.kind not in EXCLUDED)

    def _drawn_note(self, state: TrialState, fact_ids: list[str], earned: int) -> str:
        if state.role == "judge" or earned:
            return "That helps your case, and it is now on the record." if earned else ""
        account, sign = self._account(state), 1 if state.role == "defence" else -1
        values = [worth(account.facts[key])[0] * sign for key in fact_ids if key in account.facts]
        return "That answer hurts your own case." if any(value < 0 for value in values) else ""

    def _suggest(self, state: TrialState) -> list[SuggestedQuestion]:
        """The questions of the player's own file, for this witness now. Some would draw an objection, and the file does not say
        which: reading them is the player's work. On hard the file is thin."""
        if state.stage != "examination" or not state.examination_phase:
            return []
        plan, drawn, phase = self._plan(state), self._drawn(state), state.examination_phase
        if state.role == "judge":
            said = {entry.fact_id for entry in state.testimony}
            pool = [q for q in plan.questions.values() if q.phase == "cross" and q.flaw == "NONE" and plan.usable(q, drawn)
                    and q.id not in state.asked and not set(q.draws.split()) <= said and q.id not in state.chief_queue]
            pool.sort(key=lambda q: -q.value)
            return [SuggestedQuestion(id=q.id, text=q.text) for q in pool[:4]] if phase != "chief" else []
        if not self._players_turn(state):
            return []
        mine = [q for q in plan.questions.values() if q.phase == phase and q.asked_by == state.role and plan.usable(q, drawn)]
        opening = [q for q in mine if q.order == "first" and q.id not in state.asked]
        if opening:
            return [SuggestedQuestion(id=q.id, text=q.text) for q in opening]
        proper, flawed = SHOWN[state.difficulty]
        rng = random.Random(f"{state.session_id}:{state.witness_id}:{phase}")
        good = [q for q in mine if q.flaw == "NONE" and q.order != "first"]
        bad = [q for q in mine if q.flaw != "NONE"]
        good = rng.sample(good, len(good)) if state.difficulty == "hard" else good
        chosen = good[:proper] + rng.sample(bad, min(flawed, len(bad)))
        rng.shuffle(chosen)
        listed = []
        sustained = {entry.question_id for entry in state.objection_record if entry.by == OTHER[state.role] and entry.outcome == "sustained"}
        for question in chosen:
            if question.id not in state.asked:
                listed.append(SuggestedQuestion(id=question.id, text=question.text))
            elif question.id in sustained and question.rephrase and question.id + REPHRASED not in state.asked:
                listed.append(SuggestedQuestion(id=question.id + REPHRASED, text=question.rephrase))
        return listed

    # ---- acquittal at any stage, and the Judge's judgment ---------------------------------------------------------

    def _may_move(self, state: TrialState) -> bool:
        return (state.role == "defence" and state.length != "short" and "move:acquittal" not in state.scored_actions
                and any(member.state == "done" for member in state.cast) and (state.stage == "defence_evidence" or self._players_turn(state)))

    def _move_acquittal(self, state: TrialState) -> TrialJudgment | None:
        """s.265-K: acquittal at any stage where there is no probability of conviction. A hard thing to get, and asking too
        soon costs the Bench's patience."""
        self._close_last(state)
        limits = self.rules.thresholds(state.difficulty, state.length, state.role)
        weighed = weigh(state, self._accounts(state))
        state.events.append(self._say("defence", "My Lord, on this evidence there is no probability of a conviction. I move for acquittal at this stage.", state.role, cites="CRPC-265K"))
        state.events.append(self._say("prosecution", "The trial is not complete, my Lord. The Court should hear the whole of the evidence."))
        if weighed.doubt >= round(limits["acquit"] * 1.3):
            self._score_once(state, "move:acquittal", "Procedure", 5)
            return self._acquitted_early(state, weighed)
        delta = self._score_once(state, "move:acquittal", "Procedure", -1)
        state.events.append(TrialEvent(type="JudgeRuling", speaker_id="judge_01", text="At this stage I cannot say that there is no probability of a conviction. The request is declined, and the trial will go on.",
                                       metadata={"outcome": "overruled", "authority_id": "CRPC-265K", "cites": "J-265K"}))
        state.events += self._patience(state, "And counsel will let the trial run its course.")
        self._note(state, "Too soon: acquittal at this stage needs a record on which no conviction could follow.", delta, "Procedure", "CRPC-265K")
        return None

    def _grounds(self, state: TrialState) -> list[SuggestedQuestion]:
        """What the Judge may rest a judgment on: every point the witnesses gave, and among them what the law leaves out."""
        accounts, listed = self._accounts(state), []
        for entry in state.testimony:
            fact = accounts[entry.witness_id].facts.get(entry.fact_id)
            if fact is None or any(item.id == fact.id for item in listed):
                continue
            called = next((member.called_as for member in state.cast if member.id == entry.witness_id), "PW-1")
            if fact.kind in EXCLUDED:
                what = fact.excluded_as or "part of the evidence"
                listed.append(SuggestedQuestion(id=fact.id, text=f"{called}: {what}."))
            elif worth(fact)[0] and worth(fact)[1]:
                listed.append(SuggestedQuestion(id=fact.id, text=worth(fact)[1]))
        return listed

    # ---- what the player can do now --------------------------------------------------------------------------------

    def _refresh(self, state: TrialState) -> None:
        option, role = ActionOption, state.role
        state.suggestions = self._suggest(state)
        inspect = option(type="EXAMINE_EVIDENCE", label="Inspect evidence")
        present = [option(type="PRESENT_EVIDENCE", label="Present evidence")] if role == "defence" else []
        own = [option(type="PRESENT_CUSTOM_EXHIBIT", label="Present your own exhibit")] if role != "judge" else []
        move = [option(type="MOVE_ACQUITTAL", label="Move for acquittal now")] if self._may_move(state) else []
        actions: list[ActionOption] = []
        if state.stage == "preparation":
            # The State calls PW-1 (Art. 133(1)); the defence does not (D-414).
            actions = [inspect, *present, *own, option(type="CALL_WITNESS", label="Call your first witness" if role == "prosecution" else "State calls its witness")]
        elif state.stage == "between":
            waiting = [item for item in state.cast if item.side == "prosecution" and item.state == "waiting"]
            actions = [option(type="NEXT_WITNESS", label=f"Call {waiting[0].name}", note=waiting[0].who),
                       option(type="GIVE_UP_WITNESS", label=f"Give up {waiting[0].name}", note="The Court may presume the evidence would not have helped you."), inspect]
        elif state.stage == "examination":
            pending, last = state.pending_question, state.last_question
            if role == "judge":
                if pending is not None:
                    subtypes = ["SUSTAINED", "OVERRULED"] if state.ruling_request else ["DISALLOWED"]
                    actions.append(option(type="RULE", label="Your ruling" if state.ruling_request else "Step in",
                                          subtypes=subtypes + (["STRIKE"] if last is not None and not last.objected else [])))
                    if state.ruling_request is None:
                        actions.append(option(type="NO_OBJECTION", label="Let the witness answer"))
                    actions.append(option(type="ASK_QUESTION", label="Put the Court's question", choices=state.suggestions, enabled=state.ruling_request is None))
                actions.append(inspect)
            else:
                open_late = last is not None and not last.objected
                phase = pending.phase if pending else last.phase if open_late else state.examination_phase
                usable = pending is not None or open_late
                actions.append(option(type="OBJECTION", label="Objection", subtypes=list(RE_GROUNDS if phase == "re" else CHIEF_GROUNDS), enabled=usable,
                                      note="" if usable else "The other side has not asked anything yet."))
                if pending is not None:
                    actions += [option(type="NO_OBJECTION", label="No objection"), inspect]
                else:
                    end = {"chief": "Close the examination-in-chief", "cross": "End cross-examination", "re": "No further questions"}[state.examination_phase]
                    asked = state.examination_phase != "chief" or any(entry.witness_id == state.witness_id for entry in state.testimony)
                    actions += [option(type="ASK_QUESTION", label="Ask witness question", choices=state.suggestions), inspect, *present, *own,
                                option(type="END_EXAMINATION", label=end, enabled=asked, note="" if asked else "Ask your witness something first."), *move]
        elif state.stage == "statement":
            actions = [option(type="PUT_CIRCUMSTANCES", label="Examine the accused", choices=self._circumstances()), inspect]
        elif state.stage == "defence_evidence":
            actions = [option(type="CALL_DEFENCE_WITNESS", label=f"Call {self.case.cast[self.case.defence_witness]['name']}", note="If you lead evidence, the State has the last word."),
                       option(type="NO_DEFENCE_EVIDENCE", label="Lead no evidence", note="You keep the last word."), inspect, *move]
        elif state.stage == "closing":
            actions = [option(type="SUBMIT_CLOSING", label="Submit closing")]
        elif state.stage == "judgment":
            actions = [option(type="PRONOUNCE", label="Pronounce judgment", subtypes=["ACQUIT", "LIFE", "DEATH"],
                              subtype_labels=["Acquit", f"Convict: {self.rules.sentence_label('life')}", f"Convict: {self.rules.sentence_label('death')}"], choices=self._grounds(state)), inspect]
        state.available_actions = actions
        self._mark_objectives(state)

    def _circumstances(self) -> list[SuggestedQuestion]:
        return [SuggestedQuestion(id=key, text=question) for key, (question, _answer) in zip(self.statement["question_ids"], self.statement["questions"])]

    def _objectives_for(self, role: str, length: str) -> list[Objective]:
        goal = lambda key, text: Objective(id=key, text=text, complete=False)
        if role == "judge":
            return [goal("rulings", "Rule on an objection as the law requires"), goal("court_question", "Put the Court's own question"),
                    goal("accused", "Put every circumstance to the accused"), goal("closing", "Pronounce a judgment that stands on appeal")]
        listed = [goal("review", "Review an item of evidence")]
        listed += [goal("present", "Present an exhibit")] if role == "defence" else [goal("chief", "Examine your witness without leading")]
        listed += [goal("witness", f"Examine {self.case.cast['witness_01']['name']}"), goal("objection", "Make an objection the Court sustains"), goal("closing", "Deliver a closing submission")]
        return listed

    def _mark_objectives(self, state: TrialState) -> None:
        mine = [entry for entry in state.objection_record if entry.by == state.role]
        done = {"review": any(item.inspected for item in state.evidence), "present": any(item.presented for item in state.evidence),
                "witness": state.witness_state != "waiting", "objection": any(entry.outcome in {"sustained", "struck"} for entry in mine),
                "closing": state.stage == "complete" and (state.appeal is None or state.appeal.outcome == "upheld"),
                "chief": any(entry.by == "prosecution" and entry.phase == "chief" for entry in state.testimony) and "chief" != state.examination_phase
                         and not any(entry.by == "defence" and entry.ground == "LEADING" and entry.outcome == "sustained" for entry in state.objection_record),
                "rulings": any(entry.correct for entry in mine), "court_question": any(entry.by == "judge" and entry.phase != "chief" for entry in state.testimony),
                "accused": set(state.circumstances_put) >= set(self.statement["question_ids"])}
        for objective in state.objectives:
            objective.complete = bool(done.get(objective.id, objective.complete))

    # ---- one action -------------------------------------------------------------------------------------------------

    async def _dispatch(self, state: TrialState, action: PlayerAction) -> None:
        kind = action.type
        if kind == "CALL_WITNESS":
            state.feedback = None
            self._call(state, state.cast[0].id)
        elif kind == "NO_OBJECTION":
            state.feedback = None
            self._let_it_run(state)
        elif kind == "OBJECTION":
            self._object(state, action.subtype or "", action.question_id)
        elif kind == "RULE":
            self._rule(state, action.subtype or "")
        elif kind == "ASK_QUESTION":
            if action.question_id:
                self._ask_planned(state, action.question_id)
            else:
                await self._free_question(state, action.text or "")
        elif kind == "END_EXAMINATION":
            state.feedback = None
            self._close_last(state)
            self._leave_phase(state)
        elif kind in {"NEXT_WITNESS", "GIVE_UP_WITNESS"}:
            state.feedback = None
            member = next(item for item in state.cast if item.side == "prosecution" and item.state == "waiting")
            if kind == "NEXT_WITNESS":
                self._call(state, member.id)
            else:
                self._give_up(state, member)
        elif kind == "MOVE_ACQUITTAL":
            judgment = self._move_acquittal(state)
            if judgment is not None:
                self._finish(state, judgment, [])
        elif kind == "CALL_DEFENCE_WITNESS":
            state.feedback = None
            self._defence_calls(state)
        elif kind == "NO_DEFENCE_EVIDENCE":
            state.feedback = None
            state.events.append(TrialEvent(type="WitnessSpeak", speaker_id="accused_01", text=self.statement["defence_answer"], metadata={"beat": "statement_342"}))
            self._arguments(state)
        elif kind == "PUT_CIRCUMSTANCES":
            self._put_circumstances(state, action.choices)
        elif kind == "PRONOUNCE":
            self._pronounce(state, action.subtype or "", action.choices, action.text or "")
        elif kind == "SUBMIT_CLOSING":
            await self._submit_closing(state, action.text or "")
        else:
            self._exhibit(state, action)

    def _leave_phase(self, state: TrialState) -> None:
        """The player has no more questions in this part of the examination."""
        if state.examination_phase == "chief" and not any(entry.witness_id == state.witness_id for entry in state.testimony):
            raise ValueError("ask your witness something before you close the examination-in-chief")
        if state.examination_phase == "re":
            self._witness_done(state)
        else:
            self._open_phase(state, "cross" if state.examination_phase == "chief" else "re")

    def _give_up(self, state: TrialState, member) -> None:
        member.state = "given_up"
        state.events += [self._say("prosecution", f"My Lord, the State gives up {member.called_as} {member.name} as unnecessary.", state.role),
                         self._say("judge", f"{member.called_as} is given up. The State will bear the consequence, if any.", cites="QSO-129,J-WITHHELD")]
        self._note(state, "Where evidence could be produced and is not, the Court may presume it would have gone against the party that withheld it.",
                   self._score_once(state, "given_up:" + member.id, "Procedure", -1), "Procedure", "QSO-129")
        if any(item.side == "prosecution" and item.state == "waiting" for item in state.cast):
            state.stage = "between"
        else:
            self._state_evidence_closed(state)

    def _ai_exhibits(self, state: TrialState) -> None:
        """An AI defence puts the exhibits it means to use before the Court when it first rises to cross-examine, not before the
        State has called anyone; a better one uses more of them."""
        if state.role == "defence" or any(item.presented for item in state.evidence):
            return
        for item in state.evidence[:{"low": 1, "medium": 2, "hard": 3}[state.difficulty]]:
            item.presented = True
            state.events.append(TrialEvent(type="EvidencePresented", speaker_id="defence_01", text=f"Defence presents {item.title}.", metadata={"evidence_id": item.id}))

    def _put_circumstances(self, state: TrialState, chosen: list[str]) -> None:
        known = self.statement["question_ids"]
        put = [key for key in known if key in chosen]
        if not put:
            raise ValueError("put at least one circumstance to the accused")
        self._examine_accused(state, put)
        left = [key for key in known if key not in put and key != "why"]
        delta = self._score_once(state, "circumstances", "Procedure", 2 if not left else 0)
        if left:
            self._note(state, f"{len(left)} circumstance(s) were not put to the accused. What he was never asked to explain cannot be used against him.", delta, "Procedure", "CRPC-342", cites="J-342")
        else:
            self._note(state, "Every circumstance was put to the accused, so each may be weighed.", delta, "Procedure", "CRPC-342")
        self._defence_choice(state)
