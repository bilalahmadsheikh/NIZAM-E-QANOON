"""Storage reads for L3's fused lexical search (D-097): windows, unit mapping, the operative check -- one session.

L3 (nizam.retrieval) fuses ranked lists of LEGAL UNITS (docs/04 §5). These are the L2 reads it needs, on ONE
connection with as-at and territory set once (INV-5):

  body_hits      BM25 over provision text (ix_provision_version_bm25)
  heading_hits   BM25 over headings and marginal notes (ix_provision_bm25)
  title_hits     BM25 over instrument titles (ix_instrument_bm25)
  dense_hits     Hamming nearest chunks to the question's sign bits (ix_chunk_hnsw, or exact for a small scope), D-098
  label_units    a printed label in named instruments (space-folded literal: '462I' finds '462 I')
  child_by_label descend from a unit by printed labels ('302' -> '(b)')
  units_of       each provision's legal unit: its innermost section/article/order, else its outermost schedule,
                 form, appendix, annexure or preamble
  operative_units  THE INV-5 GATE: each unit's first operative node in printed order, read through
                 operative_provision as at the session's date and in its territory; a unit without one is dropped

Windows are CHEAP pre-filters, never a substitute for the gate: active provisions only, in the session's
jurisdictions. Measured 18 Nov 2026 (D-097): BM25's top 2,000 in ~210 ms, the base-table pre-filter in ~240 ms, while
asking the view about the same 2,000 ids took 1.3 s. So L3 fuses on the cheap windows and passes only its top units
through `operative_units`, refilling until it has k -- the order among operative units is the same as if the view had
filtered first, because filtering never reorders.

Nothing here returns text: identifiers and scores only (INV-1, INV-4).
"""
from __future__ import annotations

import re

import os
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date

from nizam.storage.db import connect
from nizam.storage.lexical import SUBTREE_HEAD, Filters

UNIT_KINDS = ("section", "article", "order")
OUTER_KINDS = ("schedule", "form", "appendix", "annexure", "preamble", "notification")   # notification: D-115
# where a law runs (nzq.territory) -> whose law can run there; federal law does not reach AJK or GB (0086)
TERRITORY_JURISDICTIONS = {"punjab": ("punjab", "fed"), "sindh": ("sindh", "fed"), "kp": ("kp", "fed"),
                           "balochistan": ("balochistan", "fed"), "ict": ("fed", "ict"),
                           "ajk": ("ajk",), "gb": ("gb",)}


DENSE_OVERFETCH = 3          # chunks read per provision wanted (several chunks of one long provision collapse)
# a scope holding at most this many chunks is scanned exactly (docs/04 §9.1). Its cost depends on the host's cores
# (Postgres scans it in parallel), so a deployment may override it: NIZAM_EXACT_SCAN_CHUNKS. Measured, D-098.
EXACT_SCAN_CHUNKS = int(os.environ.get("NIZAM_EXACT_SCAN_CHUNKS", "120000"))
_ELIGIBLE: dict = {}         # {generation id: {jurisdiction: chunks with a vector}}
# what the reranker reads per unit (docs/04 §5.1): ~400 tokens of the unit's words after its prefix, inside a
# 512-token cross-encoder with the question; a unit's first nodes in printed order carry its rule (D-101)
PASSAGE_CHARS = 1600
PASSAGE_NODES = 40


def _holds(line: str, late: list[tuple[str, ...]]) -> bool:
    """whether a line holds a lay term's statute words: all of them, or three where the term has more"""
    words = set(re.findall(r"[a-z]+", line.lower()))
    return any(len(words & set(t)) >= min(3, len(t)) for t in late)


@dataclass(frozen=True)
class Hit:
    provision_id: str
    path: str
    instrument_id: str
    score: float


@dataclass(frozen=True)
class Unit:
    unit_id: str
    path: str
    instrument_id: str


class Session:
    def __init__(self, cur, filters: Filters, prefer: tuple[str, ...] = ("fed",)):
        """`prefer`: the jurisdictions a bare law title resolves to first, in order. Federal law by default; a High
        Court's judgment linker passes its own territory, then federal (docs/PRECEDENT-MODEL.md §4.1, D-128)."""
        self.cur = cur
        self.filters = filters
        self.prefer = list(prefer)
        j = filters.jurisdictions
        if j is None and filters.territory:
            j = TERRITORY_JURISDICTIONS.get(filters.territory)
        self.juris = list(j) if j else None
        self.last_dense_mode = None
        self._law_aliases: dict[str, tuple[str, tuple[str, ...]]] | None = None

    def law_alias(self, key: str) -> tuple[str, tuple[str, ...]] | None:
        """(title words, jurisdictions) of the law a reviewed alias key names (law_alias, D-134), else None. The
        active rows are read once per session."""
        if self._law_aliases is None:
            self.cur.execute("SELECT alias_key, title_words, jurisdiction FROM law_alias WHERE withdrawn_at IS NULL")
            self._law_aliases = {r[0]: (r[1], (r[2],)) for r in self.cur.fetchall()}
        return self._law_aliases.get(key)

    # --- windows (cheap pre-filters: active, in jurisdiction; NOT operative-checked) ----------------------------
    def body_hits(self, q: str, n: int) -> list[Hit]:
        """best-scoring provision per matched version, active and in jurisdiction, best first"""
        self.cur.execute("""
            WITH w AS (SELECT v.id, v.provision_id, pdb.score(v.id) AS s FROM provision_version v
                        WHERE v.text_normalised ||| %(q)s ORDER BY s DESC, v.id LIMIT %(w)s)
            SELECT p.id::text, p.path::text, p.instrument_id::text, max(w.s) AS s
              FROM w JOIN provision p ON p.id = w.provision_id AND p.is_active
             WHERE (%(j)s::text[] IS NULL OR subltree(p.path, 0, 1)::text = ANY(%(j)s::text[]))
             GROUP BY 1, 2, 3 ORDER BY s DESC, 1 LIMIT %(n)s""", dict(q=q, w=n * 6, n=n, j=self.juris))
        return [Hit(*r) for r in self.cur.fetchall()]

    def heading_hits(self, q: str, n: int) -> list[Hit]:
        self.cur.execute("""
            SELECT p.id::text, p.path::text, p.instrument_id::text, pdb.score(p.id) AS s FROM provision p
             WHERE (p.heading ||| %(q)s OR p.marginal_note ||| %(q)s) AND p.is_active
               AND (%(j)s::text[] IS NULL OR subltree(p.path, 0, 1)::text = ANY(%(j)s::text[]))
             ORDER BY s DESC, p.id LIMIT %(n)s""", dict(q=q, n=n, j=self.juris))
        return [Hit(*r) for r in self.cur.fetchall()]

    def title_hits(self, q: str, n: int) -> list[tuple[str, float]]:
        """[(instrument id, score)] of active, non-duplicate instruments whose title matches, best first"""
        self.cur.execute("""
            SELECT i.id::text, pdb.score(i.id) AS s FROM instrument i
             WHERE (i.short_title ||| %(q)s OR i.display_title ||| %(q)s OR i.long_title ||| %(q)s)
               AND i.is_active AND i.duplicate_of IS NULL
               AND (%(j)s::text[] IS NULL OR i.jurisdiction::text = ANY(%(j)s::text[]))
             ORDER BY s DESC, i.id LIMIT %(n)s""", dict(q=q, n=n, j=self.juris))
        return [(r[0], float(r[1])) for r in self.cur.fetchall()]

    def generation_for(self, info) -> dict | None:
        """the ACTIVE embedding generation whose space this query encoder makes -- same model, commit, pooling and
        query template -- or None. Up to two are active, one per encoder device (0112, D-099): the GPU generation
        (Qwen3-Embedding-8B, its encoder on the GPU host; vectors in chunk_embedding_gpu) and the CPU generation
        (bge-m3, in-process; chunk.embedding). The encoder decides which space is searched, so a query can never be
        compared with another model's passages (docs/03 §3)."""
        self.cur.execute("""SELECT id, model, revision, pooling, query_template, dims, storage, rescore_dims
                              FROM embedding_generation WHERE active ORDER BY id""")
        keys = ("id", "model", "revision", "pooling", "query_template", "dims", "storage", "rescore_dims")
        for r in self.cur.fetchall():
            g = dict(zip(keys, r))
            if (g["model"], g["revision"], g["pooling"], g["query_template"]) == \
                    (info.model, info.revision, info.pooling, info.query_template):
                return g
        return None

    def dense_hits(self, qvec, n: int, gen: dict) -> list[Hit]:
        """nearest chunks to the question in generation `gen`'s space, the best provision per chunk, active, best
        first. `qvec` is the question's unit float vector from that generation's encoder.

        Candidates come by Hamming distance on the stored sign bits (the first gen['dims'] dimensions); the score is
          * 1 - distance/(dims/2): the cosine between the two +-1 sign vectors, or
          * with gen['rescore_dims'] (the GPU generation, 0112): the cosine between the float question and the
            chunk's stored halfvec of the first rescore_dims dimensions -- the Hamming window re-ranked at precision.
        Either is a similarity, higher is better, so unitScore = max + 0.15 x second best treats it like any score.

        docs/04 §9.1's adaptive execution, with the scope applied INSIDE the scan (docs/04 §4.2: chunk.jurisdiction,
        0110, or chunk_embedding_gpu.jurisdiction, 0112):
          * a scope holding few chunks (<= EXACT_SCAN_CHUNKS) is scanned exactly: deterministic recall;
          * otherwise HNSW with hnsw.iterative_scan = strict_order, which keeps walking the graph until the window
            holds that many chunks IN SCOPE; ef_search = the window (pgvector caps it at 1000).
        """
        w = min(1000, n * DENSE_OVERFETCH)
        width, rdims = int(gen["dims"]), gen.get("rescore_dims")
        gpu = gen["storage"] == "chunk_embedding_gpu"
        # sign of each dimension, first first (numpy.packbits order; 0 is not positive -- nizam.inference.to_bits)
        p = dict(q="".join("1" if x > 0 else "0" for x in qvec[:width]), j=self.juris, w=w)
        if gpu:
            src, col, cid, jur = "chunk_embedding_gpu e", "e.bits", "e.chunk_id", "e.jurisdiction"
        else:
            src, col, cid, jur = "chunk e", "e.embedding", "e.id", "e.jurisdiction"
        exact = self.juris is not None and self.eligible_chunks(gen) <= EXACT_SCAN_CHUNKS
        if exact:
            self.last_dense_mode = "exact"
            order = f"bit_count({col} # %(q)s::bit({width})), {cid}"
            where = f"WHERE {jur} = ANY(%(j)s::text[]) AND {col} IS NOT NULL"
        else:
            self.last_dense_mode = "hnsw"
            self.cur.execute("SELECT set_config('hnsw.ef_search', %s, true)", (str(max(100, w)),))
            self.cur.execute("SELECT set_config('hnsw.iterative_scan', 'strict_order', true)")
            order = f"{col} <~> %(q)s::bit({width})"
            where = f"WHERE {jur} = ANY(%(j)s::text[])" if self.juris is not None else ""
        if rdims:
            vec = qvec[:rdims] / max(float((qvec[:rdims] ** 2).sum()) ** 0.5, 1e-12)
            p["h"] = "[" + ",".join(f"{float(x):.6g}" for x in vec) + "]"
            score = f"1 - (s.half <=> %(h)s::halfvec({rdims}))"
            half = ", e.half"
        else:
            score = f"1 - s.d / {width / 2.0}"
            half = ""
        # the window first (MATERIALIZED keeps the index scan and its LIMIT together), then each chunk's version
        self.cur.execute(f"""
            WITH s AS MATERIALIZED (
              SELECT {cid} AS chunk_id, bit_count({col} # %(q)s::bit({width}))::float AS d{half}
                FROM {src} {where} ORDER BY {order} LIMIT %(w)s)
            SELECT c.version_id, ({score})::float FROM s JOIN chunk c ON c.id = s.chunk_id""", p)
        rows = self.cur.fetchall()
        if not rows:
            return []
        best: dict = {}
        for vid, sim in rows:                        # the best chunk of each version
            if vid not in best or sim > best[vid]:
                best[vid] = sim
        self.cur.execute("""
            SELECT v.id, p.id::text, p.path::text, p.instrument_id::text FROM provision_version v
              JOIN provision p ON p.id = v.provision_id AND p.is_active
             WHERE v.id = ANY(%s::uuid[])""", (list(best),))
        per: dict = {}
        for vid, pid, path, inst in self.cur.fetchall():
            sim = best[vid]
            if pid not in per or sim > per[pid][0]:
                per[pid] = (sim, path, inst)
        hits = [Hit(pid, path, inst, sim) for pid, (sim, path, inst) in per.items()]
        hits.sort(key=lambda h: (-h.score, h.provision_id))
        return hits[:n]

    # --- the within-law pass (D-238): the same two signals, inside named laws only -------------------------------
    def generation(self, gen_id: int) -> dict | None:
        self.cur.execute("""SELECT id, model, revision, pooling, query_template, dims, storage, rescore_dims
                              FROM embedding_generation WHERE id = %s AND active""", (gen_id,))
        r = self.cur.fetchone()
        keys = ("id", "model", "revision", "pooling", "query_template", "dims", "storage", "rescore_dims")
        return dict(zip(keys, r)) if r else None

    def law_dense_hits(self, qvec, gen: dict, instrument_ids: list[str], n: int) -> list[Hit]:
        """the nearest chunks to the question INSIDE the named laws, scanned exactly (a law holds hundreds to a few
        thousand chunks), best provision per chunk, active, best first. The score is the sign-vector cosine,
        1 - distance/(dims/2), as dense_hits gives without a rescore."""
        if not instrument_ids:
            return []
        width = int(gen["dims"])
        q = "".join("1" if x > 0 else "0" for x in qvec[:width])
        if gen["storage"] == "chunk_embedding_gpu":
            vec_join = "JOIN chunk_embedding_gpu e ON e.chunk_id = c.id AND e.generation_id = %(g)s"
            col = "e.bits"
        else:
            vec_join, col = "", "c.embedding"
        self.cur.execute(f"""
            WITH v AS MATERIALIZED (
              SELECT pv.id FROM provision p JOIN provision_version pv ON pv.provision_id = p.id
               WHERE p.instrument_id = ANY(%(i)s::uuid[]) AND p.is_active),
            s AS MATERIALIZED (
              SELECT c.version_id, bit_count({col} # %(q)s::bit({width}))::float AS d
                FROM chunk c JOIN v ON v.id = c.version_id {vec_join}
               WHERE {col} IS NOT NULL
               ORDER BY d, c.id LIMIT %(w)s)
            SELECT s.version_id, (1 - s.d / {width / 2.0})::float, p.id::text, p.path::text, p.instrument_id::text
              FROM s JOIN provision_version pv ON pv.id = s.version_id
              JOIN provision p ON p.id = pv.provision_id""",
                         dict(i=instrument_ids, q=q, g=gen["id"], w=n * DENSE_OVERFETCH))
        per: dict = {}
        for _vid, sim, pid, path, inst in self.cur.fetchall():
            if pid not in per or sim > per[pid][0]:
                per[pid] = (sim, path, inst)
        hits = [Hit(pid, path, inst, sim) for pid, (sim, path, inst) in per.items()]
        hits.sort(key=lambda h: (-h.score, h.provision_id))
        return hits[:n]

    def law_heading_hits(self, words: list[str], instrument_ids: list[str], n: int) -> list[Hit]:
        """legal units (sections, articles, orders, schedules -- never a Part or Chapter, which would bring a whole
        chapter as one unit) of the named laws whose printed heading or marginal note shares the question's words (stemmed
        English, any word), best first by ts_rank_cd. Exact over the laws' own headings: no BM25 window, so a law's
        heading is never crowded out by other laws' (the reason this pass exists)."""
        toks = sorted({w.lower() for w in words if w and w.isalnum() and len(w) > 2})
        if not instrument_ids or not toks:
            return []
        self.cur.execute("""
            WITH q AS (SELECT to_tsquery('english', %(q)s) AS tq)
            SELECT p.id::text, p.path::text, p.instrument_id::text,
                   ts_rank_cd(to_tsvector('english', coalesce(p.heading, '') || ' ' || coalesce(p.marginal_note, '')),
                              q.tq)::float AS s
              FROM provision p, q
             WHERE p.instrument_id = ANY(%(i)s::uuid[]) AND p.is_active
               AND p.kind::text = ANY(%(k)s)
               AND (p.heading IS NOT NULL OR p.marginal_note IS NOT NULL)
               AND to_tsvector('english', coalesce(p.heading, '') || ' ' || coalesce(p.marginal_note, '')) @@ q.tq
             ORDER BY s DESC, p.id LIMIT %(n)s""",
                         dict(q=" | ".join(toks), i=instrument_ids, n=n, k=list(UNIT_KINDS + OUTER_KINDS)))
        return [Hit(*r) for r in self.cur.fetchall()]

    def eligible_chunks(self, gen: dict) -> int:
        """chunks with a vector of generation `gen` in the session's jurisdictions (all, when unscoped); counted
        once per generation and process"""
        key = gen["id"]
        if key not in _ELIGIBLE:
            if gen["storage"] == "chunk_embedding_gpu":
                self.cur.execute("""SELECT jurisdiction, count(*) FROM chunk_embedding_gpu
                                     WHERE generation_id = %s GROUP BY 1""", (key,))
            else:
                self.cur.execute("SELECT jurisdiction, count(*) FROM chunk WHERE embedding IS NOT NULL GROUP BY 1")
            _ELIGIBLE[key] = dict(self.cur.fetchall())
        counts = _ELIGIBLE[key]
        return sum(counts.values()) if self.juris is None else sum(counts.get(j, 0) for j in self.juris)

    def instruments_titled(self, words: str, n: int = 10,
                           jurisdictions: tuple[str, ...] | None = None) -> list[tuple[str, str, int]]:
        """[(instrument id, title, laws citing it)] whose title holds ALL of `words` (stemmed), in `jurisdictions`
        (else the session's), most relied-on first (law_citation_count, D-075) -- how a citation's named law is
        resolved. The caller decides what an amending Act's title means; nothing is dropped here."""
        j = list(jurisdictions) if jurisdictions else self.juris
        # preference: a SERVED law (the copy the corpus answers from) before an unserved copy; then federal law
        # before a territory's law of the same title (provincial codes reprint federal Acts under their titles:
        # Contract Act 1872, MFLO 1961); then reliance. A title that NAMES its province is that province's only, so
        # it never meets a federal twin; the caller adds same-title territorial copies as alternates (D-097).
        prefer = self.prefer
        self.cur.execute("""
            SELECT i.id::text, coalesce(nullif(i.display_title, ''), i.short_title),
                   coalesce(c.cited_by_laws, 0) AS rely
              FROM instrument i
              LEFT JOIN law_citation_count c ON c.document_id = i.document_id
                                            AND c.expression_ordinal = i.expression_ordinal
             WHERE (i.short_title &&& %(q)s OR i.display_title &&& %(q)s)
               AND i.is_active AND i.duplicate_of IS NULL
               AND (%(j)s::text[] IS NULL OR i.jurisdiction::text = ANY(%(j)s::text[]))
             ORDER BY EXISTS (SELECT 1 FROM mv_instrument_serving m WHERE m.instrument_id = i.id) DESC,
                      coalesce(array_position(%(prefer)s::text[], i.jurisdiction::text), 99),
                      rely DESC, pdb.score(i.id) DESC, i.id
             LIMIT %(n)s""", dict(q=words, n=n, j=j, prefer=prefer))
        return [(r[0], r[1], int(r[2])) for r in self.cur.fetchall()]

    def instrument_titles(self, instrument_ids: list[str]) -> dict[str, list[str]]:
        """{instrument id: [short title, display title]}: a printed name is fitted against both (D-149), since a
        display title can drop the acronym the short title prints ('Federal Investigation Agency Act (FIA), 1974')."""
        self.cur.execute("""SELECT id::text, short_title, display_title FROM instrument
                             WHERE id = ANY(%s::uuid[])""", (list(instrument_ids),))
        return {r[0]: [t for t in r[1:] if t] for r in self.cur.fetchall()}

    def label_units(self, label: str, instrument_ids: list[str]) -> list[Unit]:
        folded = "".join((label or "").split()).lower()
        self.cur.execute("""
            SELECT p.id::text, p.path::text, p.instrument_id::text FROM provision p
             WHERE replace(p.label, ' ', '') === %s AND p.is_active AND p.instrument_id = ANY(%s::uuid[])
               AND p.kind::text = ANY(%s)
             ORDER BY array_position(%s::uuid[], p.instrument_id), p.ordinal, p.id""",
                         (folded, instrument_ids, list(UNIT_KINDS), instrument_ids))
        return [Unit(*r) for r in self.cur.fetchall()]

    def named_units(self, text: str) -> tuple[list[Unit], list[str]]:
        """(units, phrases): the units holding a provision the courts call by a name the question uses word for word
        (provision_court_name, D-420), most-used name first, in the session's places; and the names matched. A hyphen
        and a space are the same ('pre-arrest bail', 'pre arrest bail'). They join the search as candidates the
        reranker scores, as an unnamed Article does (D-417), never as a resolved citation: the 8B dense space put
        s.498 CrPC nowhere near 'how to get pre-arrest bail', whose words its heading does not print."""
        fold = lambda s: " " + " ".join(re.findall(r"[a-z0-9]+", (s or "").lower())) + " "
        q = fold(text)
        if not q.strip():
            return [], []
        # D-445: a "pre-" name is asked the other way round too: "bail before arrest" is pre-arrest bail. Live, that
        # wording never had s.498 in its slate, and the answer gave a right to it from s.497
        def said(phrase: str) -> bool:
            if fold(phrase) in q:
                return True
            m = re.fullmatch(r"pre-(\w+) (\w+)", phrase)
            return bool(m) and re.search(rf" {m.group(2)}s? before (?:\w+ ){{0,3}}{m.group(1)}", q) is not None
        self.cur.execute("""
            SELECT n.provision_id::text, n.phrase FROM provision_court_name n
              JOIN provision p ON p.id = n.provision_id
              JOIN mv_instrument_serving m ON m.instrument_id = p.instrument_id
             WHERE (%(j)s::text[] IS NULL OR m.jurisdiction::text = ANY(%(j)s::text[]))
             ORDER BY n.judgments DESC, n.phrase, n.provision_id""", dict(j=self.juris))
        hits = [(pid, ph) for pid, ph in self.cur.fetchall() if said(ph)]
        if not hits:
            return [], []
        units = self.units_of([pid for pid, _ in hits])
        out = list({units[pid].unit_id: units[pid] for pid, _ in hits if pid in units}.values())
        return out, list(dict.fromkeys(ph for _, ph in hits))

    def defined_units(self, term: str, most: int = 3) -> list[Unit]:
        """D-484: the units in which a law in force defines `term` for the whole law, the law the courts cite most first, in
        the session's places. Candidates the reranker scores, never an answer by themselves: CrPC s.4 is a list of twenty-odd
        meanings and the search by words or by sense put it nowhere near "what is a cognizable offence?"."""
        t = " ".join((term or "").lower().split())
        keys = list(dict.fromkeys([t, t.replace(" ", "-"), t.replace("-", " "), *([t[:-1]] if t.endswith("s") else [])]))
        self.cur.execute("""
            SELECT d.unit_id::text
              FROM provision_definition d JOIN mv_instrument_serving m ON m.instrument_id = d.instrument_id
             WHERE d.term_key = ANY(%(k)s) AND d.scope = 'law' AND NOT d.empty AND m.currency = 'current'
               AND (%(j)s::text[] IS NULL OR m.jurisdiction::text = ANY(%(j)s::text[]))
             GROUP BY d.unit_id, d.instrument_id
             ORDER BY (SELECT count(*) FROM judgment_statute_reference r WHERE r.dst_instrument_id = d.instrument_id) DESC,
                      d.instrument_id LIMIT %(n)s""", dict(k=keys, j=self.juris, n=most))
        ids = [x for x, in self.cur.fetchall()]
        units = self.units_of(ids) if ids else {}
        return [units[x] for x in ids if x in units]

    def constitution_units(self, label: str) -> list[Unit]:
        """the units labelled `label` in the served constitutions of the session's places (D-417): the Constitution of
        Pakistan and the AJK Interim Constitution, federal first. For an Article cited with no law named ('Article
        184(3)' alone), which the citation path rightly does not resolve: these join the search as candidates the
        reranker scores, never as a resolved citation."""
        self.cur.execute("""
            SELECT m.instrument_id::text FROM mv_instrument_serving m
             WHERE m.instrument_title ~* '^(the\\s+)?(constitution of the islamic republic of pakistan|.*\\minterim constitution,?\\s*\\d{4})\\s*$'
               AND (%(j)s::text[] IS NULL OR m.jurisdiction::text = ANY(%(j)s::text[]))
             ORDER BY coalesce(array_position(%(prefer)s::text[], m.jurisdiction::text), 99), m.instrument_id""",
                         dict(j=self.juris, prefer=self.prefer))
        ids = [r[0] for r in self.cur.fetchall()]
        return self.label_units(label, ids) if ids else []

    def kind_ceiling(self, instrument_id: str, kind: str) -> int:
        """the highest leading number printed on the law's active units of `kind` ('section', 'article'), 0 if none;
        cached per session (D-186: whether 'section 30' is inside the law's own section numbering)"""
        cache = self.__dict__.setdefault("_kind_ceiling", {})
        if (instrument_id, kind) not in cache:
            self.cur.execute("""
                SELECT coalesce(max(substring(p.label FROM '^[0-9]+')::int), 0) FROM provision p
                 WHERE p.instrument_id = %s AND p.is_active AND p.kind::text = %s AND p.label ~ '^[0-9]+'""",
                             (instrument_id, kind))
            cache[(instrument_id, kind)] = self.cur.fetchone()[0]
        return cache[(instrument_id, kind)]

    def child_by_label(self, unit: Unit, labels: list[str]) -> Unit:
        """descend by printed labels ('1' then 'b' for s.302(1)(b)); stops at the deepest label found"""
        cur_unit = unit
        for lab in labels:
            self.cur.execute("""
                SELECT c.id::text, c.path::text, c.instrument_id::text FROM provision p
                  JOIN provision c ON c.parent_id = p.id AND c.is_active
                 WHERE p.id = %s AND lower(replace(c.label, ' ', '')) = lower(%s)
                 ORDER BY c.ordinal LIMIT 1""", (cur_unit.unit_id, lab))
            row = self.cur.fetchone()
            if row is None:
                break
            cur_unit = Unit(*row)
        return cur_unit

    def instrument_jurisdictions(self, instrument_ids: list[str]) -> dict[str, str]:
        """{instrument id: its jurisdiction (fed, punjab, sindh, kp, balochistan, ajk, gb)} -- the gate's place veto
        (D-102: a question with no territory whose best units are provincial laws of two provinces)"""
        if not instrument_ids:
            return {}
        self.cur.execute("SELECT id::text, jurisdiction::text FROM instrument WHERE id = ANY(%s::uuid[])",
                         (list(set(instrument_ids)),))
        return dict(self.cur.fetchall())

    def unit_titles(self, provision_ids: list[str]) -> dict[str, tuple]:
        """{unit id: (law short title, year, label)} -- the gate's copy test (D-388: another copy of the same section
        is not a rival for the margin)"""
        if not provision_ids:
            return {}
        self.cur.execute("""SELECT p.id::text, i.short_title, i.year, p.label
                              FROM provision p JOIN instrument i ON i.id = p.instrument_id
                             WHERE p.id = ANY(%s::uuid[])""", (list(set(provision_ids)),))
        return {r[0]: tuple(r[1:]) for r in self.cur.fetchall()}

    def units_of(self, provision_ids: list[str]) -> dict[str, Unit]:
        if not provision_ids:
            return {}
        self.cur.execute("""
            SELECT c.id::text,
                   coalesce(
                     (SELECT a.id::text || '|' || a.path::text FROM provision a
                       WHERE a.instrument_id = c.instrument_id AND a.path @> c.path AND a.kind::text = ANY(%s)
                       ORDER BY nlevel(a.path) DESC LIMIT 1),
                     (SELECT a.id::text || '|' || a.path::text FROM provision a
                       WHERE a.instrument_id = c.instrument_id AND a.path @> c.path AND a.kind::text = ANY(%s)
                       ORDER BY nlevel(a.path) LIMIT 1),
                     c.id::text || '|' || c.path::text),
                   c.instrument_id::text
              FROM provision c WHERE c.id = ANY(%s::uuid[])""",
                         (list(UNIT_KINDS), list(OUTER_KINDS), provision_ids))
        out = {}
        for pid, v, inst in self.cur.fetchall():
            uid, upath = v.split("|", 1)
            out[pid] = Unit(uid, upath, inst)
        return out

    # --- THE INV-5 GATE ---------------------------------------------------------------------------------------
    def operative_units(self, units: list[Unit]) -> dict[str, str]:
        """{unit id: version id of its first operative node, in printed order}; units with none are absent"""
        if not units:
            return {}
        self.cur.execute("""
            SELECT u.uid::text, pv.id::text, s.ordinal, s.path::text
              FROM unnest(%s::uuid[], %s::ltree[], %s::uuid[]) AS u(uid, path, inst)
              CROSS JOIN LATERAL (
                SELECT d.id, d.ordinal, d.path FROM provision d
                 WHERE d.instrument_id = u.inst AND d.path <@ u.path AND d.is_active
                 ORDER BY d.ordinal, d.path LIMIT %s) s
              JOIN provision_version pv ON pv.provision_id = s.id
             ORDER BY u.uid, s.ordinal, s.path, pv.id""",
                         ([u.unit_id for u in units], [u.path for u in units], [u.instrument_id for u in units],
                          int(SUBTREE_HEAD)))
        subtree = self.cur.fetchall()
        if not subtree:
            return {}
        self.cur.execute("""SELECT o.version_id::text FROM operative_provision o
                             WHERE o.version_id = ANY(%s::uuid[])
                               AND (%s::text[] IS NULL OR o.jurisdiction = ANY(%s::text[]))""",
                         (list({r[1] for r in subtree}), self.juris, self.juris))
        operative = {r[0] for r in self.cur.fetchall()}
        live: dict[str, str] = {}
        for uid, vid, _o, _p in subtree:
            if vid in operative:
                live.setdefault(uid, vid)
        return live

    def court_names(self, uids: list[str]) -> dict[str, str]:
        """{unit id: 'pre-arrest bail; bail application'} -- the names the courts give what is done under the unit or
        any provision inside it (provision_court_name, D-420), most-used first; units with none are absent. Derived
        from released judgments; not law text and never shown as the law (INV-1)."""
        if not uids:
            return {}
        self.cur.execute("""
            SELECT x.uid, string_agg(x.phrase, '; ' ORDER BY x.judgments DESC, x.phrase)
              FROM (SELECT DISTINCT ON (u.uid, n.phrase) u.uid::text AS uid, n.phrase, n.judgments
                      FROM unnest(%s::uuid[]) AS u(uid)
                      JOIN provision p ON p.id = u.uid
                      JOIN provision q ON q.instrument_id = p.instrument_id AND q.path <@ p.path
                      JOIN provision_court_name n ON n.provision_id = q.id
                     ORDER BY u.uid, n.phrase, n.judgments DESC) x
             GROUP BY x.uid""", (uids,))
        return dict(self.cur.fetchall())

    def unit_passages(self, cands: list[tuple[str, str]], max_chars: int = PASSAGE_CHARS,
                      max_nodes: int = PASSAGE_NODES, names: dict[str, str] | None = None,
                      late: list[tuple[str, ...]] | None = None, shown: dict[str, str] | None = None) -> dict[str, str]:
        """{unit id: what the reranker reads for it} for [(unit id, version id)] -- the gated candidates (docs/04
        §5.1: the question with the unit's heading, hierarchical prefix and words). The passage is the context prefix
        the unit's first operative version was embedded with (chunk.context_prefix: title | division | unit and
        heading), a newline, then the unit's OPERATIVE nodes in printed order -- read through operative_provision at
        this session's as_of and territory (INV-5), so a repealed or not-yet-commenced sub-section never reaches the
        reranker -- each as 'label heading text', cut at a word boundary after max_chars. A unit whose nodes are all
        unserved yields its prefix alone (the gate already required one operative node, so this is rare).
        `names` (court_names(), D-420) adds the courts' names for a unit to its prefix line, '(called in the courts:
        pre-arrest bail)', so the reranker can meet a question asked in the courts' words; the law's words follow
        unchanged.
        `late` (aliases.lay_lines, D-455) holds the statute's words for a lay term of the question: a line past the cut that
        holds them, with the line it hangs from, takes the end of the passage
        (measured against opening it: 13th against 16th for s.22-A); `shown` is filled with each one, for the record."""
        if not cands:
            return {}
        uids = [c[0] for c in cands]
        self.cur.execute("""
            SELECT u.uid::text, c.context_prefix, coalesce(o.instrument_title, '')
              FROM unnest(%s::uuid[], %s::uuid[]) AS u(uid, vid)
              LEFT JOIN chunk c ON c.version_id = u.vid AND c.seq = 0
              LEFT JOIN LATERAL (SELECT op.instrument_title FROM operative_provision op
                                  WHERE op.version_id = u.vid LIMIT 1) o ON true""",
                         (uids, [c[1] for c in cands]))
        prefix = {uid: (pfx or title) for uid, pfx, title in self.cur.fetchall()}
        self.cur.execute("""
            SELECT u.uid::text, n.label, n.heading, n.body, n.path::text
              FROM unnest(%s::uuid[]) WITH ORDINALITY AS u(uid, i)
              JOIN provision p ON p.id = u.uid
              CROSS JOIN LATERAL (
                SELECT o.label, o.heading, coalesce(nullif(o.text_en, ''), o.text_ur, '') AS body, o.ordinal, o.path
                  FROM operative_provision o
                 WHERE o.instrument_id = p.instrument_id AND o.path <@ p.path
                   AND (%s::text[] IS NULL OR o.jurisdiction = ANY(%s::text[]))
                 ORDER BY o.ordinal, o.path LIMIT %s) n
             ORDER BY u.i, n.ordinal, n.path""", (uids, self.juris, self.juris, int(max_nodes)))
        body: dict[str, list[str]] = {uid: [] for uid in uids}
        size = dict.fromkeys(uids, 0)
        lines: dict[str, dict[str, str]] = {uid: {} for uid in uids}          # with `late`: every line, by its path
        tail: dict[str, str] = {}
        for uid, label, heading, text, path in self.cur.fetchall():
            if size[uid] >= max_chars and not late:
                continue
            line = " ".join(" ".join(x.split()) for x in (label or "", heading or "", text or "") if x and x.strip())
            if not line:
                continue
            if late:
                lines[uid][path] = line
                if size[uid] + len(line) > max_chars and uid not in tail and _holds(line, late):
                    piece = next((x for x in re.split(r"(?<=[.;])\s+", line) if _holds(x, late)), line)
                    stem = lines[uid].get(path.rpartition(".")[0], "")
                    tail[uid] = (f"{stem} {piece}" if stem and stem not in body[uid] and len(stem) < 300 else piece)[:400]
            if size[uid] >= max_chars:
                continue
            body[uid].append(line)
            size[uid] += len(line) + 1
        out = {}
        for uid in uids:
            words = "\n".join(body[uid])
            if len(words) > max_chars:
                cut = words.rfind(" ", 0, max_chars)
                words = words[: cut if cut > max_chars // 2 else max_chars]
            if uid in tail and tail[uid] not in words:
                room = max_chars - len(tail[uid]) - 5
                words = f"{words[:words.rfind(' ', 0, room)]} ... {tail[uid]}"
                if shown is not None:
                    shown[uid] = tail[uid]
            head = prefix.get(uid) or ""
            if names and names.get(uid):
                head = f"{head} (called in the courts: {names[uid]})"
            out[uid] = head + "\n" + words
        return out

    def unit_snippets(self, cands: list[tuple[str, str]], max_chars: int = PASSAGE_CHARS,
                      max_nodes: int = PASSAGE_NODES) -> dict[str, str]:
        """{unit id: the opening of the unit's own words, for a reader} -- the same operative nodes as unit_passages
        (INV-5), without what a card already shows: no title, division or context prefix, and not the unit's own
        label and heading; each node below it led by its label in brackets ('(a) punished with death as qisas'), so a
        clause's letter never reads as a stray word or footnote number (D-417, E2E check finding 10)."""
        if not cands:
            return {}
        uids = [c[0] for c in cands]
        self.cur.execute("""
            SELECT u.uid::text, n.label, n.heading, n.body, n.path = p.path
              FROM unnest(%s::uuid[]) WITH ORDINALITY AS u(uid, i)
              JOIN provision p ON p.id = u.uid
              CROSS JOIN LATERAL (
                SELECT o.label, o.heading, replace(coalesce(nullif(o.text_en, ''), o.text_ur, ''), chr(173), '-') AS body, o.ordinal, o.path
                  FROM operative_provision o
                 WHERE o.instrument_id = p.instrument_id AND o.path <@ p.path
                   AND (%s::text[] IS NULL OR o.jurisdiction = ANY(%s::text[]))
                 ORDER BY o.ordinal, o.path LIMIT %s) n
             ORDER BY u.i, n.ordinal, n.path""", (uids, self.juris, self.juris, int(max_nodes)))
        parts: dict[str, list[str]] = {uid: [] for uid in uids}
        for uid, label, heading, text, own in self.cur.fetchall():
            words = " ".join((text or "").split())
            if own:
                # the unit's own text, after the rule marks a print sets between heading and text ('– Whoever')
                line = re.sub(r"^[\s_\-\u2013\u2014.:]+", "", words)
            else:
                lab = " ".join((label or "").split())
                head = " ".join((heading or "").split())
                line = " ".join(x for x in (f"({lab})" if lab else "", head, words) if x)
            if line:
                parts[uid].append(line)
        out = {}
        for uid in uids:
            words = " ".join(parts[uid])
            if len(words) > max_chars:
                cut = words.rfind(" ", 0, max_chars)
                words = words[: cut if cut > max_chars // 2 else max_chars]
            out[uid] = words
        return out


@contextmanager
def session(filters: Filters, connect_fn=connect):
    """one read-only transaction with nzq.as_of and nzq.territory set (INV-5); rolled back on exit"""
    if type(filters.as_of) is not date:
        raise ValueError("as_of is mandatory (INV-5) and is a date, not a datetime")
    with connect_fn() as conn, conn.cursor() as cur:
        cur.execute("SET LOCAL client_min_messages = error")      # pg_search planner notices are not errors
        # pg_search 0.25.6 under a GENERIC plan drops its match filter: psycopg prepares a statement after 5 runs and
        # Postgres goes generic after 5 more, so from the 11th run on one connection a title matching nothing
        # returned 5 arbitrary rows (reproduced 18 Nov 2026, D-097). Custom plans only, wherever pg_search is read.
        cur.execute("SET LOCAL plan_cache_mode = force_custom_plan")
        cur.execute("SELECT set_config('nzq.as_of', %s, true), set_config('nzq.territory', %s, true)",
                    (filters.as_of.isoformat(), filters.territory or ""))
        try:
            yield Session(cur, filters)
        finally:
            conn.rollback()
