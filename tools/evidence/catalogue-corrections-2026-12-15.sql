-- Catalogue corrections for one released law, read from its own printed page (migration 0101; D-375).
--
--   8636   The Qanun-e-Shahadat, 1984, as made (Gazette of Pakistan Extra., 28 Oct 1984, drs.molaw scan), catalogued
--          kind act with no number. Page 1, read from a 150 dpi render: "ORDER No. 10 OF 1984 / THE QANUN-E-SHAHADAT,
--          1984", "The following Order, made by the President on ... 26th October, 1984", and the short-title clause
--          "This Order may be called the Qanun-e-Shahadat, 1984". The OCR text reads the heading "Orper No. 10 oF
--          1984". The number is recorded as X, the numeral the consolidated text of the same Order prints ("PRESIDENT'S
--          ORDER No. X OF 1984", doc 4166) and the catalogue records; the Gazette prints it in Arabic figures.
--          With kind and number corrected, tools/record_consolidated_twins.py pairs it with 4166, and the garbled
--          as-made text ("threac", "tareat", "io", "shali", golden dev S6-C14) is no longer served (D-240's route).
-- Append-only; a later reading supersedes by a newer row. tools/apply_instrument_metadata.py --apply writes them.

BEGIN;

WITH d(doc, field, value, block, quote, basis, printed) AS (VALUES
  (8636, 'kind', 'order', 2335414,
   '1. Short title, extent and commencement—(1) This Order may be called the Qanun-e-Shahadat, 1984.',
   'printed_short_title_clause', NULL),
  (8636, 'number', 'X', 2335409, 'Orper No. 10 oF 1984', 'printed_act_heading', '10')
)
INSERT INTO instrument_metadata_assertion
       (source_observation_id, expression_ordinal, field, value, assertion, basis, source_block_id, source_page,
        quote, method, evidence, recorded_by)
SELECT i.source_observation_id, i.expression_ordinal, d.field, d.value, 'asserted', d.basis, d.block, b.page_no,
       d.quote, 'nizam.catalogue_correction_page_read/1',
       jsonb_build_object('reviewer_type', 'claude', 'page_read', true,
                          'reviewed_file', 'tools/evidence/catalogue-corrections-2026-12-15.sql',
                          'render', '.artifacts/ocr-garble-2026-12-02/renders/doc8636-p1-mid.png',
                          'printed_numeral', d.printed,
                          'corrected_from', CASE d.field WHEN 'kind' THEN i.kind::text ELSE i.number END,
                          'decision', 'DECISION-LOG D-375'),
       'claude'
  FROM d
  JOIN v_release_instrument i ON i.document_id = d.doc
  JOIN v_release_text_block b ON b.id = d.block AND b.document_id = d.doc;

COMMIT;
