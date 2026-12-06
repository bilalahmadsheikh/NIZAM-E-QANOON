"""Judgment summaries, precomputed (docs/07 §11 "Judgment summary"; docs/JUDGMENT-SUMMARY.md S-5; D-293).

    python -m nizam.workers.summary_jobs enqueue (--judgment ID ... | --court CODE [--limit N]) [--model ALIAS]
    python -m nizam.workers.summary_jobs run --writer-url URL [--model ALIAS] [--once] [--owner NAME]
    python -m nizam.workers.summary_jobs import PROMPTS_JSONL REPLIES_JSONL [--model ALIAS]

A summary has no user input (its inputs are a released judgment and the pipeline), so it is generated once and stored
(judgment_summary, 0153), never per reader. `run` leases a job (FOR UPDATE SKIP LOCKED), rebuilds the judgment's packet
(summary_packet), calls the pinned writer through generate() -- every tier, recorded (INV-3) -- and stores the outcome
with the job's completion in one transaction. The model call holds no transaction open (docs/07 §6).
  * a provider fault (the writer unreachable) returns the job to the queue with a backoff, within max_attempts;
  * a quality outcome (T0 refusal, truncation, an incomplete summary) is stored as it is: no retry loop (docs/07 §11);
  * a refusal before the writer (too long for one pass, no text, not released) closes the job as failed, nothing
    stored -- S-6 reads the long judgments section by section.
`import` stores the replies of a Kaggle run (tools/kaggle/summary_e2e.py) through the same generate() path with the
reply replayed: a reply is imported only if the judgment's packet rebuilt now has the digest of the packet its prompt
was compiled from (the judgment was not re-read since).

The anonymous container binds no durable writer (docs/11): nothing here runs on a reader's request. L6 identity adds a
signed-in request path later; until then summaries are enqueued by an operator.
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import sys
import uuid
from dataclasses import asdict

from nizam.domain.precedent.summary import WRITER_ALIAS, pipeline_key  # noqa: F401  (re-exported for callers)
from nizam.storage import summary_store as S

LEASE_S = 900


def _blocks(out) -> list[dict]:
    return [dict(block_id=b.block_id, kind=b.kind,
                 claims=[dict(claim_id=c.claim_id, text=c.text, citations=list(c.citations),
                              quotes=[asdict(q) for q in c.quotes]) for c in b.claims])
            for b in out.blocks]


def summarise(judgment_id: str, provider, model: str, connect_fn=None, job_id: str | None = None,
              mode: str = "citizen"):
    """one judgment through generate(); returns ('stored', None, row) | ('provider_fault', code, None) |
    ('refused', code, None). Storing the row and, for a job, its completion is the caller's one transaction.
    A judgment over one pass is read section by section (S-6, D-295): one recorded run per section, in reading order,
    from the same provider, then joined by summary.combine with no further model call."""
    from nizam.domain.precedent.summary import (SummaryRefusal, combine, sections_digest, source_digest,
                                                summary_packet, summary_sections)
    from nizam.generation import t4
    from nizam.generation.contracts import GenerationFailure
    packet = summary_packet(judgment_id)
    if isinstance(packet, SummaryRefusal) and packet.code == "TOO_LONG_FOR_ONE_PASS":
        packets = summary_sections(judgment_id)
        if isinstance(packets, SummaryRefusal):
            return "refused", packets.code, None
        outs, runs = [], []
        for p in packets:
            out, run_id = _one(judgment_id, p, provider, model, connect_fn, job_id, mode)
            if isinstance(out, GenerationFailure) and out.code == "PROVIDER_UNAVAILABLE":
                return "provider_fault", out.code, None
            outs.append((p, out))
            runs.append(run_id)
        import hashlib
        joined = combine(outs)
        row = dict(judgment_id=str(judgment_id), decided_on=packets[0].as_of, pipeline_key=pipeline_key(model, mode),
                   packet_digest=hashlib.sha256("|".join(p.digest() for p in packets).encode()).hexdigest(),
                   source_digest=sections_digest(packets), run_id=runs[0], job_id=job_id, section_runs=runs,
                   outcome=joined["outcome"], blocks=joined.get("blocks"), citations=joined.get("citations"),
                   dropped=joined.get("dropped", ()), reasons=joined.get("reasons", ()),
                   failure_code=joined.get("failure_code"))
        return "stored", None, row
    if isinstance(packet, SummaryRefusal):
        return "refused", packet.code, None
    out, run_id = _one(judgment_id, packet, provider, model, connect_fn, job_id, mode)
    if isinstance(out, GenerationFailure) and out.code == "PROVIDER_UNAVAILABLE":
        return "provider_fault", out.code, None
    row = dict(judgment_id=str(judgment_id), decided_on=packet.as_of, pipeline_key=pipeline_key(model, mode),
               packet_digest=packet.digest(), source_digest=source_digest(packet), run_id=run_id, job_id=job_id)
    if isinstance(out, t4.VerifiedAnswer):
        row.update(outcome="verified", blocks=_blocks(out),
                   citations={h: asdict(c) for h, c in out.citations.items()}, dropped=out.dropped)
    elif isinstance(out, t4.AnswerIncomplete):
        row.update(outcome="incomplete", reasons=out.reasons)
    else:
        row.update(outcome="failure", failure_code=out.code, reasons=(out.detail,))
    return "stored", None, row


def _one(judgment_id, packet, provider, model, connect_fn, job_id, mode="citizen"):
    """one packet (a whole judgment or one section) through generate(), recorded (INV-3)"""
    from nizam.generation.contracts import GenerationRequest
    from nizam.generation.generate import generate_recorded
    req = GenerationRequest(request_id=f"summary:{judgment_id}:{uuid.uuid4().hex[:12]}", task="judgment_summary",
                            packet=packet, reading_level=mode)
    retrieval = dict(kind="judgment_summary", judgment_id=str(judgment_id), coverage=packet.coverage,
                     job_id=job_id, pipeline_key=pipeline_key(model, mode))
    return generate_recorded(req, provider, retrieval, connect_fn=connect_fn)


def run_once(provider, model: str, owner: str, connect_fn=None) -> str | None:
    """lease one job and finish it; None when the queue is empty"""
    from nizam.storage.db import connect
    cf = connect_fn or connect
    with cf() as conn:
        job = S.lease(conn, owner, LEASE_S)
    if job is None:
        return None
    job = dict(job) if not isinstance(job, dict) else job
    scope = job["scope_json"] if isinstance(job["scope_json"], dict) else json.loads(job["scope_json"])
    from nizam.domain.precedent.summary import mode_of
    mode = mode_of(scope.get("pipeline_key") or "")
    if scope.get("pipeline_key") != pipeline_key(model, mode):
        with cf() as conn:                      # a job for another writer or policy is not run by this one
            S.fail(conn, job["id"], owner, "PIPELINE_MISMATCH")
        return f"{job['id']} failed: PIPELINE_MISMATCH"
    what, code, row = summarise(scope["judgment_id"], provider, model, connect_fn, job_id=job["id"], mode=mode)
    with cf() as conn:
        if what == "provider_fault":
            st = S.fail(conn, job["id"], owner, code, retry_after_s=60 * int(job["attempts"]))
            return f"{job['id']} {st}: {code}"
        if what == "refused":
            S.fail(conn, job["id"], owner, code)
            return f"{job['id']} failed: {code}"
        sid = S.store(conn, **row)              # transaction B: the result and the job's completion together
        S.succeed(conn, job["id"], owner, f"judgment_summary:{sid}")
        return f"{job['id']} succeeded: {row['outcome']} ({sid})"


def import_replies(prompts_path: str, replies_path: str, model: str, connect_fn=None) -> dict:
    """a Kaggle run's replies stored through the same summarise() path, replayed in reading order. A judgment read in
    sections is imported only when every section has its reply. Each prompt must still be the one compiled now from
    the judgment as held (INV-3: the record holds the prompt the model read); a changed judgment or prompt is skipped,
    counted."""
    from nizam.domain.precedent.summary import (SummaryRefusal, source_digest, summary_packet, summary_sections)
    from nizam.generation.contracts import GenerationRequest, ProviderCompletion
    from nizam.generation.packet import from_record
    from nizam.generation.prompt import compile_prompt
    from nizam.generation.providers.fake import ScriptedProvider
    from nizam.storage.db import connect
    cf = connect_fn or connect
    prompts = [json.loads(x) for x in open(prompts_path, encoding="utf-8")]
    replies = {json.loads(x)["qid"]: json.loads(x) for x in open(replies_path, encoding="utf-8")
               if int(json.loads(x).get("k", 0)) == 0}
    by_j: dict = {}
    for p in prompts:
        if p.get("task") == "judgment_summary":
            by_j.setdefault(p["packet"]["items"][0]["judgment_id"], []).append(p)
    counts: dict = {}

    def count(k):
        counts[k] = counts.get(k, 0) + 1
    for jid, ps in by_j.items():
        ps.sort(key=lambda p: int((p["packet"].get("coverage") or {}).get("section") or 0))
        now = summary_packet(jid)
        if isinstance(now, SummaryRefusal) and now.code == "TOO_LONG_FOR_ONE_PASS":
            now = summary_sections(jid)
        now = (now,) if not isinstance(now, (tuple, SummaryRefusal)) else now
        if isinstance(now, SummaryRefusal) or len(now) != len(ps) or any(
                source_digest(n) != source_digest(from_record(p["packet"])) for n, p in zip(now, ps)):
            count("source_changed")
            continue
        mode = ps[0].get("reading_level", "citizen")
        if any(compile_prompt(GenerationRequest(request_id="import", task="judgment_summary", packet=n,
                                                reading_level=mode)).sha256
               != p.get("prompt_sha256") for n, p in zip(now, ps)):
            count("prompt_changed")
            continue
        rs = [replies.get(p["qid"]) for p in ps]
        if any(r is None or r.get("failure") or not r.get("text") for r in rs):
            count("no_reply")
            continue
        provider = ScriptedProvider(*[ProviderCompletion(text=r["text"], finish=r.get("finish") or "stop",
                                                         model=model, usage=r.get("usage") or {}) for r in rs],
                                    model=model)
        what, code, row = summarise(jid, provider, model, connect_fn, mode=mode)
        if what != "stored":
            count(code)
            continue
        with cf() as conn:
            S.store(conn, **row)
        count(row["outcome"] + (" (sections)" if row.get("section_runs") else ""))
    return counts


def main() -> int:
    ap = argparse.ArgumentParser(prog="python -m nizam.workers.summary_jobs")
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("enqueue")
    e.add_argument("--judgment", nargs="*", default=[])
    e.add_argument("--court")
    e.add_argument("--limit", type=int, default=100)
    e.add_argument("--model", default=WRITER_ALIAS)
    e.add_argument("--mode", default="citizen", choices=("citizen", "lawyer", "judge", "student"))
    r = sub.add_parser("run")
    r.add_argument("--writer-url", default=os.environ.get("NIZAM_WRITER_URL"))
    r.add_argument("--model", default=WRITER_ALIAS)
    r.add_argument("--owner", default=f"{socket.gethostname()}:{os.getpid()}")
    r.add_argument("--once", action="store_true")
    i = sub.add_parser("import")
    i.add_argument("prompts")
    i.add_argument("replies")
    i.add_argument("--model", default=WRITER_ALIAS)
    a = ap.parse_args()
    from nizam.storage.db import connect
    if a.cmd == "enqueue":
        ids = list(a.judgment)
        with connect() as conn:
            if a.court:
                ids += [str(x[0]) for x in conn.execute(
                    """SELECT j.id FROM v_release_judgment j WHERE j.court_code = %s
                        ORDER BY j.decided_on DESC, j.id LIMIT %s""", (a.court, a.limit)).fetchall()]
            made = sum(S.enqueue(conn, j, pipeline_key(a.model, a.mode))[1] for j in ids)
        print(json.dumps(dict(asked=len(ids), enqueued=made, pipeline_key=pipeline_key(a.model, a.mode))))
        return 0
    if a.cmd == "import":
        print(json.dumps(import_replies(a.prompts, a.replies, a.model), indent=1))
        return 0
    if not a.writer_url:
        print("the writer's URL is needed (--writer-url or NIZAM_WRITER_URL)", file=sys.stderr)
        return 2
    from nizam.generation.providers.openai_compat import OpenAICompatProvider
    provider = OpenAICompatProvider(a.writer_url, a.model, extra_body={"chat_template_kwargs": {"enable_thinking": False}},
                                    timeout_s=900)
    while True:
        msg = run_once(provider, a.model, a.owner)
        if msg is None:
            print("queue empty")
            return 0
        print(msg, flush=True)
        if a.once:
            return 0


if __name__ == "__main__":
    raise SystemExit(main())
