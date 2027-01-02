"""Bounded preview of the release views (docs/07 §2–3, INV-4/5).

No DDL, replay, adjudication, or corpus writes. No whole-tree queries on taps.
The pool has an explicit connection/queue budget independent of mobile users.

Historical expressions (migration 0064). An instrument an active manifest
declares historical -- owner decision 'historical-expression', e.g. document
4434 e0, the Constitution as amended to the 22nd Amendment -- is listed and
opened only for an `as_of` inside its window [valid_from, valid_to); at any
other date, today included, every read below answers as if it did not exist,
so it is never offered as current law (INV-5). `children()` and `provision()`
inherit the gate through `_instrument`. Without an `as_of` the API asks for
today, so a historical text is not discoverable by default (docs/SCHEMA.md).
The current expression of the same work is resolved at read time from its
stable key, on single-instrument opens only. Each read has a `_name(conn, ...)`
form over a connection, so a test can run the exact SQL inside a rolled-back
transaction.
"""
import re
from contextlib import contextmanager
from datetime import date
from uuid import UUID

from psycopg.rows import dict_row, tuple_row
from psycopg_pool import ConnectionPool

from nizam.storage import law_names, unit_search
from nizam.storage.db import dsn, pool_limits
from nizam.storage.lexical import Filters
from nizam.storage.printed_slips import notes_for
from nizam.storage.area_changes import area_changes
from nizam.storage.standing import standing_at

# The instrument-level as_of gate (0064). A plain instrument has no row in
# v_instrument_historical and passes at every date.
HISTORICAL_GATE = "(h.instrument_id IS NULL OR h.historical_validity @> %(as_of)s::date)"

# The rendered name is the reviewed display title (migration 0070) when one stands, else the catalogue short title.
_INSTRUMENT_COLUMNS = """
    i.id, coalesce(i.display_title, i.short_title) AS title, i.kind::text, i.year, i.jurisdiction::text,
    i.status::text, i.source_url, i.document_id, i.source_sha256 AS source_hash,
    h.instrument_id IS NOT NULL AS historical,
    h.valid_from::text AS valid_from, h.valid_to::text AS valid_to,
    (SELECT jsonb_build_object('currency', m.currency, 'reason', m.currency_reason, 'year', m.instrument_year,
                               'enacted_on', m.enacted_on, 'commenced_on', m.commenced_on,
                               'not_current_from', m.not_current_from, 'repealed_on', m.law_repealed_on)
       FROM mv_instrument_serving m WHERE m.instrument_id = i.id) AS serving,
    (SELECT c.cited_by_laws FROM law_citation_count c
      WHERE c.document_id = i.document_id AND c.expression_ordinal = i.expression_ordinal) AS cited_by_laws"""



def _stand(row: dict | None, as_of: date) -> dict | None:
    """the row's `serving` record read at `as_of` as `currency` and `currency_reason` (D-427)"""
    if row is not None:
        s = row.pop('serving', None)
        row['currency'], row['currency_reason'] = standing_at(as_of, **s) if s else (None, None)
    return row


# How much the rest of the corpus relies on a law (migration 0107, D-075): laws citing it by title, plus three for
# each law linked to it by a recorded amends / repeals / empowers edge. The editorial shelf (collections.POPULAR) is
# kept on top. A ranking signal only: it orders lists, it never decides what the law is.
RELIANCE = """(coalesce(c.cited_by_laws, 0) + 3 * coalesce(c.edges_in, 0)
               + CASE WHEN ii.document_id = ANY(%(shelf)s) THEN 100000 ELSE 0 END)"""


class LibraryRead:
    def __init__(self):
        self.pool = ConnectionPool(dsn(), **pool_limits(), open=False,
                                   kwargs={"row_factory": dict_row})

    def open(self):
        self.pool.open()

    def close(self):
        self.pool.close()

    @contextmanager
    def transaction(self):
        with self.pool.connection() as conn, conn.transaction():
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            conn.execute("SET LOCAL statement_timeout = '12s'")
            yield conn

    @staticmethod
    def _instruments(conn, *, q: str, jurisdiction: str, kind: str,
                     after: list | None, limit: int, as_of: date, shelf: list[int] | None = None,
                     named: list[str] | None = None):
        """`named`: the law the reader typed by its short name (D-455), ranked first whatever its title prints.
        Ordered by (title rank, the laws the corpus relies on most first, title, id) and continued by keyset on
        that quadruple. `after` is the last row's [rank, reliance, sort title, id] (D-075)."""
        # A name is matched by its words: 'qanun e shahadat' is 'Qanun-e-Shahadat', and 'tenancy punjab' the 'Punjab
        # Tenancy Act' -- after the titles that hold the words as typed (rank 3, its amendments 4; D-455)
        typed = law_names.words(q)
        # Filter and order the serving snapshot (0094/0105: released, served laws only, rendered titles), then
        # fetch instrument details for this page alone. Rank: 0 = the title starts with the query, 1 = it contains
        # it, 2 = an amending law ('... (Amendment) ...') -- so 'penal code' finds the Code before its amendments.
        # Within a rank, the laws other laws cite most come first (law_citation_count, 0107): browsing a province's
        # Rules shows the Rules practice turns on before the hundreds that nothing cites.
        # Sort key ignores a leading number or 'The' ('21.The Inland ...', 'The Contract Act' under C).
        rows = conn.execute(f"""
            WITH t AS (
                SELECT m.instrument_id AS id,
                       -- strip only leading digits, punctuation and 'the'; never letters of any script (an Urdu
                       -- title stripped to '' sorted first)
                       regexp_replace(lower(m.instrument_title), '^[0-9[:space:][:punct:]]*(the\\s+)?', '')
                       AS sort_title,
                       lower(m.instrument_title) ~ '\\mamend' AS amending, f.folded
                  FROM mv_instrument_serving m
                 CROSS JOIN LATERAL (SELECT regexp_replace(lower(m.instrument_title), '[[:space:][:punct:]]+(the[[:space:]]+)*',
                                                           ' ', 'g') AS folded) f
                 WHERE (%(q)s = '' OR m.instrument_id = ANY(%(named)s::uuid[])
                        OR (cardinality(%(each)s::text[]) > 0 AND ' ' || f.folded LIKE ALL (%(each)s::text[])))
                   AND (%(jurisdiction)s = '' OR m.jurisdiction = %(jurisdiction)s)
                   AND (%(kind)s = '' OR m.instrument_kind = %(kind)s)),
            ranked AS (
                SELECT t.id, t.sort_title,
                       CASE WHEN t.id = ANY(%(named)s::uuid[]) THEN -1
                            WHEN folded NOT LIKE %(phrase)s THEN CASE WHEN amending THEN 4 ELSE 3 END
                            WHEN amending THEN 2
                            WHEN regexp_replace(folded, '^[0-9 ]*(the )?', '') LIKE %(prefix)s THEN 0 ELSE 1 END
                       AS sort_rank,
                       {RELIANCE} AS reliance
                  FROM t JOIN instrument ii ON ii.id = t.id
                  LEFT JOIN law_citation_count c
                    ON c.document_id = ii.document_id AND c.expression_ordinal = ii.expression_ordinal),
            page AS (
                SELECT * FROM ranked
                 WHERE %(after_rank)s::int IS NULL
                    OR (sort_rank, -reliance, sort_title, id)
                       > (%(after_rank)s::int, -%(after_reliance)s::int, %(after_title)s::text, %(after_id)s::uuid)
                 ORDER BY sort_rank, reliance DESC, sort_title, id LIMIT %(limit)s)
            SELECT {_INSTRUMENT_COLUMNS}, NULL::uuid AS current_instrument_id, p.sort_rank, p.reliance, p.sort_title
              FROM page p JOIN instrument i ON i.id = p.id
              LEFT JOIN v_instrument_historical h ON h.instrument_id = i.id
             WHERE {HISTORICAL_GATE}
             ORDER BY p.sort_rank, p.reliance DESC, p.sort_title, p.id
        """, dict(q=q, each=[] if named and min(map(len, typed)) < 3 else ['% ' + w + '%' for w in typed], phrase='%' + ' '.join(typed) + '%', prefix=' '.join(typed) + '%',
                  named=list(named or []), shelf=list(shelf or []),
                  jurisdiction=jurisdiction, kind=kind, limit=limit, as_of=as_of,
                  after_rank=after[0] if after else None, after_reliance=after[1] if after else None,
                  after_title=after[2] if after else None, after_id=after[3] if after else None)).fetchall()
        return rows

    # ------------------------------------------------------------------ search by subject (18 Nov 2026, D-075)
    # 'robbery', 'bail', 'rent': laws whose section headings or marginal notes say it, each with its best matching
    # units, ranked by how well the headings match and how much the corpus relies on the law; current law first.
    # A library browse aid over headings (index provision_heading_fts, 0107), not L3 retrieval: no answer is formed.
    SUBJECT_UNITS = 3

    def subject_search(self, *, q: str, jurisdiction: str, kind: str, as_of: date, limit: int,
                       shelf: list[int] | None = None):
        with self.transaction() as conn:
            hits = conn.execute(f"""
                WITH qq AS (SELECT websearch_to_tsquery('english', %(q)s) AS q),
                served AS (
                    SELECT m.instrument_id, m.currency FROM mv_instrument_serving m
                     WHERE (%(jurisdiction)s = '' OR m.jurisdiction = %(jurisdiction)s)
                       AND (%(kind)s = '' OR m.instrument_kind = %(kind)s)),
                unit AS (
                    SELECT p.instrument_id, p.id, p.kind::text AS kind, p.label,
                           coalesce(p.heading, p.marginal_note) AS heading, p.ordinal,
                           ts_rank(to_tsvector('english', coalesce(p.heading, '') || ' ' || coalesce(p.marginal_note, '')),
                                   qq.q) AS rank
                      FROM provision p, qq
                     WHERE p.is_active AND (p.heading IS NOT NULL OR p.marginal_note IS NOT NULL)
                       AND to_tsvector('english', coalesce(p.heading, '') || ' ' || coalesce(p.marginal_note, ''))
                           @@ qq.q),
                law AS (
                    SELECT u.instrument_id, s.currency, count(*) AS matches, max(u.rank) AS best,
                           (array_agg(jsonb_build_object('id', u.id, 'kind', u.kind, 'label', u.label,
                                                          'heading', u.heading)
                                      ORDER BY u.rank DESC, u.ordinal))[1:{self.SUBJECT_UNITS}] AS units
                      FROM unit u JOIN served s ON s.instrument_id = u.instrument_id
                     GROUP BY 1, 2)
                SELECT l.instrument_id, l.matches, l.units, {RELIANCE} AS reliance
                  FROM law l JOIN instrument ii ON ii.id = l.instrument_id
                  LEFT JOIN law_citation_count c
                    ON c.document_id = ii.document_id AND c.expression_ordinal = ii.expression_ordinal
                 ORDER BY (l.currency = 'current') DESC,
                          l.best * 10 + ln(1 + least(l.matches, 20)) + ln(1 + {RELIANCE}) DESC
                 LIMIT %(limit)s
            """, dict(q=q, jurisdiction=jurisdiction, kind=kind, limit=limit, shelf=list(shelf or []))).fetchall()
            out, seen = [], set()
            for h in hits:
                inst = self._instrument(conn, h['instrument_id'], as_of)
                if not inst:
                    continue
                # with no jurisdiction chosen, a law reproduced in another code (the Punjab Code's copy of the PPC)
                # is shown once: its most relied-on copy, which the order above puts first
                name = re.sub(r'[^a-z0-9]+', ' ', re.sub(r'^\s*the\s+|,?\s*\d{4}\s*$', '',
                                                         (inst['title'] or '').lower())).strip()
                if not jurisdiction and name and name in seen:
                    continue
                seen.add(name)
                out.append(dict(instrument=inst, matches=h['matches'], units=h['units']))
            return out

    def instruments(self, *, q: str, jurisdiction: str, kind: str,
                    after: list | None, limit: int, as_of: date, shelf: list[int] | None = None):
        with self.transaction() as conn:
            named = law_names.laws_named(self._names(conn, as_of), q) if q else []
            return [_stand(r, as_of) for r in
                    self._instruments(conn, q=q, jurisdiction=jurisdiction, kind=kind,
                                      after=after, limit=limit, as_of=as_of, shelf=shelf, named=named)]

    @staticmethod
    def _names(conn, as_of: date) -> unit_search.Session:
        # as unit_search.session: a date for every operative read (INV-5), custom plans wherever pg_search is read (D-097)
        conn.execute("SELECT set_config('nzq.as_of', %s, true), set_config('nzq.territory', '', true), "
                     "set_config('plan_cache_mode', 'force_custom_plan', true)", (as_of.isoformat(),))
        return unit_search.Session(conn.cursor(row_factory=tuple_row), Filters(as_of=as_of))

    def unit_typed(self, *, q: str, jurisdiction: str, as_of: date) -> dict | None:
        """The section, Article, or Order and Rule the typed words name (D-455), as a subject hit; None when they name none
        that is served at this date, or its law is of another place than the one chosen."""
        with self.transaction() as conn:
            session = self._names(conn, as_of)
            got = law_names.unit_named(session, q)
            if not got or not session.operative_units([got[0]]).get(got[0].unit_id):
                return None
            inst = self._instrument(conn, got[0].instrument_id, as_of)
            if not inst or jurisdiction and inst['jurisdiction'] != jurisdiction:
                return None
            # a Rule is known by its Order, so its label carries it: 'ORDER VII, 11'; both are printed labels (INV-1)
            u = conn.execute("""
                SELECT p.id, CASE WHEN o.id IS NULL THEN p.kind::text ELSE 'rule' END AS kind,
                       CASE WHEN o.id IS NULL THEN p.label ELSE o.label || ', ' || p.label END AS label,
                       coalesce(p.heading, p.marginal_note) AS heading
                  FROM provision p LEFT JOIN provision o ON o.id = p.parent_id AND o.kind = 'order'
                 WHERE p.id = %s""", (got[0].unit_id,)).fetchone()
            return dict(instrument=inst, matches=1, units=[u])

    @staticmethod
    def _instrument(conn, instrument_id: UUID, as_of: date, *, resolve_current: bool = False):
        """The released instrument, if it is readable at `as_of`; the current
        expression of its work is resolved (to the active, released revision of
        the stable key) only when `resolve_current` -- a single-instrument open."""
        current = ("""(SELECT c.id FROM v_release_instrument c
                        WHERE c.source_observation_id = h.current_source_observation_id
                          AND c.expression_ordinal = h.current_expression_ordinal)"""
                   if resolve_current else "NULL::uuid")
        return _stand(conn.execute(f"""
            SELECT {_INSTRUMENT_COLUMNS}, {current} AS current_instrument_id
              FROM v_release_instrument i
              LEFT JOIN v_instrument_historical h ON h.instrument_id = i.id
             WHERE i.id = %(id)s AND {HISTORICAL_GATE}
        """, dict(id=instrument_id, as_of=as_of)).fetchone(), as_of)

    @staticmethod
    def _historical_window(conn, instrument_id: UUID):
        """The window of a released historical instrument, whatever the date --
        so a closed-door open can say why, rather than a bare 404."""
        return conn.execute("""
            SELECT h.valid_from::text AS valid_from, h.valid_to::text AS valid_to
              FROM v_instrument_historical h
              JOIN v_release_instrument i ON i.id = h.instrument_id
             WHERE h.instrument_id = %s
        """, (instrument_id,)).fetchone()

    def instrument(self, instrument_id: UUID, *, as_of: date):
        with self.transaction() as conn:
            return self._instrument(conn, instrument_id, as_of, resolve_current=True)

    def historical_window(self, instrument_id: UUID):
        with self.transaction() as conn:
            return self._historical_window(conn, instrument_id)

    def _children(self, conn, instrument_id: UUID, *, parent: UUID | None,
                  after: tuple[int, str] | None, limit: int, as_of: date):
        if not self._instrument(conn, instrument_id, as_of):
            return None
        if parent and not conn.execute(
            "SELECT 1 FROM v_release_provision WHERE id=%s AND instrument_id=%s",
            (parent, instrument_id)).fetchone():
            return None
        # Parent already passed the release boundary in this same snapshot.
        # No recursive subtree, version text, or total count in list responses.
        rows = conn.execute("""
            SELECT p.id, p.instrument_id, p.parent_id, p.label, p.heading,
                   p.marginal_note, p.kind::text, p.ordinal, p.first_page, p.path::text AS path,
                   EXISTS(SELECT 1 FROM provision c WHERE c.parent_id=p.id
                          AND c.instrument_id=p.instrument_id AND c.is_active) AS has_children
              FROM provision p
             WHERE p.instrument_id=%(instrument)s AND p.is_active
               AND p.parent_id IS NOT DISTINCT FROM %(parent)s::uuid
               AND (%(ordinal)s::int IS NULL OR (p.ordinal,p.id) >
                    (%(ordinal)s::int,%(id)s::uuid))
             ORDER BY p.ordinal,p.id LIMIT %(limit)s
        """, dict(instrument=instrument_id, parent=parent,
                  ordinal=after[0] if after else None, id=after[1] if after else None,
                  limit=limit)).fetchall()
        self._add_captions(conn, instrument_id, rows, as_of)
        return rows

    # ------------------------------------------------------------------ division captions (17 Nov 2026)
    # A Part or Chapter whose printed title line the parser kept as the division's own words ('PART I' then
    # 'INTRODUCTORY') has no heading, so lists showed it as 'Part I' alone. Its caption is its heading, else that
    # short served text -- the rule the law page's chapter groups already follow (D-065). Read through
    # operative_provision as at the date (INV-5), with the instrument and paths as values (see unit text below).
    CAPTION_KINDS = ('part', 'chapter', 'division', 'title', 'schedule', 'annexure', 'appendix', 'order')
    CAPTION_CHARS = 120

    def _add_captions(self, conn, instrument_id: UUID, rows: list[dict], as_of: date):
        need = [r['path'] for r in rows if r['kind'] in self.CAPTION_KINDS and not r.get('heading')]
        served = {}
        if need:
            conn.execute("SELECT set_config('nzq.as_of', %s, true), set_config('nzq.territory', '', true)",
                         (as_of.isoformat(),))
            served = {r['path']: ' '.join((r['text'] or '').split()) for r in conn.execute("""
                SELECT path::text AS path, replace(CASE WHEN text_language IN ('ur', 'sd') THEN text_ur ELSE text_en END, chr(173), '-') AS text
                  FROM operative_provision WHERE instrument_id = %s AND path = ANY(%s::ltree[])
            """, (instrument_id, need)).fetchall()}
        for r in rows:
            own = served.get(r.pop('path'), '')
            r['caption'] = r.get('heading') or (own if 0 < len(own) <= self.CAPTION_CHARS else None)

    def children(self, instrument_id: UUID, *, parent: UUID | None,
                 after: tuple[int, str] | None, limit: int, as_of: date):
        with self.transaction() as conn:
            return self._children(conn, instrument_id, parent=parent, after=after,
                                  limit=limit, as_of=as_of)

    def _provision(self, conn, provision_id: UUID, *, as_of: date, with_version: bool = True):
        row = conn.execute("""
            SELECT p.id, p.instrument_id, p.parent_id, p.label, p.heading,
                   p.marginal_note, p.kind::text, p.ordinal, p.first_page,
                   EXISTS(SELECT 1 FROM provision c WHERE c.parent_id=p.id
                          AND c.instrument_id=p.instrument_id AND c.is_active) AS has_children
              FROM provision p
             WHERE p.id=%(id)s AND p.is_active
        """, dict(id=provision_id, as_of=as_of)).fetchone()
        if not row:
            return None
        row['instrument'] = self._instrument(conn, row['instrument_id'], as_of,
                                             resolve_current=True)
        if not row['instrument']:
            return None
        if row['kind'] == 'preamble':
            row['kind'] = self._preamble_kind(conn, row)
        # Same-snapshot release check above is mandatory. Separating it
        # avoids expanding the expensive release proof twice in one join.
        # The segmenter writes every expression's text to text_en; an Urdu or Sindhi expression (instrument
        # text_language, measured, migration 0070) is served as text_ur and never as English.
        version = None if not with_version else conn.execute("""
            SELECT CASE WHEN i.text_language IN ('ur', 'sd') THEN NULL ELSE replace(v.text_en, chr(173), '-') END AS text_en,
                   CASE WHEN i.text_language IN ('ur', 'sd') THEN coalesce(v.text_ur, v.text_en)
                        ELSE v.text_ur END AS text_ur,
                   i.text_language,
                   v.operation::text,
                   lower(v.validity)::text AS valid_from, upper(v.validity)::text AS valid_to
              FROM provision_version v
              JOIN provision p ON p.id = v.provision_id
              JOIN instrument i ON i.id = p.instrument_id
             WHERE v.provision_id=%s AND v.validity @> %s::date
        """, (provision_id, as_of)).fetchone()
        row.update(version or dict(text_en=None,text_ur=None,text_language=None,operation=None,
                                   valid_from=None,valid_to=None))
        # Ancestors are a short path, not the entire instrument tree.
        row['ancestors'] = conn.execute("""
            SELECT a.id, a.label, a.heading, a.kind::text, a.path::text AS path
              FROM provision a JOIN provision p ON p.id=%s
             WHERE a.instrument_id=p.instrument_id AND a.is_active
               AND a.path @> p.path AND a.id<>p.id
             ORDER BY nlevel(a.path)
        """, (provision_id,)).fetchall()
        # an Order's own numbered units are its Rules (D-455): 'Rule 11', never 'Clause 11'
        if row['kind'] == 'clause' and row['ancestors'] and row['ancestors'][-1]['kind'] == 'order' \
                and re.match(r'\d', row['label'] or ''):
            row['kind'] = 'rule'
        self._add_captions(conn, row['instrument_id'], row['ancestors'], as_of)
        return row

    @staticmethod
    def _preamble_kind(conn, row) -> str:
        """'recital' when this 'preamble' is a printed form's words (`form_recitals`), else 'preamble'"""
        units = conn.execute("""
            SELECT p.path::text AS path, p.kind::text AS kind, p.label, p.ordinal, p.first_page,
                   CASE WHEN p.kind = 'preamble' THEN (SELECT coalesce(v.text_ur, v.text_en) FROM provision_version v
                         WHERE v.provision_id = p.id ORDER BY lower(v.validity) DESC LIMIT 1) END AS text
              FROM provision p
             WHERE p.instrument_id = %s AND p.is_active AND p.kind IN ('preamble', 'section', 'article')
        """, (row['instrument_id'],)).fetchall()
        here = next((u['path'] for u in units if u['kind'] == 'preamble' and u['ordinal'] == row['ordinal']), None)
        return 'recital' if here in form_recitals(units, {u['path']: u['text'] for u in units}) else 'preamble'

    def provision(self, provision_id: UUID, *, as_of: date):
        with self.transaction() as conn:
            return self._provision(conn, provision_id, as_of=as_of)

    # ------------------------------------------------------------------ unit text (17 Nov 2026)
    # A unit and everything under it, as `operative_provision` serves it (INV-5: never the base table): the reader
    # shows a section the way the statute prints it -- sub-sections, clauses, provisos -- in ONE request instead of
    # one tap and one round trip per sub-unit. Bounded by UNIT_NODE_LIMIT; `truncated` says when more exist.
    #
    # The view is queried with the instrument id and path as VALUES, resolved first: joined from a CTE the planner
    # evaluated operative_provision over every law (47 s for one section); with values it is ~10 ms.
    UNIT_NODE_LIMIT = 400

    @staticmethod
    def _law_status(conn, instrument_id: UUID):
        """The law-level serving record (mv_instrument_serving, migrations 0093-0095); None for an as-made text that
        is served through its consolidated twin (0075)."""
        return conn.execute("""
            SELECT currency, currency_reason, not_current_from::text, law_repealed_on::text AS repealed_on,
                   enacted_on::text, commenced_on::text, territory_reach, extent_basis, territory_exits
              FROM mv_instrument_serving WHERE instrument_id = %s
        """, (instrument_id,)).fetchone()

    @staticmethod
    def _law_at(law: dict | None, instrument: dict, as_of: date) -> dict | None:
        """the serving record with its standing at `as_of` (D-427); the reason codes above read the record itself"""
        if law is None:
            return None
        currency, reason = standing_at(as_of, currency=law['currency'], reason=law['currency_reason'],
                                       year=instrument.get('year'), enacted_on=law['enacted_on'],
                                       commenced_on=law['commenced_on'], not_current_from=law['not_current_from'],
                                       repealed_on=law['repealed_on'])
        return dict(law, currency=currency, currency_reason=reason)

    def _unit_text(self, conn, provision_id: UUID, *, as_of: date, territory: str | None):
        # the head carries identity, ancestors and the instrument; its words come from the served nodes below
        head = self._provision(conn, provision_id, as_of=as_of, with_version=False)
        if head is None:
            return None
        root = conn.execute("SELECT path::text FROM provision WHERE id = %s", (provision_id,)).fetchone()
        conn.execute("SELECT set_config('nzq.as_of', %s, true), set_config('nzq.territory', %s, true)",
                     (as_of.isoformat(), territory or ''))
        rows = conn.execute("""
            SELECT provision_id AS id, parent_id, provision_kind AS kind, label, heading, marginal_note,
                   nlevel(path) - nlevel(%(root)s::ltree) AS depth, first_page,     -- chr(173): a printed hyphen (D-455)
                   replace(text_en, chr(173), '-') AS text_en, text_ur, text_language, operation, survives_repeal
              FROM operative_provision
             WHERE instrument_id = %(instrument)s AND path <@ %(root)s::ltree
             ORDER BY ordinal, path
             LIMIT %(limit)s
        """, dict(instrument=head['instrument_id'], root=root['path'], limit=self.UNIT_NODE_LIMIT + 1)).fetchall()
        slips = notes_for(conn.cursor(), {r['id']: r['text_en'] for r in rows})             # D-487: a slip of the press is told, never corrected
        rows = [dict(r, print_note=slips.get(str(r['id']))) for r in rows]
        law = self._law_status(conn, head['instrument_id'])
        not_served, not_served_from = None, None
        # a heading-only unit (a section whose words are all in its sub-sections) has no version of its own: it is
        # served when anything under it is; only an empty subtree needs a reason
        if not rows:
            not_served, not_served_from = self._why_not_served(conn, head, root['path'], law, as_of, territory)
        law = self._law_at(law, head.get('instrument') or {}, as_of)
        return dict(item=head, law=law, nodes=rows[:self.UNIT_NODE_LIMIT],
                    truncated=len(rows) > self.UNIT_NODE_LIMIT,
                    not_served=not_served, not_served_from=not_served_from,
                    **(area_changes(conn, [provision_id], as_of, territory).get(str(provision_id))
                       or {'withdrawn_in': [], 'changed_in': []}))

    @staticmethod
    def _why_not_served(conn, head, root_path, law, as_of: date, territory: str | None):
        """Why the unit is not served at `as_of` in `territory`, from the same records the view reads. A reason code,
        never a guess; 'no_text_for_date' is the honest remainder (e.g. text known only from its capture date)."""
        if law is None:
            return 'served_through_consolidated_text', None
        iso = as_of.isoformat()
        if law['repealed_on'] and law['repealed_on'] <= iso:
            return 'law_repealed', law['repealed_on']
        if law['currency'] in ('not_current', 'historical') and law['not_current_from'] \
                and law['not_current_from'] <= iso:
            return f"law_{law['currency']}", law['not_current_from']
        if (law['enacted_on'] and law['enacted_on'] > iso) or (law['commenced_on'] and law['commenced_on'] > iso):
            return 'law_not_yet_in_force', law['commenced_on'] or law['enacted_on']
        if territory and territory not in (law['territory_reach'] or []):
            return 'law_does_not_run_in_territory', None
        exit_on = (law['territory_exits'] or {}).get(territory) if territory else None
        if exit_on and exit_on <= iso:
            return 'law_repealed_in_territory', exit_on
        cut = conn.execute("""
            SELECT min(effective_from)::text AS d FROM mv_provision_repeal
             WHERE instrument_id = %s AND %s::ltree <@ path AND effective_from <= %s
               AND (territory_key = '*' OR territory_key = %s)
        """, (head['instrument_id'], root_path, as_of, territory or '*')).fetchone()
        if cut and cut['d']:
            return 'unit_repealed', cut['d']
        return 'no_text_for_date', None

    def unit_text(self, provision_id: UUID, *, as_of: date, territory: str | None = None):
        with self.transaction() as conn:
            return self._unit_text(conn, provision_id, as_of=as_of, territory=territory)

    # ------------------------------------------------------------------ section index (17 Nov 2026)
    # Every served section-level unit of a law, in printed order, with its Part/Chapter, a short preview of its own
    # words and a citation rendered from the records (INV-1). One pass over operative_provision for the law (the
    # PPC: 1,373 served units, 2.3 s cold, ~30 ms warm), then cached per (law, as_of, territory) so pages are slices
    # of a list -- a reader scrolling 642 sections never waits on the database again.
    # a preamble is listed too, first: it precedes the enacting text by definition, though 477 released laws carry an
    # ordinal after their first section (the segmenter numbers it after the opening chapter's subtree)
    # an annexure or appendix carries law text as a schedule does (the Constitution's Annex, D-069)
    SECTION_KINDS = ('preamble', 'notification', 'section', 'article', 'rule', 'regulation', 'schedule', 'annexure',
                     'appendix')   # notification: an unnumbered notification's one unit (D-115)
    CONTAINER_KINDS = ('part', 'chapter', 'division', 'title')
    SCHEDULE_KINDS = ('schedule', 'annexure', 'appendix')
    PREVIEW_CHARS = 300
    _index_cache: dict = {}
    _INDEX_TTL = 600.0
    _INDEX_MAX = 64

    @classmethod
    def _cached(cls, key):
        import time
        hit = cls._index_cache.get(key)
        if hit and time.monotonic() - hit[0] < cls._INDEX_TTL:
            return hit[1]
        return None

    @classmethod
    def _remember(cls, key, value):
        import time
        if len(cls._index_cache) >= cls._INDEX_MAX:
            oldest = min(cls._index_cache, key=lambda k: cls._index_cache[k][0])
            cls._index_cache.pop(oldest, None)
        cls._index_cache[key] = (time.monotonic(), value)

    def _section_index(self, conn, instrument_id: UUID, *, as_of: date, territory: str | None):
        key = (str(instrument_id), as_of.isoformat(), territory or '')
        if (hit := self._cached(key)) is not None:
            return hit
        inst = self._instrument(conn, instrument_id, as_of)
        if not inst:
            return None
        conn.execute("SELECT set_config('nzq.as_of', %s, true), set_config('nzq.territory', %s, true)",
                     (as_of.isoformat(), territory or ''))
        rows = conn.execute("""
            SELECT provision_id AS id, path::text AS path, provision_kind AS kind, label, heading, marginal_note,
                   ordinal, first_page,
                   replace(CASE WHEN text_language IN ('ur', 'sd') THEN text_ur ELSE text_en END, chr(173), '-') AS text,
                   survives_repeal
              FROM operative_provision WHERE instrument_id = %s ORDER BY ordinal, path
        """, (instrument_id,)).fetchall()
        # structural units (sections whose words are all in sub-sections) carry no version, so they are not in the
        # served rows; their identity comes from the tree, and they are listed when anything under them is served
        tree = {r['path']: r for r in conn.execute("""
            SELECT id, path::text AS path, kind::text AS kind, label, heading, marginal_note, ordinal, first_page
              FROM provision WHERE instrument_id = %s AND is_active
        """, (instrument_id,)).fetchall()}
        served = {r['path']: r for r in rows}
        law = self._law_at(self._law_status(conn, instrument_id), inst, as_of)
        # pass 1: the outermost section-level units that have anything served under them -- and, inside a schedule
        # that numbers Articles (the Limitation Act's First Schedule, D-185), each Article too: they are what a
        # citation names ('Article 181 of the Limitation Act')
        section_paths = set()
        for path in sorted({p for r in rows for p in self._prefixes(r['path'])} & set(tree),
                           key=lambda p: (tree[p]['ordinal'], p)):
            listed_above = [a for a in self._prefixes(path)[:-1] if a in section_paths]
            if tree[path]['kind'] in self.SECTION_KINDS and (not listed_above or (
                    tree[path]['kind'] == 'article' and all(tree[a]['kind'] in self.SCHEDULE_KINDS
                                                            for a in listed_above))):
                section_paths.add(path)
            # ... and each Order of the Civil Procedure Code's First Schedule: 'Order VII' is what a lawyer opens, not a
            # schedule of fifty of them (D-468)
            elif tree[path]['kind'] == 'order' and _ORDER_LABEL.match(tree[path]['label'] or '') and listed_above and all(
                    tree[a]['kind'] in self.SCHEDULE_KINDS for a in listed_above):
                section_paths.add(path)
        # pass 2: each served row's words go to its innermost listed unit, in printed order, until the preview is
        # long enough (without Articles in a schedule, the innermost listed unit is the only one)
        words: dict[str, list[str]] = {}
        for r in rows:
            owner = next((a for a in reversed(self._prefixes(r['path'])) if a in section_paths), None)
            if owner is None or not (r['text'] or '').strip():
                continue
            bucket = words.setdefault(owner, [])
            if sum(len(w) for w in bucket) >= self.PREVIEW_CHARS:
                continue
            lab = r['label'] if r['path'] != owner and r['kind'] in ('subsection', 'clause') else None
            bucket.append((f'({lab}) ' if lab else '') + ' '.join(r['text'].split()))
        sections, by_path = [], {}
        for path in form_recitals([tree[p] for p in section_paths], {p: (served.get(p) or {}).get('text') for p in section_paths}):
            tree[path]['kind'] = 'recital'
        for path in sorted(section_paths, key=lambda p: (tree[p]['kind'] != 'preamble', tree[p]['ordinal'], p)):
            node = tree[path]
            group = next((tree[a] for a in reversed(self._prefixes(path)[:-1])
                          if a in tree and tree[a]['kind'] in self.CONTAINER_KINDS), None)
            # a chapter's title is its heading, or -- where the parser stored the printed title line as the chapter's
            # own words ('INTRODUCTION', 'OF ABETMENT') -- that short served text
            group_title = None
            if group:
                own = ' '.join((served.get(group['path'], {}).get('text') or '').split())
                group_title = group['heading'] or (own if 0 < len(own) <= 120 else None)
            # a preview only: leading print artefacts ('__', a dash after the heading) are trimmed here; the reader
            # serves the full text unchanged
            preview = re.sub(r'^[\s_–—\-:.]+', '', ' '.join(words.get(path, [])))
            # a Division is named by its own label ('SECOND DIVISION — APPEALS'), a Part or Chapter by kind and label;
            # inside a schedule the schedule is named first, since the body has a Part IV too (D-185)
            group_name = None
            if group:
                group_name = (group['label'] if group['kind'] == 'division'
                              else ' '.join(x for x in (group['kind'].title(), group['label'] or '') if x))
                group_name += f" — {group_title}" if group_title else ''
                sched = next((tree[a] for a in reversed(self._prefixes(path)[:-1])
                              if a in tree and tree[a]['kind'] in self.SCHEDULE_KINDS), None)
                if sched and len(path) > len(sched['path']) and group['path'].startswith(sched['path'] + '.'):
                    group_name = f"{sched['label']} · {group_name}"
            heading = node['heading'] or node['marginal_note']
            if node['kind'] == 'order' and not heading:     # its title is stored as its own words ('Plaint')
                own = ' '.join((served.get(path, {}).get('text') or '').split())
                if 0 < len(own) <= 120:
                    heading, preview = own, preview.removeprefix(own).strip()
            item = dict(id=node['id'], kind=node['kind'], label=node['label'],
                        heading=heading, ordinal=node['ordinal'],
                        first_page=node['first_page'],
                        preview=preview[:self.PREVIEW_CHARS] + ('…' if len(preview) > self.PREVIEW_CHARS else ''),
                        group=group_name,
                        citation=render_citation(inst['title'], inst['year'], node['kind'], node['label'],
                                                 inst['kind']),
                        survives_repeal=bool(served.get(path, {}).get('survives_repeal')))
            by_path[path] = item
            sections.append(item)
        value = dict(instrument=inst, law=law, sections=sections)
        self._remember(key, value)
        return value

    @staticmethod
    def _prefixes(path: str) -> list[str]:
        parts = path.split('.')
        return ['.'.join(parts[:i]) for i in range(4, len(parts) + 1)]

    def instruments_by_document(self, document_ids: list[int], *, as_of: date):
        """Released instruments of the given documents readable at `as_of` (for editorial collections)."""
        with self.transaction() as conn:
            return [_stand(r, as_of) for r in conn.execute(f"""
                SELECT {_INSTRUMENT_COLUMNS}, NULL::uuid AS current_instrument_id
                  FROM v_release_instrument i
                  LEFT JOIN v_instrument_historical h ON h.instrument_id = i.id
                 WHERE i.document_id = ANY(%(docs)s) AND {HISTORICAL_GATE}
            """, dict(docs=list(document_ids), as_of=as_of)).fetchall()]

    def constitution_family(self, *, documents: list[int], title_pattern: str, constitution_document: int,
                            as_of: date):
        """Released instruments readable at `as_of` that belong to the Constitution's page (nizam/api/collections.py):
        the pinned documents and every title matching `title_pattern`, each with `amends_units` -- how many recorded
        `amends` edges (legal_edge, 0079/0089) run from it into the Constitution's served text."""
        with self.transaction() as conn:
            rows = conn.execute(f"""
                SELECT {_INSTRUMENT_COLUMNS}, NULL::uuid AS current_instrument_id, i.expression_ordinal
                  FROM v_release_instrument i
                  LEFT JOIN v_instrument_historical h ON h.instrument_id = i.id
                 WHERE {HISTORICAL_GATE}
                   AND (i.document_id = ANY(%(docs)s) OR coalesce(i.display_title, i.short_title) ~* %(pattern)s)
            """, dict(docs=list(documents), pattern=title_pattern, as_of=as_of)).fetchall()
            # ids as values, resolved from the rows above: a subquery over the release view here took 20.8 s, the
            # value arrays ~1 s (the reader's VALUES lesson, docs/MOBILE-LIBRARY-PREVIEW.md)
            targets = [r['id'] for r in rows if r['document_id'] == constitution_document]
            counts = {r['src_instrument']: r['count'] for r in conn.execute("""
                SELECT e.src_instrument, count(*)::int AS count FROM legal_edge e
                 WHERE e.kind = 'amends' AND e.dst_instrument = ANY(%s::uuid[]) AND e.src_instrument = ANY(%s::uuid[])
                 GROUP BY 1
            """, (targets, [r['id'] for r in rows])).fetchall()} if targets else {}
        for r in rows:
            _stand(r, as_of)['amends_units'] = counts.get(r['id'], 0)
        return rows

    def neighbours(self, provision_id: UUID, *, as_of: date, territory: str | None = None):
        """The units before and after `provision_id` in its law's section index (printed order, preamble first) at
        `as_of` in `territory`, with its position; None when the unit's law is not released. A unit that is not
        itself listed (a sub-section, a Part) has no neighbours: the reader offers its sub-units instead."""
        with self.transaction() as conn:
            head = conn.execute("SELECT instrument_id FROM provision WHERE id = %s AND is_active",
                                (provision_id,)).fetchone()
            if not head:
                return None
            index = self._section_index(conn, head['instrument_id'], as_of=as_of, territory=territory)
        return neighbours_in(index['sections'], provision_id) if index else None

    def section_index(self, instrument_id: UUID, *, as_of: date, territory: str | None = None):
        with self.transaction() as conn:
            return self._section_index(conn, instrument_id, as_of=as_of, territory=territory)

    def find_sections(self, instrument_id: UUID, q: str, *, as_of: date, territory: str | None = None):
        """The law's section index cut down to what `q` names (`find_in_sections`), None when the law is not released.
        The words are the served ones at `as_of` (INV-5), kept beside the index for its ten minutes."""
        with self.transaction() as conn:
            index = self._section_index(conn, instrument_id, as_of=as_of, territory=territory)
            if index is None:
                return None
            key = ('words', str(instrument_id), as_of.isoformat(), territory or '')
            conn.execute("SELECT set_config('nzq.as_of', %s, true), set_config('nzq.territory', %s, true)",
                         (as_of.isoformat(), territory or ''))
            if (words := self._cached(key)) is None:
                rows = conn.execute("""
                    SELECT path::text AS path,
                           replace(CASE WHEN text_language IN ('ur', 'sd') THEN text_ur ELSE text_en END, chr(173), '-') AS text
                      FROM operative_provision WHERE instrument_id = %s ORDER BY ordinal, path
                """, (instrument_id,)).fetchall()
                listed = {r['path']: r['id'] for r in conn.execute("SELECT id, path::text AS path FROM provision WHERE "
                          "instrument_id = %s AND id = ANY(%s::uuid[])",
                          (instrument_id, [s['id'] for s in index['sections']])).fetchall()}
                held: dict = {}
                for r in rows:
                    owner = next((a for a in reversed(self._prefixes(r['path'])) if a in listed), None)
                    if owner and r['text']:
                        held.setdefault(listed[owner], []).append(' '.join(r['text'].split()))
                words = {k: ' '.join(v) for k, v in held.items()}
                self._remember(key, words)
            if rule := self._rule_in(conn, instrument_id, index['sections'], q):
                return dict(index, sections=rule)
        return dict(index, sections=find_in_sections(index['sections'], q, words, self.PREVIEW_CHARS))


    @staticmethod
    def _rule_in(conn, instrument_id: UUID, sections: list[dict], q: str) -> list[dict]:
        """[the Rule 'Order VII Rule 11' names, then its Order], from a law that prints Orders; [] otherwise"""
        at = law_names.order_and_rule(q)
        order = at and next((s for s in sections if s['kind'] == 'order' and s['label'] == at[0]), None)
        if not order:
            return []
        row = next((r for r in conn.execute("""
            SELECT provision_id AS id, label, coalesce(heading, marginal_note) AS heading, ordinal, first_page,
                   replace(text_en, chr(173), '-') AS text, survives_repeal
              FROM operative_provision
             WHERE instrument_id = %s AND parent_id = %s AND provision_kind IN ('clause', 'section') ORDER BY ordinal
        """, (instrument_id, order['id'])).fetchall() if _bare(r['label']) == _bare(at[1])), None)
        if not row:
            return [order]
        text = ' '.join((row['text'] or '').split())
        return [dict(order, id=row['id'], kind='rule', label=f"{order['label']}, {row['label']}", heading=row['heading'],
                     ordinal=row['ordinal'], first_page=row['first_page'], survives_repeal=bool(row['survives_repeal']),
                     preview=text[:LibraryRead.PREVIEW_CHARS] + ('…' if len(text) > LibraryRead.PREVIEW_CHARS else ''),
                     citation=f"{order['citation']}, Rule {row['label']}" if order['citation'] else None), order]


_ORDER_LABEL = re.compile(r'^ORDER [IVXL]+(?:-?[A-Z])?$')
_ORDER_ASKED = re.compile(r'(?i)^(?:order|o\.?)\s*([ivxl]{1,7}|\d{1,2})(?:\s*-?\s*([a-z]))?$')
_UNIT_ASKED = re.compile(r'(?i)^(?:(?:sections?|sec|s|ss|articles?|art|rules?|r|regulations?|reg|دفعہ|آرٹیکل)\b\.?\s*)?'
                         r'(\d+(?:\s*-?\s*[a-z]{1,3})?)(?:\s*\([^)]*\))*$')
_TO_WESTERN = str.maketrans('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩', '01234567890123456789')


def _bare(label: str | None) -> str:
    return re.sub(r'[^0-9a-z]', '', (label or '').lower())


def find_in_sections(sections: list[dict], q: str, words: dict, chars: int = 300) -> list[dict]:
    """The sections of one law that `q` names (D-468): a number ('497', 's. 497(5)', '489-F') finds that section, then
    its lettered neighbours (497A); words find sections whose title has every one of them, then those whose text has, the
    preview then starting near the words. Each group in printed order; nothing is ranked by a model."""
    asked = ' '.join(q.translate(_TO_WESTERN).split())
    if not asked:
        return sections
    if m := _ORDER_ASKED.match(asked):
        number = law_names._roman(int(m.group(1))) if m.group(1).isdigit() else m.group(1).upper()
        want = _bare(f"ORDER {number}{m.group(2) or ''}")
        if exact := [s for s in sections if s['kind'] == 'order' and _bare(s['label']) == want]:
            return exact
    if m := _UNIT_ASKED.match(asked):
        want = _bare(m.group(1))
        exact = [s for s in sections if _bare(s['label']) == want]
        near = [s for s in sections if re.fullmatch(re.escape(want) + r'[a-z]+', _bare(s['label']))] if want.isdigit() else []
        if exact or near:
            return exact + near
    terms = [re.compile(r'(?i)(?<!\w)' + re.escape(t)) for t in re.findall(r"[\w']+", asked)]
    if not terms:
        return []
    titled, printed = [], []
    for s in sections:
        title, text = s.get('heading') or '', words.get(s['id']) or ''
        if all(t.search(title) for t in terms):
            titled.append(s)
        elif all(t.search(title) or t.search(text) for t in terms):
            at = min((m.start() for t in terms if (m := t.search(text))), default=0)
            start = 0 if at < 80 else text.rfind(' ', 0, at - 60) + 1
            cut = text[start:start + chars]
            printed.append(dict(s, preview=('…' if start else '') + cut + ('…' if start + chars < len(text) else '')))
    return titled + printed


def neighbours_in(items: list[dict], provision_id) -> dict:
    """`provision_id`'s neighbours in a section index (printed order); no neighbours when it is not listed."""
    at = next((i for i, s in enumerate(items) if str(s['id']) == str(provision_id)), None)
    if at is None:
        return dict(previous=None, next=None, position=None, total=len(items))
    return dict(previous=items[at - 1] if at > 0 else None, next=items[at + 1] if at + 1 < len(items) else None,
                position=at + 1, total=len(items))


# words only an enactment's own preamble uses
_ENACTING = re.compile(r'(?i)\benacted\b|promulgat|powers\s+conferred|\bexpedient\b')


def form_recitals(units: list[dict], words: dict[str, str | None]) -> set[str]:
    """The paths of 'preamble' units that are not the law's preamble but the recital of a form printed in it
    (D-468): a summons in the Code of Criminal Procedure's Schedule V opens 'WHEREAS your attendance is necessary', and the
    segmenter stored it as the preamble. A preamble precedes the enacting text, so one that starts on a later page
    than the law's first section, with no section 1 after it, and that has none of an enactment's own words, is a
    form's. Shown at its printed place under its own name; the stored tree is unchanged."""
    numbered = sorted((u for u in units if u['kind'] in ('section', 'article')), key=lambda u: u['ordinal'])
    if not numbered or numbered[0]['first_page'] is None:
        return set()
    return {u['path'] for u in units
            if u['kind'] == 'preamble' and (words.get(u['path']) or '').strip()
            and u['ordinal'] > numbered[0]['ordinal'] and (u['first_page'] or 0) > numbered[0]['first_page']
            and not any(n['label'] == '1' and n['ordinal'] > u['ordinal'] for n in numbered)
            and not _ENACTING.search(words[u['path']])}


_CITE_KIND = {'section': 's.', 'article': 'Art.', 'rule': 'r.', 'regulation': 'reg.', 'schedule': 'Schedule'}


def render_citation(title: str | None, year: int | None, kind: str, label: str | None,
                    instrument_kind: str | None = None) -> str | None:
    """A citation rendered from database fields only (INV-1): '<law title>[, <year>], s. <label>'. The year is added
    only when the stored title does not already print it. Returns None without a title or label -- never guessed.
    A constitution numbers Articles: the segmenter stores its numbered units as `section`, and the instrument's
    stored kind (`constitution`) decides the word (DECISION-LOG D-070)."""
    if not title or not (label or kind in ('preamble', 'notification', 'recital')):
        return None
    name = title.strip().rstrip('.')
    if year and str(year) not in name:
        name = f'{name}, {year}'
    if kind == 'preamble':
        return f"{name}, Preamble"
    if kind == 'order':                     # 'ORDER VII' as printed
        return f"{name}, Order {re.sub(r'(?i)^order ', '', label)}"
    if kind == 'recital':                   # D-468: a printed form's opening words, never cited as the preamble
        return f"{name}, words of a printed form"
    if kind == 'notification':              # D-115: the notification is the unit; its heading names it
        return f"{name}, Notification"
    if kind == 'section' and instrument_kind == 'constitution':
        kind = 'article'
    return f"{name}, {_CITE_KIND.get(kind, kind)} {label}"
