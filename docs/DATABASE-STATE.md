# The database as it stands — nizam_clean

Generated 02 Jan 2027 14:51 PKT by `tools/db_state_report.py` from the live catalogue. **Never edit by hand**; rerun the tool. What each table *means* is in [SCHEMA.md](SCHEMA.md); this file is what is *there*.

## 1. Overview

|  |  |
|---|---|
| Database | `nizam_clean` — 15.2 GB on disk |
| Postgres | 17.11 (Debian 17.11-1.pgdg13+2) |
| Collation / ctype | en_US.UTF-8 / en_US.UTF-8 |
| Migrations applied | 165 — last `0164_provision_area_amendment`, applied 2027-01-02 09:49:36 |
| Migration files in git | 165; not applied: none; applied but not in git: none |
| Objects (schema public) | 111 tables + 2 partitioned tables (38 partitions) · 64 views · 5 materialized views · 444 indexes · 57 sequences |
| WAL | 880.0 MB in 55 segments |
| Oldest transaction-id age | 584,756 (wraparound at ~2,000,000,000) |

### Extensions

| Extension | Version | Schema |
|---|---|---|
| btree_gist | 1.7 | public |
| ltree | 1.3 | public |
| pg_search | 0.25.6 | paradedb |
| pg_trgm | 1.6 | public |
| pgcrypto | 1.3 | public |
| plpgsql | 1.0 | pg_catalog |
| vector | 0.8.4 | public |

### Server settings

| Setting | Value |
|---|---|
| server_version | 17.11 (Debian 17.11-1.pgdg13+2) |
| server_encoding | UTF8 |
| shared_buffers | 2GB |
| effective_cache_size | 8GB |
| work_mem | 64MB |
| maintenance_work_mem | 1GB |
| max_connections | 100 |
| max_wal_size | 2GB |
| wal_level | replica |
| random_page_cost | 1.1 |
| max_parallel_workers_per_gather | 4 |
| jit | off |
| plan_cache_mode | force_custom_plan |
| statement_timeout | 0 |
| default_text_search_config | pg_catalog.simple |
| shared_preload_libraries | pg_search,pg_stat_statements |

### Databases on this server

| Database | Size |
|---|---|
| nizam_clean | 15 GB |
| postgres | 7353 kB |

## 2. What it holds (exact counts)

**Laws released: 10,809**

| Place | Released laws |
|---|---|
| fed | 4,026 |
| sindh | 2,004 |
| ajk | 1,443 |
| punjab | 1,366 |
| balochistan | 1,030 |
| kp | 911 |
| gb | 29 |

| Currency today | Laws |
|---|---|
| current | 8,536 |
| not_current | 1,551 |
| historical | 658 |
| (as-made text: served through its consolidated twin) | 64 |

| Figure | Count |
|---|---|
| Instruments active | 10,979 |
| Provisions released | 1,199,107 |
| Provisions active / retired | 1,228,997 / 690,895 |
| Provision versions | 1,835,195 |
| Source documents active | 10,681 |
| Pages | 158,176 |
| Retrieval chunks (laws) | 1,159,636 |
| Law chunks with a bge-m3 vector | 1,159,636 |
| Law chunks with an 8B vector | 1,159,636 |
| Provision references / resolved | 170,908 / 83,589 |
| Scoped definitions | 73,442 |
| Law aliases | 440 |
| Judgments released | 64,273 |
| Judgments released, undated | 14,268 |
| Judicial cases | 92,014 |
| Judgment paragraphs | 1,065,339 |
| Judgment chunks / with an 8B vector | 770,669 / 770,669 |
| Judgment → statute citations / resolved | 437,338 / 329,621 |
| Reporter citations indexed | 14,281 |
| Generation runs recorded (INV-3) | 573 |

| Court | Judgments released |
|---|---|
| SHC — High Court of Sindh | 45,615 |
| LHC — Lahore High Court | 8,063 |
| SC — Supreme Court of Pakistan | 3,205 |
| IHC — Islamabad High Court | 2,736 |
| PHC — Peshawar High Court | 2,679 |
| AJKSC — Supreme Court of Azad Jammu and Kashmir | 673 |
| GBSAC — Gilgit-Baltistan Supreme Appellate Court | 632 |
| FSC — Federal Shariat Court | 281 |
| AJKHC — High Court of Azad Jammu and Kashmir | 203 |
| FCC — Federal Constitutional Court of Pakistan | 134 |
| BHC — High Court of Balochistan | 30 |
| GBCC — Gilgit-Baltistan Chief Court | 22 |

| Embedding generation | Model | Dims | Quantisation | Active |
|---|---|---|---|---|
| 1 | BAAI/bge-m3 | 1024 | binary_sign | True |
| 2 | Qwen/Qwen3-Embedding-8B | 4096 | binary_sign | True |

## 3. Space

| Part | Size | Share |
|---|---|---|
| Table data (heap) | 8.3 GB | 54.9% |
| Indexes | 6.4 GB | 42.3% |
| TOAST (long values) | 406.2 MB | 2.6% |
| Catalogue, free space map, other | 31.8 MB | 0.2% |
| **Database** | **15.2 GB** | 100% |

### Every table and materialized view, largest first

Rows are the planner's estimate. Partitioned tables are shown once with their partitions summed; the partitions follow in their own table. Dead % is dead rows over live + dead since the last vacuum.

| Relation | Kind | Rows | Heap | Indexes | TOAST | Total | Dead % | Vacuumed | Analyzed |
|---|---|---|---|---|---|---|---|---|---|
| `judgment_block` | table | 16,859,604 | 2.3 GB | 512.4 MB | 4.3 MB | 2.8 GB |  |  |  |
| `chunk_embedding_gpu` | table | 1,138,935 | 716.5 MB | 974.8 MB | 8 kB | 1.7 GB | 7.8 |  | 2027-01-02 00:23:35 |
| `provision_version` | table | 1,731,017 | 855.5 MB | 678.6 MB | 30.4 MB | 1.5 GB | 2.1 |  |  |
| `provision` | table | 1,819,275 | 395.6 MB | 709.1 MB | 56 kB | 1.1 GB | 51.4 |  |  |
| `judgment_chunk_embedding_gpu` | table | 770,840 | 437.2 MB | 636.6 MB | 0 B | 1.0 GB |  |  |  |
| `chunk` | table | 1,162,697 | 449.8 MB | 602.3 MB | 8 kB | 1.0 GB | 14.3 |  | 2027-01-02 00:23:31 |
| `judgment_paragraph` | partitioned table (19 partitions) | 1,043,456 | 482.8 MB | 459.9 MB | 114.9 MB | 1.0 GB |  |  |  |
| `provision_ancestor` | table | 3,308,611 | 390.0 MB | 497.7 MB | 8 kB | 887.8 MB | 9.3 |  | 2027-01-01 22:12:24 |
| `text_block` | table | 2,902,270 | 603.0 MB | 237.2 MB | 1.1 MB | 841.5 MB |  |  |  |
| `provision_block` | table | 3,886,079 | 315.6 MB | 361.1 MB | 0 B | 676.9 MB | 1.2 |  |  |
| `judgment_chunk` | table | 770,826 | 258.9 MB | 374.4 MB | 8 kB | 633.4 MB |  |  |  |
| `segmentation_curation_patch` | table | 184,297 | 248.5 MB | 52.5 MB | 35.3 MB | 336.4 MB | 0.0 |  |  |
| `instrument_revision_archive_manifest` | table | 57,201 | 91.2 MB | 3.3 MB | 133.7 MB | 228.3 MB |  |  |  |
| `judgment_statute_reference` | table | 437,338 | 137.8 MB | 55.9 MB | 8 kB | 193.8 MB | 9.1 | 2027-01-02 01:47:34 | 2027-01-02 01:56:34 |
| `provision_link_state` | table | 1,141,125 | 100.8 MB | 68.7 MB | 8 kB | 169.5 MB | 0.0 | 2027-01-02 00:45:32 | 2027-01-02 00:45:32 |
| `mv_provision_text_known_from` | materialized view | 1,176,875 | 110.8 MB | 36.0 MB | 8 kB | 146.8 MB | 7.1 |  | 2027-01-01 22:40:26 |
| `instrument_toc_entry` | table | 180,946 | 28.5 MB | 64.1 MB | 8 kB | 92.7 MB | 19.6 |  |  |
| `judgment_source` | table | 100,444 | 40.1 MB | 36.5 MB | 8 kB | 76.6 MB |  |  |  |
| `judgment_revision_archive_manifest` | table | 47,026 | 67.0 MB | 3.4 MB | 1,016 kB | 71.5 MB |  |  |  |
| `judgment_document` | table | 136,542 | 59.7 MB | 10.5 MB | 8 kB | 70.2 MB |  |  |  |
| `judgment_case_reference` | table | 205,449 | 40.7 MB | 26.2 MB | 8 kB | 66.9 MB | 10.3 | 2027-01-02 01:47:35 | 2027-01-02 01:55:33 |
| `provision_reference` | table | 170,908 | 34.9 MB | 25.0 MB | 8 kB | 60.0 MB | 0.0 | 2027-01-02 00:45:34 | 2027-01-02 00:45:34 |
| `segmentation_run` | table | 72,240 | 39.1 MB | 7.3 MB | 96 kB | 46.6 MB | 7.7 |  |  |
| `judgment` | partitioned table (19 partitions) | 64,310 | 37.2 MB | 7.8 MB | 376 kB | 45.9 MB |  |  |  |
| `judgment_case` | table | 99,404 | 19.1 MB | 25.2 MB | 8 kB | 44.3 MB |  |  |  |
| `extraction_verification` | table | 105,621 | 37.8 MB | 5.5 MB | 8 kB | 43.3 MB | 0.0 |  |  |
| `instrument_metadata_assertion` | table | 58,836 | 31.2 MB | 4.6 MB | 8 kB | 35.9 MB | 0.0 |  |  |
| `page_ocr_candidate` | table | 7,995 | 9.5 MB | 528 kB | 23.4 MB | 33.5 MB |  |  |  |
| `judicial_case` | table | 92,014 | 16.4 MB | 13.2 MB | 8 kB | 29.6 MB |  |  |  |
| `page` | table | 158,176 | 24.2 MB | 4.8 MB | 8 kB | 29.0 MB |  |  |  |
| `provision_definition` | table | 73,442 | 16.3 MB | 10.8 MB | 8 kB | 27.2 MB | 0.0 | 2027-01-02 00:45:35 | 2027-01-02 00:45:35 |
| `generation_run` | table | 527 | 480 kB | 224 kB | 24.2 MB | 24.9 MB | 19.9 | 2026-12-31 08:02:32 | 2027-01-02 06:38:05 |
| `instrument_expression_manifest` | table | 4,977 | 2.9 MB | 424 kB | 19.2 MB | 22.6 MB | 84.6 |  |  |
| `judgment_display` | table | 64,273 | 15.8 MB | 5.8 MB | 8 kB | 21.7 MB | 0.0 | 2027-01-02 01:57:33 | 2027-01-02 01:57:33 |
| `judgment_case_state` | table | 64,273 | 15.1 MB | 5.8 MB | 8 kB | 20.9 MB |  |  |  |
| `instrument` | table | 13,950 | 9.9 MB | 9.5 MB | 240 kB | 19.6 MB | 88.6 |  |  |
| `source_observation` | table | 10,887 | 8.0 MB | 8.6 MB | 8 kB | 16.6 MB |  |  |  |
| `judgment_opinion` | table | 64,988 | 6.9 MB | 4.5 MB | 8 kB | 11.5 MB |  |  |  |
| `prompt_artifact` | table | 298 | 544 kB | 56 kB | 9.4 MB | 10.0 MB | 19.5 | 2026-12-31 12:57:45 | 2027-01-02 05:57:03 |
| `document` | table | 11,819 | 7.5 MB | 2.4 MB | 80 kB | 10.0 MB | 100.0 |  |  |
| `judgment_link_state` | table | 64,273 | 6.3 MB | 3.6 MB | 8 kB | 10.0 MB | 6.3 |  | 2027-01-02 01:53:33 |
| `judgment_subject` | table | 29,497 | 2.9 MB | 6.6 MB | 8 kB | 9.5 MB | 0.0 | 2027-01-02 00:46:29 | 2027-01-02 00:46:29 |
| `mv_instrument_serving` | materialized view | 10,746 | 4.5 MB | 4.0 MB | 8 kB | 8.6 MB | 100.0 |  |  |
| `segmentation_structural_adjudication` | table | 4,238 | 6.0 MB | 296 kB | 2.0 MB | 8.4 MB | 14.5 |  |  |
| `reporter_citation` | table | 14,281 | 4.6 MB | 3.2 MB | 8 kB | 7.9 MB |  |  |  |
| `toc_gap_adjudication` | table | 1,683 | 3.5 MB | 800 kB | 3.4 MB | 7.7 MB | 0.0 | 2027-01-02 09:46:14 |  |
| `amendment_reference` | table | 15,184 | 5.7 MB | 1.3 MB | 8 kB | 7.1 MB |  |  |  |
| `page_ocr_adjudication` | table | 4,685 | 3.9 MB | 1.2 MB | 400 kB | 5.6 MB |  |  |  |
| `extraction_attempt` | table | 12,691 | 3.1 MB | 1.6 MB | 64 kB | 4.8 MB |  |  |  |
| `segmentation_structural_candidate` | table | 5,334 | 3.4 MB | 1.2 MB | 8 kB | 4.6 MB | 0.0 |  |  |
| `blob` | table | 10,681 | 2.3 MB | 1.0 MB | 8 kB | 3.4 MB |  |  |  |
| `block_assignment_set` | table | 13,557 | 1.7 MB | 1.5 MB | 8 kB | 3.2 MB | 59.5 |  |  |
| `instrument_facet` | table | 5,727 | 1.3 MB | 1.0 MB | 8 kB | 2.3 MB | 0.0 | 2027-01-02 00:46:29 | 2027-01-02 00:46:29 |
| `instrument_source` | table | 13,950 | 848 kB | 920 kB | 8 kB | 1.8 MB | 10.3 |  |  |
| `segmentation_profile_pin` | table | 1,629 | 824 kB | 136 kB | 728 kB | 1.7 MB |  |  |  |
| `answer_claim_evidence` | table | 4,176 | 1.1 MB | 384 kB | 72 kB | 1.5 MB | 1.4 | 2027-01-02 07:08:06 | 2027-01-02 07:08:06 |
| `judgment_relation` | table | 2,256 | 1.1 MB | 312 kB | 8 kB | 1.4 MB |  |  |  |
| `answer_claim` | table | 3,680 | 1.1 MB | 224 kB | 8 kB | 1.4 MB | 15.3 |  | 2027-01-02 07:27:07 |
| `provider_completion` | table | 512 | 808 kB | 48 kB | 520 kB | 1.4 MB | 15.3 | 2026-12-31 07:36:30 | 2027-01-02 06:32:04 |
| `verification_result` | table | 10,594 | 720 kB | 640 kB | 8 kB | 1.4 MB | 2.7 | 2027-01-02 04:38:59 | 2027-01-02 07:17:07 |
| `law_citation_count` | table | 10,342 | 944 kB | 336 kB | 8 kB | 1.3 MB |  |  |  |
| `judgment_lineage_link` | table | 2,318 | 312 kB | 584 kB | 8 kB | 936 kB |  |  |  |
| `instrument_expression_span` | table | 5,374 | 472 kB | 408 kB | 0 B | 912 kB | 0.0 |  |  |
| `delegation_record` | table | 1,042 | 576 kB | 128 kB | 8 kB | 744 kB |  |  |  |
| `judgment_lineage` | table | 2,318 | 520 kB | 184 kB | 8 kB | 744 kB |  |  |  |
| `law_alias` | table | 422 | 536 kB | 72 kB | 8 kB | 648 kB |  |  |  |
| `statutory_repeal` | table | 557 | 480 kB | 96 kB | 8 kB | 616 kB | 100.0 |  |  |
| `segmentation_boundary_candidate` | table | 289 | 400 kB | 120 kB | 56 kB | 608 kB |  |  |  |
| `judgment_sensitivity` | table | 2,217 | 288 kB | 280 kB | 8 kB | 608 kB | 0.0 | 2027-01-02 01:57:33 | 2027-01-02 01:57:33 |
| `instrument_identity_resolution` | table | 641 | 400 kB | 120 kB | 8 kB | 560 kB | 0.0 |  |  |
| `extraction_assertion` | table | 253 | 256 kB | 56 kB | 200 kB | 544 kB |  |  |  |
| `judgment_summary` | table | 63 | 264 kB | 72 kB | 136 kB | 504 kB | 100.0 |  |  |
| `case_treatment` | table | 500 | 128 kB | 264 kB | 8 kB | 432 kB |  |  |  |
| `toc_disposition_assertion` | table | 289 | 256 kB | 104 kB | 8 kB | 400 kB |  |  |  |
| `instrument_supersession` | table | 374 | 224 kB | 80 kB | 8 kB | 344 kB |  |  |  |
| `heading_mislabel_finding` | table | 486 | 208 kB | 88 kB | 8 kB | 336 kB | 84.2 |  |  |
| `source_incompleteness` | table | 58 | 80 kB | 80 kB | 144 kB | 336 kB |  |  |  |
| `situation_label` | table | 455 | 120 kB | 120 kB | 8 kB | 272 kB | 0.2 |  | 2027-01-02 07:00:06 |
| `segmentation_boundary_adjudication` | table | 245 | 192 kB | 32 kB | 8 kB | 264 kB |  |  |  |
| `territorial_repeal` | table | 171 | 128 kB | 56 kB | 8 kB | 224 kB | 50.0 |  |  |
| `source_same_text_copy` | table | 6 | 64 kB | 64 kB | 64 kB | 224 kB | 100.0 |  |  |
| `judicial_invalidation_candidate` | table | 141 | 72 kB | 88 kB | 8 kB | 200 kB | 0.0 | 2027-01-02 04:29:58 | 2027-01-02 04:28:58 |
| `provision_area_amendment` | table | 184 | 96 kB | 64 kB | 8 kB | 192 kB | 0.0 |  | 2027-01-02 09:19:12 |
| `acquisition_attempt` | table | 224 | 104 kB | 48 kB | 8 kB | 192 kB |  |  |  |
| `embedding_generation` | table | 2 | 8 kB | 32 kB | 72 kB | 144 kB |  |  |  |
| `consolidated_twin` | table | 63 | 72 kB | 32 kB | 8 kB | 144 kB | 100.0 |  |  |
| `source_non_authoritative_copy` | table | 2 | 40 kB | 64 kB | 8 kB | 144 kB | 100.0 |  |  |
| `acquisition_exception` | table | 66 | 64 kB | 32 kB | 8 kB | 136 kB |  |  |  |
| `heading_mislabel_census` | table | 62 | 40 kB | 32 kB | 8 kB | 112 kB | 97.3 |  |  |
| `provision_repeal` | table | 35 | 40 kB | 32 kB | 8 kB | 112 kB | 0.0 |  |  |
| `case_type` | table | 212 | 48 kB | 16 kB | 8 kB | 104 kB |  |  |  |
| `toc_disposition_withdrawal` | table | 1 | 32 kB | 32 kB | 8 kB | 104 kB | 100.0 |  |  |
| `provision_survival` | table | 16 | 16 kB | 32 kB | 8 kB | 88 kB |  |  |  |
| `judgment_recorded_outcome` | table | 42 | 16 kB | 32 kB | 8 kB | 88 kB |  |  |  |
| `job` | table | 0 | 0 B | 64 kB | 8 kB | 88 kB |  | 2027-01-02 09:39:13 |  |
| `source_not_law` | table | 23 | 16 kB | 32 kB | 8 kB | 88 kB |  |  |  |
| `mv_provision_survival` | materialized view | 16 | 8 kB | 32 kB | 8 kB | 80 kB |  |  |  |
| `court_alias` | table | 27 | 8 kB | 32 kB | 8 kB | 80 kB |  |  |  |
| `schema_migration` | table | 153 | 24 kB | 16 kB | 8 kB | 80 kB | 0.0 |  |  |
| `mv_provision_repeal` | materialized view | 34 | 8 kB | 32 kB | 8 kB | 80 kB | 0.0 |  |  |
| `authority_rule` | table | 11 | 8 kB | 24 kB | 8 kB | 72 kB | 100.0 |  |  |
| `court_jurisdiction` | table | 6 | 8 kB | 16 kB | 8 kB | 64 kB |  |  |  |
| `sensitive_category_rule` | table | 18 | 8 kB | 16 kB | 8 kB | 64 kB |  |  |  |
| `taxonomy_version` | table | 1 | 8 kB | 16 kB | 8 kB | 64 kB |  |  |  |
| `citation_abbreviation` | table | 2 | 8 kB | 16 kB | 8 kB | 64 kB |  |  |  |
| `court_superintendence` | table | 5 | 8 kB | 16 kB | 8 kB | 64 kB |  |  |  |
| `judicial_invalidation_review` | table | 0 | 8 kB | 32 kB | 8 kB | 64 kB | 100.0 |  |  |
| `sensitive_category` | table | 4 | 8 kB | 16 kB | 8 kB | 64 kB |  |  |  |
| `court` | table | 12 | 8 kB | 16 kB | 8 kB | 64 kB |  |  |  |
| `provision_court_name` | table | 26 | 16 kB | 16 kB | 8 kB | 64 kB | 50.0 |  | 2027-01-02 04:27:58 |
| `revision_archive_batch` | table | 9 | 8 kB | 16 kB | 8 kB | 64 kB |  |  |  |
| `sensitive_category_source` | table | 5 | 8 kB | 16 kB | 8 kB | 64 kB |  |  |  |
| `official_print_repeal_note` | table | 0 | 8 kB | 32 kB | 8 kB | 48 kB |  |  |  |
| `instrument_status_assertion` | table | 0 | 0 B | 16 kB | 8 kB | 24 kB |  |  |  |
| `mv_provision_invalidation` | materialized view | 0 | 0 B | 16 kB | 8 kB | 24 kB |  |  |  |
| `document_revision_archive_manifest` | table | 0 | 0 B | 16 kB | 8 kB | 24 kB |  |  |  |
| `case_treatment_review` | table | 0 | 0 B | 16 kB | 8 kB | 24 kB |  |  |  |
| `question_erasure` | table | 0 | 8 kB | 16 kB | 0 B | 24 kB | 100.0 |  |  |

### Partitions

| Partition | Of | Rows | Heap | Indexes | Total |
|---|---|---|---|---|---|
| `judgment_p2010` | `judgment` | 41 | 40 kB | 48 kB | 128 kB |
| `judgment_p2011` | `judgment` | 87 | 80 kB | 48 kB | 168 kB |
| `judgment_p2012` | `judgment` | 121 | 96 kB | 48 kB | 184 kB |
| `judgment_p2013` | `judgment` | 347 | 224 kB | 96 kB | 360 kB |
| `judgment_p2014` | `judgment` | 641 | 328 kB | 136 kB | 504 kB |
| `judgment_p2015` | `judgment` | 877 | 472 kB | 160 kB | 672 kB |
| `judgment_p2016` | `judgment` | 1,025 | 584 kB | 168 kB | 792 kB |
| `judgment_p2017` | `judgment` | 1,011 | 648 kB | 160 kB | 848 kB |
| `judgment_p2018` | `judgment` | 1,447 | 856 kB | 224 kB | 1.1 MB |
| `judgment_p2019` | `judgment` | 1,662 | 1.0 MB | 248 kB | 1.3 MB |
| `judgment_p2020` | `judgment` | 1,761 | 1.1 MB | 248 kB | 1.3 MB |
| `judgment_p2021` | `judgment` | 3,227 | 1.9 MB | 408 kB | 2.3 MB |
| `judgment_p2022` | `judgment` | 3,440 | 2.0 MB | 432 kB | 2.5 MB |
| `judgment_p2023` | `judgment` | 4,664 | 2.5 MB | 560 kB | 3.1 MB |
| `judgment_p2024` | `judgment` | 4,643 | 2.5 MB | 560 kB | 3.2 MB |
| `judgment_p2025` | `judgment` | 13,148 | 6.9 MB | 1.5 MB | 8.4 MB |
| `judgment_p2026` | `judgment` | 26,064 | 16.0 MB | 2.9 MB | 19.0 MB |
| `judgment_p2027` | `judgment` | 0 | 0 B | 24 kB | 32 kB |
| `judgment_p_pre2010` | `judgment` | 104 | 96 kB | 48 kB | 184 kB |
| `judgment_paragraph_p2010` | `judgment_paragraph` | 624 | 304 kB | 3.2 MB | 3.6 MB |
| `judgment_paragraph_p2011` | `judgment_paragraph` | 3,654 | 1.4 MB | 4.4 MB | 6.5 MB |
| `judgment_paragraph_p2012` | `judgment_paragraph` | 4,183 | 1.7 MB | 4.4 MB | 6.6 MB |
| `judgment_paragraph_p2013` | `judgment_paragraph` | 11,049 | 4.0 MB | 6.8 MB | 12.5 MB |
| `judgment_paragraph_p2014` | `judgment_paragraph` | 14,604 | 5.8 MB | 7.5 MB | 14.7 MB |
| `judgment_paragraph_p2015` | `judgment_paragraph` | 20,163 | 8.1 MB | 9.5 MB | 19.7 MB |
| `judgment_paragraph_p2016` | `judgment_paragraph` | 21,353 | 8.6 MB | 10.1 MB | 21.1 MB |
| `judgment_paragraph_p2017` | `judgment_paragraph` | 23,460 | 10.3 MB | 11.2 MB | 24.4 MB |
| `judgment_paragraph_p2018` | `judgment_paragraph` | 27,953 | 12.9 MB | 13.8 MB | 30.5 MB |
| `judgment_paragraph_p2019` | `judgment_paragraph` | 30,244 | 13.9 MB | 13.8 MB | 31.3 MB |
| `judgment_paragraph_p2020` | `judgment_paragraph` | 30,089 | 14.2 MB | 13.7 MB | 31.3 MB |
| `judgment_paragraph_p2021` | `judgment_paragraph` | 46,256 | 21.8 MB | 22.5 MB | 49.2 MB |
| `judgment_paragraph_p2022` | `judgment_paragraph` | 49,993 | 23.8 MB | 24.5 MB | 54.3 MB |
| `judgment_paragraph_p2023` | `judgment_paragraph` | 60,024 | 29.2 MB | 25.4 MB | 61.1 MB |
| `judgment_paragraph_p2024` | `judgment_paragraph` | 57,749 | 27.8 MB | 27.1 MB | 60.8 MB |
| `judgment_paragraph_p2025` | `judgment_paragraph` | 136,528 | 68.5 MB | 56.7 MB | 136.1 MB |
| `judgment_paragraph_p2026` | `judgment_paragraph` | 500,047 | 228.5 MB | 197.4 MB | 483.1 MB |
| `judgment_paragraph_p2027` | `judgment_paragraph` | 0 | 0 B | 2.8 MB | 2.8 MB |
| `judgment_paragraph_p_pre2010` | `judgment_paragraph` | 5,483 | 2.0 MB | 5.2 MB | 8.4 MB |

## 4. Health

| Check | Result |
|---|---|
| Indexes (all schemas, incl. catalogue) | 761; invalid 0, not ready 0 |
| Constraints not validated | none |
| Other sessions working | 0 |

Tables with more than 50,000 dead rows (autovacuum reclaims them; a VACUUM before an export makes it smaller):

| Table | Dead rows | Dead % | Last vacuum |
|---|---|---|---|
| `provision_ancestor` | 339,834 | 9.3% | never |
| `chunk` | 193,748 | 14.3% | never |
| `chunk_embedding_gpu` | 98,346 | 7.8% | never |
| `provision` | 92,946 | 51.4% | never |
| `mv_provision_text_known_from` | 90,458 | 7.1% | never |

Indexes over 50 MB never scanned since statistics were reset (never reset) — candidates to review, not to drop: an index serving a rare audit or a one-time rebuild reads as unused here:

| Index | Table | Size |
|---|---|---|
| `ix_provision_version_bm25 (BM25: searched through pg_search's own scan, which this counter may not see)` | `provision_version` | 235.8 MB |
| `judgment_paragraph_p2026_id_text_idx (BM25: searched through pg_search's own scan, which this counter may not see)` | `judgment_paragraph_p2026` | 152.8 MB |
| `ix_provision_bm25 (BM25: searched through pg_search's own scan, which this counter may not see)` | `provision` | 124.5 MB |

Row-level security (docs/11: FORCE, not only ENABLE):

| Table | Enabled | Forced | Policies |
|---|---|---|---|
| `answer_claim` | True | True | 2 |
| `answer_claim_evidence` | True | True | 2 |
| `generation_run` | True | True | 2 |
| `job` | True | True | 0 |
| `prompt_artifact` | True | True | 2 |
| `provider_completion` | True | True | 2 |
| `situation_label` | True | True | 2 |
| `verification_result` | True | True | 2 |

Roles:

| Role | Superuser | Can log in | Bypasses RLS | Tables/views granted in public |
|---|---|---|---|---|
| nizam | True | True | True | 215 |
| nizam_api | False | True | False | 214 |

## 5. Migrations

165 applied, in order. File names are the migration's subject.

<details><summary>All applied migrations</summary>

| Version | sha256 (first 12) | Applied |
|---|---|---|
| 0000_extensions | 37030846c336 | 2026-09-03 13:07:38 |
| 0001_source_observation | f30e35dd2123 | 2026-09-03 13:07:38 |
| 0002_extraction | a97525116646 | 2026-09-03 13:07:39 |
| 0003_extraction_attempt | b4d2e3acb047 | 2026-09-03 13:07:39 |
| 0004_legal_core | 3a92a68e7e46 | 2026-09-03 13:07:40 |
| 0005_instrument_duplicates | ec0eadceed6e | 2026-09-03 13:07:41 |
| 0006_block_accounting | 685b70ddb19b | 2026-09-03 13:07:41 |
| 0007_block_role_constraint | 8d7a5d9b6d20 | 2026-09-03 13:07:41 |
| 0008_block_cascade | 83197dcf7705 | 2026-09-03 13:07:42 |
| 0009_role_unstructured | 6f3213813f84 | 2026-09-03 13:07:42 |
| 0010_unstructured_constraint | 3e0d197c21e0 | 2026-09-03 13:07:43 |
| 0011_toc_entry | 967c248a4f4c | 2026-09-03 13:07:43 |
| 0012_non_destructive_revisions | 300aba328e18 | 2026-09-03 13:07:44 |
| 0013_acquisition_attempt | a05f27e57c62 | 2026-09-03 13:07:44 |
| 0014_robust_ltree_index | 1a0ef26b9b2d | 2026-09-03 13:07:45 |
| 0015_page_visibility_geometry | 14f29c36ebc4 | 2026-09-03 13:07:45 |
| 0016_quality_evidence | 36da13448600 | 2026-09-03 13:07:46 |
| 0017_active_provision_path_index | bc619353e397 | 2026-09-03 13:07:46 |
| 0018_provision_ancestor_index | 7d6b232c2b33 | 2026-09-03 13:07:46 |
| 0019_revision_archive_manifest | adfc7d10837d | 2026-09-03 13:07:47 |
| 0020_fk_delete_indexes | 641107014c92 | 2026-09-03 13:07:47 |
| 0021_document_quality_status | b3438151c770 | 2026-09-03 19:46:26 |
| 0022_document_quality_status_scope | 3a653b4bf7e9 | 2026-09-03 20:29:11 |
| 0023_instrument_revision_archive_manifest | 68506519e25c | 2026-09-04 01:45:14 |
| 0024_toc_source_evidence | 6ab195eabe7c | 2026-09-04 02:08:07 |
| 0025_segmentation_curation_patch | 0a0afcec294a | 2026-09-04 02:38:31 |
| 0026_remaining_fk_indexes | 7188361b9e00 | 2026-09-06 13:54:36 |
| 0027_prune_synthetic_ancestors | e742b640ff56 | 2026-09-06 14:51:33 |
| 0028_sparse_ocr_source_reviews | f339f07e7f16 | 2026-09-06 16:06:14 |
| 0029_table_ocr_source_review | 1c5f7ac878ed | 2026-09-06 16:18:41 |
| 0030_release_quality_boundary | cb97bc0268db | 2026-09-06 21:20:45 |
| 0031_ocr_candidate_adjudication | ad0d39a25445 | 2026-09-07 08:05:55 |
| 0032_ocr_adjudication_evidence | 0bb0fec67392 | 2026-09-07 21:51:20 |
| 0033_ocr_queue_scope | 53fcce116067 | 2026-09-07 21:52:38 |
| 0034_ocr_queue_null_scope | c122328395cb | 2026-09-07 21:53:18 |
| 0035_structural_adjudication | cbc37dece874 | 2026-09-08 11:30:11 |
| 0036_release_identity_and_resolution | 107ed059005f | 2026-09-08 20:25:49 |
| 0037_complete_toc_release_boundary | a3235d351795 | 2026-09-09 06:57:42 |
| 0038_multi_instrument_boundaries | ccd8554da4ff | 2026-09-09 07:32:24 |
| 0039_structural_candidate_fk_indexes | 02dd3a39b167 | 2026-09-09 12:47:06 |
| 0040_multi_expression_materialization | 7d2cd061904a | 2026-09-09 17:53:16 |
| 0041_pgcrypto_evidence_hashes | 92cae3d2e043 | 2026-09-09 18:36:44 |
| 0042_toc_gap_adjudication | 134bb152aef4 | 2026-09-09 23:28:41 |
| 0043_toc_gap_entry_identity | 891b6564ad2b | 2026-09-09 23:35:47 |
| 0044_toc_part_entry_kind | 5f1aa7f0ee51 | 2026-09-10 11:51:38 |
| 0045_toc_disposition_assertion | bcc9ac1eb6ff | 2026-09-11 12:49:23 |
| 0046_toc_disposition_stable_identity | 24e495b30765 | 2026-09-11 13:01:52 |
| 0047_acquisition_exception | 497137062e21 | 2026-09-11 20:47:05 |
| 0048_acquisition_exception_honest_reasons | d8656e0fbc9c | 2026-09-11 20:47:55 |
| 0049_expression_source_spans | 32da14949cdf | 2026-09-12 14:41:04 |
| 0050_assistant_page_review | 3ed74da52528 | 2026-09-12 20:54:28 |
| 0051_toc_entry_source_offset | 24aeb09b664c | 2026-09-19 13:49:56 |
| 0052_toc_disposition_supersession_not_ordinal | 05b4ea2fca67 | 2026-09-20 14:07:28 |
| 0053_heading_mislabel_census | 676708aff3cc | 2026-09-20 14:10:12 |
| 0054_source_incompleteness | 59a069ed29df | 2026-09-21 08:22:41 |
| 0055_acquisition_attempt_unchanged_copy | f2f85328e8f0 | 2026-09-21 08:23:47 |
| 0056_segmentation_profile_pin | 00caf4cac103 | 2026-09-25 19:35:02 |
| 0057_segmentation_profile_v2 | 434968bff3ee | 2026-09-25 22:35:21 |
| 0058_segmentation_profile_v3 | f0fadee05f2d | 2026-09-26 04:27:31 |
| 0059_segmentation_profile_v4 | 463faf785ea8 | 2026-09-26 17:43:46 |
| 0060_toc_gap_source_incomplete | 6c6175e4a1df | 2026-10-06 15:43:36 |
| 0061_toc_disposition_withdrawal | 5544353e9a08 | 2026-10-08 05:46:12 |
| 0062_source_same_text_copy | 7dcc430f0598 | 2026-10-10 16:24:38 |
| 0063_undated_instrument | a377516be263 | 2026-10-10 16:24:38 |
| 0064_historical_expression | 5c1f4670578e | 2026-10-14 15:57:34 |
| 0065_source_non_authoritative_copy | e15e6ca0b92f | 2026-10-20 11:40:34 |
| 0066_statutory_repeal | 55551b0de59b | 2026-10-20 16:32:28 |
| 0067_instrument_supersession | 0e53b81d9599 | 2026-10-21 22:05:29 |
| 0068_segmentation_profile_v5 | 0b8bd6cc46ff | 2026-10-24 12:27:02 |
| 0069_release_view_one_row_per_instrument | 2d8374b9eb05 | 2026-11-11 13:36:32 |
| 0070_instrument_metadata_assertion | bfddf85dea00 | 2026-11-11 17:42:41 |
| 0071_operative_provision | d2a979e1f799 | 2026-11-11 18:10:49 |
| 0072_amendment_reference | a8807f382ee4 | 2026-11-11 18:27:43 |
| 0073_amendment_reference_cited_jurisdiction | 7b814a0a1f89 | 2026-11-11 18:33:00 |
| 0074_amendment_reference_resolution_by_name | 95631cbf71b5 | 2026-11-11 18:34:01 |
| 0075_consolidated_twin | 82c91a545b17 | 2026-11-11 22:36:43 |
| 0076_consolidated_twin_reviewed_title | 46449a75074a | 2026-11-11 22:38:33 |
| 0077_operative_provision_law_level_repeal | f38754c55975 | 2026-11-11 22:41:16 |
| 0078_citation_abbreviation | 1d35550de662 | 2026-11-14 14:48:28 |
| 0079_legal_edge_view | 473e6384b4bf | 2026-11-14 15:39:32 |
| 0080_amendment_reference_ajk | ec48db6da243 | 2026-11-15 03:03:33 |
| 0081_title_key_portal_repeal_note | 325b0b78d3db | 2026-11-16 07:23:56 |
| 0082_instrument_status_in_force | 40b450d082ef | 2026-11-16 07:40:17 |
| 0083_instrument_long_title | a94e15a829e5 | 2026-11-16 10:24:03 |
| 0084_amendment_reference_resolution_widened | a439ebf83510 | 2026-11-16 10:34:10 |
| 0085_ordinance_lapsed | 09cfd3b00697 | 2026-11-16 10:38:40 |
| 0086_territory_reach | 1cf19c2cf5af | 2026-11-16 10:47:30 |
| 0087_territory_reach_refined | 1a2f6010e88b | 2026-11-16 10:50:19 |
| 0088_instrument_currency | 99ba37585382 | 2026-11-16 11:35:52 |
| 0089_delegation_empowers | 27d5d8e26da3 | 2026-11-16 12:22:35 |
| 0090_currency_subordinate_of_historical_law | 58fbc3e6ad75 | 2026-11-16 12:28:26 |
| 0091_ordinance_lapse_before_2010 | 1833c8c3f8ca | 2026-11-16 13:15:32 |
| 0092_ordinance_lapse_ajk | cf23fb04fc99 | 2026-11-16 13:20:32 |
| 0093_currency_reach_per_instrument | 9c12be1ef08f | 2026-11-16 13:31:20 |
| 0094_serving_snapshot | 0f2f931354e2 | 2026-11-16 13:43:24 |
| 0095_territorial_extent_and_repeal | a5f942caf95c | 2026-11-16 16:19:27 |
| 0096_text_known_from | e5f21ff1d582 | 2026-11-16 16:41:22 |
| 0097_text_known_from_markers | b0662476a551 | 2026-11-16 16:44:20 |
| 0098_text_known_from_per_law | fd7fc0820267 | 2026-11-16 16:46:56 |
| 0099_amendment_marks_stricter | 541b2448534a | 2026-11-16 16:49:39 |
| 0100_territory_exit_null_safe | 11c7c6227cb9 | 2026-11-16 16:54:40 |
| 0101_metadata_year_and_kind | e88a80d9eb0e | 2026-11-16 21:30:25 |
| 0102_provision_repeal | 7ac3daaf2a9f | 2026-11-16 22:02:16 |
| 0103_provision_survival | 05069e600c29 | 2026-11-16 22:26:10 |
| 0104_instrument_title_search | 3c69e7ee9da4 | 2026-11-16 23:39:59 |
| 0105_serving_title_search | c2cf5ba551ba | 2026-11-16 23:42:25 |
| 0106_boundary_candidate_survives_prune | 9e28d0c62a6b | 2026-11-17 19:57:19 |
| 0107_law_citation_count | e25bcb92e314 | 2026-11-17 21:20:45 |
| 0108_chunk_and_lexical | 11a620aa4773 | 2026-11-18 17:37:23 |
| 0109_embedding_generation | 680461b16536 | 2026-11-18 21:29:44 |
| 0110_chunk_jurisdiction | eeb2b55c5337 | 2026-11-18 21:41:42 |
| 0111_chunk_embedding_hnsw | a85b0f3c58a5 | 2026-11-19 03:18:30 |
| 0112_embedding_generation_per_device | 779a266aaf11 | 2026-11-19 11:12:28 |
| 0113_chunk_embedding_gpu | 5e905c4a3da0 | 2026-11-19 19:19:15 |
| 0114_provision_links | 4961362af61a | 2026-11-20 18:36:29 |
| 0115_provision_reference_in_heading | c33e2f9727b0 | 2026-11-20 20:09:11 |
| 0116_source_not_law | de1156742d95 | 2026-11-21 03:13:23 |
| 0117_notification_unit | 6861e7868d91 | 2026-11-21 19:47:22 |
| 0118_courts_and_authority | d9eb518b34ab | 2026-11-22 15:11:39 |
| 0119_judgments | 94b9aadae162 | 2026-11-22 15:28:01 |
| 0120_judgment_search | b3a015d549e0 | 2026-11-22 15:49:42 |
| 0121_judgment_reference_law_basis | 91b59e0325b8 | 2026-11-22 15:53:41 |
| 0122_undated_judgments | f305c58bbc3c | 2026-11-22 19:20:40 |
| 0123_judicial_case | 69b75deac77b | 2026-11-23 09:37:42 |
| 0124_lhc_case_types | adb6818b54cf | 2026-11-23 12:50:23 |
| 0125_case_number_suffix | f75f2efcb258 | 2026-11-23 13:10:38 |
| 0126_phc_case_types | c9a95cd7df38 | 2026-11-23 15:37:47 |
| 0127_phc_court_aliases | 9adc926a2139 | 2026-11-23 15:45:50 |
| 0128_judgment_privacy | 46c4d2e2afc0 | 2026-11-23 19:18:55 |
| 0129_privacy_body_words | 40e406d742ee | 2026-11-23 20:14:58 |
| 0130_law_alias | b043784701ea | 2026-11-24 10:59:48 |
| 0131_jsr_alternates_index | f52e801f1696 | 2026-11-24 14:24:23 |
| 0132_shc_bhc_case_types | 9ad65115f59b | 2026-11-24 16:17:55 |
| 0133_shc_forms_and_alias | 6b613b2fe250 | 2026-11-24 16:32:36 |
| 0134_shc_forms_more | ef581c61505e | 2026-11-24 16:41:55 |
| 0135_judgment_lane_e1 | e495fb1d8e05 | 2026-11-24 19:40:22 |
| 0136_fcc_case_types | 0089429157c5 | 2026-11-24 21:25:57 |
| 0137_ajk_gb_courts | 1d8e2c2ead26 | 2026-11-25 02:11:34 |
| 0138_ajk_gb_case_types | 341695b8b1c2 | 2026-11-25 02:11:35 |
| 0139_reporter_citation | d33513b1eed8 | 2026-11-25 20:54:12 |
| 0140_ihc_case_types | ec8fb45f5cbb | 2026-11-26 08:26:16 |
| 0141_judgment_chunk_embedding_gpu | 446ea8c52abc | 2026-11-26 11:01:19 |
| 0142_fsc_case_types | 2ffde6f5406f | 2026-11-26 11:56:51 |
| 0143_judgment_lineage_link | 0266939e24aa | 2026-11-26 14:03:29 |
| 0144_judgment_recorded_outcome | e4a694b3e1cb | 2026-11-26 14:17:06 |
| 0145_case_treatment | 0077d8d07c04 | 2026-11-26 14:22:17 |
| 0146_judicial_invalidation | 8e9a01fb8f24 | 2026-11-26 14:34:47 |
| 0147_facets | 4f1a3cddf388 | 2026-11-26 14:51:08 |
| 0148_judgment_revision_archive_manifest | b39b70e7ee47 | 2026-11-27 17:47:27 |
| 0149_judgment_foreign_key_indexes | df901402966a | 2026-11-29 17:14:01 |
| 0150_provision_kind_division | bc8fd5170aa0 | 2026-11-29 17:14:01 |
| 0151_generation_record | b095efc9c8e7 | 2026-11-29 17:14:02 |
| 0152_generation_run_prompt_index | 15af16b7e28d | 2026-11-29 17:18:22 |
| 0153_judgment_summary_and_job | 7108854f73ad | 2026-12-06 07:00:16 |
| 0154_judgment_summary_source_digest | a76ac651599f | 2026-12-06 07:03:39 |
| 0155_judgment_summary_section_runs | 342b07009542 | 2026-12-06 07:21:04 |
| 0156_generation_run_audiences | b73052c77ae1 | 2026-12-06 19:07:25 |
| 0157_zina_ordinance_any_section | d34ae77e598c | 2026-12-07 13:59:21 |
| 0158_situation_label | d91929fb2a63 | 2026-12-18 07:33:09 |
| 0159_expiry_recorded_by_later_law | c36076381cf9 | 2026-12-25 15:48:32 |
| 0160_supersession_basis_rule_named | 0583787ad7dd | 2026-12-25 15:52:00 |
| 0161_provision_court_name | fa778c87a026 | 2026-12-25 15:58:59 |
| 0162_official_print_repeal_note | a2f1dd28225c | 2026-12-26 21:30:20 |
| 0163_api_role_and_question_retention | 4ae74b1c6eac | 2026-12-27 22:07:57 |
| 0164_provision_area_amendment | 29eba373aaa3 | 2027-01-02 09:49:36 |

</details>

## 6. Full schema

Every table in `public`: its columns, constraints, indexes, triggers and comment; then every view and materialized view with its columns and definition; then the functions. Partitions share their parent's columns and are listed in §3.

### Tables (113)

Index: [`acquisition_attempt`](#table-acquisition-attempt) · [`acquisition_exception`](#table-acquisition-exception) · [`amendment_reference`](#table-amendment-reference) · [`answer_claim`](#table-answer-claim) · [`answer_claim_evidence`](#table-answer-claim-evidence) · [`authority_rule`](#table-authority-rule) · [`blob`](#table-blob) · [`block_assignment_set`](#table-block-assignment-set) · [`case_treatment`](#table-case-treatment) · [`case_treatment_review`](#table-case-treatment-review) · [`case_type`](#table-case-type) · [`chunk`](#table-chunk) · [`chunk_embedding_gpu`](#table-chunk-embedding-gpu) · [`citation_abbreviation`](#table-citation-abbreviation) · [`consolidated_twin`](#table-consolidated-twin) · [`court`](#table-court) · [`court_alias`](#table-court-alias) · [`court_jurisdiction`](#table-court-jurisdiction) · [`court_superintendence`](#table-court-superintendence) · [`delegation_record`](#table-delegation-record) · [`document`](#table-document) · [`document_revision_archive_manifest`](#table-document-revision-archive-manifest) · [`embedding_generation`](#table-embedding-generation) · [`extraction_assertion`](#table-extraction-assertion) · [`extraction_attempt`](#table-extraction-attempt) · [`extraction_verification`](#table-extraction-verification) · [`generation_run`](#table-generation-run) · [`heading_mislabel_census`](#table-heading-mislabel-census) · [`heading_mislabel_finding`](#table-heading-mislabel-finding) · [`instrument`](#table-instrument) · [`instrument_expression_manifest`](#table-instrument-expression-manifest) · [`instrument_expression_span`](#table-instrument-expression-span) · [`instrument_facet`](#table-instrument-facet) · [`instrument_identity_resolution`](#table-instrument-identity-resolution) · [`instrument_metadata_assertion`](#table-instrument-metadata-assertion) · [`instrument_revision_archive_manifest`](#table-instrument-revision-archive-manifest) · [`instrument_source`](#table-instrument-source) · [`instrument_status_assertion`](#table-instrument-status-assertion) · [`instrument_supersession`](#table-instrument-supersession) · [`instrument_toc_entry`](#table-instrument-toc-entry) · [`job`](#table-job) · [`judgment`](#table-judgment) · [`judgment_block`](#table-judgment-block) · [`judgment_case`](#table-judgment-case) · [`judgment_case_reference`](#table-judgment-case-reference) · [`judgment_case_state`](#table-judgment-case-state) · [`judgment_chunk`](#table-judgment-chunk) · [`judgment_chunk_embedding_gpu`](#table-judgment-chunk-embedding-gpu) · [`judgment_display`](#table-judgment-display) · [`judgment_document`](#table-judgment-document) · [`judgment_lineage`](#table-judgment-lineage) · [`judgment_lineage_link`](#table-judgment-lineage-link) · [`judgment_link_state`](#table-judgment-link-state) · [`judgment_opinion`](#table-judgment-opinion) · [`judgment_paragraph`](#table-judgment-paragraph) · [`judgment_recorded_outcome`](#table-judgment-recorded-outcome) · [`judgment_relation`](#table-judgment-relation) · [`judgment_revision_archive_manifest`](#table-judgment-revision-archive-manifest) · [`judgment_sensitivity`](#table-judgment-sensitivity) · [`judgment_source`](#table-judgment-source) · [`judgment_statute_reference`](#table-judgment-statute-reference) · [`judgment_subject`](#table-judgment-subject) · [`judgment_summary`](#table-judgment-summary) · [`judicial_case`](#table-judicial-case) · [`judicial_invalidation_candidate`](#table-judicial-invalidation-candidate) · [`judicial_invalidation_review`](#table-judicial-invalidation-review) · [`law_alias`](#table-law-alias) · [`law_citation_count`](#table-law-citation-count) · [`official_print_repeal_note`](#table-official-print-repeal-note) · [`page`](#table-page) · [`page_ocr_adjudication`](#table-page-ocr-adjudication) · [`page_ocr_candidate`](#table-page-ocr-candidate) · [`prompt_artifact`](#table-prompt-artifact) · [`provider_completion`](#table-provider-completion) · [`provision`](#table-provision) · [`provision_ancestor`](#table-provision-ancestor) · [`provision_area_amendment`](#table-provision-area-amendment) · [`provision_block`](#table-provision-block) · [`provision_court_name`](#table-provision-court-name) · [`provision_definition`](#table-provision-definition) · [`provision_link_state`](#table-provision-link-state) · [`provision_reference`](#table-provision-reference) · [`provision_repeal`](#table-provision-repeal) · [`provision_survival`](#table-provision-survival) · [`provision_version`](#table-provision-version) · [`question_erasure`](#table-question-erasure) · [`reporter_citation`](#table-reporter-citation) · [`revision_archive_batch`](#table-revision-archive-batch) · [`schema_migration`](#table-schema-migration) · [`segmentation_boundary_adjudication`](#table-segmentation-boundary-adjudication) · [`segmentation_boundary_candidate`](#table-segmentation-boundary-candidate) · [`segmentation_curation_patch`](#table-segmentation-curation-patch) · [`segmentation_profile_pin`](#table-segmentation-profile-pin) · [`segmentation_run`](#table-segmentation-run) · [`segmentation_structural_adjudication`](#table-segmentation-structural-adjudication) · [`segmentation_structural_candidate`](#table-segmentation-structural-candidate) · [`sensitive_category`](#table-sensitive-category) · [`sensitive_category_rule`](#table-sensitive-category-rule) · [`sensitive_category_source`](#table-sensitive-category-source) · [`situation_label`](#table-situation-label) · [`source_incompleteness`](#table-source-incompleteness) · [`source_non_authoritative_copy`](#table-source-non-authoritative-copy) · [`source_not_law`](#table-source-not-law) · [`source_observation`](#table-source-observation) · [`source_same_text_copy`](#table-source-same-text-copy) · [`statutory_repeal`](#table-statutory-repeal) · [`taxonomy_version`](#table-taxonomy-version) · [`territorial_repeal`](#table-territorial-repeal) · [`text_block`](#table-text-block) · [`toc_disposition_assertion`](#table-toc-disposition-assertion) · [`toc_disposition_withdrawal`](#table-toc-disposition-withdrawal) · [`toc_gap_adjudication`](#table-toc-gap-adjudication) · [`verification_result`](#table-verification-result)

<a id="table-acquisition-attempt"></a>
#### `acquisition_attempt`

Append-only HTTP evidence for recovering failed official-source observations.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `source_observation_id` | bigint | not null |  |  |
| `requested_url` | text | not null |  |  |
| `final_url` | text |  |  |  |
| `http_status` | integer |  |  |  |
| `media_type` | text |  |  |  |
| `byte_length` | bigint |  |  |  |
| `response_sha256` | character(64) |  |  |  |
| `object_key` | text |  |  |  |
| `outcome` | text | not null |  | What the fetch returned. 'unchanged_copy' means the portal served the identical bytes already held -- evidence that a known-incomplete source cannot be improved by refetching it, never that the item is resolved. |
| `error` | text |  |  |  |
| `attempted_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `acquisition_attempt_byte_length_check` | check | `CHECK (((byte_length IS NULL) OR (byte_length >= 0)))` |
| `acquisition_attempt_outcome_check` | check | `CHECK ((outcome = ANY (ARRAY['recovered'::text, 'unchanged_copy'::text, 'http_error'::text, 'network_error'::text, 'invalid_pdf'::text])))` |
| `acquisition_attempt_response_sha256_check` | check | `CHECK (((response_sha256 IS NULL) OR (response_sha256 ~ '^[0-9a-f]{64}$'::text)))` |
| `acquisition_attempt_source_observation_id_fkey` | foreign key | `FOREIGN KEY (source_observation_id) REFERENCES source_observation(id) ON DELETE RESTRICT` |
| `acquisition_attempt_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `acquisition_attempt_observation` | 16 kB | `btree (source_observation_id, attempted_at DESC)` |
| `acquisition_attempt_pkey` | 16 kB | `btree (id)` |
| `acquisition_attempt_queue` | 16 kB | `btree (outcome, attempted_at DESC) WHERE (outcome <> 'recovered'::text)` |

<a id="table-acquisition-exception"></a>
#### `acquisition_exception`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `source_observation_id` | bigint | not null |  |  |
| `reason` | text | not null |  | What the dated attempts show, never an inference about the portal's intent. A 404 says the catalogued URL no longer resolves; it does not say the document was withdrawn. |
| `attempts_considered` | integer | not null |  |  |
| `first_attempt_at` | timestamp with time zone | not null |  |  |
| `last_attempt_at` | timestamp with time zone | not null |  |  |
| `observed_error` | text | not null |  |  |
| `evidence` | jsonb | not null |  |  |
| `asserted_by` | text | not null |  |  |
| `asserted_at` | timestamp with time zone | not null | `now()` |  |
| `supersedes_id` | bigint |  |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `acquisition_exception_asserted_by_check` | check | `CHECK ((btrim(asserted_by) <> ''::text))` |
| `acquisition_exception_attempts_considered_check` | check | `CHECK ((attempts_considered >= 1))` |
| `acquisition_exception_check` | check | `CHECK ((last_attempt_at >= first_attempt_at))` |
| `acquisition_exception_evidence_check` | check | `CHECK ((jsonb_typeof(evidence) = 'object'::text))` |
| `acquisition_exception_evidence_check1` | check | `CHECK ((evidence ? 'reviewer_type'::text))` |
| `acquisition_exception_evidence_check2` | check | `CHECK ((evidence ? 'attempt_ids'::text))` |
| `acquisition_exception_observed_error_check` | check | `CHECK ((btrim(observed_error) <> ''::text))` |
| `acquisition_exception_reason_check` | check | `CHECK ((reason = ANY (ARRAY['catalogued_url_no_longer_resolves'::text, 'portal_rejects_the_request'::text, 'served_content_is_not_a_pdf'::text, 'no_english_pdf_published'::text, 'no_pdf_url_catalogued'::text])))` |
| `acquisition_exception_source_observation_id_fkey` | foreign key | `FOREIGN KEY (source_observation_id) REFERENCES source_observation(id) ON DELETE RESTRICT` |
| `acquisition_exception_supersedes_id_fkey` | foreign key | `FOREIGN KEY (supersedes_id) REFERENCES acquisition_exception(id) ON DELETE RESTRICT` |
| `acquisition_exception_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `acquisition_exception_observation` | 16 kB | `btree (source_observation_id, asserted_at DESC, id DESC)` |
| `acquisition_exception_pkey` | 16 kB | `btree (id)` |

| Trigger | Definition |
|---|---|
| `acquisition_exception_guard` | `CREATE TRIGGER acquisition_exception_guard BEFORE INSERT ON public.acquisition_exception FOR EACH ROW EXECUTE FUNCTION check_acquisition_exception()` |

<a id="table-amendment-reference"></a>
#### `amendment_reference`

Append-only: one printed amendment footnote entry of one expression (verbatim), parsed into operation(s), the cited amending law and any w.e.f. date, with the body block carrying the same marker on the page. Resolved by v_amendment_reference_current. Records the docs/03b amends relation, not version history. Migration 0072.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `source_observation_id` | bigint | not null |  |  |
| `expression_ordinal` | smallint | not null |  |  |
| `footnote_block_id` | bigint | not null |  |  |
| `entry_ordinal` | smallint | not null |  |  |
| `source_page` | integer | not null |  |  |
| `marker` | text |  |  |  |
| `footnote_text` | text | not null |  |  |
| `operations` | text[] | not null |  |  |
| `cited_text` | text | not null |  |  |
| `cited_title` | text |  |  |  |
| `cited_kind` | text |  |  |  |
| `cited_number` | text |  |  |  |
| `cited_year` | smallint |  |  |  |
| `cited_section` | text |  |  |  |
| `effective_from` | date |  |  |  |
| `target_block_id` | bigint |  |  |  |
| `assertion` | text | not null |  |  |
| `method` | text | not null |  |  |
| `evidence` | jsonb | not null |  |  |
| `recorded_by` | text | not null |  |  |
| `recorded_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `amendment_reference_assertion_check` | check | `CHECK ((assertion = ANY (ARRAY['recorded'::text, 'withdrawn'::text])))` |
| `amendment_reference_cited_kind_check` | check | `CHECK (((cited_kind IS NULL) OR (cited_kind = ANY (ARRAY['act'::text, 'ordinance'::text, 'order'::text, 'regulation'::text]))))` |
| `amendment_reference_cited_text_check` | check | `CHECK ((btrim(cited_text) <> ''::text))` |
| `amendment_reference_cited_year_check` | check | `CHECK (((cited_year IS NULL) OR ((cited_year >= 1800) AND (cited_year <= 2100))))` |
| `amendment_reference_entry_ordinal_check` | check | `CHECK ((entry_ordinal >= 0))` |
| `amendment_reference_evidence_check` | check | `CHECK (COALESCE(((jsonb_typeof(evidence) = 'object'::text) AND (btrim((evidence ->> 'reviewer_type'::text)) <> ''::text)), false))` |
| `amendment_reference_expression_ordinal_check` | check | `CHECK ((expression_ordinal >= 0))` |
| `amendment_reference_footnote_block_id_check` | check | `CHECK ((footnote_block_id > 0))` |
| `amendment_reference_footnote_text_check` | check | `CHECK ((btrim(footnote_text) <> ''::text))` |
| `amendment_reference_method_check` | check | `CHECK ((btrim(method) <> ''::text))` |
| `amendment_reference_operations_check` | check | `CHECK (((cardinality(operations) > 0) AND (operations <@ ARRAY['substituted'::text, 'inserted'::text, 'added'::text, 'omitted'::text, 'renumbered'::text, 'repealed'::text, 'amended'::text])))` |
| `amendment_reference_recorded_by_check` | check | `CHECK ((btrim(recorded_by) <> ''::text))` |
| `amendment_reference_source_page_check` | check | `CHECK ((source_page > 0))` |
| `amendment_reference_target_block_id_check` | check | `CHECK (((target_block_id IS NULL) OR (target_block_id > 0)))` |
| `amendment_reference_source_observation_id_fkey` | foreign key | `FOREIGN KEY (source_observation_id) REFERENCES source_observation(id) ON DELETE RESTRICT` |
| `amendment_reference_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `amendment_reference_key` | 1,016 kB | `btree (source_observation_id, expression_ordinal, footnote_block_id, entry_ordinal, recorded_at DESC, id DESC)` |
| `amendment_reference_pkey` | 352 kB | `btree (id)` |

| Trigger | Definition |
|---|---|
| `amendment_reference_guard` | `CREATE TRIGGER amendment_reference_guard BEFORE INSERT OR DELETE OR UPDATE ON public.amendment_reference FOR EACH ROW EXECUTE FUNCTION check_amendment_reference()` |
| `amendment_reference_no_truncate` | `CREATE TRIGGER amendment_reference_no_truncate BEFORE TRUNCATE ON public.amendment_reference FOR EACH STATEMENT EXECUTE FUNCTION check_amendment_reference()` |

<a id="table-answer-claim"></a>
#### `answer_claim`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `run_id` | uuid | not null |  |  |
| `claim_id` | text | not null |  |  |
| `block_id` | text | not null |  |  |
| `block_kind` | text | not null |  |  |
| `ordinal` | integer | not null |  |  |
| `text` | text | not null |  |  |
| `epistemic` | text | not null |  |  |
| `risk_tags` | text[] | not null | `'{}'::text[]` |  |
| `status` | text | not null |  |  |
| `reason` | text |  |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `answer_claim_check` | check | `CHECK (((status = 'rejected'::text) = (reason IS NOT NULL)))` |
| `answer_claim_status_check` | check | `CHECK ((status = ANY (ARRAY['rendered'::text, 'rejected'::text])))` |
| `answer_claim_run_id_fkey` | foreign key | `FOREIGN KEY (run_id) REFERENCES generation_run(id)` |
| `answer_claim_pkey` | primary key | `PRIMARY KEY (run_id, claim_id)` |

| Index | Size | Definition |
|---|---|---|
| `answer_claim_pkey` | 224 kB | `btree (run_id, claim_id)` |

| Trigger | Definition |
|---|---|
| `answer_claim_append_only` | `CREATE TRIGGER answer_claim_append_only BEFORE DELETE OR UPDATE ON public.answer_claim FOR EACH ROW EXECUTE FUNCTION generation_record_append_only()` |

| Policy | Command | Roles | Using | With check |
|---|---|---|---|---|
| `api_adds` | INSERT | nizam_api |  | true |
| `api_reads` | SELECT | nizam_api | true |  |

<a id="table-answer-claim-evidence"></a>
#### `answer_claim_evidence`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `run_id` | uuid | not null |  |  |
| `claim_id` | text | not null |  |  |
| `ordinal` | integer | not null |  |  |
| `handle` | text | not null |  |  |
| `role` | text | not null |  |  |
| `kind` | text | not null |  |  |
| `node_id` | uuid | not null |  |  |
| `version_ids` | uuid[] | not null | `'{}'::uuid[]` |  |
| `span_start` | integer |  |  |  |
| `span_end` | integer |  |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `answer_claim_evidence_check` | check | `CHECK ((((span_start IS NULL) = (span_end IS NULL)) AND ((span_start IS NULL) OR (span_start < span_end))))` |
| `answer_claim_evidence_handle_check` | check | `CHECK ((handle ~ '^E[1-9][0-9]*$'::text))` |
| `answer_claim_evidence_kind_check` | check | `CHECK ((kind = ANY (ARRAY['provision'::text, 'judgment_paragraph'::text])))` |
| `answer_claim_evidence_run_id_claim_id_fkey` | foreign key | `FOREIGN KEY (run_id, claim_id) REFERENCES answer_claim(run_id, claim_id)` |
| `answer_claim_evidence_pkey` | primary key | `PRIMARY KEY (run_id, claim_id, ordinal)` |

| Index | Size | Definition |
|---|---|---|
| `answer_claim_evidence_pkey` | 296 kB | `btree (run_id, claim_id, ordinal)` |
| `ix_answer_claim_evidence_node` | 88 kB | `btree (node_id)` |

| Trigger | Definition |
|---|---|
| `answer_claim_evidence_append_only` | `CREATE TRIGGER answer_claim_evidence_append_only BEFORE DELETE OR UPDATE ON public.answer_claim_evidence FOR EACH ROW EXECUTE FUNCTION generation_record_append_only()` |

| Policy | Command | Roles | Using | With check |
|---|---|---|---|---|
| `api_adds` | INSERT | nizam_api |  | true |
| `api_reads` | SELECT | nizam_api | true |  |

<a id="table-authority-rule"></a>
#### `authority_rule`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `deciding_court` | text |  |  |  |
| `deciding_class` | text |  |  |  |
| `receiving` | text | not null |  |  |
| `except_court` | text |  |  |  |
| `effect` | text | not null | `'binding'::text` |  |
| `scope` | text | not null | `'question_of_law'::text` |  |
| `subject` | text | not null | `'all'::text` |  |
| `subject_to` | text[] | not null | `'{}'::text[]` |  |
| `validity` | daterange | not null |  |  |
| `basis` | text | not null |  |  |
| `source_observation_id` | bigint |  |  |  |
| `source_expression_ordinal` | integer |  |  |  |
| `source_unit` | text |  |  |  |
| `source_quote` | text |  |  |  |
| `source_paragraph_id` | uuid |  |  |  |
| `recorded_by` | text | not null |  |  |
| `recorded_at` | timestamp with time zone | not null | `now()` |  |
| `withdrawn_at` | timestamp with time zone |  |  |  |
| `withdrawn_reason` | text |  |  |  |
| `deciding_key` | text |  | `COALESCE(deciding_court, ('class:'::text \|\| deciding_class))` |  |
| `territories` | jurisdiction[] | not null |  | D-141: the territories the rule's printed words reach. "in Pakistan": fed and Art. 1(2)(a)-(b) (the four Provinces and ICT); "in Azad Jammu and Kashmir": ajk; "in the Gilgit-Baltistan": gb. A court outside them is NotRecorded by the rule, never bound or freed by it. |

| Constraint | Kind | Definition |
|---|---|---|
| `authority_rule_basis_check` | check | `CHECK ((basis = ANY (ARRAY['dated_text'::text, 'commencement'::text, 'continuity_from_amendment_records'::text, 'case_law'::text])))` |
| `authority_rule_deciding_class_check` | check | `CHECK ((deciding_class = ANY (ARRAY['constitutional_apex'::text, 'apex'::text, 'shariat'::text, 'high_court'::text])))` |
| `authority_rule_effect_check` | check | `CHECK ((effect = 'binding'::text))` |
| `authority_rule_receiving_check` | check | `CHECK ((receiving = ANY (ARRAY['all_other_courts'::text, 'courts_subordinate_to_deciding'::text, 'high_courts_and_their_subordinate_courts'::text, 'same_court_smaller_bench'::text])))` |
| `authority_rule_scope_check` | check | `CHECK ((scope = 'question_of_law'::text))` |
| `authority_rule_subject_check` | check | `CHECK ((subject = ANY (ARRAY['all'::text, 'shariat_chapter_3A'::text])))` |
| `authority_rule_validity_check` | check | `CHECK ((NOT isempty(validity)))` |
| `ck_authority_bench_rule` | check | `CHECK (((receiving = 'same_court_smaller_bench'::text) <= (basis = 'case_law'::text)))` |
| `ck_authority_case_law` | check | `CHECK (((basis = 'case_law'::text) = (source_paragraph_id IS NOT NULL)))` |
| `ck_authority_one_decider` | check | `CHECK ((num_nonnulls(deciding_court, deciding_class) = 1))` |
| `ck_authority_one_source` | check | `CHECK ((((source_paragraph_id IS NULL) AND (source_observation_id IS NOT NULL) AND (source_expression_ordinal IS NOT NULL) AND (source_unit IS NOT NULL) AND (source_quote IS NOT NULL)) OR ((source_paragraph_id IS NOT NULL) AND (source_observation_id IS NULL) AND (source_expression_ordinal IS NULL) AND (source_unit IS NULL) AND (source_quote IS NULL))))` |
| `ck_authority_territories` | check | `CHECK ((cardinality(territories) > 0))` |
| `authority_rule_deciding_court_fkey` | foreign key | `FOREIGN KEY (deciding_court) REFERENCES court(code)` |
| `authority_rule_except_court_fkey` | foreign key | `FOREIGN KEY (except_court) REFERENCES court(code)` |
| `authority_rule_source_observation_id_fkey` | foreign key | `FOREIGN KEY (source_observation_id) REFERENCES source_observation(id)` |
| `authority_rule_pkey` | primary key | `PRIMARY KEY (id)` |
| `authority_rule_no_overlap` | exclusion | `EXCLUDE USING gist (deciding_key WITH =, receiving WITH =, subject WITH =, validity WITH &&) WHERE ((withdrawn_at IS NULL))` |

| Index | Size | Definition |
|---|---|---|
| `authority_rule_no_overlap` | 8 kB | `gist (deciding_key, receiving, subject, validity) WHERE (withdrawn_at IS NULL)` |
| `authority_rule_pkey` | 16 kB | `btree (id)` |

| Trigger | Definition |
|---|---|
| `authority_rule_append_only` | `CREATE TRIGGER authority_rule_append_only BEFORE DELETE OR UPDATE ON public.authority_rule FOR EACH ROW EXECUTE FUNCTION court_record_append_only()` |

<a id="table-blob"></a>
#### `blob`

Byte identity. Doc 02 §7: "Byte identity is the SHA-256 hash."

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `sha256` | character(64) | not null |  |  |
| `source_id` | text | not null |  |  |
| `object_key` | text | not null |  |  |
| `byte_length` | bigint | not null |  |  |
| `media_type` | text | not null | `'application/pdf'::text` |  |
| `first_seen` | timestamp with time zone |  |  |  |
| `created_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `blob_byte_length_check` | check | `CHECK ((byte_length > 0))` |
| `blob_sha256_check` | check | `CHECK ((sha256 ~ '^[0-9a-f]{64}$'::text))` |
| `blob_pkey` | primary key | `PRIMARY KEY (sha256)` |

| Index | Size | Definition |
|---|---|---|
| `blob_pkey` | 976 kB | `btree (sha256)` |
| `blob_source` | 96 kB | `btree (source_id)` |

<a id="table-block-assignment-set"></a>
#### `block_assignment_set`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | uuid | not null | `gen_random_uuid()` |  |
| `document_id` | bigint | not null |  |  |
| `source_observation_id` | bigint | not null |  |  |
| `instrument_id` | uuid |  |  |  |
| `segmenter` | text | not null | `'legacy-before-0012'::text` |  |
| `is_active` | boolean | not null | `true` |  |
| `supersedes_set_id` | uuid |  |  |  |
| `retired_at` | timestamp with time zone |  |  |  |
| `created_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `block_assignment_set_check` | check | `CHECK (((instrument_id IS NULL) OR is_active OR (retired_at IS NOT NULL)))` |
| `block_assignment_set_document_id_fkey` | foreign key | `FOREIGN KEY (document_id) REFERENCES document(id) ON DELETE RESTRICT` |
| `block_assignment_set_instrument_id_fkey` | foreign key | `FOREIGN KEY (instrument_id) REFERENCES instrument(id) ON DELETE RESTRICT` |
| `block_assignment_set_source_observation_id_fkey` | foreign key | `FOREIGN KEY (source_observation_id) REFERENCES source_observation(id) ON DELETE RESTRICT` |
| `block_assignment_set_supersedes_set_id_fkey` | foreign key | `FOREIGN KEY (supersedes_set_id) REFERENCES block_assignment_set(id) ON DELETE RESTRICT` |
| `block_assignment_set_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `assignment_document` | 456 kB | `btree (document_id, created_at DESC)` |
| `block_assignment_instrument` | 384 kB | `btree (instrument_id) WHERE (instrument_id IS NOT NULL)` |
| `block_assignment_set_pkey` | 424 kB | `btree (id)` |
| `uq_assignment_active_observation` | 256 kB | `btree (source_observation_id) WHERE is_active` |

<a id="table-case-treatment"></a>
#### `case_treatment`

A judgment's treatment of a case it cites (D-160): derived by nizam.workers.case_treatments from the court's own words in the citation's sentence; machine candidates; negative ones shown only when lawyer_verified. A35.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `judgment_id` | uuid | not null |  |  |
| `decided_on` | date | not null |  |  |
| `paragraph_id` | uuid | not null |  |  |
| `cite_start` | integer | not null |  |  |
| `cite_end` | integer | not null |  |  |
| `sentence_start` | integer | not null |  |  |
| `sentence_end` | integer | not null |  |  |
| `dst_case_key` | text | not null |  |  |
| `dst_judgment_id` | uuid |  |  |  |
| `treatment` | text | not null |  |  |
| `method` | text | not null | `'grammar'::text` |  |
| `review_key` | character(64) | not null |  |  |
| `review_status` | text | not null | `'machine_candidate'::text` |  |
| `builder` | text | not null |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `case_treatment_method_check` | check | `CHECK ((method = ANY (ARRAY['grammar'::text, 'model'::text, 'human'::text])))` |
| `case_treatment_review_status_check` | check | `CHECK ((review_status = ANY (ARRAY['machine_candidate'::text, 'lawyer_verified'::text, 'contested'::text, 'rejected'::text])))` |
| `case_treatment_treatment_check` | check | `CHECK ((treatment = ANY (ARRAY['applied'::text, 'followed'::text, 'approved'::text, 'explained'::text, 'distinguished'::text, 'overruled'::text, 'per_incuriam'::text, 'disapproved'::text])))` |
| `ck_case_treatment_spans` | check | `CHECK (((sentence_start <= cite_start) AND (cite_end <= sentence_end)))` |
| `case_treatment_judgment_id_decided_on_fkey` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment(id, decided_on)` |
| `case_treatment_judgment_id_decided_on_fkey1` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p_pre2010(id, decided_on)` |
| `case_treatment_judgment_id_decided_on_fkey10` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2018(id, decided_on)` |
| `case_treatment_judgment_id_decided_on_fkey11` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2019(id, decided_on)` |
| `case_treatment_judgment_id_decided_on_fkey12` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2020(id, decided_on)` |
| `case_treatment_judgment_id_decided_on_fkey13` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2021(id, decided_on)` |
| `case_treatment_judgment_id_decided_on_fkey14` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2022(id, decided_on)` |
| `case_treatment_judgment_id_decided_on_fkey15` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2023(id, decided_on)` |
| `case_treatment_judgment_id_decided_on_fkey16` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2024(id, decided_on)` |
| `case_treatment_judgment_id_decided_on_fkey17` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2025(id, decided_on)` |
| `case_treatment_judgment_id_decided_on_fkey18` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2026(id, decided_on)` |
| `case_treatment_judgment_id_decided_on_fkey19` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2027(id, decided_on)` |
| `case_treatment_judgment_id_decided_on_fkey2` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2010(id, decided_on)` |
| `case_treatment_judgment_id_decided_on_fkey3` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2011(id, decided_on)` |
| `case_treatment_judgment_id_decided_on_fkey4` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2012(id, decided_on)` |
| `case_treatment_judgment_id_decided_on_fkey5` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2013(id, decided_on)` |
| `case_treatment_judgment_id_decided_on_fkey6` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2014(id, decided_on)` |
| `case_treatment_judgment_id_decided_on_fkey7` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2015(id, decided_on)` |
| `case_treatment_judgment_id_decided_on_fkey8` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2016(id, decided_on)` |
| `case_treatment_judgment_id_decided_on_fkey9` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2017(id, decided_on)` |
| `case_treatment_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `case_treatment_pkey` | 72 kB | `btree (id)` |
| `ix_case_treatment_dst` | 56 kB | `btree (dst_case_key)` |
| `ix_case_treatment_judgment` | 64 kB | `btree (judgment_id)` |

<a id="table-case-treatment-review"></a>
#### `case_treatment_review`

Reviews of case treatments (D-160), append-only evidence keyed by treatment.review_key; the latest wins.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `review_key` | character(64) | not null |  |  |
| `decision` | text | not null |  |  |
| `reviewer` | text | not null |  |  |
| `note` | text |  |  |  |
| `reviewed_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `case_treatment_review_decision_check` | check | `CHECK ((decision = ANY (ARRAY['lawyer_verified'::text, 'contested'::text, 'rejected'::text])))` |
| `case_treatment_review_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `case_treatment_review_pkey` | 8 kB | `btree (id)` |
| `ix_case_treatment_review_key` | 8 kB | `btree (review_key, reviewed_at DESC)` |

| Trigger | Definition |
|---|---|
| `tr_case_treatment_review_append_only` | `CREATE TRIGGER tr_case_treatment_review_append_only BEFORE DELETE OR UPDATE ON public.case_treatment_review FOR EACH ROW EXECUTE FUNCTION case_treatment_review_append_only()` |

<a id="table-case-type"></a>
#### `case_type`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `code` | text | not null |  |  |
| `court_code` | text | not null |  |  |
| `name` | text | not null |  |  |
| `kind` | text | not null |  |  |
| `area` | text | not null |  |  |
| `printed_forms` | text[] | not null |  |  |
| `recorded_by` | text | not null |  |  |
| `recorded_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `case_type_area_check` | check | `CHECK ((area = ANY (ARRAY['civil'::text, 'criminal'::text, 'constitutional'::text, 'shariat'::text, 'mixed'::text])))` |
| `case_type_kind_check` | check | `CHECK ((kind = ANY (ARRAY['leave_petition'::text, 'appeal'::text, 'jail_petition'::text, 'original_petition'::text, 'suo_motu'::text, 'human_rights_case'::text, 'review'::text, 'misc_application'::text, 'intra_court_appeal'::text, 'reference'::text, 'shariat_appeal'::text, 'contempt'::text, 'bail'::text, 'writ'::text, 'revision'::text, 'suit'::text, 'other'::text])))` |
| `case_type_court_code_fkey` | foreign key | `FOREIGN KEY (court_code) REFERENCES court(code)` |
| `case_type_pkey` | primary key | `PRIMARY KEY (code)` |

| Index | Size | Definition |
|---|---|---|
| `case_type_pkey` | 16 kB | `btree (code)` |

<a id="table-chunk"></a>
#### `chunk`

Retrieval index artefact (docs/03 §3): offsets into one provision_version.text_normalised, never its text. Released versions only (A20). No chunk id leaves L2 (INV-4): retrieval returns provisions. A chunker or model change is TRUNCATE plus rebuild (tools/build_chunks.py), never an update (D-095).

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `version_id` | uuid | not null |  |  |
| `seq` | smallint | not null |  |  |
| `char_start` | integer | not null |  |  |
| `char_end` | integer | not null |  |  |
| `context_prefix` | text | not null |  |  |
| `embedding` | bit(1024) |  |  |  |
| `chunker` | text | not null |  |  |
| `created_at` | timestamp with time zone | not null | `now()` |  |
| `jurisdiction` | text | not null |  | subltree(provision.path, 0, 1) of the chunk's version, set by trigger (D-098): the dense search's scope filter runs inside the HNSW scan (docs/04 §4.2). Not a serving filter: the INV-5 gate still decides what is operative. |

| Constraint | Kind | Definition |
|---|---|---|
| `ck_seq` | check | `CHECK ((seq >= 0))` |
| `ck_span` | check | `CHECK (((char_start >= 0) AND (char_end > char_start)))` |
| `chunk_version_id_fkey` | foreign key | `FOREIGN KEY (version_id) REFERENCES provision_version(id) ON DELETE CASCADE` |
| `chunk_pkey` | primary key | `PRIMARY KEY (id)` |
| `uq_chunk` | unique | `UNIQUE (version_id, seq)` |

| Index | Size | Definition |
|---|---|---|
| `chunk_pkey` | 31.6 MB | `btree (id)` |
| `ix_chunk_hnsw` | 487.1 MB | `hnsw (embedding bit_hamming_ops) WITH (m='16', ef_construction='64')` |
| `ix_chunk_jurisdiction` | 11.4 MB | `btree (jurisdiction)` |
| `uq_chunk` | 72.2 MB | `btree (version_id, seq)` |

| Trigger | Definition |
|---|---|
| `tr_chunk_jurisdiction` | `CREATE TRIGGER tr_chunk_jurisdiction BEFORE INSERT OR UPDATE OF version_id, jurisdiction ON public.chunk FOR EACH ROW EXECUTE FUNCTION chunk_jurisdiction()` |
| `tr_chunk_span_in_bounds` | `CREATE TRIGGER tr_chunk_span_in_bounds BEFORE INSERT OR UPDATE OF version_id, char_start, char_end ON public.chunk FOR EACH ROW EXECUTE FUNCTION chunk_span_in_bounds()` |

<a id="table-chunk-embedding-gpu"></a>
#### `chunk_embedding_gpu`

The GPU embedding generation (D-099): Qwen3-Embedding-8B sign bits, one row per chunk, beside the CPU generation in chunk.embedding. Written only by tools/load_embeddings_gpu.py (whole load or top-up); audit A22.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `chunk_id` | bigint | not null |  |  |
| `generation_id` | integer | not null |  |  |
| `jurisdiction` | text | not null |  | chunk.jurisdiction, set by trigger: the dense scope filter inside the HNSW scan (docs/04 §4.2). Not a serving filter: the INV-5 gate still decides what is operative. |
| `bits` | bit(4096) | not null |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `chunk_embedding_gpu_chunk_id_fkey` | foreign key | `FOREIGN KEY (chunk_id) REFERENCES chunk(id) ON DELETE CASCADE` |
| `chunk_embedding_gpu_generation_id_fkey` | foreign key | `FOREIGN KEY (generation_id) REFERENCES embedding_generation(id)` |
| `chunk_embedding_gpu_pkey` | primary key | `PRIMARY KEY (chunk_id)` |

| Index | Size | Definition |
|---|---|---|
| `chunk_embedding_gpu_pkey` | 30.6 MB | `btree (chunk_id)` |
| `ix_chunk_embedding_gpu_generation` | 9.0 MB | `btree (generation_id)` |
| `ix_chunk_embedding_gpu_hnsw` | 935.1 MB | `hnsw (bits bit_hamming_ops) WITH (m='16', ef_construction='64')` |

| Trigger | Definition |
|---|---|
| `tr_chunk_embedding_gpu_jurisdiction` | `CREATE TRIGGER tr_chunk_embedding_gpu_jurisdiction BEFORE INSERT OR UPDATE OF chunk_id, jurisdiction ON public.chunk_embedding_gpu FOR EACH ROW EXECUTE FUNCTION chunk_embedding_gpu_jurisdiction()` |

<a id="table-citation-abbreviation"></a>
#### `citation_abbreviation`

Append-only: a printed citation abbreviation (F.A.O., 1975) and the instrument title it stands for, with the corpus print that shows it. Read by v_amendment_reference_current for citations with no parsed title. Migration 0078.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `abbreviation` | text | not null |  |  |
| `cited_year` | smallint | not null |  |  |
| `jurisdiction` | text | not null |  |  |
| `pattern` | text | not null |  |  |
| `expands_to` | text | not null |  |  |
| `assertion` | text | not null |  |  |
| `evidence` | jsonb | not null |  |  |
| `recorded_by` | text | not null |  |  |
| `recorded_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `citation_abbreviation_abbreviation_check` | check | `CHECK ((btrim(abbreviation) <> ''::text))` |
| `citation_abbreviation_assertion_check` | check | `CHECK ((assertion = ANY (ARRAY['recorded'::text, 'withdrawn'::text])))` |
| `citation_abbreviation_check` | check | `CHECK ((("left"(pattern, 1) = '^'::text) AND (strpos(pattern, (cited_year)::text) > 0)))` |
| `citation_abbreviation_cited_year_check` | check | `CHECK (((cited_year >= 1800) AND (cited_year <= 2100)))` |
| `citation_abbreviation_evidence_check` | check | `CHECK (COALESCE(((jsonb_typeof(evidence) = 'object'::text) AND (btrim((evidence ->> 'reviewer_type'::text)) <> ''::text) AND (jsonb_typeof((evidence -> 'printed'::text)) = 'array'::text)), false))` |
| `citation_abbreviation_expands_to_check` | check | `CHECK ((btrim(expands_to) <> ''::text))` |
| `citation_abbreviation_jurisdiction_check` | check | `CHECK ((jurisdiction = ANY (ARRAY['fed'::text, 'punjab'::text, 'sindh'::text, 'kp'::text, 'balochistan'::text, 'ict'::text, 'ajk'::text, 'gb'::text])))` |
| `citation_abbreviation_recorded_by_check` | check | `CHECK ((btrim(recorded_by) <> ''::text))` |
| `citation_abbreviation_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `citation_abbreviation_pkey` | 16 kB | `btree (id)` |

| Trigger | Definition |
|---|---|
| `citation_abbreviation_guard` | `CREATE TRIGGER citation_abbreviation_guard BEFORE INSERT OR DELETE OR UPDATE ON public.citation_abbreviation FOR EACH ROW EXECUTE FUNCTION check_citation_abbreviation()` |
| `citation_abbreviation_no_truncate` | `CREATE TRIGGER citation_abbreviation_no_truncate BEFORE TRUNCATE ON public.citation_abbreviation FOR EACH STATEMENT EXECUTE FUNCTION check_citation_abbreviation()` |

<a id="table-consolidated-twin"></a>
#### `consolidated_twin`

Append-only: an expression's text as made (original Gazette issue) linked to the consolidated text of the same law. operative_provision serves the consolidated text only. Owner decision 12 Nov 2026. Migration 0075.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `as_made_observation_id` | bigint | not null |  |  |
| `as_made_expression_ordinal` | smallint | not null |  |  |
| `consolidated_observation_id` | bigint | not null |  |  |
| `consolidated_expression_ordinal` | smallint | not null |  |  |
| `as_made_title` | text | not null |  |  |
| `consolidated_title` | text | not null |  |  |
| `basis` | text | not null |  |  |
| `assertion` | text | not null |  |  |
| `method` | text | not null |  |  |
| `evidence` | jsonb | not null |  |  |
| `recorded_by` | text | not null |  |  |
| `recorded_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `consolidated_twin_as_made_expression_ordinal_check` | check | `CHECK ((as_made_expression_ordinal >= 0))` |
| `consolidated_twin_as_made_title_check` | check | `CHECK ((btrim(as_made_title) <> ''::text))` |
| `consolidated_twin_assertion_check` | check | `CHECK ((assertion = ANY (ARRAY['recorded'::text, 'withdrawn'::text])))` |
| `consolidated_twin_basis_check` | check | `CHECK ((basis = ANY (ARRAY['same_title_number_year'::text, 'same_title_year'::text, 'same_number_year_title_overlap'::text, 'same_number_year_title_reviewed'::text])))` |
| `consolidated_twin_check` | check | `CHECK ((as_made_observation_id <> consolidated_observation_id))` |
| `consolidated_twin_consolidated_expression_ordinal_check` | check | `CHECK ((consolidated_expression_ordinal >= 0))` |
| `consolidated_twin_consolidated_title_check` | check | `CHECK ((btrim(consolidated_title) <> ''::text))` |
| `consolidated_twin_evidence_check` | check | `CHECK (COALESCE(((jsonb_typeof(evidence) = 'object'::text) AND (btrim((evidence ->> 'reviewer_type'::text)) <> ''::text) AND (btrim((evidence ->> 'owner_decision'::text)) <> ''::text)), false))` |
| `consolidated_twin_method_check` | check | `CHECK ((btrim(method) <> ''::text))` |
| `consolidated_twin_recorded_by_check` | check | `CHECK ((btrim(recorded_by) <> ''::text))` |
| `consolidated_twin_as_made_observation_id_fkey` | foreign key | `FOREIGN KEY (as_made_observation_id) REFERENCES source_observation(id) ON DELETE RESTRICT` |
| `consolidated_twin_consolidated_observation_id_fkey` | foreign key | `FOREIGN KEY (consolidated_observation_id) REFERENCES source_observation(id) ON DELETE RESTRICT` |
| `consolidated_twin_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `consolidated_twin_key` | 16 kB | `btree (as_made_observation_id, as_made_expression_ordinal, recorded_at DESC, id DESC)` |
| `consolidated_twin_pkey` | 16 kB | `btree (id)` |

| Trigger | Definition |
|---|---|
| `consolidated_twin_guard` | `CREATE TRIGGER consolidated_twin_guard BEFORE INSERT OR DELETE OR UPDATE ON public.consolidated_twin FOR EACH ROW EXECUTE FUNCTION check_consolidated_twin()` |
| `consolidated_twin_no_truncate` | `CREATE TRIGGER consolidated_twin_no_truncate BEFORE TRUNCATE ON public.consolidated_twin FOR EACH STATEMENT EXECUTE FUNCTION check_consolidated_twin()` |

<a id="table-court"></a>
#### `court`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `code` | text | not null |  |  |
| `name` | text | not null |  |  |
| `court_class` | court_class | not null |  |  |
| `territory` | jurisdiction | not null |  |  |
| `source_observation_id` | bigint | not null |  |  |
| `source_expression_ordinal` | integer | not null |  |  |
| `source_unit` | text | not null |  |  |
| `source_quote` | text | not null |  |  |
| `recorded_by` | text | not null |  |  |
| `recorded_at` | timestamp with time zone | not null | `now()` |  |
| `withdrawn_at` | timestamp with time zone |  |  |  |
| `withdrawn_reason` | text |  |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `court_code_check` | check | `CHECK ((code ~ '^[A-Z][A-Z0-9-]{1,15}$'::text))` |
| `court_source_quote_check` | check | `CHECK (((length(source_quote) >= 12) AND (length(source_quote) <= 2000)))` |
| `court_source_observation_id_fkey` | foreign key | `FOREIGN KEY (source_observation_id) REFERENCES source_observation(id)` |
| `court_pkey` | primary key | `PRIMARY KEY (code)` |

| Index | Size | Definition |
|---|---|---|
| `court_pkey` | 16 kB | `btree (code)` |

| Trigger | Definition |
|---|---|
| `court_append_only` | `CREATE TRIGGER court_append_only BEFORE DELETE OR UPDATE ON public.court FOR EACH ROW EXECUTE FUNCTION court_record_append_only()` |

<a id="table-court-alias"></a>
#### `court_alias`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `court_code` | text | not null |  |  |
| `alias_printed` | text | not null |  |  |
| `alias_key` | text | not null |  |  |
| `method` | text | not null |  |  |
| `evidence` | jsonb | not null | `'{}'::jsonb` |  |
| `recorded_by` | text | not null |  |  |
| `recorded_at` | timestamp with time zone | not null | `now()` |  |
| `withdrawn_at` | timestamp with time zone |  |  |  |
| `withdrawn_reason` | text |  |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `court_alias_alias_key_check` | check | `CHECK ((alias_key = lower(regexp_replace(alias_key, '\s+'::text, ' '::text, 'g'::text))))` |
| `court_alias_method_check` | check | `CHECK ((method = ANY (ARRAY['statute_text'::text, 'observed'::text])))` |
| `court_alias_court_code_fkey` | foreign key | `FOREIGN KEY (court_code) REFERENCES court(code)` |
| `court_alias_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `court_alias_pkey` | 16 kB | `btree (id)` |
| `ux_court_alias_key` | 16 kB | `btree (alias_key) WHERE (withdrawn_at IS NULL)` |

| Trigger | Definition |
|---|---|
| `court_alias_append_only` | `CREATE TRIGGER court_alias_append_only BEFORE DELETE OR UPDATE ON public.court_alias FOR EACH ROW EXECUTE FUNCTION court_record_append_only()` |

<a id="table-court-jurisdiction"></a>
#### `court_jurisdiction`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `court_code` | text |  |  |  |
| `court_class` | court_class |  |  |  |
| `kind` | text | not null |  |  |
| `validity` | daterange | not null |  |  |
| `source_observation_id` | bigint | not null |  |  |
| `source_expression_ordinal` | integer | not null |  |  |
| `source_unit` | text | not null |  |  |
| `source_quote` | text | not null |  |  |
| `recorded_by` | text | not null |  |  |
| `recorded_at` | timestamp with time zone | not null | `now()` |  |
| `withdrawn_at` | timestamp with time zone |  |  |  |
| `withdrawn_reason` | text |  |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `ck_court_jurisdiction_one_holder` | check | `CHECK ((num_nonnulls(court_code, court_class) = 1))` |
| `court_jurisdiction_kind_check` | check | `CHECK ((kind = ANY (ARRAY['original'::text, 'appellate'::text, 'constitutional_writ'::text, 'revisional'::text, 'review'::text, 'shariat'::text, 'advisory'::text, 'transfer'::text])))` |
| `court_jurisdiction_validity_check` | check | `CHECK ((NOT isempty(validity)))` |
| `court_jurisdiction_court_code_fkey` | foreign key | `FOREIGN KEY (court_code) REFERENCES court(code)` |
| `court_jurisdiction_source_observation_id_fkey` | foreign key | `FOREIGN KEY (source_observation_id) REFERENCES source_observation(id)` |
| `court_jurisdiction_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `court_jurisdiction_pkey` | 16 kB | `btree (id)` |

| Trigger | Definition |
|---|---|
| `court_jurisdiction_append_only` | `CREATE TRIGGER court_jurisdiction_append_only BEFORE DELETE OR UPDATE ON public.court_jurisdiction FOR EACH ROW EXECUTE FUNCTION court_record_append_only()` |

<a id="table-court-superintendence"></a>
#### `court_superintendence`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `high_court` | text | not null |  |  |
| `territory` | jurisdiction | not null |  |  |
| `source_observation_id` | bigint | not null |  |  |
| `source_expression_ordinal` | integer | not null |  |  |
| `source_unit` | text | not null |  |  |
| `source_quote` | text | not null |  |  |
| `recorded_by` | text | not null |  |  |
| `recorded_at` | timestamp with time zone | not null | `now()` |  |
| `withdrawn_at` | timestamp with time zone |  |  |  |
| `withdrawn_reason` | text |  |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `court_superintendence_high_court_fkey` | foreign key | `FOREIGN KEY (high_court) REFERENCES court(code)` |
| `court_superintendence_source_observation_id_fkey` | foreign key | `FOREIGN KEY (source_observation_id) REFERENCES source_observation(id)` |

| Index | Size | Definition |
|---|---|---|
| `ux_court_superintendence` | 16 kB | `btree (territory) WHERE (withdrawn_at IS NULL)` |

| Trigger | Definition |
|---|---|
| `court_superintendence_append_only` | `CREATE TRIGGER court_superintendence_append_only BEFORE DELETE OR UPDATE ON public.court_superintendence FOR EACH ROW EXECUTE FUNCTION court_record_append_only()` |

<a id="table-delegation-record"></a>
#### `delegation_record`

Append-only: a subordinate instrument and the law (and section) its printed enacting formula says it was made under (docs/03b empowers). Migration 0089.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `delegated_observation_id` | bigint | not null |  |  |
| `delegated_expression_ordinal` | smallint | not null |  |  |
| `enabling_observation_id` | bigint | not null |  |  |
| `enabling_expression_ordinal` | smallint | not null |  |  |
| `enabling_section_label` | text |  |  |  |
| `clause_text` | text | not null |  |  |
| `source_block_id` | bigint | not null |  |  |
| `assertion` | text | not null |  |  |
| `method` | text | not null |  |  |
| `evidence` | jsonb | not null |  |  |
| `recorded_by` | text | not null |  |  |
| `recorded_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `delegation_record_assertion_check` | check | `CHECK ((assertion = ANY (ARRAY['recorded'::text, 'withdrawn'::text])))` |
| `delegation_record_check` | check | `CHECK (((delegated_observation_id <> enabling_observation_id) OR (delegated_expression_ordinal <> enabling_expression_ordinal)))` |
| `delegation_record_clause_text_check` | check | `CHECK ((btrim(clause_text) <> ''::text))` |
| `delegation_record_delegated_expression_ordinal_check` | check | `CHECK ((delegated_expression_ordinal >= 0))` |
| `delegation_record_enabling_expression_ordinal_check` | check | `CHECK ((enabling_expression_ordinal >= 0))` |
| `delegation_record_enabling_section_label_check` | check | `CHECK (((enabling_section_label IS NULL) OR (btrim(enabling_section_label) <> ''::text)))` |
| `delegation_record_evidence_check` | check | `CHECK (COALESCE(((jsonb_typeof(evidence) = 'object'::text) AND (btrim((evidence ->> 'reviewer_type'::text)) <> ''::text)), false))` |
| `delegation_record_method_check` | check | `CHECK ((btrim(method) <> ''::text))` |
| `delegation_record_recorded_by_check` | check | `CHECK ((btrim(recorded_by) <> ''::text))` |
| `delegation_record_source_block_id_check` | check | `CHECK ((source_block_id > 0))` |
| `delegation_record_delegated_observation_id_fkey` | foreign key | `FOREIGN KEY (delegated_observation_id) REFERENCES source_observation(id) ON DELETE RESTRICT` |
| `delegation_record_enabling_observation_id_fkey` | foreign key | `FOREIGN KEY (enabling_observation_id) REFERENCES source_observation(id) ON DELETE RESTRICT` |
| `delegation_record_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `delegation_record_key` | 88 kB | `btree (delegated_observation_id, delegated_expression_ordinal, enabling_observation_id, enabling_expression_ordinal, recorded_at DESC, id DESC)` |
| `delegation_record_pkey` | 40 kB | `btree (id)` |

| Trigger | Definition |
|---|---|
| `delegation_record_guard` | `CREATE TRIGGER delegation_record_guard BEFORE INSERT OR DELETE OR UPDATE ON public.delegation_record FOR EACH ROW EXECUTE FUNCTION check_delegation_record()` |
| `delegation_record_no_truncate` | `CREATE TRIGGER delegation_record_no_truncate BEFORE TRUNCATE ON public.delegation_record FOR EACH STATEMENT EXECUTE FUNCTION check_delegation_record()` |

<a id="table-document"></a>
#### `document`

An expression: doc 02 §7 "blob + language + publication role".

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `sha256` | character(64) | not null |  |  |
| `language` | text | not null | `'en'::text` |  |
| `publication_role` | text | not null | `'code_portal'::text` |  |
| `page_count` | integer | not null |  |  |
| `char_count` | bigint | not null | `0` |  |
| `printable_ratio` | numeric(6,4) |  |  |  |
| `empty_pages` | integer | not null | `0` |  |
| `lane` | extraction_lane | not null |  |  |
| `extractor` | text | not null |  |  |
| `extractor_config` | jsonb | not null | `'{}'::jsonb` |  |
| `pdf_metadata` | jsonb | not null | `'{}'::jsonb` |  |
| `extracted_at` | timestamp with time zone | not null | `now()` |  |
| `is_active` | boolean | not null | `true` |  |
| `supersedes_document_id` | bigint |  |  |  |
| `retired_at` | timestamp with time zone |  |  |  |
| `verification_state` | text | not null | `'unverified'::text` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `document_language_check` | check | `CHECK ((language = ANY (ARRAY['en'::text, 'ur'::text, 'sd'::text, 'mixed'::text])))` |
| `document_page_count_check` | check | `CHECK ((page_count > 0))` |
| `document_printable_ratio_check` | check | `CHECK (((printable_ratio >= (0)::numeric) AND (printable_ratio <= (1)::numeric)))` |
| `document_publication_role_check` | check | `CHECK ((publication_role = ANY (ARRAY['code_portal'::text, 'gazette'::text, 'other'::text])))` |
| `document_verification_state_check` | check | `CHECK ((verification_state = ANY (ARRAY['unverified'::text, 'passed'::text, 'review'::text, 'rejected'::text])))` |
| `document_sha256_fkey` | foreign key | `FOREIGN KEY (sha256) REFERENCES blob(sha256) ON DELETE RESTRICT` |
| `document_supersedes_document_id_fkey` | foreign key | `FOREIGN KEY (supersedes_document_id) REFERENCES document(id) ON DELETE RESTRICT` |
| `document_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `document_pkey` | 280 kB | `btree (id)` |
| `document_revision_chain` | 48 kB | `btree (supersedes_document_id) WHERE (supersedes_document_id IS NOT NULL)` |
| `document_sha256` | 1.0 MB | `btree (sha256)` |
| `uq_document_active_expression` | 1.1 MB | `btree (sha256, language, publication_role) WHERE is_active` |

<a id="table-document-revision-archive-manifest"></a>
#### `document_revision_archive_manifest`

Chain of custody from each pruned document revision to the retained revision and its source-verification decision.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `batch_id` | uuid | not null |  |  |
| `archived_document_id` | bigint | not null |  |  |
| `retained_document_id` | bigint | not null |  |  |
| `sha256` | character(64) | not null |  |  |
| `decision` | text | not null |  |  |
| `reason` | text | not null |  |  |
| `archived_record` | jsonb | not null |  |  |
| `archived_verification` | jsonb |  |  |  |
| `retained_verification` | jsonb |  |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `document_revision_archive_manifest_batch_id_fkey` | foreign key | `FOREIGN KEY (batch_id) REFERENCES revision_archive_batch(id) ON DELETE RESTRICT` |
| `document_revision_archive_manifest_sha256_fkey` | foreign key | `FOREIGN KEY (sha256) REFERENCES blob(sha256) ON DELETE RESTRICT` |
| `document_revision_archive_manifest_pkey` | primary key | `PRIMARY KEY (batch_id, archived_document_id)` |

| Index | Size | Definition |
|---|---|---|
| `document_revision_archive_manifest_pkey` | 8 kB | `btree (batch_id, archived_document_id)` |
| `document_revision_archive_sha` | 8 kB | `btree (sha256)` |

<a id="table-embedding-generation"></a>
#### `embedding_generation`

The model, revision, query template and quantisation of each embedding space (D-098, D-099). At most one active generation per encoder device: cpu (chunk.embedding) and gpu (chunk_embedding_gpu). A query is compared only with the generation its own encoder made, and a replay (INV-3) names it.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | smallint | not null |  |  |
| `model` | text | not null |  |  |
| `revision` | text | not null |  |  |
| `dims` | integer | not null |  |  |
| `quantization` | text | not null |  |  |
| `pooling` | text | not null |  |  |
| `query_template` | text | not null |  |  |
| `passage_source` | text | not null |  |  |
| `max_tokens` | integer | not null |  |  |
| `chunker` | text | not null |  |  |
| `chunk_count` | integer | not null |  |  |
| `selection` | jsonb | not null |  |  |
| `active` | boolean | not null | `false` |  |
| `created_at` | timestamp with time zone | not null | `now()` |  |
| `encoder_device` | text | not null | `'cpu'::text` |  |
| `storage` | text | not null | `'chunk.embedding'::text` |  |
| `rescore_dims` | integer |  |  |  |
| `vector_dims` | integer | not null |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `ck_embedding_generation_device` | check | `CHECK ((encoder_device = ANY (ARRAY['cpu'::text, 'gpu'::text])))` |
| `ck_embedding_generation_dims` | check | `CHECK (((dims = ANY (ARRAY[1024, 2048, 4096])) AND (dims <= vector_dims) AND ((storage <> 'chunk.embedding'::text) OR (dims = 1024))))` |
| `ck_embedding_generation_rescore` | check | `CHECK (((rescore_dims IS NULL) OR ((storage = 'chunk_embedding_gpu'::text) AND (rescore_dims = ANY (ARRAY[512, 1024, 2048])) AND (rescore_dims <= vector_dims))))` |
| `ck_embedding_generation_storage` | check | `CHECK ((((encoder_device = 'cpu'::text) AND (storage = 'chunk.embedding'::text)) OR ((encoder_device = 'gpu'::text) AND (storage = 'chunk_embedding_gpu'::text))))` |
| `embedding_generation_pooling_check` | check | `CHECK ((pooling = ANY (ARRAY['cls'::text, 'mean'::text, 'lasttoken'::text])))` |
| `embedding_generation_quantization_check` | check | `CHECK ((quantization = 'binary_sign'::text))` |
| `embedding_generation_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `embedding_generation_pkey` | 16 kB | `btree (id)` |
| `uq_embedding_generation_active` | 16 kB | `btree (encoder_device) WHERE active` |

<a id="table-extraction-assertion"></a>
#### `extraction_assertion`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `sha256` | character(64) | not null |  |  |
| `page_no` | integer |  |  |  |
| `kind` | text | not null |  |  |
| `evidence` | text | not null |  |  |
| `detail` | jsonb | not null | `'{}'::jsonb` |  |
| `asserted_by` | text | not null |  |  |
| `asserted_at` | timestamp with time zone | not null | `now()` |  |
| `is_active` | boolean | not null | `true` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `extraction_assertion_kind_check` | check | `CHECK ((kind = ANY (ARRAY['source_content_confirmed'::text, 'decode_damage'::text, 'visibility_review'::text])))` |
| `extraction_assertion_page_no_check` | check | `CHECK (((page_no IS NULL) OR (page_no >= 1)))` |
| `extraction_assertion_sha256_fkey` | foreign key | `FOREIGN KEY (sha256) REFERENCES blob(sha256) ON DELETE RESTRICT` |
| `extraction_assertion_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `extraction_assertion_pkey` | 16 kB | `btree (id)` |
| `extraction_assertion_sha` | 40 kB | `btree (sha256, is_active)` |

<a id="table-extraction-attempt"></a>
#### `extraction_attempt`

Every extraction try, successful or not. Doc 02 §8 -- the OCR backlog is a query on this.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `sha256` | character(64) | not null |  |  |
| `extractor` | text | not null |  |  |
| `lane` | extraction_lane |  |  |  |
| `outcome` | extraction_outcome | not null |  |  |
| `document_id` | bigint |  |  |  |
| `reason` | text |  |  |  |
| `detail` | jsonb | not null | `'{}'::jsonb` |  |
| `duration_ms` | integer |  |  |  |
| `attempted_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `extraction_attempt_sha256_check` | check | `CHECK ((sha256 ~ '^[0-9a-f]{64}$'::text))` |
| `extraction_attempt_document_id_fkey` | foreign key | `FOREIGN KEY (document_id) REFERENCES document(id) ON DELETE SET NULL` |
| `extraction_attempt_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `extraction_attempt_failed` | 48 kB | `btree (outcome, attempted_at DESC) WHERE (outcome <> 'extracted'::extraction_outcome)` |
| `extraction_attempt_pkey` | 296 kB | `btree (id)` |
| `extraction_attempt_sha` | 1.2 MB | `btree (sha256, attempted_at DESC)` |

<a id="table-extraction-verification"></a>
#### `extraction_verification`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `document_id` | bigint | not null |  |  |
| `verifier` | text | not null |  |  |
| `reference_extractor` | text | not null |  |  |
| `outcome` | text | not null |  |  |
| `char_recall` | numeric(8,7) |  |  |  |
| `char_precision` | numeric(8,7) |  |  |  |
| `raw_char_precision` | numeric(8,7) |  |  |  |
| `token_recall` | numeric(8,7) |  |  |  |
| `problems` | jsonb | not null | `'[]'::jsonb` |  |
| `hints` | jsonb | not null | `'[]'::jsonb` |  |
| `detail` | jsonb | not null | `'{}'::jsonb` |  |
| `verified_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `extraction_verification_outcome_check` | check | `CHECK ((outcome = ANY (ARRAY['passed'::text, 'review'::text, 'unverifiable'::text])))` |
| `extraction_verification_document_id_fkey` | foreign key | `FOREIGN KEY (document_id) REFERENCES document(id) ON DELETE RESTRICT` |
| `extraction_verification_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `extraction_verification_document` | 3.2 MB | `btree (document_id, verified_at DESC)` |
| `extraction_verification_pkey` | 2.3 MB | `btree (id)` |

<a id="table-generation-run"></a>
#### `generation_run`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | uuid | not null | `gen_random_uuid()` |  |
| `request_id` | text | not null |  |  |
| `task` | text | not null |  |  |
| `language` | text | not null |  |  |
| `reading_level` | text | not null |  |  |
| `question` | text | not null |  |  |
| `as_of` | date | not null |  |  |
| `territory` | text |  |  |  |
| `jurisdictions` | text[] | not null | `'{}'::text[]` |  |
| `packet_digest` | character(64) | not null |  |  |
| `packet` | jsonb | not null |  |  |
| `retrieval` | jsonb | not null |  |  |
| `prompt_sha256` | character(64) | not null |  |  |
| `model` | text |  |  |  |
| `outcome` | text | not null |  |  |
| `failure_code` | text |  |  |  |
| `failure_detail` | text |  |  |  |
| `pipeline` | jsonb | not null |  |  |
| `record_sha256` | character(64) | not null |  |  |
| `created_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `generation_run_check` | check | `CHECK (((outcome = 'failure'::text) = (failure_code IS NOT NULL)))` |
| `generation_run_language_check` | check | `CHECK ((language = ANY (ARRAY['en'::text, 'ur'::text])))` |
| `generation_run_outcome_check` | check | `CHECK ((outcome = ANY (ARRAY['draft'::text, 'failure'::text])))` |
| `generation_run_reading_level_check` | check | `CHECK ((reading_level = ANY (ARRAY['citizen'::text, 'lawyer'::text, 'judge'::text, 'student'::text, 'plain'::text, 'professional'::text])))` |
| `generation_run_record_sha256_check` | check | `CHECK ((record_sha256 ~ '^[0-9a-f]{64}$'::text))` |
| `generation_run_prompt_sha256_fkey` | foreign key | `FOREIGN KEY (prompt_sha256) REFERENCES prompt_artifact(sha256)` |
| `generation_run_pkey` | primary key | `PRIMARY KEY (id)` |
| `generation_run_request_id_key` | unique | `UNIQUE (request_id)` |

| Index | Size | Definition |
|---|---|---|
| `generation_run_pkey` | 56 kB | `btree (id)` |
| `generation_run_request_id_key` | 72 kB | `btree (request_id)` |
| `ix_generation_run_created` | 32 kB | `btree (created_at)` |
| `ix_generation_run_prompt` | 64 kB | `btree (prompt_sha256)` |

| Trigger | Definition |
|---|---|
| `generation_run_append_only` | `CREATE TRIGGER generation_run_append_only BEFORE DELETE OR UPDATE ON public.generation_run FOR EACH ROW EXECUTE FUNCTION generation_record_append_only()` |

| Policy | Command | Roles | Using | With check |
|---|---|---|---|---|
| `api_adds` | INSERT | nizam_api |  | true |
| `api_reads` | SELECT | nizam_api | true |  |

<a id="table-heading-mislabel-census"></a>
#### `heading_mislabel_census`

One row per run of tools/census_heading_mislabel.py: when it ran, what ran it, and the digest of the corpus population it read. Carries no counts; they are derived from heading_mislabel_finding.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `measured_at` | timestamp with time zone | not null | `now()` |  |
| `measured_by` | text | not null |  |  |
| `detector` | text | not null |  |  |
| `detector_sha256` | character(64) | not null |  |  |
| `corpus_digest` | character(32) | not null |  |  |
| `scope_provisions` | bigint | not null |  |  |
| `active_instruments` | integer | not null |  |  |
| `detail` | jsonb | not null | `'{}'::jsonb` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `heading_mislabel_census_active_instruments_check` | check | `CHECK ((active_instruments >= 0))` |
| `heading_mislabel_census_corpus_digest_check` | check | `CHECK ((corpus_digest ~ '^[0-9a-f]{32}$'::text))` |
| `heading_mislabel_census_detail_check` | check | `CHECK ((jsonb_typeof(detail) = 'object'::text))` |
| `heading_mislabel_census_detector_check` | check | `CHECK ((btrim(detector) <> ''::text))` |
| `heading_mislabel_census_detector_sha256_check` | check | `CHECK ((detector_sha256 ~ '^[0-9a-f]{64}$'::text))` |
| `heading_mislabel_census_measured_by_check` | check | `CHECK ((btrim(measured_by) <> ''::text))` |
| `heading_mislabel_census_scope_provisions_check` | check | `CHECK ((scope_provisions >= 0))` |
| `heading_mislabel_census_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `heading_mislabel_census_measured` | 16 kB | `btree (measured_at DESC, id DESC)` |
| `heading_mislabel_census_pkey` | 16 kB | `btree (id)` |

<a id="table-heading-mislabel-finding"></a>
#### `heading_mislabel_finding`

One row per provision whose heading is not the name its own printed block gives it, as of one census. A measurement record, not a live reference: it outlives the provision tree it describes.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `census_id` | bigint | not null |  |  |
| `provision_id` | uuid | not null |  |  |
| `instrument_id` | uuid | not null |  |  |
| `document_id` | bigint | not null |  |  |
| `short_title` | text |  |  |  |
| `kind` | text | not null |  |  |
| `label` | text | not null |  |  |
| `first_page` | integer |  |  |  |
| `tree_heading` | text | not null |  |  |
| `printed_name` | text | not null |  |  |
| `block_excerpt` | text |  |  |  |
| `finding_class` | text | not null |  |  |
| `similarity` | numeric(4,3) |  |  |  |
| `toc_linked` | boolean | not null |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `heading_mislabel_finding_finding_class_check` | check | `CHECK ((finding_class = ANY (ARRAY['different_name'::text, 'variant_spelling'::text])))` |
| `heading_mislabel_finding_kind_check` | check | `CHECK ((btrim(kind) <> ''::text))` |
| `heading_mislabel_finding_label_check` | check | `CHECK ((btrim(label) <> ''::text))` |
| `heading_mislabel_finding_printed_name_check` | check | `CHECK ((btrim(printed_name) <> ''::text))` |
| `heading_mislabel_finding_similarity_check` | check | `CHECK (((similarity IS NULL) OR ((similarity >= (0)::numeric) AND (similarity <= (1)::numeric))))` |
| `heading_mislabel_finding_tree_heading_check` | check | `CHECK ((btrim(tree_heading) <> ''::text))` |
| `heading_mislabel_finding_census_id_fkey` | foreign key | `FOREIGN KEY (census_id) REFERENCES heading_mislabel_census(id) ON DELETE CASCADE` |
| `heading_mislabel_finding_pkey` | primary key | `PRIMARY KEY (census_id, provision_id)` |

| Index | Size | Definition |
|---|---|---|
| `heading_mislabel_finding_class` | 32 kB | `btree (census_id, finding_class)` |
| `heading_mislabel_finding_document` | 16 kB | `btree (document_id)` |
| `heading_mislabel_finding_pkey` | 40 kB | `btree (census_id, provision_id)` |

<a id="table-instrument"></a>
#### `instrument`

The legal work. Doc 02 §7: identity is jurisdiction+type+number+year; title changes become aliases.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | uuid | not null | `gen_random_uuid()` |  |
| `jurisdiction` | jurisdiction | not null |  |  |
| `kind` | instrument_kind | not null |  |  |
| `number` | text |  |  |  |
| `year` | smallint |  |  | Year of the instrument as printed or reviewed (1800-2100). NULL only for an owner-declared undated instrument (0063); render 'undated', never infer one. |
| `short_title` | text | not null |  |  |
| `long_title` | text |  |  |  |
| `preamble` | text |  |  |  |
| `enacted_on` | date |  |  |  |
| `commenced_on` | date |  |  |  |
| `gazette_ref` | text |  |  |  |
| `status` | lifecycle_state | not null | `'unknown'::lifecycle_state` |  |
| `repealed_on` | date |  |  |  |
| `repealed_by_id` | uuid |  |  |  |
| `scope` | text | not null | `'core'::text` |  |
| `published` | boolean | not null | `false` |  |
| `source_sha256` | character(64) | not null |  |  |
| `document_id` | bigint | not null |  |  |
| `source_url` | text |  |  |  |
| `extraction_conf` | real |  |  |  |
| `created_at` | timestamp with time zone | not null | `now()` |  |
| `duplicate_of` | uuid |  |  | Set by instrument identity resolution (doc 02 §7). NULL means not yet assessed. |
| `source_observation_id` | bigint | not null |  |  |
| `is_active` | boolean | not null | `true` |  |
| `supersedes_instrument_id` | uuid |  |  |  |
| `retired_at` | timestamp with time zone |  |  |  |
| `verification_state` | text | not null | `'unverified'::text` |  |
| `expression_ordinal` | smallint | not null | `0` | Stable ordinal of one legal expression within its source observation; 0 is the ordinary single-expression case. |
| `source_start_block_id` | bigint |  |  | First immutable source block owned by this legal expression. |
| `source_end_block_id` | bigint |  |  | Last immutable source block owned by this legal expression. |
| `expression_role` | text | not null | `'primary'::text` |  |
| `display_title` | text |  |  | Name to render (INV-1), derived from instrument_metadata_assertion; NULL means render short_title. Migration 0070. |
| `text_language` | text |  |  | Language of the released text of this expression, measured from it; not the authentic language. Migration 0070. |

| Constraint | Kind | Definition |
|---|---|---|
| `ck_instrument_source_span` | check | `CHECK (((source_start_block_id IS NULL) OR (source_end_block_id IS NULL) OR (source_start_block_id <= source_end_block_id)))` |
| `ck_repeal` | check | `CHECK (((status = 'repealed'::lifecycle_state) = (repealed_on IS NOT NULL)))` |
| `instrument_display_title_check` | check | `CHECK (((display_title IS NULL) OR (btrim(display_title) <> ''::text)))` |
| `instrument_expression_ordinal_check` | check | `CHECK ((expression_ordinal >= 0))` |
| `instrument_expression_role_check` | check | `CHECK ((expression_role = ANY (ARRAY['primary'::text, 'embedded'::text])))` |
| `instrument_text_language_check` | check | `CHECK (((text_language IS NULL) OR (text_language = ANY (ARRAY['en'::text, 'ur'::text, 'sd'::text]))))` |
| `instrument_verification_state_check` | check | `CHECK ((verification_state = ANY (ARRAY['unverified'::text, 'passed'::text, 'review'::text, 'rejected'::text])))` |
| `instrument_year_check` | check | `CHECK (((year >= 1800) AND (year <= 2100)))` |
| `instrument_document_id_fkey` | foreign key | `FOREIGN KEY (document_id) REFERENCES document(id) ON DELETE CASCADE` |
| `instrument_duplicate_of_fkey` | foreign key | `FOREIGN KEY (duplicate_of) REFERENCES instrument(id) ON DELETE SET NULL` |
| `instrument_repealed_by_id_fkey` | foreign key | `FOREIGN KEY (repealed_by_id) REFERENCES instrument(id)` |
| `instrument_source_end_block_id_fkey` | foreign key | `FOREIGN KEY (source_end_block_id) REFERENCES text_block(id) ON DELETE RESTRICT` |
| `instrument_source_observation_id_fkey` | foreign key | `FOREIGN KEY (source_observation_id) REFERENCES source_observation(id) ON DELETE RESTRICT` |
| `instrument_source_sha256_fkey` | foreign key | `FOREIGN KEY (source_sha256) REFERENCES blob(sha256) ON DELETE RESTRICT` |
| `instrument_source_start_block_id_fkey` | foreign key | `FOREIGN KEY (source_start_block_id) REFERENCES text_block(id) ON DELETE RESTRICT` |
| `instrument_supersedes_instrument_id_fkey` | foreign key | `FOREIGN KEY (supersedes_instrument_id) REFERENCES instrument(id) ON DELETE RESTRICT` |
| `instrument_pkey` | primary key | `PRIMARY KEY (id)` |
| `instrument_historical_versions_guard` | trigger | `TRIGGER DEFERRABLE INITIALLY DEFERRED` |
| `instrument_undated_guard` | trigger | `TRIGGER DEFERRABLE INITIALLY DEFERRED` |

| Index | Size | Definition |
|---|---|---|
| `instrument_citation` | 272 kB | `btree (jurisdiction, kind, number, year) WHERE (number IS NOT NULL)` |
| `instrument_duplicate_of` | 40 kB | `btree (duplicate_of) WHERE (duplicate_of IS NOT NULL)` |
| `instrument_pkey` | 776 kB | `btree (id)` |
| `instrument_repealed_by` | 40 kB | `btree (repealed_by_id) WHERE (repealed_by_id IS NOT NULL)` |
| `instrument_revision_chain` | 152 kB | `btree (supersedes_instrument_id) WHERE (supersedes_instrument_id IS NOT NULL)` |
| `instrument_source_span` | 472 kB | `btree (document_id, source_start_block_id, source_end_block_id) WHERE is_active` |
| `instrument_title_key_display` | 656 kB | `btree (year, instrument_title_key(display_title)) WHERE (is_active AND (duplicate_of IS NULL))` |
| `instrument_title_key_short` | 824 kB | `btree (year, instrument_title_key(short_title)) WHERE (is_active AND (duplicate_of IS NULL))` |
| `instrument_year` | 200 kB | `btree (jurisdiction, year)` |
| `ix_instrument_bm25` | 5.7 MB | `bm25 (id, ((short_title)::pdb.simple('stemmer=english')), ((display_title)::pdb.simple('stemmer=english')), ((long_title)::pdb.simple('stemmer=english'))) WITH (key_field=id)` |
| `uq_instrument_active_expression` | 392 kB | `btree (source_observation_id, expression_ordinal) WHERE is_active` |

| Trigger | Definition |
|---|---|
| `instrument_historical_versions_guard` | `CREATE CONSTRAINT TRIGGER instrument_historical_versions_guard AFTER INSERT OR UPDATE OF is_active, source_observation_id, expression_ordinal ON public.instrument DEFERRABLE INITIALLY DEFERRED FOR EACH ROW WHEN (new.is_active) EXECUTE FUNCTION check_historical_versions()` |
| `instrument_source_span_guard` | `CREATE TRIGGER instrument_source_span_guard BEFORE INSERT OR UPDATE OF document_id, source_start_block_id, source_end_block_id ON public.instrument FOR EACH ROW EXECUTE FUNCTION check_instrument_source_span()` |
| `instrument_undated_guard` | `CREATE CONSTRAINT TRIGGER instrument_undated_guard AFTER INSERT OR UPDATE OF year, is_active, source_observation_id, expression_ordinal ON public.instrument DEFERRABLE INITIALLY DEFERRED FOR EACH ROW WHEN ((new.year IS NULL)) EXECUTE FUNCTION check_instrument_undated()` |

<a id="table-instrument-expression-manifest"></a>
#### `instrument_expression_manifest`

Versioned, source-anchored legal-expression boundaries inside one official observation; source text is never copied or rewritten.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | uuid | not null | `gen_random_uuid()` |  |
| `source_observation_id` | bigint | not null |  |  |
| `document_id` | bigint | not null |  |  |
| `expression_ordinal` | smallint | not null |  |  |
| `expression_role` | text | not null |  |  |
| `start_block_id` | bigint | not null |  |  |
| `end_block_id` | bigint | not null |  |  |
| `detected_title` | text | not null |  |  |
| `detected_kind` | instrument_kind | not null |  |  |
| `detected_year` | smallint |  |  |  |
| `detected_number` | text |  |  |  |
| `review_basis` | text | not null |  |  |
| `method` | text | not null |  |  |
| `evidence` | jsonb | not null |  |  |
| `materialized_instrument_id` | uuid |  |  |  |
| `is_active` | boolean | not null | `true` |  |
| `supersedes_manifest_id` | uuid |  |  |  |
| `retired_at` | timestamp with time zone |  |  |  |
| `created_at` | timestamp with time zone | not null | `now()` |  |
| `historical_validity` | daterange |  |  | NULL: the expression is current consolidated text. Otherwise the reviewed window [from, to) in which this historical text was the law; every version of the expression lies inside it, and it is never shown as current law (0064). |
| `current_source_observation_id` | bigint |  |  | With current_expression_ordinal: the stable key of the current expression of the same work, resolved at read time to the active, released revision (0064). |
| `current_expression_ordinal` | smallint |  |  | See current_source_observation_id (0064). |

| Constraint | Kind | Definition |
|---|---|---|
| `instrument_expression_manifest_check` | check | `CHECK ((start_block_id <= end_block_id))` |
| `instrument_expression_manifest_check1` | check | `CHECK ((is_active OR (retired_at IS NOT NULL)))` |
| `instrument_expression_manifest_current_expression_ordinal_check` | check | `CHECK ((current_expression_ordinal >= 0))` |
| `instrument_expression_manifest_detected_year_check` | check | `CHECK (((detected_year >= 1800) AND (detected_year <= 2100)))` |
| `instrument_expression_manifest_evidence_check` | check | `CHECK ((jsonb_typeof(evidence) = 'object'::text))` |
| `instrument_expression_manifest_expression_ordinal_check` | check | `CHECK ((expression_ordinal >= 0))` |
| `instrument_expression_manifest_expression_role_check` | check | `CHECK ((expression_role = ANY (ARRAY['primary'::text, 'embedded'::text])))` |
| `instrument_expression_manifest_historical_shape` | check | `CHECK ((((historical_validity IS NULL) AND (current_source_observation_id IS NULL) AND (current_expression_ordinal IS NULL)) OR COALESCE(((NOT isempty(historical_validity)) AND (NOT lower_inf(historical_validity)) AND (NOT upper_inf(historical_validity)) AND (current_source_observation_id IS NOT NULL) AND (current_expression_ordinal IS NOT NULL) AND ((current_source_observation_id IS DISTINCT FROM source_observation_id) OR (current_expression_ordinal IS DISTINCT FROM expression_ordinal)) AND (jsonb_typeof((evidence -> 'historical_basis'::text)) = 'object'::text) AND (jsonb_typeof((evidence -> 'historical_owner_decision'::text)) = 'object'::text) AND ((evidence -> 'historical_owner_decision'::text) ?& ARRAY['export'::text, 'document_id'::text, 'question_id'::text, 'choice'::text]) AND (jsonb_typeof(((evidence -> 'historical_owner_decision'::text) -> 'export'::text)) = 'string'::text) AND (((evidence -> 'historical_owner_decision'::text) ->> 'export'::text) ~~ '%.json'::text) AND (jsonb_typeof(((evidence -> 'historical_owner_decision'::text) -> 'document_id'::text)) = 'number'::text) AND (((evidence -> 'historical_owner_decision'::text) ->> 'document_id'::text) = (document_id)::text) AND (((evidence -> 'historical_owner_decision'::text) ->> 'question_id'::text) ~ '^q[0-9]+$'::text) AND (((evidence -> 'historical_owner_decision'::text) ->> 'choice'::text) = 'historical-expression'::text)), false)))` |
| `instrument_expression_manifest_historical_withdrawal_shape` | check | `CHECK (((NOT (evidence ? 'historical_withdrawal'::text)) OR COALESCE(((historical_validity IS NULL) AND (jsonb_typeof((evidence -> 'historical_withdrawal'::text)) = 'object'::text) AND (((evidence -> 'historical_withdrawal'::text) ->> 'withdraws_manifest_id'::text) ~ '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'::text) AND (btrim(((evidence -> 'historical_withdrawal'::text) ->> 'reason'::text)) <> ''::text) AND (jsonb_typeof(((evidence -> 'historical_withdrawal'::text) -> 'owner_decision'::text)) = 'object'::text) AND (((evidence -> 'historical_withdrawal'::text) -> 'owner_decision'::text) ?& ARRAY['export'::text, 'document_id'::text, 'question_id'::text, 'choice'::text]) AND ((((evidence -> 'historical_withdrawal'::text) -> 'owner_decision'::text) ->> 'export'::text) ~~ '%.json'::text) AND ((((evidence -> 'historical_withdrawal'::text) -> 'owner_decision'::text) ->> 'document_id'::text) = (document_id)::text) AND ((((evidence -> 'historical_withdrawal'::text) -> 'owner_decision'::text) ->> 'question_id'::text) ~ '^q[0-9]+$'::text) AND (btrim((((evidence -> 'historical_withdrawal'::text) -> 'owner_decision'::text) ->> 'choice'::text)) <> ''::text)), false)))` |
| `instrument_expression_manifest_review_basis_check` | check | `CHECK ((review_basis = ANY (ARRAY['machine_evidenced'::text, 'source_verified'::text, 'human_verified'::text])))` |
| `instrument_expression_manifest_undated_by_owner` | check | `CHECK (((detected_year IS NOT NULL) OR COALESCE((((evidence ->> 'year_status'::text) = 'undated'::text) AND (jsonb_typeof((evidence -> 'year_owner_decision'::text)) = 'object'::text) AND ((evidence -> 'year_owner_decision'::text) ?& ARRAY['export'::text, 'document_id'::text, 'question_id'::text, 'choice'::text]) AND (jsonb_typeof(((evidence -> 'year_owner_decision'::text) -> 'export'::text)) = 'string'::text) AND (((evidence -> 'year_owner_decision'::text) ->> 'export'::text) ~~ '%.json'::text) AND (jsonb_typeof(((evidence -> 'year_owner_decision'::text) -> 'document_id'::text)) = 'number'::text) AND (((evidence -> 'year_owner_decision'::text) ->> 'document_id'::text) = (document_id)::text) AND (((evidence -> 'year_owner_decision'::text) ->> 'question_id'::text) ~ '^q[0-9]+$'::text) AND (((evidence -> 'year_owner_decision'::text) ->> 'choice'::text) = 'undated'::text)), false)))` |
| `instrument_expression_manifes_current_source_observation_i_fkey` | foreign key | `FOREIGN KEY (current_source_observation_id) REFERENCES source_observation(id) ON DELETE RESTRICT` |
| `instrument_expression_manifest_document_id_fkey` | foreign key | `FOREIGN KEY (document_id) REFERENCES document(id) ON DELETE RESTRICT` |
| `instrument_expression_manifest_end_block_id_fkey` | foreign key | `FOREIGN KEY (end_block_id) REFERENCES text_block(id) ON DELETE RESTRICT` |
| `instrument_expression_manifest_materialized_instrument_id_fkey` | foreign key | `FOREIGN KEY (materialized_instrument_id) REFERENCES instrument(id) ON DELETE RESTRICT` |
| `instrument_expression_manifest_source_observation_id_fkey` | foreign key | `FOREIGN KEY (source_observation_id) REFERENCES source_observation(id) ON DELETE RESTRICT` |
| `instrument_expression_manifest_start_block_id_fkey` | foreign key | `FOREIGN KEY (start_block_id) REFERENCES text_block(id) ON DELETE RESTRICT` |
| `instrument_expression_manifest_supersedes_manifest_id_fkey` | foreign key | `FOREIGN KEY (supersedes_manifest_id) REFERENCES instrument_expression_manifest(id) ON DELETE RESTRICT` |
| `instrument_expression_manifest_pkey` | primary key | `PRIMARY KEY (id)` |
| `manifest_historical_retention_guard` | trigger | `TRIGGER DEFERRABLE INITIALLY DEFERRED` |
| `manifest_historical_versions_guard` | trigger | `TRIGGER DEFERRABLE INITIALLY DEFERRED` |
| `manifest_undated_instrument_guard` | trigger | `TRIGGER DEFERRABLE INITIALLY DEFERRED` |
| `manifest_undated_retirement_guard` | trigger | `TRIGGER DEFERRABLE INITIALLY DEFERRED` |

| Index | Size | Definition |
|---|---|---|
| `expression_manifest_document_span` | 56 kB | `btree (document_id, start_block_id, end_block_id) WHERE is_active` |
| `instrument_expression_manifest_pkey` | 328 kB | `btree (id)` |
| `uq_expression_manifest_active_ordinal` | 40 kB | `btree (source_observation_id, expression_ordinal) WHERE is_active` |

| Trigger | Definition |
|---|---|
| `expression_manifest_span_guard` | `CREATE TRIGGER expression_manifest_span_guard BEFORE INSERT OR UPDATE OF source_observation_id, document_id, start_block_id, end_block_id ON public.instrument_expression_manifest FOR EACH ROW EXECUTE FUNCTION check_expression_manifest_span()` |
| `manifest_historical_retention_guard` | `CREATE CONSTRAINT TRIGGER manifest_historical_retention_guard AFTER DELETE OR UPDATE OF is_active, historical_validity, current_source_observation_id, current_expression_ordinal ON public.instrument_expression_manifest DEFERRABLE INITIALLY DEFERRED FOR EACH ROW WHEN ((old.historical_validity IS NOT NULL)) EXECUTE FUNCTION check_historical_retention()` |
| `manifest_historical_versions_guard` | `CREATE CONSTRAINT TRIGGER manifest_historical_versions_guard AFTER INSERT OR UPDATE OF historical_validity, is_active ON public.instrument_expression_manifest DEFERRABLE INITIALLY DEFERRED FOR EACH ROW WHEN (((new.historical_validity IS NOT NULL) AND new.is_active)) EXECUTE FUNCTION check_historical_versions()` |
| `manifest_undated_instrument_guard` | `CREATE CONSTRAINT TRIGGER manifest_undated_instrument_guard AFTER INSERT OR UPDATE OF detected_year, materialized_instrument_id ON public.instrument_expression_manifest DEFERRABLE INITIALLY DEFERRED FOR EACH ROW WHEN (((new.detected_year IS NULL) AND (new.materialized_instrument_id IS NOT NULL))) EXECUTE FUNCTION check_manifest_undated_instrument()` |
| `manifest_undated_retirement_guard` | `CREATE CONSTRAINT TRIGGER manifest_undated_retirement_guard AFTER DELETE OR UPDATE OF is_active, detected_year ON public.instrument_expression_manifest DEFERRABLE INITIALLY DEFERRED FOR EACH ROW WHEN ((old.detected_year IS NULL)) EXECUTE FUNCTION check_manifest_undated_retirement()` |

<a id="table-instrument-expression-span"></a>
#### `instrument_expression_span`

Exact ordered immutable block ranges owned by one versioned legal-expression manifest; multiple rows represent a discontiguous expression.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `manifest_id` | uuid | not null |  |  |
| `span_ordinal` | smallint | not null |  |  |
| `start_block_id` | bigint | not null |  |  |
| `end_block_id` | bigint | not null |  |  |
| `created_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `instrument_expression_span_check` | check | `CHECK ((start_block_id <= end_block_id))` |
| `instrument_expression_span_span_ordinal_check` | check | `CHECK ((span_ordinal >= 0))` |
| `instrument_expression_span_end_block_id_fkey` | foreign key | `FOREIGN KEY (end_block_id) REFERENCES text_block(id) ON DELETE RESTRICT` |
| `instrument_expression_span_manifest_id_fkey` | foreign key | `FOREIGN KEY (manifest_id) REFERENCES instrument_expression_manifest(id) ON DELETE RESTRICT` |
| `instrument_expression_span_start_block_id_fkey` | foreign key | `FOREIGN KEY (start_block_id) REFERENCES text_block(id) ON DELETE RESTRICT` |
| `instrument_expression_span_pkey` | primary key | `PRIMARY KEY (id)` |
| `instrument_expression_span_manifest_id_span_ordinal_key` | unique | `UNIQUE (manifest_id, span_ordinal)` |

| Index | Size | Definition |
|---|---|---|
| `instrument_expression_span_manifest_id_span_ordinal_key` | 264 kB | `btree (manifest_id, span_ordinal)` |
| `instrument_expression_span_pkey` | 144 kB | `btree (id)` |

| Trigger | Definition |
|---|---|
| `expression_source_span_guard` | `CREATE TRIGGER expression_source_span_guard BEFORE INSERT OR UPDATE OF manifest_id, start_block_id, end_block_id ON public.instrument_expression_span FOR EACH ROW EXECUTE FUNCTION check_expression_source_span()` |

<a id="table-instrument-facet"></a>
#### `instrument_facet`

Instrument facets (D-163; docs/03b §6.1): subject_matter by title rule, each value with its vocabulary version. Derived by nizam.workers.facets; audit A37.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `instrument_id` | uuid | not null |  |  |
| `facet` | text | not null |  |  |
| `value` | text | not null |  |  |
| `taxonomy_ver` | integer | not null |  |  |
| `method` | text | not null |  |  |
| `evidence` | text |  |  |  |
| `builder` | text | not null |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `instrument_facet_method_check` | check | `CHECK ((method = ANY (ARRAY['title_rule'::text, 'classifier'::text, 'human'::text])))` |
| `instrument_facet_facet_taxonomy_ver_fkey` | foreign key | `FOREIGN KEY (facet, taxonomy_ver) REFERENCES taxonomy_version(facet, version)` |
| `instrument_facet_instrument_id_fkey` | foreign key | `FOREIGN KEY (instrument_id) REFERENCES instrument(id) ON DELETE CASCADE` |
| `instrument_facet_pkey` | primary key | `PRIMARY KEY (instrument_id, facet, value)` |

| Index | Size | Definition |
|---|---|---|
| `instrument_facet_pkey` | 840 kB | `btree (instrument_id, facet, value)` |
| `ix_instrument_facet_value` | 136 kB | `btree (facet, value)` |

<a id="table-instrument-identity-resolution"></a>
#### `instrument_identity_resolution`

Append-only proof that two instrument revisions have identical relative structure and text; source observations remain distinct.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | uuid | not null | `gen_random_uuid()` |  |
| `duplicate_instrument_id` | uuid | not null |  |  |
| `canonical_instrument_id` | uuid | not null |  |  |
| `source_sha256` | character(64) | not null |  |  |
| `tree_sha256` | character(64) | not null |  |  |
| `method` | text | not null |  |  |
| `evidence` | jsonb | not null |  |  |
| `resolved_by` | text | not null |  |  |
| `resolved_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `instrument_identity_resolution_check` | check | `CHECK ((duplicate_instrument_id <> canonical_instrument_id))` |
| `instrument_identity_resolution_evidence_check` | check | `CHECK ((jsonb_typeof(evidence) = 'object'::text))` |
| `instrument_identity_resolution_tree_sha256_check` | check | `CHECK ((tree_sha256 ~ '^[0-9a-f]{64}$'::text))` |
| `instrument_identity_resolution_canonical_instrument_id_fkey` | foreign key | `FOREIGN KEY (canonical_instrument_id) REFERENCES instrument(id) ON DELETE RESTRICT` |
| `instrument_identity_resolution_duplicate_instrument_id_fkey` | foreign key | `FOREIGN KEY (duplicate_instrument_id) REFERENCES instrument(id) ON DELETE RESTRICT` |
| `instrument_identity_resolution_source_sha256_fkey` | foreign key | `FOREIGN KEY (source_sha256) REFERENCES blob(sha256) ON DELETE RESTRICT` |
| `instrument_identity_resolution_pkey` | primary key | `PRIMARY KEY (id)` |
| `instrument_identity_resolution_duplicate_instrument_id_key` | unique | `UNIQUE (duplicate_instrument_id)` |

| Index | Size | Definition |
|---|---|---|
| `instrument_identity_canonical` | 40 kB | `btree (canonical_instrument_id)` |
| `instrument_identity_resolution_duplicate_instrument_id_key` | 40 kB | `btree (duplicate_instrument_id)` |
| `instrument_identity_resolution_pkey` | 40 kB | `btree (id)` |

<a id="table-instrument-metadata-assertion"></a>
#### `instrument_metadata_assertion`

Append-only: one metadata field of one expression (display_title, number, enacted_on, commenced_on, text_language, status, long_title, territorial_extent, year, kind) with its basis and, for printed facts, the verbatim quote and source block. instrument columns are derived from v_instrument_metadata_current by tools/apply_instrument_metadata.py (year and kind correct the catalogue value, re-applied after every replay); territorial_extent is read by v_instrument_currency. Migrations 0070, 0082, 0083, 0095, 0101.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `source_observation_id` | bigint | not null |  |  |
| `expression_ordinal` | smallint | not null |  |  |
| `field` | text | not null |  |  |
| `value` | text |  |  |  |
| `assertion` | text | not null |  |  |
| `basis` | text | not null |  |  |
| `source_block_id` | bigint |  |  |  |
| `source_page` | integer |  |  |  |
| `quote` | text |  |  |  |
| `method` | text | not null |  |  |
| `evidence` | jsonb | not null |  |  |
| `recorded_by` | text | not null |  |  |
| `recorded_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `instrument_metadata_assertion_assertion_check` | check | `CHECK ((assertion = ANY (ARRAY['asserted'::text, 'withdrawn'::text])))` |
| `instrument_metadata_assertion_basis_check` | check | `CHECK ((btrim(basis) <> ''::text))` |
| `instrument_metadata_assertion_check` | check | `CHECK (((assertion = 'asserted'::text) = (value IS NOT NULL)))` |
| `instrument_metadata_assertion_check1` | check | `CHECK (((value IS NULL) OR (field <> ALL (ARRAY['enacted_on'::text, 'commenced_on'::text])) OR (value ~ '^\d{4}-\d{2}-\d{2}$'::text)))` |
| `instrument_metadata_assertion_check2` | check | `CHECK (((value IS NULL) OR (field <> 'text_language'::text) OR (value = ANY (ARRAY['en'::text, 'ur'::text, 'sd'::text]))))` |
| `instrument_metadata_assertion_evidence_check` | check | `CHECK (COALESCE(((jsonb_typeof(evidence) = 'object'::text) AND (btrim((evidence ->> 'reviewer_type'::text)) <> ''::text)), false))` |
| `instrument_metadata_assertion_expression_ordinal_check` | check | `CHECK ((expression_ordinal >= 0))` |
| `instrument_metadata_assertion_extent_value` | check | `CHECK (((value IS NULL) OR (field <> 'territorial_extent'::text) OR (value ~ '^(punjab\|sindh\|kp\|balochistan\|ict)(,(punjab\|sindh\|kp\|balochistan\|ict))*$'::text)))` |
| `instrument_metadata_assertion_field` | check | `CHECK ((field = ANY (ARRAY['display_title'::text, 'number'::text, 'enacted_on'::text, 'commenced_on'::text, 'text_language'::text, 'status'::text, 'long_title'::text, 'territorial_extent'::text, 'year'::text, 'kind'::text])))` |
| `instrument_metadata_assertion_kind_value` | check | `CHECK (((value IS NULL) OR (field <> 'kind'::text) OR (value = ANY (ARRAY['constitution'::text, 'act'::text, 'ordinance'::text, 'order'::text, 'regulation'::text, 'rules'::text, 'sro'::text, 'notification'::text]))))` |
| `instrument_metadata_assertion_method_check` | check | `CHECK ((btrim(method) <> ''::text))` |
| `instrument_metadata_assertion_printed_fact` | check | `CHECK (((assertion = 'withdrawn'::text) OR (field <> ALL (ARRAY['number'::text, 'enacted_on'::text, 'commenced_on'::text, 'status'::text, 'long_title'::text, 'territorial_extent'::text, 'year'::text, 'kind'::text])) OR ((quote IS NOT NULL) AND (btrim(quote) <> ''::text) AND (source_block_id IS NOT NULL))))` |
| `instrument_metadata_assertion_recorded_by_check` | check | `CHECK ((btrim(recorded_by) <> ''::text))` |
| `instrument_metadata_assertion_source_block_id_check` | check | `CHECK (((source_block_id IS NULL) OR (source_block_id > 0)))` |
| `instrument_metadata_assertion_source_page_check` | check | `CHECK (((source_page IS NULL) OR (source_page > 0)))` |
| `instrument_metadata_assertion_status_value` | check | `CHECK (((value IS NULL) OR (field <> 'status'::text) OR (value = ANY (ARRAY['in_force'::text, 'lapsed'::text, 'unknown'::text]))))` |
| `instrument_metadata_assertion_value_check` | check | `CHECK (((value IS NULL) OR (btrim(value) <> ''::text)))` |
| `instrument_metadata_assertion_year_value` | check | `CHECK (((value IS NULL) OR (field <> 'year'::text) OR ((value ~ '^\d{4}$'::text) AND (((value)::integer >= 1800) AND ((value)::integer <= 2100)))))` |
| `instrument_metadata_assertion_source_observation_id_fkey` | foreign key | `FOREIGN KEY (source_observation_id) REFERENCES source_observation(id) ON DELETE RESTRICT` |
| `instrument_metadata_assertion_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `instrument_metadata_assertion_key` | 3.3 MB | `btree (source_observation_id, expression_ordinal, field, recorded_at DESC, id DESC)` |
| `instrument_metadata_assertion_pkey` | 1.3 MB | `btree (id)` |

| Trigger | Definition |
|---|---|
| `instrument_metadata_assertion_guard` | `CREATE TRIGGER instrument_metadata_assertion_guard BEFORE INSERT OR DELETE OR UPDATE ON public.instrument_metadata_assertion FOR EACH ROW EXECUTE FUNCTION check_instrument_metadata_assertion()` |
| `instrument_metadata_assertion_no_truncate` | `CREATE TRIGGER instrument_metadata_assertion_no_truncate BEFORE TRUNCATE ON public.instrument_metadata_assertion FOR EACH STATEMENT EXECUTE FUNCTION check_instrument_metadata_assertion()` |

<a id="table-instrument-revision-archive-manifest"></a>
#### `instrument_revision_archive_manifest`

Query-visible chain of custody for superseded derived legal trees removed only after a restore-tested archive.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `batch_id` | uuid | not null |  |  |
| `archived_instrument_id` | uuid | not null |  |  |
| `retained_instrument_id` | uuid | not null |  |  |
| `source_observation_id` | bigint | not null |  |  |
| `reason` | text | not null |  |  |
| `archived_record` | jsonb | not null |  |  |
| `archived_run` | jsonb |  |  |  |
| `retained_run` | jsonb |  |  |  |
| `derived_counts` | jsonb | not null |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `instrument_revision_archive_manifest_batch_id_fkey` | foreign key | `FOREIGN KEY (batch_id) REFERENCES revision_archive_batch(id) ON DELETE RESTRICT` |
| `instrument_revision_archive_manifest_source_observation_id_fkey` | foreign key | `FOREIGN KEY (source_observation_id) REFERENCES source_observation(id) ON DELETE RESTRICT` |
| `instrument_revision_archive_manifest_pkey` | primary key | `PRIMARY KEY (batch_id, archived_instrument_id)` |

| Index | Size | Definition |
|---|---|---|
| `instrument_revision_archive_manifest_pkey` | 2.8 MB | `btree (batch_id, archived_instrument_id)` |
| `instrument_revision_archive_observation` | 568 kB | `btree (source_observation_id)` |

<a id="table-instrument-source"></a>
#### `instrument_source`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `instrument_id` | uuid | not null |  |  |
| `source_observation_id` | bigint | not null |  |  |
| `role` | text | not null | `'primary'::text` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `instrument_source_role_check` | check | `CHECK ((role = ANY (ARRAY['primary'::text, 'supporting'::text, 'conflicting'::text])))` |
| `instrument_source_instrument_id_fkey` | foreign key | `FOREIGN KEY (instrument_id) REFERENCES instrument(id) ON DELETE RESTRICT` |
| `instrument_source_source_observation_id_fkey` | foreign key | `FOREIGN KEY (source_observation_id) REFERENCES source_observation(id) ON DELETE RESTRICT` |
| `instrument_source_pkey` | primary key | `PRIMARY KEY (instrument_id, source_observation_id)` |

| Index | Size | Definition |
|---|---|---|
| `instrument_source_pkey` | 920 kB | `btree (instrument_id, source_observation_id)` |

<a id="table-instrument-status-assertion"></a>
#### `instrument_status_assertion`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `instrument_id` | uuid | not null |  |  |
| `asserted_status` | lifecycle_state | not null |  |  |
| `source_observation_id` | bigint |  |  |  |
| `method` | text | not null |  |  |
| `review_state` | text | not null |  |  |
| `evidence` | jsonb | not null | `'{}'::jsonb` |  |
| `recorded_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `instrument_status_assertion_review_state_check` | check | `CHECK ((review_state = ANY (ARRAY['candidate'::text, 'accepted'::text, 'rejected'::text])))` |
| `instrument_status_assertion_instrument_id_fkey` | foreign key | `FOREIGN KEY (instrument_id) REFERENCES instrument(id) ON DELETE RESTRICT` |
| `instrument_status_assertion_source_observation_id_fkey` | foreign key | `FOREIGN KEY (source_observation_id) REFERENCES source_observation(id) ON DELETE RESTRICT` |
| `instrument_status_assertion_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `instrument_status_assertion_instrument` | 8 kB | `btree (instrument_id)` |
| `instrument_status_assertion_pkey` | 8 kB | `btree (id)` |

<a id="table-instrument-supersession"></a>
#### `instrument_supersession`

Append-only: an Ordinance linked to a later Act of the same jurisdiction and folded title (docs/03b superseded_by; owner decision 2026-10-21 q6). basis act_text_names_ordinance when the Act's text names it, else same_title_successor_act. Does not set lifecycle status. Migration 0067.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `superseded_observation_id` | bigint | not null |  |  |
| `superseded_expression_ordinal` | smallint | not null |  |  |
| `superseding_observation_id` | bigint | not null |  |  |
| `superseding_expression_ordinal` | smallint | not null |  |  |
| `superseded_title` | text | not null |  |  |
| `superseded_year` | smallint | not null |  |  |
| `superseding_title` | text | not null |  |  |
| `superseding_year` | smallint | not null |  |  |
| `matched_key` | text | not null |  |  |
| `basis` | text | not null |  |  |
| `assertion` | text | not null |  |  |
| `method` | text | not null |  |  |
| `evidence` | jsonb | not null |  |  |
| `recorded_by` | text | not null |  |  |
| `recorded_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `instrument_supersession_assertion_check` | check | `CHECK ((assertion = ANY (ARRAY['superseded'::text, 'withdrawn'::text])))` |
| `instrument_supersession_basis` | check | `CHECK ((basis = ANY (ARRAY['act_text_names_ordinance'::text, 'same_title_successor_act'::text, 'supersession_clause'::text, 'later_law_records_expiry'::text])))` |
| `instrument_supersession_check` | check | `CHECK (((superseded_observation_id <> superseding_observation_id) OR (superseded_expression_ordinal <> superseding_expression_ordinal)))` |
| `instrument_supersession_check1` | check | `CHECK ((superseding_year >= superseded_year))` |
| `instrument_supersession_evidence_check` | check | `CHECK (COALESCE(((jsonb_typeof(evidence) = 'object'::text) AND (btrim((evidence ->> 'reviewer_type'::text)) <> ''::text) AND (btrim((evidence ->> 'owner_decision'::text)) <> ''::text)), false))` |
| `instrument_supersession_expiry_evidence` | check | `CHECK (((basis <> 'later_law_records_expiry'::text) OR ((jsonb_typeof((evidence -> 'quotes'::text)) = 'array'::text) AND (jsonb_array_length((evidence -> 'quotes'::text)) > 0) AND (COALESCE((evidence ->> 'not_current_from'::text), ''::text) ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'::text) AND (btrim(COALESCE((evidence ->> 'not_current_from_basis'::text), ''::text)) <> ''::text))))` |
| `instrument_supersession_matched_key_check` | check | `CHECK ((btrim(matched_key) <> ''::text))` |
| `instrument_supersession_method_check` | check | `CHECK ((btrim(method) <> ''::text))` |
| `instrument_supersession_recorded_by_check` | check | `CHECK ((btrim(recorded_by) <> ''::text))` |
| `instrument_supersession_superseded_expression_ordinal_check` | check | `CHECK ((superseded_expression_ordinal >= 0))` |
| `instrument_supersession_superseded_title_check` | check | `CHECK ((btrim(superseded_title) <> ''::text))` |
| `instrument_supersession_superseded_year_check` | check | `CHECK (((superseded_year >= 1800) AND (superseded_year <= 2100)))` |
| `instrument_supersession_superseding_expression_ordinal_check` | check | `CHECK ((superseding_expression_ordinal >= 0))` |
| `instrument_supersession_superseding_title_check` | check | `CHECK ((btrim(superseding_title) <> ''::text))` |
| `instrument_supersession_superseding_year_check` | check | `CHECK (((superseding_year >= 1800) AND (superseding_year <= 2100)))` |
| `instrument_supersession_superseded_observation_id_fkey` | foreign key | `FOREIGN KEY (superseded_observation_id) REFERENCES source_observation(id) ON DELETE RESTRICT` |
| `instrument_supersession_superseding_observation_id_fkey` | foreign key | `FOREIGN KEY (superseding_observation_id) REFERENCES source_observation(id) ON DELETE RESTRICT` |
| `instrument_supersession_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `instrument_supersession_key` | 48 kB | `btree (superseded_observation_id, superseded_expression_ordinal, superseding_observation_id, superseding_expression_ordinal, recorded_at DESC, id DESC)` |
| `instrument_supersession_pkey` | 32 kB | `btree (id)` |

| Trigger | Definition |
|---|---|
| `instrument_supersession_guard` | `CREATE TRIGGER instrument_supersession_guard BEFORE INSERT OR DELETE OR UPDATE ON public.instrument_supersession FOR EACH ROW EXECUTE FUNCTION check_instrument_supersession()` |
| `instrument_supersession_no_truncate` | `CREATE TRIGGER instrument_supersession_no_truncate BEFORE TRUNCATE ON public.instrument_supersession FOR EACH STATEMENT EXECUTE FUNCTION check_instrument_supersession()` |

<a id="table-instrument-toc-entry"></a>
#### `instrument_toc_entry`

The statute's own printed contents list, entry by entry, linked to the provisions the body walk produced. A NULL provision_id is a gap the document itself proves exists -- see v_toc_gap.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `instrument_id` | uuid | not null |  |  |
| `ordinal` | integer | not null |  |  |
| `printed_label` | text | not null |  | The label exactly as the contents list prints it -- what a citation names. |
| `printed_heading` | text |  |  |  |
| `printed_page` | integer |  |  |  |
| `entry_kind` | text | not null | `'section'::text` | Kind named by the printed contents row: section, schedule, or structural part. |
| `provision_id` | uuid |  |  |  |
| `match_method` | text | not null |  | label: the body used the same label. label_repaired: a superscript amendment marker was fused to the number and the contents arbitrated it. unmatched: the body walk never produced this provision. |
| `source_block_id` | bigint |  |  | Immutable extracted block containing this parsed printed entry; join to text_block for verbatim text, bbox, script and reading order. |
| `source_page` | integer |  |  | One-based physical PDF page containing this entry, not a printed page number appearing in the contents list. |
| `source_char_offset` | integer |  |  | Character index, within source_block_id's verbatim text, of the first character of this row's printed label. Disambiguates several printed contents rows merged into one extracted block; NULL for rows parsed before offsets were recorded. |

| Constraint | Kind | Definition |
|---|---|---|
| `instrument_toc_entry_entry_kind_check` | check | `CHECK ((entry_kind = ANY (ARRAY['section'::text, 'schedule'::text, 'part'::text])))` |
| `instrument_toc_entry_source_char_offset_check` | check | `CHECK (((source_char_offset IS NULL) OR (source_char_offset >= 0)))` |
| `instrument_toc_entry_source_page_check` | check | `CHECK (((source_page IS NULL) OR (source_page > 0)))` |
| `instrument_toc_entry_instrument_id_fkey` | foreign key | `FOREIGN KEY (instrument_id) REFERENCES instrument(id) ON DELETE CASCADE` |
| `instrument_toc_entry_provision_id_fkey` | foreign key | `FOREIGN KEY (provision_id) REFERENCES provision(id) ON DELETE SET NULL` |
| `instrument_toc_entry_source_block_id_fkey` | foreign key | `FOREIGN KEY (source_block_id) REFERENCES text_block(id) ON DELETE RESTRICT` |
| `instrument_toc_entry_pkey` | primary key | `PRIMARY KEY (id)` |
| `instrument_toc_entry_instrument_id_ordinal_key` | unique | `UNIQUE (instrument_id, ordinal)` |

| Index | Size | Definition |
|---|---|---|
| `instrument_toc_entry_instrument_id_ordinal_key` | 8.2 MB | `btree (instrument_id, ordinal)` |
| `instrument_toc_entry_pkey` | 4.1 MB | `btree (id)` |
| `toc_entry_heading_trgm` | 18.7 MB | `gin (printed_heading gin_trgm_ops)` |
| `toc_entry_instrument` | 8.2 MB | `btree (instrument_id, ordinal)` |
| `toc_entry_provision` | 5.3 MB | `btree (provision_id) WHERE (provision_id IS NOT NULL)` |
| `toc_entry_source_anchor` | 8.4 MB | `btree (instrument_id, source_block_id, source_char_offset) WHERE ((source_block_id IS NOT NULL) AND (source_char_offset IS NOT NULL))` |
| `toc_entry_source_block` | 2.9 MB | `btree (source_block_id) WHERE (source_block_id IS NOT NULL)` |
| `toc_entry_source_page` | 8.2 MB | `btree (instrument_id, source_page, ordinal)` |
| `toc_entry_unmatched` | 136 kB | `btree (instrument_id) WHERE (provision_id IS NULL)` |

<a id="table-job"></a>
#### `job`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | uuid | not null | `gen_random_uuid()` |  |
| `kind` | text | not null |  |  |
| `actor_id` | uuid |  |  |  |
| `scope_json` | jsonb | not null |  |  |
| `input_digest` | character(64) | not null |  |  |
| `payload_ciphertext` | bytea |  |  |  |
| `status` | text | not null | `'queued'::text` |  |
| `priority` | smallint | not null | `0` |  |
| `attempts` | integer | not null | `0` |  |
| `max_attempts` | integer | not null | `3` |  |
| `available_at` | timestamp with time zone | not null | `now()` |  |
| `lease_owner` | text |  |  |  |
| `lease_until` | timestamp with time zone |  |  |  |
| `heartbeat_at` | timestamp with time zone |  |  |  |
| `result_ref` | text |  |  |  |
| `error_code` | text |  |  |  |
| `created_at` | timestamp with time zone | not null | `now()` |  |
| `finished_at` | timestamp with time zone |  |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `job_attempts_check` | check | `CHECK ((attempts >= 0))` |
| `job_check` | check | `CHECK (((status = 'leased'::text) = ((lease_owner IS NOT NULL) AND (lease_until IS NOT NULL))))` |
| `job_check1` | check | `CHECK (((status = ANY (ARRAY['succeeded'::text, 'failed'::text, 'dead'::text])) = (finished_at IS NOT NULL)))` |
| `job_check2` | check | `CHECK (((status <> 'succeeded'::text) OR (result_ref IS NOT NULL)))` |
| `job_check3` | check | `CHECK (((status <> ALL (ARRAY['failed'::text, 'dead'::text])) OR (error_code IS NOT NULL)))` |
| `job_check4` | check | `CHECK (((kind <> 'judgment_summary'::text) OR ((actor_id IS NULL) AND (payload_ciphertext IS NULL))))` |
| `job_input_digest_check` | check | `CHECK ((input_digest ~ '^[0-9a-f]{64}$'::text))` |
| `job_kind_check` | check | `CHECK ((kind = 'judgment_summary'::text))` |
| `job_max_attempts_check` | check | `CHECK ((max_attempts >= 1))` |
| `job_status_check` | check | `CHECK ((status = ANY (ARRAY['queued'::text, 'leased'::text, 'succeeded'::text, 'failed'::text, 'dead'::text])))` |
| `job_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `ix_job_lease` | 16 kB | `btree (lease_until) WHERE (status = 'leased'::text)` |
| `ix_job_ready` | 16 kB | `btree (priority DESC, available_at) WHERE (status = 'queued'::text)` |
| `job_pkey` | 16 kB | `btree (id)` |
| `ux_job_open_input` | 16 kB | `btree (kind, input_digest) WHERE (status = ANY (ARRAY['queued'::text, 'leased'::text]))` |

<a id="table-judgment"></a>
#### `judgment`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | uuid | not null | `gen_random_uuid()` |  |
| `decided_on` | date | not null |  |  |
| `document_id` | bigint | not null |  |  |
| `court_code` | text | not null |  |  |
| `seat` | text |  |  |  |
| `decided_on_basis` | text | not null |  |  |
| `decided_on_printed` | text |  |  |  |
| `hearing_on` | date |  |  |  |
| `jurisdiction_printed` | text |  |  |  |
| `case_no_printed` | text | not null |  |  |
| `case_type_code` | text |  |  |  |
| `case_number` | text |  |  |  |
| `case_year` | smallint |  |  |  |
| `bench_printed` | text[] | not null | `'{}'::text[]` |  |
| `bench_size` | smallint |  |  |  |
| `reported_flag` | boolean |  |  |  |
| `disposition` | text |  |  |  |
| `disposition_printed` | text |  |  |  |
| `neutral_citation` | text |  |  |  |
| `parties_raw` | text |  |  |  |
| `parties_display` | text |  |  |  |
| `publish_scope` | text | not null | `'judgments'::text` |  |
| `parser` | text | not null |  |  |
| `is_active` | boolean | not null | `true` |  |
| `retired_at` | timestamp with time zone |  |  |  |
| `created_at` | timestamp with time zone | not null | `now()` |  |
| `undated_reason` | text |  |  |  |
| `decided_not_before` | date |  |  |  |
| `decided_not_before_basis` | text |  |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `ck_judgment_active` | check | `CHECK ((is_active = (retired_at IS NULL)))` |
| `ck_judgment_hearing` | check | `CHECK (((hearing_on IS NULL) OR (hearing_on <= decided_on)))` |
| `ck_judgment_not_before` | check | `CHECK ((((decided_not_before IS NULL) = (decided_not_before_basis IS NULL)) AND ((decided_not_before IS NULL) OR ((decided_on_basis = 'undated'::text) AND (decided_not_before <= decided_on)))))` |
| `ck_judgment_undated` | check | `CHECK ((((decided_on_basis = 'undated'::text) = (undated_reason IS NOT NULL)) AND ((decided_on_basis = 'undated'::text) = (decided_on_printed IS NULL))))` |
| `judgment_bench_size_check` | check | `CHECK ((bench_size > 0))` |
| `judgment_case_year_check` | check | `CHECK (((case_year >= 1947) AND (case_year <= 2100)))` |
| `judgment_decided_not_before_basis_check` | check | `CHECK ((decided_not_before_basis = ANY (ARRAY['hearing'::text, 'case_year'::text])))` |
| `judgment_decided_on_basis_check` | check | `CHECK ((decided_on_basis = ANY (ARRAY['announced'::text, 'signed_at'::text, 'date_of_decision'::text, 'date_of_order'::text, 'undated'::text])))` |
| `judgment_disposition_check` | check | `CHECK ((disposition = ANY (ARRAY['allowed'::text, 'dismissed'::text, 'partly_allowed'::text, 'remanded'::text, 'disposed'::text, 'leave_granted'::text, 'leave_refused'::text, 'adjourned'::text])))` |
| `judgment_publish_scope_check` | check | `CHECK ((publish_scope = 'judgments'::text))` |
| `judgment_case_type_code_fkey` | foreign key | `FOREIGN KEY (case_type_code) REFERENCES case_type(code)` |
| `judgment_court_code_fkey` | foreign key | `FOREIGN KEY (court_code) REFERENCES court(code)` |
| `judgment_document_id_fkey` | foreign key | `FOREIGN KEY (document_id) REFERENCES judgment_document(id)` |
| `judgment_pkey` | primary key | `PRIMARY KEY (id, decided_on)` |

| Index | Size | Definition |
|---|---|---|
| `ix_judgment_court_case` | 0 B | `btree (court_code, case_type_code, case_number, case_year)` |
| `judgment_pkey` | 0 B | `btree (id, decided_on)` |
| `ux_judgment_active_document` | 0 B | `btree (document_id, decided_on) WHERE is_active` |

<a id="table-judgment-block"></a>
#### `judgment_block`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `document_id` | bigint | not null |  |  |
| `reading_order` | integer | not null |  |  |
| `page_no` | integer | not null |  |  |
| `x0` | real |  |  |  |
| `y0` | real |  |  |  |
| `x1` | real |  |  |  |
| `y1` | real |  |  |  |
| `text` | text | not null |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `judgment_block_page_no_check` | check | `CHECK ((page_no >= 1))` |
| `judgment_block_reading_order_check` | check | `CHECK ((reading_order >= 0))` |
| `judgment_block_document_id_fkey` | foreign key | `FOREIGN KEY (document_id) REFERENCES judgment_document(id)` |
| `judgment_block_pkey` | primary key | `PRIMARY KEY (document_id, reading_order)` |

| Index | Size | Definition |
|---|---|---|
| `judgment_block_pkey` | 512.4 MB | `btree (document_id, reading_order)` |

<a id="table-judgment-case"></a>
#### `judgment_case`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `judgment_id` | uuid | not null |  |  |
| `decided_on` | date | not null |  |  |
| `case_key` | text | not null |  |  |
| `role` | text | not null |  |  |
| `builder` | text | not null |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `judgment_case_role_check` | check | `CHECK ((role = ANY (ARRAY['lead'::text, 'joined'::text])))` |
| `judgment_case_case_key_fkey` | foreign key | `FOREIGN KEY (case_key) REFERENCES judicial_case(case_key)` |
| `judgment_case_judgment_id_decided_on_fkey` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment(id, decided_on)` |
| `judgment_case_judgment_id_decided_on_fkey1` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p_pre2010(id, decided_on)` |
| `judgment_case_judgment_id_decided_on_fkey10` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2018(id, decided_on)` |
| `judgment_case_judgment_id_decided_on_fkey11` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2019(id, decided_on)` |
| `judgment_case_judgment_id_decided_on_fkey12` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2020(id, decided_on)` |
| `judgment_case_judgment_id_decided_on_fkey13` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2021(id, decided_on)` |
| `judgment_case_judgment_id_decided_on_fkey14` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2022(id, decided_on)` |
| `judgment_case_judgment_id_decided_on_fkey15` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2023(id, decided_on)` |
| `judgment_case_judgment_id_decided_on_fkey16` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2024(id, decided_on)` |
| `judgment_case_judgment_id_decided_on_fkey17` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2025(id, decided_on)` |
| `judgment_case_judgment_id_decided_on_fkey18` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2026(id, decided_on)` |
| `judgment_case_judgment_id_decided_on_fkey19` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2027(id, decided_on)` |
| `judgment_case_judgment_id_decided_on_fkey2` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2010(id, decided_on)` |
| `judgment_case_judgment_id_decided_on_fkey3` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2011(id, decided_on)` |
| `judgment_case_judgment_id_decided_on_fkey4` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2012(id, decided_on)` |
| `judgment_case_judgment_id_decided_on_fkey5` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2013(id, decided_on)` |
| `judgment_case_judgment_id_decided_on_fkey6` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2014(id, decided_on)` |
| `judgment_case_judgment_id_decided_on_fkey7` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2015(id, decided_on)` |
| `judgment_case_judgment_id_decided_on_fkey8` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2016(id, decided_on)` |
| `judgment_case_judgment_id_decided_on_fkey9` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2017(id, decided_on)` |
| `judgment_case_pkey` | primary key | `PRIMARY KEY (judgment_id, decided_on, case_key)` |

| Index | Size | Definition |
|---|---|---|
| `ix_judgment_case_key` | 6.6 MB | `btree (case_key)` |
| `judgment_case_pkey` | 13.0 MB | `btree (judgment_id, decided_on, case_key)` |
| `ux_judgment_case_lead` | 5.6 MB | `btree (judgment_id, decided_on) WHERE (role = 'lead'::text)` |

<a id="table-judgment-case-reference"></a>
#### `judgment_case_reference`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `paragraph_id` | uuid | not null |  |  |
| `decided_on` | date | not null |  |  |
| `judgment_id` | uuid | not null |  |  |
| `char_start` | integer | not null |  |  |
| `char_end` | integer | not null |  |  |
| `raw` | text | not null |  |  |
| `reporter_series` | text |  |  |  |
| `reporter_year` | smallint |  |  |  |
| `reporter_court` | text |  |  |  |
| `reporter_page` | integer |  |  |  |
| `case_printed` | text |  |  |  |
| `dst_judgment_id` | uuid |  |  |  |
| `resolution` | text | not null |  |  |
| `linker` | text | not null |  |  |
| `dst_case_key` | text |  |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `ck_jcr_resolved` | check | `CHECK ( CASE resolution     WHEN 'resolved'::text THEN ((dst_judgment_id IS NOT NULL) OR (dst_case_key IS NOT NULL))     WHEN 'own_case'::text THEN ((dst_case_key IS NOT NULL) AND (dst_judgment_id IS NULL))     ELSE ((dst_judgment_id IS NULL) AND (dst_case_key IS NULL)) END)` |
| `ck_jcr_span` | check | `CHECK (((0 <= char_start) AND (char_start < char_end)))` |
| `judgment_case_reference_resolution_check` | check | `CHECK ((resolution = ANY (ARRAY['resolved'::text, 'not_held'::text, 'ambiguous'::text, 'own_case'::text])))` |
| `judgment_case_reference_judgment_id_decided_on_fkey` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment(id, decided_on)` |
| `judgment_case_reference_judgment_id_decided_on_fkey1` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p_pre2010(id, decided_on)` |
| `judgment_case_reference_judgment_id_decided_on_fkey10` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2018(id, decided_on)` |
| `judgment_case_reference_judgment_id_decided_on_fkey11` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2019(id, decided_on)` |
| `judgment_case_reference_judgment_id_decided_on_fkey12` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2020(id, decided_on)` |
| `judgment_case_reference_judgment_id_decided_on_fkey13` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2021(id, decided_on)` |
| `judgment_case_reference_judgment_id_decided_on_fkey14` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2022(id, decided_on)` |
| `judgment_case_reference_judgment_id_decided_on_fkey15` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2023(id, decided_on)` |
| `judgment_case_reference_judgment_id_decided_on_fkey16` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2024(id, decided_on)` |
| `judgment_case_reference_judgment_id_decided_on_fkey17` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2025(id, decided_on)` |
| `judgment_case_reference_judgment_id_decided_on_fkey18` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2026(id, decided_on)` |
| `judgment_case_reference_judgment_id_decided_on_fkey19` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2027(id, decided_on)` |
| `judgment_case_reference_judgment_id_decided_on_fkey2` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2010(id, decided_on)` |
| `judgment_case_reference_judgment_id_decided_on_fkey3` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2011(id, decided_on)` |
| `judgment_case_reference_judgment_id_decided_on_fkey4` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2012(id, decided_on)` |
| `judgment_case_reference_judgment_id_decided_on_fkey5` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2013(id, decided_on)` |
| `judgment_case_reference_judgment_id_decided_on_fkey6` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2014(id, decided_on)` |
| `judgment_case_reference_judgment_id_decided_on_fkey7` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2015(id, decided_on)` |
| `judgment_case_reference_judgment_id_decided_on_fkey8` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2016(id, decided_on)` |
| `judgment_case_reference_judgment_id_decided_on_fkey9` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2017(id, decided_on)` |
| `judgment_case_reference_paragraph_id_decided_on_fkey` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph(id, decided_on)` |
| `judgment_case_reference_paragraph_id_decided_on_fkey1` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p_pre2010(id, decided_on)` |
| `judgment_case_reference_paragraph_id_decided_on_fkey10` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2018(id, decided_on)` |
| `judgment_case_reference_paragraph_id_decided_on_fkey11` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2019(id, decided_on)` |
| `judgment_case_reference_paragraph_id_decided_on_fkey12` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2020(id, decided_on)` |
| `judgment_case_reference_paragraph_id_decided_on_fkey13` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2021(id, decided_on)` |
| `judgment_case_reference_paragraph_id_decided_on_fkey14` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2022(id, decided_on)` |
| `judgment_case_reference_paragraph_id_decided_on_fkey15` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2023(id, decided_on)` |
| `judgment_case_reference_paragraph_id_decided_on_fkey16` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2024(id, decided_on)` |
| `judgment_case_reference_paragraph_id_decided_on_fkey17` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2025(id, decided_on)` |
| `judgment_case_reference_paragraph_id_decided_on_fkey18` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2026(id, decided_on)` |
| `judgment_case_reference_paragraph_id_decided_on_fkey19` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2027(id, decided_on)` |
| `judgment_case_reference_paragraph_id_decided_on_fkey2` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2010(id, decided_on)` |
| `judgment_case_reference_paragraph_id_decided_on_fkey3` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2011(id, decided_on)` |
| `judgment_case_reference_paragraph_id_decided_on_fkey4` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2012(id, decided_on)` |
| `judgment_case_reference_paragraph_id_decided_on_fkey5` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2013(id, decided_on)` |
| `judgment_case_reference_paragraph_id_decided_on_fkey6` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2014(id, decided_on)` |
| `judgment_case_reference_paragraph_id_decided_on_fkey7` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2015(id, decided_on)` |
| `judgment_case_reference_paragraph_id_decided_on_fkey8` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2016(id, decided_on)` |
| `judgment_case_reference_paragraph_id_decided_on_fkey9` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2017(id, decided_on)` |
| `judgment_case_reference_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `ix_jcr_case` | 760 kB | `btree (dst_case_key) WHERE (dst_case_key IS NOT NULL)` |
| `ix_jcr_dst` | 560 kB | `btree (dst_judgment_id) WHERE (dst_judgment_id IS NOT NULL)` |
| `ix_jcr_judgment` | 5.1 MB | `btree (judgment_id, decided_on)` |
| `ix_jcr_paragraph` | 7.8 MB | `btree (paragraph_id, decided_on)` |
| `ix_jcr_reporter` | 4.1 MB | `btree (reporter_series, reporter_year, reporter_page)` |
| `judgment_case_reference_pkey` | 7.7 MB | `btree (id)` |

<a id="table-judgment-case-state"></a>
#### `judgment_case_state`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `judgment_id` | uuid | not null |  |  |
| `decided_on` | date | not null |  |  |
| `builder` | text | not null |  |  |
| `outcome` | text | not null |  |  |
| `case_line_read` | text | not null |  |  |
| `header_differs` | boolean | not null | `false` |  |
| `built_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `judgment_case_state_outcome_check` | check | `CHECK ((outcome = ANY (ARRAY['grouped'::text, 'no_number_read'::text, 'no_year_read'::text])))` |
| `judgment_case_state_judgment_id_decided_on_fkey` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment(id, decided_on)` |
| `judgment_case_state_judgment_id_decided_on_fkey1` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p_pre2010(id, decided_on)` |
| `judgment_case_state_judgment_id_decided_on_fkey10` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2018(id, decided_on)` |
| `judgment_case_state_judgment_id_decided_on_fkey11` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2019(id, decided_on)` |
| `judgment_case_state_judgment_id_decided_on_fkey12` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2020(id, decided_on)` |
| `judgment_case_state_judgment_id_decided_on_fkey13` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2021(id, decided_on)` |
| `judgment_case_state_judgment_id_decided_on_fkey14` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2022(id, decided_on)` |
| `judgment_case_state_judgment_id_decided_on_fkey15` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2023(id, decided_on)` |
| `judgment_case_state_judgment_id_decided_on_fkey16` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2024(id, decided_on)` |
| `judgment_case_state_judgment_id_decided_on_fkey17` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2025(id, decided_on)` |
| `judgment_case_state_judgment_id_decided_on_fkey18` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2026(id, decided_on)` |
| `judgment_case_state_judgment_id_decided_on_fkey19` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2027(id, decided_on)` |
| `judgment_case_state_judgment_id_decided_on_fkey2` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2010(id, decided_on)` |
| `judgment_case_state_judgment_id_decided_on_fkey3` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2011(id, decided_on)` |
| `judgment_case_state_judgment_id_decided_on_fkey4` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2012(id, decided_on)` |
| `judgment_case_state_judgment_id_decided_on_fkey5` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2013(id, decided_on)` |
| `judgment_case_state_judgment_id_decided_on_fkey6` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2014(id, decided_on)` |
| `judgment_case_state_judgment_id_decided_on_fkey7` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2015(id, decided_on)` |
| `judgment_case_state_judgment_id_decided_on_fkey8` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2016(id, decided_on)` |
| `judgment_case_state_judgment_id_decided_on_fkey9` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2017(id, decided_on)` |
| `judgment_case_state_pkey` | primary key | `PRIMARY KEY (judgment_id, decided_on)` |

| Index | Size | Definition |
|---|---|---|
| `judgment_case_state_pkey` | 5.8 MB | `btree (judgment_id, decided_on)` |

<a id="table-judgment-chunk"></a>
#### `judgment_chunk`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `paragraph_id` | uuid | not null |  |  |
| `decided_on` | date | not null |  |  |
| `judgment_id` | uuid | not null |  |  |
| `seq` | integer | not null |  |  |
| `char_start` | integer | not null |  |  |
| `char_end` | integer | not null |  |  |
| `context_prefix` | text | not null |  |  |
| `embedding` | bit(1024) |  |  |  |
| `generation_id` | bigint |  |  |  |
| `chunker` | text | not null |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `ck_judgment_chunk_span` | check | `CHECK (((0 <= char_start) AND (char_start < char_end)))` |
| `ck_judgment_chunk_vector` | check | `CHECK (((embedding IS NULL) = (generation_id IS NULL)))` |
| `judgment_chunk_context_prefix_check` | check | `CHECK ((length(context_prefix) <= 240))` |
| `judgment_chunk_seq_check` | check | `CHECK ((seq >= 0))` |
| `judgment_chunk_generation_id_fkey` | foreign key | `FOREIGN KEY (generation_id) REFERENCES embedding_generation(id)` |
| `judgment_chunk_judgment_id_decided_on_fkey` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment(id, decided_on)` |
| `judgment_chunk_judgment_id_decided_on_fkey1` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p_pre2010(id, decided_on)` |
| `judgment_chunk_judgment_id_decided_on_fkey10` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2018(id, decided_on)` |
| `judgment_chunk_judgment_id_decided_on_fkey11` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2019(id, decided_on)` |
| `judgment_chunk_judgment_id_decided_on_fkey12` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2020(id, decided_on)` |
| `judgment_chunk_judgment_id_decided_on_fkey13` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2021(id, decided_on)` |
| `judgment_chunk_judgment_id_decided_on_fkey14` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2022(id, decided_on)` |
| `judgment_chunk_judgment_id_decided_on_fkey15` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2023(id, decided_on)` |
| `judgment_chunk_judgment_id_decided_on_fkey16` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2024(id, decided_on)` |
| `judgment_chunk_judgment_id_decided_on_fkey17` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2025(id, decided_on)` |
| `judgment_chunk_judgment_id_decided_on_fkey18` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2026(id, decided_on)` |
| `judgment_chunk_judgment_id_decided_on_fkey19` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2027(id, decided_on)` |
| `judgment_chunk_judgment_id_decided_on_fkey2` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2010(id, decided_on)` |
| `judgment_chunk_judgment_id_decided_on_fkey3` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2011(id, decided_on)` |
| `judgment_chunk_judgment_id_decided_on_fkey4` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2012(id, decided_on)` |
| `judgment_chunk_judgment_id_decided_on_fkey5` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2013(id, decided_on)` |
| `judgment_chunk_judgment_id_decided_on_fkey6` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2014(id, decided_on)` |
| `judgment_chunk_judgment_id_decided_on_fkey7` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2015(id, decided_on)` |
| `judgment_chunk_judgment_id_decided_on_fkey8` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2016(id, decided_on)` |
| `judgment_chunk_judgment_id_decided_on_fkey9` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2017(id, decided_on)` |
| `judgment_chunk_paragraph_id_decided_on_fkey` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph(id, decided_on)` |
| `judgment_chunk_paragraph_id_decided_on_fkey1` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p_pre2010(id, decided_on)` |
| `judgment_chunk_paragraph_id_decided_on_fkey10` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2018(id, decided_on)` |
| `judgment_chunk_paragraph_id_decided_on_fkey11` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2019(id, decided_on)` |
| `judgment_chunk_paragraph_id_decided_on_fkey12` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2020(id, decided_on)` |
| `judgment_chunk_paragraph_id_decided_on_fkey13` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2021(id, decided_on)` |
| `judgment_chunk_paragraph_id_decided_on_fkey14` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2022(id, decided_on)` |
| `judgment_chunk_paragraph_id_decided_on_fkey15` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2023(id, decided_on)` |
| `judgment_chunk_paragraph_id_decided_on_fkey16` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2024(id, decided_on)` |
| `judgment_chunk_paragraph_id_decided_on_fkey17` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2025(id, decided_on)` |
| `judgment_chunk_paragraph_id_decided_on_fkey18` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2026(id, decided_on)` |
| `judgment_chunk_paragraph_id_decided_on_fkey19` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2027(id, decided_on)` |
| `judgment_chunk_paragraph_id_decided_on_fkey2` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2010(id, decided_on)` |
| `judgment_chunk_paragraph_id_decided_on_fkey3` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2011(id, decided_on)` |
| `judgment_chunk_paragraph_id_decided_on_fkey4` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2012(id, decided_on)` |
| `judgment_chunk_paragraph_id_decided_on_fkey5` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2013(id, decided_on)` |
| `judgment_chunk_paragraph_id_decided_on_fkey6` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2014(id, decided_on)` |
| `judgment_chunk_paragraph_id_decided_on_fkey7` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2015(id, decided_on)` |
| `judgment_chunk_paragraph_id_decided_on_fkey8` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2016(id, decided_on)` |
| `judgment_chunk_paragraph_id_decided_on_fkey9` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2017(id, decided_on)` |
| `judgment_chunk_pkey` | primary key | `PRIMARY KEY (id)` |
| `judgment_chunk_paragraph_id_seq_key` | unique | `UNIQUE (paragraph_id, seq)` |

| Index | Size | Definition |
|---|---|---|
| `ix_judgment_chunk_hnsw` | 319.8 MB | `hnsw (embedding bit_hamming_ops) WITH (m='16', ef_construction='64')` |
| `ix_judgment_chunk_judgment` | 7.3 MB | `btree (judgment_id)` |
| `judgment_chunk_paragraph_id_seq_key` | 30.2 MB | `btree (paragraph_id, seq)` |
| `judgment_chunk_pkey` | 17.1 MB | `btree (id)` |

| Trigger | Definition |
|---|---|
| `judgment_chunk_within_paragraph` | `CREATE TRIGGER judgment_chunk_within_paragraph BEFORE INSERT OR UPDATE ON public.judgment_chunk FOR EACH ROW EXECUTE FUNCTION judgment_chunk_within_paragraph()` |

<a id="table-judgment-chunk-embedding-gpu"></a>
#### `judgment_chunk_embedding_gpu`

The GPU embedding generation (D-099) for judgment chunks (D-158): Qwen3-Embedding-8B sign bits, one row per judgment_chunk, in the same space as chunk_embedding_gpu. Written only by tools/load_judgment_embeddings_gpu.py (whole load or top-up); audit A33. Its HNSW index (ix_judgment_chunk_embedding_gpu_hnsw) is built by the loader.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `chunk_id` | bigint | not null |  |  |
| `generation_id` | integer | not null |  |  |
| `bits` | bit(4096) | not null |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `judgment_chunk_embedding_gpu_chunk_id_fkey` | foreign key | `FOREIGN KEY (chunk_id) REFERENCES judgment_chunk(id) ON DELETE CASCADE` |
| `judgment_chunk_embedding_gpu_generation_id_fkey` | foreign key | `FOREIGN KEY (generation_id) REFERENCES embedding_generation(id)` |
| `judgment_chunk_embedding_gpu_pkey` | primary key | `PRIMARY KEY (chunk_id)` |

| Index | Size | Definition |
|---|---|---|
| `ix_judgment_chunk_embedding_gpu_generation` | 4.8 MB | `btree (generation_id)` |
| `ix_judgment_chunk_embedding_gpu_hnsw` | 615.0 MB | `hnsw (bits bit_hamming_ops) WITH (m='16', ef_construction='64')` |
| `judgment_chunk_embedding_gpu_pkey` | 16.8 MB | `btree (chunk_id)` |

<a id="table-judgment-display"></a>
#### `judgment_display`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `judgment_id` | uuid | not null |  |  |
| `decided_on` | date | not null |  |  |
| `parties_display` | text |  |  |  |
| `redacted` | boolean | not null |  |  |
| `names_withheld` | text[] | not null | `'{}'::text[]` |  |
| `builder` | text | not null |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `ck_display_withheld` | check | `CHECK ((redacted OR (cardinality(names_withheld) = 0)))` |
| `judgment_display_judgment_id_decided_on_fkey` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment(id, decided_on)` |
| `judgment_display_judgment_id_decided_on_fkey1` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p_pre2010(id, decided_on)` |
| `judgment_display_judgment_id_decided_on_fkey10` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2018(id, decided_on)` |
| `judgment_display_judgment_id_decided_on_fkey11` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2019(id, decided_on)` |
| `judgment_display_judgment_id_decided_on_fkey12` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2020(id, decided_on)` |
| `judgment_display_judgment_id_decided_on_fkey13` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2021(id, decided_on)` |
| `judgment_display_judgment_id_decided_on_fkey14` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2022(id, decided_on)` |
| `judgment_display_judgment_id_decided_on_fkey15` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2023(id, decided_on)` |
| `judgment_display_judgment_id_decided_on_fkey16` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2024(id, decided_on)` |
| `judgment_display_judgment_id_decided_on_fkey17` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2025(id, decided_on)` |
| `judgment_display_judgment_id_decided_on_fkey18` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2026(id, decided_on)` |
| `judgment_display_judgment_id_decided_on_fkey19` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2027(id, decided_on)` |
| `judgment_display_judgment_id_decided_on_fkey2` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2010(id, decided_on)` |
| `judgment_display_judgment_id_decided_on_fkey3` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2011(id, decided_on)` |
| `judgment_display_judgment_id_decided_on_fkey4` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2012(id, decided_on)` |
| `judgment_display_judgment_id_decided_on_fkey5` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2013(id, decided_on)` |
| `judgment_display_judgment_id_decided_on_fkey6` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2014(id, decided_on)` |
| `judgment_display_judgment_id_decided_on_fkey7` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2015(id, decided_on)` |
| `judgment_display_judgment_id_decided_on_fkey8` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2016(id, decided_on)` |
| `judgment_display_judgment_id_decided_on_fkey9` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2017(id, decided_on)` |
| `judgment_display_pkey` | primary key | `PRIMARY KEY (judgment_id, decided_on)` |

| Index | Size | Definition |
|---|---|---|
| `judgment_display_pkey` | 5.8 MB | `btree (judgment_id, decided_on)` |

<a id="table-judgment-document"></a>
#### `judgment_document`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `sha256` | character(64) | not null |  |  |
| `court_code` | text | not null |  |  |
| `extractor` | text | not null |  |  |
| `parser` | text | not null |  |  |
| `lane` | text | not null |  |  |
| `language` | text | not null |  |  |
| `page_count` | integer | not null |  |  |
| `char_count` | integer | not null |  |  |
| `outcome` | text | not null |  |  |
| `hold_reason` | text |  |  |  |
| `duplicate_of_document` | bigint |  |  |  |
| `body_sha256` | character(64) |  |  |  |
| `detail` | jsonb | not null | `'{}'::jsonb` |  |
| `is_active` | boolean | not null | `true` |  |
| `retired_at` | timestamp with time zone |  |  |  |
| `supersedes_id` | bigint |  |  |  |
| `read_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `ck_judgment_document_active` | check | `CHECK ((is_active = (retired_at IS NULL)))` |
| `ck_judgment_document_duplicate` | check | `CHECK (((outcome = 'duplicate'::text) = (duplicate_of_document IS NOT NULL)))` |
| `ck_judgment_document_reason` | check | `CHECK (((outcome = 'parsed'::text) = (hold_reason IS NULL)))` |
| `judgment_document_char_count_check` | check | `CHECK ((char_count >= 0))` |
| `judgment_document_lane_check` | check | `CHECK ((lane = ANY (ARRAY['E1'::text, 'E2'::text, 'E4'::text])))` |
| `judgment_document_language_check` | check | `CHECK ((language = ANY (ARRAY['en'::text, 'ur'::text, 'mixed'::text])))` |
| `judgment_document_outcome_check` | check | `CHECK ((outcome = ANY (ARRAY['parsed'::text, 'held'::text, 'needs_ocr'::text, 'reporter_reprint'::text, 'duplicate'::text, 'not_a_judgment'::text])))` |
| `judgment_document_page_count_check` | check | `CHECK ((page_count > 0))` |
| `judgment_document_court_code_fkey` | foreign key | `FOREIGN KEY (court_code) REFERENCES court(code)` |
| `judgment_document_duplicate_of_document_fkey` | foreign key | `FOREIGN KEY (duplicate_of_document) REFERENCES judgment_document(id)` |
| `judgment_document_supersedes_id_fkey` | foreign key | `FOREIGN KEY (supersedes_id) REFERENCES judgment_document(id)` |
| `judgment_document_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `judgment_document_pkey` | 3.0 MB | `btree (id)` |
| `ux_judgment_document_active` | 7.5 MB | `btree (sha256) WHERE is_active` |

| Trigger | Definition |
|---|---|
| `judgment_document_no_delete` | `CREATE TRIGGER judgment_document_no_delete BEFORE DELETE ON public.judgment_document FOR EACH ROW EXECUTE FUNCTION judgment_evidence_no_delete()` |

<a id="table-judgment-lineage"></a>
#### `judgment_lineage`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `upper_judgment_id` | uuid | not null |  |  |
| `upper_decided_on` | date | not null |  |  |
| `relation` | text | not null |  |  |
| `lower_court_code` | text |  |  |  |
| `lower_court_printed` | text | not null |  |  |
| `lower_case_printed` | text |  |  |  |
| `lower_decided_on` | date |  |  |  |
| `lower_judgment_id` | uuid |  |  |  |
| `outcome` | text |  |  |  |
| `source_paragraph_id` | uuid | not null |  |  |
| `method` | text | not null |  |  |
| `review_status` | text | not null | `'machine_candidate'::text` |  |
| `parser` | text | not null |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `judgment_lineage_method_check` | check | `CHECK ((method = ANY (ARRAY['grammar'::text, 'model'::text, 'human'::text])))` |
| `judgment_lineage_outcome_check` | check | `CHECK ((outcome = ANY (ARRAY['affirmed'::text, 'reversed'::text, 'modified'::text, 'set_aside'::text, 'remanded'::text, 'leave_refused'::text, 'dismissed'::text, 'withdrawn'::text])))` |
| `judgment_lineage_relation_check` | check | `CHECK ((relation = ANY (ARRAY['appeal'::text, 'leave_petition'::text, 'revision'::text, 'review'::text, 'intra_court_appeal'::text, 'remand'::text, 'reasons_for'::text])))` |
| `judgment_lineage_review_status_check` | check | `CHECK ((review_status = ANY (ARRAY['machine_candidate'::text, 'lawyer_verified'::text, 'contested'::text, 'rejected'::text])))` |
| `judgment_lineage_lower_court_code_fkey` | foreign key | `FOREIGN KEY (lower_court_code) REFERENCES court(code)` |
| `judgment_lineage_upper_judgment_id_upper_decided_on_fkey` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment(id, decided_on)` |
| `judgment_lineage_upper_judgment_id_upper_decided_on_fkey1` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment_p_pre2010(id, decided_on)` |
| `judgment_lineage_upper_judgment_id_upper_decided_on_fkey10` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment_p2018(id, decided_on)` |
| `judgment_lineage_upper_judgment_id_upper_decided_on_fkey11` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment_p2019(id, decided_on)` |
| `judgment_lineage_upper_judgment_id_upper_decided_on_fkey12` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment_p2020(id, decided_on)` |
| `judgment_lineage_upper_judgment_id_upper_decided_on_fkey13` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment_p2021(id, decided_on)` |
| `judgment_lineage_upper_judgment_id_upper_decided_on_fkey14` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment_p2022(id, decided_on)` |
| `judgment_lineage_upper_judgment_id_upper_decided_on_fkey15` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment_p2023(id, decided_on)` |
| `judgment_lineage_upper_judgment_id_upper_decided_on_fkey16` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment_p2024(id, decided_on)` |
| `judgment_lineage_upper_judgment_id_upper_decided_on_fkey17` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment_p2025(id, decided_on)` |
| `judgment_lineage_upper_judgment_id_upper_decided_on_fkey18` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment_p2026(id, decided_on)` |
| `judgment_lineage_upper_judgment_id_upper_decided_on_fkey19` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment_p2027(id, decided_on)` |
| `judgment_lineage_upper_judgment_id_upper_decided_on_fkey2` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment_p2010(id, decided_on)` |
| `judgment_lineage_upper_judgment_id_upper_decided_on_fkey3` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment_p2011(id, decided_on)` |
| `judgment_lineage_upper_judgment_id_upper_decided_on_fkey4` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment_p2012(id, decided_on)` |
| `judgment_lineage_upper_judgment_id_upper_decided_on_fkey5` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment_p2013(id, decided_on)` |
| `judgment_lineage_upper_judgment_id_upper_decided_on_fkey6` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment_p2014(id, decided_on)` |
| `judgment_lineage_upper_judgment_id_upper_decided_on_fkey7` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment_p2015(id, decided_on)` |
| `judgment_lineage_upper_judgment_id_upper_decided_on_fkey8` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment_p2016(id, decided_on)` |
| `judgment_lineage_upper_judgment_id_upper_decided_on_fkey9` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment_p2017(id, decided_on)` |
| `judgment_lineage_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `ix_judgment_lineage_upper` | 112 kB | `btree (upper_judgment_id, upper_decided_on)` |
| `judgment_lineage_pkey` | 72 kB | `btree (id)` |

<a id="table-judgment-lineage-link"></a>
#### `judgment_lineage_link`

Appeal chains linked (D-159): each released judgment_lineage row -> the court below, its case key and, where one held decision of that case is of the printed date, that judgment. Derived: rebuilt from the release by nizam.workers.lineage_links; audit A34. Read for a judgment's later history (affirmed, set aside, remanded).

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `lineage_id` | bigint | not null |  |  |
| `upper_judgment_id` | uuid | not null |  |  |
| `upper_decided_on` | date | not null |  |  |
| `lower_court_code` | text |  |  |  |
| `lower_case_key` | text |  |  |  |
| `lower_judgment_id` | uuid |  |  |  |
| `lower_decided_on` | date |  |  |  |
| `resolution` | text | not null |  |  |
| `basis` | text | not null |  |  |
| `builder` | text | not null |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `ck_lineage_link_shape` | check | `CHECK ((((resolution = 'resolved'::text) = (lower_judgment_id IS NOT NULL)) AND ((resolution = ANY (ARRAY['resolved'::text, 'case_held'::text, 'case_not_held'::text])) = (lower_case_key IS NOT NULL))))` |
| `judgment_lineage_link_basis_check` | check | `CHECK ((basis = ANY (ARRAY['printed'::text, 'sole_court_below'::text, 'none'::text])))` |
| `judgment_lineage_link_resolution_check` | check | `CHECK ((resolution = ANY (ARRAY['resolved'::text, 'case_held'::text, 'case_not_held'::text, 'not_read'::text, 'court_not_recorded'::text])))` |
| `judgment_lineage_link_lineage_id_fkey` | foreign key | `FOREIGN KEY (lineage_id) REFERENCES judgment_lineage(id) ON DELETE CASCADE` |
| `judgment_lineage_link_lower_court_code_fkey` | foreign key | `FOREIGN KEY (lower_court_code) REFERENCES court(code)` |
| `judgment_lineage_link_upper_judgment_id_upper_decided_on_fkey` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment(id, decided_on)` |
| `judgment_lineage_link_upper_judgment_id_upper_decided_on_fkey1` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment_p_pre2010(id, decided_on)` |
| `judgment_lineage_link_upper_judgment_id_upper_decided_on_fkey10` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment_p2018(id, decided_on)` |
| `judgment_lineage_link_upper_judgment_id_upper_decided_on_fkey11` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment_p2019(id, decided_on)` |
| `judgment_lineage_link_upper_judgment_id_upper_decided_on_fkey12` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment_p2020(id, decided_on)` |
| `judgment_lineage_link_upper_judgment_id_upper_decided_on_fkey13` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment_p2021(id, decided_on)` |
| `judgment_lineage_link_upper_judgment_id_upper_decided_on_fkey14` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment_p2022(id, decided_on)` |
| `judgment_lineage_link_upper_judgment_id_upper_decided_on_fkey15` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment_p2023(id, decided_on)` |
| `judgment_lineage_link_upper_judgment_id_upper_decided_on_fkey16` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment_p2024(id, decided_on)` |
| `judgment_lineage_link_upper_judgment_id_upper_decided_on_fkey17` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment_p2025(id, decided_on)` |
| `judgment_lineage_link_upper_judgment_id_upper_decided_on_fkey18` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment_p2026(id, decided_on)` |
| `judgment_lineage_link_upper_judgment_id_upper_decided_on_fkey19` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment_p2027(id, decided_on)` |
| `judgment_lineage_link_upper_judgment_id_upper_decided_on_fkey2` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment_p2010(id, decided_on)` |
| `judgment_lineage_link_upper_judgment_id_upper_decided_on_fkey3` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment_p2011(id, decided_on)` |
| `judgment_lineage_link_upper_judgment_id_upper_decided_on_fkey4` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment_p2012(id, decided_on)` |
| `judgment_lineage_link_upper_judgment_id_upper_decided_on_fkey5` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment_p2013(id, decided_on)` |
| `judgment_lineage_link_upper_judgment_id_upper_decided_on_fkey6` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment_p2014(id, decided_on)` |
| `judgment_lineage_link_upper_judgment_id_upper_decided_on_fkey7` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment_p2015(id, decided_on)` |
| `judgment_lineage_link_upper_judgment_id_upper_decided_on_fkey8` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment_p2016(id, decided_on)` |
| `judgment_lineage_link_upper_judgment_id_upper_decided_on_fkey9` | foreign key | `FOREIGN KEY (upper_judgment_id, upper_decided_on) REFERENCES judgment_p2017(id, decided_on)` |
| `judgment_lineage_link_pkey` | primary key | `PRIMARY KEY (lineage_id)` |

| Index | Size | Definition |
|---|---|---|
| `ix_lineage_link_lower` | 16 kB | `btree (lower_judgment_id) WHERE (lower_judgment_id IS NOT NULL)` |
| `ix_lineage_link_lower_case` | 168 kB | `btree (lower_case_key) WHERE (lower_case_key IS NOT NULL)` |
| `ix_lineage_link_upper` | 200 kB | `btree (upper_judgment_id, upper_decided_on)` |
| `judgment_lineage_link_pkey` | 152 kB | `btree (lineage_id)` |

<a id="table-judgment-link-state"></a>
#### `judgment_link_state`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `judgment_id` | uuid | not null |  |  |
| `decided_on` | date | not null |  |  |
| `linker` | text | not null |  |  |
| `linked_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `judgment_link_state_judgment_id_decided_on_fkey` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment(id, decided_on)` |
| `judgment_link_state_judgment_id_decided_on_fkey1` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p_pre2010(id, decided_on)` |
| `judgment_link_state_judgment_id_decided_on_fkey10` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2018(id, decided_on)` |
| `judgment_link_state_judgment_id_decided_on_fkey11` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2019(id, decided_on)` |
| `judgment_link_state_judgment_id_decided_on_fkey12` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2020(id, decided_on)` |
| `judgment_link_state_judgment_id_decided_on_fkey13` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2021(id, decided_on)` |
| `judgment_link_state_judgment_id_decided_on_fkey14` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2022(id, decided_on)` |
| `judgment_link_state_judgment_id_decided_on_fkey15` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2023(id, decided_on)` |
| `judgment_link_state_judgment_id_decided_on_fkey16` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2024(id, decided_on)` |
| `judgment_link_state_judgment_id_decided_on_fkey17` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2025(id, decided_on)` |
| `judgment_link_state_judgment_id_decided_on_fkey18` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2026(id, decided_on)` |
| `judgment_link_state_judgment_id_decided_on_fkey19` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2027(id, decided_on)` |
| `judgment_link_state_judgment_id_decided_on_fkey2` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2010(id, decided_on)` |
| `judgment_link_state_judgment_id_decided_on_fkey3` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2011(id, decided_on)` |
| `judgment_link_state_judgment_id_decided_on_fkey4` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2012(id, decided_on)` |
| `judgment_link_state_judgment_id_decided_on_fkey5` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2013(id, decided_on)` |
| `judgment_link_state_judgment_id_decided_on_fkey6` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2014(id, decided_on)` |
| `judgment_link_state_judgment_id_decided_on_fkey7` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2015(id, decided_on)` |
| `judgment_link_state_judgment_id_decided_on_fkey8` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2016(id, decided_on)` |
| `judgment_link_state_judgment_id_decided_on_fkey9` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2017(id, decided_on)` |
| `judgment_link_state_pkey` | primary key | `PRIMARY KEY (judgment_id, decided_on)` |

| Index | Size | Definition |
|---|---|---|
| `judgment_link_state_pkey` | 3.6 MB | `btree (judgment_id, decided_on)` |

<a id="table-judgment-opinion"></a>
#### `judgment_opinion`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | uuid | not null | `gen_random_uuid()` |  |
| `judgment_id` | uuid | not null |  |  |
| `decided_on` | date | not null |  |  |
| `ordinal` | smallint | not null |  |  |
| `kind` | text | not null |  |  |
| `heading_printed` | text |  |  |  |
| `author_printed` | text |  |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `judgment_opinion_kind_check` | check | `CHECK ((kind = ANY (ARRAY['judgment_of_court'::text, 'order_of_court'::text, 'majority'::text, 'concurring'::text, 'dissenting'::text, 'short_order'::text, 'detailed_reasons'::text, 'separate_note'::text, 'unclassified'::text])))` |
| `judgment_opinion_ordinal_check` | check | `CHECK ((ordinal >= 0))` |
| `judgment_opinion_judgment_id_decided_on_fkey` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment(id, decided_on)` |
| `judgment_opinion_judgment_id_decided_on_fkey1` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p_pre2010(id, decided_on)` |
| `judgment_opinion_judgment_id_decided_on_fkey10` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2018(id, decided_on)` |
| `judgment_opinion_judgment_id_decided_on_fkey11` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2019(id, decided_on)` |
| `judgment_opinion_judgment_id_decided_on_fkey12` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2020(id, decided_on)` |
| `judgment_opinion_judgment_id_decided_on_fkey13` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2021(id, decided_on)` |
| `judgment_opinion_judgment_id_decided_on_fkey14` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2022(id, decided_on)` |
| `judgment_opinion_judgment_id_decided_on_fkey15` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2023(id, decided_on)` |
| `judgment_opinion_judgment_id_decided_on_fkey16` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2024(id, decided_on)` |
| `judgment_opinion_judgment_id_decided_on_fkey17` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2025(id, decided_on)` |
| `judgment_opinion_judgment_id_decided_on_fkey18` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2026(id, decided_on)` |
| `judgment_opinion_judgment_id_decided_on_fkey19` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2027(id, decided_on)` |
| `judgment_opinion_judgment_id_decided_on_fkey2` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2010(id, decided_on)` |
| `judgment_opinion_judgment_id_decided_on_fkey3` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2011(id, decided_on)` |
| `judgment_opinion_judgment_id_decided_on_fkey4` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2012(id, decided_on)` |
| `judgment_opinion_judgment_id_decided_on_fkey5` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2013(id, decided_on)` |
| `judgment_opinion_judgment_id_decided_on_fkey6` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2014(id, decided_on)` |
| `judgment_opinion_judgment_id_decided_on_fkey7` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2015(id, decided_on)` |
| `judgment_opinion_judgment_id_decided_on_fkey8` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2016(id, decided_on)` |
| `judgment_opinion_judgment_id_decided_on_fkey9` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2017(id, decided_on)` |
| `judgment_opinion_pkey` | primary key | `PRIMARY KEY (id)` |
| `judgment_opinion_judgment_id_ordinal_key` | unique | `UNIQUE (judgment_id, ordinal)` |

| Index | Size | Definition |
|---|---|---|
| `judgment_opinion_judgment_id_ordinal_key` | 2.5 MB | `btree (judgment_id, ordinal)` |
| `judgment_opinion_pkey` | 2.0 MB | `btree (id)` |

<a id="table-judgment-paragraph"></a>
#### `judgment_paragraph`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | uuid | not null | `gen_random_uuid()` |  |
| `decided_on` | date | not null |  |  |
| `judgment_id` | uuid | not null |  |  |
| `opinion_id` | uuid |  |  |  |
| `ordinal` | integer | not null |  |  |
| `kind` | text | not null |  |  |
| `printed_no` | text |  |  |  |
| `role` | text |  |  |  |
| `page_first` | integer | not null |  |  |
| `page_last` | integer | not null |  |  |
| `first_block` | integer | not null |  |  |
| `last_block` | integer | not null |  |  |
| `text` | text | not null |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `ck_paragraph_body_opinion` | check | `CHECK (((kind = 'body'::text) = (opinion_id IS NOT NULL)))` |
| `ck_paragraph_pages` | check | `CHECK (((page_first <= page_last) AND (first_block <= last_block)))` |
| `judgment_paragraph_kind_check` | check | `CHECK ((kind = ANY (ARRAY['header'::text, 'body'::text, 'footnote'::text, 'closing'::text, 'furniture'::text])))` |
| `judgment_paragraph_ordinal_check` | check | `CHECK ((ordinal >= 0))` |
| `judgment_paragraph_role_check` | check | `CHECK ((role = ANY (ARRAY['facts'::text, 'arguments'::text, 'reasoning'::text, 'holding'::text, 'order'::text])))` |
| `judgment_paragraph_judgment_id_decided_on_fkey` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment(id, decided_on)` |
| `judgment_paragraph_judgment_id_decided_on_fkey1` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p_pre2010(id, decided_on)` |
| `judgment_paragraph_judgment_id_decided_on_fkey10` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2018(id, decided_on)` |
| `judgment_paragraph_judgment_id_decided_on_fkey11` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2019(id, decided_on)` |
| `judgment_paragraph_judgment_id_decided_on_fkey12` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2020(id, decided_on)` |
| `judgment_paragraph_judgment_id_decided_on_fkey13` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2021(id, decided_on)` |
| `judgment_paragraph_judgment_id_decided_on_fkey14` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2022(id, decided_on)` |
| `judgment_paragraph_judgment_id_decided_on_fkey15` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2023(id, decided_on)` |
| `judgment_paragraph_judgment_id_decided_on_fkey16` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2024(id, decided_on)` |
| `judgment_paragraph_judgment_id_decided_on_fkey17` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2025(id, decided_on)` |
| `judgment_paragraph_judgment_id_decided_on_fkey18` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2026(id, decided_on)` |
| `judgment_paragraph_judgment_id_decided_on_fkey19` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2027(id, decided_on)` |
| `judgment_paragraph_judgment_id_decided_on_fkey2` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2010(id, decided_on)` |
| `judgment_paragraph_judgment_id_decided_on_fkey3` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2011(id, decided_on)` |
| `judgment_paragraph_judgment_id_decided_on_fkey4` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2012(id, decided_on)` |
| `judgment_paragraph_judgment_id_decided_on_fkey5` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2013(id, decided_on)` |
| `judgment_paragraph_judgment_id_decided_on_fkey6` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2014(id, decided_on)` |
| `judgment_paragraph_judgment_id_decided_on_fkey7` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2015(id, decided_on)` |
| `judgment_paragraph_judgment_id_decided_on_fkey8` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2016(id, decided_on)` |
| `judgment_paragraph_judgment_id_decided_on_fkey9` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2017(id, decided_on)` |
| `judgment_paragraph_opinion_id_fkey` | foreign key | `FOREIGN KEY (opinion_id) REFERENCES judgment_opinion(id)` |
| `judgment_paragraph_pkey` | primary key | `PRIMARY KEY (id, decided_on)` |

| Index | Size | Definition |
|---|---|---|
| `ix_judgment_paragraph_bm25` | 0 B | `bm25 (id, text) WITH (key_field=id)` |
| `ix_judgment_paragraph_judgment` | 0 B | `btree (judgment_id, ordinal)` |
| `ix_judgment_paragraph_opinion` | 0 B | `btree (opinion_id)` |
| `judgment_paragraph_pkey` | 0 B | `btree (id, decided_on)` |

<a id="table-judgment-recorded-outcome"></a>
#### `judgment_recorded_outcome`

A judgment's later history as the court below records it in its own listing (D-159): the court above, its outcome as printed and its date. Read beside judgment_lineage_link, labelled by source; audit A34.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `judgment_id` | uuid | not null |  |  |
| `decided_on` | date | not null |  |  |
| `source_id` | text | not null |  |  |
| `listing_ref` | text | not null |  |  |
| `upper_court_code` | text | not null |  |  |
| `outcome` | text | not null |  |  |
| `outcome_printed` | text | not null |  |  |
| `upper_decided_on` | date |  |  |  |
| `upper_file_url` | text |  |  |  |
| `builder` | text | not null |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `judgment_recorded_outcome_outcome_check` | check | `CHECK ((outcome = ANY (ARRAY['affirmed'::text, 'set_aside'::text, 'remanded'::text])))` |
| `judgment_recorded_outcome_judgment_id_decided_on_fkey` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment(id, decided_on)` |
| `judgment_recorded_outcome_judgment_id_decided_on_fkey1` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p_pre2010(id, decided_on)` |
| `judgment_recorded_outcome_judgment_id_decided_on_fkey10` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2018(id, decided_on)` |
| `judgment_recorded_outcome_judgment_id_decided_on_fkey11` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2019(id, decided_on)` |
| `judgment_recorded_outcome_judgment_id_decided_on_fkey12` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2020(id, decided_on)` |
| `judgment_recorded_outcome_judgment_id_decided_on_fkey13` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2021(id, decided_on)` |
| `judgment_recorded_outcome_judgment_id_decided_on_fkey14` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2022(id, decided_on)` |
| `judgment_recorded_outcome_judgment_id_decided_on_fkey15` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2023(id, decided_on)` |
| `judgment_recorded_outcome_judgment_id_decided_on_fkey16` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2024(id, decided_on)` |
| `judgment_recorded_outcome_judgment_id_decided_on_fkey17` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2025(id, decided_on)` |
| `judgment_recorded_outcome_judgment_id_decided_on_fkey18` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2026(id, decided_on)` |
| `judgment_recorded_outcome_judgment_id_decided_on_fkey19` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2027(id, decided_on)` |
| `judgment_recorded_outcome_judgment_id_decided_on_fkey2` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2010(id, decided_on)` |
| `judgment_recorded_outcome_judgment_id_decided_on_fkey3` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2011(id, decided_on)` |
| `judgment_recorded_outcome_judgment_id_decided_on_fkey4` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2012(id, decided_on)` |
| `judgment_recorded_outcome_judgment_id_decided_on_fkey5` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2013(id, decided_on)` |
| `judgment_recorded_outcome_judgment_id_decided_on_fkey6` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2014(id, decided_on)` |
| `judgment_recorded_outcome_judgment_id_decided_on_fkey7` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2015(id, decided_on)` |
| `judgment_recorded_outcome_judgment_id_decided_on_fkey8` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2016(id, decided_on)` |
| `judgment_recorded_outcome_judgment_id_decided_on_fkey9` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2017(id, decided_on)` |
| `judgment_recorded_outcome_upper_court_code_fkey` | foreign key | `FOREIGN KEY (upper_court_code) REFERENCES court(code)` |
| `judgment_recorded_outcome_pkey` | primary key | `PRIMARY KEY (id)` |
| `judgment_recorded_outcome_judgment_id_source_id_listing_ref_key` | unique | `UNIQUE (judgment_id, source_id, listing_ref)` |

| Index | Size | Definition |
|---|---|---|
| `judgment_recorded_outcome_judgment_id_source_id_listing_ref_key` | 16 kB | `btree (judgment_id, source_id, listing_ref)` |
| `judgment_recorded_outcome_pkey` | 16 kB | `btree (id)` |

<a id="table-judgment-relation"></a>
#### `judgment_relation`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `judgment_id` | uuid | not null |  |  |
| `decided_on` | date | not null |  |  |
| `relation` | text | not null |  |  |
| `case_key` | text | not null |  |  |
| `other_judgment_id` | uuid |  |  |  |
| `other_decided_on` | date |  |  |  |
| `short_order_on` | date |  |  |  |
| `date_basis` | text |  |  |  |
| `printed` | text | not null |  |  |
| `score` | real |  |  |  |
| `builder` | text | not null |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `ck_relation_copy` | check | `CHECK (((relation <> 'copy_of'::text) OR ((other_judgment_id IS NOT NULL) AND (score IS NOT NULL) AND (short_order_on IS NULL) AND (date_basis IS NULL))))` |
| `ck_relation_other` | check | `CHECK ((((other_judgment_id IS NULL) = (other_decided_on IS NULL)) AND (other_judgment_id IS DISTINCT FROM judgment_id)))` |
| `ck_relation_reasons` | check | `CHECK (((relation <> 'reasons_for'::text) OR ((date_basis IS NOT NULL) AND (score IS NULL) AND ((short_order_on IS NULL) = (date_basis = 'not_printed'::text)) AND ((other_judgment_id IS NULL) OR (other_decided_on = short_order_on)))))` |
| `judgment_relation_date_basis_check` | check | `CHECK ((date_basis = ANY (ARRAY['printed'::text, 'even_date'::text, 'paragraph'::text, 'not_printed'::text])))` |
| `judgment_relation_relation_check` | check | `CHECK ((relation = ANY (ARRAY['reasons_for'::text, 'copy_of'::text])))` |
| `judgment_relation_score_check` | check | `CHECK (((score >= (0)::double precision) AND (score <= (1)::double precision)))` |
| `judgment_relation_case_key_fkey` | foreign key | `FOREIGN KEY (case_key) REFERENCES judicial_case(case_key)` |
| `judgment_relation_judgment_id_decided_on_fkey` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment(id, decided_on)` |
| `judgment_relation_judgment_id_decided_on_fkey1` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p_pre2010(id, decided_on)` |
| `judgment_relation_judgment_id_decided_on_fkey10` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2018(id, decided_on)` |
| `judgment_relation_judgment_id_decided_on_fkey11` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2019(id, decided_on)` |
| `judgment_relation_judgment_id_decided_on_fkey12` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2020(id, decided_on)` |
| `judgment_relation_judgment_id_decided_on_fkey13` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2021(id, decided_on)` |
| `judgment_relation_judgment_id_decided_on_fkey14` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2022(id, decided_on)` |
| `judgment_relation_judgment_id_decided_on_fkey15` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2023(id, decided_on)` |
| `judgment_relation_judgment_id_decided_on_fkey16` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2024(id, decided_on)` |
| `judgment_relation_judgment_id_decided_on_fkey17` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2025(id, decided_on)` |
| `judgment_relation_judgment_id_decided_on_fkey18` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2026(id, decided_on)` |
| `judgment_relation_judgment_id_decided_on_fkey19` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2027(id, decided_on)` |
| `judgment_relation_judgment_id_decided_on_fkey2` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2010(id, decided_on)` |
| `judgment_relation_judgment_id_decided_on_fkey3` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2011(id, decided_on)` |
| `judgment_relation_judgment_id_decided_on_fkey4` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2012(id, decided_on)` |
| `judgment_relation_judgment_id_decided_on_fkey5` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2013(id, decided_on)` |
| `judgment_relation_judgment_id_decided_on_fkey6` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2014(id, decided_on)` |
| `judgment_relation_judgment_id_decided_on_fkey7` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2015(id, decided_on)` |
| `judgment_relation_judgment_id_decided_on_fkey8` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2016(id, decided_on)` |
| `judgment_relation_judgment_id_decided_on_fkey9` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2017(id, decided_on)` |
| `judgment_relation_other_judgment_id_other_decided_on_fkey` | foreign key | `FOREIGN KEY (other_judgment_id, other_decided_on) REFERENCES judgment(id, decided_on)` |
| `judgment_relation_other_judgment_id_other_decided_on_fkey1` | foreign key | `FOREIGN KEY (other_judgment_id, other_decided_on) REFERENCES judgment_p_pre2010(id, decided_on)` |
| `judgment_relation_other_judgment_id_other_decided_on_fkey10` | foreign key | `FOREIGN KEY (other_judgment_id, other_decided_on) REFERENCES judgment_p2018(id, decided_on)` |
| `judgment_relation_other_judgment_id_other_decided_on_fkey11` | foreign key | `FOREIGN KEY (other_judgment_id, other_decided_on) REFERENCES judgment_p2019(id, decided_on)` |
| `judgment_relation_other_judgment_id_other_decided_on_fkey12` | foreign key | `FOREIGN KEY (other_judgment_id, other_decided_on) REFERENCES judgment_p2020(id, decided_on)` |
| `judgment_relation_other_judgment_id_other_decided_on_fkey13` | foreign key | `FOREIGN KEY (other_judgment_id, other_decided_on) REFERENCES judgment_p2021(id, decided_on)` |
| `judgment_relation_other_judgment_id_other_decided_on_fkey14` | foreign key | `FOREIGN KEY (other_judgment_id, other_decided_on) REFERENCES judgment_p2022(id, decided_on)` |
| `judgment_relation_other_judgment_id_other_decided_on_fkey15` | foreign key | `FOREIGN KEY (other_judgment_id, other_decided_on) REFERENCES judgment_p2023(id, decided_on)` |
| `judgment_relation_other_judgment_id_other_decided_on_fkey16` | foreign key | `FOREIGN KEY (other_judgment_id, other_decided_on) REFERENCES judgment_p2024(id, decided_on)` |
| `judgment_relation_other_judgment_id_other_decided_on_fkey17` | foreign key | `FOREIGN KEY (other_judgment_id, other_decided_on) REFERENCES judgment_p2025(id, decided_on)` |
| `judgment_relation_other_judgment_id_other_decided_on_fkey18` | foreign key | `FOREIGN KEY (other_judgment_id, other_decided_on) REFERENCES judgment_p2026(id, decided_on)` |
| `judgment_relation_other_judgment_id_other_decided_on_fkey19` | foreign key | `FOREIGN KEY (other_judgment_id, other_decided_on) REFERENCES judgment_p2027(id, decided_on)` |
| `judgment_relation_other_judgment_id_other_decided_on_fkey2` | foreign key | `FOREIGN KEY (other_judgment_id, other_decided_on) REFERENCES judgment_p2010(id, decided_on)` |
| `judgment_relation_other_judgment_id_other_decided_on_fkey3` | foreign key | `FOREIGN KEY (other_judgment_id, other_decided_on) REFERENCES judgment_p2011(id, decided_on)` |
| `judgment_relation_other_judgment_id_other_decided_on_fkey4` | foreign key | `FOREIGN KEY (other_judgment_id, other_decided_on) REFERENCES judgment_p2012(id, decided_on)` |
| `judgment_relation_other_judgment_id_other_decided_on_fkey5` | foreign key | `FOREIGN KEY (other_judgment_id, other_decided_on) REFERENCES judgment_p2013(id, decided_on)` |
| `judgment_relation_other_judgment_id_other_decided_on_fkey6` | foreign key | `FOREIGN KEY (other_judgment_id, other_decided_on) REFERENCES judgment_p2014(id, decided_on)` |
| `judgment_relation_other_judgment_id_other_decided_on_fkey7` | foreign key | `FOREIGN KEY (other_judgment_id, other_decided_on) REFERENCES judgment_p2015(id, decided_on)` |
| `judgment_relation_other_judgment_id_other_decided_on_fkey8` | foreign key | `FOREIGN KEY (other_judgment_id, other_decided_on) REFERENCES judgment_p2016(id, decided_on)` |
| `judgment_relation_other_judgment_id_other_decided_on_fkey9` | foreign key | `FOREIGN KEY (other_judgment_id, other_decided_on) REFERENCES judgment_p2017(id, decided_on)` |
| `judgment_relation_pkey` | primary key | `PRIMARY KEY (judgment_id, decided_on, relation)` |

| Index | Size | Definition |
|---|---|---|
| `ix_judgment_relation_other` | 16 kB | `btree (other_judgment_id) WHERE (other_judgment_id IS NOT NULL)` |
| `judgment_relation_pkey` | 296 kB | `btree (judgment_id, decided_on, relation)` |

<a id="table-judgment-revision-archive-manifest"></a>
#### `judgment_revision_archive_manifest`

Query-visible chain of custody for retired judgment reads removed only after a restore-tested archive (D-183).

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `batch_id` | uuid | not null |  |  |
| `archived_judgment_id` | uuid | not null |  |  |
| `archived_decided_on` | date |  |  |  |
| `document_id` | bigint | not null |  |  |
| `retained_judgment_id` | uuid | not null |  |  |
| `reason` | text | not null |  |  |
| `archived_record` | jsonb | not null |  |  |
| `derived_counts` | jsonb | not null |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `judgment_revision_archive_manifest_batch_id_fkey` | foreign key | `FOREIGN KEY (batch_id) REFERENCES revision_archive_batch(id) ON DELETE RESTRICT` |
| `judgment_revision_archive_manifest_document_id_fkey` | foreign key | `FOREIGN KEY (document_id) REFERENCES judgment_document(id) ON DELETE RESTRICT` |
| `judgment_revision_archive_manifest_pkey` | primary key | `PRIMARY KEY (batch_id, archived_judgment_id)` |

| Index | Size | Definition |
|---|---|---|
| `judgment_revision_archive_document` | 1.2 MB | `btree (document_id)` |
| `judgment_revision_archive_manifest_pkey` | 2.2 MB | `btree (batch_id, archived_judgment_id)` |

<a id="table-judgment-sensitivity"></a>
#### `judgment_sensitivity`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `judgment_id` | uuid | not null |  |  |
| `decided_on` | date | not null |  |  |
| `category` | text | not null |  |  |
| `rule_id` | bigint | not null |  |  |
| `evidence` | text | not null |  |  |
| `builder` | text | not null |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `judgment_sensitivity_category_fkey` | foreign key | `FOREIGN KEY (category) REFERENCES sensitive_category(code)` |
| `judgment_sensitivity_judgment_id_decided_on_fkey` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment(id, decided_on)` |
| `judgment_sensitivity_judgment_id_decided_on_fkey1` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p_pre2010(id, decided_on)` |
| `judgment_sensitivity_judgment_id_decided_on_fkey10` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2018(id, decided_on)` |
| `judgment_sensitivity_judgment_id_decided_on_fkey11` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2019(id, decided_on)` |
| `judgment_sensitivity_judgment_id_decided_on_fkey12` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2020(id, decided_on)` |
| `judgment_sensitivity_judgment_id_decided_on_fkey13` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2021(id, decided_on)` |
| `judgment_sensitivity_judgment_id_decided_on_fkey14` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2022(id, decided_on)` |
| `judgment_sensitivity_judgment_id_decided_on_fkey15` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2023(id, decided_on)` |
| `judgment_sensitivity_judgment_id_decided_on_fkey16` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2024(id, decided_on)` |
| `judgment_sensitivity_judgment_id_decided_on_fkey17` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2025(id, decided_on)` |
| `judgment_sensitivity_judgment_id_decided_on_fkey18` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2026(id, decided_on)` |
| `judgment_sensitivity_judgment_id_decided_on_fkey19` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2027(id, decided_on)` |
| `judgment_sensitivity_judgment_id_decided_on_fkey2` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2010(id, decided_on)` |
| `judgment_sensitivity_judgment_id_decided_on_fkey3` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2011(id, decided_on)` |
| `judgment_sensitivity_judgment_id_decided_on_fkey4` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2012(id, decided_on)` |
| `judgment_sensitivity_judgment_id_decided_on_fkey5` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2013(id, decided_on)` |
| `judgment_sensitivity_judgment_id_decided_on_fkey6` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2014(id, decided_on)` |
| `judgment_sensitivity_judgment_id_decided_on_fkey7` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2015(id, decided_on)` |
| `judgment_sensitivity_judgment_id_decided_on_fkey8` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2016(id, decided_on)` |
| `judgment_sensitivity_judgment_id_decided_on_fkey9` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2017(id, decided_on)` |
| `judgment_sensitivity_rule_id_fkey` | foreign key | `FOREIGN KEY (rule_id) REFERENCES sensitive_category_rule(id)` |
| `judgment_sensitivity_pkey` | primary key | `PRIMARY KEY (judgment_id, decided_on, category)` |

| Index | Size | Definition |
|---|---|---|
| `judgment_sensitivity_pkey` | 280 kB | `btree (judgment_id, decided_on, category)` |

<a id="table-judgment-source"></a>
#### `judgment_source`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `source_id` | text | not null |  |  |
| `court_code` | text | not null |  |  |
| `archive` | text | not null |  |  |
| `member` | text | not null |  |  |
| `source_url` | text |  |  |  |
| `url_status` | text |  |  |  |
| `sha256` | character(64) | not null |  |  |
| `byte_length` | bigint | not null |  |  |
| `object_key` | text | not null |  |  |
| `observed_at` | timestamp with time zone | not null |  |  |
| `ingested_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `judgment_source_byte_length_check` | check | `CHECK ((byte_length > 0))` |
| `judgment_source_sha256_check` | check | `CHECK ((sha256 ~ '^[0-9a-f]{64}$'::text))` |
| `judgment_source_court_code_fkey` | foreign key | `FOREIGN KEY (court_code) REFERENCES court(code)` |
| `judgment_source_pkey` | primary key | `PRIMARY KEY (id)` |
| `judgment_source_archive_member_sha256_key` | unique | `UNIQUE (archive, member, sha256)` |

| Index | Size | Definition |
|---|---|---|
| `ix_judgment_source_sha` | 10.2 MB | `btree (sha256)` |
| `judgment_source_archive_member_sha256_key` | 24.1 MB | `btree (archive, member, sha256)` |
| `judgment_source_pkey` | 2.2 MB | `btree (id)` |

| Trigger | Definition |
|---|---|
| `judgment_source_no_delete` | `CREATE TRIGGER judgment_source_no_delete BEFORE DELETE ON public.judgment_source FOR EACH ROW EXECUTE FUNCTION judgment_evidence_no_delete()` |

<a id="table-judgment-statute-reference"></a>
#### `judgment_statute_reference`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `paragraph_id` | uuid | not null |  |  |
| `decided_on` | date | not null |  |  |
| `judgment_id` | uuid | not null |  |  |
| `char_start` | integer | not null |  |  |
| `char_end` | integer | not null |  |  |
| `raw` | text | not null |  |  |
| `label` | text | not null |  |  |
| `subs` | text[] | not null | `'{}'::text[]` |  |
| `law_printed` | text |  |  |  |
| `alias` | text |  |  |  |
| `dst_instrument_id` | uuid |  |  |  |
| `dst_provision_id` | uuid |  |  |  |
| `dst_version_id` | uuid |  |  |  |
| `version_basis` | text |  |  |  |
| `resolution` | text | not null |  |  |
| `alternates` | uuid[] | not null | `'{}'::uuid[]` |  |
| `role` | text | not null |  |  |
| `linker` | text | not null |  |  |
| `law_basis` | text | not null | `'named'::text` |  |
| `inherited_from` | text |  |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `ck_jsr_inherited` | check | `CHECK (((law_basis = 'inherited'::text) = (inherited_from IS NOT NULL)))` |
| `ck_jsr_resolved` | check | `CHECK (((resolution = 'resolved'::text) = (dst_provision_id IS NOT NULL)))` |
| `ck_jsr_span` | check | `CHECK (((0 <= char_start) AND (char_start < char_end)))` |
| `judgment_statute_reference_law_basis_check` | check | `CHECK ((law_basis = ANY (ARRAY['named'::text, 'inherited'::text])))` |
| `judgment_statute_reference_resolution_check` | check | `CHECK ((resolution = ANY (ARRAY['resolved'::text, 'ambiguous'::text, 'law_not_held'::text, 'unit_not_found'::text, 'no_law_named'::text])))` |
| `judgment_statute_reference_role_check` | check | `CHECK ((role = ANY (ARRAY['charge'::text, 'quoted'::text, 'challenged'::text, 'interpreted'::text, 'cited'::text])))` |
| `judgment_statute_reference_version_basis_check` | check | `CHECK ((version_basis = ANY (ARRAY['dated'::text, 'not_dated'::text])))` |
| `judgment_statute_reference_judgment_id_decided_on_fkey` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment(id, decided_on)` |
| `judgment_statute_reference_judgment_id_decided_on_fkey1` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p_pre2010(id, decided_on)` |
| `judgment_statute_reference_judgment_id_decided_on_fkey10` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2018(id, decided_on)` |
| `judgment_statute_reference_judgment_id_decided_on_fkey11` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2019(id, decided_on)` |
| `judgment_statute_reference_judgment_id_decided_on_fkey12` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2020(id, decided_on)` |
| `judgment_statute_reference_judgment_id_decided_on_fkey13` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2021(id, decided_on)` |
| `judgment_statute_reference_judgment_id_decided_on_fkey14` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2022(id, decided_on)` |
| `judgment_statute_reference_judgment_id_decided_on_fkey15` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2023(id, decided_on)` |
| `judgment_statute_reference_judgment_id_decided_on_fkey16` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2024(id, decided_on)` |
| `judgment_statute_reference_judgment_id_decided_on_fkey17` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2025(id, decided_on)` |
| `judgment_statute_reference_judgment_id_decided_on_fkey18` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2026(id, decided_on)` |
| `judgment_statute_reference_judgment_id_decided_on_fkey19` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2027(id, decided_on)` |
| `judgment_statute_reference_judgment_id_decided_on_fkey2` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2010(id, decided_on)` |
| `judgment_statute_reference_judgment_id_decided_on_fkey3` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2011(id, decided_on)` |
| `judgment_statute_reference_judgment_id_decided_on_fkey4` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2012(id, decided_on)` |
| `judgment_statute_reference_judgment_id_decided_on_fkey5` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2013(id, decided_on)` |
| `judgment_statute_reference_judgment_id_decided_on_fkey6` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2014(id, decided_on)` |
| `judgment_statute_reference_judgment_id_decided_on_fkey7` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2015(id, decided_on)` |
| `judgment_statute_reference_judgment_id_decided_on_fkey8` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2016(id, decided_on)` |
| `judgment_statute_reference_judgment_id_decided_on_fkey9` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2017(id, decided_on)` |
| `judgment_statute_reference_paragraph_id_decided_on_fkey` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph(id, decided_on)` |
| `judgment_statute_reference_paragraph_id_decided_on_fkey1` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p_pre2010(id, decided_on)` |
| `judgment_statute_reference_paragraph_id_decided_on_fkey10` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2018(id, decided_on)` |
| `judgment_statute_reference_paragraph_id_decided_on_fkey11` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2019(id, decided_on)` |
| `judgment_statute_reference_paragraph_id_decided_on_fkey12` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2020(id, decided_on)` |
| `judgment_statute_reference_paragraph_id_decided_on_fkey13` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2021(id, decided_on)` |
| `judgment_statute_reference_paragraph_id_decided_on_fkey14` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2022(id, decided_on)` |
| `judgment_statute_reference_paragraph_id_decided_on_fkey15` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2023(id, decided_on)` |
| `judgment_statute_reference_paragraph_id_decided_on_fkey16` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2024(id, decided_on)` |
| `judgment_statute_reference_paragraph_id_decided_on_fkey17` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2025(id, decided_on)` |
| `judgment_statute_reference_paragraph_id_decided_on_fkey18` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2026(id, decided_on)` |
| `judgment_statute_reference_paragraph_id_decided_on_fkey19` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2027(id, decided_on)` |
| `judgment_statute_reference_paragraph_id_decided_on_fkey2` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2010(id, decided_on)` |
| `judgment_statute_reference_paragraph_id_decided_on_fkey3` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2011(id, decided_on)` |
| `judgment_statute_reference_paragraph_id_decided_on_fkey4` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2012(id, decided_on)` |
| `judgment_statute_reference_paragraph_id_decided_on_fkey5` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2013(id, decided_on)` |
| `judgment_statute_reference_paragraph_id_decided_on_fkey6` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2014(id, decided_on)` |
| `judgment_statute_reference_paragraph_id_decided_on_fkey7` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2015(id, decided_on)` |
| `judgment_statute_reference_paragraph_id_decided_on_fkey8` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2016(id, decided_on)` |
| `judgment_statute_reference_paragraph_id_decided_on_fkey9` | foreign key | `FOREIGN KEY (paragraph_id, decided_on) REFERENCES judgment_paragraph_p2017(id, decided_on)` |
| `judgment_statute_reference_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `ix_jsr_alternates` | 3.1 MB | `gin (alternates)` |
| `ix_jsr_instrument` | 7.1 MB | `btree (dst_instrument_id) WHERE (dst_instrument_id IS NOT NULL)` |
| `ix_jsr_judgment` | 8.5 MB | `btree (judgment_id)` |
| `ix_jsr_paragraph` | 16.0 MB | `btree (paragraph_id, decided_on)` |
| `ix_jsr_provision` | 7.1 MB | `btree (dst_provision_id) WHERE (dst_provision_id IS NOT NULL)` |
| `judgment_statute_reference_pkey` | 13.9 MB | `btree (id)` |

<a id="table-judgment-subject"></a>
#### `judgment_subject`

A judgment's subject areas read from the laws it cites (D-163): share of the role-weighted resolved statute citations; kept when >= 1/3. Derived by nizam.workers.facets; audit A37.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `judgment_id` | uuid | not null |  |  |
| `decided_on` | date | not null |  |  |
| `value` | text | not null |  |  |
| `share` | real | not null |  |  |
| `taxonomy_ver` | integer | not null |  |  |
| `builder` | text | not null |  |  |
| `facet` | text | not null | `'subject_matter'::text` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `judgment_subject_facet_check` | check | `CHECK ((facet = 'subject_matter'::text))` |
| `judgment_subject_share_check` | check | `CHECK (((share > (0)::double precision) AND (share <= (1)::double precision)))` |
| `judgment_subject_facet_taxonomy_ver_fkey` | foreign key | `FOREIGN KEY (facet, taxonomy_ver) REFERENCES taxonomy_version(facet, version)` |
| `judgment_subject_judgment_id_decided_on_fkey` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment(id, decided_on)` |
| `judgment_subject_judgment_id_decided_on_fkey1` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p_pre2010(id, decided_on)` |
| `judgment_subject_judgment_id_decided_on_fkey10` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2018(id, decided_on)` |
| `judgment_subject_judgment_id_decided_on_fkey11` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2019(id, decided_on)` |
| `judgment_subject_judgment_id_decided_on_fkey12` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2020(id, decided_on)` |
| `judgment_subject_judgment_id_decided_on_fkey13` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2021(id, decided_on)` |
| `judgment_subject_judgment_id_decided_on_fkey14` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2022(id, decided_on)` |
| `judgment_subject_judgment_id_decided_on_fkey15` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2023(id, decided_on)` |
| `judgment_subject_judgment_id_decided_on_fkey16` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2024(id, decided_on)` |
| `judgment_subject_judgment_id_decided_on_fkey17` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2025(id, decided_on)` |
| `judgment_subject_judgment_id_decided_on_fkey18` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2026(id, decided_on)` |
| `judgment_subject_judgment_id_decided_on_fkey19` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2027(id, decided_on)` |
| `judgment_subject_judgment_id_decided_on_fkey2` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2010(id, decided_on)` |
| `judgment_subject_judgment_id_decided_on_fkey3` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2011(id, decided_on)` |
| `judgment_subject_judgment_id_decided_on_fkey4` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2012(id, decided_on)` |
| `judgment_subject_judgment_id_decided_on_fkey5` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2013(id, decided_on)` |
| `judgment_subject_judgment_id_decided_on_fkey6` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2014(id, decided_on)` |
| `judgment_subject_judgment_id_decided_on_fkey7` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2015(id, decided_on)` |
| `judgment_subject_judgment_id_decided_on_fkey8` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2016(id, decided_on)` |
| `judgment_subject_judgment_id_decided_on_fkey9` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2017(id, decided_on)` |
| `judgment_subject_pkey` | primary key | `PRIMARY KEY (judgment_id, value)` |

| Index | Size | Definition |
|---|---|---|
| `ix_judgment_subject_value` | 1.4 MB | `btree (value)` |
| `judgment_subject_pkey` | 5.1 MB | `btree (judgment_id, value)` |

<a id="table-judgment-summary"></a>
#### `judgment_summary`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | uuid | not null | `gen_random_uuid()` |  |
| `judgment_id` | uuid | not null |  |  |
| `decided_on` | date | not null |  |  |
| `pipeline_key` | text | not null |  |  |
| `packet_digest` | character(64) | not null |  |  |
| `run_id` | uuid | not null |  |  |
| `job_id` | uuid |  |  |  |
| `outcome` | text | not null |  |  |
| `blocks` | jsonb |  |  |  |
| `citations` | jsonb |  |  |  |
| `dropped` | jsonb | not null | `'[]'::jsonb` |  |
| `reasons` | jsonb | not null | `'[]'::jsonb` |  |
| `failure_code` | text |  |  |  |
| `created_at` | timestamp with time zone | not null | `now()` |  |
| `source_digest` | character(64) | not null |  |  |
| `section_runs` | uuid[] | not null | `'{}'::uuid[]` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `judgment_summary_check` | check | `CHECK (((outcome = 'verified'::text) = ((blocks IS NOT NULL) AND (citations IS NOT NULL))))` |
| `judgment_summary_check1` | check | `CHECK (((outcome = 'failure'::text) = (failure_code IS NOT NULL)))` |
| `judgment_summary_outcome_check` | check | `CHECK ((outcome = ANY (ARRAY['verified'::text, 'incomplete'::text, 'failure'::text])))` |
| `judgment_summary_packet_digest_check` | check | `CHECK ((packet_digest ~ '^[0-9a-f]{64}$'::text))` |
| `judgment_summary_section_runs_lead` | check | `CHECK (((cardinality(section_runs) = 0) OR (section_runs[1] = run_id)))` |
| `judgment_summary_source_digest_check` | check | `CHECK ((source_digest ~ '^[0-9a-f]{64}$'::text))` |
| `judgment_summary_job_id_fkey` | foreign key | `FOREIGN KEY (job_id) REFERENCES job(id)` |
| `judgment_summary_run_id_fkey` | foreign key | `FOREIGN KEY (run_id) REFERENCES generation_run(id)` |
| `judgment_summary_pkey` | primary key | `PRIMARY KEY (id)` |
| `judgment_summary_run_id_key` | unique | `UNIQUE (run_id)` |

| Index | Size | Definition |
|---|---|---|
| `ix_judgment_summary_lookup` | 40 kB | `btree (judgment_id, pipeline_key, source_digest, created_at DESC)` |
| `judgment_summary_pkey` | 16 kB | `btree (id)` |
| `judgment_summary_run_id_key` | 16 kB | `btree (run_id)` |

| Trigger | Definition |
|---|---|
| `judgment_summary_append_only` | `CREATE TRIGGER judgment_summary_append_only BEFORE DELETE OR UPDATE ON public.judgment_summary FOR EACH ROW EXECUTE FUNCTION judgment_summary_append_only()` |

<a id="table-judicial-case"></a>
#### `judicial_case`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `case_key` | text | not null |  |  |
| `court_code` | text | not null |  |  |
| `case_type_code` | text | not null |  |  |
| `case_number` | text | not null |  |  |
| `case_year` | smallint | not null |  |  |
| `builder` | text | not null |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `ck_case_key` | check | `CHECK ((case_key = ((((((court_code \|\| '/'::text) \|\| split_part(case_type_code, ':'::text, 2)) \|\| '/'::text) \|\| case_number) \|\| '/'::text) \|\| case_year)))` |
| `ck_case_type_court` | check | `CHECK ((split_part(case_type_code, ':'::text, 1) = court_code))` |
| `judicial_case_case_number_check` | check | `CHECK ((case_number ~ '^([A-Z]-)?[1-9][0-9]{0,5}(-[A-Z]{1,3})?$'::text))` |
| `judicial_case_case_year_check` | check | `CHECK (((case_year >= 1947) AND (case_year <= 2100)))` |
| `judicial_case_case_type_code_fkey` | foreign key | `FOREIGN KEY (case_type_code) REFERENCES case_type(code)` |
| `judicial_case_court_code_fkey` | foreign key | `FOREIGN KEY (court_code) REFERENCES court(code)` |
| `judicial_case_pkey` | primary key | `PRIMARY KEY (case_key)` |
| `judicial_case_court_code_case_type_code_case_number_case_ye_key` | unique | `UNIQUE (court_code, case_type_code, case_number, case_year)` |

| Index | Size | Definition |
|---|---|---|
| `judicial_case_court_code_case_type_code_case_number_case_ye_key` | 6.5 MB | `btree (court_code, case_type_code, case_number, case_year)` |
| `judicial_case_pkey` | 6.7 MB | `btree (case_key)` |

<a id="table-judicial-invalidation-candidate"></a>
#### `judicial_invalidation_candidate`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `judgment_id` | uuid | not null |  |  |
| `decided_on` | date | not null |  |  |
| `paragraph_id` | uuid | not null |  |  |
| `sentence_start` | integer | not null |  |  |
| `sentence_end` | integer | not null |  |  |
| `provision_id` | uuid | not null |  |  |
| `instrument_id` | uuid | not null |  |  |
| `reading` | text | not null |  |  |
| `review_key` | character(64) | not null |  |  |
| `review_status` | text | not null | `'machine_candidate'::text` |  |
| `builder` | text | not null |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `judicial_invalidation_candidate_reading_check` | check | `CHECK ((reading = ANY (ARRAY['declared_repugnant'::text, 'struck_down'::text])))` |
| `judicial_invalidation_candidate_review_status_check` | check | `CHECK ((review_status = ANY (ARRAY['machine_candidate'::text, 'lawyer_verified'::text, 'contested'::text, 'rejected'::text])))` |
| `judicial_invalidation_candidate_judgment_id_decided_on_fkey` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment(id, decided_on)` |
| `judicial_invalidation_candidate_judgment_id_decided_on_fkey1` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p_pre2010(id, decided_on)` |
| `judicial_invalidation_candidate_judgment_id_decided_on_fkey10` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2018(id, decided_on)` |
| `judicial_invalidation_candidate_judgment_id_decided_on_fkey11` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2019(id, decided_on)` |
| `judicial_invalidation_candidate_judgment_id_decided_on_fkey12` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2020(id, decided_on)` |
| `judicial_invalidation_candidate_judgment_id_decided_on_fkey13` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2021(id, decided_on)` |
| `judicial_invalidation_candidate_judgment_id_decided_on_fkey14` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2022(id, decided_on)` |
| `judicial_invalidation_candidate_judgment_id_decided_on_fkey15` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2023(id, decided_on)` |
| `judicial_invalidation_candidate_judgment_id_decided_on_fkey16` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2024(id, decided_on)` |
| `judicial_invalidation_candidate_judgment_id_decided_on_fkey17` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2025(id, decided_on)` |
| `judicial_invalidation_candidate_judgment_id_decided_on_fkey18` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2026(id, decided_on)` |
| `judicial_invalidation_candidate_judgment_id_decided_on_fkey19` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2027(id, decided_on)` |
| `judicial_invalidation_candidate_judgment_id_decided_on_fkey2` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2010(id, decided_on)` |
| `judicial_invalidation_candidate_judgment_id_decided_on_fkey3` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2011(id, decided_on)` |
| `judicial_invalidation_candidate_judgment_id_decided_on_fkey4` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2012(id, decided_on)` |
| `judicial_invalidation_candidate_judgment_id_decided_on_fkey5` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2013(id, decided_on)` |
| `judicial_invalidation_candidate_judgment_id_decided_on_fkey6` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2014(id, decided_on)` |
| `judicial_invalidation_candidate_judgment_id_decided_on_fkey7` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2015(id, decided_on)` |
| `judicial_invalidation_candidate_judgment_id_decided_on_fkey8` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2016(id, decided_on)` |
| `judicial_invalidation_candidate_judgment_id_decided_on_fkey9` | foreign key | `FOREIGN KEY (judgment_id, decided_on) REFERENCES judgment_p2017(id, decided_on)` |
| `judicial_invalidation_candidate_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `ix_invalidation_candidate_judgment` | 16 kB | `btree (judgment_id, decided_on)` |
| `ix_invalidation_candidate_provision` | 16 kB | `btree (provision_id)` |
| `judicial_invalidation_candidate_pkey` | 32 kB | `btree (id)` |

<a id="table-judicial-invalidation-review"></a>
#### `judicial_invalidation_review`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `review_key` | character(64) | not null |  |  |
| `decision` | text | not null |  |  |
| `provision_id` | uuid |  |  |  |
| `extent` | text |  |  |  |
| `extent_note` | text |  |  |  |
| `effective_on` | date |  |  |  |
| `appeal_state` | text |  |  |  |
| `reviewer` | text | not null |  |  |
| `note` | text |  |  |  |
| `reviewed_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `ck_invalidation_review_verified` | check | `CHECK (((decision <> 'lawyer_verified'::text) OR ((provision_id IS NOT NULL) AND (extent IS NOT NULL) AND (effective_on IS NOT NULL))))` |
| `judicial_invalidation_review_appeal_state_check` | check | `CHECK ((appeal_state = ANY (ARRAY['none'::text, 'time_running'::text, 'pending'::text, 'decided'::text])))` |
| `judicial_invalidation_review_decision_check` | check | `CHECK ((decision = ANY (ARRAY['lawyer_verified'::text, 'contested'::text, 'rejected'::text])))` |
| `judicial_invalidation_review_extent_check` | check | `CHECK ((extent = ANY (ARRAY['whole'::text, 'words'::text])))` |
| `judicial_invalidation_review_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `ix_invalidation_review_key` | 16 kB | `btree (review_key, reviewed_at DESC)` |
| `judicial_invalidation_review_pkey` | 16 kB | `btree (id)` |

| Trigger | Definition |
|---|---|
| `tr_invalidation_review_append_only` | `CREATE TRIGGER tr_invalidation_review_append_only BEFORE DELETE OR UPDATE ON public.judicial_invalidation_review FOR EACH ROW EXECUTE FUNCTION judicial_invalidation_review_append_only()` |

<a id="table-law-alias"></a>
#### `law_alias`

Reviewed printed names of laws that their titles do not carry (D-134); read by nizam.storage.citations.resolve; withdrawn, never deleted

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null | `nextval('law_alias_id_seq'::regclass)` |  |
| `alias_key` | text | not null |  |  |
| `printed_forms` | text[] | not null |  |  |
| `document_id` | bigint | not null |  |  |
| `title_words` | text | not null |  |  |
| `jurisdiction` | text | not null |  |  |
| `basis` | text | not null |  |  |
| `evidence` | jsonb | not null |  |  |
| `citations_seen` | integer | not null |  |  |
| `judgments_seen` | integer | not null |  |  |
| `review_sheet` | text | not null |  |  |
| `reviewed_by` | text | not null |  |  |
| `reviewed_on` | date | not null |  |  |
| `note` | text |  |  |  |
| `recorded_at` | timestamp with time zone | not null | `now()` |  |
| `withdrawn_at` | timestamp with time zone |  |  |  |
| `withdrawn_reason` | text |  |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `law_alias_alias_key_check` | check | `CHECK (((alias_key <> ''::text) AND (alias_key = lower(alias_key))))` |
| `law_alias_basis_check` | check | `CHECK ((basis = ANY (ARRAY['abbreviation'::text, 'spelling'::text, 'former_name'::text, 'short_name'::text])))` |
| `law_alias_check` | check | `CHECK (((withdrawn_at IS NULL) = (withdrawn_reason IS NULL)))` |
| `law_alias_evidence_check` | check | `CHECK (((jsonb_typeof(evidence) = 'array'::text) AND (jsonb_array_length(evidence) > 0)))` |
| `law_alias_printed_forms_check` | check | `CHECK ((cardinality(printed_forms) > 0))` |
| `law_alias_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `law_alias_pkey` | 32 kB | `btree (id)` |
| `ux_law_alias_active` | 40 kB | `btree (alias_key) WHERE (withdrawn_at IS NULL)` |

<a id="table-law-citation-count"></a>
#### `law_citation_count`

Derived: how many other released laws cite this law by title (cited_by_laws), the citation count, and recorded legal_edge links into it. Written whole by tools/measure_law_citations.py; a ranking signal, never law (D-075).

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `document_id` | bigint | not null |  |  |
| `expression_ordinal` | smallint | not null |  |  |
| `cited_by_laws` | integer | not null |  |  |
| `citations` | integer | not null |  |  |
| `edges_in` | integer | not null |  |  |
| `measured_at` | timestamp with time zone | not null | `now()` |  |
| `method` | text | not null |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `law_citation_count_citations_check` | check | `CHECK ((citations >= 0))` |
| `law_citation_count_cited_by_laws_check` | check | `CHECK ((cited_by_laws >= 0))` |
| `law_citation_count_edges_in_check` | check | `CHECK ((edges_in >= 0))` |
| `law_citation_count_document_id_fkey` | foreign key | `FOREIGN KEY (document_id) REFERENCES document(id) ON DELETE RESTRICT` |
| `law_citation_count_pkey` | primary key | `PRIMARY KEY (document_id, expression_ordinal)` |

| Index | Size | Definition |
|---|---|---|
| `law_citation_count_pkey` | 336 kB | `btree (document_id, expression_ordinal)` |

<a id="table-official-print-repeal-note"></a>
#### `official_print_repeal_note`

Append-only: the official print of a law notes its repeal in one territory, where the corpus does not hold the repealing law. Verbatim note, print URL, sha256, page, fetch time and archive path. Latest assertion wins per law and territory. Read by v_instrument_currency as a territory exit (0162, D-422).

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `repealed_observation_id` | bigint | not null |  |  |
| `repealed_expression_ordinal` | smallint | not null |  |  |
| `territory` | text | not null |  |  |
| `scope` | text | not null |  |  |
| `effective_from` | date | not null |  |  |
| `effective_from_basis` | text | not null |  |  |
| `note_text` | text | not null |  |  |
| `repealed_by_printed` | text | not null |  |  |
| `print_url` | text | not null |  |  |
| `print_sha256` | text | not null |  |  |
| `print_page` | integer | not null |  |  |
| `print_fetched_at` | timestamp with time zone | not null |  |  |
| `print_archive_path` | text | not null |  |  |
| `assertion` | text | not null |  |  |
| `method` | text | not null |  |  |
| `evidence` | jsonb | not null |  |  |
| `recorded_by` | text | not null |  |  |
| `recorded_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `official_print_repeal_note_assertion_check` | check | `CHECK ((assertion = ANY (ARRAY['repealed'::text, 'withdrawn'::text])))` |
| `official_print_repeal_note_effective_from_basis_check` | check | `CHECK ((btrim(effective_from_basis) <> ''::text))` |
| `official_print_repeal_note_evidence_check` | check | `CHECK (COALESCE(((jsonb_typeof(evidence) = 'object'::text) AND (btrim((evidence ->> 'reviewer_type'::text)) <> ''::text)), false))` |
| `official_print_repeal_note_method_check` | check | `CHECK ((btrim(method) <> ''::text))` |
| `official_print_repeal_note_note_text_check` | check | `CHECK ((btrim(note_text) <> ''::text))` |
| `official_print_repeal_note_print_archive_path_check` | check | `CHECK ((btrim(print_archive_path) <> ''::text))` |
| `official_print_repeal_note_print_page_check` | check | `CHECK ((print_page > 0))` |
| `official_print_repeal_note_print_sha256_check` | check | `CHECK ((print_sha256 ~ '^[0-9a-f]{64}$'::text))` |
| `official_print_repeal_note_print_url_check` | check | `CHECK ((print_url ~ '^https://'::text))` |
| `official_print_repeal_note_recorded_by_check` | check | `CHECK ((btrim(recorded_by) <> ''::text))` |
| `official_print_repeal_note_repealed_by_printed_check` | check | `CHECK ((btrim(repealed_by_printed) <> ''::text))` |
| `official_print_repeal_note_repealed_expression_ordinal_check` | check | `CHECK ((repealed_expression_ordinal >= 0))` |
| `official_print_repeal_note_scope_check` | check | `CHECK ((scope = ANY (ARRAY['whole'::text, 'outside_cantonment_areas'::text])))` |
| `official_print_repeal_note_territory_check` | check | `CHECK ((territory = ANY (ARRAY['punjab'::text, 'sindh'::text, 'kp'::text, 'balochistan'::text, 'ict'::text, 'ajk'::text, 'gb'::text])))` |
| `official_print_repeal_note_repealed_observation_id_fkey` | foreign key | `FOREIGN KEY (repealed_observation_id) REFERENCES source_observation(id) ON DELETE RESTRICT` |
| `official_print_repeal_note_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `official_print_repeal_note_key` | 16 kB | `btree (repealed_observation_id, repealed_expression_ordinal, territory, recorded_at DESC, id DESC)` |
| `official_print_repeal_note_pkey` | 16 kB | `btree (id)` |

| Trigger | Definition |
|---|---|
| `official_print_repeal_note_guard` | `CREATE TRIGGER official_print_repeal_note_guard BEFORE INSERT OR DELETE OR UPDATE ON public.official_print_repeal_note FOR EACH ROW EXECUTE FUNCTION check_official_print_repeal_note()` |
| `official_print_repeal_note_no_truncate` | `CREATE TRIGGER official_print_repeal_note_no_truncate BEFORE TRUNCATE ON public.official_print_repeal_note FOR EACH STATEMENT EXECUTE FUNCTION check_official_print_repeal_note()` |

<a id="table-page"></a>
#### `page`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `document_id` | bigint | not null |  |  |
| `page_no` | integer | not null |  |  |
| `width` | numeric(9,3) |  |  |  |
| `height` | numeric(9,3) |  |  |  |
| `char_count` | integer | not null | `0` |  |
| `lane` | extraction_lane | not null |  |  |
| `crop_box` | numeric(9,3)[] |  |  |  |
| `media_box` | numeric(9,3)[] |  |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `page_page_no_check` | check | `CHECK ((page_no >= 1))` |
| `page_document_id_fkey` | foreign key | `FOREIGN KEY (document_id) REFERENCES document(id) ON DELETE CASCADE` |
| `page_pkey` | primary key | `PRIMARY KEY (document_id, page_no)` |

| Index | Size | Definition |
|---|---|---|
| `page_pkey` | 4.8 MB | `btree (document_id, page_no)` |

<a id="table-page-ocr-adjudication"></a>
#### `page_ocr_adjudication`

Append-only reviewer decisions over retained OCR alternatives; rejecting a candidate never deletes it.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `candidate_id` | bigint | not null |  |  |
| `decision` | text | not null |  |  |
| `reason` | text | not null |  |  |
| `evidence` | jsonb | not null | `'{}'::jsonb` |  |
| `decided_by` | text | not null |  |  |
| `decided_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `page_ocr_adjudication_decision_check` | check | `CHECK ((decision = ANY (ARRAY['review'::text, 'accepted'::text, 'rejected'::text])))` |
| `page_ocr_adjudication_evidence_check` | check | `CHECK ((jsonb_typeof(evidence) = 'object'::text))` |
| `page_ocr_adjudication_candidate_id_fkey` | foreign key | `FOREIGN KEY (candidate_id) REFERENCES page_ocr_candidate(id) ON DELETE RESTRICT` |
| `page_ocr_adjudication_pkey` | primary key | `PRIMARY KEY (id)` |
| `page_ocr_adjudication_candidate_id_decision_reason_key` | unique | `UNIQUE (candidate_id, decision, reason)` |

| Index | Size | Definition |
|---|---|---|
| `page_ocr_adjudication_candidate` | 208 kB | `btree (candidate_id, decided_at DESC, id DESC)` |
| `page_ocr_adjudication_candidate_id_decision_reason_key` | 904 kB | `btree (candidate_id, decision, reason)` |
| `page_ocr_adjudication_pkey` | 120 kB | `btree (id)` |

<a id="table-page-ocr-candidate"></a>
#### `page_ocr_candidate`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `document_id` | bigint | not null |  |  |
| `page_no` | integer | not null |  |  |
| `engine` | text | not null |  |  |
| `languages` | text | not null |  |  |
| `dpi` | integer | not null |  |  |
| `text` | text | not null |  |  |
| `mean_confidence` | numeric(5,4) |  |  |  |
| `word_count` | integer | not null |  |  |
| `blocks` | jsonb | not null | `'[]'::jsonb` |  |
| `created_at` | timestamp with time zone | not null | `now()` |  |
| `origin_document_id` | bigint |  |  | Original document revision id when this candidate was re-homed during archival; intentionally not a FK because that hot row was archived. |

| Constraint | Kind | Definition |
|---|---|---|
| `page_ocr_candidate_document_id_fkey` | foreign key | `FOREIGN KEY (document_id) REFERENCES document(id) ON DELETE RESTRICT` |
| `page_ocr_candidate_document_id_page_no_fkey` | foreign key | `FOREIGN KEY (document_id, page_no) REFERENCES page(document_id, page_no) ON DELETE RESTRICT` |
| `page_ocr_candidate_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `page_ocr_candidate_page` | 336 kB | `btree (document_id, page_no, created_at DESC)` |
| `page_ocr_candidate_pkey` | 192 kB | `btree (id)` |

<a id="table-prompt-artifact"></a>
#### `prompt_artifact`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `sha256` | character(64) | not null |  |  |
| `policy_version` | text | not null |  |  |
| `schema_version` | text | not null |  |  |
| `messages` | jsonb | not null |  |  |
| `json_schema` | jsonb | not null |  |  |
| `created_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `prompt_artifact_sha256_check` | check | `CHECK ((sha256 ~ '^[0-9a-f]{64}$'::text))` |
| `prompt_artifact_pkey` | primary key | `PRIMARY KEY (sha256)` |

| Index | Size | Definition |
|---|---|---|
| `prompt_artifact_pkey` | 56 kB | `btree (sha256)` |

| Trigger | Definition |
|---|---|
| `prompt_artifact_append_only` | `CREATE TRIGGER prompt_artifact_append_only BEFORE DELETE OR UPDATE ON public.prompt_artifact FOR EACH ROW EXECUTE FUNCTION generation_record_append_only()` |

| Policy | Command | Roles | Using | With check |
|---|---|---|---|---|
| `api_adds` | INSERT | nizam_api |  | true |
| `api_reads` | SELECT | nizam_api | true |  |

<a id="table-provider-completion"></a>
#### `provider_completion`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `run_id` | uuid | not null |  |  |
| `text` | text | not null |  |  |
| `finish` | text | not null |  |  |
| `model` | text | not null |  |  |
| `usage` | jsonb | not null | `'{}'::jsonb` |  |
| `sha256` | character(64) | not null |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `provider_completion_run_id_fkey` | foreign key | `FOREIGN KEY (run_id) REFERENCES generation_run(id)` |
| `provider_completion_pkey` | primary key | `PRIMARY KEY (run_id)` |

| Index | Size | Definition |
|---|---|---|
| `provider_completion_pkey` | 48 kB | `btree (run_id)` |

| Trigger | Definition |
|---|---|
| `provider_completion_append_only` | `CREATE TRIGGER provider_completion_append_only BEFORE DELETE OR UPDATE ON public.provider_completion FOR EACH ROW EXECUTE FUNCTION generation_record_append_only()` |

| Policy | Command | Roles | Using | With check |
|---|---|---|---|---|
| `api_adds` | INSERT | nizam_api |  | true |
| `api_reads` | SELECT | nizam_api | true |  |

<a id="table-provision"></a>
#### `provision`

INV-4: the citable unit. Identity is structural, so re-chunking never breaks a citation.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | uuid | not null | `gen_random_uuid()` |  |
| `instrument_id` | uuid | not null |  |  |
| `parent_id` | uuid |  |  |  |
| `path` | ltree | not null |  | ltree lineage. Subtree queries (ancestors, descendants) without recursive CTEs. |
| `kind` | provision_kind | not null |  |  |
| `label` | text | not null |  |  |
| `heading` | text |  |  |  |
| `marginal_note` | text |  |  |  |
| `ordinal` | integer | not null |  |  |
| `first_page` | integer |  |  |  |
| `last_page` | integer |  |  |  |
| `first_block` | bigint |  |  |  |
| `is_active` | boolean | not null | `true` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `ck_not_self_parent` | check | `CHECK (((parent_id IS NULL) OR (parent_id <> id)))` |
| `provision_first_block_fkey` | foreign key | `FOREIGN KEY (first_block) REFERENCES text_block(id) ON DELETE SET NULL` |
| `provision_instrument_id_fkey` | foreign key | `FOREIGN KEY (instrument_id) REFERENCES instrument(id) ON DELETE CASCADE` |
| `provision_parent_id_fkey` | foreign key | `FOREIGN KEY (parent_id) REFERENCES provision(id) ON DELETE CASCADE` |
| `provision_pkey` | primary key | `PRIMARY KEY (id)` |
| `uq_provision_instrument_path` | unique | `UNIQUE (instrument_id, path)` |

| Index | Size | Definition |
|---|---|---|
| `ix_provision_bm25` | 124.5 MB | `bm25 (id, ((heading)::pdb.simple('stemmer=english')), ((marginal_note)::pdb.simple('stemmer=english')), ((replace(label, ' '::text, ''::text))::pdb.literal_normalized)) WITH (key_field=id)` |
| `provision_first_block` | 33.1 MB | `btree (first_block) WHERE (first_block IS NOT NULL)` |
| `provision_heading_fts` | 3.8 MB | `gin (to_tsvector('english'::regconfig, ((COALESCE(heading, ''::text) \|\| ' '::text) \|\| COALESCE(marginal_note, ''::text)))) WHERE (is_active AND ((heading IS NOT NULL) OR (marginal_note IS NOT NULL)))` |
| `provision_instrument` | 89.1 MB | `btree (instrument_id, ordinal)` |
| `provision_label` | 46.0 MB | `btree (instrument_id, kind, label)` |
| `provision_parent` | 36.5 MB | `btree (parent_id)` |
| `provision_pkey` | 101.5 MB | `btree (id)` |
| `provision_retired_instrument` | 6.4 MB | `btree (instrument_id) WHERE (NOT is_active)` |
| `uq_provision_instrument_path` | 268.3 MB | `btree (instrument_id, path)` |

<a id="table-provision-ancestor"></a>
#### `provision_ancestor`

Disposable active-provision closure. Contains self plus real parent_id ancestors only; synthetic ltree identity prefixes are excluded.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `ancestor_path` | ltree | not null |  |  |
| `provision_id` | uuid | not null |  |  |
| `distance` | smallint | not null |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `provision_ancestor_distance_check` | check | `CHECK ((distance >= 0))` |
| `provision_ancestor_provision_id_fkey` | foreign key | `FOREIGN KEY (provision_id) REFERENCES provision(id) ON DELETE CASCADE` |
| `provision_ancestor_pkey` | primary key | `PRIMARY KEY (ancestor_path, provision_id)` |

| Index | Size | Definition |
|---|---|---|
| `provision_ancestor_pkey` | 427.0 MB | `btree (ancestor_path, provision_id)` |
| `provision_ancestor_provision` | 70.6 MB | `btree (provision_id)` |

<a id="table-provision-area-amendment"></a>
#### `provision_area_amendment`

Append-only: a province's own Act changes a unit of a law held as the federation prints it, clause verbatim, unit by relative provision path. Told beside the unit; serving is unchanged. Migration 0164.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `amended_observation_id` | bigint | not null |  |  |
| `amended_expression_ordinal` | smallint | not null |  |  |
| `amended_relative_path` | text | not null |  |  |
| `amending_observation_id` | bigint | not null |  |  |
| `amending_expression_ordinal` | smallint | not null |  |  |
| `amending_source_block_id` | bigint | not null |  |  |
| `amending_relative_path` | text | not null |  |  |
| `territory` | text | not null |  |  |
| `effect` | text | not null |  |  |
| `clause_text` | text | not null |  |  |
| `matched_title` | text | not null |  |  |
| `matched_year` | smallint | not null |  |  |
| `assertion` | text | not null |  |  |
| `method` | text | not null |  |  |
| `evidence` | jsonb | not null |  |  |
| `recorded_by` | text | not null |  |  |
| `recorded_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `provision_area_amendment_amended_expression_ordinal_check` | check | `CHECK ((amended_expression_ordinal >= 0))` |
| `provision_area_amendment_amended_relative_path_check` | check | `CHECK ((amended_relative_path ~ '^[A-Za-z0-9_]+(\.[A-Za-z0-9_]+)*$'::text))` |
| `provision_area_amendment_amending_expression_ordinal_check` | check | `CHECK ((amending_expression_ordinal >= 0))` |
| `provision_area_amendment_amending_relative_path_check` | check | `CHECK ((btrim(amending_relative_path) <> ''::text))` |
| `provision_area_amendment_amending_source_block_id_check` | check | `CHECK ((amending_source_block_id > 0))` |
| `provision_area_amendment_assertion_check` | check | `CHECK ((assertion = ANY (ARRAY['recorded'::text, 'withdrawn'::text])))` |
| `provision_area_amendment_check` | check | `CHECK (((amended_observation_id <> amending_observation_id) OR (amended_expression_ordinal <> amending_expression_ordinal)))` |
| `provision_area_amendment_clause_text_check` | check | `CHECK ((btrim(clause_text) <> ''::text))` |
| `provision_area_amendment_effect_check` | check | `CHECK ((effect = ANY (ARRAY['changed'::text, 'added_after'::text, 'removed'::text])))` |
| `provision_area_amendment_evidence_check` | check | `CHECK (COALESCE(((jsonb_typeof(evidence) = 'object'::text) AND (btrim((evidence ->> 'reviewer_type'::text)) <> ''::text)), false))` |
| `provision_area_amendment_matched_title_check` | check | `CHECK ((btrim(matched_title) <> ''::text))` |
| `provision_area_amendment_matched_year_check` | check | `CHECK (((matched_year >= 1800) AND (matched_year <= 2100)))` |
| `provision_area_amendment_method_check` | check | `CHECK ((btrim(method) <> ''::text))` |
| `provision_area_amendment_recorded_by_check` | check | `CHECK ((btrim(recorded_by) <> ''::text))` |
| `provision_area_amendment_territory_check` | check | `CHECK ((territory = ANY (ARRAY['punjab'::text, 'sindh'::text, 'kp'::text, 'balochistan'::text])))` |
| `provision_area_amendment_amended_observation_id_fkey` | foreign key | `FOREIGN KEY (amended_observation_id) REFERENCES source_observation(id) ON DELETE RESTRICT` |
| `provision_area_amendment_amending_observation_id_fkey` | foreign key | `FOREIGN KEY (amending_observation_id) REFERENCES source_observation(id) ON DELETE RESTRICT` |
| `provision_area_amendment_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `provision_area_amendment_key` | 48 kB | `btree (amended_observation_id, amended_expression_ordinal, amended_relative_path, territory, amending_observation_id, amending_expression_ordinal, amending_relative_path, effect, recorded_at DESC, id DESC)` |
| `provision_area_amendment_pkey` | 16 kB | `btree (id)` |

| Trigger | Definition |
|---|---|
| `provision_area_amendment_guard` | `CREATE TRIGGER provision_area_amendment_guard BEFORE INSERT OR DELETE OR UPDATE ON public.provision_area_amendment FOR EACH ROW EXECUTE FUNCTION check_provision_area_amendment()` |
| `provision_area_amendment_no_truncate` | `CREATE TRIGGER provision_area_amendment_no_truncate BEFORE TRUNCATE ON public.provision_area_amendment FOR EACH STATEMENT EXECUTE FUNCTION check_provision_area_amendment()` |

<a id="table-provision-block"></a>
#### `provision_block`

Every text block, accounted for. C4/C5 in docs/CORPUS-CRITERIA.md: role 'unassigned' must be 0, or text has been silently lost.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `block_id` | bigint | not null |  |  |
| `document_id` | bigint | not null |  |  |
| `provision_id` | uuid |  |  |  |
| `role` | block_role | not null |  |  |
| `chars` | integer | not null | `0` |  |
| `assignment_set_id` | uuid | not null |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `ck_role_provision` | check | `CHECK ( CASE     WHEN (role = ANY (ARRAY['body'::block_role, 'heading'::block_role, 'schedule_row'::block_role, 'preamble'::block_role])) THEN (provision_id IS NOT NULL)     WHEN (role = ANY (ARRAY['contents'::block_role, 'preface'::block_role, 'running_header'::block_role, 'unstructured'::block_role, 'unassigned'::block_role])) THEN (provision_id IS NULL)     ELSE true END)` |
| `provision_block_assignment_set_fkey` | foreign key | `FOREIGN KEY (assignment_set_id) REFERENCES block_assignment_set(id) ON DELETE RESTRICT` |
| `provision_block_block_id_fkey` | foreign key | `FOREIGN KEY (block_id) REFERENCES text_block(id) ON DELETE CASCADE` |
| `provision_block_document_id_fkey` | foreign key | `FOREIGN KEY (document_id) REFERENCES document(id) ON DELETE CASCADE` |
| `provision_block_provision_id_fkey` | foreign key | `FOREIGN KEY (provision_id) REFERENCES provision(id) ON DELETE CASCADE` |
| `provision_block_pkey` | primary key | `PRIMARY KEY (assignment_set_id, block_id)` |

| Index | Size | Definition |
|---|---|---|
| `provision_block_block` | 70.1 MB | `btree (block_id)` |
| `provision_block_document` | 30.4 MB | `btree (document_id, role)` |
| `provision_block_pkey` | 176.4 MB | `btree (assignment_set_id, block_id)` |
| `provision_block_provision` | 84.2 MB | `btree (provision_id) WHERE (provision_id IS NOT NULL)` |
| `provision_block_unplaced` | 16 kB | `btree (document_id) WHERE (role = 'unassigned'::block_role)` |
| `provision_block_unstructured` | 88 kB | `btree (document_id) WHERE (role = 'unstructured'::block_role)` |

<a id="table-provision-court-name"></a>
#### `provision_court_name`

Derived (nizam.workers.court_names): the names courts give what is done under a provision, read from the words before resolved judgment citations; distinctive within the law, across judgments and courts. Read by the reranker only (NIZAM_RERANK_COURT_NAMES). Not law text, not a citation (INV-1). Migration 0161, D-420.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `provision_id` | uuid | not null |  |  |
| `phrase` | text | not null |  |  |
| `judgments` | integer | not null |  |  |
| `citing_judgments` | integer | not null |  |  |
| `courts` | integer | not null |  |  |
| `lift` | real | not null |  |  |
| `sample_paragraphs` | uuid[] | not null |  |  |
| `builder` | text | not null |  |  |
| `built_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `provision_court_name_builder_check` | check | `CHECK ((builder <> ''::text))` |
| `provision_court_name_check` | check | `CHECK ((citing_judgments >= judgments))` |
| `provision_court_name_courts_check` | check | `CHECK ((courts >= 2))` |
| `provision_court_name_judgments_check` | check | `CHECK ((judgments > 0))` |
| `provision_court_name_lift_check` | check | `CHECK ((lift > (0)::double precision))` |
| `provision_court_name_phrase_check` | check | `CHECK ((phrase ~ '^[a-z][a-z''\-]+( [a-z][a-z''\-]+){1,2}$'::text))` |
| `provision_court_name_sample_paragraphs_check` | check | `CHECK (((cardinality(sample_paragraphs) >= 1) AND (cardinality(sample_paragraphs) <= 5)))` |
| `provision_court_name_provision_id_fkey` | foreign key | `FOREIGN KEY (provision_id) REFERENCES provision(id) ON DELETE CASCADE` |
| `provision_court_name_pkey` | primary key | `PRIMARY KEY (provision_id, phrase)` |

| Index | Size | Definition |
|---|---|---|
| `provision_court_name_pkey` | 16 kB | `btree (provision_id, phrase)` |

<a id="table-provision-definition"></a>
#### `provision_definition`

Derived (D-108): a word a released version defines, with its scope. Rebuilt by nizam.workers.links (A23).

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `version_id` | uuid | not null |  |  |
| `provision_id` | uuid | not null |  |  |
| `instrument_id` | uuid | not null |  |  |
| `unit_id` | uuid | not null |  |  |
| `term` | text | not null |  |  |
| `term_key` | text | not null |  |  |
| `scope` | text | not null |  |  |
| `scope_provision_id` | uuid |  |  |  |
| `after_ordinal` | integer |  |  |  |
| `empty` | boolean | not null |  |  |
| `continuation` | uuid[] | not null | `'{}'::uuid[]` |  |
| `linker` | text | not null |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `ck_def_scope` | check | `CHECK (((scope = 'law'::text) = (scope_provision_id IS NULL)))` |
| `provision_definition_scope_check` | check | `CHECK ((scope = ANY (ARRAY['law'::text, 'division'::text, 'unit'::text])))` |
| `provision_definition_term_check` | check | `CHECK ((btrim(term) <> ''::text))` |
| `provision_definition_term_key_check` | check | `CHECK ((btrim(term_key) <> ''::text))` |
| `provision_definition_instrument_id_fkey` | foreign key | `FOREIGN KEY (instrument_id) REFERENCES instrument(id) ON DELETE CASCADE` |
| `provision_definition_provision_id_fkey` | foreign key | `FOREIGN KEY (provision_id) REFERENCES provision(id) ON DELETE CASCADE` |
| `provision_definition_scope_provision_id_fkey` | foreign key | `FOREIGN KEY (scope_provision_id) REFERENCES provision(id) ON DELETE CASCADE` |
| `provision_definition_unit_id_fkey` | foreign key | `FOREIGN KEY (unit_id) REFERENCES provision(id) ON DELETE CASCADE` |
| `provision_definition_version_id_fkey` | foreign key | `FOREIGN KEY (version_id) REFERENCES provision_version(id) ON DELETE CASCADE` |
| `provision_definition_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `ix_definition_law` | 5.6 MB | `btree (instrument_id, term_key)` |
| `ix_definition_version` | 2.9 MB | `btree (version_id)` |
| `provision_definition_pkey` | 2.3 MB | `btree (id)` |

<a id="table-provision-link-state"></a>
#### `provision_link_state`

Derived (D-108): every released version the linker has read, and the rule that read it (A23 coverage).

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `version_id` | uuid | not null |  |  |
| `linker` | text | not null |  |  |
| `linked_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `provision_link_state_version_id_fkey` | foreign key | `FOREIGN KEY (version_id) REFERENCES provision_version(id) ON DELETE CASCADE` |
| `provision_link_state_pkey` | primary key | `PRIMARY KEY (version_id)` |

| Index | Size | Definition |
|---|---|---|
| `provision_link_state_pkey` | 68.7 MB | `btree (version_id)` |

<a id="table-provision-reference"></a>
#### `provision_reference`

Derived (D-108): a unit or schedule a released version names, with the phrase as its docs/03b kind. Rebuilt by nizam.workers.links; A23 asserts it is exactly the release. Never read as law: readers ask operative_provision.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `src_version_id` | uuid | not null |  |  |
| `src_provision_id` | uuid | not null |  |  |
| `src_instrument_id` | uuid | not null |  |  |
| `kind` | edge_kind | not null |  |  |
| `target` | text | not null |  |  |
| `label` | text | not null |  |  |
| `other_law` | text |  |  |  |
| `dst_unit_id` | uuid |  |  |  |
| `dst_instrument_id` | uuid |  |  |  |
| `char_start` | integer | not null |  |  |
| `char_end` | integer | not null |  |  |
| `linker` | text | not null |  |  |
| `in_heading` | boolean | not null | `false` | True: the printed words are the provision's heading (then ' ', then its marginal note); offsets are into that. |

| Constraint | Kind | Definition |
|---|---|---|
| `ck_ref_dst` | check | `CHECK (((dst_unit_id IS NULL) OR (dst_instrument_id IS NOT NULL)))` |
| `ck_ref_span` | check | `CHECK (((char_start >= 0) AND (char_end > char_start)))` |
| `provision_reference_kind_check` | check | `CHECK ((kind = ANY (ARRAY['notwithstanding'::edge_kind, 'subject_to'::edge_kind, 'refers_to'::edge_kind])))` |
| `provision_reference_target_check` | check | `CHECK ((target = ANY (ARRAY['unit'::text, 'schedule'::text])))` |
| `provision_reference_dst_instrument_id_fkey` | foreign key | `FOREIGN KEY (dst_instrument_id) REFERENCES instrument(id) ON DELETE CASCADE` |
| `provision_reference_dst_unit_id_fkey` | foreign key | `FOREIGN KEY (dst_unit_id) REFERENCES provision(id) ON DELETE CASCADE` |
| `provision_reference_src_instrument_id_fkey` | foreign key | `FOREIGN KEY (src_instrument_id) REFERENCES instrument(id) ON DELETE CASCADE` |
| `provision_reference_src_provision_id_fkey` | foreign key | `FOREIGN KEY (src_provision_id) REFERENCES provision(id) ON DELETE CASCADE` |
| `provision_reference_src_version_id_fkey` | foreign key | `FOREIGN KEY (src_version_id) REFERENCES provision_version(id) ON DELETE CASCADE` |
| `provision_reference_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `ix_reference_dst` | 3.2 MB | `btree (dst_unit_id) WHERE (dst_unit_id IS NOT NULL)` |
| `ix_reference_src` | 7.9 MB | `btree (src_provision_id)` |
| `ix_reference_version` | 7.9 MB | `btree (src_version_id)` |
| `provision_reference_pkey` | 6.0 MB | `btree (id)` |

<a id="table-provision-repeal"></a>
#### `provision_repeal`

Append-only: a released law repeals or omits a named unit of another held law (a section, sub-section, Part, Chapter or Article), clause verbatim, unit by relative provision path. territory NULL = wherever the law runs. operative_provision stops serving the unit and its subtree from the repeal. Migration 0102.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `repealed_observation_id` | bigint | not null |  |  |
| `repealed_expression_ordinal` | smallint | not null |  |  |
| `repealed_relative_path` | text | not null |  |  |
| `repealed_unit_as_printed` | text | not null |  |  |
| `repealing_observation_id` | bigint | not null |  |  |
| `repealing_expression_ordinal` | smallint | not null |  |  |
| `repealing_source_block_id` | bigint | not null |  |  |
| `repealing_relative_path` | text | not null |  |  |
| `territory` | text |  |  |  |
| `clause_text` | text | not null |  |  |
| `verb` | text | not null |  |  |
| `matched_title` | text | not null |  |  |
| `matched_year` | smallint | not null |  |  |
| `repealed_on` | date |  |  |  |
| `repealed_on_basis` | text |  |  |  |
| `assertion` | text | not null |  |  |
| `method` | text | not null |  |  |
| `evidence` | jsonb | not null |  |  |
| `recorded_by` | text | not null |  |  |
| `recorded_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `provision_repeal_assertion_check` | check | `CHECK ((assertion = ANY (ARRAY['repealed'::text, 'withdrawn'::text])))` |
| `provision_repeal_check` | check | `CHECK (((repealed_observation_id <> repealing_observation_id) OR (repealed_expression_ordinal <> repealing_expression_ordinal)))` |
| `provision_repeal_check1` | check | `CHECK (((repealed_on IS NULL) = (repealed_on_basis IS NULL)))` |
| `provision_repeal_clause_text_check` | check | `CHECK ((btrim(clause_text) <> ''::text))` |
| `provision_repeal_evidence_check` | check | `CHECK (COALESCE(((jsonb_typeof(evidence) = 'object'::text) AND (btrim((evidence ->> 'reviewer_type'::text)) <> ''::text)), false))` |
| `provision_repeal_matched_title_check` | check | `CHECK ((btrim(matched_title) <> ''::text))` |
| `provision_repeal_matched_year_check` | check | `CHECK (((matched_year >= 1800) AND (matched_year <= 2100)))` |
| `provision_repeal_method_check` | check | `CHECK ((btrim(method) <> ''::text))` |
| `provision_repeal_recorded_by_check` | check | `CHECK ((btrim(recorded_by) <> ''::text))` |
| `provision_repeal_repealed_expression_ordinal_check` | check | `CHECK ((repealed_expression_ordinal >= 0))` |
| `provision_repeal_repealed_on_basis_check` | check | `CHECK (((repealed_on_basis IS NULL) OR (btrim(repealed_on_basis) <> ''::text)))` |
| `provision_repeal_repealed_relative_path_check` | check | `CHECK ((repealed_relative_path ~ '^[A-Za-z0-9_]+(\.[A-Za-z0-9_]+)*$'::text))` |
| `provision_repeal_repealed_unit_as_printed_check` | check | `CHECK ((btrim(repealed_unit_as_printed) <> ''::text))` |
| `provision_repeal_repealing_expression_ordinal_check` | check | `CHECK ((repealing_expression_ordinal >= 0))` |
| `provision_repeal_repealing_relative_path_check` | check | `CHECK ((btrim(repealing_relative_path) <> ''::text))` |
| `provision_repeal_repealing_source_block_id_check` | check | `CHECK ((repealing_source_block_id > 0))` |
| `provision_repeal_territory_check` | check | `CHECK (((territory IS NULL) OR (territory = ANY (ARRAY['punjab'::text, 'sindh'::text, 'kp'::text, 'balochistan'::text, 'ict'::text, 'ajk'::text, 'gb'::text]))))` |
| `provision_repeal_verb_check` | check | `CHECK ((verb = ANY (ARRAY['repealed'::text, 'omitted'::text])))` |
| `provision_repeal_repealed_observation_id_fkey` | foreign key | `FOREIGN KEY (repealed_observation_id) REFERENCES source_observation(id) ON DELETE RESTRICT` |
| `provision_repeal_repealing_observation_id_fkey` | foreign key | `FOREIGN KEY (repealing_observation_id) REFERENCES source_observation(id) ON DELETE RESTRICT` |
| `provision_repeal_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `provision_repeal_key` | 16 kB | `btree (repealed_observation_id, repealed_expression_ordinal, repealed_relative_path, COALESCE(territory, '*'::text), repealing_observation_id, repealing_expression_ordinal, repealing_relative_path, recorded_at DESC, id DESC)` |
| `provision_repeal_pkey` | 16 kB | `btree (id)` |

| Trigger | Definition |
|---|---|
| `provision_repeal_guard` | `CREATE TRIGGER provision_repeal_guard BEFORE INSERT OR DELETE OR UPDATE ON public.provision_repeal FOR EACH ROW EXECUTE FUNCTION check_provision_repeal()` |
| `provision_repeal_no_truncate` | `CREATE TRIGGER provision_repeal_no_truncate BEFORE TRUNCATE ON public.provision_repeal FOR EACH STATEMENT EXECUTE FUNCTION check_provision_repeal()` |

<a id="table-provision-survival"></a>
#### `provision_survival`

Append-only: a unit a whole repeal expressly excepts ("repealed, except Part VIIIA ..."), clause verbatim, unit by relative provision path; subtree false = the node alone. operative_provision serves it after its law has gone. Migration 0103.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `survived_observation_id` | bigint | not null |  |  |
| `survived_expression_ordinal` | smallint | not null |  |  |
| `survived_relative_path` | text | not null |  |  |
| `subtree` | boolean | not null |  |  |
| `unit_as_printed` | text | not null |  |  |
| `repealing_observation_id` | bigint | not null |  |  |
| `repealing_expression_ordinal` | smallint | not null |  |  |
| `repealing_source_block_id` | bigint | not null |  |  |
| `repealing_relative_path` | text | not null |  |  |
| `clause_text` | text | not null |  |  |
| `matched_title` | text | not null |  |  |
| `matched_year` | smallint | not null |  |  |
| `assertion` | text | not null |  |  |
| `method` | text | not null |  |  |
| `evidence` | jsonb | not null |  |  |
| `recorded_by` | text | not null |  |  |
| `recorded_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `provision_survival_assertion_check` | check | `CHECK ((assertion = ANY (ARRAY['survives'::text, 'withdrawn'::text])))` |
| `provision_survival_check` | check | `CHECK (((survived_observation_id <> repealing_observation_id) OR (survived_expression_ordinal <> repealing_expression_ordinal)))` |
| `provision_survival_clause_text_check` | check | `CHECK ((btrim(clause_text) <> ''::text))` |
| `provision_survival_evidence_check` | check | `CHECK (COALESCE(((jsonb_typeof(evidence) = 'object'::text) AND (btrim((evidence ->> 'reviewer_type'::text)) <> ''::text)), false))` |
| `provision_survival_matched_title_check` | check | `CHECK ((btrim(matched_title) <> ''::text))` |
| `provision_survival_matched_year_check` | check | `CHECK (((matched_year >= 1800) AND (matched_year <= 2100)))` |
| `provision_survival_method_check` | check | `CHECK ((btrim(method) <> ''::text))` |
| `provision_survival_recorded_by_check` | check | `CHECK ((btrim(recorded_by) <> ''::text))` |
| `provision_survival_repealing_expression_ordinal_check` | check | `CHECK ((repealing_expression_ordinal >= 0))` |
| `provision_survival_repealing_relative_path_check` | check | `CHECK ((btrim(repealing_relative_path) <> ''::text))` |
| `provision_survival_repealing_source_block_id_check` | check | `CHECK ((repealing_source_block_id > 0))` |
| `provision_survival_survived_expression_ordinal_check` | check | `CHECK ((survived_expression_ordinal >= 0))` |
| `provision_survival_survived_relative_path_check` | check | `CHECK ((survived_relative_path ~ '^[A-Za-z0-9_]+(\.[A-Za-z0-9_]+)*$'::text))` |
| `provision_survival_unit_as_printed_check` | check | `CHECK ((btrim(unit_as_printed) <> ''::text))` |
| `provision_survival_repealing_observation_id_fkey` | foreign key | `FOREIGN KEY (repealing_observation_id) REFERENCES source_observation(id) ON DELETE RESTRICT` |
| `provision_survival_survived_observation_id_fkey` | foreign key | `FOREIGN KEY (survived_observation_id) REFERENCES source_observation(id) ON DELETE RESTRICT` |
| `provision_survival_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `provision_survival_key` | 16 kB | `btree (survived_observation_id, survived_expression_ordinal, survived_relative_path, repealing_observation_id, repealing_expression_ordinal, repealing_relative_path, recorded_at DESC, id DESC)` |
| `provision_survival_pkey` | 16 kB | `btree (id)` |

| Trigger | Definition |
|---|---|
| `provision_survival_guard` | `CREATE TRIGGER provision_survival_guard BEFORE INSERT OR DELETE OR UPDATE ON public.provision_survival FOR EACH ROW EXECUTE FUNCTION check_provision_survival()` |
| `provision_survival_no_truncate` | `CREATE TRIGGER provision_survival_no_truncate BEFORE TRUNCATE ON public.provision_survival FOR EACH STATEMENT EXECUTE FUNCTION check_provision_survival()` |

<a id="table-provision-version"></a>
#### `provision_version`

INV-5. The EXCLUDE constraint makes overlapping validity intervals impossible.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | uuid | not null | `gen_random_uuid()` |  |
| `provision_id` | uuid | not null |  |  |
| `validity` | daterange | not null |  |  |
| `text_en` | text |  |  |  |
| `text_ur` | text |  |  |  |
| `text_normalised` | text | not null |  |  |
| `operation` | version_op | not null | `'original'::version_op` |  |
| `amended_by_id` | uuid |  |  |  |
| `amendment_note` | text |  |  |  |
| `extraction_conf` | real |  |  |  |
| `verified_by` | text |  |  |  |
| `verified_at` | timestamp with time zone |  |  |  |
| `created_at` | timestamp with time zone | not null | `now()` |  |
| `source_toc_disposition_assertion_id` | bigint |  |  | Rendered-source assertion supporting an empty operation=omitted version; never synthesized from a label gap. |

| Constraint | Kind | Definition |
|---|---|---|
| `provision_version_toc_disposition_is_omitted` | check | `CHECK (((source_toc_disposition_assertion_id IS NULL) OR (operation = 'omitted'::version_op)))` |
| `provision_version_amended_by_id_fkey` | foreign key | `FOREIGN KEY (amended_by_id) REFERENCES instrument(id)` |
| `provision_version_provision_id_fkey` | foreign key | `FOREIGN KEY (provision_id) REFERENCES provision(id) ON DELETE CASCADE` |
| `provision_version_source_toc_disposition_assertion_id_fkey` | foreign key | `FOREIGN KEY (source_toc_disposition_assertion_id) REFERENCES toc_disposition_assertion(id) ON DELETE RESTRICT` |
| `provision_version_pkey` | primary key | `PRIMARY KEY (id)` |
| `no_overlap` | exclusion | `EXCLUDE USING gist (provision_id WITH =, validity WITH &&)` |

| Index | Size | Definition |
|---|---|---|
| `ix_provision_version_bm25` | 235.8 MB | `bm25 (id, ((text_normalised)::pdb.simple('stemmer=english'))) WITH (key_field=id)` |
| `ix_provision_version_fts` | 112.2 MB | `gin (to_tsvector('english'::regconfig, text_normalised))` |
| `no_overlap` | 154.6 MB | `gist (provision_id, validity)` |
| `provision_version_amended_by` | 8 kB | `btree (amended_by_id) WHERE (amended_by_id IS NOT NULL)` |
| `provision_version_current` | 86.1 MB | `btree (provision_id) WHERE upper_inf(validity)` |
| `provision_version_pkey` | 89.9 MB | `btree (id)` |
| `provision_version_toc_disposition` | 40 kB | `btree (source_toc_disposition_assertion_id) WHERE (source_toc_disposition_assertion_id IS NOT NULL)` |

<a id="table-question-erasure"></a>
#### `question_erasure`

D-427: how many saved questions each run of erase_old_questions deleted, and the date before which; no words

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `erased_at` | timestamp with time zone | not null | `now()` |  |
| `cutoff` | timestamp with time zone | not null |  |  |
| `runs` | integer | not null |  |  |
| `prompts` | integer | not null |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `question_erasure_prompts_check` | check | `CHECK ((prompts >= 0))` |
| `question_erasure_runs_check` | check | `CHECK ((runs >= 0))` |
| `question_erasure_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `question_erasure_pkey` | 16 kB | `btree (id)` |

<a id="table-reporter-citation"></a>
#### `reporter_citation`

D-150: a reporter citation the court publishes for its own judgment -> the released judgment. An identifier only (D-120). Derived from the court listings and the release by nizam.workers.reporter_index; audit A32.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `series` | text | not null |  |  |
| `year` | integer | not null |  |  |
| `court` | text | not null | `''::text` |  |
| `page` | integer | not null |  |  |
| `printed` | text | not null |  |  |
| `judgment_id` | uuid | not null |  |  |
| `decided_on` | date | not null |  |  |
| `case_key` | text |  |  |  |
| `source` | text | not null |  |  |
| `source_ref` | text | not null |  |  |
| `builder` | text | not null |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `reporter_citation_page_check` | check | `CHECK ((page > 0))` |
| `reporter_citation_year_check` | check | `CHECK (((year >= 1947) AND (year <= 2100)))` |
| `reporter_citation_pkey` | primary key | `PRIMARY KEY (id)` |
| `uq_reporter_citation` | unique | `UNIQUE (series, year, court, page, judgment_id)` |

| Index | Size | Definition |
|---|---|---|
| `ix_reporter_citation_key` | 944 kB | `btree (series, year, court, page)` |
| `reporter_citation_pkey` | 1,008 kB | `btree (id)` |
| `uq_reporter_citation` | 1.3 MB | `btree (series, year, court, page, judgment_id)` |

<a id="table-revision-archive-batch"></a>
#### `revision_archive_batch`

Restore-tested archive dumps used before pruning superseded derived revisions.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | uuid | not null | `gen_random_uuid()` |  |
| `archive_file` | text | not null |  |  |
| `archive_sha256` | character(64) | not null |  |  |
| `database_size_before` | bigint | not null |  |  |
| `selected_at` | timestamp with time zone | not null | `now()` |  |
| `pruned_at` | timestamp with time zone |  |  |  |
| `detail` | jsonb | not null | `'{}'::jsonb` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `revision_archive_batch_archive_sha256_check` | check | `CHECK ((archive_sha256 ~ '^[0-9a-f]{64}$'::text))` |
| `revision_archive_batch_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `revision_archive_batch_pkey` | 16 kB | `btree (id)` |

<a id="table-schema-migration"></a>
#### `schema_migration`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `version` | text | not null |  |  |
| `sha256` | character(64) | not null |  |  |
| `applied_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `schema_migration_pkey` | primary key | `PRIMARY KEY (version)` |

| Index | Size | Definition |
|---|---|---|
| `schema_migration_pkey` | 16 kB | `btree (version)` |

<a id="table-segmentation-boundary-adjudication"></a>
#### `segmentation_boundary_adjudication`

Append-only legal/technical review of a proposed multi-instrument boundary.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | uuid | not null | `gen_random_uuid()` |  |
| `candidate_id` | uuid | not null |  |  |
| `resolution` | text | not null |  |  |
| `review_basis` | text | not null |  |  |
| `method` | text | not null |  |  |
| `rationale` | text | not null |  |  |
| `evidence` | jsonb | not null |  |  |
| `supersedes_adjudication_id` | uuid |  |  |  |
| `decided_by` | text | not null |  |  |
| `decided_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `segmentation_boundary_adjudication_evidence_check` | check | `CHECK ((jsonb_typeof(evidence) = 'object'::text))` |
| `segmentation_boundary_adjudication_resolution_check` | check | `CHECK ((resolution = ANY (ARRAY['confirmed_split'::text, 'not_boundary'::text, 'embedded_reference'::text, 'needs_review'::text])))` |
| `segmentation_boundary_adjudication_review_basis_check` | check | `CHECK ((review_basis = ANY (ARRAY['machine_evidenced'::text, 'source_verified'::text, 'human_verified'::text])))` |
| `segmentation_boundary_adjudicat_supersedes_adjudication_id_fkey` | foreign key | `FOREIGN KEY (supersedes_adjudication_id) REFERENCES segmentation_boundary_adjudication(id) ON DELETE RESTRICT` |
| `segmentation_boundary_adjudication_candidate_id_fkey` | foreign key | `FOREIGN KEY (candidate_id) REFERENCES segmentation_boundary_candidate(id) ON DELETE RESTRICT` |
| `segmentation_boundary_adjudication_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `boundary_adjudication_head` | 16 kB | `btree (candidate_id) WHERE (supersedes_adjudication_id IS NULL)` |
| `segmentation_boundary_adjudication_pkey` | 16 kB | `btree (id)` |

<a id="table-segmentation-boundary-candidate"></a>
#### `segmentation_boundary_candidate`

Immutable, source-block-anchored proposal that one official PDF contains another legal instrument boundary.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | uuid | not null | `gen_random_uuid()` |  |
| `instrument_id` | uuid |  |  | The instrument active when the candidate was recorded; NULL once that revision is pruned (0106). The candidate is evidence about the observation's blocks and is never deleted with a derived tree. |
| `source_observation_id` | bigint | not null |  |  |
| `document_id` | bigint | not null |  |  |
| `start_block_id` | bigint | not null |  |  |
| `source_page` | integer | not null |  |  |
| `detected_title` | text | not null |  |  |
| `detected_kind` | text |  |  |  |
| `detected_year` | integer |  |  |  |
| `detected_number` | text |  |  |  |
| `confidence` | numeric(5,4) | not null |  |  |
| `method` | text | not null |  |  |
| `evidence` | jsonb | not null |  |  |
| `created_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `segmentation_boundary_candidate_confidence_check` | check | `CHECK (((confidence >= (0)::numeric) AND (confidence <= (1)::numeric)))` |
| `segmentation_boundary_candidate_evidence_check` | check | `CHECK ((jsonb_typeof(evidence) = 'object'::text))` |
| `segmentation_boundary_candidate_source_page_check` | check | `CHECK ((source_page > 0))` |
| `segmentation_boundary_candidate_document_id_fkey` | foreign key | `FOREIGN KEY (document_id) REFERENCES document(id) ON DELETE RESTRICT` |
| `segmentation_boundary_candidate_instrument_id_fkey` | foreign key | `FOREIGN KEY (instrument_id) REFERENCES instrument(id) ON DELETE RESTRICT` |
| `segmentation_boundary_candidate_source_observation_id_fkey` | foreign key | `FOREIGN KEY (source_observation_id) REFERENCES source_observation(id) ON DELETE RESTRICT` |
| `segmentation_boundary_candidate_start_block_id_fkey` | foreign key | `FOREIGN KEY (start_block_id) REFERENCES text_block(id) ON DELETE RESTRICT` |
| `segmentation_boundary_candidate_pkey` | primary key | `PRIMARY KEY (id)` |
| `segmentation_boundary_candida_instrument_id_start_block_id__key` | unique | `UNIQUE (instrument_id, start_block_id, method)` |

| Index | Size | Definition |
|---|---|---|
| `boundary_candidate_instrument` | 16 kB | `btree (instrument_id)` |
| `boundary_candidate_observation` | 32 kB | `btree (source_observation_id, source_page)` |
| `segmentation_boundary_candida_instrument_id_start_block_id__key` | 40 kB | `btree (instrument_id, start_block_id, method)` |
| `segmentation_boundary_candidate_pkey` | 32 kB | `btree (id)` |

<a id="table-segmentation-curation-patch"></a>
#### `segmentation_curation_patch`

Append-only corrections applied to a derived parser input, never to text_block. Every correction has an official-PDF page locator and evidence.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | uuid | not null | `gen_random_uuid()` |  |
| `source_observation_id` | bigint | not null |  |  |
| `operation` | text | not null | `'replace_once'::text` |  |
| `page_no` | integer | not null |  |  |
| `match_text` | text | not null |  |  |
| `before_text` | text | not null |  |  |
| `after_text` | text | not null |  |  |
| `evidence` | jsonb | not null |  |  |
| `review_state` | text | not null |  | source_verified means directly checked against the official PDF page; it does not imply human publication approval. |
| `created_by` | text | not null |  |  |
| `created_at` | timestamp with time zone | not null | `now()` |  |
| `retired_at` | timestamp with time zone |  |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `segmentation_curation_patch_after_text_check` | check | `CHECK ((length(after_text) > 0))` |
| `segmentation_curation_patch_before_text_check` | check | `CHECK ((length(before_text) > 0))` |
| `segmentation_curation_patch_evidence_check` | check | `CHECK ((jsonb_typeof(evidence) = 'object'::text))` |
| `segmentation_curation_patch_match_text_check` | check | `CHECK ((length(match_text) >= 12))` |
| `segmentation_curation_patch_operation_check` | check | `CHECK ((operation = 'replace_once'::text))` |
| `segmentation_curation_patch_page_no_check` | check | `CHECK ((page_no > 0))` |
| `segmentation_curation_patch_review_state_check` | check | `CHECK ((review_state = ANY (ARRAY['proposed'::text, 'source_verified'::text, 'human_verified'::text, 'rejected'::text])))` |
| `segmentation_curation_patch_source_observation_id_fkey` | foreign key | `FOREIGN KEY (source_observation_id) REFERENCES source_observation(id) ON DELETE RESTRICT` |
| `segmentation_curation_patch_pkey` | primary key | `PRIMARY KEY (id)` |
| `segmentation_curation_patch_source_observation_id_page_no_m_key` | unique | `UNIQUE (source_observation_id, page_no, match_text, before_text)` |

| Index | Size | Definition |
|---|---|---|
| `segmentation_curation_patch_pkey` | 5.5 MB | `btree (id)` |
| `segmentation_curation_patch_source_observation_id_page_no_m_key` | 45.1 MB | `btree (source_observation_id, page_no, match_text, before_text)` |
| `segmentation_patch_active_observation` | 1.9 MB | `btree (source_observation_id, page_no) WHERE ((retired_at IS NULL) AND (review_state = ANY (ARRAY['source_verified'::text, 'human_verified'::text])))` |

<a id="table-segmentation-profile-pin"></a>
#### `segmentation_profile_pin`

Append-only: which segmentation profile a source observation is parsed with. Absent or 'default' = the default parser. Non-default pins are refused for observations with a released instrument. See docs/SEGMENTATION-PROFILES.md.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `source_observation_id` | bigint | not null |  |  |
| `profile` | text | not null |  |  |
| `reason` | text | not null |  |  |
| `evidence` | jsonb | not null | `'{}'::jsonb` |  |
| `pinned_by` | text | not null |  |  |
| `pinned_at` | timestamp with time zone | not null | `now()` |  |
| `supersedes_id` | bigint |  |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `segmentation_profile_pin_evidence_check` | check | `CHECK ((jsonb_typeof(evidence) = 'object'::text))` |
| `segmentation_profile_pin_pinned_by_check` | check | `CHECK ((btrim(pinned_by) <> ''::text))` |
| `segmentation_profile_pin_profile_check` | check | `CHECK ((profile = ANY (ARRAY['default'::text, 'unreleased-v1'::text, 'unreleased-v2'::text, 'unreleased-v3'::text, 'unreleased-v4'::text, 'unreleased-v5'::text, 'notification-v1'::text])))` |
| `segmentation_profile_pin_reason_check` | check | `CHECK ((btrim(reason) <> ''::text))` |
| `segmentation_profile_pin_source_observation_id_fkey` | foreign key | `FOREIGN KEY (source_observation_id) REFERENCES source_observation(id) ON DELETE RESTRICT` |
| `segmentation_profile_pin_supersedes_id_fkey` | foreign key | `FOREIGN KEY (supersedes_id) REFERENCES segmentation_profile_pin(id) ON DELETE RESTRICT` |
| `segmentation_profile_pin_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `segmentation_profile_pin_observation` | 80 kB | `btree (source_observation_id, pinned_at DESC, id DESC)` |
| `segmentation_profile_pin_pkey` | 56 kB | `btree (id)` |

| Trigger | Definition |
|---|---|
| `segmentation_profile_pin_guard` | `CREATE TRIGGER segmentation_profile_pin_guard BEFORE INSERT OR DELETE OR UPDATE ON public.segmentation_profile_pin FOR EACH ROW EXECUTE FUNCTION segmentation_profile_pin_guard()` |

<a id="table-segmentation-run"></a>
#### `segmentation_run`

Doc 02 §5/§8. Table-of-contents agreement is the acceptance test for segmentation.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `document_id` | bigint | not null |  |  |
| `instrument_id` | uuid |  |  |  |
| `segmenter` | text | not null |  |  |
| `outcome` | text | not null |  |  |
| `reason` | text |  |  |  |
| `provisions` | integer | not null | `0` |  |
| `sections` | integer | not null | `0` |  |
| `max_depth` | integer | not null | `0` |  |
| `body_starts_page` | integer |  |  |  |
| `toc_found` | boolean | not null | `false` |  |
| `toc_entries` | integer |  |  |  |
| `toc_matched` | integer |  |  |  |
| `toc_missing` | integer |  |  |  |
| `toc_extra` | integer |  |  |  |
| `toc_agreement` | numeric(6,4) |  |  |  |
| `detail` | jsonb | not null | `'{}'::jsonb` |  |
| `duration_ms` | integer |  |  |  |
| `run_at` | timestamp with time zone | not null | `now()` |  |
| `source_observation_id` | bigint | not null |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `segmentation_run_document_id_fkey` | foreign key | `FOREIGN KEY (document_id) REFERENCES document(id) ON DELETE CASCADE` |
| `segmentation_run_instrument_id_fkey` | foreign key | `FOREIGN KEY (instrument_id) REFERENCES instrument(id) ON DELETE SET NULL` |
| `segmentation_run_source_observation_id_fkey` | foreign key | `FOREIGN KEY (source_observation_id) REFERENCES source_observation(id) ON DELETE RESTRICT` |
| `segmentation_run_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `segmentation_run_bad` | 216 kB | `btree (outcome, toc_agreement) WHERE ((outcome <> 'segmented'::text) OR (toc_agreement < 0.95))` |
| `segmentation_run_doc` | 2.4 MB | `btree (document_id, run_at DESC)` |
| `segmentation_run_instrument` | 760 kB | `btree (instrument_id) WHERE (instrument_id IS NOT NULL)` |
| `segmentation_run_observation` | 2.4 MB | `btree (source_observation_id, run_at DESC)` |
| `segmentation_run_pkey` | 1.6 MB | `btree (id)` |

<a id="table-segmentation-structural-adjudication"></a>
#### `segmentation_structural_adjudication`

Append-only decision event; machine evidence is named separately from source/human verification.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | uuid | not null | `gen_random_uuid()` |  |
| `candidate_id` | uuid | not null |  |  |
| `resolution` | text | not null |  |  |
| `review_basis` | text | not null |  |  |
| `method` | text | not null |  |  |
| `rationale` | text | not null |  |  |
| `evidence` | jsonb | not null |  |  |
| `supersedes_adjudication_id` | uuid |  |  |  |
| `decided_by` | text | not null |  |  |
| `decided_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `segmentation_structural_adjudication_evidence_check` | check | `CHECK ((jsonb_typeof(evidence) = 'object'::text))` |
| `segmentation_structural_adjudication_resolution_check` | check | `CHECK ((resolution = ANY (ARRAY['accept_non_citable'::text, 'restore_citable'::text, 'reparent'::text, 'split_instrument'::text, 'reject_candidate'::text])))` |
| `segmentation_structural_adjudication_review_basis_check` | check | `CHECK ((review_basis = ANY (ARRAY['machine_evidenced'::text, 'source_verified'::text, 'human_verified'::text])))` |
| `segmentation_structural_adjudic_supersedes_adjudication_id_fkey` | foreign key | `FOREIGN KEY (supersedes_adjudication_id) REFERENCES segmentation_structural_adjudication(id) ON DELETE RESTRICT` |
| `segmentation_structural_adjudication_candidate_id_fkey` | foreign key | `FOREIGN KEY (candidate_id) REFERENCES segmentation_structural_candidate(id) ON DELETE RESTRICT` |
| `segmentation_structural_adjudication_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `segmentation_structural_adjudication_pkey` | 152 kB | `btree (id)` |
| `structural_adjudication_head` | 144 kB | `btree (candidate_id) WHERE (supersedes_adjudication_id IS NULL)` |

<a id="table-segmentation-structural-candidate"></a>
#### `segmentation_structural_candidate`

Immutable parser proposal for an S7 collision, anchored to both source blocks and one tree revision.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | uuid | not null | `gen_random_uuid()` |  |
| `instrument_id` | uuid | not null |  |  |
| `source_observation_id` | bigint | not null |  |  |
| `document_id` | bigint | not null |  |  |
| `candidate_provision_id` | uuid | not null |  |  |
| `canonical_provision_id` | uuid | not null |  |  |
| `parent_provision_id` | uuid |  |  |  |
| `decision_kind` | text | not null |  |  |
| `original_kind` | provision_kind | not null |  |  |
| `printed_label` | text | not null |  |  |
| `source_block_id` | bigint | not null |  |  |
| `source_page` | integer | not null |  |  |
| `canonical_source_block_id` | bigint | not null |  |  |
| `canonical_source_page` | integer | not null |  |  |
| `proposed_resolution` | text | not null |  |  |
| `segmenter` | text | not null |  |  |
| `evidence` | jsonb | not null |  |  |
| `created_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `segmentation_structural_candidate_canonical_source_page_check` | check | `CHECK ((canonical_source_page > 0))` |
| `segmentation_structural_candidate_check` | check | `CHECK ((candidate_provision_id <> canonical_provision_id))` |
| `segmentation_structural_candidate_decision_kind_check` | check | `CHECK ((decision_kind = 'repeated_sibling_label'::text))` |
| `segmentation_structural_candidate_evidence_check` | check | `CHECK ((jsonb_typeof(evidence) = 'object'::text))` |
| `segmentation_structural_candidate_proposed_resolution_check` | check | `CHECK ((proposed_resolution = ANY (ARRAY['retype_non_citable'::text, 'restore_citable'::text, 'reparent'::text, 'split_instrument'::text])))` |
| `segmentation_structural_candidate_source_page_check` | check | `CHECK ((source_page > 0))` |
| `segmentation_structural_candidat_canonical_source_block_id_fkey` | foreign key | `FOREIGN KEY (canonical_source_block_id) REFERENCES text_block(id) ON DELETE RESTRICT` |
| `segmentation_structural_candidate_candidate_provision_id_fkey` | foreign key | `FOREIGN KEY (candidate_provision_id) REFERENCES provision(id) ON DELETE RESTRICT` |
| `segmentation_structural_candidate_canonical_provision_id_fkey` | foreign key | `FOREIGN KEY (canonical_provision_id) REFERENCES provision(id) ON DELETE RESTRICT` |
| `segmentation_structural_candidate_document_id_fkey` | foreign key | `FOREIGN KEY (document_id) REFERENCES document(id) ON DELETE RESTRICT` |
| `segmentation_structural_candidate_instrument_id_fkey` | foreign key | `FOREIGN KEY (instrument_id) REFERENCES instrument(id) ON DELETE RESTRICT` |
| `segmentation_structural_candidate_parent_provision_id_fkey` | foreign key | `FOREIGN KEY (parent_provision_id) REFERENCES provision(id) ON DELETE RESTRICT` |
| `segmentation_structural_candidate_source_block_id_fkey` | foreign key | `FOREIGN KEY (source_block_id) REFERENCES text_block(id) ON DELETE RESTRICT` |
| `segmentation_structural_candidate_source_observation_id_fkey` | foreign key | `FOREIGN KEY (source_observation_id) REFERENCES source_observation(id) ON DELETE RESTRICT` |
| `segmentation_structural_candidate_pkey` | primary key | `PRIMARY KEY (id)` |
| `segmentation_structural_candi_instrument_id_candidate_provi_key` | unique | `UNIQUE (instrument_id, candidate_provision_id, decision_kind)` |

| Index | Size | Definition |
|---|---|---|
| `segmentation_structural_candi_instrument_id_candidate_provi_key` | 464 kB | `btree (instrument_id, candidate_provision_id, decision_kind)` |
| `segmentation_structural_candidate_pkey` | 176 kB | `btree (id)` |
| `structural_candidate_candidate_provision` | 176 kB | `btree (candidate_provision_id)` |
| `structural_candidate_canonical_provision` | 152 kB | `btree (canonical_provision_id)` |
| `structural_candidate_instrument` | 96 kB | `btree (instrument_id)` |
| `structural_candidate_observation` | 104 kB | `btree (source_observation_id, created_at DESC)` |
| `structural_candidate_parent_provision` | 48 kB | `btree (parent_provision_id) WHERE (parent_provision_id IS NOT NULL)` |

<a id="table-sensitive-category"></a>
#### `sensitive_category`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `code` | text | not null |  |  |
| `name` | text | not null |  |  |
| `basis_kind` | text | not null |  |  |
| `basis_note` | text | not null |  |  |
| `recorded_by` | text | not null |  |  |
| `recorded_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `sensitive_category_basis_kind_check` | check | `CHECK ((basis_kind = ANY (ARRAY['statute'::text, 'follows_statute'::text, 'product_policy'::text])))` |
| `sensitive_category_code_check` | check | `CHECK ((code = ANY (ARRAY['sexual_offence'::text, 'minor'::text, 'family'::text, 'medical'::text])))` |
| `sensitive_category_pkey` | primary key | `PRIMARY KEY (code)` |

| Index | Size | Definition |
|---|---|---|
| `sensitive_category_pkey` | 16 kB | `btree (code)` |

<a id="table-sensitive-category-rule"></a>
#### `sensitive_category_rule`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `category` | text | not null |  |  |
| `kind` | text | not null |  |  |
| `pattern` | text | not null |  |  |
| `labels` | text[] |  |  |  |
| `note` | text |  |  |  |
| `recorded_by` | text | not null |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `ck_rule_labels` | check | `CHECK (((kind = 'law_cited'::text) OR (labels IS NULL)))` |
| `sensitive_category_rule_kind_check` | check | `CHECK ((kind = ANY (ARRAY['law_cited'::text, 'header_words'::text, 'body_words'::text])))` |
| `sensitive_category_rule_category_fkey` | foreign key | `FOREIGN KEY (category) REFERENCES sensitive_category(code)` |
| `sensitive_category_rule_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `sensitive_category_rule_pkey` | 16 kB | `btree (id)` |

<a id="table-sensitive-category-source"></a>
#### `sensitive_category_source`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `category` | text | not null |  |  |
| `role` | text | not null |  |  |
| `source_observation_id` | bigint | not null |  |  |
| `source_expression_ordinal` | integer | not null |  |  |
| `source_unit` | text | not null |  |  |
| `source_quote` | text | not null |  |  |
| `recorded_by` | text | not null |  |  |
| `recorded_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `sensitive_category_source_role_check` | check | `CHECK ((role = ANY (ARRAY['protects'::text, 'exempts'::text])))` |
| `sensitive_category_source_category_fkey` | foreign key | `FOREIGN KEY (category) REFERENCES sensitive_category(code)` |
| `sensitive_category_source_source_observation_id_fkey` | foreign key | `FOREIGN KEY (source_observation_id) REFERENCES source_observation(id)` |
| `sensitive_category_source_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `sensitive_category_source_pkey` | 16 kB | `btree (id)` |

<a id="table-situation-label"></a>
#### `situation_label`

D-391: the situation judge's label per exact judge input, kept once read so a question gets the same judgments

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `input_sha256` | character(64) | not null |  |  |
| `prompt_sha256` | character(64) | not null |  |  |
| `judge_model` | text | not null |  |  |
| `judgment_id` | uuid | not null |  |  |
| `label` | text | not null |  |  |
| `read_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `situation_label_input_sha256_check` | check | `CHECK ((input_sha256 ~ '^[0-9a-f]{64}$'::text))` |
| `situation_label_judge_model_check` | check | `CHECK ((judge_model <> ''::text))` |
| `situation_label_label_check` | check | `CHECK ((label = ANY (ARRAY['same_situation'::text, 'related'::text, 'unrelated'::text])))` |
| `situation_label_prompt_sha256_check` | check | `CHECK ((prompt_sha256 ~ '^[0-9a-f]{64}$'::text))` |
| `situation_label_pkey` | primary key | `PRIMARY KEY (input_sha256)` |

| Index | Size | Definition |
|---|---|---|
| `situation_label_judgment` | 40 kB | `btree (judgment_id)` |
| `situation_label_pkey` | 80 kB | `btree (input_sha256)` |

| Trigger | Definition |
|---|---|
| `situation_label_append_only` | `CREATE TRIGGER situation_label_append_only BEFORE DELETE OR UPDATE ON public.situation_label FOR EACH ROW EXECUTE FUNCTION generation_record_append_only()` |

| Policy | Command | Roles | Using | With check |
|---|---|---|---|---|
| `api_adds` | INSERT | nizam_api |  | true |
| `api_reads` | SELECT | nizam_api | true |  |

<a id="table-source-incompleteness"></a>
#### `source_incompleteness`

Append-only record that a LANDED source is a partial copy of its statute, with the complete copy that supersedes it or the dated attempts that failed to obtain one. Nothing is deleted: the truncated document, its blocks and its tree all remain.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `source_observation_id` | bigint | not null |  |  |
| `document_id` | bigint | not null |  |  |
| `resolution` | text | not null |  |  |
| `complete_document_id` | bigint |  |  |  |
| `body_stops_at` | text | not null |  |  |
| `promised_top` | text | not null |  |  |
| `observed` | text | not null |  |  |
| `attempts_considered` | integer | not null |  |  |
| `first_attempt_at` | timestamp with time zone | not null |  |  |
| `last_attempt_at` | timestamp with time zone | not null |  |  |
| `observed_error` | text | not null |  |  |
| `evidence` | jsonb | not null |  |  |
| `asserted_by` | text | not null |  |  |
| `asserted_at` | timestamp with time zone | not null | `now()` |  |
| `supersedes_id` | bigint |  |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `source_incompleteness_asserted_by_check` | check | `CHECK ((btrim(asserted_by) <> ''::text))` |
| `source_incompleteness_attempts_considered_check` | check | `CHECK ((attempts_considered >= 1))` |
| `source_incompleteness_body_stops_at_check` | check | `CHECK ((btrim(body_stops_at) <> ''::text))` |
| `source_incompleteness_check` | check | `CHECK ((last_attempt_at >= first_attempt_at))` |
| `source_incompleteness_check1` | check | `CHECK ((document_id <> complete_document_id))` |
| `source_incompleteness_check2` | check | `CHECK (((resolution = 'superseded_by_complete_copy'::text) = (complete_document_id IS NOT NULL)))` |
| `source_incompleteness_evidence_check` | check | `CHECK ((jsonb_typeof(evidence) = 'object'::text))` |
| `source_incompleteness_evidence_check1` | check | `CHECK ((evidence ? 'reviewer_type'::text))` |
| `source_incompleteness_evidence_check2` | check | `CHECK ((evidence ? 'attempt_ids'::text))` |
| `source_incompleteness_observed_check` | check | `CHECK ((btrim(observed) <> ''::text))` |
| `source_incompleteness_observed_error_check` | check | `CHECK ((btrim(observed_error) <> ''::text))` |
| `source_incompleteness_promised_top_check` | check | `CHECK ((btrim(promised_top) <> ''::text))` |
| `source_incompleteness_resolution_check` | check | `CHECK ((resolution = ANY (ARRAY['superseded_by_complete_copy'::text, 'no_complete_copy_acquired'::text])))` |
| `source_incompleteness_complete_document_id_fkey` | foreign key | `FOREIGN KEY (complete_document_id) REFERENCES document(id) ON DELETE RESTRICT` |
| `source_incompleteness_document_id_fkey` | foreign key | `FOREIGN KEY (document_id) REFERENCES document(id) ON DELETE RESTRICT` |
| `source_incompleteness_source_observation_id_fkey` | foreign key | `FOREIGN KEY (source_observation_id) REFERENCES source_observation(id) ON DELETE RESTRICT` |
| `source_incompleteness_supersedes_id_fkey` | foreign key | `FOREIGN KEY (supersedes_id) REFERENCES source_incompleteness(id) ON DELETE RESTRICT` |
| `source_incompleteness_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `source_incompleteness_chain` | 16 kB | `btree (supersedes_id) WHERE (supersedes_id IS NOT NULL)` |
| `source_incompleteness_complete` | 16 kB | `btree (complete_document_id) WHERE (complete_document_id IS NOT NULL)` |
| `source_incompleteness_document` | 16 kB | `btree (document_id, asserted_at DESC, id DESC)` |
| `source_incompleteness_observation` | 16 kB | `btree (source_observation_id, asserted_at DESC, id DESC)` |
| `source_incompleteness_pkey` | 16 kB | `btree (id)` |

| Trigger | Definition |
|---|---|
| `source_incompleteness_guard` | `CREATE TRIGGER source_incompleteness_guard BEFORE INSERT ON public.source_incompleteness FOR EACH ROW EXECUTE FUNCTION check_source_incompleteness()` |

<a id="table-source-non-authoritative-copy"></a>
#### `source_non_authoritative_copy`

Append-only: a landed observation's document is not authoritative text -- an unofficial translation, or a Bill whose enacted text is held -- and names the authoritative document, on a cited owner decision. One record per observation. instrument.duplicate_of is derived from it after every replay by tools/apply_source_non_authoritative_copy.py. Migration 0065.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `source_observation_id` | bigint | not null |  |  |
| `document_id` | bigint | not null |  |  |
| `kind` | text | not null |  |  |
| `authoritative_document_id` | bigint | not null |  |  |
| `observed` | text | not null |  |  |
| `owner_decision` | jsonb | not null |  |  |
| `evidence` | jsonb | not null |  |  |
| `recorded_by` | text | not null |  |  |
| `recorded_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `source_non_authoritative_copy_check` | check | `CHECK ((document_id <> authoritative_document_id))` |
| `source_non_authoritative_copy_check1` | check | `CHECK ((NOT ((evidence ->> 'finding'::text) IS DISTINCT FROM kind)))` |
| `source_non_authoritative_copy_evidence_check` | check | `CHECK (COALESCE(((jsonb_typeof(evidence) = 'object'::text) AND ((evidence ->> 'copy_sha256'::text) ~ '^[0-9a-f]{64}$'::text) AND ((evidence ->> 'authoritative_sha256'::text) ~ '^[0-9a-f]{64}$'::text) AND (btrim((evidence ->> 'basis'::text)) <> ''::text) AND (btrim((evidence ->> 'reviewer_type'::text)) <> ''::text) AND ((evidence ->> 'export_sha256'::text) ~ '^[0-9a-f]{64}$'::text)), false))` |
| `source_non_authoritative_copy_kind_check` | check | `CHECK ((kind = ANY (ARRAY['unofficial_translation'::text, 'bill_superseded_by_enactment'::text])))` |
| `source_non_authoritative_copy_observed_check` | check | `CHECK ((btrim(observed) <> ''::text))` |
| `source_non_authoritative_copy_owner_decision_check` | check | `CHECK (COALESCE(((jsonb_typeof(owner_decision) = 'object'::text) AND (owner_decision ?& ARRAY['export'::text, 'document_id'::text, 'question_id'::text, 'choice'::text]) AND (jsonb_typeof((owner_decision -> 'export'::text)) = 'string'::text) AND ((owner_decision ->> 'export'::text) ~~ '%.json'::text) AND (jsonb_typeof((owner_decision -> 'document_id'::text)) = 'number'::text) AND ((owner_decision ->> 'document_id'::text) ~ '^[1-9][0-9]{0,17}$'::text) AND (jsonb_typeof((owner_decision -> 'question_id'::text)) = 'string'::text) AND ((owner_decision ->> 'question_id'::text) ~ '^q[0-9]+$'::text) AND (jsonb_typeof((owner_decision -> 'choice'::text)) = 'string'::text) AND (btrim((owner_decision ->> 'choice'::text)) <> ''::text)), false))` |
| `source_non_authoritative_copy_recorded_by_check` | check | `CHECK ((btrim(recorded_by) <> ''::text))` |
| `source_non_authoritative_copy_authoritative_document_id_fkey` | foreign key | `FOREIGN KEY (authoritative_document_id) REFERENCES document(id) ON DELETE RESTRICT` |
| `source_non_authoritative_copy_document_id_fkey` | foreign key | `FOREIGN KEY (document_id) REFERENCES document(id) ON DELETE RESTRICT` |
| `source_non_authoritative_copy_source_observation_id_fkey` | foreign key | `FOREIGN KEY (source_observation_id) REFERENCES source_observation(id) ON DELETE RESTRICT` |
| `source_non_authoritative_copy_pkey` | primary key | `PRIMARY KEY (id)` |
| `source_non_authoritative_copy_source_observation_id_key` | unique | `UNIQUE (source_observation_id)` |

| Index | Size | Definition |
|---|---|---|
| `source_non_authoritative_copy_authoritative` | 16 kB | `btree (authoritative_document_id)` |
| `source_non_authoritative_copy_document` | 16 kB | `btree (document_id)` |
| `source_non_authoritative_copy_pkey` | 16 kB | `btree (id)` |
| `source_non_authoritative_copy_source_observation_id_key` | 16 kB | `btree (source_observation_id)` |

| Trigger | Definition |
|---|---|
| `source_non_authoritative_copy_guard` | `CREATE TRIGGER source_non_authoritative_copy_guard BEFORE INSERT OR DELETE OR UPDATE ON public.source_non_authoritative_copy FOR EACH ROW EXECUTE FUNCTION check_source_non_authoritative_copy()` |
| `source_non_authoritative_copy_no_truncate` | `CREATE TRIGGER source_non_authoritative_copy_no_truncate BEFORE TRUNCATE ON public.source_non_authoritative_copy FOR EACH STATEMENT EXECUTE FUNCTION check_source_non_authoritative_copy()` |

<a id="table-source-not-law"></a>
#### `source_not_law`

Append-only: a landed observation that is not law (a draft for consultation, a regulator circular, a press release), with the printed words that show it and their block. The latest row per observation stands; v_release_instrument leaves out instruments of observations whose standing row is excluded. Migration 0116, D-113.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `source_observation_id` | bigint | not null |  |  |
| `document_id` | bigint | not null |  |  |
| `kind` | text | not null |  |  |
| `assertion` | text | not null |  |  |
| `quote` | text |  |  |  |
| `source_block_id` | bigint |  |  |  |
| `source_page` | integer |  |  |  |
| `method` | text | not null |  |  |
| `evidence` | jsonb | not null |  |  |
| `recorded_by` | text | not null |  |  |
| `recorded_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `source_not_law_assertion_check` | check | `CHECK ((assertion = ANY (ARRAY['excluded'::text, 'withdrawn'::text])))` |
| `source_not_law_check` | check | `CHECK (((assertion = 'withdrawn'::text) OR (btrim(COALESCE(quote, ''::text)) <> ''::text)))` |
| `source_not_law_check1` | check | `CHECK (((assertion = 'withdrawn'::text) OR (source_block_id IS NOT NULL)))` |
| `source_not_law_evidence_check` | check | `CHECK ((jsonb_typeof(evidence) = 'object'::text))` |
| `source_not_law_kind_check` | check | `CHECK ((kind = ANY (ARRAY['draft_for_consultation'::text, 'regulator_circular'::text, 'press_release'::text])))` |
| `source_not_law_method_check` | check | `CHECK ((btrim(method) <> ''::text))` |
| `source_not_law_recorded_by_check` | check | `CHECK ((btrim(recorded_by) <> ''::text))` |
| `source_not_law_document_id_fkey` | foreign key | `FOREIGN KEY (document_id) REFERENCES document(id) ON DELETE RESTRICT` |
| `source_not_law_source_block_id_fkey` | foreign key | `FOREIGN KEY (source_block_id) REFERENCES text_block(id) ON DELETE RESTRICT` |
| `source_not_law_source_observation_id_fkey` | foreign key | `FOREIGN KEY (source_observation_id) REFERENCES source_observation(id) ON DELETE RESTRICT` |
| `source_not_law_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `source_not_law_observation` | 16 kB | `btree (source_observation_id, recorded_at DESC, id DESC)` |
| `source_not_law_pkey` | 16 kB | `btree (id)` |

<a id="table-source-observation"></a>
#### `source_observation`

Doc 02 §3.1. What a portal exposed at a point in time. Observation key, not legal identity.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `source_id` | text | not null |  |  |
| `canonical_url` | text |  |  |  |
| `referring_url` | text |  |  |  |
| `discovered_at` | timestamp with time zone |  |  |  |
| `fetched_at` | timestamp with time zone |  |  |  |
| `http_status` | integer |  |  |  |
| `etag` | text |  |  |  |
| `last_modified` | text |  |  |  |
| `media_type` | text |  |  |  |
| `byte_length` | bigint |  |  |  |
| `sha256` | character(64) |  |  | Byte identity. Deduplicates byte-identical files without losing separate official observations. |
| `object_key` | text |  |  | raw/{source_id}/{sha256} in the blob store. Never overwritten (§3.1). |
| `scraper_version` | text |  |  |  |
| `source_metadata` | jsonb | not null | `'{}'::jsonb` |  |
| `outcome` | observation_outcome | not null |  |  |
| `error_code` | text |  |  |  |
| `ingested_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `landed_has_bytes` | check | `CHECK (((outcome <> 'landed'::observation_outcome) OR ((sha256 IS NOT NULL) AND (object_key IS NOT NULL))))` |
| `source_observation_byte_length_check` | check | `CHECK (((byte_length IS NULL) OR (byte_length >= 0)))` |
| `source_observation_sha256_check` | check | `CHECK (((sha256 IS NULL) OR (sha256 ~ '^[0-9a-f]{64}$'::text)))` |
| `source_observation_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `source_observation_failed` | 16 kB | `btree (source_id, outcome) WHERE (outcome <> 'landed'::observation_outcome)` |
| `source_observation_identity` | 2.6 MB | `btree (source_id, canonical_url, fetched_at, sha256) NULLS NOT DISTINCT` |
| `source_observation_metadata` | 4.7 MB | `gin (source_metadata)` |
| `source_observation_pkey` | 256 kB | `btree (id)` |
| `source_observation_sha256` | 992 kB | `btree (sha256) WHERE (sha256 IS NOT NULL)` |

<a id="table-source-same-text-copy"></a>
#### `source_same_text_copy`

Append-only: a landed observation's document prints the same legal text as a canonical document in a different file, differing only in page furniture, on a cited owner decision with the diff evidence. One record per observation. instrument.duplicate_of is derived from it after every replay by tools/apply_source_same_text_copy.py. Migration 0062.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `source_observation_id` | bigint | not null |  |  |
| `document_id` | bigint | not null |  |  |
| `canonical_document_id` | bigint | not null |  |  |
| `observed` | text | not null |  |  |
| `owner_decision` | jsonb | not null |  |  |
| `evidence` | jsonb | not null |  |  |
| `recorded_by` | text | not null |  |  |
| `recorded_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `source_same_text_copy_check` | check | `CHECK ((document_id <> canonical_document_id))` |
| `source_same_text_copy_evidence_check` | check | `CHECK (COALESCE(((jsonb_typeof(evidence) = 'object'::text) AND ((evidence ->> 'copy_sha256'::text) ~ '^[0-9a-f]{64}$'::text) AND ((evidence ->> 'canonical_sha256'::text) ~ '^[0-9a-f]{64}$'::text) AND ((evidence ->> 'copy_words'::text) ~ '^[0-9]+$'::text) AND ((evidence ->> 'canonical_words'::text) ~ '^[0-9]+$'::text) AND ((evidence ->> 'finding'::text) = 'page_furniture_only'::text) AND (btrim((evidence ->> 'diff_tool'::text)) <> ''::text) AND ((evidence ->> 'diff_tool_sha256'::text) ~ '^[0-9a-f]{64}$'::text) AND ((evidence ->> 'export_sha256'::text) ~ '^[0-9a-f]{64}$'::text) AND ((evidence ->> 'card_sha256'::text) ~ '^[0-9a-f]{64}$'::text)), false))` |
| `source_same_text_copy_observed_check` | check | `CHECK ((btrim(observed) <> ''::text))` |
| `source_same_text_copy_owner_decision_check` | check | `CHECK (COALESCE(((jsonb_typeof(owner_decision) = 'object'::text) AND (owner_decision ?& ARRAY['export'::text, 'document_id'::text, 'question_id'::text, 'choice'::text]) AND (jsonb_typeof((owner_decision -> 'export'::text)) = 'string'::text) AND ((owner_decision ->> 'export'::text) ~~ '%.json'::text) AND (jsonb_typeof((owner_decision -> 'document_id'::text)) = 'number'::text) AND ((owner_decision ->> 'document_id'::text) ~ '^[1-9][0-9]{0,17}$'::text) AND (jsonb_typeof((owner_decision -> 'question_id'::text)) = 'string'::text) AND ((owner_decision ->> 'question_id'::text) ~ '^q[0-9]+$'::text) AND (jsonb_typeof((owner_decision -> 'choice'::text)) = 'string'::text) AND (btrim((owner_decision ->> 'choice'::text)) <> ''::text)), false))` |
| `source_same_text_copy_recorded_by_check` | check | `CHECK ((btrim(recorded_by) <> ''::text))` |
| `source_same_text_copy_canonical_document_id_fkey` | foreign key | `FOREIGN KEY (canonical_document_id) REFERENCES document(id) ON DELETE RESTRICT` |
| `source_same_text_copy_document_id_fkey` | foreign key | `FOREIGN KEY (document_id) REFERENCES document(id) ON DELETE RESTRICT` |
| `source_same_text_copy_source_observation_id_fkey` | foreign key | `FOREIGN KEY (source_observation_id) REFERENCES source_observation(id) ON DELETE RESTRICT` |
| `source_same_text_copy_pkey` | primary key | `PRIMARY KEY (id)` |
| `source_same_text_copy_source_observation_id_key` | unique | `UNIQUE (source_observation_id)` |

| Index | Size | Definition |
|---|---|---|
| `source_same_text_copy_canonical` | 16 kB | `btree (canonical_document_id)` |
| `source_same_text_copy_document` | 16 kB | `btree (document_id)` |
| `source_same_text_copy_pkey` | 16 kB | `btree (id)` |
| `source_same_text_copy_source_observation_id_key` | 16 kB | `btree (source_observation_id)` |

| Trigger | Definition |
|---|---|
| `source_same_text_copy_guard` | `CREATE TRIGGER source_same_text_copy_guard BEFORE INSERT OR DELETE OR UPDATE ON public.source_same_text_copy FOR EACH ROW EXECUTE FUNCTION check_source_same_text_copy()` |
| `source_same_text_copy_no_truncate` | `CREATE TRIGGER source_same_text_copy_no_truncate BEFORE TRUNCATE ON public.source_same_text_copy FOR EACH STATEMENT EXECUTE FUNCTION check_source_same_text_copy()` |

<a id="table-statutory-repeal"></a>
#### `statutory_repeal`

Append-only: a released Act of the corpus repeals a whole named enactment the corpus holds (same jurisdiction, exact unique title and year, no qualifying words, no revival), with the clause verbatim. instrument.status and repealed_by_id are derived from it after every replay by tools/apply_statutory_repeals.py. Migration 0066.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `repealed_observation_id` | bigint | not null |  |  |
| `repealed_expression_ordinal` | smallint | not null |  |  |
| `repealing_observation_id` | bigint | not null |  |  |
| `repealing_expression_ordinal` | smallint | not null |  |  |
| `repealing_source_block_id` | bigint | not null |  |  |
| `repealing_relative_path` | text | not null |  |  |
| `clause_text` | text | not null |  |  |
| `matched_title` | text | not null |  |  |
| `matched_year` | smallint | not null |  |  |
| `repealed_on` | date |  |  |  |
| `repealed_on_basis` | text |  |  |  |
| `assertion` | text | not null |  |  |
| `method` | text | not null |  |  |
| `evidence` | jsonb | not null |  |  |
| `recorded_by` | text | not null |  |  |
| `recorded_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `statutory_repeal_assertion_check` | check | `CHECK ((assertion = ANY (ARRAY['repealed'::text, 'withdrawn'::text])))` |
| `statutory_repeal_check` | check | `CHECK (((repealed_observation_id <> repealing_observation_id) OR (repealed_expression_ordinal <> repealing_expression_ordinal)))` |
| `statutory_repeal_check1` | check | `CHECK (((repealed_on IS NULL) = (repealed_on_basis IS NULL)))` |
| `statutory_repeal_clause_text_check` | check | `CHECK ((btrim(clause_text) <> ''::text))` |
| `statutory_repeal_evidence_check` | check | `CHECK (COALESCE(((jsonb_typeof(evidence) = 'object'::text) AND (btrim((evidence ->> 'reviewer_type'::text)) <> ''::text)), false))` |
| `statutory_repeal_matched_title_check` | check | `CHECK ((btrim(matched_title) <> ''::text))` |
| `statutory_repeal_matched_year_check` | check | `CHECK (((matched_year >= 1800) AND (matched_year <= 2100)))` |
| `statutory_repeal_method_check` | check | `CHECK ((btrim(method) <> ''::text))` |
| `statutory_repeal_recorded_by_check` | check | `CHECK ((btrim(recorded_by) <> ''::text))` |
| `statutory_repeal_repealed_expression_ordinal_check` | check | `CHECK ((repealed_expression_ordinal >= 0))` |
| `statutory_repeal_repealed_on_basis_check` | check | `CHECK (((repealed_on_basis IS NULL) OR (btrim(repealed_on_basis) <> ''::text)))` |
| `statutory_repeal_repealing_expression_ordinal_check` | check | `CHECK ((repealing_expression_ordinal >= 0))` |
| `statutory_repeal_repealing_relative_path_check` | check | `CHECK ((btrim(repealing_relative_path) <> ''::text))` |
| `statutory_repeal_repealing_source_block_id_check` | check | `CHECK ((repealing_source_block_id > 0))` |
| `statutory_repeal_repealed_observation_id_fkey` | foreign key | `FOREIGN KEY (repealed_observation_id) REFERENCES source_observation(id) ON DELETE RESTRICT` |
| `statutory_repeal_repealing_observation_id_fkey` | foreign key | `FOREIGN KEY (repealing_observation_id) REFERENCES source_observation(id) ON DELETE RESTRICT` |
| `statutory_repeal_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `statutory_repeal_key` | 64 kB | `btree (repealed_observation_id, repealed_expression_ordinal, repealing_observation_id, repealing_expression_ordinal, repealing_relative_path, recorded_at DESC, id DESC)` |
| `statutory_repeal_pkey` | 32 kB | `btree (id)` |

| Trigger | Definition |
|---|---|
| `statutory_repeal_guard` | `CREATE TRIGGER statutory_repeal_guard BEFORE INSERT OR DELETE OR UPDATE ON public.statutory_repeal FOR EACH ROW EXECUTE FUNCTION check_statutory_repeal()` |
| `statutory_repeal_no_truncate` | `CREATE TRIGGER statutory_repeal_no_truncate BEFORE TRUNCATE ON public.statutory_repeal FOR EACH STATEMENT EXECUTE FUNCTION check_statutory_repeal()` |

<a id="table-taxonomy-version"></a>
#### `taxonomy_version`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `facet` | text | not null |  |  |
| `version` | integer | not null |  |  |
| `vocabulary` | jsonb | not null |  |  |
| `released_on` | date | not null |  |  |
| `rationale` | text | not null |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `taxonomy_version_version_check` | check | `CHECK ((version > 0))` |
| `taxonomy_version_pkey` | primary key | `PRIMARY KEY (facet, version)` |

| Index | Size | Definition |
|---|---|---|
| `taxonomy_version_pkey` | 16 kB | `btree (facet, version)` |

<a id="table-territorial-repeal"></a>
#### `territorial_repeal`

Append-only: a released Act repeals a federal-text law for one territory (its own province, or ICT where an ICT law says so), clause verbatim. Never sets instrument.status; v_instrument_currency turns it into territory_exits. Migration 0095.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `repealed_observation_id` | bigint | not null |  |  |
| `repealed_expression_ordinal` | smallint | not null |  |  |
| `repealing_observation_id` | bigint | not null |  |  |
| `repealing_expression_ordinal` | smallint | not null |  |  |
| `repealing_source_block_id` | bigint | not null |  |  |
| `repealing_relative_path` | text | not null |  |  |
| `territory` | text | not null |  |  |
| `clause_text` | text | not null |  |  |
| `matched_title` | text | not null |  |  |
| `matched_year` | smallint | not null |  |  |
| `repealed_on` | date |  |  |  |
| `repealed_on_basis` | text |  |  |  |
| `assertion` | text | not null |  |  |
| `method` | text | not null |  |  |
| `evidence` | jsonb | not null |  |  |
| `recorded_by` | text | not null |  |  |
| `recorded_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `territorial_repeal_assertion_check` | check | `CHECK ((assertion = ANY (ARRAY['repealed'::text, 'withdrawn'::text])))` |
| `territorial_repeal_check` | check | `CHECK (((repealed_observation_id <> repealing_observation_id) OR (repealed_expression_ordinal <> repealing_expression_ordinal)))` |
| `territorial_repeal_check1` | check | `CHECK (((repealed_on IS NULL) = (repealed_on_basis IS NULL)))` |
| `territorial_repeal_clause_text_check` | check | `CHECK ((btrim(clause_text) <> ''::text))` |
| `territorial_repeal_evidence_check` | check | `CHECK (COALESCE(((jsonb_typeof(evidence) = 'object'::text) AND (btrim((evidence ->> 'reviewer_type'::text)) <> ''::text)), false))` |
| `territorial_repeal_matched_title_check` | check | `CHECK ((btrim(matched_title) <> ''::text))` |
| `territorial_repeal_matched_year_check` | check | `CHECK (((matched_year >= 1800) AND (matched_year <= 2100)))` |
| `territorial_repeal_method_check` | check | `CHECK ((btrim(method) <> ''::text))` |
| `territorial_repeal_recorded_by_check` | check | `CHECK ((btrim(recorded_by) <> ''::text))` |
| `territorial_repeal_repealed_expression_ordinal_check` | check | `CHECK ((repealed_expression_ordinal >= 0))` |
| `territorial_repeal_repealed_on_basis_check` | check | `CHECK (((repealed_on_basis IS NULL) OR (btrim(repealed_on_basis) <> ''::text)))` |
| `territorial_repeal_repealing_expression_ordinal_check` | check | `CHECK ((repealing_expression_ordinal >= 0))` |
| `territorial_repeal_repealing_relative_path_check` | check | `CHECK ((btrim(repealing_relative_path) <> ''::text))` |
| `territorial_repeal_repealing_source_block_id_check` | check | `CHECK ((repealing_source_block_id > 0))` |
| `territorial_repeal_territory_check` | check | `CHECK ((territory = ANY (ARRAY['punjab'::text, 'sindh'::text, 'kp'::text, 'balochistan'::text, 'ict'::text])))` |
| `territorial_repeal_repealed_observation_id_fkey` | foreign key | `FOREIGN KEY (repealed_observation_id) REFERENCES source_observation(id) ON DELETE RESTRICT` |
| `territorial_repeal_repealing_observation_id_fkey` | foreign key | `FOREIGN KEY (repealing_observation_id) REFERENCES source_observation(id) ON DELETE RESTRICT` |
| `territorial_repeal_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `territorial_repeal_key` | 40 kB | `btree (repealed_observation_id, repealed_expression_ordinal, territory, repealing_observation_id, repealing_expression_ordinal, repealing_relative_path, recorded_at DESC, id DESC)` |
| `territorial_repeal_pkey` | 16 kB | `btree (id)` |

| Trigger | Definition |
|---|---|
| `territorial_repeal_guard` | `CREATE TRIGGER territorial_repeal_guard BEFORE INSERT OR DELETE OR UPDATE ON public.territorial_repeal FOR EACH ROW EXECUTE FUNCTION check_territorial_repeal()` |
| `territorial_repeal_no_truncate` | `CREATE TRIGGER territorial_repeal_no_truncate BEFORE TRUNCATE ON public.territorial_repeal FOR EACH STATEMENT EXECUTE FUNCTION check_territorial_repeal()` |

<a id="table-text-block"></a>
#### `text_block`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `document_id` | bigint | not null |  |  |
| `page_no` | integer | not null |  |  |
| `block_no` | integer | not null |  |  |
| `reading_order` | integer | not null |  |  |
| `x0` | numeric(9,3) | not null |  |  |
| `y0` | numeric(9,3) | not null |  |  |
| `x1` | numeric(9,3) | not null |  |  |
| `y1` | numeric(9,3) | not null |  |  |
| `text` | text | not null |  |  |
| `script` | text |  |  |  |
| `confidence` | numeric(4,3) |  |  |  |
| `inside_cropbox` | boolean | not null | `true` | true only when the complete block bbox lies inside the PDF crop box |

| Constraint | Kind | Definition |
|---|---|---|
| `text_block_confidence_check` | check | `CHECK (((confidence IS NULL) OR ((confidence >= (0)::numeric) AND (confidence <= (1)::numeric))))` |
| `text_block_document_id_page_no_fkey` | foreign key | `FOREIGN KEY (document_id, page_no) REFERENCES page(document_id, page_no) ON DELETE CASCADE` |
| `text_block_pkey` | primary key | `PRIMARY KEY (id)` |
| `text_block_document_id_reading_order_key` | unique | `UNIQUE (document_id, reading_order)` |

| Index | Size | Definition |
|---|---|---|
| `text_block_doc_page` | 87.5 MB | `btree (document_id, page_no, block_no)` |
| `text_block_document_id_reading_order_key` | 87.5 MB | `btree (document_id, reading_order)` |
| `text_block_pkey` | 62.3 MB | `btree (id)` |

<a id="table-toc-disposition-assertion"></a>
#### `toc_disposition_assertion`

Append-only rendered-source proof that a printed TOC entry denotes an omitted/repealed section; it survives tree revisions.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `source_observation_id` | bigint | not null |  |  |
| `expression_ordinal` | smallint | not null | `0` |  |
| `toc_entry_ordinal` | integer | not null |  | Ordinal at review time (audit evidence, not revision-stable identity); application matches immutable source block + printed label + heading. |
| `reviewed_toc_entry_id` | bigint | not null |  |  |
| `printed_label` | text | not null |  |  |
| `printed_heading` | text | not null |  |  |
| `disposition` | text | not null |  |  |
| `source_block_id` | bigint | not null |  |  |
| `source_page` | integer | not null |  |  |
| `render_artifact` | text | not null |  |  |
| `render_sha256` | character(64) | not null |  |  |
| `amending_instrument_id` | uuid |  |  |  |
| `amending_instrument_citation` | text |  |  |  |
| `evidence` | jsonb | not null |  |  |
| `reviewed_by` | text | not null |  |  |
| `reviewed_at` | timestamp with time zone | not null | `now()` |  |
| `supersedes_id` | bigint |  |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `toc_disposition_assertion_check` | check | `CHECK (((amending_instrument_id IS NULL) OR (amending_instrument_citation IS NOT NULL)))` |
| `toc_disposition_assertion_disposition_check` | check | `CHECK ((disposition = ANY (ARRAY['omitted'::text, 'repealed'::text])))` |
| `toc_disposition_assertion_evidence_check` | check | `CHECK ((jsonb_typeof(evidence) = 'object'::text))` |
| `toc_disposition_assertion_evidence_check1` | check | `CHECK ((evidence @> '{"visual_review": true}'::jsonb))` |
| `toc_disposition_assertion_evidence_check2` | check | `CHECK ((evidence ? 'reviewer_type'::text))` |
| `toc_disposition_assertion_expression_ordinal_check` | check | `CHECK ((expression_ordinal >= 0))` |
| `toc_disposition_assertion_printed_heading_check` | check | `CHECK ((btrim(printed_heading) <> ''::text))` |
| `toc_disposition_assertion_printed_label_check` | check | `CHECK ((btrim(printed_label) <> ''::text))` |
| `toc_disposition_assertion_render_artifact_check` | check | `CHECK ((btrim(render_artifact) <> ''::text))` |
| `toc_disposition_assertion_render_sha256_check` | check | `CHECK ((render_sha256 ~ '^[0-9a-f]{64}$'::text))` |
| `toc_disposition_assertion_reviewed_by_check` | check | `CHECK ((btrim(reviewed_by) <> ''::text))` |
| `toc_disposition_assertion_source_page_check` | check | `CHECK ((source_page > 0))` |
| `toc_disposition_assertion_toc_entry_ordinal_check` | check | `CHECK ((toc_entry_ordinal >= 0))` |
| `toc_disposition_assertion_amending_instrument_id_fkey` | foreign key | `FOREIGN KEY (amending_instrument_id) REFERENCES instrument(id) ON DELETE RESTRICT` |
| `toc_disposition_assertion_reviewed_toc_entry_id_fkey` | foreign key | `FOREIGN KEY (reviewed_toc_entry_id) REFERENCES instrument_toc_entry(id) ON DELETE RESTRICT` |
| `toc_disposition_assertion_source_block_id_fkey` | foreign key | `FOREIGN KEY (source_block_id) REFERENCES text_block(id) ON DELETE RESTRICT` |
| `toc_disposition_assertion_source_observation_id_fkey` | foreign key | `FOREIGN KEY (source_observation_id) REFERENCES source_observation(id) ON DELETE RESTRICT` |
| `toc_disposition_assertion_supersedes_id_fkey` | foreign key | `FOREIGN KEY (supersedes_id) REFERENCES toc_disposition_assertion(id) ON DELETE RESTRICT` |
| `toc_disposition_assertion_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `toc_disposition_assertion_entry` | 16 kB | `btree (reviewed_toc_entry_id)` |
| `toc_disposition_assertion_key` | 32 kB | `btree (source_observation_id, expression_ordinal, toc_entry_ordinal, reviewed_at DESC, id DESC)` |
| `toc_disposition_assertion_pkey` | 16 kB | `btree (id)` |
| `toc_disposition_assertion_source_identity` | 40 kB | `btree (source_observation_id, expression_ordinal, source_block_id, printed_label, reviewed_at DESC, id DESC)` |

| Trigger | Definition |
|---|---|
| `toc_disposition_assertion_guard` | `CREATE TRIGGER toc_disposition_assertion_guard BEFORE INSERT ON public.toc_disposition_assertion FOR EACH ROW EXECUTE FUNCTION check_toc_disposition_assertion()` |
| `toc_disposition_assertion_withdrawn_guard` | `CREATE TRIGGER toc_disposition_assertion_withdrawn_guard BEFORE INSERT ON public.toc_disposition_assertion FOR EACH ROW EXECUTE FUNCTION check_toc_disposition_not_withdrawn()` |

<a id="table-toc-disposition-withdrawal"></a>
#### `toc_disposition_withdrawal`

Append-only: a recorded toc_disposition_assertion that no longer applies, on a cited owner decision. The assertion stays on record; v_toc_disposition_assertion_latest drops its entry. Refused for a superseded assertion or an observation with a released instrument. Migration 0061.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | bigint | not null |  |  |
| `assertion_id` | bigint | not null |  |  |
| `reason` | text | not null |  |  |
| `owner_decision` | jsonb | not null |  |  |
| `evidence` | jsonb | not null |  |  |
| `withdrawn_by` | text | not null |  |  |
| `withdrawn_at` | timestamp with time zone | not null | `now()` |  |

| Constraint | Kind | Definition |
|---|---|---|
| `toc_disposition_withdrawal_evidence_check` | check | `CHECK (COALESCE(((jsonb_typeof(evidence) = 'object'::text) AND ((evidence ->> 'export_sha256'::text) ~ '^[0-9a-f]{64}$'::text) AND ((evidence ->> 'card_sha256'::text) ~ '^[0-9a-f]{64}$'::text)), false))` |
| `toc_disposition_withdrawal_owner_decision_check` | check | `CHECK (COALESCE(((jsonb_typeof(owner_decision) = 'object'::text) AND (owner_decision ?& ARRAY['export'::text, 'document_id'::text, 'question_id'::text, 'choice'::text]) AND (jsonb_typeof((owner_decision -> 'export'::text)) = 'string'::text) AND ((owner_decision ->> 'export'::text) ~~ '%.json'::text) AND (jsonb_typeof((owner_decision -> 'document_id'::text)) = 'number'::text) AND ((owner_decision ->> 'document_id'::text) ~ '^[1-9][0-9]{0,17}$'::text) AND (jsonb_typeof((owner_decision -> 'question_id'::text)) = 'string'::text) AND ((owner_decision ->> 'question_id'::text) ~ '^q[0-9]+$'::text) AND (jsonb_typeof((owner_decision -> 'choice'::text)) = 'string'::text) AND (btrim((owner_decision ->> 'choice'::text)) <> ''::text)), false))` |
| `toc_disposition_withdrawal_reason_check` | check | `CHECK ((btrim(reason) <> ''::text))` |
| `toc_disposition_withdrawal_withdrawn_by_check` | check | `CHECK ((btrim(withdrawn_by) <> ''::text))` |
| `toc_disposition_withdrawal_assertion_id_fkey` | foreign key | `FOREIGN KEY (assertion_id) REFERENCES toc_disposition_assertion(id) ON DELETE RESTRICT` |
| `toc_disposition_withdrawal_pkey` | primary key | `PRIMARY KEY (id)` |
| `toc_disposition_withdrawal_assertion_id_key` | unique | `UNIQUE (assertion_id)` |

| Index | Size | Definition |
|---|---|---|
| `toc_disposition_withdrawal_assertion_id_key` | 16 kB | `btree (assertion_id)` |
| `toc_disposition_withdrawal_pkey` | 16 kB | `btree (id)` |

| Trigger | Definition |
|---|---|
| `toc_disposition_withdrawal_guard` | `CREATE TRIGGER toc_disposition_withdrawal_guard BEFORE INSERT OR DELETE OR UPDATE ON public.toc_disposition_withdrawal FOR EACH ROW EXECUTE FUNCTION toc_disposition_withdrawal_guard()` |
| `toc_disposition_withdrawal_no_truncate` | `CREATE TRIGGER toc_disposition_withdrawal_no_truncate BEFORE TRUNCATE ON public.toc_disposition_withdrawal FOR EACH STATEMENT EXECUTE FUNCTION toc_disposition_withdrawal_guard()` |

<a id="table-toc-gap-adjudication"></a>
#### `toc_gap_adjudication`

Append-only, page-evidenced decision for an unresolved printed contents label; docs/02 §5 and §8.

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `id` | uuid | not null | `gen_random_uuid()` |  |
| `instrument_id` | uuid | not null |  |  |
| `document_id` | bigint | not null |  |  |
| `printed_label` | text | not null |  |  |
| `resolution` | text | not null |  |  |
| `source_page` | integer | not null |  |  |
| `evidence` | jsonb | not null |  |  |
| `rationale` | text | not null |  |  |
| `decided_by` | text | not null |  |  |
| `decided_at` | timestamp with time zone | not null | `now()` |  |
| `supersedes_id` | uuid |  |  |  |
| `toc_entry_id` | bigint |  |  | Exact printed contents entry; NULL only for a legacy latest-run missing label that lacked an entry row. |

| Constraint | Kind | Definition |
|---|---|---|
| `toc_gap_adjudication_check` | check | `CHECK (((resolution <> 'absent_in_source'::text) OR ((evidence @> '{"human_page_review": true}'::jsonb) AND (evidence ? 'render_artifact'::text)) OR ((evidence @> '{"assistant_page_review": true}'::jsonb) AND (evidence ? 'render_artifact'::text) AND (evidence ? 'render_sha256'::text) AND (evidence ? 'observed'::text))))` |
| `toc_gap_adjudication_check1` | check | `CHECK (((resolution <> 'parser_defect'::text) OR (evidence ? 'defect_class'::text)))` |
| `toc_gap_adjudication_check2` | check | `CHECK (((resolution <> 'found_elsewhere'::text) OR (evidence ? 'found_provision_id'::text)))` |
| `toc_gap_adjudication_check3` | check | `CHECK (((resolution <> 'other_instrument'::text) OR (evidence ? 'other_instrument_id'::text)))` |
| `toc_gap_adjudication_decided_by_check` | check | `CHECK ((btrim(decided_by) <> ''::text))` |
| `toc_gap_adjudication_evidence_check` | check | `CHECK ((jsonb_typeof(evidence) = 'object'::text))` |
| `toc_gap_adjudication_printed_label_check` | check | `CHECK ((btrim(printed_label) <> ''::text))` |
| `toc_gap_adjudication_rationale_check` | check | `CHECK ((btrim(rationale) <> ''::text))` |
| `toc_gap_adjudication_resolution_check` | check | `CHECK ((resolution = ANY (ARRAY['absent_in_source'::text, 'found_elsewhere'::text, 'parser_defect'::text, 'other_instrument'::text, 'source_incomplete'::text])))` |
| `toc_gap_adjudication_source_incomplete_evidence` | check | `CHECK (((resolution <> 'source_incomplete'::text) OR ((toc_entry_id IS NOT NULL) AND (evidence ? 'source_incompleteness_id'::text) AND ((evidence ->> 'source_incompleteness_id'::text) ~ '^[0-9]+$'::text) AND (((evidence @> '{"human_page_review": true}'::jsonb) AND (evidence ? 'render_artifact'::text)) OR ((evidence @> '{"assistant_page_review": true}'::jsonb) AND (evidence ? 'render_artifact'::text) AND (evidence ? 'render_sha256'::text) AND (evidence ? 'observed'::text))))))` |
| `toc_gap_adjudication_source_page_check` | check | `CHECK ((source_page > 0))` |
| `toc_gap_adjudication_document_id_fkey` | foreign key | `FOREIGN KEY (document_id) REFERENCES document(id) ON DELETE RESTRICT` |
| `toc_gap_adjudication_instrument_id_fkey` | foreign key | `FOREIGN KEY (instrument_id) REFERENCES instrument(id) ON DELETE RESTRICT` |
| `toc_gap_adjudication_supersedes_id_fkey` | foreign key | `FOREIGN KEY (supersedes_id) REFERENCES toc_gap_adjudication(id) ON DELETE RESTRICT` |
| `toc_gap_adjudication_toc_entry_id_fkey` | foreign key | `FOREIGN KEY (toc_entry_id) REFERENCES instrument_toc_entry(id) ON DELETE RESTRICT` |
| `toc_gap_adjudication_pkey` | primary key | `PRIMARY KEY (id)` |

| Index | Size | Definition |
|---|---|---|
| `toc_gap_adjudication_document` | 80 kB | `btree (document_id, decided_at DESC)` |
| `toc_gap_adjudication_entry` | 240 kB | `btree (toc_entry_id, decided_at DESC, id DESC) WHERE (toc_entry_id IS NOT NULL)` |
| `toc_gap_adjudication_key` | 320 kB | `btree (instrument_id, printed_label, decided_at DESC, id DESC)` |
| `toc_gap_adjudication_pkey` | 136 kB | `btree (id)` |

| Trigger | Definition |
|---|---|
| `toc_gap_adjudication_guard` | `CREATE TRIGGER toc_gap_adjudication_guard BEFORE INSERT ON public.toc_gap_adjudication FOR EACH ROW EXECUTE FUNCTION check_toc_gap_adjudication()` |
| `toc_gap_adjudication_source_incomplete_guard` | `CREATE TRIGGER toc_gap_adjudication_source_incomplete_guard BEFORE INSERT ON public.toc_gap_adjudication FOR EACH ROW WHEN ((new.resolution = 'source_incomplete'::text)) EXECUTE FUNCTION check_toc_gap_source_incomplete()` |

<a id="table-verification-result"></a>
#### `verification_result`

| Column | Type | Null | Default | Comment |
|---|---|---|---|---|
| `run_id` | uuid | not null |  |  |
| `ordinal` | integer | not null |  |  |
| `claim_id` | text | not null |  |  |
| `tier` | text | not null |  |  |
| `verdict` | text | not null |  |  |
| `reason` | text |  |  |  |

| Constraint | Kind | Definition |
|---|---|---|
| `verification_result_verdict_check` | check | `CHECK ((verdict = ANY (ARRAY['pass'::text, 'reject'::text])))` |
| `verification_result_run_id_fkey` | foreign key | `FOREIGN KEY (run_id) REFERENCES generation_run(id)` |
| `verification_result_pkey` | primary key | `PRIMARY KEY (run_id, ordinal)` |

| Index | Size | Definition |
|---|---|---|
| `verification_result_pkey` | 640 kB | `btree (run_id, ordinal)` |

| Trigger | Definition |
|---|---|
| `verification_result_append_only` | `CREATE TRIGGER verification_result_append_only BEFORE DELETE OR UPDATE ON public.verification_result FOR EACH ROW EXECUTE FUNCTION generation_record_append_only()` |

| Policy | Command | Roles | Using | With check |
|---|---|---|---|---|
| `api_adds` | INSERT | nizam_api |  | true |
| `api_reads` | SELECT | nizam_api | true |  |

### Views and materialized views (69)

#### `legal_edge` — view

docs/03b §6 legal_edge as built (0079): amends and repeals edges resolved from the source-keyed records amendment_reference and statutory_repeal to current instrument/provision ids; both ends resolved or no edge.

Columns: `kind` edge_kind, `src_provision` uuid, `src_instrument` uuid, `dst_provision` uuid, `dst_instrument` uuid, `dst_judgment` uuid, `dst_schedule` uuid, `validity` daterange, `raw_text` text, `confidence` real, `method` text, `verified_by` text, `source_relation` text, `source_id` bigint

<details><summary>Definition</summary>

```sql
SELECT 'amends'::edge_kind AS kind,
    NULL::uuid AS src_provision,
    a.amending_instrument_id AS src_instrument,
    a.target_provision_id AS dst_provision,
        CASE
            WHEN a.target_provision_id IS NULL THEN a.amended_instrument_id
            ELSE NULL::uuid
        END AS dst_instrument,
    NULL::uuid AS dst_judgment,
    NULL::uuid AS dst_schedule,
        CASE
            WHEN a.effective_from IS NOT NULL THEN daterange(a.effective_from, NULL::date, '[)'::text)
            ELSE '(,)'::daterange
        END AS validity,
    a.footnote_text AS raw_text,
    1.0::real AS confidence,
    'grammar'::text AS method,
    NULL::text AS verified_by,
    'amendment_reference'::text AS source_relation,
    a.id AS source_id
   FROM v_amendment_reference_current a
  WHERE a.amending_instrument_id IS NOT NULL
UNION ALL
 SELECT 'repeals'::edge_kind AS kind,
    src.id AS src_provision,
        CASE
            WHEN src.id IS NULL THEN r.repealing_instrument_id
            ELSE NULL::uuid
        END AS src_instrument,
    NULL::uuid AS dst_provision,
    r.repealed_instrument_id AS dst_instrument,
    NULL::uuid AS dst_judgment,
    NULL::uuid AS dst_schedule,
        CASE
            WHEN r.repealed_on IS NOT NULL THEN daterange(r.repealed_on, NULL::date, '[)'::text)
            ELSE '(,)'::daterange
        END AS validity,
    r.clause_text AS raw_text,
    1.0::real AS confidence,
    'grammar'::text AS method,
    NULL::text AS verified_by,
    'statutory_repeal'::text AS source_relation,
    r.id AS source_id
   FROM v_statutory_repeal_current r
     LEFT JOIN LATERAL ( SELECT p.id
           FROM provision p
          WHERE r.repealing_relative_path IS NOT NULL AND p.instrument_id = r.repealing_instrument_id AND p.is_active AND nlevel(p.path) > nlevel(r.repealing_relative_path::ltree) AND subpath(p.path, nlevel(p.path) - nlevel(r.repealing_relative_path::ltree)) = r.repealing_relative_path::ltree
         LIMIT 1) src ON true
  WHERE r.repealing_instrument_id IS NOT NULL AND r.repealed_instrument_id IS NOT NULL
UNION ALL
 SELECT 'empowers'::edge_kind AS kind,
    d.enabling_provision_id AS src_provision,
        CASE
            WHEN d.enabling_provision_id IS NULL THEN d.enabling_instrument_id
            ELSE NULL::uuid
        END AS src_instrument,
    NULL::uuid AS dst_provision,
    d.delegated_instrument_id AS dst_instrument,
    NULL::uuid AS dst_judgment,
    NULL::uuid AS dst_schedule,
    '(,)'::daterange AS validity,
    d.clause_text AS raw_text,
    1.0::real AS confidence,
    'grammar'::text AS method,
    NULL::text AS verified_by,
    'delegation_record'::text AS source_relation,
    d.id AS source_id
   FROM v_delegation_current d
UNION ALL
 SELECT r.kind,
    r.src_provision_id AS src_provision,
    NULL::uuid AS src_instrument,
    r.dst_unit_id AS dst_provision,
    NULL::uuid AS dst_instrument,
    NULL::uuid AS dst_judgment,
    NULL::uuid AS dst_schedule,
    '(,)'::daterange AS validity,
    NULL::text AS raw_text,
    1.0::real AS confidence,
    'grammar'::text AS method,
    NULL::text AS verified_by,
    'provision_reference'::text AS source_relation,
    r.id AS source_id
   FROM provision_reference r
  WHERE r.dst_unit_id IS NOT NULL
UNION ALL
 SELECT 'defines'::edge_kind AS kind,
    d.provision_id AS src_provision,
    NULL::uuid AS src_instrument,
    d.scope_provision_id AS dst_provision,
        CASE
            WHEN d.scope_provision_id IS NULL THEN d.instrument_id
            ELSE NULL::uuid
        END AS dst_instrument,
    NULL::uuid AS dst_judgment,
    NULL::uuid AS dst_schedule,
    '(,)'::daterange AS validity,
    d.term AS raw_text,
    1.0::real AS confidence,
    'grammar'::text AS method,
    NULL::text AS verified_by,
    'provision_definition'::text AS source_relation,
    d.id AS source_id
   FROM provision_definition d;
```

</details>

#### `operative_provision` — view

Columns: `provision_id` uuid, `instrument_id` uuid, `parent_id` uuid, `path` ltree, `provision_kind` text, `label` text, `heading` text, `marginal_note` text, `ordinal` integer, `first_page` integer, `text_en` text, `text_ur` text, `text_language` text, `version_id` uuid, `validity` daterange, `operation` text, `jurisdiction` text, `instrument_kind` text, `instrument_title` text, `instrument_number` text, `instrument_year` smallint, `instrument_status` text, `enacted_on` date, `commenced_on` date, `repealed_on` date, `repealed_by_id` uuid, `superseded_by_instrument_id` uuid, `source_url` text, `document_id` bigint, `commencement_coverage` text, `invalidation_coverage` text, `extent_coverage` text, `as_of` date, `currency` text, `currency_reason` text, `territory_exits` jsonb, `text_known_from` date, `text_known_from_basis` text, `survives_repeal` boolean

<details><summary>Definition</summary>

```sql
WITH base AS (
         SELECT p.id AS provision_id,
            p.instrument_id,
            p.parent_id,
            p.path,
            p.kind::text AS provision_kind,
            p.label,
            p.heading,
            p.marginal_note,
            p.ordinal,
            p.first_page,
                CASE
                    WHEN m.text_language = ANY (ARRAY['ur'::text, 'sd'::text]) THEN NULL::text
                    ELSE v.text_en
                END AS text_en,
                CASE
                    WHEN m.text_language = ANY (ARRAY['ur'::text, 'sd'::text]) THEN COALESCE(v.text_ur, v.text_en)
                    ELSE v.text_ur
                END AS text_ur,
            m.text_language,
            v.id AS version_id,
            v.validity,
            v.operation::text AS operation,
            m.jurisdiction,
            m.instrument_kind,
            m.instrument_title,
            m.instrument_number,
            m.instrument_year,
                CASE
                    WHEN m.law_repealed_on IS NOT NULL THEN 'repealed'::text
                    ELSE m.status
                END AS instrument_status,
            m.enacted_on,
            m.commenced_on,
            m.law_repealed_on AS repealed_on,
            m.repealed_by_id,
            m.superseded_by_instrument_id,
            m.source_url,
            m.document_id,
                CASE
                    WHEN m.commenced_on IS NOT NULL THEN 'established'::text
                    ELSE 'not_tracked'::text
                END AS commencement_coverage,
            'not_tracked'::text AS invalidation_coverage,
            m.extent_basis AS extent_coverage,
            nzq_as_of() AS as_of,
            m.currency,
            m.currency_reason,
            m.territory_exits,
            kf.text_known_from,
            kf.basis AS text_known_from_basis,
            m.law_repealed_on IS NOT NULL AND m.law_repealed_on <= nzq_as_of() OR (m.currency = ANY (ARRAY['not_current'::text, 'historical'::text])) AND m.not_current_from IS NOT NULL AND m.not_current_from <= nzq_as_of() AS law_gone,
            m.historical_validity,
            m.territory_reach
           FROM mv_instrument_serving m
             JOIN provision p ON p.instrument_id = m.instrument_id AND p.is_active
             LEFT JOIN mv_provision_text_known_from kf ON kf.provision_id = p.id
             JOIN provision_version v ON v.provision_id = p.id AND (v.validity @> nzq_as_of() OR upper_inf(v.validity) AND kf.text_known_from IS NOT NULL AND nzq_as_of() >= kf.text_known_from AND nzq_as_of() < lower(v.validity))
          WHERE (m.historical_validity IS NULL OR m.historical_validity @> nzq_as_of()) AND (m.enacted_on IS NULL OR m.enacted_on <= nzq_as_of()) AND (m.instrument_year IS NULL OR m.instrument_year::numeric <= EXTRACT(year FROM nzq_as_of())) AND (m.commenced_on IS NULL OR m.commenced_on <= nzq_as_of()) AND (nzq_territory() IS NULL OR (nzq_territory() = ANY (m.territory_reach))) AND NOT COALESCE(nzq_territory() IS NOT NULL AND m.territory_exits ? nzq_territory() AND ((m.territory_exits ->> nzq_territory())::date) <= nzq_as_of(), false) AND NOT (EXISTS ( SELECT 1
                   FROM mv_provision_repeal r
                  WHERE r.instrument_id = p.instrument_id AND p.path <@ r.path AND r.effective_from <= nzq_as_of() AND (r.territory_key = '*'::text OR r.territory_key = nzq_territory()))) AND NOT (EXISTS ( SELECT 1
                   FROM mv_provision_invalidation ji
                  WHERE ji.instrument_id = p.instrument_id AND p.path <@ ji.path AND ji.effective_on <= nzq_as_of()))
        )
 SELECT provision_id,
    instrument_id,
    parent_id,
    path,
    provision_kind,
    label,
    heading,
    marginal_note,
    ordinal,
    first_page,
    text_en,
    text_ur,
    text_language,
    version_id,
    validity,
    operation,
    jurisdiction,
    instrument_kind,
    instrument_title,
    instrument_number,
    instrument_year,
    instrument_status,
    enacted_on,
    commenced_on,
    repealed_on,
    repealed_by_id,
    superseded_by_instrument_id,
    source_url,
    document_id,
    commencement_coverage,
    invalidation_coverage,
    extent_coverage,
    as_of,
    currency,
    currency_reason,
    territory_exits,
    text_known_from,
    text_known_from_basis,
    law_gone AS survives_repeal
   FROM base b
  WHERE NOT law_gone OR (EXISTS ( SELECT 1
           FROM mv_provision_survival s
          WHERE s.instrument_id = b.instrument_id AND (b.path = s.path OR s.subtree AND b.path <@ s.path)));
```

</details>

#### `v_acquisition_exception_latest` — view

Columns: `id` bigint, `source_observation_id` bigint, `reason` text, `attempts_considered` integer, `first_attempt_at` timestamp with time zone, `last_attempt_at` timestamp with time zone, `observed_error` text, `evidence` jsonb, `asserted_by` text, `asserted_at` timestamp with time zone, `supersedes_id` bigint

<details><summary>Definition</summary>

```sql
SELECT DISTINCT ON (source_observation_id) id,
    source_observation_id,
    reason,
    attempts_considered,
    first_attempt_at,
    last_attempt_at,
    observed_error,
    evidence,
    asserted_by,
    asserted_at,
    supersedes_id
   FROM acquisition_exception e
  ORDER BY source_observation_id, asserted_at DESC, id DESC;
```

</details>

#### `v_acquisition_unresolved` — view

Columns: `source_observation_id` bigint, `source_id` text, `canonical_url` text, `error_code` text, `http_status` integer, `title` text, `attempts` bigint

<details><summary>Definition</summary>

```sql
SELECT id AS source_observation_id,
    source_id,
    canonical_url,
    error_code,
    http_status,
    source_metadata ->> 'title'::text AS title,
    ( SELECT count(*) AS count
           FROM acquisition_attempt a
          WHERE a.source_observation_id = o.id) AS attempts
   FROM source_observation o
  WHERE outcome <> 'landed'::observation_outcome AND NOT (EXISTS ( SELECT 1
           FROM acquisition_attempt a
          WHERE a.source_observation_id = o.id AND a.outcome = 'recovered'::text)) AND NOT (EXISTS ( SELECT 1
           FROM v_acquisition_exception_latest e
          WHERE e.source_observation_id = o.id));
```

</details>

#### `v_active_boundary_candidate` — view

Columns: `id` uuid, `instrument_id` uuid, `source_observation_id` bigint, `document_id` bigint, `start_block_id` bigint, `source_page` integer, `detected_title` text, `detected_kind` text, `detected_year` integer, `detected_number` text, `confidence` numeric(5,4), `method` text, `evidence` jsonb, `created_at` timestamp with time zone

<details><summary>Definition</summary>

```sql
SELECT c.id,
    c.instrument_id,
    c.source_observation_id,
    c.document_id,
    c.start_block_id,
    c.source_page,
    c.detected_title,
    c.detected_kind,
    c.detected_year,
    c.detected_number,
    c.confidence,
    c.method,
    c.evidence,
    c.created_at
   FROM segmentation_boundary_candidate c
     JOIN instrument i ON i.id = c.instrument_id AND i.is_active AND i.duplicate_of IS NULL;
```

</details>

#### `v_active_instrument_expression_span` — view

Current exact source spans for materialized legal expressions.

Columns: `id` bigint, `manifest_id` uuid, `span_ordinal` smallint, `start_block_id` bigint, `end_block_id` bigint, `created_at` timestamp with time zone, `source_observation_id` bigint, `document_id` bigint, `expression_ordinal` smallint, `expression_role` text, `materialized_instrument_id` uuid

<details><summary>Definition</summary>

```sql
SELECT s.id,
    s.manifest_id,
    s.span_ordinal,
    s.start_block_id,
    s.end_block_id,
    s.created_at,
    m.source_observation_id,
    m.document_id,
    m.expression_ordinal,
    m.expression_role,
    m.materialized_instrument_id
   FROM instrument_expression_span s
     JOIN instrument_expression_manifest m ON m.id = s.manifest_id
  WHERE m.is_active;
```

</details>

#### `v_active_structural_candidate` — view

Columns: `id` uuid, `instrument_id` uuid, `source_observation_id` bigint, `document_id` bigint, `candidate_provision_id` uuid, `canonical_provision_id` uuid, `parent_provision_id` uuid, `decision_kind` text, `original_kind` provision_kind, `printed_label` text, `source_block_id` bigint, `source_page` integer, `canonical_source_block_id` bigint, `canonical_source_page` integer, `proposed_resolution` text, `segmenter` text, `evidence` jsonb, `created_at` timestamp with time zone

<details><summary>Definition</summary>

```sql
SELECT c.id,
    c.instrument_id,
    c.source_observation_id,
    c.document_id,
    c.candidate_provision_id,
    c.canonical_provision_id,
    c.parent_provision_id,
    c.decision_kind,
    c.original_kind,
    c.printed_label,
    c.source_block_id,
    c.source_page,
    c.canonical_source_block_id,
    c.canonical_source_page,
    c.proposed_resolution,
    c.segmenter,
    c.evidence,
    c.created_at
   FROM segmentation_structural_candidate c
     JOIN instrument i ON i.id = c.instrument_id AND i.is_active AND i.duplicate_of IS NULL;
```

</details>

#### `v_amendment_reference_current` — view

Columns: `id` bigint, `source_observation_id` bigint, `expression_ordinal` smallint, `footnote_block_id` bigint, `entry_ordinal` smallint, `source_page` integer, `marker` text, `footnote_text` text, `operations` text[], `cited_text` text, `cited_title` text, `cited_kind` text, `cited_number` text, `cited_year` smallint, `cited_section` text, `effective_from` date, `target_block_id` bigint, `assertion` text, `method` text, `evidence` jsonb, `recorded_by` text, `recorded_at` timestamp with time zone, `amended_instrument_id` uuid, `target_provision_id` uuid, `amending_instrument_id` uuid, `cited_jurisdiction` text

<details><summary>Definition</summary>

```sql
WITH latest AS (
         SELECT DISTINCT ON (amendment_reference.source_observation_id, amendment_reference.expression_ordinal, amendment_reference.footnote_block_id, amendment_reference.entry_ordinal) amendment_reference.id,
            amendment_reference.source_observation_id,
            amendment_reference.expression_ordinal,
            amendment_reference.footnote_block_id,
            amendment_reference.entry_ordinal,
            amendment_reference.source_page,
            amendment_reference.marker,
            amendment_reference.footnote_text,
            amendment_reference.operations,
            amendment_reference.cited_text,
            amendment_reference.cited_title,
            amendment_reference.cited_kind,
            amendment_reference.cited_number,
            amendment_reference.cited_year,
            amendment_reference.cited_section,
            amendment_reference.effective_from,
            amendment_reference.target_block_id,
            amendment_reference.assertion,
            amendment_reference.method,
            amendment_reference.evidence,
            amendment_reference.recorded_by,
            amendment_reference.recorded_at
           FROM amendment_reference
          ORDER BY amendment_reference.source_observation_id, amendment_reference.expression_ordinal, amendment_reference.footnote_block_id, amendment_reference.entry_ordinal, amendment_reference.recorded_at DESC, amendment_reference.id DESC
        )
 SELECT l.id,
    l.source_observation_id,
    l.expression_ordinal,
    l.footnote_block_id,
    l.entry_ordinal,
    l.source_page,
    l.marker,
    l.footnote_text,
    l.operations,
    l.cited_text,
    l.cited_title,
    l.cited_kind,
    l.cited_number,
    l.cited_year,
    l.cited_section,
    l.effective_from,
    l.target_block_id,
    l.assertion,
    l.method,
    l.evidence,
    l.recorded_by,
    l.recorded_at,
    amended.id AS amended_instrument_id,
    target.provision_id AS target_provision_id,
    amending.id AS amending_instrument_id,
    cited_jurisdiction(l.cited_text) AS cited_jurisdiction
   FROM latest l
     JOIN instrument amended ON amended.source_observation_id = l.source_observation_id AND amended.expression_ordinal = l.expression_ordinal AND amended.is_active AND amended.duplicate_of IS NULL
     LEFT JOIN LATERAL ( SELECT pb.provision_id
           FROM provision_block pb
             JOIN block_assignment_set s ON s.id = pb.assignment_set_id AND s.is_active
             JOIN provision p ON p.id = pb.provision_id AND p.is_active AND p.instrument_id = amended.id
          WHERE pb.block_id = l.target_block_id
         LIMIT 1) target ON l.target_block_id IS NOT NULL
     LEFT JOIN LATERAL ( SELECT
                CASE
                    WHEN count(*) = 1 THEN min(r.id::text)::uuid
                    WHEN names_own_province(COALESCE(amended.display_title, amended.short_title), amended.jurisdiction::text) AND count(*) FILTER (WHERE r.jurisdiction = amended.jurisdiction) = 1 THEN min(r.id::text) FILTER (WHERE r.jurisdiction = amended.jurisdiction)::uuid
                    ELSE NULL::uuid
                END AS id
           FROM instrument r
          WHERE is_number_citation(l.cited_text) AND l.cited_text !~* '\mw\.?\s*p\.|west\s+pakistan'::text AND l.cited_number IS NOT NULL AND l.cited_kind IS NOT NULL AND l.cited_year IS NOT NULL AND r.is_active AND r.duplicate_of IS NULL AND r.number = l.cited_number AND r.kind::text = l.cited_kind AND r.year = l.cited_year AND
                CASE
                    WHEN cited_jurisdiction(l.cited_text) IS NOT NULL THEN r.jurisdiction::text = cited_jurisdiction(l.cited_text)
                    ELSE r.jurisdiction::text = amended.jurisdiction::text OR r.jurisdiction::text = 'fed'::text AND amended.jurisdiction::text <> 'ajk'::text
                END AND (amended.jurisdiction::text <> 'ajk'::text OR length(law_stem(COALESCE(amended.display_title, amended.short_title))) >= 6 AND strpos(COALESCE(law_stem(COALESCE(r.display_title, r.short_title)), ''::text), law_stem(COALESCE(amended.display_title, amended.short_title))) > 0) AND r.id <> amended.id) by_number ON true
     LEFT JOIN LATERAL ( SELECT
                CASE
                    WHEN count(DISTINCT r.id) = 1 THEN min(r.id::text)::uuid
                    WHEN names_own_province(COALESCE(amended.display_title, amended.short_title), amended.jurisdiction::text) AND count(DISTINCT r.id) FILTER (WHERE r.jurisdiction = amended.jurisdiction) = 1 THEN min(r.id::text) FILTER (WHERE r.jurisdiction = amended.jurisdiction)::uuid
                    ELSE NULL::uuid
                END AS id
           FROM instrument r
          WHERE NOT is_bare_citation(l.cited_text) AND l.cited_title IS NOT NULL AND l.cited_year IS NOT NULL AND r.is_active AND r.duplicate_of IS NULL AND r.year = l.cited_year AND (instrument_title_key(r.short_title) = instrument_title_key(l.cited_title) OR instrument_title_key(r.display_title) = instrument_title_key(l.cited_title)) AND
                CASE
                    WHEN cited_jurisdiction(l.cited_text) IS NOT NULL THEN r.jurisdiction::text = cited_jurisdiction(l.cited_text)
                    WHEN instrument_title_key(l.cited_title) ~ '^constitution'::text AND amended.jurisdiction::text <> 'ajk'::text THEN r.jurisdiction::text <> 'ajk'::text
                    ELSE r.jurisdiction::text = amended.jurisdiction::text OR r.jurisdiction::text = 'fed'::text AND amended.jurisdiction::text <> 'ajk'::text
                END AND r.id <> amended.id) by_title ON true
     LEFT JOIN LATERAL ( SELECT
                CASE
                    WHEN count(DISTINCT r.id) = 1 THEN min(r.id::text)::uuid
                    ELSE NULL::uuid
                END AS id
           FROM v_citation_abbreviation_current a
             JOIN instrument r ON r.year = a.cited_year AND r.jurisdiction::text = a.jurisdiction AND r.is_active AND r.duplicate_of IS NULL AND (instrument_title_key(r.short_title) = instrument_title_key(a.expands_to) OR instrument_title_key(r.display_title) = instrument_title_key(a.expands_to))
          WHERE l.cited_title IS NULL AND NOT is_bare_citation(l.cited_text) AND l.cited_text ~* a.pattern AND r.id <> amended.id) by_abbreviation ON true
     LEFT JOIN LATERAL ( SELECT
                CASE
                    WHEN count(*) = 1 THEN min(r.id::text)::uuid
                    ELSE NULL::uuid
                END AS id
           FROM instrument r
          WHERE l.cited_title IS NULL AND NOT is_number_citation(l.cited_text) AND l.cited_number IS NOT NULL AND l.cited_kind IS NOT NULL AND l.cited_year IS NOT NULL AND l.cited_text ~* '^\s*(the\s+)?[a-z].{4,}?\m(act|ordinance|order|regulation)\s+no\.?\s'::text AND l.cited_text !~* '\mw\.?\s*p\.|west\s+pakistan'::text AND r.is_active AND r.duplicate_of IS NULL AND r.number = l.cited_number AND r.kind::text = l.cited_kind AND r.year = l.cited_year AND
                CASE
                    WHEN cited_jurisdiction(l.cited_text) IS NOT NULL THEN r.jurisdiction::text = cited_jurisdiction(l.cited_text)
                    ELSE r.jurisdiction::text = amended.jurisdiction::text OR r.jurisdiction::text = 'fed'::text AND amended.jurisdiction::text <> 'ajk'::text
                END AND length(COALESCE(law_stem("substring"(l.cited_text, '(?i)^(.*?)\s+no\.?\s'::text)), ''::text)) >= 6 AND (strpos(COALESCE(law_stem(COALESCE(r.display_title, r.short_title)), ''::text), law_stem("substring"(l.cited_text, '(?i)^(.*?)\s+no\.?\s'::text))) > 0 OR strpos(law_stem("substring"(l.cited_text, '(?i)^(.*?)\s+no\.?\s'::text)), COALESCE(law_stem(COALESCE(r.display_title, r.short_title)), '~'::text)) > 0) AND r.id <> amended.id) by_named_number ON true
     LEFT JOIN LATERAL ( SELECT
                CASE
                    WHEN count(DISTINCT r.id) = 1 THEN min(r.id::text)::uuid
                    ELSE NULL::uuid
                END AS id
           FROM instrument r
          WHERE l.cited_title IS NOT NULL AND l.cited_year IS NOT NULL AND NOT is_bare_citation(l.cited_text) AND length(COALESCE(instrument_title_key(l.cited_title), ''::text)) >= 20 AND r.is_active AND r.duplicate_of IS NULL AND r.year = l.cited_year AND r.jurisdiction::text = COALESCE(cited_jurisdiction(l.cited_text), amended.jurisdiction::text) AND ("right"(instrument_title_key(r.short_title), length(instrument_title_key(l.cited_title))) = instrument_title_key(l.cited_title) OR "right"(instrument_title_key(r.display_title), length(instrument_title_key(l.cited_title))) = instrument_title_key(l.cited_title)) AND r.id <> amended.id) by_suffix ON true
     LEFT JOIN instrument amending ON amending.id = COALESCE(by_number.id, by_title.id, by_abbreviation.id, by_named_number.id, by_suffix.id)
  WHERE l.assertion = 'recorded'::text;
```

</details>

#### `v_block_accounting` — view

Per document: is every block placed, and where did its characters go?

Columns: `document_id` bigint, `chars_extracted` bigint, `blocks` bigint, `blocks_accounted` bigint, `blocks_unaccounted` bigint, `chars_body` bigint, `chars_other` bigint, `chars_unassigned` bigint

<details><summary>Definition</summary>

```sql
SELECT d.id AS document_id,
    d.char_count AS chars_extracted,
    count(t.id) AS blocks,
    count(pb.block_id) AS blocks_accounted,
    count(t.id) - count(pb.block_id) AS blocks_unaccounted,
    COALESCE(sum(pb.chars) FILTER (WHERE pb.role = 'body'::block_role), 0::bigint) AS chars_body,
    COALESCE(sum(pb.chars) FILTER (WHERE pb.role <> 'body'::block_role), 0::bigint) AS chars_other,
    COALESCE(sum(pb.chars) FILTER (WHERE pb.role = 'unassigned'::block_role), 0::bigint) AS chars_unassigned
   FROM document d
     JOIN text_block t ON t.document_id = d.id
     LEFT JOIN (provision_block pb
     JOIN block_assignment_set s ON s.id = pb.assignment_set_id AND s.is_active) ON pb.block_id = t.id
  WHERE d.is_active
  GROUP BY d.id, d.char_count;
```

</details>

#### `v_boundary_adjudication_latest` — view

Columns: `id` uuid, `candidate_id` uuid, `resolution` text, `review_basis` text, `method` text, `rationale` text, `evidence` jsonb, `supersedes_adjudication_id` uuid, `decided_by` text, `decided_at` timestamp with time zone

<details><summary>Definition</summary>

```sql
SELECT DISTINCT ON (candidate_id) id,
    candidate_id,
    resolution,
    review_basis,
    method,
    rationale,
    evidence,
    supersedes_adjudication_id,
    decided_by,
    decided_at
   FROM segmentation_boundary_adjudication a
  ORDER BY candidate_id, decided_at DESC, id DESC;
```

</details>

#### `v_boundary_adjudication_pending` — view

Active canonical boundary signals not disproved on the current tree; confirmed splits block until materialised.

Columns: `id` uuid, `instrument_id` uuid, `source_observation_id` bigint, `document_id` bigint, `start_block_id` bigint, `source_page` integer, `detected_title` text, `detected_kind` text, `detected_year` integer, `detected_number` text, `confidence` numeric(5,4), `method` text, `evidence` jsonb, `created_at` timestamp with time zone

<details><summary>Definition</summary>

```sql
SELECT c.id,
    c.instrument_id,
    c.source_observation_id,
    c.document_id,
    c.start_block_id,
    c.source_page,
    c.detected_title,
    c.detected_kind,
    c.detected_year,
    c.detected_number,
    c.confidence,
    c.method,
    c.evidence,
    c.created_at
   FROM v_active_boundary_candidate c
     LEFT JOIN v_boundary_adjudication_latest a ON a.candidate_id = c.id
  WHERE a.id IS NULL OR (a.resolution = ANY (ARRAY['confirmed_split'::text, 'needs_review'::text]));
```

</details>

#### `v_citation_abbreviation_current` — view

Columns: `id` bigint, `abbreviation` text, `cited_year` smallint, `jurisdiction` text, `pattern` text, `expands_to` text, `assertion` text, `evidence` jsonb, `recorded_by` text, `recorded_at` timestamp with time zone

<details><summary>Definition</summary>

```sql
SELECT id,
    abbreviation,
    cited_year,
    jurisdiction,
    pattern,
    expands_to,
    assertion,
    evidence,
    recorded_by,
    recorded_at
   FROM ( SELECT DISTINCT ON (citation_abbreviation.abbreviation, citation_abbreviation.cited_year, citation_abbreviation.jurisdiction) citation_abbreviation.id,
            citation_abbreviation.abbreviation,
            citation_abbreviation.cited_year,
            citation_abbreviation.jurisdiction,
            citation_abbreviation.pattern,
            citation_abbreviation.expands_to,
            citation_abbreviation.assertion,
            citation_abbreviation.evidence,
            citation_abbreviation.recorded_by,
            citation_abbreviation.recorded_at
           FROM citation_abbreviation
          ORDER BY citation_abbreviation.abbreviation, citation_abbreviation.cited_year, citation_abbreviation.jurisdiction, citation_abbreviation.recorded_at DESC, citation_abbreviation.id DESC) a
  WHERE assertion = 'recorded'::text;
```

</details>

#### `v_consolidated_twin_current` — view

Columns: `id` bigint, `as_made_observation_id` bigint, `as_made_expression_ordinal` smallint, `consolidated_observation_id` bigint, `consolidated_expression_ordinal` smallint, `as_made_title` text, `consolidated_title` text, `basis` text, `assertion` text, `method` text, `evidence` jsonb, `recorded_by` text, `recorded_at` timestamp with time zone, `as_made_instrument_id` uuid, `consolidated_instrument_id` uuid

<details><summary>Definition</summary>

```sql
WITH latest AS (
         SELECT DISTINCT ON (consolidated_twin.as_made_observation_id, consolidated_twin.as_made_expression_ordinal) consolidated_twin.id,
            consolidated_twin.as_made_observation_id,
            consolidated_twin.as_made_expression_ordinal,
            consolidated_twin.consolidated_observation_id,
            consolidated_twin.consolidated_expression_ordinal,
            consolidated_twin.as_made_title,
            consolidated_twin.consolidated_title,
            consolidated_twin.basis,
            consolidated_twin.assertion,
            consolidated_twin.method,
            consolidated_twin.evidence,
            consolidated_twin.recorded_by,
            consolidated_twin.recorded_at
           FROM consolidated_twin
          ORDER BY consolidated_twin.as_made_observation_id, consolidated_twin.as_made_expression_ordinal, consolidated_twin.recorded_at DESC, consolidated_twin.id DESC
        )
 SELECT l.id,
    l.as_made_observation_id,
    l.as_made_expression_ordinal,
    l.consolidated_observation_id,
    l.consolidated_expression_ordinal,
    l.as_made_title,
    l.consolidated_title,
    l.basis,
    l.assertion,
    l.method,
    l.evidence,
    l.recorded_by,
    l.recorded_at,
    a.id AS as_made_instrument_id,
    c.id AS consolidated_instrument_id
   FROM latest l
     JOIN instrument a ON a.source_observation_id = l.as_made_observation_id AND a.expression_ordinal = l.as_made_expression_ordinal AND a.is_active AND a.duplicate_of IS NULL
     JOIN instrument c ON c.source_observation_id = l.consolidated_observation_id AND c.expression_ordinal = l.consolidated_expression_ordinal AND c.is_active AND c.duplicate_of IS NULL
  WHERE l.assertion = 'recorded'::text;
```

</details>

#### `v_corpus_health` — view

Columns: `source_id` text, `documents` bigint, `pages` bigint, `characters` numeric, `avg_printable` numeric, `docs_with_blank_pages` bigint, `min_pages` integer, `max_pages` integer

<details><summary>Definition</summary>

```sql
SELECT b.source_id,
    count(*) AS documents,
    sum(d.page_count) AS pages,
    sum(d.char_count) AS characters,
    round(avg(d.printable_ratio), 4) AS avg_printable,
    count(*) FILTER (WHERE d.empty_pages > 0) AS docs_with_blank_pages,
    min(d.page_count) AS min_pages,
    max(d.page_count) AS max_pages
   FROM document d
     JOIN blob b ON b.sha256 = d.sha256
  WHERE d.is_active
  GROUP BY b.source_id;
```

</details>

#### `v_court_record_source` — view

Columns: `record` text, `key` text, `source_observation_id` bigint, `source_expression_ordinal` integer, `source_unit` text, `source_quote` text, `found` boolean

<details><summary>Definition</summary>

```sql
SELECT 'court'::text AS record,
    court.code AS key,
    court.source_observation_id,
    court.source_expression_ordinal,
    court.source_unit,
    court.source_quote,
    law_unit_quote_found(court.source_observation_id, court.source_expression_ordinal, court.source_unit, court.source_quote) AS found
   FROM court
  WHERE court.withdrawn_at IS NULL
UNION ALL
 SELECT 'superintendence'::text AS record,
    (court_superintendence.high_court || ':'::text) || court_superintendence.territory AS key,
    court_superintendence.source_observation_id,
    court_superintendence.source_expression_ordinal,
    court_superintendence.source_unit,
    court_superintendence.source_quote,
    law_unit_quote_found(court_superintendence.source_observation_id, court_superintendence.source_expression_ordinal, court_superintendence.source_unit, court_superintendence.source_quote) AS found
   FROM court_superintendence
  WHERE court_superintendence.withdrawn_at IS NULL
UNION ALL
 SELECT 'jurisdiction'::text AS record,
    (COALESCE(court_jurisdiction.court_code, court_jurisdiction.court_class::text) || ':'::text) || court_jurisdiction.kind AS key,
    court_jurisdiction.source_observation_id,
    court_jurisdiction.source_expression_ordinal,
    court_jurisdiction.source_unit,
    court_jurisdiction.source_quote,
    law_unit_quote_found(court_jurisdiction.source_observation_id, court_jurisdiction.source_expression_ordinal, court_jurisdiction.source_unit, court_jurisdiction.source_quote) AS found
   FROM court_jurisdiction
  WHERE court_jurisdiction.withdrawn_at IS NULL
UNION ALL
 SELECT 'authority'::text AS record,
    authority_rule.id::text AS key,
    authority_rule.source_observation_id,
    authority_rule.source_expression_ordinal,
    authority_rule.source_unit,
    authority_rule.source_quote,
    law_unit_quote_found(authority_rule.source_observation_id, authority_rule.source_expression_ordinal, authority_rule.source_unit, authority_rule.source_quote) AS found
   FROM authority_rule
  WHERE authority_rule.withdrawn_at IS NULL AND authority_rule.source_paragraph_id IS NULL;
```

</details>

#### `v_delegation_current` — view

Columns: `id` bigint, `delegated_observation_id` bigint, `delegated_expression_ordinal` smallint, `enabling_observation_id` bigint, `enabling_expression_ordinal` smallint, `enabling_section_label` text, `clause_text` text, `source_block_id` bigint, `assertion` text, `method` text, `evidence` jsonb, `recorded_by` text, `recorded_at` timestamp with time zone, `delegated_instrument_id` uuid, `enabling_instrument_id` uuid, `enabling_provision_id` uuid

<details><summary>Definition</summary>

```sql
WITH latest AS (
         SELECT DISTINCT ON (delegation_record.delegated_observation_id, delegation_record.delegated_expression_ordinal, delegation_record.enabling_observation_id, delegation_record.enabling_expression_ordinal) delegation_record.id,
            delegation_record.delegated_observation_id,
            delegation_record.delegated_expression_ordinal,
            delegation_record.enabling_observation_id,
            delegation_record.enabling_expression_ordinal,
            delegation_record.enabling_section_label,
            delegation_record.clause_text,
            delegation_record.source_block_id,
            delegation_record.assertion,
            delegation_record.method,
            delegation_record.evidence,
            delegation_record.recorded_by,
            delegation_record.recorded_at
           FROM delegation_record
          ORDER BY delegation_record.delegated_observation_id, delegation_record.delegated_expression_ordinal, delegation_record.enabling_observation_id, delegation_record.enabling_expression_ordinal, delegation_record.recorded_at DESC, delegation_record.id DESC
        )
 SELECT l.id,
    l.delegated_observation_id,
    l.delegated_expression_ordinal,
    l.enabling_observation_id,
    l.enabling_expression_ordinal,
    l.enabling_section_label,
    l.clause_text,
    l.source_block_id,
    l.assertion,
    l.method,
    l.evidence,
    l.recorded_by,
    l.recorded_at,
    d.id AS delegated_instrument_id,
    e.id AS enabling_instrument_id,
    sec.id AS enabling_provision_id
   FROM latest l
     JOIN instrument d ON d.source_observation_id = l.delegated_observation_id AND d.expression_ordinal = l.delegated_expression_ordinal AND d.is_active AND d.duplicate_of IS NULL
     JOIN instrument e ON e.source_observation_id = l.enabling_observation_id AND e.expression_ordinal = l.enabling_expression_ordinal AND e.is_active AND e.duplicate_of IS NULL
     LEFT JOIN LATERAL ( SELECT p.id
           FROM provision p
          WHERE l.enabling_section_label IS NOT NULL AND p.instrument_id = e.id AND p.is_active AND p.label = l.enabling_section_label AND (p.kind::text = ANY (ARRAY['section'::text, 'article'::text]))
          ORDER BY (nlevel(p.path)), p.ordinal
         LIMIT 1) sec ON true
  WHERE l.assertion = 'recorded'::text;
```

</details>

#### `v_document` — view

Columns: `document_id` bigint, `sha256` character(64), `source_id` text, `title` text, `year` text, `doc_type` text, `source_observation_id` bigint, `canonical_url` text, `archive_path` text, `language` text, `page_count` integer, `char_count` bigint, `printable_ratio` numeric(6,4), `empty_pages` integer, `lane` extraction_lane, `extractor` text, `extracted_at` timestamp with time zone, `byte_length` bigint

<details><summary>Definition</summary>

```sql
SELECT d.id AS document_id,
    d.sha256,
    o.source_id,
    o.source_metadata ->> 'title'::text AS title,
    COALESCE(o.source_metadata ->> 'year'::text, o.source_metadata ->> 'year_or_dept'::text) AS year,
    COALESCE(o.source_metadata ->> 'type'::text, o.source_metadata ->> 'doc_type'::text) AS doc_type,
    o.id AS source_observation_id,
    o.canonical_url,
    o.source_metadata ->> 'archive_path'::text AS archive_path,
    d.language,
    d.page_count,
    d.char_count,
    d.printable_ratio,
    d.empty_pages,
    d.lane,
    d.extractor,
    d.extracted_at,
    b.byte_length
   FROM document d
     JOIN blob b ON b.sha256 = d.sha256
     LEFT JOIN LATERAL ( SELECT so.id,
            so.source_id,
            so.canonical_url,
            so.referring_url,
            so.discovered_at,
            so.fetched_at,
            so.http_status,
            so.etag,
            so.last_modified,
            so.media_type,
            so.byte_length,
            so.sha256,
            so.object_key,
            so.scraper_version,
            so.source_metadata,
            so.outcome,
            so.error_code,
            so.ingested_at
           FROM source_observation so
          WHERE so.sha256 = d.sha256 AND so.outcome = 'landed'::observation_outcome
          ORDER BY ((so.source_metadata ->> 'title'::text) IS NULL), so.fetched_at, so.id
         LIMIT 1) o ON true
  WHERE d.is_active;
```

</details>

#### `v_document_quality_status` — view

Latest independent character, OCR, sequence, and language-quality evidence for each active document; missing evidence is never a pass.

Columns: `document_id` bigint, `sha256` character(64), `lane` extraction_lane, `character_outcome` text, `ocr_outcome` text, `order_outcome` text, `text_quality_outcome` text, `overall_outcome` text

<details><summary>Definition</summary>

```sql
SELECT d.id AS document_id,
    d.sha256,
    d.lane,
    char_v.outcome AS character_outcome,
    ocr_v.outcome AS ocr_outcome,
    order_v.outcome AS order_outcome,
    text_v.outcome AS text_quality_outcome,
        CASE
            WHEN d.lane <> 'E4'::extraction_lane AND char_v.id IS NULL OR d.lane <> 'E4'::extraction_lane AND order_v.id IS NULL OR d.lane <> 'E4'::extraction_lane AND text_v.id IS NULL OR uses_ocr.required AND ocr_v.id IS NULL THEN 'missing_evidence'::text
            WHEN (char_v.outcome = ANY (ARRAY['review'::text, 'unverifiable'::text])) OR (ocr_v.outcome = ANY (ARRAY['review'::text, 'unverifiable'::text])) OR (order_v.outcome = ANY (ARRAY['review'::text, 'unverifiable'::text])) OR (text_v.outcome = ANY (ARRAY['review'::text, 'unverifiable'::text])) THEN 'review'::text
            ELSE 'passed'::text
        END AS overall_outcome
   FROM document d
     CROSS JOIN LATERAL ( SELECT d.lane = 'E4'::extraction_lane OR (EXISTS ( SELECT 1
                   FROM text_block b
                  WHERE b.document_id = d.id AND b.confidence IS NOT NULL)) AS required) uses_ocr
     LEFT JOIN LATERAL ( SELECT v.id,
            v.outcome
           FROM extraction_verification v
          WHERE v.document_id = d.id AND v.verifier ~~ 'nizam.verify_extraction/%'::text
          ORDER BY v.verified_at DESC, v.id DESC
         LIMIT 1) char_v ON true
     LEFT JOIN LATERAL ( SELECT v.id,
            v.outcome
           FROM extraction_verification v
          WHERE v.document_id = d.id AND v.verifier ~~ 'nizam.verify_ocr/%'::text
          ORDER BY v.verified_at DESC, v.id DESC
         LIMIT 1) ocr_v ON true
     LEFT JOIN LATERAL ( SELECT v.id,
            v.outcome
           FROM extraction_verification v
          WHERE v.document_id = d.id AND v.verifier ~~ 'nizam.verify_order/%'::text
          ORDER BY v.verified_at DESC, v.id DESC
         LIMIT 1) order_v ON true
     LEFT JOIN LATERAL ( SELECT v.id,
            v.outcome
           FROM extraction_verification v
          WHERE v.document_id = d.id AND v.verifier ~~ 'nizam.verify_text_quality/%'::text
          ORDER BY v.verified_at DESC, v.id DESC
         LIMIT 1) text_v ON true
  WHERE d.is_active;
```

</details>

#### `v_extract_queue` — view

Blobs with no document yet, and why the last attempt failed. The OCR backlog lives here.

Columns: `sha256` character(64), `source_id` text, `object_key` text, `byte_length` bigint, `title` text, `last_outcome` extraction_outcome, `last_reason` text, `last_attempt` timestamp with time zone

<details><summary>Definition</summary>

```sql
SELECT DISTINCT ON (o.sha256) o.sha256,
    o.source_id,
    o.object_key,
    o.byte_length,
    o.source_metadata ->> 'title'::text AS title,
    a.outcome AS last_outcome,
    a.reason AS last_reason,
    a.attempted_at AS last_attempt
   FROM source_observation o
     LEFT JOIN document d ON d.sha256 = o.sha256 AND d.is_active
     LEFT JOIN LATERAL ( SELECT ea.id,
            ea.sha256,
            ea.extractor,
            ea.lane,
            ea.outcome,
            ea.document_id,
            ea.reason,
            ea.detail,
            ea.duration_ms,
            ea.attempted_at
           FROM extraction_attempt ea
          WHERE ea.sha256 = o.sha256
          ORDER BY ea.attempted_at DESC
         LIMIT 1) a ON true
  WHERE o.outcome = 'landed'::observation_outcome AND o.sha256 IS NOT NULL AND d.id IS NULL
  ORDER BY o.sha256, ((o.source_metadata ->> 'title'::text) IS NULL), o.byte_length;
```

</details>

#### `v_heading_mislabel_census_current` — view

The latest heading census beside the live corpus state. `is_stale` is true when the census describes a different corpus, and also when there is no census at all -- both are states in which no number may be reported as a pass. This is what criterion A11 reads.

Columns: `census_id` bigint, `measured_at` timestamp with time zone, `measured_by` text, `detector` text, `detector_sha256` character(64), `corpus_digest` character(32), `scope_provisions` bigint, `active_instruments` integer, `live_digest` text, `live_scope_provisions` bigint, `live_active_instruments` bigint, `never_measured` boolean, `is_stale` boolean, `mislabelled` bigint, `mislabelled_documents` bigint, `variant_spellings` bigint

<details><summary>Definition</summary>

```sql
SELECT c.id AS census_id,
    c.measured_at,
    c.measured_by,
    c.detector,
    c.detector_sha256,
    c.corpus_digest,
    c.scope_provisions,
    c.active_instruments,
    s.corpus_digest AS live_digest,
    s.scope_provisions AS live_scope_provisions,
    s.active_instruments AS live_active_instruments,
    c.id IS NULL AS never_measured,
    c.id IS NULL OR c.corpus_digest::text IS DISTINCT FROM s.corpus_digest AS is_stale,
    ( SELECT count(*) AS count
           FROM heading_mislabel_finding f
          WHERE f.census_id = c.id AND f.finding_class = 'different_name'::text) AS mislabelled,
    ( SELECT count(DISTINCT f.document_id) AS count
           FROM heading_mislabel_finding f
          WHERE f.census_id = c.id AND f.finding_class = 'different_name'::text) AS mislabelled_documents,
    ( SELECT count(*) AS count
           FROM heading_mislabel_finding f
          WHERE f.census_id = c.id AND f.finding_class = 'variant_spelling'::text) AS variant_spellings
   FROM v_heading_mislabel_corpus_state s
     LEFT JOIN LATERAL ( SELECT heading_mislabel_census.id,
            heading_mislabel_census.measured_at,
            heading_mislabel_census.measured_by,
            heading_mislabel_census.detector,
            heading_mislabel_census.detector_sha256,
            heading_mislabel_census.corpus_digest,
            heading_mislabel_census.scope_provisions,
            heading_mislabel_census.active_instruments,
            heading_mislabel_census.detail
           FROM heading_mislabel_census
          ORDER BY heading_mislabel_census.measured_at DESC, heading_mislabel_census.id DESC
         LIMIT 1) c ON true;
```

</details>

#### `v_heading_mislabel_corpus_state` — view

The heading census population, digested. A census whose corpus_digest differs from this row is stale and its number describes a corpus that is no longer there. Measured 212 ms over 83,184 rows.

Columns: `corpus_digest` text, `scope_provisions` bigint, `active_instruments` bigint

<details><summary>Definition</summary>

```sql
SELECT md5(string_agg((((((((p.id::text || '|'::text) || p.kind::text) || '|'::text) || p.label) || '|'::text) || COALESCE(p.heading, ''::text)) || '|'::text) || p.first_block::text, '
'::text ORDER BY p.id)) AS corpus_digest,
    count(*) AS scope_provisions,
    ( SELECT count(*) AS count
           FROM instrument
          WHERE instrument.is_active AND instrument.duplicate_of IS NULL) AS active_instruments
   FROM provision p
     JOIN instrument i ON i.id = p.instrument_id AND i.is_active AND i.duplicate_of IS NULL
  WHERE p.is_active AND p.first_block IS NOT NULL AND p.heading IS NOT NULL AND btrim(p.heading) <> ''::text AND (p.kind::text = ANY (ARRAY['section'::text, 'article'::text, 'rule'::text, 'regulation'::text, 'paragraph'::text]));
```

</details>

#### `v_instrument_currency` — view

Per released instrument: currency (current | current_unverified | not_current | historical), reason, the earliest date the evidence proves it stopped, its territorial reach (printed extent clause, else title reading) and the date it left each territory a territorial repeal removed it from. Migrations 0088-0095, 0159 (expiry recorded by a later law).

Columns: `instrument_id` uuid, `currency` text, `reason` text, `not_current_from` date, `territory_reach` text[], `extent_basis` text, `territory_exits` jsonb

<details><summary>Definition</summary>

```sql
SELECT i.id AS instrument_id,
    c.currency,
    c.reason,
    c.not_current_from,
    r.reach AS territory_reach,
        CASE
            WHEN i.jurisdiction::text <> 'fed'::text THEN 'own_territory'::text
            WHEN ext.value IS NOT NULL THEN 'printed_extent_clause'::text
            WHEN r.reach = ARRAY['punjab'::text, 'sindh'::text, 'kp'::text, 'balochistan'::text, 'ict'::text] THEN 'jurisdiction_default'::text
            ELSE 'title_named_territory'::text
        END AS extent_basis,
    tx.exits AS territory_exits
   FROM v_release_instrument i
     LEFT JOIN v_instrument_metadata_current ext ON ext.instrument_id = i.id AND ext.field = 'territorial_extent'::text
     CROSS JOIN LATERAL ( SELECT
                CASE
                    WHEN i.jurisdiction::text = 'fed'::text AND ext.value IS NOT NULL THEN string_to_array(ext.value, ','::text)
                    ELSE territory_reach3(i.jurisdiction::text, COALESCE(i.display_title, i.short_title), i.source_url)
                END AS reach) r
     LEFT JOIN LATERAL ( SELECT jsonb_object_agg(e.territory, e.from_date) AS exits,
            array_agg(e.territory) AS gone,
            max(e.from_date) AS last_exit,
            bool_and(e.by_note) AS all_by_note,
            bool_and(e.outside_cantonments) AS all_outside_cantonments
           FROM ( SELECT x.territory,
                    min(x.effective_from) AS from_date,
                    bool_and(x.by_note) AS by_note,
                    bool_and(x.outside_cantonments) AS outside_cantonments
                   FROM ( SELECT tr.territory,
                            tr.effective_from,
                            false AS by_note,
                            false AS outside_cantonments
                           FROM v_territorial_repeal_current tr
                          WHERE tr.repealed_instrument_id = i.id
                        UNION ALL
                         SELECT n.territory,
                            n.effective_from,
                            true,
                            n.scope = 'outside_cantonment_areas'::text
                           FROM v_official_print_repeal_note_current n
                          WHERE n.repealed_instrument_id = i.id) x
                  GROUP BY x.territory) e) tx ON true
     LEFT JOIN v_instrument_metadata_current st ON st.instrument_id = i.id AND st.field = 'status'::text
     LEFT JOIN instrument rep ON rep.id = i.repealed_by_id
     LEFT JOIN LATERAL ( SELECT s.superseding_instrument_id,
            s.basis,
            (s.evidence ->> 'not_current_from'::text)::date AS stopped_by
           FROM v_instrument_supersession_current s
          WHERE s.superseded_instrument_id = i.id
          ORDER BY s.recorded_at, s.id
         LIMIT 1) sup ON true
     LEFT JOIN instrument succ ON succ.id = sup.superseding_instrument_id
     LEFT JOIN source_observation o ON o.id = i.source_observation_id
     CROSS JOIN LATERAL ( SELECT cardinality(r.reach) > 0 AND tx.gone IS NOT NULL AND r.reach <@ tx.gone AS gone_everywhere) g
     CROSS JOIN LATERAL ( SELECT
                CASE
                    WHEN i.status = 'repealed'::lifecycle_state THEN 'not_current'::text
                    WHEN i.status = 'lapsed'::lifecycle_state THEN 'not_current'::text
                    WHEN i.repealed_by_id IS NOT NULL THEN 'not_current'::text
                    WHEN sup.superseding_instrument_id IS NOT NULL THEN 'not_current'::text
                    WHEN st.basis = 'portal_repeal_note'::text THEN 'not_current'::text
                    WHEN g.gone_everywhere THEN 'not_current'::text
                    WHEN cardinality(r.reach) = 0 THEN 'historical'::text
                    WHEN st.basis = 'pre_independence_not_from_a_consolidated_code'::text THEN 'historical'::text
                    WHEN st.basis ~ '^subordinate_[a-z]+_enabling_law_historical$'::text THEN 'historical'::text
                    WHEN i.status = 'in_force'::lifecycle_state THEN 'current'::text
                    ELSE 'current_unverified'::text
                END AS currency,
                CASE
                    WHEN i.status = 'repealed'::lifecycle_state THEN 'repealed'::text
                    WHEN i.status = 'lapsed'::lifecycle_state THEN 'ordinance_lapsed'::text
                    WHEN i.repealed_by_id IS NOT NULL THEN 'repealed_date_not_established'::text
                    WHEN sup.basis = 'later_law_records_expiry'::text THEN 'expired_recorded_by_later_law'::text
                    WHEN sup.basis = 'supersession_clause'::text THEN 'superseded_by_later_instrument'::text
                    WHEN sup.superseding_instrument_id IS NOT NULL THEN 'replaced_by_later_act'::text
                    WHEN st.basis = 'portal_repeal_note'::text THEN 'official_portal_marks_repealed'::text
                    WHEN g.gone_everywhere AND tx.all_outside_cantonments THEN 'repealed_outside_cantonments_official_print'::text
                    WHEN g.gone_everywhere AND tx.all_by_note THEN 'repealed_official_print_note'::text
                    WHEN g.gone_everywhere THEN 'repealed_in_each_territory'::text
                    WHEN cardinality(r.reach) = 0 THEN 'law_of_a_place_outside_pakistan'::text
                    WHEN st.basis = 'pre_independence_not_from_a_consolidated_code'::text THEN 'pre_1947_text_not_in_official_consolidation'::text
                    WHEN i.status = 'in_force'::lifecycle_state THEN st.basis
                    ELSE COALESCE(st.basis, 'not_assessed'::text)
                END AS reason,
                CASE
                    WHEN i.status = 'repealed'::lifecycle_state THEN i.repealed_on
                    WHEN i.status = 'lapsed'::lifecycle_state THEN ordinance_latest_lapse(i.jurisdiction::text, i.enacted_on, i.year::integer)
                    WHEN i.repealed_by_id IS NOT NULL THEN COALESCE(rep.commenced_on, rep.enacted_on, make_date(rep.year::integer, 1, 1))
                    WHEN sup.basis = 'later_law_records_expiry'::text THEN sup.stopped_by
                    WHEN sup.superseding_instrument_id IS NOT NULL THEN COALESCE(succ.enacted_on, make_date(succ.year::integer, 1, 1))
                    WHEN st.basis = 'portal_repeal_note'::text THEN COALESCE(o.fetched_at::date, CURRENT_DATE)
                    WHEN g.gone_everywhere THEN tx.last_exit
                    WHEN cardinality(r.reach) = 0 THEN '1947-08-15'::date
                    WHEN st.basis = 'pre_independence_not_from_a_consolidated_code'::text THEN '1947-08-15'::date
                    WHEN st.basis ~ '^subordinate_[a-z]+_enabling_law_historical$'::text THEN '1947-08-15'::date
                    ELSE NULL::date
                END AS not_current_from) c;
```

</details>

#### `v_instrument_duplicates` — view

Citations claimed by more than one document. The queue for identity resolution.

Columns: `jurisdiction` jurisdiction, `kind` instrument_kind, `number` text, `year` smallint, `documents` bigint, `instrument_ids` uuid[], `document_ids` bigint[], `a_title` text

<details><summary>Definition</summary>

```sql
SELECT jurisdiction,
    kind,
    number,
    year,
    count(*) AS documents,
    array_agg(id ORDER BY created_at) AS instrument_ids,
    array_agg(document_id ORDER BY created_at) AS document_ids,
    min(short_title) AS a_title
   FROM instrument
  WHERE number IS NOT NULL AND year IS NOT NULL AND is_active
  GROUP BY jurisdiction, kind, number, year
 HAVING count(*) > 1;
```

</details>

#### `v_instrument_historical` — view

Active instruments an active expression manifest declares historical (0064): the window [valid_from, valid_to) and the current expression of the same work. A library read lists or opens such an instrument only for an as_of inside the window.

Columns: `instrument_id` uuid, `document_id` bigint, `source_observation_id` bigint, `expression_ordinal` smallint, `manifest_id` uuid, `historical_validity` daterange, `valid_from` date, `valid_to` date, `current_source_observation_id` bigint, `current_expression_ordinal` smallint, `historical_basis` jsonb, `historical_owner_decision` jsonb

<details><summary>Definition</summary>

```sql
SELECT i.id AS instrument_id,
    i.document_id,
    i.source_observation_id,
    i.expression_ordinal,
    m.id AS manifest_id,
    m.historical_validity,
    lower(m.historical_validity) AS valid_from,
    upper(m.historical_validity) AS valid_to,
    m.current_source_observation_id,
    m.current_expression_ordinal,
    m.evidence -> 'historical_basis'::text AS historical_basis,
    m.evidence -> 'historical_owner_decision'::text AS historical_owner_decision
   FROM instrument_expression_manifest m
     JOIN instrument i ON i.source_observation_id = m.source_observation_id AND i.expression_ordinal = m.expression_ordinal AND i.is_active
  WHERE m.is_active AND m.historical_validity IS NOT NULL;
```

</details>

#### `v_instrument_metadata_current` — view

Columns: `id` bigint, `source_observation_id` bigint, `expression_ordinal` smallint, `field` text, `value` text, `assertion` text, `basis` text, `source_block_id` bigint, `source_page` integer, `quote` text, `method` text, `evidence` jsonb, `recorded_by` text, `recorded_at` timestamp with time zone, `instrument_id` uuid

<details><summary>Definition</summary>

```sql
WITH latest AS (
         SELECT DISTINCT ON (instrument_metadata_assertion.source_observation_id, instrument_metadata_assertion.expression_ordinal, instrument_metadata_assertion.field) instrument_metadata_assertion.id,
            instrument_metadata_assertion.source_observation_id,
            instrument_metadata_assertion.expression_ordinal,
            instrument_metadata_assertion.field,
            instrument_metadata_assertion.value,
            instrument_metadata_assertion.assertion,
            instrument_metadata_assertion.basis,
            instrument_metadata_assertion.source_block_id,
            instrument_metadata_assertion.source_page,
            instrument_metadata_assertion.quote,
            instrument_metadata_assertion.method,
            instrument_metadata_assertion.evidence,
            instrument_metadata_assertion.recorded_by,
            instrument_metadata_assertion.recorded_at
           FROM instrument_metadata_assertion
          ORDER BY instrument_metadata_assertion.source_observation_id, instrument_metadata_assertion.expression_ordinal, instrument_metadata_assertion.field, instrument_metadata_assertion.recorded_at DESC, instrument_metadata_assertion.id DESC
        )
 SELECT l.id,
    l.source_observation_id,
    l.expression_ordinal,
    l.field,
    l.value,
    l.assertion,
    l.basis,
    l.source_block_id,
    l.source_page,
    l.quote,
    l.method,
    l.evidence,
    l.recorded_by,
    l.recorded_at,
    i.id AS instrument_id
   FROM latest l
     JOIN instrument i ON i.source_observation_id = l.source_observation_id AND i.expression_ordinal = l.expression_ordinal AND i.is_active AND i.duplicate_of IS NULL
  WHERE l.assertion = 'asserted'::text;
```

</details>

#### `v_instrument_supersession_current` — view

Columns: `id` bigint, `superseded_observation_id` bigint, `superseded_expression_ordinal` smallint, `superseding_observation_id` bigint, `superseding_expression_ordinal` smallint, `superseded_title` text, `superseded_year` smallint, `superseding_title` text, `superseding_year` smallint, `matched_key` text, `basis` text, `assertion` text, `method` text, `evidence` jsonb, `recorded_by` text, `recorded_at` timestamp with time zone, `superseded_instrument_id` uuid, `superseding_instrument_id` uuid

<details><summary>Definition</summary>

```sql
WITH latest AS (
         SELECT DISTINCT ON (instrument_supersession.superseded_observation_id, instrument_supersession.superseded_expression_ordinal, instrument_supersession.superseding_observation_id, instrument_supersession.superseding_expression_ordinal) instrument_supersession.id,
            instrument_supersession.superseded_observation_id,
            instrument_supersession.superseded_expression_ordinal,
            instrument_supersession.superseding_observation_id,
            instrument_supersession.superseding_expression_ordinal,
            instrument_supersession.superseded_title,
            instrument_supersession.superseded_year,
            instrument_supersession.superseding_title,
            instrument_supersession.superseding_year,
            instrument_supersession.matched_key,
            instrument_supersession.basis,
            instrument_supersession.assertion,
            instrument_supersession.method,
            instrument_supersession.evidence,
            instrument_supersession.recorded_by,
            instrument_supersession.recorded_at
           FROM instrument_supersession
          ORDER BY instrument_supersession.superseded_observation_id, instrument_supersession.superseded_expression_ordinal, instrument_supersession.superseding_observation_id, instrument_supersession.superseding_expression_ordinal, instrument_supersession.recorded_at DESC, instrument_supersession.id DESC
        )
 SELECT l.id,
    l.superseded_observation_id,
    l.superseded_expression_ordinal,
    l.superseding_observation_id,
    l.superseding_expression_ordinal,
    l.superseded_title,
    l.superseded_year,
    l.superseding_title,
    l.superseding_year,
    l.matched_key,
    l.basis,
    l.assertion,
    l.method,
    l.evidence,
    l.recorded_by,
    l.recorded_at,
    old.id AS superseded_instrument_id,
    new.id AS superseding_instrument_id
   FROM latest l
     JOIN instrument old ON old.source_observation_id = l.superseded_observation_id AND old.expression_ordinal = l.superseded_expression_ordinal AND old.is_active AND old.duplicate_of IS NULL
     JOIN instrument new ON new.source_observation_id = l.superseding_observation_id AND new.expression_ordinal = l.superseding_expression_ordinal AND new.is_active AND new.duplicate_of IS NULL
  WHERE l.assertion = 'superseded'::text;
```

</details>

#### `v_judgment_coverage` — view

Columns: `court_code` text, `year` integer, `judgments_released` bigint, `first_decided` date, `last_decided` date

<details><summary>Definition</summary>

```sql
SELECT d.court_code,
        CASE
            WHEN j.decided_on_basis = 'undated'::text THEN NULL::integer
            ELSE EXTRACT(year FROM j.decided_on)::integer
        END AS year,
    count(*) FILTER (WHERE j.id IS NOT NULL) AS judgments_released,
    min(j.decided_on) FILTER (WHERE j.decided_on_basis <> 'undated'::text) AS first_decided,
    max(j.decided_on) FILTER (WHERE j.decided_on_basis <> 'undated'::text) AS last_decided
   FROM judgment_document d
     LEFT JOIN judgment j ON j.document_id = d.id AND j.is_active
  WHERE d.is_active AND d.outcome = 'parsed'::text
  GROUP BY d.court_code, (
        CASE
            WHEN j.decided_on_basis = 'undated'::text THEN NULL::integer
            ELSE EXTRACT(year FROM j.decided_on)::integer
        END);
```

</details>

#### `v_judgment_document_outcome` — view

Columns: `court_code` text, `outcome` text, `reason` text, `documents` bigint

<details><summary>Definition</summary>

```sql
SELECT court_code,
    outcome,
    COALESCE(split_part(hold_reason, ':'::text, 1), ''::text) AS reason,
    count(*) AS documents
   FROM judgment_document
  WHERE is_active
  GROUP BY court_code, outcome, (COALESCE(split_part(hold_reason, ':'::text, 1), ''::text));
```

</details>

#### `v_judicial_invalidation_verified` — view

Columns: `review_key` character(64), `decision` text, `provision_id` uuid, `extent` text, `extent_note` text, `effective_on` date, `appeal_state` text, `reviewer` text, `reviewed_at` timestamp with time zone

<details><summary>Definition</summary>

```sql
SELECT DISTINCT ON (review_key) review_key,
    decision,
    provision_id,
    extent,
    extent_note,
    effective_on,
    appeal_state,
    reviewer,
    reviewed_at
   FROM judicial_invalidation_review r
  ORDER BY review_key, reviewed_at DESC, id DESC;
```

</details>

#### `v_ocr_adjudication_evidence` — view

One row per OCR candidate page: the text the corpus holds now beside the text proposed, both confidences, the verifier's reason for review, and the source hash and page to check against. Decides nothing -- decision stays 'review' until a person writes to page_ocr_adjudication.

Columns: `candidate_id` bigint, `document_id` bigint, `sha256` character(64), `page_no` integer, `language` text, `lane` extraction_lane, `document_ocr_outcome` text, `document_ocr_problems` jsonb, `stored_text` text, `candidate_text` text, `stored_confidence` numeric, `candidate_confidence` numeric, `confidence_gain` numeric, `stored_blocks` bigint, `candidate_words` integer, `candidate_engine` text, `candidate_dpi` integer, `decision` text, `decision_reason` text, `decided_by` text, `decided_at` timestamp with time zone, `confidence_rank` bigint

<details><summary>Definition</summary>

```sql
WITH stored_page AS (
         SELECT b.document_id,
            b.page_no,
            string_agg(b.text, ' '::text ORDER BY b.reading_order) AS stored_text,
            avg(b.confidence) AS stored_confidence,
            count(*) AS stored_blocks
           FROM text_block b
             JOIN document d_1 ON d_1.id = b.document_id AND d_1.is_active
          GROUP BY b.document_id, b.page_no
        ), latest_decision AS (
         SELECT DISTINCT ON (page_ocr_adjudication.candidate_id) page_ocr_adjudication.candidate_id,
            page_ocr_adjudication.decision,
            page_ocr_adjudication.reason,
            page_ocr_adjudication.decided_by,
            page_ocr_adjudication.decided_at
           FROM page_ocr_adjudication
          ORDER BY page_ocr_adjudication.candidate_id, page_ocr_adjudication.decided_at DESC, page_ocr_adjudication.id DESC
        ), ocr_verdict AS (
         SELECT DISTINCT ON (extraction_verification.document_id) extraction_verification.document_id,
            extraction_verification.outcome,
            extraction_verification.problems
           FROM extraction_verification
          WHERE extraction_verification.verifier ~~ 'nizam.verify_ocr%'::text
          ORDER BY extraction_verification.document_id, extraction_verification.id DESC
        )
 SELECT c.id AS candidate_id,
    c.document_id,
    d.sha256,
    c.page_no,
    d.language,
    d.lane,
    v.outcome AS document_ocr_outcome,
    v.problems AS document_ocr_problems,
    s.stored_text,
    c.text AS candidate_text,
    round(s.stored_confidence, 4) AS stored_confidence,
    round(c.mean_confidence, 4) AS candidate_confidence,
    round(c.mean_confidence - s.stored_confidence, 4) AS confidence_gain,
    s.stored_blocks,
    c.word_count AS candidate_words,
    c.engine AS candidate_engine,
    c.dpi AS candidate_dpi,
    COALESCE(a.decision, 'review'::text) AS decision,
    a.reason AS decision_reason,
    a.decided_by,
    a.decided_at,
    dense_rank() OVER (PARTITION BY c.document_id, c.page_no ORDER BY c.mean_confidence DESC NULLS LAST, c.id) AS confidence_rank
   FROM page_ocr_candidate c
     JOIN document d ON d.id = c.document_id AND d.is_active
     LEFT JOIN stored_page s ON s.document_id = c.document_id AND s.page_no = c.page_no
     LEFT JOIN latest_decision a ON a.candidate_id = c.id
     LEFT JOIN ocr_verdict v ON v.document_id = c.document_id;
```

</details>

#### `v_ocr_adjudication_queue` — view

Q1's worklist: documents whose OCR verdict exists and says review, with the best candidate per page. mean_gain says what a decision is worth; pending_pages says how much is left to decide. Candidates for passed or never-verified documents stay in v_ocr_adjudication_evidence as evidence, but are not outstanding work.

Columns: `document_id` bigint, `sha256` bpchar, `language` text, `ocr_outcome` text, `candidate_pages` bigint, `pending_pages` bigint, `stored_confidence` numeric, `candidate_confidence` numeric, `mean_gain` numeric, `candidate_engine` text, `ocr_problems` text

<details><summary>Definition</summary>

```sql
SELECT document_id,
    max(sha256) AS sha256,
    max(language) AS language,
    max(document_ocr_outcome) AS ocr_outcome,
    count(*) AS candidate_pages,
    count(*) FILTER (WHERE decision = 'review'::text) AS pending_pages,
    round(avg(stored_confidence), 4) AS stored_confidence,
    round(avg(candidate_confidence), 4) AS candidate_confidence,
    round(avg(confidence_gain), 4) AS mean_gain,
    max(candidate_engine) AS candidate_engine,
    max(document_ocr_problems::text) AS ocr_problems
   FROM v_ocr_adjudication_evidence e
  WHERE confidence_rank = 1 AND document_ocr_outcome IS NOT NULL AND document_ocr_outcome <> 'passed'::text
  GROUP BY document_id;
```

</details>

#### `v_official_print_repeal_note_current` — view

Columns: `id` bigint, `repealed_observation_id` bigint, `repealed_expression_ordinal` smallint, `territory` text, `scope` text, `effective_from` date, `effective_from_basis` text, `note_text` text, `repealed_by_printed` text, `print_url` text, `print_sha256` text, `print_page` integer, `print_fetched_at` timestamp with time zone, `print_archive_path` text, `assertion` text, `method` text, `evidence` jsonb, `recorded_by` text, `recorded_at` timestamp with time zone, `repealed_instrument_id` uuid

<details><summary>Definition</summary>

```sql
WITH latest AS (
         SELECT DISTINCT ON (official_print_repeal_note.repealed_observation_id, official_print_repeal_note.repealed_expression_ordinal, official_print_repeal_note.territory) official_print_repeal_note.id,
            official_print_repeal_note.repealed_observation_id,
            official_print_repeal_note.repealed_expression_ordinal,
            official_print_repeal_note.territory,
            official_print_repeal_note.scope,
            official_print_repeal_note.effective_from,
            official_print_repeal_note.effective_from_basis,
            official_print_repeal_note.note_text,
            official_print_repeal_note.repealed_by_printed,
            official_print_repeal_note.print_url,
            official_print_repeal_note.print_sha256,
            official_print_repeal_note.print_page,
            official_print_repeal_note.print_fetched_at,
            official_print_repeal_note.print_archive_path,
            official_print_repeal_note.assertion,
            official_print_repeal_note.method,
            official_print_repeal_note.evidence,
            official_print_repeal_note.recorded_by,
            official_print_repeal_note.recorded_at
           FROM official_print_repeal_note
          ORDER BY official_print_repeal_note.repealed_observation_id, official_print_repeal_note.repealed_expression_ordinal, official_print_repeal_note.territory, official_print_repeal_note.recorded_at DESC, official_print_repeal_note.id DESC
        )
 SELECT l.id,
    l.repealed_observation_id,
    l.repealed_expression_ordinal,
    l.territory,
    l.scope,
    l.effective_from,
    l.effective_from_basis,
    l.note_text,
    l.repealed_by_printed,
    l.print_url,
    l.print_sha256,
    l.print_page,
    l.print_fetched_at,
    l.print_archive_path,
    l.assertion,
    l.method,
    l.evidence,
    l.recorded_by,
    l.recorded_at,
    repealed.id AS repealed_instrument_id
   FROM latest l
     JOIN instrument repealed ON repealed.source_observation_id = l.repealed_observation_id AND repealed.expression_ordinal = l.repealed_expression_ordinal AND repealed.is_active AND repealed.duplicate_of IS NULL
  WHERE l.assertion = 'repealed'::text;
```

</details>

#### `v_page_ocr_candidate_review` — view

Ranked OCR review workbench. Rank and confidence aid triage and never authorize automatic promotion.

Columns: `id` bigint, `document_id` bigint, `page_no` integer, `engine` text, `languages` text, `dpi` integer, `text` text, `mean_confidence` numeric(5,4), `word_count` integer, `blocks` jsonb, `created_at` timestamp with time zone, `origin_document_id` bigint, `decision` text, `decision_reason` text, `decision_evidence` jsonb, `decided_by` text, `decided_at` timestamp with time zone, `active_page_char_count` integer, `candidate_count` bigint, `confidence_rank` bigint

<details><summary>Definition</summary>

```sql
WITH latest_decision AS (
         SELECT DISTINCT ON (page_ocr_adjudication.candidate_id) page_ocr_adjudication.candidate_id,
            page_ocr_adjudication.decision,
            page_ocr_adjudication.reason,
            page_ocr_adjudication.evidence,
            page_ocr_adjudication.decided_by,
            page_ocr_adjudication.decided_at
           FROM page_ocr_adjudication
          ORDER BY page_ocr_adjudication.candidate_id, page_ocr_adjudication.decided_at DESC, page_ocr_adjudication.id DESC
        ), ranked AS (
         SELECT c.id,
            c.document_id,
            c.page_no,
            c.engine,
            c.languages,
            c.dpi,
            c.text,
            c.mean_confidence,
            c.word_count,
            c.blocks,
            c.created_at,
            c.origin_document_id,
            COALESCE(a.decision, 'review'::text) AS decision,
            a.reason AS decision_reason,
            a.evidence AS decision_evidence,
            a.decided_by,
            a.decided_at,
            p.char_count AS active_page_char_count,
            count(*) OVER (PARTITION BY c.document_id, c.page_no) AS candidate_count,
            dense_rank() OVER (PARTITION BY c.document_id, c.page_no ORDER BY (COALESCE(a.decision, 'review'::text) = 'accepted'::text) DESC, c.mean_confidence DESC NULLS LAST, c.word_count DESC, c.id) AS confidence_rank
           FROM page_ocr_candidate c
             JOIN page p ON p.document_id = c.document_id AND p.page_no = c.page_no
             LEFT JOIN latest_decision a ON a.candidate_id = c.id
        )
 SELECT id,
    document_id,
    page_no,
    engine,
    languages,
    dpi,
    text,
    mean_confidence,
    word_count,
    blocks,
    created_at,
    origin_document_id,
    decision,
    decision_reason,
    decision_evidence,
    decided_by,
    decided_at,
    active_page_char_count,
    candidate_count,
    confidence_rank
   FROM ranked;
```

</details>

#### `v_provision` — view

Every provision with its currently-operative text. Read this, never the base table (INV-5).

Columns: `provision_id` uuid, `instrument_id` uuid, `jurisdiction` jurisdiction, `instrument_kind` instrument_kind, `short_title` text, `year` smallint, `path` ltree, `depth` integer, `kind` provision_kind, `label` text, `heading` text, `ordinal` integer, `first_page` integer, `last_page` integer, `text` text, `validity` daterange, `document_id` bigint

<details><summary>Definition</summary>

```sql
SELECT p.id AS provision_id,
    i.id AS instrument_id,
    i.jurisdiction,
    i.kind AS instrument_kind,
    i.short_title,
    i.year,
    p.path,
    nlevel(p.path) AS depth,
    p.kind,
    p.label,
    p.heading,
    p.ordinal,
    p.first_page,
    p.last_page,
    v.text_normalised AS text,
    v.validity,
    i.document_id
   FROM provision p
     JOIN instrument i ON i.id = p.instrument_id AND i.is_active
     LEFT JOIN LATERAL ( SELECT pv.id,
            pv.provision_id,
            pv.validity,
            pv.text_en,
            pv.text_ur,
            pv.text_normalised,
            pv.operation,
            pv.amended_by_id,
            pv.amendment_note,
            pv.extraction_conf,
            pv.verified_by,
            pv.verified_at,
            pv.created_at
           FROM provision_version pv
          WHERE pv.provision_id = p.id AND upper_inf(pv.validity)
          ORDER BY (lower(pv.validity)) DESC
         LIMIT 1) v ON true;
```

</details>

#### `v_provision_area_amendment_current` — view

Columns: `id` bigint, `amended_observation_id` bigint, `amended_expression_ordinal` smallint, `amended_relative_path` text, `amending_observation_id` bigint, `amending_expression_ordinal` smallint, `amending_source_block_id` bigint, `amending_relative_path` text, `territory` text, `effect` text, `clause_text` text, `matched_title` text, `matched_year` smallint, `assertion` text, `method` text, `evidence` jsonb, `recorded_by` text, `recorded_at` timestamp with time zone, `amended_instrument_id` uuid, `amending_instrument_id` uuid, `provision_id` uuid, `provision_path` ltree, `effective_from` date

<details><summary>Definition</summary>

```sql
WITH latest AS (
         SELECT DISTINCT ON (provision_area_amendment.amended_observation_id, provision_area_amendment.amended_expression_ordinal, provision_area_amendment.amended_relative_path, provision_area_amendment.territory, provision_area_amendment.amending_observation_id, provision_area_amendment.amending_expression_ordinal, provision_area_amendment.amending_relative_path, provision_area_amendment.effect) provision_area_amendment.id,
            provision_area_amendment.amended_observation_id,
            provision_area_amendment.amended_expression_ordinal,
            provision_area_amendment.amended_relative_path,
            provision_area_amendment.amending_observation_id,
            provision_area_amendment.amending_expression_ordinal,
            provision_area_amendment.amending_source_block_id,
            provision_area_amendment.amending_relative_path,
            provision_area_amendment.territory,
            provision_area_amendment.effect,
            provision_area_amendment.clause_text,
            provision_area_amendment.matched_title,
            provision_area_amendment.matched_year,
            provision_area_amendment.assertion,
            provision_area_amendment.method,
            provision_area_amendment.evidence,
            provision_area_amendment.recorded_by,
            provision_area_amendment.recorded_at
           FROM provision_area_amendment
          ORDER BY provision_area_amendment.amended_observation_id, provision_area_amendment.amended_expression_ordinal, provision_area_amendment.amended_relative_path, provision_area_amendment.territory, provision_area_amendment.amending_observation_id, provision_area_amendment.amending_expression_ordinal, provision_area_amendment.amending_relative_path, provision_area_amendment.effect, provision_area_amendment.recorded_at DESC, provision_area_amendment.id DESC
        )
 SELECT l.id,
    l.amended_observation_id,
    l.amended_expression_ordinal,
    l.amended_relative_path,
    l.amending_observation_id,
    l.amending_expression_ordinal,
    l.amending_source_block_id,
    l.amending_relative_path,
    l.territory,
    l.effect,
    l.clause_text,
    l.matched_title,
    l.matched_year,
    l.assertion,
    l.method,
    l.evidence,
    l.recorded_by,
    l.recorded_at,
    amended.id AS amended_instrument_id,
    amending.id AS amending_instrument_id,
    p.id AS provision_id,
    p.path AS provision_path,
    COALESCE(amending.commenced_on, amending.enacted_on, make_date(amending.year::integer, 1, 1)) AS effective_from
   FROM latest l
     JOIN instrument amended ON amended.source_observation_id = l.amended_observation_id AND amended.expression_ordinal = l.amended_expression_ordinal AND amended.is_active AND amended.duplicate_of IS NULL
     JOIN instrument amending ON amending.source_observation_id = l.amending_observation_id AND amending.expression_ordinal = l.amending_expression_ordinal AND amending.is_active AND amending.duplicate_of IS NULL
     JOIN provision p ON p.instrument_id = amended.id AND p.is_active AND subpath(p.path, 3)::text = l.amended_relative_path
  WHERE l.assertion = 'recorded'::text;
```

</details>

#### `v_provision_repeal_current` — view

Columns: `id` bigint, `repealed_observation_id` bigint, `repealed_expression_ordinal` smallint, `repealed_relative_path` text, `repealed_unit_as_printed` text, `repealing_observation_id` bigint, `repealing_expression_ordinal` smallint, `repealing_source_block_id` bigint, `repealing_relative_path` text, `territory` text, `clause_text` text, `verb` text, `matched_title` text, `matched_year` smallint, `repealed_on` date, `repealed_on_basis` text, `assertion` text, `method` text, `evidence` jsonb, `recorded_by` text, `recorded_at` timestamp with time zone, `repealed_instrument_id` uuid, `repealing_instrument_id` uuid, `provision_id` uuid, `provision_path` ltree, `effective_from` date

<details><summary>Definition</summary>

```sql
WITH latest AS (
         SELECT DISTINCT ON (provision_repeal.repealed_observation_id, provision_repeal.repealed_expression_ordinal, provision_repeal.repealed_relative_path, (COALESCE(provision_repeal.territory, '*'::text)), provision_repeal.repealing_observation_id, provision_repeal.repealing_expression_ordinal, provision_repeal.repealing_relative_path) provision_repeal.id,
            provision_repeal.repealed_observation_id,
            provision_repeal.repealed_expression_ordinal,
            provision_repeal.repealed_relative_path,
            provision_repeal.repealed_unit_as_printed,
            provision_repeal.repealing_observation_id,
            provision_repeal.repealing_expression_ordinal,
            provision_repeal.repealing_source_block_id,
            provision_repeal.repealing_relative_path,
            provision_repeal.territory,
            provision_repeal.clause_text,
            provision_repeal.verb,
            provision_repeal.matched_title,
            provision_repeal.matched_year,
            provision_repeal.repealed_on,
            provision_repeal.repealed_on_basis,
            provision_repeal.assertion,
            provision_repeal.method,
            provision_repeal.evidence,
            provision_repeal.recorded_by,
            provision_repeal.recorded_at
           FROM provision_repeal
          ORDER BY provision_repeal.repealed_observation_id, provision_repeal.repealed_expression_ordinal, provision_repeal.repealed_relative_path, (COALESCE(provision_repeal.territory, '*'::text)), provision_repeal.repealing_observation_id, provision_repeal.repealing_expression_ordinal, provision_repeal.repealing_relative_path, provision_repeal.recorded_at DESC, provision_repeal.id DESC
        )
 SELECT l.id,
    l.repealed_observation_id,
    l.repealed_expression_ordinal,
    l.repealed_relative_path,
    l.repealed_unit_as_printed,
    l.repealing_observation_id,
    l.repealing_expression_ordinal,
    l.repealing_source_block_id,
    l.repealing_relative_path,
    l.territory,
    l.clause_text,
    l.verb,
    l.matched_title,
    l.matched_year,
    l.repealed_on,
    l.repealed_on_basis,
    l.assertion,
    l.method,
    l.evidence,
    l.recorded_by,
    l.recorded_at,
    repealed.id AS repealed_instrument_id,
    repealing.id AS repealing_instrument_id,
    p.id AS provision_id,
    p.path AS provision_path,
    COALESCE(l.repealed_on, repealing.commenced_on, repealing.enacted_on, make_date(repealing.year::integer, 1, 1)) AS effective_from
   FROM latest l
     JOIN instrument repealed ON repealed.source_observation_id = l.repealed_observation_id AND repealed.expression_ordinal = l.repealed_expression_ordinal AND repealed.is_active AND repealed.duplicate_of IS NULL
     JOIN instrument repealing ON repealing.source_observation_id = l.repealing_observation_id AND repealing.expression_ordinal = l.repealing_expression_ordinal AND repealing.is_active AND repealing.duplicate_of IS NULL
     JOIN provision p ON p.instrument_id = repealed.id AND p.is_active AND subpath(p.path, 3)::text = l.repealed_relative_path
  WHERE l.assertion = 'repealed'::text;
```

</details>

#### `v_provision_source` — view

The blocks a provision was built from -- its evidence trail to the page.

Columns: `provision_id` uuid, `blocks` bigint, `first_page` integer, `last_page` integer, `chars` bigint, `block_ids` bigint[]

<details><summary>Definition</summary>

```sql
SELECT pb.provision_id,
    count(*) AS blocks,
    min(t.page_no) AS first_page,
    max(t.page_no) AS last_page,
    sum(pb.chars) AS chars,
    array_agg(t.id ORDER BY t.reading_order) AS block_ids
   FROM provision_block pb
     JOIN block_assignment_set s ON s.id = pb.assignment_set_id AND s.is_active
     JOIN text_block t ON t.id = pb.block_id
  WHERE pb.provision_id IS NOT NULL
  GROUP BY pb.provision_id;
```

</details>

#### `v_provision_survival_current` — view

Columns: `id` bigint, `survived_observation_id` bigint, `survived_expression_ordinal` smallint, `survived_relative_path` text, `subtree` boolean, `unit_as_printed` text, `repealing_observation_id` bigint, `repealing_expression_ordinal` smallint, `repealing_source_block_id` bigint, `repealing_relative_path` text, `clause_text` text, `matched_title` text, `matched_year` smallint, `assertion` text, `method` text, `evidence` jsonb, `recorded_by` text, `recorded_at` timestamp with time zone, `survived_instrument_id` uuid, `repealing_instrument_id` uuid, `provision_id` uuid, `provision_path` ltree

<details><summary>Definition</summary>

```sql
WITH latest AS (
         SELECT DISTINCT ON (provision_survival.survived_observation_id, provision_survival.survived_expression_ordinal, provision_survival.survived_relative_path, provision_survival.repealing_observation_id, provision_survival.repealing_expression_ordinal, provision_survival.repealing_relative_path) provision_survival.id,
            provision_survival.survived_observation_id,
            provision_survival.survived_expression_ordinal,
            provision_survival.survived_relative_path,
            provision_survival.subtree,
            provision_survival.unit_as_printed,
            provision_survival.repealing_observation_id,
            provision_survival.repealing_expression_ordinal,
            provision_survival.repealing_source_block_id,
            provision_survival.repealing_relative_path,
            provision_survival.clause_text,
            provision_survival.matched_title,
            provision_survival.matched_year,
            provision_survival.assertion,
            provision_survival.method,
            provision_survival.evidence,
            provision_survival.recorded_by,
            provision_survival.recorded_at
           FROM provision_survival
          ORDER BY provision_survival.survived_observation_id, provision_survival.survived_expression_ordinal, provision_survival.survived_relative_path, provision_survival.repealing_observation_id, provision_survival.repealing_expression_ordinal, provision_survival.repealing_relative_path, provision_survival.recorded_at DESC, provision_survival.id DESC
        )
 SELECT l.id,
    l.survived_observation_id,
    l.survived_expression_ordinal,
    l.survived_relative_path,
    l.subtree,
    l.unit_as_printed,
    l.repealing_observation_id,
    l.repealing_expression_ordinal,
    l.repealing_source_block_id,
    l.repealing_relative_path,
    l.clause_text,
    l.matched_title,
    l.matched_year,
    l.assertion,
    l.method,
    l.evidence,
    l.recorded_by,
    l.recorded_at,
    survived.id AS survived_instrument_id,
    repealing.id AS repealing_instrument_id,
    p.id AS provision_id,
    p.path AS provision_path
   FROM latest l
     JOIN instrument survived ON survived.source_observation_id = l.survived_observation_id AND survived.expression_ordinal = l.survived_expression_ordinal AND survived.is_active AND survived.duplicate_of IS NULL
     JOIN instrument repealing ON repealing.source_observation_id = l.repealing_observation_id AND repealing.expression_ordinal = l.repealing_expression_ordinal AND repealing.is_active AND repealing.duplicate_of IS NULL
     JOIN provision p ON p.instrument_id = survived.id AND p.is_active AND subpath(p.path, 3)::text = l.survived_relative_path
  WHERE l.assertion = 'survives'::text;
```

</details>

#### `v_release_document` — view

Active extraction revisions whose newest required independent evidence all passes.

Columns: `document_id` bigint, `sha256` character(64), `source_id` text, `title` text, `year` text, `doc_type` text, `source_observation_id` bigint, `canonical_url` text, `archive_path` text, `language` text, `page_count` integer, `char_count` bigint, `printable_ratio` numeric(6,4), `empty_pages` integer, `lane` extraction_lane, `extractor` text, `extracted_at` timestamp with time zone, `byte_length` bigint

<details><summary>Definition</summary>

```sql
SELECT d.document_id,
    d.sha256,
    d.source_id,
    d.title,
    d.year,
    d.doc_type,
    d.source_observation_id,
    d.canonical_url,
    d.archive_path,
    d.language,
    d.page_count,
    d.char_count,
    d.printable_ratio,
    d.empty_pages,
    d.lane,
    d.extractor,
    d.extracted_at,
    d.byte_length
   FROM v_document d
     JOIN v_document_quality_status q ON q.document_id = d.document_id
  WHERE q.overall_outcome = 'passed'::text;
```

</details>

#### `v_release_instrument` — view

One row per released instrument: active, not a duplicate, quality passed, at least one segmented run, no pending TOC/structural/boundary decision.

Columns: `id` uuid, `jurisdiction` jurisdiction, `kind` instrument_kind, `number` text, `year` smallint, `short_title` text, `long_title` text, `preamble` text, `enacted_on` date, `commenced_on` date, `gazette_ref` text, `status` lifecycle_state, `repealed_on` date, `repealed_by_id` uuid, `scope` text, `published` boolean, `source_sha256` character(64), `document_id` bigint, `source_url` text, `extraction_conf` real, `created_at` timestamp with time zone, `duplicate_of` uuid, `source_observation_id` bigint, `is_active` boolean, `supersedes_instrument_id` uuid, `retired_at` timestamp with time zone, `verification_state` text, `expression_ordinal` smallint, `source_start_block_id` bigint, `source_end_block_id` bigint, `expression_role` text, `display_title` text, `text_language` text

<details><summary>Definition</summary>

```sql
SELECT i.id,
    i.jurisdiction,
    i.kind,
    i.number,
    i.year,
    i.short_title,
    i.long_title,
    i.preamble,
    i.enacted_on,
    i.commenced_on,
    i.gazette_ref,
    i.status,
    i.repealed_on,
    i.repealed_by_id,
    i.scope,
    i.published,
    i.source_sha256,
    i.document_id,
    i.source_url,
    i.extraction_conf,
    i.created_at,
    i.duplicate_of,
    i.source_observation_id,
    i.is_active,
    i.supersedes_instrument_id,
    i.retired_at,
    i.verification_state,
    i.expression_ordinal,
    i.source_start_block_id,
    i.source_end_block_id,
    i.expression_role,
    i.display_title,
    i.text_language
   FROM instrument i
     JOIN v_document_quality_status q ON q.document_id = i.document_id
  WHERE i.is_active AND i.duplicate_of IS NULL AND q.overall_outcome = 'passed'::text AND (EXISTS ( SELECT 1
           FROM segmentation_run r
          WHERE r.instrument_id = i.id AND r.outcome = 'segmented'::text)) AND NOT (EXISTS ( SELECT 1
           FROM v_toc_gap_pending t
          WHERE t.instrument_id = i.id)) AND NOT (EXISTS ( SELECT 1
           FROM v_structural_adjudication_pending s
          WHERE s.instrument_id = i.id)) AND NOT (EXISTS ( SELECT 1
           FROM v_boundary_adjudication_pending b
          WHERE b.instrument_id = i.id)) AND NOT (EXISTS ( SELECT 1
           FROM v_source_not_law_current n
          WHERE n.source_observation_id = i.source_observation_id AND n.assertion = 'excluded'::text));
```

</details>

#### `v_release_judgment` — view

Columns: `id` uuid, `decided_on` date, `document_id` bigint, `court_code` text, `seat` text, `decided_on_basis` text, `decided_on_printed` text, `hearing_on` date, `jurisdiction_printed` text, `case_no_printed` text, `case_type_code` text, `case_number` text, `case_year` smallint, `bench_printed` text[], `bench_size` smallint, `reported_flag` boolean, `disposition` text, `disposition_printed` text, `neutral_citation` text, `parties_raw` text, `parties_display` text, `publish_scope` text, `parser` text, `is_active` boolean, `retired_at` timestamp with time zone, `created_at` timestamp with time zone, `undated_reason` text, `decided_not_before` date, `decided_not_before_basis` text, `decision_date` date

<details><summary>Definition</summary>

```sql
SELECT j.id,
    j.decided_on,
    j.document_id,
    j.court_code,
    j.seat,
    j.decided_on_basis,
    j.decided_on_printed,
    j.hearing_on,
    j.jurisdiction_printed,
    j.case_no_printed,
    j.case_type_code,
    j.case_number,
    j.case_year,
    j.bench_printed,
    j.bench_size,
    j.reported_flag,
    j.disposition,
    j.disposition_printed,
    j.neutral_citation,
    j.parties_raw,
    j.parties_display,
    j.publish_scope,
    j.parser,
    j.is_active,
    j.retired_at,
    j.created_at,
    j.undated_reason,
    j.decided_not_before,
    j.decided_not_before_basis,
        CASE
            WHEN j.decided_on_basis = 'undated'::text THEN NULL::date
            ELSE j.decided_on
        END AS decision_date
   FROM judgment j
     JOIN judgment_document d ON d.id = j.document_id
  WHERE j.is_active AND d.is_active AND d.outcome = 'parsed'::text;
```

</details>

#### `v_release_judgment_paragraph` — view

Columns: `id` uuid, `decided_on` date, `judgment_id` uuid, `opinion_id` uuid, `ordinal` integer, `kind` text, `printed_no` text, `role` text, `page_first` integer, `page_last` integer, `first_block` integer, `last_block` integer, `text` text

<details><summary>Definition</summary>

```sql
SELECT p.id,
    p.decided_on,
    p.judgment_id,
    p.opinion_id,
    p.ordinal,
    p.kind,
    p.printed_no,
    p.role,
    p.page_first,
    p.page_last,
    p.first_block,
    p.last_block,
    p.text
   FROM judgment_paragraph p
     JOIN v_release_judgment j ON j.id = p.judgment_id AND j.decided_on = p.decided_on;
```

</details>

#### `v_release_page` — view

Pages of quality-passed active extraction revisions; production-safe read boundary.

Columns: `document_id` bigint, `page_no` integer, `width` numeric(9,3), `height` numeric(9,3), `char_count` integer, `lane` extraction_lane, `crop_box` numeric(9,3)[], `media_box` numeric(9,3)[]

<details><summary>Definition</summary>

```sql
SELECT p.document_id,
    p.page_no,
    p.width,
    p.height,
    p.char_count,
    p.lane,
    p.crop_box,
    p.media_box
   FROM page p
     JOIN v_document_quality_status q ON q.document_id = p.document_id
  WHERE q.overall_outcome = 'passed'::text;
```

</details>

#### `v_release_provision` — view

Columns: `id` uuid, `instrument_id` uuid, `parent_id` uuid, `path` ltree, `kind` provision_kind, `label` text, `heading` text, `marginal_note` text, `ordinal` integer, `first_page` integer, `last_page` integer, `first_block` bigint, `is_active` boolean

<details><summary>Definition</summary>

```sql
SELECT p.id,
    p.instrument_id,
    p.parent_id,
    p.path,
    p.kind,
    p.label,
    p.heading,
    p.marginal_note,
    p.ordinal,
    p.first_page,
    p.last_page,
    p.first_block,
    p.is_active
   FROM provision p
     JOIN v_release_instrument i ON i.id = p.instrument_id
  WHERE p.is_active;
```

</details>

#### `v_release_provision_version` — view

Columns: `id` uuid, `provision_id` uuid, `validity` daterange, `text_en` text, `text_ur` text, `text_normalised` text, `operation` version_op, `amended_by_id` uuid, `amendment_note` text, `extraction_conf` real, `verified_by` text, `verified_at` timestamp with time zone, `created_at` timestamp with time zone

<details><summary>Definition</summary>

```sql
SELECT v.id,
    v.provision_id,
    v.validity,
    v.text_en,
    v.text_ur,
    v.text_normalised,
    v.operation,
    v.amended_by_id,
    v.amendment_note,
    v.extraction_conf,
    v.verified_by,
    v.verified_at,
    v.created_at
   FROM provision_version v
     JOIN v_release_provision p ON p.id = v.provision_id;
```

</details>

#### `v_release_text_block` — view

Blocks of quality-passed active extraction revisions; production-safe read boundary.

Columns: `id` bigint, `document_id` bigint, `page_no` integer, `block_no` integer, `reading_order` integer, `x0` numeric(9,3), `y0` numeric(9,3), `x1` numeric(9,3), `y1` numeric(9,3), `text` text, `script` text, `confidence` numeric(4,3), `inside_cropbox` boolean

<details><summary>Definition</summary>

```sql
SELECT b.id,
    b.document_id,
    b.page_no,
    b.block_no,
    b.reading_order,
    b.x0,
    b.y0,
    b.x1,
    b.y1,
    b.text,
    b.script,
    b.confidence,
    b.inside_cropbox
   FROM text_block b
     JOIN v_document_quality_status q ON q.document_id = b.document_id
  WHERE q.overall_outcome = 'passed'::text;
```

</details>

#### `v_segmentation_health` — view

Columns: `jurisdiction` jurisdiction, `instruments` bigint, `provisions` bigint, `sections` bigint, `mean_toc_agreement` numeric, `with_contents` bigint

<details><summary>Definition</summary>

```sql
SELECT i.jurisdiction,
    count(DISTINCT i.id) AS instruments,
    count(p.id) AS provisions,
    count(p.id) FILTER (WHERE p.kind = 'section'::provision_kind) AS sections,
    round(avg(r.toc_agreement) FILTER (WHERE r.toc_found), 4) AS mean_toc_agreement,
    count(DISTINCT i.id) FILTER (WHERE r.toc_found) AS with_contents
   FROM instrument i
     LEFT JOIN provision p ON p.instrument_id = i.id
     LEFT JOIN LATERAL ( SELECT s.id,
            s.document_id,
            s.instrument_id,
            s.segmenter,
            s.outcome,
            s.reason,
            s.provisions,
            s.sections,
            s.max_depth,
            s.body_starts_page,
            s.toc_found,
            s.toc_entries,
            s.toc_matched,
            s.toc_missing,
            s.toc_extra,
            s.toc_agreement,
            s.detail,
            s.duration_ms,
            s.run_at,
            s.source_observation_id
           FROM segmentation_run s
          WHERE s.instrument_id = i.id
          ORDER BY s.run_at DESC
         LIMIT 1) r ON true
  WHERE i.is_active
  GROUP BY i.jurisdiction;
```

</details>

#### `v_segmentation_profile_latest` — view

Columns: `id` bigint, `source_observation_id` bigint, `profile` text, `reason` text, `evidence` jsonb, `pinned_by` text, `pinned_at` timestamp with time zone, `supersedes_id` bigint

<details><summary>Definition</summary>

```sql
SELECT DISTINCT ON (source_observation_id) id,
    source_observation_id,
    profile,
    reason,
    evidence,
    pinned_by,
    pinned_at,
    supersedes_id
   FROM segmentation_profile_pin p
  ORDER BY source_observation_id, pinned_at DESC, id DESC;
```

</details>

#### `v_shown_judgment` — view

Columns: `id` uuid, `decided_on` date, `document_id` bigint, `court_code` text, `seat` text, `decided_on_basis` text, `decided_on_printed` text, `hearing_on` date, `jurisdiction_printed` text, `case_no_printed` text, `case_type_code` text, `case_number` text, `case_year` smallint, `bench_printed` text[], `bench_size` smallint, `reported_flag` boolean, `disposition` text, `disposition_printed` text, `neutral_citation` text, `parties_raw` text, `parties_display` text, `publish_scope` text, `parser` text, `is_active` boolean, `retired_at` timestamp with time zone, `created_at` timestamp with time zone, `undated_reason` text, `decided_not_before` date, `decided_not_before_basis` text, `decision_date` date

<details><summary>Definition</summary>

```sql
SELECT id,
    decided_on,
    document_id,
    court_code,
    seat,
    decided_on_basis,
    decided_on_printed,
    hearing_on,
    jurisdiction_printed,
    case_no_printed,
    case_type_code,
    case_number,
    case_year,
    bench_printed,
    bench_size,
    reported_flag,
    disposition,
    disposition_printed,
    neutral_citation,
    parties_raw,
    parties_display,
    publish_scope,
    parser,
    is_active,
    retired_at,
    created_at,
    undated_reason,
    decided_not_before,
    decided_not_before_basis,
    decision_date
   FROM v_release_judgment j
  WHERE NOT (EXISTS ( SELECT 1
           FROM judgment_relation r
          WHERE r.judgment_id = j.id AND r.decided_on = j.decided_on AND r.relation = 'copy_of'::text));
```

</details>

#### `v_source_incompleteness_latest` — view

Columns: `id` bigint, `source_observation_id` bigint, `document_id` bigint, `resolution` text, `complete_document_id` bigint, `body_stops_at` text, `promised_top` text, `observed` text, `attempts_considered` integer, `first_attempt_at` timestamp with time zone, `last_attempt_at` timestamp with time zone, `observed_error` text, `evidence` jsonb, `asserted_by` text, `asserted_at` timestamp with time zone, `supersedes_id` bigint

<details><summary>Definition</summary>

```sql
SELECT DISTINCT ON (source_observation_id) id,
    source_observation_id,
    document_id,
    resolution,
    complete_document_id,
    body_stops_at,
    promised_top,
    observed,
    attempts_considered,
    first_attempt_at,
    last_attempt_at,
    observed_error,
    evidence,
    asserted_by,
    asserted_at,
    supersedes_id
   FROM source_incompleteness s
  ORDER BY source_observation_id, asserted_at DESC, id DESC;
```

</details>

#### `v_source_incompleteness_open` — view

Columns: `id` bigint, `source_observation_id` bigint, `document_id` bigint, `resolution` text, `complete_document_id` bigint, `body_stops_at` text, `promised_top` text, `observed` text, `attempts_considered` integer, `first_attempt_at` timestamp with time zone, `last_attempt_at` timestamp with time zone, `observed_error` text, `evidence` jsonb, `asserted_by` text, `asserted_at` timestamp with time zone, `supersedes_id` bigint, `source_id` text, `canonical_url` text, `title` text

<details><summary>Definition</summary>

```sql
SELECT s.id,
    s.source_observation_id,
    s.document_id,
    s.resolution,
    s.complete_document_id,
    s.body_stops_at,
    s.promised_top,
    s.observed,
    s.attempts_considered,
    s.first_attempt_at,
    s.last_attempt_at,
    s.observed_error,
    s.evidence,
    s.asserted_by,
    s.asserted_at,
    s.supersedes_id,
    o.source_id,
    o.canonical_url,
    o.source_metadata ->> 'title'::text AS title
   FROM v_source_incompleteness_latest s
     JOIN source_observation o ON o.id = s.source_observation_id
  WHERE s.resolution = 'no_complete_copy_acquired'::text;
```

</details>

#### `v_source_not_law_current` — view

Columns: `id` bigint, `source_observation_id` bigint, `document_id` bigint, `kind` text, `assertion` text, `quote` text, `source_block_id` bigint, `source_page` integer, `method` text, `evidence` jsonb, `recorded_by` text, `recorded_at` timestamp with time zone

<details><summary>Definition</summary>

```sql
SELECT DISTINCT ON (source_observation_id) id,
    source_observation_id,
    document_id,
    kind,
    assertion,
    quote,
    source_block_id,
    source_page,
    method,
    evidence,
    recorded_by,
    recorded_at
   FROM source_not_law
  ORDER BY source_observation_id, recorded_at DESC, id DESC;
```

</details>

#### `v_statutory_repeal_current` — view

Columns: `id` bigint, `repealed_observation_id` bigint, `repealed_expression_ordinal` smallint, `repealing_observation_id` bigint, `repealing_expression_ordinal` smallint, `repealing_source_block_id` bigint, `repealing_relative_path` text, `clause_text` text, `matched_title` text, `matched_year` smallint, `repealed_on` date, `repealed_on_basis` text, `assertion` text, `method` text, `evidence` jsonb, `recorded_by` text, `recorded_at` timestamp with time zone, `repealed_instrument_id` uuid, `repealing_instrument_id` uuid

<details><summary>Definition</summary>

```sql
WITH latest AS (
         SELECT DISTINCT ON (statutory_repeal.repealed_observation_id, statutory_repeal.repealed_expression_ordinal, statutory_repeal.repealing_observation_id, statutory_repeal.repealing_expression_ordinal, statutory_repeal.repealing_relative_path) statutory_repeal.id,
            statutory_repeal.repealed_observation_id,
            statutory_repeal.repealed_expression_ordinal,
            statutory_repeal.repealing_observation_id,
            statutory_repeal.repealing_expression_ordinal,
            statutory_repeal.repealing_source_block_id,
            statutory_repeal.repealing_relative_path,
            statutory_repeal.clause_text,
            statutory_repeal.matched_title,
            statutory_repeal.matched_year,
            statutory_repeal.repealed_on,
            statutory_repeal.repealed_on_basis,
            statutory_repeal.assertion,
            statutory_repeal.method,
            statutory_repeal.evidence,
            statutory_repeal.recorded_by,
            statutory_repeal.recorded_at
           FROM statutory_repeal
          ORDER BY statutory_repeal.repealed_observation_id, statutory_repeal.repealed_expression_ordinal, statutory_repeal.repealing_observation_id, statutory_repeal.repealing_expression_ordinal, statutory_repeal.repealing_relative_path, statutory_repeal.recorded_at DESC, statutory_repeal.id DESC
        )
 SELECT l.id,
    l.repealed_observation_id,
    l.repealed_expression_ordinal,
    l.repealing_observation_id,
    l.repealing_expression_ordinal,
    l.repealing_source_block_id,
    l.repealing_relative_path,
    l.clause_text,
    l.matched_title,
    l.matched_year,
    l.repealed_on,
    l.repealed_on_basis,
    l.assertion,
    l.method,
    l.evidence,
    l.recorded_by,
    l.recorded_at,
    repealed.id AS repealed_instrument_id,
    repealing.id AS repealing_instrument_id
   FROM latest l
     JOIN instrument repealed ON repealed.source_observation_id = l.repealed_observation_id AND repealed.expression_ordinal = l.repealed_expression_ordinal AND repealed.is_active AND repealed.duplicate_of IS NULL
     JOIN instrument repealing ON repealing.source_observation_id = l.repealing_observation_id AND repealing.expression_ordinal = l.repealing_expression_ordinal AND repealing.is_active AND repealing.duplicate_of IS NULL
  WHERE l.assertion = 'repealed'::text;
```

</details>

#### `v_structural_adjudication_latest` — view

Columns: `id` uuid, `candidate_id` uuid, `resolution` text, `review_basis` text, `method` text, `rationale` text, `evidence` jsonb, `supersedes_adjudication_id` uuid, `decided_by` text, `decided_at` timestamp with time zone

<details><summary>Definition</summary>

```sql
SELECT DISTINCT ON (candidate_id) id,
    candidate_id,
    resolution,
    review_basis,
    method,
    rationale,
    evidence,
    supersedes_adjudication_id,
    decided_by,
    decided_at
   FROM segmentation_structural_adjudication a
  ORDER BY candidate_id, decided_at DESC, id DESC;
```

</details>

#### `v_structural_adjudication_pending` — view

Current non-duplicate tree candidates not yet accepted as non-citable; corrective decisions block until applied by replay.

Columns: `id` uuid, `instrument_id` uuid, `source_observation_id` bigint, `document_id` bigint, `candidate_provision_id` uuid, `canonical_provision_id` uuid, `parent_provision_id` uuid, `decision_kind` text, `original_kind` provision_kind, `printed_label` text, `source_block_id` bigint, `source_page` integer, `canonical_source_block_id` bigint, `canonical_source_page` integer, `proposed_resolution` text, `segmenter` text, `evidence` jsonb, `created_at` timestamp with time zone

<details><summary>Definition</summary>

```sql
SELECT c.id,
    c.instrument_id,
    c.source_observation_id,
    c.document_id,
    c.candidate_provision_id,
    c.canonical_provision_id,
    c.parent_provision_id,
    c.decision_kind,
    c.original_kind,
    c.printed_label,
    c.source_block_id,
    c.source_page,
    c.canonical_source_block_id,
    c.canonical_source_page,
    c.proposed_resolution,
    c.segmenter,
    c.evidence,
    c.created_at
   FROM v_active_structural_candidate c
     LEFT JOIN v_structural_adjudication_latest a ON a.candidate_id = c.id
  WHERE a.id IS NULL OR a.resolution <> 'accept_non_citable'::text;
```

</details>

#### `v_territorial_repeal_current` — view

Columns: `id` bigint, `repealed_observation_id` bigint, `repealed_expression_ordinal` smallint, `repealing_observation_id` bigint, `repealing_expression_ordinal` smallint, `repealing_source_block_id` bigint, `repealing_relative_path` text, `territory` text, `clause_text` text, `matched_title` text, `matched_year` smallint, `repealed_on` date, `repealed_on_basis` text, `assertion` text, `method` text, `evidence` jsonb, `recorded_by` text, `recorded_at` timestamp with time zone, `repealed_instrument_id` uuid, `repealing_instrument_id` uuid, `effective_from` date

<details><summary>Definition</summary>

```sql
WITH latest AS (
         SELECT DISTINCT ON (territorial_repeal.repealed_observation_id, territorial_repeal.repealed_expression_ordinal, territorial_repeal.territory, territorial_repeal.repealing_observation_id, territorial_repeal.repealing_expression_ordinal, territorial_repeal.repealing_relative_path) territorial_repeal.id,
            territorial_repeal.repealed_observation_id,
            territorial_repeal.repealed_expression_ordinal,
            territorial_repeal.repealing_observation_id,
            territorial_repeal.repealing_expression_ordinal,
            territorial_repeal.repealing_source_block_id,
            territorial_repeal.repealing_relative_path,
            territorial_repeal.territory,
            territorial_repeal.clause_text,
            territorial_repeal.matched_title,
            territorial_repeal.matched_year,
            territorial_repeal.repealed_on,
            territorial_repeal.repealed_on_basis,
            territorial_repeal.assertion,
            territorial_repeal.method,
            territorial_repeal.evidence,
            territorial_repeal.recorded_by,
            territorial_repeal.recorded_at
           FROM territorial_repeal
          ORDER BY territorial_repeal.repealed_observation_id, territorial_repeal.repealed_expression_ordinal, territorial_repeal.territory, territorial_repeal.repealing_observation_id, territorial_repeal.repealing_expression_ordinal, territorial_repeal.repealing_relative_path, territorial_repeal.recorded_at DESC, territorial_repeal.id DESC
        )
 SELECT l.id,
    l.repealed_observation_id,
    l.repealed_expression_ordinal,
    l.repealing_observation_id,
    l.repealing_expression_ordinal,
    l.repealing_source_block_id,
    l.repealing_relative_path,
    l.territory,
    l.clause_text,
    l.matched_title,
    l.matched_year,
    l.repealed_on,
    l.repealed_on_basis,
    l.assertion,
    l.method,
    l.evidence,
    l.recorded_by,
    l.recorded_at,
    repealed.id AS repealed_instrument_id,
    repealing.id AS repealing_instrument_id,
    COALESCE(l.repealed_on, repealing.commenced_on, repealing.enacted_on, make_date(repealing.year::integer, 1, 1)) AS effective_from
   FROM latest l
     JOIN instrument repealed ON repealed.source_observation_id = l.repealed_observation_id AND repealed.expression_ordinal = l.repealed_expression_ordinal AND repealed.is_active AND repealed.duplicate_of IS NULL
     JOIN instrument repealing ON repealing.source_observation_id = l.repealing_observation_id AND repealing.expression_ordinal = l.repealing_expression_ordinal AND repealing.is_active AND repealing.duplicate_of IS NULL
  WHERE l.assertion = 'repealed'::text;
```

</details>

#### `v_toc` — view

Printed contents in order, linked both backward to exact PDF block/offset/page evidence -- with the printed row itself rendered from the block -- and forward to the resolved provision.

Columns: `instrument_id` uuid, `short_title` text, `jurisdiction` jurisdiction, `ordinal` integer, `printed_label` text, `printed_heading` text, `printed_page` integer, `source_page` integer, `source_block_id` bigint, `source_char_offset` integer, `source_excerpt` text, `source_reading_order` integer, `source_x0` numeric(9,3), `source_y0` numeric(9,3), `source_x1` numeric(9,3), `source_y1` numeric(9,3), `entry_kind` text, `match_method` text, `provision_id` uuid, `path` ltree, `first_page` integer, `resolved` boolean

<details><summary>Definition</summary>

```sql
SELECT e.instrument_id,
    i.short_title,
    i.jurisdiction,
    e.ordinal,
    e.printed_label,
    e.printed_heading,
    e.printed_page,
    e.source_page,
    e.source_block_id,
    e.source_char_offset,
        CASE
            WHEN e.source_char_offset IS NOT NULL THEN SUBSTRING(t.text FROM e.source_char_offset + 1 FOR 200)
            ELSE NULL::text
        END AS source_excerpt,
    t.reading_order AS source_reading_order,
    t.x0 AS source_x0,
    t.y0 AS source_y0,
    t.x1 AS source_x1,
    t.y1 AS source_y1,
    e.entry_kind,
    e.match_method,
    e.provision_id,
    p.path,
    p.first_page,
    e.provision_id IS NOT NULL AS resolved
   FROM instrument_toc_entry e
     JOIN instrument i ON i.id = e.instrument_id
     LEFT JOIN text_block t ON t.id = e.source_block_id
     LEFT JOIN provision p ON p.id = e.provision_id;
```

</details>

#### `v_toc_disposition_assertion_latest` — view

Standing disposition per printed contents entry (observation, expression, source block, printed label): the latest assertion, unless that assertion is withdrawn (0061), in which case the entry has none.

Columns: `id` bigint, `source_observation_id` bigint, `expression_ordinal` smallint, `toc_entry_ordinal` integer, `reviewed_toc_entry_id` bigint, `printed_label` text, `printed_heading` text, `disposition` text, `source_block_id` bigint, `source_page` integer, `render_artifact` text, `render_sha256` character(64), `amending_instrument_id` uuid, `amending_instrument_citation` text, `evidence` jsonb, `reviewed_by` text, `reviewed_at` timestamp with time zone, `supersedes_id` bigint

<details><summary>Definition</summary>

```sql
SELECT id,
    source_observation_id,
    expression_ordinal,
    toc_entry_ordinal,
    reviewed_toc_entry_id,
    printed_label,
    printed_heading,
    disposition,
    source_block_id,
    source_page,
    render_artifact,
    render_sha256,
    amending_instrument_id,
    amending_instrument_citation,
    evidence,
    reviewed_by,
    reviewed_at,
    supersedes_id
   FROM ( SELECT DISTINCT ON (a.source_observation_id, a.expression_ordinal, a.source_block_id, a.printed_label) a.id,
            a.source_observation_id,
            a.expression_ordinal,
            a.toc_entry_ordinal,
            a.reviewed_toc_entry_id,
            a.printed_label,
            a.printed_heading,
            a.disposition,
            a.source_block_id,
            a.source_page,
            a.render_artifact,
            a.render_sha256,
            a.amending_instrument_id,
            a.amending_instrument_citation,
            a.evidence,
            a.reviewed_by,
            a.reviewed_at,
            a.supersedes_id
           FROM toc_disposition_assertion a
          ORDER BY a.source_observation_id, a.expression_ordinal, a.source_block_id, a.printed_label, a.reviewed_at DESC, a.id DESC) l
  WHERE NOT (EXISTS ( SELECT 1
           FROM toc_disposition_withdrawal w
          WHERE w.assertion_id = l.id));
```

</details>

#### `v_toc_gap` — view

Sections a statute promises in its own contents list and the parser did not produce. Not an estimate -- the document is the witness.

Columns: `instrument_id` uuid, `document_id` bigint, `short_title` text, `jurisdiction` jurisdiction, `gaps` bigint, `entries` bigint, `pct_missing` numeric, `missing_labels` text[]

<details><summary>Definition</summary>

```sql
SELECT e.instrument_id,
    i.document_id,
    i.short_title,
    i.jurisdiction,
    count(*) AS gaps,
    ( SELECT count(*) AS count
           FROM instrument_toc_entry a
          WHERE a.instrument_id = e.instrument_id) AS entries,
    round(100.0 * count(*)::numeric / (( SELECT count(*) AS count
           FROM instrument_toc_entry a
          WHERE a.instrument_id = e.instrument_id))::numeric, 1) AS pct_missing,
    array_agg(e.printed_label ORDER BY e.ordinal) AS missing_labels
   FROM instrument_toc_entry e
     JOIN instrument i ON i.id = e.instrument_id AND i.is_active
  WHERE e.provision_id IS NULL
  GROUP BY e.instrument_id, i.document_id, i.short_title, i.jurisdiction;
```

</details>

#### `v_toc_gap_adjudication_latest` — view

Columns: `id` uuid, `instrument_id` uuid, `document_id` bigint, `printed_label` text, `resolution` text, `source_page` integer, `evidence` jsonb, `rationale` text, `decided_by` text, `decided_at` timestamp with time zone, `supersedes_id` uuid, `toc_entry_id` bigint

<details><summary>Definition</summary>

```sql
SELECT DISTINCT ON (instrument_id, toc_entry_id, printed_label) id,
    instrument_id,
    document_id,
    printed_label,
    resolution,
    source_page,
    evidence,
    rationale,
    decided_by,
    decided_at,
    supersedes_id,
    toc_entry_id
   FROM toc_gap_adjudication a
  ORDER BY instrument_id, toc_entry_id, printed_label, decided_at DESC, id DESC;
```

</details>

#### `v_toc_gap_pending` — view

Canonical entry-level TOC gaps plus legacy run-only gaps; parser defects remain pending until replay.

Columns: `toc_entry_id` bigint, `instrument_id` uuid, `document_id` bigint, `short_title` text, `jurisdiction` jurisdiction, `ordinal` integer, `printed_label` text, `printed_heading` text, `entry_kind` text, `source_block_id` bigint, `source_page` integer, `adjudication_id` uuid, `resolution` text, `reviewed_page` integer, `adjudication_evidence` jsonb, `rationale` text, `decided_by` text, `decided_at` timestamp with time zone

<details><summary>Definition</summary>

```sql
WITH latest_run AS (
         SELECT DISTINCT ON (r.instrument_id) r.id,
            r.document_id,
            r.instrument_id,
            r.segmenter,
            r.outcome,
            r.reason,
            r.provisions,
            r.sections,
            r.max_depth,
            r.body_starts_page,
            r.toc_found,
            r.toc_entries,
            r.toc_matched,
            r.toc_missing,
            r.toc_extra,
            r.toc_agreement,
            r.detail,
            r.duration_ms,
            r.run_at,
            r.source_observation_id
           FROM segmentation_run r
             JOIN instrument i ON i.id = r.instrument_id AND i.is_active AND i.duplicate_of IS NULL
          ORDER BY r.instrument_id, r.run_at DESC, r.id DESC
        ), entry_gap AS (
         SELECT e.id AS toc_entry_id,
            e.instrument_id,
            i.document_id,
            i.short_title,
            i.jurisdiction,
            e.ordinal,
            e.printed_label,
            e.printed_heading,
            e.entry_kind,
            e.source_block_id,
            e.source_page
           FROM instrument_toc_entry e
             JOIN instrument i ON i.id = e.instrument_id AND i.is_active AND i.duplicate_of IS NULL
          WHERE e.provision_id IS NULL
        ), run_only_gap AS (
         SELECT NULL::bigint AS toc_entry_id,
            i.id AS instrument_id,
            i.document_id,
            i.short_title,
            i.jurisdiction,
            (1000000 + missing.ordinality)::integer AS ordinal,
            missing.value AS printed_label,
            NULL::text AS printed_heading,
            'section'::text AS entry_kind,
            NULL::bigint AS source_block_id,
            NULL::integer AS source_page
           FROM latest_run r
             JOIN instrument i ON i.id = r.instrument_id
             CROSS JOIN LATERAL jsonb_array_elements_text(COALESCE(r.detail -> 'missing'::text, '[]'::jsonb)) WITH ORDINALITY missing(value, ordinality)
          WHERE r.toc_found AND COALESCE(r.toc_missing, 0) > 0 AND NOT (EXISTS ( SELECT 1
                   FROM entry_gap e
                  WHERE e.instrument_id = i.id AND e.printed_label = missing.value))
        ), gap AS (
         SELECT entry_gap.toc_entry_id,
            entry_gap.instrument_id,
            entry_gap.document_id,
            entry_gap.short_title,
            entry_gap.jurisdiction,
            entry_gap.ordinal,
            entry_gap.printed_label,
            entry_gap.printed_heading,
            entry_gap.entry_kind,
            entry_gap.source_block_id,
            entry_gap.source_page
           FROM entry_gap
        UNION ALL
         SELECT run_only_gap.toc_entry_id,
            run_only_gap.instrument_id,
            run_only_gap.document_id,
            run_only_gap.short_title,
            run_only_gap.jurisdiction,
            run_only_gap.ordinal,
            run_only_gap.printed_label,
            run_only_gap.printed_heading,
            run_only_gap.entry_kind,
            run_only_gap.source_block_id,
            run_only_gap.source_page
           FROM run_only_gap
        )
 SELECT g.toc_entry_id,
    g.instrument_id,
    g.document_id,
    g.short_title,
    g.jurisdiction,
    g.ordinal,
    g.printed_label,
    g.printed_heading,
    g.entry_kind,
    g.source_block_id,
    g.source_page,
    a.id AS adjudication_id,
    a.resolution,
    a.source_page AS reviewed_page,
    a.evidence AS adjudication_evidence,
    a.rationale,
    a.decided_by,
    a.decided_at
   FROM gap g
     LEFT JOIN v_toc_gap_adjudication_latest a ON a.instrument_id = g.instrument_id AND NOT a.toc_entry_id IS DISTINCT FROM g.toc_entry_id AND a.printed_label = g.printed_label
  WHERE a.id IS NULL OR a.resolution = 'parser_defect'::text;
```

</details>

#### `v_toc_gap_review_basis` — view

Every standing contents-gap decision with the basis of its page reading. Use it to audit the assistant-reviewed rows and supersede any that a source reading disagrees with.

Columns: `id` uuid, `instrument_id` uuid, `document_id` bigint, `toc_entry_id` bigint, `printed_label` text, `resolution` text, `review_basis` text, `render_artifact` jsonb, `render_sha256` jsonb, `observed` text, `rationale` text, `decided_by` text, `decided_at` timestamp with time zone

<details><summary>Definition</summary>

```sql
SELECT id,
    instrument_id,
    document_id,
    toc_entry_id,
    printed_label,
    resolution,
        CASE
            WHEN evidence @> '{"human_page_review": true}'::jsonb THEN 'human_page_review'::text
            WHEN evidence @> '{"assistant_page_review": true}'::jsonb THEN 'assistant_page_review'::text
            ELSE 'no_page_reading'::text
        END AS review_basis,
    evidence -> 'render_artifact'::text AS render_artifact,
    evidence -> 'render_sha256'::text AS render_sha256,
    evidence ->> 'observed'::text AS observed,
    rationale,
    decided_by,
    decided_at
   FROM toc_gap_adjudication a
  WHERE NOT (EXISTS ( SELECT 1
           FROM toc_gap_adjudication l
          WHERE l.supersedes_id = a.id));
```

</details>

#### `v_toc_gap_source_incomplete` — view

Printed contents entries of live canonical instruments released without a provision because the landed copy does not print them (0054 record named). Render as "not available in this copy" -- never as repealed or absent.

Columns: `adjudication_id` uuid, `instrument_id` uuid, `document_id` bigint, `toc_entry_id` bigint, `printed_label` text, `printed_heading` text, `contents_page` integer, `reviewed_page` integer, `source_incompleteness_id` bigint, `source_observation_id` bigint, `body_stops_at` text, `last_attempt_at` timestamp with time zone, `source_record_current` boolean, `decided_by` text, `decided_at` timestamp with time zone

<details><summary>Definition</summary>

```sql
SELECT a.id AS adjudication_id,
    a.instrument_id,
    a.document_id,
    a.toc_entry_id,
    a.printed_label,
    e.printed_heading,
    e.source_page AS contents_page,
    a.source_page AS reviewed_page,
    s.id AS source_incompleteness_id,
    s.source_observation_id,
    s.body_stops_at,
    s.last_attempt_at,
    l.id = s.id AS source_record_current,
    a.decided_by,
    a.decided_at
   FROM v_toc_gap_adjudication_latest a
     JOIN instrument i ON i.id = a.instrument_id AND i.is_active AND i.duplicate_of IS NULL
     JOIN instrument_toc_entry e ON e.id = a.toc_entry_id AND e.provision_id IS NULL
     JOIN source_incompleteness s ON s.id =
        CASE
            WHEN a.resolution = 'source_incomplete'::text THEN (a.evidence ->> 'source_incompleteness_id'::text)::bigint
            ELSE NULL::bigint
        END
     LEFT JOIN v_source_incompleteness_latest l ON l.source_observation_id = s.source_observation_id
  WHERE a.resolution = 'source_incomplete'::text;
```

</details>

#### `v_unstructured_document` — view

Documents with text but no provision structure. Their characters are accounted for (C4/C5) but are not answerable through the provision tree; each row is a document that needs a table model, a better lane, or nothing.

Columns: `document_id` bigint, `lane` extraction_lane, `page_count` integer, `char_count` bigint, `blocks` bigint, `chars` bigint, `reason` text, `run_at` timestamp with time zone, `source_url` text

<details><summary>Definition</summary>

```sql
SELECT d.id AS document_id,
    d.lane,
    d.page_count,
    d.char_count,
    count(pb.block_id) AS blocks,
    sum(pb.chars) AS chars,
    r.reason,
    r.run_at,
    o.canonical_url AS source_url
   FROM block_assignment_set s
     JOIN document d ON d.id = s.document_id AND d.is_active
     JOIN source_observation o ON o.id = s.source_observation_id
     JOIN provision_block pb ON pb.assignment_set_id = s.id AND pb.role = 'unstructured'::block_role
     LEFT JOIN LATERAL ( SELECT x.reason,
            x.run_at
           FROM segmentation_run x
          WHERE x.source_observation_id = s.source_observation_id
          ORDER BY x.run_at DESC
         LIMIT 1) r ON true
  WHERE s.is_active
  GROUP BY d.id, d.lane, d.page_count, d.char_count, r.reason, r.run_at, o.canonical_url;
```

</details>

#### `mv_instrument_serving` — materialized view

Per released canonical law (as-made twins excluded): release, currency, reach, territory exits, twin-level repeal, supersession and historical window, computed once. Refreshed by tools/refresh_serving.py; audit A16 fails when stale. Migrations 0094, 0095.

Columns: `instrument_id` uuid, `document_id` bigint, `jurisdiction` text, `instrument_kind` text, `instrument_title` text, `instrument_number` text, `instrument_year` smallint, `text_language` text, `status` text, `enacted_on` date, `commenced_on` date, `source_url` text, `law_repealed_on` date, `repealed_by_id` uuid, `superseded_by_instrument_id` uuid, `historical_validity` daterange, `currency` text, `currency_reason` text, `not_current_from` date, `territory_reach` text[], `extent_basis` text, `territory_exits` jsonb

| Index | Size | Definition |
|---|---|---|
| `mv_instrument_serving_currency` | 136 kB | `btree (currency)` |
| `mv_instrument_serving_pk` | 552 kB | `btree (instrument_id)` |
| `mv_instrument_serving_reach` | 136 kB | `gin (territory_reach)` |
| `mv_instrument_serving_title_trgm` | 3.2 MB | `gin (lower(instrument_title) gin_trgm_ops)` |

<details><summary>Definition</summary>

```sql
SELECT i.id AS instrument_id,
    i.document_id,
    i.jurisdiction::text AS jurisdiction,
    i.kind::text AS instrument_kind,
    COALESCE(i.display_title, i.short_title) AS instrument_title,
    i.number AS instrument_number,
    i.year AS instrument_year,
    i.text_language,
    i.status::text AS status,
    i.enacted_on,
    i.commenced_on,
    i.source_url,
    law.repealed_on AS law_repealed_on,
    COALESCE(law.repealed_by_id, i.repealed_by_id) AS repealed_by_id,
    s.superseding_instrument_id AS superseded_by_instrument_id,
    h.historical_validity,
    cur.currency,
    cur.reason AS currency_reason,
    cur.not_current_from,
    cur.territory_reach,
    cur.extent_basis,
    cur.territory_exits
   FROM v_release_instrument i
     JOIN v_instrument_currency cur ON cur.instrument_id = i.id
     LEFT JOIN v_instrument_historical h ON h.instrument_id = i.id
     LEFT JOIN LATERAL ( SELECT sc.superseding_instrument_id
           FROM v_instrument_supersession_current sc
          WHERE sc.superseded_instrument_id = i.id
          ORDER BY sc.recorded_at, sc.id
         LIMIT 1) s ON true
     LEFT JOIN LATERAL ( SELECT r.repealed_on,
            r.repealed_by_id
           FROM ( SELECT i.repealed_on,
                    i.repealed_by_id
                  WHERE i.status = 'repealed'::lifecycle_state
                UNION ALL
                 SELECT a.repealed_on,
                    a.repealed_by_id
                   FROM v_consolidated_twin_current t
                     JOIN instrument a ON a.id = t.as_made_instrument_id
                  WHERE t.consolidated_instrument_id = i.id AND a.status = 'repealed'::lifecycle_state) r
          ORDER BY r.repealed_on
         LIMIT 1) law ON true
  WHERE NOT (EXISTS ( SELECT 1
           FROM v_consolidated_twin_current t
          WHERE t.as_made_instrument_id = i.id));
```

</details>

#### `mv_provision_invalidation` — materialized view

Serving snapshot (D-161): units a lawyer-verified review says a court struck down or declared repugnant, whole, with the day it takes effect. operative_provision stops serving them from that day. Refreshed by tools/refresh_serving.py; audit A36.

Columns: `instrument_id` uuid, `provision_id` uuid, `path` ltree, `effective_on` date

| Index | Size | Definition |
|---|---|---|
| `mv_provision_invalidation_instrument` | 8 kB | `btree (instrument_id)` |
| `mv_provision_invalidation_pk` | 8 kB | `btree (provision_id)` |

<details><summary>Definition</summary>

```sql
SELECT p.instrument_id,
    p.id AS provision_id,
    p.path,
    min(v.effective_on) AS effective_on
   FROM v_judicial_invalidation_verified v
     JOIN provision p ON p.id = v.provision_id
  WHERE v.decision = 'lawyer_verified'::text AND v.extent = 'whole'::text
  GROUP BY p.instrument_id, p.id, p.path;
```

</details>

#### `mv_provision_repeal` — materialized view

Serving snapshot of v_provision_repeal_current: repealed units and the date they stop being served, per territory key (* = everywhere). Refreshed by tools/refresh_serving.py; audit A18. Migration 0102.

Columns: `instrument_id` uuid, `provision_id` uuid, `path` ltree, `territory_key` text, `effective_from` date

| Index | Size | Definition |
|---|---|---|
| `mv_provision_repeal_instrument` | 16 kB | `btree (instrument_id)` |
| `mv_provision_repeal_pk` | 16 kB | `btree (provision_id, territory_key)` |

<details><summary>Definition</summary>

```sql
SELECT repealed_instrument_id AS instrument_id,
    provision_id,
    provision_path AS path,
    COALESCE(territory, '*'::text) AS territory_key,
    min(effective_from) AS effective_from
   FROM v_provision_repeal_current
  GROUP BY repealed_instrument_id, provision_id, provision_path, (COALESCE(territory, '*'::text));
```

</details>

#### `mv_provision_survival` — materialized view

Serving snapshot of v_provision_survival_current: units served after their law has gone. Refreshed by tools/refresh_serving.py; audit A18. Migration 0103.

Columns: `instrument_id` uuid, `provision_id` uuid, `path` ltree, `subtree` boolean

| Index | Size | Definition |
|---|---|---|
| `mv_provision_survival_instrument` | 16 kB | `btree (instrument_id)` |
| `mv_provision_survival_pk` | 16 kB | `btree (provision_id)` |

<details><summary>Definition</summary>

```sql
SELECT survived_instrument_id AS instrument_id,
    provision_id,
    provision_path AS path,
    bool_or(subtree) AS subtree
   FROM v_provision_survival_current
  GROUP BY survived_instrument_id, provision_id, provision_path;
```

</details>

#### `mv_provision_text_known_from` — materialized view

Per active provision of a served law: the earliest date its held (consolidated-at-capture) text is known to have been the law, decided per law -- its start, or its latest dated amendment; NULL when any amendment of the law is undated (a footnote without a date, or more markers in a provision than dated references). Refreshed by tools/refresh_serving.py. Migrations 0096-0098.

Columns: `provision_id` uuid, `instrument_id` uuid, `text_known_from` date, `basis` text

| Index | Size | Definition |
|---|---|---|
| `mv_provision_text_known_from_pk` | 36.0 MB | `btree (provision_id)` |

<details><summary>Definition</summary>

```sql
WITH law AS (
         SELECT m.instrument_id,
            i.jurisdiction::text AS jur,
            i.year,
            nzq_title_key(COALESCE(i.display_title, i.short_title)) AS tkey,
            COALESCE(i.commenced_on, i.enacted_on, make_date(i.year::integer, 12, 31)) AS starts
           FROM mv_instrument_serving m
             JOIN instrument i ON i.id = m.instrument_id
        ), amendment_law AS (
         SELECT a.jurisdiction::text AS jur,
            a.year,
            nzq_title_key(regexp_replace(COALESCE(a.display_title, a.short_title), '\s*\((?:[^()]*\s)?amendments?\)\s*'::text, ' '::text, 'i'::text)) AS base_key,
            COALESCE(a.commenced_on, a.enacted_on, make_date(a.year::integer, 12, 31)) AS on_date
           FROM v_release_instrument a
          WHERE COALESCE(a.display_title, a.short_title) ~* '\((?:[^()]*\s)?amendments?\)'::text
        ), by_title AS (
         SELECT l.instrument_id,
            max(al.on_date) AS d
           FROM law l
             JOIN amendment_law al ON al.jur = l.jur AND al.base_key = l.tkey AND al.base_key <> ''::text AND (l.year IS NULL OR al.year IS NULL OR l.year <= al.year)
          GROUP BY l.instrument_id
        ), ref AS (
         SELECT r.amended_instrument_id AS instrument_id,
            r.target_provision_id,
            r.footnote_text ~* '\mby\s+this\s+(act|ordinance|order|regulation)\M'::text AS own_act,
            COALESCE(r.effective_from, am.commenced_on, am.enacted_on, make_date(am.year::integer, 12, 31), make_date(r.cited_year::integer, 12, 31), nzq_footnote_year_end(r.footnote_text)) AS d
           FROM v_amendment_reference_current r
             LEFT JOIN instrument am ON am.id = r.amending_instrument_id
          WHERE r.assertion IS DISTINCT FROM 'withdrawn'::text
        ), law_refs AS (
         SELECT ref.instrument_id,
            max(ref.d) AS d,
            bool_or(ref.d IS NULL AND NOT ref.own_act) AS undatable
           FROM ref
          GROUP BY ref.instrument_id
        ), family_dated AS (
         SELECT q.id AS provision_id,
            count(*) AS n
           FROM ref r
             JOIN provision t ON t.id = r.target_provision_id
             JOIN provision q ON q.instrument_id = t.instrument_id AND q.is_active AND (q.path <@ t.path OR q.path @> t.path)
          WHERE r.d IS NOT NULL
          GROUP BY q.id
        ), versions AS (
         SELECT v_1.provision_id,
            p_1.instrument_id,
            count(*) AS n,
            bool_and(upper_inf(v_1.validity)) AS open_ended,
            min(lower(v_1.validity)) AS version_from,
            max(nzq_amendment_marks(concat_ws(' '::text, v_1.text_en, v_1.text_ur))) AS marks
           FROM provision_version v_1
             JOIN provision p_1 ON p_1.id = v_1.provision_id AND p_1.is_active
             JOIN law l ON l.instrument_id = p_1.instrument_id
          GROUP BY v_1.provision_id, p_1.instrument_id
        ), undated_marks AS (
         SELECT v_1.instrument_id,
            bool_or(v_1.marks > COALESCE(f.n, 0::bigint)) AS "any"
           FROM versions v_1
             LEFT JOIN family_dated f ON f.provision_id = v_1.provision_id
          GROUP BY v_1.instrument_id
        ), law_decided AS (
         SELECT l.instrument_id,
            l.starts,
            COALESCE(lr.undatable, false) OR COALESCE(um."any", false) AS undated,
            GREATEST(lr.d, bt.d) AS amended
           FROM law l
             LEFT JOIN law_refs lr ON lr.instrument_id = l.instrument_id
             LEFT JOIN undated_marks um ON um.instrument_id = l.instrument_id
             LEFT JOIN by_title bt ON bt.instrument_id = l.instrument_id
        )
 SELECT p.id AS provision_id,
    p.instrument_id,
        CASE
            WHEN d.starts IS NULL OR d.undated OR v.n IS DISTINCT FROM 1 OR NOT v.open_ended THEN NULL::date
            ELSE LEAST(v.version_from, GREATEST(d.starts, d.amended))
        END AS text_known_from,
        CASE
            WHEN d.starts IS NULL THEN 'law_start_unknown'::text
            WHEN d.undated THEN 'an_amendment_is_undated'::text
            WHEN v.n IS DISTINCT FROM 1 OR NOT v.open_ended THEN 'not_a_single_open_version'::text
            WHEN d.amended IS NULL THEN 'no_amendment_recorded'::text
            ELSE 'after_latest_recorded_amendment'::text
        END AS basis
   FROM law_decided d
     JOIN provision p ON p.instrument_id = d.instrument_id AND p.is_active
     LEFT JOIN versions v ON v.provision_id = p.id;
```

</details>

### Functions (56)

| Function | Arguments | Returns | Language | Comment |
|---|---|---|---|---|
| `case_treatment_review_append_only` |  | trigger | plpgsql |  |
| `check_acquisition_exception` |  | trigger | plpgsql |  |
| `check_amendment_reference` |  | trigger | plpgsql |  |
| `check_citation_abbreviation` |  | trigger | plpgsql |  |
| `check_consolidated_twin` |  | trigger | plpgsql |  |
| `check_delegation_record` |  | trigger | plpgsql |  |
| `check_expression_manifest_span` |  | trigger | plpgsql |  |
| `check_expression_source_span` |  | trigger | plpgsql |  |
| `check_historical_retention` |  | trigger | plpgsql | Deferred guard (0064): retiring, un-windowing or deleting a historical manifest is refused at commit while an active instrument of its (observation, ordinal) has no active historical manifest and no explicit historical_withdrawal. |
| `check_historical_versions` |  | trigger | plpgsql | Deferred guard (0064), fired from instrument_expression_manifest and from instrument: while an active manifest gives (observation, ordinal) a historical window, every version of every active instrument of that key lies inside it. |
| `check_instrument_metadata_assertion` |  | trigger | plpgsql |  |
| `check_instrument_source_span` |  | trigger | plpgsql |  |
| `check_instrument_supersession` |  | trigger | plpgsql |  |
| `check_instrument_undated` |  | trigger | plpgsql | Deferred guard (0063): an active instrument with year NULL needs an active manifest for its observation and expression with detected_year NULL, which the manifest CHECK ties to an owner answer whose choice is 'undated'. |
| `check_manifest_undated_instrument` |  | trigger | plpgsql |  |
| `check_manifest_undated_retirement` |  | trigger | plpgsql |  |
| `check_official_print_repeal_note` |  | trigger | plpgsql |  |
| `check_provision_area_amendment` |  | trigger | plpgsql |  |
| `check_provision_repeal` |  | trigger | plpgsql |  |
| `check_provision_survival` |  | trigger | plpgsql |  |
| `check_source_incompleteness` |  | trigger | plpgsql |  |
| `check_source_non_authoritative_copy` |  | trigger | plpgsql |  |
| `check_source_same_text_copy` |  | trigger | plpgsql |  |
| `check_statutory_repeal` |  | trigger | plpgsql |  |
| `check_territorial_repeal` |  | trigger | plpgsql |  |
| `check_toc_disposition_assertion` |  | trigger | plpgsql | Guards toc_disposition_assertion: every row must exactly identify a live instrument_toc_entry (id, ordinal, label, heading, block, page); a superseding row must identify the SAME printed entry by source_block_id, printed_label and printed_heading (source_page carried along) -- not by toc_entry_ordinal, which a replay may move without the entry changing (migration 0052). |
| `check_toc_disposition_not_withdrawn` |  | trigger | plpgsql |  |
| `check_toc_gap_adjudication` |  | trigger | plpgsql |  |
| `check_toc_gap_source_incomplete` |  | trigger | plpgsql |  |
| `chunk_embedding_gpu_jurisdiction` |  | trigger | plpgsql |  |
| `chunk_jurisdiction` |  | trigger | plpgsql |  |
| `chunk_span_in_bounds` |  | trigger | plpgsql |  |
| `cited_jurisdiction` | cited text | text | sql |  |
| `court_record_append_only` |  | trigger | plpgsql |  |
| `erase_old_questions` | p_days integer | TABLE(runs integer, prompts integer) | plpgsql |  |
| `generation_record_append_only` |  | trigger | plpgsql |  |
| `instrument_title_key` | t text | text | plpgsql |  |
| `is_bare_citation` | cited text | boolean | sql |  |
| `is_number_citation` | cited text | boolean | sql |  |
| `judgment_chunk_within_paragraph` |  | trigger | plpgsql |  |
| `judgment_evidence_no_delete` |  | trigger | plpgsql |  |
| `judgment_summary_append_only` |  | trigger | plpgsql |  |
| `judicial_invalidation_review_append_only` |  | trigger | plpgsql |  |
| `law_stem` | t text | text | plpgsql |  |
| `law_unit_quote_found` | p_observation bigint, p_ordinal integer, p_unit text, p_quote text | boolean | sql |  |
| `names_own_province` | title text, jur text | boolean | sql |  |
| `nzq_amendment_marks` | t text | integer | sql |  |
| `nzq_as_of` |  | date | plpgsql |  |
| `nzq_footnote_year_end` | t text | date | sql |  |
| `nzq_territory` |  | text | plpgsql |  |
| `nzq_title_key` | t text | text | sql |  |
| `ordinance_latest_lapse` | jurisdiction text, enacted_on date, year integer | date | sql |  |
| `segmentation_profile_pin_guard` |  | trigger | plpgsql |  |
| `territory_reach3` | jurisdiction text, title text, source_url text | text[] | plpgsql |  |
| `territory_reach_basis3` | jurisdiction text, title text, source_url text | text | sql |  |
| `toc_disposition_withdrawal_guard` |  | trigger | plpgsql |  |

### Enum types (11)

| Type | Values, in order |
|---|---|
| `block_role` | body · contents · preface · preamble · heading · footnote · running_header · schedule_row · unassigned · unstructured |
| `court_class` | constitutional_apex · apex · shariat · high_court · subordinate · tribunal · special |
| `edge_kind` | contains · amends · repeals · saves · commences · empowers · defines · defaults_from · notwithstanding · subject_to · refers_to · interpreted_by · invalidated_by · attracts |
| `extraction_lane` | E1 · E2 · E3 · E4 · E5 |
| `extraction_outcome` | extracted · rejected · error |
| `instrument_kind` | constitution · act · ordinance · order · regulation · rules · sro · notification |
| `jurisdiction` | fed · punjab · sindh · kp · balochistan · ict · ajk · gb |
| `lifecycle_state` | unknown · in_force · repealed · spent · lapsed · not_yet_commenced |
| `observation_outcome` | landed · failed · missing · skipped · unknown |
| `provision_kind` | part · chapter · division · section · article · subsection · clause · proviso · explanation · illustration · schedule · preamble · form · appendix · annexure · order · notification |
| `version_op` | original · inserted · substituted · omitted · amended |

### Sequences (57)

| Sequence | Last value | Used of max |
|---|---|---|
| `acquisition_attempt_id_seq` | 257 | 0.000000% |
| `acquisition_exception_id_seq` | 66 | 0.000000% |
| `amendment_reference_id_seq` | 55,267 | 0.000000% |
| `authority_rule_id_seq` | 304 | 0.000000% |
| `case_treatment_id_seq` | 3,596 | 0.000000% |
| `case_treatment_review_id_seq` | unused | 0.000000% |
| `chunk_id_seq` | 1,493,236 | 0.000000% |
| `citation_abbreviation_id_seq` | 2 | 0.000000% |
| `consolidated_twin_id_seq` | 598 | 0.000000% |
| `court_alias_id_seq` | 27 | 0.000000% |
| `court_jurisdiction_id_seq` | 6 | 0.000000% |
| `delegation_record_id_seq` | 3,592 | 0.000000% |
| `document_id_seq` | 11,875 | 0.000000% |
| `embedding_generation_id_seq` | 2 | 0.006104% |
| `extraction_assertion_id_seq` | 289 | 0.000000% |
| `extraction_attempt_id_seq` | 12,746 | 0.000000% |
| `extraction_verification_id_seq` | 111,211 | 0.000000% |
| `heading_mislabel_census_id_seq` | 1,418 | 0.000000% |
| `instrument_expression_span_id_seq` | 5,871 | 0.000000% |
| `instrument_metadata_assertion_id_seq` | 136,720 | 0.000000% |
| `instrument_status_assertion_id_seq` | unused | 0.000000% |
| `instrument_supersession_id_seq` | 381 | 0.000000% |
| `instrument_toc_entry_id_seq` | 1,288,393 | 0.000000% |
| `judgment_case_reference_id_seq` | 3,566,595 | 0.000000% |
| `judgment_chunk_id_seq` | 1,475,059 | 0.000000% |
| `judgment_document_id_seq` | 137,275 | 0.000000% |
| `judgment_lineage_id_seq` | 4,310 | 0.000000% |
| `judgment_recorded_outcome_id_seq` | 42 | 0.000000% |
| `judgment_source_id_seq` | 1,109,634 | 0.000000% |
| `judgment_statute_reference_id_seq` | 7,618,608 | 0.000000% |
| `judicial_invalidation_candidate_id_seq` | 1,401 | 0.000000% |
| `judicial_invalidation_review_id_seq` | 117 | 0.000000% |
| `law_alias_id_seq` | 966 | 0.000000% |
| `official_print_repeal_note_id_seq` | 1 | 0.000000% |
| `page_ocr_adjudication_id_seq` | 4,748 | 0.000000% |
| `page_ocr_candidate_id_seq` | 7,995 | 0.000000% |
| `provision_area_amendment_id_seq` | 184 | 0.000000% |
| `provision_definition_id_seq` | 693,826 | 0.000000% |
| `provision_reference_id_seq` | 1,657,570 | 0.000000% |
| `provision_repeal_id_seq` | 48 | 0.000000% |
| `provision_survival_id_seq` | 16 | 0.000000% |
| `question_erasure_id_seq` | 38 | 0.000000% |
| `reporter_citation_id_seq` | 86,736 | 0.000000% |
| `segmentation_profile_pin_id_seq` | 1,700 | 0.000000% |
| `segmentation_run_id_seq` | 73,153 | 0.000000% |
| `sensitive_category_rule_id_seq` | 19 | 0.000000% |
| `sensitive_category_source_id_seq` | 5 | 0.000000% |
| `source_incompleteness_id_seq` | 125 | 0.000000% |
| `source_non_authoritative_copy_id_seq` | 1,216 | 0.000000% |
| `source_not_law_id_seq` | 23 | 0.000000% |
| `source_observation_id_seq` | 15,688 | 0.000000% |
| `source_same_text_copy_id_seq` | 1,865 | 0.000000% |
| `statutory_repeal_id_seq` | 761 | 0.000000% |
| `territorial_repeal_id_seq` | 184 | 0.000000% |
| `text_block_id_seq` | 2,914,700 | 0.000000% |
| `toc_disposition_assertion_id_seq` | 477 | 0.000000% |
| `toc_disposition_withdrawal_id_seq` | 2,260 | 0.000000% |

