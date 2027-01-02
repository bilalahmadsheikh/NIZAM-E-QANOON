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
acquittal under s.265-H(1) CrPC; less is a conviction, with the lighter of the case's two sentences where the defence
raised real doubt or argued mitigation, and the graver where it did neither. What each fact, exhibit and argument is worth,
and the sentences particular to the case, are its own data (case_rules.py, D-466). Every provision and judgment the text names
comes from the case's sentencing law, read from the corpus (INV-1); the text itself is assembled from fixed sentences, so
nothing a model writes reaches the judgment.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .case_rules import DEFAULT_CASE, CaseRules, rules_for
from .witness import WitnessAccount

EXCLUDED = {"hearsay": "is hearsay and is excluded from consideration", "opinion": "is her opinion and is excluded from consideration"}


def thresholds(difficulty: str, length: str = "short", role: str = "defence", case_id: str = DEFAULT_CASE) -> dict[str, int]:
    return rules_for(case_id).thresholds(difficulty, length, role)


@dataclass
class Finding:
    text: str
    effect: str  # defence | prosecution | neutral | excluded
    points: int = 0
    authority: str = ""
    source: str = "testimony"  # testimony | exhibit | closing
    by_defence: bool = True     # drawn out by the defence; False when it came from the State or the Court (D-414)
    claim: str = ""             # a closing angle the record supports: its claim, so a conviction can state it (D-419)
    witness: str = ""           # who said it, as the witness is called: PW-1, DW-1 (D-429)
    fact_id: str = ""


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


_LAW_MARK = re.compile(r"\{([A-Z0-9-]+)((?:\([^()]{1,4}\))*)\}")


class SentencingLaw:
    def __init__(self, path: Path, articles: dict | None = None) -> None:
        self.articles = articles or {}  # the Qanun-e-Shahadat articles the courtroom already holds (evidence/qso_examination.yaml)
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        self.provisions = {item["id"]: item for item in data["provisions"]}
        self.judgments = {item["id"]: item for item in data["judgments"]}
        missing = {"CRPC-265H", "CRPC-342", "CRPC-382B"} - set(self.provisions)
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

    def render(self, text: str) -> str:
        """Each {ID} or {ID(2)} rendered from its record; an ID the records do not hold is refused (INV-1)."""
        return _LAW_MARK.sub(lambda match: self.cite(match.group(1), match.group(2) or ""), text.strip())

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


def cue_angles(sentences: list[str], table: dict[str, dict]) -> dict[str, list[int]]:
    """The scripted demo's reading of a closing: each angle and the numbers (from 1) of the sentences that argue it. `table` is
    the State's angles when the player prosecutes (D-429)."""
    found: dict[str, list[int]] = {}
    for number, sentence in enumerate(sentences, start=1):
        for angle, rule in table.items():
            if re.search(rule["cues"], sentence, re.I):
                found.setdefault(angle, []).append(number)
    return found


def worth(fact) -> tuple[int, str]:
    """What a fact is worth to the defence, and how the judgment states it, as the witness's own file has it."""
    return fact.points, fact.finding


@dataclass
class Weighed:
    findings: list[Finding]
    doubt: int
    said: set[str]
    presented: set[str]
    counted: list[str]


def open_angles(state, table: dict[str, dict]) -> dict[str, dict]:
    """The angles a closing can argue in this hearing: those about a witness who was never called are not offered."""
    called = {member.id for member in state.cast} or {"witness_01"}
    return {key: rule for key, rule in table.items() if rule.get("witness", "witness_01") in called}


def supported(rule: dict, said: set[str], presented: set[str], doubt: int, given_up: bool, tested_by: dict[str, set[str]]) -> bool:
    if rule.get("always"):
        return True
    if rule.get("needs_given_up"):
        return given_up
    if rule.get("needs_doubt"):
        return doubt > 0
    if rule.get("needs_facts") and not (rule["needs_facts"] & said):
        return False
    if rule.get("needs_exhibits"):
        tested = {exhibit for exhibit, facts in tested_by.items() if exhibit in presented or facts & said}
        return bool(rule["needs_exhibits"] & tested)
    return True


def weigh(state, accounts: dict[str, WitnessAccount], angles: dict[str, list[int]] | None = None,
          state_angles: dict[str, list[int]] | None = None, barred: set[str] = frozenset()) -> Weighed:
    """What the hearing put on the record and what it is worth, before any verdict. `barred` are facts the judgment may not
    use against the accused, because the Court never put them to him under s.342."""
    rules = rules_for(state.case_id)
    seen: list[tuple[str, str]] = []
    for entry in state.testimony:
        if entry.fact_id in accounts[entry.witness_id].facts and (entry.witness_id, entry.fact_id) not in seen:
            seen.append((entry.witness_id, entry.fact_id))
    said = {fact_id for _witness, fact_id in seen}
    presented = {item.id for item in state.evidence if item.presented}
    called = {member.id: member.called_as for member in state.cast}
    court_counts = state.role == "judge"  # before the player's own bench, what the Court drew out is on the record in full
    drawn_by_defence = {entry.fact_id for entry in state.testimony
                        if (entry.by or ("defence" if entry.phase == "cross" else "prosecution")) == "defence" or (court_counts and entry.by == "judge")}
    findings: list[Finding] = []
    half_points = 0  # what helps the accused but came out in chief, in re-examination or from the Court counts at half
    doubt = 0
    for witness_id, fact_id in seen:
        fact, label = accounts[witness_id].facts[fact_id], called.get(witness_id, "PW-1")
        if fact.kind in EXCLUDED:
            what, article = fact.excluded_as or "part of the evidence", fact.excluded_by or "QSO-71"
            why = EXCLUDED[fact.kind] if article == "QSO-71" else "is barred by law and is excluded from consideration"
            if label != "PW-1":
                why = why.replace("is her opinion", "is an opinion")
            findings.append(Finding(f"{what[:1].upper()}{what[1:]} {why}.", "excluded", 0, article, witness=label, fact_id=fact_id))
            continue
        points, text = worth(fact)
        if not text or fact_id in barred:
            continue
        if points > 0 and fact_id not in drawn_by_defence:
            half_points += points
            findings.append(Finding(text, "defence", points // 2, by_defence=False, witness=label, fact_id=fact_id))
        elif points:
            findings.append(Finding(text, "defence" if points > 0 else "prosecution", points, witness=label, fact_id=fact_id))
            doubt += points
    doubt += half_points // 2
    # A leading answer the defence let in, then broken with the witness's own police statement: the improvement tells against the State.
    # Said to be "confronted in cross-examination" only when the defence drew the contradiction out (D-414); when it came
    # from the Court or the State, the improvement still weighs against the witness, at half, as other help that came unasked.
    gave_way = rules.judgment.get("improvement")
    if gave_way and gave_way["claim"] in said and said & set(gave_way["broken_by"]):
        mine = bool(drawn_by_defence & set(gave_way["broken_by"]))
        findings.append(Finding(gave_way["confronted" if mine else "unasked"], "defence", 3 if mine else 1, gave_way["law"], by_defence=mine, witness=gave_way["witness"]))
        doubt += 3 if mine else 1
    for item in state.evidence:
        if item.presented:
            findings.append(Finding(f"The defence put the {item.title if item.title[1:2].isupper() else item.title[:1].lower() + item.title[1:]} before the Court: {item.summary}", "defence", 1, source="exhibit"))
            doubt += 1
    given_up = [member for member in state.cast if member.state == "given_up"]
    for member in given_up:
        findings.append(Finding(f"The State cited {member.called_as} {member.name}, {member.who}, and then gave the witness up; the Court may presume that the "
                                "evidence, if produced, would not have helped the party that withheld it.", "defence", 2, "QSO-129"))
        doubt += 2
    counted: list[str] = []
    elsewhere = rules.judgment.get("weighed_elsewhere")
    for angle, sentences in (angles or {}).items():
        rule = rules.angles.get(angle)
        if rule is None or not sentences:
            continue
        if rule["points"] < 0:
            findings.append(Finding(f"The closing conceded that {rule['claim']}: the defence's own submission "
                                    "placed the accused where the prosecution could not.", "prosecution", rule["points"], source="closing"))
            doubt += rule["points"]
            counted.append(angle)
        elif supported(rule, said, presented, doubt, bool(given_up), rules.tested_by):
            if rule["points"]:
                findings.append(Finding(f"The closing argued that {rule['claim']}, and the record bears it out.", "defence", rule["points"], source="closing",
                                        claim=rule["claim"]))
                doubt += rule["points"]
            counted.append(angle)
        elif elsewhere and angle == elsewhere["angle"] and rules.angles[elsewhere["head"]]["needs_facts"] & said:
            # What supports it is weighed under its own head, and the rest of the argument needs its own support (D-414:
            # "nothing supports it" read as a contradiction).
            findings.append(Finding(f"The closing argued that {rule['claim']}; {elsewhere['text']}", "neutral", 0, source="closing"))
        else:
            findings.append(Finding(f"The closing argued that {rule['claim']}, but nothing the defence put on "
                                    "the record supports it, so the argument carries no weight.", "neutral", 0, source="closing"))
    for angle, sentences in (state_angles or {}).items():
        rule = rules.state_angles.get(angle)
        if rule is None or not sentences:
            continue
        if rule["points"] > 0:
            findings.append(Finding(f"State counsel asked the Court to act on the claim that {rule['claim']}. No confession to a police officer may be proved against "
                                    "an accused person, and a case that leans on one is the weaker for it.", "defence", rule["points"], "QSO-38", source="closing"))
            doubt += rule["points"]
            counted.append(angle)
        elif supported(rule, said, presented, doubt, bool(given_up), rules.tested_by):
            findings.append(Finding(f"The State argued that {rule['claim']}, and the record supports it.", "prosecution", rule["points"], source="closing"))
            doubt += rule["points"]
            counted.append(angle)
        else:
            findings.append(Finding(f"The State argued that {rule['claim']}, but nothing it put on the record supports that.", "neutral", 0, source="closing"))
    return Weighed(findings, doubt, said, presented, counted)


def decide(state, accounts: dict[str, WitnessAccount], law: SentencingLaw, angles: dict[str, list[int]], statement: str = "",
           state_angles: dict[str, list[int]] | None = None) -> Judgment:
    """`statement` is the Court's record of the accused's examination under CrPC s.342 (D-414), already rendered."""
    rules = rules_for(state.case_id)
    weighed = weigh(state, accounts, angles, state_angles)
    doubt, counted = weighed.doubt, weighed.counted
    limits = rules.thresholds(state.difficulty, state.length, state.role)
    argued_doubt = bool(rules.doubt_angles & set(counted))
    # What the closing left unsaid: the best argument the record would have borne out, had it been made (D-429).
    within_reach = 0 if argued_doubt else max((rule["points"] for name, rule in open_angles(state, rules.angles).items() if name in rules.doubt_angles
                                               and supported(rule, weighed.said, weighed.presented, doubt, any(m.state == "given_up" for m in state.cast), rules.tested_by)), default=0)
    broken, mended = gaps(rules, weighed.said)
    gap = rules.judgment.get("gap")
    argued_gap = bool(gap) and gap["angle"] in counted
    if doubt >= limits["acquit"] and argued_doubt or broken and argued_gap:
        outcome = "acquitted"
    elif doubt >= limits["life"] or "mitigation" in counted:
        outcome = "life"
    else:
        outcome = "death"
    judgment = Judgment(outcome=outcome, doubt=doubt, thresholds=limits, angles=counted, findings=weighed.findings)
    _write(judgment, law, rules, not argued_doubt and doubt + within_reach >= limits["acquit"], "mitigation" in counted, statement,
           untested=untested(weighed, rules), examined=witnesses_examined(state),
           gap=law.render(gap["broken" if broken else "mended"].replace("{where}", (broken or mended)[0])) if argued_gap and (broken or outcome != "acquitted" and mended) else "")
    return judgment


def gaps(rules: CaseRules, said: set[str]) -> tuple[list[str], list[str]]:
    """Where the record shows that no one can say who held the thing in question (D-466): the gaps nothing fills, and those another
    fact answers. A case whose law makes one missing link enough names its links; most cases have none."""
    links = [item for item in (rules.judgment.get("gap") or {}).get("links", ()) if set(item["facts"]) <= said]
    answered = [bool(set(item["mended_by"]) & said) for item in links]
    return [item["where"] for item, ok in zip(links, answered) if not ok], [item["where"] for item, ok in zip(links, answered) if ok]


def untested(weighed: Weighed, rules: CaseRules) -> list[str]:
    return [text for key, text in rules.untested.items() if key not in weighed.presented and not (rules.tested_by[key] & weighed.said)]


def witnesses_examined(state) -> str:
    """Who gave evidence, for a hearing of more than one witness: a judgment says whom it heard."""
    heard = [member for member in state.cast if member.state == "done"]
    if len(heard) < 2:
        return ""
    listed = lambda members: ", ".join(f"{m.called_as} {m.name}, {m.who}" for m in members[:-1]) + (" and " if len(members) > 1 else "") + \
        f"{members[-1].called_as} {members[-1].name}, {members[-1].who}"
    state_side, defence_side = [m for m in heard if m.side == "prosecution"], [m for m in heard if m.side == "defence"]
    text = f"The State examined {listed(state_side)}." if state_side else ""
    return text + (f" The defence examined {listed(defence_side)}." if defence_side else "")


def burden_of_proof(law: SentencingLaw, words: dict, short: bool = False) -> tuple[str, list[str]]:
    """On whom the burden lies, and the laws that say so. A statute that lets the Court presume has its own sentence (D-466)."""
    own = words.get("burden")
    if own:
        return law.render(own["short" if short else "text"]), list(own["laws"])
    cited = law.cite("SC-RAJA-KHURRAM-2020")
    return (f"The burden of proof lies on the prosecution throughout ({cited})." if short else
            f"The burden of proving guilt beyond reasonable doubt lies on the prosecution throughout and never shifts ({cited})."), ["SC-RAJA-KHURRAM-2020"]


def _write(judgment: Judgment, law: SentencingLaw, rules: CaseRules, doubt_unargued: bool, mitigation: bool, statement: str = "",
           untested: list[str] | None = None, examined: str = "", gap: str = "") -> None:
    cite, words = law.cite, rules.judgment
    burden, burden_laws = burden_of_proof(law, words)
    paragraphs = [f"{law.render(words['charge'])} {law.render(words['rests'])} {burden}" + (f" {examined}" if examined else "")]
    for_defence = [item.text for item in judgment.findings if item.effect == "defence" and item.source != "closing" and item.by_defence]
    unasked = [item.text for item in judgment.findings if item.effect == "defence" and item.source != "closing" and not item.by_defence]
    for_state = [item.text for item in judgment.findings if item.effect == "prosecution" and item.source != "closing"]
    excluded = [item.text for item in judgment.findings if item.effect == "excluded" and item.authority in {"", "QSO-71"}]
    barred = [item for item in judgment.findings if item.effect == "excluded" and item.authority not in {"", "QSO-71"}]
    if for_state:
        paragraphs.append("For the prosecution: " + " ".join(for_state))
    # A long hearing's judgment is read out point by point, a few to a paragraph, so that it can be followed (D-429).
    for start in range(0, len(for_defence), 6):
        paragraphs.append(("The defence established the following: " if start == 0 else "It further established this: ") + " ".join(for_defence[start:start + 6]))
    if unasked:  # what helps the accused but came from the State's questions or the Court's own (D-414)
        paragraphs.append("The record also shows, though the defence did not draw it out: " + " ".join(unasked))
    if excluded:
        paragraphs.append(f"Oral evidence must be direct ({cite('QSO-71')}): " + " ".join(excluded))   # each its own sentence, as it is read out (D-434)
    for item in barred:
        paragraphs.append(f"Under {cite(item.authority)}, evidence of this kind cannot be proved against the accused. {item.text}")
    if statement:
        paragraphs.append(statement)
    convicted = judgment.outcome != "acquitted"
    # D-419 (D-418 F2): a conviction never says a defence argument is "borne out" and then convicts; it says how far the
    # record supports the argument, and the reason below says what carries the case despite it
    argued = [(f"The closing argued that {item.claim}; the record supports that so far as it goes."
               if convicted and item.claim else item.text) for item in judgment.findings if item.source == "closing"]
    if argued:
        paragraphs.append(" ".join(argued))
    authorities = burden_laws + (["QSO-71"] if excluded else []) + (["CRPC-342"] if statement else [])
    authorities += [key for key in dict.fromkeys(item.authority for item in judgment.findings) if key in law.articles and key not in authorities]
    if gap:
        paragraphs.append(gap)
        authorities += [key for key in words["gap"]["laws"] if key not in authorities]
    if judgment.outcome == "acquitted":
        paragraphs.append(law.render(words["acquittal"]))
        judgment.order = ("The prosecution has failed to prove the charge beyond reasonable doubt. Extending the benefit of the doubt, the "
                          f"Court finds the accused not guilty and records his acquittal under {cite('CRPC-265H', '(1)')}. He shall be "
                          "released forthwith if not required in any other case.")
        authorities += [key for key in words["acquittal_laws"] if key not in authorities]
    else:
        reason = ("The defence did little to test the prosecution's case, and the circumstances, taken together, satisfy the Court of guilt."
                  if judgment.doubt <= 1 else _weighed(judgment, words, untested or [], bool(statement))) if not doubt_unargued else (
                  "The cross-examination opened real doubts, but the closing did not ask the Court to act on them, and the Court decides "
                  "the case the defence argues.")
        paragraphs.append(reason)
        weighed = "that, and what was said in mitigation," if mitigation else "that"
        sentence = law.render(words["sentence"][judgment.outcome].replace("{weighed}", weighed))
        authorities += [key for key in words["sentence_laws"][judgment.outcome] if key not in authorities]
        judgment.order = f"The Court finds the accused guilty and passes sentence under {cite('CRPC-265H', '(2)')}. {sentence}"
    judgment.paragraphs = paragraphs
    judgment.authorities = authorities


def _weighed(judgment: Judgment, words: dict, untested: list[str], examined: bool) -> str:
    """D-419: why the Court convicts although the defence raised real doubt: what it accepts, and what carries the case.
    Before, a conviction read "the record bears it out" for the defence and then "the doubts go to the weight" (D-418 F2)."""
    accepts = words["accepted"]
    on_it = any(item.effect == "defence" and item.source == "testimony" and item.witness in {"", accepts["witness"]} for item in judgment.findings) or \
        accepts["angle"] in judgment.angles
    weighed = "; the doubt the defence raised is weighed in the sentence." if judgment.outcome == "life" else "."
    accepted = accepts["text"] + " " if on_it else "The Court accepts the doubts the defence raised so far as they go. "
    if untested:
        listed = untested[0] if len(untested) == 1 else ", ".join(untested[:-1]) + " and " + untested[-1]
        return (accepted + f"{words['not_alone']} {listed[:1].upper() + listed[1:]} "
                f"{'stands' if len(untested) == 1 else 'stand'} unchallenged: the defence never put "
                f"{'it' if len(untested) == 1 else 'them'} before the Court or tested {'it' if len(untested) == 1 else 'them'}, "
                + ("and though his explanation need not be proved, a denial alone does not break a circumstance the prosecution has "
                   f"proved. {words['admitted']} "
                   if examined else "and nothing in the defence's case answers them. Those ")
                + "circumstances complete a chain that satisfies the Court of guilt" + weighed)
    return (accepted + "But each circumstance the defence put before the Court leaves the others standing, and none of the doubts it "
            "raised breaks a link the prosecution's chain needs. Taken together, the circumstances satisfy the Court of guilt" + weighed)


def every_sentence(accounts, rules: CaseRules | None = None) -> tuple[list[str], list[str]]:
    """What a judgment on these accounts can hold, read from the rules and not from sampled hearings (D-434): the closings'
    sentences, each whole, and the findings, which a judgment joins sentence by sentence."""
    rules = rules or rules_for(DEFAULT_CASE)
    argued = []
    for angle in rules.angles.values():
        claim = angle["claim"]
        if angle["points"] < 0:
            argued.append(f"The closing conceded that {claim}: the defence's own submission placed the accused where the prosecution could not.")
        elif angle["points"]:
            argued += [f"The closing argued that {claim}, and the record bears it out.", f"The closing argued that {claim}; the record supports that so far as it goes.",
                       f"The closing argued that {claim}, but nothing the defence put on the record supports it, so the argument carries no weight."]
    for angle in rules.state_angles.values():
        if angle["points"] < 0:
            argued += [f"The State argued that {angle['claim']}, and the record supports it.", f"The State argued that {angle['claim']}, but nothing it put on the record supports that."]
    found = [worth(fact)[1] for account in accounts for fact in account.facts.values() if fact.kind not in EXCLUDED]
    return argued, [text for text in dict.fromkeys(found) if text]
