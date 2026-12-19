"""Grade one reply through the production checks (D-207): exactly what a served answer goes through.

    g = grade(packet, request_id, text, finish, reader)     # -> Grade

T0 (JSON, schema, handles, words, quotes located) -> the renderer against the reader (the database in production) ->
T1 -> T4 register -> T4 whole-answer gate. A reply is `verified` only when the gate returns a VerifiedAnswer.
The score orders verified candidates of one prompt: more verified claims and quotes, every qualification kept, then
the shorter reply (docs/05 §5.2: 4-7 claims is the normal answer).
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from nizam.generation import t1, t2, t4  # noqa: E402
from nizam.generation.contracts import Draft, GenerationRequest, ProviderCompletion  # noqa: E402
from nizam.generation.draft import propose  # noqa: E402
from nizam.generation.providers.fake import ScriptedProvider  # noqa: E402
from nizam.generation.render import render  # noqa: E402
from tools.finetune import conventions  # noqa: E402
from tools.finetune.legal_terms import retention  # noqa: E402


@dataclass(frozen=True)
class Grade:
    verified: bool
    outcome: str                     # VERIFIED | T0 <code> | ANSWER_INCOMPLETE_AFTER_VERIFICATION
    reason: str = ""
    claims: int = 0
    rendered: int = 0
    quotes: int = 0
    qualifications: int = 0
    chars: int = 0
    rejected: tuple = field(default_factory=tuple)
    cites_rule: bool = False         # at least one claim rests on a governing or qualifying provision
    asks_facts: bool = False         # missing facts asked, or a conditional branch given
    t2: bool = False                 # the claim-faithfulness check (T2) was applied
    scope_missing: tuple = ()        # communities a cited law is limited to that the answer never names
    terms_kept: int = 0              # D-233: legal terms in a claim's quote that its text keeps (legal_terms.py)
    terms_seen: int = 0              # ... of those seen in the quotes
    judged_rendered: int = 0         # D-286/D-292: rendered claims citing a judgment paragraph
    conventions: tuple = ()          # D-235: drafting conventions broken (conventions.py): a ceiling stated as fixed, ...
    withheld: tuple = ()             # D-395: judgment claims T0 withheld (claim id, judgment ids, reason); never clean

    @property
    def term_retention(self) -> float:
        """the share of the law's own terms the claims keep; 1.0 when the quotes hold none"""
        return self.terms_kept / self.terms_seen if self.terms_seen else 1.0

    @property
    def clean(self) -> bool:
        """fit to train on (D-211): verified, and EVERY claim passed. A served answer may drop a rejected claim and
        still verify, but the training target is the raw reply: a rejected claim in it would be taught. And the
        answer names the community a cited personal law is limited to, and reads the drafting conventions right
        (D-235: no ceiling stated as a fixed term, no floor dropped, no inclusive definition called exhaustive, no
        fiction stated as fact). D-395: nor a reply T0 withheld a judgment claim from: the wrong claim is in its text"""
        return self.verified and not self.rejected and self.cites_rule and not self.scope_missing \
            and not self.conventions and not self.withheld

    @property
    def score(self) -> tuple:
        return (self.rendered + 0.5 * self.quotes + self.qualifications, -self.chars)


RULE_ROLES = ("governing", "qualification")
# a personal law limited by its title to one community: an answer citing it must say whom it covers (smoke run 3:
# "the minimum age of marriage for a girl in Sindh is 18", from the Sindh Hindus Marriage Act alone; D-211)
# Muslim personal law is left out: a talaq answer from the Muslim Family Laws Ordinance has its scope in its subject,
# and requiring the word dropped such answers (smoke runs 2 and 3, smoke-08); applying a minority's law to everyone is
# the error this catches
COMMUNITIES = {"hindu": r"hindus?", "christian": r"christians?", "sikh": r"sikhs?", "parsi": r"parsis?",
               "ahmadi": r"ahmadis?|qadianis?", "kalash": r"kalash"}


def scope_missing(packet, out) -> tuple:
    cited = {packet.item(s.handle).label or "" for b in out.blocks for c in b.claims for s in c.support}
    said = " ".join(c.text for b in out.blocks for c in b.claims) + " " + " ".join(
        f.question for f in out.missing_facts)
    return tuple(sorted(k for k, rx in COMMUNITIES.items()
                        if any(re.search(rf"\b(?:{rx})\b", lab, re.I) for lab in cited)
                        and not re.search(rf"\b(?:{rx})\b", said, re.I)))


def grade(packet, request_id: str, text: str, finish: str, reader, nli=None, t2_calibration=None,
          task: str = "legal_answer") -> Grade:
    """nli: when given, T2 (claim against its cited words) runs after T1, as generate() runs it with NIZAM_T2=on.
    Serving keeps T2 off (D-201). For training data it is opt-in only: on the 8 verified smoke replies it rejected
    6, with correct claims among them (a verbatim copy at entailment 0.03; legal exceptions read as contradictions)
    (D-211)."""
    req = GenerationRequest(request_id=request_id, task=task, packet=packet)       # judgment_summary: D-292
    out = propose(req, ScriptedProvider(ProviderCompletion(text=text or "", finish=finish or "stop", model="candidate")))
    if not isinstance(out, Draft):
        return Grade(False, f"T0 {out.code}", out.detail[:300], chars=len(text or ""))
    rendered = t1.apply(render(out, packet, reader), packet)
    if nli is not None:
        rendered = t2.apply(rendered, packet, nli, t2_calibration)
    rendered = t4.register(rendered)
    final = t4.gate(rendered, packet)
    quotes = sum(1 for b in out.blocks for c in b.claims for s in c.support if s.quote)
    quals = sum(1 for b in out.blocks if b.kind == "qualification" for _ in b.claims)
    rej = tuple((c.claim_id, c.reason) for c in rendered.claims if c.status != "rendered")
    rule = any(packet.item(s.handle).role in RULE_ROLES for b in out.blocks for c in b.claims for s in c.support)         or task != "legal_answer"
    asks = bool(out.missing_facts) or any(b.kind == "conditional_application" for b in out.blocks)
    ok = isinstance(final, t4.VerifiedAnswer)
    kept, seen = retention(out, packet)            # the court's and the law's own terms kept: summaries too (D-292)
    # the answer's drafting conventions, governing rule and community scope (D-211, D-235) are a legal answer's; a
    # judgment summary cites the judgment and the provisions it applied, so for it these are not read
    answer = task == "legal_answer"
    broken = tuple(conventions.violations(out, packet)) if answer else ()
    return Grade(ok, "VERIFIED" if ok else final.code, "" if ok else "; ".join(final.reasons)[:300],
                 withheld=tuple(out.withheld),
                 claims=len(rendered.claims), rendered=sum(c.status == "rendered" for c in rendered.claims),
                 judged_rendered=sum(c.status == "rendered" and any(packet.item(h).kind == "judgment_paragraph"
                                                                    for h in c.citations) for c in rendered.claims),
                 quotes=quotes, qualifications=quals, chars=len(text or ""), rejected=rej, cites_rule=rule,
                 asks_facts=asks, t2=nli is not None, scope_missing=scope_missing(packet, out) if answer else (),
                 terms_kept=kept, terms_seen=seen, conventions=broken)
