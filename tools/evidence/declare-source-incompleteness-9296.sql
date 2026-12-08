-- Sales Tax Act, 1951, Act III of 1951. Gazette (Extraordinary), 21 April 1951.
-- Source page 18, Gazette folio 242, with a clipped right edge. Official refetch 255.
\set ON_ERROR_STOP on
BEGIN;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM acquisition_attempt
        WHERE id = 255 AND source_observation_id = 13195 AND outcome = 'unchanged_copy'
    ) OR EXISTS (
        SELECT 1 FROM acquisition_attempt
        WHERE source_observation_id = 13195 AND outcome = 'recovered'
    ) THEN
        RAISE EXCEPTION 'Verify the refetched Gazette copy for observation 13195 first';
    END IF;
END $$;

INSERT INTO source_incompleteness (
    source_observation_id, document_id, resolution, complete_document_id,
    body_stops_at, promised_top, observed, attempts_considered,
    first_attempt_at, last_attempt_at, observed_error, evidence, asserted_by
)
SELECT 13195, 9296, 'no_complete_copy_acquired', NULL,
       'Page 18 loses the right edge of the opening of section 38(3) and of clauses (a) through (j). Page 19 opens with section 38(4).',
       'The full right-hand ends of the lines of section 38(3) and its ten lettered clauses on Gazette page 242.',
       'All 20 pages read. Page 18 has identical MediaBox and CropBox and the embedded scan fills that rectangle. The text ends abruptly before the page boundary. The scan reading marks words clipped at that edge.',
       1, attempted_at, attempted_at,
       'Official refetch returned the identical 32,910,525-byte PDF with the clipped source image.',
       jsonb_build_object(
           'reviewer_type', 'assistant',
           'attempt_ids', jsonb_build_array(id),
           'source_sha256', '02a4c8a42e560e9f490e78905a3e410f2af5182ceeb8b119e23e984ae2d2fdd2',
           'render_artifact', jsonb_build_array('.artifacts/ocr-garble-2026-12-02/renders/doc9296-p18.png'),
           'render_sha256', jsonb_build_array('72aaa534ca7b245e515630d37a49eb77de0289d78eaeb7448f69e1fdac80bfdc'),
           'missing', jsonb_build_array(jsonb_build_object('what', 'clipped line endings', 'affected_sections', '38(3)(a) to (j) and opening words')),
           'recovery_path', 'Obtain an uncropped image of Gazette page 242 from the April 21, 1951 extraordinary issue.'),
       'codex.source-incompleteness-review/1'
  FROM acquisition_attempt
 WHERE id = 255
   AND NOT EXISTS (SELECT 1 FROM v_source_incompleteness_latest WHERE source_observation_id = 13195);

COMMIT;

SELECT id, document_id, resolution, attempts_considered
  FROM v_source_incompleteness_latest WHERE source_observation_id = 13195;
