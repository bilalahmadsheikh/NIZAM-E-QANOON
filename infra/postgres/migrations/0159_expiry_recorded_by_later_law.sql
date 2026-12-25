-- 0159  A law that a later law records as expired is not current (DECISION-LOG D-420; D-039 currency; 0067, 0089).
--
-- The owner's presumption (16 Nov 2026) serves a law as in force only where its force cannot be verified. Three
-- temporary laws were served as current under it although later laws the corpus holds record that they expired:
-- the West Pakistan Urban Rent Restriction Act, 1957 ("as a result of the expiry of the West Pakistan Urban Rent
-- Restriction Act, 1957", W.P. Ordinance VI of 1959; the Sind Repealing and Amending Act, 1975 prints its date of
-- expiry as the 25th day of January, 1958), and the two requisitioned-land laws of 1955 and 1957 whose "expiration"
-- and "expiry" the West Pakistan Requisitioned Land (Continuance) Act, 1958 records (D-418 F5: the expired rent Act
-- was answering a Punjab tenant's question).
--
-- instrument_supersession gains basis 'later_law_records_expiry': the LATER law's own words record that the earlier
-- one expired. Its evidence must quote those words and give 'not_current_from', the earliest date the evidence
-- proves the law had stopped: a printed date of expiry where a law prints one, else the recording law's own date (an
-- upper bound, never a guess earlier than the evidence). v_instrument_currency reads it as not_current, reason
-- 'expired_recorded_by_later_law', from that date. Rows: tools/evidence/expired-laws-2026-12-25.sql. Refresh
-- mv_instrument_serving afterwards (tools/refresh_serving.py; audit A16).

BEGIN;

ALTER TABLE instrument_supersession DROP CONSTRAINT IF EXISTS instrument_supersession_basis_check;
ALTER TABLE instrument_supersession ADD CONSTRAINT instrument_supersession_basis_check
    CHECK (basis IN ('act_text_names_ordinance', 'same_title_successor_act', 'supersession_clause',
                     'later_law_records_expiry'));
ALTER TABLE instrument_supersession ADD CONSTRAINT instrument_supersession_expiry_evidence
    CHECK (basis <> 'later_law_records_expiry'
           OR (jsonb_typeof(evidence -> 'quotes') = 'array' AND jsonb_array_length(evidence -> 'quotes') > 0
               AND coalesce(evidence ->> 'not_current_from', '') ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
               AND btrim(coalesce(evidence ->> 'not_current_from_basis', '')) <> ''));

-- the definition 0095 made, read back from the database, with the expiry basis added (same columns, so the
-- serving snapshot and operative_provision above it stand)
CREATE OR REPLACE VIEW v_instrument_currency AS
SELECT i.id AS instrument_id,
    c.currency,
    c.reason,
    c.not_current_from,
    r.reach AS territory_reach,
        CASE
            WHEN i.jurisdiction::text <> 'fed'::text THEN 'own_territory'::text
            WHEN ext.value IS NOT NULL THEN 'printed_extent_clause'::text
            WHEN r.reach = ARRAY['punjab'::text, 'sindh'::text, 'kp'::text, 'balochistan'::text, 'ict'::text] THEN 'jurisdiction_default'::text
            ELSE 'title_named_territory'::text
        END AS extent_basis,
    tx.exits AS territory_exits
   FROM v_release_instrument i
     LEFT JOIN v_instrument_metadata_current ext ON ext.instrument_id = i.id AND ext.field = 'territorial_extent'::text
     CROSS JOIN LATERAL ( SELECT
                CASE
                    WHEN i.jurisdiction::text = 'fed'::text AND ext.value IS NOT NULL THEN string_to_array(ext.value, ','::text)
                    ELSE territory_reach3(i.jurisdiction::text, COALESCE(i.display_title, i.short_title), i.source_url)
                END AS reach) r
     LEFT JOIN LATERAL ( SELECT jsonb_object_agg(e.territory, e.from_date) AS exits,
            array_agg(e.territory) AS gone,
            max(e.from_date) AS last_exit
           FROM ( SELECT tr.territory,
                    min(tr.effective_from) AS from_date
                   FROM v_territorial_repeal_current tr
                  WHERE tr.repealed_instrument_id = i.id
                  GROUP BY tr.territory) e) tx ON true
     LEFT JOIN v_instrument_metadata_current st ON st.instrument_id = i.id AND st.field = 'status'::text
     LEFT JOIN instrument rep ON rep.id = i.repealed_by_id
     LEFT JOIN LATERAL ( SELECT s.superseding_instrument_id,
            s.basis,
            (s.evidence ->> 'not_current_from'::text)::date AS stopped_by
           FROM v_instrument_supersession_current s
          WHERE s.superseded_instrument_id = i.id
          ORDER BY s.recorded_at, s.id
         LIMIT 1) sup ON true
     LEFT JOIN instrument succ ON succ.id = sup.superseding_instrument_id
     LEFT JOIN source_observation o ON o.id = i.source_observation_id
     CROSS JOIN LATERAL ( SELECT cardinality(r.reach) > 0 AND tx.gone IS NOT NULL AND r.reach <@ tx.gone AS gone_everywhere) g
     CROSS JOIN LATERAL ( SELECT
                CASE
                    WHEN i.status = 'repealed'::lifecycle_state THEN 'not_current'::text
                    WHEN i.status = 'lapsed'::lifecycle_state THEN 'not_current'::text
                    WHEN i.repealed_by_id IS NOT NULL THEN 'not_current'::text
                    WHEN sup.superseding_instrument_id IS NOT NULL THEN 'not_current'::text
                    WHEN st.basis = 'portal_repeal_note'::text THEN 'not_current'::text
                    WHEN g.gone_everywhere THEN 'not_current'::text
                    WHEN cardinality(r.reach) = 0 THEN 'historical'::text
                    WHEN st.basis = 'pre_independence_not_from_a_consolidated_code'::text THEN 'historical'::text
                    WHEN st.basis ~ '^subordinate_[a-z]+_enabling_law_historical$'::text THEN 'historical'::text
                    WHEN i.status = 'in_force'::lifecycle_state THEN 'current'::text
                    ELSE 'current_unverified'::text
                END AS currency,
                CASE
                    WHEN i.status = 'repealed'::lifecycle_state THEN 'repealed'::text
                    WHEN i.status = 'lapsed'::lifecycle_state THEN 'ordinance_lapsed'::text
                    WHEN i.repealed_by_id IS NOT NULL THEN 'repealed_date_not_established'::text
                    WHEN sup.basis = 'later_law_records_expiry'::text THEN 'expired_recorded_by_later_law'::text
                    WHEN sup.basis = 'supersession_clause'::text THEN 'superseded_by_later_instrument'::text
                    WHEN sup.superseding_instrument_id IS NOT NULL THEN 'replaced_by_later_act'::text
                    WHEN st.basis = 'portal_repeal_note'::text THEN 'official_portal_marks_repealed'::text
                    WHEN g.gone_everywhere THEN 'repealed_in_each_territory'::text
                    WHEN cardinality(r.reach) = 0 THEN 'law_of_a_place_outside_pakistan'::text
                    WHEN st.basis = 'pre_independence_not_from_a_consolidated_code'::text THEN 'pre_1947_text_not_in_official_consolidation'::text
                    WHEN i.status = 'in_force'::lifecycle_state THEN st.basis
                    ELSE COALESCE(st.basis, 'not_assessed'::text)
                END AS reason,
                CASE
                    WHEN i.status = 'repealed'::lifecycle_state THEN i.repealed_on
                    WHEN i.status = 'lapsed'::lifecycle_state THEN ordinance_latest_lapse(i.jurisdiction::text, i.enacted_on, i.year::integer)
                    WHEN i.repealed_by_id IS NOT NULL THEN COALESCE(rep.commenced_on, rep.enacted_on, make_date(rep.year::integer, 1, 1))
                    WHEN sup.basis = 'later_law_records_expiry'::text THEN sup.stopped_by
                    WHEN sup.superseding_instrument_id IS NOT NULL THEN COALESCE(succ.enacted_on, make_date(succ.year::integer, 1, 1))
                    WHEN st.basis = 'portal_repeal_note'::text THEN COALESCE(o.fetched_at::date, CURRENT_DATE)
                    WHEN g.gone_everywhere THEN tx.last_exit
                    WHEN cardinality(r.reach) = 0 THEN '1947-08-15'::date
                    WHEN st.basis = 'pre_independence_not_from_a_consolidated_code'::text THEN '1947-08-15'::date
                    WHEN st.basis ~ '^subordinate_[a-z]+_enabling_law_historical$'::text THEN '1947-08-15'::date
                    ELSE NULL::date
                END AS not_current_from) c;

COMMENT ON VIEW v_instrument_currency IS
  'Per released instrument: currency (current | current_unverified | not_current | historical), reason, the earliest '
  'date the evidence proves it stopped, its territorial reach (printed extent clause, else title reading) and the '
  'date it left each territory a territorial repeal removed it from. Migrations 0088-0095, 0159 (expiry recorded by '
  'a later law).';

COMMIT;
