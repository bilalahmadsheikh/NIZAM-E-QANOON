"""User-built practice cases (the phase after step 5 of obsidian-vault/raw/Courtroom-Adjudication.md).

A lawyer or student describes a case through the guided form (or drafts the form from an uploaded case file, see
drafting.py) and the service turns it into a case packet in the same format as the reviewed Ahmed packet, so the case
diary, argument register, issue record and rule-based verdict run on it unchanged.

Boundaries:
- Authorities come only from the official catalogue (simulation/legal/authority_catalogue.yaml), or are added by the
  user with a source URL on an official government host and an explicit confirmation that they checked it.
- Facts are the user's own words, stored as tagged record passages; nothing is looked up or invented by a model.
- Every user case is labelled an unreviewed practice case: practice only, not legal advice or a prediction.
- Cases (and their hearings) live under service/runtime/ on this machine only (git-ignored); real client files are
  never sent off the machine (drafting.py refuses to use a cloud model).
- The Ahmed packet and the frozen judge_v0/judge_v1 study are untouched: built-in cases load from legal/cases/.
"""
from __future__ import annotations

import json
import re
import shutil
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Literal
from urllib.parse import urlparse
from uuid import uuid4

import yaml
from pydantic import BaseModel, Field, create_model, field_validator

from . import owners
from .packet import CasePacket, PacketError

UNREVIEWED = "Unreviewed practice case built by the user: practice only, not legal advice or a prediction of any real outcome."
# Government hosts whose pages may be cited (subdomains included). Anything else is refused.
OFFICIAL_HOSTS = ("pakistancode.gov.pk", "supremecourt.gov.pk", "lhc.gov.pk", "ihc.gov.pk", "sindhhighcourt.gov.pk",
                  "peshawarhighcourt.gov.pk", "bhc.gov.pk", "federalshariatcourt.gov.pk", "punjablaws.gov.pk",
                  "sindhlaws.gov.pk", "kpcode.kp.gov.pk", "balochistancode.gob.pk", "molaw.gov.pk", "na.gov.pk", "senate.gov.pk")
KEY = r"^[a-z][a-z0-9_]{1,30}$"
RESERVED_ISSUES = {"relief"}
RESERVED_RECORD = {"trial_finding", "state_position"}

# What each supported case type fixes: the decision rules, the authorities the rules and the standing burden rest on,
# and the burden every issue carries unless the user states it more precisely.
CASE_TYPES: dict[str, dict] = {
    "criminal_appeal_conviction": {
        "title": "Criminal appeal against conviction (section 423(1) CrPC)",
        "rules": "criminal_appeal_s423",
        "required_authorities": ["CRPC-423", "QSO-117-122", "SC-RAJA-KHURRAM-2020"],
        "standing_burden": {
            "bearer": "State",
            "rule": "The prosecution's legal burden to prove guilt beyond reasonable doubt does not shift merely because a fact is said "
                    "to be especially within the accused's knowledge.",
            "authority_refs": ["QSO-117-122", "SC-RAJA-KHURRAM-2020"],
        },
        "must_establish": "The State must prove this link beyond reasonable doubt on the record.",
        "failure_consequence": "An unproved material link leaves reasonable doubt, the benefit of which goes to the appellant.",
        "relief": {
            "question": "Which appellate disposition is legally available on the court's findings?",
            "evidentiary_limits": ["Relief must remain within the appellate powers in section 423 CrPC."],
            "authority_refs": ["CRPC-423"],
            "must_establish": "The requested disposition falls within section 423 CrPC.",
            "failure_consequence": "The court must select only a disposition authorized by the section.",
        },
    },
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _clean(value: str) -> str:
    return " ".join(value.split())


class CaseBuildError(ValueError):
    def __init__(self, errors: list[str]) -> None:
        super().__init__("; ".join(errors)); self.errors = errors


class CaseNotFound(KeyError):
    pass


# ---- the guided form -------------------------------------------------------------------------------------------------
class RecordFact(BaseModel):
    key: str = Field(pattern=KEY, description="Short name for the fact, e.g. 'cdr' or 'recovery'.")
    text: str = Field(min_length=10, max_length=1200)


class IssueInput(BaseModel):
    id: str | None = Field(default=None, pattern=KEY)
    question: str = Field(min_length=10, max_length=400)
    record_keys: list[str] = Field(min_length=1, max_length=8)
    evidentiary_limits: list[str] = Field(default=[], max_length=6)
    authority_ids: list[str] = Field(default=[], max_length=6)
    material: bool = True
    must_establish: str | None = Field(default=None, max_length=400)
    failure_consequence: str | None = Field(default=None, max_length=400)


class StateArgumentInput(BaseModel):
    issue_id: str = Field(pattern=KEY)
    text: str = Field(min_length=20, max_length=1500)
    when_to_use: str | None = Field(default=None, max_length=400)
    authority_ids: list[str] = Field(default=[], max_length=6)


class CustomAuthority(BaseModel):
    id: str | None = Field(default=None, pattern=r"^[A-Z][A-Z0-9-]{2,30}$")
    kind: Literal["statute", "judgment"]
    title: str = Field(min_length=5, max_length=200)
    citation: str = Field(min_length=3, max_length=200)
    court: str = Field(default="", max_length=120)
    proposition: str = Field(min_length=10, max_length=600)
    source_url: str = Field(max_length=500)
    aliases: list[str] = Field(default=[], max_length=6)
    user_confirmed: bool = Field(default=False, description="The user checked the text at source_url and confirms the proposition.")


class CaseForm(BaseModel):
    title: str = Field(min_length=5, max_length=120)
    case_type: Literal["criminal_appeal_conviction"] = "criminal_appeal_conviction"
    court: str = Field(default="Lahore High Court", min_length=3, max_length=120)
    appellant: str = Field(min_length=2, max_length=80)
    respondent: str = Field(default="The State", min_length=2, max_length=80)
    summary: str = Field(min_length=20, max_length=1500)
    facts: list[RecordFact] = Field(min_length=2, max_length=20)
    trial_finding: str = Field(min_length=20, max_length=1500)
    grounds: list[str] = Field(min_length=1, max_length=8)
    state_position: str = Field(min_length=20, max_length=1500)
    issues: list[IssueInput] = Field(min_length=1, max_length=6)
    state_arguments: list[StateArgumentInput] = Field(min_length=1, max_length=8)
    authority_ids: list[str] = Field(default=[], max_length=12)
    custom_authorities: list[CustomAuthority] = Field(default=[], max_length=8)
    real_case: bool = False  # the facts are a real client's: kept on this machine only
    source: Literal["form", "upload"] = "form"

    @field_validator("title", "court", "appellant", "respondent", "summary", "trial_finding", "state_position")
    @classmethod
    def single_spaced(cls, value: str) -> str:
        return _clean(value)

    @field_validator("grounds")
    @classmethod
    def grounds_text(cls, value: list[str]) -> list[str]:
        value = [_clean(item) for item in value if item.strip()]
        if not value or any(len(item) < 10 or len(item) > 600 for item in value):
            raise ValueError("each ground must be 10-600 characters")
        return value


class CaseMeta(BaseModel):
    case_id: str
    owner: str = ""   # whose device built it (D-467): a hash, never the key
    title: str
    case_type: str
    rules_id: str
    material_issues: list[str]
    review_status: str = UNREVIEWED
    real_case: bool = False
    source: str = "form"
    created_at: str
    form: CaseForm
    practice_warnings: list[str] = Field(default_factory=list)


class CaseListing(BaseModel):
    case_id: str
    title: str
    builtin: bool
    case_type: str
    review_status: str
    created_at: str | None = None


# ---- catalogue -------------------------------------------------------------------------------------------------------
def load_catalogue(path: Path) -> dict[str, dict]:
    document = yaml.safe_load(path.read_text(encoding="utf-8"))
    return {entry["id"]: entry for entry in document["authorities"]}


def official_url(url: str) -> bool:
    parsed = urlparse(url.strip())
    host = (parsed.hostname or "").casefold()
    return parsed.scheme == "https" and any(host == item or host.endswith("." + item) for item in OFFICIAL_HOSTS)


def _slug(text: str, taken: set[str], fallback: str) -> str:
    words = [word for word in re.findall(r"[a-z0-9]+", text.casefold()) if len(word) > 3][:3]
    base = ("_".join(words) or fallback)[:28]
    if not re.match(r"[a-z]", base): base = f"{fallback}_{base}"[:28]
    candidate, number = base, 2
    while candidate in taken: candidate = f"{base[:25]}_{number}"; number += 1
    return candidate


def _custom_id(authority: CustomAuthority, taken: set[str]) -> str:
    if authority.id: return authority.id
    year = re.search(r"\b(19|20)\d{2}\b", authority.citation)
    if authority.kind == "judgment":
        word = (re.findall(r"[A-Za-z]{3,}", authority.title) or ["CASE"])[0].upper()
        base = f"J-{word}-{year.group(0) if year else 'ND'}"
    else:
        act = "".join(word[0] for word in re.findall(r"[A-Za-z]+", authority.title) if word[0].isupper())[:6] or "ACT"
        numbers = re.findall(r"\d+", re.sub(r"\b(19|20)\d{2}\b", "", authority.title + " " + authority.citation))
        base = f"{act.upper()}-{numbers[0]}" if numbers else f"{act.upper()}-X"
    candidate, number = base, 2
    while candidate in taken: candidate = f"{base}-{number}"; number += 1
    return candidate


# ---- building a packet from the form ---------------------------------------------------------------------------------
def build_packet_files(form: CaseForm, catalogue: dict[str, dict], case_id: str) -> tuple[dict[str, str], list[str]]:
    """The packet files for a form, plus the material issue ids. Raises CaseBuildError listing every problem."""
    errors: list[str] = []
    case_type = CASE_TYPES[form.case_type]

    # Authorities: the case type's own, the user's catalogue picks, and user-confirmed official sources.
    authorities: dict[str, dict] = {}
    for authority_id in dict.fromkeys(case_type["required_authorities"] + form.authority_ids):
        if authority_id in catalogue: authorities[authority_id] = {**catalogue[authority_id], "origin": "catalogue"}
        else: errors.append(f"authority {authority_id} is not in the official catalogue")
    for number, custom in enumerate(form.custom_authorities, 1):
        if not custom.user_confirmed: errors.append(f"added authority {number} ({custom.title}): confirm that you checked it at its source")
        if not official_url(custom.source_url):
            errors.append(f"added authority {number} ({custom.title}): the source must be an https page on an official host ({', '.join(OFFICIAL_HOSTS[:4])}, ...)")
        authority_id = _custom_id(custom, set(authorities) | set(catalogue))
        if authority_id in authorities or authority_id in catalogue: errors.append(f"added authority {number}: id {authority_id} is already used")
        authorities[authority_id] = {"id": authority_id, "title": _clean(custom.title), "court": _clean(custom.court) or "Official source",
                                     "citation": _clean(custom.citation), "aliases": [_clean(alias) for alias in custom.aliases if alias.strip()],
                                     "source_url": custom.source_url.strip(), "proposition": _clean(custom.proposition), "kind": custom.kind,
                                     "origin": "user-confirmed"}

    # Record: the user's facts plus the trial finding, grounds and State position, each a tagged passage.
    facts: dict[str, str] = {}
    for fact in form.facts:
        if fact.key in facts or fact.key in RESERVED_RECORD or re.fullmatch(r"ground_\d+", fact.key): errors.append(f"fact name '{fact.key}' is used twice or reserved")
        facts[fact.key] = _clean(fact.text)
    record_keys = set(facts) | RESERVED_RECORD | {f"ground_{number}" for number in range(1, len(form.grounds) + 1)}

    # Issues.
    issues: list[dict] = []; burdens: dict[str, dict] = {}; material: list[str] = []; taken = set(RESERVED_ISSUES)
    for number, issue in enumerate(form.issues, 1):
        issue_id = issue.id or _slug(issue.question, taken, f"issue_{number}")
        if issue_id in taken: errors.append(f"issue {number}: id '{issue_id}' is used twice or reserved"); continue
        taken.add(issue_id)
        unknown_facts = [key for key in issue.record_keys if key not in record_keys]
        if unknown_facts: errors.append(f"issue {number} ({issue_id}) relies on facts that are not in the record: {', '.join(unknown_facts)}")
        unknown_authorities = [item for item in issue.authority_ids if item not in authorities]
        if unknown_authorities: errors.append(f"issue {number} ({issue_id}) cites authorities not chosen for this case: {', '.join(unknown_authorities)}")
        limits = [_clean(limit) for limit in issue.evidentiary_limits if limit.strip()]
        if any(len(limit) < 10 or len(limit) > 400 for limit in limits): errors.append(f"issue {number} ({issue_id}): each evidentiary limit must be 10-400 characters")
        issues.append({"id": issue_id, "question": _clean(issue.question), "evidentiary_limits": limits,
                       "record_refs": [f"record.{key}" for key in dict.fromkeys(issue.record_keys)], "authority_refs": list(dict.fromkeys(issue.authority_ids))})
        burdens[issue_id] = {"must_establish": _clean(issue.must_establish or case_type["must_establish"]),
                             "failure_consequence": _clean(issue.failure_consequence or case_type["failure_consequence"])}
        if issue.material: material.append(issue_id)
    if not material: errors.append("mark at least one issue as material: the verdict is decided on the material issues")
    relief = case_type["relief"]
    issues.append({"id": "relief", "question": relief["question"], "evidentiary_limits": relief["evidentiary_limits"],
                   "record_refs": ["record.trial_finding"], "authority_refs": relief["authority_refs"]})
    burdens["relief"] = {"must_establish": relief["must_establish"], "failure_consequence": relief["failure_consequence"]}
    issue_ids = [issue["id"] for issue in issues]

    # State arguments: the user's text, with every citation resolved to a case authority marker.
    provisional = CasePacket(case_id=case_id, version="draft", overview="", record="", issues={}, burden_map={}, authorities=authorities, state_arguments={})
    state_arguments: list[dict] = []
    questions = {issue["id"]: issue["question"] for issue in issues}
    for number, argument in enumerate(form.state_arguments, 1):
        if argument.issue_id not in questions: errors.append(f"State argument {number} answers an unknown issue '{argument.issue_id}'"); continue
        unknown = [item for item in argument.authority_ids if item not in authorities]
        if unknown: errors.append(f"State argument {number} cites authorities not chosen for this case: {', '.join(unknown)}"); continue
        try:
            text, cited = provisional.normalize_reply(provisional.mark_statute_sections(_clean(argument.text)))
        except PacketError as exc:
            errors.append(f"State argument {number}: {exc}; cite only this case's authorities (by name, section or [ID])"); continue
        refs = list(dict.fromkeys(cited + argument.authority_ids))
        text += "".join(f" [{item}]" for item in refs if item not in cited)
        when = _clean(argument.when_to_use or f"The appellant argues the issue: {questions[argument.issue_id]}")
        state_arguments.append({"id": f"s{number}_{argument.issue_id}"[:40], "when_to_use": when, "text": text, "authority_refs": refs})
    if errors: raise CaseBuildError(errors)

    version = "user-1.0.0"
    record_lines = ["# Agreed record", "", "Facts as entered by the user for this practice case. Each passage carries its reference.", "", "## Facts", ""]
    record_lines += [f"- [record.{key}] {text}" for key, text in facts.items()]
    record_lines += ["", "## Trial finding", "", f"- [record.trial_finding] {form.trial_finding}", "", "## Grounds of appeal", ""]
    record_lines += [f"- [record.ground_{number}] {ground}" for number, ground in enumerate(form.grounds, 1)]
    record_lines += ["", "## State position", "", f"- [record.state_position] {form.state_position}", ""]
    overview = "\n".join([f"# {form.title}", "", f"**{UNREVIEWED}**", "", f"- Court: {form.court}", f"- Appellant: {form.appellant}",
                          f"- Respondent: {form.respondent}", f"- Case type: {case_type['title']}", "", form.summary, ""])
    dump = lambda document: yaml.safe_dump(document, sort_keys=False, allow_unicode=True, width=120)
    files = {
        "overview.md": overview,
        "agreed_record.md": "\n".join(record_lines),
        "disputed_issues.yaml": dump({"case_id": case_id, "version": version, "issues": issues, "state_arguments": state_arguments,
                                      "round_issues": {round_id: issue_ids for round_id in ("opening", "grounds", "bench", "response_rebuttal", "closing_order")}}),
        "burden_map.yaml": dump({"case_id": case_id, "version": version, "standing_burden": case_type["standing_burden"], "issues": burdens}),
        "authorities.yaml": dump({"case_id": case_id, "version": version, "access_date": _now()[:10], "authorities": list(authorities.values())}),
        "reviewer_signoff.md": "\n".join(["# Legal reviewer sign-off", "", "**Status: UNREVIEWED PRACTICE CASE**", "", UNREVIEWED, "",
                                          "- Approved for baseline measurement: No", ""]),
    }
    return files, material


def practice_warnings(form: CaseForm) -> list[str]:
    """Teaching-quality checks, deliberately warnings rather than legal validation or a fake approval gate."""
    warnings = []
    if len(form.state_arguments) < 5:
        warnings.append("The opposing side has fewer than five approved submissions; a five-round hearing may repeat an argument.")
    if len(form.facts) < 5:
        warnings.append("The agreed record has fewer than five facts; add both helpful and harmful facts for each side.")
    if len(form.issues) < 2:
        warnings.append("Only one disputed issue is supplied; add a second genuinely contested issue for a fuller moot.")
    if len(form.authority_ids) + len(form.custom_authorities) < 2:
        warnings.append("Use at least two packet authorities so students can practise authority selection and distinction.")
    return warnings


# ---- per-case engines and the library ---------------------------------------------------------------------------------
def state_reply_schema(packet: CasePacket) -> type[BaseModel]:
    """State counsel picks one of this case's own arguments; the server renders its text (as in the study)."""
    ids = tuple(packet.state_arguments)
    return create_model("CaseStateReplyData", speaker=(Literal["state_counsel"], ...),
                        argument_id=(Literal[ids], Field(description="Select exactly one ID from allowed_state_arguments; the server renders its text.")))


@dataclass
class CaseEngine:
    case_id: str
    title: str
    builtin: bool
    review_status: str
    packet: CasePacket
    register: object
    assessor: object
    writer: object
    rules: object
    state_schema: type[BaseModel] | None = None  # None: the frozen study's StateReplyData
    client: object | None = None  # a per-case client (LocalOnlyGuard for real client facts); None: the service's client
    meta: CaseMeta | None = None
    directory: Path | None = field(default=None)


EngineFactory = Callable[[CasePacket, object, str, bool, str, bool], CaseEngine]


class CaseLibrary:
    def __init__(self, directory: Path, builtin: CaseEngine, catalogue: dict[str, dict], rules_dir: Path, make_engine: EngineFactory,
                 load_rules: Callable[[Path, CasePacket, str, list[str]], object]) -> None:
        self.directory = directory; self.directory.mkdir(parents=True, exist_ok=True)
        self.builtin = builtin; self.catalogue = catalogue; self.rules_dir = rules_dir; self.make_engine = make_engine; self.load_rules = load_rules
        self.engines: dict[str, CaseEngine] = {builtin.case_id: builtin}
        self.benchmarks: dict[str, CaseListing] = {}

    def register_benchmark(self, folder: Path, title: str, rules: object, review_status: str) -> None:
        """Register a fictional benchmark packet as a selectable diary case; never treat it as a user case."""
        packet = CasePacket.load(folder, study=False)
        engine = self.make_engine(packet, rules, title, False, review_status, False)
        engine.state_schema = state_reply_schema(packet); engine.directory = folder
        self.engines[packet.case_id] = engine
        self.benchmarks[packet.case_id] = CaseListing(case_id=packet.case_id, title=title, builtin=False,
                                                       case_type="benchmark", review_status=review_status)

    def _folder(self, case_id: str) -> Path:
        if not re.fullmatch(r"user_[0-9a-f]{12}", case_id): raise CaseNotFound(case_id)
        return self.directory / case_id

    def _engine_from(self, folder: Path) -> CaseEngine:
        meta = CaseMeta.model_validate_json((folder / "case.json").read_text(encoding="utf-8"))
        packet = CasePacket.load(folder, study=False)
        rules = self.load_rules(self.rules_dir, packet, meta.rules_id, meta.material_issues)
        engine = self.make_engine(packet, rules, meta.title, False, meta.review_status, meta.real_case)
        engine.state_schema = state_reply_schema(packet); engine.meta = meta; engine.directory = folder
        return engine

    def engine(self, case_id: str) -> CaseEngine:
        if case_id in self.engines: return self._allowed(self.engines[case_id])
        folder = self._folder(case_id)
        if not (folder / "case.json").is_file(): raise CaseNotFound(case_id)
        self.engines[case_id] = self._engine_from(folder)
        return self._allowed(self.engines[case_id])

    @staticmethod
    def _allowed(engine: CaseEngine) -> CaseEngine:
        """A practice case may hold a real client's facts: anyone but its owner is told there is no such case (D-467)."""
        if engine.meta is not None and not owners.reachable(engine.meta.owner): raise CaseNotFound(engine.case_id)
        return engine

    def list(self) -> list[CaseListing]:
        listings = [CaseListing(case_id=self.builtin.case_id, title=self.builtin.title, builtin=True, case_type="criminal_appeal_conviction",
                                review_status=self.builtin.review_status)]
        user = []
        for path in self.directory.glob("user_*/case.json"):
            try: meta = CaseMeta.model_validate_json(path.read_text(encoding="utf-8"))
            except ValueError: continue
            if meta.owner != owners.caller(): continue
            user.append(CaseListing(case_id=meta.case_id, title=meta.title, builtin=False, case_type=meta.case_type, review_status=meta.review_status,
                                    created_at=meta.created_at))
        return listings + [self.benchmarks[key] for key in sorted(self.benchmarks)] + sorted(user, key=lambda item: item.created_at or "", reverse=True)

    def create(self, form: CaseForm) -> CaseMeta:
        case_id = f"user_{uuid4().hex[:12]}"
        files, material = build_packet_files(form, self.catalogue, case_id)
        meta = CaseMeta(case_id=case_id, owner=owners.caller(), title=form.title, case_type=form.case_type, rules_id=CASE_TYPES[form.case_type]["rules"],
                        material_issues=material, real_case=form.real_case, source=form.source, created_at=_now(), form=form,
                        practice_warnings=practice_warnings(form))
        staging = self.directory / f".{case_id}.tmp"; staging.mkdir()
        try:
            for name, text in files.items(): (staging / name).write_text(text, encoding="utf-8")
            (staging / "case.json").write_text(meta.model_dump_json(indent=1), encoding="utf-8")
            engine = self._engine_from(staging)  # the packet, rules and every State argument must load before the case exists
        except (PacketError, ValueError, KeyError) as exc:
            shutil.rmtree(staging, ignore_errors=True)
            if isinstance(exc, CaseBuildError): raise
            raise CaseBuildError([f"the case could not be assembled: {exc}"]) from exc
        folder = self._folder(case_id); staging.rename(folder); engine.directory = folder
        self.engines[case_id] = engine
        return meta

    def delete(self, case_id: str) -> None:
        folder = self._folder(case_id)
        if not folder.is_dir(): raise CaseNotFound(case_id)
        try: owner = CaseMeta.model_validate_json((folder / "case.json").read_text(encoding="utf-8")).owner
        except (OSError, ValueError): owner = ""
        if not owners.reachable(owner): raise CaseNotFound(case_id)
        shutil.rmtree(folder); self.engines.pop(case_id, None)

    def summary(self, case_id: str, reviewer_approved: bool | None = None) -> dict:
        engine = self.engine(case_id); packet = engine.packet
        return {"case_id": packet.case_id, "title": engine.title, "packet_version": packet.version, "overview": packet.overview, "record": packet.record,
                "issues": list(packet.issues.values()), "authorities": list(packet.authorities.values()),
                "reviewer_approved": bool(reviewer_approved), "builtin": engine.builtin, "review_status": engine.review_status,
                "material_issues": list(engine.rules.material_issues) if engine.rules else [],
                "practice_warnings": getattr(engine.meta, "practice_warnings", [])}

    def public_catalogue(self) -> dict:
        return {"case_types": [{"id": key, "title": value["title"], "required_authorities": value["required_authorities"]} for key, value in CASE_TYPES.items()],
                "authorities": [{key: entry[key] for key in ("id", "title", "citation", "proposition", "source_url", "kind")} for entry in self.catalogue.values()],
                "official_hosts": list(OFFICIAL_HOSTS), "review_status": UNREVIEWED}


def form_from_meta(meta: CaseMeta) -> dict:
    return json.loads(meta.form.model_dump_json())
