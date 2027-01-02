"""IGenerate (docs/05 §3.1, §4; D-197): one request through every tier, recorded.

    out = generate(request, provider, retrieval=retrieval_of(context))
    out -> VerifiedAnswer | AnswerIncomplete | GenerationFailure

propose (T0) -> render (citations from records, exact quotes) -> T1 -> [T2 (NLI), off by default: D-201] -> T4
register -> T4 whole-answer gate. Every outcome of a non-anonymous request is recorded with every verdict (INV-3); an anonymous request is never
recorded. Abstention never enters: the request's packet was built from a passing GroundingContext (INV-2).
"""
from __future__ import annotations

import os

from nizam.generation import reply as _reply
from nizam.generation import t1, t2, t4
from nizam.generation.contracts import Draft, GenerationRequest, LLMProvider
from nizam.generation.draft import propose
from nizam.generation.render import DatabaseReader, render


def t2_enabled() -> bool:
    """D-201 (owner, 30 Nov): no claim-checking model for now; T2 runs only when NIZAM_T2=on"""
    return os.environ.get("NIZAM_T2", "off") == "on"


# D-293: a judgment summary's reply may run past an answer's 2,000 tokens; it is never cut (S-4 ran at 8,000)
SUMMARY_MAX_TOKENS = 8000


def withheld_record(draft: Draft) -> list:
    """D-395: a draft's withheld judgment claims as the INV-3 record keeps them"""
    return [dict(claim=c, judgments=list(j), reason=r) for c, j, r in draft.withheld]


def generate(req: GenerationRequest, provider: LLMProvider, retrieval: dict, reader=None, nli=None,
             t2_calibration: dict | None = None, record: bool = True, connect_fn=None, t2_check: bool | None = None,
             urdu_provider: LLMProvider | None = None, on_stream=None, reply_provider: LLMProvider | None = None):
    return generate_recorded(req, provider, retrieval, reader, nli, t2_calibration, record, connect_fn, t2_check,
                             urdu_provider, on_stream=on_stream, reply_provider=reply_provider)[0]


def generate_recorded(req: GenerationRequest, provider: LLMProvider, retrieval: dict, reader=None, nli=None,
                      t2_calibration: dict | None = None, record: bool = True, connect_fn=None,
                      t2_check: bool | None = None, urdu_provider: LLMProvider | None = None,
                      on_stream=None, reply_provider: LLMProvider | None = None) -> tuple:
    """generate(), returning (outcome, the INV-3 run id or None when not recorded): a stored artefact names its run
    (judgment_summary.run_id, D-293). `urdu_provider` writes a language=ur answer's Urdu (D-367: the base model); the
    writer itself when not given."""
    import time
    from dataclasses import replace

    from nizam.generation import urdu as _urdu
    from nizam.generation.contracts import GenerationFailure
    use_t2 = t2_enabled() if t2_check is None else t2_check
    summary = req.task == "judgment_summary"
    t0 = time.perf_counter()
    # D-399: on_stream sees the writer's progress (reading, the text so far) and, for an Urdu answer, ("urdu", None)
    # before that step; it is for progress only, and the reply is checked once whole, exactly as without it
    draft = propose(req, provider, **({"max_tokens": SUMMARY_MAX_TOKENS} if summary else {}),
                    **({"on_stream": on_stream} if on_stream is not None else {}))
    t1_ = time.perf_counter()
    rendered = None
    out = draft
    if isinstance(draft, Draft):
        rendered = t1.apply(render(draft, req.packet, reader or DatabaseReader(connect_fn)), req.packet)
        if use_t2:
            if nli is None:
                from nizam.inference.nli import nli as _nli
                nli = _nli()
            rendered = t2.apply(rendered, req.packet, nli, t2_calibration)
        rendered = t4.register(rendered)
        out = t4.gate(rendered, req.packet)
    # D-366: the writer's call and the checks (render, T1, T2, T4), in milliseconds, kept with the run
    timing_ms = dict(writer=round((t1_ - t0) * 1000), checks=round((time.perf_counter() - t1_) * 1000))
    # D-367: a reader who asked for Urdu gets the same verified answer, each claim and question explained in Urdu and
    # checked against its English (urdu.parity); one that fails is shown in its verified English. The model being down
    # is the writer being down (D-364): no answer is shown in a language the reader did not ask for in its place.
    # D-423: the verified answer written for the reader (reply.compose), every sentence checked again; a sentence that
    # fails is shown as the claims it rests on. One call, no retry; the base writer, as for the Urdu step
    written = None
    if req.task == "legal_answer" and req.language == "en" and isinstance(out, t4.VerifiedAnswer) and _reply.enabled():
        if on_stream is not None:
            on_stream("reply", None)
        t_r = time.perf_counter()
        framed = _reply.with_frame(out, req.packet, reader or DatabaseReader(connect_fn))      # D-424
        written = _reply.compose(framed, req.packet, reply_provider or urdu_provider or provider,
                                 reading_level=req.reading_level)
        timing_ms["reply"] = round((time.perf_counter() - t_r) * 1000)   # the call and its checks
        out = _reply.only_used(framed, written, out.citations)
    explained = None
    if req.language == "ur" and req.task == "legal_answer" and isinstance(out, t4.VerifiedAnswer):
        if on_stream is not None:
            on_stream("urdu", None)
        explained = _urdu.explain(out, urdu_provider or provider, req.reading_level)
        timing_ms["urdu"] = explained.ms
        if explained.failure == "PROVIDER_UNAVAILABLE":
            out = GenerationFailure(code="PROVIDER_UNAVAILABLE", detail=f"the Urdu step: {explained.detail}",
                                    request_id=req.request_id, prompt_sha256=draft.prompt_sha256)
        else:
            out = replace(out, urdu=explained)
    run_id = None
    if record and not req.anonymous:
        from nizam.generation.record import PIPELINE, build
        from nizam.storage.generation_record import write_run
        pipeline = dict(PIPELINE, t2=getattr(getattr(nli, "info", None), "key", None) if use_t2 else None,
                        t2_mode="on" if use_t2 else "off (D-201)",
                        t4="nizam.t4/3",          # /3 D-472: a failed note on a law nothing shown cites goes alone. /2 D-350: statutory precedence disclosed from the link record
                        answer="verified" if isinstance(out, t4.VerifiedAnswer) else getattr(out, "code", None),
                        timing_ms=timing_ms)
        if explained is not None:
            pipeline["urdu"] = explained.record()
        if written is not None:
            pipeline["reply"] = written.record()
        if isinstance(draft, Draft) and draft.withheld:
            # D-395: the judgment claims T0 withheld, so a replay can show exactly what the reader was not shown
            pipeline["withheld"] = withheld_record(draft)
        if isinstance(draft, Draft) and draft.mended:   # D-424: what the writer slipped on, and what was done
            pipeline["mended"] = [list(x) for x in draft.mended]
        if summary:                                     # the summary's own schema and policy ran (D-289), not the answer's
            from nizam.generation.prompt import SUMMARY_POLICY_VERSION
            pipeline.update(schema=req.schema_version, policy=SUMMARY_POLICY_VERSION)
        rec = build(req, draft, rendered, retrieval, pipeline=pipeline)       # sealed with the pipeline it ran
        run_id = write_run(rec, **({"connect_fn": connect_fn} if connect_fn else {}))
    return out, run_id
