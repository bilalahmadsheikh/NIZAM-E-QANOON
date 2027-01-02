"""Objections during the examination of a witness, ruled live (D-409).

Two directions, both under the Qanun-e-Shahadat Order, 1984, whose articles are copied verbatim from the
corpus into `legal/evidence/qso_examination.yaml` (never written by hand or by a model):

* The player objects to a question State counsel (or the Court) puts in chief or re-examination. Those
  questions come from the case's examination plan, each with the objection that lies against it and the
  article that decides it, so the ruling is immediate and the same for every player. Two rules depend on the
  hearing itself and are decided here: a leading question is barred in chief and re-examination only if
  the adverse party objects (Art. 137(1)), so silence lets it in; and re-examination may only explain what
  the cross-examination reached (Art. 133(3)), so the same question is proper or new matter depending on
  what the player asked.
* State counsel objects, live, to the player's own question in cross-examination, and the bench rules,
  live. Both are model turns checked here before anything reaches the player: no LEADING objection in cross
  (Art. 138), no authority outside the examination articles, citations only as [QSO-n] markers rendered
  from the records, and a ruling that says what it decides.
"""
from __future__ import annotations

import random
import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from .case_rag import CaseRag
from .models import ChiefObjectionData, ObjectionRulingData, StateObjectionData
from .witness import WitnessAccount

GROUNDS = ("LEADING", "HEARSAY", "SPECULATION", "IRRELEVANT", "ARGUMENTATIVE", "INADMISSIBLE", "BEYOND_SCOPE")
# The article each ground turns on, in evidence/qso_examination.yaml.
GROUND_ARTICLE = {"LEADING": "QSO-137", "HEARSAY": "QSO-71", "SPECULATION": "QSO-71", "IRRELEVANT": "QSO-133",
                  "ARGUMENTATIVE": "QSO-148", "INADMISSIBLE": "QSO-131", "BEYOND_SCOPE": "QSO-133"}
# INADMISSIBLE is evidence the law shuts out whatever it proves (D-429); the rule that shuts it out is the question's own.
INADMISSIBLE_ARTICLES = ("QSO-38", "QSO-39", "CRPC-162")
# An objection to the form of a question is waived once it is answered; evidence the law excludes may be objected to at any
# stage, and a court must leave it out even unasked (Lahore High Court, evidence/courtroom_law.yaml J-LATE and J-CCTV).
FORM_GROUNDS = ("LEADING", "ARGUMENTATIVE", "BEYOND_SCOPE")
# Read after "is", "was" and "not" ("The question is speculative"), so each is an adjective or a noun (D-410).
GROUND_WORDS = {"LEADING": "leading", "HEARSAY": "hearsay", "SPECULATION": "speculative",
                "IRRELEVANT": "irrelevant", "ARGUMENTATIVE": "argumentative", "INADMISSIBLE": "barred by law", "BEYOND_SCOPE": "beyond the scope of cross-examination"}
CHIEF_GROUNDS = ["LEADING", "HEARSAY", "SPECULATION", "IRRELEVANT", "ARGUMENTATIVE", "INADMISSIBLE"]
RE_GROUNDS = CHIEF_GROUNDS + ["BEYOND_SCOPE"]
# Offered to a player whose witness is being cross-examined. LEADING is there to be got wrong: Article 138 allows it.
CROSS_GROUNDS = CHIEF_GROUNDS
# The player is the one asking in cross; State counsel's grounds there never include LEADING (Art. 138).
STATE_CROSS_GROUNDS = ("HEARSAY", "SPECULATION", "IRRELEVANT", "ARGUMENTATIVE")

MARKER = re.compile(r"\[(QSO-\d+)\]")
# Any authority a model might name in its own words: an article or section number, a case citation.
NAMED_AUTHORITY = re.compile(r"(?i:\b(?:art(?:icle)?s?\.?\s*\d|sections?\s+\d|s\.\s*\d))"
                             r"|\b(?:PLD|SCMR|YLR|PCrLJ|P\.\s?Cr\.\s?L\.\s?J|CLC|MLD)\b|\b[A-Z][a-z]+ vs?\.? [A-Z]")


class ObjectionCheckError(ValueError):
    """A model's objection or ruling broke a rule; the caller decides what the hearing does instead."""


@dataclass(frozen=True)
class Article:
    id: str
    title: str
    heading: str
    text: str
    provision_id: str


@dataclass(frozen=True)
class ExamQuestion:
    id: str
    phase: str
    asked_by: str
    text: str
    flaw: str
    article: str
    why: str
    sustained: str
    overruled: str
    rephrase: str = ""
    withdraw: str = ""
    order: str = ""  # "first" opens the examination; "player" is offered to a player and never drawn by an AI counsel (D-429)
    needs_cross_topic: str = ""
    beyond_scope_why: str = ""
    draws: str = ""  # the witness facts her answer is made from when the question stands (D-412)
    rephrase_draws: str = ""  # and when counsel rephrases after a sustained objection
    value: int = 0  # how much an AI counsel wants the answer: a stronger opponent asks the best first (D-429)
    when: tuple[tuple[str, str], ...] = ()  # the case variables under which this question exists (D-429)


@dataclass(frozen=True)
class Ruling:
    outcome: str  # sustained | overruled | wrong_ground
    text: str  # what the bench says
    flaw: str  # the objection that actually lay (NONE when the question was proper)
    article: str
    why: str


def load_articles(path: Path, more: tuple[Path, ...] = ()) -> dict[str, Article]:
    """The examination articles, and beside them the rest of the courtroom's law (D-429) and a case's own (D-466), all
    verbatim from the corpus."""
    items = yaml.safe_load(path.read_text(encoding="utf-8"))["articles"]
    wider = path.with_name("courtroom_law.yaml")
    if wider.is_file():
        items = yaml.safe_load(wider.read_text(encoding="utf-8"))["provisions"] + items
    for extra in more:
        items = yaml.safe_load(extra.read_text(encoding="utf-8"))["provisions"] + items
    articles = {item["id"]: Article(item["id"], item["title"], item["heading"], item["text"], item["provision_id"]) for item in items}
    missing = set(GROUND_ARTICLE.values()) | {"QSO-136", "QSO-138", "QSO-161"}
    missing -= set(articles)
    if missing:
        raise ValueError(f"evidence articles missing: {sorted(missing)}")
    return articles


def render_markers(text: str, articles: dict[str, Article]) -> str:
    """[QSO-71] -> the article's title from the record; the model never writes a citation itself (INV-1)."""
    return MARKER.sub(lambda match: articles[match.group(1)].title, text)


class ExaminationPlan:
    def __init__(self, data: dict, articles: dict[str, Article], side: str = "prosecution") -> None:
        """`side` calls the witness: it examines in chief and re-examines, and the other side cross-examines."""
        self.articles = articles
        self.side = side
        self.other = "defence" if side == "prosecution" else "prosecution"
        self.case_id = data["case_id"]
        self.witness = data["witness"]
        self.lines = {key: data[key] for key in ("call", "sworn", "cross_invitation", "re_invitation", "step_down")}
        self.questions = {item["id"]: self._question(item) for item in data["questions"]}
        self.draw_rules = data["draw"]
        self._validate()

    @staticmethod
    def _question(item: dict) -> ExamQuestion:
        fields = {key: str(value) for key, value in item.items() if key not in {"when", "value"}}
        fields.setdefault("sustained", "")
        return ExamQuestion(**fields, value=int(item.get("value", 0)), when=tuple(sorted((item.get("when") or {}).items())))

    def examiner(self, phase: str) -> str:
        return self.other if phase == "cross" else self.side

    def add(self, questions: list[dict]) -> None:
        """More questions for the same witness, such as the defence's for a hearing the player does not defend (D-429)."""
        self.questions |= {item["id"]: self._question(item) for item in questions}
        self._validate()
        self.attach(self.account)

    def usable(self, question: ExamQuestion, variables: dict[str, str]) -> bool:
        return all(variables.get(key) == value for key, value in question.when)

    @classmethod
    def load(cls, case_dir: Path, articles: dict[str, Article], record_refs: tuple[str, ...] = ()) -> "ExaminationPlan":
        plan = cls(yaml.safe_load((case_dir / "examination.yaml").read_text(encoding="utf-8")), articles)
        plan.attach(WitnessAccount.load(case_dir, set(record_refs or CaseRag._record_refs)))
        return plan

    def attach(self, account: WitnessAccount) -> None:
        """Every planned question is answered from facts the witness's account holds (D-412)."""
        self.account = account
        for question in self.questions.values():
            if not question.draws:
                raise ValueError(f"{question.id}: a planned question names the witness facts it draws")
            account.get(question.draws)
            if question.rephrase and not question.rephrase_draws:
                raise ValueError(f"{question.id}: a rephrased question names the witness facts it draws")
            if question.rephrase_draws:
                account.get(question.rephrase_draws)

    def _validate(self) -> None:
        for question in self.questions.values():
            if question.phase not in {"chief", "cross", "re"} or question.asked_by not in {self.examiner(question.phase), "judge"}:
                raise ValueError(f"{question.id}: phase or asker not recognised")
            if question.phase == "cross" and question.flaw in {"LEADING", "BEYOND_SCOPE"}:
                raise ValueError(f"{question.id}: no {question.flaw} objection lies in cross-examination (Arts. 133, 138)")
            if question.flaw != "NONE" and question.flaw not in GROUNDS:
                raise ValueError(f"{question.id}: flaw {question.flaw} not recognised")
            if question.article not in self.articles:
                raise ValueError(f"{question.id}: article {question.article} is not in the evidence articles")
            if question.flaw == "INADMISSIBLE":
                if question.article not in INADMISSIBLE_ARTICLES or not question.sustained or not (question.rephrase or question.withdraw):
                    raise ValueError(f"{question.id}: barred evidence names the rule that bars it, a ruling and a way on")
            elif question.flaw != "NONE":
                if question.article != GROUND_ARTICLE[question.flaw]:
                    raise ValueError(f"{question.id}: {question.flaw} turns on {GROUND_ARTICLE[question.flaw]}, not {question.article}")
                if not question.sustained or not (question.rephrase or question.withdraw):
                    raise ValueError(f"{question.id}: a flawed question needs a sustained ruling and a rephrase or withdrawal")
            if question.needs_cross_topic and not (question.sustained and question.beyond_scope_why and (question.rephrase or question.withdraw)):
                raise ValueError(f"{question.id}: a scope-dependent question needs its beyond-scope ruling")
            if question.asked_by == "judge" and (question.flaw != "NONE" or question.article != "QSO-161"):
                raise ValueError(f"{question.id}: no objection lies to the Court's question (Art. 161)")
            if not question.overruled:
                raise ValueError(f"{question.id}: every question needs an overruled ruling")
        if sum(q.order == "first" for q in self.questions.values()) != 1:
            raise ValueError("exactly one question opens the examination-in-chief")
        if not any(q.phase == "re" for q in self.questions.values()):
            raise ValueError("the plan has no re-examination question")
        for level in ("low", "medium", "hard"):
            rule = self.draw_rules[level]
            pool = self._chief_pool()
            if rule["proper"] > len(pool["proper"]) or rule["flawed"] > len(pool["flawed"]) or rule["court"] > len(pool["court"]):
                raise ValueError(f"draw for {level} asks for more questions than the plan holds")

    def _chief_pool(self, variables: dict[str, str] | None = None) -> dict[str, list[ExamQuestion]]:
        chief = [q for q in self.questions.values() if q.phase == "chief" and q.order not in {"first", "player"} and self.usable(q, variables or dict(q.when))]
        return {"proper": [q for q in chief if q.flaw == "NONE" and q.asked_by == self.side],
                "flawed": [q for q in chief if q.flaw != "NONE"],
                "court": [q for q in chief if q.asked_by == "judge"]}

    def draw_chief(self, difficulty: str, seed: str, variables: dict[str, str] | None = None) -> list[str]:
        """The introduction first, then this session's questions in a shuffled order; the Court's own
        question, when drawn, comes after at least one of counsel's, as a judge would interject."""
        rng = random.Random(seed)
        rule, pool = self.draw_rules[difficulty], self._chief_pool(variables)
        first = next(q.id for q in self.questions.values() if q.order == "first")
        body = [q.id for q in rng.sample(pool["proper"], min(rule["proper"], len(pool["proper"])))
                + rng.sample(pool["flawed"], min(rule["flawed"], len(pool["flawed"])))]
        rng.shuffle(body)
        for question in rng.sample(pool["court"], min(rule["court"], len(pool["court"]))):
            body.insert(rng.randint(1, len(body)), question.id)
        return [first, *body]

    def draw_re(self, seed: str) -> str:
        return random.Random(seed + ":re").choice(sorted(q.id for q in self.questions.values() if q.phase == "re"))

    # How many questions an AI cross-examiner puts, and how many of them a better one would not have asked (D-429).
    CROSS_DRAW = {"low": (3, 2), "medium": (4, 1), "hard": (6, 1)}

    def draw_cross(self, difficulty: str, seed: str, variables: dict[str, str]) -> list[str]:
        """The AI's cross-examination of the other side's witness: a strong opponent asks what hurts most first; a weak
        one asks in no particular order and spoils more of it with questions an objection would stop."""
        rng = random.Random(seed + ":cross")
        pool = [q for q in self.questions.values() if q.phase == "cross" and self.usable(q, variables)]
        proper, flawed = [q for q in pool if q.flaw == "NONE"], [q for q in pool if q.flaw != "NONE"]
        count, spoiled = self.CROSS_DRAW[difficulty]
        chosen = sorted(proper, key=lambda q: -q.value)[:count] if difficulty == "hard" else rng.sample(proper, min(count, len(proper)))
        body = [q.id for q in sorted(chosen, key=lambda q: -q.value)] if difficulty != "low" else [q.id for q in chosen]
        for question in rng.sample(flawed, min(spoiled, len(flawed))):
            body.insert(rng.randint(1, max(1, len(body))), question.id)
        return body

    def effective(self, question: ExamQuestion, cross_topics: list[str]) -> tuple[str, str, str]:
        """The objection that lies against this question in this hearing, its article, and why."""
        if question.needs_cross_topic and question.needs_cross_topic not in cross_topics:
            return "BEYOND_SCOPE", GROUND_ARTICLE["BEYOND_SCOPE"], question.beyond_scope_why
        return question.flaw, question.article, question.why

    def rule(self, question: ExamQuestion, ground: str, cross_topics: list[str]) -> Ruling:
        if ground not in GROUNDS:
            raise ValueError("objection ground is not recognised")
        flaw, article, why = self.effective(question, cross_topics)
        if question.asked_by == "judge":
            return Ruling("overruled", question.overruled, "NONE", "QSO-161", why)
        if flaw == ground:
            return Ruling("sustained", question.sustained, flaw, article, why)
        if ground == "LEADING" and question.phase == "cross":
            return Ruling("overruled" if flaw == "NONE" else "wrong_ground", "Overruled. Leading questions may be asked in cross-examination. The witness may answer.",
                          flaw, "QSO-138" if flaw == "NONE" else article, why)
        if flaw != "NONE":
            return Ruling("wrong_ground", f"Overruled. The question is not {GROUND_WORDS[ground]}. The witness may answer.", flaw, article, why)
        return Ruling("overruled", question.overruled, "NONE", article, why)


# ---- State counsel's live objection in cross, and the bench's live ruling ------------------------------

STATE_TEMPERAMENT = {
    "medium": "Object only when the question plainly falls under one of these grounds; otherwise let the witness answer.",
    "hard": "You are a combative prosecutor who protects his witness: object whenever one of these grounds is fairly arguable, "
            "but never take a ground the question cannot bear.",
}
JUDGE_TEMPERAMENT = {
    "low": "You are a patient judge who explains each ruling plainly.",
    "medium": "You are a careful, courteous judge.",
    "hard": "You are a strict, brisk judge who wastes no words from the bench.",
}

STATE_SCREEN_SYSTEM = (
    "You are {objector} in a fictional Pakistani criminal trial used only for advocacy practice. "
    "{asker} is cross-examining your witness. Decide whether to object to QUESTION before the witness answers. "
    "In cross-examination leading questions are permitted, and cross-examination need not be confined to what the witness said "
    "in chief, so never object that a question is leading or goes beyond the examination-in-chief; questions testing the witness's "
    "credit or the conditions of what she saw are proper. You may object only on these grounds: "
    "HEARSAY: the question asks the witness what another person said or told her, to prove that it is true; "
    "SPECULATION: the question asks her to guess at something she could not have perceived, such as another person's thoughts or reasons; "
    "IRRELEVANT: the question bears on no fact in issue and not on her credit; "
    "ARGUMENTATIVE: the question is intended to insult or annoy her, or is needlessly offensive in form. "
    "{temperament} If you object, set objects true, ground to the ground, and LINE to one short sentence to the Court, "
    "for example 'Objection, my Lord; counsel is asking for hearsay.' Name no statute, article, section or case. "
    "If you do not object, set objects false, ground NONE and line empty. Return only JSON matching the supplied schema."
)

JUDGE_RULING_SYSTEM = (
    "You are the trial judge in a fictional Pakistani criminal trial used only for advocacy practice. {opponent} has objected to "
    "a question {asker_low} put in cross-examination. Rule on the objection on the law in ARTICLES only: they are verbatim "
    "provisions of the Qanun-e-Shahadat Order, 1984. Leading questions may be asked in cross-examination, cross-examination need not "
    "be confined to the facts the witness spoke to in chief, and questions testing the witness's credit are allowed. Sustain only if "
    "the question truly falls under the ground objected to. {temperament} "
    "RULING is what you say from the bench: begin with 'Sustained.' or 'Overruled.', then at most one short sentence, with no "
    "citation. REASON explains the ruling to a law student in two or three sentences; cite an article only by its marker in square "
    "brackets, such as [QSO-71], never by number in words. AUTHORITY_IDS lists the ids of the ARTICLES you rely on. Use no other "
    "authority. Return only JSON matching the supplied schema."
)


# A question counsel puts to the witness counsel called (D-429): there the rule on leading questions is the reverse of cross's.
CHIEF_SCREEN_SYSTEM = (
    "You are {objector} in a fictional Pakistani criminal trial used only for advocacy practice. {asker} is examining a witness that side called, "
    "in examination-in-chief or re-examination. Decide whether to object to QUESTION before the witness answers. You may object only on these grounds: "
    "LEADING: the question suggests the answer counsel wants on a disputed matter; introductory or undisputed matters may be led; "
    "HEARSAY: the question asks what another person said, to prove that it is true; "
    "SPECULATION: the question asks the witness to guess at something the witness could not have perceived; "
    "IRRELEVANT: the question bears on no fact in issue; "
    "ARGUMENTATIVE: the question is intended to insult or annoy, or is needlessly offensive in form. "
    "An open question that begins with who, what, when, where, how or describe is not leading. "
    "{temperament} If you object, set objects true, ground to the ground, and LINE to one short sentence to the Court, "
    "for example 'Objection, my Lord; counsel is leading his own witness.' Name no statute, article, section or case. "
    "If you do not object, set objects false, ground NONE and line empty. Return only JSON matching the supplied schema."
)
CHIEF_RULING_SYSTEM = (
    "You are the trial judge in a fictional Pakistani criminal trial used only for advocacy practice. {opponent} has objected to a question {asker_low} "
    "put to a witness that side called, in examination-in-chief or re-examination. Rule on the objection on the law in ARTICLES only: they are verbatim "
    "provisions of the Qanun-e-Shahadat Order, 1984. A leading question suggests the answer wanted; it is not allowed here on a disputed matter once "
    "objected to, but is allowed on matters that are introductory, undisputed or already proved. Sustain only if the question truly falls under the ground "
    "objected to. {temperament} "
    "RULING is what you say from the bench: begin with 'Sustained.' or 'Overruled.', then at most one short sentence, with no "
    "citation. REASON explains the ruling to a law student in two or three sentences; cite an article only by its marker in square "
    "brackets, such as [QSO-137], never by number in words. AUTHORITY_IDS lists the ids of the ARTICLES you rely on. Use no other "
    "authority. Return only JSON matching the supplied schema."
)


def speaking_parts(objector: str) -> dict[str, str]:
    """How the prompts name the two sides, by which of them objects."""
    state = objector == "prosecution"
    return {"objector": "State counsel, the prosecutor," if state else "defence counsel", "opponent": "State counsel" if state else "Defence counsel",
            "asker": "Defence counsel" if state else "State counsel", "asker_low": "defence counsel" if state else "State counsel"}


def screen_payload(question: str, stage: str = "cross-examination of the prosecution witness", english: str = "") -> dict:
    return {"question": question, "stage": stage, **({"question_in_english": english} if english else {}),
            "generation": {"temperature": 0, "num_predict": 120}}


def ruling_payload(question: str, objection: StateObjectionData | ChiefObjectionData, articles: dict[str, Article], cross: bool = True) -> dict:
    ids = sorted({GROUND_ARTICLE[objection.ground], "QSO-133"} | ({"QSO-138"} if cross else {"QSO-136", "QSO-137"}), key=lambda value: int(value.split("-")[1]))
    return {"question": question, "objection": {"ground": objection.ground, "said": objection.line},
            "articles": [{"id": key, "heading": articles[key].heading, "text": articles[key].text} for key in ids],
            "generation": {"temperature": 0, "num_predict": 260}}


def check_state_objection(data: StateObjectionData | ChiefObjectionData, cross: bool = True) -> StateObjectionData | ChiefObjectionData:
    if data.objects != (data.ground != "NONE"):
        raise ObjectionCheckError("objects and ground disagree")
    if data.objects:
        line = data.line.strip()
        if not line:
            raise ObjectionCheckError("an objection needs its line to the Court")
        if cross and re.search(r"\blead", line, re.I):
            raise ObjectionCheckError("a leading objection in cross-examination is not available (Art. 138)")
        if NAMED_AUTHORITY.search(line) or MARKER.search(line):
            raise ObjectionCheckError("State counsel's objection named an authority")
        return data.model_copy(update={"line": line})
    return data.model_copy(update={"line": ""})


def check_ruling(data: ObjectionRulingData, ground: str, articles: dict[str, Article], allowed: set[str]) -> ObjectionRulingData:
    ruling, reason = data.ruling.strip(), data.reason.strip()
    opening = "sustained" if data.sustained else "overruled"
    if not ruling.casefold().startswith(opening) or ("overrul" if data.sustained else "sustain") in ruling.casefold():
        raise ObjectionCheckError("the bench's words do not match its ruling")
    if NAMED_AUTHORITY.search(ruling) or MARKER.search(ruling):
        raise ObjectionCheckError("the bench's ruling carries a citation")
    if NAMED_AUTHORITY.search(reason):
        raise ObjectionCheckError("the reason names an authority other than by marker")
    cited = set(MARKER.findall(reason)) | set(data.authority_ids)
    if not cited <= allowed:
        raise ObjectionCheckError(f"the ruling cites outside the examination articles: {sorted(cited - allowed)}")
    if data.sustained and GROUND_ARTICLE[ground] not in cited:
        raise ObjectionCheckError("a sustained objection must rest on the article for its ground")
    return data.model_copy(update={"ruling": ruling, "reason": reason, "authority_ids": sorted(cited, key=lambda value: int(value.split("-")[1]))})
