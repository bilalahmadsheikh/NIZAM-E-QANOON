# Agent context — Nizam-e-Qanoon corpus

*Generated 2026-12-08 17:41 UTC from `nizam_clean`. Regenerate with `./nz context`.*

Every number here is a measurement, not a target. If it looks stale, it is — regenerate rather than trusting it.

### The four rules that make a query correct rather than merely valid

1. **`is_active` on every current-state query.** The corpus is append-only
   (migration 0012). Re-extracting or re-segmenting *retires* the previous
   revision rather than deleting it. A query that reads a base table without
   this counts every generation ever produced — 586,553 of the
   1,816,550 provision rows belong to superseded revisions.

2. **`duplicate_of IS NULL` on `instrument`.** Exact duplicates are *linked*,
   not removed. 664 instruments are marked as duplicates today. Omitting
   this silently doubles counts — it is how a search for theft sections
   returned every section twice.

3. **`text_block` and `page` have no `is_active` of their own.** The flag lives
   on `document`. Join it. This is the single easiest way to get a plausible
   wrong number out of this database.

4. **Text is not on `provision`.** `provision` carries structure (label, path,
   heading); the words live in `provision_version`, bounded by validity, because
   INV-5 answers law as at a date.


### Where the corpus stands

| | |
|---|---|
| Active documents | 10,681 |
| Instruments (live, non-duplicate) | 10,832 |
| — of those, release-ready | **10,809** |
| — marked duplicate | 664 |
| Provisions live / retired | 1,229,997 / 586,553 |
| Text blocks (active documents) | 2,312,625 |
| Database size | 15 GB |

### Known problems right now

| problem | count |
|---|---|
| S7 pending label decisions | 0 |
| S10 multi-instrument boundaries | 0 |
| TOC gaps across active provenance trees (raw) | 525 |
| Canonical TOC gaps pending resolution | 0 |
| Instruments blocked from release | 23 |
| Catalogue entries that never landed a file | 54 |
| Structural adjudications made by machine alone | 4238 |

### Tables


**`acquisition_attempt`** — 224 rows, 192 kB
  
`id bigint, source_observation_id bigint, requested_url text, final_url text, http_status integer, media_type text, byte_length bigint, response_sha256 character, object_key text, outcome text, error text, attempted_at timestamp with time zone`
  
FK: source_observation_id → source_observation

**`acquisition_exception`** — 66 rows, 136 kB
  
`id bigint, source_observation_id bigint, reason text, attempts_considered integer, first_attempt_at timestamp with time zone, last_attempt_at timestamp with time zone, observed_error text, evidence jsonb, asserted_by text, asserted_at timestamp with time zone, supersedes_id bigint`
  
FK: source_observation_id → source_observation; supersedes_id → acquisition_exception

**`amendment_reference`** — 15,184 rows, 7224 kB
  
`id bigint, source_observation_id bigint, expression_ordinal smallint, footnote_block_id bigint, entry_ordinal smallint, source_page integer, marker text, footnote_text text, operations ARRAY, cited_text text, cited_title text, cited_kind text, cited_number text, cited_year smallint, cited_section text, effective_from date, target_block_id bigint, assertion text, method text, evidence jsonb, recorded_by text, recorded_at timestamp with time zone`
  
FK: source_observation_id → source_observation

**`answer_claim`** — 422 rows, 224 kB
  
`run_id uuid, claim_id text, block_id text, block_kind text, ordinal integer, text text, epistemic text, risk_tags ARRAY, status text, reason text`
  
FK: run_id → generation_run

**`answer_claim_evidence`** — 520 rows, 208 kB
  
`run_id uuid, claim_id text, ordinal integer, handle text, role text, kind text, node_id uuid, version_ids ARRAY, span_start integer, span_end integer`
  
FK: claim_id → answer_claim; run_id → answer_claim

**`authority_rule`** — 11 rows, 72 kB
  
`id bigint, deciding_court text, deciding_class text, receiving text, except_court text, effect text, scope text, subject text, subject_to ARRAY, validity daterange, basis text, source_observation_id bigint, source_expression_ordinal integer, source_unit text, source_quote text, source_paragraph_id uuid, recorded_by text, recorded_at timestamp with time zone, withdrawn_at timestamp with time zone, withdrawn_reason text, deciding_key text, territories ARRAY`
  
FK: deciding_court → court; except_court → court; source_observation_id → source_observation

**`blob`** — 10,681 rows, 3504 kB
  
One stored PDF, addressed by sha256.
  
`sha256 character, source_id text, object_key text, byte_length bigint, media_type text, first_seen timestamp with time zone, created_at timestamp with time zone`

**`block_assignment_set`** — 13,557 rows, 3296 kB
  
`id uuid, document_id bigint, source_observation_id bigint, instrument_id uuid, segmenter text, is_active boolean, supersedes_set_id uuid, retired_at timestamp with time zone, created_at timestamp with time zone`
  
FK: document_id → document; instrument_id → instrument; source_observation_id → source_observation; supersedes_set_id → block_assignment_set

**`case_treatment`** — 498 rows, 520 kB
  
`id bigint, judgment_id uuid, decided_on date, paragraph_id uuid, cite_start integer, cite_end integer, sentence_start integer, sentence_end integer, dst_case_key text, dst_judgment_id uuid, treatment text, method text, review_key character, review_status text, builder text`
  
FK: decided_on → judgment; decided_on → judgment_p2021; decided_on → judgment_p2022; decided_on → judgment_p2023; decided_on → judgment_p2024; decided_on → judgment_p2027; decided_on → judgment_p2025; decided_on → judgment_p2026; decided_on → judgment_p2020; decided_on → judgment_p2019; decided_on → judgment_p2018; decided_on → judgment_p2017; decided_on → judgment_p2016; decided_on → judgment_p2015; decided_on → judgment_p2014; decided_on → judgment_p2013; decided_on → judgment_p2012; decided_on → judgment_p2011; decided_on → judgment_p2010; decided_on → judgment_p_pre2010; judgment_id → judgment_p_pre2010; judgment_id → judgment_p2026; judgment_id → judgment_p2013; judgment_id → judgment_p2021; judgment_id → judgment_p2010; judgment_id → judgment_p2020; judgment_id → judgment_p2012; judgment_id → judgment_p2019; judgment_id → judgment; judgment_id → judgment_p2018; judgment_id → judgment_p2011; judgment_id → judgment_p2017; judgment_id → judgment_p2016; judgment_id → judgment_p2023; judgment_id → judgment_p2015; judgment_id → judgment_p2022; judgment_id → judgment_p2024; judgment_id → judgment_p2025; judgment_id → judgment_p2014; judgment_id → judgment_p2027

**`case_treatment_review`** — 0 rows, 24 kB
  
`id bigint, review_key character, decision text, reviewer text, note text, reviewed_at timestamp with time zone`

**`case_type`** — 212 rows, 104 kB
  
`code text, court_code text, name text, kind text, area text, printed_forms ARRAY, recorded_by text, recorded_at timestamp with time zone`
  
FK: court_code → court

**`chunk`** — 1,161,401 rows, 1024 MB
  
`id bigint, version_id uuid, seq smallint, char_start integer, char_end integer, context_prefix text, embedding bit, chunker text, created_at timestamp with time zone, jurisdiction text`
  
FK: version_id → provision_version

**`chunk_embedding_gpu`** — 1,158,002 rows, 1674 MB
  
`chunk_id bigint, generation_id integer, jurisdiction text, bits bit`
  
FK: chunk_id → chunk; generation_id → embedding_generation

**`citation_abbreviation`** — 2 rows, 64 kB
  
`id bigint, abbreviation text, cited_year smallint, jurisdiction text, pattern text, expands_to text, assertion text, evidence jsonb, recorded_by text, recorded_at timestamp with time zone`

**`consolidated_twin`** — 63 rows, 144 kB
  
`id bigint, as_made_observation_id bigint, as_made_expression_ordinal smallint, consolidated_observation_id bigint, consolidated_expression_ordinal smallint, as_made_title text, consolidated_title text, basis text, assertion text, method text, evidence jsonb, recorded_by text, recorded_at timestamp with time zone`
  
FK: as_made_observation_id → source_observation; consolidated_observation_id → source_observation

**`court`** — 12 rows, 64 kB
  
`code text, name text, court_class USER-DEFINED, territory USER-DEFINED, source_observation_id bigint, source_expression_ordinal integer, source_unit text, source_quote text, recorded_by text, recorded_at timestamp with time zone, withdrawn_at timestamp with time zone, withdrawn_reason text`
  
FK: source_observation_id → source_observation

**`court_alias`** — 27 rows, 80 kB
  
`id bigint, court_code text, alias_printed text, alias_key text, method text, evidence jsonb, recorded_by text, recorded_at timestamp with time zone, withdrawn_at timestamp with time zone, withdrawn_reason text`
  
FK: court_code → court

**`court_jurisdiction`** — 6 rows, 64 kB
  
`id bigint, court_code text, court_class USER-DEFINED, kind text, validity daterange, source_observation_id bigint, source_expression_ordinal integer, source_unit text, source_quote text, recorded_by text, recorded_at timestamp with time zone, withdrawn_at timestamp with time zone, withdrawn_reason text`
  
FK: court_code → court; source_observation_id → source_observation

**`court_superintendence`** — 5 rows, 64 kB
  
`high_court text, territory USER-DEFINED, source_observation_id bigint, source_expression_ordinal integer, source_unit text, source_quote text, recorded_by text, recorded_at timestamp with time zone, withdrawn_at timestamp with time zone, withdrawn_reason text`
  
FK: high_court → court; source_observation_id → source_observation

**`delegation_record`** — 1,042 rows, 744 kB
  
`id bigint, delegated_observation_id bigint, delegated_expression_ordinal smallint, enabling_observation_id bigint, enabling_expression_ordinal smallint, enabling_section_label text, clause_text text, source_block_id bigint, assertion text, method text, evidence jsonb, recorded_by text, recorded_at timestamp with time zone`
  
FK: delegated_observation_id → source_observation; enabling_observation_id → source_observation

**`document`** — 11,819 rows, 10 MB
  
One extraction revision of one PDF. NOT one law -- re-extracting makes a new row and retires the old.
  
⚠️ **Filter:** is_active — without it you count every generation ever produced.
  
`id bigint, sha256 character, language text, publication_role text, page_count integer, char_count bigint, printable_ratio numeric, empty_pages integer, lane USER-DEFINED, extractor text, extractor_config jsonb, pdf_metadata jsonb, extracted_at timestamp with time zone, is_active boolean, supersedes_document_id bigint, retired_at timestamp with time zone, verification_state text`
  
FK: sha256 → blob; supersedes_document_id → document

**`document_revision_archive_manifest`** — 0 rows, 24 kB
  
`batch_id uuid, archived_document_id bigint, retained_document_id bigint, sha256 character, decision text, reason text, archived_record jsonb, archived_verification jsonb, retained_verification jsonb`
  
FK: batch_id → revision_archive_batch; sha256 → blob

**`embedding_generation`** — 2 rows, 144 kB
  
`id smallint, model text, revision text, dims integer, quantization text, pooling text, query_template text, passage_source text, max_tokens integer, chunker text, chunk_count integer, selection jsonb, active boolean, created_at timestamp with time zone, encoder_device text, storage text, rescore_dims integer, vector_dims integer`

**`extraction_assertion`** — 253 rows, 544 kB
  
A human statement about a source page: content confirmed, decode damage, visibility reviewed.
  
⚠️ **Filter:** is_active.
  
`id bigint, sha256 character, page_no integer, kind text, evidence text, detail jsonb, asserted_by text, asserted_at timestamp with time zone, is_active boolean`
  
FK: sha256 → blob

**`extraction_attempt`** — 12,691 rows, 4904 kB
  
`id bigint, sha256 character, extractor text, lane USER-DEFINED, outcome USER-DEFINED, document_id bigint, reason text, detail jsonb, duration_ms integer, attempted_at timestamp with time zone`
  
FK: document_id → document

**`extraction_verification`** — 105,621 rows, 43 MB
  
Evidence from the independent pdftotext cross-check. char_recall and char_precision are COLUMNS, not keys in detail.
  
⚠️ **Filter:** take the newest row per document; it is append-only.
  
`id bigint, document_id bigint, verifier text, reference_extractor text, outcome text, char_recall numeric, char_precision numeric, raw_char_precision numeric, token_recall numeric, problems jsonb, hints jsonb, detail jsonb, verified_at timestamp with time zone`
  
FK: document_id → document

**`generation_run`** — 63 rows, 1896 kB
  
`id uuid, request_id text, task text, language text, reading_level text, question text, as_of date, territory text, jurisdictions ARRAY, packet_digest character, packet jsonb, retrieval jsonb, prompt_sha256 character, model text, outcome text, failure_code text, failure_detail text, pipeline jsonb, record_sha256 character, created_at timestamp with time zone`
  
FK: prompt_sha256 → prompt_artifact

**`heading_mislabel_census`** — 62 rows, 96 kB
  
`id bigint, measured_at timestamp with time zone, measured_by text, detector text, detector_sha256 character, corpus_digest character, scope_provisions bigint, active_instruments integer, detail jsonb`

**`heading_mislabel_finding`** — 486 rows, 312 kB
  
`census_id bigint, provision_id uuid, instrument_id uuid, document_id bigint, short_title text, kind text, label text, first_page integer, tree_heading text, printed_name text, block_excerpt text, finding_class text, similarity numeric, toc_linked boolean`
  
FK: census_id → heading_mislabel_census

**`instrument`** — 13,950 rows, 19 MB
  
One legal instrument: an Act, Ordinance, Rules. The thing a citation names.
  
⚠️ **Filter:** is_active AND duplicate_of IS NULL — duplicate_of links exact copies; counting them doubles your answer.
  
`id uuid, jurisdiction USER-DEFINED, kind USER-DEFINED, number text, year smallint, short_title text, long_title text, preamble text, enacted_on date, commenced_on date, gazette_ref text, status USER-DEFINED, repealed_on date, repealed_by_id uuid, scope text, published boolean, source_sha256 character, document_id bigint, source_url text, extraction_conf real, created_at timestamp with time zone, duplicate_of uuid, source_observation_id bigint, is_active boolean, supersedes_instrument_id uuid, retired_at timestamp with time zone, verification_state text, expression_ordinal smallint, source_start_block_id bigint, source_end_block_id bigint, expression_role text, display_title text, text_language text`
  
FK: document_id → document; duplicate_of → instrument; repealed_by_id → instrument; source_end_block_id → text_block; source_observation_id → source_observation; source_sha256 → blob; source_start_block_id → text_block; supersedes_instrument_id → instrument

**`instrument_expression_manifest`** — 4,977 rows, 21 MB
  
Versioned, source-block-anchored boundaries for every legal expression materialized from a multi-instrument PDF.
  
⚠️ **Filter:** is_active for the current boundary map; retired rows are preserved evidence.
  
`id uuid, source_observation_id bigint, document_id bigint, expression_ordinal smallint, expression_role text, start_block_id bigint, end_block_id bigint, detected_title text, detected_kind USER-DEFINED, detected_year smallint, detected_number text, review_basis text, method text, evidence jsonb, materialized_instrument_id uuid, is_active boolean, supersedes_manifest_id uuid, retired_at timestamp with time zone, created_at timestamp with time zone, historical_validity daterange, current_source_observation_id bigint, current_expression_ordinal smallint`
  
FK: current_source_observation_id → source_observation; document_id → document; end_block_id → text_block; materialized_instrument_id → instrument; source_observation_id → source_observation; start_block_id → text_block; supersedes_manifest_id → instrument_expression_manifest

**`instrument_expression_span`** — 5,374 rows, 864 kB
  
`id bigint, manifest_id uuid, span_ordinal smallint, start_block_id bigint, end_block_id bigint, created_at timestamp with time zone`
  
FK: end_block_id → text_block; manifest_id → instrument_expression_manifest; start_block_id → text_block

**`instrument_facet`** — 5,727 rows, 2376 kB
  
`instrument_id uuid, facet text, value text, taxonomy_ver integer, method text, evidence text, builder text`
  
FK: facet → taxonomy_version; instrument_id → instrument; taxonomy_ver → taxonomy_version

**`instrument_identity_resolution`** — 641 rows, 560 kB
  
`id uuid, duplicate_instrument_id uuid, canonical_instrument_id uuid, source_sha256 character, tree_sha256 character, method text, evidence jsonb, resolved_by text, resolved_at timestamp with time zone`
  
FK: canonical_instrument_id → instrument; duplicate_instrument_id → instrument; source_sha256 → blob

**`instrument_metadata_assertion`** — 58,836 rows, 36 MB
  
`id bigint, source_observation_id bigint, expression_ordinal smallint, field text, value text, assertion text, basis text, source_block_id bigint, source_page integer, quote text, method text, evidence jsonb, recorded_by text, recorded_at timestamp with time zone`
  
FK: source_observation_id → source_observation

**`instrument_revision_archive_manifest`** — 57,201 rows, 228 MB
  
`batch_id uuid, archived_instrument_id uuid, retained_instrument_id uuid, source_observation_id bigint, reason text, archived_record jsonb, archived_run jsonb, retained_run jsonb, derived_counts jsonb`
  
FK: batch_id → revision_archive_batch; source_observation_id → source_observation

**`instrument_source`** — 13,950 rows, 1584 kB
  
`instrument_id uuid, source_observation_id bigint, role text`
  
FK: instrument_id → instrument; source_observation_id → source_observation

**`instrument_status_assertion`** — 0 rows, 24 kB
  
`id bigint, instrument_id uuid, asserted_status USER-DEFINED, source_observation_id bigint, method text, review_state text, evidence jsonb, recorded_at timestamp with time zone`
  
FK: instrument_id → instrument; source_observation_id → source_observation

**`instrument_supersession`** — 374 rows, 336 kB
  
`id bigint, superseded_observation_id bigint, superseded_expression_ordinal smallint, superseding_observation_id bigint, superseding_expression_ordinal smallint, superseded_title text, superseded_year smallint, superseding_title text, superseding_year smallint, matched_key text, basis text, assertion text, method text, evidence jsonb, recorded_by text, recorded_at timestamp with time zone`
  
FK: superseded_observation_id → source_observation; superseding_observation_id → source_observation

**`instrument_toc_entry`** — 180,946 rows, 85 MB
  
`id bigint, instrument_id uuid, ordinal integer, printed_label text, printed_heading text, printed_page integer, entry_kind text, provision_id uuid, match_method text, source_block_id bigint, source_page integer, source_char_offset integer`
  
FK: instrument_id → instrument; provision_id → provision; source_block_id → text_block

**`job`** — 0 rows, 88 kB
  
`id uuid, kind text, actor_id uuid, scope_json jsonb, input_digest character, payload_ciphertext bytea, status text, priority smallint, attempts integer, max_attempts integer, available_at timestamp with time zone, lease_owner text, lease_until timestamp with time zone, heartbeat_at timestamp with time zone, result_ref text, error_code text, created_at timestamp with time zone, finished_at timestamp with time zone`

**`judgment_block`** — 16,859,604 rows, 2804 MB
  
`document_id bigint, reading_order integer, page_no integer, x0 real, y0 real, x1 real, y1 real, text text`
  
FK: document_id → judgment_document

**`judgment_case`** — 99,404 rows, 44 MB
  
`judgment_id uuid, decided_on date, case_key text, role text, builder text`
  
FK: case_key → judicial_case; decided_on → judgment_p2018; decided_on → judgment_p2020; decided_on → judgment_p2010; decided_on → judgment_p_pre2010; decided_on → judgment; decided_on → judgment_p2016; decided_on → judgment_p2024; decided_on → judgment_p2022; decided_on → judgment_p2013; decided_on → judgment_p2025; decided_on → judgment_p2011; decided_on → judgment_p2015; decided_on → judgment_p2012; decided_on → judgment_p2027; decided_on → judgment_p2021; decided_on → judgment_p2017; decided_on → judgment_p2026; decided_on → judgment_p2023; decided_on → judgment_p2014; decided_on → judgment_p2019; judgment_id → judgment_p2026; judgment_id → judgment_p2019; judgment_id → judgment_p2020; judgment_id → judgment_p2014; judgment_id → judgment_p2021; judgment_id → judgment_p2010; judgment_id → judgment; judgment_id → judgment_p_pre2010; judgment_id → judgment_p2022; judgment_id → judgment_p2018; judgment_id → judgment_p2023; judgment_id → judgment_p2012; judgment_id → judgment_p2024; judgment_id → judgment_p2017; judgment_id → judgment_p2013; judgment_id → judgment_p2016; judgment_id → judgment_p2025; judgment_id → judgment_p2027; judgment_id → judgment_p2015; judgment_id → judgment_p2011

**`judgment_case_reference`** — 205,437 rows, 65 MB
  
`id bigint, paragraph_id uuid, decided_on date, judgment_id uuid, char_start integer, char_end integer, raw text, reporter_series text, reporter_year smallint, reporter_court text, reporter_page integer, case_printed text, dst_judgment_id uuid, resolution text, linker text, dst_case_key text`
  
FK: decided_on → judgment_p2013; decided_on → judgment_p2012; decided_on → judgment_p2011; decided_on → judgment_paragraph_p2023; decided_on → judgment_p2010; decided_on → judgment_p_pre2010; decided_on → judgment_paragraph_p2024; decided_on → judgment_paragraph_p2025; decided_on → judgment; decided_on → judgment_paragraph_p2027; decided_on → judgment_paragraph_p2026; decided_on → judgment_p2027; decided_on → judgment_p2026; decided_on → judgment_paragraph; decided_on → judgment_p2025; decided_on → judgment_p2024; decided_on → judgment_paragraph_p_pre2010; decided_on → judgment_paragraph_p2010; decided_on → judgment_paragraph_p2011; decided_on → judgment_paragraph_p2012; decided_on → judgment_p2023; decided_on → judgment_p2022; decided_on → judgment_p2021; decided_on → judgment_paragraph_p2013; decided_on → judgment_p2020; decided_on → judgment_p2019; decided_on → judgment_paragraph_p2014; decided_on → judgment_paragraph_p2015; decided_on → judgment_paragraph_p2016; decided_on → judgment_paragraph_p2017; decided_on → judgment_p2018; decided_on → judgment_p2017; decided_on → judgment_p2016; decided_on → judgment_paragraph_p2018; decided_on → judgment_p2015; decided_on → judgment_p2014; decided_on → judgment_paragraph_p2019; decided_on → judgment_paragraph_p2020; decided_on → judgment_paragraph_p2021; decided_on → judgment_paragraph_p2022; judgment_id → judgment_p2019; judgment_id → judgment_p2018; judgment_id → judgment_p2016; judgment_id → judgment_p2017; judgment_id → judgment_p2010; judgment_id → judgment_p_pre2010; judgment_id → judgment; judgment_id → judgment_p2027; judgment_id → judgment_p2026; judgment_id → judgment_p2025; judgment_id → judgment_p2024; judgment_id → judgment_p2023; judgment_id → judgment_p2022; judgment_id → judgment_p2021; judgment_id → judgment_p2013; judgment_id → judgment_p2020; judgment_id → judgment_p2014; judgment_id → judgment_p2015; judgment_id → judgment_p2012; judgment_id → judgment_p2011; paragraph_id → judgment_paragraph_p2027; paragraph_id → judgment_paragraph_p2020; paragraph_id → judgment_paragraph_p2019; paragraph_id → judgment_paragraph_p2018; paragraph_id → judgment_paragraph_p2017; paragraph_id → judgment_paragraph_p2016; paragraph_id → judgment_paragraph_p2015; paragraph_id → judgment_paragraph_p2014; paragraph_id → judgment_paragraph_p2013; paragraph_id → judgment_paragraph_p2012; paragraph_id → judgment_paragraph_p2011; paragraph_id → judgment_paragraph_p2010; paragraph_id → judgment_paragraph_p_pre2010; paragraph_id → judgment_paragraph; paragraph_id → judgment_paragraph_p2026; paragraph_id → judgment_paragraph_p2025; paragraph_id → judgment_paragraph_p2024; paragraph_id → judgment_paragraph_p2023; paragraph_id → judgment_paragraph_p2021; paragraph_id → judgment_paragraph_p2022

**`judgment_case_state`** — 64,273 rows, 21 MB
  
`judgment_id uuid, decided_on date, builder text, outcome text, case_line_read text, header_differs boolean, built_at timestamp with time zone`
  
FK: decided_on → judgment_p2014; decided_on → judgment_p2020; decided_on → judgment_p2023; decided_on → judgment_p2012; decided_on → judgment_p2027; decided_on → judgment_p2018; decided_on → judgment_p2019; decided_on → judgment_p2022; decided_on → judgment_p2026; decided_on → judgment; decided_on → judgment_p2015; decided_on → judgment_p2013; decided_on → judgment_p_pre2010; decided_on → judgment_p2025; decided_on → judgment_p2010; decided_on → judgment_p2021; decided_on → judgment_p2016; decided_on → judgment_p2017; decided_on → judgment_p2024; decided_on → judgment_p2011; judgment_id → judgment_p_pre2010; judgment_id → judgment_p2027; judgment_id → judgment_p2026; judgment_id → judgment_p2025; judgment_id → judgment_p2024; judgment_id → judgment_p2023; judgment_id → judgment_p2022; judgment_id → judgment_p2021; judgment_id → judgment_p2020; judgment_id → judgment_p2019; judgment_id → judgment_p2018; judgment_id → judgment_p2017; judgment_id → judgment_p2016; judgment_id → judgment_p2015; judgment_id → judgment_p2014; judgment_id → judgment_p2013; judgment_id → judgment_p2012; judgment_id → judgment_p2011; judgment_id → judgment_p2010; judgment_id → judgment

**`judgment_chunk`** — 770,826 rows, 623 MB
  
`id bigint, paragraph_id uuid, decided_on date, judgment_id uuid, seq integer, char_start integer, char_end integer, context_prefix text, embedding bit, generation_id bigint, chunker text`
  
FK: decided_on → judgment_p_pre2010; decided_on → judgment_paragraph; decided_on → judgment_paragraph_p2016; decided_on → judgment_p2016; decided_on → judgment_p2017; decided_on → judgment_paragraph_p2024; decided_on → judgment_paragraph_p2023; decided_on → judgment_p2011; decided_on → judgment_p2018; decided_on → judgment_p2019; decided_on → judgment_p2020; decided_on → judgment_p2021; decided_on → judgment_p2022; decided_on → judgment_p2023; decided_on → judgment_p2024; decided_on → judgment_p2025; decided_on → judgment_p2026; decided_on → judgment_p2027; decided_on → judgment_paragraph_p2019; decided_on → judgment_p2010; decided_on → judgment_paragraph_p2018; decided_on → judgment_paragraph_p2021; decided_on → judgment_paragraph_p2022; decided_on → judgment_paragraph_p2017; decided_on → judgment_paragraph_p_pre2010; decided_on → judgment_paragraph_p2010; decided_on → judgment_paragraph_p2011; decided_on → judgment_paragraph_p2012; decided_on → judgment_paragraph_p2013; decided_on → judgment_paragraph_p2014; decided_on → judgment_p2014; decided_on → judgment_paragraph_p2015; decided_on → judgment; decided_on → judgment_paragraph_p2027; decided_on → judgment_paragraph_p2026; decided_on → judgment_p2013; decided_on → judgment_paragraph_p2020; decided_on → judgment_paragraph_p2025; decided_on → judgment_p2012; decided_on → judgment_p2015; generation_id → embedding_generation; judgment_id → judgment_p2026; judgment_id → judgment_p2016; judgment_id → judgment_p2022; judgment_id → judgment_p_pre2010; judgment_id → judgment_p2011; judgment_id → judgment_p2023; judgment_id → judgment_p2027; judgment_id → judgment_p2017; judgment_id → judgment_p2024; judgment_id → judgment_p2018; judgment_id → judgment_p2013; judgment_id → judgment_p2010; judgment_id → judgment_p2019; judgment_id → judgment_p2025; judgment_id → judgment_p2012; judgment_id → judgment_p2020; judgment_id → judgment_p2014; judgment_id → judgment_p2021; judgment_id → judgment; judgment_id → judgment_p2015; paragraph_id → judgment_paragraph_p2015; paragraph_id → judgment_paragraph_p2027; paragraph_id → judgment_paragraph_p2020; paragraph_id → judgment_paragraph_p2026; paragraph_id → judgment_paragraph_p2025; paragraph_id → judgment_paragraph_p2024; paragraph_id → judgment_paragraph_p2023; paragraph_id → judgment_paragraph_p2021; paragraph_id → judgment_paragraph_p2019; paragraph_id → judgment_paragraph_p2018; paragraph_id → judgment_paragraph_p2017; paragraph_id → judgment_paragraph_p2016; paragraph_id → judgment_paragraph_p2014; paragraph_id → judgment_paragraph_p2013; paragraph_id → judgment_paragraph_p2012; paragraph_id → judgment_paragraph_p2011; paragraph_id → judgment_paragraph_p2010; paragraph_id → judgment_paragraph_p_pre2010; paragraph_id → judgment_paragraph; paragraph_id → judgment_paragraph_p2022

**`judgment_chunk_embedding_gpu`** — 770,840 rows, 1062 MB
  
`chunk_id bigint, generation_id integer, bits bit`
  
FK: chunk_id → judgment_chunk; generation_id → embedding_generation

**`judgment_display`** — 64,273 rows, 30 MB
  
`judgment_id uuid, decided_on date, parties_display text, redacted boolean, names_withheld ARRAY, builder text`
  
FK: decided_on → judgment_p2015; decided_on → judgment_p2014; decided_on → judgment_p2013; decided_on → judgment_p2012; decided_on → judgment_p_pre2010; decided_on → judgment_p2010; decided_on → judgment; decided_on → judgment_p2011; decided_on → judgment_p2022; decided_on → judgment_p2018; decided_on → judgment_p2023; decided_on → judgment_p2020; decided_on → judgment_p2024; decided_on → judgment_p2017; decided_on → judgment_p2025; decided_on → judgment_p2021; decided_on → judgment_p2026; decided_on → judgment_p2027; decided_on → judgment_p2019; decided_on → judgment_p2016; judgment_id → judgment_p2016; judgment_id → judgment_p2017; judgment_id → judgment_p2018; judgment_id → judgment_p2019; judgment_id → judgment_p2020; judgment_id → judgment_p2021; judgment_id → judgment_p2022; judgment_id → judgment_p2023; judgment_id → judgment_p2024; judgment_id → judgment_p2025; judgment_id → judgment_p2026; judgment_id → judgment_p2027; judgment_id → judgment_p2012; judgment_id → judgment_p2011; judgment_id → judgment_p2010; judgment_id → judgment; judgment_id → judgment_p_pre2010; judgment_id → judgment_p2013; judgment_id → judgment_p2014; judgment_id → judgment_p2015

**`judgment_document`** — 136,542 rows, 70 MB
  
`id bigint, sha256 character, court_code text, extractor text, parser text, lane text, language text, page_count integer, char_count integer, outcome text, hold_reason text, duplicate_of_document bigint, body_sha256 character, detail jsonb, is_active boolean, retired_at timestamp with time zone, supersedes_id bigint, read_at timestamp with time zone`
  
FK: court_code → court; duplicate_of_document → judgment_document; supersedes_id → judgment_document

**`judgment_lineage`** — 2,318 rows, 744 kB
  
`id bigint, upper_judgment_id uuid, upper_decided_on date, relation text, lower_court_code text, lower_court_printed text, lower_case_printed text, lower_decided_on date, lower_judgment_id uuid, outcome text, source_paragraph_id uuid, method text, review_status text, parser text`
  
FK: lower_court_code → court; upper_decided_on → judgment_p2019; upper_decided_on → judgment_p2027; upper_decided_on → judgment_p2020; upper_decided_on → judgment_p2021; upper_decided_on → judgment_p2024; upper_decided_on → judgment_p2026; upper_decided_on → judgment_p2022; upper_decided_on → judgment_p2025; upper_decided_on → judgment_p2018; upper_decided_on → judgment_p2017; upper_decided_on → judgment_p2016; upper_decided_on → judgment_p2015; upper_decided_on → judgment_p2014; upper_decided_on → judgment_p2013; upper_decided_on → judgment_p2012; upper_decided_on → judgment_p2010; upper_decided_on → judgment_p2011; upper_decided_on → judgment_p_pre2010; upper_decided_on → judgment; upper_decided_on → judgment_p2023; upper_judgment_id → judgment_p2026; upper_judgment_id → judgment; upper_judgment_id → judgment_p_pre2010; upper_judgment_id → judgment_p2010; upper_judgment_id → judgment_p2011; upper_judgment_id → judgment_p2012; upper_judgment_id → judgment_p2013; upper_judgment_id → judgment_p2014; upper_judgment_id → judgment_p2015; upper_judgment_id → judgment_p2016; upper_judgment_id → judgment_p2017; upper_judgment_id → judgment_p2018; upper_judgment_id → judgment_p2019; upper_judgment_id → judgment_p2020; upper_judgment_id → judgment_p2021; upper_judgment_id → judgment_p2022; upper_judgment_id → judgment_p2023; upper_judgment_id → judgment_p2024; upper_judgment_id → judgment_p2025; upper_judgment_id → judgment_p2027

**`judgment_lineage_link`** — 2,318 rows, 1152 kB
  
`lineage_id bigint, upper_judgment_id uuid, upper_decided_on date, lower_court_code text, lower_case_key text, lower_judgment_id uuid, lower_decided_on date, resolution text, basis text, builder text`
  
FK: lineage_id → judgment_lineage; lower_court_code → court; upper_decided_on → judgment_p2014; upper_decided_on → judgment_p2010; upper_decided_on → judgment_p2019; upper_decided_on → judgment_p_pre2010; upper_decided_on → judgment_p2013; upper_decided_on → judgment_p2011; upper_decided_on → judgment_p2012; upper_decided_on → judgment_p2023; upper_decided_on → judgment_p2024; upper_decided_on → judgment_p2020; upper_decided_on → judgment_p2025; upper_decided_on → judgment_p2026; upper_decided_on → judgment_p2018; upper_decided_on → judgment_p2017; upper_decided_on → judgment_p2022; upper_decided_on → judgment_p2016; upper_decided_on → judgment_p2015; upper_decided_on → judgment_p2027; upper_decided_on → judgment; upper_decided_on → judgment_p2021; upper_judgment_id → judgment_p2026; upper_judgment_id → judgment_p2014; upper_judgment_id → judgment_p2010; upper_judgment_id → judgment_p2018; upper_judgment_id → judgment_p2011; upper_judgment_id → judgment_p2027; upper_judgment_id → judgment_p2017; upper_judgment_id → judgment_p2012; upper_judgment_id → judgment_p2013; upper_judgment_id → judgment_p2023; upper_judgment_id → judgment_p_pre2010; upper_judgment_id → judgment_p2021; upper_judgment_id → judgment; upper_judgment_id → judgment_p2019; upper_judgment_id → judgment_p2024; upper_judgment_id → judgment_p2022; upper_judgment_id → judgment_p2016; upper_judgment_id → judgment_p2020; upper_judgment_id → judgment_p2025; upper_judgment_id → judgment_p2015

**`judgment_link_state`** — 64,273 rows, 10216 kB
  
`judgment_id uuid, decided_on date, linker text, linked_at timestamp with time zone`
  
FK: decided_on → judgment_p2020; decided_on → judgment_p2010; decided_on → judgment_p2024; decided_on → judgment_p2025; decided_on → judgment_p2023; decided_on → judgment_p2022; decided_on → judgment_p2026; decided_on → judgment_p2027; decided_on → judgment_p2018; decided_on → judgment_p2021; decided_on → judgment_p2017; decided_on → judgment_p2019; decided_on → judgment_p2016; decided_on → judgment; decided_on → judgment_p2015; decided_on → judgment_p2014; decided_on → judgment_p_pre2010; decided_on → judgment_p2013; decided_on → judgment_p2012; decided_on → judgment_p2011; judgment_id → judgment_p2024; judgment_id → judgment_p2020; judgment_id → judgment_p2023; judgment_id → judgment_p2018; judgment_id → judgment_p2012; judgment_id → judgment_p2026; judgment_id → judgment_p2021; judgment_id → judgment_p2011; judgment_id → judgment_p2022; judgment_id → judgment_p2013; judgment_id → judgment_p2015; judgment_id → judgment_p2025; judgment_id → judgment_p2027; judgment_id → judgment_p2016; judgment_id → judgment_p2017; judgment_id → judgment_p2019; judgment_id → judgment_p2010; judgment_id → judgment_p2014; judgment_id → judgment; judgment_id → judgment_p_pre2010

**`judgment_opinion`** — 64,988 rows, 11 MB
  
`id uuid, judgment_id uuid, decided_on date, ordinal smallint, kind text, heading_printed text, author_printed text`
  
FK: decided_on → judgment_p2022; decided_on → judgment_p2011; decided_on → judgment_p2024; decided_on → judgment_p2012; decided_on → judgment; decided_on → judgment_p2020; decided_on → judgment_p2019; decided_on → judgment_p2014; decided_on → judgment_p2027; decided_on → judgment_p_pre2010; decided_on → judgment_p2018; decided_on → judgment_p2023; decided_on → judgment_p2013; decided_on → judgment_p2017; decided_on → judgment_p2010; decided_on → judgment_p2016; decided_on → judgment_p2015; decided_on → judgment_p2025; decided_on → judgment_p2026; decided_on → judgment_p2021; judgment_id → judgment_p2026; judgment_id → judgment_p2022; judgment_id → judgment_p2023; judgment_id → judgment_p2024; judgment_id → judgment_p2025; judgment_id → judgment_p2021; judgment_id → judgment_p2027; judgment_id → judgment_p2020; judgment_id → judgment_p2019; judgment_id → judgment; judgment_id → judgment_p_pre2010; judgment_id → judgment_p2018; judgment_id → judgment_p2010; judgment_id → judgment_p2017; judgment_id → judgment_p2016; judgment_id → judgment_p2015; judgment_id → judgment_p2014; judgment_id → judgment_p2011; judgment_id → judgment_p2013; judgment_id → judgment_p2012

**`judgment_p2010`** — 41 rows, 128 kB
  
`id uuid, decided_on date, document_id bigint, court_code text, seat text, decided_on_basis text, decided_on_printed text, hearing_on date, jurisdiction_printed text, case_no_printed text, case_type_code text, case_number text, case_year smallint, bench_printed ARRAY, bench_size smallint, reported_flag boolean, disposition text, disposition_printed text, neutral_citation text, parties_raw text, parties_display text, publish_scope text, parser text, is_active boolean, retired_at timestamp with time zone, created_at timestamp with time zone, undated_reason text, decided_not_before date, decided_not_before_basis text`
  
FK: case_type_code → case_type; court_code → court; document_id → judgment_document

**`judgment_p2011`** — 87 rows, 168 kB
  
`id uuid, decided_on date, document_id bigint, court_code text, seat text, decided_on_basis text, decided_on_printed text, hearing_on date, jurisdiction_printed text, case_no_printed text, case_type_code text, case_number text, case_year smallint, bench_printed ARRAY, bench_size smallint, reported_flag boolean, disposition text, disposition_printed text, neutral_citation text, parties_raw text, parties_display text, publish_scope text, parser text, is_active boolean, retired_at timestamp with time zone, created_at timestamp with time zone, undated_reason text, decided_not_before date, decided_not_before_basis text`
  
FK: case_type_code → case_type; court_code → court; document_id → judgment_document

**`judgment_p2012`** — 121 rows, 184 kB
  
`id uuid, decided_on date, document_id bigint, court_code text, seat text, decided_on_basis text, decided_on_printed text, hearing_on date, jurisdiction_printed text, case_no_printed text, case_type_code text, case_number text, case_year smallint, bench_printed ARRAY, bench_size smallint, reported_flag boolean, disposition text, disposition_printed text, neutral_citation text, parties_raw text, parties_display text, publish_scope text, parser text, is_active boolean, retired_at timestamp with time zone, created_at timestamp with time zone, undated_reason text, decided_not_before date, decided_not_before_basis text`
  
FK: case_type_code → case_type; court_code → court; document_id → judgment_document

**`judgment_p2013`** — 347 rows, 360 kB
  
`id uuid, decided_on date, document_id bigint, court_code text, seat text, decided_on_basis text, decided_on_printed text, hearing_on date, jurisdiction_printed text, case_no_printed text, case_type_code text, case_number text, case_year smallint, bench_printed ARRAY, bench_size smallint, reported_flag boolean, disposition text, disposition_printed text, neutral_citation text, parties_raw text, parties_display text, publish_scope text, parser text, is_active boolean, retired_at timestamp with time zone, created_at timestamp with time zone, undated_reason text, decided_not_before date, decided_not_before_basis text`
  
FK: case_type_code → case_type; court_code → court; document_id → judgment_document

**`judgment_p2014`** — 641 rows, 504 kB
  
`id uuid, decided_on date, document_id bigint, court_code text, seat text, decided_on_basis text, decided_on_printed text, hearing_on date, jurisdiction_printed text, case_no_printed text, case_type_code text, case_number text, case_year smallint, bench_printed ARRAY, bench_size smallint, reported_flag boolean, disposition text, disposition_printed text, neutral_citation text, parties_raw text, parties_display text, publish_scope text, parser text, is_active boolean, retired_at timestamp with time zone, created_at timestamp with time zone, undated_reason text, decided_not_before date, decided_not_before_basis text`
  
FK: case_type_code → case_type; court_code → court; document_id → judgment_document

**`judgment_p2015`** — 877 rows, 672 kB
  
`id uuid, decided_on date, document_id bigint, court_code text, seat text, decided_on_basis text, decided_on_printed text, hearing_on date, jurisdiction_printed text, case_no_printed text, case_type_code text, case_number text, case_year smallint, bench_printed ARRAY, bench_size smallint, reported_flag boolean, disposition text, disposition_printed text, neutral_citation text, parties_raw text, parties_display text, publish_scope text, parser text, is_active boolean, retired_at timestamp with time zone, created_at timestamp with time zone, undated_reason text, decided_not_before date, decided_not_before_basis text`
  
FK: case_type_code → case_type; court_code → court; document_id → judgment_document

**`judgment_p2016`** — 1,025 rows, 792 kB
  
`id uuid, decided_on date, document_id bigint, court_code text, seat text, decided_on_basis text, decided_on_printed text, hearing_on date, jurisdiction_printed text, case_no_printed text, case_type_code text, case_number text, case_year smallint, bench_printed ARRAY, bench_size smallint, reported_flag boolean, disposition text, disposition_printed text, neutral_citation text, parties_raw text, parties_display text, publish_scope text, parser text, is_active boolean, retired_at timestamp with time zone, created_at timestamp with time zone, undated_reason text, decided_not_before date, decided_not_before_basis text`
  
FK: case_type_code → case_type; court_code → court; document_id → judgment_document

**`judgment_p2017`** — 1,011 rows, 848 kB
  
`id uuid, decided_on date, document_id bigint, court_code text, seat text, decided_on_basis text, decided_on_printed text, hearing_on date, jurisdiction_printed text, case_no_printed text, case_type_code text, case_number text, case_year smallint, bench_printed ARRAY, bench_size smallint, reported_flag boolean, disposition text, disposition_printed text, neutral_citation text, parties_raw text, parties_display text, publish_scope text, parser text, is_active boolean, retired_at timestamp with time zone, created_at timestamp with time zone, undated_reason text, decided_not_before date, decided_not_before_basis text`
  
FK: case_type_code → case_type; court_code → court; document_id → judgment_document

**`judgment_p2018`** — 1,447 rows, 1112 kB
  
`id uuid, decided_on date, document_id bigint, court_code text, seat text, decided_on_basis text, decided_on_printed text, hearing_on date, jurisdiction_printed text, case_no_printed text, case_type_code text, case_number text, case_year smallint, bench_printed ARRAY, bench_size smallint, reported_flag boolean, disposition text, disposition_printed text, neutral_citation text, parties_raw text, parties_display text, publish_scope text, parser text, is_active boolean, retired_at timestamp with time zone, created_at timestamp with time zone, undated_reason text, decided_not_before date, decided_not_before_basis text`
  
FK: case_type_code → case_type; court_code → court; document_id → judgment_document

**`judgment_p2019`** — 1,662 rows, 1312 kB
  
`id uuid, decided_on date, document_id bigint, court_code text, seat text, decided_on_basis text, decided_on_printed text, hearing_on date, jurisdiction_printed text, case_no_printed text, case_type_code text, case_number text, case_year smallint, bench_printed ARRAY, bench_size smallint, reported_flag boolean, disposition text, disposition_printed text, neutral_citation text, parties_raw text, parties_display text, publish_scope text, parser text, is_active boolean, retired_at timestamp with time zone, created_at timestamp with time zone, undated_reason text, decided_not_before date, decided_not_before_basis text`
  
FK: case_type_code → case_type; court_code → court; document_id → judgment_document

**`judgment_p2020`** — 1,761 rows, 1376 kB
  
`id uuid, decided_on date, document_id bigint, court_code text, seat text, decided_on_basis text, decided_on_printed text, hearing_on date, jurisdiction_printed text, case_no_printed text, case_type_code text, case_number text, case_year smallint, bench_printed ARRAY, bench_size smallint, reported_flag boolean, disposition text, disposition_printed text, neutral_citation text, parties_raw text, parties_display text, publish_scope text, parser text, is_active boolean, retired_at timestamp with time zone, created_at timestamp with time zone, undated_reason text, decided_not_before date, decided_not_before_basis text`
  
FK: case_type_code → case_type; court_code → court; document_id → judgment_document

**`judgment_p2021`** — 3,227 rows, 2400 kB
  
`id uuid, decided_on date, document_id bigint, court_code text, seat text, decided_on_basis text, decided_on_printed text, hearing_on date, jurisdiction_printed text, case_no_printed text, case_type_code text, case_number text, case_year smallint, bench_printed ARRAY, bench_size smallint, reported_flag boolean, disposition text, disposition_printed text, neutral_citation text, parties_raw text, parties_display text, publish_scope text, parser text, is_active boolean, retired_at timestamp with time zone, created_at timestamp with time zone, undated_reason text, decided_not_before date, decided_not_before_basis text`
  
FK: case_type_code → case_type; court_code → court; document_id → judgment_document

**`judgment_p2022`** — 3,440 rows, 2536 kB
  
`id uuid, decided_on date, document_id bigint, court_code text, seat text, decided_on_basis text, decided_on_printed text, hearing_on date, jurisdiction_printed text, case_no_printed text, case_type_code text, case_number text, case_year smallint, bench_printed ARRAY, bench_size smallint, reported_flag boolean, disposition text, disposition_printed text, neutral_citation text, parties_raw text, parties_display text, publish_scope text, parser text, is_active boolean, retired_at timestamp with time zone, created_at timestamp with time zone, undated_reason text, decided_not_before date, decided_not_before_basis text`
  
FK: case_type_code → case_type; court_code → court; document_id → judgment_document

**`judgment_p2023`** — 4,664 rows, 3216 kB
  
`id uuid, decided_on date, document_id bigint, court_code text, seat text, decided_on_basis text, decided_on_printed text, hearing_on date, jurisdiction_printed text, case_no_printed text, case_type_code text, case_number text, case_year smallint, bench_printed ARRAY, bench_size smallint, reported_flag boolean, disposition text, disposition_printed text, neutral_citation text, parties_raw text, parties_display text, publish_scope text, parser text, is_active boolean, retired_at timestamp with time zone, created_at timestamp with time zone, undated_reason text, decided_not_before date, decided_not_before_basis text`
  
FK: case_type_code → case_type; court_code → court; document_id → judgment_document

**`judgment_p2024`** — 4,643 rows, 3232 kB
  
`id uuid, decided_on date, document_id bigint, court_code text, seat text, decided_on_basis text, decided_on_printed text, hearing_on date, jurisdiction_printed text, case_no_printed text, case_type_code text, case_number text, case_year smallint, bench_printed ARRAY, bench_size smallint, reported_flag boolean, disposition text, disposition_printed text, neutral_citation text, parties_raw text, parties_display text, publish_scope text, parser text, is_active boolean, retired_at timestamp with time zone, created_at timestamp with time zone, undated_reason text, decided_not_before date, decided_not_before_basis text`
  
FK: case_type_code → case_type; court_code → court; document_id → judgment_document

**`judgment_p2025`** — 13,148 rows, 8528 kB
  
`id uuid, decided_on date, document_id bigint, court_code text, seat text, decided_on_basis text, decided_on_printed text, hearing_on date, jurisdiction_printed text, case_no_printed text, case_type_code text, case_number text, case_year smallint, bench_printed ARRAY, bench_size smallint, reported_flag boolean, disposition text, disposition_printed text, neutral_citation text, parties_raw text, parties_display text, publish_scope text, parser text, is_active boolean, retired_at timestamp with time zone, created_at timestamp with time zone, undated_reason text, decided_not_before date, decided_not_before_basis text`
  
FK: case_type_code → case_type; court_code → court; document_id → judgment_document

**`judgment_p2026`** — 26,064 rows, 19 MB
  
`id uuid, decided_on date, document_id bigint, court_code text, seat text, decided_on_basis text, decided_on_printed text, hearing_on date, jurisdiction_printed text, case_no_printed text, case_type_code text, case_number text, case_year smallint, bench_printed ARRAY, bench_size smallint, reported_flag boolean, disposition text, disposition_printed text, neutral_citation text, parties_raw text, parties_display text, publish_scope text, parser text, is_active boolean, retired_at timestamp with time zone, created_at timestamp with time zone, undated_reason text, decided_not_before date, decided_not_before_basis text`
  
FK: case_type_code → case_type; court_code → court; document_id → judgment_document

**`judgment_p2027`** — 0 rows, 32 kB
  
`id uuid, decided_on date, document_id bigint, court_code text, seat text, decided_on_basis text, decided_on_printed text, hearing_on date, jurisdiction_printed text, case_no_printed text, case_type_code text, case_number text, case_year smallint, bench_printed ARRAY, bench_size smallint, reported_flag boolean, disposition text, disposition_printed text, neutral_citation text, parties_raw text, parties_display text, publish_scope text, parser text, is_active boolean, retired_at timestamp with time zone, created_at timestamp with time zone, undated_reason text, decided_not_before date, decided_not_before_basis text`
  
FK: case_type_code → case_type; court_code → court; document_id → judgment_document

**`judgment_p_pre2010`** — 104 rows, 184 kB
  
`id uuid, decided_on date, document_id bigint, court_code text, seat text, decided_on_basis text, decided_on_printed text, hearing_on date, jurisdiction_printed text, case_no_printed text, case_type_code text, case_number text, case_year smallint, bench_printed ARRAY, bench_size smallint, reported_flag boolean, disposition text, disposition_printed text, neutral_citation text, parties_raw text, parties_display text, publish_scope text, parser text, is_active boolean, retired_at timestamp with time zone, created_at timestamp with time zone, undated_reason text, decided_not_before date, decided_not_before_basis text`
  
FK: case_type_code → case_type; court_code → court; document_id → judgment_document

**`judgment_paragraph_p2010`** — 624 rows, 3720 kB
  
`id uuid, decided_on date, judgment_id uuid, opinion_id uuid, ordinal integer, kind text, printed_no text, role text, page_first integer, page_last integer, first_block integer, last_block integer, text text`
  
FK: decided_on → judgment; judgment_id → judgment; opinion_id → judgment_opinion

**`judgment_paragraph_p2011`** — 3,654 rows, 6672 kB
  
`id uuid, decided_on date, judgment_id uuid, opinion_id uuid, ordinal integer, kind text, printed_no text, role text, page_first integer, page_last integer, first_block integer, last_block integer, text text`
  
FK: decided_on → judgment; judgment_id → judgment; opinion_id → judgment_opinion

**`judgment_paragraph_p2012`** — 4,183 rows, 6752 kB
  
`id uuid, decided_on date, judgment_id uuid, opinion_id uuid, ordinal integer, kind text, printed_no text, role text, page_first integer, page_last integer, first_block integer, last_block integer, text text`
  
FK: decided_on → judgment; judgment_id → judgment; opinion_id → judgment_opinion

**`judgment_paragraph_p2013`** — 11,049 rows, 12 MB
  
`id uuid, decided_on date, judgment_id uuid, opinion_id uuid, ordinal integer, kind text, printed_no text, role text, page_first integer, page_last integer, first_block integer, last_block integer, text text`
  
FK: decided_on → judgment; judgment_id → judgment; opinion_id → judgment_opinion

**`judgment_paragraph_p2014`** — 14,604 rows, 15 MB
  
`id uuid, decided_on date, judgment_id uuid, opinion_id uuid, ordinal integer, kind text, printed_no text, role text, page_first integer, page_last integer, first_block integer, last_block integer, text text`
  
FK: decided_on → judgment; judgment_id → judgment; opinion_id → judgment_opinion

**`judgment_paragraph_p2015`** — 20,163 rows, 20 MB
  
`id uuid, decided_on date, judgment_id uuid, opinion_id uuid, ordinal integer, kind text, printed_no text, role text, page_first integer, page_last integer, first_block integer, last_block integer, text text`
  
FK: decided_on → judgment; judgment_id → judgment; opinion_id → judgment_opinion

**`judgment_paragraph_p2016`** — 21,353 rows, 21 MB
  
`id uuid, decided_on date, judgment_id uuid, opinion_id uuid, ordinal integer, kind text, printed_no text, role text, page_first integer, page_last integer, first_block integer, last_block integer, text text`
  
FK: decided_on → judgment; judgment_id → judgment; opinion_id → judgment_opinion

**`judgment_paragraph_p2017`** — 23,460 rows, 24 MB
  
`id uuid, decided_on date, judgment_id uuid, opinion_id uuid, ordinal integer, kind text, printed_no text, role text, page_first integer, page_last integer, first_block integer, last_block integer, text text`
  
FK: decided_on → judgment; judgment_id → judgment; opinion_id → judgment_opinion

**`judgment_paragraph_p2018`** — 27,953 rows, 29 MB
  
`id uuid, decided_on date, judgment_id uuid, opinion_id uuid, ordinal integer, kind text, printed_no text, role text, page_first integer, page_last integer, first_block integer, last_block integer, text text`
  
FK: decided_on → judgment; judgment_id → judgment; opinion_id → judgment_opinion

**`judgment_paragraph_p2019`** — 30,244 rows, 31 MB
  
`id uuid, decided_on date, judgment_id uuid, opinion_id uuid, ordinal integer, kind text, printed_no text, role text, page_first integer, page_last integer, first_block integer, last_block integer, text text`
  
FK: decided_on → judgment; judgment_id → judgment; opinion_id → judgment_opinion

**`judgment_paragraph_p2020`** — 30,089 rows, 31 MB
  
`id uuid, decided_on date, judgment_id uuid, opinion_id uuid, ordinal integer, kind text, printed_no text, role text, page_first integer, page_last integer, first_block integer, last_block integer, text text`
  
FK: decided_on → judgment; judgment_id → judgment; opinion_id → judgment_opinion

**`judgment_paragraph_p2021`** — 46,256 rows, 49 MB
  
`id uuid, decided_on date, judgment_id uuid, opinion_id uuid, ordinal integer, kind text, printed_no text, role text, page_first integer, page_last integer, first_block integer, last_block integer, text text`
  
FK: decided_on → judgment; judgment_id → judgment; opinion_id → judgment_opinion

**`judgment_paragraph_p2022`** — 49,993 rows, 54 MB
  
`id uuid, decided_on date, judgment_id uuid, opinion_id uuid, ordinal integer, kind text, printed_no text, role text, page_first integer, page_last integer, first_block integer, last_block integer, text text`
  
FK: decided_on → judgment; judgment_id → judgment; opinion_id → judgment_opinion

**`judgment_paragraph_p2023`** — 60,024 rows, 61 MB
  
`id uuid, decided_on date, judgment_id uuid, opinion_id uuid, ordinal integer, kind text, printed_no text, role text, page_first integer, page_last integer, first_block integer, last_block integer, text text`
  
FK: decided_on → judgment; judgment_id → judgment; opinion_id → judgment_opinion

**`judgment_paragraph_p2024`** — 57,749 rows, 60 MB
  
`id uuid, decided_on date, judgment_id uuid, opinion_id uuid, ordinal integer, kind text, printed_no text, role text, page_first integer, page_last integer, first_block integer, last_block integer, text text`
  
FK: decided_on → judgment; judgment_id → judgment; opinion_id → judgment_opinion

**`judgment_paragraph_p2025`** — 136,528 rows, 134 MB
  
`id uuid, decided_on date, judgment_id uuid, opinion_id uuid, ordinal integer, kind text, printed_no text, role text, page_first integer, page_last integer, first_block integer, last_block integer, text text`
  
FK: decided_on → judgment; judgment_id → judgment; opinion_id → judgment_opinion

**`judgment_paragraph_p2026`** — 500,047 rows, 477 MB
  
`id uuid, decided_on date, judgment_id uuid, opinion_id uuid, ordinal integer, kind text, printed_no text, role text, page_first integer, page_last integer, first_block integer, last_block integer, text text`
  
FK: decided_on → judgment; judgment_id → judgment; opinion_id → judgment_opinion

**`judgment_paragraph_p2027`** — 0 rows, 2864 kB
  
`id uuid, decided_on date, judgment_id uuid, opinion_id uuid, ordinal integer, kind text, printed_no text, role text, page_first integer, page_last integer, first_block integer, last_block integer, text text`
  
FK: decided_on → judgment; judgment_id → judgment; opinion_id → judgment_opinion

**`judgment_paragraph_p_pre2010`** — 5,483 rows, 8584 kB
  
`id uuid, decided_on date, judgment_id uuid, opinion_id uuid, ordinal integer, kind text, printed_no text, role text, page_first integer, page_last integer, first_block integer, last_block integer, text text`
  
FK: decided_on → judgment; judgment_id → judgment; opinion_id → judgment_opinion

**`judgment_recorded_outcome`** — 42 rows, 88 kB
  
`id bigint, judgment_id uuid, decided_on date, source_id text, listing_ref text, upper_court_code text, outcome text, outcome_printed text, upper_decided_on date, upper_file_url text, builder text`
  
FK: decided_on → judgment_p2017; decided_on → judgment_p2016; decided_on → judgment_p2015; decided_on → judgment_p2014; decided_on → judgment_p2013; decided_on → judgment_p2012; decided_on → judgment_p2011; decided_on → judgment_p2010; decided_on → judgment_p_pre2010; decided_on → judgment_p2019; decided_on → judgment_p2027; decided_on → judgment_p2026; decided_on → judgment_p2025; decided_on → judgment_p2024; decided_on → judgment_p2023; decided_on → judgment_p2022; decided_on → judgment_p2021; decided_on → judgment_p2020; decided_on → judgment; decided_on → judgment_p2018; judgment_id → judgment_p2013; judgment_id → judgment_p2014; judgment_id → judgment_p2015; judgment_id → judgment_p2024; judgment_id → judgment_p2016; judgment_id → judgment_p2023; judgment_id → judgment_p2019; judgment_id → judgment_p2022; judgment_id → judgment_p2017; judgment_id → judgment_p2021; judgment_id → judgment_p2018; judgment_id → judgment_p2020; judgment_id → judgment; judgment_id → judgment_p2026; judgment_id → judgment_p2027; judgment_id → judgment_p_pre2010; judgment_id → judgment_p2010; judgment_id → judgment_p2011; judgment_id → judgment_p2012; judgment_id → judgment_p2025; upper_court_code → court

**`judgment_relation`** — 2,256 rows, 1448 kB
  
`judgment_id uuid, decided_on date, relation text, case_key text, other_judgment_id uuid, other_decided_on date, short_order_on date, date_basis text, printed text, score real, builder text`
  
FK: case_key → judicial_case; decided_on → judgment_p_pre2010; decided_on → judgment_p2020; decided_on → judgment_p2014; decided_on → judgment_p2025; decided_on → judgment_p2019; decided_on → judgment_p2018; decided_on → judgment_p2024; decided_on → judgment_p2011; decided_on → judgment_p2023; decided_on → judgment_p2022; decided_on → judgment_p2017; decided_on → judgment_p2016; decided_on → judgment_p2013; decided_on → judgment; decided_on → judgment_p2012; decided_on → judgment_p2015; decided_on → judgment_p2010; decided_on → judgment_p2027; decided_on → judgment_p2021; decided_on → judgment_p2026; judgment_id → judgment_p2015; judgment_id → judgment; judgment_id → judgment_p_pre2010; judgment_id → judgment_p2010; judgment_id → judgment_p2011; judgment_id → judgment_p2012; judgment_id → judgment_p2013; judgment_id → judgment_p2014; judgment_id → judgment_p2016; judgment_id → judgment_p2017; judgment_id → judgment_p2018; judgment_id → judgment_p2019; judgment_id → judgment_p2020; judgment_id → judgment_p2021; judgment_id → judgment_p2022; judgment_id → judgment_p2023; judgment_id → judgment_p2024; judgment_id → judgment_p2025; judgment_id → judgment_p2026; judgment_id → judgment_p2027; other_decided_on → judgment_p2016; other_decided_on → judgment; other_decided_on → judgment_p_pre2010; other_decided_on → judgment_p2010; other_decided_on → judgment_p2011; other_decided_on → judgment_p2012; other_decided_on → judgment_p2015; other_decided_on → judgment_p2013; other_decided_on → judgment_p2017; other_decided_on → judgment_p2018; other_decided_on → judgment_p2019; other_decided_on → judgment_p2020; other_decided_on → judgment_p2021; other_decided_on → judgment_p2022; other_decided_on → judgment_p2023; other_decided_on → judgment_p2024; other_decided_on → judgment_p2025; other_decided_on → judgment_p2026; other_decided_on → judgment_p2027; other_decided_on → judgment_p2014; other_judgment_id → judgment_p2014; other_judgment_id → judgment_p2019; other_judgment_id → judgment_p2017; other_judgment_id → judgment_p2027; other_judgment_id → judgment; other_judgment_id → judgment_p2015; other_judgment_id → judgment_p2020; other_judgment_id → judgment_p2013; other_judgment_id → judgment_p2016; other_judgment_id → judgment_p2021; other_judgment_id → judgment_p2012; other_judgment_id → judgment_p2022; other_judgment_id → judgment_p2018; other_judgment_id → judgment_p2023; other_judgment_id → judgment_p2011; other_judgment_id → judgment_p2024; other_judgment_id → judgment_p2010; other_judgment_id → judgment_p2025; other_judgment_id → judgment_p_pre2010; other_judgment_id → judgment_p2026

**`judgment_revision_archive_manifest`** — 47,026 rows, 72 MB
  
`batch_id uuid, archived_judgment_id uuid, archived_decided_on date, document_id bigint, retained_judgment_id uuid, reason text, archived_record jsonb, derived_counts jsonb`
  
FK: batch_id → revision_archive_batch; document_id → judgment_document

**`judgment_sensitivity`** — 2,217 rows, 1208 kB
  
`judgment_id uuid, decided_on date, category text, rule_id bigint, evidence text, builder text`
  
FK: category → sensitive_category; decided_on → judgment_p2018; decided_on → judgment_p2019; decided_on → judgment_p2020; decided_on → judgment_p2021; decided_on → judgment_p2022; decided_on → judgment_p2016; decided_on → judgment_p2017; decided_on → judgment_p2027; decided_on → judgment; decided_on → judgment_p_pre2010; decided_on → judgment_p2010; decided_on → judgment_p2011; decided_on → judgment_p2012; decided_on → judgment_p2013; decided_on → judgment_p2014; decided_on → judgment_p2023; decided_on → judgment_p2024; decided_on → judgment_p2015; decided_on → judgment_p2026; decided_on → judgment_p2025; judgment_id → judgment_p2013; judgment_id → judgment_p2014; judgment_id → judgment_p2026; judgment_id → judgment_p2021; judgment_id → judgment_p2027; judgment_id → judgment_p2024; judgment_id → judgment_p2018; judgment_id → judgment_p2025; judgment_id → judgment_p2019; judgment_id → judgment_p2017; judgment_id → judgment_p2016; judgment_id → judgment; judgment_id → judgment_p2015; judgment_id → judgment_p_pre2010; judgment_id → judgment_p2023; judgment_id → judgment_p2010; judgment_id → judgment_p2020; judgment_id → judgment_p2011; judgment_id → judgment_p2022; judgment_id → judgment_p2012; rule_id → sensitive_category_rule

**`judgment_source`** — 100,444 rows, 77 MB
  
`id bigint, source_id text, court_code text, archive text, member text, source_url text, url_status text, sha256 character, byte_length bigint, object_key text, observed_at timestamp with time zone, ingested_at timestamp with time zone`
  
FK: court_code → court

**`judgment_statute_reference`** — 437,377 rows, 185 MB
  
`id bigint, paragraph_id uuid, decided_on date, judgment_id uuid, char_start integer, char_end integer, raw text, label text, subs ARRAY, law_printed text, alias text, dst_instrument_id uuid, dst_provision_id uuid, dst_version_id uuid, version_basis text, resolution text, alternates ARRAY, role text, linker text, law_basis text, inherited_from text`
  
FK: decided_on → judgment_paragraph_p2023; decided_on → judgment_p2018; decided_on → judgment_p2019; decided_on → judgment_p2020; decided_on → judgment_p2016; decided_on → judgment_p2015; decided_on → judgment_p2014; decided_on → judgment_p2021; decided_on → judgment_p2022; decided_on → judgment_p2013; decided_on → judgment_p2012; decided_on → judgment_p2023; decided_on → judgment_p2024; decided_on → judgment_p2025; decided_on → judgment_p2011; decided_on → judgment_p2010; decided_on → judgment_p_pre2010; decided_on → judgment_p2026; decided_on → judgment_p2027; decided_on → judgment; decided_on → judgment_paragraph_p2027; decided_on → judgment_paragraph_p2026; decided_on → judgment_paragraph_p2025; decided_on → judgment_paragraph_p2024; decided_on → judgment_p2017; decided_on → judgment_paragraph_p2022; decided_on → judgment_paragraph_p2018; decided_on → judgment_paragraph_p2021; decided_on → judgment_paragraph_p2020; decided_on → judgment_paragraph_p2019; decided_on → judgment_paragraph_p2017; decided_on → judgment_paragraph_p2016; decided_on → judgment_paragraph_p2015; decided_on → judgment_paragraph_p2014; decided_on → judgment_paragraph_p2013; decided_on → judgment_paragraph_p2012; decided_on → judgment_paragraph_p2011; decided_on → judgment_paragraph_p2010; decided_on → judgment_paragraph_p_pre2010; decided_on → judgment_paragraph; judgment_id → judgment_p2022; judgment_id → judgment_p2020; judgment_id → judgment_p2023; judgment_id → judgment_p2019; judgment_id → judgment_p2024; judgment_id → judgment_p2018; judgment_id → judgment_p2025; judgment_id → judgment_p2017; judgment_id → judgment_p2011; judgment_id → judgment_p2010; judgment_id → judgment_p_pre2010; judgment_id → judgment_p2026; judgment_id → judgment; judgment_id → judgment_p2027; judgment_id → judgment_p2021; judgment_id → judgment_p2014; judgment_id → judgment_p2013; judgment_id → judgment_p2015; judgment_id → judgment_p2012; judgment_id → judgment_p2016; paragraph_id → judgment_paragraph_p2012; paragraph_id → judgment_paragraph_p2015; paragraph_id → judgment_paragraph_p2014; paragraph_id → judgment_paragraph_p2013; paragraph_id → judgment_paragraph_p2026; paragraph_id → judgment_paragraph_p2011; paragraph_id → judgment_paragraph_p2010; paragraph_id → judgment_paragraph_p_pre2010; paragraph_id → judgment_paragraph; paragraph_id → judgment_paragraph_p2027; paragraph_id → judgment_paragraph_p2016; paragraph_id → judgment_paragraph_p2017; paragraph_id → judgment_paragraph_p2019; paragraph_id → judgment_paragraph_p2020; paragraph_id → judgment_paragraph_p2021; paragraph_id → judgment_paragraph_p2018; paragraph_id → judgment_paragraph_p2022; paragraph_id → judgment_paragraph_p2023; paragraph_id → judgment_paragraph_p2024; paragraph_id → judgment_paragraph_p2025

**`judgment_subject`** — 45,253 rows, 16 MB
  
`judgment_id uuid, decided_on date, value text, share real, taxonomy_ver integer, builder text, facet text`
  
FK: decided_on → judgment_p2018; decided_on → judgment_p2022; decided_on → judgment_p2017; decided_on → judgment_p2021; decided_on → judgment_p2020; decided_on → judgment_p2019; decided_on → judgment_p2016; decided_on → judgment_p2015; decided_on → judgment_p2014; decided_on → judgment_p2013; decided_on → judgment_p2012; decided_on → judgment_p2011; decided_on → judgment_p2010; decided_on → judgment_p_pre2010; decided_on → judgment; decided_on → judgment_p2027; decided_on → judgment_p2026; decided_on → judgment_p2025; decided_on → judgment_p2024; decided_on → judgment_p2023; facet → taxonomy_version; judgment_id → judgment_p2012; judgment_id → judgment_p2024; judgment_id → judgment_p2011; judgment_id → judgment_p2027; judgment_id → judgment_p2010; judgment_id → judgment_p2025; judgment_id → judgment_p2023; judgment_id → judgment_p2018; judgment_id → judgment_p_pre2010; judgment_id → judgment_p2026; judgment_id → judgment_p2022; judgment_id → judgment; judgment_id → judgment_p2021; judgment_id → judgment_p2020; judgment_id → judgment_p2019; judgment_id → judgment_p2017; judgment_id → judgment_p2013; judgment_id → judgment_p2016; judgment_id → judgment_p2015; judgment_id → judgment_p2014; taxonomy_ver → taxonomy_version

**`judgment_summary`** — 63 rows, 336 kB
  
`id uuid, judgment_id uuid, decided_on date, pipeline_key text, packet_digest character, run_id uuid, job_id uuid, outcome text, blocks jsonb, citations jsonb, dropped jsonb, reasons jsonb, failure_code text, created_at timestamp with time zone, source_digest character, section_runs ARRAY`
  
FK: job_id → job; run_id → generation_run

**`judicial_case`** — 92,014 rows, 30 MB
  
`case_key text, court_code text, case_type_code text, case_number text, case_year smallint, builder text`
  
FK: case_type_code → case_type; court_code → court

**`judicial_invalidation_candidate`** — 140 rows, 200 kB
  
`id bigint, judgment_id uuid, decided_on date, paragraph_id uuid, sentence_start integer, sentence_end integer, provision_id uuid, instrument_id uuid, reading text, review_key character, review_status text, builder text`
  
FK: decided_on → judgment_p2022; decided_on → judgment_p2024; decided_on → judgment_p2025; decided_on → judgment; decided_on → judgment_p_pre2010; decided_on → judgment_p2010; decided_on → judgment_p2011; decided_on → judgment_p2012; decided_on → judgment_p2013; decided_on → judgment_p2014; decided_on → judgment_p2015; decided_on → judgment_p2016; decided_on → judgment_p2017; decided_on → judgment_p2018; decided_on → judgment_p2019; decided_on → judgment_p2020; decided_on → judgment_p2021; decided_on → judgment_p2023; decided_on → judgment_p2026; decided_on → judgment_p2027; judgment_id → judgment_p2021; judgment_id → judgment_p2025; judgment_id → judgment_p2024; judgment_id → judgment; judgment_id → judgment_p_pre2010; judgment_id → judgment_p2010; judgment_id → judgment_p2011; judgment_id → judgment_p2012; judgment_id → judgment_p2013; judgment_id → judgment_p2014; judgment_id → judgment_p2015; judgment_id → judgment_p2016; judgment_id → judgment_p2017; judgment_id → judgment_p2018; judgment_id → judgment_p2027; judgment_id → judgment_p2019; judgment_id → judgment_p2026; judgment_id → judgment_p2020; judgment_id → judgment_p2023; judgment_id → judgment_p2022

**`judicial_invalidation_review`** — 0 rows, 64 kB
  
`id bigint, review_key character, decision text, provision_id uuid, extent text, extent_note text, effective_on date, appeal_state text, reviewer text, note text, reviewed_at timestamp with time zone`

**`law_alias`** — 422 rows, 648 kB
  
`id bigint, alias_key text, printed_forms ARRAY, document_id bigint, title_words text, jurisdiction text, basis text, evidence jsonb, citations_seen integer, judgments_seen integer, review_sheet text, reviewed_by text, reviewed_on date, note text, recorded_at timestamp with time zone, withdrawn_at timestamp with time zone, withdrawn_reason text`

**`law_citation_count`** — 10,342 rows, 1320 kB
  
`document_id bigint, expression_ordinal smallint, cited_by_laws integer, citations integer, edges_in integer, measured_at timestamp with time zone, method text`
  
FK: document_id → document

**`page`** — 158,176 rows, 29 MB
  
One page of one document revision.
  
⚠️ **Filter:** join document for is_active.
  
`document_id bigint, page_no integer, width numeric, height numeric, char_count integer, lane USER-DEFINED, crop_box ARRAY, media_box ARRAY`
  
FK: document_id → document

**`page_ocr_adjudication`** — 4,685 rows, 5688 kB
  
A person's decision about which OCR reading the corpus keeps.
  
⚠️ **Filter:** newest row per candidate wins; rejecting never deletes the candidate.
  
`id bigint, candidate_id bigint, decision text, reason text, evidence jsonb, decided_by text, decided_at timestamp with time zone`
  
FK: candidate_id → page_ocr_candidate

**`page_ocr_candidate`** — 7,995 rows, 33 MB
  
A proposed OCR reading of one page. A proposal, never applied automatically.
  
⚠️ **Filter:** points at the document revision it was made against, which may now be retired.
  
`id bigint, document_id bigint, page_no integer, engine text, languages text, dpi integer, text text, mean_confidence numeric, word_count integer, blocks jsonb, created_at timestamp with time zone, origin_document_id bigint`
  
FK: document_id → document; document_id → page; page_no → page

**`prompt_artifact`** — 63 rows, 1528 kB
  
`sha256 character, policy_version text, schema_version text, messages jsonb, json_schema jsonb, created_at timestamp with time zone`

**`provider_completion`** — 63 rows, 288 kB
  
`run_id uuid, text text, finish text, model text, usage jsonb, sha256 character`
  
FK: run_id → generation_run

**`provision`** — 1,819,275 rows, 964 MB
  
A section/subsection in the instrument's tree. INV-4 makes this the citable unit. Text lives in provision_version, not here.
  
⚠️ **Filter:** p.is_active AND join instrument for i.is_active — a provision can be active under a retired instrument.
  
`id uuid, instrument_id uuid, parent_id uuid, path USER-DEFINED, kind USER-DEFINED, label text, heading text, marginal_note text, ordinal integer, first_page integer, last_page integer, first_block bigint, is_active boolean`
  
FK: first_block → text_block; instrument_id → instrument; parent_id → provision

**`provision_ancestor`** — 3,323,475 rows, 845 MB
  
`ancestor_path USER-DEFINED, provision_id uuid, distance smallint`
  
FK: provision_id → provision

**`provision_block`** — 3,886,079 rows, 603 MB
  
`block_id bigint, document_id bigint, provision_id uuid, role USER-DEFINED, chars integer, assignment_set_id uuid`
  
FK: assignment_set_id → block_assignment_set; block_id → text_block; document_id → document; provision_id → provision

**`provision_definition`** — 73,436 rows, 26 MB
  
`id bigint, version_id uuid, provision_id uuid, instrument_id uuid, unit_id uuid, term text, term_key text, scope text, scope_provision_id uuid, after_ordinal integer, empty boolean, continuation ARRAY, linker text`
  
FK: instrument_id → instrument; provision_id → provision; scope_provision_id → provision; unit_id → provision; version_id → provision_version

**`provision_link_state`** — 1,141,931 rows, 129 MB
  
`version_id uuid, linker text, linked_at timestamp with time zone`
  
FK: version_id → provision_version

**`provision_reference`** — 170,896 rows, 48 MB
  
`id bigint, src_version_id uuid, src_provision_id uuid, src_instrument_id uuid, kind USER-DEFINED, target text, label text, other_law text, dst_unit_id uuid, dst_instrument_id uuid, char_start integer, char_end integer, linker text, in_heading boolean`
  
FK: dst_instrument_id → instrument; dst_unit_id → provision; src_instrument_id → instrument; src_provision_id → provision; src_version_id → provision_version

**`provision_repeal`** — 35 rows, 104 kB
  
`id bigint, repealed_observation_id bigint, repealed_expression_ordinal smallint, repealed_relative_path text, repealed_unit_as_printed text, repealing_observation_id bigint, repealing_expression_ordinal smallint, repealing_source_block_id bigint, repealing_relative_path text, territory text, clause_text text, verb text, matched_title text, matched_year smallint, repealed_on date, repealed_on_basis text, assertion text, method text, evidence jsonb, recorded_by text, recorded_at timestamp with time zone`
  
FK: repealed_observation_id → source_observation; repealing_observation_id → source_observation

**`provision_survival`** — 16 rows, 88 kB
  
`id bigint, survived_observation_id bigint, survived_expression_ordinal smallint, survived_relative_path text, subtree boolean, unit_as_printed text, repealing_observation_id bigint, repealing_expression_ordinal smallint, repealing_source_block_id bigint, repealing_relative_path text, clause_text text, matched_title text, matched_year smallint, assertion text, method text, evidence jsonb, recorded_by text, recorded_at timestamp with time zone`
  
FK: repealing_observation_id → source_observation; survived_observation_id → source_observation

**`provision_version`** — 1,731,017 rows, 1431 MB
  
The text of a provision over time. INV-5: read as at a date.
  
⚠️ **Filter:** bounded by validity; never read the base table for current text.
  
`id uuid, provision_id uuid, validity daterange, text_en text, text_ur text, text_normalised text, operation USER-DEFINED, amended_by_id uuid, amendment_note text, extraction_conf real, verified_by text, verified_at timestamp with time zone, created_at timestamp with time zone, source_toc_disposition_assertion_id bigint`
  
FK: amended_by_id → instrument; provision_id → provision; source_toc_disposition_assertion_id → toc_disposition_assertion

**`reporter_citation`** — 14,281 rows, 8104 kB
  
`id bigint, series text, year integer, court text, page integer, printed text, judgment_id uuid, decided_on date, case_key text, source text, source_ref text, builder text`

**`revision_archive_batch`** — 9 rows, 64 kB
  
`id uuid, archive_file text, archive_sha256 character, database_size_before bigint, selected_at timestamp with time zone, pruned_at timestamp with time zone, detail jsonb`

**`schema_migration`** — 153 rows, 80 kB
  
`version text, sha256 character, applied_at timestamp with time zone`

**`segmentation_boundary_adjudication`** — 245 rows, 264 kB
  
`id uuid, candidate_id uuid, resolution text, review_basis text, method text, rationale text, evidence jsonb, supersedes_adjudication_id uuid, decided_by text, decided_at timestamp with time zone`
  
FK: candidate_id → segmentation_boundary_candidate; supersedes_adjudication_id → segmentation_boundary_adjudication

**`segmentation_boundary_candidate`** — 289 rows, 608 kB
  
A detected boundary where one PDF holds several instruments (S10). NOT called multi_instrument_boundary.
  
`id uuid, instrument_id uuid, source_observation_id bigint, document_id bigint, start_block_id bigint, source_page integer, detected_title text, detected_kind text, detected_year integer, detected_number text, confidence numeric, method text, evidence jsonb, created_at timestamp with time zone`
  
FK: document_id → document; instrument_id → instrument; source_observation_id → source_observation; start_block_id → text_block

**`segmentation_curation_patch`** — 184,297 rows, 336 MB
  
`id uuid, source_observation_id bigint, operation text, page_no integer, match_text text, before_text text, after_text text, evidence jsonb, review_state text, created_by text, created_at timestamp with time zone, retired_at timestamp with time zone`
  
FK: source_observation_id → source_observation

**`segmentation_profile_pin`** — 1,629 rows, 1720 kB
  
`id bigint, source_observation_id bigint, profile text, reason text, evidence jsonb, pinned_by text, pinned_at timestamp with time zone, supersedes_id bigint`
  
FK: source_observation_id → source_observation; supersedes_id → segmentation_profile_pin

**`segmentation_run`** — 72,240 rows, 46 MB
  
`id bigint, document_id bigint, instrument_id uuid, segmenter text, outcome text, reason text, provisions integer, sections integer, max_depth integer, body_starts_page integer, toc_found boolean, toc_entries integer, toc_matched integer, toc_missing integer, toc_extra integer, toc_agreement numeric, detail jsonb, duration_ms integer, run_at timestamp with time zone, source_observation_id bigint`
  
FK: document_id → document; instrument_id → instrument; source_observation_id → source_observation

**`segmentation_structural_adjudication`** — 4,238 rows, 8432 kB
  
A decision on one structural candidate. Today every row was made by nizam.structural_adjudicator/1 -- a machine, unreviewed.
  
`id uuid, candidate_id uuid, resolution text, review_basis text, method text, rationale text, evidence jsonb, supersedes_adjudication_id uuid, decided_by text, decided_at timestamp with time zone`
  
FK: candidate_id → segmentation_structural_candidate; supersedes_adjudication_id → segmentation_structural_adjudication

**`segmentation_structural_candidate`** — 5,334 rows, 4624 kB
  
A sibling-label collision the segmenter resolved automatically (S7). Its evidence->>'group_size' says how many shared the label.
  
`id uuid, instrument_id uuid, source_observation_id bigint, document_id bigint, candidate_provision_id uuid, canonical_provision_id uuid, parent_provision_id uuid, decision_kind text, original_kind USER-DEFINED, printed_label text, source_block_id bigint, source_page integer, canonical_source_block_id bigint, canonical_source_page integer, proposed_resolution text, segmenter text, evidence jsonb, created_at timestamp with time zone`
  
FK: candidate_provision_id → provision; canonical_provision_id → provision; canonical_source_block_id → text_block; document_id → document; instrument_id → instrument; parent_provision_id → provision; source_block_id → text_block; source_observation_id → source_observation

**`sensitive_category`** — 4 rows, 64 kB
  
`code text, name text, basis_kind text, basis_note text, recorded_by text, recorded_at timestamp with time zone`

**`sensitive_category_rule`** — 18 rows, 64 kB
  
`id bigint, category text, kind text, pattern text, labels ARRAY, note text, recorded_by text`
  
FK: category → sensitive_category

**`sensitive_category_source`** — 5 rows, 64 kB
  
`id bigint, category text, role text, source_observation_id bigint, source_expression_ordinal integer, source_unit text, source_quote text, recorded_by text, recorded_at timestamp with time zone`
  
FK: category → sensitive_category; source_observation_id → source_observation

**`source_incompleteness`** — 58 rows, 336 kB
  
`id bigint, source_observation_id bigint, document_id bigint, resolution text, complete_document_id bigint, body_stops_at text, promised_top text, observed text, attempts_considered integer, first_attempt_at timestamp with time zone, last_attempt_at timestamp with time zone, observed_error text, evidence jsonb, asserted_by text, asserted_at timestamp with time zone, supersedes_id bigint`
  
FK: complete_document_id → document; document_id → document; source_observation_id → source_observation; supersedes_id → source_incompleteness

**`source_non_authoritative_copy`** — 2 rows, 112 kB
  
`id bigint, source_observation_id bigint, document_id bigint, kind text, authoritative_document_id bigint, observed text, owner_decision jsonb, evidence jsonb, recorded_by text, recorded_at timestamp with time zone`
  
FK: authoritative_document_id → document; document_id → document; source_observation_id → source_observation

**`source_not_law`** — 23 rows, 88 kB
  
`id bigint, source_observation_id bigint, document_id bigint, kind text, assertion text, quote text, source_block_id bigint, source_page integer, method text, evidence jsonb, recorded_by text, recorded_at timestamp with time zone`
  
FK: document_id → document; source_block_id → text_block; source_observation_id → source_observation

**`source_observation`** — 10,887 rows, 17 MB
  
One catalogued item from a source portal. outcome='landed' and a sha256 mean the file landed; acquisition_attempt can record a later recovery.
  
⚠️ **Filter:** For unresolved acquisition work, exclude observations with a recovered attempt; a raw sha256-null count includes recovered historical failures.
  
`id bigint, source_id text, canonical_url text, referring_url text, discovered_at timestamp with time zone, fetched_at timestamp with time zone, http_status integer, etag text, last_modified text, media_type text, byte_length bigint, sha256 character, object_key text, scraper_version text, source_metadata jsonb, outcome USER-DEFINED, error_code text, ingested_at timestamp with time zone`

**`source_same_text_copy`** — 6 rows, 168 kB
  
`id bigint, source_observation_id bigint, document_id bigint, canonical_document_id bigint, observed text, owner_decision jsonb, evidence jsonb, recorded_by text, recorded_at timestamp with time zone`
  
FK: canonical_document_id → document; document_id → document; source_observation_id → source_observation

**`statutory_repeal`** — 231 rows, 272 kB
  
`id bigint, repealed_observation_id bigint, repealed_expression_ordinal smallint, repealing_observation_id bigint, repealing_expression_ordinal smallint, repealing_source_block_id bigint, repealing_relative_path text, clause_text text, matched_title text, matched_year smallint, repealed_on date, repealed_on_basis text, assertion text, method text, evidence jsonb, recorded_by text, recorded_at timestamp with time zone`
  
FK: repealed_observation_id → source_observation; repealing_observation_id → source_observation

**`taxonomy_version`** — 1 rows, 64 kB
  
`facet text, version integer, vocabulary jsonb, released_on date, rationale text`

**`territorial_repeal`** — 71 rows, 120 kB
  
`id bigint, repealed_observation_id bigint, repealed_expression_ordinal smallint, repealing_observation_id bigint, repealing_expression_ordinal smallint, repealing_source_block_id bigint, repealing_relative_path text, territory text, clause_text text, matched_title text, matched_year smallint, repealed_on date, repealed_on_basis text, assertion text, method text, evidence jsonb, recorded_by text, recorded_at timestamp with time zone`
  
FK: repealed_observation_id → source_observation; repealing_observation_id → source_observation

**`text_block`** — 2,902,270 rows, 842 MB
  
Raw extracted text with page and geometry. The input to segmentation, not a citable unit.
  
⚠️ **Filter:** has NO is_active of its own — join document and filter d.is_active.
  
`id bigint, document_id bigint, page_no integer, block_no integer, reading_order integer, x0 numeric, y0 numeric, x1 numeric, y1 numeric, text text, script text, confidence numeric, inside_cropbox boolean`
  
FK: document_id → page; page_no → page

**`toc_disposition_assertion`** — 289 rows, 400 kB
  
`id bigint, source_observation_id bigint, expression_ordinal smallint, toc_entry_ordinal integer, reviewed_toc_entry_id bigint, printed_label text, printed_heading text, disposition text, source_block_id bigint, source_page integer, render_artifact text, render_sha256 character, amending_instrument_id uuid, amending_instrument_citation text, evidence jsonb, reviewed_by text, reviewed_at timestamp with time zone, supersedes_id bigint`
  
FK: amending_instrument_id → instrument; reviewed_toc_entry_id → instrument_toc_entry; source_block_id → text_block; source_observation_id → source_observation; supersedes_id → toc_disposition_assertion

**`toc_disposition_withdrawal`** — 1 rows, 80 kB
  
`id bigint, assertion_id bigint, reason text, owner_decision jsonb, evidence jsonb, withdrawn_by text, withdrawn_at timestamp with time zone`
  
FK: assertion_id → toc_disposition_assertion

**`toc_gap_adjudication`** — 2,136 rows, 7768 kB
  
`id uuid, instrument_id uuid, document_id bigint, printed_label text, resolution text, source_page integer, evidence jsonb, rationale text, decided_by text, decided_at timestamp with time zone, supersedes_id uuid, toc_entry_id bigint`
  
FK: document_id → document; instrument_id → instrument; supersedes_id → toc_gap_adjudication; toc_entry_id → instrument_toc_entry

**`verification_result`** — 1,263 rows, 216 kB
  
`run_id uuid, ordinal integer, claim_id text, tier text, verdict text, reason text`
  
FK: run_id → generation_run

### Views — prefer these over base tables

- **`legal_edge`**
- **`operative_provision`** — THE application read of law (INV-5). Requires SET nzq.as_of; optional SET nzq.territory (punjab sindh kp balochistan ict ajk gb). Released law in force on that date and in that territory, with currency and text_known_from.
- **`v_acquisition_exception_latest`**
- **`v_acquisition_unresolved`**
- **`v_active_boundary_candidate`**
- **`v_active_instrument_expression_span`**
- **`v_active_structural_candidate`**
- **`v_amendment_reference_current`**
- **`v_block_accounting`**
- **`v_boundary_adjudication_latest`**
- **`v_boundary_adjudication_pending`** — S10 multi-instrument boundaries not yet decided.
- **`v_citation_abbreviation_current`**
- **`v_consolidated_twin_current`**
- **`v_corpus_health`**
- **`v_court_record_source`**
- **`v_delegation_current`**
- **`v_document`**
- **`v_document_quality_status`** — Per-document verdict from every quality verifier.
- **`v_extract_queue`**
- **`v_heading_mislabel_census_current`**
- **`v_heading_mislabel_corpus_state`**
- **`v_instrument_currency`** — Per law: current / not_current / historical, with reason and territory_exits.
- **`v_instrument_duplicates`**
- **`v_instrument_historical`**
- **`v_instrument_metadata_current`**
- **`v_instrument_supersession_current`**
- **`v_judgment_coverage`**
- **`v_judgment_document_outcome`**
- **`v_judicial_invalidation_verified`**
- **`v_ocr_adjudication_evidence`** — Stored text beside a proposed OCR reading, per page.
- **`v_ocr_adjudication_queue`**
- **`v_page_ocr_candidate_review`**
- **`v_provision`**
- **`v_provision_repeal_current`**
- **`v_provision_source`**
- **`v_provision_survival_current`**
- **`v_release_document`**
- **`v_release_instrument`** — Instruments that pass every release gate. THE set an app may serve.
- **`v_release_judgment`**
- **`v_release_judgment_paragraph`**
- **`v_release_page`**
- **`v_release_provision`** — Provisions under release-ready instruments.
- **`v_release_provision_version`** — Version text under release-ready provisions; retrieval indexes this view.
- **`v_release_text_block`**
- **`v_segmentation_health`**
- **`v_segmentation_profile_latest`**
- **`v_shown_judgment`**
- **`v_source_incompleteness_latest`**
- **`v_source_incompleteness_open`**
- **`v_source_not_law_current`**
- **`v_statutory_repeal_current`**
- **`v_structural_adjudication_latest`**
- **`v_structural_adjudication_pending`** — S7 work not yet decided.
- **`v_territorial_repeal_current`**
- **`v_toc`** — Printed contents entries with their source anchors.
- **`v_toc_disposition_assertion_latest`**
- **`v_toc_gap`** — Documents whose printed contents list a section the body lacks.
- **`v_toc_gap_adjudication_latest`**
- **`v_toc_gap_pending`**
- **`v_toc_gap_review_basis`**
- **`v_toc_gap_source_incomplete`**
- **`v_unstructured_document`**

### Enums (these are the only valid values)

- **`block_role`**: body · contents · preface · preamble · heading · footnote · running_header · schedule_row · unassigned · unstructured
- **`court_class`**: constitutional_apex · apex · shariat · high_court · subordinate · tribunal · special
- **`edge_kind`**: contains · amends · repeals · saves · commences · empowers · defines · defaults_from · notwithstanding · subject_to · refers_to · interpreted_by · invalidated_by · attracts
- **`extraction_lane`**: E1 · E2 · E3 · E4 · E5
- **`extraction_outcome`**: extracted · rejected · error
- **`instrument_kind`**: constitution · act · ordinance · order · regulation · rules · sro · notification
- **`jurisdiction`**: fed · punjab · sindh · kp · balochistan · ict · ajk · gb
- **`lifecycle_state`**: unknown · in_force · repealed · spent · lapsed · not_yet_commenced
- **`observation_outcome`**: landed · failed · missing · skipped · unknown
- **`provision_kind`**: part · chapter · division · section · article · subsection · clause · proviso · explanation · illustration · schedule · preamble · form · appendix · annexure · order · notification
- **`version_op`**: original · inserted · substituted · omitted · amended

### Where things are decided

| topic | document |
|---|---|
| Layers, domain model, ADRs | `docs/01-master-architecture` |
| Extraction, segmentation, quality gates | `docs/02-corpus-and-ingestion` |
| Schema, indexes, publish transaction | `docs/03-data-and-storage` |
| Legal graph: 14 edge types, 9 facets | `docs/03b-legal-data-model` |
| Retrieval and the gate | `docs/04-retrieval` |
| The 30 audit criteria | `tools/audit/criteria.sql` |
