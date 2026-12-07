"""The judgment-summary packet (D-288, docs/JUDGMENT-SUMMARY.md, slice S-1): one released judgment, sealed for L4.

    packet = summary_packet(judgment_id)               # EvidencePacket | SummaryRefusal
    req = GenerationRequest(request_id=..., task="judgment_summary", packet=packet)

What it holds:
  * every released body paragraph of the judgment, in reading order, as SHOWN (withheld names replaced, D-131), each
    a citable paragraph (kind judgment_paragraph, role paragraph) with its record citation (paragraph_hits);
  * the provisions the judgment cites that resolve (the linker, D-119), each as the court read it: the version the link
    names, else the version operative on the decision date (kind provision, role reference), with its status now.
The packet's as_of is the decision date: a summary states the law as the court read it (INV-5); a provision amended or
repealed since says so in its facts, and the renderer shows it (S-3).
A judgment longer than one pass (MAX_ONE_PASS_CHARS of body text) is refused here, not cut: section by section is S-6.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from nizam.generation.packet import EvidencePacket, PacketItem

WRITER_ALIAS = "qwen4-35b-a3b-q4km"          # D-278: Qwen4-35B-A3B Q4_K_M, the served id (gpu_e2e.GEN_CONFIG)
CHECKS = "t0/1,render/1,t1/1+outcome,t4/1"   # the tiers a stored summary passed (T2 off, D-201)


def pipeline_key(model: str = WRITER_ALIAS, mode: str = "citizen") -> str:
    """what a stored summary depends on besides the judgment (D-293): the summary policy and schema, the writer, the
    checks. A change to any of them is a new key, so old summaries are never served as the new pipeline's"""
    from nizam.generation.contracts import SUMMARY_SCHEMA_VERSION
    from nizam.generation.prompt import SUMMARY_POLICY_VERSION
    return f"{SUMMARY_POLICY_VERSION}|{SUMMARY_SCHEMA_VERSION}|{model}|{CHECKS}|{mode}"      # D-308: one per audience


def mode_of(key: str) -> str:
    """the audience a pipeline key was made for (D-308)"""
    from nizam.generation.contracts import READING_LEVELS
    m = key.rsplit("|", 1)[-1]
    return m if m in READING_LEVELS else "citizen"


MAX_ONE_PASS_CHARS = 150_000          # about 45k tokens: 64,203 of 64,273 released judgments (D-288)
SC = "Supreme Court of Pakistan"


@dataclass(frozen=True)
class SummaryRefusal:
    code: str                          # NOT_RELEASED | TOO_LONG_FOR_ONE_PASS | NO_TEXT
    detail: str


def summary_packet(judgment_id: str, repo=None, as_of: date | None = None) -> EvidencePacket | SummaryRefusal:
    """as_of: the day the reader asks (today by default). It sets only each provision's status_now (amended or
    repealed since the decision, D-291); the provisions' text and the packet's own as_of are the decision date's."""
    got = _read(judgment_id, repo, as_of or date.today())
    if isinstance(got, SummaryRefusal):
        return got
    head, ids, hits, total, provisions = got
    if total > MAX_ONE_PASS_CHARS:
        return SummaryRefusal("TOO_LONG_FOR_ONE_PASS",
                              f"{total} characters of body text; read section by section (S-6), never cut")
    return _packet(judgment_id, head, ids, hits, provisions,
                   coverage=dict(paragraphs=len(ids), body_chars=total, provisions_cited=len(provisions)))


SECTION_CHARS = 100_000               # S-6 (D-295): a section's body text; with its provisions (<= 23k measured) and
                                      # the policy, ~165k characters (~50k tokens): one 64k slot with an 8,000-token
                                      # reply and a margin (120k gave a 185,743-character prompt, too close)


def summary_sections(judgment_id: str, repo=None, as_of: date | None = None) -> tuple | SummaryRefusal:
    """S-6 (D-295): a judgment over one pass, as consecutive sections of whole paragraphs, each at most SECTION_CHARS
    of body text, each with every provision the judgment cites. Every paragraph is in exactly one section: nothing is
    trimmed. A single paragraph longer than a section is refused (PARAGRAPH_TOO_LONG), never cut: it is a segmentation
    defect (a paragraph number the parser missed) to repair in L1. A judgment that fits one pass is not sectioned."""
    got = _read(judgment_id, repo, as_of or date.today())
    if isinstance(got, SummaryRefusal):
        return got
    head, ids, hits, total, provisions = got
    if total <= MAX_ONE_PASS_CHARS:
        return SummaryRefusal("FITS_ONE_PASS", "read whole with summary_packet")
    body = [p for p in ids if p in hits and hits[p]["text"].strip()]
    longest = max(body, key=lambda p: len(hits[p]["text"]))
    if len(hits[longest]["text"]) > SECTION_CHARS:
        return SummaryRefusal("PARAGRAPH_TOO_LONG", f"paragraph {hits[longest]['citation']} has "
                              f"{len(hits[longest]['text'])} characters: a segmentation defect to repair, never cut")
    parts, cur, size = [], [], 0
    for p in body:
        n = len(hits[p]["text"])
        if cur and size + n > SECTION_CHARS:
            parts.append(cur)
            cur, size = [], 0
        cur.append(p)
        size += n
    parts.append(cur)
    return tuple(_packet(judgment_id, head, part, hits, provisions,
                         coverage=dict(paragraphs=len(part), body_chars=sum(len(hits[p]["text"]) for p in part),
                                       provisions_cited=len(provisions), section=k, sections=len(parts),
                                       judgment_paragraphs=len(body)))
                 for k, part in enumerate(parts, 1))


def sections_digest(packets: tuple) -> str:
    """a sectioned summary's source digest: every section's items, in order (as source_digest for one packet)"""
    import hashlib
    return hashlib.sha256("|".join(source_digest(p) for p in packets).encode("utf-8")).hexdigest()


BLOCK_ORDER = ("case_facts", "issues", "arguments", "holding", "reasoning", "observations", "law_applied", "outcome")


def combine(sections: list) -> dict:
    """S-6 (D-295): the section summaries joined, with no further model call. `sections` is [(packet, outcome)] in
    reading order, each outcome a t4.VerifiedAnswer, AnswerIncomplete or GenerationFailure. Every section must have
    verified: a joined summary missing a section could leave out what decided the case. The verified blocks are merged
    by kind (BLOCK_ORDER), claims in reading order; handles are renumbered into one E-sequence over the distinct items
    the claims cite (a provision cited in several sections is one handle). The joined summary must hold a verified
    case_facts claim and a verified holding claim (the summary gate's rule, D-289).
    -> {outcome: verified|incomplete|failure, blocks, citations, dropped, reasons, failure_code}"""
    from nizam.generation import t4
    reasons, failure = [], None
    for k, (_, out) in enumerate(sections, 1):
        if isinstance(out, t4.AnswerIncomplete):
            reasons += [f"section {k}: {r}" for r in out.reasons]
        elif not isinstance(out, t4.VerifiedAnswer):
            failure = failure or getattr(out, "code", "FAILURE")
            reasons.append(f"section {k}: {getattr(out, 'code', 'FAILURE')}")
    if failure:
        return dict(outcome="failure", failure_code=failure, reasons=reasons)
    if reasons:
        return dict(outcome="incomplete", reasons=reasons)
    from dataclasses import asdict, replace
    handle: dict = {}                                   # (item kind, key) -> global handle
    citations, dropped = {}, []
    merged: dict = {kind: [] for kind in BLOCK_ORDER}
    for k, (packet, out) in enumerate(sections, 1):
        local = {}
        for h in sorted(out.citations, key=lambda h: int(h[1:])):
            it = packet.item(h)
            g = handle.setdefault((it.kind, it.key), f"E{len(handle) + 1}")
            local[h] = g
            citations.setdefault(g, asdict(replace(out.citations[h], handle=g)))
        for b in out.blocks:
            for c in b.claims:
                merged.setdefault(b.kind, []).append(dict(
                    claim_id=f"S{k}-{c.claim_id}", text=c.text, citations=[local[h] for h in c.citations],
                    quotes=[dict(asdict(q), handle=local[q.handle]) for q in c.quotes]))
        dropped += [(f"S{k}-{cid}", why) for cid, why in out.dropped]
    blocks = [dict(block_id=f"B{i}", kind=kind, claims=claims)
              for i, (kind, claims) in enumerate(((k_, v) for k_, v in merged.items() if v), 1)]
    missing = [f"no verified {need} claim in any section" for need in ("case_facts", "holding")
               if not any(b["kind"] == need for b in blocks)]
    if missing:
        return dict(outcome="incomplete", reasons=missing)
    return dict(outcome="verified", blocks=blocks, citations=citations, dropped=dropped, reasons=[])


def _read(judgment_id: str, repo, asked: date):
    """(head, body paragraph ids in order, their hits, body characters, provision items) or a refusal"""
    from nizam.storage.judgment_read import JudgmentRead
    own = repo is None
    repo = repo or JudgmentRead()
    if own:
        repo.open()
    try:
        with repo.transaction() as conn:
            head = conn.execute("""SELECT j.id, j.decided_on, j.court_code, r.disposition FROM judgment j
                                    JOIN v_release_judgment r ON r.id = j.id
                                   WHERE j.id = %s::uuid""", (judgment_id,)).fetchone()
            if not head:
                return SummaryRefusal("NOT_RELEASED", "no released judgment has this id")
            ids = [str(r["id"]) for r in conn.execute("""
                SELECT p.id FROM v_release_judgment_paragraph p
                 WHERE p.judgment_id = %s::uuid AND p.kind = 'body' ORDER BY p.ordinal""", (judgment_id,)).fetchall()]
            if not ids:
                return SummaryRefusal("NO_TEXT", "the judgment has no released body paragraphs")
            hits = {str(k): v for k, v in JudgmentRead.paragraph_hits(conn, ids).items()}
            total = sum(len(hits[p]["text"]) for p in ids if p in hits)
            decided = head["decided_on"]
            # the text the court read: each provision's version at the decision date; its status: on the asked day
            sc = {str(k): v for k, v in JudgmentRead.statutes_cited(conn, [judgment_id], decided or asked).items()}
            now = {str(k): v for k, v in JudgmentRead.statutes_cited(conn, [judgment_id], asked).items()}
            status = {str(c["dst_provision_id"]): c["status_now"] for c in now.get(str(judgment_id), [])}
            provisions = _provisions(conn, sc.get(str(judgment_id), []), decided, status)
    finally:
        if own:
            repo.close()
    return head, ids, hits, total, provisions


def _packet(judgment_id, head, ids, hits, provisions, coverage: dict) -> EvidencePacket:
    first = hits[ids[0]]
    decided = head["decided_on"]
    jfacts = (("court", first["court_name"]), ("decided_on", decided.isoformat() if decided else "undated"))
    items = [PacketItem(kind="judgment_paragraph", role="paragraph", key=p, label=hits[p]["citation"],
                        text=hits[p]["text"], judgment_id=str(judgment_id),
                        facts=jfacts + ((("names_withheld", True),) if hits[p]["privacy"]["names_withheld"] else ()))
             for p in ids if p in hits and hits[p]["text"].strip()]
    items += provisions
    return EvidencePacket(question="Summarise this judgment.", as_of=decided or date.today(), territory=None,
                          jurisdictions=(), items=tuple(items),
                          coverage=dict(coverage, supreme_court=first["court_name"] == SC,
                                        # read by T1's outcome check (D-291); kept from the writer (RECORDS_ONLY, D-293)
                                        disposition=head["disposition"]))


def source_digest(packet: EvidencePacket) -> str:
    """what a summary rests on (D-293): the judgment's paragraphs (key, text) and the cited provisions (key, versions
    read), in order. Not the packet's facts: status_now changes with the day asked and the writer never reads it"""
    import hashlib
    import json
    src = [[i.kind, i.key, i.text, list(i.version_ids)] for i in packet.items]
    return hashlib.sha256(json.dumps(src, ensure_ascii=False).encode("utf-8")).hexdigest()


def _provisions(conn, cited: list[dict], decided: date | None, status: dict) -> list[PacketItem]:
    """each resolved cited provision once, as the court read it, with its status on the asked day (`status`, by
    provision id)"""
    out, seen = [], set()
    for c in cited:
        pid = str(c["dst_provision_id"])
        if pid in seen:
            continue
        seen.add(pid)
        vid = c.get("dst_version_id") or c.get("operative_version")
        if not vid:
            continue
        row = conn.execute("SELECT text_en FROM provision_version WHERE id = %s::uuid", (str(vid),)).fetchone()
        # the unit (section, Article, schedule ...) the cited node belongs to: its nearest unit-kind ancestor or itself
        unit = conn.execute("""SELECT u.id FROM provision p JOIN provision u
                                 ON u.instrument_id = p.instrument_id AND p.path <@ u.path AND u.kind::text IN
                                    ('section', 'article', 'schedule', 'order', 'notification', 'division', 'form',
                                     'appendix', 'annexure', 'preamble')
                                WHERE p.id = %s::uuid ORDER BY nlevel(u.path) DESC LIMIT 1""", (pid,)).fetchone()
        text = (row or {}).get("text_en") if row else None
        if not text or not text.strip():
            continue
        out.append(PacketItem(kind="provision", role="reference", key=pid, label=c["citation"], text=text,
                              unit_id=str(unit["id"]) if unit else pid, version_ids=(str(vid),), node_ids=(pid,),
                              facts=(("title", c.get("short_title") or ""), ("year", c.get("year")),
                                     ("instrument_id", str(c.get("instrument_id") or c.get("short_title"))),
                                     ("status_now", status.get(pid, "unknown")),
                                     ("mentions_in_judgment", int(c.get("mentions") or 1)))))
    return out


# ---------------------------------------------------------------------------------------------------------- records

@dataclass(frozen=True)
class SummaryRecords:
    """Everything citable about the judgment a summary describes, read from records, never from the writer (D-291,
    docs/JUDGMENT-SUMMARY.md §1). The view shows these around the verified claim blocks."""
    judgment_id: str
    as_of: date                        # the asked day: status_now, later history and authority are as at it
    citation: str                      # rendered from records (render_judgment_citation)
    court: str
    court_code: str
    seat: str | None
    case_no_printed: str | None
    cases_decided: tuple               # ({case_key, role, case_type_name}, ...), the case record (D-125)
    dates: dict                        # dates_shown: decided_on, or undated with its bounds and reason (D-124)
    bench: tuple                       # the judges as printed
    bench_size: int | None
    parties_display: str | None        # withheld names stay withheld (D-131)
    privacy: dict                      # names_withheld and each category's basis
    neutral_citation: str | None
    source_url: str | None
    laws_applied: tuple                # ({citation, title, year, mentions, status_now}, ...), most mentioned first
    outcome: dict | None               # {disposition, printed, basis}: the parser's reading, the court's sentence
    authority: dict | None             # only when a forum is named: binding / not_binding / not_recorded (A24)
    later_history: tuple               # the appeal chain above it; a machine-read reversal withheld (D-159)
    adverse: dict                      # {verified, awaiting_review}: lawyer-verified treatments are facts (D-160)


def summary_records(judgment_id: str, as_of: date | None = None, forum=None,
                    repo=None) -> SummaryRecords | SummaryRefusal:
    """The records of one released judgment as at `as_of` (today by default). A judgment decided after `as_of` did
    not exist then and is refused (INV-5). The outcome is the recorded disposition only, with the sentence it was read
    from; 'disposed' and 'adjourned' are shown as recorded. Authority is computed only for a named forum: a court
    code, or authority.Subordinate(territory) for the courts below a High Court, as precedent search takes it."""
    from nizam.retrieval.precedent import _authority
    from nizam.storage import authority as A
    from nizam.storage.judgment_read import JudgmentRead
    asked = as_of or date.today()
    own = repo is None
    repo = repo or JudgmentRead()
    if own:
        repo.open()
    try:
        d = repo.judgment(judgment_id, asked)
        if d is None:
            return SummaryRefusal("NOT_RELEASED", f"no released judgment with this id was decided by {asked}")
        history = repo.later_history(judgment_id, asked)
        adverse = repo.adverse_status([judgment_id], asked).get(str(judgment_id)) or {"verified": [],
                                                                                    "awaiting_review": []}
        authority = None
        if forum is not None:
            with repo.transaction() as conn:
                authority = _authority(d["judgment"]["court_code"], forum, asked, A.load(repo.tuple_cursor(conn)))
    finally:
        if own:
            repo.close()
    j = d["judgment"]
    laws = sorted(d["statutes_cited"], key=lambda c: (-int(c.get("mentions") or 1), c["citation"]))
    disposition = j.get("disposition")
    return SummaryRecords(
        judgment_id=str(judgment_id), as_of=asked, citation=d["citation"], court=j["court_name"],
        court_code=j["court_code"], seat=j.get("seat"), case_no_printed=j.get("case_no_printed"),
        cases_decided=tuple(dict(case_key=k["case_key"], role=k["role"], case_type_name=k.get("case_type_name"))
                            for k in (d["case"] or {}).get("cases_decided") or ()),
        dates={k: j.get(k) for k in ("decided_on", "undated", "decided_no_later_than", "decided_not_before",
                                     "undated_reason")},
        bench=tuple(j.get("bench_printed") or ()), bench_size=j.get("bench_size"),
        parties_display=j.get("parties_display"), privacy=d["privacy"], neutral_citation=j.get("neutral_citation"),
        source_url=j.get("source_url"),
        laws_applied=tuple(dict(citation=c["citation"], title=c.get("short_title"), year=c.get("year"),
                                mentions=int(c.get("mentions") or 1), status_now=c["status_now"],
                                provision_id=str(c["dst_provision_id"])) for c in laws),
        outcome=(dict(disposition=disposition, printed=j.get("disposition_printed"),
                      basis="read from the order's last two paragraphs") if disposition else None),
        authority=authority, later_history=tuple(history), adverse=adverse)


# ------------------------------------------------------------------------------------------------------------ view

def summary_view(judgment_id: str, as_of: date | None = None, forum=None, model: str | None = None,
                 repo=None, connect_fn=None, mode: str = "citizen") -> dict | SummaryRefusal:
    """What a reader is shown (S-5, D-293): the records as at `as_of` (summary_records, live) and the stored summary
    for this judgment's text under the current pipeline, or its state. Nothing is generated here: a reader's request
    never writes (the anonymous container binds no durable writer, docs/11), and summaries are precomputed.

      summary.state  verified      the verified blocks, with the records' citations for the handles they cite
                     incomplete    the summary gate's reasons; no block is shown (a collection of true fragments can
                                   still mislead, docs/05 §7)
                     failure       the writer's reply failed T0 or was cut; nothing of it is shown
                     pending       a job is queued or running
                     not_summarised none stored and none queued
                     refused       the judgment cannot be summarised: no text, or a paragraph longer than a section
                                   (a segmentation defect to repair, S-6); a long judgment is read in sections
    """
    from nizam.storage import summary_store as S
    from nizam.storage.db import connect
    records = summary_records(judgment_id, as_of=as_of, forum=forum, repo=repo)
    if isinstance(records, SummaryRefusal):
        return records
    key = pipeline_key(model or WRITER_ALIAS, mode)
    packet = summary_packet(judgment_id, repo=repo, as_of=records.as_of)
    if isinstance(packet, SummaryRefusal) and packet.code == "TOO_LONG_FOR_ONE_PASS":
        packet = summary_sections(judgment_id, repo=repo, as_of=records.as_of)      # S-6: read in sections
    out = dict(state="not_summarised", pipeline_key=key, blocks=[], citations={}, reasons=[], refusal=None,
               generated_at=None)
    if isinstance(packet, SummaryRefusal):
        out.update(state="refused", refusal=packet.code, reasons=[packet.detail])
        return dict(records=records, summary=out)
    digest = sections_digest(packet) if isinstance(packet, tuple) else source_digest(packet)
    with (connect_fn or connect)() as conn:
        stored = S.latest(conn, str(judgment_id), key, digest)
        job = None if stored else S.job_state(conn, str(judgment_id), key)
    if stored:
        # a failure's detail can carry the writer's own words; only its code is shown (the run keeps the rest, INV-3)
        out.update(state=stored["outcome"], generated_at=stored["created_at"], run_id=stored["run_id"],
                   reasons=[stored["failure_code"]] if stored["outcome"] == "failure" else list(stored["reasons"] or []))
        if stored["outcome"] == "verified":
            out.update(blocks=stored["blocks"], citations=stored["citations"], dropped=stored["dropped"])
    elif job and job["status"] in ("queued", "leased"):
        out.update(state="pending")
    elif job:
        out.update(reasons=[f"the last job {job['status']}: {job['error_code']}"])
    return dict(records=records, summary=out)
