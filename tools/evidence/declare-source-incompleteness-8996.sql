-- West Pakistan Abolition of Cesses (Habubs) Ordinance, 1962 (W.P. Ord. XLII).
-- Gazette (Extraordinary), 7 June 1962. Official refetch 256.
\set ON_ERROR_STOP on
BEGIN;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM acquisition_attempt
        WHERE id = 256 AND source_observation_id = 10794 AND outcome = 'unchanged_copy'
    ) OR EXISTS (
        SELECT 1 FROM acquisition_attempt
        WHERE source_observation_id = 10794 AND outcome = 'recovered'
    ) THEN
        RAISE EXCEPTION 'Verify the refetched Gazette copy for observation 10794 first';
    END IF;
END $$;

INSERT INTO source_incompleteness (
    source_observation_id, document_id, resolution, complete_document_id,
    body_stops_at, promised_top, observed, attempts_considered,
    first_attempt_at, last_attempt_at, observed_error, evidence, asserted_by
)
SELECT 10794, 8996, 'no_complete_copy_acquired', NULL,
       'Gazette folio 2335 ends mid-sentence in section 2(a), after the words under any law.',
       'Continuation of section 2(a) and any following provisions in the same Gazette issue.',
       'Both pages read. The second scan is folio 2334 from the preceding instrument and contains a Lahore land schedule. It does not continue the ordinance.',
       1, attempted_at, attempted_at,
       'Official refetch returned the identical 3,033,888-byte PDF with the preceding folio in place of the continuation.',
       jsonb_build_object(
           'reviewer_type', 'assistant',
           'attempt_ids', jsonb_build_array(id),
           'source_sha256', 'b1ddcfc0b9f828cd2d722949488431620d1b4a58c86824574db72cedf1e0ee57',
           'render_artifact', jsonb_build_array(
               '.artifacts/ocr-garble-2026-12-02/renders/doc8996-p1.png',
               '.artifacts/ocr-garble-2026-12-02/renders/doc8996-p2.png'),
           'render_sha256', jsonb_build_array(
               'f07e7c07d951eb8ca001e095dcc32c890a987a1ca4cf75b15e220f93ee57eae2',
               '3a79928b0089ba9b4f9de2bde79f7c4c5a8078eddb5dcd2914098ff80d60f29a'),
           'missing', jsonb_build_array(jsonb_build_object(
               'what', 'continuation after Gazette folio 2335',
               'affected_sections', '2(a) and any following provisions')),
           'recovery_path', 'Obtain the continuation from the 7 June 1962 extraordinary issue of the Gazette of West Pakistan.'),
       'codex.source-incompleteness-review/1'
  FROM acquisition_attempt
 WHERE id = 256
   AND NOT EXISTS (SELECT 1 FROM v_source_incompleteness_latest WHERE source_observation_id = 10794);

COMMIT;

SELECT id, document_id, resolution, attempts_considered
  FROM v_source_incompleteness_latest WHERE source_observation_id = 10794;
