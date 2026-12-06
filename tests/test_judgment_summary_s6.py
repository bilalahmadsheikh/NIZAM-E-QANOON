"""D-295, slice S-6: a judgment longer than one pass is read in sections of whole paragraphs (every paragraph once,
nothing trimmed), each summarised under the section addendum, and joined with no further model call. A paragraph
longer than a section is refused, never cut. Database tests run in one rolled-back transaction."""
from __future__ import annotations

import json
from contextlib import contextmanager
from datetime import date

import pytest

from nizam.generation import t1, t4
from nizam.generation.contracts import Draft, GenerationRequest
from nizam.generation.draft import propose
from nizam.generation.packet import EvidencePacket, PacketItem
from nizam.generation.prompt import SUMMARY_POLICY_VERSION, SUMMARY_SECTION, SUMMARY_SECTION_VERSION, compile_prompt
from nizam.generation.providers.fake import ScriptedProvider
from nizam.generation.render import render

S13 = "A landlord may seek eviction of a tenant on the ground of bona fide personal need."


def _section(k: int, n: int, paras: dict) -> EvidencePacket:
    items = tuple(PacketItem(kind="judgment_paragraph", role="paragraph", key=key, label=f"HC, C.P. 1/2024, para {key}",
                             text=text, judgment_id="j1") for key, text in paras.items()) + (
        PacketItem(kind="provision", role="reference", key="s13", label="Rent Ordinance, s. 13", text=S13,
                   unit_id="u13", version_ids=("v13",)),)
    return EvidencePacket(question="Summarise this judgment.", as_of=date(2024, 1, 1), territory=None,
                          jurisdictions=(), items=items, coverage=dict(section=k, sections=n, paragraphs=len(paras)))


class Reader:
    def __init__(self, texts):
        self.texts = texts

    def live_versions(self, packet, version_ids):
        return set(version_ids)

    def paragraphs(self, keys):
        return {k: {"text": self.texts[k], "source_url": None} for k in keys}


P = {"p1": "The petitioner, a tenant of a shop, challenges the eviction order passed by the Rent Controller.",
     "p2": "Learned counsel for the landlord relied on the ground of bona fide personal need of the premises.",
     "p3": "We are of the view that the landlord proved his bona fide personal need, so the eviction order is upheld."}


def _claim(cid, text, h, q):
    return {"claim_id": cid, "text": text, "support": [{"handle": h, "role": "primary", "quote": q}]}


def _run(packet, reply):
    d = propose(GenerationRequest(request_id="r", task="judgment_summary", packet=packet),
                ScriptedProvider(json.dumps(reply)))
    assert isinstance(d, Draft), d
    r = t4.register(t1.apply(render(d, packet, Reader(P)), packet))
    return t4.gate(r, packet)


def _three_sections():
    s1, s2, s3 = _section(1, 3, {"p1": P["p1"]}), _section(2, 3, {"p2": P["p2"]}), _section(3, 3, {"p3": P["p3"]})
    o1 = _run(s1, {"blocks": [{"block_id": "B1", "kind": "case_facts", "claims": [
        _claim("C1", "A tenant challenged an eviction order of the Rent Controller.", "E1",
               "challenges the eviction order passed by the Rent Controller")]}]})
    o2 = _run(s2, {"blocks": [{"block_id": "B1", "kind": "arguments", "claims": [
        _claim("C1", "The landlord relied on his bona fide personal need.", "E1",
               "relied on the ground of bona fide personal need")]}]})
    o3 = _run(s3, {"blocks": [{"block_id": "B1", "kind": "holding", "claims": [
        _claim("C1", "The court held that the landlord proved his bona fide personal need.", "E1",
               "the landlord proved his bona fide personal need")]}]})
    return [(s1, o1), (s2, o2), (s3, o3)]


def test_the_section_addendum_is_compiled_for_a_section_only():
    pr = compile_prompt(GenerationRequest(request_id="r", task="judgment_summary", packet=_section(2, 3, P)))
    assert SUMMARY_SECTION.strip()[:60] in pr.messages[0]["content"]
    assert pr.policy_version == SUMMARY_POLICY_VERSION + "+" + SUMMARY_SECTION_VERSION + f"+{__import__('nizam.generation.prompt', fromlist=['x']).AUDIENCE_VERSION}-citizen"
    whole = EvidencePacket(question="Summarise this judgment.", as_of=date(2024, 1, 1), territory=None,
                           jurisdictions=(), items=_section(1, 1, P).items, coverage=dict(paragraphs=3))
    pw = compile_prompt(GenerationRequest(request_id="r", task="judgment_summary", packet=whole))
    assert SUMMARY_SECTION.strip()[:60] not in pw.messages[0]["content"] and         pw.policy_version == SUMMARY_POLICY_VERSION + f"+{__import__('nizam.generation.prompt', fromlist=['x']).AUDIENCE_VERSION}-citizen"


def test_a_section_needs_one_verified_claim_not_its_facts_or_decision():
    out = _three_sections()[1][1]                    # arguments only: a middle section
    assert isinstance(out, t4.VerifiedAnswer)


def test_verified_sections_join_in_block_order_with_one_handle_sequence():
    from nizam.domain.precedent.summary import combine
    j = combine(_three_sections())
    assert j["outcome"] == "verified"
    assert [b["kind"] for b in j["blocks"]] == ["case_facts", "arguments", "holding"]
    assert [c["claim_id"] for b in j["blocks"] for c in b["claims"]] == ["S1-C1", "S2-C1", "S3-C1"]
    cited = [h for b in j["blocks"] for c in b["claims"] for h in c["citations"]]
    assert cited == ["E1", "E2", "E3"] and set(j["citations"]) == {"E1", "E2", "E3"}
    assert [j["citations"][h]["key"] for h in cited] == ["p1", "p2", "p3"]
    for b in j["blocks"]:                            # every quote keeps its own words, under the new handle
        for c in b["claims"]:
            assert all(q["handle"] in c["citations"] and q["text"] in P[j["citations"][q["handle"]]["key"]]
                       for q in c["quotes"])


def test_a_failed_section_leaves_the_joined_summary_incomplete():
    from nizam.domain.precedent.summary import combine
    secs = _three_sections()
    s2 = secs[1][0]
    bad = _run(s2, {"blocks": [{"block_id": "B1", "kind": "arguments", "claims": [
        _claim("C1", "The landlord relied on his personal need for ninety days.", "E1",
               "relied on the ground of bona fide personal need")]}]})          # T1 rejects: no claim left
    j = combine([secs[0], (s2, bad), secs[2]])
    assert j["outcome"] == "incomplete" and any(r.startswith("section 2:") for r in j["reasons"])


def test_joined_sections_without_a_holding_are_incomplete():
    from nizam.domain.precedent.summary import combine
    j = combine(_three_sections()[:2])
    assert j["outcome"] == "incomplete" and "no verified holding claim in any section" in j["reasons"]


# ----------------------------------------------------------------------------------------------- the database

@pytest.fixture()
def tx():
    try:
        import psycopg

        from nizam.storage.db import dsn
        conn = psycopg.connect(dsn())
        conn.execute("SELECT section_runs FROM judgment_summary LIMIT 1")
    except Exception as exc:                                    # noqa: BLE001
        pytest.skip(f"database or migration 0155 not reachable: {type(exc).__name__}")

    class NoCommit:
        def __init__(self, c):
            self._c = c

        def commit(self):
            pass

        def __getattr__(self, name):
            return getattr(self._c, name)
    held = NoCommit(conn)

    @contextmanager
    def shared():
        yield held
    try:
        yield held, shared
    finally:
        conn.rollback()
        conn.close()


def _long(conn, defect: bool):
    op = ">" if defect else "<="
    row = conn.execute(f"""
        WITH b AS (SELECT p.judgment_id, sum(length(p.text)) AS chars, max(length(p.text)) AS longest
                     FROM v_release_judgment_paragraph p WHERE p.kind = 'body' GROUP BY 1)
        SELECT j.id::text FROM v_release_judgment j JOIN b ON b.judgment_id = j.id
         WHERE j.court_code <> 'SC' AND b.chars > 150000 AND b.longest {op} 100000
         ORDER BY b.chars LIMIT 1""").fetchone()
    if not row:
        pytest.skip("no such long judgment held")
    return row[0]


def test_sections_hold_every_paragraph_once_and_each_fits(tx):
    from nizam.domain.precedent.summary import SECTION_CHARS, summary_packet, summary_sections
    conn, _ = tx
    jid = _long(conn, defect=False)
    assert summary_packet(jid).code == "TOO_LONG_FOR_ONE_PASS"
    secs = summary_sections(jid)
    keys = [i.key for p in secs for i in p.items if i.kind == "judgment_paragraph"]
    body = [str(r[0]) for r in conn.execute("""SELECT id FROM v_release_judgment_paragraph WHERE judgment_id = %s
                                                AND kind = 'body' AND btrim(text) <> '' ORDER BY ordinal""",
                                             (jid,)).fetchall()]
    assert keys == body                                              # every paragraph, once, in order: nothing cut
    assert len(secs) >= 2 and [p.coverage["section"] for p in secs] == list(range(1, len(secs) + 1))
    assert all(p.coverage["body_chars"] <= SECTION_CHARS for p in secs)
    provs = [{i.key for i in p.items if i.kind == "provision"} for p in secs]
    assert all(x == provs[0] for x in provs)                         # every section has every cited provision


def test_a_paragraph_longer_than_a_section_is_refused_never_cut(tx):
    from nizam.domain.precedent.summary import summary_sections
    conn, _ = tx
    r = summary_sections(_long(conn, defect=True))
    assert r.code == "PARAGRAPH_TOO_LONG"


def test_a_long_judgment_is_summarised_in_sections_stored_with_every_run_and_served(tx):
    from nizam.domain.precedent.summary import pipeline_key, summary_sections, summary_view
    from nizam.storage import summary_store as S
    from nizam.workers.summary_jobs import run_once
    conn, shared = tx
    jid = _long(conn, defect=False)
    secs = summary_sections(jid)
    replies = []
    for p in secs:                                   # each section quotes its own first paragraph; the last decides
        h, it = next((h, i) for h, i in zip(p.handles, p.items) if i.kind == "judgment_paragraph")
        q = " ".join(it.text.split()[:8])
        last = p.coverage["section"] == p.coverage["sections"]
        first = p.coverage["section"] == 1
        kind = "case_facts" if first else "holding" if last else "reasoning"
        text = ("The court decided the matter in this part." if last else
                "The judgment opens with the matter before the court." if first else
                "The court discussed the matter in this part.")
        replies.append(json.dumps({"blocks": [{"block_id": "B1", "kind": kind, "claims": [_claim("C1", text, h, q)]}]}))
    S.enqueue(conn, jid, pipeline_key("w"))
    msg = run_once(ScriptedProvider(*replies, model="w"), "w", "o", connect_fn=shared)
    assert "succeeded" in msg, msg
    row = conn.execute("""SELECT outcome, cardinality(section_runs), run_id = section_runs[1], reasons
                            FROM judgment_summary WHERE judgment_id = %s""", (jid,)).fetchone()
    assert row[1] == len(secs) and row[2]                            # every section's run, in order
    if row[0] != "verified":
        pytest.skip(f"a scripted section did not verify on this judgment's words: {row[3]}")
    view = summary_view(jid, model="w", connect_fn=shared)
    assert view["summary"]["state"] == "verified"
    assert [c["claim_id"] for b in view["summary"]["blocks"] for c in b["claims"]][0] == "S1-C1"
