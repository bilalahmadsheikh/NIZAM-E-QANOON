"""G1c, the INV-3 record and its replay (docs/05 §1.1, §10; D-194).

    run_id = record(req, outcome, rendered, retrieval=retrieval_of(context))     # Draft | GenerationFailure
    again  = replay(request_id)                                                   # -> Replayed

A run stores the request, scope and retrieval decision, the whole packet (texts included), the compiled prompt by
its sha256, the provider's raw reply, every claim as written with its support, and every verdict in order. It is
sealed by `record_sha256` over all of it (tamper evidence; the rows are append-only, migration 0151).

Anonymous mode keeps nothing (docs/05 §10.1, docs/11): `record()` refuses an anonymous request with PermissionError.
That refusal is the proof; L6's anonymous container also binds no recorder.

Replay returns the STORED reply, never a new one (docs/05 §1.1). It rebuilds the packet and the prompt from the
store, proves both digests, and runs the stored reply back through T0, the renderer and T1. A replay that does not
reproduce the stored claims and verdicts is a defect, reported field by field.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

from nizam.generation import t1
from nizam.generation.contracts import (SCHEMA_VERSION, Draft, GenerationFailure, GenerationRequest,
                                        ProviderCompletion, ProviderRequest)
from nizam.generation.draft import propose
from nizam.generation.packet import from_record, to_record
from nizam.generation.prompt import POLICY_VERSION, compile_prompt
from nizam.generation.providers.fake import ReplayProvider, request_key
from nizam.generation.render import RenderedDraft, render

PIPELINE = dict(schema=SCHEMA_VERSION, policy=POLICY_VERSION, t0="nizam.t0/10", render="nizam.render/2",
                t1="nizam.t1/17")   # t1/2 D-349: eight false rejections fixed, none added. t0/2, render/2 D-350: a
# short quote beside a full one, quotes found past the record's joined and split words, a cut question dropped.
# t0/3 D-395: judgment claims that are a reply's only T0 errors are withheld (with every claim about that judgment) and
# the rest goes on; the record's pipeline keeps them as "withheld".
# t1/3 D-351: a law's own title is not the claim's negation; a number read past an amendment marker
# t1/4 D-352: a definitions section's opening and a "No." of a citation are no negation; a footnote number is no
# quantity; the reader's own measure (any unit, Urdu and Roman Urdu too) beside the law's of that unit
# t1/5 D-373 (eight rules, unversioned until now) and D-384: a condition another standing claim quotes is disclosed;
# "; nor shall" opens another clause; a condition restated with "must" is no duty
# t1/6 D-423: a rule the law gives only "in the absence of" another's ground says so (T1_ALTERNATIVE)
# t1/7 D-423: the reader's own number must fall on the side of the law's number the claim says (T1_MEASURE)
# t1/16 D-491: a limitation row's "may apply within"; "(except as otherwise provided by this Chapter)" in brackets is boilerplate
# t0/9 D-491: a quotation that stops inside a word is carried to its end
# t1/15 D-483: a judgment that reads a section holding the everyday words' law applies it; D-486: "intent only to cause harm"
# beside a greater intent limits nothing
# t1/14 D-481: "an order passed by a Rent Tribunal" says the Tribunal can pass one; who may apply
# to it may be stated by a rule claim of the same law beside a short answer, which then cites it too
# t1/13 D-472: the quote that states the exception may open on its "unless"
# t1/12 D-460: "is not liable if he can prove X" states the exception "unless he can establish X" when it quotes X
# t1/10 D-448: "may not search ... without prior permission of P" keeps "no officer shall search ... except with the permission of P";
# "subject to sub-section (3)" is kept when another standing claim quotes that sub-section
# t1/9 D-445: a judgment about a shop is no answer about a home unless the claim says it is about a shop (T1_PREMISES)
# t0/9 D-489: a reference a claim copied from the provision it cites is said without its number
# t0/8 D-487: a slip of the press copied into a claim is put right from another official text
# t0/8 D-485: a claim that repeats a reference its own provision prints ("Part I of the Schedule") is withheld alone
# t0/7 D-457: a claim about the law that misquotes or was cut is withheld alone, where nothing kept depends on it
# t0/6 D-453: a judgment claim cut at its limit or holding a stray foreign character is withheld alone; the judgment's
# other claims stand unless they point back to it
# t0/5 D-424: a quote one section off, or short of a small word, is put right from the record; a rule claim whose only
# fault is citing a judgment is withheld
# t0/4 D-423: a claim stated twice, when that is the draft's only error, loses its second copy


def _sha(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")).hexdigest()


def retrieval_of(context) -> dict:
    """what L3 decided, from a GroundingContext: the gate, the bundle with scores, the mode (INV-3)"""
    return dict(gate=context.gate, confidence=context.confidence, threshold=context.threshold,
                degraded=context.degraded, lexical=getattr(context.query, "lexical", None),
                bundle=[dict(unit_id=i.unit_id, version_id=i.version_id, instrument_id=i.instrument_id, rank=i.rank,
                             rerank_score=i.rerank_score, fused_score=i.fused_score, via_citation=i.via_citation)
                        for i in context.items],
                stage_ms=stage_ms(getattr(context, "trace", None) or {}),      # D-366: where the time went
                **reranker_of(getattr(context, "trace", None) or {}))


def reranker_of(trace: dict) -> dict:
    """D-450: the reranker that ordered this answer's sections and how it read them, so the scores beside it can be made
    again (INV-3). {} when none ran, as a citation fetched directly has none"""
    rr = trace.get("rerank") or {}
    kept = {k: rr[k] for k in ("model", "revision", "precision", "packing") if rr.get(k)}
    return {"reranker": kept} if kept else {}


def stage_ms(trace: dict) -> dict:
    """D-366: each stage's time from a retrieve() trace, in milliseconds (INV-3's record): the encode, the lexical and
    dense windows, the reranker's passages and scoring, assembly and the gate. Missing stages are absent, never 0."""
    out = {}
    for k in ("ms", "encode_ms"):
        if k in trace:
            out[k] = trace[k]
    for k, v in (trace.get("stage_ms") or {}).items():
        out[f"lexical.{k}"] = v
    for k, v in (trace.get("dense_stage_ms") or {}).items():
        if isinstance(v, (int, float)):
            out[f"dense.{k}"] = v
    rr = trace.get("rerank") or {}
    for k in ("passages_ms", "score_ms"):
        if k in rr:
            out[f"rerank.{k}"] = rr[k]
    for k in ("assembly_ms", "gate_ms"):
        if k in trace:
            out[k] = trace[k]
    return out


def build(req: GenerationRequest, outcome: Draft | GenerationFailure, rendered: RenderedDraft | None,
          retrieval: dict, pipeline: dict | None = None) -> dict:
    if req.anonymous:
        raise PermissionError("an anonymous request is never recorded (docs/05 §10.1)")
    prompt = compile_prompt(req)
    if outcome.prompt_sha256 != prompt.sha256:
        raise ValueError("the outcome was not produced from this request's prompt")
    p = req.packet
    comp = outcome.completion
    completion = None if comp is None else dict(text=comp.text, finish=comp.finish, model=comp.model,
                                                usage=comp.usage, sha256=_sha(comp.text))
    claims, evidence = [], []
    if isinstance(outcome, Draft):
        status = {c.claim_id: c for c in (rendered.claims if rendered else ())}
        n = 0
        for b in outcome.blocks:
            for c in b.claims:
                n += 1
                rc = status.get(c.claim_id)
                claims.append(dict(claim_id=c.claim_id, block_id=b.block_id, block_kind=b.kind, ordinal=n,
                                   text=c.text, epistemic=c.epistemic, risk_tags=list(c.risk_tags),
                                   status=rc.status if rc else "rendered", reason=rc.reason if rc else None))
                for k, s in enumerate(c.support, 1):
                    it = p.item(s.handle)
                    evidence.append(dict(claim_id=c.claim_id, ordinal=k, handle=s.handle, role=s.role, kind=it.kind,
                                         node_id=it.key, version_ids=list(it.version_ids),
                                         span_start=s.span[0] if s.span else None,
                                         span_end=s.span[1] if s.span else None))
    verdicts = [list(v) for v in (rendered.verdicts if rendered else ())]
    run = dict(request_id=req.request_id, task=req.task, language=req.language, reading_level=req.reading_level,
               question=p.question, as_of=p.as_of.isoformat(), territory=p.territory,
               jurisdictions=list(p.jurisdictions), packet_digest=p.digest(), packet=to_record(p),
               retrieval=retrieval, model=comp.model if comp else None,
               outcome="draft" if isinstance(outcome, Draft) else "failure",
               failure_code=None if isinstance(outcome, Draft) else outcome.code,
               failure_detail=None if isinstance(outcome, Draft) else outcome.detail,
               pipeline=pipeline or PIPELINE)
    run["record_sha256"] = _sha(dict(run=run, prompt=prompt.sha256, completion=completion, claims=claims,
                                     evidence=evidence, verdicts=verdicts))
    return dict(prompt=dict(sha256=prompt.sha256, policy_version=prompt.policy_version,
                            schema_version=prompt.schema_version, messages=list(prompt.messages),
                            json_schema=prompt.json_schema),
                run=run, completion=completion, claims=claims, evidence=evidence, verdicts=verdicts)


def record(req: GenerationRequest, outcome: Draft | GenerationFailure, rendered: RenderedDraft | None,
           retrieval: dict, connect_fn=None) -> str:
    from nizam.storage.generation_record import write_run
    rec = build(req, outcome, rendered, retrieval)
    return write_run(rec, **({"connect_fn": connect_fn} if connect_fn else {}))


@dataclass(frozen=True)
class Replayed:
    request_id: str
    outcome: Draft | GenerationFailure
    rendered: RenderedDraft | None
    mismatches: tuple                # (field, stored, replayed), empty when the replay reproduced the record

    @property
    def exact(self) -> bool:
        return not self.mismatches


def replay(request_id: str, reader=None, connect_fn=None, nli=None, t2_calibration: dict | None = None) -> Replayed:
    """re-run a stored request from its stored reply, through the tiers its record says it ran; `reader` renders
    (the database by default), `nli` is T2's model when the run used T2 (the process's by default)"""
    from nizam.generation.render import DatabaseReader
    from nizam.storage.generation_record import read_run
    run = read_run(request_id, **({"connect_fn": connect_fn} if connect_fn else {}))
    if run is None:
        raise KeyError(request_id)
    packet = from_record(run["packet"])
    mism = []
    if packet.digest() != run["packet_digest"]:
        mism.append(("packet_digest", run["packet_digest"], packet.digest()))
    req = GenerationRequest(request_id=run["request_id"], task=run["task"], packet=packet, language=run["language"],
                            reading_level=run["reading_level"])
    prompt = compile_prompt(req)
    if prompt.sha256 != run["prompt_sha256"]:
        mism.append(("prompt_sha256", run["prompt_sha256"], prompt.sha256))
    c = run["completion"]
    store = {}
    if c:
        store[request_key(ProviderRequest(messages=tuple(run["messages"]), json_schema=run["json_schema"],
                                          schema_version=run["schema_version"]))] = ProviderCompletion(
            text=c["text"], finish=c["finish"], model=c["model"], usage=c["usage"] or {})
    outcome = propose(req, ReplayProvider(store))
    rendered = None
    if isinstance(outcome, Draft):
        rendered = t1.apply(render(outcome, packet, reader or DatabaseReader()), packet)
        ran = run.get("pipeline") or {}
        # D-349: T1 runs as built today; a record made under another T1 says so, so a changed verdict is explained
        # D-350: so do T0 and the renderer
        for tier in ("t0", "render", "t1"):
            if ran.get(tier) and ran[tier] != PIPELINE[tier]:
                mism.append((f"{tier}_version", ran[tier], PIPELINE[tier]))
        from nizam.generation.generate import withheld_record
        if withheld_record(outcome) != (ran.get("withheld") or []):      # D-395
            mism.append(("withheld", ran.get("withheld") or [], withheld_record(outcome)))
        if [list(x) for x in outcome.mended] != [list(x) for x in ran.get("mended") or []]:      # D-424
            mism.append(("mended", ran.get("mended") or [], [list(x) for x in outcome.mended]))
        if ran.get("t2"):
            from nizam.generation import t2 as _t2
            if nli is None:
                from nizam.inference.nli import nli as _nli
                nli = _nli()
            if nli.info.key != ran["t2"]:
                mism.append(("t2_model", ran["t2"], nli.info.key))
            rendered = _t2.apply(rendered, packet, nli, t2_calibration)
        if ran.get("t4"):
            from nizam.generation import t4 as _t4
            rendered = _t4.register(rendered)
        got = [(cl.claim_id, cl.status, cl.reason) for cl in rendered.claims]
        want = [(cl["claim_id"], cl["status"], cl["reason"]) for cl in run["claims"]]
        if got != want:
            mism.append(("claims", want, got))
        gv = [tuple(v) for v in rendered.verdicts]
        if gv != [tuple(v) for v in run["verdicts"]]:
            mism.append(("verdicts", run["verdicts"], gv))
        if ran.get("urdu"):
            # D-367: the Urdu step's reply re-read and every item re-judged by today's parity check; its English must
            # be the claims and questions this replay verified
            from nizam.generation import t4 as _t4
            from nizam.generation import urdu as _urdu
            rec = ran["urdu"]
            if rec.get("check") != _urdu.BILINGUAL_VERSION:
                mism.append(("bilingual_version", rec.get("check"), _urdu.BILINGUAL_VERSION))
            ans = _t4.gate(rendered, packet)
            if isinstance(ans, _t4.VerifiedAnswer):
                srcs = _urdu.sources(ans)
                if srcs != [(i["id"], i["en"]) for i in rec.get("items") or ()]:
                    mism.append(("urdu_sources", [(i["id"], i["en"]) for i in rec.get("items") or ()], srcs))
                sha = _urdu.prompt_sha256(_urdu.messages(srcs, req.reading_level),
                                          _urdu.schema([i for i, _ in srcs]))
                if sha != rec.get("prompt_sha256"):
                    mism.append(("urdu_prompt_sha256", rec.get("prompt_sha256"), sha))
            want_u = [(i["id"], i["verdict"], i["reason"]) for i in rec.get("items") or ()]
            got_u = _urdu.rejudge(rec)
            if got_u != want_u:
                mism.append(("urdu", want_u, got_u))
        if ran.get("reply"):
            # D-423: the reply's stored completion re-read and every sentence re-judged by today's checks, from the
            # answer this replay verified; its prompt must be the one recorded
            from nizam.generation import reply as _reply
            from nizam.generation import t4 as _t4
            rec = ran["reply"]
            if rec.get("check") != _reply.REPLY_CHECK_VERSION:
                mism.append(("reply_check_version", rec.get("check"), _reply.REPLY_CHECK_VERSION))
            ans = _t4.gate(rendered, packet)
            if isinstance(ans, _t4.VerifiedAnswer):
                again = _reply.rejudge(_reply.with_frame(ans, packet, reader or DatabaseReader()), packet, rec)
                if again.prompt_sha256 != rec.get("prompt_sha256"):
                    mism.append(("reply_prompt_sha256", rec.get("prompt_sha256"), again.prompt_sha256))
                got_r = [list(v) for v in again.verdicts]
                if got_r != [list(v) for v in rec.get("verdicts") or ()]:
                    mism.append(("reply", rec.get("verdicts"), got_r))
    else:
        if run["outcome"] != "failure" or outcome.code != run["failure_code"]:
            mism.append(("outcome", (run["outcome"], run["failure_code"]), ("failure", outcome.code)))
    return Replayed(request_id=request_id, outcome=outcome, rendered=rendered, mismatches=tuple(mism))
