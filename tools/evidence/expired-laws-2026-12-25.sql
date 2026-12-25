-- D-420 (25 Dec 2026): three temporary laws that later laws the corpus holds record as expired, served as current
-- until now under the owner's presumption of force (which covers only laws whose force cannot be verified).
-- Basis 'later_law_records_expiry' (migration 0159). Each row quotes the recording law's own words, read through
-- operative_provision on 25 Dec 2026, and gives the earliest date the evidence proves the law had stopped.
-- Idempotent: a row is inserted only when no standing row links the same pair. Then: tools/refresh_serving.py.
BEGIN;

WITH r(superseded_doc, superseding_doc, matched_key, not_current_from, from_basis, quotes) AS (VALUES
  (7381, 7466, 'west pakistan urban rent restriction act 1957', '1958-01-25',
   'printed date of expiry: Sind Repealing and Amending Act, 1975 (document 2387), schedule entry for the Sind Urban Rent Restriction Ordinance, 1959',
   jsonb_build_array(
     jsonb_build_object('document_id', 2234, 'unit', 'sub-section (1) of the revival section, label 1', 'quote', 'as a result of the expiry of the West Pakistan Urban Rent Restriction Act, 1957 (hereinafter called the said Act)'),
     jsonb_build_object('document_id', 2234, 'unit', 'sub-section (2) of the savings section, label 2', 'quote', 'Notwithstanding the repeal of the enactments mentioned in sub-section (1) and the expiry of West Pakistan Urban Rent Restriction Act, 1957'),
     jsonb_build_object('document_id', 2387, 'unit', 'Schedule row 1958 (the 1959 VI entry)', 'quote', 'In sub-section (4) of section 1, for “date of expiry of the West Pakistan Urban Rent Restriction Act, 1957” substitute “25th day of January, 1958”.'))),
  (8378, 3908, 'west pakistan requisitioned land continuance of powers act 1957', '1958-04-24',
   'the date of the recording Act (Punjab Requisitioned Land (Continuance) Act, 1958, enacted and commenced 24 April 1958): an upper bound, the law had expired by then',
   jsonb_build_array(
     jsonb_build_object('document_id', 3908, 'unit', '2', 'quote', 'Notwithstanding the expiry of the West Pakistan Requisitioned Land (Continuance of Powers) Act, 1957'),
     jsonb_build_object('document_id', 1842, 'unit', '2', 'quote', 'Notwithstanding the expiry of the West Pakistan Requisitioned Land (Continuance of Powers) Act, 1957, everything done, action taken, obligation, liability or penalty incurred'))),
  (9055, 3908, 'requisitioned land continuance of powers ordinance 1955', '1958-04-24',
   'the date of the recording Act (Punjab Requisitioned Land (Continuance) Act, 1958, enacted and commenced 24 April 1958): an upper bound, the law had expired by then',
   jsonb_build_array(
     jsonb_build_object('document_id', 3908, 'unit', '3', 'quote', 'the expiration of the Requisitioned Land (Continuance of Powers) Ordinance, 1955'),
     jsonb_build_object('document_id', 1842, 'unit', '3', 'quote', 'the expiration of the Requisitioned Land (Continuance of Powers) Ordinance, 1955 (XI of 1955), and the expiry of the West Pakistan Requisitioned Land (Continuance of Powers) Act'),
     jsonb_build_object('document_id', 9055, 'unit', 'Preamble', 'quote', 'that Act expires on the 31st March 1955'))))
INSERT INTO instrument_supersession (superseded_observation_id, superseded_expression_ordinal, superseding_observation_id,
       superseding_expression_ordinal, superseded_title, superseded_year, superseding_title, superseding_year, matched_key,
       basis, assertion, method, evidence, recorded_by)
SELECT a.source_observation_id, a.expression_ordinal, b.source_observation_id, b.expression_ordinal,
       coalesce(a.display_title, a.short_title), a.year, coalesce(b.display_title, b.short_title), b.year, r.matched_key,
       'later_law_records_expiry', 'superseded', 'nizam.expiry_recorded_by_later_law/1',
       jsonb_build_object('quotes', r.quotes, 'not_current_from', r.not_current_from, 'not_current_from_basis', r.from_basis,
                          'superseded_document_id', r.superseded_doc, 'superseding_document_id', r.superseding_doc,
                          'reviewer_type', 'assistant',
                          'owner_decision', 'owner presumption of force (16 Nov 2026) covers only laws whose force cannot be verified (D-039); D-420',
                          'decision', 'D-420'),
       'claude.expired-laws/1'
  FROM r
  JOIN instrument a ON a.document_id = r.superseded_doc AND a.is_active AND a.duplicate_of IS NULL
  JOIN instrument b ON b.document_id = r.superseding_doc AND b.is_active AND b.duplicate_of IS NULL
 WHERE NOT EXISTS (SELECT 1 FROM v_instrument_supersession_current s
                    WHERE s.superseded_instrument_id = a.id AND s.superseding_instrument_id = b.id);

COMMIT;
