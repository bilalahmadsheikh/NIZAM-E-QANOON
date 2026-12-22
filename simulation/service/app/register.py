"""Argument register and concessions for the case diary (step 2 of obsidian-vault/raw/Courtroom-Adjudication.md).

Every argument and concession is anchored to counsel's own words:
- State counsel's replies are reviewed packet arguments, so they are registered from the packet itself (no model call).
- Counsel's own submissions are split into numbered sentences; the model only groups sentence numbers into arguments
  and names the issue. Quotes are therefore cut from the submission itself (verbatim by construction), unknown issues
  are re-filed deterministically, and any substantive sentence the model skipped is still indexed. If the model is
  unavailable, the whole turn is indexed deterministically.
- A submission engages the other side's open arguments on the same issue (plus any the model names explicitly).
- Concessions are detected from explicit phrases ("we concede", "accepts that", ...), never inferred.
- An Urdu submission (D-406) is split at ۔ ؟ ؛ too, and each sentence gets an English rendering (bilingual.py) that
  is used to file the argument, find its authorities and detect an explicit concession; the quote stays the Urdu.
"""
from __future__ import annotations

import re
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, Field

from .bilingual import is_urdu, render_english
from .llm import LLMClient, LLMUnavailable
from .models import Side
from .monitoring import ExecutionMonitor
from .packet import CasePacket, is_case_law

if TYPE_CHECKING:
    from .diary import CaseDiary

MAX_ARGUMENTS_PER_TURN = 4
MIN_SENTENCE_CHARACTERS = 40  # shorter sentences ("My lord," "Secondly,") are not arguments on their own
GENERATION = {"temperature": 0, "seed": 7, "num_predict": 160}
CONCESSION = re.compile(r"\b(?:we|i|the (?:state|appellant|prosecution|defence))\s+(?:concede|concedes|accept|accepts|admit|admits)\b"
                        r"|\b(?:it is|it's)\s+(?:conceded|admitted|accepted)\b|\baccepts? that\b|\bconcedes? that\b|\badmittedly\b", re.I)
# "unless the Court accepts that ..." asks somebody else to accept; it concedes nothing.
NOT_OWN = re.compile(r"(?:\b(?:court|bench|lordships?|judge|you|counsel|friend|witness)\s+|\b(?:unless|if|until|whether)\b[^,;:]*)$", re.I)
OTHER_PARTY = {"appellant": re.compile(r"\bthe (?:state|prosecution)\b", re.I), "state": re.compile(r"\bthe (?:appellant|defence)\b", re.I)}
DENIAL = re.compile(r"\b(?:not|never|no|cannot|can't|won't|doesn't|don't|didn't)\b", re.I)
SENTENCE = re.compile(r"[^.?!;۔؟؛]+(?:[.?!;۔؟؛]+|$)")  # ۔ ؟ ؛ end an Urdu sentence as . ? ; do
STOPWORDS = set("""a an the and or of to in on at by for with from as is are was were be been it its this that these those
not no can cannot may must should does do did any every each such than then there their his her he she they we i you
into upon over under only also both either neither more most other another first second one two""".split())


class ArgumentEntry(BaseModel):
    id: str
    side: Side
    issue_id: str
    claim: str
    quote: str
    authority_ids: list[str] = []
    turn: int
    hearing: int
    method: Literal["model", "heuristic", "packet"]
    status: Literal["unanswered", "answered"] = "unanswered"
    english: str | None = None  # an Urdu quote's checked English rendering (D-406): used to assess it, never shown as counsel's words
    answered_by: list[str] = []


class Concession(BaseModel):
    id: str
    side: Side
    issue_id: str
    quote: str
    turn: int
    hearing: int


class ExtractedArgument(BaseModel):
    sentences: list[int] = Field(min_length=1, max_length=6)
    issue_id: str = Field(max_length=40)
    responds_to: list[str] = Field(default=[], max_length=6)


class RegisterExtractionData(BaseModel):
    arguments: list[ExtractedArgument] = Field(default=[], max_length=8)


def sentence_spans(text: str) -> list[tuple[int, int]]:
    """(start, end) of each sentence in the text's own characters, trimmed of surrounding spaces."""
    spans = []
    for match in SENTENCE.finditer(text):
        start, end = match.start(), match.end()
        while start < end and text[start].isspace(): start += 1
        while end > start and text[end - 1].isspace(): end -= 1
        if end > start: spans.append((start, end))
    return spans


def _words(text: str) -> set[str]:
    return {word for word in re.findall(r"[a-z0-9]+", text.casefold()) if word not in STOPWORDS and len(word) > 2}


def _claim(quote: str) -> str:
    return quote if len(quote) <= 200 else quote[:200].rsplit(" ", 1)[0] + "…"


class ArgumentRegister:
    def __init__(self, packet: CasePacket, client: LLMClient, monitor: ExecutionMonitor, system_prompt: str, render_prompt: str | None = None) -> None:
        self.packet = packet; self.client = client; self.monitor = monitor; self.system_prompt = system_prompt
        self.render_prompt = render_prompt  # render_english_v1; None reads Urdu as before (no rendering)
        self.issue_words = {issue_id: _words(" ".join([issue["question"], *issue.get("evidentiary_limits", [])]))
                            for issue_id, issue in packet.issues.items()}
        self.state_texts = {self.packet.render_state_reply(argument_id)[0]: argument_id for argument_id in packet.state_arguments}
        self.statute_owners: dict[str, set[str]] = {}
        for authority_id, authority in packet.authorities.items():
            if is_case_law(authority_id, authority): continue  # case-law ids carry years, not section numbers
            for number in re.findall(r"\d+", authority_id): self.statute_owners.setdefault(number, set()).add(authority_id)

    # ---- deterministic helpers ------------------------------------------------------------------------------------
    def issue_for(self, text: str, authority_ids: list[str] | None = None) -> str:
        """Best-matching packet issue: identical authority set first, then vocabulary shared with the issue's question and limits."""
        words = _words(text); authorities = set(authority_ids or [])
        def score(issue_id: str) -> tuple[int, int]:
            exact = int(bool(authorities) and set(self.packet.issues[issue_id]["authority_refs"]) == authorities)
            return exact, len(words & self.issue_words[issue_id])
        return max(self.packet.issues, key=score)

    def cited_authorities(self, text: str) -> list[str]:
        """Packet authorities a text refers to: ids, aliases, report citations, or a bare section / article number
        ("section 161", "s. 423(1)", "Article 122") that belongs to exactly one statute authority in the packet."""
        numbers = set(re.findall(r"\b(?:sections?|ss?\.|articles?|arts?\.)\s*(\d+)", text, re.I))
        by_number = {next(iter(self.statute_owners[number])) for number in numbers if len(self.statute_owners.get(number, ())) == 1}
        found = []
        for authority_id, authority in self.packet.authorities.items():
            patterns = [re.escape(authority_id)] + [re.escape(alias) for alias in authority.get("aliases", [])]
            patterns += [re.escape(match.group(0)) for match in re.finditer(r"\b(?:PLD\s+\d{4}\s+SC\s+\d+|\d{4}\s+SCMR\s+\d+)\b", authority["citation"], re.I)]
            if authority_id in by_number or any(re.search(rf"(?<!\w){pattern}(?!\w)", text, re.I) for pattern in patterns): found.append(authority_id)
        return found

    def _cited(self, quote: str, english: str | None) -> list[str]:
        """Authorities named in the quote, or in its checked rendering (numbers and markers are checked equal)."""
        return list(dict.fromkeys(self.cited_authorities(quote) + (self.cited_authorities(english) if english else [])))

    @staticmethod
    def is_concession(sentence: str, side: Side | None = None) -> bool:
        match = CONCESSION.search(sentence)
        # "does not accept that", "never concedes", "cannot be admitted" are denials, not concessions.
        if not match or DENIAL.search(sentence[:match.start()]) or NOT_OWN.search(sentence[:match.start()]): return False
        # "The State accepts that ..." said by the appellant is an assertion about the other side, not a concession.
        other = OTHER_PARTY.get(side)
        return not (other and other.match(match.group(0)))

    def concessions_in(self, text: str, side: Side | None = None) -> list[str]:
        return [text[start:end] for start, end in sentence_spans(text) if self.is_concession(text[start:end], side)]

    # ---- indexing ---------------------------------------------------------------------------------------------------
    @staticmethod
    def _open_opposing(diary: "CaseDiary", side: Side) -> list[ArgumentEntry]:
        return [entry for entry in diary.arguments if entry.side != side and entry.status == "unanswered"]

    async def _model_groups(self, diary: "CaseDiary", sentences: list[str], side: Side,
                            renderings: list[str | None] | None = None) -> list[ExtractedArgument] | None:
        payload = {
            "task": "index_arguments",
            "speaking_side": side,
            "sentences": [{"n": number, "text": sentence, **({"english": renderings[number - 1]} if renderings and renderings[number - 1] else {})}
                          for number, sentence in enumerate(sentences, 1)],
            "issues": [{"id": issue_id, "question": issue["question"]} for issue_id, issue in self.packet.issues.items()],
            "open_arguments_of_other_side": [{"id": entry.id, "issue_id": entry.issue_id, "claim": entry.claim} for entry in self._open_opposing(diary, side)],
            "generation": GENERATION,
            "mandatory_action": (f"Group the numbered sentences into at most {MAX_ARGUMENTS_PER_TURN} distinct arguments. For each, return the "
                                 "sentence numbers that make it (consecutive), one listed issue id, and responds_to: ids from "
                                 "open_arguments_of_other_side that it directly answers. Skip greetings, transitions and concessions."),
        }
        try:
            result = await self.client.generate(self.system_prompt, payload, RegisterExtractionData)
            return RegisterExtractionData.model_validate(result.data).arguments
        except (LLMUnavailable, ValueError) as exc:
            self.monitor.record("register.model.failed", error=f"{type(exc).__name__}: {exc}")
            return None

    def _arguments_for(self, text: str, spans: list[tuple[int, int]], groups: list[ExtractedArgument] | None,
                       renderings: list[str | None] | None = None) -> list[tuple[str, str, list[str], str, str | None]]:
        """(quote, issue, model-named responses, method, English rendering) per argument; quotes are always slices of the
        submission, and an Urdu argument is filed by its rendering where every sentence of it has one."""
        sentence = lambda index: text[spans[index][0]:spans[index][1]]
        rendering = lambda index: renderings[index] if renderings else None
        def english(indices: list[int]) -> str | None:
            parts = [rendering(index) for index in indices]
            return " ".join(parts) if parts and all(parts) else None  # a partial rendering would misstate the argument
        conceded = lambda index: self.is_concession(sentence(index)) or bool(rendering(index) and self.is_concession(rendering(index)))
        eligible = {index for index in range(len(spans)) if len(sentence(index)) >= MIN_SENTENCE_CHARACTERS and not conceded(index)}
        used: set[int] = set(); results = []
        for group in groups or []:
            indices = sorted({number - 1 for number in group.sentences} & eligible - used)
            if not indices or indices != list(range(indices[0], indices[-1] + 1)):
                self.monitor.record("register.item.dropped", reason="no eligible consecutive sentences", sentences=group.sentences); continue
            quote = text[spans[indices[0]][0]:spans[indices[-1]][1]]; rendered = english(indices)
            issue_id = group.issue_id if group.issue_id in self.packet.issues else self.issue_for(rendered or quote, self._cited(quote, rendered))
            results.append((quote, issue_id, list(dict.fromkeys(group.responds_to)), "model", rendered)); used.update(indices)
        for index in sorted(eligible - used):  # coverage: substantive sentences the model skipped are still on record
            quote = sentence(index); rendered = english([index])
            results.append((quote, self.issue_for(rendered or quote, self._cited(quote, rendered)), [], "heuristic", rendered))
        return results[:MAX_ARGUMENTS_PER_TURN]

    async def index_turn(self, diary: "CaseDiary", turn_index: int) -> tuple[list[ArgumentEntry], list[Concession]]:
        turn = diary.turns[turn_index]
        side: Side = "state" if turn.speaker == "state_counsel" else diary.user_side
        prefix = "A" if side == "appellant" else "S"
        open_opposing = self._open_opposing(diary, side); open_ids = {entry.id for entry in open_opposing}
        if turn.speaker == "state_counsel" and turn.text in self.state_texts:
            argument_id = self.state_texts[turn.text]; authorities = list(self.packet.state_arguments[argument_id]["authority_refs"])
            spans = sentence_spans(turn.text)
            quote = next((turn.text[start:end] for start, end in spans if not self.is_concession(turn.text[start:end])), turn.text)
            found = [(quote, self.issue_for(turn.text, authorities), [], "packet", None)]
            sentences, renderings = [], None
        else:
            spans = sentence_spans(turn.text)
            sentences = [turn.text[start:end] for start, end in spans]
            renderings = (await render_english(self.client, self.render_prompt, sentences, self.monitor, diary.diary_id)
                          if self.render_prompt and sentences and is_urdu(turn.text) else None)
            groups = await self._model_groups(diary, sentences, side, renderings)
            found = self._arguments_for(turn.text, spans, groups, renderings)
            if groups is None: found = [(quote, issue_id, responds, "heuristic", rendered) for quote, issue_id, responds, _, rendered in found]
        count = sum(entry.side == side for entry in diary.arguments)
        arguments: list[ArgumentEntry] = []
        for offset, (quote, issue_id, named, method, rendered) in enumerate(found, 1):
            entry = ArgumentEntry(id=f"{prefix}-{count + offset}", side=side, issue_id=issue_id, claim=_claim(quote), quote=quote,
                                  authority_ids=authorities if method == "packet" else self._cited(quote, rendered),
                                  turn=turn_index, hearing=turn.hearing, method=method, english=rendered)
            engaged = {reference for reference in named if reference in open_ids} | {item.id for item in open_opposing if item.issue_id == issue_id}
            for answered in diary.arguments:
                if answered.id in engaged and entry.id not in answered.answered_by:
                    answered.status = "answered"; answered.answered_by.append(entry.id)
            diary.arguments.append(entry); arguments.append(entry)
        concessions = []
        conceded = [(quote, None) for quote in self.concessions_in(turn.text, side)]
        # An Urdu sentence whose checked rendering makes an explicit concession ("we accept that ...") is one too.
        conceded += [(quote, english) for quote, english in zip(sentences, renderings or [])
                     if english and self.is_concession(english, side) and quote not in {item for item, _ in conceded}]
        for quote, english in conceded:
            concession = Concession(id=f"C-{len(diary.concessions) + 1}", side=side, issue_id=self.issue_for(english or quote, self._cited(quote, english)),
                                    quote=quote, turn=turn_index, hearing=turn.hearing)
            diary.concessions.append(concession); concessions.append(concession)
        self.monitor.record("register.indexed", diary_id=diary.diary_id, turn=turn_index, side=side,
                            methods=sorted({entry.method for entry in arguments}), argument_ids=[entry.id for entry in arguments],
                            concession_ids=[item.id for item in concessions])
        return arguments, concessions


def case_memory(diary: "CaseDiary", limit: int = 30) -> dict:
    """What the judge and State counsel read about the case so far, instead of the whole raw transcript."""
    return {
        "hearing": diary.hearings[-1].number,
        "arguments": [{"id": entry.id, "side": entry.side, "issue_id": entry.issue_id, "claim": entry.claim, "status": entry.status}
                      for entry in diary.arguments[-limit:]],
        "concessions": [{"id": item.id, "side": item.side, "issue_id": item.issue_id, "quote": item.quote} for item in diary.concessions[-limit:]],
    }
