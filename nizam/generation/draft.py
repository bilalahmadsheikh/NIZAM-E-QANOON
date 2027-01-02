"""propose(request, provider) -> Draft | GenerationFailure: G0's one entry point (docs/05 §4, §13 G0).

compile the prompt -> one provider call -> finish reason -> strict JSON -> the request's own schema -> T0 words and
support -> a Draft. One call, no retry and no repair prompt (docs/05 §7: "Try again creates a differently worded risk,
not external evidence"). The raw completion is kept on both outcomes, for the INV-3 record G1 persists.
"""
from __future__ import annotations

from pydantic import ValidationError

from nizam.generation import t0
from nizam.generation.contracts import (Block, Claim, Draft, GenerationFailure, GenerationRequest, LLMProvider,
                                        MissingFact, ProviderCompletion, ProviderFailure, ProviderRequest,
                                        SupportRef, output_model)
from nizam.generation.prompt import compile_prompt

_PROVIDER_CODES = {"PROVIDER_REFUSAL": "PROVIDER_REFUSAL", "TRUNCATED": "TRUNCATED"}


def propose(req: GenerationRequest, provider: LLMProvider, model_snapshot: str | None = None,
            max_tokens: int = 2000, temperature: float = 0.0, on_stream=None) -> Draft | GenerationFailure:
    """temperature: 0 for answers (docs/05 §5: low variance); above 0 only to sample training candidates (D-207).
    on_stream (D-399): the provider streams the same request and reports its progress to it; the reply is checked
    exactly as an unstreamed one, only once it is whole"""
    prompt = compile_prompt(req)

    def fail(code, detail, completion=None):
        return GenerationFailure(code=code, detail=detail, request_id=req.request_id, prompt_sha256=prompt.sha256,
                                 completion=completion)

    preq = ProviderRequest(
        messages=prompt.messages, json_schema=prompt.json_schema, schema_version=prompt.schema_version,
        model_snapshot=model_snapshot, max_tokens=max_tokens, temperature=temperature,
        prefix_cache_key=f"{prompt.policy_version}|{prompt.schema_version}")
    out = provider.complete(preq) if on_stream is None else provider.complete(preq, on_stream=on_stream)
    if isinstance(out, ProviderFailure):
        return fail(_PROVIDER_CODES.get(out.code, "PROVIDER_UNAVAILABLE"), f"{out.code}: {out.detail}")
    if not isinstance(out, ProviderCompletion):
        return fail("PROVIDER_UNAVAILABLE", f"the provider returned {type(out).__name__}")
    if out.finish == "length":
        return fail("TRUNCATED", "the reply reached its token limit", out)
    if out.finish == "refusal":
        return fail("PROVIDER_REFUSAL", "the provider refused", out)
    if out.finish != "stop":
        return fail("PROVIDER_UNAVAILABLE", f"finish reason {out.finish!r}", out)
    p = req.packet
    try:
        obj = t0.parse(out.text)
        model = output_model(p.handles, req.task)                     # the task's own schema (D-289)
        try:
            parsed = model.model_validate(obj, strict=True)
        except ValidationError as e:
            first = e.errors()[0]
            raise t0.T0Error("SCHEMA_INVALID", f"{'.'.join(str(x) for x in first['loc'])}: {first['msg']}") from None
        d = parsed.model_dump()
        withheld = mended = slipped = ()
        if req.task == "legal_answer":
            d, slipped = t0.mend_slips(d, p)            # D-487: a slip of the press the writer copied
            d, ended = t0.whole_words(d, p)             # D-491: a quotation that stopped inside a word
            slipped += ended
        errs = t0.all_errors(d, p)
        if errs and req.task == "legal_answer":         # D-424: a slip of copying is put right from the record
            d, mended = t0.mend_quotes(d, p)
            d, refiled = t0.refile(d, p)                # D-485: a court's words filed as the law's go under their case
            d, unnumbered = t0.mend_references(d, p)    # D-489: a number the writer copied from the law it cites
            mended += refiled + unnumbered
            errs = t0.all_errors(d, p) if mended else errs
        if errs:
            # D-395 (owner): failing judgment claims are withheld when they are the reply's only T0 errors (an answer
            # only; a judgment summary is all judgment claims). What is left must cross T0 untouched, or the whole
            # reply fails as before, with the same first error
            # D-457: and so is a failing claim about the law, where nothing kept depends on it
            # D-423: a claim stated twice, when that is the only error, loses its second copy
            kept = (t0.drop_repeats(d, errs) or t0.withhold(d, p, errs)) if req.task == "legal_answer" else None
            if kept is None or t0.all_errors(kept[0], p):
                forb = [m for _, code, m in errs if code == "FORBIDDEN_CONTENT"]
                if forb:
                    raise t0.T0Error("FORBIDDEN_CONTENT", forb[0])
                raise t0.T0Error("SUPPORT_INVALID", "; ".join(m for _, _, m in errs[:5]))
            d, withheld = kept
    except t0.T0Error as e:
        return fail(e.code, e.detail, out)
    blocks = tuple(
        Block(block_id=b["block_id"], kind=b["kind"], claims=tuple(
            # a summary claim states what the judgment says: source_stated, no risk tags (its schema has neither)
            Claim(claim_id=c["claim_id"], text=c["text"], epistemic=c.get("epistemic", "source_stated"),
                  risk_tags=tuple(c.get("risk_tags", ())),
                  support=tuple(SupportRef(handle=s["handle"], role=s["role"], quote=s.get("quote"),
                                           span=(s["span"]["start"], s["span"]["end"]) if s.get("span") else
                                           t0.locate(s["quote"], p.item(s["handle"]).text) if s.get("quote") else None)
                                for s in c["support"]))
            for c in b["claims"]))
        for b in d["blocks"])
    facts = tuple(MissingFact(fact_id=f["fact_id"], question=f["question"], turns_on=tuple(f["turns_on"]))
                  for f in d.get("missing_facts", ()))
    return Draft(request_id=req.request_id, blocks=blocks, missing_facts=facts, packet_digest=p.digest(),
                 prompt_sha256=prompt.sha256, completion=out, withheld=withheld, mended=slipped + mended)
