"""The trial's judgment (D-412): what the hearing put on the record decides the verdict, and the angle counsel argued
decides how the bench reads it.

The bench weighs three things the hearing itself recorded, never the wording of a closing:
  1. the witness's testimony, fact by fact (TrialState.testimony): what the defence drew out in cross helps the accused,
     what the prosecution drew out in chief and the defence let stand helps the State; hearsay and opinion are excluded
     whoever let them in (Art. 71), as a court must;
  2. the exhibits counsel inspected and put before the Court;
  3. the angles the closing argued, each found by sentence (by the model live, by cue words in the scripted demo) and
     counted only when the record supports it: an argument about identification with nothing in the testimony behind
     it moves nothing.
From these the doubt the defence raised is a number, compared with the level's thresholds: enough doubt is an
acquittal under s.265-H(1) CrPC; less is a conviction under s.302(b) PPC, the sentence life imprisonment where the
defence raised real doubt or argued mitigation, and death, submitted for confirmation under s.374 CrPC, where it did
neither. Every provision and judgment the text names comes from legal/sentencing/murder_trial.yaml, read from the corpus
(INV-1); the text itself is assembled from fixed sentences, so nothing a model writes reaches the judgment.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .witness import WitnessAccount

# What a fact of the witness's account is worth to the defence once it is in evidence, and how the judgment states it.
# Positive points raise doubt about the identification; negative points strengthen it.
FACT_FINDINGS: dict[str, tuple[int, str]] = {
    "witness.no_face": (2, "PW-1 Sana Tariq admitted that she did not see the face of the man who left the building."),
    "witness.police_statement": (2, "She accepted that the morning after, she told the police she could not see his face because the light was poor."),
    "witness.photo": (2, "She saw the accused's photograph on the television news before she identified him in court."),
    "witness.no_parade": (2, "No test identification parade was held; she pointed to the accused for the first time in the dock."),
    "witness.lighting": (1, "The street lamp at the gate was out; the only light was behind the man."),
    "witness.duration": (1, "She saw him for two or three seconds."),
    "witness.why_not_named": (1, "Although she says she knew the accused by sight, she did not name him to the police."),
    "witness.relationship": (1, "She is related by marriage to the deceased's widow, and her evidence must be read with that in mind."),
    "witness.nothing_in_hands": (1, "She saw nothing in the man's hands."),
    "witness.no_noise": (0, "She heard no shouting from the office."),
    "witness.identity_assertion": (-1, "In chief she said, in answer to a leading question the defence let stand, that the man was Ahmed Khan."),
    "witness.lighting_conceded": (-2, "In chief she said, in answer to a leading question the defence let stand, that she could see him well enough."),
    "witness.court_identification": (-1, "She identified the accused in the dock as the man she saw."),
    "witness.reliable_yes": (-1, "In re-examination she said she was sure of her identification."),
    "witness.knew_ahmed": (-1, "She had seen the accused at the deceased's office before and knew him by sight."),
    "witness.quarrel_heard": (-1, "She heard the accused and the deceased arguing about money a month before."),
}
EXCLUDED = {"hearsay": "is hearsay and is excluded from consideration", "opinion": "is her opinion and is excluded from consideration"}
EXCLUDED_WHAT = {"witness.residents_said": "her account of what Mrs. Rubina told her", "witness.motive_opinion": "her view of why the accused went to the office",
                 "witness.business_opinion": "her view of how the deceased ran his business"}

# The closing's angles: the cue words the scripted demo reads, what the record must hold for the angle to count, and
# what the angle is worth when it does.
ANGLES: dict[str, dict] = {
    "identification": {"claim": "the identification is unsafe", "label": "The identification is unsafe", "cues": r"identif|face|light|parade|161|photo|dock|first time|police statement",
                        "needs_facts": {"witness.no_face", "witness.police_statement", "witness.photo", "witness.no_parade", "witness.lighting", "witness.duration"}, "points": 2},
    "chain": {"claim": "the chain of circumstances is broken", "label": "The chain of circumstances is broken", "cues": r"chain|circumstan|cdr|tower|cctv|sedan|link|phone",
              "needs_exhibits": {"cdr", "cctv"}, "points": 2},
    "recovery": {"claim": "the recovery connects no one to the crime", "label": "The recovery connects no one", "cues": r"knife|recover|storeroom|blood|fingerprint|forensic|weapon",
                 "needs_exhibits": {"recovery"}, "points": 1},
    "motive": {"claim": "motive is not proof", "label": "Motive is not proof", "cues": r"motive|debt|dispute|money|900,000|quarrel",
               "points": 1},
    "interested_witness": {"claim": "PW-1 is an interested witness whose evidence needs independent support", "label": "An interested witness", "cues": r"related|relative|cousin|interested|widow|partisan",
                           "needs_facts": {"witness.relationship"}, "points": 1},
    "mitigation": {"claim": "the sentence should be mitigated", "label": "A plea for mitigation", "cues": r"mitigat|lenien|mercy|lesser sentence|life imprisonment|first offen|young|family depends",
                   "points": 0},
    "concession": {"claim": "the accused was at the scene", "label": "A concession that places the accused at the scene", "cues": r"self[- ]defen|provocation|he was there|was present at|admits? (?:he|that he)|accident",
                   "points": -2},
}
# How much doubt each level asks for before it acquits, and below which it would pass the death sentence.
THRESHOLDS = {"low": {"acquit": 6, "life": 3}, "medium": {"acquit": 8, "life": 4}, "hard": {"acquit": 10, "life": 5}}
# D-419: the circumstances besides the identification, named in a conviction when the defence never put their exhibit
# before the Court (so never tested them); a conviction says what carries the case, not only that the doubts fell short
UNTESTED = {"cdr": "the call data placing the accused's phone in the area of the office", "cctv": "the CCTV of the dark car",
            "recovery": "the recovery of a knife bearing human blood"}
COMPENSATION = "Rs. 500,000"  # the exercise's figure under s.544-A; a real court fixes it on the heirs' circumstances


@dataclass
class Finding:
    text: str
    effect: str  # defence | prosecution | neutral | excluded
    points: int = 0
    authority: str = ""
    source: str = "testimony"  # testimony | exhibit | closing
    by_defence: bool = True     # drawn out by the defence; False when it came from the State or the Court (D-414)
    claim: str = ""             # a closing angle the record supports: its claim, so a conviction can state it (D-419)


@dataclass
class Judgment:
    outcome: str  # acquitted | life | death
    doubt: int
    thresholds: dict
    angles: list[str]
    findings: list[Finding] = field(default_factory=list)
    paragraphs: list[str] = field(default_factory=list)
    order: str = ""
    authorities: list[str] = field(default_factory=list)


class SentencingLaw:
    def __init__(self, path: Path, articles: dict | None = None) -> None:
        self.articles = articles or {}  # the Qanun-e-Shahadat articles the courtroom already holds (evidence/qso_examination.yaml)
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        self.provisions = {item["id"]: item for item in data["provisions"]}
        self.judgments = {item["id"]: item for item in data["judgments"]}
        missing = {"PPC-302", "CRPC-265H", "CRPC-374", "CRPC-382B", "CRPC-544A"} - set(self.provisions)
        missing |= {"SC-NAVEED-2021", "SC-ASIA-BIBI-2019", "SC-RAJA-KHURRAM-2020"} - set(self.judgments)
        if missing:
            raise ValueError(f"sentencing law missing: {sorted(missing)}")

    def cite(self, authority_id: str, sub: str = "") -> str:
        """A citation as the records hold it: "section 302(b) of the Pakistan Penal Code, 1860", or a judgment's name, report
        and date of decision. `sub` is a sub-section or clause the judgment applies, written after the record's own label."""
        if authority_id in self.provisions or authority_id in self.articles:
            title = self.provisions[authority_id]["title"] if authority_id in self.provisions else self.articles[authority_id].title
            short, kind, label = re.match(r"^(.*), (section|Article) (.+)$", title).groups()
            return f"{kind} {label}{sub} of the {short}"
        item = self.judgments[authority_id]
        year, month, day = (int(part) for part in str(item["decided"]).split("-"))
        months = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
        return f"{item['title']}, {item['citation'].split(';')[0]}, decided {day} {months[month - 1]} {year}"

    def describe(self, authority_id: str) -> dict[str, str]:
        if authority_id in self.provisions:
            item = self.provisions[authority_id]
            return {"id": authority_id, "title": item["title"], "detail": item["heading"], "text": item["text"], "record_id": item["provision_id"]}
        if authority_id in self.articles:
            item = self.articles[authority_id]
            return {"id": authority_id, "title": item.title, "detail": item.heading, "text": item.text, "record_id": item.provision_id}
        item = self.judgments[authority_id]
        return {"id": authority_id, "title": item["title"], "detail": f"{item['citation']} · {item['case_no']} · decided {item['decided']}",
                "text": item["proposition"], "record_id": item["judgment_id"]}


def split_sentences(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"(?<=[.!?؟۔])\s+", text.strip()) if part.strip()]


def cue_angles(sentences: list[str]) -> dict[str, list[int]]:
    """The scripted demo's reading of a closing: each angle and the numbers (from 1) of the sentences that argue it."""
    found: dict[str, list[int]] = {}
    for number, sentence in enumerate(sentences, start=1):
        for angle, rule in ANGLES.items():
            if re.search(rule["cues"], sentence, re.I):
                found.setdefault(angle, []).append(number)
    return found


def decide(state, account: WitnessAccount, law: SentencingLaw, angles: dict[str, list[int]], statement: str = "") -> Judgment:
    """`statement` is the Court's record of the accused's examination under CrPC s.342 (D-414), already rendered."""
    facts = []
    for entry in state.testimony:
        if entry.fact_id in account.facts and entry.fact_id not in facts:
            facts.append(entry.fact_id)
    said = set(facts)
    presented = {item.id for item in state.evidence if item.presented}
    drawn_by_defence = {entry.fact_id for entry in state.testimony if entry.phase == "cross"}
    findings: list[Finding] = []
    half_points = 0  # what helps the accused but came out in chief, in re-examination or from the Court counts at half
    doubt = 0
    for fact_id in facts:
        fact = account.facts[fact_id]
        if fact.kind in EXCLUDED:
            text = f"{EXCLUDED_WHAT.get(fact_id, 'part of her evidence')} {EXCLUDED[fact.kind]}."
            findings.append(Finding(text[:1].upper() + text[1:], "excluded", 0, "QSO-71"))
            continue
        if fact_id in FACT_FINDINGS:
            points, text = FACT_FINDINGS[fact_id]
            if points > 0 and fact_id not in drawn_by_defence:
                half_points += points
                findings.append(Finding(text, "defence", points // 2, by_defence=False))
            elif points:
                findings.append(Finding(text, "defence" if points > 0 else "prosecution", points))
                doubt += points
    doubt += half_points // 2
    # A leading answer the defence let in, then broke with her own police statement: the improvement tells against her.
    # Said to be "confronted in cross-examination" only when the defence drew the contradiction out (D-414); when it came
    # from the Court or the State, the improvement still weighs against her, at half, as other help that came unasked.
    if "witness.lighting_conceded" in said and said & {"witness.police_statement", "witness.no_face"}:
        if drawn_by_defence & {"witness.police_statement", "witness.no_face"}:
            findings.append(Finding("Confronted in cross-examination, her claim in chief that she could see him well enough gave way to her own "
                                    "earlier account that she could not see his face; that improvement weighs against her reliability.", "defence", 3, "SC-NAVEED-2021"))
            doubt += 3
        else:
            findings.append(Finding("Her claim in chief that she could see him well enough gave way, later in her own evidence, to her account "
                                    "that she could not see his face; that improvement weighs against her reliability.", "defence", 1, "SC-NAVEED-2021",
                                    by_defence=False))
            doubt += 1
    for item in state.evidence:
        if item.presented:
            findings.append(Finding(f"The defence put the {item.title.lower()} before the Court: {item.summary}", "defence", 1, source="exhibit"))
            doubt += 1
    counted: list[str] = []
    for angle, sentences in angles.items():
        rule = ANGLES.get(angle)
        if rule is None or not sentences:
            continue
        supported = True
        if rule.get("needs_facts") and not (rule["needs_facts"] & said):
            supported = False
        if rule.get("needs_exhibits") and not (rule["needs_exhibits"] & presented):
            supported = False
        if rule["points"] < 0:
            findings.append(Finding(f"The closing conceded that {rule['claim']}: the defence's own submission "
                                    "placed the accused where the prosecution could not.", "prosecution", rule["points"], source="closing"))
            doubt += rule["points"]
            counted.append(angle)
        elif supported:
            if rule["points"]:
                findings.append(Finding(f"The closing argued that {rule['claim']}, and the record bears it out.", "defence", rule["points"], source="closing",
                                        claim=rule["claim"]))
                doubt += rule["points"]
            counted.append(angle)
        elif angle == "chain" and ANGLES["identification"]["needs_facts"] & said:
            # The identification is one link of the chain; the Court weighs it under its own head, and the chain's other
            # links (the call data, the CCTV) need their exhibits (D-414: "nothing supports it" read as a contradiction).
            findings.append(Finding(f"The closing argued that {rule['claim']}; beyond the identification, which the Court weighs on its own, "
                                    "nothing the defence put on the record touches the other links, so the argument adds nothing further.",
                                    "neutral", 0, source="closing"))
        else:
            findings.append(Finding(f"The closing argued that {rule['claim']}, but nothing the defence put on "
                                    "the record supports it, so the argument carries no weight.", "neutral", 0, source="closing"))
    limits = THRESHOLDS.get(state.difficulty, THRESHOLDS["medium"])
    argued_doubt = bool({"identification", "chain", "recovery", "interested_witness"} & set(counted))
    if doubt >= limits["acquit"] and argued_doubt:
        outcome = "acquitted"
    elif doubt >= limits["life"] or "mitigation" in counted:
        outcome = "life"
    else:
        outcome = "death"
    judgment = Judgment(outcome=outcome, doubt=doubt, thresholds=limits, angles=counted, findings=findings)
    _write(judgment, law, doubt >= limits["acquit"] and not argued_doubt, "mitigation" in counted, statement,
           untested=[UNTESTED[e] for e in UNTESTED if e not in presented])
    return judgment


def _write(judgment: Judgment, law: SentencingLaw, doubt_unargued: bool, mitigation: bool, statement: str = "",
           untested: list[str] | None = None) -> None:
    cite = law.cite
    paragraphs = ["The accused, Ahmed Khan, is charged with the qatl-i-amd of Bilal Hussain at his office in Lahore on the evening of "
                  "14 January 2026. There is no eyewitness to the stabbing; the prosecution rests on motive, the call data, the CCTV, "
                  "the recovery and the identification by PW-1 Sana Tariq. The burden of proving guilt beyond reasonable doubt lies on "
                  f"the prosecution throughout and never shifts ({cite('SC-RAJA-KHURRAM-2020')})."]
    for_defence = [item.text for item in judgment.findings if item.effect == "defence" and item.source != "closing" and item.by_defence]
    unasked = [item.text for item in judgment.findings if item.effect == "defence" and item.source != "closing" and not item.by_defence]
    for_state = [item.text for item in judgment.findings if item.effect == "prosecution" and item.source != "closing"]
    excluded = [item.text for item in judgment.findings if item.effect == "excluded"]
    if for_state:
        paragraphs.append("For the prosecution: " + " ".join(for_state))
    if for_defence:
        paragraphs.append("The defence established the following: " + " ".join(for_defence))
    if unasked:  # what helps the accused but came from the State's questions or the Court's own (D-414)
        paragraphs.append("The record also shows, though the defence did not draw it out: " + " ".join(unasked))
    if excluded:
        parts = [text.rstrip(".") for text in excluded]
        paragraphs.append(f"Oral evidence must be direct ({cite('QSO-71')}): " + parts[0]
                          + "".join("; " + part[:1].lower() + part[1:] for part in parts[1:]) + ".")
    if statement:
        paragraphs.append(statement)
    convicted = judgment.outcome != "acquitted"
    # D-419 (D-418 F2): a conviction never says a defence argument is "borne out" and then convicts; it says how far the
    # record supports the argument, and the reason below says what carries the case despite it
    argued = [(f"The closing argued that {item.claim}; the record supports that so far as it goes."
               if convicted and item.claim else item.text) for item in judgment.findings if item.source == "closing"]
    if argued:
        paragraphs.append(" ".join(argued))
    authorities = ["SC-RAJA-KHURRAM-2020"] + (["QSO-71"] if excluded else []) + (["CRPC-342"] if statement else [])
    if judgment.outcome == "acquitted":
        paragraphs.append("Circumstantial evidence must form a complete chain, and a missing link makes a conviction unsafe "
                          f"({cite('SC-NAVEED-2021')}). Here the identification, the one circumstance said to tie the accused to the scene, "
                          "does not survive the evidence. A single circumstance that creates reasonable doubt in a prudent mind "
                          f"entitles the accused to its benefit as of right, not as a concession ({cite('SC-ASIA-BIBI-2019')}).")
        judgment.order = ("The prosecution has failed to prove the charge beyond reasonable doubt. Extending the benefit of the doubt, the "
                          f"Court finds the accused not guilty and records his acquittal under {cite('CRPC-265H', '(1)')}. He shall be "
                          "released forthwith if not required in any other case.")
        authorities += ["SC-NAVEED-2021", "SC-ASIA-BIBI-2019", "CRPC-265H"]
    else:
        reason = ("The defence did little to test the prosecution's case, and the circumstances, taken together, satisfy the Court of guilt."
                  if judgment.doubt <= 1 else _weighed(judgment, untested or [], bool(statement))) if not doubt_unargued else (
                  "The cross-examination opened real doubts, but the closing did not ask the Court to act on them, and the Court decides "
                  "the case the defence argues.")
        paragraphs.append(reason)
        if judgment.outcome == "life":
            weighed = "that, and what was said in mitigation," if mitigation else "that"
            sentence = (f"The occurrence was unseen, and the Court weighs {weighed} in choosing the sentence. "
                        f"The accused is convicted under {cite('PPC-302', '(b)')} and sentenced to imprisonment for life as ta'zir. "
                        f"He shall pay {COMPENSATION} as compensation to the legal heirs of the deceased under {cite('CRPC-544A')}. "
                        f"The period he has spent in custody shall count towards his sentence under {cite('CRPC-382B')}.")
            authorities += ["PPC-302", "CRPC-544A", "CRPC-382B", "CRPC-265H"]
        else:
            sentence = (f"Nothing on the record moves the Court from the graver sentence. The accused is convicted under {cite('PPC-302', '(b)')} "
                        f"and sentenced to death as ta'zir. He shall pay {COMPENSATION} as compensation to the legal heirs of the deceased "
                        f"under {cite('CRPC-544A')}. Under {cite('CRPC-374')}, the proceedings shall be submitted to the High Court, and the "
                        "sentence shall not be executed unless it is confirmed.")
            authorities += ["PPC-302", "CRPC-544A", "CRPC-374", "CRPC-265H"]
        judgment.order = f"The Court finds the accused guilty and passes sentence under {cite('CRPC-265H', '(2)')}. {sentence}"
    judgment.paragraphs = paragraphs
    judgment.authorities = authorities


def _weighed(judgment: Judgment, untested: list[str], examined: bool) -> str:
    """D-419: why the Court convicts although the defence raised real doubt: what it accepts, and what carries the case.
    Before, a conviction read "the record bears it out" for the defence and then "the doubts go to the weight" (D-418 F2)."""
    on_identity = any(item.effect == "defence" and item.source == "testimony" for item in judgment.findings) or \
        "identification" in judgment.angles
    weighed = "; the doubt the defence raised is weighed in the sentence." if judgment.outcome == "life" else "."
    accepted = ("The Court accepts what the defence drew out about the identification: PW-1's evidence, standing alone, would "
                "not be safe to convict on. " if on_identity else "The Court accepts the doubts the defence raised so far as they go. ")
    if untested:
        listed = untested[0] if len(untested) == 1 else ", ".join(untested[:-1]) + " and " + untested[-1]
        return (accepted + f"But the prosecution's case does not rest on her alone. {listed[:1].upper() + listed[1:]} "
                f"{'stands' if len(untested) == 1 else 'stand'} unchallenged: the defence never put "
                f"{'it' if len(untested) == 1 else 'them'} before the Court or tested {'it' if len(untested) == 1 else 'them'}, "
                + ("and though his explanation need not be proved, a denial alone does not break a circumstance the prosecution has "
                   "proved. Taken with the motive he admits, those "
                   if examined else "and nothing in the defence's case answers them. Those ")
                + "circumstances complete a chain that satisfies the Court of guilt" + weighed)
    return (accepted + "But each circumstance the defence put before the Court leaves the others standing, and none of the doubts it "
            "raised breaks a link the prosecution's chain needs. Taken together, the circumstances satisfy the Court of guilt" + weighed)
