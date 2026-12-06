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

MAX_ONE_PASS_CHARS = 150_000          # about 45k tokens: 64,203 of 64,273 released judgments (D-288)
SC = "Supreme Court of Pakistan"


@dataclass(frozen=True)
class SummaryRefusal:
    code: str                          # NOT_RELEASED | TOO_LONG_FOR_ONE_PASS | NO_TEXT
    detail: str


def summary_packet(judgment_id: str, repo=None) -> EvidencePacket | SummaryRefusal:
    from nizam.storage.judgment_read import JudgmentRead
    own = repo is None
    repo = repo or JudgmentRead()
    if own:
        repo.open()
    try:
        with repo.transaction() as conn:
            head = conn.execute("""SELECT j.id, j.decided_on, j.court_code FROM judgment j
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
            if total > MAX_ONE_PASS_CHARS:
                return SummaryRefusal("TOO_LONG_FOR_ONE_PASS",
                                      f"{total} characters of body text; read section by section (S-6), never cut")
            decided = head["decided_on"]
            sc = {str(k): v for k, v in JudgmentRead.statutes_cited(conn, [judgment_id], decided or date.today()).items()}
            provisions = _provisions(conn, sc.get(str(judgment_id), []), decided)
    finally:
        if own:
            repo.close()
    first = hits[ids[0]]
    jfacts = (("court", first["court_name"]), ("decided_on", decided.isoformat() if decided else "undated"))
    items = [PacketItem(kind="judgment_paragraph", role="paragraph", key=p, label=hits[p]["citation"],
                        text=hits[p]["text"], judgment_id=str(judgment_id),
                        facts=jfacts + ((("names_withheld", True),) if hits[p]["privacy"]["names_withheld"] else ()))
             for p in ids if p in hits and hits[p]["text"].strip()]
    items += provisions
    return EvidencePacket(question="Summarise this judgment.", as_of=decided or date.today(), territory=None,
                          jurisdictions=(), items=tuple(items),
                          coverage=dict(paragraphs=len(ids), body_chars=total, provisions_cited=len(provisions),
                                        supreme_court=first["court_name"] == SC))


def _provisions(conn, cited: list[dict], decided: date | None) -> list[PacketItem]:
    """each resolved cited provision once, as the court read it, with its status now"""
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
                                     ("status_now", c.get("status_now") or "unknown"),
                                     ("mentions_in_judgment", int(c.get("mentions") or 1)))))
    return out
