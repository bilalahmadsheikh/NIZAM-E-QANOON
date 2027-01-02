-- D-459: 62 released laws whose units were opened or labelled by something that is not a unit's number: a footnote, a number
-- inside a sentence, a decimal rate, or a lettered insertion read as the unit before it. Found 2 Jan 2027 testing the product
-- as a reader and as a lawyer (D-455). Held while re-segmented under the page readings in
-- tools/evidence/false-sections-2027-01-02/ and the two segmenter rules of D-459, and re-verified.
BEGIN;
INSERT INTO extraction_verification (document_id, verifier, reference_extractor, outcome, problems, hints, detail)
SELECT d, 'nizam.verify_text_quality/2', 'assistant-page-review-hold', 'review', jsonb_build_array(p), '[]'::jsonb,
       jsonb_build_object('reason', 'units opened or labelled by a number that is not theirs; taken out of the release '
                                    'while repaired and re-verified',
                          'reverify', 'verify_text_quality and the full verifier chain are re-run after the repair')
  FROM (VALUES (719, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (761, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (978, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (1149, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (1216, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (1242, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (1497, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (1610, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (2319, 'a lettered insertion (such as 116A) was labelled as another unit (6A)'),
               (3066, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (3082, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (3255, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (3335, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (3620, 'a footnote below the page rule opened a false section'),
               (3697, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (3879, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (4052, 'a number inside a sentence opened a false section'),
               (4114, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (4120, 'a lettered insertion (such as 116A) was labelled as another unit (6A)'),
               (4215, 'a number inside a sentence opened a false section'),
               (4229, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (4248, 'a lettered insertion (such as 116A) was labelled as another unit (6A)'),
               (4290, 'a footnote below the page rule opened a false section'),
               (4337, 'a number inside a sentence opened a false section'),
               (4339, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (4351, 'a footnote below the page rule opened a false section; a number inside a sentence opened a false section'),
               (4379, 'a number inside a sentence opened a false section'),
               (4386, 'a lettered insertion (such as 116A) was labelled as another unit (6A); a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (4419, 'a footnote below the page rule opened a false section'),
               (4420, 'a lettered insertion (such as 116A) was labelled as another unit (6A)'),
               (4454, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (4463, 'a footnote below the page rule opened a false section'),
               (4486, 'a number inside a sentence opened a false section'),
               (4489, 'a lettered insertion (such as 116A) was labelled as another unit (6A); a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (4501, 'a footnote below the page rule opened a false section; a number inside a sentence opened a false section'),
               (5041, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (5062, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (5261, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (5275, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (5360, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (5386, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (5413, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (5415, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (5431, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (5463, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (5476, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (5495, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (5497, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (5509, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (5860, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (5861, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (6188, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (6345, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (7505, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (7523, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (8044, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (8543, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (8588, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (9325, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (9466, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (10311, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)'),
               (11588, 'a decimal rate was cut at its point (2.5% read as item 2, 5%)')) AS h(d, p)
 WHERE EXISTS (SELECT 1 FROM v_release_instrument r WHERE r.document_id = h.d)
   AND NOT EXISTS (SELECT 1 FROM extraction_verification e
                    WHERE e.document_id = h.d AND e.reference_extractor = 'assistant-page-review-hold'
                      AND e.verified_at > (SELECT max(v.verified_at) FROM extraction_verification v
                                            WHERE v.document_id = h.d
                                              AND v.reference_extractor <> 'assistant-page-review-hold'));
COMMIT;
