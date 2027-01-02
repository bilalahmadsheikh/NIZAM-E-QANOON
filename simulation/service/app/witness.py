"""The witness's own account (D-412): what PW-1 can say, fact by fact, and how a question finds the facts it asks about.

The account is fixed and authored (legal/cases/<case>/witness_pw1.yaml); the model only phrases an answer from the facts
handed to it, and every fact it uses is named in record_refs, so an answer can always be traced to the account.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

KINDS = {"perception", "assertion", "hearsay", "opinion"}
EFFECTS = {"defence", "prosecution", "neutral"}
_STOP = {"a", "an", "and", "are", "be", "can", "could", "did", "do", "does", "for", "how", "i", "in", "is", "it", "of", "or",
         "the", "to", "was", "were", "what", "where", "who", "why", "you", "your", "that", "this", "me", "my", "on", "at",
         "with", "not", "isnt", "wasnt", "didnt", "have", "had", "has", "tell", "court", "please", "would", "will", "so",
         "then", "there", "about", "just", "any", "all", "from", "by", "as", "but", "if", "they", "he", "she", "him", "her",
         "his", "we", "us", "our", "been", "say", "said", "ms", "miss", "mrs", "madam", "witness", "yes", "no",
         "sir", "tariq", "sana", "kamran", "hussain", "farhan", "siddiqui", "tahir", "mehmood", "imran", "sadiq",
         "sadia", "noor", "nasir", "abbas", "waqar", "hashmi", "javed", "akhtar", "gul", "zaman"}


def terms(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", text.casefold().replace("'", ""))
    return {word for word in words if word not in _STOP and len(word) > 1}


def _stem(word: str) -> str:
    return word[:5] if len(word) > 5 else word


@dataclass(frozen=True)
class WitnessFact:
    id: str
    kind: str
    effect: str
    links: tuple[str, ...]
    terms: frozenset[str]
    text: str
    planned: bool = False
    points: int = 0            # what the fact is worth to the defence in the judgment (D-429); below nought, to the State
    finding: str = ""          # and how the judgment states it
    excluded_as: str = ""      # hearsay, opinion or barred evidence: what the judgment calls it when it leaves it out
    excluded_by: str = ""      # and the provision that shuts it out, Article 71 unless said
    when: tuple[tuple[str, str], ...] = ()  # the case variables under which the witness can say it


class WitnessAccount:
    def __init__(self, data: dict, record_refs: set[str] | None = None) -> None:
        self.witness = data["witness"]
        self.prefix = data.get("prefix", "witness")
        facts = []
        for item in data["facts"]:
            fact = WitnessFact(id=item["id"], kind=item["kind"], effect=item["effect"], links=tuple(item.get("links") or ()),
                               terms=frozenset(str(term).casefold() for term in item.get("terms") or ()), text=item["text"].strip(),
                               planned=bool(item.get("planned", False)), points=int(item.get("points", 0)), finding=str(item.get("finding", "")).strip(),
                               excluded_as=str(item.get("excluded_as", "")), excluded_by=str(item.get("excluded_by", "")),
                               when=tuple(sorted((item.get("when") or {}).items())))
            facts.append(fact)
        self.facts = {fact.id: fact for fact in facts}
        # How many open facts carry each word stem: a word most facts share says little about which one a question means.
        self._spread: dict[str, int] = {}
        for fact in facts:
            if not fact.planned:
                for stem in {_stem(word) for word in self._words(fact)}:
                    self._spread[stem] = self._spread.get(stem, 0) + 1
        if len(self.facts) != len(facts):
            raise ValueError("witness account repeats a fact id")
        for fact in facts:
            if not fact.id.startswith(self.prefix + "."):
                raise ValueError(f"{fact.id}: a fact id of this witness starts with '{self.prefix}.'")
            if fact.kind not in KINDS or fact.effect not in EFFECTS:
                raise ValueError(f"{fact.id}: kind or effect not recognised")
            if record_refs is not None and set(fact.links) - record_refs:
                raise ValueError(f"{fact.id}: links name record passages that are not in the agreed record: {sorted(set(fact.links) - record_refs)}")
            if not fact.planned and not fact.terms:
                raise ValueError(f"{fact.id}: a fact open to cross-examination needs its question terms")
            if fact.kind in {"hearsay", "opinion"} and not fact.planned:
                raise ValueError(f"{fact.id}: hearsay and opinion are said only when a planned question draws them")

    @classmethod
    def load(cls, case_dir: Path, record_refs: set[str] | None = None) -> "WitnessAccount":
        return cls(yaml.safe_load((case_dir / "witness_pw1.yaml").read_text(encoding="utf-8")), record_refs)

    def drawn(self, variables: dict[str, str]) -> "WitnessAccount":
        """The account as it stands in one hearing: only the facts whose case variables were drawn (D-429)."""
        if not any(fact.when for fact in self.facts.values()):
            return self
        narrowed = object.__new__(WitnessAccount)
        narrowed.witness, narrowed.prefix, narrowed._spread = self.witness, self.prefix, self._spread
        narrowed.facts = {key: fact for key, fact in self.facts.items() if all(variables.get(name) == value for name, value in fact.when)}
        return narrowed

    def get(self, ids: str | list[str]) -> list[WitnessFact]:
        names = ids.split() if isinstance(ids, str) else ids
        missing = [name for name in names if name not in self.facts]
        if missing:
            raise ValueError(f"witness facts not in the account: {missing}")
        return [self.facts[name] for name in names]

    def _words(self, fact: WitnessFact) -> set[str]:
        return terms(fact.text) | set(fact.terms)

    def score(self, fact: WitnessFact, question: str) -> tuple[float, int]:
        """Shared words, whole (3) or by stem (2), between the question and the fact's text and question terms: the raw
        count decides whether the fact is on the question at all, and the count weighted by how few facts share each word
        decides which fact is the question's, so "see" (in many facts) yields to "long" (in one)."""
        own = self._words(fact)
        stems = {_stem(word) for word in own}
        weighted, raw = 0.0, 0
        for word in terms(question):
            points = 3 if word in own else 2 if _stem(word) in stems else 0
            if points:
                raw += points
                weighted += points / self._spread.get(_stem(word), 1)
        return weighted, raw

    def find(self, question: str, said: list[str] | None = None, limit: int = 2) -> list[WitnessFact]:
        """The facts a free question asks about, best first; a fact she has already given ranks after one she has not,
        so a second question on the same point draws out the next thing she knows rather than the same line again."""
        said = said or []
        ranked = []
        for order, fact in enumerate(self.facts.values()):
            if fact.planned:
                continue
            weighted, raw = self.score(fact, question)
            if raw >= 3:
                ranked.append((weighted / (3 if fact.id in said else 1), -order, fact))
        ranked.sort(key=lambda item: (item[0], item[1]), reverse=True)
        return [fact for _score, _order, fact in ranked[:limit]]
