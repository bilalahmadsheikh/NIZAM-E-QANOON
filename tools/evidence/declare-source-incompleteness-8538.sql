-- West Pakistan General Clauses Act, 1956, West Pakistan Act VI of 1956.
-- June 30, 1956 Gazette (Extraordinary), physical pages 8 and 9.
-- D-242 and the 2 Dec corpus repair handoff. Official refetch attempt 254.
\set ON_ERROR_STOP on
BEGIN;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM acquisition_attempt
        WHERE id = 254 AND source_observation_id = 13167 AND outcome = 'unchanged_copy'
    ) OR EXISTS (
        SELECT 1 FROM acquisition_attempt
        WHERE source_observation_id = 13167 AND outcome = 'recovered'
    ) THEN
        RAISE EXCEPTION 'Verify the refetched Gazette copy for observation 13167 first';
    END IF;
END $$;

INSERT INTO source_incompleteness (
    source_observation_id, document_id, resolution, complete_document_id,
    body_stops_at, promised_top, observed, attempts_considered,
    first_attempt_at, last_attempt_at, observed_error, evidence, asserted_by
)
SELECT 13167, 8538, 'no_complete_copy_acquired', NULL,
       'Gazette page 560 ends at section 2(70). Page 562 opens with the end of section 5 and continues with section 6.',
       'Gazette page 561, containing sections 3 and 4 and the opening of section 5.',
       'Physical page 8 is Gazette page 560. The next physical page is Gazette page 562. The unmatched tail of section 5 was set aside in the scan reading so it would not run into section 2(70). The separately published KP Code text is a later adaptation.',
       1, attempted_at, attempted_at,
       'Official refetch returned the identical 21,881,301-byte PDF with the same missing page.',
       jsonb_build_object(
           'reviewer_type', 'assistant',
           'attempt_ids', jsonb_build_array(id),
           'source_sha256', '8d3c20cf2bb545ea575df11e0bccd85e76c1bd4bd5d82fdd3df45a502292ef65',
           'render_artifact', jsonb_build_array(
               '.artifacts/ocr-garble-2026-12-02/renders/doc8538-p8.png',
               '.artifacts/ocr-garble-2026-12-02/renders/doc8538-p9.png'),
           'render_sha256', jsonb_build_array(
               'ee88d4c392a6993d4aefbaf403e8485908bbff24a75e7c58c5121d2e0ab543bb',
               '56ecfdb79c81092f2ee8a00379d729c045f98c1d08875faa212c4d2f439dd5c1'),
           'missing', jsonb_build_array(jsonb_build_object('what', 'Gazette page 561', 'affected_sections', '3, 4, opening of 5')),
           'recovery_path', 'Obtain Gazette page 561 from the June 30, 1956 extraordinary issue.'),
       'codex.source-incompleteness-review/1'
  FROM acquisition_attempt
 WHERE id = 254
   AND NOT EXISTS (SELECT 1 FROM v_source_incompleteness_latest WHERE source_observation_id = 13167);

COMMIT;

SELECT id, document_id, resolution, attempts_considered
  FROM v_source_incompleteness_latest WHERE source_observation_id = 13167;
