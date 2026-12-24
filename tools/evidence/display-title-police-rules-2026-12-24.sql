-- Doc 4498: the Punjab Code portal files the Police Rules, 1934 as "punjab-police-promotion-rules-1934", and the
-- catalogue copied it as 'PUNJAB POLICE PROMOTION RULES 1934'. The text is the whole of the rules: Chapter I
-- "Organization" (1-1 "Constitution": "For the purposes of section 3 of the Police Act (V of 1861) the Punjab is
-- divided into ...") through Chapter 26 "Arrest, Escape and Custody" (26-1 "General powers of arrest") and on, 6,542
-- units. It is not a set of promotion rules. Found by the live test of 24 Dec 2026 (D-418 F1): an answer named
-- "the Punjab Police Promotion Rules" as the source of the arrest rule.
--
-- The name as printed by an official copy: the Pakistan Railways Police's PDF of the same rules
-- (https://pakrailwayspolice.gov.pk/SiteImage/Misc/files/Punjab-Police-Rules-III.pdf, read 24 Dec 2026), page 1:
-- "PUNJAB POLICE RULES / VOLUME 3 / CHAPTER 21"; page 194: "CHAPTER 26 / Arrest, Escape and Custody. / 26.1. General
-- power of arrest. - Section 54, Code of Criminal Procedure, authorizes ...". The year stays the catalogue's 1934 (no
-- year is printed on these pages); instrument.year is not changed here.
--
-- This supersedes the tool assertion of 11 Nov (basis verified_in_printed_text, reviewer_type tool), which said the
-- catalogue name was found verbatim in the printed text. It is not: on 24 Dec the served text (as of 2026-12-24) has
-- 0 units containing "Promotion Rules" and 56 containing "Police Rules", e.g. 22-75 "All copies of Police Rules must
-- be kept up-to-date" and 18-50 "except as authorized in this chapter or elsewhere in the Police Rules". The newest
-- assertion stands (v_instrument_metadata_current); the old row is kept. Append-only (D-419).

BEGIN;

WITH d(doc, name, quote) AS (VALUES
  (4498, 'Punjab Police Rules, 1934',
         'PUNJAB POLICE RULES / VOLUME 3 / CHAPTER 21 (official copy, Pakistan Railways Police); this file''s own '
         'text: 22-75 "All copies of Police Rules must be kept up-to-date"; 18-50 "except as authorized in this '
         'chapter or elsewhere in the Police Rules"; "Promotion Rules" occurs in no unit')
)
INSERT INTO instrument_metadata_assertion
       (source_observation_id, expression_ordinal, field, value, assertion, basis, method, evidence, recorded_by)
SELECT i.source_observation_id, i.expression_ordinal, 'display_title', d.name, 'asserted', 'reviewed_corrected_name',
       'nizam.display_title_from_printed_text/1',
       jsonb_build_object('reviewer_type', 'claude', 'page_read', true, 'review_evidence', d.quote,
                          'corrected_from', i.short_title,
                          'identity_defect', 'the portal file name calls the Police Rules "Promotion Rules"',
                          'supersedes', 'tool assertion verified_in_printed_text of 11 Nov 2026: the name is not in the text',
                          'phrase_counts', jsonb_build_object('Promotion Rules', 0, 'Police Rules', 56),
                          'official_copy', 'https://pakrailwayspolice.gov.pk/SiteImage/Misc/files/Punjab-Police-Rules-III.pdf',
                          'reviewed_file', 'tools/evidence/display-title-police-rules-2026-12-24.sql',
                          'decision', 'DECISION-LOG D-419'),
       'claude'
  FROM d JOIN v_release_instrument i ON i.document_id = d.doc
 WHERE NOT EXISTS (SELECT 1 FROM v_instrument_metadata_current c
                    WHERE c.instrument_id = i.id AND c.field = 'display_title' AND c.value = d.name);

COMMIT;
