"""L3's sufficiency gate and the retrieval port (D-102; docs/04 §8, §9.2; INV-2):

    retrieve(question, Filters(as_of=...)) -> GroundingContext | Abstention

Two values and no third: no retry at a lower threshold, no fallback to model knowledge, no "low confidence" answer.

Order of decisions, each recorded in the result's `gate` dict (INV-3):
  1. scope vetoes on the question, before any search (nizam.retrieval.scope): the law at a future date
     (NO_VALID_VERSION), a court's decision (CORPUS_GAP: precedent search answers it, gate['refer_to'], D-170), the
     law of a foreign place (CORPUS_GAP);
  2. the served retrieval (nizam.retrieval.rerank.ranked); nothing found -> INSUFFICIENT_EVIDENCE;
  3. the territory veto: no territory given or found, and the bundle's first 5 units hold provincial laws of two or
     more provinces -> JURISDICTION_UNRESOLVED (docs/04 §10.3: never guess a province);
  4. the calibration for the mode that actually ran -- the reranker that scored (by model and revision), or the
     unreranked mode (by the dense space its slate came from). None for it -> RETRIEVAL_DEGRADED (docs/04 §9.2:
     "if that calibration has not shipped, abstain");
  5. p = sigmoid(w . z + b) over the bundle's features (FEATURES); pass iff p >= tau. Below -> INSUFFICIENT_EVIDENCE,
     with the nearest units attached as NEAREST, never as evidence.

The calibration (gate_calibration.json beside this file) is written by evals/gate_fit.py under the rule fixed before
any score existed (evals/results/gate-rule-2026-11-20.json): logistic regression on dev, tau for answered precision
0.95. The file is data; nothing here chooses a threshold.

The gate judges identities and scores (INV-1, INV-4: units, never chunks): GroundingContext.items. A passing context
is then assembled (docs/04 §7, nizam.retrieval.assembly, D-107): whole units with their definitions, qualifications,
references, law facts and sources, in GroundingContext.evidence. Assembly changes nothing the gate decided.
"""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field, replace
from datetime import date
from functools import lru_cache
from pathlib import Path

from nizam.inference.reranker import reranker_key
from nizam.retrieval import scope
from nizam.retrieval.lexical import LexicalResult
from nizam.retrieval.query import FRAME, QuerySpec, parse
from nizam.storage import unit_search
from nizam.storage.lexical import Filters

BUNDLE = 10                 # units admitted to assembly (the rule's bundle; the CPU reranker's depth, D-101)
CONC_OF = 5                 # the concentration feature and the territory veto read the bundle's first 5
AGREE_TOP = 10              # a generator "agrees" when it ranks the lead unit in its own first 10
CALIBRATION = Path(__file__).with_name("gate_calibration.json")

CODES = frozenset({"AMBIGUOUS_CITATION", "JURISDICTION_UNRESOLVED", "NO_VALID_VERSION", "SOURCE_UNVERIFIED",
                   "FORUM_UNRESOLVED", "ADVERSE_TREATMENT_UNRESOLVED", "MISSING_DELEGATED_AUTHORITY",
                   "COMMENCEMENT_UNKNOWN", "CORPUS_GAP", "INSUFFICIENT_EVIDENCE", "RETRIEVAL_DEGRADED"})  # docs/04 §8.1

PUBLIC = {   # what a reader is told, and what would let the question be answered (docs/04 §8.1: actionable)
    "NO_VALID_VERSION": ("The law at that date is not known: the library holds the law in force up to today.",
                         ("Ask about the law as it stands today.",)),
    "CORPUS_GAP:place": ("The library holds the law of Pakistan, its four provinces, Islamabad, Azad Jammu and Kashmir "
                         "and Gilgit-Baltistan, not the law of other countries.",
                         ("Ask how Pakistani law treats the matter.",)),
    # D-170: judgments are held (D-116 onwards) but answered by precedent search, never from statutes; the
    # abstention names that route in gate["refer_to"] so the caller can ask it (an L5/L6 choice, not a retry here)
    "CORPUS_GAP:source": ("This search answers from the law itself. What a court decided is answered by searching "
                          "the court judgments.",
                          ("Search the court judgments for this question.",
                           "Ask what the law itself says on the point.")),
    "CORPUS_GAP:records": ("The library holds the law, not records about particular people, cases, property or "
                           "companies.", ("Ask the office that keeps the record; ask here what the law requires.",)),
    "CORPUS_GAP:statistics": ("The library holds the law, not statistics about cases or events.",
                              ("Ask what the law says on the matter.",)),
    "CORPUS_GAP:live": ("The library holds the law, not live rates, prices or readings.",
                        ("Ask what the law says, for example about how a rate is set.",)),
    # D-386: never a forecast of the reader's own matter (docs/13 register)
    "CORPUS_GAP:prediction": ("The library holds the law. It cannot say how a court, official or anyone else will "
                              "decide a particular matter.",
                              ("Ask what the law provides: the punishment, the grounds, the procedure or the time "
                               "limit.",)),
    "JURISDICTION_UNRESOLVED": ("The answer depends on the province or territory, and the question does not say which.",
                                ("Name the province or territory, for example Punjab, Sindh or Islamabad.",)),
    "RETRIEVAL_DEGRADED": ("Search is running in a reduced mode that has not been checked for accuracy, so no answer "
                           "is given.", ("Try again shortly.",)),
    "INSUFFICIENT_EVIDENCE": ("No provision in the library matches the question closely enough to answer it.",
                              ("Name the law or section if you know it.", "Say which province or territory.",
                               "Describe the situation in other words.")),
}


@dataclass(frozen=True)
class BundleItem:
    """one unit the gate judged, by identity and score (docs/04 §7's EvidenceItem is the ASSEMBLED item:
    nizam.retrieval.assembly.EvidenceItem)"""
    unit_id: str
    version_id: str
    instrument_id: str
    rank: int
    rerank_score: float | None
    fused_score: float
    via_citation: bool


@dataclass(frozen=True)
class GroundingContext:
    query: QuerySpec
    filters: Filters
    items: tuple                     # BundleItem, served order: the BUNDLE the gate judged, and at most four more (_late_item)
    confidence: float
    threshold: float
    gate: dict                       # mode, calibration version, features, p, tau, decision
    trace: dict                      # the retrieval trace (INV-3)
    degraded: str | None = None
    evidence: tuple = ()             # assembly.EvidenceItem, legal order: what the generator reads (docs/04 §7)
    coverage: dict = field(default_factory=dict)   # what assembly admitted, skipped and why, and what it lacks
    conflicts: tuple = ()            # {prevails, over, kind, said_by} unit ids: one prevails over another (docs/04 §7)


@dataclass(frozen=True)
class Abstention:
    code: str
    public_reason: str
    missing: tuple = ()
    suggestions: tuple = ()
    confidence: float | None = None
    threshold: float | None = None
    nearest: tuple = ()              # the closest units, for "nearest results" shown APART from any answer
    gate: dict = field(default_factory=dict)
    trace: dict = field(default_factory=dict)

    def __post_init__(self):
        if self.code not in CODES:
            raise ValueError(f"{self.code!r} is not an Abstention code (docs/04 §8.1)")


def _abstain(code: str, gate: dict, trace: dict | None = None, variant: str | None = None, **kw) -> Abstention:
    reason, suggestions = PUBLIC[f"{code}:{variant}" if variant else code]
    gate = {**gate, "decision": "abstain", "code": code}
    return Abstention(code, reason, suggestions=suggestions, gate=gate, trace=trace or {}, **kw)


def _items(cands) -> tuple:
    return tuple(BundleItem(c.unit_id, c.version_id, c.instrument_id, c.rank, c.rerank_score, c.score,
                              c.via_citation) for c in cands)


LATE_WITHIN = 20             # how far down the reranked order the one further unit may stand
LAY_WITHIN, LAY_MOST = 30, 3   # the same for units holding the statute's words for a lay term, and how many (D-483)


def _late_item(r: LexicalResult, g: dict) -> tuple:
    """D-455: after the gate has passed on its bundle, and never as a reason to pass, the best-ranked unit just past the
    bundle whose own words, past the reranker's cut, are the statute's words for the lay term asked about: CrPC s.22-A(6)
    ("non-registration of a criminal case") for "the police refuse to register my FIR". () for any other question"""
    late = ((r.trace or {}).get("rerank") or {}).get("late_lines") or {}
    extra = next((c for c in r.candidates[BUNDLE:LATE_WITHIN] if c.unit_id in late and c.rerank_score is not None), None)
    lay = _lay_items(r, g, extra)
    if extra is None:
        return lay
    g["late_unit"] = {"unit_id": extra.unit_id, "rank": extra.rank, "rerank_score": extra.rerank_score}
    return (extra, *lay)


def _lay_items(r: LexicalResult, g: dict, late) -> tuple:
    """D-483: the same admission, for the best-ranked units whose text holds the statute's words for the lay term asked about:
    Guardians and Wards Act ss.25 and 17 for "can I keep my children", which the reranker sets below the divorce laws of two
    communities the question never names. Fewer when the bundle already holds such a unit"""
    tr = r.trace or {}
    lay = set((tr.get("rerank") or {}).get("lay_units") or ()) | set((tr.get("within_law") or {}).get("lay_units") or ())
    if not lay:
        return ()
    room = LAY_MOST - sum(c.unit_id in lay for c in r.candidates[:BUNDLE])
    out = [c for c in r.candidates[BUNDLE:LAY_WITHIN] if c.unit_id in lay and c.rerank_score is not None and c is not late][:max(room, 0)]
    if out:
        g["lay_units"] = [{"unit_id": c.unit_id, "rank": c.rank, "rerank_score": c.rerank_score} for c in out]
    return tuple(out)


# --- features (the rule's F1-F3; evals/gate_features.py computes them with this same function) ---------------------
def copy_key(title, year, label) -> tuple:
    """one section in any copy of a law: the title without brackets, years, case or kind words, the year, and the
    label without spaces or hyphens (the search route's key, nizam/api/search.copy_key, kept here so L3 does not
    import L6)"""
    from nizam.storage.citations import _norm_title
    t = re.sub(r"\([^)]*\)", " ", (title or "").lower())
    t = re.sub(r"\b(?:1[6-9]|20)\d\d\b", " ", t)
    return (_norm_title(t), year, re.sub(r"[^0-9a-z]", "", (label or "").lower()))


def features(r: LexicalResult, mode: str, titles: dict | None = None) -> dict:
    """top, margin, conc, cited over the bundle. Reranked modes read rerank_score; unreranked reads the fused score of
    the served order (the rule: the rank-1 unit's fused RRF score).

    D-388: given `titles` ({unit id: (short title, year, label)}), the margin of a reranked mode is taken against the
    best candidate that is not another copy of the lead's section (the federal Penal Code's s.302 and a province's
    copy of it are one rule, not rivals); when every other scored candidate is such a copy, against the last of them.
    The calibration and tau are unchanged (INV-2): on golden dev 4 of 305 margins change and no decision does."""
    bundle = r.candidates[:BUNDLE]
    if mode == "unreranked":
        scores = [c.score for c in bundle]
        lead = bundle[0] if bundle else None
    else:
        scored = [c for c in bundle if c.rerank_score is not None]
        scores = sorted((c.rerank_score for c in scored), reverse=True)
        lead = max(scored, key=lambda c: c.rerank_score) if scored else (bundle[0] if bundle else None)
        if titles and scored and lead.unit_id in titles and len(scores) > 1:
            key = copy_key(*titles[lead.unit_id])
            rivals = sorted((c.rerank_score for c in scored if c is not lead
                             and not (c.unit_id in titles and copy_key(*titles[c.unit_id]) == key)), reverse=True)
            second = rivals[0] if rivals else scores[-1]
            scores = [scores[0], second]
    if not bundle or not scores:
        return {"top": None, "margin": None, "conc": None, "cited": 0, "agree": None}
    srt = sorted(scores, reverse=True)
    head = bundle[:CONC_OF]
    gr = lead.generator_ranks or {}
    return {"top": round(float(srt[0]), 6),
            "margin": round(float(srt[0] - srt[1]) if len(srt) > 1 else 0.0, 6),
            "conc": round(sum(1 for c in head if c.instrument_id == lead.instrument_id) / len(head), 6),
            "cited": int(any(c.via_citation for c in bundle)),
            # generators placing the lead unit in their own first 10 (docs/04 §8.1 "generator agreement"; addendum)
            "agree": int((gr.get("lexical") or 99) <= AGREE_TOP) + int((gr.get("dense") or 99) <= AGREE_TOP)
                     + int("citation" in gr)}


# --- calibration ---------------------------------------------------------------------------------------------------
@lru_cache(maxsize=4)
def _calibration(path: str) -> dict:
    p = Path(path)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"version": None, "modes": {}}


def calibration(path: Path | None = None) -> dict:
    return _calibration(str(path or CALIBRATION))


def mode_of(r: LexicalResult, cal: dict) -> tuple[str, dict | None]:
    """which calibrated mode this result ran in, and its calibration (None: this mode shipped none)"""
    modes = cal.get("modes", {})
    if r.degraded and "unreranked" in r.degraded:
        m = modes.get("unreranked")
        if m and m.get("dense_generation") == r.trace.get("dense_generation"):
            return "unreranked", m
        return "unreranked", None
    rr = r.trace.get("rerank") or {}
    ident = reranker_key(rr.get("model"), rr.get("revision"), rr.get("precision"))
    for name, m in modes.items():
        # a calibration that names the passage length it was fitted at gates only that length (D-180: 800 vs 1,600)
        if name != "unreranked" and m.get("reranker") == ident and m.get("passage_chars") in (
                None, rr.get("passage_chars")):
            return name, m
    return f"reranker {ident}", None


def probability(feats: dict, m: dict) -> float:
    z = sum(w * ((feats[f] - mu) / sd) for f, w, mu, sd in zip(m["features"], m["coef"], m["mean"], m["scale"]))
    z += m["intercept"]
    return 1.0 / (1.0 + math.exp(-z)) if z >= -700 else 0.0


def bundle_titles(r: LexicalResult, connect_fn=None) -> dict:
    """{unit id: (short title, year, label)} for the bundle's reranked units, read once (the margin's copy test, D-388)"""
    units = [c.unit_id for c in r.candidates[:BUNDLE] if c.rerank_score is not None]
    if len(units) < 2:
        return {}
    kwargs = {"connect_fn": connect_fn} if connect_fn else {}
    with unit_search.session(r.filters, **kwargs) as s:
        return s.unit_titles(units)


def territory_veto(r: LexicalResult, connect_fn=None) -> list[str] | None:
    """the provinces whose laws lead the bundle, when no territory was given or found and there are two or more"""
    f = r.filters
    if f.territory or f.jurisdictions or r.spec.territory:
        return None
    head = r.candidates[:CONC_OF]
    kwargs = {"connect_fn": connect_fn} if connect_fn else {}
    with unit_search.session(f, **kwargs) as s:
        juris = s.instrument_jurisdictions([c.instrument_id for c in head])
    provinces = sorted({juris.get(c.instrument_id) for c in head} - {None, "fed"})
    return provinces if len(provinces) >= 2 else None


# --- the exact citation (docs/04 Stage 0; D-191) --------------------------------------------------------------------
# words a lookup may carry beside its citation without asking anything else ("what does s.302 PPC say")
LOOKUP_WORDS = frozenset("say says said text read show provide provides provided mean means state states stated "
                         "section sections sec article articles art clause pakistan".split())


def exact_citation(r: LexicalResult) -> dict | None:
    """The question is a citation and nothing else, and each citation resolved to exactly one unit the bundle holds:
    {rule, units}. Else None. Such a question is a direct fetch (docs/04 Stage 0: "100% precision, no model
    involved"; D-097: golden citations resolved 224 of 224, none wrong), so the gate passes it on the resolution, not
    on a reranker's reading of a question that has no words to read (D-191). A citation with alternates (a provincial
    copy beside the federal one), an unresolved one, or any other content word goes to the calibrated gate."""
    from nizam.retrieval import aliases as _aliases
    spec = r.spec
    cits = list(spec.citations or [])
    if not cits or any(getattr(c, "start", -1) < 0 for c in cits):
        return None
    rest = spec.text
    for c in sorted(cits, key=lambda c: -c.start):
        rest = rest[:c.start] + " " + rest[c.end:]
    words = [w.lower().strip("'") for w in re.findall(r"[^\W_]+", rest)]
    if any(w not in FRAME and w not in LOOKUP_WORDS and not _aliases.roman_frame(w) for w in words):
        return None
    traced = r.trace.get("citations") or []
    if len(traced) != len(cits) or any(t.get("unresolved") or t.get("alternates") for t in traced):
        return None
    units = sorted({c.unit_id for c in r.candidates[:BUNDLE] if c.via_citation})
    if len(units) != len(cits):
        return None
    return {"rule": "exact_citation", "units": units}


# --- the gate ------------------------------------------------------------------------------------------------------
def gate(r: LexicalResult, cal: dict | None = None, connect_fn=None, territory_check: bool = True):
    """a served (reranked or marked) result -> GroundingContext | Abstention"""
    cal = cal if cal is not None else calibration()
    g: dict = {"calibration": cal.get("version"), "bundle": BUNDLE}
    if not r.candidates:
        return _abstain("INSUFFICIENT_EVIDENCE", {**g, "stage": "empty"}, r.trace)
    nearest = _items(r.candidates[:5])
    if territory_check:
        provinces = territory_veto(r, connect_fn)
        if provinces:
            return _abstain("JURISDICTION_UNRESOLVED", {**g, "stage": "territory", "provinces": provinces}, r.trace,
                            missing=("territory",), nearest=nearest)
    mode, m = mode_of(r, cal)
    g["mode"] = mode
    if m is None:
        return _abstain("RETRIEVAL_DEGRADED", {**g, "stage": "calibration"}, r.trace, nearest=nearest)
    feats = features(r, mode, bundle_titles(r, connect_fn) if mode != "unreranked" else None)
    g["features"] = feats
    if feats["top"] is None:
        return _abstain("INSUFFICIENT_EVIDENCE", {**g, "stage": "unscored"}, r.trace, nearest=nearest)
    p, tau = probability(feats, m), float(m["tau"])
    g.update(p=round(p, 6), tau=tau)
    if p >= tau:
        bundle = tuple(r.candidates[:BUNDLE]) + _late_item(r, g)
        return GroundingContext(r.spec, r.filters, _items(bundle), round(p, 6), tau,
                                {**g, "decision": "pass"}, r.trace, r.degraded)
    exact = exact_citation(r)
    if exact:
        # the resolution is the evidence; the model's p is kept in the record (INV-3), not used to decide
        return GroundingContext(r.spec, r.filters, _items(r.candidates[:BUNDLE]), 1.0, tau,
                                {**g, **exact, "decision": "pass"}, r.trace, r.degraded)
    return _abstain("INSUFFICIENT_EVIDENCE", {**g, "stage": "threshold"}, r.trace, confidence=round(p, 6),
                    threshold=tau, nearest=nearest)


def pre_veto(spec: QuerySpec, filters: Filters, today: date | None = None) -> scope.ScopeFinding | None:
    return scope.veto(spec.text, filters.as_of, cited=bool(spec.citations), today=today)


def retrieve(question, filters: Filters, k: int = 50, connect_fn=None, encoder=None, reranker=None,
             today: date | None = None, cal: dict | None = None, assemble: bool = True,
             territory_check: bool = True, parts: list[str] | None = None, other_words=None):
    """THE port (docs/04 §11.1): GroundingContext | Abstention, nothing else. `parts` (D-376, query.search_parts):
    each question of a several-question text, or a question's English reading (D-458), searched and gated on its own beside
    the whole. A passing context is assembled
    (docs/04 §7, nizam.retrieval.assembly) before it is returned; `assemble=False` returns the gate's bare context
    (evaluation of the gate alone). `territory_check=False` (D-337, the app's "all areas" answer): the province veto
    (step 3) is not applied, so a question asked for no place is answered from every place the bundle holds, each
    unit carrying its own law and jurisdiction; the calibrated threshold (step 5) is unchanged (INV-2).
    `other_words` (D-471), a function giving the question in a statute's words or None, is called only when every search
    above declined for want of evidence; its text is searched once, through the same gate at the same threshold."""
    spec = question if isinstance(question, QuerySpec) else parse(question)
    kw = dict(k=k, connect_fn=connect_fn, encoder=encoder, reranker=reranker, today=today, cal=cal,
              territory_check=territory_check)
    out = _search(spec, filters, **kw)
    if not assemble:
        return out
    first = out
    if parts:
        out = _with_parts(spec, filters, out, parts, kw)
    elif isinstance(out, GroundingContext):
        out = _assembled(out, connect_fn)
    if other_words is None or not isinstance(out, Abstention) or out.code != "INSUFFICIENT_EVIDENCE" \
            or (out.trace or {}).get("degraded") or not isinstance(first, Abstention):
        return out
    text = other_words()
    if not text or pre_veto(parse(text), filters, today):
        return out
    again = _with_parts(spec, filters, first, [text], kw, name="law_words")
    before = [r for r in (out.gate or {}).get("parts") or [] if r["search"] != "whole"]       # INV-3: every search kept
    return replace(again, gate={**again.gate, "parts": [again.gate["parts"][0], *before, *again.gate["parts"][1:]]})


def _search(spec: QuerySpec, filters: Filters, k, connect_fn, encoder, reranker, today, cal, territory_check):
    """one text's search and gate, unassembled: GroundingContext | Abstention"""
    from nizam.retrieval.rerank import ranked
    finding = pre_veto(spec, filters, today)
    if finding:
        cal = cal if cal is not None else calibration()
        g = {"calibration": cal.get("version"), "stage": f"veto:{finding.kind}", "matched": finding.matched,
             "detail": finding.reason}
        variant = finding.kind if finding.code == "CORPUS_GAP" else None
        if finding.kind == "source":
            g["refer_to"] = "precedent"          # D-170: the search that answers it (/v1/precedent/search)
        return _abstain(finding.code, g, {"query": spec.text}, variant=variant)
    r = ranked(spec, filters, k, connect_fn=connect_fn, encoder=encoder, reranker=reranker)
    return gate(r, cal=cal, connect_fn=connect_fn, territory_check=territory_check)


def _assembled(out: GroundingContext, connect_fn):
    from nizam.retrieval.assembly import assemble as _assemble
    full = _assemble(out, connect_fn=connect_fn)
    if full is None:      # no bundle unit is law at as_of any more (the corpus changed between the two reads)
        return _abstain("INSUFFICIENT_EVIDENCE", {**out.gate, "stage": "assembly"}, out.trace,
                        nearest=out.items[:5])
    return full


def _part_record(text: str, out) -> dict:
    """one searched part's decision, for the INV-3 record: its gate (mode, features, p, tau, decision, code)"""
    g = dict(getattr(out, "gate", None) or {})
    return dict(text=text, decision=g.get("decision"), code=getattr(out, "code", None), stage=g.get("stage"),
                mode=g.get("mode"), p=g.get("p"), tau=g.get("tau"), features=g.get("features"),
                rule=g.get("rule"))


def _with_parts(spec: QuerySpec, filters: Filters, whole, parts: list[str], kw: dict, name: str = "part"):
    """D-376: a text that asks several questions is searched as a whole (as before) AND each question on its own
    (query.search_parts). Every search passes or fails its own calibrated gate; the threshold is the same, never
    lowered (INV-2). The evidence is the union of the passing searches', the whole's first, then each part's, each
    assembled in its own legal order, a unit admitted once. Nothing from a search that failed its gate is used. If no
    search passes, the whole's Abstention is returned, every part's decision in its gate record (INV-3). A degraded
    search (a GPU model down) makes the result degraded: the caller refuses it (D-364)."""
    searched = [("whole", spec.text, whole)] + [
        (f"{name}{n}", t, _search(parse(t), filters, **kw)) for n, t in enumerate(parts, 1)]
    record = [dict(_part_record(t, o), search=name) for name, t, o in searched]
    degraded = next((o.degraded for _, _, o in searched if isinstance(o, GroundingContext) and o.degraded), None) \
        or next((str((o.trace.get("degraded") or {}).get("mode") or o.code) for _, _, o in searched
                 if isinstance(o, Abstention) and (o.code == "RETRIEVAL_DEGRADED" or (o.trace or {}).get("degraded"))),
                None)
    passing = [(name, t, o) for name, t, o in searched if isinstance(o, GroundingContext)]
    if not passing:
        trace = {**(whole.trace or {}), "parts": {name: o.trace for name, _, o in searched[1:]}}
        if degraded and not trace.get("degraded"):
            trace["degraded"] = {"mode": degraded, "reason": "a part's search"}
        return replace(whole, gate={**whole.gate, "parts": record}, trace=trace)
    assembled = []
    for name, t, o in passing:
        a = _assembled(o, kw.get("connect_fn"))
        if isinstance(a, GroundingContext):
            assembled.append((name, t, a))
        else:
            record = [dict(r, decision="abstain", code=a.code, stage="assembly") if r["search"] == name else r
                      for r in record]
    if not assembled:
        return replace(whole, gate={**whole.gate, "parts": record}) if isinstance(whole, Abstention) else \
            _abstain("INSUFFICIENT_EVIDENCE", {**whole.gate, "stage": "assembly", "parts": record}, whole.trace)
    lead = assembled[0][2]
    seen_items, items, seen_ev, evidence, conflicts, from_search = set(), [], set(), [], [], {}
    for name, _, a in assembled:
        for i in a.items:
            if i.unit_id not in seen_items:
                seen_items.add(i.unit_id)
                items.append(i)
        for e in a.evidence:
            if e.unit_id not in seen_ev:
                seen_ev.add(e.unit_id)
                evidence.append(e)
                from_search.setdefault(name, []).append(e.unit_id)
        conflicts += [c for c in a.conflicts if c not in conflicts]
    coverage = dict(lead.coverage or {})
    coverage["searches"] = [dict(r, units=from_search.get(r["search"], [])) for r in record]
    coverage["used_chars"] = sum((a.coverage or {}).get("used_chars", 0) for _, _, a in assembled)
    trace = {**(lead.trace or {}), "parts": {name: o.trace for name, _, o in searched if o is not lead}}
    return replace(lead, query=spec, items=tuple(items), evidence=tuple(evidence), conflicts=tuple(conflicts),
                   coverage=coverage, gate={**lead.gate, "parts": record, "lead": assembled[0][0]}, trace=trace,
                   degraded=degraded or lead.degraded)
