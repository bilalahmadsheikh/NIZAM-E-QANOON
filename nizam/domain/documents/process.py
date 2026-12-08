"""Turn process data (data/documents/process, data/documents/reference) into an ordered checklist.

Nothing legal is written here. Steps repeat sourced facts, or say plainly that something is not
confirmed. Each execution step (stamp paper, witnesses, thumb impression, attestation, registration,
filing) has an applicability: required, not_required, depends or unknown. Only the steps that apply
are listed. Steps that depend, or are unknown, read "Check with the office or an advocate". When no
sourced answer exists, the starting guess for the document kind (data/rules/kind_defaults.yaml) is
used, and it is never presented as fact. Reads files on every call, so edited process data shows without a restart.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from nizam.domain.documents.catalog import LAWYER_NOTICE, Template

logger = logging.getLogger(__name__)

CHECK = "Check with the office or an advocate."
STEPS = ("stamp_paper", "witnesses", "thumb_impression", "attestation", "registration", "filing")
TITLES = {"stamp_paper": "Stamp paper", "witnesses": "Witnesses", "thumb_impression": "Thumb impression",
          "attestation": "Attestation", "registration": "Registration", "filing": "Where to submit"}


def _load(path: Path) -> dict | None:
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, yaml.YAMLError):
        logger.warning("unreadable process file: %s", path)
        return None


def _value(fact: dict | None):
    return fact.get("value") if fact else None


def _sources(*facts: dict | None) -> list[dict]:
    found, seen = [], set()
    for fact in facts:
        if not fact or fact.get("value") is None or not fact.get("source_url"):
            continue
        key = (fact["source_url"], fact.get("note"))
        if key in seen:
            continue
        seen.add(key)
        found.append({
            "url": fact["source_url"],
            "source_type": fact.get("source_type"),
            "last_verified": str(fact["last_verified"]) if fact.get("last_verified") else None,
            "note": fact.get("note"),
        })
    return found


def _step(step_id: str, title: str, detail: str, status: str, sources: list | None = None,
          items: list | None = None, links: list | None = None, applicability: str | None = None,
          verified: bool = True) -> dict:
    return {"id": step_id, "title": title, "detail": " ".join(detail.split()), "status": status,
            "items": items or [], "links": links or [], "sources": sources or [],
            "applicability": applicability, "verified": verified}


@dataclass
class Answer:
    """Whether one execution step applies, and how well that is known."""
    value: str
    reason: str
    verified: bool
    sources: list = field(default_factory=list)

    @property
    def mode(self) -> str:
        """show, omit, check (ask the office) or guess_not_needed (an unverified 'usually not')."""
        if self.verified:
            return {"required": "show", "not_required": "omit"}.get(self.value, "check")
        return "guess_not_needed" if self.value == "not_required" else "check"


def _merge(base: dict | None, override: dict | None) -> dict:
    """Province facts: a mapping's override replaces a fact, but applicability merges step by step."""
    merged = {**(base or {}), **(override or {})}
    steps = {**((base or {}).get("applicability") or {}), **((override or {}).get("applicability") or {})}
    if steps:
        merged["applicability"] = steps
    return merged


class ProcessData:
    def __init__(self, data_dir: Path):
        self.process = Path(data_dir) / "process"
        # Fees and stamp values live only here, never inside a template. The folder is not called "rules":
        # the repository's .gitignore ignores data/**/Rules/ (case-insensitively on Windows).
        self.rules = Path(data_dir) / "reference" / "stamp_values.yaml"
        self.defaults = Path(data_dir) / "reference" / "kind_defaults.yaml"
        self.paper_rules = Path(data_dir) / "reference" / "paper.yaml"

    def lookup(self, template: Template, province: str) -> tuple[dict, dict | None, list[str]] | None:
        """(facts for the province, stamp rule, open questions), or None if not covered."""
        mapping = _load(self.process / f"{template.id}.yaml")
        if not mapping:
            return None
        # The profile name comes from a data file, but is still kept to a plain file name.
        profile = _load(self.process / "profiles" / f"{Path(mapping['profile']).name}.yaml")
        if not profile:
            return None
        base = profile.get("provinces", {}).get(province)
        override = (mapping.get("overrides") or {}).get("provinces", {}).get(province)
        if base is None and override is None:
            return None
        facts = _merge(base, override)
        rules = (_load(self.rules) or {}).get("rules", {})
        questions = [*profile.get("open_questions", []), *mapping.get("open_questions", [])]
        return facts, rules.get(facts.get("stamp_rule")), questions

    def covered_provinces(self, template: Template) -> list[str]:
        mapping = _load(self.process / f"{template.id}.yaml")
        if not mapping:
            return []
        profile = _load(self.process / "profiles" / f"{Path(mapping['profile']).name}.yaml") or {}
        extra = (mapping.get("overrides") or {}).get("provinces", {})
        return sorted({*profile.get("provinces", {}), *extra})

    # -- applicability -------------------------------------------------------------------------

    def answer(self, step: str, facts: dict, stamp: dict | None, kind: str) -> Answer:
        explicit = (facts.get("applicability") or {}).get(step)
        if explicit:
            sourced = bool(explicit.get("source_url"))
            return Answer(explicit["value"], explicit["reason"], sourced or explicit["value"] == "unknown",
                          _sources({**explicit, "value": explicit["value"]}) if sourced else [])
        derived = self._derived(step, facts, stamp)
        if derived:
            return derived
        guess = ((_load(self.defaults) or {}).get("kinds", {}).get(kind) or {}).get(step)
        if guess:
            return Answer(guess["value"], guess["reason"], False)
        return Answer("unknown", "Not confirmed.", False)

    @staticmethod
    def _derived(step: str, facts: dict, stamp: dict | None) -> Answer | None:
        """A sourced answer implied by the older facts (for example a stamp rule or a witness count)."""
        if step == "stamp_paper":
            if stamp and (_value(stamp.get("value_pkr")) is not None or _value(stamp.get("value_text"))):
                return Answer("required", "Stamp duty is charged on this kind of document.", True,
                              _sources(stamp.get("legal_basis")))
        elif step == "witnesses":
            count = _value(facts.get("witnesses"))
            if count is not None:
                return Answer("not_required" if count == 0 else "required", "", True, _sources(facts["witnesses"]))
        elif step == "thumb_impression":
            thumb = _value(facts.get("thumb_impression"))
            if thumb is not None:
                return Answer("required" if thumb else "not_required", "", True, _sources(facts["thumb_impression"]))
        elif step == "attestation":
            if _value(facts.get("attestation")) is not None:
                return Answer("required", "", True, _sources(facts["attestation"]))
        elif step == "registration":
            if _value(facts.get("registration")) is not None:
                return Answer("required", "", True, _sources(facts["registration"]))
        elif step == "filing":
            if _value(facts.get("office")) is not None:
                return Answer("required", "This document is submitted to an office.", True, [])
        return None

    def stamp_default_margin(self, template: Template, province: str) -> bool:
        """Leave room for the e-stamp header by default only where stamp paper is confirmed as required."""
        found = self.lookup(template, province)
        if found is None:
            return False
        facts, stamp, _ = found
        answer = self.answer("stamp_paper", facts, stamp, template.document_kind)
        return answer.verified and answer.value == "required"

    # -- paper ---------------------------------------------------------------------------------

    def paper_sizes(self) -> dict[str, dict]:
        return (_load(self.paper_rules) or {}).get("sizes", {})

    def paper(self, template: Template, province: str) -> dict | None:
        """Which paper to print on, how well that is known, and the sizes to choose from (None: no data)."""
        data = _load(self.paper_rules)
        if not data:
            return None
        rule = None
        found = self.lookup(template, province)
        if found is not None:
            facts, stamp, _ = found
            mapping = _load(self.process / f"{template.id}.yaml") or {}
            rule = data.get("profiles", {}).get(mapping.get("profile"))
            if rule is None:
                answer = self.answer("stamp_paper", facts, stamp, template.document_kind)
                if answer.verified and answer.value == "required":
                    rule = data.get("stamp_paper")
        rule = rule or data["default"]
        return {
            "recommended": rule["size"], "verified": rule["verified"], "advice": " ".join(rule["advice"].split()),
            "sources": [{**s, "last_verified": str(s["last_verified"])} for s in rule.get("sources", [])],
            "options": [{"id": key, **size} for key, size in data["sizes"].items()],
        }

    # -- checklist -----------------------------------------------------------------------------

    @staticmethod
    def _procedure_step(facts: dict) -> dict | None:
        """The ordered 'how and where to submit' steps, each source saying which steps rest on it."""
        steps = facts.get("procedure")
        if not steps:
            return None
        items, sources, numbers = [], {}, {}
        for number, step in enumerate(steps, 1):
            text = " ".join(step["text"].split())
            url = step.get("source_url")
            if url:
                key = (url, step.get("note"))
                numbers.setdefault(key, []).append(str(number))
                sources.setdefault(key, {"url": url, "source_type": step.get("source_type"),
                                         "last_verified": str(step["last_verified"]) if step.get("last_verified") else None,
                                         "note": step.get("note")})
            else:
                text += " (General guidance, no official source.)"
            items.append(f"{number}. {text}")
        for key, source in sources.items():
            which = f"For step{'s' if len(numbers[key]) > 1 else ''} {', '.join(numbers[key])}."
            source["note"] = f"{which} {source['note']}" if source["note"] else which
        detail = " ".join((facts.get("procedure_note") or "Follow these in order.").split())
        if not sources:
            detail = f"{CHECK} Not confirmed. {detail}"
        return _step("procedure", "How and where to submit, step by step", detail,
                     "sourced" if sources else "check", list(sources.values()), items=items, verified=bool(sources))

    def checklist(self, template: Template, province: str) -> dict:
        result = {
            "template_id": template.id,
            "province": province,
            "covered": False,
            "covered_provinces": self.covered_provinces(template),
            "needs_lawyer": template.needs_lawyer,
            "lawyer_notice": template.lawyer_notice,
            "steps": [],
            "open_questions": [],
        }
        found = self.lookup(template, province)
        if found is None:
            return result
        facts, stamp, questions = found
        execution = template.meta["execution"]
        kind = template.document_kind
        answers = {step: self.answer(step, facts, stamp, kind) for step in STEPS}
        steps, not_needed = [], []

        if template.needs_lawyer:
            reason = template.meta.get("needs_lawyer_reason") or ""
            steps.append(_step("lawyer", "Advocate", f"{LAWYER_NOTICE} {reason}", "info"))

        advisory = facts.get("advisory")
        if _value(advisory):
            steps.append(_step("before", "Before you start", advisory["value"], "sourced", _sources(advisory)))

        steps.append(_step(
            "fill", "Fill in the form and download it",
            "Complete the form, download the document and check every name, number and date "
            "against your original documents.", "info"))

        # Stamp paper
        a = answers["stamp_paper"]
        if a.mode == "show":
            steps.append(self._stamp_step(stamp, a))
        elif a.mode == "check":
            steps.append(self._check("stamp", "Stamp paper", a, self._stamp_text(stamp)))
        elif a.mode == "guess_not_needed":
            not_needed.append(("Stamp paper", a))

        # Signing, with the thumb impression
        lines = execution["signature_lines"]
        if lines:
            signing = ("Sign on the signature line printed on the form." if lines == 1
                       else f"The form has {lines} signature lines. Each is signed by the person named beside it.")
        else:
            signing = "This form prints no signature line for you. Ask the attesting officer where to sign."
        thumb = answers["thumb_impression"]
        if thumb.verified and thumb.value == "required":
            signing += " A thumb impression is required."
        elif thumb.verified and thumb.value == "not_required":
            signing += " A thumb impression is not required."
        else:
            signing += f" Whether a thumb impression is also needed is not confirmed. {CHECK}"
        if answers["attestation"].mode != "omit":
            signing += " Read the attestation step before you sign."
        steps.append(_step("sign", "Sign", signing, "info", thumb.sources if thumb.verified else []))

        # Witnesses
        a = answers["witnesses"]
        printed = ("The form prints no space for witnesses." if not execution["witness_spaces"]
                   else f"The form has space for {execution['witness_spaces']} witness(es).")
        if a.mode == "show":
            count = _value(facts.get("witnesses"))
            text = f"Witnesses required: {count}." if isinstance(count, int) and count > 0 else "Witnesses are required."
            steps.append(_step("witnesses", "Witnesses", f"{text} {a.reason} {printed}".strip(), "sourced",
                               a.sources, applicability="required"))
        elif a.mode == "check":
            steps.append(self._check("witnesses", "Witnesses", a, printed))
        elif a.mode == "guess_not_needed":
            not_needed.append(("Witnesses", a))

        # Attestation
        a = answers["attestation"]
        block = (" The form has a block for the Oath Commissioner or Notary Public to complete."
                 if execution["attestation_block_printed"] else "")
        if a.mode == "show":
            text = _value(facts.get("attestation")) or a.reason
            steps.append(_step("attestation", "Attestation", text + block, "sourced", a.sources,
                               applicability="required"))
        elif a.mode == "check":
            steps.append(self._check("attestation", "Attestation", a, block.strip()))
        elif a.mode == "guess_not_needed":
            not_needed.append(("Attestation", a))

        # Registration
        a = answers["registration"]
        if a.mode == "show":
            steps.append(_step("registration", "Registration", str(_value(facts.get("registration")) or a.reason),
                               "sourced", a.sources, applicability="required"))
        elif a.mode == "check":
            steps.append(self._check("registration", "Registration", a, str(_value(facts.get("registration")) or "")))
        elif a.mode == "guess_not_needed":
            not_needed.append(("Registration", a))

        # Where to submit
        a = answers["filing"]
        office = facts.get("office")
        filed = True
        if a.mode == "omit":
            filed = False
            steps.append(_step("submit", "Where to submit", f"Nothing is filed. {a.reason}".strip(), "sourced",
                               a.sources, applicability="not_required"))
        elif a.mode == "show":
            if _value(office) is None:
                note = (office or {}).get("note") or "Ask the person or organisation that requested the document."
                steps.append(_step("submit", "Where to submit", f"Not confirmed. {note}", "unconfirmed",
                                   applicability="required"))
            else:
                steps.append(_step("submit", "Where to submit", office["value"], "sourced",
                                   [*_sources(office), *a.sources], applicability="required"))
        else:
            extra = str(_value(office) or (office or {}).get("note") or "")
            steps.append(self._check("submit", "Where to submit", a, extra, [*_sources(office)]))

        procedure = self._procedure_step(facts)
        if procedure:
            steps.append(procedure)

        if filed:
            attachments = facts.get("attachments")
            if _value(attachments) is None:
                steps.append(_step("attachments", "Attachments",
                                   "Not confirmed. Ask the receiving office what to attach.", "unconfirmed"))
            else:
                steps.append(_step("attachments", "Attachments", "Take these with the document.", "sourced",
                                   _sources(attachments), items=list(attachments["value"])))
            portal = facts.get("portal")
            if _value(portal) is None:
                steps.append(_step("portal", "Official online portal",
                                   "No official online portal was confirmed.", "unconfirmed"))
            else:
                link = {"label": portal["value"]["name"], "url": portal["value"]["url"],
                        "official": portal.get("source_type") in ("government", "regulator", "court")}
                detail = portal["value"]["name"]
                if not link["official"]:
                    detail += ". This address comes from an unofficial source; check it before use."
                steps.append(_step("portal", "Online portal", detail, "sourced", _sources(portal), links=[link]))

        if not_needed:
            steps.append(_step(
                "other", "Also check",
                f"{CHECK} Not confirmed: documents of this kind usually do not need these.",
                "check", items=[f"{title}: {a.reason}" for title, a in not_needed], verified=False))

        for number, step in enumerate(steps, 1):
            step["order"] = number
        result.update(covered=True, steps=steps, open_questions=questions)
        return result

    @staticmethod
    def _check(step_id: str, title: str, a: Answer, extra: str = "", sources: list | None = None) -> dict:
        """A step the user must confirm with the office or an advocate."""
        lead = CHECK if a.verified else f"{CHECK} Not confirmed."
        return _step(step_id, title, f"{lead} {a.reason} {extra}", "check", [*a.sources, *(sources or [])],
                     applicability=a.value, verified=a.verified)

    @staticmethod
    def _stamp_text(stamp: dict | None) -> str:
        """What the stamp rule says, to add after a 'check' when a rule exists."""
        if not stamp:
            return ""
        value, text = _value(stamp.get("value_pkr")), _value(stamp.get("value_text"))
        paper = _value(stamp.get("paper")) or "stamp paper"
        if value is not None:
            return f"If stamp paper is needed: Rs {value} {paper}."
        if text:
            return f"If stamp paper is needed: {text}"
        return ""

    @staticmethod
    def _stamp_step(stamp: dict | None, answer: Answer) -> dict:
        title = "Get stamp paper and print"
        printing = ("When you download, choose the paper size that matches your sheet and turn on the e-stamp "
                    "top margin so the text clears the stamp header.")
        value = _value(stamp.get("value_pkr")) if stamp else None
        text = _value(stamp.get("value_text")) if stamp else None
        if not stamp or (value is None and not text):
            return _step("stamp", title,
                         f"The stamp paper value is not confirmed. Ask the receiving office. {printing}",
                         "unconfirmed", applicability="required")
        paper, kind = stamp.get("paper"), stamp.get("judicial_or_non_judicial")
        name = " ".join(filter(None, [_value(kind), _value(paper) or "stamp paper"]))
        detail = f"Print on {name} of Rs {value}." if value is not None else f"Stamp duty: {text}"
        how, exempt = stamp.get("how_to_obtain"), stamp.get("exemptions")
        if _value(how):
            detail += f" {how['value']}"
        if _value(exempt):
            detail += f" Exception: {exempt['value']}"
        links = []
        portal = stamp.get("portal")
        if _value(portal):
            links.append({"label": portal["value"]["name"], "url": portal["value"]["url"], "official": True})
        sources = [*_sources(stamp.get("legal_basis"), stamp.get("value_pkr"), stamp.get("value_text"),
                             paper, kind, how, exempt, portal), *answer.sources]
        unique = list({(s["url"], s.get("note")): s for s in sources}.values())
        return _step("stamp", title, f"{detail} {printing}", "sourced", unique, links=links,
                     applicability="required")
