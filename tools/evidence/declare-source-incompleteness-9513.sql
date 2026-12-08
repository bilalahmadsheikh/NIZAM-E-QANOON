-- Original West Pakistan Standing Orders Ordinance, VI of 1968.
-- The official as-made link serves the Labour Laws (Amendment) Ordinance, XXVI of 1975.
\set ON_ERROR_STOP on
BEGIN;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM acquisition_attempt
        WHERE id = 257 AND source_observation_id = 13292 AND outcome = 'unchanged_copy'
    ) OR EXISTS (
        SELECT 1 FROM acquisition_attempt
        WHERE source_observation_id = 13292 AND outcome = 'recovered'
    ) THEN
        RAISE EXCEPTION 'Verify the refetched Gazette attachment for observation 13292 first';
    END IF;
END $$;

INSERT INTO source_incompleteness (
    source_observation_id, document_id, resolution, complete_document_id,
    body_stops_at, promised_top, observed, attempts_considered,
    first_attempt_at, last_attempt_at, observed_error, evidence, asserted_by
)
SELECT 13292, 9513, 'no_complete_copy_acquired', NULL,
       'No as-made text of the 1968 Standing Orders Ordinance appears in the seven supplied scans.',
       'West Pakistan Ordinance VI of 1968 as printed in the Gazette of West Pakistan (Extraordinary), 22 May 1968, folios 1922-A to 1922-L.',
       'All seven folios checked. Folios 637 to 643 of the Gazette of Pakistan (Extraordinary), 23 December 1975, contain Ordinance XXVI of 1975. Schedule row 5 amends the 1968 Ordinance. Folio 643 then opens the separate Ordinance XXVII of 1975.',
       1, attempted_at, attempted_at,
       'Official refetch returned the same 2,023,667-byte PDF containing the 1975 amending instrument.',
       jsonb_build_object(
           'reviewer_type', 'assistant',
           'attempt_ids', jsonb_build_array(id),
           'source_sha256', '79a3256ae07cec4ccb9d3668c1299886023c54ece115610fae7814909ad92ce9',
           'render_artifact', jsonb_build_array(
               '.artifacts/ocr-garble-2026-12-02/renders/doc9513-p1.png',
               '.artifacts/ocr-garble-2026-12-02/renders/doc9513-p3.png',
               '.artifacts/ocr-garble-2026-12-02/renders/doc9513-p7.png'),
           'render_sha256', jsonb_build_array(
               'bba1df2965c33f0bef97308be8ac6ca3189ac21537cc64bf375a0ab3d6195285',
               '18e9269b8c831c9d681a95100a3ca51958cc6914520fa02c86aabc3bd1277f34',
               '1bac537b6e356b0a5ede5f609b28fdd7c5fc7bca92ebb79dbb6f39cad96ac9fe'),
           'missing', jsonb_build_array(jsonb_build_object(
               'what', 'as-made Gazette scan', 'folios', '1922-A to 1922-L')),
           'consolidation_already_released', 2950,
           'consolidation_reference', 'https://pakistancode.gov.pk/pdffiles/administrator5b5a573f3bc475ac52eaf06c3dba6c45.pdf',
           'recovery_path', 'The KP Directorate of Archives catalogue lists May 1968 Extraordinary volumes as serials 906 and 907. Check the original folios before replacing the attachment.',
           'archive_catalogue', 'https://www.kpdal.gov.pk/AOPAC/index.php?p=pub&per=25&pg=429'),
       'codex.source-incompleteness-review/1'
  FROM acquisition_attempt
 WHERE id = 257
   AND NOT EXISTS (SELECT 1 FROM v_source_incompleteness_latest WHERE source_observation_id = 13292);

COMMIT;

SELECT id, document_id, resolution, attempts_considered
  FROM v_source_incompleteness_latest WHERE source_observation_id = 13292;
