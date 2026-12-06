"""D-291, slice S-3: everything citable in a judgment summary comes from records (summary_records), the laws' status is
as at the asked day, and an outcome claim must agree with the recorded disposition (T1_OUTCOME). The outcome rule is
tested without the database; the records against the released corpus."""
from __future__ import annotations

import json
from datetime import date, timedelta

import pytest

from nizam.generation import t1, t4
from nizam.generation.contracts import Draft, GenerationRequest
from nizam.generation.draft import propose
from nizam.generation.packet import EvidencePacket, PacketItem
from nizam.generation.providers.fake import ScriptedProvider
from nizam.generation.render import render
from nizam.generation.t1 import outcome_classes, outcome_disagrees

P1 = "The petitioner, a tenant of a shop, challenges the eviction order passed by the Rent Controller."
P2 = "We are of the view that the landlord proved his bona fide personal need, so the eviction order is upheld."
P3 = "Consequently, this petition is dismissed with no order as to costs."
TEXT = {"p1": P1, "p2": P2, "p3": P3}


def _packet(disposition):
    items = tuple(PacketItem(kind="judgment_paragraph", role="paragraph", key=k, label=f"HC, C.P. 1/2024, para {i}",
                             text=t, judgment_id="j1") for i, (k, t) in enumerate(TEXT.items(), 1))
    return EvidencePacket(question="Summarise this judgment.", as_of=date(2024, 1, 1), territory=None,
                          jurisdictions=(), items=items, coverage=dict(disposition=disposition))


class Reader:
    def live_versions(self, packet, version_ids):
        return set(version_ids)

    def paragraphs(self, keys):
        return {k: {"text": TEXT[k], "source_url": None} for k in keys}


def _reply(outcome_text, quote="this petition is dismissed"):
    c = lambda cid, text, h, q: {"claim_id": cid, "text": text, "support": [{"handle": h, "role": "primary",
                                                                             "quote": q}]}
    return {"blocks": [
        {"block_id": "B1", "kind": "case_facts", "claims": [
            c("C1", "A tenant challenged an eviction order of the Rent Controller.", "E1",
              "challenges the eviction order passed by the Rent Controller")]},
        {"block_id": "B2", "kind": "holding", "claims": [
            c("C2", "The court held that the landlord proved his bona fide personal need.", "E2",
              "the landlord proved his bona fide personal need")]},
        {"block_id": "B3", "kind": "outcome", "claims": [c("C3", outcome_text, "E3", quote)]}]}


def _run(disposition, outcome_text):
    p = _packet(disposition)
    d = propose(GenerationRequest(request_id="r", task="judgment_summary", packet=p),
                ScriptedProvider(json.dumps(_reply(outcome_text))))
    assert isinstance(d, Draft), d
    r = t4.register(t1.apply(render(d, p, Reader()), p))
    return t4.gate(r, p), next(c for c in r.claims if c.claim_id == "C3")


def test_an_outcome_agreeing_with_the_record_stands():
    out, c3 = _run("dismissed", "The petition was dismissed.")
    assert c3.status == "rendered" and isinstance(out, t4.VerifiedAnswer)
    assert [b.kind for b in out.blocks] == ["case_facts", "holding", "outcome"]


def test_an_outcome_contradicting_the_record_is_dropped_and_the_summary_still_stands():
    out, c3 = _run("dismissed", "The petition was allowed.")
    assert c3.status == "rejected" and c3.reason.startswith("T1_OUTCOME")
    assert isinstance(out, t4.VerifiedAnswer) and "outcome" not in [b.kind for b in out.blocks]


def test_no_recorded_disposition_or_one_naming_no_result_is_not_checked():
    for rec in (None, "disposed", "adjourned"):
        out, c3 = _run(rec, "The petition was allowed.")
        assert c3.status == "rendered", rec


@pytest.mark.parametrize("recorded, text, agrees", [
    ("allowed", "The appeal was allowed and the case remanded to the trial court.", True),
    ("remanded", "The appeal was allowed and the matter sent back for a fresh decision.", True),
    ("leave_refused", "Leave to appeal was refused.", True),
    ("leave_refused", "Leave to appeal was granted.", False),
    ("leave_granted", "The court granted leave to appeal.", True),
    ("partly_allowed", "The appeal was partly allowed.", True),
    ("allowed", "The appeal was partly allowed.", False),
    ("dismissed", "The bail application was rejected.", True),
    ("allowed", "The petition was dismissed as not pressed.", False),
    ("dismissed", "The court directed the parties to appear before the trial court.", True),   # names no result
])
def test_outcome_words_against_each_recorded_disposition(recorded, text, agrees):
    assert (outcome_disagrees(text, recorded) is None) is agrees, (recorded, text, outcome_classes(text))


def test_leave_words_are_read_before_the_bare_result_words():
    assert outcome_classes("Leave to appeal is refused.") == {"leave_refused"}
    assert outcome_classes("The appeal is partly allowed.") == {"partly_allowed"}


def test_a_verified_summary_grades_clean_for_training():
    """D-292: tools/finetune/grading.grade reads a summary under its own task; the answer's governing-rule, community
    and drafting-convention requirements are not applied to it"""
    from tools.finetune.grading import grade
    g = grade(_packet("dismissed"), "r", json.dumps(_reply("The petition was dismissed.")), "stop", Reader(),
              task="judgment_summary")
    assert g.verified and g.clean, g
    bad = grade(_packet("dismissed"), "r", json.dumps(_reply("The petition was allowed.")), "stop", Reader(),
                task="judgment_summary")
    assert bad.verified and not bad.clean                       # served without the outcome; never a training target


# ----------------------------------------------------------------------------------------------- the database

@pytest.fixture(scope="module")
def repo():
    try:
        from nizam.storage.judgment_read import JudgmentRead
        r = JudgmentRead()
        r.open()
    except Exception as exc:                                    # noqa: BLE001
        pytest.skip(f"corpus not reachable: {type(exc).__name__}")
    yield r
    r.close()


def _one(repo, sql, params=()):
    with repo.transaction() as conn:
        row = conn.execute(sql, params).fetchone()
    if not row:
        pytest.skip("no judgment of this kind is held")
    return row


def test_records_are_the_judgments_own_and_refused_before_it_was_decided(repo):
    from nizam.domain.precedent.summary import SummaryRecords, SummaryRefusal, summary_records
    row = _one(repo, """SELECT j.id, j.decided_on, j.disposition FROM v_release_judgment j
                         WHERE j.court_code <> 'SC' AND j.decided_on_basis <> 'undated'
                           AND j.disposition IN ('allowed', 'dismissed')
                           AND EXISTS (SELECT 1 FROM judgment_statute_reference r
                                        WHERE r.judgment_id = j.id AND r.resolution = 'resolved')
                         ORDER BY md5(j.id::text) LIMIT 1""")
    r = summary_records(str(row["id"]), repo=repo)
    assert isinstance(r, SummaryRecords)
    d = repo.judgment(row["id"], date.today())
    assert r.citation == d["citation"] and r.dates["decided_on"] == row["decided_on"]
    assert r.outcome["disposition"] == row["disposition"] and r.outcome["printed"]
    assert r.laws_applied and all(x["status_now"] in {"same_text", "amended_since", "not_operative",
                                                       "text_at_decision_not_held"} for x in r.laws_applied)
    mentions = [x["mentions"] for x in r.laws_applied]
    assert mentions == sorted(mentions, reverse=True)
    assert r.authority is None                                  # no forum named, none computed
    early = summary_records(str(row["id"]), as_of=row["decided_on"] - timedelta(days=1), repo=repo)
    assert isinstance(early, SummaryRefusal) and early.code == "NOT_RELEASED"     # INV-5


def test_authority_is_computed_only_for_a_named_forum(repo):
    from nizam.domain.precedent.summary import summary_records
    row = _one(repo, """SELECT id FROM v_release_judgment WHERE court_code = 'SC' AND decided_on >= '2020-01-01'
                         AND decided_on_basis <> 'undated' ORDER BY md5(id::text) LIMIT 1""")
    r = summary_records(str(row["id"]), forum="LHC", repo=repo)
    assert r.authority["status"] == "binding" and r.authority["basis"]            # Art. 189 binds a High Court


def test_withheld_names_stay_withheld_in_the_records(repo):
    from nizam.domain.precedent.summary import summary_records
    row = _one(repo, """SELECT j.id, j.parties_raw FROM v_release_judgment j
                          JOIN judgment_display p ON p.judgment_id = j.id AND p.decided_on = j.decided_on
                         WHERE p.redacted AND j.parties_raw IS NOT NULL ORDER BY md5(j.id::text) LIMIT 1""")
    r = summary_records(str(row["id"]), repo=repo)
    assert r.privacy["names_withheld"] and r.parties_display != row["parties_raw"]


def test_a_reversal_read_by_machine_is_withheld_from_the_later_history(repo):
    from nizam.domain.precedent.summary import summary_records
    row = _one(repo, """SELECT k.lower_judgment_id AS id FROM judgment_lineage_link k
                          JOIN judgment_lineage l ON l.id = k.lineage_id
                          JOIN v_release_judgment j ON j.id = k.lower_judgment_id
                         WHERE l.outcome IN ('set_aside', 'reversed', 'modified', 'remanded')
                           AND l.review_status <> 'lawyer_verified' LIMIT 1""")
    r = summary_records(str(row["id"]), repo=repo)
    above = [h for h in r.later_history if h["source"] == "upper_judgment"]
    assert above and any(h["outcome"] is None and h["outcome_withheld"] for h in above)


def test_the_packet_marks_a_law_repealed_since_the_decision(repo):
    """the packet's provision text is the decision date's; its status_now is the asked day's (D-291 fixes S-1, which
    read the status at the decision date and so marked a law repealed since as unchanged)"""
    from nizam.domain.precedent.summary import summary_packet
    with repo.transaction() as conn:
        rows = conn.execute("""
            SELECT r.judgment_id, r.dst_provision_id, j.decided_on, i.repealed_on
              FROM judgment_statute_reference r JOIN provision p ON p.id = r.dst_provision_id
              JOIN instrument i ON i.id = p.instrument_id JOIN v_release_judgment j ON j.id = r.judgment_id
             WHERE r.resolution = 'resolved' AND i.repealed_on > j.decided_on AND j.court_code <> 'SC'
               AND j.decided_on_basis <> 'undated' ORDER BY j.decided_on, r.judgment_id""").fetchall()
    if not rows:
        pytest.skip("no judgment cites a law repealed after its decision")
    checked = 0
    for r in rows:
        p = summary_packet(str(r["judgment_id"]), repo=repo)
        if not isinstance(p, EvidencePacket):
            continue
        item = next((i for i in p.items if i.kind == "provision" and i.node_ids == (str(r["dst_provision_id"]),)),
                    None)
        if item is None:                         # its text at the decision date is not held: not in the packet
            continue
        assert dict(item.facts)["status_now"] == "not_operative", (r, dict(item.facts))
        then = summary_packet(str(r["judgment_id"]), repo=repo, as_of=r["repealed_on"] - timedelta(days=1))
        then_item = next(i for i in then.items if i.node_ids == item.node_ids)
        assert dict(then_item.facts)["status_now"] != "not_operative"           # asked before the repeal
        assert item.version_ids == then_item.version_ids and p.as_of == r["decided_on"]   # the text the court read
        assert "disposition" in p.coverage
        checked += 1
        if checked >= 3:
            break
    assert checked, "no packet held a provision repealed since"
