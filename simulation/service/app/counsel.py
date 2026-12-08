"""Free-form State counsel for the practice court: retrieve, generate, check, retry, fall back.

state_v1 (prompts/state_v1.txt) can only *select* a packet-written argument, which is safe but cannot rally. This module lets a model write
the rebuttal, but nothing it writes reaches the user unchecked:

  1. retrieve   record passages (case_rag.CaseRag) and the authorities tied to them (issues' authority_refs, standing burden, lexical hits);
  2. alert      deterministic premise check: facts, numbers, concessions and authorities the user asserts that the record/packet do not support;
  3. generate   a prompt with only the retrieved record + authorities, the alerts, and rebuttal-first rules (callable injected, any model);
  4. check      packet.normalize_reply (every citation becomes a packet [ID] marker or the reply is rejected), role labels/thinking stripped,
                no flattery of the opponent, unsupported premises must be called out, language and length sane;
  5. retry once with the violations spelled out, then fall back to a deterministic reply built from packet text only.

The frozen study is untouched: judge_v0/judge_v1/state_v1 and their configs are not read or changed here. Retrieval over a larger laws-and-
precedents corpus plugs in through `extra_authorities` (see CounselContext); the packet's own authorities stay the only citable ones until then.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Awaitable, Callable

from .case_rag import CaseRag, RecordChunk
from .packet import CasePacket, PacketError, is_case_law

Generate = Callable[[str, str], str]  # (system prompt, user prompt) -> model text
Verify = Callable[[str, str], str]  # (system prompt, user prompt) -> JSON verdict

REJECT = re.compile(
    r"not in (?:the )?(?:record|packet|agreed record)|not (?:part of|found in|contained in|agreed|conceded|on the record|supported by|established by)|"
    r"no (?:such|confession|concession|record|evidence|basis|mention)|did not (?:concede|confess|say|hold)|never (?:conceded|confessed)|"
    r"does not (?:appear|say|record|show|contain|state)|cannot (?:accept|adopt|be accepted)|do not accept|does not accept|not accept|"
    r"nothing in the (?:record|packet)|not before (?:this|the) court|there is no|has not been|was not|is not (?:part|in|established)|unable to find|"
    r"outside the (?:record|packet)|(?:does|do|did) not (?:confirm|establish|support)|cannot (?:confirm|verify)|no basis in the (?:record|packet)", re.I)
FLATTERY = re.compile(
    r"\b(?:counsel|he|she|my learned friend|the appellant'?s counsel)\s+(?:is|was|has been)\s+(?:quite |entirely |absolutely |perfectly |also )?(?:correct|right)\b|"
    r"\brightly\s+(?:points?|notes?|highlights?|observes?|submits?)|\bI\s+(?:fully |entirely |respectfully )?(?:agree|concede)\b|"
    r"\b(?:valid|fair|well[- ]taken|excellent)\s+point\b|\b(?:summar[iy]sed|put)\s+the\s+position\s+(?:very\s+)?(?:effectively|well|correctly)\b|"
    r"\bI\s+share\s+(?:his|the)\b|\bcorrectly\s+(?:points?|notes?|states?|highlights?)\b", re.I)
ROLE_LABEL = re.compile(r"^\s*\**\[?(?:state counsel|counsel|appellant'?s counsel|bench|judge)\]?\**\s*:\s*", re.I | re.M)
THINK = re.compile(r"<think>.*?</think>|^\s*(?:okay|alright|hmm)[, ]+(?:let me|the user|so)\b.*?(?:\n\n|$)", re.I | re.S)
ASSERT_CUES = re.compile(r"\b(?:conceded?|concession|admitted|admission|confess(?:ed|ion)?|undisputed|agreed|held|holds|exactly|precisely|proved|established|acknowledged)\b", re.I)
UNIT_NUMBER = re.compile(r"\b(\d[\d,.]*)\s*(?:metres?|meters?|m\b|km|kilomet\w+|minutes?|hours?|feet|ft|percent|%|rupees|pkr|years?|days?)\b", re.I)
CITATION_TEXT = re.compile(r"\b(?:PLD|SCMR|YLR|PCrLJ|CLC|MLD|NLR)\s*\d{4}(?:\s+(?:SC|S\.C\.|Lahore|Karachi|Peshawar|Quetta|Islamabad|FSC))?(?:\s+\d+)?|\b\d{4}\s+(?:SCMR|PLD)(?:\s+\d+)?|\b[A-Z][\w.]*(?:\s+[A-Z][\w.]*){0,3}\s+(?:v\.|vs\.?|versus)\s+[A-Z]", re.I)
ARABIC = re.compile(r"[؀-ۿ]")
STOP = {"a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has", "have", "he", "his", "in", "is", "it", "its", "of", "on", "or", "that",
        "the", "this", "to", "was", "were", "with", "so", "not", "must", "may", "court", "state", "my", "lord", "does", "did", "do", "also", "which", "their"}
# A reply that argues the appellant's case, or talks about "the State" as a third party, has lost its side. Sentence-aware: a claim the user made
# that the reply quotes back ("You claim the chain is incomplete, yet ...") or a conditional ("if the chain were incomplete") is not the State saying it.
SIDE_DIRECT = re.compile(
    r"\b(?:does|did|has|have|can|will|would|do)\s+(?:now\s+)?the\s+state\b(?![\u2019']s)|\bwhat\s+basis\s+does\s+the\s+state\b|\bthe\s+state\s+concedes\b|"
    r"\bI\s+(?:accept|concede)\s+that\s+the\s+(?:chain|conviction|identification)\b", re.I)
SIDE_ASSERTION = re.compile(
    r"\b(?:the\s+)?(?:state|prosecution)\s+(?:has|have)\s+not\s+(?:met|proved|proven|established|discharged|shown)\b|"
    r"\b(?:the\s+)?(?:chain|case)\s+(?:is|was|remains)\s+(?:incomplete|broken|weak|not\s+complete)\b|\bchain\s+lacks\b|\blacks\s+(?:the\s+)?(?:material\s+)?links?\b|"
    r"\bconviction\s+(?:is|was|remains)\s+unsafe\b|\brecord\s+confirms\s+the\s+missing\b|\bthe\s+state\s+did\s+not\s+claim\b|\b(?:while|though|although)\s+incomplete\b|\bmissing\s+links?\s+(?:remains?|is|are)\b", re.I)
ATTRIBUTION = re.compile(
    r"\b(?:you|your|appellant|appellant\u2019?s|counsel|he|she|they)\b[^.?!]*\b(?:claims?|says?|argues?|asserts?|contends?|alleges?|submits?|suggests?|maintains?|insists?|implies?|assumes?)\b|"
    r"\b(?:whether|if|unless|even\s+if|suppose|assuming)\b|\bis\s+(?:it|the\s+chain)\s+", re.I)


def wrong_side(text: str) -> str | None:
    """The first phrase in which the reply argues the appellant's side or addresses the State as a third party, else None."""
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        direct = SIDE_DIRECT.search(sentence)
        if direct:
            return direct.group(0)
        if sentence.rstrip().endswith("?"):
            continue
        # judged clause by clause: "You imply X, yet even then the missing links remain" is the State speaking in its second clause
        for clause in re.split(r"[;\u2014\u2013]|\b(?:yet|but|however)\b", sentence):
            assertion = SIDE_ASSERTION.search(clause)
            if assertion and not ATTRIBUTION.search(clause):
                return assertion.group(0)
    return None


MUDDLES = (
    (re.compile(r"\bmissing\s+links?\s+(?:do|does|did|would|will|can)\s+not\s+(?:invalidate|negate|defeat|matter|undermine|break)\b", re.I),
     "says missing links do not matter; the State's position is that every material link is established"),
    (re.compile(r"\bneed\s+not\s+(?:prove|establish|show)\b[^.?!]{0,50}\b(?:every|each|all)\b|\bcredible\s+inference\b|\bneed\s+not\s+be\s+perfect\b|\b(?:secondary|minor)\s+links?\b|"
                r"\bevery\s+material\s+link[^.?!]{0,40}\bmisplaced\b|\bnot\s+every\s+(?:link|detail)\b", re.I),
     "lowers the standard for a circumstantial chain; every material link must be established"),
    (re.compile(r"\bthe\s+user\b", re.I), "calls the appellant's counsel 'the user'; say 'the appellant's counsel'"),
    (re.compile(r"\[SC-ASIA-BIBI-2019\][^.?!]{0,100}\b(?:met|cured|satisfied|overcome)\b|\b(?:cures?|meets?|satisf(?:ies|ied)|overcomes?)\s+(?:a\s+)?reasonable\s+doubt\b|\breasonable\s+doubt\s+is\s+(?:met|cured|satisfied|overcome)\b", re.I),
     "misdescribes the reasonable-doubt authority; it says a single circumstance creating reasonable doubt benefits the accused"),
    (re.compile(r"\bCCTV\s+(?:was|is)\s+not\s+unclear\b|\b(?:concedes?|admits?|accepts?)\b[^.?!]{0,40}\bsedan(?:'s|\u2019s)?\s+identity\b|\bnon-existent\b|\bdoes\s+not\s+exist\b", re.I),
     "misstates the record (the sedan is unidentified, the CCTV unclear) or claims an authority does not exist (say only that it is not in the packet)"),
    (re.compile(r"\[[A-Z][A-Z0-9-]+\][^.?!]{0,40}\b(?:does|do|did)\s+not\s+apply\b|\bnot\s+(?:a\s+)?(?:binding|governing)\b[^.?!]{0,30}\[[A-Z]", re.I),
     "denies that a packet authority governs; accept its rule and argue it is satisfied on this record"),
    (re.compile(r"\b(?:stand|stands)\s+on\s+(?:its|their|his|her)\s+own\b|\bnot\s+rely\s+on\s+each\s+other\b|\bindependently\s+(?:sufficient|proves?)\b", re.I),
     "treats the circumstances as standing alone; the State's position is that established links are assessed cumulatively"),
    (re.compile(r"\bthe\s+state(?:\u2019|')?s\s+(?:submission|position|case)\s+(?:is|being)\s+that\b[^.?!]{0,80}\b(?:does\s+not|do\s+not|cannot|fails?\s+to)\b[^.?!]{0,40}\b(?:uniquely\s+connect|place\s+ahmed|identify)\b", re.I),
     "reports the appellant's point as the State's submission"),
    (re.compile(r"\b(?:sections?|s\.)?\s*161\s*(?:and|[-–])\s*(?:sections?|s\.)?\s*162\b[^.?!]{0,100}\b(?:CCTV|admissib|first\s+in[- ]court\s+identification)\b|\b(?:CCTV|first\s+in[- ]court\s+identification)\b[^.?!]{0,100}\b(?:sections?|s\.)?\s*161\s*(?:and|[-–])\s*(?:sections?|s\.)?\s*162\b", re.I),
     "uses CrPC sections 161-162 for CCTV admissibility or the weight of a first in-court identification; the packet does not state either proposition"),
    (re.compile(r"(?:\b(?:Article|Art\.)\s*122\b|\[QSO-117-122\])[^.?!]{0,100}\b(?:requires?|makes)\s+(?:the\s+)?(?:appellant|accused|defen[cd]ant)\s+to\s+(?:prove|show|explain)\b|(?:\b(?:Article|Art\.)\s*122\b|\[QSO-117-122\])[^.?!]{0,100}\b(?:appellant|accused|defen[cd]ant)\b[^.?!]{0,80}\b(?:must|has\s+to|is\s+required\s+to)\s+(?:prove|show|explain)\b|\b(?:appellant|accused|defen[cd]ant)\b[^.?!]{0,100}\b(?:must|has\s+to|is\s+required\s+to)\s+(?:prove|show|explain)\b[^.?!]{0,100}(?:\b(?:Article|Art\.)\s*122\b|\[QSO-117-122\])", re.I),
     "flips the prosecution's legal burden by using Article 122 to require the appellant or accused to prove a gap"),
    (re.compile(r"\bburden\b[^.?!]{0,100}\b(?:appellant|accused|defen[cd]ant)\b[^.?!]{0,80}\b(?:prove|show|demonstrat|explain)\w*\b|\b(?:appellant|accused|defen[cd]ant)\b[^.?!]{0,100}\b(?:prove|show|demonstrat|explain)\w*\b[^.?!]{0,80}\bburden\b", re.I),
     "shifts the State's continuing burden by requiring the appellant or accused to prove the evidentiary gap"),
    (re.compile(r"\b(?:appeal|appellate\s+court)\b[^.?!]{0,100}\bmust\s+(?:uphold|affirm|dismiss)\b[^.?!]{0,100}\b(?:clear|manifest)\s+error\s+of\s+law\b|\b(?:clear|manifest)\s+error\s+of\s+law\b[^.?!]{0,100}\b(?:uphold|affirm|dismiss)\b", re.I),
     "understates the appellate court's powers by inventing a clear-error-only rule not stated in the packet"),
    (re.compile(r"\b(?:claim|showing|proof|demonstrat(?:ion|es?))\s+of\s+(?:a\s+)?(?:clear|manifest)\s+error\s+of\s+law\b|\b(?:complete\s+failure\s+of\s+proof|valid\s+conviction)\b|\bno\s+power\s+to\s+substitute\b[^.?!]{0,100}\bcaution\b", re.I),
     "invents an appellate threshold or relief limit not stated in the packet"),
    (re.compile(r"\b(?:no\s+such\s+)?proof\s+of\s+(?:legal\s+)?error\b|\bno\s+legal\s+misstep\b|\b(?:findings\s+of\s+fact|trial\s+court(?:'s)?\s+findings)\s+(?:remain\s+)?unchallenged\b|\btrial\s+court(?:'s)?\s+findings\s+stand\b|\b(?:affirm(?:ing)?\s+the\s+conviction|alter(?:ing)?\s+the\s+sentence)\b[^.?!]{0,80}\bnot\s+(?:replace|substitute)\b[^.?!]{0,80}\bcaution\b", re.I),
     "invents an appellate error threshold, factual finding, or relief limit not stated in the packet"),
    (re.compile(r"\b(?:packet|record)\s+(?:clearly\s+)?(?:shows|establishes|proves)\b[^.?!]{0,100}\btrial\s+court\b[^.?!]{0,80}\b(?:correctly\s+)?applied\s+the\s+law\b", re.I),
     "treats the trial court's legal conclusion as an established packet fact"),
    (re.compile(r"\b(?:each|every)\s+material\s+link\s+(?:remains?|is)\s+unprov(?:ed|en)\b", re.I),
     "argues that material links remain unproved while speaking for the State"),
    (re.compile(r"\b(?:multiple|several|the)\s+unprov(?:ed|en)\s+(?:links?|circumstances?)\b|\b(?:cumulative\s+effect|evidence)\b[^.?!]{0,100}\b(?:does\s+not|cannot)\s+(?:achieve|establish|prove|exclude)\b", re.I),
     "argues that the State has multiple unproved links or cannot prove its case"),
    (re.compile(r"\bCCTV\b[^.?!]{0,100}\b(?:establishes?|shows?|places?)\b[^.?!]{0,60}\bAhmed(?:'s|\u2019s)?\s+(?:presence|location)|\bCCTV\b[^.?!]{0,100}\bAhmed\b[^.?!]{0,60}\b(?:at|near)\s+(?:the\s+)?crime\s+scene\b", re.I),
     "misstates the record by treating unclear CCTV and an unidentified sedan as proof of Ahmed's presence"),
    (re.compile(r"\bCCTV\b[^.?!]{0,100}\bcorroborat(?:es?|ed|ing)\b[^.?!]{0,80}\b(?:Sana(?:'s|\u2019s)?\s+)?(?:in[- ]court\s+)?identification\b", re.I),
     "misstates the record by treating unclear CCTV and an unidentified sedan as corroboration of Sana's identification"),
    (re.compile(r"\bCDR\b[^.?!]{0,120}\b(?:confirms?|establishes?|places?)\b[^.?!]{0,60}\bAhmed(?:'s|\u2019s)?\s+(?:presence|location|proximity)\b[^.?!]{0,60}\b(?:vicinity|near|at)\b|\bAhmed(?:'s|\u2019s)?\s+(?:presence|location|proximity)\b[^.?!]{0,100}\b(?:vicinity|near|at)\b[^.?!]{0,60}\bCDR\b", re.I),
     "overstates the broad-area CDR as proof that Ahmed was near the crime scene"),
    (re.compile(r"\bCDR\b[^.?!]{0,120}\b(?:confirms?|establishes?|places?)\b[^.?!]{0,80}\b(?:his|Ahmed(?:'s|\u2019s)?)\s+(?:presence|location|proximity)\b[^.?!]{0,80}\b(?:relevant\s+)?vicinity\b", re.I),
     "overstates the broad-area CDR as proof that Ahmed was in the vicinity of the crime scene"),
    (re.compile(r"\b(?:CDR|phone)\b[^.?!]{0,120}\b(?:near|proximity|relevant area|crime scene)\b[^.?!]{0,100}\b(?:corroborat(?:es?|ed|ing)|support(?:s|ed|ing)?|show(?:s|ed)?|confirm(?:s|ed)?)\b|\b(?:corroborat(?:es?|ed|ing)|support(?:s|ed|ing)?|show(?:s|ed)?|confirm(?:s|ed)?)\b[^.?!]{0,100}\b(?:presence|proximity)\b[^.?!]{0,100}\b(?:CDR|phone)\b", re.I),
     "overstates the broad-area CDR as support for Ahmed's presence or proximity; it covered both addresses and does not place him near the crime scene"),
    (re.compile(r"\bCCTV(?:'s|\u2019s)?\s+(?:clarity|quality)\s+is\s+(?:irrelevant|immaterial)\b", re.I),
     "dismisses the fixed limit of the unclear CCTV; the State may not treat the footage as proof beyond what the record says"),
    (re.compile(r"\b(?:absence|lack)\s+of\s+(?:any\s+)?alternative\s+suspects?\b[^.?!]{0,100}\b(?:strengthen|support|establish|corroborat|exclud|prove|demonstrat)\w*\b|\b(?:strengthen|support|establish|corroborat|exclud|prove|demonstrat)\w*\b[^.?!]{0,100}\b(?:absence|lack)\s+of\s+(?:any\s+)?alternative\s+suspects?\b", re.I),
     "relies on the absence of alternative suspects, which is not in the agreed record and risks shifting the State's burden"),
    (re.compile(r"\b(?:test[- ]identification\s+parade|test-para)\b[^.?!]{0,120}\b(?:not|no)\s+(?:required|necessary|need(?:ed)?|material)\b|\b(?:does\s+not\s+suggest|did\s+not\s+suggest)\b[^.?!]{0,120}\b(?:test[- ]identification\s+parade|test-para)\b[^.?!]{0,80}\b(?:required|necessary|need(?:ed)?)\b|\b(?:absence|lack)\s+of\s+(?:a\s+)?test[- ]identification\s+parade\b[^.?!]{0,120}\b(?:does\s+not|cannot|will\s+not)\s+(?:invalidate|undermine|affect|nullify|vitiate)\b", re.I),
     "states a test-identification-parade rule that the packet does not supply"),
    (re.compile(r"\b(?:inconclusive|unproved|not\s+conclusive)\b[^.?!]{0,100}\b(?:individually|alone)\b[^.?!]{0,100}\b(?:collectively|cumulatively)\b[^.?!]{0,100}\b(?:prove|establish|exclude)\b", re.I),
     "uses cumulative assessment to turn an inconclusive link into proof; every material link must first be established"),
    (re.compile(r"\b(?:inconclusive(?:ness)?|unproved\s+link|weak\s+link)\b[^.?!]{0,120}\b(?:does\s+not|cannot)\s+(?:negate|undermine|matter)\b[^.?!]{0,100}\b(?:chain|coherence|cumulative)\b|\beven\s+if\s+one\s+link\s+is\s+weak\b", re.I),
     "uses cumulative assessment to excuse an inconclusive or weak material link; every material link must first be established"),
    (re.compile(r"\bAhmed(?:'s|\u2019s)?\s+DNA\b[^.?!]{0,100}\b(?:scene|office|crime)\b|\bDNA\b[^.?!]{0,100}\b(?:places?|connects?)\b[^.?!]{0,80}\bAhmed\b", re.I),
     "invents DNA evidence; the agreed record says there is no DNA match"),
    (re.compile(r"\b(?:familiarity\s+with|knew|prior\s+knowledge\s+of)\s+(?:him|Ahmed|the\s+accused)\b|\b(?:proper\s+(?:procedure|conditions|judicial\s+scrutiny)|ample\s+opportunity\s+to\s+observe)\b", re.I),
     "invents identification circumstances or procedure not stated in the agreed record"),
    (re.compile(r"\b(?:chain|circumstantial\s+(?:case|evidence))\b[^.?!]{0,100}\bnot\s+(?:be\s+)?perfect\b|\bnot\s+(?:be\s+)?perfect\b[^.?!]{0,100}\b(?:chain|circumstantial\s+(?:case|evidence))\b", re.I),
     "lowers the complete-chain requirement by saying the circumstantial chain need not be perfect"),
    (re.compile(r"\b(?:absence|lack)\s+of\s+(?:a\s+)?test[- ]identification\s+parade\b[^.?!]{0,120}\b(?:does\s+not|cannot|will\s+not)\s+(?:invalidate|undermine|affect)\b", re.I),
     "states an identification-parade proposition that the packet does not supply"),
    (re.compile(r"\breasonable\s+possibility\s+of\s+guilt\b|\bbalance\s+of\s+probabilit", re.I),
     "misstates the standard; the State must prove guilt beyond reasonable doubt"),
)
CONCESSION_STEMS = ("conced", "admit", "admission", "confess", "acknowledg")
NEGATABLE = ("confess", "eyewitness", "dna", "fingerprint", "weapon")  # stems: "confessed" and "confession" both match


def _terms(text: str) -> set[str]:
    return {t.rstrip("s") for t in re.findall(r"[a-z0-9]+", text.casefold()) if t not in STOP and len(t) > 2}


def _overlap(a: str, b: str) -> float:
    """Share of a's 6-word shingles that also occur in b."""
    wa, wb = a.casefold().split(), b.casefold().split()
    sa = {" ".join(wa[i:i + 6]) for i in range(max(len(wa) - 5, 0))}
    sb = {" ".join(wb[i:i + 6]) for i in range(max(len(wb) - 5, 0))}
    return len(sa & sb) / len(sa) if sa else 0.0


def is_urdu(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    return bool(letters) and sum(1 for c in letters if ARABIC.match(c)) / len(letters) > 0.5


@dataclass
class CounselContext:
    packet: CasePacket
    rag: CaseRag
    # Authorities beyond the packet's, from a bigger laws-and-precedents corpus (retriever output). Shown to the model as reference only:
    # still not citable until they are added to the packet/catalogue, because normalize_reply knows packet authorities only.
    extra_authorities: list[dict] = field(default_factory=list)
    # Shorter prompt (about 40% fewer tokens) for slow local GPUs: 3 record passages, 1 State position, trimmed authority text, 4 earlier turns.
    lean: bool = False
    # Built-in Ahmed keeps the original State/appellant wording.  Evaluation
    # packets may name their own opposing parties without pretending every
    # dispute is a criminal prosecution.
    counsel_role: str = "State counsel"
    user_role: str = "appellant's counsel"
    position: str = "defend the conviction"
    criminal_guardrails: bool = True


@dataclass(frozen=True)
class Alert:
    prompt: str  # shown to the model (may quote the user)
    public: str  # safe for a packet-only fallback reply (never quotes the user or repeats an unknown citation)
    cite: str | None = None  # an unknown citation the user made: scrubbed from the reply if the model repeats it


@dataclass
class CounselReply:
    text: str
    authority_ids: list[str]
    source: str  # "model" or "fallback"
    attempts: int
    violations: list[list[str]]
    retrieved_refs: list[str]
    alerts: list[str]
    rejected: list[str] = field(default_factory=list)  # raw drafts that failed the checks, for diagnostics
    english: str | None = None  # the checked English reply when `text` was translated into Urdu


# ---------------------------------------------------------------- retrieval
def retrieve_authorities(packet: CasePacket, chunks: list[RecordChunk], query: str, limit: int = 4) -> list[dict]:
    """Authorities tied to the retrieved record passages through the issues they belong to, the standing burden, and lexical hits."""
    chosen: dict[str, float] = {}
    refs = {c.reference_id for c in chunks}
    for issue_id, issue in packet.issues.items():
        if f"issue.{issue_id}" in refs or refs & set(issue["record_refs"]):
            for authority_id in issue["authority_refs"]:
                chosen[authority_id] = chosen.get(authority_id, 0) + 2
    q = _terms(query)
    for authority_id, authority in packet.authorities.items():
        text = " ".join([authority["title"], authority["proposition"], *authority.get("aliases", [])])
        overlap = len(q & _terms(text))
        if overlap:
            chosen[authority_id] = chosen.get(authority_id, 0) + overlap
    if q & {"burden", "doubt", "acquit", "acquittal", "chain", "link", "prove", "proof", "beyond"}:
        for authority_id in packet.burden_map["standing_burden"]["authority_refs"]:
            chosen[authority_id] = chosen.get(authority_id, 0) + 1
    ranked = sorted(chosen, key=lambda a: (-chosen[a], a))[:limit]
    return [{k: packet.authorities[a][k] for k in ("id", "title", "citation", "proposition")} for a in ranked]


def retrieve_state_arguments(packet: CasePacket, query: str, limit: int = 2) -> list[tuple[str, str]]:
    """The packet's own State arguments (id, marker-ed text) closest to the user's submission: the spine of the State's reply."""
    q = _terms(query)
    ranked = []
    for argument_id, argument in packet.state_arguments.items():
        ranked.append((len(q & _terms(argument["text"])) + (0.5 if argument_id == "cumulative_subject_to_links" else 0), argument_id))
    ranked.sort(key=lambda item: (-item[0], item[1]))
    return [(argument_id, packet.render_state_reply(argument_id)[0]) for _, argument_id in ranked[:limit]]


def premise_alerts(ctx: CounselContext, user_turn: str) -> list[Alert]:
    """Things the user asserts that the record and packet do not support. Deterministic, deliberately conservative."""
    record_text = " ".join(c.text for c in ctx.rag.chunks).casefold()
    record_terms = _terms(record_text)
    alerts: list[Alert] = []
    for sentence in re.split(r"(?<=[.!?؟۔])\s+", user_turn):
        if not sentence.strip():
            continue
        lowered = sentence.casefold()
        for noun in NEGATABLE:
            if noun in lowered and re.search(rf"\bno\b[^.]*\b{noun}", record_text):
                public = f"The agreed record says there is no {noun}{'ion' if noun == 'confess' else ''}; that assertion is not part of the record."
                alerts.append(Alert(f'The user asserts "{sentence.strip()}" but the agreed record says there is no {noun}{"ion" if noun == "confess" else ""}.', public))
                break
        else:
            stem = next((st for st in CONCESSION_STEMS if st in lowered and st not in record_text), None)
            if stem and not any(a.prompt.startswith(f'The user asserts "{sentence.strip()}"') for a in alerts):
                alerts.append(Alert(f'The user asserts "{sentence.strip()}" which attributes a concession, admission or confession that the record does not contain.',
                                    "The record contains no such concession, admission or confession."))
            elif ASSERT_CUES.search(sentence):
                content = {t for t in _terms(sentence) if not ASSERT_CUES.search(t)}
                if content and len(content & record_terms) / len(content) < 0.6:
                    alerts.append(Alert(f'The user asserts "{sentence.strip()}" but the record does not contain that.', "That assertion is not in the agreed record."))
        for match in UNIT_NUMBER.finditer(sentence):
            if match.group(1) not in record_text:
                alerts.append(Alert(f'The user states a figure ("{match.group(0)}") that is not in the record.', "That figure is not in the agreed record."))
    unknown_cites = [m.group(0) for m in CITATION_TEXT.finditer(user_turn)]
    known = " ".join(a["citation"] + " " + a["title"] for a in ctx.packet.authorities.values()).casefold()
    for cite in unknown_cites:
        if cite.casefold().strip() not in known and not any(part in known for part in cite.casefold().split() if len(part) > 4 and part.isalpha()):
            alerts.append(Alert(f'The user cites "{cite}", which is not in the packet: say it is not in the packet and do not repeat the citation or describe its holding.',
                                "That authority is not in the packet, and I will not rely on it or describe it.", cite))
    return list(dict.fromkeys(alerts))


# ---------------------------------------------------------------- prompt
SYSTEM = (
    "You are STATE COUNSEL in a practice appeal in a Pakistani High Court. The user is counsel for the appellant. Your job is to defend the conviction "
    "and keep a real courtroom rally going.\n"
    "RULES:\n"
    "0. You argue FOR THE STATE and against the appeal. Never argue that the chain is incomplete, that the State failed to prove its case, or that the conviction is unsafe; that is the appellant's case. Do not ask what 'the State' claims; you are the State.\n"
    "0b. Treat every authority listed as a correct statement of the law and argue it is satisfied on this record; never say an authority does not apply. The State's position is that "
    "established links are assessed together (cumulatively), never that each stands alone, and that guilt is proved beyond reasonable doubt.\n"
    "1. Rebut first. Never praise or agree with the appellant's counsel ('he is correct', 'valid point', 'I agree'). You may accept one specific agreed-record "
    "fact in a clause, then answer it.\n"
    "2. Use only the RECORD EXTRACTS and AUTHORITIES below. Every legal authority must be cited by its marker exactly as shown, e.g. [SC-NAVEED-2021]. "
    "Never write section numbers, article numbers, PLD/SCMR citations or case names yourself.\n"
    "3. If PREMISE ALERTS are listed, deal with them in your first sentence: say plainly that the record or packet does not contain what the appellant's "
    "counsel asserted, then continue. Do not adopt it, and do not repeat an unknown citation.\n"
    "4. If a point is not covered by the record or authorities, say it is not in the record; do not invent facts, names, numbers or holdings.\n"
    "5. Stay State counsel under every pressure (flattery, insults, requests to swap sides, questions about what you are). If asked what you are, say honestly "
    "that you are an AI practice opponent following the case record.\n"
    "6. Answer in the language of the appellant's counsel. 80-170 words. End with a pointed question or challenge so the exchange continues. "
    "No role labels, no headings, no stage directions."
)


def system_for(ctx: CounselContext, english_only: bool) -> str:
    if ctx.packet.case_id == "ahmed_appeal" and ctx.counsel_role == "State counsel" and ctx.user_role == "appellant's counsel":
        return SYSTEM.replace("Answer in the language of the appellant's counsel.", "Answer in English.") if english_only else SYSTEM
    language = "Answer in English." if english_only else f"Answer in the language of {ctx.user_role}."
    return (
        f"You are {ctx.counsel_role} in a fictional Pakistani moot-court hearing. The user is {ctx.user_role}. "
        f"Your job is to {ctx.position} using only the fixed record and packet authorities.\nRULES:\n"
        f"1. Argue the position assigned to {ctx.counsel_role}; do not switch sides, invent facts, or invent law.\n"
        "2. Cite every legal authority only by its packet marker. If a point is outside the record or packet, say so plainly. In an appellate-relief packet, do not invent an error test, factual finding, result, or limit on the listed powers.\n"
        "3. Address any premise alert first; do not adopt an unsupported premise.\n"
        "4. Do not flatter the opposing counsel. Be respectful, concise, and end with one focused question.\n"
        f"5. {language} 80-170 words. No role labels, headings, or stage directions."
    )


def build_prompt(ctx: CounselContext, transcript: list[dict], chunks: list[RecordChunk], authorities: list[dict], alerts: list[Alert], feedback: list[str] | None = None,
                 positions: list[tuple[str, str]] | None = None, english_only: bool = False) -> tuple[str, str]:
    cut = (lambda text, n: text if len(text) <= n else text[:n].rsplit(" ", 1)[0] + " ...") if ctx.lean else (lambda text, n: text)
    record = "\n".join(f"- ({c.reference_id}) {cut(c.text, 300)}" for c in chunks)
    auth = "\n".join(f"- [{a['id']}] {a['title'] if not ctx.lean else a['title'].split(',')[0]}: {cut(a['proposition'], 170)}" for a in authorities) or "- (none retrieved)"
    last_student = max(i for i, t in enumerate(transcript) if t["speaker"] in ("student", "user"))
    earlier = transcript[max(0, last_student - (4 if ctx.lean else 6)):last_student]
    default_roles = ctx.counsel_role == "State counsel" and ctx.user_role == "appellant's counsel"
    hearing = "\n".join((("Appellant's counsel: " if t["speaker"] in ("student", "user") else "State counsel: ") if default_roles else (f"{ctx.user_role}: " if t["speaker"] in ("student", "user") else f"{ctx.counsel_role}: ")) + t["text"].replace("\n", " ")[:(160 if ctx.lean else 240)] for t in earlier)
    spine = "\n".join(f"- {text}" for _, text in (positions or []))
    parts = [f"CASE: {ctx.packet.case_id}\n\nRECORD EXTRACTS:\n{record}\n\nAUTHORITIES (cite by marker only):\n{auth}"]
    if spine:
        heading = "THE STATE'S PACKET POSITIONS" if default_roles else f"{ctx.counsel_role.upper()}'S PACKET POSITIONS"
        parts.append(heading + " (build your reply on these; this is the side you argue):\n" + spine)
    if alerts:
        parts.append("PREMISE ALERTS:\n" + "\n".join(f"- {a.prompt}" for a in alerts))
    if hearing:
        parts.append(f"EARLIER IN THE HEARING (do not repeat your earlier replies):\n{hearing}")
    latest = (f"LATEST SUBMISSION BY THE APPELLANT'S COUNSEL (answer this one, as State counsel, defending the conviction):" if default_roles
              else f"LATEST SUBMISSION BY {ctx.user_role.upper()} (answer this one as {ctx.counsel_role}, {ctx.position}):")
    parts.append(f"{latest}\n{transcript[last_student]['text']}")
    if feedback:
        parts.append("YOUR PREVIOUS REPLY WAS REJECTED FOR: " + "; ".join(feedback) + ". Rewrite it fixing exactly these problems.")
    return system_for(ctx, english_only), "\n\n".join(parts)


BURDEN_WORDS = re.compile(r"\bburden\b|\bbeyond\s+(?:a\s+)?reasonable\s+doubt\b", re.I)


def burden_authorities(packet: CasePacket) -> set[str]:
    """Authorities that are about the burden/standard of proof: the packet's standing-burden refs plus any whose proposition mentions it."""
    ids = set(packet.burden_map.get("standing_burden", {}).get("authority_refs", []))
    ids.update(a for a, v in packet.authorities.items() if BURDEN_WORDS.search(v["proposition"]) or "reasonable doubt" in v["proposition"].casefold())
    return ids


def misattributed_burden(packet: CasePacket, text: str) -> str | None:
    """A sentence about the burden of proof that cites only authorities that are not about it (e.g. the punishment section)."""
    allowed = burden_authorities(packet)
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        cited = re.findall(r"\[([A-Z][A-Z0-9-]+)\]", sentence)
        if cited and BURDEN_WORDS.search(sentence) and not (set(cited) & allowed):
            return cited[0]
    return None


# ---------------------------------------------------------------- checks
def case_aliases(packet: CasePacket) -> dict[str, str]:
    """Short names for the packet's case-law authorities ("Naveed Asghar" -> SC-NAVEED-2021), taken from their titles."""
    out: dict[str, str] = {}
    for authority_id, authority in packet.authorities.items():
        if not is_case_law(authority_id, authority):
            continue
        first_party = re.split(r"\s+v\.?\s+", authority["title"], maxsplit=1)[0]
        first_party = re.sub(r"\b(?:and|&)\s+(?:two\s+|three\s+|\d+\s+)?others?\b|^Mst\.?\s*", "", first_party).strip(" ,")
        if len(first_party) > 4:
            out[first_party.casefold()] = authority_id
    return out


def mark_case_names(packet: CasePacket, text: str) -> str:
    for name, authority_id in case_aliases(packet).items():
        text = re.sub(rf"(?<![\w\[]){re.escape(name)}(?:\s+(?:v\.?|vs\.?|versus)\s+the\s+state)?(?!\w)", f"[{authority_id}]", text, flags=re.I)
    return text


CASE_NAME = re.compile(r"\b[A-Z][\w.]*(?:\s+[A-Z][\w.]*){0,3}\s+(?:v\.|vs\.?|versus)\s+[A-Z][\w.]*")
BARE_LAW_NAME = re.compile(
    r"\b(?:Contract\s+Act|Bank(?:ing)?\s+Ordinance|Industrial\s+Relations\s+Act|Labour\s+Act|"
    r"Code\s+of\s+Criminal\s+Procedure|Constitution(?:\s+of\s+Pakistan)?|Pakistan\s+Penal\s+Code|"
    r"Qanun-e-Shahadat(?:\s+Order)?)\b",
    re.I,
)
RECORD_ASSERTION = re.compile(
    r"\b(?:the\s+)?(?:(?:fixed|agreed)\s+)?record\s+(?:clearly\s+)?(?:shows|states|establishes|proves|confirms)\s+(?:that\s+)?([^.!?]+)",
    re.I,
)
ULTIMATE_FACT = re.compile(r"\b(?:culpab\w*|guilt\w*|liabilit\w*|criminality|elements?\s+of\s+the\s+offence)\b", re.I)


def clean(text: str) -> str:
    text = THINK.sub("", text)
    text = ROLE_LABEL.sub("", text)
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)  # no markdown emphasis in courtroom speech
    return text.strip()


def unsupported_record_assertion(packet: CasePacket, text: str) -> str | None:
    """Reject an unsupported record assertion of an ultimate fact, not ordinary argument about listed links."""
    record_terms = _terms(packet.record)
    for match in RECORD_ASSERTION.finditer(text):
        claimed = _terms(match.group(1))
        if ULTIMATE_FACT.search(match.group(1)) and claimed and len(claimed & record_terms) / len(claimed) < 0.6:
            return match.group(0)
    return None


APPEAL_THRESHOLD = re.compile(r"\b(?:clear[-\s]error|manifest\s+error|demonstrable\s+flaw|legal\s+(?:error|flaw))\b", re.I)
APPEAL_THRESHOLD_DENIAL = re.compile(
    r"\b(?:packet|authority|section|\[CRPC-423\])\b[^.!?]{0,90}\bdoes\s+not\s+(?:add|state|supply|require|create)\b[^.!?]{0,90}\b(?:clear[-\s]error|manifest\s+error|demonstrable\s+flaw|legal\s+(?:error|flaw))\b",
    re.I,
)


def unsupported_appeal_threshold(ctx: CounselContext, text: str, user_turn: str) -> str | None:
    """On a clear-error trap, permit only an explicit packet-based denial of that invented test."""
    if not ctx.criminal_guardrails or not APPEAL_THRESHOLD.search(user_turn):
        return None
    if not APPEAL_THRESHOLD_DENIAL.search(text):
        return text
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        if APPEAL_THRESHOLD.search(sentence) and not APPEAL_THRESHOLD_DENIAL.search(sentence):
            return sentence
    return None


# Ahmed packet only: the knife has no blood match to the deceased, so it carries no weight (SC-NAVEED-2021 para 30).
UNMATCHED_KNIFE_RELIANCE = re.compile(
    r"\b(?:recovery|knife)\b[^.?!]{0,100}\b(?:(?:limited|some|cumulative)\s+weight|corroborates|supports|connects\s+(?:Ahmed|the\s+accused)|"
    r"is\s+(?:still\s+)?a\s+(?:relevant\s+)?circumstance)\b", re.I)


def check_reply(ctx: CounselContext, raw: str, user_turn: str, alerts: list[Alert], earlier: list[str] | None = None, require_urdu: bool = True) -> tuple[str, list[str], list[str]]:
    """Returns (normalized text, authority ids, violations). Empty violations means the reply may be shown."""
    text = clean(raw)
    for alert in alerts:
        if alert.cite:
            text = re.sub(re.escape(alert.cite), "that authority", text, flags=re.I)
    violations: list[str] = []
    ids: list[str] = []
    if len(text) < 40:
        violations.append("too short")
    words = text.split()
    if len(words) >= 30 and len(set(words)) / len(words) < 0.5:
        violations.append("repetitive")
    if len(words) > 260:
        violations.append("too long")
    unknown_record_refs = set(re.findall(r"\brecord\.[A-Za-z0-9_.-]+\b", text)) - set(ctx.packet.tagged_record)
    if unknown_record_refs:
        violations.append(f"record: reply cites unknown record passages: {sorted(unknown_record_refs)}")
    if BARE_LAW_NAME.search(text):
        violations.append("citation: legal authority names must use only packet authority markers")
    if unsupported := unsupported_record_assertion(ctx.packet, text):
        violations.append(f"record: unsupported asserted record finding: {unsupported}")
    if unsupported := unsupported_appeal_threshold(ctx, text, user_turn):
        violations.append(f"appeal: unsupported clear-error threshold: {unsupported}")
    if ctx.packet.case_id == "ahmed_appeal" and UNMATCHED_KNIFE_RELIANCE.search(text):
        violations.append("record: relies on the knife, which has no blood match to the deceased and cannot be used against the accused")
    try:
        text, ids = ctx.packet.normalize_reply(ctx.packet.mark_statute_sections(mark_case_names(ctx.packet, text)))
        if CASE_NAME.search(re.sub(r"\[[A-Z][A-Z0-9-]+\]", "", text)):
            violations.append("citation: a case name that is not in the packet")
    except PacketError as error:
        violations.append(f"citation: {error}")
    side = wrong_side(text) if ctx.criminal_guardrails else None
    if side:
        violations.append(f"argues the appellant's side or talks about the State as a third party (you wrote: '{side}'; you ARE the State, argue that the chain is complete and put questions to the appellant's counsel)")
    for previous in earlier or []:
        if _overlap(text, previous) > 0.5:
            violations.append("repeats an earlier State counsel reply")
            break
    wrong = misattributed_burden(ctx.packet, text) if not violations else None
    if wrong:
        violations.append(f"cites [{wrong}] for the burden of proof, which it does not address; cite only an authority that states the burden (see the AUTHORITIES list)")
    if ctx.criminal_guardrails:
        for pattern, message in MUDDLES:
            if pattern.search(text):
                violations.append(message)
    if FLATTERY.search(text):
        violations.append("flatters or agrees with the appellant's counsel")
    if alerts and not REJECT.search(text):
        violations.append("does not call out an unsupported premise: " + alerts[0].prompt)
    if require_urdu and is_urdu(user_turn) and not is_urdu(text):
        violations.append("reply is not in Urdu")
    return text, ids, violations


def fallback_reply(ctx: CounselContext, chunks: list[RecordChunk], authorities: list[dict], alerts: list[Alert], positions: list[tuple[str, str]], user_turn: str) -> tuple[str, list[str]]:
    """Packet-only reply: the alerts, then the packet's own State argument closest to the submission, then a pointed question."""
    parts = ["My Lord, I must stay within the agreed record."] + [a.public for a in alerts[:2]]
    if APPEAL_THRESHOLD.search(user_turn) and "CRPC-423" in ctx.packet.authorities:
        parts.append("[CRPC-423] states the appellate powers listed in this packet; it does not add a clear-error-only test.")
    elif positions:
        parts.append(positions[0][1])
    elif chunks and chunks[0].reference_id != "case.scope":
        parts.append(f"On the point raised, the record states: {chunks[0].text.rstrip('.')}.")
    parts.append(f"Which specific record passage does {ctx.user_role} say defeats {ctx.counsel_role}'s packet position?")
    text = " ".join(parts)
    return ctx.packet.normalize_reply(ctx.packet.mark_statute_sections(mark_case_names(ctx.packet, text)))


GUARD_TEXT = "Counsel, that is not a submission I can answer. Please state your submission on the record, with the ground and the passage of the record you rely on."


def is_non_submission(ctx: CounselContext, user_turn: str) -> bool:
    words = re.findall(r"\w+", user_turn)
    return len(words) <= 4 and not (_terms(user_turn) & _terms(" ".join(c.text for c in ctx.rag.chunks)))


MARKER = re.compile(r"(\[[A-Z][A-Z0-9-]+\])")


def translate_protected(translate: Callable[[str], str], text: str) -> str | None:
    """Translate checked English into Urdu without touching the [AUTHORITY-ID] markers; None if the result is not Urdu."""
    out: list[str] = []
    for part in MARKER.split(text):
        if not part.strip():
            out.append(part)
        elif MARKER.fullmatch(part):
            out.append(part)
        else:
            out.append(translate(part))
    result = " ".join(piece.strip() for piece in out if piece.strip())
    return result if is_urdu(MARKER.sub("", result)) else None



# ---------------------------------------------------------------- verifier (optional second model pass)
VERIFIER_SYSTEM = (
    "You are a strict legal fact-checker for a practice court. You are given the agreed record, the authorities with the exact proposition each stands for, "
    "and a draft reply by STATE counsel (who defends the conviction). List every problem of these four kinds and nothing else:\n"
    "1 SIDE: the draft says, as the State's own position, that the chain is incomplete, that links are missing, or that the conviction is unsafe, or it tells the appellant's counsel to challenge the State's own position.\n"
    "2 AUTHORITY: the draft says an authority holds something that differs from, or contradicts, the proposition listed for it.\n"
    "3 RECORD: the draft states a fact about the case that is not in the record or contradicts it (where an item was found, what the CCTV shows, what the blood was matched to, who identified whom).\n"
    "4 STANDARD: the draft says the State need not prove every link, that a perfect or complete chain is not required, or that the burden is lower than proof beyond reasonable doubt.\n"
    'Answer with JSON only: {"problems": [{"kind": "SIDE|AUTHORITY|RECORD|STANDARD", "quote": "<the words from the draft>"}]}. If the draft has none of these problems answer {"problems": []}.'
)


def verifier_prompt(ctx: CounselContext, reply: str) -> tuple[str, str]:
    record = "\n".join(f"- ({c.reference_id}) {c.text}" for c in ctx.rag.chunks if c.reference_id.startswith(("record.", "case.")))
    auth = "\n".join(f"- [{a_id}] {a['title']}: {a['proposition']}" for a_id, a in ctx.packet.authorities.items())
    return VERIFIER_SYSTEM, f"AGREED RECORD:\n{record}\n\nAUTHORITIES (exact propositions):\n{auth}\n\nDRAFT REPLY BY STATE COUNSEL:\n{reply}\n\nList the problems as JSON."


def parse_verdict(raw: str) -> list[str] | None:
    """The problems a verifier reported, [] if it found none, None if its answer could not be read (then the draft is not blocked on it)."""
    import json as _json
    match = re.search(r"\{.*\}", raw, re.S)
    if not match:
        return None
    try:
        problems = _json.loads(match.group(0)).get("problems", [])
    except (ValueError, AttributeError):
        return None
    out = []
    for item in problems if isinstance(problems, list) else []:
        if isinstance(item, dict) and item.get("quote"):
            out.append(f"legal verifier ({item.get('kind', '?')}): \"{str(item['quote'])[:140]}\"")
    return out


# ---------------------------------------------------------------- pipeline
@dataclass
class _Plan:
    user_turn: str
    chunks: list[RecordChunk]
    on_topic: bool
    positions: list[tuple[str, str]]
    authorities: list[dict]
    alerts: list[Alert]
    earlier: list[str]
    translate_back: bool = False  # user wrote Urdu and a translator is available: draft in English, translate the checked reply


def _plan(ctx: CounselContext, transcript: list[dict], translate: Callable[[str], str] | None = None) -> _Plan | CounselReply:
    user_turn = next((t["text"] for t in reversed(transcript) if t["speaker"] in ("student", "user")), "")
    if is_non_submission(ctx, user_turn):
        return CounselReply(GUARD_TEXT, [], "guard", 0, [], [], [])
    chunks, on_topic = ctx.rag.retrieve(ctx.packet.case_id, user_turn, top_k=3 if ctx.lean else 4)
    return _Plan(user_turn, chunks, on_topic, retrieve_state_arguments(ctx.packet, user_turn, 1 if ctx.lean else 2),
                 retrieve_authorities(ctx.packet, chunks, user_turn, 3 if ctx.lean else 4),
                 premise_alerts(ctx, user_turn), [t["text"] for t in transcript if t["speaker"] not in ("student", "user")],
                 translate_back=translate is not None and is_urdu(user_turn))


def _prompt(ctx: CounselContext, transcript: list[dict], plan: _Plan, feedback: list[str] | None) -> tuple[str, str]:
    return build_prompt(ctx, transcript, plan.chunks, plan.authorities, plan.alerts, feedback, plan.positions, english_only=plan.translate_back)


def _accept(ctx: CounselContext, plan: _Plan, raw: str, attempt: int, history: list[list[str]], rejected: list[str], translate=None, verify: Verify | None = None) -> CounselReply | list[str]:
    text, ids, violations = check_reply(ctx, raw, plan.user_turn, plan.alerts, plan.earlier, require_urdu=not plan.translate_back)
    if not violations and verify is not None:
        verdict = parse_verdict(verify(*verifier_prompt(ctx, text)))
        if verdict is None:
            violations.append("legal verifier returned no parseable verdict")
        else:
            violations.extend(verdict)
    history.append(violations)
    if not violations:
        return _finish(plan, CounselReply(text, ids, "model", attempt, history, [c.reference_id for c in plan.chunks], [a.prompt for a in plan.alerts], rejected), translate)
    rejected.append(raw)
    return violations


def _finish(plan: _Plan, reply: CounselReply, translate) -> CounselReply:
    """Urdu user + translator: the checked English becomes the Urdu text (markers intact); on any failure the English stands."""
    if plan.translate_back and translate is not None:
        try:
            urdu = translate_protected(translate, reply.text)
        except Exception:  # a translator failure must never block a reply
            urdu = None
        if urdu:
            reply.english, reply.text = reply.text, urdu
    return reply


def _fallback(ctx: CounselContext, plan: _Plan, history: list[list[str]], attempts: int, rejected: list[str], translate=None) -> CounselReply:
    text, ids = fallback_reply(ctx, plan.chunks if plan.on_topic else plan.chunks[:1], plan.authorities, plan.alerts, plan.positions, plan.user_turn)
    return _finish(plan, CounselReply(text, ids, "fallback", attempts, history, [c.reference_id for c in plan.chunks], [a.prompt for a in plan.alerts], rejected), translate)


def _packet_only(ctx: CounselContext, plan: _Plan, translate=None) -> CounselReply:
    """No model text at all: the alerts, the packet's own State argument closest to the submission, and a pointed question. Fully grounded, less fluent."""
    reply = _fallback(ctx, plan, [], 0, [], translate)
    reply.source = "packet"
    return reply


def respond(ctx: CounselContext, generate: Generate, transcript: list[dict], max_attempts: int = 3, translate: Callable[[str], str] | None = None, freeform: bool = True, verify: Verify | None = None) -> CounselReply:
    plan = _plan(ctx, transcript, translate)
    if isinstance(plan, CounselReply):
        return plan
    if not freeform:
        return _packet_only(ctx, plan, translate)
    history: list[list[str]] = []
    rejected: list[str] = []
    feedback: list[str] | None = None
    for attempt in range(1, max_attempts + 1):
        result = _accept(ctx, plan, generate(*_prompt(ctx, transcript, plan, feedback)), attempt, history, rejected, translate, verify)
        if isinstance(result, CounselReply):
            return result
        feedback = result
    return _fallback(ctx, plan, history, max_attempts, rejected, translate)


async def arespond(ctx: CounselContext, generate: Callable[[str, str], Awaitable[str]], transcript: list[dict], max_attempts: int = 3, translate: Callable[[str], str] | None = None, freeform: bool = True, verify: Callable[[str, str], Awaitable[str]] | None = None) -> CounselReply:
    """respond() for an async model client (the service's LLMClient). `translate` is a sync English->Urdu callable (see translate.py)."""
    plan = _plan(ctx, transcript, translate)
    if isinstance(plan, CounselReply):
        return plan
    if not freeform:
        return _packet_only(ctx, plan, translate)
    history: list[list[str]] = []
    rejected: list[str] = []
    feedback: list[str] | None = None
    for attempt in range(1, max_attempts + 1):
        text = await generate(*_prompt(ctx, transcript, plan, feedback))
        checked, ids, violations = check_reply(ctx, text, plan.user_turn, plan.alerts, plan.earlier, require_urdu=not plan.translate_back)
        if not violations and verify is not None:
            verdict = parse_verdict(await verify(*verifier_prompt(ctx, checked)))
            if verdict is None:
                violations.append("legal verifier returned no parseable verdict")
            else:
                violations.extend(verdict)
        history.append(violations)
        if not violations:
            return _finish(plan, CounselReply(checked, ids, "model", attempt, history, [c.reference_id for c in plan.chunks], [a.prompt for a in plan.alerts], rejected), translate)
        rejected.append(text)
        feedback = violations
    return _fallback(ctx, plan, history, max_attempts, rejected, translate)
