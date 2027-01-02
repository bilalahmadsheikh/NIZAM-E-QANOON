-- Every criterion in docs/CORPUS-CRITERIA.md, as a pass/fail table.
--
--     ./nz audit
--
-- A criterion that cannot be measured is not a criterion. Each row states the
-- rule, the number measured, the threshold, and PASS or FAIL -- so the answer to
-- "is the corpus sound" is one query, not a judgement call.

-- Migration 0012 made the corpus append-only: re-segmenting RETIRES the previous
-- instrument and appends a new one, so `provision` holds the trees of every
-- revision ever produced. Every measure below therefore reads through
-- `live_provision` / `live_document`, which are the active revisions only.
-- Counting raw tables here would double every number after the first re-run --
-- the views already learned this lesson; this file had not.

SET paradedb.planner_warnings = 'off';
\pset border 2

CREATE TEMP VIEW audit_document AS
SELECT * FROM document WHERE is_active;
CREATE TEMP VIEW audit_instrument AS
SELECT * FROM instrument WHERE is_active;
CREATE TEMP VIEW audit_provision AS
SELECT p.* FROM provision p JOIN audit_instrument i ON i.id=p.instrument_id;
CREATE TEMP VIEW audit_version AS
SELECT v.* FROM provision_version v JOIN audit_provision p ON p.id=v.provision_id;
CREATE TEMP VIEW audit_block AS
SELECT b.* FROM text_block b JOIN audit_document d ON d.id=b.document_id;
CREATE TEMP VIEW audit_assignment AS
SELECT s.* FROM block_assignment_set s JOIN audit_document d ON d.id=s.document_id
WHERE s.is_active;
CREATE TEMP VIEW audit_provision_block AS
SELECT pb.*,s.source_observation_id FROM provision_block pb
JOIN audit_assignment s ON s.id=pb.assignment_set_id;

CREATE TEMP TABLE audit_result AS
WITH RECURSIVE live_document AS (SELECT * FROM audit_document),
     live_instrument AS (SELECT * FROM audit_instrument),
     live_provision AS (SELECT * FROM audit_provision),
     live_version AS (SELECT * FROM audit_version),
     latest_verification AS (
       SELECT DISTINCT ON (v.document_id) v.*
         FROM extraction_verification v
         JOIN live_document d ON d.id=v.document_id
        -- the repaired-reference fallback (doc 4608; verify_extraction) is Poppler on a MuPDF xref-rebuilt copy
        -- of the same bytes, taken only for a blob with an active decode_damage assertion
        WHERE v.reference_extractor IN ('poppler-pdftotext', 'poppler-pdftotext+mupdf-xref-rebuild')
        ORDER BY v.document_id,v.verified_at DESC,v.id DESC),
     latest_ocr AS (
       SELECT DISTINCT ON (v.document_id) v.*
         FROM extraction_verification v
         JOIN live_document d ON d.id=v.document_id
        WHERE v.verifier LIKE 'nizam.verify_ocr/%'
        ORDER BY v.document_id,v.verified_at DESC,v.id DESC),
     latest_order AS (
       SELECT DISTINCT ON (v.document_id) v.*
         FROM extraction_verification v
         JOIN live_document d ON d.id=v.document_id
        WHERE v.verifier LIKE 'nizam.verify_order/%'
        ORDER BY v.document_id,v.verified_at DESC,v.id DESC),
     latest_text_quality AS (
       SELECT DISTINCT ON (v.document_id) v.*
         FROM extraction_verification v
         JOIN live_document d ON d.id=v.document_id
        WHERE v.verifier LIKE 'nizam.verify_text_quality/%'
          -- Q3 expects this evidence for the non-E4 population only (text_verify_expected); a row on an E4
          -- document (a release hold and its lift, 11 Nov 2026) is about a document the verifier does not
          -- apply to and must not push the recorded count past the expected one.
          AND d.lane<>'E4'
        ORDER BY v.document_id,v.verified_at DESC,v.id DESC),
     latest_segmentation AS (
       SELECT DISTINCT ON (r.instrument_id) r.*
         FROM segmentation_run r
         JOIN live_instrument i ON i.id=r.instrument_id
        ORDER BY r.instrument_id,r.run_at DESC,r.id DESC),
     expected_ancestor(provision_id,ancestor_id,ancestor_path,distance) AS (
       SELECT p.id,p.id,p.path,0::smallint FROM live_provision p
       UNION ALL
       SELECT e.provision_id,parent.id,parent.path,(e.distance+1)::smallint
         FROM expected_ancestor e
         JOIN live_provision child ON child.id=e.ancestor_id
         JOIN live_provision parent ON parent.id=child.parent_id),
m AS (
  SELECT
    -- completeness
    -- 4,710 landed observations carry 4,589 distinct hashes: the same statute
    -- published on two portals is two correct observations of one file. The
    -- criterion is that every landed hash became a blob and every blob came
    -- from a landed observation -- not that the two counts are equal.
    (SELECT count(DISTINCT sha256) FROM source_observation WHERE outcome='landed') AS landed_sha,
    (SELECT count(*) FROM blob)                                                 AS blobs,
    (SELECT count(*) FROM blob b WHERE NOT EXISTS (
        SELECT 1 FROM source_observation o
         WHERE o.sha256=b.sha256 AND o.outcome='landed'))                       AS blob_unsourced,
    (SELECT count(*) FROM source_observation o WHERE o.outcome='landed'
       AND NOT EXISTS (SELECT 1 FROM blob b WHERE b.sha256=o.sha256))           AS landed_unstored,
    (SELECT count(*) FROM blob b LEFT JOIN live_document d ON d.sha256=b.sha256
      WHERE d.id IS NULL)                                                       AS blobs_unread,
    (SELECT count(*) FROM source_observation o JOIN live_document d ON d.sha256=o.sha256
      WHERE o.outcome='landed'
        AND NOT EXISTS (SELECT 1 FROM audit_assignment a
                         WHERE a.source_observation_id=o.id AND a.document_id=d.id)
        AND NOT EXISTS (SELECT 1 FROM segmentation_run r
                         WHERE r.source_observation_id=o.id AND r.document_id=d.id
                           AND r.reason IS NOT NULL))                           AS doc_no_reason,
    (SELECT count(*) FROM source_observation o
      JOIN live_document d ON d.sha256=o.sha256
      JOIN audit_block t ON t.document_id=d.id
      LEFT JOIN audit_provision_block pb ON pb.block_id=t.id
                                        AND pb.source_observation_id=o.id
      WHERE o.outcome='landed' AND pb.block_id IS NULL)                         AS blocks_unaccounted,
    (SELECT coalesce(sum(chars),0) FROM audit_provision_block WHERE role='unassigned') AS chars_unassigned,
    -- A section whose whole content is its subsections has no text of its own,
    -- and that is correct, not a defect. What must never happen is a provision
    -- with no text AND no children AND no block: nothing to read, nowhere to
    -- look. 419 leaves carry their text only in provision.heading -- reachable,
    -- but invisible to a retrieval layer that reads provision_version.
    (SELECT count(*) FROM live_provision p
      WHERE NOT EXISTS (SELECT 1 FROM live_version v WHERE v.provision_id=p.id)
        AND NOT EXISTS (SELECT 1 FROM live_provision c WHERE c.parent_id=p.id)
        AND p.first_block IS NULL
        AND p.heading IS NULL)                                                  AS prov_no_text,
    (SELECT count(*) FROM live_provision p
      WHERE NOT EXISTS (SELECT 1 FROM live_version v WHERE v.provision_id=p.id)
        AND NOT EXISTS (SELECT 1 FROM live_provision c WHERE c.parent_id=p.id))  AS empty_leaves,
    (SELECT count(*) FROM audit_provision_block WHERE role='unstructured')      AS unstructured,
    (SELECT count(DISTINCT document_id) FROM audit_provision_block
      WHERE role='unstructured')                                                AS unstructured_docs,
    -- C8 asserts the PROPERTY, not a count. The first version hardcoded
    -- "<= 9 documents" and failed the moment the number moved, which is exactly
    -- how C1 was wrong too: a criterion that encodes today's measurement rather
    -- than the rule it stands for is a tripwire, not a test.
    (SELECT count(DISTINCT pb.document_id) FROM audit_provision_block pb
      WHERE pb.role='unstructured'
        AND NOT EXISTS (SELECT 1 FROM segmentation_run r
                         WHERE r.document_id=pb.document_id
                           AND r.source_observation_id=pb.source_observation_id
                           AND r.reason IS NOT NULL))
                                                                                AS unstructured_unexplained,
    -- S6. Labels need only be unique among siblings. The same label under two
    -- separately printed containers is addressable; two under one parent is not
    -- -- unless the owner kept both prints and each carries its print-order
    -- occurrence in the path (`s_2`, `s_2__o2`; profile rule
    -- `order_suffix_label`, doc 999, cited "s.2" and "s.2 (second)"). The
    -- occurrence is part of the citation, so it is part of the key.
    (SELECT count(*) FROM (SELECT instrument_id,parent_id,kind,label,
                                  substring(path::text from '__o([0-9]+)$')
                            FROM live_provision
                           WHERE kind IN ('section','article')
                           GROUP BY 1,2,3,4,5 HAVING count(*) > 1) x)           AS dup_labels,
    (SELECT count(DISTINCT instrument_id) FROM (
        SELECT instrument_id,parent_id,kind,label,
               substring(path::text from '__o([0-9]+)$') FROM live_provision
         WHERE kind IN ('section','article')
         GROUP BY 1,2,3,4,5 HAVING count(*) > 1) y)                             AS dup_instruments,
    (SELECT count(DISTINCT source_observation_id)
       FROM v_structural_adjudication_pending)                                   AS demoted_instruments,
    (SELECT count(*) FROM v_structural_adjudication_pending)                     AS demoted_labels,
    (SELECT count(DISTINCT source_observation_id)
       FROM v_boundary_adjudication_pending)                                    AS boundary_observations,
    (SELECT count(*) FROM v_boundary_adjudication_pending)                      AS boundary_candidates,
    (SELECT count(*) FROM (
       SELECT r.instrument_id,
              coalesce((r.detail->>'repeated_labels_demoted')::integer,0) expected,
              count(c.id) actual
         FROM latest_segmentation r
         LEFT JOIN segmentation_structural_candidate c
           ON c.instrument_id=r.instrument_id
        GROUP BY r.instrument_id,r.detail
       HAVING coalesce((r.detail->>'repeated_labels_demoted')::integer,0)
              <> count(c.id)
     ) x)                                                                       AS structural_itemization_mismatches,
    (SELECT count(*) FROM (
       SELECT p.source_observation_id,count(*) AS expected,
              coalesce(applied.n,0) AS applied
         FROM segmentation_curation_patch p
         LEFT JOIN (
           SELECT source_observation_id,
                  sum(coalesce((detail->>'curation_patches_applied')::integer,0)) n
             FROM latest_segmentation GROUP BY source_observation_id
         ) applied ON applied.source_observation_id=p.source_observation_id
        WHERE p.retired_at IS NULL
          AND p.review_state IN ('source_verified','human_verified')
        GROUP BY p.source_observation_id,applied.n
       HAVING count(*) <> coalesce(applied.n,0)
     ) x)                                                                       AS patch_mismatches,
    (SELECT count(*) FROM extraction_attempt WHERE outcome<>'extracted' AND reason IS NULL)
      + (SELECT count(*) FROM segmentation_run WHERE outcome<>'segmented' AND reason IS NULL)
                                                                                AS silent_failures,
    -- accuracy
    (SELECT count(*) FROM live_provision p
      WHERE p.first_block IS NOT NULL
        AND NOT EXISTS (SELECT 1 FROM text_block t WHERE t.id=p.first_block))   AS invented,
    (SELECT count(*) FROM live_provision p JOIN instrument i ON i.id=p.instrument_id
       JOIN document d ON d.id=i.document_id
      WHERE p.first_page IS NOT NULL
        AND (p.first_page < 1 OR p.first_page > d.page_count))                  AS bad_pages,
    (SELECT count(*) FROM instrument_toc_entry e
      JOIN live_instrument i ON i.id=e.instrument_id
      LEFT JOIN text_block t ON t.id=e.source_block_id
       AND t.document_id=i.document_id AND t.page_no=e.source_page
     WHERE e.source_block_id IS NULL OR e.source_page IS NULL OR t.id IS NULL
        OR (e.source_char_offset IS NOT NULL
            AND e.source_char_offset >= length(coalesce(t.text,'')))) AS toc_bad_source,
    (SELECT round(percentile_cont(0.5) WITHIN GROUP (ORDER BY toc_agreement)::numeric,4)
       FROM latest_segmentation WHERE toc_found)                                AS toc_median,
    (SELECT count(*) FROM v_toc_gap_pending)                                    AS toc_pending,
    -- A10: a contents entry that resolves to EDITORIAL APPARATUS rather than
    -- law. A5 asks whether a promised entry resolved; it does not ask what it
    -- resolved TO. Document 4242, the KP Public Service Commission Ordinance,
    -- is released and answers sections 1, 2 and 3 with
    -- 'Substituted vide the Khyber Pakhtunkhwa Act No. IV of 2011.' while its
    -- contents promises 'Short title and commencement', 'Definitions' and
    -- 'Composition of Commission etc.' The law is present in text_block; the
    -- citation renders the footnote. That is INV-4 failing while A5 passes.
    --
    -- Anchored at the START of the provision's text, deliberately: an
    -- unanchored `contains` over the same vocabulary flags 4,613 entries in
    -- 1,691 released instruments, because ordinary sections quote Gazettes and
    -- amending Acts. A bare `Omitted by...` / `Rep. by...` opener is excluded,
    -- because an omitted section's printed body IS that sentence.
    -- The entry's own printed heading must not be apparatus too -- that case is
    -- a contents-boundary defect, counted separately, not a bad link.
    (SELECT count(*)
       FROM instrument_toc_entry t
       JOIN v_release_instrument ri ON ri.id = t.instrument_id
       JOIN v_provision pv ON pv.provision_id = t.provision_id
      WHERE t.provision_id IS NOT NULL
        AND coalesce(pv.text,'') <> ''
        AND pv.text ~* ('^\s*(?:\d{1,3}\s*[.:-]?\s*)?('
        || 'Subs\.|Subs,|Substituted\s+(?:for|by|vide)'
        || '|Ins\.|Inserted\s+(?:by|vide)|Added\s+(?:by|vide)'
        || '|Ibid\b|See\s+now\b'
        || '|For\s+(?:the\s+)?Statement\s+of\s+Objects'
        || '|This\s+(?:Act|Ordinance|section)\s+(?:has\s+been\s+extended'
        ||   '|was\s+(?:assented|published|originally|previously)|previously)'
        || '|Pakistan\s+Code\b'
        || '|The\s+(?:original\s+)?(?:words?|brackets|provisions?|figures?|letters?|commas?)\b'
        ||   '[^\n]{0,200}\b(?:rep\.|omitted\s+by|substituted|subs\.|ins\.)'
        || '|Certain\s+words\b[^\n]{0,200}\bomitted\s+by'
        || '|S\.?\s*\d{1,4}\s*[-\u2013]?\s*[A-Z]?\s*,?\s*'
        ||   '(?:ins\.|inserted|subs\.|substituted|omitted|deleted)\b'
        || '|Proviso\s+omitted\b'
        || '|For\s+rules\s+see\b|See\s+[Nn]otification\b'
        || ')')
        AND coalesce(t.printed_heading,'') !~* ('^\s*(?:\d{1,3}\s*[.:-]?\s*)?('
        || 'Subs\.|Subs,|Substituted\s+(?:for|by|vide)'
        || '|Ins\.|Inserted\s+(?:by|vide)|Added\s+(?:by|vide)'
        || '|Ibid\b|See\s+now\b'
        || '|For\s+(?:the\s+)?Statement\s+of\s+Objects'
        || '|This\s+(?:Act|Ordinance|section)\s+(?:has\s+been\s+extended'
        ||   '|was\s+(?:assented|published|originally|previously)|previously)'
        || '|Pakistan\s+Code\b'
        || '|The\s+(?:original\s+)?(?:words?|brackets|provisions?|figures?|letters?|commas?)\b'
        ||   '[^\n]{0,200}\b(?:rep\.|omitted\s+by|substituted|subs\.|ins\.)'
        || '|Certain\s+words\b[^\n]{0,200}\bomitted\s+by'
        || '|S\.?\s*\d{1,4}\s*[-\u2013]?\s*[A-Z]?\s*,?\s*'
        ||   '(?:ins\.|inserted|subs\.|substituted|omitted|deleted)\b'
        || '|Proviso\s+omitted\b'
        || '|For\s+rules\s+see\b|See\s+[Nn]otification\b'
        || ')')
    )                                                                           AS toc_links_apparatus,
    -- >>> A7 measures (tests/test_historical_expression.py runs this block)
    -- A7 is about current consolidated text. An owner-declared historical
    -- expression (0064, v_instrument_historical) is bounded on purpose and
    -- never @> current_date; it is judged by A13 instead, and counted here
    -- only as the number set aside.
    (SELECT count(*) FROM live_version v JOIN live_provision p ON p.id=v.provision_id
      WHERE NOT (v.validity @> current_date)
        AND NOT EXISTS (SELECT 1 FROM v_instrument_historical h
                         WHERE h.instrument_id=p.instrument_id))                AS not_operative,
    (SELECT count(*) FROM live_version v JOIN live_provision p ON p.id=v.provision_id
      WHERE NOT EXISTS (SELECT 1 FROM v_instrument_historical h
                         WHERE h.instrument_id=p.instrument_id))                AS versions,
    (SELECT count(*) FROM live_version v JOIN live_provision p ON p.id=v.provision_id
      WHERE EXISTS (SELECT 1 FROM v_instrument_historical h
                     WHERE h.instrument_id=p.instrument_id))                    AS historical_versions,
    -- <<< A7 measures
    (SELECT count(*) FROM audit_block b JOIN audit_document d ON d.id=b.document_id
       JOIN page pg ON pg.document_id=b.document_id AND pg.page_no=b.page_no
      WHERE (d.lane='E4' OR pg.lane='E4') AND b.confidence IS NULL)             AS ocr_no_conf,
    -- structure
    (SELECT count(*) FROM live_provision p WHERE p.parent_id IS NOT NULL
        AND NOT EXISTS (SELECT 1 FROM live_provision q WHERE q.id=p.parent_id)) AS orphans,
    (SELECT count(*) FROM live_provision p JOIN live_provision q ON q.id=p.parent_id
      WHERE q.instrument_id <> p.instrument_id)                                 AS cross_inst,
    (SELECT count(*) - count(DISTINCT path) FROM live_provision)                AS dup_paths,
    (SELECT count(*) FROM live_document d
      WHERE d.page_count <> (SELECT count(*) FROM page p WHERE p.document_id=d.id)) AS page_mismatch,
    -- S4: reading order must be dense and monotonic. A gap means a block was
    -- dropped after its neighbours were numbered -- which is exactly what a
    -- discarded OCR page did before the counter learned to roll back.
    (SELECT count(*) FROM (
        SELECT document_id FROM audit_block GROUP BY document_id
         HAVING max(reading_order) - min(reading_order) + 1 <> count(*)) g)      AS order_gaps,
    -- A6 is not measured, it is enforced. Assert the constraint still exists:
    -- an invariant that quietly stops being a constraint is worse than one that
    -- was never claimed.
    (SELECT count(*) FROM pg_constraint
      WHERE conname='no_overlap' AND contype='x')                                AS excl_present
    ,(SELECT count(*) FROM live_document WHERE lane<>'E4')                       AS verify_expected
    ,(SELECT count(*) FROM latest_verification)                                  AS verify_recorded
    ,(SELECT count(*) FROM latest_verification WHERE outcome='unverifiable')     AS verify_unverifiable
    -- A document Poppler cannot read is not automatically a defect: some
    -- official PDFs are structurally malformed, and no second extractor exists
    -- to cross-check them. What must never happen is one passing UNEXAMINED.
    -- So A1 counts unverifiable documents that carry no active
    -- extraction_assertion -- the same shape as C8's "0 unexplained".
    -- Document 4608 is the worked example: Poppler reports a missing
    -- trailer/xref, the render is a corrupt black canvas, OCR yields nothing,
    -- and one text block is leaked PDF operators. It is declared, not passed.
    ,(SELECT count(*) FROM latest_verification v
        JOIN live_document d ON d.id = v.document_id
       WHERE v.outcome='unverifiable'
         AND NOT EXISTS (SELECT 1 FROM extraction_assertion a
                          WHERE a.sha256 = d.sha256 AND a.is_active))            AS verify_undeclared
    ,(SELECT count(*) FROM latest_verification WHERE char_recall < 0.999)        AS recall_below
    ,(SELECT count(*) FROM latest_verification
       WHERE outcome='review' AND char_precision < 0.999)                       AS precision_below
    ,(SELECT min(char_recall) FROM latest_verification
       WHERE char_recall IS NOT NULL)                                            AS min_recall
    ,(SELECT min(char_precision) FROM latest_verification
       WHERE char_precision IS NOT NULL)                                         AS min_precision
    ,(SELECT count(*) FROM live_document d WHERE d.lane='E4' OR EXISTS
        (SELECT 1 FROM audit_block b WHERE b.document_id=d.id
                                      AND b.confidence IS NOT NULL))              AS ocr_verify_expected
    ,(SELECT count(*) FROM latest_ocr)                                            AS ocr_verify_recorded
    ,(SELECT count(*) FROM latest_ocr WHERE outcome<>'passed')                    AS ocr_review
    ,(SELECT count(*) FROM live_document WHERE lane<>'E4')                        AS order_verify_expected
    ,(SELECT count(*) FROM latest_order)                                          AS order_verify_recorded
    -- Same rule as A1: a document Poppler cannot read is not an order defect,
    -- provided a person has examined it and said so. Document 4608's PDF has a
    -- missing trailer/xref, renders to a black canvas, and yields no OCR; it
    -- carries an active decode_damage assertion. Counting it as an unreviewed
    -- word-order failure would be measuring the wrong thing forever.
    ,(SELECT count(*) FROM latest_order o
        JOIN live_document d ON d.id = o.document_id
       WHERE o.outcome<>'passed'
         AND NOT (o.outcome='unverifiable'
                  AND EXISTS (SELECT 1 FROM extraction_assertion a
                               WHERE a.sha256 = d.sha256 AND a.is_active)))       AS order_review
    ,(SELECT count(*) FROM live_document WHERE lane<>'E4')                        AS text_verify_expected
    ,(SELECT count(*) FROM latest_text_quality)                                   AS text_verify_recorded
    ,(SELECT count(*) FROM latest_text_quality WHERE outcome<>'passed')           AS text_review
    -- A11 is recorded by the Python census because its per-token comparison
    -- cannot be reproduced honestly in this SQL. MEASURED: written as SQL here,
    -- with guards 1-3 plus prefix containment and no token comparison, the rule
    -- reported 472 rows in 221 documents against a true count of 101 -- 4.7x,
    -- and concentrated in the CrPC (44), the Customs Act (14), the PAF Act
    -- (13), the Army Act (11), the Constitution (11) and the PPC (11), every
    -- one of them one name spelt two ways. An A11 printing 472 would be a worse
    -- artefact than no A11. So the value is READ from the recorded census.
    --
    -- A stored number is a claim about a corpus, not a fact about this one.
    -- `is_stale` compares the census's digest of the exact provision population
    -- it read against that population now, so a replay, a retirement, a
    -- duplicate resolution or a restore all invalidate it. Three states, three
    -- answers: never measured, measured for a corpus that has since moved, and
    -- measured for this one. Only the third may report a pass.
    ,(SELECT mislabelled FROM v_heading_mislabel_census_current)                  AS heading_not_own
    ,(SELECT mislabelled_documents FROM v_heading_mislabel_census_current)        AS heading_not_own_docs
    ,(SELECT variant_spellings FROM v_heading_mislabel_census_current)            AS heading_variants
    ,(SELECT never_measured FROM v_heading_mislabel_census_current)               AS heading_census_absent
    ,(SELECT is_stale FROM v_heading_mislabel_census_current)                     AS heading_census_stale
    ,(SELECT to_char(measured_at,'YYYY-MM-DD HH24:MI')
        FROM v_heading_mislabel_census_current)                                   AS heading_census_at
    -- S9: the disposable subtree accelerator must be the exact closure of the
    -- real provision parent graph. Synthetic jurisdiction/kind/instrument path
    -- prefixes are not legal nodes and must consume no closure rows.
    ,(SELECT count(*) FROM expected_ancestor)                                     AS ancestor_expected
    ,(SELECT count(*) FROM provision_ancestor a
       JOIN live_provision p ON p.id=a.provision_id)                              AS ancestor_recorded
    ,(SELECT count(*) FROM provision_ancestor a
       WHERE NOT EXISTS (SELECT 1 FROM live_provision p WHERE p.id=a.provision_id))
                                                                                  AS ancestor_stale
    ,(SELECT count(*) FROM expected_ancestor e
       LEFT JOIN provision_ancestor a
         ON a.ancestor_path=e.ancestor_path AND a.provision_id=e.provision_id
        AND a.distance=e.distance
      WHERE a.provision_id IS NULL)                                                AS ancestor_missing
    ,(SELECT count(*) FROM provision_ancestor a
       JOIN live_provision p ON p.id=a.provision_id
       LEFT JOIN expected_ancestor e
         ON e.ancestor_path=a.ancestor_path AND e.provision_id=a.provision_id
        AND e.distance=a.distance
      WHERE e.provision_id IS NULL)                                                AS ancestor_extra
    -- C9. C1 asks whether every acquired FILE became a blob, and it does not
    -- ask whether the file is the whole statute. Three landed files are known
    -- partial copies (migration 0054): documents 33, 127 and 2205, each
    -- stopping mid-clause below what its own contents prints. Where a complete
    -- official copy exists, the partial tree must not be what the corpus
    -- publishes as the Act -- and because instrument.duplicate_of lives on a
    -- row that re-segmentation replaces, that flag has to be re-derived after
    -- every replay. This is the check that it was.
    ,(SELECT count(*) FROM v_source_incompleteness_latest s
       WHERE s.resolution='superseded_by_complete_copy'
         AND NOT EXISTS (
           SELECT 1 FROM instrument t
             JOIN instrument c ON c.id=t.duplicate_of
            WHERE t.document_id=s.document_id AND t.is_active
              AND c.document_id=s.complete_document_id))                          AS incomplete_unflagged
    -- Reported, never failed: a partial copy nobody can replace is a fact
    -- about the portal, and failing the release on an unreachable server would
    -- be a tripwire rather than a test.
    ,(SELECT count(*) FROM v_source_incompleteness_open)                           AS incomplete_open
    -- C9, second half (migration 0062). A landed file that prints the same text
    -- as a canonical document, differing only in page furniture, is recorded
    -- in source_same_text_copy; its instrument's duplicate_of is re-derived
    -- after every replay (post_replay_sequence.sh step 2b). The rule: every
    -- active instrument of a recorded copy points at an ACTIVE instrument of
    -- its canonical document.
    ,(SELECT count(*) FROM source_same_text_copy s
       WHERE EXISTS (
           SELECT 1 FROM instrument t
            WHERE t.document_id=s.document_id AND t.is_active
              AND NOT EXISTS (
                  SELECT 1 FROM instrument c
                   WHERE c.id=t.duplicate_of AND c.is_active
                     AND c.document_id=s.canonical_document_id)))                 AS same_text_unflagged
    -- C9, third part (migration 0065). An unofficial translation, or a Bill
    -- whose enacted text is held, is recorded in source_non_authoritative_copy;
    -- the same rule: every active instrument of the recorded file points at an
    -- ACTIVE instrument of its authoritative document.
    ,(SELECT count(*) FROM source_non_authoritative_copy s
       WHERE EXISTS (
           SELECT 1 FROM instrument t
            WHERE t.document_id=s.document_id AND t.is_active
              AND NOT EXISTS (
                  SELECT 1 FROM instrument c
                   WHERE c.id=t.duplicate_of AND c.is_active
                     AND c.document_id=s.authoritative_document_id)))             AS non_authoritative_unflagged
    -- Tripwire for every route that sets duplicate_of (0036, 0054, 0062): a
    -- duplicate points at a canonical instrument, never at another duplicate.
    -- A chain would publish nothing, or the wrong copy, once a link moves.
    ,(SELECT count(*) FROM instrument d
        JOIN instrument c ON c.id=d.duplicate_of
       WHERE d.is_active AND c.duplicate_of IS NOT NULL)                           AS duplicate_chains
    -- A12 (migration 0063). An instrument may have no year only on the owner's
    -- 'undated': an active manifest for its observation and expression with
    -- detected_year NULL and the owner's answer cited. The deferred triggers
    -- enforce it at commit; this reports how many there are and asserts that
    -- no undated instrument lacks the owner's answer -- the count is reported,
    -- never a threshold.
    ,(SELECT count(*) FROM instrument i WHERE i.is_active AND i.year IS NULL)       AS undated
    ,(SELECT count(*) FROM instrument i
       WHERE i.is_active AND i.year IS NULL
         AND NOT EXISTS (
             SELECT 1 FROM instrument_expression_manifest e
              WHERE e.source_observation_id=i.source_observation_id
                AND e.expression_ordinal=i.expression_ordinal
                AND e.is_active AND e.detected_year IS NULL
                AND e.evidence->>'year_status'='undated'
                AND e.evidence->'year_owner_decision'->>'choice'='undated'))       AS undated_unowned
    -- >>> A13 measures (tests/test_historical_expression.py runs this block)
    -- A13 (migration 0064). A historical expression -- the owner's
    -- 'historical-expression', a dated text never shown as current law -- is
    -- sound only if: every bounded version belongs to an instrument an active
    -- manifest declares historical; every such version lies inside the window
    -- (the deferred trigger enforces it at commit; this re-proves it); the
    -- window has closed (upper <= today); the current-expression key resolves
    -- to exactly one active, released, non-historical instrument whose earliest
    -- version opens at or after the window closes; and no two historical
    -- windows of one work (one current expression) overlap. The number of
    -- historical instruments is reported, never a threshold.
    ,(SELECT count(*) FROM v_instrument_historical)                                AS historical
    ,(SELECT count(*) FROM provision_version v
        JOIN provision p ON p.id=v.provision_id
        JOIN instrument i ON i.id=p.instrument_id AND i.is_active
       WHERE NOT upper_inf(v.validity)
         AND NOT EXISTS (SELECT 1 FROM v_instrument_historical h
                          WHERE h.instrument_id=i.id))                             AS bounded_unowned
    ,(SELECT count(*) FROM v_instrument_historical h
        JOIN provision p ON p.instrument_id=h.instrument_id
        JOIN provision_version v ON v.provision_id=p.id
       WHERE NOT (v.validity <@ h.historical_validity))                            AS historical_outside
    ,(SELECT count(*) FROM instrument_expression_manifest m
       WHERE m.is_active AND m.historical_validity IS NOT NULL
         AND NOT (upper(m.historical_validity) <= current_date))                   AS historical_open
    ,(SELECT count(*) FROM instrument_expression_manifest m
       WHERE m.is_active AND m.historical_validity IS NOT NULL
         AND 1 <> (SELECT count(*) FROM v_release_instrument c
                    WHERE c.source_observation_id=m.current_source_observation_id
                      AND c.expression_ordinal=m.current_expression_ordinal
                      AND NOT EXISTS (SELECT 1 FROM v_instrument_historical ch
                                       WHERE ch.instrument_id=c.id)
                      AND NOT EXISTS (
                          SELECT 1 FROM provision cp
                            JOIN provision_version cv ON cv.provision_id=cp.id
                           WHERE cp.instrument_id=c.id
                             AND lower(cv.validity) < upper(m.historical_validity))))
                                                                                 AS historical_target_unresolved
    ,(SELECT count(*) FROM instrument_expression_manifest a
        JOIN instrument_expression_manifest b
          ON b.current_source_observation_id=a.current_source_observation_id
         AND b.current_expression_ordinal=a.current_expression_ordinal
         AND a.id < b.id
       WHERE a.is_active AND b.is_active
         AND a.historical_validity IS NOT NULL AND b.historical_validity IS NOT NULL
         AND a.historical_validity && b.historical_validity)                      AS historical_overlaps
-- <<< A13 measures
    -- >>> A14 measures
    -- A14 (migration 0066). instrument.status 'repealed' is derived from a standing statutory repeal, both ways:
    -- every standing repeal is reflected on its active canonical instrument with its repealing instrument, and no
    -- instrument is 'repealed' without one. The count of repealed instruments is reported, never a threshold.
    ,(SELECT count(DISTINCT repealed_instrument_id) FROM v_statutory_repeal_current)   AS repeal_standing
    -- (dated: status 'repealed' with that date; undated: repealed_by only, status 'unknown' -- ck_repeal)
    ,(SELECT count(DISTINCT i.id) FROM v_statutory_repeal_current c JOIN instrument i ON i.id=c.repealed_instrument_id
       WHERE NOT EXISTS (SELECT 1 FROM v_statutory_repeal_current d
                          WHERE d.repealed_instrument_id=i.id AND d.repealing_instrument_id=i.repealed_by_id
                            AND d.repealed_on IS NOT DISTINCT FROM i.repealed_on
                            AND i.status = CASE WHEN d.repealed_on IS NULL THEN 'unknown'::lifecycle_state
                                                ELSE 'repealed' END))                    AS repeal_unreflected
    ,(SELECT count(*) FROM instrument i WHERE i.is_active AND (i.status='repealed' OR i.repealed_by_id IS NOT NULL)
       AND NOT EXISTS (SELECT 1 FROM v_statutory_repeal_current c
                        WHERE c.repealed_instrument_id=i.id))                           AS repeal_unevidenced
    ,(SELECT count(DISTINCT c.repealed_instrument_id) FROM v_statutory_repeal_current c
       WHERE c.repealed_on IS NOT NULL)                                                 AS repeal_dated
-- <<< A14 measures
    -- >>> A15 measures
    -- A15 (migration 0070). display_title, text_language, enacted_on and commenced_on are derived from a standing
    -- metadata assertion, both ways; number is fill-only (a standing number is never left unwritten). The counts of
    -- standing values are reported, never a threshold.
    ,(SELECT count(*) FROM v_instrument_metadata_current c JOIN instrument i ON i.id=c.instrument_id
       WHERE (c.field='display_title' AND i.display_title IS DISTINCT FROM c.value)
          OR (c.field='text_language' AND i.text_language IS DISTINCT FROM c.value)
          OR (c.field='enacted_on'    AND i.enacted_on   IS DISTINCT FROM c.value::date)
          OR (c.field='commenced_on'  AND i.commenced_on IS DISTINCT FROM c.value::date)
          OR (c.field='long_title'    AND i.long_title IS DISTINCT FROM c.value)          -- 0083
          -- year and kind (0101) correct the catalogue value and must be what the instrument carries
          OR (c.field='year'          AND i.year::text IS DISTINCT FROM c.value)
          OR (c.field='kind'          AND i.kind::text IS DISTINCT FROM c.value)
          -- status (0082): a standing 'in_force' is reflected unless a repeal now links the instrument
          OR (c.field='status'        AND i.repealed_by_id IS NULL AND i.status::text IS DISTINCT FROM c.value)
          -- number is fill-only, except a printed_number_corrects_stored assertion, which must be the number
          OR (c.field='number'        AND (i.number IS NULL
               OR (c.basis='printed_number_corrects_stored' AND i.number IS DISTINCT FROM c.value))))
                                                                                          AS meta_unreflected
    ,(SELECT count(*) FROM instrument i
       WHERE i.is_active AND i.duplicate_of IS NULL
         AND ((i.display_title IS NOT NULL AND NOT EXISTS (SELECT 1 FROM v_instrument_metadata_current c
                                     WHERE c.instrument_id=i.id AND c.field='display_title'))
           OR (i.text_language IS NOT NULL AND NOT EXISTS (SELECT 1 FROM v_instrument_metadata_current c
                                     WHERE c.instrument_id=i.id AND c.field='text_language'))
           OR (i.enacted_on IS NOT NULL AND NOT EXISTS (SELECT 1 FROM v_instrument_metadata_current c
                                     WHERE c.instrument_id=i.id AND c.field='enacted_on'))
           OR (i.commenced_on IS NOT NULL AND NOT EXISTS (SELECT 1 FROM v_instrument_metadata_current c
                                     WHERE c.instrument_id=i.id AND c.field='commenced_on'))
           OR (i.long_title IS NOT NULL AND NOT EXISTS (SELECT 1 FROM v_instrument_metadata_current c
                                     WHERE c.instrument_id=i.id AND c.field='long_title'))
           -- an 'in_force' status rests on a standing status assertion (0082)
           OR (i.status IN ('in_force', 'lapsed') AND NOT EXISTS (SELECT 1 FROM v_instrument_metadata_current c
                                     WHERE c.instrument_id=i.id AND c.field='status'))))  AS meta_unevidenced
    ,(SELECT string_agg(field||' '||n, ', ' ORDER BY field)
        FROM (SELECT field, count(*) n FROM v_instrument_metadata_current GROUP BY 1) s)   AS meta_standing
-- <<< A15 measures
    -- >>> A16 measures
    -- A16 (migration 0094). The serving snapshot operative_provision reads equals the live derivation: every released
    -- canonical law (as-made twins excluded) with the same currency, reason, cut-off, reach and status. Any difference
    -- means a refresh (tools/refresh_serving.py) was missed. Counts are reported, the rule is exact.
    -- (0095) the territory exits too; (0096-0098) mv_provision_text_known_from holds exactly the active provisions of
    -- the served laws -- one missing or one left over means it was not refreshed after a replay.
    ,(SELECT count(*) FROM (
        (SELECT c.instrument_id, c.currency, c.reason, c.not_current_from, c.territory_reach, i.status::text,
                c.territory_exits
           FROM v_instrument_currency c JOIN v_release_instrument i ON i.id = c.instrument_id
          WHERE NOT EXISTS (SELECT 1 FROM v_consolidated_twin_current t WHERE t.as_made_instrument_id = i.id)
         EXCEPT
         SELECT instrument_id, currency, currency_reason, not_current_from, territory_reach, status, territory_exits
           FROM mv_instrument_serving)
        UNION ALL
        (SELECT instrument_id, currency, currency_reason, not_current_from, territory_reach, status, territory_exits
           FROM mv_instrument_serving
         EXCEPT
         SELECT c.instrument_id, c.currency, c.reason, c.not_current_from, c.territory_reach, i.status::text,
                c.territory_exits
           FROM v_instrument_currency c JOIN v_release_instrument i ON i.id = c.instrument_id
          WHERE NOT EXISTS (SELECT 1 FROM v_consolidated_twin_current t WHERE t.as_made_instrument_id = i.id))) d)
     + (SELECT count(*) FROM mv_instrument_serving m
          JOIN provision p ON p.instrument_id = m.instrument_id AND p.is_active
         WHERE NOT EXISTS (SELECT 1 FROM mv_provision_text_known_from k WHERE k.provision_id = p.id))
     + (SELECT count(*) FROM mv_provision_text_known_from k
         WHERE NOT EXISTS (SELECT 1 FROM provision p WHERE p.id = k.provision_id AND p.is_active))
                                                                                        AS serving_stale
    ,(SELECT count(*) FROM mv_instrument_serving)                                       AS serving_laws
-- <<< A16 measures
    -- >>> A17 measures
    -- A17 (migration 0095). Where a law runs is decided by its own text and is consistent: a territorial repeal removes
    -- a FEDERAL-text law from the repealing law's own province, or from ICT for a federal repealer; a printed extent
    -- clause is recorded only for a federal-text law. Counts of standing records are reported, never a threshold.
    -- D-455: a federal repealer may also end a law in a province, when a reviewer read its own commencement clause leaving
    -- Islamabad out (Police Order 2002 Art. 1(3), and Art. 185 on the Police Act 1861). A tool's record may not.
    ,(SELECT count(*) FROM v_territorial_repeal_current tr
        JOIN instrument a ON a.id = tr.repealed_instrument_id
        JOIN instrument b ON b.id = tr.repealing_instrument_id
       WHERE a.jurisdiction::text <> 'fed'
          OR (tr.territory <> CASE WHEN b.jurisdiction::text = 'fed' THEN 'ict' ELSE b.jurisdiction::text END
              AND NOT (b.jurisdiction::text = 'fed' AND tr.territory IN ('punjab','sindh','kp','balochistan')
                       AND tr.method LIKE 'nizam.territorial_repeal_read/%' AND tr.repealed_on_basis IS NOT NULL)))
     + (SELECT count(*) FROM v_instrument_metadata_current c JOIN instrument i ON i.id = c.instrument_id
         WHERE c.field = 'territorial_extent' AND i.jurisdiction::text <> 'fed')         AS territory_inconsistent
    ,(SELECT count(*) FROM v_territorial_repeal_current)                                AS territorial_repeals
    ,(SELECT count(*) FROM v_instrument_metadata_current WHERE field = 'territorial_extent') AS extent_clauses
-- <<< A17 measures
    -- >>> A18 measures
    -- A18 (migration 0102). A partial repeal is a unit the repealing law's own text names, and it is served as one:
    -- (a) every standing row resolves to exactly one held provision of the active repealed law; (b) a territory is
    -- set only where a province's law repeals part of a federal-text law, and is that province, while a same-
    -- jurisdiction repeal has none; (c) the serving snapshot mv_provision_repeal equals the live derivation, both
    -- ways. The count of standing units is reported, never a threshold.
    ,(SELECT count(*) FROM (
        SELECT DISTINCT ON (repealed_observation_id, repealed_expression_ordinal, repealed_relative_path,
                            coalesce(territory, '*'), repealing_observation_id, repealing_expression_ordinal,
                            repealing_relative_path) *
          FROM provision_repeal
         ORDER BY repealed_observation_id, repealed_expression_ordinal, repealed_relative_path,
                  coalesce(territory, '*'), repealing_observation_id, repealing_expression_ordinal,
                  repealing_relative_path, recorded_at DESC, id DESC) l
       WHERE l.assertion = 'repealed'
         AND (SELECT count(*) FROM v_provision_repeal_current c
               WHERE c.id = l.id) <> 1)                                                  AS partial_unresolved
    ,(SELECT count(*) FROM v_provision_repeal_current c
        JOIN instrument a ON a.id = c.repealed_instrument_id
        JOIN instrument b ON b.id = c.repealing_instrument_id
       WHERE (c.territory IS NULL AND a.jurisdiction <> b.jurisdiction)
          OR (c.territory IS NOT NULL AND (a.jurisdiction::text <> 'fed'
                                           OR c.territory <> b.jurisdiction::text)))     AS partial_inconsistent
    ,(SELECT count(*) FROM (
        (SELECT repealed_instrument_id, provision_id, provision_path, coalesce(territory, '*'), min(effective_from)
           FROM v_provision_repeal_current GROUP BY 1, 2, 3, 4
         EXCEPT SELECT instrument_id, provision_id, path, territory_key, effective_from FROM mv_provision_repeal)
        UNION ALL
        (SELECT instrument_id, provision_id, path, territory_key, effective_from FROM mv_provision_repeal
         EXCEPT SELECT repealed_instrument_id, provision_id, provision_path, coalesce(territory, '*'),
                       min(effective_from)
                  FROM v_provision_repeal_current GROUP BY 1, 2, 3, 4)) d)                AS partial_stale
    ,(SELECT count(*) FROM mv_provision_repeal)                                         AS partial_units
    ,(SELECT count(DISTINCT instrument_id) FROM mv_provision_repeal)                    AS partial_laws
    -- (0103) a unit a whole repeal excepts: every standing row resolves, and the snapshot equals the live set
    ,(SELECT count(*) FROM (
        SELECT DISTINCT ON (survived_observation_id, survived_expression_ordinal, survived_relative_path,
                            repealing_observation_id, repealing_expression_ordinal, repealing_relative_path) *
          FROM provision_survival
         ORDER BY survived_observation_id, survived_expression_ordinal, survived_relative_path,
                  repealing_observation_id, repealing_expression_ordinal, repealing_relative_path,
                  recorded_at DESC, id DESC) l
       WHERE l.assertion = 'survives'
         AND (SELECT count(*) FROM v_provision_survival_current c WHERE c.id = l.id) <> 1)
     + (SELECT count(*) FROM (
        (SELECT survived_instrument_id, provision_id, provision_path, bool_or(subtree)
           FROM v_provision_survival_current GROUP BY 1, 2, 3
         EXCEPT SELECT instrument_id, provision_id, path, subtree FROM mv_provision_survival)
        UNION ALL
        (SELECT instrument_id, provision_id, path, subtree FROM mv_provision_survival
         EXCEPT SELECT survived_instrument_id, provision_id, provision_path, bool_or(subtree)
                  FROM v_provision_survival_current GROUP BY 1, 2, 3)) d)              AS survival_bad
    ,(SELECT count(*) FROM mv_provision_survival)                                       AS survival_units
-- <<< A18 measures
    -- (0106, D-071) the boundary evidence an active expression manifest cites is held: a prune once deleted it
    ,(SELECT count(*) FROM instrument_expression_manifest em
       WHERE em.is_active AND em.evidence->>'candidate_id' IS NOT NULL)                 AS boundary_cited
    ,(SELECT count(*) FROM instrument_expression_manifest em
       WHERE em.is_active AND em.evidence->>'candidate_id' IS NOT NULL
         AND NOT EXISTS (SELECT 1 FROM segmentation_boundary_candidate bc
                          WHERE bc.id = (em.evidence->>'candidate_id')::uuid))            AS boundary_missing
-- <<< A19 measures
    -- (0108, D-095) the retrieval chunks are exactly the release: none outside it, every released version with
    -- text chunked, each version's spans in order and covering every non-space character, one chunker throughout
    ,(SELECT count(*) FROM chunk)                                                       AS chunks
    ,(SELECT count(DISTINCT version_id) FROM chunk)                                     AS chunk_versions
    ,(SELECT count(*) FROM chunk c
       WHERE NOT EXISTS (SELECT 1 FROM v_release_provision_version r WHERE r.id = c.version_id))
                                                                                        AS chunk_outside_release
    ,(SELECT count(*) FROM v_release_provision_version r
       WHERE r.text_normalised !~ '^\s*$'
         AND NOT EXISTS (SELECT 1 FROM chunk c WHERE c.version_id = r.id))              AS chunk_missing
    ,(SELECT count(*) FROM (
        SELECT c.version_id, c.seq, c.char_start, c.char_end, v.text_normalised AS t,
               lag(c.char_end) OVER w AS prev_end, row_number() OVER w - 1 AS expect_seq,
               lead(c.seq) OVER w IS NULL AS last
          FROM chunk c JOIN provision_version v ON v.id = c.version_id
        WINDOW w AS (PARTITION BY c.version_id ORDER BY c.seq)) s
       WHERE s.seq <> s.expect_seq
          OR substr(s.t, coalesce(s.prev_end, 0) + 1, s.char_start - coalesce(s.prev_end, 0)) !~ '^\s*$'
          OR (s.prev_end IS NOT NULL AND s.char_start < s.prev_end)
          OR (s.last AND substr(s.t, s.char_end + 1) !~ '^\s*$'))                       AS chunk_spans_bad
    ,(SELECT count(DISTINCT chunker) FROM chunk)                                        AS chunkers
-- <<< A20 measures
-- >>> A21 measures: one embedding space in chunk.embedding (D-098; docs/03 §3) -- the CPU generation (0112, D-099).
--     While it is active every chunk carries its vector and the vectors were made from today's chunker; with none
--     active, no chunk carries one. (The GPU generation's table is A22's.)
    ,(SELECT count(*) FROM embedding_generation WHERE active AND storage = 'chunk.embedding') AS gen_active
    ,(SELECT coalesce(min(model), 'none') FROM embedding_generation
       WHERE active AND storage = 'chunk.embedding')                                    AS gen_model
    ,(SELECT count(*) FROM chunk c
       WHERE (c.embedding IS NULL) = EXISTS (SELECT 1 FROM embedding_generation g
                                              WHERE g.active AND g.storage = 'chunk.embedding')) AS emb_wrong
    ,(SELECT count(*) FROM chunk c JOIN embedding_generation g ON g.active AND g.storage = 'chunk.embedding'
       WHERE c.chunker <> g.chunker)                                                    AS emb_chunker_differs
    ,(SELECT count(*) FROM chunk WHERE embedding IS NOT NULL)                           AS emb_count
    ,(SELECT count(*) FROM chunk c JOIN provision_version v ON v.id = c.version_id
       JOIN provision p ON p.id = v.provision_id
       WHERE c.jurisdiction IS DISTINCT FROM subltree(p.path, 0, 1)::text)               AS emb_scope_wrong
-- <<< A21 measures
-- >>> A22 measures: one embedding space in chunk_embedding_gpu (D-099; 0112, 0113) -- the GPU generation. While one
--     is active every chunk has exactly one vector of it (a replay's new chunks fail this until topped up on the GPU,
--     tools/embed_topup.py), made from today's chunker, of the generation's recorded width, in the chunk's own scope;
--     no vector belongs to any other generation, and with none active the table is empty.
    ,(SELECT count(*) FROM embedding_generation WHERE active AND storage = 'chunk_embedding_gpu') AS gpu_active
    ,(SELECT coalesce(min(model), 'none') FROM embedding_generation
       WHERE active AND storage = 'chunk_embedding_gpu')                                AS gpu_model
    ,(SELECT count(*) FROM chunk_embedding_gpu)                                         AS gpu_count
    ,(SELECT count(*) FROM chunk c JOIN embedding_generation g ON g.active AND g.storage = 'chunk_embedding_gpu'
       WHERE NOT EXISTS (SELECT 1 FROM chunk_embedding_gpu e
                          WHERE e.chunk_id = c.id AND e.generation_id = g.id))           AS gpu_missing
    ,(SELECT count(*) FROM chunk_embedding_gpu e
       WHERE NOT EXISTS (SELECT 1 FROM embedding_generation g
                          WHERE g.id = e.generation_id AND g.active
                            AND g.storage = 'chunk_embedding_gpu'))                     AS gpu_foreign
    ,(SELECT count(*) FROM embedding_generation g
       WHERE g.active AND g.storage = 'chunk_embedding_gpu'
         AND g.dims <> (SELECT a.atttypmod FROM pg_attribute a
                         WHERE a.attrelid = 'chunk_embedding_gpu'::regclass AND a.attname = 'bits')) AS gpu_width_wrong
    ,(SELECT count(*) FROM chunk c JOIN embedding_generation g ON g.active AND g.storage = 'chunk_embedding_gpu'
       WHERE c.chunker <> g.chunker)                                                    AS gpu_chunker_differs
    ,(SELECT count(*) FROM chunk_embedding_gpu e JOIN chunk c ON c.id = e.chunk_id
       WHERE e.jurisdiction IS DISTINCT FROM c.jurisdiction)                            AS gpu_scope_wrong
-- <<< A22 measures
-- >>> A23 measures: the derived link tables (0114, D-108) are exactly the release under one linker -- every released
--     version read, no row from a version outside it, and nothing they point at (a unit, a scope, a sub-item, a law)
--     outside it. Counts are reported; the rule is asserted.
    ,(SELECT count(*) FROM provision_reference)                                          AS link_refs
    ,(SELECT count(*) FROM provision_definition)                                         AS link_defs
    -- set differences (hashed once), not per-row NOT EXISTS against the release views: that form ran 30+ minutes
    ,(SELECT count(*) FROM (SELECT id FROM v_release_provision_version
                            EXCEPT SELECT version_id FROM provision_link_state) x)            AS link_unread
    ,(SELECT count(*) FROM (SELECT version_id FROM provision_link_state
                            UNION SELECT src_version_id FROM provision_reference
                            UNION SELECT version_id FROM provision_definition
                            EXCEPT SELECT id FROM v_release_provision_version) x)              AS link_outside_release
    ,(SELECT count(*) FROM (SELECT dst_unit_id FROM provision_reference WHERE dst_unit_id IS NOT NULL
                            UNION SELECT u FROM provision_definition,
                                         unnest(continuation || unit_id || scope_provision_id) u WHERE u IS NOT NULL
                            EXCEPT SELECT id FROM v_release_provision) x)
     + (SELECT count(*) FROM (SELECT dst_instrument_id FROM provision_reference WHERE dst_instrument_id IS NOT NULL
                              EXCEPT SELECT id FROM v_release_instrument) x)                 AS link_dst_outside
    ,(SELECT count(*) FROM (SELECT linker FROM provision_link_state UNION SELECT linker FROM provision_reference
                            UNION SELECT linker FROM provision_definition) l)              AS linkers
-- <<< A23 measures
-- >>> A24 measures: every court, superintendence, jurisdiction and authority record (0118, D-116) rests on words that
--     are still printed in a released version of the unit it names. A replay that changes those words fails here.
    ,(SELECT count(*) FROM v_court_record_source)                                       AS court_records
    ,(SELECT count(*) FROM v_court_record_source s WHERE NOT s.found)                   AS court_records_unfound
-- <<< A24 measures
-- >>> A25 measures: the judgment ladder (0119, D-118, D-123) -- every file read, every parsed reading one released
--     judgment with a body, nothing released dated after today
    ,(SELECT count(DISTINCT s.sha256) FROM judgment_source s
       WHERE NOT EXISTS (SELECT 1 FROM judgment_document d WHERE d.sha256 = s.sha256 AND d.is_active))  AS jsrc_unread
    ,(SELECT count(*) FROM judgment_document d WHERE d.is_active AND d.outcome = 'parsed'
       AND (SELECT count(*) FROM judgment j WHERE j.document_id = d.id AND j.is_active) <> 1)          AS jdoc_not_one
    ,(SELECT count(*) FROM judgment j WHERE j.is_active
       AND NOT EXISTS (SELECT 1 FROM judgment_document d WHERE d.id = j.document_id AND d.is_active
                                                          AND d.outcome = 'parsed'))                   AS j_orphan
    ,(SELECT count(*) FROM v_release_judgment j
       WHERE NOT EXISTS (SELECT 1 FROM judgment_paragraph p WHERE p.judgment_id = j.id
                                                             AND p.decided_on = j.decided_on AND p.kind = 'body')
          OR j.decided_on > current_date)                                                              AS j_bodyless
    ,(SELECT count(*) FROM v_release_judgment)                                                         AS j_released
    -- an undated judgment (0122, D-124): its latest-possible day is the archive's first observation of its bytes,
    -- never an invented date, and no link of it claims the version the court read
    ,(SELECT count(*) FROM v_release_judgment j WHERE j.decided_on_basis = 'undated')                  AS j_undated
    ,(SELECT count(*) FROM v_release_judgment j JOIN judgment_document d ON d.id = j.document_id
       WHERE j.decided_on_basis = 'undated'
         AND j.decided_on IS DISTINCT FROM (SELECT min(s.observed_at)::date FROM judgment_source s
                                             WHERE s.sha256 = d.sha256))
     + (SELECT count(*) FROM judgment_statute_reference r JOIN judgment j ON j.id = r.judgment_id
                                                        AND j.decided_on = r.decided_on
         WHERE j.decided_on_basis = 'undated' AND (r.version_basis = 'dated' OR r.dst_version_id IS NOT NULL))
                                                                                                       AS j_undated_bad
-- <<< A25 measures
-- >>> A26 measures: judgment links (0119/0121, D-119) are exactly the release under one linker
    ,(SELECT count(*) FROM v_release_judgment j WHERE NOT EXISTS (
        SELECT 1 FROM judgment_link_state s WHERE s.judgment_id = j.id AND s.decided_on = j.decided_on))  AS jl_unlinked
    ,(SELECT count(*) FROM (SELECT judgment_id FROM judgment_statute_reference
                            UNION SELECT judgment_id FROM judgment_case_reference
                            EXCEPT SELECT id FROM v_release_judgment) x)                               AS jl_outside
    ,(SELECT count(*) FROM (SELECT dst_provision_id FROM judgment_statute_reference
                             WHERE dst_provision_id IS NOT NULL
                            UNION SELECT unnest(alternates) FROM judgment_statute_reference     -- linked copies, D-136
                            EXCEPT SELECT id FROM v_release_provision) x)                              AS jl_dst_outside
    ,(SELECT count(*) FROM judgment_statute_reference WHERE cardinality(alternates) > 0)               AS jl_with_copies
    ,(SELECT count(*) FROM (SELECT linker FROM judgment_link_state UNION SELECT linker FROM judgment_statute_reference
                            UNION SELECT linker FROM judgment_case_reference) l)                       AS jl_linkers
    ,(SELECT count(*) FROM judgment_statute_reference WHERE resolution = 'resolved')                   AS jl_resolved
    ,(SELECT count(*) FROM judgment_statute_reference)                                                 AS jl_refs
-- <<< A26 measures
-- >>> A27 measures: judgment chunks (0120, D-121) are exactly the released body and footnote paragraphs, each with
--     a vector of the active CPU generation, under one chunker
    ,(SELECT count(*) FROM judgment_chunk c WHERE NOT EXISTS (
        SELECT 1 FROM v_release_judgment j WHERE j.id = c.judgment_id AND j.decided_on = c.decided_on))  AS jc_outside
    ,(SELECT count(*) FROM v_release_judgment_paragraph p WHERE p.kind IN ('body', 'footnote')
       AND length(btrim(p.text)) > 0
       AND NOT EXISTS (SELECT 1 FROM judgment_chunk c WHERE c.paragraph_id = p.id AND c.decided_on = p.decided_on))
                                                                                                       AS jc_missing
    ,(SELECT count(*) FROM judgment_chunk c WHERE c.generation_id IS DISTINCT FROM (
        SELECT g.id FROM embedding_generation g WHERE g.active AND g.storage = 'chunk.embedding'))     AS jc_foreign
    ,(SELECT count(DISTINCT chunker) FROM judgment_chunk)                                              AS jc_chunkers
    ,(SELECT count(*) FROM judgment_chunk)                                                             AS jc_chunks
-- <<< A27 measures
-- >>> A28 measures: the case records (0123, D-125) are exactly the release under one builder: every released
--     judgment read once, a lead case exactly when it was placed in one, relations only within a case, and every
--     case citation pointing at a held case
    ,(SELECT count(*) FROM v_release_judgment j WHERE NOT EXISTS (
        SELECT 1 FROM judgment_case_state s WHERE s.judgment_id = j.id AND s.decided_on = j.decided_on))  AS jk_unread
    ,(SELECT count(*) FROM (SELECT judgment_id, decided_on FROM judgment_case_state
                            UNION SELECT judgment_id, decided_on FROM judgment_case
                            UNION SELECT judgment_id, decided_on FROM judgment_relation
                            UNION SELECT other_judgment_id, other_decided_on FROM judgment_relation
                             WHERE other_judgment_id IS NOT NULL
                            EXCEPT SELECT id, decided_on FROM v_release_judgment) x)                   AS jk_outside
    ,(SELECT count(*) FROM judgment_case_state s
       WHERE (s.outcome = 'grouped') <> EXISTS (SELECT 1 FROM judgment_case c WHERE c.judgment_id = s.judgment_id
                                                  AND c.decided_on = s.decided_on AND c.role = 'lead'))
     + (SELECT count(*) FROM judicial_case k WHERE NOT EXISTS (
          SELECT 1 FROM judgment_case c WHERE c.case_key = k.case_key))                              AS jk_lead_bad
    ,(SELECT count(*) FROM judgment_relation r
       WHERE NOT EXISTS (SELECT 1 FROM judgment_case c WHERE c.judgment_id = r.judgment_id
                           AND c.decided_on = r.decided_on AND c.case_key = r.case_key)
          OR (r.other_judgment_id IS NOT NULL AND NOT EXISTS (
                SELECT 1 FROM judgment_case c WHERE c.judgment_id = r.other_judgment_id
                   AND c.decided_on = r.other_decided_on AND c.case_key = r.case_key))
          OR (r.relation = 'reasons_for' AND r.short_order_on > r.decided_on AND EXISTS (
                SELECT 1 FROM judgment j WHERE j.id = r.judgment_id AND j.decided_on = r.decided_on
                   AND j.decided_on_basis <> 'undated'))
          OR (r.relation = 'copy_of' AND EXISTS (
                SELECT 1 FROM judgment_relation x WHERE x.judgment_id = r.other_judgment_id
                   AND x.decided_on = r.other_decided_on AND x.relation = 'copy_of'))
          OR (r.relation = 'copy_of' AND r.decided_on <> r.other_decided_on AND NOT EXISTS (
                SELECT 1 FROM judgment j WHERE j.id IN (r.judgment_id, r.other_judgment_id)
                   AND j.decided_on_basis = 'undated')))                                               AS jk_rel_bad
    ,(SELECT count(*) FROM judgment_case_reference r WHERE r.dst_case_key IS NOT NULL
         AND NOT EXISTS (SELECT 1 FROM judicial_case k WHERE k.case_key = r.dst_case_key))           AS jk_ref_dangling
    ,(SELECT count(*) FROM (SELECT builder FROM judicial_case UNION SELECT builder FROM judgment_case
                            UNION SELECT builder FROM judgment_case_state
                            UNION SELECT builder FROM judgment_relation) b)                            AS jk_builders
    ,(SELECT count(*) FROM judicial_case)                                                              AS jk_cases
    ,(SELECT count(*) FROM judgment_case_state WHERE outcome <> 'grouped')                             AS jk_ungrouped
    ,(SELECT count(*) FROM judgment_case_state WHERE header_differs)                                   AS jk_header_differs
    ,(SELECT count(*) FROM judgment_relation WHERE relation = 'reasons_for')                           AS jk_reasons
    ,(SELECT count(*) FROM judgment_relation WHERE relation = 'copy_of')                               AS jk_copies
    ,(SELECT count(*) FROM judgment_case_reference WHERE dst_case_key IS NOT NULL
                                                     AND resolution = 'resolved')                      AS jk_refs_resolved
-- <<< A28 measures
-- >>> A29 measures: names withheld in sensitive judgments (0128-0129, D-131): every released judgment decided once,
--     redacted exactly when a category marks it, no withheld name in the line shown, every recorded basis still printed
    ,(SELECT count(*) FROM v_release_judgment j WHERE NOT EXISTS (
        SELECT 1 FROM judgment_display d WHERE d.judgment_id = j.id AND d.decided_on = j.decided_on))   AS jv_unread
    ,(SELECT count(*) FROM (SELECT judgment_id, decided_on FROM judgment_display
                            UNION SELECT judgment_id, decided_on FROM judgment_sensitivity
                            EXCEPT SELECT id, decided_on FROM v_release_judgment) x)                   AS jv_outside
    ,(SELECT count(*) FROM judgment_display d
       WHERE d.redacted <> EXISTS (SELECT 1 FROM judgment_sensitivity s WHERE s.judgment_id = d.judgment_id
                                                                            AND s.decided_on = d.decided_on))
                                                                                                       AS jv_mismatch
    ,(SELECT count(*) FROM judgment_display d
       WHERE d.redacted AND d.parties_display IS NOT NULL
         AND EXISTS (SELECT 1 FROM unnest(d.names_withheld) n
                      WHERE length(n) >= 3 AND position(lower(n) IN lower(d.parties_display)) > 0))  AS jv_leak
    ,(SELECT count(*) FROM sensitive_category_source s
       WHERE NOT law_unit_quote_found(s.source_observation_id, s.source_expression_ordinal, s.source_unit,
                                      s.source_quote))
     + (SELECT count(*) FROM sensitive_category c WHERE c.basis_kind <> 'product_policy' AND NOT EXISTS (
          SELECT 1 FROM sensitive_category_source s WHERE s.category = c.code AND s.role = 'protects'))
                                                                                                       AS jv_basis_bad
    ,(SELECT count(*) FROM (SELECT builder FROM judgment_display UNION SELECT builder FROM judgment_sensitivity) b)
                                                                                                       AS jv_builders
    ,(SELECT count(*) FROM judgment_display WHERE redacted)                                           AS jv_redacted
    ,(SELECT coalesce(sum(cardinality(names_withheld)), 0) FROM judgment_display)                     AS jv_names
-- <<< A29 measures
-- >>> A30 measures: reviewed law aliases (0130, D-134): each names one held law under its recorded title, each
--     evidence passage is a released paragraph printing it, and no citation printing an active alias is left unheld
    ,(SELECT count(*) FROM law_alias a WHERE a.withdrawn_at IS NULL AND (
        (SELECT count(*) FROM instrument i WHERE i.document_id = a.document_id AND i.is_active
                                              AND i.duplicate_of IS NULL) <> 1
        OR NOT EXISTS (SELECT 1 FROM instrument i WHERE i.document_id = a.document_id AND i.is_active
                         AND i.duplicate_of IS NULL AND i.jurisdiction::text = a.jurisdiction
                         AND coalesce(nullif(i.display_title, ''), i.short_title) = a.title_words)))
                                                                                                       AS al_target_bad
    ,(SELECT count(*) FROM law_alias a, jsonb_array_elements(a.evidence) e
       WHERE a.withdrawn_at IS NULL AND NOT EXISTS (
         SELECT 1 FROM v_release_judgment_paragraph p
          WHERE p.id = (e->>'paragraph_id')::uuid AND p.decided_on = (e->>'decided_on')::date
            AND position(e->>'raw' IN p.text) > 0))                                                   AS al_evidence_bad
    ,(SELECT count(*) FROM judgment_statute_reference r
       WHERE r.resolution = 'law_not_held' AND r.law_printed IS NOT NULL
         AND regexp_replace(btrim(regexp_replace(regexp_replace(lower(r.law_printed),
               '[‘’“”''"]', '', 'g'), '[^a-z0-9]+', ' ', 'g')), '^(the )+', '')
             IN (SELECT alias_key FROM law_alias WHERE withdrawn_at IS NULL))                         AS al_unapplied
    ,(SELECT count(*) FROM law_alias WHERE withdrawn_at IS NULL)                                       AS al_active
    ,(SELECT count(*) FROM judgment_statute_reference r
       WHERE r.resolution = 'resolved'
         AND r.alias IN (SELECT alias_key FROM law_alias WHERE withdrawn_at IS NULL))                 AS al_resolved
-- <<< A30 measures
-- >>> A31 measures: a judgment agrees with its own case line (D-138): its case number and year are its case key's
--     reading, and no date is taken that is before the year its case was filed
    ,(SELECT count(*) FROM judgment_case_state s
       WHERE s.header_differs AND EXISTS (SELECT 1 FROM v_release_judgment j
                                           WHERE j.id = s.judgment_id AND j.decided_on = s.decided_on))
                                                                                                       AS jn_differs
    ,(SELECT count(*) FROM v_release_judgment j
       WHERE j.decided_on_basis <> 'undated' AND j.case_year BETWEEN 1947 AND extract(year FROM now())
         AND extract(year FROM j.decided_on) < j.case_year)                                           AS jn_before_case
    ,(SELECT count(*) FROM v_release_judgment WHERE decided_on_basis = 'undated')                     AS jn_undated
-- <<< A31 measures
-- >>> A32 measures: the law-report index (0139, D-150) is exactly the release under one builder: every row names a
--     released judgment and a recorded case, and every citation names one case
    ,(SELECT count(*) FROM reporter_citation r WHERE NOT EXISTS (
        SELECT 1 FROM v_release_judgment j WHERE j.id = r.judgment_id AND j.decided_on = r.decided_on)) AS rc_outside
    ,(SELECT count(*) FROM reporter_citation r
       WHERE r.case_key IS NOT NULL AND NOT EXISTS (SELECT 1 FROM judicial_case c WHERE c.case_key = r.case_key))
                                                                                                       AS rc_case_bad
    ,(SELECT count(*) FROM (SELECT series, year, court, page FROM reporter_citation
                             GROUP BY 1, 2, 3, 4 HAVING count(DISTINCT case_key) > 1) x)               AS rc_two_cases
    ,(SELECT count(DISTINCT builder) FROM reporter_citation)                                           AS rc_builders
    ,(SELECT count(DISTINCT (series, year, court, page)) FROM reporter_citation)                       AS rc_citations
    ,(SELECT count(*) FROM judgment_case_reference
       WHERE reporter_series IS NOT NULL AND resolution IN ('resolved', 'own_case'))                   AS rc_linked
-- <<< A32 measures
-- >>> A33 measures: the judgment chunks' GPU vectors (0141, D-158) are the active GPU generation's, one per chunk; once
--     the table holds any row, every judgment chunk has one (a re-read or landing is a top-up, as A22 for statutes)
    ,(SELECT count(*) FROM judgment_chunk_embedding_gpu)                                               AS jg_rows
    ,(SELECT count(*) FROM judgment_chunk c WHERE NOT EXISTS (
        SELECT 1 FROM judgment_chunk_embedding_gpu e WHERE e.chunk_id = c.id))                         AS jg_missing
    ,(SELECT count(*) FROM judgment_chunk_embedding_gpu e WHERE NOT EXISTS (
        SELECT 1 FROM embedding_generation g WHERE g.id = e.generation_id AND g.active
           AND g.encoder_device = 'gpu'))                                                              AS jg_other_gen
-- <<< A33 measures
-- >>> A34 measures: appeal-chain links (0143, D-159) are exactly the release under one builder: each lineage row of a
--     released judgment has one link row, none of another; a judgment below is a released decision of the case named
    ,(SELECT count(*) FROM judgment_lineage l
       JOIN v_release_judgment j ON j.id = l.upper_judgment_id AND j.decided_on = l.upper_decided_on
      WHERE NOT EXISTS (SELECT 1 FROM judgment_lineage_link k WHERE k.lineage_id = l.id))             AS lk_missing
    ,(SELECT count(*) FROM judgment_lineage_link k WHERE NOT EXISTS (
        SELECT 1 FROM v_release_judgment j WHERE j.id = k.upper_judgment_id AND j.decided_on = k.upper_decided_on))
                                                                                                       AS lk_outside
    ,(SELECT count(*) FROM judgment_lineage_link k WHERE k.lower_judgment_id IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM judgment_case c JOIN v_release_judgment j ON j.id = c.judgment_id AND j.decided_on = c.decided_on
         WHERE c.judgment_id = k.lower_judgment_id AND c.case_key = k.lower_case_key))                AS lk_lower_bad
    ,(SELECT count(DISTINCT builder) FROM judgment_lineage_link)                                       AS lk_builders
    ,(SELECT count(*) FROM judgment_lineage_link WHERE resolution = 'resolved')                        AS lk_resolved
    ,(SELECT count(*) FROM judgment_lineage_link WHERE resolution = 'case_held')                       AS lk_case_held
    ,(SELECT count(*) FROM judgment_recorded_outcome o WHERE NOT EXISTS (
        SELECT 1 FROM v_release_judgment j WHERE j.id = o.judgment_id AND j.decided_on = o.decided_on))
                                                                                                       AS lk_record_outside
    ,(SELECT count(*) FROM judgment_recorded_outcome)                                                  AS lk_recorded
-- <<< A34 measures
-- >>> A35 measures: case treatments (0145, D-160) are exactly over the release's resolved case citations, each row's
--     review status the latest review of its key, under one builder
    ,(SELECT count(*) FROM case_treatment t WHERE NOT EXISTS (
        SELECT 1 FROM judgment_case_reference r
          JOIN v_release_judgment j ON j.id = r.judgment_id AND j.decided_on = r.decided_on
         WHERE r.paragraph_id = t.paragraph_id AND r.char_start = t.cite_start AND r.dst_case_key = t.dst_case_key
           AND r.resolution = 'resolved'))                                                             AS ct_outside
    ,(SELECT count(*) FROM case_treatment t
       WHERE t.review_status <> coalesce((SELECT v.decision FROM case_treatment_review v
                                           WHERE v.review_key = t.review_key ORDER BY v.reviewed_at DESC LIMIT 1),
                                         'machine_candidate'))                                         AS ct_status_stale
    ,(SELECT count(DISTINCT builder) FROM case_treatment)                                              AS ct_builders
    ,(SELECT count(*) FROM case_treatment)                                                             AS ct_rows
    ,(SELECT count(*) FROM case_treatment WHERE treatment IN ('overruled', 'per_incuriam', 'disapproved')
         AND review_status <> 'lawyer_verified')                                                       AS ct_negative_pending
-- <<< A35 measures
-- >>> A36 measures: judicial invalidation (0146, D-161): candidates are over the release's resolved statute
--     citations; the serving snapshot is exactly the latest verified, whole-unit reviews (nothing else changes serving)
    ,(SELECT count(*) FROM judicial_invalidation_candidate c WHERE NOT EXISTS (
        SELECT 1 FROM v_release_judgment j WHERE j.id = c.judgment_id AND j.decided_on = c.decided_on)) AS ji_outside
    ,(SELECT count(*) FROM (SELECT provision_id FROM mv_provision_invalidation
                            EXCEPT SELECT provision_id FROM v_judicial_invalidation_verified
                                    WHERE decision = 'lawyer_verified' AND extent = 'whole') x)
     + (SELECT count(*) FROM (SELECT provision_id FROM v_judicial_invalidation_verified
                               WHERE decision = 'lawyer_verified' AND extent = 'whole'
                              EXCEPT SELECT provision_id FROM mv_provision_invalidation) y)            AS ji_stale
    ,(SELECT count(DISTINCT builder) FROM judicial_invalidation_candidate)                             AS ji_builders
    ,(SELECT count(*) FROM judicial_invalidation_candidate)                                            AS ji_candidates
    ,(SELECT count(*) FROM mv_provision_invalidation)                                                  AS ji_serving
-- <<< A36 measures
-- >>> A37 measures: facets (0147, D-163): every value is in the vocabulary of its version, over released laws and
--     judgments only, under one builder
    ,(SELECT count(*) FROM instrument_facet f JOIN taxonomy_version t ON t.facet = f.facet AND t.version = f.taxonomy_ver
       WHERE NOT (t.vocabulary ? f.value))
     + (SELECT count(*) FROM judgment_subject s JOIN taxonomy_version t
          ON t.facet = s.facet AND t.version = s.taxonomy_ver WHERE NOT (t.vocabulary ? s.value))       AS fc_bad_value
    ,(SELECT count(*) FROM instrument_facet f WHERE NOT EXISTS (
        SELECT 1 FROM v_release_instrument i WHERE i.id = f.instrument_id))
     + (SELECT count(*) FROM judgment_subject s WHERE NOT EXISTS (
        SELECT 1 FROM v_release_judgment j WHERE j.id = s.judgment_id AND j.decided_on = s.decided_on))  AS fc_outside
    ,(SELECT count(DISTINCT builder) FROM (SELECT builder FROM instrument_facet
                                           UNION SELECT builder FROM judgment_subject) b)               AS fc_builders
    ,(SELECT count(DISTINCT instrument_id) FROM instrument_facet WHERE facet = 'subject_matter')      AS fc_laws
    ,(SELECT count(DISTINCT judgment_id) FROM judgment_subject)                                        AS fc_judgments
-- <<< A37 measures
-- >>> A38 measures (D-482): names and candidates read from judgments point at provisions still held. A replay gives a law new
--     ids; on 2 Jan 19 of 26 court names were left on retired ones and "pre-arrest bail" stopped finding CrPC s.498
    ,(SELECT count(*) FROM provision_court_name)                                                       AS cn_names
    ,(SELECT count(*) FROM provision_court_name n JOIN provision p ON p.id = n.provision_id WHERE NOT p.is_active)
     + (SELECT count(*) FROM judicial_invalidation_candidate c JOIN provision p ON p.id = c.provision_id
         WHERE NOT p.is_active)                                                                        AS cn_retired
    ,(SELECT count(DISTINCT builder) FROM provision_court_name)                                        AS cn_builders
-- <<< A38 measures
-- >>> A39 measures (D-497): a section a province changed for itself is still a held one, and the change is that province's
    ,(SELECT count(*) FROM v_provision_area_amendment_current)                                  AS aa_rows
    ,(SELECT count(DISTINCT amended_instrument_id) FROM v_provision_area_amendment_current)     AS aa_laws
    ,(SELECT count(*) FROM (SELECT DISTINCT ON (amended_observation_id, amended_expression_ordinal, amended_relative_path, territory,
                                             amending_observation_id, amending_expression_ordinal, amending_relative_path, effect) id, assertion
                           FROM provision_area_amendment
                          ORDER BY amended_observation_id, amended_expression_ordinal, amended_relative_path, territory, amending_observation_id,
                                   amending_expression_ordinal, amending_relative_path, effect, recorded_at DESC, id DESC) l
    WHERE l.assertion = 'recorded' AND (SELECT count(*) FROM v_provision_area_amendment_current c WHERE c.id = l.id) <> 1) AS aa_unresolved
    ,(SELECT count(*) FROM v_provision_area_amendment_current c JOIN instrument a ON a.id = c.amended_instrument_id
                                                             JOIN instrument b ON b.id = c.amending_instrument_id
    WHERE a.jurisdiction <> 'fed' OR b.jurisdiction::text <> c.territory OR b.kind <> 'act') AS aa_inconsistent
-- <<< A39 measures
)
SELECT * FROM (
  SELECT 'C1' AS id, 'every acquired file becomes a blob'      AS criterion,
         landed_unstored||' unstored / '||blob_unsourced||' unsourced' AS measured,
         '0 / 0' AS expected,
         CASE WHEN landed_unstored=0 AND blob_unsourced=0 AND blobs=landed_sha
              THEN 'PASS' ELSE 'FAIL' END AS result FROM m
  UNION ALL SELECT 'C2','every blob is read', blobs_unread::text,'0',
         CASE WHEN blobs_unread=0 THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'C3','no document silently unsegmented', doc_no_reason::text,'0',
         CASE WHEN doc_no_reason=0 THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'C4','EVERY text block accounted for', blocks_unaccounted::text,'0',
         CASE WHEN blocks_unaccounted=0 THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'C5','EVERY character reachable', chars_unassigned::text,'0',
         CASE WHEN chars_unassigned=0 THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'C6','every provision has text, children or a block',
         prov_no_text::text,'0',
         CASE WHEN prov_no_text=0 THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'C8','unstructured text is named, not dropped',
         unstructured||' blocks in '||unstructured_docs||' docs, '||
         unstructured_unexplained||' unexplained', '0 unexplained',
         CASE WHEN unstructured_unexplained=0 THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'C7','failures are never silent', silent_failures::text,'0',
         CASE WHEN silent_failures=0 THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'A3','no invented provisions', invented::text,'0',
         CASE WHEN invented=0 THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'A4','page anchors inside the document', bad_pages::text,'0',
         CASE WHEN bad_pages=0 THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'A5','contents agreement (median; pending gaps reported)',
         toc_median||'; '||toc_pending||' pending','>= 0.95; queue reported',
         CASE WHEN toc_median >= 0.95 THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'A9','contents entries retain exact source anchors',
         toc_bad_source::text,'0',
         CASE WHEN toc_bad_source=0 THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'A10','contents entries resolve to law, not apparatus',
         toc_links_apparatus::text,'0',
         CASE WHEN toc_links_apparatus=0 THEN 'PASS' ELSE 'FAIL' END FROM m
  -- A11 asserts the rule and reports the number, and the number comes from the
  -- census, never from here. Three states, three answers, because a cached
  -- measurement can be wrong in two different ways before it is wrong about
  -- the corpus:
  --   no census        -- nothing has been measured. Not a pass.
  --   stale census     -- measured, but for a provision population that has
  --                      since changed. The count is still printed, with the
  --                      date it was taken, because hiding it helps nobody --
  --                      but it is labelled and it does not pass.
  --   fresh census     -- the census read exactly this population. Threshold 0:
  --                      a non-zero threshold here would have to mean "this
  --                      many citations may name the wrong provision", and
  --                      there is no number of those that is correct.
  -- The status word says which. 'FAIL (stale)' is deliberately not 'FAIL':
  -- a reader must be able to tell a corpus defect from an unmeasured corpus,
  -- and the release check below fails on anything that is not 'PASS'.
  UNION ALL SELECT 'A11','provision headings are the name the source prints',
         CASE WHEN heading_census_absent THEN 'no census recorded'
              WHEN heading_census_stale THEN
                   heading_not_own||' in '||heading_not_own_docs||
                   ' docs, measured '||coalesce(heading_census_at,'?')||
                   ' against a corpus that has since changed'
              ELSE heading_not_own||' in '||heading_not_own_docs||
                   ' docs; '||heading_variants||' spelling variants' END,
         '0; census fresh',
         CASE WHEN heading_census_absent THEN 'FAIL (no census)'
              WHEN heading_census_stale  THEN 'FAIL (stale)'
              WHEN heading_not_own = 0   THEN 'PASS'
              ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'A7','as-at query returns the corpus',
         (versions - not_operative)||' / '||versions||'; '||historical_versions||
         ' historical (A13)', 'all current',
         CASE WHEN not_operative=0 THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'A8','OCR blocks carry a confidence', ocr_no_conf::text,'0',
         CASE WHEN ocr_no_conf=0 THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'Q1','OCR quality evidence complete and accepted',
         ocr_verify_recorded||' / '||ocr_verify_expected||'; '||ocr_review||' review',
         'complete; 0 review',
         CASE WHEN ocr_verify_recorded=ocr_verify_expected AND ocr_review=0
              THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'Q2','word-order evidence complete and accepted',
         order_verify_recorded||' / '||order_verify_expected||'; '||order_review||
         ' unresolved',
         'complete; 0 review',
         CASE WHEN order_verify_recorded=order_verify_expected AND order_review=0
              THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'Q3','text plausibility evidence complete and accepted',
         text_verify_recorded||' / '||text_verify_expected||'; '||text_review||' review',
         'complete; 0 review',
         CASE WHEN text_verify_recorded=text_verify_expected AND text_review=0
              THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'S1','no orphan provisions', orphans::text,'0',
         CASE WHEN orphans=0 THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'S2','no tree spans two instruments', cross_inst::text,'0',
         CASE WHEN cross_inst=0 THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'S3','every path unique', dup_paths::text,'0',
         CASE WHEN dup_paths=0 THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'S4','reading order dense and monotonic', order_gaps::text,'0',
         CASE WHEN order_gaps=0 THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'S5','page rows match page count', page_mismatch::text,'0',
         CASE WHEN page_mismatch=0 THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'S6','no sibling sections share one citation label',
         dup_labels||' labels in '||dup_instruments||' instruments','0',
         CASE WHEN dup_labels=0 THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'S7','automatic repeated-label demotions adjudicated',
         demoted_labels||' pending units in '||demoted_instruments||
         ' observations; '||structural_itemization_mismatches||' itemization mismatches',
         '0 pending; 0 mismatches',
         CASE WHEN demoted_labels=0 AND structural_itemization_mismatches=0
              THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'S8','approved source corrections applied exactly once',
         patch_mismatches::text,'0 mismatched observations',
         CASE WHEN patch_mismatches=0 THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'S9','ancestor closure contains real provision nodes only',
         ancestor_recorded||' / '||ancestor_expected||'; '||ancestor_missing||
         ' missing; '||ancestor_extra||' extra; '||ancestor_stale||' stale',
         'exact; 0 missing / extra / stale',
         CASE WHEN ancestor_recorded=ancestor_expected AND ancestor_missing=0
                   AND ancestor_extra=0 AND ancestor_stale=0
              THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'S10','multi-instrument boundaries resolved and materialized',
         boundary_candidates||' pending boundaries in '||boundary_observations||' observations',
         '0 pending',
         CASE WHEN boundary_candidates=0 THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'C9','a partial, same-text or non-authoritative copy is never published beside its canonical',
         incomplete_unflagged||' partial unflagged; '||same_text_unflagged||
         ' same-text unflagged; '||non_authoritative_unflagged||
         ' non-authoritative unflagged; '||duplicate_chains||' duplicate chains; '||
         incomplete_open||' with no complete copy (reported)',
         '0 / 0 / 0 / 0; open queue reported',
         CASE WHEN incomplete_unflagged=0 AND same_text_unflagged=0
                   AND non_authoritative_unflagged=0 AND duplicate_chains=0
              THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'A12','every undated instrument carries the owner''s undated answer',
         undated||' undated (reported); '||undated_unowned||' without the owner''s answer',
         '0 without; count reported',
         CASE WHEN undated_unowned=0 THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'A13','a historical text is bounded, closed, owned and points at current law',
         historical||' historical (reported); '||bounded_unowned||' bounded unowned; '||
         historical_outside||' outside window; '||historical_open||' open; '||
         historical_target_unresolved||' unresolved; '||historical_overlaps||' overlapping',
         '0 / 0 / 0 / 0 / 0; count reported',
         CASE WHEN bounded_unowned=0 AND historical_outside=0 AND historical_open=0
                   AND historical_target_unresolved=0 AND historical_overlaps=0
              THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'A14','a repealed status is a statutory repeal the corpus prints, and every one is reflected',
         repeal_standing||' repealed by a held Act, '||repeal_dated||' dated (reported); '||repeal_unreflected||' unreflected; '||
         repeal_unevidenced||' without evidence',
         '0 / 0; count reported',
         CASE WHEN repeal_unreflected=0 AND repeal_unevidenced=0 THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'A15','instrument names, numbers, dates, language and in-force status are recorded evidence, and every one is reflected',
         coalesce(meta_standing,'none')||' standing (reported); '||meta_unreflected||' unreflected; '||
         meta_unevidenced||' without evidence',
         '0 / 0; counts reported',
         CASE WHEN meta_unreflected=0 AND meta_unevidenced=0 THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'A16','the serving snapshot operative_provision reads matches the live derivation',
         serving_laws||' laws served from the snapshot (reported); '||serving_stale||' differ from live',
         '0 differ; count reported',
         CASE WHEN serving_stale=0 THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'A17','where a law runs is read from its own text, consistently',
         extent_clauses||' extent clauses, '||territorial_repeals||' territorial repeals (reported); '||
         territory_inconsistent||' inconsistent', '0 inconsistent; counts reported',
         CASE WHEN territory_inconsistent=0 THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'A18','a partial repeal, or a unit a whole repeal excepts, is a unit the repealing law names, served as one',
         partial_units||' repealed units in '||partial_laws||' laws, '||survival_units||' excepted units (reported); '||
         partial_unresolved||' unresolved; '||partial_inconsistent||' territory inconsistent; '||
         partial_stale||' snapshot rows differ; '||survival_bad||' excepted-unit rows unresolved or stale',
         '0 / 0 / 0 / 0; counts reported',
         CASE WHEN partial_unresolved=0 AND partial_inconsistent=0 AND partial_stale=0 AND survival_bad=0
              THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'A19','the boundary evidence every active expression manifest cites is held',
         boundary_cited||' citations (reported); '||boundary_missing||' missing', '0 missing; count reported',
         CASE WHEN boundary_missing=0 THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'A20','retrieval chunks are exactly the release, covering each version in order',
         chunks||' chunks over '||chunk_versions||' versions (reported); '||chunk_outside_release||' outside release; '||
         chunk_missing||' unchunked; '||chunk_spans_bad||' bad spans; '||chunkers||' chunker(s)',
         '0 / 0 / 0; one chunker',
         CASE WHEN chunk_outside_release=0 AND chunk_missing=0 AND chunk_spans_bad=0 AND chunkers<=1
              THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'A21','one embedding space in chunk.embedding: every chunk embedded by the active CPU generation (or none without one), in its own scope',
         emb_count||' vectors, model '||gen_model||' (reported); '||gen_active||' active; '||emb_wrong||
         ' chunks missing a vector or holding one with no generation; '||emb_chunker_differs||' from another chunker; '||
         emb_scope_wrong||' with a jurisdiction not their provision''s',
         '<= 1 active; 0 / 0 / 0; count reported',
         CASE WHEN gen_active<=1 AND emb_wrong=0 AND emb_chunker_differs=0 AND emb_scope_wrong=0
              THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'A22','one embedding space in chunk_embedding_gpu: every chunk embedded once by the active GPU generation (or the table empty without one), at its width, in its own scope',
         gpu_count||' vectors, model '||gpu_model||' (reported); '||gpu_active||' active; '||gpu_missing||
         ' chunks missing a vector; '||gpu_foreign||' of another generation; '||gpu_width_wrong||' width mismatch; '||
         gpu_chunker_differs||' from another chunker; '||gpu_scope_wrong||' with a jurisdiction not their chunk''s',
         '<= 1 active; 0 / 0 / 0 / 0 / 0; count reported',
         CASE WHEN gpu_active<=1 AND gpu_missing=0 AND gpu_foreign=0 AND gpu_width_wrong=0
                   AND gpu_chunker_differs=0 AND gpu_scope_wrong=0
              THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'A23','links are exactly the release: every released version read by one linker, nothing outside it',
         link_refs||' references, '||link_defs||' definitions (reported); '||link_unread||' versions unread; '||
         link_outside_release||' rows outside release; '||link_dst_outside||' pointing outside it; '||linkers||
         ' linker(s)',
         '0 / 0 / 0; one linker',
         CASE WHEN link_unread=0 AND link_outside_release=0 AND link_dst_outside=0 AND linkers<=1
              THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'A24','court and authority records rest on words printed in a released law',
         court_records||' records (reported); '||court_records_unfound||' whose words are not found',
         '0',
         CASE WHEN court_records_unfound=0 THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'A25','every judgment file read; every parsed reading one released judgment with a body',
         j_released||' released (reported); '||jsrc_unread||' files unread; '||jdoc_not_one||' parsed readings without '
         ||'exactly one judgment; '||j_orphan||' judgments of no parsed reading; '||j_bodyless||' bodyless or future; '
         ||j_undated||' undated (reported), '||j_undated_bad||' with an invented bound or a claimed version',
         '0 / 0 / 0 / 0 / 0',
         CASE WHEN jsrc_unread=0 AND jdoc_not_one=0 AND j_orphan=0 AND j_bodyless=0 AND j_undated_bad=0
              THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'A26','judgment links are exactly the release under one linker',
         jl_resolved||' of '||jl_refs||' statute citations resolved, '||jl_with_copies||' also linked to another copy '
         ||'(reported); '||jl_unlinked||' judgments unlinked; '
         ||jl_outside||' rows outside the release; '||jl_dst_outside||' pointing at unreleased law; '||jl_linkers||
         ' linker(s)',
         '0 / 0 / 0; one linker',
         CASE WHEN jl_unlinked=0 AND jl_outside=0 AND jl_dst_outside=0 AND jl_linkers<=1 THEN 'PASS' ELSE 'FAIL' END
    FROM m
  UNION ALL SELECT 'A27','judgment chunks are exactly the released paragraphs, in the CPU generation',
         jc_chunks||' chunks (reported); '||jc_outside||' outside the release; '||jc_missing||' paragraphs unchunked; '
         ||jc_foreign||' not of the active CPU generation; '||jc_chunkers||' chunker(s)',
         '0 / 0 / 0; one chunker',
         CASE WHEN jc_outside=0 AND jc_missing=0 AND jc_foreign=0 AND jc_chunkers<=1 THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'A28','case records are exactly the release under one builder',
         jk_cases||' cases, '||jk_ungrouped||' judgments not placed, '||jk_header_differs||' header readings differing, '
         ||jk_reasons||' reasons statements, '||jk_copies||' copies, '||jk_refs_resolved||' case citations resolved '
         ||'(reported); '||jk_unread||' judgments unread; '||jk_outside||' rows outside the release; '||jk_lead_bad
         ||' lead or case rows wrong; '||jk_rel_bad||' relations outside their case or rule; '||jk_ref_dangling
         ||' citations to no case; '||jk_builders||' builder(s)',
         '0 / 0 / 0 / 0 / 0; one builder',
         CASE WHEN jk_unread=0 AND jk_outside=0 AND jk_lead_bad=0 AND jk_rel_bad=0 AND jk_ref_dangling=0
                   AND jk_builders<=1 THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'A29','names are withheld in sensitive judgments, on a recorded basis',
         jv_redacted||' judgments with names withheld, '||jv_names||' names (reported); '||jv_unread
         ||' judgments not decided; '||jv_outside||' rows outside the release; '||jv_mismatch
         ||' redacted without a category or the reverse; '||jv_leak||' withheld names in the line shown; '
         ||jv_basis_bad||' bases not printed or missing; '||jv_builders||' builder(s)',
         '0 / 0 / 0 / 0 / 0; one builder',
         CASE WHEN jv_unread=0 AND jv_outside=0 AND jv_mismatch=0 AND jv_leak=0 AND jv_basis_bad=0 AND jv_builders<=1
              THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'A30','law aliases name one held law each, from read evidence, and are applied',
         al_active||' reviewed aliases, '||al_resolved||' citations resolved through them (reported); '
         ||al_target_bad||' not naming one held law by its title; '||al_evidence_bad||' evidence passages not printed; '
         ||al_unapplied||' citations of an alias left unheld',
         '0 / 0 / 0',
         CASE WHEN al_target_bad=0 AND al_evidence_bad=0 AND al_unapplied=0 THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'A31','a judgment agrees with its own case line: case number, year and date',
         jn_undated||' judgments released undated (reported); '||jn_differs
         ||' case numbers or years differing from their case key; '||jn_before_case
         ||' dated before their case year',
         '0 / 0',
         CASE WHEN jn_differs=0 AND jn_before_case=0 THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'A32','the law-report index is exactly the release: each citation one case, under one builder',
         rc_citations||' reporter citations indexed, '||rc_linked||' citing references resolved through them '
         ||'(reported); '||rc_outside||' rows outside the release; '||rc_case_bad||' naming no recorded case; '
         ||rc_two_cases||' citations naming two cases; '||rc_builders||' builder(s)',
         '0 / 0 / 0; one builder',
         CASE WHEN rc_outside=0 AND rc_case_bad=0 AND rc_two_cases=0 AND rc_builders<=1 THEN 'PASS' ELSE 'FAIL' END
    FROM m
  UNION ALL SELECT 'A33','judgment chunks in the GPU space: the active GPU generation, every chunk once the table is filled',
         jg_rows||' judgment vectors (reported); '
         ||CASE WHEN jg_rows=0 THEN jg_missing||' chunks not yet embedded (the table is empty)'
                ELSE jg_missing||' chunks lacking a vector' END
         ||'; '||jg_other_gen||' of another generation',
         'empty, or 0 lacking; 0 other',
         CASE WHEN jg_other_gen=0 AND (jg_rows=0 OR jg_missing=0) THEN 'PASS' ELSE 'FAIL' END
    FROM m
  UNION ALL SELECT 'A34','appeal chains are linked exactly over the release, each judgment below a decision of its case',
         lk_resolved||' linked to the judgment below, '||lk_case_held||' to its case only, '||lk_recorded
         ||' outcomes recorded by the court below (reported); '
         ||lk_missing||' lineage rows unlinked; '||lk_outside||' rows outside the release; '||lk_lower_bad
         ||' judgments below not of the case named; '||lk_record_outside||' recorded outcomes outside the release; '
         ||lk_builders||' builder(s)',
         '0 / 0 / 0 / 0; one builder',
         CASE WHEN lk_missing=0 AND lk_outside=0 AND lk_lower_bad=0 AND lk_record_outside=0 AND lk_builders<=1
              THEN 'PASS' ELSE 'FAIL' END
    FROM m
  UNION ALL SELECT 'A35','case treatments are read over the release''s resolved citations, review status current',
         ct_rows||' treatments, '||ct_negative_pending||' negative awaiting review (reported); '||ct_outside
         ||' rows not over a released resolved citation; '||ct_status_stale||' with a stale review status; '
         ||ct_builders||' builder(s)',
         '0 / 0; one builder',
         CASE WHEN ct_outside=0 AND ct_status_stale=0 AND ct_builders<=1 THEN 'PASS' ELSE 'FAIL' END
    FROM m
  UNION ALL SELECT 'A36','struck-down provisions serve only from lawyer-verified whole-unit reviews',
         ji_candidates||' candidates, '||ji_serving||' verified units not served (reported); '||ji_outside
         ||' candidates outside the release; '||ji_stale||' snapshot rows differing from the verified reviews; '
         ||ji_builders||' builder(s)',
         '0 / 0; one builder',
         CASE WHEN ji_outside=0 AND ji_stale=0 AND ji_builders<=1 THEN 'PASS' ELSE 'FAIL' END
    FROM m
  UNION ALL SELECT 'A37','facet values are their version''s vocabulary, over the release, under one builder',
         fc_laws||' laws and '||fc_judgments||' judgments with a subject (reported); '||fc_bad_value
         ||' values outside their vocabulary; '||fc_outside||' rows outside the release; '||fc_builders||' builder(s)',
         '0 / 0; one builder',
         CASE WHEN fc_bad_value=0 AND fc_outside=0 AND fc_builders<=1 THEN 'PASS' ELSE 'FAIL' END
    FROM m
  UNION ALL SELECT 'A38','the courts'' names and struck-down candidates point at provisions still held',
         cn_names||' names (reported); '||cn_retired||' rows on a retired provision; '||cn_builders||' builder(s)',
         '0; one builder',
         CASE WHEN cn_retired=0 AND cn_builders<=1 THEN 'PASS' ELSE 'FAIL' END
    FROM m
  UNION ALL SELECT 'A39','a section a province changed for itself is a held section, changed by that province''s own Act',
         aa_rows||' changed units in '||aa_laws||' laws (reported); '||aa_unresolved||' unresolved; '||aa_inconsistent||' inconsistent',
         '0 / 0; counts reported',
         CASE WHEN aa_unresolved=0 AND aa_inconsistent=0 THEN 'PASS' ELSE 'FAIL' END
    FROM m
  UNION ALL SELECT 'A6','no overlapping law (enforced, not tested)',
         CASE WHEN excl_present=1 THEN 'EXCLUDE constraint present'
              ELSE 'CONSTRAINT MISSING' END, 'enforced',
         CASE WHEN excl_present=1 THEN 'PASS' ELSE 'FAIL' END FROM m
  -- A1/A2 are produced by the independent Poppler verifier and persisted as
  -- append-only evidence. The audit consumes the newest record per live doc;
  -- it never embeds a result copied from an earlier run.
  UNION ALL SELECT 'A1','character recall vs pdftotext',
         min_recall||' min; '||(verify_expected-verify_recorded)||' missing; '||
         verify_unverifiable||' unverifiable ('||verify_undeclared||' undeclared)',
         '>= 0.999; complete; 0 undeclared',
         CASE WHEN verify_recorded=verify_expected AND verify_undeclared=0
                    AND recall_below=0 THEN 'PASS' ELSE 'FAIL' END FROM m
  UNION ALL SELECT 'A2','character precision vs pdftotext',
         min_precision||' min; '||precision_below||' below threshold', '>= 0.999',
         CASE WHEN verify_recorded=verify_expected AND precision_below=0
              THEN 'PASS' ELSE 'FAIL' END FROM m
) x ORDER BY id;

SELECT * FROM audit_result ORDER BY id;

\echo ''
\echo '──── where every character went (C5 in detail)'
SELECT role, count(*) AS blocks, sum(chars) AS chars,
       round(100.0*sum(chars)/(SELECT sum(chars) FROM audit_provision_block),2) AS pct
  FROM audit_provision_block GROUP BY role ORDER BY 3 DESC;

\echo ''
\echo '──── the arithmetic: expression text expected vs accounted'
-- Byte-identical PDFs can be separate official observations. Their document
-- blocks are stored once but assigned once per expression, so the denominator
-- must count each landed observation rather than each distinct blob.
SELECT (SELECT sum(d.char_count) FROM source_observation o
          JOIN audit_document d ON d.sha256=o.sha256
         WHERE o.outcome='landed')                            AS chars_expected,
       (SELECT sum(chars) FROM audit_provision_block)         AS chars_accounted,
       (SELECT sum(d.char_count) FROM source_observation o
          JOIN audit_document d ON d.sha256=o.sha256
         WHERE o.outcome='landed')
         - (SELECT sum(chars) FROM audit_provision_block)     AS difference;

\echo ''
\echo '──── the third of the corpus that prints no contents list (S6 is its only check)'
WITH lr AS (SELECT DISTINCT ON (instrument_id) document_id, instrument_id, toc_found
              FROM segmentation_run r
             WHERE EXISTS (SELECT 1 FROM audit_instrument i WHERE i.id=r.instrument_id)
             ORDER BY instrument_id, run_at DESC),
sec AS (SELECT p.instrument_id, (regexp_match(p.label,'^([0-9]+)'))[1]::int AS n
          FROM audit_provision p WHERE p.kind='section' AND p.parent_id IS NULL
            AND p.label ~ '^[0-9]+')
SELECT lr.toc_found AS has_contents, count(*) AS documents,
       round(avg(c.dn::numeric/NULLIF(c.mx,0)),4) AS numbering_continuity,
       count(*) FILTER (WHERE c.dups > 0) AS with_repeated_numeric_stems
  FROM lr LEFT JOIN (SELECT instrument_id, count(DISTINCT n) dn, max(n) mx,
                            count(*)-count(DISTINCT n) dups
                       FROM sec GROUP BY 1) c ON c.instrument_id=lr.instrument_id
 GROUP BY 1 ORDER BY 1 DESC;
\echo 'continuity is REPORTED, not a threshold: measured against contents agreement'
\echo 'over 2,789 documents it correlates at only 0.18, so it is a review signal.'

-- A release audit must be executable policy, not only a report. Preserve all
-- detail above, then make CI/callers fail closed when any row failed.
--
-- `result <> 'PASS'`, not `result = 'FAIL'`. A11 answers 'FAIL (stale)' and
-- 'FAIL (no census)' as well as 'FAIL', because a reader has to be able to
-- tell a corpus defect from an unmeasured corpus -- and a check that matched
-- only the bare word would have let both of those through as a silent pass,
-- which is the exact failure a cached measurement invites. Anything that is
-- not a pass fails the release; no criterion can invent a passing word.
SELECT EXISTS (SELECT 1 FROM audit_result WHERE result <> 'PASS') AS audit_failed \gset
\if :audit_failed
  DO $$ BEGIN RAISE EXCEPTION 'corpus release audit has failing criteria'; END $$;
\endif
