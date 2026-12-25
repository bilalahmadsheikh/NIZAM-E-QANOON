"""The within-law pass (nizam.retrieval.within_law, D-238): it only ever ADDS units of the leading laws, scored by the
same reranker and merged by score; cited units stay first; a question the citation fast path answered is left alone;
a failure to score the new units leaves the reranked slate exactly as it was, marked; it is off in serving until the
rule's measurement adopts it. The storage reads are checked against the database: a law's heading search never
returns a Part or Chapter as a unit, and the exact in-law dense scan returns only that law's provisions."""
from contextlib import contextmanager
from datetime import date

import pytest

import nizam.retrieval.rerank as R
import nizam.retrieval.within_law as W
from nizam.inference.reranker import RerankerInfo
from nizam.retrieval.lexical import LexicalResult, UnitCandidate
from nizam.retrieval.query import parse
from nizam.storage.lexical import Filters

GPU = RerankerInfo("Qwen/Qwen3-Reranker-8B", "77d1", "qwen", 1024, "", "gpu")


def _result(cited=()):
    c = [UnitCandidate(f"u{i}", f"v{i}", "lawA" if i % 2 else "lawB", 1.0 / i, i, {"dense": i}, f"u{i}" in cited)
         for i in range(1, 6)]
    return LexicalResult(c, parse("In what ways does a lease come to an end?"), Filters(as_of=date(2026, 12, 1)),
                         False, {"dense_generation": 2})


class Fixed:
    info = GPU

    def __init__(self, scores, fail_on=None):
        self.scores, self.fail_on = scores, fail_on

    def score(self, q, passages):
        ids = [p.split()[-1] for p in passages]
        if self.fail_on and self.fail_on in ids:
            raise ValueError("no score")
        return [self.scores[i] for i in ids]


@pytest.fixture(autouse=True)
def fakes(monkeypatch):
    class S:
        def court_names(self, uids):                  # D-420, on by default: no unit here has a courts' name
            return {}

        def unit_passages(self, cands, max_chars, names=None):
            return {u: f"passage of {u}" for u, _v in cands}

    @contextmanager
    def session(filters, **kw):
        yield S()
    monkeypatch.setattr(R.unit_search, "session", session)

    def law_candidates(r, laws, per_law, connect_fn=None):
        if any(c.via_citation for c in r.candidates):
            return [], {"laws": [], "added": [], "skipped": "citation"}
        lead = W.leading_laws(r, laws)
        extra = [UnitCandidate("x1", "vx1", lead[0], 0.01, 0, {"within_law": 1}),
                 UnitCandidate("x2", "vx2", lead[0], 0.01, 0, {"within_law": 2})]
        return extra, {"laws": lead, "added": ["x1", "x2"]}
    monkeypatch.setattr(R, "law_candidates", law_candidates)


SCORES = {"u1": 5.0, "u2": 4.0, "u3": 3.0, "u4": 2.0, "u5": 1.0, "x1": 4.5, "x2": -3.0}


def test_it_is_off_in_serving_until_adopted():
    assert W.WITHIN_LAW == {"gpu": None, "cpu": None}
    r = R.rerank(_result(), reranker=Fixed(SCORES))
    assert "within_law" not in r.trace and len(r.candidates) == 5


def test_new_units_are_scored_and_merged_by_score_and_none_is_removed():
    r = R.rerank(_result(), reranker=Fixed(SCORES), within=(2, 4))
    ids = [c.unit_id for c in r.candidates]
    assert ids == ["u1", "x1", "u2", "u3", "u4", "u5", "x2"]
    assert [c.rank for c in r.candidates] == list(range(1, 8))
    assert set(ids) >= {"u1", "u2", "u3", "u4", "u5"}
    wl = r.trace["within_law"]
    assert wl["laws"] == ["lawA", "lawB"] and wl["scores"] == {"x1": 4.5, "x2": -3.0}
    assert r.trace["rerank"]["scores"]["x1"] == 4.5          # the replay record holds every score the slate used


def test_cited_units_stay_first_and_a_cited_question_is_left_alone():
    r = R.rerank(_result(cited={"u3"}), reranker=Fixed(SCORES), within=(2, 4))
    assert r.candidates[0].unit_id == "u3"
    assert r.trace["within_law"]["skipped"] == "citation" and len(r.candidates) == 5


def test_a_failure_to_score_leaves_the_reranked_slate_unchanged_and_marked():
    before = [c.unit_id for c in R.rerank(_result(), reranker=Fixed(SCORES)).candidates]
    r = R.rerank(_result(), reranker=Fixed(SCORES, fail_on="x1"), within=(2, 4))
    assert [c.unit_id for c in r.candidates] == before and r.degraded is None
    wl = r.trace["within_law"]
    assert wl["unscored"].startswith("ValueError") and wl["unscored_units"] == [["x1", "vx1"], ["x2", "vx2"]]


def test_the_leading_laws_come_from_the_reranked_order():
    r = R.rerank(_result(), reranker=Fixed({**SCORES, "u2": 9.0}))
    assert W.leading_laws(r, 1) == ["lawB"] and W.leading_laws(r, 2) == ["lawB", "lawA"]


# --- the storage reads, on the database -----------------------------------------------------------------------------
def _db():
    from nizam.storage.db import connect
    try:
        c = connect()
    except Exception as exc:                                      # noqa: BLE001
        pytest.skip(f"no database: {exc}")
    return c


def test_the_heading_search_inside_a_law_returns_units_never_a_chapter():
    from nizam.storage.unit_search import OUTER_KINDS, UNIT_KINDS, Session
    with _db() as conn, conn.cursor() as cur:
        cur.execute("""SELECT id::text FROM instrument WHERE short_title ILIKE 'Negotiable Instruments Act%%'
                        AND is_active AND duplicate_of IS NULL AND jurisdiction = 'fed' LIMIT 1""")
        row = cur.fetchone()
        if not row:
            pytest.skip("Negotiable Instruments Act not released here")
        s = Session(cur, Filters(as_of=date(2026, 12, 1), jurisdictions=("fed",)))
        hits = s.law_heading_hits(["cheque", "drawee", "liability", "bank"], [row[0]], 30)
        assert hits and all(h.instrument_id == row[0] for h in hits)
        cur.execute("SELECT DISTINCT kind::text FROM provision WHERE id = ANY(%s::uuid[])",
                    ([h.provision_id for h in hits],))
        assert {k for (k,) in cur.fetchall()} <= set(UNIT_KINDS + OUTER_KINDS)
        s.law_heading_hits(["the", "and"], [row[0]], 30)          # stopwords only: an empty query, not an error


def test_the_dense_scan_inside_a_law_reads_only_that_law():
    import numpy as np
    from nizam.storage.unit_search import Session
    with _db() as conn, conn.cursor() as cur:
        s = Session(cur, Filters(as_of=date(2026, 12, 1), jurisdictions=("fed",)))
        gen = s.generation(1)
        if gen is None:
            pytest.skip("no active bge-m3 generation")
        cur.execute("""SELECT p.instrument_id::text FROM chunk c JOIN provision_version pv ON pv.id = c.version_id
                         JOIN provision p ON p.id = pv.provision_id WHERE c.embedding IS NOT NULL
                          AND c.jurisdiction = 'fed' LIMIT 1""")
        inst = cur.fetchone()[0]
        q = np.random.default_rng(0).standard_normal(int(gen["dims"])).astype(np.float32)
        hits = s.law_dense_hits(q, gen, [inst], 10)
        assert hits and all(h.instrument_id == inst for h in hits)
        assert [h.score for h in hits] == sorted((h.score for h in hits), reverse=True)
