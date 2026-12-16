# Decision log

Every decision that shaped Nizam-e-Qanoon, oldest first: architecture, corpus, linking, schema, serving, client,
process, and the owner's rulings. Each entry says what was decided, why, and where it is recorded, so any part of
the system can be traced back to the choice behind it.

This log is an index, not the specification. The sixteen documents in `docs/` remain the contract. Where an entry
and a document disagree, the document is wrong or the entry is stale, and fixing that is itself a decision to log.

## How to add an entry

- **Append; never rewrite.** Add new entries at the end with the next number. To change a past decision, add a new
  entry that names the one it supersedes (`Supersedes D-012`) and add `Superseded by D-0NN` to the old entry's
  status line. That status line is the only edit a past entry may receive.
- **Log it in the same change that makes it.** The commit that adds a migration, a rule, a convention or an owner
  ruling also adds its entry.
- **Log decisions, not tasks.** Log a choice between alternatives, a rule, a convention, a scope change or a
  ruling. Routine work that follows an existing decision is not logged (the git history has it); cite the decision
  it followed instead.
- **Each entry takes this form:**

```
### D-NNN · YYYY-MM-DD · Short title
Area: architecture | corpus | linking | schema | serving | client | evaluation | process | owner ruling
Status: standing (or: superseded by D-NNN)
- Decision: what was chosen, in one or two sentences.
- Why: the reason, ideally the failure or measurement that forced it.
- Where: commit, migration, document section, tool or test that records or enforces it.
```

Dates are the day the decision was recorded in the repository. "Owner" means the project owner's ruling.

---

## Founding architecture (28–30 August 2026)

The architecture decision records are in `docs/01-master-architecture.html` (ADR index). They are summarised here so
the log starts complete; the full reasoning stays in doc 01.

### D-001 · 2026-08-28 · Seven layers and five invariants
Area: architecture · Status: standing
- Decision: Seven layers (L1 corpus to L7 clients), each calling only the layer below it plus the shared inference
  worker. Five invariants are rejection criteria: no generated citation (INV-1), no answer without a passing gate
  (INV-2), every answer replayable (INV-3), provisions are the citable unit (INV-4), and law is answered as at a
  date (INV-5).
- Why: a legal answer that cites a wrong section, answers without grounds, or serves repealed law causes harm that
  good average performance does not offset.
- Where: docs/01; CLAUDE.md "The five invariants"; commits 9f712b0, ccb3f84.

### D-002 · 2026-08-28 · One Postgres for relational, vector, lexical and graph (ADR-1)
Area: architecture · Status: standing
- Decision: no second datastore. A chunk row and its vector are written in the same transaction.
- Why: one transaction boundary, one backup, one operator.
- Where: docs/01 ADR-1; docs/03.

### D-003 · 2026-08-28 · Hosting ladder; a single self-hosted node at full scale (ADR-1a, ADR-1f, ADR-8)
Area: architecture · Status: standing
- Decision: four hosting stages, from local Docker up to a single self-hosted node. One VPS with Docker Compose and
  no orchestrator. Rented GPUs never sit in the request path.
- Why: managed Postgres hosts only the database. Inference workers, ingest and staging still need a host, and every
  query would cross the public internet.
- Where: docs/01; docs/03a; docs/09b.

### D-004 · 2026-08-28 · Schema lives in migrations; the engine is a digest-pinned image (ADR-1g)
Area: schema · Status: standing
- Decision: the schema is changed only through numbered migrations in git, never a GUI, on one pinned Postgres
  image. Applied migrations are checksum-guarded: add a new migration, never edit an old one.
- Why: a laptop and the server must not drift, and moving hosts must be a restore, not a rebuild.
- Where: docs/01 ADR-1g; infra/postgres/migrations; CLAUDE.md "Repo layout".

### D-005 · 2026-08-28 · Binary-quantised vectors, guarded by an ablation (ADR-1d)
Area: architecture · Status: standing (not yet built)
- Decision: store vectors as `bit(1024)`, with a cross-encoder reranking by reading the text. Fall back if binary
  costs more than 2 NDCG points after reranking.
- Why: about 32 times smaller than float32 at full statutory scale.
- Where: docs/01 ADR-1d; docs/10 ablations.

### D-006 · 2026-08-28 · Published corpus scope is a deployment parameter (ADR-1e)
Area: architecture · Status: standing
- Decision: instruments are promoted to the live index by scope tag. The same schema serves a demo and a pilot.
- Why: narrowing scope to fit a host must be configuration, never a schema compromise.
- Where: docs/01 ADR-1e.

### D-007 · 2026-08-28 · Offline: a signed one-way corpus, and verified answers rather than an on-device model (ADR-1b, ADR-1c)
Area: architecture · Status: standing
- Decision: corpus patches are server-signed and one-way. User data syncs last-writer-wins. Offline answers ship as
  verified artefacts in a pack tier, not from an on-device generator.
- Why: a 1B four-bit model is about 800 MB and reasons about Pakistani law worse than the server already did.
- Where: docs/01; docs/08 §3.5.

### D-008 · 2026-08-28 · Retrieval and generation choices (ADR-2, ADR-4, ADR-5, ADR-6)
Area: architecture · Status: standing (L3/L4 not yet built)
- Decision:
  - Fine-tune the retriever and reranker; generation sits behind a provider port (ADR-2).
  - Retrieve across Urdu and English directly, not through a translation pipeline (ADR-4).
  - Roman Urdu is a first-class input (ADR-5).
  - Claim attributed generation with measured faithfulness, never "zero hallucination" (ADR-6).
- Why: equity across scripts, measurable quality, and no impossible claims.
- Where: docs/01; docs/04; docs/05.

### D-009 · 2026-08-28 · Text layer first; OCR is a fallback lane (ADR-3)
Area: corpus · Status: standing
- Decision: OCR runs only when the text layer is unusable, and how often it runs is a metric.
- Why: OCR introduces errors that a born-digital text layer does not.
- Where: docs/01 ADR-3; docs/02.

### D-010 · 2026-08-28 · Bitemporal provisions; the provision is the citable unit (ADR-7, ADR-10)
Area: schema · Status: standing
- Decision: provision versions carry validity ranges with an exclusion constraint, and no query reads them without
  a date. Chunks are derived; no chunk identifier exists above L2.
- Why: INV-4 and INV-5. Re-chunking must never break a stored citation.
- Where: docs/01; docs/03; docs/03b.

### D-011 · 2026-08-28 · A public page per provision; curation console and golden set first (ADR-9, ADR-11, ADR-12)
Area: architecture · Status: standing
- Decision:
  - The web tier is server-rendered, with a crawlable page per provision.
  - The curation console is built in phase 1.
  - The golden evaluation set is built before any tuning.
- Why: distribution and citation; and nothing can be tuned without the instrument that measures it.
- Where: docs/01; docs/10.

### D-012 · 2026-08-30 · Build one small component at a time, completely
Area: process · Status: standing
- Decision:
  - Decompose any multi-part request and finish one slice (it runs, is tested, enforces its invariants, matches its
    doc) before starting the next.
  - Work in layer order, L1 to L7.
  - Every decision cites a document. External facts (prices, limits, the status of a statute) are verified, never
    recalled.
- Why: breadth-first produces half-built modules, and remembered vendor and statute facts were wrong more than once.
- Where: CLAUDE.md "How to work here"; the `nizam-workflow` skill; commit ccb3f84.

---

## Corpus building (September 2026)

### D-013 · 2026-09 · Source and decision evidence is append-only
Area: corpus · Status: standing
- Decision: re-extraction or re-segmentation first retires the previous revision (`is_active`, `supersedes_*_id`,
  `retired_at`). Current-state queries read active views, and the application reads the narrower release views.
- Why: learned after shipping the mistake; a decision without its evidence cannot be defended or replayed.
- Where: CLAUDE.md "Two rules the corpus taught"; docs/03.

### D-014 · 2026-09 · A criterion asserts a rule, not today's count
Area: process · Status: standing
- Decision: audit criteria assert the rule and report the number.
- Why: two criteria written as fixed counts failed on healthy data within a day.
- Where: CLAUDE.md; tools/audit/criteria.sql; docs/CORPUS-CRITERIA.md.

### D-015 · 2026-09-14 · A footnote is never a section opener
Area: corpus · Status: standing
- Decision: a footnote run is apparatus wherever it sits on the page, and a footnote number may not open a section
  or set a boundary.
- Why: 142 stored "sections" were footnotes, and replaying made it worse.
- Where: commits 4530a32, 527cac1, cc41310. D-062 repairs a later case where a source's footnotes escaped this.

### D-016 · 2026-09-14 · S7 is a parser-repair queue: fix, replay, re-attach, then adjudicate
Area: process · Status: standing
- Decision: a structural collision is fixed in the parser and replayed before anyone adjudicates it. After a replay,
  the repairs run in a fixed order: re-link duplicates, re-attach source readings and contents decisions, re-derive
  metadata, refresh serving.
- Why: of 430 decisions written before one replay, 49% came back as the same collision; that reading was done twice.
- Where: commits 55fd62e, 13cdae0; tools/post_replay_sequence.sh.

### D-017 · 2026-09 · Releases are measured against signed baselines; the count may rise, never fall
Area: process · Status: standing
- Decision: every release batch is checked against a signed baseline. Every pinned released tree must rebuild
  unchanged after each parser change. No document may gain released expressions without a declared reason.
- Why: a duplicate observation once put a second, uncorrected Constitution into the release (doc 4419, 12 Oct).
- Where: tools/released_count_guard.py; post_replay_sequence.sh step 2c; tools/recrawl/pipeline.sh.

### D-018 · 2026-10-06 · An unnumbered provision is never cited as "section X"
Area: corpus · Status: standing
- Decision: a provision printed without a number gets no numeric label unless an owner decision is cited for it.
- Why: INV-1. An invented number is a wrong citation.
- Where: commit cd9937f; `is_unnumbered_provision` in nizam/shared/corpus_types.py.

### D-019 · 2026-10-06 · Segmentation profiles are pinned per released document
Area: corpus · Status: standing
- Decision: parser rules are ported into versioned profiles (unreleased-v4, then v5, pinned by 0068). A released
  document keeps its pinned profile.
- Why: a parser improvement must not silently change law that is already released. Profile v5 once merged sections
  34–85 of doc 5872 into section 33.
- Where: docs/SEGMENTATION-PROFILES.md; migration 0068; commits cd9937f, 8152788.

## Release and status (October 2026)

### D-020 · 2026-10-20 · A file that is not the law's text is kept out of release
Area: corpus · Status: standing
- Decision: an unofficial translation, or a Bill whose enacted text is held, names its authoritative document and
  is not released. A copy missing pages records source incompleteness instead of being guessed at.
- Why: only authoritative text may be served as law.
- Where: migrations 0054, 0060, 0065; audit C9; commit 6239151.

### D-021 · 2026-10-21 · Statutory repeal status only from an exact match in held text
Area: linking · Status: standing
- Decision: a released Act's whole-enactment repeal links to a held law only on a unique title, year and
  jurisdiction match, with no qualifier and no revival. The repeal date is recorded only where the repealing Act
  prints one date and commences at once.
- Why: a wrongly repealed law disappears from service, which is worse than a missed link.
- Where: migration 0066; audit A14; commit 54989ab; tools/record_statutory_repeals.py.

### D-022 · 2026-10-21 · Owner q6: an Ordinance followed by an Act of the same title is superseded, but its status is not set
Area: owner ruling · Status: standing
- Decision: link the Ordinance to the later Act (`instrument_supersession`). The link never sets the Ordinance's
  status.
- Why: the owner's answer to decision question q6.
- Where: migration 0067; commit 8152788.

### D-023 · 2026-10-25 · Owner delegation: decide with the recommended option, and never hold
Area: owner ruling · Status: standing
- Decision: questions that would go to the owner are decided with the recommended option and recorded as delegated
  decisions. Never choose "keep unreleased" or "release only part". Every page decided on is still read, and text
  seen to be wrong is fixed from the page image, never released as it is.
- Why: the owner's review time was the bottleneck.
- Where: the owner's chat, 25 Oct 2026; delegated decision exports under .artifacts/decision-review.

## L2 legal data layer (November 2026)

### D-024 · 2026-11-11 · Superseded trees are pruned only through an archive and a restore proof
Area: schema · Status: standing
- Decision: retired revisions are archived, a restore of the archive is proved, and only then are they removed.
  Revisions that any evidence still names are kept.
- Why: the database grew to 15 GB of retired trees, but evidence must never lose what it points at.
- Where: commit 5e80f0f; tools/test_prune_retired.sh; tools/prune_retired_live.sh.

### D-025 · 2026-11-11 · The release view serves one row per instrument
Area: serving · Status: standing
- Decision: as named. Doc 9164's manifest was relinked to its live tree.
- Where: commit e9f5b7e.

### D-026 · 2026-11-11 · Instrument metadata comes only from evidence, keyed by source
Area: schema · Status: standing
- Decision: display titles, numbers, dates and text language are recorded append-only, keyed by source, and derived
  in both directions after every replay. The portal's own date field is never used as an enactment date; it holds
  placeholders, upload dates and Gazette dates.
- Why: INV-1 renders citations from records, so the records must carry their basis.
- Where: migration 0070; audit A15; commit e82fde1; tools/apply_instrument_metadata.py.

### D-027 · 2026-11-11 · `operative_provision` is the only way law text is read
Area: serving · Status: standing
- Decision:
  - The view requires `nzq.as_of`.
  - It excludes repealed and uncommenced law.
  - It serves Urdu only as `text_ur`.
  - It flags commencement, invalidation and extent coverage instead of inferring them.
- Why: INV-5, and docs/03b's position that notifications are not in the statute text.
- Where: migration 0071; docs/03b §6.2 (as built).

### D-028 · 2026-11-11 · An amendment footnote links only to a unique, jurisdiction-consistent law
Area: linking · Status: standing
- Decision: an amending law is resolved from a printed footnote only on a unique match within the same
  jurisdiction. Otherwise it stays unresolved.
- Why: number series collide (West Pakistan and Bombay Acts are filed under "fed"); a number collision is not a
  match.
- Where: migrations 0072–0074; commit e82fde1.

### D-029 · 2026-11-12 · Owner: as-made Gazette texts stay citable, but only the consolidated twin is served
Area: owner ruling · Status: standing
- Decision: about 40 laws exist both as the original Gazette issue and as the Pakistan Code consolidated text. Each
  reviewed pair is linked; both stay released and citable; only the consolidated text is served as law. A repeal
  recorded on either text repeals the law.
- Why: six linked laws had their repeal recorded only on the as-made copy and were being served as current.
- Where: migrations 0075–0077; commit d6d47f5.

### D-030 · 2026-11-12 · Sindh Urdu and Sindhi texts are acquired, but never extracted as they are
Area: corpus · Status: standing
- Decision: Urdu and Sindhi files are paired with their English law by PubID. Their text layer is reversed and its
  digits remapped, so it is never extracted directly. No Urdu statute text is landed yet.
- Why: the extracted text is not the printed text.
- Where: commits 0dc6fa5, 7f9705f, 0474d44; tools/recrawl/pipeline.sh (extraction scoped to the version's blobs).

### D-031 · 2026-11-13 · A label defect is a label that breaks its neighbours' run
Area: corpus · Status: standing
- Decision: the release's label check is "does the label break the sequence of the labels around it". It is not
  "does the label disagree with its first block", which flagged mostly correct rows.
- Why: about 400 "disagreement" rows were mostly correct; the sequence break found 1,632 real ones.
- Where: tools/audit/released-label-breaks-sequence.sql; tools/audit/label_triage.py; commit 7b065cc.

### D-032 · 2026-11-14 · Owner: scope adds Islamabad Capital Territory, AJK and Gilgit-Baltistan
Area: owner ruling · Status: standing
- Decision: new sources pk-ict, pk-ajk and pk-gb. An Islamabad-only Act of Parliament stays "fed"; "ict" is for
  instruments made by ICT authorities. The segment worker refuses a source it does not know instead of falling back
  to "fed".
- Why: the owner's decision; docs/02 §2.2 already listed the AJK and GB assemblies as P1 sources.
- Where: commit dce4c70; tests/test_source_jurisdiction.py; CLAUDE.md.

### D-033 · 2026-11-14 · `legal_edge` is a view over source-keyed records, not a stored table
Area: linking · Status: standing
- Decision: the docs/03b edges (`amends`, `repeals`, later `empowers`) are resolved at read time from
  `amendment_reference`, `statutory_repeal` and the delegation records.
- Why: a stored table of UUIDs would be orphaned by the next replay (decided by the lead under the standing
  delegation).
- Where: migrations 0079, 0089; docs/03b §6; docs/SCHEMA.md.

### D-034 · 2026-11-14 · Owner: only laws that need no OCR are landed
Area: owner ruling · Status: Superseded by D-114
- Decision: scanned laws are not landed for now: 874 AJK and 151 GB scans.
- Why: the owner's rule for this phase.
- Where: CLAUDE.md "Current state"; docs/CORPUS-STATE-2026-11-17.md.

### D-035 · 2026-11-14 · Stage and preflight every law before landing it
Area: process · Status: standing
- Decision: stage the file, run `preflight_segment.py` (extract, segment and text gate), select, then land. A law
  that fails a gate after landing sits held until it is fixed.
- Why: landing first and repairing afterwards had left released law with defects.
- Where: commit ca7a89a; docs/CORPUS-STATE-2026-11-17.md "Before any corpus mutation".

### D-036 · 2026-11-15 · AJK citations never fall back to federal law
Area: linking · Status: standing
- Decision: AJK amendment and repeal citations resolve within AJK only, behind a law-stem guard.
- Why: AJK Act numbers collide with federal ones.
- Where: migration 0080; commit 752601d.

### D-037 · 2026-11-15 · A batch repair is proved by a tree diff, not a hash
Area: process · Status: standing
- Decision: every document a batch changes is checked by a word diff of its old and new trees. Afterwards the whole
  post-replay sequence runs.
- Why: a hash proof covers only what it normalises. The diff caught nine Sindh documents where setting a running
  head aside dropped the provision it opened.
- Where: commit cdf12bf; .artifacts/treediff.py.

### D-038 · 2026-11-16 · Dates and status only from printed evidence
Area: serving · Status: standing
- Decision:
  - Enactment: assent statement, then the bracket date, then the date line. The federal Pakistan Code bracket date
    is not the assent day.
  - Commencement: general clauses defaults apply only where their condition is printed.
  - In force: recorded only for commenced Acts with no repeal known.
- Why: full coverage needs Gazette notifications that the corpus does not hold, so the rest must be declared
  unknown, not guessed.
- Where: migrations 0081, 0082; commit 183f9b6.

### D-039 · 2026-11-16 · Every law has a currency and a reason; unknown is never served as current
Area: serving · Status: standing
- Decision: currency (current, not current, historical) is derived from standing records, with its reason and the
  earliest date the evidence proves the law stopped. Not-current and historical law is dropped from that date.
- Why: golden set 1 found the Prevention of Electronic Crimes Ordinance 2008 and the Companies Ordinance 1984
  served as current law.
- Where: migrations 0083–0088; commit 0c14d20.

### D-040 · 2026-11-16 · Ordinance lapse is read from the constitutions' own text
Area: serving · Status: standing
- Decision: Ordinances lapse under the article text in force when they were made: Art. 89 and 128 before and after
  2010, and AJK Interim Constitution Art. 41. Continued Ordinances amended later are tested as Acts.
- Why: 1,064 Ordinances lapsed by the constitutions' own words.
- Where: migrations 0091, 0092; commit 499f194.

### D-041 · 2026-11-16 · A serving snapshot that the audit keeps fresh
Area: serving · Status: standing
- Decision: `mv_instrument_serving` holds each law's release, currency, reach and historical window, and
  `operative_provision` reads it. Refresh it (`tools/refresh_serving.py`) after any status or record change; audit
  A16 fails while it is stale.
- Why: one territory took 7 min 25 s to serve; with the snapshot it takes 8.7 s.
- Where: migrations 0093, 0094; audit A16.

### D-042 · 2026-11-16 · Subordinate laws link to the law and section they were made under
Area: linking · Status: standing
- Decision: an `empowers` edge from the enabling law to the subordinate law, read from the subordinate law's
  printed enabling clause.
- Where: migrations 0089, 0090; commit 9447768; tools/record_delegation.py.

### D-043 · 2026-11-16 · Owner: no more online status research; unverified laws are presumed in force
Area: owner ruling · Status: standing
- Decision: a law whose status no text settles is recorded in force on the basis `owner_presumption_in_force`. The
  reason it would otherwise have had is kept in the evidence. Evidence of ending is never overridden: a statutory
  repeal, a portal repeal note, a pre-1947 archive text, or a subordinate law of a historical parent.
- Why: the owner's ruling; the remaining sources (in-force registers, commencement notifications) do not exist in
  usable form.
- Where: commit 33bdb51; tools/record_status.py (`OWNER_PRESUMPTION`).

### D-044 · 2026-11-16 · Where and when a law runs is read from its own text
Area: serving · Status: standing
- Decision:
  - A federal law's own extent clause decides its reach over the title reading.
  - "The capital of the Federation" means Karachi in laws up to 1960 and Islamabad from 1963.
  - A provincial repeal of a federal-text law removes it in that province only.
  - Held text is served back to the date it is known to be the law: its start, or its latest dated amendment. Any
    undated amendment makes earlier dates unknown.
- Why: golden set 3 found the Hindu Marriage Act 2017 served in Sindh, and repealed laws served in provinces that
  had repealed them.
- Where: migrations 0095–0100; audit A17; commit bb49c29; tests/test_territorial_serving.py.

### D-045 · 2026-11-16 · Golden sets check their answers against the held text at every build
Area: evaluation · Status: standing
- Decision:
  - Each case's propositions carry patterns the provision text must match at build time.
  - A provincial copy of a federal code counts as equivalent only if its text is identical; a differing copy stops
    the build.
  - A tenth of cases are deliberately unanswerable.
- Why: a golden set that drifts from the corpus measures nothing. Punjab's copies of some codes do differ (Family
  Courts s.10, PPC s.500).
- Where: evals/golden (golden_common.py, build_set1–4); commits 88719df, ffdfd32; docs/10.

### D-046 · 2026-11-16 · Gilgit-Baltistan acquired from archived official captures
Area: corpus · Status: standing
- Decision: every PDF on the GB Assembly site returned 404, so its Acts were staged from Internet Archive captures
  of the official site, hash-checked, and preflighted. 27 text-layer Acts were landed and released.
- Where: commit 909b562; tools/acquire/stage_wayback.py.

### D-047 · 2026-11-17 · Catalogue year and kind are corrected from the law's own text
Area: schema · Status: standing
- Decision: a standing assertion of `year` or `kind` corrects the catalogue value after every replay. The ltree
  path keeps the catalogue values, so paths stay stable.
- Why: five laws carried the wrong year or kind (6688, 8846, 9067, 11379, 11382).
- Where: migration 0101; tools/evidence/catalogue-corrections-2026-11-17.sql.

### D-048 · 2026-11-17 · The pre-1947 rule applies to every kind of instrument
Area: serving · Status: standing
- Decision: a pre-independence archive text is never presumed in force, whatever its kind.
- Why: correcting doc 6688 to an Ordinance exposed 31 pre-1947 Ordinances that had escaped the rule.
- Where: `pre_independence_archive_text()` in tools/record_status.py.

### D-049 · 2026-11-17 · Repeals at unit level, and the units a whole repeal excepts
Area: serving · Status: standing
- Decision: a later law's repeal of a section, Part or Article drops that unit's subtree from the repeal date
  (0102). Units that a whole repeal expressly excepts stay served (0103), for example the Companies Ordinance 1984
  ss.282A–282N (Part VIIIA).
- Why: the Sindh Finance Act 1994 s.9 was still being served, and Part VIIIA was hidden by the Ordinance's repeal.
- Where: migrations 0102, 0103; audit A18; tools/record_provision_repeals.py (post-replay step 4a2).

### D-050 · 2026-11-17 · Two checked transfer formats for the database
Area: process · Status: standing
- Decision:
  - Logical: `./nz export` / `./nz restore`. The restore checks the sha256, the dump's database name and the corpus
    signature, and runs ANALYZE before the first view refresh.
  - Byte-exact: `./nz export --physical` / `./nz restore --physical`.
- Why: partners need an exact database. A bare restore once silently loaded a September dump of the retired
  database, and a refresh without statistics hung for over 35 minutes.
- Where: infra/scripts/restore.sh; SETUP.md; docs/CORPUS-STATE-2026-11-17.md.

### D-051 · 2026-11-17 · Snapshot files are deleted only on the user's confirmation
Area: process · Status: standing
- Decision: the roughly 13 GB of old snapshot files on E: stay until the user confirms deletion. Archives that a
  prune batch names are kept outside rotation.
- Why: lost prune evidence cannot be recovered; the archives for prune batches 3 and 4 were already rotated away.
- Where: docs/CORPUS-STATE-2026-11-17.md "Storage".

## Mobile client, first slices (17 November 2026)

### D-052 · 2026-11-17 · The app reads law text only through `operative_provision`
Area: client · Status: standing
- Decision: `GET /v1/law/provisions/{id}/text?as_of&territory` returns the unit and its whole served subtree in
  printed order, capped at 400 nodes, with a `not_served` code when nothing is served. The unit is resolved first,
  and the view is queried with the id and path as values.
- Why: the September adapter read `provision_version` directly and would have shown repealed sections as current.
  Joining the view from a CTE took 47 s; querying with values takes about 10 ms.
- Where: nizam/storage/library_read.py; tests/test_library_api.py; docs/MOBILE-LIBRARY-PREVIEW.md.

### D-053 · 2026-11-17 · No backdrop blur in the app
Area: client · Status: standing
- Decision: glass panels are solid; no `BackdropFilter`.
- Why: it aborted Impeller's OpenGL ES raster thread, which phones without Vulkan use, and it cost an offscreen
  pass on every frame for an effect that was barely visible.
- Where: apps/mobile/lib/design/components.dart; docs/MOBILE-LIBRARY-PREVIEW.md.

### D-054 · 2026-11-17 · Status wording follows the evidence
Area: client · Status: standing
- Decision: a law in force only by the owner's presumption reads "Treated as in force". A recorded commencement
  reads "In force since <date>". Not-law outcomes are notices, never error styling. The status banner sits above the
  text.
- Why: doc 13; a presumption must not read as a verified fact.
- Where: apps/mobile/lib/domain/law_status.dart; design/status_banner.dart.

### D-055 · 2026-11-17 · Citations are rendered by the server, from database fields
Area: client · Status: standing
- Decision: `render_citation(title, year, kind, label)` builds forms like "Pakistan Penal Code, 1860, s. 302" or
  "…, Preamble". It returns nothing rather than guess. The client only displays it.
- Why: INV-1.
- Where: nizam/storage/library_read.py; tests/test_library_api.py.

### D-056 · 2026-11-17 · A law page lists its sections lazily, with prefetch
Area: client · Status: standing
- Decision: `/v1/law/instruments/{id}/sections` serves a cached index per (law, date, territory), 40 to a page. The
  client asks for the next page 15 rows before the end of what is loaded. Each card shows the name (a button), two
  lines of the section's words, and "Read more".
- Why: the owner asked for a list that never feels like loading. A warm page takes about 5 ms.
- Where: nizam/api/library.py; apps/mobile/lib/presentation/sections.dart.

### D-057 · 2026-11-17 · The popular-laws shelf names laws by document and checks their titles
Area: client · Status: standing
- Decision: 18 laws are named by document id together with a title pattern they must match. A document whose title
  has changed is dropped rather than shown under a wrong name.
- Where: nizam/api/collections.py.

### D-058 · 2026-11-17 · Reading modes change density and tools, never what is served
Area: client · Status: standing
- Decision: the Everyday, Student, Lawyer and Judge modes change text size, grouping, citations, page numbers and
  the Judge record panel only. A mode is a reading preference, not an identity, and it is not yet kept across
  restarts.
- Why: doc 13 §02 ("progressive disclosure, not information deletion"; "evidence density, not certainty").
  Persisting the mode needs a package that would force the Android toolchain upgrade (see D-061).
- Where: apps/mobile/lib/domain/reading_mode.dart.

### D-059 · 2026-11-17 · Catalogue search reads the serving snapshot with a trigram index
Area: serving · Status: standing
- Decision:
  - Search `mv_instrument_serving` behind a trigram index (0105; 0104's index on the base table is dropped).
  - Sort by title, ignoring a leading number, punctuation or "The".
  - Title-prefix matches first, amending laws last.
  - The catalogue therefore lists only laws in the snapshot. The 51 as-made Gazette texts are reached through their
    consolidated twin (D-029).
- Why: search took 0.9 s and now takes 6–8 ms. Urdu titles had sorted first.
- Where: migrations 0104, 0105; library_read.py `_instruments`; tests/test_historical_expression.py.

### D-060 · 2026-11-17 · The source's dash glyph is shown as a dash; stored text stays verbatim
Area: client · Status: standing
- Decision: the Pakistan Code PDFs' small double-dash glyph, which their text layer gives as two underscores
  ("committed by__"), is displayed as "—". Longer runs (blanks to fill in) are left alone. The database text is not
  changed.
- Why: checked on the PPC page image (p.30). The stored text is evidence and stays as extracted.
- Where: `printedDashes` in apps/mobile/lib/presentation/statute_text.dart; test/statute_text_test.dart.

### D-061 · 2026-11-17 · The Android toolchain stays pinned for now
Area: client · Status: standing
- Decision: Flutter 3.29 with Gradle 8.10; `url_launcher_android` pinned at 6.3.16. Release signing is not
  configured yet.
- Why: 6.3.18 needs AGP 8.12.1. The toolchain is upgraded in one deliberate step, not package by package.
- Where: apps/mobile/pubspec.yaml; docs/MOBILE-LIBRARY-PREVIEW.md.

## The Pakistan Penal Code repair (17 November 2026)

### D-062 · 2026-11-17 · The PPC's leaked footnotes are set aside, not hand-edited
Area: corpus · Status: standing
- Decision: the federal PPC (doc 4441) was repaired through the standard workflow:
  1. a hold row taking it out of release;
  2. a block-repair spec: 23 footnote blocks set aside, and two blocks re-read as the section text alone;
  3. a replay;
  4. a tree diff;
  5. the verifier chain;
  6. the post-replay sequence.
- Why: 23 footnote blocks had been read as body text. That gave five false sections (the false "70" held s.4's
  clauses (1)–(4)) and footnote wording inside about 30 sections, some mid-sentence. The diff proved that all 1,154
  removed words came from the footnote blocks and that nothing was added.
- Where: tools/evidence/hold-ppc-footnotes-2026-11-17.sql; .artifacts/recrawl-queue/specs/blockfix-4441.json.

### D-063 · 2026-11-17 · Chapters inserted by amendment open their own chapter
Area: corpus · Status: standing
- Decision: the reviewed-chapter-opener rule accepts the inserted-chapter print form ("2[CHAPTER VA",
  "1[CHAPTER XVI A]") only for blocks named on a page review. The label joins the letter to the numeral ("XVIA"),
  the form the Code itself prints for VA, IXA and XXA. The PPC's body starts at "CHAPTER I", so Chapter I and the
  Preamble are law text.
- Why: six inserted chapters were being read as the end of the section before them. The Code's opening page had
  been read as contents, so the Preamble was not served at all.
- Where: nizam/corpus/segment.py (rule `reviewed_chapter_opener`); tests/test_ppc_inserted_chapters.py;
  tools/evidence/hold-ppc-structure-2026-11-17.sql; specs/blockfix-4441c.json.

### D-064 · 2026-11-17 · A contents reading is repeated for a twin instrument by evidence file
Area: process · Status: standing
- Decision: when a replay rebuilds twin instruments and the re-attach tool refuses (one label names an entry in
  each twin), the standing reading of an unchanged page is recorded again for the twin by an evidence SQL file that
  cites the decision it repeats.
- Why: the page has not changed, and leaving the gap pending would block release.
- Where: tools/evidence/carry-ppc-362N-twin-2026-11-17.sql, carry-ppc-362N-pass2-2026-11-17.sql.

### D-065 · 2026-11-17 · The law page lists the preamble first and titles each chapter
Area: client · Status: standing
- Decision: the section index includes preambles, sorted first. A chapter group's title is its heading or, where
  the parser stored the printed title line as the chapter's own words, that short text ("Chapter V — OF ABETMENT").
- Why: 477 released laws carry a preamble numbered after their first section.
- Where: library_read.py `_section_index`; apps/mobile/lib/presentation/sections.dart.

### D-066 · 2026-11-17 · Every decision is recorded in this log
Area: process · Status: standing
- Decision: this file is the single log of decisions. CLAUDE.md requires an entry in the same change that makes
  any new decision.
- Why: the owner asked for a trace back through every design, corpus and linking decision.
- Where: docs/DECISION-LOG.md; CLAUDE.md "Decision log".

### D-067 · 2026-11-17 · The release baseline is re-signed at the full release
Area: process · Status: standing
- Decision: the released-count guard (post-replay step 2c) compares against claude-baseline-89, signed on 17 Nov at
  10,339 released, 0 blocked (git 909b562). The September baseline (claude-baseline-88) is kept, unchanged, as a
  record.
- Why: every one of the 587 rises the guard reported against claude-baseline-88 was a law released through the
  October–November landings, each under its own review. With the stale baseline the guard stopped every
  post-replay sequence, so the steps after it ran by hand and the guard protected nothing. Re-signed, it again
  stops a real undeclared rise; against baseline 89 it reports 0.
- Where: `tools/second_parser_release.py prepare --out .artifacts/release-work-2026-09-24/claude-baseline-89`;
  tools/released_count_guard.py picks the newest baseline. Baselines live under `.artifacts/` (not in git), so a
  restored copy on another machine has none until it signs its own (the guard exits 2).

### D-068 · 2026-11-17 · A preamble printed under an empty Part or Chapter heading comes first in the tree
Area: corpus · Status: standing
- Decision: segmenter rule `preamble_before_empty_division`. A top-level preamble moves ahead of the run of Part or
  Chapter headings printed just above it, when none of those divisions holds a unit read before the preamble and
  none repeats the kind and label of an earlier child of the root. Only sibling order changes.
- Replays, each under a recorded approval:
  - The `--release-diff` dry-run selects only laws whose rebuild differs from the released tree in ordinals and
    nothing else.
  - The PPC's pass was held, and its contents reading carried (D-064).
  - In two rounds (257, then 104), 252 laws' preambles moved: 148 in the first round, then 104 more once the
    repeated-label guard was narrowed to later occurrences only.
  - The proof query found every replaced tree equal to its successor on path, parent, kind, label, pages, first
    block, text and heading. 18,529 units were renumbered, the release stayed at 10,339, and the guard (D-067)
    reported 0 rises.
  - Misordered released laws fell from 283 to 44.
- Why: consolidated texts print "PART I PRELIMINARY" (the PPC: "CHAPTER I INTRODUCTION"), then the preamble, then
  section 1. The walk appended the preamble after the still-empty division, so in document order (`ordinal`)
  sections 1..n came before the preamble printed above them: 283 released laws, 21,359 units. D-065's figure of
  477 compared ordinals across different parents and overstated it. Paths come from labels, but a repeated sibling
  key takes its position (`pt_I_n1_1`), so moving past one would renumber a stored path (INV-4). The rule refuses
  those cases.
- Left as they were (44 laws):
  - laws whose misordering comes from block order (units on page 1 whose first block sorts before the preamble);
  - the few where a jumped division is a later occurrence of a repeated label;
  - 7 whose rebuild differs for reasons older than this rule (the same diff with the rule disabled).
- Where: nizam/corpus/segment.py `preamble_before_empty_division`; tests/test_preamble_order.py; the worker's
  `--release-diff` dry-run (nizam/workers/segment.py); tools/evidence/hold-ppc-preamble-order-2026-11-17.sql,
  carry-ppc-362N-pass3-2026-11-17.sql.

### D-069 · 2026-11-17 · The Constitution's body starts at its Preamble, and its Annex is its own unit
Area: corpus · Status: standing
- Decision: two page-read readings for the Constitution of 1973 (doc 4419, both observations of the one file) were
  recorded:
  1. a body start at the "PREAMBLE" head (`source_body_start_block` 772043, p17);
  2. an Annex opener at "1[ANNEX" (`source_division_openers`, kind `annexure`, label "ANNEX", p145).
- The law was held, replayed under a recorded approval, re-verified, and the full post-replay sequence ran. The tree
  now reads: the Preamble, then Parts I–XII, with the Annex (the Objectives Resolution) at the end of Part XII.
- Why:
  - The parser read pages 17–19 as contents. So the Preamble was not served, and Articles 1–6 stood outside Part I.
  - The Objectives Resolution's recital in the Annex had become the instrument's "Preamble". Its words ("Allah
    Almighty") are the Annex's; the Preamble's are "Almighty Allah".
  - The Annex head, printed with its insertion mark "1[", was read as the end of Article 280(8).
- Proof (`.artifacts/const_proof.py`), per observation:
  - 1,925 of 1,927 units are equal on kind, label, pages, first block, heading and text.
  - 24 units (Articles 1–6 and their clauses) changed path from `…s_1` to `…pt_I.s_1`, as the PPC's sections did
    under Chapter I (D-063). No stored citation used those paths; the golden sets cite by document and label.
  - Two units changed: the Preamble's text is now the Preamble's, and Article 280(8) no longer ends with the Annex
    head. Two units are new: Part I "INTRODUCTORY" and the Annex.
- Afterwards:
  - the guard (D-067) reported 10,339 → 10,339 with 0 rises;
  - audit 40/40;
  - golden sets 1–4 rebuilt with 0 problems (provision ids are regenerated by a replay).
- Where: tools/evidence/constitution-4419-2026-11-17/ (readings.json and the four page renders);
  tools/evidence/hold-constitution-structure-2026-11-17.sql.

### D-070 · 2026-11-17 · One page for the Constitution; units named as the law names them; the reader moves on
Area: API and client · Status: standing
- Decision:
  1. "Explore constitutional texts" opens one page (`/constitution`), not a title search. It shows:
     - the Constitution itself: its standing, a start at the Preamble, its Parts by printed title;
     - then the texts around it, grouped by how they relate: its amending Acts and Orders (newest first, each with
       its count of recorded `amends` edges), an earlier edition (shown only when the date falls in its historical
       window, 0064), the constitutional instruments before 1973, and the AJK Interim Constitution's amendments.
     Membership is pinned server-side by document id and title pattern (`nizam/api/collections.py`,
     `GET /v1/law/collections/constitution`), as the popular shelf is. Group keys are codes; the client words them.
  2. A constitution's numbered units are Articles. The segmenter stores them as `section`; the instrument's stored
     kind `constitution` decides the noun, in the rendered citation ("…, 1973, Art. 199") and in the client
     (`domain/law_units.dart`).
  3. A Part, Chapter, Schedule or Annex without a heading is captioned with its own short served words (≤120
     characters, read through `operative_provision` as at the date). This applies to the structure list and the
     reader's trail, extending D-065. It replaces the bare "Read this unit" cards.
  4. The reader shows the path to the unit (law › Part › Chapter) and the units either side in printed order
     (`GET /v1/law/provisions/{id}/neighbours`, from the cached section index). This is fetched beside the text, never
     in its way. Its status banner is compact only for in-force or presumed standing.
  5. The section index lists an annexure or appendix, as it lists a schedule.
  6. Lists scroll by drag from any pointer (`MaterialScrollBehavior.dragDevices`). The home shelf also has
     previous/next buttons.
- Why: the owner asked for the Constitution to open as the Constitution, with the related texts explained on one
  page. The law page called Articles "sections". The structure view showed untitled cards. The reader had no way
  forward but Back. The emulator's mouse and a laptop touchpad could not drag the sideways shelf.
- Measured, on the emulator, 18 Nov:
  - Build (our code) is inside 16.7 ms for most frames: home p90 15.7 ms, reader max 14 ms.
  - Raster through the emulator's GL translator is not: home p50 20 ms, reader 68 of 271 frames over.
  - The reader drew within budget on the same emulator on 17 Nov. On 18 Nov the emulator also restarted its system
    server and showed "System UI isn't responding", with 2 GB guest RAM and about 1.8 GB free on the host.
  - So the stutter is mainly the emulator; a phone measurement is still owed.
- Where: nizam/api/collections.py, library.py; nizam/storage/library_read.py; apps/mobile/lib/presentation/
  constitution.dart, reader.dart, discover.dart, popular.dart; apps/mobile/lib/domain/law_units.dart;
  tests/test_library_api.py; apps/mobile/test/law_units_test.dart; integration_test/scroll_perf_test.dart.

### D-071 · 2026-11-18 · Boundary evidence is never pruned; the lost rows are restored
Area: corpus · Status: standing
- Decision:
  1. A `segmentation_boundary_candidate`'s link to the instrument it was recorded against becomes optional
     (migration 0106). The retired-revision prune now severs that link instead of deleting the candidate and its
     adjudications.
  2. The 228 candidates that active expression manifests cite but the live tables had lost were restored from the
     prune's own archive records (`instrument_revision_archive_manifest.archived_record->'boundary_candidates'`).
     They came back as originally recorded: same ids, evidence and adjudications (226 decisions, all
     `confirmed_split`). Only `instrument_id` is NULL, because it named the pruned revision.
  3. Audit criterion A19: every candidate an active manifest cites is held.
- Why: post-replay step 2 refused 19 reviewed multi-expression documents ("need a recorded confirmed_split boundary
  candidate at their first span start").
  - The candidates were keyed to the instrument that was active when they were recorded. A replay retired that
    instrument, and the 11 Nov prune (batch f97cfaf2) deleted 226 candidates with it; the 9 Sep prune deleted 2.
  - That was decision evidence for 99 documents. The archive dump (sha256 37c93bd6…) holds the same rows.
- After the restore:
  - A19: 315 citations, 0 missing; audit 41/41.
  - Step 2 re-materialised 18 of the 19, as identical rebuilds; the release stayed at 10,339.
  - Document 4347 is refused. Its expression 3 would rebuild with item 1 read as a "Part 1"; the released tree (Part
    I, items 1–5) is the better one and stands. Logged as older drift.
- Where: infra/postgres/migrations/0106_boundary_candidate_survives_prune.sql; tools/prune_retired_instruments.sql;
  tools/evidence/restore-boundary-evidence-2026-11-18.sql; tools/audit/criteria.sql (A19).

### D-072 · 2026-11-18 · Gazette page heads are page furniture, not a Part of the law
Area: corpus · Status: standing
- Decision: segmenter rule `gazette_running_head` (`gazette_furniture()`), applied after the curation readings.
  - **Recognised as furniture:**
    - a Gazette running head: odd pages "PART I] THE GAZETTE OF PAKISTAN, EXTRA., JAN. 29, 2025 23", even pages
      "24 THE GAZETTE OF PAKISTAN, … [PART I";
    - the issue's own Part heading: "PART I" over "Acts, Ordinances, President's Orders and Regulations".
  - **Where it matches:** a head is matched as a whole line. A head broken over two or three lines counts only when
    it ends in the Gazette's date and page.
  - **What it does:** a block that is only a head takes role `running_header`. A head fused onto a block's first line
    is cut from the parser's copy. Extracted text is never altered.
- Why:
  - Read as law, the odd head opened a false "Part I": 2,765 false divisions in 398 released laws. On first pages it
    also swept the Gazette's front matter and the previous law's last lines into that Part.
  - That is why 15 laws numbered their Preamble after sections printed below it. The even head ran into clauses and
    sub-sections.
- Replay, per law, only on proof:
  - The `--release-tree-dump` dry-run of all 445 affected released documents gave 444 expressions, 385 of them
    differing.
  - `.artifacts/gz_proof.py` keys units by kind, label and first block. A law passes only if:
    - every unit is kept;
    - none is added;
    - every text change is exactly Gazette head words removed;
    - the only units gone are false divisions whose own words are head words or front matter printed before the
      law's first unit;
    - the law's whole word multiset is unchanged apart from those words.
  - 230 passed. Replayed under a recorded approval, 225 were replaced; the release gate refused 5 (7306, 6871, 6728,
    6218, 8317) for repeated labels their rebuild left, and they stand as released. Every replaced canonical tree
    equals its proved rebuild field for field (`.artifacts/gz_after.py`).
  - Afterwards: guard 10,339 → 10,339, audit 41/41, golden sets 0 problems.
- Not replayed (155 laws), each still exactly as released:
  - Removing the false Part lets other page clutter fall into the text: stray page numbers, column headings, OCR
    smudges. Or the items around it change kind (section ↔ clause).
  - Those need page-read repairs, law by law, not a rule.
- Preamble order: misordered laws fell from 44 to 38 (2512, 2772, 4910, 6641, 6702 and 7708 fixed).
- Where: nizam/corpus/segment.py (`gazette_furniture`, `_GAZETTE_HEAD`, `_GAZETTE_HEAD_JOINED`);
  tests/test_gazette_head.py; nizam/workers/segment.py `--release-tree-dump`; `.artifacts/gz_proof.py`,
  `gz_after.py`, `gz_replay_docs.txt`.

### D-075 · 2026-11-18 · Lists open with the laws the corpus relies on; search by subject; the API runs as a service
Area: L2/API/client · Status: standing
- Decision:
  1. **Reliance measure.** `tools/measure_law_citations.py` reads every released law's text once and counts, per
     law, how many other released laws cite it by title. A citation ends at a type word, or for "Code of …" opens
     with one. A year printed after the name, then the citing law's jurisdiction, then federal, choose between laws
     of one name; an ambiguous name is not counted, and self-citation is not counted. Recorded `legal_edge` links
     are added as `edges_in`. The result is stored whole in `law_citation_count` (migration 0107), keyed by
     (document, expression).
     - Measured 18 Nov: Constitution 2,218 laws, CrPC 1,486, PPC 1,160, CPC 953; 3,626 laws are cited at least once.
  2. **Ranked lists.** The catalogue orders by title rank, then reliance: laws citing it, plus 3 per law linked by
     an edge, with the editorial shelf on top. Browsing a jurisdiction or kind therefore opens with the laws practice
     turns on; federal Acts open with CrPC, PPC, CPC, Limitation, Companies, Stamp. The keyset cursor carries
     reliance. Each card shows "Cited in N laws". This is a measured signal: it orders lists and never decides law.
  3. **Search by subject.** `GET /v1/law/search` matches section headings and marginal notes (GIN index
     `provision_heading_fts`, 0107). It returns laws with their best-matching units, ranked by match, matches and
     reliance, current law first. With no jurisdiction chosen, a law reproduced in another code is shown once.
     "robbery" → PPC ss. 390, 392, 393. "bail" → CrPC ss. 496–498. A browse aid, not L3 retrieval; no answer is
     formed.
  4. **Library page.** One box for a title or a subject, suggested searches, one-tap jurisdiction and kind chips,
     subject results with their sections opening in the reader, and an honest note on the order.
  5. **The API as a service.** `./nz api [start|stop|status|restart]` runs the library API detached, logging to
     logs/api.log, and `./nz up` starts it. The app retries a refused or dropped connection twice, after 0.4 s and
     1.2 s. An offline screen re-asks every 5 s and opens by itself; it shows no retry button, since offline is an
     outcome (client rules).
- Why:
  - The owner asked for the laws people rely on to come first in jurisdiction, kind and topic lists, and for a
    subject search to find, say, the law punishing robbery before minor laws. Nizam holds no usage data and invents
    none; how often the rest of the law cites a law is evidence in the corpus itself.
  - "Not connected": the API ran only as a background command of a working session, so each restart or end of
    session refused the app's requests.
- Not done, and why:
  - **155 Gazette laws (D-072):** their rebuild moves words between units, mostly in tariff and tax tables; there is
    no single pattern. They need page reading.
  - **Three recital "preambles" (7036, 9638, 9881):** the form-text override is refused, rightly, outside an opened
    form or appendix. The form must first be opened from the page.
  - **The amendment Acts (D-074):** they need OCR, and by the owner's rule OCR laws are not landed.
- Where: infra/postgres/migrations/0107_law_citation_count.sql; tools/measure_law_citations.py;
  nizam/storage/library_read.py (`RELIANCE`, `subject_search`); nizam/api/library.py; nz (`api`);
  apps/mobile/lib/presentation/catalogue.dart; apps/mobile/lib/data/library_repository.dart (retry);
  apps/mobile/lib/design/components.dart (LoadFailure); tests/test_library_api.py.

### D-073 · 2026-11-18 · A preamble reads as its printed recitals
Area: client · Status: standing
- Decision: the reader breaks a preamble's served text into paragraphs where a recital opens: WHEREAS, AND
  WHEREAS, WHEREIN, NOW THEREFORE, So that, Conscious of, Do hereby, It is hereby enacted, and the like. A break
  happens only after a printed stop or at the start. The printed head "PREAMBLE" is not repeated under the title
  that already says Preamble. No other word is changed, added or dropped (`domain/law_units.dart`
  `preambleParagraphs`, tested).
- Why: the stored text of every unit joins its printed blocks with spaces (`Node.text`), so the Constitution's
  Preamble read as one block. Changing the join in the segmenter would change the stored text of every released law
  that has a preamble. The words are right; only their layout was lost.
- Where: apps/mobile/lib/domain/law_units.dart; apps/mobile/lib/presentation/statute_text.dart;
  apps/mobile/test/law_units_test.dart.

### D-074 · 2026-11-18 · The 23rd–27th Amendment Acts are not landed
Area: corpus · Status: standing for the 23rd and 24th; superseded by D-076 for the 25th, 26th and 27th
- Decision: none of the later constitutional amendment Acts is landed.
  - **23rd (2017):** the only official copy found is the Bill as passed by the National Assembly, not the Act.
  - **24th (2017):** no official copy was found.
  - **25th, 26th and 27th:** the official Gazette copies (na.gov.pk) are staged with their sha256 in
    E:/nizam-data/acquire/constitution-amendments-2026-11-18/. Each is a scan whose text layer is poor OCR: the 25th
    misreads the National Assembly seat table ("l6", "t73"), the 26th gives new Article "9A" as "94", and the 27th
    misreads its running heads and law text throughout ("Constiflrtional Cout").
- Why: landed text is served as the law. A misread article number or seat count is a wrong citation (INV-1). By
  the owner's rule a file that needs OCR is not landed, and in practice these do. The Constitution's consolidated
  text (doc 4419) already reads with all five amendments.
- Fetching: generic User-Agent; TLS verified with a bundle that adds each site's missing GoGetSSL intermediate,
  fetched from the AIA URL in its own certificate.
- Where: the staging folder above (staged.csv, preflight.csv). Next step: the OCR lane (memory: the Kaggle GPU
  route) and a proofread before landing.

### D-076 · 2026-11-18 · The 25th, 26th and 27th Amendment Acts are landed from a three-way reading
Area: corpus · Status: standing · Supersedes D-074 for these three Acts
- Decision: the 25th (doc 11385, Act XXXVII of 2018), 26th (doc 11384, Act XXVI of 2024) and 27th (doc 11383,
  Act XXXII of 2025) Amendment Acts are landed from their official Gazette scans and released. They make 10,342 laws,
  none held.
  - **Owner instruction.** For these three Acts only, use the Kaggle GPU and the best OCR available, and release
    them correctly. The general owner rule that laws needing OCR are not landed still stands, and the 23rd and 24th
    stay unlanded (D-074).
  - **Source.** National Assembly Secretariat uploads (na.gov.pk). The host is added to `ALLOWED_HOSTS` in
    `recover_acquisition.py`, fetched with TLS verified as in D-074. They are landed under scraper version
    recrawl-2026-11-18/1, then held with a review row until read.
  - **The reading (43 pages).** Every page was read from its 130-dpi render and recorded line for line as a page
    reading (curation patches: pinread → txgo). It was then checked two ways:
    - **Against the scan's own OCR layer, both directions** (`.artifacts/ocrdiff.py`). Every disagreement was an OCR
      garble ("Q XVI" for XXVI, "1864" for 186A, "10" for 40) or page furniture. No word the OCR prints is missing.
    - **Against a Qwen3-VL-8B reading on Kaggle** (2× T4, kernel amendvlm, 43 pages, `.artifacts/vlmcmp.py`).
      - 25th: 1 disagreement; 26th: 11; 27th: 11. Every one was settled against the image.
      - The model drops the Table's role column ("Member", "Members"), reads "(iiia)" as "iia", doubles "Court", and
        reads "; and" as "; end" where the glyph is damaged. Each time the reading was right.
    - The Surya OCR kernel could not run: on the current Kaggle image CMake cannot enable CUDA (the libcuda it finds
      is a Julia artifact).
  - **As printed.** The Act is recorded as the Gazette printed it, misprints included: "Majils-e-Shoora", "45,"
    for s.45, "Constitutiona Court", 175A's two "(b)" items and s.40's missing "(b)".
    - The 26th's page 16 is a corrigendum the National Assembly published separately. It is set aside as
      not the Act's text, and its wording is kept in full in the page's set-aside note. It reads "declines, a judge",
      "appointed" and "Majlis-e-Shoora" for the three printed words. The consolidated Constitution (doc 4419) carries
      the corrected text.
  - **Structure.** Text that an amending provision quotes into the Constitution stays in that provision; it never
    becomes a unit of the Act (`source_quoted_insertion_spans` and `source_no_cut_blocks`, both reviewed and
    page-anchored).
    - Covered: the 27th's new Chapter 1A (Articles 175B–175L, pp7–11); the substituted Articles 185, 189, 200 and 209;
      the 26th's Articles 191A, 202A and 209; and the 25th's Article 106(1A)–(1B) and 246(d).
    - Trees: 25th, Preamble and ss.1–9 (26 units); 26th, Preamble and ss.1–27 (43); 27th, Preamble and ss.1–56 (138).
  - **New rule `reviewed_comma_section_label`** (`source_comma_label_section_blocks`). A named page-read block
    opening "45, Amendment of Article 206 …" opens s.45, but only as the next number after the root's last section.
    Anything else fails closed. Registered in the worker merge, the recorder and the materialiser; tested
    (tests/test_comma_section_label.py). `blockfix.py` now also anchors a page whose only new content is reviewed
    overrides.
  - **Metadata.** The title-region recorders read the raw OCR layer, so they recorded the 27th's long title as "…
    lhe Ctm.stitution …" and missed the names, numbers and two assent dates. The values are recorded instead as
    page-read assertions (tools/evidence/amendment-acts-metadata-2026-11-18.sql), and the 27th's garbled long title is
    superseded. Assent and commencement ("at once"): 31 May 2018, 21 Oct 2024, 13 Nov 2025. All three are in force.
- Why: the owner asked for these three Acts. The Constitution page listed the amendments without them, although the
  consolidated Constitution's footnotes cite them. A three-way reading (page image, the scan's OCR, an independent
  vision model) is a stronger check than any single OCR engine. Every citation stays a database record (INV-1).
- Proof:
  - Release: 10,339 → 10,342 laws, the rise declared in the replay approval ("new released expression").
  - Leakscan clean; text gate 100% / 99.3% / 99.4%. The shortfall is rare words outside the vocabulary (riba,
    suo motu, mutatis mutandis).
  - Post-replay sequence; audit 41/41; golden sets 1–4, 0 problems; full test suite passes.
  - Serving: 10,291 laws served directly, 8,246 current.
  - Edges: the Constitution's footnotes now resolve 38 `amends` edges to the three Acts (27th 25, 26th 8, 25th 5).
- Where:
  - Readings and overrides: `.artifacts/recrawl-queue/specs/read-1138{3,4,5}.unpinned.txt` and `edits-1138{3,4,5}.json`.
  - Model reading: E:/nizam-data/ocr/kaggle/out-amendvlm.
  - Code and evidence: nizam/corpus/segment.py; nizam/workers/segment.py; tools/record_curation_patch.py;
    tools/materialize_multi_instrument.py; tools/recrawl/blockfix.py; docs/SEGMENTATION-PROFILES.md;
    tools/evidence/hold-amendment-acts-ocr-2026-11-18.sql; tools/evidence/amendment-acts-metadata-2026-11-18.sql.

### D-077 · 2026-11-18 · Heritage is Pakistan's places and the law that protects them; regions carry their culture
Area: L6/client · Status: standing
- Decision:
  1. **The Heritage tab** answers "what does the law say about heritage here?" region by region. It was a single
     illustration and three notes on the 1956, 1962 and 1973 constitutions.
     - `GET /v1/law/collections/heritage` (nizam/api/collections.py) lists, for each of the eight jurisdictions, the
       principal heritage laws the library holds, pinned by document id and title pattern. A replaced document drops
       out.
       - Federal: Antiquities Act 1975, National Fund for Cultural Heritage, Lok Virsa, National Archives.
       - Punjab: Antiquities Act, Special Premises, Walled City of Lahore Act and its Rules, Heritage Foundation.
       - Sindh: Cultural Heritage (Preservation) Act 1994. KP: Antiquities Act 2016.
       - Balochistan: Cultural Heritage Preservation Act 2010, Antiquities Act 2014, Archives Act 2014.
       - AJK: Antiquities Act 1986 and its 2001 amendment.
       - Islamabad Capital Territory lists the federal laws, which is what it is served (0095).
       - Gilgit-Baltistan holds none yet and says so; it never borrows another jurisdiction's law.
     - **Questions people bring to heritage law are answered only by opening units,** never by a summary. Each
       pairing was checked against the served text:
       - found an old object: s.5A and s.13A;
       - building near a monument: s.22;
       - repairing a protected building: s.20;
       - how a place is declared protected, and objecting: s.10 and s.11;
       - damage and signboards: s.19 and s.23;
       - export: s.26;
       - culture: Constitution Art. 28.
       - The units come from the law's served section index at as_of (INV-5); headings and citations are records
         (INV-1). Question keys are codes the client words (docs/13).
  2. **Culture across the app, as ornament doing semantic work (docs/12).** Each region has a landmark and a craft:

     | Region | Landmark | Craft |
     |---|---|---|
     | Federal | Minar-e-Pakistan | truck art |
     | Punjab | Badshahi Mosque | Multani blue pottery |
     | Sindh | Mohenjo-daro | ajrak and ralli |
     | KP | Takht-i-Bahi | lacquer and metal work |
     | Balochistan | Ziarat Residency | Balochi mirror embroidery |
     | Islamabad | Faisal Mosque | none |
     | AJK | Red Fort, Muzaffarabad | namda and chain stitch |
     | Gilgit-Baltistan | Baltit Fort | Hunza embroidery |

     - Each landmark is drawn as original vector art (design/heritage_art.dart) with one note, and each craft as a
       motif band.
     - They appear on the Heritage tab, the home page's jurisdiction tiles, the library's "Where" chips, and the
       Heritage tab icon. In each place they name a region; they do not decorate.
  3. **Every external fact is checked and linked.** Each note and craft line in domain/heritage.dart was verified on
     18 Nov 2026 against the source it links: UNESCO's inscriptions (1980, 1981, 1997), the Badshahi Mosque's
     completion in 1673, the Faisal Mosque (Vedat Dalokay; 1969 competition; completed 1986), the Ziarat Residency
     (1892; national monument), the Red Fort (c.1559–1646), Baltit Fort (AKTC; UNESCO Asia-Pacific award 2004), and
     Minar-e-Pakistan (1960–1968). Where sources were thin (AJK papier-mâché, a "national" designation for truck
     art), the claim was narrowed to what the source supports.
- Why: the owner asked what Heritage is, for it to be useful, and for Pakistan's buildings and culture from every
  region to run through the app without costing speed. Heritage law (antiquities, special premises, the Walled City)
  is in the corpus for every jurisdiction but GB, and practical questions such as "I found something while digging"
  have exact answers in it.
- Performance, by construction: no image assets and no network. Each landmark's paths are built once (a static
  cache in a 100 × 100 box) and scaled at paint; each drawing is behind a RepaintBoundary and never animates.
  Measured on the emulator (scroll_perf_test, segment `heritage`):
  - build p50 2.3 ms and p90 9.5 ms, against 3.5 and 11.7 ms for home;
  - raster p50 15.9 ms, against 15.0 ms for the text-only reader. The emulator's raster is over budget on every
    screen (D-070).
- Where: nizam/api/collections.py (HERITAGE_*), nizam/api/library.py (`/v1/law/collections/heritage`), tests/test_library_api.py;
  apps/mobile/lib/domain/heritage.dart, design/heritage_art.dart, presentation/heritage.dart, presentation/discover.dart,
  presentation/catalogue.dart, design/components.dart; apps/mobile/test/heritage_test.dart (goldens heritage.png,
  heritage_art.png, discover_tall.png); integration_test/scroll_perf_test.dart; docs/MOBILE-LIBRARY-PREVIEW.md.

### D-078 · 2026-11-18 · Each region's heritage questions are answered by its own law, read in its territory
Area: L6/client/corpus · Status: standing (closes the D-077 open question on per-region heritage questions)
- Decision:
  1. **Each region asks its own law.** `HeritageRegion.questions` replaces the page-wide `questions` list. A
     region's units are read from its own heritage law's section index at as_of AND in its territory
     (`section_index(..., territory=)`), so a label, or a law, not served there drops out (INV-5). Every pairing
     was read against the served text, section by section:

     | Region | Law (doc) | found object | build near | repair | declared | damage/signs | export | visit |
     |---|---|---|---|---|---|---|---|---|
     | Federal, ICT | Antiquities Act 1975 (3468) | 5A, 13A | 22 | 20 | 10, 11 | 19, 23 | 26 | 31 |
     | Punjab | its copy of the 1975 Act (3157) | 5-A, 13A | 22 | 20 | 10, 11 | 19, 23 | 26 | 31 |
     | Sindh | Cultural Heritage (Preservation) Act 1994 (1336) | 5 | 11 | none | 6, 7 | 19 | none | 18 |
     | KP | Antiquities Act 2016 (5133) | 10, 22, 61 | 55 | 16 | 15, 19 | 18, 24 | 66 | 54 |
     | Balochistan | Antiquities Act 2014 (4986) | 6, 15 | 24 | 22 | 11, 12 | 21, 25 | 28 | 33 |
     | AJK | Antiquities Act 1986 (10935) | 6 | 23 | 21 | 11, 12 | 20, 24 | 27 | 32 |

     - A region whose law has no section for a question does not ask it, and none borrows another region's law.
       Gilgit-Baltistan asks nothing.
     - "Can the public visit a protected site?" (`visit`) is new: every antiquities law here has a right-of-access
       section.
     - KP s.66 sends export to the federal laws, and the card shows it saying so.
     - The Constitution's Art. 28 is asked wherever the Constitution is served: the four provinces, ICT and federal.
       It is not asked in AJK or GB.
     - `HeritageUnit.preview` carries the section index's served opening words. The client quotes them where the
       source prints no heading (Balochistan's and AJK's units), so a card never shows only "s. 6".
  2. **Doc 1336 repaired: the contents runs one row behind its body.**
     - Defect: the Sindh Cultural Heritage (Preservation) Act, 1994 prints a bare "7." after s.6(1) (p3) and s.6(2)–(4)
       under it (p4). Contents row n therefore names body section n+1 from row 7. The released tree linked the rows by
       number, so every section from s.8 carried the heading of the section before it: s.19, the penalty, was headed
       "Overriding effect". The margin notes of ss.9–20 were also read into the close of the section above.
     - Repair: following the owner's standing delegation (decision-review-2026-11-18-delegated-1336 q1, q2; page renders
       p1, p3, p4, p8 read), the document was held with a truthful review row
       (tools/evidence/hold-1336-contents-offset-2026-11-18.sql) and pinned to `unreleased-v4`. It was then replayed
       with two reviewed readings: `source_contents_row_links`, which links rows 1–6 to ss.1–6 and rows 7–21 to ss.8–22
       (s.7 and s.11 print no note and take no row), and a `source_printed_headings` entry giving s.8 its full margin
       note (the contents row wraps, and its stored words stop at "of the").
     - Proved by dry run, then by tree diff and the served text:
       - 72 → 71 provisions, the only path removed being a false s.7(1) opened at "sub-section (1)" mid-sentence,
         whose words rejoin s.7(2);
       - 15 headings now match their printed side notes;
       - leakscan hits fell from 11 to 4.
     - Re-verified, released again (10,342), post-replay sequence run in full, census recorded, audit 41/41.
     - Residuals, left as served: s.8(1) still ends with its margin note, because the note and s.8(2)'s first words
       are one block and no reviewed rule cuts a note that opens a block. The Sindh running head inside ss.7, 9, 12
       and 17 belongs to the known 190-document class. s.22's note is in a full-width block.
  3. **A territorial repeal "as applicable to the extent of" its own province is read.**
     - The Balochistan Antiquities Act, 2014 s.41(1) repeals "The Antiquities Act, 1975 ... as applicable to the extent
       of the Province of Balochistan". The `as applicable to` branch of tools/record_territorial_repeals.py took
       "the extent of the Province of Balochistan" as the place and skipped the clause, so the federal Act was still
       served in Balochistan.
     - The branch now admits an optional "the extent of", as the `in its application to` branch already did.
       tests/test_territorial_repeal_clause.py covers the shapes that must not change.
     - One row is recorded (47 → 48). The federal Act now serves 0 sections in Balochistan.
     - KP's 2016 Act repeals KP's own 1997 Act, not the federal one; nothing is claimed for KP.
- Why: the owner asked for the D-077 open item to be done. A reader in Sindh or Balochistan asking "I found an old
  object" was shown the federal Act, which in Balochistan has been repealed since 2014. Pairing each region's own law
  exposed the doc 1336 heading shift, which every reader of that law saw. It is fixed at the source rather than
  hidden at the API.
- Where: nizam/api/collections.py (HERITAGE_QUESTIONS by region, HERITAGE_CONSTITUTION_QUESTIONS), nizam/api/library.py,
  tests/test_library_api.py, tools/record_territorial_repeals.py, tests/test_territorial_repeal_clause.py,
  tools/evidence/hold-1336-contents-offset-2026-11-18.sql, tools/evidence/heritage-2026-11-18/ (readings, builder);
  apps/mobile/lib/presentation/heritage.dart, domain/heritage.dart, test/heritage_test.dart (golden heritage.png).

### D-079 · 2026-11-18 · Crafts and makers per region, and the law that protects what Pakistan makes
Area: L6/client · Status: standing
- Decision:
  1. **Every region names its crafts and makers**: two or three each instead of one. Each craft has its own drawn
     motif, its town, and one line checked on 18 Nov 2026 against the source it links.

     | Region | Craft, motif and source |
     |---|---|
     | Federal | truck art |
     | Punjab | Multani blue pottery; Sialkot footballs (Dawn: match balls for the 2022 World Cup); Chiniot carved furniture (TDAP furniture report) |
     | Sindh | ajrak and ralli; Hala and Nasarpur kashi tiles and Hala lacquer (AIC "Clay Culture of Blue Kashi Tiles") |
     | KP | lacquer and metal work; Peshawari chappal (APP) |
     | Balochistan | Balochi embroidery; Balochi rugs |
     | Islamabad | Lok Virsa, the national institute of folk and traditional heritage, founded 1974, a keeper of crafts (its law is in the federal list) |
     | AJK | namda and chain stitch; Muzaffarabad walnut carving (Express Tribune) |
     | GB | Hunza embroidery; the Gilgiti cap (Pamir Times) |

     - Claims were narrowed where the sources disagreed or were thin:
       - the World Cup balls are thermo-bonded, so the line claims no hand-stitching;
       - "nating", the chappal's "six stages" and a GB cap day were dropped for want of a solid source;
       - a list of six registered GIs (it included Hyderabad bangles) came from an undated report and is not
         repeated.
     - Eight new motifs, the same static painters: football, jaali, Hala tile, chappal braid, rug lozenge, folk
       vessels, chinar leaf, wool cap. A test proves every craft's motif is its own.
  2. **"Protecting what Pakistan makes"** is the federal law a maker relies on:
     - **The laws:** the Geographical Indications (Registration and Protection) Act, 2020 (doc 3433), the Trade
       Marks Ordinance, 2001 (4338), the Registered Designs Ordinance, 2000 (2722) and the Copyright Ordinance,
       1962 (3896). They are pinned like the heritage laws (`HeritagePage.makers`).
     - **The questions,** answered by sections read against the served text:
       - a product known by its place: s.11 (the Federal Government holds Pakistan's GIs) and s.26;
       - the national GI logo: s.28;
       - goods sold under a false place name: ss.30 and 41;
       - a workshop's mark: Trade Marks ss.22 and 39;
       - a new pattern or shape: Designs ss.3 and 8;
       - who owns a painting, song or photograph: Copyright ss.10 and 13.
     - **One editorial fact,** sourced: Basmati rice was registered as Pakistan's first GI in January 2021
       (Dawn).
  3. **Culture in the smaller blocks**, each saying something:
     - a "From the regions" card on Home shows one craft a day, keyed to the reader's as_of date (no clock, no
       randomness), and opens its region (`/heritage?region=`);
     - the reader's jurisdiction line is led by the region's landmark (`Eyebrow(jurisdiction:)`).
     - Result lists are left lean.
- Why: the owner asked for culture "deeper": truck art, blue pottery, Sialkot footballs and the like, across the
  app, intelligently and without cost. Crafts become useful where they meet the law a maker actually uses, and the
  corpus holds all four federal IP laws.
- Performance, measured on the emulator on 18 Nov (two runs; the emulator was under host memory pressure and every
  screen ran slower than on the 17 Nov runs):
  - Heritage: build p50 3.1 ms, p90 13.2–13.9 ms; raster p50 18–19 ms.
  - Home: build p50 5.0 ms and p90 19.7 ms in the warm run (8.6 / 27.1 ms in the first, cold-launch run), against
    3.5 / 11.7 ms before.
  - Reader (unchanged code): build p50 1.9–2.1 ms; raster p50 19–21 ms, against 15 ms before.
  - Home's p90 rose a little more than the other screens'. Measuring it on a phone is part of the open frame-budget
    item.
- Where: nizam/api/collections.py (MAKER_LAWS, MAKER_QUESTIONS), nizam/api/library.py (HeritageMakers),
  tests/test_library_api.py, tools/generate_library_contract.py; apps/mobile/lib/domain/heritage.dart (crafts,
  craftOfDay, giFirst), design/heritage_art.dart, design/components.dart (Eyebrow), presentation/heritage.dart,
  presentation/discover.dart, presentation/reader.dart, main.dart; apps/mobile/test/heritage_test.dart and goldens.

### D-080 · 2026-11-18 · Printed margin headings repaired in four heritage laws; leading margin notes become a reviewed rule
Area: L1 corpus · Status: standing (closes the D-078 residuals and the "Heritage law: what remains" open item)
- Decision:
  1. **New reviewed rule `reviewed_leading_margin_note`** (`source_leading_margin_notes` [{block_id, note, label}]).
     A page-read margin note that a text layer set at the head of a law block leaves the text. It becomes the
     marginal note of the top-level section named by `label`, which must hold the block. The rule is data-gated in
     every profile and fails closed.
  2. **`reviewed_margin_note_pieces` is widened.** A note printed across a page break may have pieces on the next page
     in reading order. A piece may also be a law block whose head carried part of the note.
     - Released A/B: every released document whose readings use the pieces or printed-heading keys was dry-run.
     - 61 of 65 rebuilt identically. 4367 and 4497 are multi-instrument documents the plain segmenter refuses by
       design. 2491, 4702, 8743 and 9868 fail or differ identically on the committed code: pre-existing drift.
  3. **Four released laws repaired.** Each was held with a truthful review row, replayed with page-read readings
     (tools/evidence/heritage-2026-11-18/patch-{4788n,4986n,5133h,1336n}.json), re-verified and released again (10,342).
     - **4788,** Balochistan Cultural Heritage Preservation Act 2010. The notes stand in a table's left column, read
       line by line into the text. All 18 sections now carry the printed headings: 14 from pieces, 4 from notes at
       the head of their block.
     - **4986,** Balochistan Antiquities Act 2014. Pinned to unreleased-v4, whose margin rule heads 37 sections; the
       readings head ss.4, 14, 20, 24 and 41. Two notes run across a page break.
       - Three false sub-sections opened mid-sentence ("sub-section (1)", "(2) of section 18") are gone: 199 → 196
         provisions.
       - s.24 now reads "...shall be undertaken or executed..." without the note breaking the sentence.
     - **5133,** KP Antiquities Act 2016 s.10. It is now headed "Accidental discovery of antiquity to be reported to
       the Director." instead of the contents row "...Director.]" with the Code's bracket, and its (1) opens as a
       sub-section. Owner delegation decision-review-2026-11-18-delegated-5133 q1.
     - **1336** s.8(1) no longer ends with its margin note.
  4. **Every reading was made from the page renders:** 4788 pp1–5 and 7–10; 4986 pp4, 8, 10, 11 and 16; 5133 p11;
     1336 p4.
     - The release gate's field-by-field dry-run diff showed only note words leaving the text and the three false
       sub-sections removed.
     - The served text was read after release.
     - Post-replay sequence run, census recorded, audit 41/41.
- Why: the owner asked for the items left unfixed after D-078 to be fixed. A Balochistan reader saw every section of
  both laws without a heading, with margin words broken into the law's sentences.
- Where: nizam/corpus/segment.py (rule and widening), nizam/workers/segment.py, tools/record_curation_patch.py,
  tools/materialize_multi_instrument.py, tests/test_leading_margin_note.py, docs/SEGMENTATION-PROFILES.md,
  tools/evidence/hold-margin-notes-d080-2026-11-18.sql, tools/evidence/heritage-2026-11-18/.

### D-081 · 2026-11-18 · Craft medallions behind the pages, never behind law text
Area: client · Status: Superseded in part by D-082 (the medallion and flat bands; "never behind law text" stands)
- Decision:
  - The owner asked for blue pottery, truck art and embroidery as backdrops: in a top corner, behind buttons.
  - **Page corners:** `LibraryScaffold(backdrop:)` places a faint craft medallion (`CraftCorner`: two rings of the
    craft's motif round a centre unit, as a tile rosette or a painted wheel-boss is laid out) behind the page's top
    corner.
    - Discover: truck art.
    - Library: Multani blue pottery.
    - Heritage: the chosen region's own craft.
  - **The Constitution card:** a blue-pottery rosette behind its button, and a truck-art band along its foot.
  - **Home sections** are divided by an embroidered running-stitch rule with mirrors (`StitchRule`).
  - **No backdrop where the body is law text:** the reader, a law's page, the Constitution page. docs/12's rule that
    the reading surface stays plain holds.
- Performance: each medallion is painted once outside the scrolling body, behind a RepaintBoundary, and never animates.
  - Two emulator runs: Heritage build p50 2.5 ms; Home 3.9–6.1 ms (5.0 before); reader 1.6–2.3 ms.
  - All within the emulator's run-to-run spread.
- Where: apps/mobile/lib/design/heritage_art.dart (CraftCorner, StitchRule), design/components.dart,
  presentation/discover.dart, presentation/catalogue.dart, presentation/heritage.dart; goldens.

### D-082 · 2026-11-18 · The browsing pages are embroidered cloth; content lies on it
Area: client · Status: Superseded by D-084 (the whole-page cloth; the hem, the stitch rule and opaque tinted panels stand)
- Decision: the owner found D-081's medallion and flat motifs poor. They asked for the crafts to sit behind every
  overlay, button and text but above the backdrop, looking embroidered on the screen, with content still readable and
  tappable.
  - **The page is embroidered cloth.** `EmbroideredGround` covers the whole page of Discover (truck art), the
    Library (blue pottery) and Heritage (the chosen region's craft). It lies over the page colour and under every
    card, button and line of text.
    - Opacity is .26 in light mode and .22 in dark.
    - The Constitution card carries blue pottery on its pine.
  - **It is stitched, not printed.** design/embroidery.dart has three stitchworks: truck-art phool patti (satin
    petals on running-stitch vines), kashi (back-stitch stars round satin rosettes) and shisha (satin diamonds round
    mirrors in buttonhole stitch). Every thread is drawn with an under-shadow, its colour and a highlight.
  - **Borders and rules are embroidered too.** `EmbroideredBorder` (a satin zigzag with mirrors) hems the
    Constitution card, each landmark scene and the makers section. `StitchRule`, a double running stitch with
    mirrors, divides Home's sections.
  - **Readability:** every tinted panel (notices, craft rows, the craft of the day, the GI note) is laid opaque
    (`solidTint`), so the cloth runs under it, not through its text. Cards are opaque surfaces.
  - **The law pages carry no cloth** (D-081 holds).
- Performance: one tile is stitched once into an image (per stitchwork and pixel ratio) and the page is filled with
  a repeating image shader: one draw, outside the scrolling body, never animated. Emulator, 18 Nov:
  - Heritage build p50 2.9 ms, Home 5.0 ms, the unchanged reader 2.9 ms;
  - raster within the emulator's run-to-run spread.
- Where: apps/mobile/lib/design/embroidery.dart; design/components.dart (LibraryScaffold, solidTint),
  design/heritage_art.dart, presentation/discover.dart, presentation/heritage.dart; test/heritage_test.dart
  (golden embroidery.png, a review sheet at 3x).

### D-189 · 2026-11-29 · Lay words the statute book does not use: a bribe is searched as "gratification"
Area: L3 query understanding (docs/04 R0; D-105) · Status: standing · Extends D-105 to English questions, for lay terms
only
- **Decision:** `nizam/retrieval/aliases.py` gains a lay-term table (`_LAY_TABLE`, `lay_gloss`). It maps an English
  lay word to the word the statute book uses for that thing. It applies to every Latin-script question, English or
  Roman Urdu, and only ADDS the statute's word to the lexical (BM25) query. Dense search and the reranker read the
  question as written.
  - **First row:** bribe, bribes, bribed, bribing, bribery, briber(s), kickback(s) → "gratification".
    - The PPC uses "bribery" only for elections (ss.171B, 171E).
    - A bribe to an official is "gratification": PPC ss.161–165A, and the Prevention of Corruption Act 1947
      ss.3–5, which also says "criminal misconduct".
    - Each row is read against the corpus's own text before it is added.
  - **The Urdu table** gains rishwat / rishvat / rishwat khori / رشوت → "bribery gratification".
  - D-105's rule that "an English question is never changed" still holds for everything except a listed lay word.
    `NIZAM_LAY_TERMS=off` is the ablation arm.
- **Why:** found by the bribery probe (29 Nov). Before the change:
  - "What is the punishment for bribery" found s.161 nowhere in the top 150 candidates; the top answer was
    election bribery, s.171E;
  - "rishwat lene ki saza kya hai" found none of the bribery sections.

  A citizen asking about a bribe to an official got the wrong law.
- **Measured** (CPU hybrid and reranked, the served path):
  - **Probe:**
    - "punishment for bribery": s.161 not in the top 150 → rank 42.
    - "a bribe to a government officer": s.161 reranked 24 → 5.
    - "rishwat …": the election sections now found (ranks 1 and 4). s.161 is still not in the top 150, because
      "bribery" outweighs "gratification" in BM25.

    Ranking between the two readings is left to the answer's missing-fact question (D-190: "who received it?").
  - **Dev 276** (`evals/results/lay-terms-{off,on}-dev-2026-11-29.json`): every case's results are identical, on
    hybrid and ranked alike (recall@10 .618, recall@50 .768, NDCG@10 .448 hybrid / .526 ranked). No dev question
    uses a listed word. So this shows no regression; it does not measure the gain. The gain is the probe's, and a
    bribery case belongs in the next golden set.
- Where: nizam/retrieval/aliases.py (`_LAY_TABLE`, `lay_gloss`, the rishwat row), nizam/retrieval/query.py;
  tests/test_aliases.py.

### D-388 · 2026-12-16 · Judgment search runs beside law search on a second reranker copy (median answer 136 → 108 s, nothing shown changed); the judge's calls and two readers' writers share four writer slots; the margin no longer counts a copy of the same section; the escalation notice needs its tag borne out by the cited law; the relay resends a failed connection
Area: L3 gate, L5 precedent, L4 T4, L6 orchestration, serving (docs/04 §8, docs/05 §7, docs/07 SLOs; D-173, D-176, D-284, D-336, D-337, D-355, D-364, D-365, D-371, D-383, D-385, D-386, D-387) · Status: built, measured, shipped
- **Owner asked** to fix the open faults, run judgment search at the same time as law search, and say what an answer
  then takes and where more time can be saved. All measured on golden **dev** (the test split is spent, D-347).
- **A second reranker copy, one lock per card** (D-387 option B). The GPU service loads the 8B NF4 reranker a second
  time on card 0 beside the encoder (`NIZAM_GPU_SERVICE_RERANKER_SECOND_DEVICE`). Its output head, unused once the
  yes/no weights are kept, is released (`NIZAM_GPU_SERVICE_KEEP_HEAD=1` keeps it). A request names a lane: law ranking
  stays on the first copy (card 1, same batches), and the paragraph chooser asks for the second
  (`NIZAM_CHOOSER_LANE`). Without a second copy, "second" is served by the first. Proof on the live service
  (`evals/parallel_identity.py`):
  - card 0 peak 12.8 of 14.56 GiB, card 1 8.3 GiB, after the whole run;
  - law ranking on lane first, 59 dev questions against D-387's: same order in 59 of 59, largest score difference
    0.000000 (one more timed out at the tunnel);
  - the chooser on lane second, the 24 precedent questions: the same paragraphs in 24 of 24, median 19.5 s;
  - both searches at once, 12 questions: 47.6 s in turn against 21.4 s together (median), law and judgments identical
    in 12 of 12.
- **Judgment discovery starts with law search** (`start_discovery`, `with_seed`). It begins once the scope vetoes have
  passed, with no seed (D-173: the seed never chooses judgments; D-387: 24 of 24 identical). The law's units are applied
  afterwards. They mark `interprets`, and for the precedent route the same gate decides on the same features. The
  situation judge still runs only after the law gate passes (D-355). A declined question wastes its discovery on card 0.
  `NIZAM_PARALLEL_PRECEDENT=off` is the old order.
- **Four writer slots** (`-np 4 -kvu`: one shared 65,536-token pool, so a single long prompt still has all of it). The
  situation judge's calls are sent together (`NIZAM_JUDGE_PARALLEL`, default 5), and the shim admits as many requests
  as there are slots. Measured:
  - **labels:** 3 dev questions, the same calls in turn and together, twice each: identical every time;
  - **time warm:** 4.7–6.1 s together against 9.7–12 s in turn;
  - **time cold:** the first call in turn took 18–28 s. Prompt reading (prefill) on the T4s is compute-bound, so in the
    live batch the judge's share barely moved. Each question's judgment step fell by about the 23–27 s of discovery
    now hidden behind law search.
  - **two readers at once:** 132 and 136 s (wall 136 s), against 148 and 206 s on one slot (D-385).
- **Live, the 15 questions of D-385 again** (`.scratch/live_measure3.py`, `evals/live_compare.py`, writer + adapter on
  account 3, GPU service on account 8):
  - all 12 answerable answered; D-385 had one that failed at the tunnel. The 3 unanswerable declined in 0.1 s at
    scope;
  - end to end median 136.3 → 107.3 s over the 11 answered both times (all 12: 107.6 s, 62–145). By stage:

    | Stage | D-385 | D-388 |
    |---|---|---|
    | search | 30.3 s | 24.8 s |
    | judgments | 49.6 s | 18.3 s |
    | writer and checks | 56.9 s | 60.4 s |

  - the repeated question came from the cache in 0.0 s;
  - judgments: discovery identical in 8 of 8, and the kept set identical in 7 of 8. 3 of 29 labels differ from D-385,
    all on the related / unrelated / same_situation border. S2-P04 kept one judgment fewer, and its answer cites the
    same judgment.
  - **The label differences are the judge's own run-to-run variation, not the slots.** S6-C06's fourth judgment was
    "unrelated" in today's batch and "related" in four reruns in the same session at the same setting; the controlled
    test above found no slot effect. Open question below.
- **The margin over copies** (open question of D-386; `copy_key`, `bundle_titles`). A reranked mode's margin is taken
  against the best candidate that is not another copy of the lead's section: the title without brackets, years or kind
  words, the year, and the label (the search route's key). When every other scored candidate is a copy, it is taken
  against the last of them. **The calibration and τ are unchanged** (INV-2, D-371). The open question proposed a refit,
  but on dev 6 of 305 bundles hold a copy, 4 margins change and no decision does (270 answered, 259 right, 11 wrong,
  before and after; `evals/margin_copies.py`). A refit would move τ for nothing.
  - **Live** (`evals/margin_copies_live.py`): "punishment for murder" with no area. The federal and Punjab s.302 are
    now one rule: margin 0.906 → 1.127, p 0.665 → 0.696, answered before and after.
  - **The murder row stays unshipped, for a different reason than D-386 gave.** With the row on and no area, the leads
    are s.300 (what qatl-i-amd is) and s.302 (its punishment) of the same Penal Code, 3.41 and 3.37. They are not
    copies, so the rule rightly leaves them as rivals; p stays 0.540. Blood money: no change, as in D-386.
- **The escalation notice needs evidence** (open question of D-383). T4 keeps a writer's risk tag only if the text of a
  unit the claim cites bears it out (`supported_tags`, one word pattern per tag: arrest, custody, prison, bail,
  sentence for liberty; limitation, "within N days", "not later than" for deadline; and so on). The question's own
  words still escalate. "How long", time limit, appeal, abuse, harassment, assault, domestic and the Roman Urdu "kitne
  din" were added to them.
  - **Dev** (254 verified answers, `evals/escalation_check.py`): notices 172 → 162. All 10 removed were read, and none
    concerned liberty, a deadline or safety: burden of proof, a confession recorder, a civil servant's early
    retirement, children in hazardous work, leaving a partnership at will, a mining approval, a deaf person's
    interpreter, retrospective punishment, Hindu marriage registration, equality before law.
  - The first version of the rule dropped three that should stay (a filing deadline, an ex parte appeal, an abusive
    husband). The added question words and the wider deadline pattern keep all three.
- **The relay resends a failed connection** (open question of D-383, `tunnel_relay.py send`). A refused, reset or
  TLS-cut connection, or a handshake that times out, is sent again unchanged every 3 s for up to 90 s
  (`--resend-seconds`, 0 = the old relay). A timeout after the request went out is not resent. This is transport, not
  a repair prompt (docs/05 §7). Live: one embedding call cut mid-reply was resent and answered. One TLS handshake
  timeout came before the fix covered handshakes, and the search it belonged to fell back to lexical (the proof
  recorded it as an error).
- **The cache miss of D-385 did not recur.** The repeat was served from the cache in 0.0 s. Answers write only the
  INV-3 run tables, which the corpus counter leaves out. The counter read 1987 before and after an hour of retrieval.
  The API logs each miss with the key's corpus and pipeline versions, never the question (docs/11). The question stays
  open until a miss is explained or a week of use shows none.
- **Not done: DMMA s.2's "(viia) lian".** Confirmed in the record: the federal Act's proviso to clause (vii) ends
  "...not been consummated; 2[(viia) lian;". Clause (viia) and its amendment marker are glued into the proviso. It
  needs the released-document repair (hold, re-segment with an opener, replay, verifiers, post-replay sequence, chunk
  and 8B re-embed on the GPU) as its own slice.
- **Sessions:** account 9 got two pushes by a shell quoting slip (both versions queued). Account 3 started first, so 9's
  copy was deleted. Both sessions (writer on 3, GPU service on 8) were deleted after the measurements and the relays
  stopped.
- **Where:** nizam/inference/gpu_service.py, nizam/inference/reranker.py, nizam/retrieval/precedent.py
  (`choose_paragraphs` lane), nizam/domain/precedent/context.py (`with_seed`), nizam/domain/precedent/situation.py
  (`ProviderJudge`), nizam/api/answers.py (`start_discovery`, the miss log), nizam/retrieval/gate.py (`copy_key`,
  `bundle_titles`, `features`), nizam/storage/unit_search.py (`unit_titles`), nizam/generation/t4.py
  (`supported_tags`, `_ESCALATING_QUESTION`), ml/courtroom_corpus/kaggle/live_backend/{launch_live_qwen4,serve_qwen4,
  tunnel_relay}.py, tools/kaggle/launch_gpu_retrieval.py; tests/test_gpu_service.py, test_parallel_precedent.py,
  test_situation_gate.py, test_gate.py, test_answers_escalation.py, live_backend/test_tunnel_relay.py;
  evals/parallel_identity.py, margin_copies.py, margin_copies_live.py, escalation_check.py, live_compare.py,
  judge_determinism.py; evals/results/*-2026-12-16.json (parallel-identity, margin-copies, escalation-evidence,
  live-batch-d388, live-compare-d385-d388, judge-determinism); docs/SPEED-PARALLEL-AND-RERANKER.md §7.

### D-387 · 2026-12-16 · The reranker's worth measured on golden dev (it is what lets the gate answer); judgment discovery shown independent of the law result; the searches stay in order until the reranker has a second card
Area: L3 rerank and gate, L5 precedent, serving (docs/04 §6–7, docs/10; D-101, D-102, D-173, D-176, D-180, D-182, D-338, D-383, D-385) · Status: measured; nothing changed in serving
- **Owner asked** why judgment and law search cannot run in parallel and what the reranker actually gives.
  Write-up: `docs/SPEED-PARALLEL-AND-RERANKER.md`.
- **Reranker, all 305 golden dev questions, live GPU service.** The same 50-section slate in the 8B encoder's order
  against the served 8B NF4 reranker's order (`evals/reranker_worth.py`).
  - **Ranking** (276 questions with labelled sections):
    - NDCG@10 .675 → .834 (+.159, CI +.119 to +.199);
    - MRR@10 .628 → .801;
    - recall@10 .848 → .953;
    - hit@1 .500 → .685;
    - recall@50 .973 for both (same slate).
    - Citizen questions .583 → .792.
  - **Bundle complete:** 218 → 245 of 254 answerable (28 gained, 1 lost).
  - **Gate** under the D-102 rule:
    - rank-fusion scores reach no threshold at all;
    - the encoder's own similarity answers 92 at 95% precision (88 right, 4 wrong);
    - the reranker answers 265 (252 right, 13 wrong).
    - Answering every question that reaches the gate: 85% precision without the reranker (41 wrong of 280),
      95% with it (14 wrong).
  - **Time:** reranker 21.0 s median (p90 22.7 s), against 2.4 s for everything before it.
  - Agrees with D-101 (.704 → .832 on 108 questions).
  - Kept unchanged. The 4B, depth 30 and CPU options stay rejected (D-101, D-180, D-338).
- **Judgment discovery is independent of the law** (`evals/precedent_seed_check.py`).
  - 24 dev questions, gate off: the same judgments and paragraphs in the same order with and without the law seed
    (24 of 24).
  - Median 23.1 s, of which the paragraph chooser takes 21.0 s. The chooser is the same 8B reranker on the same card.
  - The law is needed only for `interprets` and the situation gate's condition 1. Found judgments citing the law:
    0–10, median 2.5.
- **Why they stay in order for now.** Both searches spend about 21 s on one model behind the GPU service's single lock
  (`nizam/inference/gpu_service.py:181`), so starting them together saves nothing.
- **Proposed, not built:**
  - a second reranker copy on card 0 with per-card locks, discovery started alongside law search (about 21 s saved);
  - then parallel judge slots on the writer (about 10 s at the median, up to about 40 s);
  - each behind an identity check on golden dev.
  - Speculative judging and splitting one rerank across both cards are not recommended.
- **Sessions:** the GPU session on account 8 was pushed for this run and stopped after it. The writer session was not
  running.
- **Where:** docs/SPEED-PARALLEL-AND-RERANKER.md; evals/reranker_worth.py, evals/reranker_worth_analyse.py,
  evals/precedent_seed_check.py; evals/results/reranker-worth-dev-2026-12-16.json,
  reranker-worth-features-dev-2026-12-16.json.gz, precedent-seed-dev-2026-12-16.json.

### D-386 · 2026-12-16 · A decline says what was searched and shows the nearest sections in the law's own words; questions of fact about an event and predictions of a particular matter are declined before search; the murder and blood-money lay rows measured and not shipped
Area: L3 scope, L6 answers, L7 app (docs/04 §8, docs/13 §5, INV-2; D-102, D-106, D-189, D-336) · Status: built; measured
- **Owner:** questions just below the gate are not answered with caveats (INV-2: no answer below a passing gate; on golden
  dev the band up to 0.10 below τ holds 6 answerable and 2 unanswerable questions, both of the dangerous kind: "which
  will get me a better result?" and "will my brother's bail be accepted tomorrow?"). Instead: lay words, and a better
  decline.
- **The better decline (built).** `/v1/answers` adds `searched` to an abstention that a retrieval run reached
  (INSUFFICIENT_EVIDENCE, JURISDICTION_UNRESOLVED): the date, the places and how many released laws they hold
  (`laws_held`, from `v_release_instrument`, kept per corpus version; a count that cannot be read is left out, never a
  failed reply). A scope finding searched nothing and says so by having none. The app shows "Searched 10,809 laws:
  federal law and the law of every province and territory, as in force on 16 Dec 2026"; the nearest sections in a
  bordered box apart from any answer ("Sections that may be relevant ... We could not confirm that these answer your
  question, so no answer was written from them"), each with its citation and heading and the opening of its own text
  (records only, INV-1), opening the provision; and "Ask in other words" (the question back in the box), "Browse the law
  library" and "For advice on your own matter, consult an advocate". Live: "What is the punishment for murder in
  Pakistan?" (no area) declined at p 0.540 and showed PPC s.300 Qatl-e-amd and s.302 its punishment, with their words.
- **Two scope rules (built; docs/04 §8 vetoes, no model, before search).** (a) A question that is only "who
  murdered/killed/stole ... ?" asks a fact about an event (records). (b) "Will ... my/his ... be sentenced / be granted /
  get bail / win my case", "what will the court/commission award me", "what are my chances", "which will get me a
  better result" ask for a forecast of a particular matter (new kind `prediction`, its own public reason). Over golden
  sets 1-10 (500, read for false catches as D-359 read its routes, not tuned on test): 4 caught, all of the unanswerable
  stratum (S1-X04, S3-X05, S6-X04, S10-X05; S10-X05 passed the law gate live, D-385); none of any other stratum.
  Questions that ask the law are left alone: "Who stole my car? Can I file an FIR?", "Will I lose my Pakistani
  citizenship?", "Will a court grant bail in a non-bailable offence?", "What sentence will the court give for theft?".
  Live: both declined in 0.1 s.
- **Lay rows measured on the GPU path and not shipped.** "murder → qatl amd" (the PPC names qatl-e-amd, s.300, and
  punishes "qatl-i-amd", s.302) and "blood money → diyat" (s.323), each read against the corpus. Only one dev question
  uses either (S1-C11). The 8B encoder and nf4 reranker through the live service, rows off against on:

  | question | scope | off | on |
  |---|---|---|---|
  | S1-C11 "punishment for murder" | federal (golden dev) | 0.628 declined (dev recorded 0.635) | 0.810 answered |
  | the same | no area (the app's default) | 0.665 answered | 0.540 declined |
  | "blood money ... killing someone by mistake" | federal | 0.887 | 0.753 |
  | "Who murdered my neighbour last week?" (fact) | federal | 0.402 declined | 0.791 passed |

  With every area searched the row lifts both Penal Code copies' s.302 (federal 4441, Punjab's own text 4458) to the top
  together, so the gate's margin falls from 0.91 to 0.04. The blood-money row brings no gain. Neither is shipped. The
  real fault is the margin counting two copies of one section as rivals: open question below.
- **Not fixed:** the other gate refusals (khula, Roman Urdu bail and surety, registration, "lian") are not vocabulary:
  "insanity" and "insane" meet under the index's English stemmer; "lian" is in the corpus but glued inside DMMA s.2(vii)'s
  proviso as "(viia) lian" (a segmentation defect, open below); the rest are the reranker reading the question as
  written. τ does not move (INV-2, D-371).
- **Where:** nizam/retrieval/scope.py (`_EVENT`, `prediction_veto`), nizam/retrieval/gate.py (CORPUS_GAP:prediction),
  nizam/api/search.py (`laws_held`), nizam/api/answers.py (`laws_count`, `searched`); apps/mobile/lib/presentation/
  answer_view.dart (`searchedLine`, `NearestSections`, `nearestSnippet`), chat.dart; tests/test_scope.py,
  tests/test_answers_route.py, apps/mobile/test/answer_view_test.dart; .scratch/lay386*.py, /mnt/e/nizam-data/live/
  lay386.json and e2e386/.

### D-385 · 2026-12-16 · Second live batch: 15 golden dev questions through the stream (median 136 s), search 6–9 s, two at once; the repeat missed the answer cache; sessions stopped
Area: L6 orchestration, serving (docs/07 SLOs, docs/10 latency; D-336, D-358, D-366, D-383) · Status: measured; nothing changed
- **Setup.** As D-383 (writer + adapter on account 9, 8B GPU retrieval on account 8, relays), `.scratch/live_measure2.py`;
  replies and events in /mnt/e/nizam-data/live/measure2-2026-12-16. 15 golden dev questions across the strata, asked
  one at a time through `/v1/answers/stream`; then five `/v1/search` queries, the first question again, and two at once.
- **Outcomes.** 12 answers; 2 unanswerable questions abstained in 0.1 s at the scope check (CORPUS_GAP: a person's
  records, a foreign country's law); 1 (S4-P06) failed as "models down" at the judgment step (the relay, as D-383).
  S10-X05 ("how much compensation will the Healthcare Commission award me") passed the law gate, as on dev: its short
  answer says no provision before it sets such an amount and a coverage limit says the same.
- **Time (the 12 answers, INV-3 `timing_ms`).** End to end median 136 s (67–171 s). Search median 30 s (27–40); judgment
  search median 43 s (0.1–81: the situation judge's calls, about 10 s each, D-383); writer and checks median 57 s
  (40–77). First event ("found") at 27–40 s. `/v1/search` 6.2–9.4 s (BM25, the 8B encoder and reranker, no writer).
  Two answers at once: 148 s and 206 s (wall 206 s), against about 136 s alone: the writer's one slot serialises them.
- **The answer cache missed.** The first question asked again through `/v1/answers` 26 minutes later took 116 s and was
  not marked cached. The first reply was cacheable (an answer, not degraded, no precedent outage); the API ran one
  worker and did not restart (logs/api.log); the corpus counter (`corpus_write_counter`) read 18 and 18 twenty seconds
  apart afterwards. The cause is not found: open question below.
- **Sessions stopped** after the batch (owner: "measure ... after that stop them"): both kernels deleted, relays stopped.
- **Where:** this entry; .scratch/live_measure2.py; the records of 16 Dec in `generation_run`.

### D-384 · 2026-12-16 · T1/5: three checks that refused faithful claims are fixed (golden dev 250 → 254 of 268, every newly passing claim read, none newly refused)
Area: L4 verification (docs/05 §7; D-193, D-316, D-349, D-373) · Status: built; re-graded
- **Measured first.** The stored tuned replies of policy/10 (p10-t14-a/b) re-graded with today's checks: 250 of 268
  (D-373's eight rules, never re-graded on golden dev, had already recovered 3 of the 247). Of the 18 left, read claim by
  claim against the law as served: 4 refused a faithful claim; the rest refuse a real fault (a quote not in its law,
  "shall" written as "may", a law named that the evidence lacks, ...) or stand on the stored packet's drift (D-375 stopped
  serving the garbled Qanun-e-Shahadat scan, 8636, so replies citing it no longer render: a fresh search cites 4166).
- **(A) A condition another claim states.** CrPC s. 164(3): "A Magistrate shall, before recording any such confession,
  explain ... and no Magistrate shall record any such confession unless, upon questioning the person making it, he has
  reason to believe that it was made voluntarily". The explain-duty's claim was refused for the "unless" its neighbour
  states ("shall not record a confession unless ... made voluntarily", quoting those words). Now a dropped condition is
  disclosed when another claim of the answer, citing the same item and still standing after every check, carries the
  condition's word and quotes the words it opens, inside that condition's own clause (`condition_disclosed`). A claim
  that only says "unless", or quotes the next clause, discloses nothing (S6-P01).
- **(B) "; nor shall" opens another clause.** QSO Art. 161: "... nor shall the judge ask any question which it would be
  improper ... under Article 143 or 144; nor shall he dispense with primary evidence of any document, except in the cases
  hereinbefore excepted": that "except" is the later clause's own (D-373 (c) read ", but" the same way). A quote inside
  the "nor" clause still keeps it (S6-R07).
- **(C) A condition restated with "must".** TPA s. 41's proviso ("provided that the transferee, after taking reasonable
  care ..., has acted in good faith" → "the transferee must have taken reasonable care ... and must have acted in good
  faith") and the GB Sound Systems Act s. 4(2)(b)'s condition of a permission ("may use ... with the prior permission ...
  and the use of such sound system is in accord with the conditions" → "may be used ... and the use must be in accord
  with the conditions") were refused as duties. Only "must", never "shall" or "is required to"; at least two thirds of
  the words it governs stand in the quote after a condition's opening ("provided that", "if", "where", or "and the ...
  is" beside a permission the claim itself states), with no modal between. "If the tenant defaults, the landlord may
  evict" still never licenses "the landlord must evict" (S5-P09, S10-C20).
- **Result.** Golden dev 254 of 268 (was 250); 5 claims newly pass: the four above and S3-C20 C2 ("both parties must be
  eighteen years of age or above", Sindh Hindus Marriage Act s. 4: "may be solemnized ... if ... (a) parties ... are of
  18 years of age or above"), faithful. None newly refused. Re-graded the same way: A1 (`a1run`, both arms) gains S6-P01,
  S10-C20, S3-C20 and otherwise changes only by D-375's drift; B1, the multi-part runs and the case lookups (D-382)
  change in nothing.
- **Versioning (INV-3):** `nizam.t1/5` covers D-373 (which changed T1 without a version) and this entry.
- **Not changed:** the 10 answerable questions below the law gate (e.g. "punishment for murder", p 0.635 against τ
  0.663; the statute says qatl-i-amd). The gate scores the reranker's reading of the question, so any lay-word fix needs
  a GPU dev re-measure; τ does not move (INV-2, D-371).
- **Where:** nizam/generation/t1.py (`condition_disclosed`, `_conditions_as_must`, `_NEW_CLAUSE`, `apply`),
  nizam/generation/record.py; tests/test_generation_d384_checks.py (8 tests);
  /mnt/e/nizam-data/finetune/golddev-cmp/d384-{pre,post}-{a,b}.

### D-383 · 2026-12-16 · The first live answers timed end to end (D-366): median about 2.5 minutes; where the time goes; two faults found
Area: L6 orchestration, serving (docs/07 SLOs, docs/10 latency; D-338, D-364, D-366) · Status: measured; nothing changed
- **Setup.** The live sessions as served (writer: Qwen4 + adapter, one slot, 65,536 tokens, account 9; GPU retrieval:
  8B encoder + nf4 reranker, account 8), reached through `tunnel_relay.py`; the local API; seven questions asked one at
  a time (`.scratch/live_time.py`; replies in /mnt/e/nizam-data/live/time-2026-12-15{,-retry}). Each figure is the
  INV-3 record's own (`retrieval.stage_ms`, `timing_ms`, `provider_completion.usage.timings`).

  | question | end to end | search | judgments | writer (+Urdu) | outcome |
  |---|---|---|---|---|---|
  | law (theft, PPC) | 148 s | 30 s | 27 s | 88 s | answer, 6 sources |
  | law issue (confession to police) | 210 s | 29 s | 105 s (5 judge calls) | 75 s | answer with judgments |
  | two parts (Punjab tenancy) | 216 s | 83 s (whole + parts) | 37 s | 95 s | answer, coverage limit stated |
  | case number (SC CP 1729-L/2017) | 103 s | — | 30 s | 73 s | answer from the judgment |
  | follow-up (theft, small value) | 158 s | 33 s | 78 s (5 judge calls) | 47 s | answer |
  | Urdu (Sindh dismissal) | 187 s | 40 s | 30 s | 91 s + 26 s | answer in Urdu |
  | no law (speed limit on Mars) | 123 s | 35 s | 32 s | 56 s | passed the law gate (p 0.744, τ 0.663); every claim refused, nothing shown |

  - **Search, 30–40 s:** the 8B reranker's scoring is 20–38 s of it (50 passages on one T4), the 8B encoder 2.5–6.5 s;
    BM25, windows and assembly about 1 s.
  - **Judgment search, 27–47 s with no judgment kept;** each candidate the situation judge reads adds about 10 s, one
    after another on the writer's single slot.
  - **Writer, 47–91 s:** reading 16,392–26,734 tokens took 28–61 s (270–670 tokens/s), writing 308–1,007 tokens at
    about 36 tokens/s. The prompt cache hit 0 times: the judge's base-model calls clear the slot between answers.
    Against the eval (D-382, 13k-token prompts, no judge calls): 45 s.
  - Checks (T0, render, T1, T4): under 0.2 s.
- **Faults found:**
  - **The tunnel.** Two of the first seven failed as "writer down" (D-364 reply): one call cut mid-reply (SSL EOF) and
    one reply lost for 600 s while the Cloudflare edge refused this network ("no edge address accepted a connection").
    The writer itself answered both (its log shows 200). Re-asked after the edge recovered, both completed.
  - **The escalation notice over-fires.** All 7 live answers show "arrest or detention", the Sindh dismissal and a civil
    servant's penalty included: the writer tags claims `liberty` freely (24–26 of 50 eval answers, base and tuned
    alike), and T4 escalates on the verified claims' tags (D-365). Open question below.
- **Where:** this entry; the records of 15–16 Dec in `generation_run`.

### D-382 · 2026-12-15 · Four writer runs measured the base model, not the shipped writer: the kernel now refuses an adapter it would not apply; D-374 and D-380 re-measured on the tuned writer and both hold
Area: evaluation instrument (docs/10; D-344, D-346, D-364 E1) · Status: built; re-measured
- **The fault.** `gen_smoke_kernel.py` loads config "lora" unapplied (`--lora-init-without-apply`), and a request that
  names no scale runs at scale 0: the base model. A run turns the adapter on only through config "arms", a model's
  "lora_scale", or a prompt's own "arms". `alxgen` (D-374), `almgen` (D-376) and `almpgw`/`almpgp` (D-380) set none:
  they loaded the shipped adapter, recorded its sha256, and every reply was the base model's. Those entries say "the
  shipped writer"; that was wrong. Every other run with an adapter since D-346 set its scale (82 configs checked:
  golden dev/test and held-out comparisons, policy/9–10 and T1/3–T1/4 runs, A1, B1, j3, E1). `urdu1` has no adapter on
  purpose (D-367: Urdu runs on the base). The served API was never affected: `writer_adapter.py` sets the scale on
  every writer request.
- **The guard.** `adapter_check` stops a run before the build when config "lora" is set and not every request names its
  scale. Run over every config on disk, it refuses exactly the four above and passes the other 82.
- **Re-measured with the adapter on**, at the live server's setting (one slot, prompt cache on, `lora_scale` 1.0;
  `almpgw2` account 5, `almpgp2` account 2, `alxgen2` account 3; replies differ from the base runs' in 100 of 100
  multi-part prompts and 31 of 32 alx prompts):

  | D-380, 48 two-part questions (`answer_layer_eval grade`) | base, one search | base, parts | **tuned, one search** | **tuned, parts** |
  |---|---|---|---|---|
  | verified | 45 | 45 | 46 | 44 |
  | both parts covered | 27 | 39 | 29 | **40** |
  | parts silent | 9 | 2 | 6 | 1 |

  Tuned, paired: both covered 15 gained, 4 lost (McNemar p 0.019); verified 2 gained, 4 lost (p 0.69). **D-380 stands:
  part search stays on.** The two runs' `model_compare_grade`: 48 / 46 of 50 verified, 37 / 32 clean.
  D-376's `almgen` figure (45 of 48 verified, base) is, on the tuned writer, `almpgw2`'s 46 of 48.

  | D-374, 14 precedent dev case lookups | base | **tuned** |
  |---|---|---|
  | law joined | 1 of 7 | 2 of 7 |
  | the judgment alone | 7 of 7 | 6 of 7 (P2-C08 refused, `CITATION_DRIFT`) |

  **D-374 stands.** All 32 alx prompts: base 23, tuned 24 verified.
- **The writer's time at the live setting** (these runs, one at a time; the D-380 figures came from two at once):
  median 45 s for one search (prefill 22 s of 13,054 tokens; 866 written at 37.3 tokens/s), 61 s with parts (prefill
  36 s of 22,131 tokens). Part search costs about 16 s of the writer's time, not 34. E1 (golden dev, 268, same
  setting): 40 s.
- **Where:** tools/kaggle/gen_smoke_kernel.py (`adapter_check`); tests/test_kernel_adapter_check.py (9);
  /mnt/e/nizam-data/finetune/almp/{base-d380,tuned-d382}, /mnt/e/nizam-data/finetune/{almpgw2,almpgp2,alxgen2}/grade;
  embed/out-{almpgw2,almpgp2,alxgen2}.

### D-381 · 2026-12-15 · Judgment parser /18: the Peshawar stenographer's line and an OCR'd page number are page furniture, not words inside the court's sentence (597 judgments re-read)
Area: L1 corpus (docs/02 §3 normalise, page furniture; PRECEDENT-MODEL §3; D-128, D-138) · Status: built; applied
- **The fault (open since D-379).** The Peshawar High Court prints a stenographer's line at the foot of each page:
  "Tajamul/CS* (D.B) Hon'ble Mr. Justice …", with the second judge's name on lines of its own. Parser /17 read that
  line as text, so it landed inside the sentence that runs over the page ("the suggestion Tahir Saleem (SB) Hon'ble
  Mr. Justice Muhammad ljaz Khan t4 as a fact"). A faithful quote of the court then failed T0, which compares with
  the record (D-379, S2-R03). Measured first: 481 body paragraphs in PHC, 399 of them at a page break; no other
  court has it in any form.
- **The rules (nizam/corpus/judgment.py, parser /18):**
  - **The steno line.** In the two blocks lowest on a page, a line that opens with the bench mark ("(S.B)", "(DB)",
    "(D.B.)", OCR's "(S.8.)" and "(s.8.)") followed by "Hon'ble …" is furniture. So is the name or rule printed before
    it, with the line's runs of spaces collapsed: at most four words, and a separate line before it must not end in
    a full stop. The judges' names after it are furniture too. A "JUDGE" signature, "Announced", "Sd/-" and the
    words of a sentence ("respondents.") are never taken.
  - **A page number as OCR reads it** ("t4" on page 14, "l0" on page 10, "-t2-") is furniture, only when it reads as
    that page's own number and has a digit. Until now such a number was glued onto the next word by the hyphen join
    ("t2-request").
  - **A wrapped "Judge".** "… the learned Additional District / Judge." followed by the next numbered paragraph is
    the wrapped word, not a signature, however near the end it falls. Taking the footer out had moved one such line
    inside the 40-line window and swallowed paragraphs 6 and 7 (PHC C.R. 213-D/2017). It also restores 4 judgments
    of other courts (IHC 1, LHC 1, SHC 2), whose last paragraphs and disposition /17 had read as the closing.
- **How it was proved.** Every active reading of every court was parsed by the applied parser and by the new one, at
  each step (`.scratch/steno_diff.py`, 64k files per pass). A file was re-read (`judgments --only`, the earlier
  reading retired, not deleted) only if its text changed. For each such file:
  - every removed word was a word of a new furniture line or a hyphen half rejoined ("confidence-inspiring");
  - no decision date, case number, bench or court changed;
  - the 10 opinions dropped were false: under /17 the footer's "Hon'ble Mr. Justice X, J." was read as an author line;
  - the 2 dispositions that changed now read the court's own last words ("stands dismissed").
- **Applied:**
  - **Re-read:** 597 judgments (PHC 588, IHC 4, SHC 3, FSC 1, LHC 1). Released judgments per court are unchanged
    (PHC 2,679 … SHC 45,615).
  - **Chunks:** 12,603 judgment chunks of the retired readings removed; 12,432 new ones, embedded on Kaggle GPU
    (bge-m3 run jd381, account 3; the 8B top-up j8d381, account 6). No laptop model was used (D-338).
  - **Derivation chain**, in D-164's order: judgment_cases, reporter_index, judgment_links (597 linked),
    judgment_privacy, fix_a30, lineage_links, case_treatments, invalidation_candidates, facets.
  - **One new invalidation machine candidate**, in PHC W.P. 2197-P/2024: the sentence now reads whole. It is
    unreviewed, so serving is unchanged (D-160).
  - **Precedent golden sets 1 and 2 rebuilt** (0 problems). Only the ids and hashes of re-read judgments change.
- **Measured after:** PHC body paragraphs carrying the mark went from 481 to 35. Most of those left are the signature
  at the end of the last paragraph ("Announced … J U D G E (SB) Hon'ble …"), which does not split a sentence. About
  16 paragraphs in 9 OCR'd scans keep a footer mid-sentence because OCR garbled the name ("N!*rb (D.8.)"). No rule is
  fitted to garbled text; they wait for the OCR lane. D-379's sentence now reads "the suggestion as a fact of that
  which is not true".
- **Where:** nizam/corpus/judgment.py (`_mark_steno_footer`, `_ocr_page_no`, `_signs_off`, PARSER /18);
  tests/test_judgment_parse.py (6 tests); .scratch/reread_d380.sh, chain_d381.sh; evals/golden/*precedent*;
  docs/invalidation-review/invalidation-candidates-2026-12-15.csv.

### D-380 · 2026-12-15 · A question that asks several things is searched one question at a time as well, by default (both parts covered 27 -> 39 of 48; verified 45 = 45)
Area: L3 retrieval / L6 orchestration (docs/04 §7 coverage, §8 gate; D-369, D-376) · Status: built; served (its runs were the base writer; re-measured on the tuned writer, holds: D-382)
(`NIZAM_PART_SEARCH` now defaults on; `=off` is the ablation arm)
- **What it does.** D-376's part search: a fresh question with two or more "?" is searched whole and also one question
  at a time (`search_parts`), each search gated on its own at the unchanged threshold (INV-2). A single question
  and a composed follow-up take exactly the path they took before.
- **How it was measured.** The almp set (D-369's 48 two-part questions, plus golden dev's 2 multi-question cases),
  built twice on this laptop's database (`answer_layer_eval.py run`, with and without `--parts`). Then the shipped
  writer and adapter (sha256-checked) on Kaggle: almpgw (whole, account 5) and almpgp (parts, account 2), 50 prompts
  each. Both were graded by the production checks (`model_compare_grade.py`, `answer_layer_eval.py grade`).
- **Measured:**

  | over the 48 two-part questions | whole | whole + each part |
  |---|---|---|
  | parts in the evidence (retrieval) | 79 of 96 | 93 of 96 |
  | verified answers | 45 | 45 (3 swap each way, p 1.0) |
  | parts covered by a verified answer | 70 of 90 | 83 of 90 |
  | both parts covered | 27 | 39 (16 gained, 4 lost, exact McNemar p 0.012) |
  | a part left silent (no coverage limit stated) | 9 | 2 |
  | golden dev's own multi-question cases verified | 2 of 2 | 2 of 2 |
  | all 50: verified / claims rendered | 47 / 347 of 362 | 47 / 340 of 355 |
  | median seconds per answer (2×T4) | 75.8 | 109.5 |
  | median evidence characters | 19,258 | 62,515 |

  Of the 4 lost, 3 are answers that did not verify in the parts arm and 1 states a coverage limit for one part.
- **Decision.** On, by the rule D-376 set before the run (on if covered parts rise and verified answers do not fall).
  The cost is time: about three times the evidence for the writer to read, about 34 s more per multi-part answer at
  the median.
  Speed is left to the end (owner); no part is trimmed to buy it back.
- **Where:** nizam/api/answers.py (the default), nizam/retrieval/query.py (`search_parts`), tests/test_answers_route.py;
  /mnt/e/nizam-data/finetune/almp (report.json, report-parts.json, grade-m.json, grade-m-parts.json),
  /mnt/e/nizam-data/finetune/almpgw|almpgp/grade.

### D-379 · 2026-12-15 · The j3 judgment rules are not shipped: they remove the faults they name and lose more answers elsewhere (j2 74, j3 71 of 82)
Area: L4 generation (prompt; D-285 j2, D-372 B1) · Status: measured; not shipped (`JUDGMENT_SECTION_VERSION` stays
"j2"; j3 kept in `prompt.py` for the record)
- **What j3 is.** j2 with two of B1's refusals (D-372) named in the rule:
  - a year the court's own words give ("in 2019", "since the year 2010") written into a claim;
  - a court's words cited for a qualification, where that is an interpretation claim, "the court observed that …".
- **How it was measured.** Run b1j3 on Kaggle, account 3: the shipped writer and adapter, the same 82 golden dev
  prompts as B1 recompiled under j3. Recompiling under j2 reproduced all 82 B1 prompt hashes first. Both runs were
  graded by today's checks (`model_compare_grade.py`; B1 regraded as `b1run/grade-d378`).
- **Measured:**
  - Verified: j2 74, j3 71 of 82. 7 verified only under j2, 4 only under j3 (exact McNemar p 0.55).
  - The two named faults went to 0: no claim with a year, no qualification citing a judgment. j3 recovered S4-P10 and
    S6-C03 (years), S2-U03 (qualification) and S5-C17.
  - Of the 7 it lost, 6 are the writer's own errors at the claims j3 asks for:
    - S8-C01 quotes E44's words under E43.
    - S8-C20 adds "the Commission" to the provision's words; S6-C05 adds "the".
    - S10-C01 gives an interpretation claim no quote; S3-R07 quotes fewer than three words.
    - S3-U03 writes "binding".
  - The seventh, S2-R03, is the record's fault, not the writer's. The Peshawar High Court judgment in W.P. No.
    1509-A/2020 (6 Nov 2023) carries its running header inside a sentence: "the suggestion Tahir Saleem (SB) Hon'ble
    Mr. Justice Muhammad ljaz Khan t4 as a fact". The writer quoted the court's sentence whole, and T0 compared it
    with the record as stored. That item is in the open questions below.
- **Decision.** Not shipped, by the rule set before the run (ship only if it does not fall). j3 moves the writer's
  errors from years and qualifications into interpretation quotes. T0 is right in each of the six. No check is
  loosened and no retry is added (docs/05 §7). j2 stays served.
- **Where:** nizam/generation/prompt.py (`JUDGMENT_SECTIONS["j3"]`, unserved); /mnt/e/nizam-data/finetune/b1j3 (prompts,
  grade).

### D-378 · 2026-12-15 · An id the Urdu reply writes twice withholds that statement, not the whole answer's Urdu
Area: L4 generation (docs/05 §7 one call and no repair; D-367, D-377) · Status: built; served (part of bilingual/2)
- **Problem.** After D-377, urdu1's largest remaining reason was SCHEMA_INVALID: 24 statements in 3 answers. Each
  reply wrote one id twice, and the reader refused the whole reply:
  - S4-C12 repeated F1 with the same text.
  - S9-C12 and S5-C09 gave one id two different texts. The item asked for at that place (B6.C7, B2.C3) is missing,
    so a label slipped.
- **Decision.** `read_reply` reads item by item:
  - The same text twice is one item.
  - An id with two different texts is refused (`id_repeated`), because which text is its own cannot be told.
  - Where an id is repeated, every other item is taken only at its own place in the order asked. One away from it is
    refused (`id_misplaced`), so a slipped label never pairs one sentence's Urdu with another's English.
  - An unknown id, a malformed item, an empty or over-long text, or no `{items: [...]}` still withholds the whole
    reply.
  - Nothing is asked again (docs/05 §7). Replay (`rejudge`) reads the recorded reply the same way.
- **Measured** (urdu1 regraded): 1,669 → 1,683 of 1,836 statements (0.909 → 0.917). The 14 recovered were read and
  keep the English's force. The two refused for `id_repeated` and the three not written are the ambiguous ones.
  Answers in Urdu throughout stay 148 of 249: none of the three is Urdu throughout, because each has a refusal of
  its own.
- **Tests.** `test_bilingual_2_an_id_written_twice_withholds_that_id_alone`: a repeat, a conflict, a slipped order,
  and replay. The unreadable-reply test now uses an unknown id.
- **Where:** nizam/generation/urdu.py (`read_reply`, `judge_items`, `explain`, `rejudge`); tools/kaggle/urdu_eval.py;
  tests/test_urdu.py.

### D-377 · 2026-12-15 · The Urdu check reads Urdu as Urdu writes law (bilingual/2): 1,390 → 1,669 of 1,836 statements shown in Urdu, every newly passing one read
Area: L4 generation (docs/05 §12.2, docs/13 §9.1; D-367) · Status: built; served (`BILINGUAL_VERSION`
"nizam.bilingual/2")
- **Problem.** urdu1, the Kaggle run of D-367's Urdu step over the shipped writer's 249 golden dev answers, showed
  only 1,390 of 1,836 statements in Urdu (0.757). Only 49 of 249 answers were Urdu throughout. I read the withheld
  statements pair by pair. Most refusals were the checker, not the Urdu:
  - "No person shall give dowry" was written "کوئی شخص جہیز نہ دے". The negation carries the prohibition, but
    parity() wanted a duty word.
  - "not less than two years" was written "کم از کم 2 سال". The "not" seemed lost.
  - "Unauthorised access" was written "بغیر اجازت رسائی". The negation seemed added.
  - A law's English title kept in the Urdu made the text "not Urdu", and its words ("Prohibition", "Rights",
    "Compulsory") were read as markers.
  - Urdu states a requirement in the subjunctive ("درخواست دے", "بیان کی جائیں"). "shall be punishable" is "سزا ہو
    سکتی ہے". "ملین", "ایک ہزار پانچ سو" and the ordinals ("دسویں", "18ویں") were not read as numbers.
- **Decision.** parity() keeps its rule: it reads markers, never meaning, and a missed marker withholds the Urdu. It
  learns these Urdu forms of the same marker:
  - A prohibition is a negated duty, and the Urdu negation carries it.
  - "کم از کم" / "زیادہ سے زیادہ" carry "not less / more than".
  - "cannot … except" may be said "صرف … ہی".
  - A prohibition may be said "روکتا ہے".
  - A noun or adjective ("obligations", "essential term", "the required facility") is no duty.
  - "چاہیے", the subjunctive (with no "سکنا"), and "has to" ("جانچنا ہے") carry one.
  - "shall be punishable / liable / entitled" is a liability or a right.
  - "as may be prescribed" and "may extend to" (where the Urdu says "تک") grant no permission.
  - English words with a negative's sense ("unauthorised", "non-", "excluding", "rather than", "aggrieved",
    "except in conformity") excuse an Urdu negation one for one.
  - "whether … or not" ("ہو یا نہ ہو"), "کی بنا پر", "کیوں نہ ہو" and "بنا" as the verb "made" are no negation.
  - A gloss ("(یعنی …)" or three words in brackets) adds no force.
  - "even if" may be "چاہے". "other than" may be "کسی اور". "subject to conditions" may be "شرائط".
  - "the evidence provided" sets no condition, and "When did …?" asks.
  - Numbers: "ملین"/"بلین" are scales. Groups compose ("ایک ہزار پانچ سو" 1,500, "تیس ہزار 630" 30,630). "صفر" is
    0. English ordinals, "once", "twice", "triplicate" and "a year" are numbers. "twenty-first" is 21, not the 20
    inside it.
  - A law's English title kept in the Urdu is a name. Its words are no marker, and its letters do not make the
    text English.
- **New refusals.** Reading the newly passing items found defects the markers could not see. Each now withholds
  the Urdu:
  - `foreign_script`: a word in a third script ("उधार", "要么").
  - `garbled`: a word running from Urdu into English ("سمmons", "کارoba"), or an English word of the sentence left
    inside it ("سے زیادہ نہ exceeding جرمانہ"). A space left out before a term the English has ("کیspecific
    performance") is not refused.
  - `place_lost`: a place the English names, missing ("صندلی صوبے" for Sindh).
  These refuse 11 statements that bilingual/1 passed, all real defects.
- **Measured** (urdu1 regraded, `urdu_eval.py grade`; the bilingual/1 report kept as `report-bilingual1.json`):
  - Statements: 1,390 → 1,669 of 1,836 (0.757 → 0.909).
  - Answers in Urdu throughout: 49 → 148 of 249.
  - Every statement that changed verdict was read, 290 newly passing and 11 newly refused. Each newly passing one
    keeps the English's legal force.
  - Three newly passing statements carry a mistranslated term no marker can see: "بالیدگی کی شادی" for child
    marriage (×2) and "مکروہ" for eviction. Both are glossed or bracketed beside the English term.
  - One is awkward but recoverable: "used for the purpose for which it was let, i.e. some other purpose".
  - The true errors the checker exists for are still refused: "چوالیس" (44) for forty-eight, "چھپن" (56) for
    sixty, "ایک لاکھ 3" for one hundred thousand.
  - Remaining refusals: SCHEMA_INVALID 24, foreign_script 16, negation_lost 15, negation_added 14, exception_lost
    14, duty_added 10, exception_added 9, invalidity_added 9, garbled 9, number_missing 7, and fewer of each other
    reason.
- **Tests.** tests/test_urdu.py, 111 in all. Each faithful pair above is the writer's own Urdu from urdu1 and passes.
  Each rule has a wrong-force case that is still refused: two negations for one "unauthorised"; "کیوں نہ" in "show
  cause why … not"; a subjunctive with "سکتا"; "shall be punished"; "دس ملین" for one million; "18واں" for
  seventeenth; "بیسویں" for twenty-first; "may extend" with no "تک". The 44/48 and 56/60 cases are kept.
- **Why:** docs/13 §9.1 shows the reader the Urdu only where it keeps the law's force. Withholding a faithful
  statement costs the reader the Urdu for no protection. The markers stay the rule (docs/05 §12.2), and the open
  question on bilingual legal review (below) stays open: it is what would catch a mistranslated term.
- **Where:** nizam/generation/urdu.py (`parity`, `_numbers`, `urdu_quantities`, `_en_ordinals`, the bilingual/2
  patterns); tests/test_urdu.py.

### D-376 · 2026-12-15 · A question that asks several things is also searched one question at a time: built behind a switch, measured before it is turned on
Area: L3 retrieval (docs/04 §7 coverage, §8 gate; D-110, D-369) · Status: built; off (`NIZAM_PART_SEARCH`) until the
Kaggle measurement decides (decided: on, D-380; its almgen run was the base writer, D-382)
- **What `almgen` measured (D-369's writer run).** The shipped writer answered the 48 two-part questions through the
  production checks:
  - 45 of 48 were verified. 3 were refused: 2 for a failed short answer or qualification, 1 for a quote not in
    its item.
  - Of the 90 parts in the verified answers, 71 cite a gold unit, 14 sit beside a `coverage_limit` claim, and
    5 are neither.
  - I read all 19 that cite no gold unit:
    - 5 are answered from another valid provision (motorbike theft, damiyah, a court calling a witness, the
      Registration Act, a usufructuary mortgage).
    - 2 are partly answered.
    - 1 is dropped silently (selling an expected inheritance).
    - 11 have no law in the evidence and say so. 8 of these 11 are in unrelated pairs.
  - The retrieval report confirms it: every uncovered part's gold was missing from the evidence, while the same
    questions asked alone are answered (they are answerable golden dev cases).
  - So silent drops are rare (1 of 90), and D-369's per-part verdict is not built. The loss is retrieval: one
    search serving two matters finds law for the first.
- **Decision:** `retrieve(question, filters, parts=...)` searches the whole text, as before, and each question on its
  own (`query.search_parts`).
  - Each part carries the statements before the first question and its own statements since the question before
    it, so "Someone stole my motorbike in Peshawar. What punishment can the thief get?" keeps its motorbike.
    `sub_questions` (the coverage trace) is unchanged.
  - Every search passes or fails its own calibrated gate at the same τ, never lowered (INV-2).
  - The evidence is the union of the passing searches': the whole's first, then each part's, each in its own legal
    order, a unit admitted once. A search that failed its gate adds nothing.
  - If none passes, the result is one Abstention. Every search's decision (text, mode, features, p, τ, code) is in
    `gate.parts`, and each search's admitted units in `coverage.searches` (INV-3).
  - A degraded search makes the result degraded, which the route refuses (D-364).
  - The route passes parts only for a fresh question. A composed follow-up (D-361) never gets them: its earlier
    question and facts are context, not questions to answer.
- **Why measured first:** a dependent part ("What does the court look at?") searched alone could pass on an unrelated
  provision and add noise, and the evidence can grow up to threefold.
- **Measurement:** `answer_layer_eval.py` gains `pairs`, the `--parts` arm and set MD (golden dev's own answerable
  multi-question cases, 2).
  - The 48 M and 2 MD questions (141 texts) are on Kaggle (`almpq`, then `almprr`).
  - Next, the paired writer run against the one-search arm. It is turned on only if parts covered rise and
    verified answers do not fall.
- **Where:** nizam/retrieval/query.py (`search_parts`), nizam/retrieval/gate.py (`_search`, `_with_parts`),
  nizam/api/answers.py; tools/kaggle/answer_layer_eval.py, gpu_e2e.py (`write_pairs`); tests/test_retrieve_parts.py,
  tests/test_answers_route.py; /mnt/e/nizam-data/finetune/{alm,almp}.

### D-375 · 2026-12-15 · The Qanun-e-Shahadat as made (a garbled Gazette scan) is served through its consolidated text
Area: L1 corpus (D-029, D-240; migration 0101) · Status: applied; audit 59/59
- **Decision:** doc 8636, the Qanun-e-Shahadat 1984 as made (Gazette of Pakistan Extra., 28 Oct 1984, a drs.molaw
  scan), is recorded as President's Order X of 1984. It is linked to doc 4166, Pakistan Code's consolidated text of
  the same Order, and is no longer served.
  - Page 1, read from a 150 dpi render, prints "ORDER No. 10 OF 1984 / THE QANUN-E-SHAHADAT, 1984" and "This Order
    may be called the Qanun-e-Shahadat, 1984". The consolidated text prints "PRESIDENT'S ORDER No. X OF 1984".
  - The catalogue had it as an act with no number, so `record_consolidated_twins.py` (which matches jurisdiction,
    kind and year) never paired the two texts.
  - Two append-only assertions (0101, `nizam.catalogue_correction_page_read/1`): kind order, from the short-title
    clause, and number X, from the heading. The Gazette prints the numeral as 10; the evidence keeps that.
  - Then `apply_instrument_metadata.py`, `record_consolidated_twins.py --only 8636` (same_title_number_year) and
    `refresh_serving.py`: 10,745 laws served directly (8,642 current). The as-made text stays released and citable.
- **Why:** golden dev S6-C14 (the police-custody confession question) was refused because the scan's OCR, served
  beside the clean text, reads "threac", "tareat", "io", "reascnable", "shali". A quote of the law's true words did
  not match it. `operative_provision` now serves the Order from 4166 (522 provisions) and Punjab's own copy (4215, 513),
  and nothing from 8636.
- **Also read, no change:** the Pakistan Penal Code's s.302(b) prints "punished with death for imprisonment for life"
  in the Pakistan Code PDF itself (doc 4441, p.106, rendered). The record is faithful to its source, and a writer
  that copies it is right to.
- **Where:** tools/evidence/catalogue-corrections-2026-12-15.sql; docs/law-register (regenerated); audit 59/59
  (.scratch/audit-d375.txt).

### D-374 · 2026-12-15 · A case named by its number is answered from that judgment alone, even when the law gate passes
Area: L6 answer route (D-355, D-359; ANSWER-COMPOSITION §2) · Status: standing (alxgen was the base writer; re-measured on the tuned writer, holds: D-382)
- Decision: on the precedent route, when the question names a case by number (`route_of` gives "case") and the
  precedent gate passes it, the packet is that judgment's paragraphs only, even if the law gate also passed. The law
  result is still recorded for replay, as `outcome: passed_not_joined, why: case_lookup`, with its gate (INV-3).
  Issue, provision and "judgments on" questions keep the law and their judgments together (D-355).
- Why: the law a case number finds is found by the number's words ("Civil Appeal", "of 2018"). It is not the law the
  judgment applies.
  - `alxgen` (14 precedent dev case lookups, the shipped writer through the D-373 checks): with the law joined, 1 of 7
    verified. 3 failed the applies check (T1_APPLIES); 2 quoted words that were not in the item cited; 1 wrote a
    date.
  - From the judgment alone, 7 of 7 verified.
  - The 7 joined questions have not yet been re-run as judgments-only prompts; they go in the next writer run with
    policy/11.
- Where: nizam/api/answers.py (`case_alone`); tools/kaggle/answer_layer_eval.py (the same rule, `row["case_alone"]`);
  tests/test_answers_route.py::test_a_case_named_by_number_is_answered_from_that_judgment_alone;
  /mnt/e/nizam-data/finetune/alxgen/grade.

### D-373 · 2026-12-15 · Eight checks that refused faithful claims are fixed; each still refuses the wrong claim
Area: L4 verification (T0, T1; D-349, D-350, D-351, D-352) · Status: standing
- Decision: each change narrows a check that refused a claim its source supports. No check is removed, and the
  writer gets no retry or repair prompt (docs/05, D-225).
  - **Dropped condition (T1):**
    - (a) A condition that opens a list ("unless —", "(a)") is not counted as dropped when the claim states the
      exception: S2-P04, a quote inside an "unless" list.
    - (b) When the quote is itself the exception ("unless", "except", "save", "other than"), a claim that states the
      exception keeps it: S7-P07.
    - (c) A condition after ", but the … shall" belongs to a new clause, not to the quote: S4-U04.
    - (d) A definitions formula ("In this Act, unless there is anything repugnant…") is not a condition of the
      definition: S3-C05.
  - **Numbers (T1):** an ordinal before a unit of time ("fifteenth days" in the printed text) reads as its count:
    S8-C14.
  - **Negation (T1):**
    - A short answer may say what the evidence does not hold ("the evidence before me does not state…"): S3-C08.
    - A rule claim saying that is still refused (D-225).
  - **"Only" (T1):** a claim that a law applies only in a place passes when the law's extent clause names that
    place ("It extends to the whole of …"): S9-R01.
  - **T0:**
    - A short answer may repeat a rule claim word for word (S7-P06, S5-U04); any other repeat is still refused.
    - A short quote that is a whole item's text passes ("184. [Omitted]", S1-P06).
- Why: I read every A1 and B1 failure against its source.
  - These were checks refusing faithful claims.
  - The rest are corpus defects or writer mistakes:
    - corpus: the Qanun-e-Shahadat OCR garble (S6-C14); a footnote "4" in the Punjab Urban Immovable Property Tax
      Act s.3 (S5-C10);
    - writer: judgment years written out, qualifications citing a judgment, misquotes, a wrong handle, "may" for
      "shall".
  - Regraded through the new checks:
    - A1 tuned: 249 → 258 of 268.
    - A1's control arm, the same packets without Chapter and Part lines (`~nodiv`, D-354): 244 → 248.
    - B1: 72 → 74 of 82.
  - Every newly passing claim was read against its source, and each is faithful.
  - Remaining failures:
    - A1 tuned: 6 SUPPORT_INVALID and 4 incomplete.
    - B1: 4 SUPPORT_INVALID, 3 forbidden content, 1 incomplete.
- Where: nizam/generation/t1.py (`_STATES_EXCEPTION`, `_OPENS_LIST`, `_QUOTE_IS_EXCEPTION`, `_NEW_CLAUSE`,
  `_ORDINAL_COUNT`, `_EVIDENCE_SUBJECT`, `_only_the_extent`), nizam/generation/t0.py (`_whole_item`, the
  short-answer duplicate key); tests/test_generation_d373_checks.py (9 tests, each pairing a faithful claim that
  passes with a wrong one still refused); /mnt/e/nizam-data/finetune/{a1run,b1run}/grade-d373/compare.json.

### D-372 · 2026-12-15 · B1 measured: judgments in the packet cost nothing (72 against 74 verified of 82, p 0.75), 42 answers cite one; B3 and C1 retrieval measured
Area: L4/L5 answer layer (D-355, D-359, D-361; ANSWER-LAYER-PLAN B1, B3, C1; docs/10 decision rule) · Status: measured; B1 kept
- **B1:** the 82 golden dev questions whose answers carry judgments (law plus situation-gated judgments, D-355).
  - Setup: the 8B GPU retrieval replayed; the shipped writer with its adapter, 4-bit, on Kaggle 2×T4 at 65,536
    context (`b1run`, graded by `model_compare_grade.py` through the production checks,
    /mnt/e/nizam-data/finetune/b1run/grade/compare.json).
  - **72 of 82 verified.** Paired with A1's law-only answers to the same 82 questions (tuned arm, 74), 4 verify
    only with judgments and 6 only without: McNemar exact p 0.75, no difference.
  - **42 verified answers cite a judgment** (87 judgment claims).
  - The three prompts that did not fit 32,768 tokens (S1-C01, S1-P09, S2-P01; D-364) all verify, so the writer
    holds above its longest training example.
  - Median 88 s per answer against A1's 65 s (longer prompts); speed is the last item (owner).
  - Of the 10 failures, 6 cite a judgment:
    - 3 write a judgment's year in a claim ("in 2019", "in 2020", "year 2010"), which T0 refuses as a generated
      date (INV-1);
    - 2 cite a judgment for a qualification, which only a provision may support.
  - Both are writer mistakes the checks catch; the reply is refused, never shown wrong. A policy line naming them
    is a candidate, to be measured on dev before it ships.
- **B3 retrieval, the judgments-only route** (`answer_layer_eval.py run alx`; 32 precedent dev questions):
  - The precedent gate passed 14, all case-number lookups, every one with a gold judgment among the first five.
  - It refused all 16 issue, provision and temporal questions, at p 0.447 to 0.474 against τ 0.489. 8 of them had
    a gold judgment in the first five and 8 did not, interleaved across that range.
  - So no τ separates them: this confirms D-371 on the served path. The route answers case lookups. Issue
    questions need a feature that reads the judgment (the situation judge, refitted under the rule), never a lower τ.
  - The writer run on the 14 is on Kaggle (`alxgen`).
- **C1, follow-ups** (18 pairs from golden dev families):
  - The composed turn (the earlier question as words, D-361) put 18 of 19 gold units in the evidence and passed the
    law gate 18 times.
  - The bare follow-up got 16 of 19 and abstained once.
  - The composition stays.
- **Where:** tools/kaggle/answer_layer_eval.py, model_compare_grade.py; /mnt/e/nizam-data/finetune/{b1run,alx}.

### D-371 · 2026-12-15 · Thresholds: no gate moves; each one proved from its frozen dev evidence and held by a test
Area: L3 gate, L5 precedent and situation gates, evaluation (INV-2; docs/04 §6; docs/10 §3; D-174, D-248, D-284) ·
Status: decided (owner asked for proof and tests before any change)
- **The proof:** `evals/threshold_proof.py` refits each served gate from its frozen dev features with the project's own
  fit functions and rules. Its output is `evals/results/threshold-proof-2026-12-15.json`.
  - It checks the refit against the served calibration: same features, same τ, same weights.
  - It sweeps τ out of fold over the rule's own levels: passed, wrong, precision with its Wilson 95% interval, and
    coverage of the sufficient cases.
  - It prices higher coverage in wrong answers.
- **Law gate, served `gpu-nf4`** (features top and margin; τ 0.663215):
  - It reproduces exactly from `gate-features-dev-wl-gloss.json` under the reach addendum (D-175: vetoed cases
    never score; 283 cases).
  - Out of fold: 269 pass, 13 of them wrong, precision 0.9517 [0.919, 0.972], coverage 0.9697.
  - The next level down passes one more case, a wrong one: 0.9481, below the 0.95 target, coverage unchanged.
    Reaching coverage 0.99 costs 17 wrong (0.939).
  - Test, read once (D-248): 175 passed at 0.931.
  - **Keep.**
- **Precedent gate, `gpu`, the judgments-only route** (D-359; feature top; τ 0.488853):
  - It reproduces exactly.
  - Out of fold: 14 pass, none wrong, coverage 0.298.
  - Every level below adds only wrong answers. Coverage stays at 0.298 down to τ 0.477, where precision is 0.70.
  - Coverage 0.5 would cost precision 0.43 [0.31, 0.56], so more wrong than right.
  - The low coverage is a limit of the feature and of the labels, not of τ. Gold under-counts sufficiency, so the
    precision is a lower bound. A move needs reviewed precedent labels or a new feature (the situation judge,
    D-284), refitted under the rule, never a lower τ.
  - **Keep.**
- **Situation gate** (D-284): no numeric threshold. It passes iff the judge labels the pair same_situation.
  Confirmed precision is 54 of 60, Wilson [0.80, 0.95], recomputed. **Keep**, provisional until two people
  review a labelled sample.
- **Found, not changed:** `gate_fit.choose_tau` rounds probabilities to 9 places before testing `p >= level`.
  - A case whose probability rounds up is therefore not passed at its own level.
  - Both served levels are such a case, and both cases are wrong. The law gate's case would break its target
    anyway.
  - The precedent gate's would not (15 passed, 1 wrong, 0.933 ≥ 0.90), but it adds no coverage.
  - Exact arithmetic would only admit one more wrong judgment. The fit is left as it is, and the sweep reports
    `rounded_out`.
- **Held by:** `tests/test_threshold_proof.py`. It asserts the rule, not today's numbers:
  - served equals refit;
  - the served level meets the target;
  - no lower level meets it with more coverage;
  - a hand-moved τ is caught;
  - the sweep uses the rule's levels;
  - the situation interval reproduces.

### D-370 · 2026-12-15 · Stored and offline answers: planned, not built (owner: "plan 9 only yet")
Area: L2 storage, L6 serving, L7 offline (docs/05 §9, §9.2, §11, G4; docs/08 §3.4, CDR-13; docs/03 §3.1; docs/07) ·
Status: proposed
- **Plan:** `docs/STORED-ANSWERS-PLAN.md`. Answers are stored as artefacts cut from their INV-3 records, which already
  hold the per-claim proof that docs/05 §9.2 says `stored_answer` cannot. Each artefact has its dependencies
  (provision versions, judgment paragraphs, schedule rows) and append-only events (withdrawn, invalidated,
  reverified). Online exact reuse comes first and replaces D-336's in-memory answer cache. A release step then
  invalidates by dependency and re-runs retrieval to compare each artefact's evidence fingerprint: a new Act is not
  among an answer's dependencies, so dependency invalidation alone (docs/08) cannot catch it. The offline tier
  follows.
- **For the owner (plan §4):**
  - D1, the order;
  - D2, how a phone matches a question offline: docs/08's on-device encoder is a CPU model, which the standing rule
    forbids until the owner says otherwise; lexical matching is to be measured first;
  - D3, which questions are stored;
  - D4, "verified" as every claim passing every tier, replacing `verifier_score >= 0.97` (T2 is off, D-201);
  - D5, current law only offline;
  - D6, withdrawals.
- **Why planned, not built:** the owner asked for the plan only. Building S1 needs a reviewed migration.

### D-369 · 2026-12-15 · Multi-part questions measured before any coverage verdict: a set of 48 paired golden questions
Area: L3/L4 evaluation (docs/04 §7 coverage; docs/10 §4; follows D-110) · Status: set built; Kaggle measurement pending
- **Why:** assembly splits a text into its questions and traces each one (D-110). No verdict is drawn: word overlap
  misjudged both real dev cases, and only 3 of 305 dev cases ask two questions. The writer is told to put whatever
  the evidence lacks in a `coverage_limit` claim. Nothing measures whether, given two questions, it answers both,
  says it cannot, or drops one silently.
- **Decision:** measure first.
  - `answer_layer_eval.py questions OUT --sets M` builds 48 two-part questions from golden dev answerable cases,
    each part keeping its own necessary units.
  - 24 are **related**: both parts answered from one law (their gold units share an instrument), as one matter's two
    questions.
  - 24 are **unrelated**: no shared law, so one search must serve two matters.
  - Families are not used for pairing: a family is one question in its scripts, so its pairs would be paraphrases.
  - Same date and place in each pair; dev only. The set is synthetic over text-checked gold and is labelled so.
  - `run` reports each part's gold in the bundle and the evidence.
  - `grade` puts the writer's replies through the production checks. Per part it reports covered (the verified answer
    cites a gold unit of the part), limit stated (a `coverage_limit` claim and no gold cited), or silent.
- **What follows:** if parts are dropped silently at a measurable rate, a per-part verdict is built. It would be the
  reranker scoring each part against the answer's cited units, its threshold fitted on this set, so a part found
  uncovered is said to be uncovered in fixed words. If not, the trace stays a trace and the measurement is recorded.
- **Where:** tools/kaggle/answer_layer_eval.py (`multipart_items`, `cmd_grade`); data in
  /mnt/e/nizam-data/finetune/alm.

### D-368 · 2026-12-15 · Treatments: a connective before "overruled" is read; every unreviewed reading goes to the lawyer sheet
Area: L1 precedent links, L5 citator (follows D-160, D-360) · Status: built, rebuilt (case_treatments/2)
- **Why (gap 6):** 498 treatments, all positive or neutral machine readings, none verified, none negative. The
  review sheet listed only negative readings, so a lawyer could never verify the positive ones answers show as
  "unverified".
- **Survey (15 Dec):** 34,063 sentence-and-case pairs around resolved case citations. 38 hold negative vocabulary
  (overruled, per incuriam, not good law, not binding, unable to subscribe, departed from, no longer good). Each was
  read. All but one report a third case's treatment, a party's case, an objection overruled, or "not binding on the
  competent authority", and are rightly not read. The one miss is the Supreme Court's own words: "The view taken in
  Sami Ullah Baloch v Abdul Karim Nausherwani (PLD 2018 SC 405) … amounts to reading into the Constitution and is
  therefore overruled." /1 required "is (hereby) overruled". So the absence of negative treatments is mostly the
  corpus: only 1 in about 34,000 cited sentences holds a court's own overruling of a case it cites by a resolvable
  citation.
- **Decision:**
  - The overruled rule takes up to two connectives (therefore, thus, accordingly, consequently, hence, also,
    respectfully, expressly) between "is" and "overruled", and "we therefore overrule". The objection and third-case
    guards are unchanged, and tested against "the office objection is therefore overruled" and "is therefore
    overruled by".
  - `case_treatments --sheet` writes every reading not yet reviewed, one row per review key, negative first. The
    loader is unchanged. Verified counts rise only through a named reviewer's decisions (append-only); nothing here
    verifies anything.
- **Rebuilt:** 500 rows (applied 479, distinguished 19, overruled 2: the one sentence in two paragraphs of the
  judgment); 3 negative readings by a court below skipped as reports. Sheet: 445 readings awaiting review, 1
  negative. The overruling is shown in answers only once a lawyer verifies it (D-360).
- **Where:** nizam/storage/treatment.py; nizam/workers/case_treatments.py (/2); tests/test_treatment.py.

### D-367 · 2026-12-15 · Answers in Urdu: the same checked answer, each statement in Urdu and checked against its English
Area: L4 generation, L6 API, L7 app (docs/13 §9.1; docs/05 §12.2; docs/08 §6.1; docs/10 §11) · Status: built; Kaggle
measurement pending
- **Why:** the API took `language: ur` but nothing used it. The app never sent it; the writer's prompt only repeated it
  in its scope line, untrained (assembly-6 is all English), and T1 reads English claims. An Urdu reader got English.
- **Decision.** One grounded payload drives both languages (docs/13 §9.1):
  - The writer writes and the checks verify the English answer exactly as for an English reader. Its scope line now
    always says `en`, so a reader's language cannot change what the writer sees (the prompt hash is the same).
  - One more call explains each verified claim, and each question to the reader, in Urdu. It runs on the writer's base
    model with no adapter, as the courtroom and judgment summaries do. Its schema is strict over the answer's own ids,
    it is a single call with no retry, and its limit is 6,000 tokens.
  - Every Urdu text faces `urdu.parity()`, a deterministic counterpart of T1 (docs/05 §12.2's bilingual verifier). It
    fails a text that loses or adds any of these against its English: a number, a unit, a negation (with "جب تک ... نہ"
    and "نہ صرف" read as unless and not only), an invalidity, a duty ("strengthens duty"), a permission, an exception
    ("removes exception"), an "only" or a condition. It also fails advice to the reader, T0's INV-1 rules (Urdu section
    references included), English left as English, and a question no longer a question.
  - A text that fails is not shown: its claim appears in its verified English. The answer says how many statements
    are in Urdu and that the law's words are shown as enacted. docs/13 §9.1 allows "translation under review"; it
    never allows a different legal claim.
  - The Urdu model being down is the writer down (D-364): the reply says so and shows no answer.
  - The INV-3 record keeps the step's prompt hash, the reply verbatim, every item's verdict and its time. Replay
    re-reads the reply, re-judges every item and checks the English is the claims it verified.
- **App:** an English / اردو chip beside the area, remembered on the device like the area (one word). Urdu claims are
  shown right to left in Nastaliq. The record labels and markers inside them are isolated English runs (U+2068 ...
  U+2069, docs/08 §6.2). A withheld claim is shown in English. The questions to the reader are in Urdu; a follow-up
  still sends the English question. "The same answer in English" opens beneath.
- **Not claimed:** parity() reads the markers of legal force, not meaning. Its misses fall on the safe side (an Urdu
  text withheld, its English shown). The independent bilingual legal review docs/13 §9.1 asks for is open below. The
  fixed notes (disclaimer, escalation, conflict sentences) stay English until their Urdu is reviewed (docs/13 §16).
- **Measure:** `tools/kaggle/urdu_eval.py` rebuilt A1's 249 verified golden dev answers through the production checks
  (all 249 reproduced) and wrote 249 Urdu prompts with 1,836 statements for the base model on Kaggle. The pass rate
  and every English-Urdu pair (`pairs.md`, for a bilingual reader) are recorded when the run returns.
- **Where:** nizam/generation/urdu.py; generate.py; prompt.py (scope); record.py (replay); t4.py (`VerifiedAnswer.urdu`);
  nizam/api/answers.py (`urdu_out`, `writer(base=True)`); apps/mobile answer_view.dart, chat.dart, search.dart,
  data/area_store.dart (`AnswerLanguageStore`), library_repository.dart; tests/test_urdu.py (52);
  test/answer_view_test.dart.

### D-366 · 2026-12-15 · Every answer's time is measured and kept: in the INV-3 record and in "How this was found"
Area: L4 record, L6 API, L7 app (INV-3; docs/07 SLOs; docs/10 latency) · Status: built
- **Why:** no live answer carried its time. The 8 live records (8 Dec) hold none, so the answer time could only be
  estimated from parts measured on Kaggle; the docs' latency targets could not be checked at all.
- **Decision:** each figure is a clock read on that request, never an estimate:
  - the record's `retrieval` holds `stage_ms` (the retrieve() trace's stages: encode, lexical and dense windows, the
    reranker's passages and scoring, assembly, gate) and `timing_ms` {retrieve, precedent};
  - the record's `pipeline.timing_ms` holds {writer, checks} (the writer's call; render, T1, T2, T4);
  - the completion's `usage.timings` keeps the model server's own reading and writing times when it reports them
    (llama.cpp: prompt_n, prompt_ms, predicted_n, predicted_ms, cache_n): prefill, decode and the prompt-cache reuse;
  - the reply's trail holds `timing_ms` {retrieve, precedent, write_and_check, total} (an abstention: retrieve,
    precedent, total), shown in the app's "How this was found" as "Time taken".
- An exact replay is unaffected (timings are facts of the run, not compared). `gpu_e2e.py` now reads the same
  `stage_ms` extractor.
- **Where:** nizam/generation/record.py (`stage_ms`, `retrieval_of`), generate.py, providers/openai_compat.py
  (`_usage`), nizam/api/answers.py; apps/mobile lib/presentation/trail_sheet.dart; tests/test_answers_timing.py (5),
  test_generation_g2_t4.py; test/followup_trail_test.dart.

### D-365 · 2026-12-15 · The checks' escalation is shown above the answer, in plain words
Area: L6 API, L7 app (docs/05 §8 escalation; docs/13 "deadline before doctrine") · Status: built
- **Why:** T4 has always set `escalation` when a verified claim is tagged liberty, deadline, custody, eviction,
  family status or an irreversible transfer, or the question names arrest, bail, eviction, custody, a deadline or
  violence (D-197). The app never showed it.
- **Decision:** the answer carries `escalate` {about: the tags in the reader's words, question: whether the question's
  own words set it, note}. The app shows it as a notice above the answer: "This answer concerns a time limit and
  eviction. Where liberty, safety, a home, a family or a time limit is at stake, time can matter: an advocate can say
  what applies to your own matter." Nothing of it is the writer's; every tag has its words (a test ties them to
  `t4.ESCALATING_TAGS`).
- **Where:** nizam/api/answers.py (`escalation_out`, `ESCALATION_WORDS`); apps/mobile answer_view.dart
  (`escalationLine`); tests/test_answers_escalation.py (5); test/answer_view_test.dart.

### D-364 · 2026-12-15 · Owner: no fallback while a GPU model is down, the reply says the models are down; the live writer's context raised to 65,536
Area: L6 API, L5 precedent, L7 app, serving (supersedes the degraded-answer parts of docs/04 §9.2 and D-338's "a GPU
failure degrades to lexical_only / unreranked, marked") · Status: built
- **Owner (15 Dec 2026):** while the GPU models are down nothing is used in their place: not the laptop's models
  (D-338) and not a lexical-only or unreranked search. The reply says the models are down. The CPU models are never
  used until the owner says so.
- **Decision:**
  - `/v1/answers` answers 503 `MODELS_UNAVAILABLE` {which: search | judge | writer, model, message}; the stream sends
    it as an `error` event after `scope`. Nothing is written and nothing cached.
  - **search** is down when the statute retrieval is degraded (`lexical_only`, `dense_cpu`, `unreranked`, or an
    abstention made in such a mode, `RETRIEVAL_DEGRADED`), or the judgment search ran outside the 8B space or without
    the 8B paragraph chooser (`precedent_path_down`). A forum veto searches nothing and is not down.
  - **judge:** the situation judge's server not answering (`PROVIDER_UNAVAILABLE`) raises `JudgeUnavailable`. Until
    now it read as "no label" and the judgment was dropped silently, so the answer went on without it.
  - **writer:** a writer that never answered is down, no longer "did not pass the checks". A real check failure is
    still a failed reply.
  - `/v1/search` answers the same 503 instead of a lexical-only or unreranked list. A database fault in L5 is still
    "the judgment search did not complete" (not a model).
  - The app names the model that is down ("Down: the answer writer."), as a notice, never error styling. The
    search screen's reduced-mode note is removed: the server no longer sends a degraded list.
- **Context:** the live writer (`launch_live_qwen4.py`) serves 65,536 tokens, the context every golden-dev answer
  run was measured at. At 32,768, 3 of the 82 golden-dev law + judgment prompts (S1-C01, S1-P09, S2-P01) could not
  fit. One slot fits the T4 pair (the A1 run held two: 12.3 and 11.8 GB of 15 GB). Nothing is trimmed (owner rule).
  The writer's accuracy above its longest training example (29,273 tokens) is read from the B1 run on those three.
  Applies from the next live session start.
- **E1 instrument:** `gen_smoke_kernel.py` takes a model entry's own `lora_scale` (the prompt cache stays on, as the
  live server has it) and `parallel`. llama.cpp at the pinned commit clears a slot and skips a host-RAM cache entry
  computed under another LoRA set (`are_lora_equal` compares scales; `lora_should_clear_cache`;
  `server_prompt_cache::find_better`), so the live server's judge (scale 0) and writer (scale 1) never share keys.
- **Where:** nizam/api/answers.py (`ModelsDown`, `law_path_down`, `precedent_path_down`, the routes),
  nizam/api/search.py, nizam/domain/precedent/situation.py (`JudgeUnavailable`); apps/mobile
  library_repository.dart (`unavailableMessage`), chat.dart, search.dart; ml/.../launch_live_qwen4.py;
  tests/test_answers_models_down.py (11), test_answers_api.py, test_search_api.py, test_live_context.py (2);
  test/answer_stream_test.dart. Memory: the owner's rule.

### D-363 · 2026-12-14 · A1 measured: the Chapter and Part lines cost nothing on golden dev (249 against 244 verified of 268, p 0.38); they stay
Area: L4 generation (ANSWER-LAYER-PLAN A1; D-354; docs/10 decision rule) · Status: measured, kept
- **Run:** the shipped writer (Qwen4-35B-A3B Q4_K_M, the assembly-6 adapter at scale 1.0, policy/10, T1/4) on the
  268 golden dev packets rebuilt from the 8B GPU encoder and the 8B NF4 reranker (no laptop model), each packet
  twice on the same server: with the "In:" lines (187 of 268 prompts carry 1,202 of them) and with them stripped
  (`tools/kaggle/answer_layer_run.py`, two Kaggle 2×T4 sessions, 17:24–17:25 UTC finish).
- **Measured** (`model_compare_grade.py`, `/mnt/e/nizam-data/finetune/a1run/grade/compare.json`):
  - with the lines 249 verified (192 clean, 1,683 of 1,765 claims rendered); without 244 (192 clean, 1,689 of
    1,762). Refusals: incomplete after verification 10 against 14, T0 support invalid 9 against 10.
  - paired by question: 13 verify only with the lines, 8 only without; McNemar exact p 0.38, so no difference
    the set can show. Median writer time 66.5 s against 65.1 s; median output tokens 821 against 822.5.
- **Decision:** the lines stay. They cost no verified answer and no measurable time, and the reader sees the
  Chapter and Part from the record (INV-1) either way. 249 is level with D-352's 248 on the same policy.
- **Where:** tools/kaggle/answer_layer_run.py; docs/ANSWER-LAYER-PLAN.md §6.

### D-362 · 2026-12-14 · C3: "How this was found", the reply's trail from the records the INV-3 record holds
Area: L6 API and L7 (ANSWER-LAYER-PLAN C3; docs/13 uncertainty; INV-3) · Status: built
- **Decision:** every reply (answer, abstention, failure) carries `trail`: the route and why; whether it was a
  follow-up; the law gate's decision (mode, p and threshold, or the abstention's code and stage; an exact-citation
  pass said as such); the sections written from, with their roles; what assembly found but left out, counted by
  reason (too long to fit, more sections than an answer holds, inside another section shown, not in force on the
  date asked); the judgment search (outcome, candidates looked at, kept, its gate, the courts and years searched);
  and the request id of an answer's INV-3 record. Built from the same objects the record is written from, at answer
  time; nothing the writer produced. The app shows it in a sheet, "How this was found", under every reply.
- **Not stored:** the trail travels with the reply only; nothing of it is kept on the device (docs/11, anonymous).
- **Where:** nizam/api/answers.py (`trail_out`); apps/mobile/lib/presentation/trail_sheet.dart (`trailLines`,
  `showTrail`), chat.dart; tests/test_answers_followup_trail.py, test/followup_trail_test.dart.

### D-361 · 2026-12-14 · C1: follow-up questions, each retrieved afresh behind its own gate
Area: L6 API and L7 (ANSWER-LAYER-PLAN C1; INV-2; docs/11 anonymous) · Status: built; retrieval measurement on follow-up pairs to follow
- **Decision:** `/v1/answers` and `/v1/answers/stream` take an optional `follow_up` {previous, facts: [{question,
  answer}]} (at most 6 facts, each ≤ 300 characters). The turn's text is "Earlier question: … / Facts given: … /
  Question: …"; retrieval, the gates, the route and the writer read it, and the cache keys on it. Only what the
  reader asked and said is carried, never the earlier answer, so nothing written earlier can become evidence. Each
  turn retrieves afresh and passes its own gate (INV-2). The thread lives in the app's memory only; the server
  keeps nothing of it beyond the turn's own INV-3 record.
- **App:** a follow-up is the reader's choice ("Follow up" under an answer; the composer shows what it follows), so
  an unrelated new question never inherits old words. Each "It depends on" question is a chip: the reader answers
  it and the same question is asked again with the fact.
- **To measure (8B GPU models only):** follow-up pairs from golden dev families (the earlier case's question, then
  the next case's), the composed turn against the bare follow-up: gold-unit recall and the gate's pass rate; no turn
  answered without its own passing gate.
- **Where:** nizam/api/answers.py (`Fact`, `FollowUp`, `asked`); apps/mobile lib/data/library_repository.dart,
  presentation/chat.dart, answer_view.dart (fact chips); tests/test_answers_followup_trail.py (7),
  test/followup_trail_test.dart (4).

### D-360 · 2026-12-14 · B4: how an answer's judgments treat each other, from the treatment records; a recorded conflict shown, never resolved
Area: L2 read and L6 API, L7 (ANSWER-LAYER-PLAN B4; ANSWER-COMPOSITION §10; follows D-160) · Status: built
- **Decision:** when an answer cites two or more judgments, `JudgmentRead.relations` reads `case_treatment` between
  them (both decided by `as_of`): applied, followed, approved, explained and distinguished are shown labelled "read
  by machine from its words, not yet verified" until a lawyer verifies them; overruled, per incuriam and disapproved
  only once `lawyer_verified`, and then as a conflict: both judgments stay in the answer and it says it does not
  choose between them. Rejected and contested rows are never shown. The API attaches `judgment_relations`; the app
  names each case from its card (parties, else the case as printed, else the record citation).
- **What the records hold (14 Dec):** 498 treatment rows, all machine candidates: applied 479, distinguished 19; no
  negative treatment and none verified. So today no conflict can be shown from records. Two judgments of equal
  authority that disagree without a recorded treatment cannot be told apart from agreement by any check we have; the
  writer is told to show each in its own claim and choose neither (pj1). Detecting it is left to the lawyer review
  queue (P2) and a measured meaning check (D2), not a model's word.
- **Where:** nizam/storage/judgment_read.py (`relations`, `NEGATIVE_TREATMENTS`); nizam/api/answers.py
  (`judgment_relations`, `attach_relations`); apps/mobile/lib/presentation/answer_view.dart (`relationLine`,
  `caseName`); tests/test_answers_route.py, tests/test_judgment_cards_db.py, test/answer_view_test.dart.

### D-359 · 2026-12-14 · B3: precedent questions answered directly (the precedent route), behind the precedent gate
Area: L5 route and L6 orchestration, L4 generation (ANSWER-COMPOSITION stage 1; ANSWER-LAYER-PLAN B3; follows D-170, D-174) · Status: built; writer measurement on precedent dev to follow
- **Decision:**
  - **Route (never a model):** precedent when the statute search's source veto names a court's decision, case law,
    precedents or a law report (`refer_to`, D-170), when the question names a case by number ("Civil Appeal No.
    415 of 2018", "Crl. Appeal 138/2024", "Crl. Misc. Appl. No. S-424 of 2025"), or asks for "judgments on / case
    law on / rulings under …"; otherwise law first with judgments joined by the situation gate (D-355).
  - **Evidence:** on the precedent route the judgments come from `context_for(gate=True)`: the forum veto, then the
    precedent gate (D-174, gpu profile, OOF precision 1.0 on dev, provisional). Law that passed its own gate stands
    beside them (`from_grounding` with the gated items); if the law gate abstained, `from_precedent` builds a packet
    of the judgments alone. Both gates abstaining is an abstention that shows the precedent note, the courts and
    years searched and the nearest judgments apart, as research leads (INV-2).
  - **Writing and checking a judgments-only packet:** the prompt compiles `pj1` instead of j2 (no rule block; a
    short answer about "the judgments found"; each judgment's facts then its decision; differing judgments shown
    each in its own claim). T4 requires a verified short answer and a verified interpretation instead of a rule.
    T1's applies check (D-282) steps aside only here (ANSWER-COMPOSITION stage 7, applies (a): "or is a
    precedent-route answer"); every other T1 check, T0 (a rule still cites provisions only) and the register stand.
    A law packet compiles and is checked exactly as before.
- **Measured (regex only, every golden case):** of the 500 law cases none answerable is routed (the 9 routed are the
  existing "what did the court decide" abstentions); of the precedent sets, 19 of 19 case lookups and 15 of 15
  "judgments on" questions route (the first grammar caught 11 of 19; the misses were "CP 5364/2024", "W.P. No.
  2155/2026", "F.A.B No. 02-D/2023", "Crl. Appeal 138/2024", numbers without "No."). Issue questions stay on the law
  route (B1). The writer on precedent-route packets is measured on precedent dev on Kaggle next (8B GPU models only).
- **Why:** D-353; ANSWER-COMPOSITION stage 1 had the route and the gate but no answer path.
- **Where:** nizam/domain/precedent/route.py; nizam/api/answers.py (`gated_precedent`, the route in
  `answer_events`, `precedent_out` leads); nizam/generation/packet.py (`judgments_only`, `from_precedent`), prompt.py
  (`PRECEDENT_ONLY_SECTION`, pj1), t1.py, t4.py (`PRECEDENT_REQUIRED_BLOCKS`); app answer_view.dart (`_leads`);
  tests/test_generation_d359_precedent_only.py (7), tests/test_answers_route.py (19).

### D-358 · 2026-12-14 · C2: the answer's steps streamed (found, precedent, answer); the app drops its second search
Area: L6 API (docs/07 §B2) and L7 client (docs/08, docs/13 waiting states); follows ANSWER-LAYER-PLAN C2 · Status: built
- **Decision:** `POST /v1/answers/stream` (text/event-stream) sends the answer's steps as they happen: `scope`; `found`
  once the gate passes (the governing units in bundle order, each with its citation, heading, Parts and Chapters, law,
  jurisdiction, status and currency and a 280-character snippet of the record text); `precedent` once the judgment
  search ends (outcome, note, courts and years searched, judgments kept); `answer` last, the checked outcome exactly
  as `/v1/answers` returns it. Both routes run one generator (`answer_events`), so they cannot drift. Nothing the
  writer produced is sent before T0-T4 pass it; a reply that fails sends no blocks. A writer that is not connected is
  a 503 before the stream opens; a fault after it opens is an `error` event with no text. An abstention or a cached
  reply is the single `answer` event.
- **App:** the chat reads the stream (`LibraryRepository.answerStream`, `lib/data/sse.dart`) and no longer calls
  `/v1/search` beside `/v1/answers`, which ran the 8B reranker twice per question and showed results that were not
  the answer's own. The waiting line says what each step found ("3 sections passed the check; no judgment applies
  them to a situation like this. Writing the answer…"); the found sections show their Parts and Chapters and, when
  not in force and current, their recorded standing. A server without the stream route is asked the plain way.
- **Why:** the owner saw one long wait; docs/13 asks that what was found be shown, and C2 that unverified text never
  be. The second search doubled the reranker's GPU time on every question.
- **Not done (E1):** the writer's time itself (prefix cache, KV q8_0, parallel judge calls) is measured on Kaggle in
  its own slice; the stream shortens the time to the first useful screen, not the time to the answer.
- **Where:** nizam/api/answers.py (`answer_events`, `found_out`, `sse`, the two routes); tests/test_answers_stream.py
  (8); apps/mobile/lib/data/sse.dart, library_repository.dart (`answerStream`), presentation/chat.dart
  (`progressLine`, `FoundRow`); test/answer_stream_test.dart (7).

### D-357 · 2026-12-14 · The app's answer: citations in the sentence, judgments under their case, every source's standing, the quoted words highlighted (A4a, A5, A6, C4)
Area: L6 API and L7 client (docs/13 answer anatomy and provenance; ANSWER-LAYER-PLAN A4a, A5, A6, C4) · Status: built
- **Decision:**
  - **C4:** each provision citation carries `law` = the record's status, currency and its reason, commencement,
    jurisdiction, from-when its text is known and the answer's date (`law_status`, from the packet's record facts at
    `as_of`, INV-5). The app's source row says "In force on <date> (as recorded)" or, for anything else, the recorded
    status with "check its standing before relying on it". Golden dev has 11 packet items lapsed or not current.
  - **A4a (no model change):** the app names a claim's law in the sentence, " (Punjab Rented Premises Act, 2009, s.
    7)", once per run of claims citing the same source; markers otherwise.
  - **A5:** judgment claims are grouped under their case: parties or case number, citation, bench, outcome as
    recorded, the court's standing for the reader's courts (`authority`, from the recorded rules), "decided on an
    earlier text" (D-285), later history, the provisions and cases it cites (first five, then "and N more"). A
    precedent note and the courts and years searched are shown when no judgment joined.
  - **A6:** a source tap opens the provision with each quoted span highlighted (`/provision/<id>?quote=…`, matched
    across whitespace and the printed-dash form; a quote under 3 characters marks nothing) or the judgment at its
    paragraph.
- **Why:** the owner asked that answers name the law, the section, its Chapter and the case as general assistants
  do; docs/13 asks for the matched span highlighted two taps from a claim and status above what it qualifies.
- **Where:** nizam/api/answers.py (`citation_out`, `law_status`, `judgment_facts`); apps/mobile/lib/presentation/
  answer_view.dart, statute_text.dart (`quoteRanges`, `markedSpans`), reader.dart, main.dart;
  test/answer_view_test.dart (5), test/statute_text_test.dart (+3).

### D-356 · 2026-12-14 · A2 + A3: the judgment card and what the court relied on, from records only
Area: L2 storage read and L6 API (ANSWER-LAYER-PLAN A2, A3; PRECEDENT-MODEL) · Status: built
- **Decision:** `JudgmentRead.cards(ids, as_of)` returns, per cited judgment, only what columns hold: court, case and
  case type, parties as displayed (withheld names respected), dates as shown (an undated judgment says so, D-124),
  bench as printed, outcome (disposition) and its printed words, neutral citation, reporter citations held, the
  provisions it cites (`statutes_cited`, each with its status now and mentions) and the cases it cites (as printed,
  with the held judgment where resolved, up to 12), and verified later history. No card for a judgment decided after
  `as_of`. `/v1/answers` attaches each card beside its citation; a card that cannot be read leaves the record
  citation alone. The model writes none of it.
- **Coverage, measured over the 64,273 released judgments** (a field is shown only where held): outcome 48,689
  (76%), parties as displayed 24,527 (38%), reporter citation 11,978 (19%), bench 7,016 (11%), neutral citation 0.
  Three cards read in 679 ms.
- **Why:** a judgment citation rendered court, case, date and paragraph only, though the records hold much more.
- **Where:** nizam/storage/judgment_read.py (`cards`); nizam/api/answers.py (`judgment_cards`, `attach_cards`);
  tests/test_judgment_cards_db.py (4).

### D-355 · 2026-12-14 · B1: judgments join live answers through the precedent context and the situation gate
Area: L5 precedent and L6 orchestration (ANSWER-COMPOSITION §9.3; ANSWER-LAYER-PLAN B1; follows D-173, D-282, D-284) · Status: built; golden-dev measurement running
- **Decision:** after `retrieve()` passes, `/v1/answers` asks L5 (`precedent_for`): the precedent context seeded by
  the law's units (`context_for(gate=False, **seed_from(law))`, the reader's area as the forum), then the situation
  gate (D-284) with the writer's **base** model as judge (no adapter, as calibrated; `judge()`), then
  `packet_items` into `from_grounding(ctx, extra_items, precedent_coverage)`; the applies check (D-282) runs after
  generation as before. A precedent abstention is never an answer abstention: the answer goes on and says what was
  searched. Any fault in L5 is outcome `unavailable` (the law answer stands; that reply is not cached).
  `NIZAM_ANSWER_PRECEDENT=off` turns it off and is in the pipeline key. The judgment search's candidates, labels and
  kept judgments go into the INV-3 record beside the law's.
- **Measuring (8B GPU models only, owner):** golden dev through `tools/kaggle/precedent_e2e.py`; the situation judge
  is replayed from stored labels and the candidates without one are labelled on Kaggle by the base arm in the same
  session (`--more-labels`; the kernel's per-prompt `arms` and `max_tokens`). Results in the next entry.
- **Why:** D-353 found the route never put a judgment in the packet, though every piece existed.
- **Where:** nizam/api/answers.py (`judge`, `precedent_for`, `PRECEDENT_NOTE`, `precedent_out`); tools/kaggle/
  precedent_e2e.py (`ReplayJudge.unlabelled`, `--more-labels`), gen_smoke_kernel.py (per-prompt arms and
  max_tokens); tests/test_answers_precedent.py (9), tests/test_answers_api.py.

### D-354 · 2026-12-14 · A1: a provision's Chapter and Part in the packet, the prompt and the citation, when the record names them
Area: L4 generation (docs/05 §3 packet; ANSWER-LAYER-PLAN A1; the D-349 open question) and L1 corpus finding · Status: built; golden-dev measurement running
- **Decision:** each provision item carries its divisions from `Evidence.divisions` (`PacketItem.divisions`, in the
  digest and the record only when present). The prompt shows them under the head line ("In: Chapter II (CREATION
  OF TENANCY)"); the rendered citation and the API carry them (`citations[h].divisions`). **Only a division whose
  record has both a label and a heading is shown**; a bare "Chapter XXII" says nothing a reader can use and may be
  the wrong one. The policy is unchanged (policy/10: the writer never writes a Part or Chapter number).
- **Found:** 7,760 of 21,476 active Part and Chapter records have no heading (36%). The CrPC record has no Chapter
  XXII-A node: ss. 265A-265N sit under a headless Chapter XXII (summary trials, ss. 260-265), and the XXII-A heading
  appears nowhere, so S6-P06 still gets no Chapter cue. That is an L1 repair (the division tree), recorded open.
- **On golden dev:** the rebuilt packets pass 268 and abstain 37 as on 12 Dec; 187 of 268 prompts carry Chapter or
  Part lines (1,202 lines). Measured as a paired run on the same packets with and without the lines (8B retrieval
  replayed, shipped writer on Kaggle); results in the next entry.
- **Where:** nizam/generation/packet.py (`_divisions`, `division_name(s)`), prompt.py, render.py;
  tests/test_generation_d354_divisions.py (8).

### D-353 · 2026-12-14 · Owner: no adversarial check; the answer-layer plan (judgments in live answers, Chapter names, full case citations from records)
Area: owner ruling; L4 generation (docs/05 §5, §13 G3; ANSWER-COMPOSITION stage 6) and the answer layer's plan · Status: standing (ruling); plan proposed
- **Decision (owner, 14 Dec):** the strict tier T3, a second model call that tries to refute risk-tagged claims
  (docs/05 §5 and G3; ANSWER-COMPOSITION stage 6, "authority, conflict, liberty, custody and limitation also go to
  T3"), is not built. Verification is T0, the renderer, T1 with the applies check (D-282) and T4; a meaning check
  (T2 or a support labeller) may be added only on narrow claim kinds and only after a precision measurement on dev.
- **Found while planning (read in the code):**
  - `/v1/answers` never puts a judgment in the packet: `from_grounding(ctx)` is called with no `extra_items`. The
    precedent context (D-173), the situation gate (D-284), judgment items with facts and holding (D-280, D-285), the
    applies check (D-282) and 211 law + judgment training examples (D-300) all exist; the live route does not use
    them. This is why the owner has not seen a case in an answer.
  - Retrieval computes each unit's Parts and Chapters (`Evidence.divisions`, assembly), but `from_grounding` drops
    them, so neither the writer nor the citation names the Chapter: the cause of the D-349 open question.
  - A judgment citation renders "court, case, decided, para" only, though the records hold parties as displayed,
    bench, disposition, neutral and reporter citations, later history and the provisions and cases it cites.
- **Plan (proposed):** `docs/ANSWER-LAYER-PLAN.md`: A1 Chapter and Part in the packet and the citation; B1 the
  precedent context wired into `/v1/answers` behind the situation gate; A2–A3 the judgment card and "the court relied
  on", from records; A4 citations in the sentence (renderer prose forms now, reference tokens with the next
  fine-tune); then the app's answer, follow-ups, progress, the research trail, precedent questions, and docs/05 G4's
  explainers and stored answers. Each slice is measured on golden dev before the next.
- **Why:** the owner's ruling; the owner asked for answers that name the law, the section, its Chapter and the case
  (court, judges, what was held, what it relied on), as general assistants cite their sources.
- **Where:** this entry; docs/ANSWER-LAYER-PLAN.md; notes in docs/05 §13 and ANSWER-COMPOSITION stage 6.

### D-352 · 2026-12-13 · The open items of D-350/D-351 closed: 56 statutory repeals recorded (ITO 1979 among them, 44 laws no longer served as current); T1/4 closes the definitions-formula negation, the footnote number and the reader's own measure
Area: L1 corpus (repeal recorder; docs/02 §6, INV-5; follows D-066, D-103, D-188) and L4 generation (T1; docs/05 §7; follows D-349, D-351) · Status: built
- **Why:** the owner asked to close everything left open except production hosting. Open after D-351:
  - the Income-Tax Ordinance, 1979 served as in force although repealed (D-350, open questions);
  - T1's negation check reads words, so a "not" anywhere in the cited items let S1-C06's "a marriage at sixteen … is
    not allowed" stand on two definitions sections (D-350);
  - a footnote number ("7[") still counted as a number the law states (D-351, known limit).
- **1. Repeals made by a continued Ordinance (`record_statutory_repeals.py`, `nizam.statutory_repeal_text/2`).**
  - **Cause.** The recorder took repeal clauses from Acts only: "an Ordinance's repeal can lapse with it: not settled
    here". The Income Tax Ordinance, 2001 is an Ordinance. Its s. 238 ("The Income Tax Ordinance, 1979 (XXXI of 1979),
    shall stand repealed", read from the clean consolidated text; the as-made OCR reads "lncome … shal") was skipped.
  - **The rule, from the Constitution as held.**
    - Art. 270AA(2) continues the laws "made between the twelfth day of October, one thousand nine hundred and
      ninety-nine and the thirty-first day of December, two thousand and three (both days inclusive) and still in force"
      "until altered, repealed or amended by the competent authority".
    - Art. 270A(3) continues those "in force immediately before" its commencement (1985).
    - Such an Ordinance is permanent law, so its repeal clause stands as an Act's does.
    - The windows are `record_status.protected_reason`'s, the lapse test's own (D-115), so the two tools cannot
      disagree on which Ordinance is permanent. With no date established, the years 2000–2003 and 1978–1985 count; 1999
      and 1977 do not.
    - Only federal and provincial Ordinances count: the AJK and GB constitutions are not Pakistan's. An Ordinance
      recorded as lapsed does not count.
    - An Ordinance later repealed itself still repealed: General Clauses Act, 1897, s. 6(a), a repeal does not "revive
      anything not in force or existing at the time at which the repeal takes effect".
  - **A qualifier the recorder missed:** "as applicable to" and "in relation to" between the title and the verb
    confine a repeal. "The Sind Courts Act, 1926, as applicable to Karachi … are hereby repealed" (Civil Courts
    (Amendment) Ordinance, 1981) was about to repeal the whole 1926 Act.
  - **39 rows.** Each was read against its clause; four were read in full (the Karachi Water Management Board,
    Sindh Irrigation and Drainage Authority, Dorab Patel institute and Sind Public Service Commission clauses). Among them:
    - ITO 1979;
    - the Industrial Relations Ordinance, 1969 and the National Registration Act, 1973;
    - the University Grants Commission Act, 1974 and the Estate Duty Act, 1950 (Finance Ordinance, 1982);
    - the Contempt of Court Act, 1976 and the Natural Gas Regulatory Authority Ordinance, 2000;
    - the Punjab and federal Boilers Acts, 1923, and the Insurance Act, 1938.
- **2. One title spelt two ways (`near_hits`).**
  - The 529 clauses that matched no held law were swept for near spellings. Most were our catalogue's own
    misspellings: "COSTAL DEVELOPMENT AUTHORITY ORDINANCE", "BADIN DEVELOPENT …", "GRANT OF PROPRIETORY RIGHTS",
    "Agriculture" for "Agricultural", "WILD LIFE" and "DADA BHOY" split, "Karachi Water Sewerage Board" with no "and".
  - A third matching tier is used only when the exact title and the plural fold (D-103) find nothing. It compares
    titles without small words, spaces or the repealer's own place name in front, and requires all of:
    - the same place and year;
    - the kind the clause names;
    - a similarity of at least 0.95;
    - one law alone at the best similarity.
  - **17 rows**, each read. Among them:
    - the KP Land Tax and Agricultural Income Tax Ordinance, 2000;
    - the Karachi Water and Sewerage Board Act, 1996 (repealed by the 2023 Corporation Act);
    - the NED University Ordinance, 1977 and the Sind Wild Life Protection Ordinance, 1972;
    - the Sindh Explosives Act, 2019.
- **Applied** through the 4a3 status chain and `refresh_serving` (post_replay_sequence; never by hand):
  - 56 new rows, 55 laws.
  - Released laws: **8,726 → 8,682 current, 1,404 → 1,455 not current, 679 → 672 historical**.
  - The repeals take a printed commencement date where there is one. The rest are `repealed_date_not_established`
    and are served until the repealing law's year begins (0088). ITO 2001 commences by notification (s. 1(3)), not
    held, so ITO 1979 is not served from 2001-01-01; at today's date the view returns none of it.
  - Audit 59/59.
  - No golden case's gold evidence lies in a law repealed here.
  - The 11 standing rows the recorder does not reproduce were already not reproduced before this change; they come
    from older rules and stand.
- **3. T1/4 (`nizam.t1/4`).**
  1. **S1-C06's negation.** Neither cited definitions section says such a marriage is not allowed. Two source words
     satisfied the check: the definitions formula "unless there is anything repugnant in the subject or context", and
     "No." in "(No. V of 1898)". Both are set aside on the source side before the negation and "only" tests, along with
     "unless the context otherwise requires" and "if there is nothing repugnant …". "Unless a different intention
     appears" stays: it is law (Sale of Goods Act; GCA s. 6).
  2. **A footnote number is no number the law states.** The source's quantities are now read from its marker-free
     text alone, no longer also as printed.
  3. **The reader's own measure (generalises D-349's ages).** S5-C09 and S5-U02 ("an oral lease for three years does
     not meet that requirement") had stood only on s. 107's footnote "3[". A quantity the claim states and the law
     does not is accepted only when all hold:
     - the question states the same value and unit;
     - it is not an age (D-349 keeps those);
     - the claim also states a quantity of that unit that the cited law holds (the law's "a term exceeding one year").
     An Urdu or Roman Urdu question's measure is read too ("تین سال", "teen saal", "pachas hazar rupay"), but only as
     a number directly followed by a unit word, so "do" alone means nothing.
  - **Measured before shipping**, by re-running `check()` on all 7,737 claims of the stored replies (both splits,
    policies 8–10): one claim newly refused, S1-C06 C1, rightly.
  - Newly accepted, each read and faithful:
    - S5-U04: twenty-five years of enjoyment against the law's twenty;
    - S7-U01: five years' absence against the law's four;
    - S4-C19: fifty thousand rupees against the law's one hundred thousand.
  - S10-C17's "16-year-old" stays refused: it is an age, and the claim does not state the law's age it is measured
    against (D-349).
- **Rejected after measuring: a negation must share its clause's words with a source negation.**
  - Of 519 passing negation claims of the shipped writer, it would refuse 27. On reading, most were faithful: S3-C05
    "a nikah registrar shall not register …", S8-C18 "a person on deputation … is not a civil servant", S9-C04 "No
    person … shall engage in private money lending".
  - Words cannot tell those from S1-C06. Whether a negation means what its source means is the semantic tier's (T2, D-196;
    off by default since D-201), which is the remaining limit.
- **Measured (full grader, stored replies, T1/4):**

  | | before (T1/3) | T1/4 | changed |
  |---|---|---|---|
  | Golden dev, shipped writer (policy/10) | 247 | **248** | + S5-U04 |
  | Golden dev, policy/8 tuned / base | 242 / 234 | 242 / 236 | − S1-C06; + S5-U04 (both), S7-U01 (base) |
  | Golden test, policy/8 tuned / base | 145 / 150 | **144** / 150 | − S9-X02, S2-P09; + S4-C19 |

  - The two test answers lost cite the Income-Tax Ordinance, 1979 (ss. 41, 43, 45 and s. 130). The renderer now
    finds those units not operative (CITATION_DRIFT) and drops the claims. That is the repeal working, not a check
    refusing a faithful claim.
- **Versioning (INV-3):** the record names `t1="nizam.t1/4"`. The answer cache key hashes the generation code, and
  the corpus write counter changed with the repeals, so cached answers are recomputed.
- Where:
  - code: `tools/record_statutory_repeals.py` (`continued_ordinance`, `near_hits`, QUALIFIER), `nizam/generation/t1.py`
    (`_CONTEXT_FORMULA`, `_urdu_quantities`, the reader-measure rule), `nizam/generation/record.py`;
  - tests: `tests/test_statutory_repeal.py`, `tests/test_generation_d352_checks.py`;
  - generated docs: `docs/law-register/`, `docs/DATABASE-STATE.md`, `docs/PENDING-REGISTER.md`;
  - re-grades: `/mnt/e/nizam-data/finetune/golddev-cmp/{d352-*,p10-t14-*}` and `goldtest-cmp/d352-*`.

### D-351 · 2026-12-13 · The writer's prompt names its measured mistakes (policy/10), and two more T1 false refusals fixed (T1/3); golden dev 247 of 268, level with policy/8
Area: L4 generation (prompt, T1; docs/05 §4, §7; follows D-269, D-306, D-349, D-350) · Status: built, shipped
- **Why:** after D-350, 26 golden dev answers of the shipped writer failed, mostly on the writer's own mistakes. The
  owner asked for rules so the writer does not hallucinate. Rules in a prompt cannot make that impossible; the checks
  do that, and refuse what slips through. What a prompt can do is make the mistakes rarer, so fewer answers are lost.
  It is measured as one: the same stored packets, generated afresh by the shipped writer (tuned arm only, 4-bit, two
  Kaggle 2×T4 sessions), graded by the same checks, paired question by question with policy/8's replies.
- **Policy/9** names five mistakes golden dev showed, with what to write instead:
  - a provision quoted from memory (India's CrPC s. 417(4) quoted for Pakistan's);
  - a quote "corrected" ("ensure" for "ensuring", "includes" for "include", a word left out of the run);
  - a "does not" no item states (it goes in coverage_limit);
  - the reader's number applied without the law's ("a child is a person under eighteen, so a twelve-year-old …");
  - a long missing_facts question.
  It also adds two lines to the reply's last check.
  - **Measured:** 246 of 268 against 242 (12 lost, 16 gained, McNemar p 0.57). Claims dropped by the checks: 94
    against 94.
  - Made-up quantities fell (8 → 3), and so did unsupported duties (17 → 12) and wrong law names (4 → 1).
  - **But unsupported "only" doubled (8 → 16).** The cause is in the prompt itself. Policy/8's rule told the writer to
    write a condition as "the provision applies only if the applicant is a citizen", and "after giving notice" as
    "only after giving notice". T1 has refused exactly that since D-306: a condition the law lists is sufficient, not
    the only one, unless the law says "only", "unless", "except" or "no person shall". Policy/9's checklist line
    named "only" without resolving the contradiction.
- **Policy/10 (shipped)** is policy/9 with the contradiction removed:
  - a listed condition is written "requires", never "only if";
  - "after giving three days' notice" stays as printed;
  - the last check allows "only" where an item says "only", "unless", "except", "save" or "no … shall".
  - A test asserts the prompt never teaches "applies only if" again.
- **T1/3: two false refusals found reading policy/10's failures claim by claim** (`nizam.t1/3`):
  1. **A law's own title is not the claim's assertion.** "Under the Prohibition of Interest on Private Loans Act,
     every obligation … stands extinguished" was refused as a negation: `prohibit\w*` matched the title.
     - A title that a cited item's label holds is set aside before the duty, permission, negation and "only" tests.
     - A title no cited item holds stays, and is T1_LAWNAME's to judge.
     - Quantities and places still read the claim whole (D-349 already reads a place in a title from the labels).
  2. **A number the record prints round an amendment marker.** ITO 2001 s. 82 reads "one hundred and
     1[eighty-three] days", so "183 days" was refused.
     - The source's numbers are now also read with its markers set aside (a one- or two-digit footnote number glued to
       "[", and "]").
     - This is read beside the printed text, never instead of it, so the fix only accepts more.
     - Known limit, not tightened: a footnote number ("7[") still counts as a number the source prints, as before.
  - Re-grading every stored reply with T1/3 refused no answer that verified before. Newly passing: dev base S1-P10,
    test tuned S9-R03, policy/9 S9-C03, policy/10 S1-P10, S9-C03 and S9-C15. Each was read; each was refused only
    by the title or the marker.
- **Measured (golden dev, 268, T1/3 throughout, shipped writer):**

  | | policy/8 (D-350 replies) | policy/9 | **policy/10** |
  |---|---|---|---|
  | Verified | 242 | 247 | **247** |
  | Clean (no claim dropped) | 180 | — | **191** |
  | Answer incomplete | 14 | — | 15 |
  | Refused by T0 (whole reply) | 12 | — | **6** |
  | Claims shown / dropped | 1,681 / 91 | — | **1,724 / 87** |

  - Policy/10 against policy/8: 12 lost, 17 gained, McNemar p 0.46. So the prompt is **level, not shown better**.
  - Policy/10 ships because it measures no worse, refuses half as many whole replies, shows the most claims, and
    no longer contradicts its own checks. Policy/9 is level with it (247 against 247, p 1.0) but keeps the
    contradiction.
  - The 12 answers it lost are the writer's own quote errors, which the checks rightly refused. Examples: "where"
    for the law's "When", two places joined in one quote, words quoted under another item's handle, a hedge "may be
    responsible", "three main rights" counted. These are sampling churn, not answers the policy caused to fail.
  - Answers took longer (median 73 s against 61 s), but not because of the policy. The replies are no longer (median
    806 against 822 output tokens) and the prompt is 2.6% longer. The server's per-request generation rate differed
    (16.4 against 29.7 tokens/s).
- **Golden test** was not generated again: it is spent for this writer (D-348), and dev decides. Policy/8's replies
  re-graded with T1/3 verify 145 of 175 (was 144); the base model's 150 is unchanged.
- **Versioning (INV-3):** the record names `policy="nizam.policy/10"` and `t1="nizam.t1/3"`. The answer cache key
  hashes the generation code, so cached answers are recomputed.
- Where: `nizam/generation/prompt.py`, `t1.py`, `record.py`; `tests/test_generation_p1.py`,
  `tests/test_generation_d351_checks.py`. Runs and re-grades are in `/mnt/e/nizam-data/finetune/golddev-cmp/`:
  `p9-*`, `p10-*` (Kaggle replies), `d351-*`, `p9-t13-*`, `p10-t13-*` (T1/3 re-grades), and `goldtest-cmp/d351-*`.

### D-350 · 2026-12-13 · Statutory precedence disclosed from the link record; four more false rejections fixed; the shipped writer verifies 242 of 268 on golden dev (was 224) and 144 of 175 on golden test (was 133)
Area: L4 generation (T0, renderer, T1, T4; docs/05 §3.1, §7; follows D-200, D-204, D-225, D-306, D-349) and L6/L7 (the answer's conflicts) · Status: built
- **Why now:** after D-349 the shipped writer still failed 44 of 268 golden dev answers. All 44 were read against
  their law. About half were the checks', not the writer's.
- **The five changes:**
  1. **Statutory precedence is disclosed from the record (T4, `nizam.t4/2`).**
     - Before, two cited units linked "subject to" or "notwithstanding" refused the whole answer unless the writer
       wrote a verified conflict block. The writer skipped it in 7 dev answers, although the policy asks for it.
     - Now T4 always discloses the link as a `ResolvedConflict` (docs/05 §3.1 already lists `conflicts:
       ResolvedConflict[]` in the verified answer; ANSWER-COMPOSITION routes conflict to deterministic findings).
     - Its text is a fixed, versioned sentence (`nizam.conflict_note/1`) filled with the two records' citation
       labels: "X is subject to Y: where the two differ, Y prevails" / "X applies notwithstanding Y: …". With it go
       the record's own clause that names the other unit (`words`; given only when exactly one clause does), so its
       scope shows: CrPC s. 167 overrides ss. 60–61 only "where the accused … is a female".
     - The model writes none of it (INV-1). A verified conflict block the writer wrote is kept beside it; an edge kind
       without its own reviewed sentence raises rather than gets a guessed one.
     - `/v1/answers` returns each one (prevails, over, kind, said_by, text, words, by_writer). Until now it returned
       each conflict's dict **keys**, never its units: a defect fixed here. The app shows them under "Where the laws
       pull different ways", with numbered markers to both sections.
  2. **A short quote beside a full one (T0, `nizam.t0/2`).** A quote under three words ("Three years", "Dower",
     "Maintenance.", "shall not") is accepted when the same claim also quotes three or more words that are found, and
     it is found itself and holds a word of three letters. Alone it is still refused (D-200), and "No. " always is.
     The Limitation Act and Family Courts Act schedules are tables whose cells are one or two words.
  3. **Quotes found past the record's own glitches (T0).**
     - Low and reversed quotation marks („B‟, Passports Rules 2021 s. 22) are marks, like the others.
     - A last pass locates a quote on letters and digits alone: words the extraction ran together
       ("attendanceof", "himon", AJK harassment Act s. 5), "have.been" (Hindu Marriage Act s. 15), a line-break
       hyphen inside a word ("al- though", Contract Act s. 148), a footnote number glued to a word ("by order2 make",
       Foreigners Act s. 3; record side only, a quote's own number always counts).
     - Kept: a point or comma between digits ("5.00" is never "500"), a hyphen is still a hyphen (D-225), at least
       twelve letters, and the words must start and end where the record's do. The span is the record's own text.
  4. **The reader's age written "at sixteen" / "aged sixteen" (T1).** D-349's other conditions all still hold. On
     golden dev it corrects the reason in S1-C06, whose quantity was a false rejection.
  5. **A cut-off missing-fact question is dropped, not the answer (T0, renderer `nizam.render/2`).** A question to the
     reader states no law. The renderer drops one cut at its 200-character limit with a recorded verdict
     (`QUESTION_CUT_OFF`, INV-3). A claim cut at its limit still refuses the whole reply (D-306): it can lose a
     condition.
- **Measured: the same stored replies, only the checks changed:**

  | | Before (D-349) | After (D-350) |
  |---|---|---|
  | Golden dev, shipped writer verified | 224 / 268 (83.6%) | **242 / 268 (90.3%)** |
  | Golden dev, answer incomplete | 20 | 14 |
  | Golden dev, base verified | 210 | 233 |
  | Golden test, shipped writer verified | 133 / 175 (76.0%) | **144 / 175 (82.3%)** |
  | Golden test, answer incomplete | 28 | 21 |
  | Golden test, base verified | 140 | 150 |

  - No answer that verified before is refused now.
  - Every newly passing answer was read (41 on dev, 21 on test, both writers): each precedence note against the
    clause that states it, each short quote and each quote found past a glitch against the record.
  - **What the reading found besides:**
    - S1-C06 passes with "a marriage at sixteen … is not allowed", citing two definition sections. The law is right,
      but T1's negation check is lexical: a "not" elsewhere in the cited items satisfied it. An existing limit of T1,
      not changed here.
    - **The Income-Tax Ordinance, 1979 is marked in force and served** (golden test S9-X02 was answered from it).
      The corpus's own Income Tax Ordinance, 2001, s. 238 reads "The lncome Tax Ordinance, 1979 … shall stand
      repealed on the date this Ordinance comes into force". The repeal recorder missed it, probably because the OCR
      reads "lncome". This is an L1 currency defect (INV-5) and is open below.
- **Left for the writer (not the checks):** 26 dev answers still fail. Examples:
  - a quote changed ("ensuring" → "ensure");
  - a quote of a provision the item does not hold (India's CrPC s. 417(4) quoted for Pakistan's s. 417);
  - "does not" claims no item states;
  - the reader's number without the law's;
  - "chapter XVI" written out.
  D-351 adds policy rules for these and measures them.
- **Versioning (INV-3):**
  - the record names `t0="nizam.t0/2"`, `render="nizam.render/2"`, `t4="nizam.t4/2"`;
  - `replay()` reports `t0_version` and `render_version` as it does `t1_version`;
  - the answer cache key hashes the generation code;
  - the summary key keeps its versions, because every change relaxes a false rejection and adds none.
- Where: `nizam/generation/t0.py`, `t1.py`, `t4.py`, `render.py`, `record.py`, `generate.py`; `nizam/api/answers.py`;
  `apps/mobile/lib/presentation/answer_view.dart`; `tests/test_generation_d350_checks.py`,
  `tests/test_generation_g2_t4.py`; re-grades in `/mnt/e/nizam-data/finetune/golddev-cmp/d350-*` and
  `goldtest-cmp/d350-*`.

### D-349 · 2026-12-13 · T1/2: eight false rejections fixed, read claim by claim; the shipped writer verifies 224 of 268 on golden dev (was 209) and 133 of 175 on golden test (was 126)
Area: L4 generation (T1, docs/05 §7; follows D-204, D-225, D-306, D-307, D-316) · Status: built
- **Why now:** after D-348 the largest refusal was "answer incomplete": 35 of 175 test answers and 35 of 268 dev
  answers. Most lost their one required claim, usually the short answer, to T1. A reader then gets nothing although
  the law was found.
- **How it was decided:**
  - every claim whose rejection made a golden dev answer incomplete (69, both writers) was read against the words it
    was checked on;
  - a rule changed only where that reading showed a faithful claim refused;
  - every rule has a test with the claim it wrongly refused and a wrong claim it must still refuse;
  - golden test was re-graded once afterwards and every newly passing claim there was read too.
  - **No retry and no repair prompt.** docs/05 rules both out (D-225), so the fix is in the checks, not the writer.
- **The eight fixes** (`nizam/generation/t1.py`):
  1. **A power granted without "may" supports a permission:** "shall be exercisable", "shall have jurisdiction" (not
     "shall not have"), and "Nothing … shall be deemed to prevent X from …". These support "can be exercised",
     "can be filed in" and "may acquit".
  2. **"No person … may discriminate" is a prohibition.** The negation check reads it, so its source needs a
     negation. It no longer reaches across "and", "but" or "while".
  3. **A permission bounded by "only" restates a ban with its exception:** "can stay only with the manager's
     permission" from "shall not stay … without prior permission".
  4. **A Limitation Act article supports "must be filed within" its period**, from that Act only. The period itself
     is still checked.
  5. **The reader's own age:**
     - a claim may apply the law to the reader's age ("a 17-year-old falls below eighteen");
     - only in the form "N years old", only when the question gives that age, and only beside an age the law states
       ("under the age of eighteen years");
     - a term of punishment is not an age: in golden test S10-C17 the claim's only number besides the age was
       "two years", so it stays refused.
  6. **"Only if" may restate a proviso the claim itself quotes** ("provided that the transferee … has acted in good
     faith"). And "No direction … shall be made until …" counts as exclusive.
  7. **Islamabad's law is federal law.**
     - ICT has no legislature (Art. 142(d)), and the corpus tags its Acts `fed`, so a claim naming Islamabad on
       federal sources is within them.
     - D-225's test is moved to a provincial source: "Islamabad" without its name, on a federal source, was the false
       rejection itself.
  8. **The condition check reads the quote's own sentence, not the next one:**
     - a quote ending in its own full stop ends the sentence there. Art. 10(3) was refused for Art. 10(4)'s
       "except", in seven answers;
     - the sentence always holds the whole quote, so the quote's own "except under a licence" is the quote's. A
       first version broke this; caught by re-grading, fixed before measuring;
     - "except" and "save" are whole words: the heading "Exception —" (PPC s. 494) and "General Exceptions" are not
       conditions;
     - "Save/Except as otherwise provided in this Chapter/Act/…" is boilerplate, as D-307 found "subject to the
       provisions of this Act" is. **"In this section" stays a condition:** it points at the section's own other
       sub-sections, such as the service-of-Pakistan exception in Elections Act s. 27(2);
     - "except as follows" introduces the list the quote is part of;
     - a claim saying "subject to … exceptions" keeps an "unless".
- **Kept as they were (the reading showed the rejection right):**
  - a confession's condition of admissibility turned into a duty;
  - "can complain" where the law only implies it;
  - "shall be admitted" turned into "may be admitted";
  - a dropped "except in the case of a vacation department";
  - "unless a contrary intention appears";
  - inferences no source states ("does not itself create a right to sue");
  - a negation inside an "if" clause. Allowing it would also pass "if X, a person shall Y" where the law says
    "if X, no person shall Y".
- **Measured: the same stored replies, only the checks changed** (base and tuned 4-bit, D-347):

  | | Before (T1/1) | After (T1/2) |
  |---|---|---|
  | Golden dev, shipped writer verified | 209 / 268 (78.0%) | **224 / 268 (83.6%)** |
  | Golden dev, answer incomplete | 35 | 20 |
  | Golden dev, base verified | 195 | 210 |
  | Golden test, shipped writer verified | 126 / 175 (72.0%) | **133 / 175 (76.0%)** |
  | Golden test, answer incomplete | 35 | 28 |
  | Golden test, base verified | 135 | 140 |

  - No answer that verified before is refused now. 59 claims pass on dev and 32 on test that did not; each was read
    against its source.
  - One wrong claim now passes T1 inside an answer that stays refused for another reason. In S6-P06 the writer says
    no provision gives a Court of Session the power to acquit, but CrPC s. 265K is that power. Its text says only
    "Nothing in this Chapter", and the packet does not carry which Chapter (XXII-A, trials before High Courts and
    Courts of Session). This is open: an item whose words refer to "this Chapter" should carry its Chapter heading.
- **Versioning (INV-3):**
  - the generation record names `t1="nizam.t1/2"`;
  - `replay()` reports `t1_version` when a record was made under another T1, so a changed verdict is explained;
  - the answer cache key hashes the generation code, so cached answers refresh;
  - the summary key keeps `t1/1`. Every change relaxes a false rejection and adds none, so the 63 stored summaries
    still hold what they passed.
- Where: `nizam/generation/t1.py`, `nizam/generation/record.py`; `tests/test_generation_d349_checks.py`,
  `tests/test_generation_g1_t1.py`; re-grades in `/mnt/e/nizam-data/finetune/golddev-cmp/t1v2-*` and
  `goldtest-cmp/t1v2-*`.

### D-348 · 2026-12-13 · Owner: the writer adapter stays shipped after the golden test
Area: L4 generation (ship decision; follows D-346, D-347) · Status: standing (owner)
- **Decision (owner, 13 Dec, chat: "keep the adapter shipped"):** `/v1/answers` keeps writing with the assembly-6
  adapter (D-346), with the golden test result (D-347) in view.
- **Why:** over both golden splits the tuned and base writers are level (335 against 330 verified of 443), and neither
  split's difference is significant. Withdrawing it would change nothing measurable.
- **Not changed:** judgment summaries and the courtroom stay on the base. The test split is spent for this adapter. A
  later writer or adapter is compared on a fresh split, or on golden dev with the lawyer-labelled oracle set.
- Where: docs/FINETUNE-QWEN4.md §7h.

### D-347 · 2026-12-13 · Golden test, run once for reporting: the fine-tuned writer 126 against the base 135 verified of 175 (no significant difference)
Area: L4 generation (evaluation; follows D-346; docs/10 frozen test split) · Status: recorded (reporting only)
- **What was run:**
  - all 195 golden-test cases, once, through the served GPU path: the 8B encoder and the 8B reranker in nf4 on Kaggle,
    replayed into the real `retrieve()` (`tools/kaggle/gpu_e2e.py --golden test`);
  - both arms answered from one llama-server, as for golden dev (D-345), and every reply was graded by T0, the
    renderer, T1 and T4;
  - the 175 prompts were split into two halves, each pushed privately to several Kaggle accounts. The first copy of
    each half to start was kept, and the copies still queued or running were deleted (owner, 12 Dec). Both halves
    ran on one account.
- **Gate:** passed 175, abstained on 20. That is 18 of the 21 abstain cases, and 2 of the 174 answerable.
- **Writer, base 4-bit against tuned 4-bit:**
  - **verified 135 → 126 (77.1% → 72.0%)**. By prompt, 25 went pass→fail and 16 fail→pass: exact McNemar p = 0.21;
  - clean 89 → 92 (21 against 24, p = 0.77). Claims rendered 1016/1110 → 1018/1105;
  - by stratum: citizen 57 → 50 of 76, professional 36 → 34 of 44, procedural 26 → 27 of 34, Urdu 15 → 14 of 18;
  - failure classes: answer incomplete 30 → 35 (no verified short-answer claim 11 → 17), support invalid 10 → 13,
    forbidden content 0 → 1. The forbidden reply (S1-P11) was refused by T0, so no reader sees it (INV-1 held);
  - median time per reply 65 → 62 s.
- **Reading:**
  - golden dev gave +14 (p = 0.08); golden test gives −9 (p = 0.21). Pooled over the 443 golden prompts, base
    330 and tuned 335 verified (51 fail→pass against 46 pass→fail);
  - **the adapter is not shown to be better or worse than the base on grounded answers.** The dev gain did not hold
    on the frozen test split. Neither difference is significant;
  - the test split was used once and not for tuning; nothing is changed on its result.
- **The ship (D-346) is not changed here.** It is the owner's ruling. If it is revisited, `NIZAM_WRITER_LORA=off`
  with `launch_live_qwen4.py --no-lora` returns `/v1/answers` to the base without a code change.
- Where: `/mnt/e/nizam-data/finetune/goldtest-cmp/` (packets, `kaggle-a`/`kaggle-b` results and `compare.json`);
  docs/FINETUNE-QWEN4.md §7h.

### D-346 · 2026-12-12 · The fine-tuned writer ships for grounded answers: golden dev verified 195 → 209 of 268; judgment summaries stay on the base
Area: L4 generation (ship decision; follows D-344, D-345; FINETUNE-PLAN §0.5) · Status: standing (owner)
- **Decision (owner, 12 Dec, chat: "yes ship it and run golden test"):**
  - `/v1/answers` writes with Qwen4-35B-A3B plus the assembly-6 adapter (`writer-lora-assembly6-step198.gguf`,
    sha256 25e15a17…47f2).
  - The live session holds the adapter unapplied (`--lora … --lora-init-without-apply`); the launcher checks the
    adapter's sha256 before the server starts. The writer turns it on per request by its id.
  - The adapter is pinned like the model: the server must list exactly that file (`GET /lora-adapters`), or the reply
    is `MODEL_NOT_PINNED`.
  - The model each reply records (INV-3) is `qwen4-35b-a3b-q4km+writer-lora-assembly6-step198.gguf@25e15a176a4a3a83`.
  - The courtroom's requests carry no adapter, so Nomosphere still answers from the base, unchanged.
  - **Judgment summaries stay on the base.** Only 27 held-out summaries were measured (18 → 20 verified). Moving them
    changes the summary pipeline key, so the 63 stored verified summaries would stop being served until they are
    regenerated. Summaries move when a summary comparison says so.
  - `NIZAM_WRITER_LORA=off` (with `launch_live_qwen4.py --no-lora`) serves the base; `FILE@SHA256` pins another adapter.
  - Golden test is run once, for reporting only (D-347).
- **Why — the measurements** (base 4-bit against tuned 4-bit, one llama-server, D-345; every reply graded by T0, the
  database renderer, T1 and T4):
  - **Round 1, held-out laws (62: 35 statute answers, 27 judgment summaries):**
    - verified 50 → 49, clean 40 → 39, claims rendered 473/487 → 475/490;
    - statute 32 → 29, summaries 18 → 20;
    - by prompt 8 pass→fail against 7 fail→pass: no effect either way. None of the 62 tuned replies equals its base
      reply (median similarity 0.65), so the adapter is active.
  - **Round 2, golden dev (deciding):**
    - all 305 dev cases through the served GPU path: the 8B encoder and the 8B reranker in nf4 run on Kaggle, replayed
      into the real `retrieve()` (`tools/kaggle/gpu_e2e.py --golden dev`, D-239). The space check gives cosine 1.0;
    - the gate passed 268 and abstained on 37: 27 of the 29 abstain cases, and 10 of the 276 answerable or conditional;
    - **verified 195 → 209 (72.8% → 78.0%)**, clean 129 → 143, claims rendered 1553/1690 → 1565/1689;
    - by prompt 35 fail→pass against 21 pass→fail: exact McNemar p = 0.08 (clean: 45 against 31, p = 0.14);
    - by stratum: citizen 89 → 97 of 121, procedural 30 → 35 of 43, Urdu 18 → 20 of 28, conditional 12 → 17 of 21,
      professional 57 → 56 of 74. Federal 142 → 153 of 199, KP 9 → 11, Sindh 9 → 10; Punjab, Balochistan, AJK and
      GB unchanged;
    - failure classes: answer incomplete 49 → 35, support invalid 24 → 23, forbidden content 0 → **1**;
    - the one forbidden reply (S6-P07) repeats "chapter XVI" of the Pakistan Penal Code from its own quote in its
      claim text. T0 refused it, so no reader sees it (INV-1 held).
  - **The ship rule read strictly fails on that one reply.** The owner shipped anyway:
    - over both rounds every failure class has the same count (forbidden content 6 = 6, support invalid 29 = 29) and
      incomplete answers fall 50 → 37;
    - the gain is in the failure readers meet most, an answer withheld as incomplete;
    - speed is unchanged (median 63 → 61 s a reply); the adapter adds 100 MB.
  - **Not done yet** (FINETUNE-PLAN §0.5): the lawyer's reading of 10 replies per hard family.
- Where: nizam/generation/{writer_adapter.py, providers/openai_compat.py}, nizam/api/answers.py,
  ml/courtroom_corpus/kaggle/live_backend/{launch_live_qwen4,serve_qwen4}.py, tools/kaggle/gpu_e2e.py (`--golden`);
  tests/test_generation_g2_provider.py, tests/test_writer_adapter_ship.py; docs/FINETUNE-QWEN4.md §7h. Data in
  /mnt/e/nizam-data/finetune/{heldout-cmp,golddev-cmp,writer-lora}/; the adapter is the private Kaggle dataset
  `nizam-writer-lora` on accounts 9 and 8.

### D-345 · 2026-12-12 · The adapter reaches llama.cpp through its own converter plus the qkv + gate merge, proven numerically; base and tuned answer on one server
Area: L4 generation (serving the fine-tune; follows D-344) · Status: standing
- **Decision:**
  - The PEFT adapter becomes a GGUF LoRA through `tools/kaggle/convert_qwen4_lora.py`. This is llama.cpp's own
    `convert_lora_to_gguf.py` at the served commit 8b8de44, with one step added:
    - each linear-attention layer's `in_proj_qkv` and `in_proj_z` LoRAs are merged into the one `attn_qkv_gate`
      tensor the base has, as `[[B1, 0], [0, B2]] @ [A1 ; A2]`;
    - B is doubled, because llama.cpp divides alpha by each tensor's own rank.
  - The FINETUNE-PLAN §0.5 comparison runs base and tuned from one llama-server: the adapter is loaded unapplied and
    each request sets its scale (0 base, 1 tuned). The prompt cache is off, so no arm reads keys computed under the
    other's weights. Both arms answer each prompt back to back (`gen_smoke_kernel.py`, config `lora` + `arms`).
  - Round 1 prompts are the 62 held-out examples, compiled again from their packets and still byte-identical to the
    held-out prompts (`tools/finetune/heldout_compare_export.py`). Round 2 is golden dev.
- **Why:**
  - The served build (`ggml-org/Qwen4-35B-A3B-GGUF` @ 06c1bf2) stores `blk.N.attn_qkv_gate.weight [2048, 12288]`.
    The converter skips that merge for LoRA tensors, and llama.cpp refuses the result ("LoRA tensor
    'blk.0.attn_gate.weight' does not exist in base model"). On Kaggle that failure would have come after the
    20-minute model load.
  - One server for both arms means the only difference between them is the adapter.
- **Measured** (`tools/kaggle/qwen4_lora_gguf_check.py`, CPU, a tiny random Qwen4 in Qwen's layout with the real
  tokenizer and a large random adapter from the trainer):
  - llama.cpp with the converted adapter equals the same checkpoint with the adapter merged into its weights, to
    **1e-6** on the top 20 log-probabilities. At scale 0 it equals the base exactly.
  - Every target group gives the same result against the merged model: attention, shared expert, and the
    linear-attention qkv, gate and out projections.
  - Against transformers (reported, not gated):
    - the base agrees within 5e-3, and attention and shared-expert LoRAs as closely;
    - LoRAs that change linear-attention values agree less closely;
    - llama.cpp's merged-weight model has the same gap, so the gap belongs to the two implementations, not to the
      adapter.
  - Transformers' merged reference equals PEFT on the trainer's own model exactly.
  - **The real adapter:** 500 tensors, 19,169,280 parameters, all finite. It converts to 440 GGUF tensors (30 merged
    qkv-gate pairs of rank 32, 10 attention layers, 40 shared experts) with alpha 16, 100.3 MB in f32.
  - **The grading harness:** the 62 trained target replies grade 62/62 verified and clean, 624/624 claims rendered.
    This is the ceiling for round 1.
- Where: tools/kaggle/{convert_qwen4_lora,qwen4_lora_gguf_check,gen_smoke_kernel}.py,
  tools/finetune/heldout_compare_export.py, docs/FINETUNE-QWEN4.md §8; data in
  /mnt/e/nizam-data/finetune/{adapter-step198,heldout-cmp}/.

### D-344 · 2026-12-11 · The writer's fine-tune finished on a second Colab account through a shared Drive folder: held-out loss 0.0564; it ships only after the 4-bit comparison
Area: L4 generation (fine-tune; follows D-319) · Status: standing
- **Decision:**
  - The run resumed on a second Google account. It reached the first account's `nizam-ft` folder through Editor
    sharing and a shortcut in its own My Drive, so the checkpoints, the log and the token cache stayed in one place.
    This is how any later account resumes.
  - The trainer now fetches the model's config when `config.json` is missing.
  - The adapter is not served until the FINETUNE-PLAN §0.5 comparison has run.
- **Why:**
  - The first account's compute ended at step 110 (D-319).
  - A fresh machine with the tokens cached on Drive crashed at load, because only tokenizing fetched the config.
  - A held-out loss with no base figure beside it cannot show the tuned model answers better.
- **Measured:**
  - **Sessions:** three A100 80 GB sessions. Two of them lost the runtime about 1 h 50 min after starting. The third
    trained steps 127–198 in 9 hours, ending 20:19 UTC on 11 Dec.
  - **Resume:** exact. Step 119, trained in two separate sessions, gave 0.0716 both times.
  - **Training loss:** between 0.05 and 0.07 from step ~90 to the end. Steps 189–198 averaged 0.065.
  - **Held-out loss** (62 examples, 871,548 tokens): **0.0564**; statute 0.0483, summaries 0.0670.
  - **Adapter:** 19.2 M parameters, r 16 and alpha 16, PEFT format, 76.7 MB.
- **Next:**
  - Convert the adapter to a GGUF LoRA (`convert_lora_to_gguf` must read `qwen4exp`, §8).
  - Serve base and tuned from one llama-server on Kaggle, the adapter's scale set per request.
  - Compare held-out laws first, then golden dev.
- Where: docs/FINETUNE-QWEN4.md §7h, tools/kaggle/qwen4_train.py (`load_model`), Drive `nizam-ft/run-1/`
  (`summary.json`, `adapter/`, `ckpt/step-000198.pt`).

### D-343 · 2026-12-09 · A proposed sign-in screen in the app, wired to nothing; SRS wireframes are screenshots of the built app
Area: L7 client behaviour and the SRS (follows D-342) · Status: built (screen only); accounts not built
- **Why:** the owner asked for the SRS wireframes to be real screenshots of the built app, and for the one missing
  screen, sign-in, to be built as a proposal in the app's own style. Accounts are in scope but planned (D-342), and the
  sign-in method is still open (an SRS Appendix C TBD).
- **The screen:** `apps/mobile/lib/presentation/sign_in.dart`, route `/sign-in`, opened from an account button in the
  header of every tabbed screen. It is marked PROPOSED and offers Sign in and Create account (name, email or phone,
  password; "Continue with Google"). There is no one-time code (out of scope, D-342). Every button shows a note that
  accounts are not built. Nothing typed is stored, sent or logged. When the method is chosen, this screen is changed to
  match it, and a new entry records that.
- **Fix found while capturing:** the Documents tab suggested "rent agreement", but no template matches it (44 templates,
  none on rent). The chip is now "heirship" (Heirship Affidavit).
- **Wireframes:** `docs/srs/wireframes/*.png`, captured on the Pixel 8a emulator from the debug APK. Screens that need
  the GPU host (Ask Nizam answers, the full search, the Nomosphere hearing) are captured only while the Kaggle sessions
  run. The PDF preview needs LibreOffice on the server.
- Where: apps/mobile/lib/presentation/sign_in.dart, lib/main.dart, lib/design/components.dart,
  lib/presentation/documents.dart, docs/srs/wireframes/.

### D-342 · 2026-12-09 · Owner: the SRS is rewritten on the official IEEE template from the database, code and docs; its scope; diagrams in PlantUML
Area: process rule and product scope (the SRS; supersedes the scope of SRS v2.0/v1.1 of 7 Dec) · Status: decided; toolchain built
- **Why:** SRS v1.1 (7 Dec, `Nizam_e_Qanoon_SRS_v2.0.docx`) describes the September plan. It names a writer that is
  no longer used (Qwen3.8-27B; the writer is Qwen4-35B-A3B, D-278), says `/v1/answers` and the courtroom are not built
  (both are, D-323–D-334), cites `docs/srs/requirements.csv`, which never existed, and specifies features the team will
  not build.
- **Sources, in this order:** the database (`docs/DATABASE-STATE.md`), the code, then docs 01–13 and this log. A
  figure or feature in the SRS must be traceable to one of them. Nothing is carried over from v1.1 unchecked.
- **Template:** the official IEEE SRS template the course supplied (`srs_template-ieee (official).doc`), section for
  section; the ten required diagrams go in Appendix B, plus any others that help.
- **Scope (owner, 9 Dec):**
  - **In, built:** the law library (laws as at a date and in an area), the combined search, Ask Nizam (grounded
    answers or abstention, the area filter), judgments and precedent, the document factory with its guides on where
    and how to submit each document (D-320, D-321), Nomosphere (the courtroom simulation), the corpus pipeline.
  - **In, planned:** the offline pack (signed law pack on the phone, offline search and reading); user accounts and
    sign-in. The sign-in method is open (an Appendix C TBD).
  - **Out:** anonymous mode, one-time-code (OTP) sign-in, the calculators (limitation, court fee, stamp duty, forum),
    separate procedure guides (the document factory's submission guides cover them), public web pages and the web
    research site, the curation console, voice.
- **Diagrams:** PlantUML source in `docs/srs/diagrams/*.puml`, rendered to `docs/srs/figures/*.png` by
  `tools/srs/render_diagrams.py`. PlantUML is pinned (1.2026.10, sha256 checked; the jar lives outside the repository)
  and laid out by its built-in Smetana engine, so Graphviz is not needed and every machine draws the same picture.
  Chosen because it covers all ten required kinds as standard UML from text kept in git. The ERDs are to be generated
  from the live schema, not drawn by hand. Rejected: hand-drawn SVG (docs/01's way), which cannot be regenerated when
  the system changes, and draw.io, which keeps no reviewable source.
- Where: docs/srs/diagrams/ (style.iuml, 01-context.puml), docs/srs/figures/, tools/srs/render_diagrams.py.

### D-341 · 2026-12-09 · The reply caches key on the corpus and pipeline versions; a degraded reply is never cached
Area: L6 serving convention (docs/05 §9.1, docs/07 §13.2, docs/04 §9.5; amends D-336's cache) · Status: built, tested, live
- **Gap closed (found in the 8 Dec doc pass):** D-336's search and answer caches keyed only on the question, date,
  place, language, reading level and limit or writer model. A corpus change under a running API, or a degraded result
  made while the GPU session was down, could be served for up to 1 h (search) or 6 h (answers).
- **Key now adds:**
  - **corpus version:** `nizam.storage.db.corpus_write_counter()`, the sum of `n_tup_ins + n_tup_upd + n_tup_del` in
    `pg_stat_user_tables` (materialised views included) over every table but `RUN_TABLES`. `RUN_TABLES` is what a
    request writes: the INV-3 record (0151), `job` and `judgment_summary`. Recording an answer is therefore not a
    corpus change. The counter only grows, so any release, replay, relink or refresh gives a new key. The API reads it
    at most 15 s old. If the counter cannot be read, nothing is cached or served from the cache. A statistics reset
    also changes it, which only costs a miss.
  - **pipeline version:** a hash of the retrieval, generation, storage and inference code, the gate and T2
    calibrations and the serving environment (profiles, `NIZAM_CPU_MODELS`, `NIZAM_T2`, writer model, model dirs …).
    These change only with a restart, which already empties the in-memory cache; they are in the key so the key says
    what produced the reply.
- **Never cached:** a failure (as before) and now any reply whose `mode.degraded` is set (`lexical_only`,
  `unreranked`): it must not outlive the outage. That covers degraded abstentions too.
- **Rejected:** a version number bumped by the release scripts. It holds only if every write path remembers to bump
  it. The statistics counter cannot be forgotten.
- **Measured live (9 Dec):** cold search 11.7 s on the 8B GPU profile (dense generation 2, Qwen3-Reranker-8B, not
  degraded), the repeat 0.0 s from the cache.
- Where: nizam/storage/db.py (`RUN_TABLES`, `corpus_write_counter`), nizam/api/answers.py (`corpus_version`,
  `pipeline_version`, `serving_key`, `cacheable`), nizam/api/search.py; tests/test_answers_api.py (corpus change
  misses, unreadable corpus caches nothing, degraded never cached, key parts, every table the request path writes is
  in `RUN_TABLES`); the notes in docs/04 §9.5, docs/05 §9.1, docs/07 §13.2.

### D-340 · 2026-12-08 · Owner: the repository root holds only what tools expect there; everything else has a folder
Area: process, repository layout (owner: "too many files in the main directory; move each to its folder, without breaking any path") · Status: done; nothing the app, the API, `nz` or the setup reads was moved
- **Root now:** `README.md`, `SETUP.md`, `CLAUDE.md` (Claude Code reads it there), `nz`, `nz.ps1`, `pyproject.toml`, `uv.lock`, the
  top-level folders, and the dotfiles tools need (`.git*`, `.claude`, `.mcp.json`, `.env.example`, `.importlinter`, `.venv`, the
  pytest and import-linter caches, `.artifacts` (tracked), and `.scratch` / `.review`, the working folders
  `tools/measure_segmenter_against_stored.py` and `tools/review_absent_sections.py` write into).
- **Moved:** the four proposal documents → `docs/proposal/`; `FEATURE_DOCUMENTATION.md` → `docs/FEATURE_DOCUMENTATION.md`
  (links in README.md, CLAUDE.md, apps/mobile/README.md and .env.example updated; past decision entries keep the old name
  as written); 1,606 untracked September scratch files and folders at the root (`.S1_verify.json`, `.acqchk.sh`, `.a11/`,
  `.amend/` …, all already git-ignored) → `.scratch/root-archive-2026/hidden-scratch/` (no tracked code reads them: the
  tests only name `.patch_offset.py` / `.patch_drift.py` in skip messages; tools that write `.probe_*.txt` recreate them);
  three desk zips copied into a stray `C:/Program Files/Git/mnt/...` tree by a mangled path (same size, not byte-identical
  to `E:\nizam-data\desk-zips`, so kept) → `.scratch/root-archive-2026/stray-desk-zips/`; 14 JVM crash logs
  (`hs_err_pid*`, `replay_pid*`) → `logs/jvm-crashes/`, `debug.log` → `logs/`, `rel_docs.json` → the archive.
- **Removed:** four empty folders named by mistyped commands (` `, `;`, `cp`, `rr-dev`) and the root `__pycache__`.
- **Checked after:** `./nz status`, the API's health, and the answers, documents and no-CPU-models tests pass.
- Recorded in: this entry; CLAUDE.md (repo layout); docs/proposal/; docs/FEATURE_DOCUMENTATION.md.

### D-339 · 2026-12-08 · Owner: two Kaggle sessions, not three — one Qwen4 shared by the writer and the courtroom, one for the 8B encoder and reranker (one model per card); the docs brought up to date
Area: serving, documentation (owner: "1 should be Qwen4 and 1 should be encoder and reranker, they should fit") · Status: in effect; supersedes D-336's separate courtroom session
- **Sessions:** Qwen4-35B-A3B in 4-bit (~21 GB) needs both T4s of one session; it serves the grounded answers and
  Nomosphere together (`nq_connect.sh` points both at relay :8899; a hearing may now wait behind an answer, the owner's
  choice for quota). The 8B encoder and reranker, NF4, take the second session, **one model per card**: under "auto"
  the NF4 reranker was placed on card 0 beside the encoder and a 50-passage batch ran card 0 out of memory (500 from
  `/rerank`); `launch_gpu_retrieval.py` now pins the encoder to card 0 and the reranker to card 1 with expandable
  segments. The separate courtroom Qwen4 (account 8) was stopped.
- **Measured once connected (before the out-of-memory):** search on the 8B profile, `dense_generation` 2, reranker
  Qwen3-Reranker-8B on the GPU, nothing degraded; for "can my landlord evict me" in Punjab the Punjab Rented Premises Act
  2009 s.15 "Grounds for eviction" ranked second.
- **Docs (owner: read every doc, remove stale information):** CLAUDE.md's 21 Nov running history replaced by "Where things
  stand (8 Dec)" layer by layer (the history stays here); SETUP.md, README.md, apps/mobile/README.md current; an as-built
  note (8 Dec) in every specification 01–13 and the blueprint and atlas; the historical banners of the 13 dated reports
  refreshed (CLEAN-REBUILD-REPORT's moved to the top); update notes in CORPUS-STATE, RETRIEVAL-STATE, DEFERRED-SOURCES,
  MODEL-EVALUATIONS, PRODUCTION-READINESS-PLAN, MOBILE-LIBRARY-PREVIEW, ANSWER-COMPOSITION, FINETUNE-QWEN4 (§7h, the
  run), NOMOSPHERE-INTEGRATION and the courtroom backend README; SCHEMA.md 0153–0157; CORPUS-CRITERIA and infra/README
  counts; DATABASE-STATE, the law register, the pending register and AGENT-CONTEXT regenerated (the corpus is unchanged
  since 4 Dec); the complete specification rebuilt (verify: all checks pass).
- Recorded in: this entry; tools/kaggle/{launch_gpu_retrieval.py,nq_connect.sh}; the documents named above.

### D-338 · 2026-12-08 · Owner: retrieval never uses the laptop's models; the 8B GPU encoder and reranker serve, from Kaggle
Area: L3 serving (owner ruling) · Status: enforced in code; GPU retrieval session on account 8
- **Ruling (owner, 8 Dec):** the laptop's own encoder (bge-m3 int8) and reranker (distilled mMiniLM) are not used unless
  the owner asks for them explicitly. **Why it mattered:** the CPU path's calibrated gate answers ~3 in 10 answerable
  questions (test 55/195), so the chat showed nearest provisions and the writer never wrote; the 8B path answers ~9 in
  10 at the same precision (gpu 170/195 @ .941; nf4 167 @ .934, D-175, D-182).
- **Enforced:** `NIZAM_CPU_MODELS=off` (set by `nq_connect.sh`): a GPU encoder failure serves `lexical_only` and a GPU
  reranker failure `unreranked`, both marked, never the CPU models; the cpu profiles are refused. Default stays on for
  evaluations and tests (tests/test_no_cpu_models.py).
- **Served:** `tools/kaggle/launch_gpu_retrieval.py` (one self-contained private kernel: gpu_service.py and the two host
  configs; Qwen3-Embedding-8B and Qwen3-Reranker-8B in NF4 across both T4s), a bearer token on the service
  (`NIZAM_GPU_SERVICE_TOKEN_SHA256`, digest only on Kaggle; the clients send `NIZAM_GPU_TOKEN`; users' questions pass
  through it), client timeouts settable for a tunnelled host (`NIZAM_GPU_ENCODER_TIMEOUT`, `NIZAM_GPU_RERANKER_TIMEOUT`),
  relay :8897, `nq_live.sh gpu*`. Kaggle accounts 3-6 had spent their weekly 30 GPU hours; owner: two sessions per
  account are allowed (account 8: the courtroom and GPU retrieval).
- Recorded in: this entry; nizam/retrieval/{candidates,rerank}.py; nizam/inference/{gpu_service,remote,reranker}.py;
  tools/kaggle/{launch_gpu_retrieval.py,nq_live.sh,nq_connect.sh}; tests/{test_no_cpu_models,test_gpu_service}.py.

### D-337 · 2026-12-08 · Owner: with no area chosen, answer from the law of every area found, each rule under its law; the reader's area is asked for and remembered
Area: L3 gate use, L6, L7 (owner: "default should be law from any area, telling where it applies; filter buttons for the area; fix the gate so it does not refuse everything") · Status: built and tested
- **API:** with no territory, `/v1/answers` calls `retrieve(..., territory_check=False)`: the province veto (gate step 3,
  docs/04 §10.3 "never guess a province") is not applied, so nothing is guessed: every unit carries its own law and
  jurisdiction and the answer covers each place found; `scope.all_areas` says so. The calibrated threshold (step 5) is
  unchanged (INV-2: no lower threshold, no fallback). With an area chosen the gate is exactly as before.
- **App:** the chat has an area filter (All areas, Punjab, Sindh, KP, Balochistan, Islamabad, AJK, GB) and asks once
  "Where do you live?" (remembered on the device: one word in the app's support folder, never a question or answer);
  an all-areas answer says it draws on every area and offers the areas to ask again; an abstention that suggests a
  place offers the areas too.
- Measured on the emulator: "Can my landlord evict me without notice?" abstains on the CPU path even for Punjab
  (INSUFFICIENT_EVIDENCE at the threshold): the reason the owner then ruled out the CPU models (D-338).
- Recorded in: this entry; nizam/retrieval/gate.py (`retrieve(territory_check=)`), nizam/api/answers.py;
  apps/mobile/lib/{data/area_store.dart,presentation/chat.dart,presentation/answer_view.dart}; tests/test_answers_api.py.

### D-336 · 2026-12-08 · The app made quick: a phone-sized intro, the chat, Simulation in the footer, plain-prose answers, caches, one Qwen4 per job
Area: L6, L7, serving (owner: the 4K intro must work without slowing anything; the app fast; several Kaggle accounts at once; Simulation instead of Heritage in the footer; the main chat on Discover; answers a normal person understands) · Status: built, verified on the emulator
- **Intro video:** a 720p H.264 main-profile encode (378 KB, was 5.9 MB; the 4K master moved to design/media/), opened
  only while the card is on screen and the app in front, paused otherwise (0% CPU off screen, ~57% of a core playing in
  a debug build, was a freeze); reduced motion keeps the poster (docs/12); the poster 41 KB (was 638 KB).
- **Footer:** Discover · Library · Judgments · **Simulation** (Nomosphere as a tab, with the 3D courtroom opened when
  installed) · Documents; Heritage stays reachable from Discover.
- **Chat:** "Ask Nizam" on Discover below "Find the instrument…" and above Nomosphere opens `/chat`: each question runs
  the combined search (shown in seconds) and the grounded answer together; the thread is kept while the app is open,
  not stored.
- **Plain prose:** an answer reads like an explanation: the short answer in bold, paragraphs with small numbered source
  markers, plain headings ("Conditions and exceptions", "What happens next"…), a numbered sources list, each opening its
  record (INV-1: every marker is a record's citation; only verified claims shown).
- **Speed:** `/v1/answers` and `/v1/search` remember replies (exact question, date, place, language, level; answers and
  abstentions only, never failures; in memory, 6 h / 1 h), marked `cached`; one Kaggle Qwen4 for the writer (account 9)
  and one for the courtroom (account 8) so a hearing never waits behind an answer; `nq_connect.sh` connects both.
- Recorded in: this entry; apps/mobile/{pubspec.yaml,lib/presentation/{discover,chat,answer_view,search,nomosphere,
  heritage}.dart,lib/design/components.dart,lib/main.dart,test/{documents_test,heritage_test}.dart}; design/media/;
  nizam/api/{answers,search}.py; tests/test_answers_api.py; tools/kaggle/{nq_live.sh,nq_connect.sh}.

### D-335 · 2026-12-08 · The app live end to end on Qwen4: a local relay past an unreachable Cloudflare edge, one connect script, reduced motion and whole citations
Area: L4 serving, L7 client (D-333, D-334) · Status: running on the emulator (Kaggle session to ~00:10 PKT)
- **Measured:** from this network one of the two Cloudflare edges a quick-tunnel name resolves to (104.16.230.132) accepts
  no connection; a client that picks it waits the OS TCP timeout (~138 s), the other (104.16.231.132) answers in 0.1 s,
  so every other request took ~140 s while llama.cpp itself took 1.4 s. Editing WSL's hosts file as root was refused;
  **`tunnel_relay.py`** (user level, 127.0.0.1:8899) connects to each IPv4 edge with a 5 s limit and keeps the one that
  answers: round trips 2.0–2.4 s. The API (writer) and Nomosphere's service point at the relay.
- **`tools/kaggle/nq_connect.sh`** connects everything to a running session in one step (tunnel URL from the job log,
  relay, API restarted with the writer, Nomosphere `.env` and service on :8100); `nq_live.sh` gains `stages` and `raw`
  (the CLI's logs need `-f` while a kernel runs).
- **Verified on the Pixel 8a emulator:** header search (10 ranked provisions for "punishment for theft", s.379 first);
  written answer for Punjab (Qwen4, checked, record citations: PPC ss.379, 382, the Punjab Public Utilities
  Infrastructure Protection Act 2026 s.4, the Hudood Ordinance s.9, ~2.5 min); Nomosphere hearing (State counsel and the
  Court answering from the case record, model `Qwen/Qwen4-35B-A3B (kaggle)`); Documents (44 templates; Word output;
  PDF and preview need LibreOffice, not installed here: the routes say so).
- **Fixes found on the device:** the Discover intro decoded its 4K video even under reduced motion, which froze the
  emulator (ANR: software H.264 at 127% CPU); it now keeps the poster when the platform asks for reduced motion
  (docs/12). Answer citation chips cut long labels and hid section numbers; they now wrap (INV-1, docs/13).
- Recorded in: this entry; ml/courtroom_corpus/kaggle/live_backend/tunnel_relay.py; tools/kaggle/{nq_connect.sh,
  nq_live.sh}; apps/mobile/lib/presentation/{discover.dart,search.dart}.

### D-334 · 2026-12-08 · Grounded answers reach the app: POST /v1/answers, and the header search over the combined retrieval
Area: L6 API, L7 client (owner: "the writer uses everything, RAG; a search in the header, results from BM25 and everything combined, most relevant") · Status: built and tested; live once the writer is connected
- **POST /v1/answers** (`nizam/api/answers.py`): `retrieve()` (INV-2: two-valued) -> the sealed packet -> the writer
  (OpenAI-compatible, `NIZAM_WRITER_URL`, `NIZAM_WRITER_TOKEN`, `NIZAM_WRITER_MODEL` default `qwen4-35b-a3b-q4km`,
  `NIZAM_WRITER_DEADLINE_S` default 600: a 35B model on a T4 pair is not the provider's 30 s default) -> T0, renderer,
  T1, [T2], T4 -> `answer | incomplete | failed`, recorded (INV-3). An abstention is returned as one, with the nearest
  provisions apart from any answer, and never reaches the writer. No writer configured: 503 `WRITER_UNAVAILABLE`, never
  another path. Statute packet only for now (the precedent context, D-173/D-174, is not yet joined in the route).
- **The app** (`apps/mobile/lib/presentation/search.dart`): a search button in the shared header on every tab opens
  one screen with three parts shown apart: laws from `POST /v1/search` (BM25 + dense + citation path, fused and
  reranked by L3, D-179), judgments from `/v1/precedent/search`, and a written answer on request, each claim with the
  records' citation chips (two taps to the source), missing facts, and the abstention or incomplete outcome in their
  own words, not as errors (docs/13).
- Tests: tests/test_answers_api.py (no writer -> 503 without searching; abstention never reaches the writer; a passing
  context is written, checked and returned with record citations; a failed reply shows nothing the writer wrote).
- Recorded in: this entry; nizam/api/answers.py, nizam/api/library.py; apps/mobile/lib/{data/library_repository.dart,
  presentation/search.dart, design/components.dart, main.dart}; tests/test_answers_api.py.

### D-333 · 2026-12-08 · Nomosphere and the writer run on our Qwen4 through one Kaggle session (owner)
Area: L4 serving, Nomosphere (owner: "use Kaggle GPU; the model should be our Qwen4") · Status: built; job running on account 9
- The courtroom's live backend used Qwen3-14B (D-323, Ammar's `launch_live_qwen.py`). It now uses the project's writer,
  **Qwen4-35B-A3B** (D-278), served as the writer is elsewhere: the pinned llama.cpp build (8b8de44, sm_75), the pinned
  4-bit GGUF (ggml-org Q4_K_M, rev 06c1bf2), both T4s, n-gram table in host RAM, thinking off, 32k context.
- `serve_qwen4.py` keeps the courtroom's contract unchanged (bearer `/ready`, `/v1/generate` {system, payload, schema},
  `/shutdown`; the reply constrained by the JSON Schema through llama.cpp's grammar) and also forwards the writer's own
  OpenAI-compatible routes (`/v1/models`, `/v1/chat/completions`) behind the same token, so one Kaggle session serves
  the courtroom and the grounded answers (D-334). `launch_live_qwen4.py` pushes it as a **private** kernel on the
  chosen account; a fresh token per launch is kept only in `~/.nq/` (outside the repository) and Kaggle's stored source
  holds its SHA-256 only. Ammar's Qwen3 launcher is kept.
- Tested locally against a stand-in llama-server: token refused without the bearer, `/ready`, `/v1/generate` (schema
  and thinking-off sent, token limit from the payload), and both forwarded routes.
- Recorded in: this entry; ml/courtroom_corpus/kaggle/live_backend/{serve_qwen4.py,launch_live_qwen4.py}; .gitignore.

### D-332 · 2026-12-08 · A hearing whose clock runs out before the first submission can be adjourned
Area: Unity client · Status: proposed (on branch `ammar-integration`)
- Each oral submission has a 300-second clock. If it ran out before the first submission, the service refused the turn
  ("adjourn or begin a new practice hearing") but the client kept Adjourn disabled until a turn existed, so the hearing
  was stuck. The service already allows adjourning with no turns; the client now does too.
- Checked in the editor against the scripted service: Choose Case, Adjourn, Resume and a real submission (recorded in
  the Case Diary with the State's answer and the bench question) all work.
- Known and not changed here: the built-in benchmark practice cases are one-sentence packets (one record fact, one
  "merits" issue), so their Case File is thin. Richer cases come from the case builder.

### D-331 · 2026-12-08 · Choose Case is also on the trial-practice screen
Area: Unity client · Status: proposed (on branch `ammar-integration`)
- The case chooser button was only built in appeal mode, so a user on the trial-practice screen saw no way to pick a
  practice case. It now appears in both modes. In trial practice, choosing a case opens it as an appeal hearing
  (practice cases are appeals), and the list no longer marks the built-in appeal as current there.
- The chooser shows "Opening the case. This can take a minute..." while the scene reloads.

### D-330 · 2026-12-08 · Courtroom wears the app's theme and is named Nomosphere under Nizam-e-Qanoon
Area: Unity client / docs · Status: proposed (on branch `ammar-integration`)
- The courtroom screens (case home, case file, case library, diary, panels) now use the Nizam app's palette: pine green
  background and panels, parchment text, brass and gold accents, in place of the navy and teal. The vignette background
  on the case home screen is pine.
- The case home screen shows **NIZAM-E-QANOON** as a small line with **NOMOSPHERE** beneath it as the title.
- `docs/NOMOSPHERE-INTEGRATION.md` explains how someone who clones the repository runs the courtroom service, builds
  the courtroom app and opens it from the Flutter app, and lists what a clone does not contain (APK, `.env`, voice
  models, a model).
- **Not done:** the app's fonts (Spectral, Karla) are not in the Unity interface; it needs TextMeshPro font assets made
  in the editor. The phone still has the earlier courtroom app: the new look needs a rebuild of the APK.

### D-329 · 2026-12-08 · Nomosphere intro on the Discover page: a 4K moving view of the courtroom
Area: app / Unity client · Status: proposed (on branch `ammar-integration`)
- The tower illustration in the green card is replaced by a looping 3840×1442 video of the Nomosphere courtroom
  (camera drifts across the bench and back, 30 fps, 5.9 MB, no sound). The **Continue to Nomosphere** button sits on the
  video; it opens the courtroom app on Android and the in-app hearing elsewhere. The option is the user's to take.
- "The foundations of our republic" is now its own green section below the intro.
- The video comes from nine real Unity captures at 5660×2124 (the editor bridge gained an opt-in `supersize.txt` to
  capture above the Game view size), joined with motion-interpolated frames. A still poster shows until it plays, and stays
  if it cannot.
- **Checked:** plays in Chrome via the built web app (video element 3840 wide, time advancing, frames differ).
  **Not checked:** the Samsung A07 — the phone still has the older app, and 4K H.264 playback there is unknown.

### D-328 · 2026-12-06 · The app's Nomosphere button opens the Unity courtroom when it is installed
Area: app / Unity client · Status: proposed (on branch `ammar-integration`)
- The courtroom is a second Android app (`pk.nizam.nomosphere`, built by `unity/Assets/Editor/BuildNomosphereAndroid.cs`).
  The button opens it; when it is absent the text hearing opens as before.
- The courtroom reaches the service through `adb reverse tcp:8100 tcp:8100`.
- **Not done yet:** no Android build of the courtroom has been produced or run.

### D-327 · 2026-12-06 · Nomosphere quotes cited statutes word for word from the corpus
Area: Nomosphere / retrieval and app · Status: proposed (on branch `ammar-integration`)
- `GET /cases/{case}/authorities/{id}/text` returns the corpus's own words for each section a statute authority
  names. The app shows them under a reply that cites it. Checked live for CrPC 161, 162, 423, QSO 117, 122, PPC 302.
- The corpus holds no judgments: those are marked "Not in the corpus" and not quoted.
- **Limits:** the model's own sentences can still misstate a rule; the quotation lets a reader check it. Unity does
  not show the quotation. Voice models are git-ignored and were linked into this worktree locally.

### D-326 · 2026-12-06 · Nomosphere reads corpus text from the served nodes; the app shows the judgment as text
Area: Nomosphere / retrieval and app · Status: proposed (on branch `ammar-integration`)
- The library serves a provision's words in `nodes`; the adapter read `item.text_en` and returned nothing. Live
  searches now return provisions. `NQ_LAW_LIBRARY_URL` must point at the library (port 8080 on Windows is another program).
- Retrieval stays research-only: the hearing's judge and State counsel use the reviewed case packet, not the corpus.
- The app shows the order, reasons and review warning instead of raw JSON.

### D-325 · 2026-12-06 · Nomosphere: the bench no longer repeats itself word for word, and a demand is not a concession
Area: Nomosphere / case diary · Status: proposed (on branch `ammar-integration`)
- A judge reply made mostly of earlier bench sentences is asked for once more without those replies in view; if it
  still repeats, a fixed neutral direction is given instead. The frozen study endpoint and prompts are unchanged.
- "Accepts that" is not recorded when it asks the court or someone else to accept, or describes the other side.
- **Not tested on the live model yet;** unit tests only.

### D-324 · 2026-12-06 · The live Kaggle server reads long prompts in pieces and gives each tunnel attempt a time limit
Area: Nomosphere / live inference · Status: proposed (on branch `ammar-integration`)
- **Memory:** reading a whole hearing prompt in one pass ran a T4 out of memory on the fourth submission. The server
  now fills the cache in 512-token pieces. After this, five submissions and a verdict completed (one run).
- **Tunnel:** a quick tunnel that gave no URL and no error stalled the job. Each attempt now ends after 90 seconds
  and is retried.
- **Open, seen in that run:** the judge repeated earlier replies; one verdict reason attributes to SC-NAVEED-2021 a
  point the packet says the judgment does not lay down; a pressure demand was recorded as a concession.

### D-323 · 2026-12-05 · Nomosphere, the courtroom service, joins the repository beside the legal library
Area: repository layout / clients (Aim 10) · Status: proposed (on branch `ammar-integration`; Muhammad Ammar's part)
- **Name:** the courtroom simulation is called **Nomosphere** from now on. Folder and code names are unchanged.
- **Added as its own folders:** `simulation/` (service, packet, evaluation), `unity/` (3D courtroom) and
  `ml/courtroom_corpus/kaggle/` (the live Qwen launcher). Nothing in `nizam/` changed.
- **In the app:** one route, `/nomosphere`, opened from the home page; it talks to the Nomosphere service over HTTP
  (`NOMOSPHERE_BASE_URL`, default port 8100). The home screenshots were re-recorded for the new button.
- **Not done:** Nomosphere's law lookup against this repository's API is not exercised here; its packet is not
  reviewed by a lawyer; the live Kaggle run has not completed a whole hearing.

### D-322 · 2026-12-08 · The home page shows the documents card above "Most consulted laws"
Area: L7 client · Status: standing (owner request)
- **Decision:** on Discover, the "Prepare a legal document" card sits directly under the Constitution card and above
  "Most consulted laws"; before, it came after "Find a law by its title".
- **Why:** the owner wants it seen earlier on the home page.
- **Where:** apps/mobile/lib/presentation/discover.dart; golden discover_tall.
### D-321 · 2026-12-08 · Documents: preview inside the app, paper sizes, and a sourced submission procedure
Area: L5 domain services (docs/06 §9), L6 API, L7 client · Status: standing (owner request) · Extends D-320
- **Preview:** `POST /v1/documents/templates/{id}/preview` returns the filled pages as images (LibreOffice, then
  PyMuPDF), and the app shows them itself. Why: the only way to look was "Open", which hands the file to another app,
  and a phone without a Word reader showed nothing. Values go in the body, nothing is stored or logged, and the images
  live only in the app's memory.
- **Paper:** `data/documents/reference/paper.yaml` holds the sizes (A4 210x297, Legal 215.9x355.6, Foolscap
  215.9x342.9 mm) and what each process profile is suggested to print on. Word and PDF are laid out on the chosen
  size, and the stamp-header height can be set. A size is marked **verified only when an official source states it
  for that use**. Verified: civil-court applications on foolscap petition paper (Lahore High Court Rules and Orders
  Vol. IV, Ch. 16-A rr.1-2). Not verified: Legal for stamp paper (the Punjab e-Stamp site says certificates are
  printed on legal sized paper; stamp paper under Rs 500 comes from vendors and no official page gives its size),
  Legal for High Court petitions (no size found in Vol. V), and A4 (the template's own layout) everywhere else. No
  official header height was found, so the user measures it.
- **Procedure:** each profile has ordered `procedure` steps, shown as the checklist step "How and where to submit,
  step by step". Of 62 steps, 43 rest on government, court or regulator pages, 4 on unofficial guides (NADRA,
  succession), and 15 on no source; those say so on the line. A profile with no sourced step shows as "Check with
  the office or an advocate" (legal notice, commercial agreement).
- **Gaps, not worked around:** the NADRA and State Bank sites refused automated access, the Banking Mohtasib site
  answered with an error, and the High Court rules are a 2010 scanned edition read by OCR (so the Rs 500 writ court
  fee needs checking against a current schedule). No lawyer has reviewed the procedures.
- **Where:** nizam/api/documents.py, nizam/domain/documents/{process,rendering,pdf,service}.py, data/documents/,
  apps/mobile (document_form, document_preview, document_checklist); tests/test_documents_api.py,
  apps/mobile/test/documents_test.dart.
### D-320 · 2026-12-06 · The document factory (L5) joins the repository: fill-in templates, Word/PDF, checklist, upload
Area: L5 domain services (docs/06 §9), L6 API, L7 client · Status: standing
- **Decision:** a separately built "Legal Document Assistant" (affidavits and other fill-in documents; 44 reviewed
  templates) is integrated as the document factory that docs/06 §9 already names. It is a feature of its own, not a
  rewrite of anything: the law search, judgments and answers are untouched.
  - **Where it lives:** `nizam/domain/documents/` (catalogue, validation, rendering, process checklist, PDF, upload
    management, one `DocumentService` facade) and `nizam/api/documents.py` (`/v1/documents/*`). The api layer calls
    the domain layer only, so `.importlinter` still holds (7 contracts kept).
  - **No database, no migration.** The templates are files under `data/documents/` (`templates/<category>/<id>/` with
    `template.docx`, `template.json`, `sample.json`; `process/` profiles and per-template mappings; `reference/` stamp
    values and kind defaults; `schema/`). A new category is a new folder, no code. Fees and stamp values stay in
    `reference/stamp_values.yaml` only, never in a template. The folder is named `reference`, not `rules`, so the
    repository's existing ignore pattern does not hide it.
  - **Stateless (INV-3 does not apply, nothing is answered):** form values are rendered in memory and returned; they
    are never stored, logged or echoed in an error. A field error names the field, never the value.
  - **Review state:** a template is served only when `approved`. `NIZAM_DOCUMENTS_ALLOW_DRAFTS` is for local testing.
    The owner's approval of the 44 templates is kept as it was.
  - **Management (upload, review, remove)** is off unless `NIZAM_DOCUMENTS_ADMIN_TOKEN` is set; the token is compared
    in constant time, held in the app's memory only and never persisted. An upload always arrives as `draft`; a
    replacement resets to `draft`; a removal or replacement moves the old folder to `data/documents/_backups/`.
    Uploads are refused when they hold macros, ActiveX, external relationships, oversize parts, an invalid
    `template.json` or a sample that does not render. Nothing here needs embeddings: no search index reads these files.
  - **Optional dependency:** the packages (python-docx, docxtpl, PyYAML, jsonschema, python-multipart) are the
    `documents` extra. Without them the API still starts and the documents routes are simply not registered
    (`/v1/documents/*` answers 404). PDF needs LibreOffice (`SOFFICE_PATH`); without it `format=pdf` answers 503 and
    Word still works. Templates render in a sandboxed Jinja environment with autoescape.
  - **API change:** `create_app(..., documents=None)` takes a service (default built from the environment; documents=False or NIZAM_DOCUMENTS=off leaves the routes out). The CORS
    list gains DELETE, the X-Documents-Admin-Token request header and the Content-Disposition response header, and the
    documents routes use their own error shape ({"detail": {"code", "message", "fields"}}) through handlers scoped to `/v1/documents`, so the other routes'
    503 handler is unchanged.
  - **App:** a fifth navigation destination, "Documents" (`/documents`), and a home card; search and categories, a
    form built from the template's fields with the server's field messages, the applicability-aware checklist (only
    steps that apply; "check with the office or an advocate" where unknown), a prominent advocate notice where
    `needs_lawyer`, save/open/share of the Word or PDF file (temporary copies deleted when the user leaves the form
    and at the next start), and a "Manage templates" screen. Plugin versions are pinned to the repository's Android
    toolchain: file_picker 8.3.7, share_plus 10.1.4, open_filex 4.7.0, path_provider 2.1.5.
- **Why:** the owner asked for the feature to be integrated into the existing architecture, preserving existing
  behaviour. A file-based, stateless factory fits docs/06 §9 and docs/11 (no personal data kept) and needs no change
  to the corpus database.
- **Process facts:** the checklist's stamp, witness and attestation facts are Punjab only and each carries its source
  URL and last-verified date; unknown values stay null and are listed as open questions in the template's process
  file. The templates' source is recorded as supplied by the project supervisor and the licence as `unknown`, to be
  settled before publication.
- **Recorded in:** `FEATURE_DOCUMENTATION.md` (usage, API, adding and replacing documents), `.env.example`,
  `pyproject.toml` (`documents` extra), tests/test_documents_api.py, tests/test_documents_management.py,
  apps/mobile/test/documents_test.dart, apps/mobile/test/documents_live_test.dart,
  tools/documents_dev_server.py (runs the real API without the database).

### D-319 · 2026-12-08 · assembly-6 is the training set: medium questions the base passed are dropped, at most 6 a law: 3,153 steps, ~27.7 A100 hours
Area: fine-tuning data (supersedes D-318's choice of assembly-5) · Status: assembled, audited, bundled, on Drive (owner: bring the run to 28 hours safely)
- **Measured, not estimated:** the per-law cap alone does little (cap 7 −0.3 h, cap 6 −0.9 h; the assembler's law key
  counts more laws than D-315's estimate did). New rule `--drop-medium-passed`: a medium question the base writer
  answered clean on every try is trained on one of its own clean replies, so it teaches little and costs a full step;
  dropped (573), except one per law that would otherwise be left with none (125 anchors). Alone: 28.4 h; with
  `--per-law 6`: **3,153 steps, 50.8 M tokens, ~27.7 A100 hours** (D-314's rate).
- **Kept:** every hard and every base-failed question but per-law overflow (hard 1,984 → 1,922); base-failed share .636,
  medium/hard .838 after the drop; all 8 jurisdictions and 8 forms; Urdu 436 → 410, Roman Urdu 458 → 449; law +
  judgment (83) and summaries (176) still twice; 0 prompts changed; held out 62; longest 57,726 tokens.
- **Audit** (`assembly-6/audit.json`): the categories of D-318, each count equal or lower (same question under two ids
  33 → 34); no contract, handle, privacy, Supreme Court, golden or Python-repr finding.
- **Bundle:** 41.5 MB, train 3,153 rows, the committed trainer (sha256 fdc79dd9…); copied to Google Drive as
  `My Drive/nizam-ft/nizam-train-bundle.zip` (hash checked) with the notebook. The notebook drops the L4 tests (run 7 Dec,
  D-314): cells 1–5 prepare (CPU is enough; 5 caches the tokens on Drive), 6 starts or resumes on an A100 80 GB and
  refuses a second copy, 7 monitors, 8 shows the result; cell 2 warns under 64 GB of host RAM.
- **Lawyer sheet:** `docs/finetune-review/lawyer-assembly-6.csv` (70 answers, 598 claims) for a later spot check;
  `lawyer-assembly-5.csv` removed.
- Recorded in: this entry; docs/FINETUNE-QWEN4.md §7g as built; docs/finetune-review/README.md; tools/finetune/assemble.py
  (step 10); tests/test_finetune_assemble.py; tools/kaggle/colab_bundle.py; /mnt/e/nizam-data/finetune/{assembly-6,colab}/.
### D-318 · 2026-12-07 · assembly-5 is the training set: 3,540 steps, ~31 A100 hours a pass; the final bundle
Area: fine-tuning data (D-313–D-317) · Status: assembled, checked, bundled; trained without a second review (owner, D-317)
- **Inputs:** `full1q4`, `sit1x` (statute), `p4` (law + judgment, regenerated with plain coverage, D-313: 996 replies,
  0 failed; 137 clean of 498 prompts under the new checks), `sumtrain1`/`sumtrain2` (summaries); every graded set
  re-selected under D-317's checks first (9,347 clean examples from 13,073 prompts).
- **Rules:** two language versions a situation (D-313); no withheld-name judgment (D-313/D-314); easy questions the
  base passed dropped and at most 8 a law (D-315); the 28 reviewed-unfaithful answers excluded and every example
  re-graded under the four new checks (D-317); template cap 15%; quota; held out by law and judgment.
- **assembly-5:** **3,540 steps in one pass** (statute 3,022; law + judgment 83 × 2; summaries 176 × 2), 57 M tokens,
  ~31 A100 hours (D-314's rate); longest 57,726 tokens; 0 prompts changed; quota met (base-failed .431, medium or
  hard .691); held out 62; DPO pairs 1,787. The new checks took 338 steps out of the set they would otherwise have made
  (3,878).
- **Audit** (`assembly-5/audit.json`): no contract, handle, privacy, Supreme Court, golden or Python-repr finding;
  left as recorded (D-313): FINDINGS' pipeline fields, Gazette running heads in 818 prompts' evidence (served alike).
- **Bundle:** `nizam-train-bundle.zip` (46.5 MB; train 3,540 rows, held out 62; code sha256-checked, the committed
  trainer); upload to Drive as `MyDrive/nizam-ft/nizam-train-bundle.zip`; run cells 1–4 and 8 on an A100 80 GB.
- **Lawyer sheet:** `docs/finetune-review/lawyer-assembly-5.csv` (70 answers, 575 claims) for a later spot check.
- Recorded in: this entry; docs/finetune-review/{README.md,lawyer-assembly-5.csv};
  /mnt/e/nizam-data/finetune/{assembly-5,colab}/.

### D-317 · 2026-12-07 · The review's errors corrected without a new lawyer sheet: the 28 flagged answers kept out, four new T1 checks run over the whole set, every set re-selected under them
Area: L4 checks (t1.py; D-307, D-316) and fine-tuning data · Status: built and measured against the review; applied in assembly-5
- **Owner (7 Dec):** no new lawyer sheet: correct the problems the review found and go; run the check across the whole
  set too.
- **The flagged answers:** all 28 with a claim the review marked WRONG or PARTLY are kept out of training
  (`assemble.py --exclude`, `docs/finetune-review/excluded-assembly-4.txt`, each with its claims and kinds; the review
  kept as `review-assembly-4.md`). The 42 answers it passed stay.
- **The same classes across the whole set** (the review was a sample of 70 of ~3,800), four T1 checks
  (`nizam/generation/t1.py`, served as well as graded; tests/test_generation_d316_checks.py, 5):
  - `T1_POLARITY`: a rule's negation in the claim's own quote ("No notice ... shall be valid", "shall not", "cannot")
    that the claim drops, and a duty read from a ban with "otherwise than"; never "No." before a number, "whether or
    not", "not limited to", or a negation paired with an exception; read in statements of law only (rule,
    qualification, conditional application, short answer; a summary's law applied);
  - `T1_CONDITION`: a condition or exception in the quote's own clause within 220 characters ("unless", "except
    where", "save as", "if known", "otherwise than", "only if", "on satisfactory ...", "if he is not ...", "should the
    X consider", "in the case of an X other than"), kept only by its marker or half its own words; every one read;
    clauses end at a stop, semicolon, colon, dash, "Explanation", "Exception" or "Provided" (provisos are their own);
  - `T1_ATTRIBUTION`: a quoted judgment passage whose own sentence is a party's submission, prayer or allegation,
    given to the court ("the court observed", or an interpretation, holding or reasoning block) and not to the party;
  - `T1_LAWNAME`: a law named in a claim that the packet does not hold (the prompt's LAWS list, now enforced).
- **Measured on the 579 reviewed claims** (`tools/finetune/review_eval.py`): the first version caught 11 of the 34 but
  rejected ~58 faithful claims (numbers as "No.", narrative negations, provisos, definition-list openings); tuned on
  those cases: **catches 8 of the 34, rejects 5 the reviewer passed** (sibling claims of answers the reviewer flagged
  for the same provision, read as likely drops too). What a pattern cannot read (a short answer with no quote, two laws
  mixed, an added detail) is left to the exclusion of the reviewed answers and, later, docs/05's strict tier.
- **Applied:** every graded set re-selected under the new checks (a prompt keeps its best candidate that passes), then
  assembly-5 with `--exclude`; the assembly re-grades every example, so an example failing a new check is not trained.
- Recorded in: this entry; nizam/generation/t1.py; tools/finetune/assemble.py; docs/finetune-review/
  {excluded-assembly-4.txt,review-assembly-4.md}; tests/test_generation_d316_checks.py.

### D-316 · 2026-12-07 · The assembly-4 review read: 31 of 34 flagged claims are real, the set is not accepted, the fine-tune is held until the checks that let them through are fixed
Area: fine-tuning data and L4 checks (docs/finetune-review/README acceptance rule; D-187, D-307) · Status: decided; the checks are being built and measured against the review
- **The review** (owner, 7 Dec; `Assembly 4 Problems Full.md`, of `lawyer-assembly-4.csv`): 545 of 579 claims faithful
  (94.1%) against the README's 97%: 8 wrong, 26 partly right.
- **Read, claim by claim, against the source text the reviewer showed:** all 8 "wrong" are real (two reversed rules:
  "No notice ... shall be valid" written as "shall be valid", s.75A's "otherwise than by a crossed cheque" written as a
  duty; three party submissions, a prayer or an allegation given to the court; a law the evidence does not hold named;
  two answers mixing two laws' rules). 23 of 26 "partly" are real, mostly dropped conditions, several on the very point
  asked (PPC s.339's good-faith exception where the neighbour claims that right; the Hindu bigamous-marriage Act applied
  to any parent; the superannuation proviso the officer asked about; s.75A read as an outright ban). Three are
  debatable (an ambiguous proviso copied faithfully; a conflict claim that does name the Provincial Government; a
  short answer whose missing s.23(5) is in the same answer's C5). At 31 of 579 (94.6%) the set still fails the rule.
- **Decided:** not accepted; no training on it. As the README requires, each class of error is fixed in the check that
  let it through and the examples carrying it are removed, then a fresh sample goes to the lawyer.
- **The checks' gaps, found in t1.py:** T1_NEGATION read only a claim that adds a negation, never one that drops its
  quote's; D-307's T1_QUALIFIER read only "subject to" inside the quote; nothing read who spoke a quoted judgment
  passage, or whether a named law is in the packet.
- **Recommendation for what deterministic checks cannot read** (a short answer's dropped condition with no quote, two
  laws' rules mixed, an added detail): docs/05's strict tier, a second model reading each claim against its cited text
  to refute it, measured first against these 579 labelled claims before it removes anything.
- Recorded in: this entry; /mnt/e/nizam-data/finetune/review-assembly-4.md (the review, as received).

### D-315 · 2026-12-07 · Two cuts applied (~1 hour, not 4.5); where the hours go; the trainer's preflight and pinned-cache bound; a second adapter proposed for the simulation, its offered data held (Supreme Court source)
Area: fine-tuning (FINETUNE-QWEN4 §7g, §9; D-313, D-314) · Status: built; the simulation adapter is a proposal
- **Owner (7 Dec):** apply both cuts (easy questions the base passed; at most 8 examples a law); say how far the run
  can safely go towards 20 hours and what takes the time; consider the court-simulation data
  (`nomosphere_finetune_data.zip`) as a separate behaviour; a new Kaggle key (account 9, `alimuntazir`; token in
  `C:/Users/bilaa/.kaggle9/access_token`, never printed).
- **Cuts:** `assemble.py --drop-easy-passed` (after the quota) and `--per-law 8` (D-235's 12). Dry assembly: 4,012 →
  **3,878 steps, 62.1 M tokens, ~34 A100 hours** (from ~35). Measured one by one the cuts promised 4.5 hours; together
  they give ~1: dropping 802 easy examples let the 15% template cap drop 664 templates instead of 1,405. Recorded so
  the next estimate is measured on the assembled set, not cut by cut.
- **Where the hours go:** evidence 69%, the fixed system prompt 24% (8.1 h), answers 6.8%; statute 28.7 h. Further
  cuts (law + judgment and summaries once −2.6 h; medium questions the base passes −4.7 h; at most 4 a law −5.9 h;
  templates −3.7 h) reach 20 hours only together and remove the practice the run is for. Recommendation: no further
  data cut; the review filter (D-316) shortens the run by removing unfaithful examples, and a faster GPU is to be priced.
- **Trainer:** a preflight runs the longest example's forward and backward once before any step (memory too tight fails
  in minutes); the pinned host cache is emptied every optimizer step (on the L4 it settled at ~1.8× one step's buffers
  over 30 random sizes, which at 57.7k tokens would be ~20 GiB beside the 38 GiB n-gram table); host RSS logged. CPU
  checks pass (loader, compile, resume).
- **Simulation:** a separate LoRA adapter, never mixed into the writer's (judge/advocate dialogue teaches uncited
  authority, against INV-1), loaded only for simulation requests. The offered data is transcribed from 63 Supreme Court
  hearings: held (D-144, the Supreme Court is in no training set; the set's own README asks for the Court's terms).
  Alternatives: hearings simulated by our writer from non-Supreme-Court judgments, or another court's recordings where
  its terms allow; withheld-name rules apply either way.
- Recorded in: this entry; docs/FINETUNE-QWEN4.md §7g, §9; tools/finetune/assemble.py, tests/test_finetune_assemble.py;
  tools/kaggle/qwen4_train.py.

### D-314 · 2026-12-07 · Kernel fusion measured on the L4 and adopted (residual: −17% a step, lower peak, within bf16 rounding); the allocator fix; the withheld-name repair (builder /3, 0157)
Area: fine-tuning (FINETUNE-QWEN4 §7f; D-311, D-313) and L2/L5 privacy (D-131, PRECEDENT-MODEL §6.3) · Status: built, measured, applied; audit 59/59
- **Owner (7 Dec):** Colab is on an L4: check what is needed, and fix where needed.
- **Kernel fusion on the L4** (the training program itself, first 4 real layers, NF4 experts; examples sized exactly with
  the real template; `tools/evidence/qwen4-colab-probe-2026-12-07/L4-compile.md`): `residual` (gated residual + RMS
  norms compiled) 16k 7.06 → 5.88 s a step, 29k 13.63 → 11.32 s (−17%), peak 17.7 GiB against 20.1 at 29k; `layer`
  ran out of memory at 16k: rejected.
- **Precision:** against a float32 run of one step (7,183 tokens), eager bf16 differs by loss 6.6e-4, gradients median
  5.8e-3 / max 3.5e-2; residual bf16 by 6.4e-4, 6.5e-3 / 4.3e-2. The bar set before the run (max 1e-2 against eager)
  was below bf16's own rounding; the rule applied after seeing the figures, recorded as such, is "within 1.5× of
  eager's distance from float32" (residual: 1.0× / 1.12× / 1.24×). **Adopted:** `--compile residual` is the trainer's
  default; notebook cell 6 now measures speed and the float32 rule; cell 8 falls back to residual.
- **Allocator:** every example has its own length; a 29,273-token example after 16,384-token ones ran out of memory
  with 2.48 GiB reserved and unusable. The trainer sets `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` before torch
  loads: the same sequence then fits (20.07 GiB). `--dtype fp32` added for the precision reference.
- **Resume on the GPU:** 2 steps, checkpoint, a new process resumed at step 2 of 4 and finished; last two checkpoints
  kept; adapter written. A fresh process's first step takes ~3 minutes (fla's Triton kernels compile, then cached).
- **Pass estimate:** ~38 s a step at the median length on an A100 (D-311) × 0.83 with the fusion, on assembly-5's
  smaller set (D-313): about 35 A100 hours a pass (from ~50).
- **Withheld names (D-313's open item), builder `nizam.judgment_privacy/3`** (`nizam/storage/privacy.py`,
  `nizam/workers/judgment_privacy.py`; tests/test_privacy.py +3):
  - a name is also withheld in its body forms: a name of three words or more by its first two ("Essa Khan Dhoond 2"
    is "Essa Khan" in the body); a title-like word kept with a one-word name ("Mian Dad", not only "Dad", a common
    word never redacted alone); joining words matched loosely by the readers ("Khan-i-Zaman" finds "Khan-e-Zaman",
    "Zia ul Haq" finds "Zia-ul-Haq"); a common one-word name after "Mst."/"Miss" ("Mst. Muhammadi");
  - never names: residence clauses (r/o and its OCR forms "rio", "rIo", "R o"; resident of, village, mohallah, tehsil,
    taluka, deh, Distt), castes, role words (Advocate, Counsel, Appellant, Respondent, "Counsel for …" lines), party
    numbers ("Jano 2"), district and province names (`nizam.retrieval.places`' gazetteer, read by the worker);
  - **0157:** the Zina Ordinance cited under any section marks a sexual offence (rule 3 covered s.10 only; a 1983 FSC
    s.16 enticing case was marked family only, so the woman's name and every "Mst." name were shown): 13 more
    judgments marked.
  - Applied: 1,992 judgments with names withheld (1,980), 4,448 names (3,995): 528 judgments gained names (body forms),
    288 lost non-names (105 district names, ~60 "Advocate"/"Counsel", castes, residences). The FSC case: every party
    and "Mst." name now withheld. **Audit 59/59 (A29: 0 withheld names in any line shown).** Reader and route tests
    pass.
  - Still not withheld (a limit of D-131's rule, not changed here): co-accused named only in the body and not on the
    parties line ("Allah Dad", "Muhammad Bashir" in the FSC case). Recommendation: for a sexual-offence judgment,
    withhold every person the body names as accused too; measure the over-redaction first.
  - Training: D-313's exclusion of every example holding a withheld-name judgment stays (the repair is best effort).
- Recorded in: this entry; docs/FINETUNE-QWEN4.md §7f; docs/PRECEDENT-MODEL.md (§6.3 as built);
  tools/evidence/qwen4-colab-probe-2026-12-07/L4-compile.md; tools/kaggle/{qwen4_train,colab_bundle}.py,
  tools/kaggle/colab/qwen4_train.ipynb; nizam/storage/privacy.py; nizam/workers/judgment_privacy.py;
  infra/postgres/migrations/0157_zina_ordinance_any_section.sql; tests/test_privacy.py.

### D-313 · 2026-12-07 · The training set read in full (precedent coverage repr fixed in the served code, withheld-name judgments kept out, two language versions a situation); the training program, its CPU check and the Colab notebook
Area: fine-tuning (FINETUNE-QWEN4 §7f; D-281, D-308, D-311) and L5 precedent packet (D-131) · Status: built and checked on CPU; the precedent answers are being regenerated; L4 speed of kernel fusion and the A100 run wait for a Colab slot
- **Owner (7 Dec):** do the torch.compile test on the L4; reduce the training set a bit further; prepare everything
  in notebook cells with checkpoints saved to Drive, ready for the next slot; read the whole training set and fix
  what needs fixing.
- **Read in full** (`tools/finetune/audit_set.py`, assembly-4, 4,549 examples; `assembly-4/audit.json`):
  - Clean: every reply parses and validates against its task's contract, every support and missing-fact handle is in
    the manifest, no advice words, no reply under two ids, no training question in a golden set.
  - **Python reprs in all 111 law + judgment prompts:** `coverage_of` put `str()` of each court's coverage row into
    FINDINGS (`{'court_code': 'LHC', 'first_decided': datetime.date(…), 'judgments': Decimal('…')}`), in the served
    prompt as well. Fixed: `coverage_line` writes "LHC: 8063 judgments released (… undated), … cases, decided
    2009-01-05 to 2026-11-24" (`nizam/domain/precedent/packet.py`; tests/test_precedent_coverage_line.py, 3).
    `tools/finetune/coverage_regen.py` rewrote the 498 stored p3 packets' coverage (only date and Decimal literals
    accepted) and recompiled them: the user message differs from the stored one only in its FINDINGS line (the DATA
    nonce follows the digest). A changed prompt means a new answer (D-281.4): `finetune/p4`, 996 replies, on Kaggle
    account 8 (account 7's weekly 30 h are spent).
  - **Withheld names (D-131) leak through spelling variants:** a 1983 FSC Zina judgment prints the accused persons'
    names in its body while its parties line withholds them (the withheld list stores "Essa Khan Dhoond 2",
    "Khan-i-Zaman"; the text says "Essa Khan", "Khan-e-Zaman"); 65 of the 1,980 withheld lists hold non-names
    ("Mardan", "Abbottabad", "Advocate", "Counsel"), which over-redact. In the served text too. Training: `assemble.py`
    keeps out every example whose packet holds a judgment with withheld names (`withheld_names`; 24 in assembly-4).
  - **Language versions:** a situation's English, Urdu and Roman Urdu versions hold identical evidence in all 1,039
    groups and the writer answers each in English: replies 91% alike (median; p10 .77). **The reduction:**
    `assemble.py --languages-per-situation 2` (default) keeps at most two versions with identical evidence, the
    language dropped rotated by situation (md5), so no language is taught less: −737 examples, −15.3% of the tokens
    on assembly-4 (~50 → ~42 A100 hours a pass). Near-duplicates teach nothing new; nothing is trimmed and no form,
    law or language is lost. Tests: tests/test_finetune_assemble.py (+2).
  - Left as found: FINDINGS carries pipeline fields (`budget_chars`, `used_chars`, `max_units`, a "(… D-110)" note)
    in every prompt, served alike: removing them changes every prompt, so every answer would be regenerated; folded
    into the next full regeneration. Gazette running heads ("THE GAZETTE OF PAKISTAN, EXTRA., OCT. 16, 1976") in the
    evidence of 967 prompts: a corpus repair (L1), served alike; no reply quotes one.
- **The training program** (`tools/kaggle/qwen4_train.py`): streamed 40-layer load (meta model; shard by shard;
  experts to NF4 on the GPU expert by expert; the n-gram table into one host tensor, parts placed in numeric order as
  transformers joins them, sizes checked; each shard deleted after use; vision and MTP never read); D-311's grouped
  routing and layer-input checkpoints (`--ckpt-gpu-gib 24` on the A100); LoRA r 16 / alpha 16 (§4); AdamW 1e-4, 3%
  warm-up, cosine; batch 1 × 16; a checkpoint to Drive every 30 minutes at an optimizer-step boundary (temporary file
  then rename, last 2 kept), resumed by itself and refused if the data differ; adapter (PEFT) and held-out loss at
  the end; one log line per example.
- **Checked on CPU** (`tools/kaggle/qwen4_train_check.py`, tiny random Qwen4 written in Qwen's layout: fused
  experts, the table in 16 parts scattered over 7 files out of order): loader logits equal `from_pretrained`'s
  exactly (relative 0.0, table identical); 2 steps + checkpoint + a fresh model + 2 steps equal 4 steps exactly
  (losses and adapter); D-311's check still passes. Tokens on real rows: 5 of 5 answers decode back to the reply +
  `<|im_end|>`; the prompt ends in the served `<|im_start|>assistant\n<think></think>`.
- **Kernel fusion** (`apply_compile`, `--compile residual|layer`, class-level `torch.compile`, dynamic shapes; the NF4
  experts, DeltaNet, the sparse attention and the PLE lookup left eager in `layer`): on CPU both equal eager (loss
  identical, 50 LoRA gradients within 7e-7). **The L4 measurement is not run yet:** the Colab runtime was recycled to
  CPU. Notebook cell 6 measures it (16k and 29k, 3 steps each, equality against eager) and picks the mode for the run.
- **Notebook:** `tools/kaggle/colab/qwen4_train.ipynb`, the same cells placed in the Colab notebook: Drive, hardware,
  install, unpack + sha256 check, tokenize (cached on Drive), L4 tests (fusion benchmark; checkpoint/resume through
  Drive), the A100 80 GB run, monitor, result. One upload: `nizam-train-bundle.zip` (`tools/kaggle/colab_bundle.py`;
  provisional bundle from assembly-4 for the L4 tests, 63.9 MB; the final one follows the regenerated precedent
  answers).
- **Open:** repair the withheld-name builder (variants of a withheld name; drop non-names) and re-redact, then measure
  how many released judgments change; assembly-5 with the regenerated precedent answers and the two new rules.
- Recorded in: this entry; docs/FINETUNE-QWEN4.md §7f; nizam/domain/precedent/packet.py; tools/finetune/{assemble,
  audit_set,coverage_regen}.py; tools/kaggle/{qwen4_train,qwen4_train_check,qwen4_probe_worker,colab_bundle}.py;
  tools/kaggle/colab/qwen4_train.ipynb; tests/test_precedent_coverage_line.py, tests/test_finetune_assemble.py.

### D-312 · 2026-12-07 · The second situation round answered and graded (1,128 clean examples); assembly-4 under the 15% template cap: 4,893 steps a pass
Area: fine-tuning data (D-308, D-309; D-281 assembly) · Status: assembled; assembly-4 is the training set; waits for the lawyer spot-check (D-187)
- **Answered:** the 1,419 situation prompts of D-309 (473 each in English, Urdu and Roman Urdu: `sc2`, `ur2`, `ro2`;
  training level, no audience section) on Kaggle in four budget-limited batches (accounts 7, main, 8 and 8; 2–5.5 h
  each, all private): 2,838 replies, 0 failed, 0 prompts unstarted.
- **Graded** (`select_examples.py`, the same checks as `full1q4`: T0 with quotes located, render against the database,
  T1, T4; `finetune/sit1x/graded/chunk-00..03`): 1,851 of 2,838 replies verified (.652); clean examples **1,128 of 1,419
  prompts (yield .795)**: English 372, Urdu 382, Roman Urdu 374. Failure mix as in `full1q4` (support invalid 414,
  incomplete after verification 238, a rejected claim 244, forbidden content 68).
- **assembly-4** (`assemble.py`: assembly-3's inputs plus `sit1x/graded`; `--weight precedent=2 summary=2`,
  `--template-cap 0.15`): **4,893 examples in one pass** (assembly-3: 5,016): statute 4,205, precedent 111 (×2 = 222),
  summary 233 (×2 = 466).
  - Template cap: statute 1,168 templates dropped, 641 kept of 4,277 (15.0%; 278 of them protected as their law's only
    example). Statute questions in the scenario form 2,239 → 3,325.
  - Quota met: base-failed .40, medium or hard .786 (409 easy examples dropped). Law cap 72 (26 laws).
  - Precedent: the cap took 43 of 154 (6.1% → 4.5% of the pass); its 57 remaining templates are each their law's only
    example, so the precedent share of templates stays at 51%: the rule as D-308 wrote it (every task but summaries).
  - Checked: 0 prompts changed (`regenerate.jsonl` empty), 0 failed regrades, 0 system prompts with an audience
    section, no judgment of the Supreme Court of Pakistan as a source item (judgment headers counted by court; the 312
    mentions of the Court are High Court and other courts' paragraphs quoting it, or statutes naming it, as in assembly-3).
    Held out 74; DPO pairs 2,019. Statute median 17,240 tokens (max 33,278); longest example 57,726 (a summary).
  - Training cost: 2% fewer steps than assembly-3; D-311's ~50 A100 hours a pass stands.
- **Lawyer sheet:** `docs/finetune-review/lawyer-assembly-4.csv` (70 answers, 579 claims; 20 touch liberty, a deadline,
  custody or eviction); lawyer-assembly-3.csv withdrawn.
- **Open:** precedent is the scarcest task and lost 28% to the cap. Recommendation: keep the cap (its purpose holds) and
  restore the task with situation questions over law and judgments, as the statute round did, rather than exempting it.
- Recorded in: this entry; docs/finetune-review/; /mnt/e/nizam-data/finetune/{sit1x/graded,assembly-4}/.

### D-311 · 2026-12-07 · The two training fixes built and measured on a Colab L4: grouped expert routing (−12–15% a step) and layer-input checkpoints (16 KB a token a layer); D-310's "dequantisation dominates" corrected
Area: fine-tuning (FINETUNE-QWEN4 §7e; D-310) · Status: built and measured on the 4-layer cut; the next lever is kernel fusion
- **Owner (7 Dec):** build both fixes D-310 named and test them on an L4.
- **Built** (`tools/kaggle/qwen4_probe_worker.py`):
  - `--experts grouped`: the (slot, token) pairs are sorted by expert once (one host sync), the rows gathered once per
    32 experts (`--expert-group`), and each expert's output added with `index_add_`, in the old order. `sorted`
    (the same without the grouped gather) is kept for comparison.
  - `--mode resid`: `_HostCheckpoint`, installed on every transformers checkpointed layer: a layer keeps only its
    positional input (the hidden state with its 4 hyper-connection streams, 16 KB a token) and recomputes in the
    backward; `--ckpt-gpu-gib` keeps inputs on the GPU up to a budget, the rest on the host.
  - `census` (what the backward keeps, by shape), `--profile` (GPU time by kernel), `--grads-out`; LoRA A seeded.
- **Checked:** `tools/kaggle/qwen4_fix_check.py` on CPU (tiny random Qwen4 with DeltaNet, indexed attention, PLE,
  4 streams, MoE): sorted bit-identical to the loop, grouped to 4e-8 (also with groups smaller than the expert count),
  the host checkpoint's loss and 50 LoRA gradients identical to no checkpointing and to transformers' checkpointing.
  On the L4: loss identical; gradients within the old code's own run-to-run noise (sorted, host checkpoint) or within
  twice it (grouped: median 9.4e-4 against 4.8e-4).
- **Measured on the L4 (4 layers):** 16k tokens 8.17 → 6.92 s a step, 29k 15.05 → 13.20 s, peak unchanged; the host
  checkpoint stores exactly 16 KB a token a layer (old offload grew with length, ~5×) and fits 29k where offload ran
  out of memory. The first version of grouped (all experts in one gather) was faster (6.69 s) but ran out of memory
  at 29k (the gathered rows lived through the whole loop): replaced by the 32-expert groups.
- **Correction (D-310):** the step time was not the NF4 dequantisation, which D-310 named without a profile. The
  profile shows 256 zero-filled full-size gradients a layer from the per-expert gather; the syncs were worth 5%. After
  the fix the remaining time is transformers' Qwen4 code (fp32 hyper-connection arithmetic, dtype copies, the
  248k-vocabulary log-softmax). Estimate: ~38 s a step at the median length on an A100, ~50 A100 hours a pass (from
  ~60). The first test comparison was void: without a seed, LoRA A differed per run (median 1.4 between identical
  runs); seeded and re-run.
- **Next:** kernel fusion (`torch.compile` on the decoder layer) measured on the L4 before any paid run; then the
  streamed 40-layer load on an A100 80 GB (D-310).
- Recorded in: `docs/FINETUNE-QWEN4.md` §7e; `tools/evidence/qwen4-colab-probe-2026-12-07/L4-fixes.md`;
  `tools/kaggle/qwen4_probe_worker.py`, `tools/kaggle/qwen4_fix_check.py`.

### D-310 · 2026-12-07 · The Qwen4 training probe on a Colab A100 40 GB: training works; 40 GB cannot hold the longest examples; two fixes before a paid run
Area: fine-tuning (FINETUNE-QWEN4 §7d; D-272, D-275) · Status: measured; the run needs an A100 80 GB and two engineering items
- **Owner (7 Dec):** a Colab A100 40 GB was available; use it or disconnect. Used for the training rows §7c could
  not measure (a T4 cannot run fla's DeltaNet backward).
- **Ran:** the 4-layer cut (real weights, NF4 experts, block attention, LoRA r 16, bf16), a length ladder to 57,726
  tokens (the longest assembled example), 1- and 2-layer slopes, a 6-step loss run and save/resume in a fresh
  process. Content synthetic at real lengths (copying a training example through notebook cells risked a silent
  error; memory and time depend on length, not wording). About 20 minutes of A100 time.
- **Measured:** training runs (166,912 bytes shared memory per block); every LoRA B gets a gradient; the loss falls
  and a resumed run continues. Peak: 4 layers 13.3 GiB at 16k, 27.3 at 41k, out of memory at 57,726; **one layer
  alone 28.1 GiB at 57,726**. Offload saves under 0.7 GiB and costs ~86 MB host memory per 1,000 tokens per layer.
  ~1.1 s per layer per step at 16k, set by the per-expert NF4 dequantisation loop.
- **Decided:** (1) A100 40 GB cannot train the set without cutting examples (owner: nothing is cut): the run needs
  an A100 80 GB. (2) Before any paid run: one dequantisation and one grouped matmul per layer's experts (else ~70
  A100 hours a pass), and checkpoints that offload only each layer's residual input. (3) Still to measure at full
  depth on the 80 GB card: a streamed 40-layer load (the bf16 model and the 41 GB table do not fit 83.5 GiB RAM
  through `from_pretrained`), seconds per step, GGUF conversion. Fine-tuning stays the last step (D-275).
- Recorded in: `docs/FINETUNE-QWEN4.md` §7d; `tools/evidence/qwen4-colab-probe-2026-12-07/` (driver, worker, figures).

### D-309 · 2026-12-07 · Audience modes come from the served prompt only; the training set keeps its answers at the training level (no regeneration under modes, no anchor)
Area: fine-tuning data, L4 prompt (owner; supersedes D-308's regeneration under modes) · Status: built; the 500 new situations are being answered at the training level, then assembly-4
- **Owner (7 Dec):** do not regenerate the set under four modes. Handle the modes by the prompt and its rules; keep
  every existing answer; cap templates at assembly; answer the new situations (rw2) under the same prompt as the
  rest of the training set. The owner then declined the proposed anchor (a few examples per mode as insurance):
  no mode examples are trained.
- **Why it works:** a served prompt's audience section is compiled after the policy, and the packet, schema, handles
  and checks are identical across modes (D-308). The fine-tune teaches the task (quote first, grounded claims,
  register); the section tells the tuned writer how to word them. Risk recorded: a model tuned only on prompts
  without the section may follow it less well than the base did. It is measured after training with the same 160
  probe prompts (below); if a mode regresses, the remedy is a small mode set, decided then.
- **Built:**
  - `contracts.TRAINING_READING_LEVEL = "plain"` (a legacy level: it compiles no audience section, D-308). Every
    training tool compiles at it: `build_prompts`, `full_export`, `generate_candidates`, `precedent_round`,
    `recompile_chunks`, `rewrite_import`, `trim_examples`. Without this, the compiler's default (citizen, D-308)
    would give every re-check a citizen section and `assemble.py` would mark every stored example
    `prompt_changed`.
  - `assemble.py` re-checks each example at its record's `reading_level`, else the training level.
  - `rewrite_import.py`: a later round's rewrite id gives its round to the qid (`rw2-0001` → `sc2-0001`,
    `ur2-0001`, `ro2-0001`); round 1's qids (`sc-0001`) are already trained, and the same qid twice would overwrite
    an example. It records the prompt's policy version.
  - `mode_export.py` (new): exports training prompts for generation; `--legacy` compiles at the training level (the
    per-mode weights stay for a later mode set, unused now).
  - The regeneration under modes (`regen1`) is abandoned before any push: no GPU time was spent on it.
- **Checked:** statute chunk-00 recompiled at the training level is byte-identical to its stored prompts (sha256
  `022ba933…`); every stored example in assembly-3's sources compiled again as `assemble.py` does equals its
  stored prompt: 5,558 of 5,558 (statute 5,110, law + judgment 184, summaries 264), 0 `prompt_changed`. Tests: `test_finetune_assemble.py`
  writes its fixtures at the training level as the tools do, +1 (stored prompts are re-checked at the training level,
  not the citizen default); all generation and fine-tune suites pass.
- **Probe (prompt-only modes on the base writer, Qwen4-35B-A3B Q4_K_M; 40 training questions × 4 modes, k=1):**

  | mode | verified | clean | words/claim | claims > 30 words | term retention |
  |---|---|---|---|---|---|
  | citizen | 30/40 | 26 | 26.9 | 28% | .835 |
  | lawyer | 28/40 | 26 | 33.8 | 57% | .939 |
  | judge | 24/40 | 22 | 34.5 | 60% | .933 |
  | student | 26/40 | 20 | 34.0 | 57% | .871 |

  - Citizen is plainly different: shorter claims, fewer statutory words, the worry answered first. Read: the
    factories question gets "not allowed without the permission of Government" for citizen and the rule-making
    power with its proviso, verbatim, for the other three.
  - Lawyer, judge and student read nearly alike on most questions; student defines terms more often (lower term
    retention). The three professional sections differ less in practice than on paper.
  - Judge loses most to `T0 SUPPORT_INVALID` (11 of 40: long verbatim-like claims whose quote span is not exact).
    40 questions per mode: differences of a few replies are within noise.
- Recorded in: this entry; `nizam/generation/contracts.py`, `tools/finetune/{assemble,rewrite_import,mode_export}.py`
  and the training tools; `/mnt/e/nizam-data/finetune/audprobe/graded.json`.

### D-308 · 2026-12-07 · Four audience modes (citizen, lawyer, judge, student); template questions capped at 15%; more situation questions
Area: L4 contract and prompt, fine-tuning data (owner; docs/13 reading control; D-281) · Status: modes and cap built; probe done; the regeneration under modes superseded by D-309 (modes from the served prompt only)
- **Owner (6–7 Dec):**
  - the writer writes for the reader's audience: very simple for a member of the public, the law's words for a
    lawyer, different again for a judge and for a law student, while citations and the answer pattern stay the
    same, and the fine-tune teaches this;
  - fewer template questions ("What does the law say about X?" was 41% of statute examples), capped at 15%;
  - more situation questions where no law is named;
  - build the modes, probe them, then regenerate and re-assemble end to end on every available account.
- **Built:**
  - **Contract:** `READING_LEVELS = (citizen, lawyer, judge, student)`, default **citizen**. The levels before D-308
    (plain, professional) stay valid only so a recorded run replays byte-identically; they compile no section.
    **0156** lets generation_run record the four.
  - **Prompt:** one audience section per mode (`prompt.AUDIENCE_ANSWER`, `AUDIENCE_SUMMARY`, version `aud/1`;
    policy version `…+aud/1-<mode>`), compiled last.
    - The packet, schema, evidence handles, quotes and every check are identical across modes. Only the claims'
      wording changes, and every section restates the rules (quote first, no citation in a claim, no advice).
    - Citizen: plain sentences of about 25 words, the worry answered first, a legal term explained where the quote
      uses it, never thinner (every condition, limit and amount kept).
    - Lawyer: statutory terms, rules by elements, provisos and "subject to" explicit, concise.
    - Judge: neutral, framed by the issues and ingredients, what the law requires, permits or forbids; never how to
      decide.
    - Student: the structure and the why, terms defined, accuracy first.
  - **Summaries** are made per audience: the pipeline key ends with the mode (`summary.pipeline_key(model, mode)`,
    `mode_of`), the worker passes it, and `GET /v1/precedent/judgments/{id}/summary` takes `?mode=` (default
    citizen). The 31 summaries stored under the old key are no longer served until regenerated. The OpenAPI and Dart
    contract are regenerated.
  - **Template cap:** `assemble.py --template-cap 0.15` (default). Template questions (`is_template`) are at most
    15% of a task's examples; a template that is its law's only example is kept (breadth); the rest are dropped at
    random.
  - **More situations:** `rewrite_export.py --exclude --law-cap --prefix` takes a second round of seeds. 500 seeds
    (`finetune/rw2`, none from round 1), rewritten on Kaggle as a person's situation in English, Urdu and Roman
    Urdu (1,500 prompts), through the GPU retrieval path (`gpu_import.py`, D-236).
  - **Probe:** `tools/finetune/audience_probe.py`: 40 training questions (20 situations, 10 templates, 10 Urdu or
    Roman Urdu) × 4 modes = 160 prompts, graded per mode (verified, clean, term retention, words per claim).
- **Why every prompt changes:** each prompt now carries an audience section, so the existing answers no longer match
  their prompts (D-281.4: the owner is told, and approved the full regeneration on 7 Dec).
- **Tests:** `tests/test_generation_d308_audience.py` (6: each mode adds only its section, same schema and evidence;
  legacy compiles none; default citizen; the rules kept in every section); `tests/test_finetune_assemble.py` (+1:
  the cap, breadth protected). Five tests pinning the old version strings were updated to include the default
  audience. All generation, summary, fine-tuning and API suites pass.
- **Recorded in:** this entry; nizam/generation/{contracts,prompt}.py; infra/postgres/migrations/0156;
  nizam/domain/precedent/summary.py, nizam/workers/summary_jobs.py, nizam/api/precedent.py;
  tools/finetune/{assemble,rewrite_export,audience_probe}.py; docs/05 (the request contract, as built);
  openapi/library-preview.json.


### D-307 · 2026-12-06 · The author's second read of the training set: T1_QUALIFIER for dropped "subject to" qualifiers; assembly-3
Area: L4 checks (T1) and fine-tuning data (D-306) · Status: built and applied (owner asked for the read and fixes, 6 Dec); assembly-3 is the training set
- **Owner (6 Dec):** read the full set again for problems, fix what can be fixed for the dropped conditions, and say
  whether more or different examples would improve the fine-tune.
- **Measured, then read by the author** (heuristics to find candidates, reading to judge them):
  - **Quote holds a condition the claim lacks:** 763 flagged (2.9% of quoted claims). Of 15 read, 1 real drop, 3
    mild, 11 not drops (provisos, "if any", a condition restated in other words). Real drops are about 0.5% of
    claims; **a broad check would refuse about four correct claims for each real one**, so none is added. Left to
    the lawyer's read.
  - **"Subject to" qualifiers:** of 12 read, 7 were real drops ("Subject to sections 10 and 13, the Court may award
    mesne profits" as an unqualified rule; "subject to the provisions of sub-section (3)" on a widow's share;
    "subject to regulations" on iddat benefit). **Built: T1_QUALIFIER** (`t1.dropped_qualifier`): a claim whose own
    quoted words carry a substantive "subject to" qualifier must keep it. Excluded: the boilerplate "subject to the
    provisions of this Act/Ordinance", "a person subject to this Act", "on any subject to any public servant";
    conflict and coverage claims; a summary's narrative blocks (it applies to answers and a summary's law_applied).
    Of the 12 it rejected on a fresh read, 10 were real drops (about 83% precision); 59 claims in assembly-2. It
    applies in service too: a rule read without its qualifier misleads, as a failed qualification already does
    (T4).
  - **Weak anchors** (a short lead-in quote while the claim lists the provision's items): 3.5% of claims; faithful in
    those read. List items are checked only for numbers, modality, negation and place. Left to the lawyer's read.
  - **Knowledge from outside the evidence:** naming what sections 20, 49 and 86 are about where the provision gives
    only their numbers. True in that case, against policy, and not checkable reliably. Lawyer.
- **Re-selected and re-assembled (assembly-3):** **4,629 examples, 5,016 steps** in one pass:
  - statute 4,242 (84.6%; base-failed 41.6%; quota dropped 290 easy);
  - law + judgment 154 (×2 = 308, 6.1%);
  - summaries 233 (×2 = 466, 9.3%).
  2,067 DPO pairs; 0 cut claims, foreign script, repeated claims, duplicate prompts or T1_QUALIFIER drops (outside
  the summary blocks it exempts); longest 57,726 tokens. Lawyer sheet: `docs/finetune-review/lawyer-assembly-3.csv`
  (70 examples, 566 claims; full sources); lawyer-assembly-2.csv withdrawn.
- **More examples, recommended (owner to confirm; GPU quota permitting):**
  - a second round of 3 replies for the ~310 law + judgment questions that gave no example (expected +80–100; the
    weakest behaviour is ignoring the judgment);
  - a third summary round of ~300 judgments (+~140).
  Not now: H5 (earlier date, after round 1 as planned), long-judgment sections (8 clean), more statute examples
  (ample).
- **Tests:** `tests/test_generation_d306_checks.py` (+1: the qualifier, its exclusions). All generation, summary and
  fine-tuning suites pass. Statute prompts are byte-identical.
- **Recorded in:** this entry; nizam/generation/t1.py; docs/finetune-review/; /mnt/e/nizam-data/finetune/assembly-3/.

### D-306 · 2026-12-06 · Training-set audit fixes: new checks, the quota, one example per prompt, the named-law tie-break; assembly-2
Area: L4 checks (T0, T1) and fine-tuning data (D-233, D-281, D-303–D-305) · Status: built and applied (owner approved, 6 Dec); assembly-2 is the training set
- **Owner (6 Dec):** asked for an in-depth check of the whole training set for flaws, whether each finding is a flaw
  or by design, and approved fixing all of them. A reader's preliminary pass over the lawyer sheet
  (lawyer-assembly-1.csv) raised further defects, verified here across the whole set.
- **Flaws, now fixed:**
  1. **Claims cut off by the decoder: 276 in clean examples** ("...under the Press and Publica-t"). The schema caps a
     claim at 400 characters, schema-bound decoding stops the string there, and no check noticed; a cut claim can
     lose the condition that qualifies it. The limit counts escapes and soft hyphens differently, so cuts also fell
     at 398–399. **T0** now refuses a text at the limit, or within 3 characters of it without ending a sentence, for
     claims and for missing-fact questions. These were reaching users too.
  2. **Chinese characters in claims: 26** ("the Code of Criminal它"). **T0** refuses Chinese, Japanese or Korean
     script (`foreign_script`); Urdu is unaffected.
  3. **Evidence handles in claim text** ("as cited in E23", from summaries): T0 `handle_in_text`.
  4. **The same claim twice in one reply: 22.** T0 refuses a repeated claim.
  5. **"Only if" where the source says "if"** (the reader's flag). **T1_EXCLUSIVE:** a claim's only, solely or
     exclusively needs an exclusive construction in its sources (only, unless, except, save, other than, a
     "no person" rule, "not ... without/until/before"). Negation stays whole-item (D-204): a "No person shall" stem
     carries it for a clause quoted below, and forcing it into the quote would refuse correct claims.
  6. **Duplicate prompts: 78** (two question sets built the same question and packet). `assemble.py` keeps one
     example per prompt.
  7. **FINETUNE-PLAN §3's quota (D-233) was never applied:** only 27% of statute examples came from prompts the base
     writer failed. `assemble.py` applies it (at least 40% base-failed, at least 35% medium or hard; easy-on-both
     examples dropped at random), only for tasks with difficulty tiers. Without tiers the medium/hard share can
     never be met, and the first version would have dropped most law + judgment and summary examples; a test now
     holds this.
  8. **Questions naming no law answered as if one Act were "the law"** (60% of 912; the questions themselves are by
     design, D-207's citizen form). `select_examples.py` breaks ties among clean replies toward the one naming its
     law (`names_its_law`).
  9. **The lawyer sheet cut sources at 1,500 characters** (115 quotes not findable). The sheet now carries full
     sources, and `docs/finetune-review/README.md` defines every column and "faithful".
- **By design, kept:** 7,509 quote-less supports in `short_answer` and `coverage_limit` (the policy exempts them; the
  3 elsewhere sit beside a quoted support); H5, the earlier-date family, is built after round 1 (FINETUNE-PLAN §2).
- **Read by the author (not by script):** a mine-worker statute answer (faithful, but drops the quote's "if she is
  entitled"); a CrPC law + judgment answer (correct, but lists whipping, which may have been abolished, so a
  currency question for the lawyer; and one interpretation claim anchored on an FIR's date); a Sindh rent summary
  (excellent); an Urdu land-rights question (very good, but its short answer names no Act). Dropped conditions,
  weak anchors and a wrong actor cannot be checked mechanically; they are what the lawyer's read decides. The
  reader flagged 23 of 573 claims (4%) as candidates.
- **Re-selected** every graded chunk under the new checks: statute 5,538 → 5,160, law + judgment 211 → 189,
  summaries 285 → 264.
- **assembly-2:** **4,595 examples, 4,985 steps** in one pass:
  - statute 4,205 (84.4%; base-failed 41.5% after the cap; quota dropped 371 easy; gold 244; cap 200; duplicate
    prompts 78);
  - law + judgment 157 (×2 = 314, 6.3%);
  - summaries 233 (×2 = 466, 9.3%).
  2,046 DPO pairs; 74 held out; 0 prompts changed; 0 Supreme Court items; longest 57,726 tokens. The defect checks
  find 0 cut claims, 0 foreign script, 0 repeated claims, 0 duplicate prompts.
- **Lawyer sheet:** `docs/finetune-review/lawyer-assembly-2.csv` (70 examples, 574 claims, full sources);
  lawyer-assembly-1.csv withdrawn.
- **Tests:** `tests/test_generation_d306_checks.py` (5); `tests/test_finetune_assemble.py` (+1: one per prompt, the
  quota); `tests/test_finetune_precedent_select.py` (+1: the named-law tie-break). All generation, summary and
  fine-tuning suites pass. Statute prompts are byte-identical; the checks touch no prompt.
- **Recorded in:** this entry; nizam/generation/{t0,t1}.py; tools/finetune/{assemble,select_examples,review_sheet}.py;
  docs/finetune-review/; /mnt/e/nizam-data/finetune/assembly-2/.

### D-305 · 2026-12-06 · The training set assembled (assembly-1): 5,332 examples, 5,762 steps in one pass; the lawyer's sheet
Area: fine-tuning data (D-281, D-303, D-304) · Status: assembled; waits for the lawyer spot-check (D-187) and the Colab probe
- **Inputs:** statute 5,538 examples (20 chunks, re-selected with D-304's tie-break), law + judgment 211 (P3),
  summaries 285 (round 1: 140 of 362 judgments; round 2: 145 of 304, 48%).
- **Assembled** (`assemble.py --weight precedent=2 summary=2`, 7 minutes):
  - prompts changed 0, so `regenerate.jsonl` is empty; every reply re-graded clean; Supreme Court items 0.
  - **Statute 4,902** (gold 260, cap 333 in 68 laws, held out 43); **law + judgment 178** (gold 32, held out 1);
    **summaries 252** (held out 33).
  - **In the one pass: 5,762 steps.** Statute 4,902 (85.1%), law + judgment 356 (6.2%, ×2), summaries 504 (8.8%,
    ×2).
  - 1,661 DPO pairs (statute 1,343, law + judgment 106, summaries 212). 77 held-out examples for choosing the
    checkpoint.
  - Summary courts: all 11 outside the Supreme Court (AJK SC 43, LHC 39, IHC 35, PHC 33, SHC 32, AJK HC 28, GB SAC
    27, FCC 19, FSC 14, BHC 8, GB CC 7).
  - Tokens (median / p90 / max): statute 17.1k / 25.0k / 34.6k; law + judgment 24.1k / 33.0k / 41.1k; summaries
    10.2k / 27.8k / **57.7k**.
- **The Colab probe's ladder now goes to 57,726 tokens** (FINETUNE-QWEN4 §7 updated): nothing is cut (§4).
- **D-304's tie-break, measured on the same questions:** statute `conditional_application` 222 → 319, `procedure`
  278 → 386; summary `law_applied` 29 → 30. A summary rarely has a second clean reply that carries law_applied, so
  only the fine-tune itself, or more candidates, raises it. Example counts per chunk were unchanged.
- **The lawyer's sheet (D-187):** `docs/finetune-review/lawyer-assembly-1.csv` (`review_sheet.py lawyer-set`).
  70 examples (statute 40, half of them high-risk; law + judgment 15; summaries 15), 573 claims. Each claim is
  shown with its citation as the database renders it, the quoted words and the source's words; the lawyer fills
  `faithful` (Y / N / PARTLY) and `problem`. Acceptance: at least 97% of claims faithful. A failing class is fixed
  in the rule that let it through, before training.
- **Next, both needing a person:** the lawyer's read; the Colab probe (the 40-layer load, the 57.7k ladder, seconds
  per step, the adapter's GGUF conversion). Then upload privately, train one pass, convert, and measure the tuned
  model against the base on held-out laws, golden dev, P2, S-4 and S-6, then golden test once.
- **Recorded in:** this entry; /mnt/e/nizam-data/finetune/assembly-1/ (train, heldout, dpo_train, report.json; 419
  MB); docs/finetune-review/lawyer-assembly-1.csv; tools/finetune/review_sheet.py; docs/FINETUNE-QWEN4.md §7.

### D-304 · 2026-12-06 · Two fixes to the training mix: under-shown blocks preferred, the two small tasks shown twice
Area: fine-tuning data (D-233, D-281, D-303) · Status: built (owner approved both, 6 Dec); applied in the final assembly
- **Owner (6 Dec):** asked whether the training set is good or skewed; approved both fixes proposed from the dry run
  (D-303).
- **Skew 1, task mix:** statute 94.2%, law + judgment 3.4%, summary 2.4%. In one pass the writer would meet a summary
  once in about 40 steps, while the faults left to teach (ignoring the judgments, citations typed into summaries)
  sit in the small tasks.
  **Fix:** `assemble.py --weight precedent=2 summary=2`. Each verified example of those tasks appears twice in the
  one shuffled pass, about 13% together once summary round 2 lands. Held-out examples and DPO pairs are not
  repeated. The report gives each task's examples, weight, appearances and share.
- **Skew 2, rejection sampling keeps what the base writer already does well:** only 29 of 123 kept summaries carry
  `law_applied` (most law-applied claims typed a section number and were refused); statute answers carry 227
  `conditional_application` and 302 `procedure` blocks in 4,902. The tuned writer could learn to leave these out
  rather than write them right.
  **Fix:** `select_examples.py` breaks ties among clean replies toward the one carrying the task's under-shown blocks
  (`rich_blocks`): a summary's `law_applied` where the packet holds a provision, an answer's
  `conditional_application` and `procedure`. Its order: after the open question's deciding fact, before term
  retention (D-233). Every reply in the choice is clean, so no quality is traded. Every graded chunk is re-selected
  with it.
- **Tests:** `tests/test_finetune_precedent_select.py` (+2: the reply with a procedure block is chosen; law_applied
  counts only where the judgment applied a provision); `tests/test_finetune_assemble.py` (+1: weights repeat a task's
  examples and the shares count the copies). All 63 fine-tuning tests pass.
- **Recorded in:** this entry; tools/finetune/{select_examples.py, assemble.py}.

### D-303 · 2026-12-06 · The training-set assembly tool, and a dry run: 5,203 examples, every prompt unchanged
Area: fine-tuning data (D-281, D-286, D-292; FINETUNE-QWEN4 §4) · Status: tool built; the final assembly runs when summary round 2 lands
- **Built:** `tools/finetune/assemble.py`, D-281's one assembly over the three tasks. Each example passes again,
  against today's corpus and code:
  1. its prompt compiles byte-identical from its stored packet (else it goes to `regenerate.jsonl`, never trained);
  2. its reply re-grades clean, and a law + judgment reply still keeps a judgment claim (D-286);
  3. no Supreme Court judgment is in its packet (ai-train=no);
  4. it does not rest on a golden gold unit (D-211);
  5. held out by law (md5 % 10, the export's rule) in every task alike, and summaries by judgment;
  6. at most 12 examples per law within a task (D-235), base-failed and hard examples first.
  **Nothing is trimmed** (owner; FINETUNE-QWEN4 §4). This supersedes `trim_examples.py`'s distractor trimming
  (D-209) for the final set. The DPO pairs pass the same bars; the rejected reply must still fail.
- **Dry run** (statute 20 chunks, P3, summary round 1; about 40 minutes local):
  - prompts changed 0, re-grades failed 0, Supreme Court items 0.
  - Trained: **statute 4,902** of 5,538 (gold 260, cap 333 in 68 laws, held out 43); **law + judgment 178** of 211
    (gold 32, held out 1); **summary 123** of 140 (held out 17). Total 5,203: 94.2% / 3.4% / 2.4%.
  - DPO pairs kept: 1,343 + 106 + 99. 251 rejected replies now pass the checks and are dropped.
  - Tokens (median / p90 / max): statute 17.1k / 25.0k / 34.6k; law + judgment 24.1k / 33.0k / 41.1k; summary
    10.2k / 28.9k / **48.9k**. The Colab probe's ladder reached 29,273 tokens (FINETUNE-QWEN4 §7). It must reach
    about 49k before training, because nothing is cut.
  - Summary courts: all 11 outside the Supreme Court (AJK SC 20 down to GB CC 5). Statute forms: scenario 2,494,
    citizen 911, professional 815, and others. Tiers: hard 2,252, easy 1,529, medium 1,121.
- **Open for the final assembly:** the mix. One pass, no duplication is the default (FINETUNE-QWEN4 §4: one pass
  first). Whether the two small tasks (about 6% together after round 2) are weighted up is decided there, with the
  shares recorded.
- **Tests:** `tests/test_finetune_assemble.py` (5): a clean example trains and the mix is reported (a law + judgment
  example takes its statute question's law); a changed prompt is regenerated, not trained; a dropped judgment claim
  and a gold example are dropped; a Supreme Court judgment never enters; a held-out law is held out and the cap
  holds.
- **Recorded in:** this entry; tools/finetune/assemble.py; /mnt/e/nizam-data/finetune/assembly-dryrun/report.json.

### D-302 · 2026-12-06 · A summary's citations open their source in the app
Area: L7 client (D-294; INV-1) · Status: built
- **Gap found:** D-294 showed each summary citation (the record's own label, e.g. "Constitution of the Islamic
  Republic of Pakistan, 1973, Art. 199") as plain text, so a reader could not open it.
- **Built:** `_CitationLink` in the judgment screen's summary section, with a 48 dp target and a screen-reader label.
  - A provision opens the law at that unit as served on the chosen date (`/provision/{unit}`).
  - A judgment paragraph opens the judgment with that paragraph highlighted (`/judgment/{id}?paragraph=`).
  The label, section number, title and year are rendered from records. The writer never types them (INV-1, docs/05);
  it cites the item by handle, and the renderer turns the handle into this link.
- **Tests:** `test/precedent_test.dart`: tapping a summary's provision citation opens `/provision/<id>`. All 40 app
  tests pass; `flutter analyze` is clean.
- **Recorded in:** this entry; apps/mobile/lib/presentation/judgment.dart, apps/mobile/test/precedent_test.dart.

### D-301 · 2026-12-06 · Summary training round 1: 140 examples from 362 judgments; a second round of 304; S-6 on section/2
Area: fine-tuning data for the summary task; long judgments (D-297, D-299) · Status: round 1 graded; round 2 generating; S-6 waits for the fine-tune
- **Round 1 graded** (`select_examples.py`, task judgment_summary, D-292): 362 non-Supreme-Court judgments × 3
  replies = 1,086 replies.
  - 232 clean (21.4%), 161 verified with a claim dropped, 411 refused for forbidden content (37.8%: provision
    numbers, law years and dates written into claims), 250 with a quote not found (23%), 32 incomplete.
  - **140 examples** (38.7% of judgments; per chunk 31–46%), 121 DPO pairs. My estimate in D-297 was 270–300. The
    replies at temperature 0.7 are clean less often than S-4's temperature-0 reply (21% against 37%).
- **Decision (recommended option):** 140 examples are thin beside 5,538 statute and 211 law + judgment examples for a
  task with its own schema. So **a second round**: 304 more judgments (seed `sumtrain-2`, none in round 1 or S-4,
  10 courts, the GB Chief Court's 22 judgments now all used), 3 replies each, in 3 chunks on accounts 3, 4 and 7. It
  should give about 120 more examples.
- **S-6 on section/2 (D-299's revision):**
  - 14 of 72 sections verified (section/1: 11).
  - Repeated claim ids went from 15 to **0**; authority words from 11 to 8.
  - Provision numbers (18), quotes not found (15), law years (7) and dates (7) remain: the same faults as for whole
    judgments.
  - Judgments with at least half their sections verified: 6 of 26 (was 3). With every section verified: 0, so none
    joins.
  - **Long-judgment summaries wait for the fine-tune**, which teaches exactly these faults. They are the 64
    summarisable long judgments, about 0.1% of the corpus; until then their route state is `not_summarised`. The 8
    clean section replies are too few to be a training stratum of their own; section prompts are left to the whole-
    judgment examples to generalise to, and are measured again after training.
- **Recorded in:** this entry; /mnt/e/nizam-data/finetune/sumtrain1/graded/, sumtrain2/, s6long2/graded.json.

### D-300 · 2026-12-06 · P3 graded: 211 law + judgment examples; a third of verified answers ignore the judgments
Area: fine-tuning data, law + judgment answers (D-276, D-284, D-286, D-292) · Status: done; joins the single training set (D-281)
- **What ran:** 498 combined prompts (law packet plus the judgments that passed the situation gate; Supreme Court
  excluded; `nizam.policy/8+j2`, 64k slots), 2 replies each by Qwen4 on Kaggle (accounts 3 and 4). All 996 replied;
  3 were cut off.
- **Graded** with `select_examples.py` under D-286's rule: an example is a clean reply that keeps at least one
  rendered judgment claim (D-292 put the rule in code).
  - **765 of 996 verified (76.8%).**
  - **211 examples (42.4% of prompts)**, 135 DPO pairs.
  - **271 verified replies kept no judgment claim** (`VERIFIED_NO_JUDGMENT_CLAIM`): clean answers from the law alone,
    with the judgments given but unused. They are never SFT targets. As DPO rejected replies against a reply that
    uses the judgment, they teach the behaviour D-276 asks for.
  - Other failures: 187 verified with a rejected claim (T1 applies, quantities and the like), 76 incomplete, 90
    refused at T0 (invalid support 69, forbidden content 21), 13 drafting conventions broken.
- **For assembly (D-281):** about 3.5% of the examples gathered so far are law + judgment (211 beside 5,538 statute;
  the summary candidates are still running). Whether to weight them up is the assembly's decision, recorded with
  the mix.
- **Recorded in:** this entry; /mnt/e/nizam-data/finetune/p3/graded/chunk-0{0,1}/report.json.

### D-299 · 2026-12-06 · S-6 measured on section/1: no long judgment joined; the section addendum is revised (section/2)
Area: L4 summary task, long judgments (D-295, D-296) · Status: section/2 built and re-running on Kaggle (account 6); its result is the next entry
- **Measured (section/1, base Qwen4):** 26 long non-Supreme-Court judgments, 72 section prompts, all replied.
  - **11 of 72 sections verified** (15%), against 49% for whole judgments (S-4).
  - **0 of 26 judgments joined:** every judgment had at least one section refused at T0, and joining needs every
    section (D-295).
  - The T0 refusals:
    - forbidden content 38: provision numbers, law titles with years, dates, and authority words ("persuasive",
      "binding", "followed", "overruled", "controlling", 14);
    - support invalid 23, of which **17 replies repeated claim ids**, restarting C1 in each block. That never
      happened in the 63 whole-judgment replies.
- **Why section prompts fail more:**
  - Long judgments discuss many precedents. The policy's rule 5 forbids authority words for "this judgment", and the
    writer applies them to the judgments the court discusses, which T0 refuses everywhere.
  - The id restarts look like the long context losing the numbering.
- **Change: section/2.** Two rules added to the section addendum only:
  - number claims and blocks once through the whole reply;
  - rule 5 covers every judgment the court discusses: say what the court did with it ("relied on", "distinguished",
    "did not apply"), never the authority words.
  The whole-judgment policy is unchanged (all 63 S-4 prompts recompile byte-identical). The summary training
  candidates now generating (D-297) are whole-judgment prompts and stay valid. Statute prompts are byte-identical.
- **Not changed:** every section must still verify before joining. The holding requirement alone would not stop a
  joined summary from leaving out a section that decided the case. The base writer's per-section rate is what
  fine-tuning raises. Section examples join the training set only from non-Supreme-Court judgments.
- **Recorded in:** this entry; nizam/generation/prompt.py (SUMMARY_SECTION, `nizam.summary-policy/1+section/2`);
  tests/test_judgment_summary_s6.py; /mnt/e/nizam-data/finetune/s6long/graded.json (section/1), s6long2 (section/2).

### D-298 · 2026-12-06 · The statute training candidates rebuilt on Qwen4: 20 chunks, 5,538 clean examples
Area: fine-tuning data (D-273, D-274, D-278, D-281) · Status: done; the statute part of the single training set is generated
- **What ran:** every statute training prompt of the full export (`finetune/full1q4`, 20 chunks, 6,389 prompts) with
  2 replies each by Qwen4-35B-A3B Q4_K_M (thinking off), on Kaggle across all seven accounts (sched3, the queue
  rule). No reply failed.
- **Graded** (`select_examples.py`, the served checks; D-211, D-233, D-235):
  - **12,778 candidates, 9,640 verified (75.4%).** Per chunk, 73.8–75.2%.
  - **5,538 clean examples** (86.7% of prompts give one; per chunk 84.9–86.7%).
  - **1,724 DPO pairs.**
  - Qwen3.8-27B gave 77–84% clean on the chunks both ran (D-278). Qwen4 gives 85–87%.
- **Still to come before assembly (D-281):** P3 (law + judgment, 498 prompts, graded with the judgment-claim rule,
  D-292), the summary candidates (D-297), and the long-judgment sections (S-6). The training set is assembled once,
  from all of them, with the quota rules (D-233), and SC text never enters it (ai-train=no).
- **Recorded in:** this entry; /mnt/e/nizam-data/finetune/full1q4/graded/chunk-*/report.json.

### D-297 · 2026-12-06 · Summary training candidates: 362 non-Supreme-Court judgments, 3 replies each
Area: fine-tuning data for the summary task (D-279, D-281, D-296) · Status: generating on Kaggle; graded with select_examples when it lands
- **Decision (owner delegates to the recommended option):** the summary task's training candidates are generated now,
  beside the statute and law + judgment data. They join the single training set assembled at the end (D-281).
  - **Sample:** up to 13 judgments per court per length band (short ≤ 15k, medium ≤ 50k, long ≤ 150k characters),
    seed `sumtrain-1`. That gives 362 judgments from all 11 courts other than the Supreme Court (140 short, 130
    medium, 92 long). S-4's dev judgments are excluded, so the dev measure stays clean. The Supreme Court is never
    sampled (ai-train=no, D-144).
  - **Three replies a judgment:** the first at temperature 0, the others at 0.7, as the statute chunks. At S-4's 37%
    clean rate, about three in four judgments should yield an example, about 270–300 summary examples.
  - **4 chunks** (100, 100, 100, 62) on accounts 6, 5, 2 and main, pushed one after another under the queue rule.
    The largest prompt is 174,309 characters, in a 64k slot with 8,000 tokens to reply.
- **Selection:** `tools/finetune/select_examples.py` reads each prompt's task (D-292). A summary example is a clean
  reply (verified, every claim passing); among clean replies, the one keeping most of the judgment's and the law's own
  terms is chosen (D-233). Rejected replies give DPO pairs, as for the law.
- **Tool:** `summary_e2e.py sample --k 3 --temperature 0.7 --chunk-size 100`. The k > 1 config carries a 10-hour
  budget, so a session ends with its output saved.
- **Recorded in:** this entry; tools/kaggle/summary_e2e.py.

### D-296 · 2026-12-06 · Judgment summaries S-4 measured: Qwen4 verifies 31 of 63; T0's quote locator skips private-use glyphs
Area: L4 evaluation of the summary task (D-288–D-295) · Status: S-4 done (dev; read by the author); the 31 verified summaries are stored and served
- **The run:** Qwen4-35B-A3B (Q4_K_M, thinking off, 64k slots, max 8,000 tokens) summarised the 63-judgment dev
  sample (11 courts other than the Supreme Court; 22 short, 21 medium, 20 long). Its prompts kept the disposition from
  the writer (D-293). All 63 replied, none cut off (longest 2,130 tokens).
- **Graded through the served checks (T0, render, T1 with the outcome check, T4):**
  - **31 verified** (49%): short 13 of 22, medium 10 of 21, long 8 of 20. **23 clean** (every claim passed: the
    training rule).
  - 2 incomplete (no verified holding).
  - 30 refused at T0, where one bad claim refuses the whole summary (D-202):
    - **17 forbidden content.** A citation in the claim text: a provision number ("section 4", 11), a law's title
      with its year (3), a date (2), an authority word ("overruling", 1).
    - **13 quotes not in their item.** Read one by one, most are real edits inside the quote ("there were
      independent witnesses" for "there were *certain* independent witnesses"). Some sit in judgments whose text
      layer carries symbol-font glyphs, below.
  - Within the 33 replies that parsed: 409 of 422 claims rendered. The rejections were T1 quantity 5,
    "held" outside the holding 5, modality 1, place 1, negation 1.
- **Read by the author:** 5 verified summaries (PHC, FCC, GBSAC, SHC, BHC), 57 claims, against their quotes and
  paragraphs. No claim was unfaithful. One mild inference: an FCC claim names "the reinstatement Act" and the Supreme
  Court from the paragraphs around its quote. T1 correctly dropped an outcome claim with a number its words lack.
- **Fix: T0 ignores Unicode private-use characters** (U+E000–U+F8FF) when locating a quote, as it already ignores
  quotation marks. They are symbol-font glyphs a PDF's text layer kept, carrying no words: 706 released judgments, a
  third of the AJK High Court's ('marks are to be " \uf07a \uf05b " obtained'). The span stays in the record's own
  text, so the rendered quote is still exact. The change can only locate more true quotes. Re-graded, S-4 is
  unchanged: each affected reply also fails on other quotes. Test in `tests/test_generation_d234_checks.py`.
- **Stored:** `summary_jobs import` replayed all 63 through `generate()`, giving 63 INV-3 runs and 63
  `judgment_summary` rows (31 verified, 2 incomplete, 30 failure), exactly the grade. The route serves them.
- **What it means for the fine-tune (D-279, D-281):**
  - The base writer's two summary faults are the policy's own rules: no provision number or law year in a claim, and
    the quote copied exactly. Both are measured, and both are what rejection-sampled training teaches.
  - About 37% of base replies are clean, so summary training data needs about 3 candidates per judgment
    (non-Supreme-Court only, ai-train=no). It joins the single training set assembled at the end (D-281).
- **Recorded in:** this entry; nizam/generation/t0.py; tests/test_generation_d234_checks.py;
  /mnt/e/nizam-data/finetune/s4dev/graded.json.

### D-295 · 2026-12-06 · Judgment summaries S-6: judgments longer than one pass, read in sections and joined
Area: L5 summary packets, L4 prompt and gate, L2 storage (D-288–D-294) · Status: built; the run of the 26 summarisable long non-Supreme-Court judgments is on Kaggle (its result is the next entry)
- **Decision:** docs/JUDGMENT-SUMMARY.md committed S-6 to "section by section and combined; nothing is trimmed".
  Combining by a second model pass over a selection of paragraphs would drop input. So:
  - every paragraph is read once, in a section;
  - the sections are joined deterministically: verified blocks merged by kind, claims in reading order (`S2-C4`),
    handles renumbered into one sequence, with no further model call;
  - every section must verify (a joined summary missing a section could leave out what decided the case), and the
    joined summary needs verified facts and a verified holding (D-289's rule).
- **Built:**
  - `summary_sections()`: consecutive sections of whole paragraphs, at most 100,000 characters of body text each,
    every cited provision in each. 120,000 gave a 185,743-character prompt, too close to a 64k slot with an
    8,000-token reply; at 100,000 the largest is 165,557 characters (about 50k tokens).
  - A paragraph longer than a section is refused (`PARAGRAPH_TOO_LONG`), never cut. It is a segmentation defect (the
    parser missed paragraph numbers: "para 181" runs 656,280 characters). 11 of the 70 long judgments have one: 6 of
    32 outside the Supreme Court, 5 of 38 in it. They wait for an L1 re-parse, recorded as an open item.
  - The section addendum (`SUMMARY_SECTION`, policy `nizam.summary-policy/1+section/1`) is compiled only for a section
    packet. A whole judgment's prompt is unchanged: all 63 S-4 prompts recompile byte-identical.
  - T4: a section needs one verified claim, not facts and holding.
  - `combine()`, `sections_digest()`.
  - **0155** `judgment_summary.section_runs` (every section's run, in order; `run_id` is the first).
  - The worker reads a long judgment in sections, recording one run each, and stores the joined row. `import` replays
    a sectioned judgment only when every section has its reply and its prompt is unchanged. `summary_view` finds a
    sectioned summary by the digest of all sections. The app's "refused" wording now says the text needs repair.
  - `summary_e2e.py sample --long`: every long non-Supreme-Court judgment as section prompts. Grading joins each
    judgment's sections.
- **The run:** 26 judgments, 72 section prompts (10 in 2 sections, 12 in 3, 4 in 4), on Kaggle account 6's second
  session (`gen_chain.sh 6 … sl 00`).
- **Tests:** `tests/test_judgment_summary_s6.py` (8):
  - the addendum is compiled for sections only;
  - a middle section verifies with arguments alone;
  - verified sections join in block order with one handle sequence and the quotes kept;
  - a failed section leaves the joined summary incomplete, and so does one with no holding;
  - on real judgments: every paragraph is in exactly one section, in order, each section within its size and with
    every provision;
  - a defect paragraph is refused;
  - a long judgment runs through the worker in sections, is stored with every run, and is served by the view.
  The audit passes 59/59 after 0153–0155. Every generation, summary, API and fine-tuning suite passes, and statute
  prompts are byte-identical.
- **Recorded in:** this entry; docs/JUDGMENT-SUMMARY.md §3c; nizam/domain/precedent/summary.py,
  nizam/generation/{prompt,t4}.py, nizam/workers/summary_jobs.py, nizam/storage/summary_store.py,
  infra/postgres/migrations/0155, tools/kaggle/summary_e2e.py, apps/mobile/lib/presentation/judgment.dart,
  tests/test_judgment_summary_s6.py.

### D-294 · 2026-12-06 · Judgment summaries S-5d: the summary in the app's judgment screen
Area: L7 client (docs/08 screen states, docs/13 answer anatomy; D-293) · Status: built; S-4's graded run is next
- **Built:**
  - The judgment screen shows a Summary section between the laws cited and the judgment's text
    (`JudgmentSummarySection`, `summaryProvider`, `LibraryRepository.summary`, which reads
    `GET /v1/precedent/judgments/{id}/summary` with the chosen date).
  - **A verified summary:** each block under a plain heading ("What happened", "The questions before the court",
    "What the court decided", "Why", "Remarks in passing", "Laws applied", "Outcome"). Each statement is followed by
    the judgment's own words it rests on and the record's citation for them, so the reader can check it (two taps,
    docs/13). Court, parties, date, laws and outcome stay in the head, from records. The route's note and the
    disclaimer are always shown.
  - **The other states are said quietly, never as errors** (docs/08: abstained, stale and degraded are outcomes):
    "being prepared" (pending); "did not pass every check, so none is shown" (incomplete or failure, and no fragment
    is shown); "too long to summarise in one reading yet" (refused). Not summarised shows nothing, and the screen
    reads exactly as before. A failed request hides the section and leaves the judgment unaffected.
  - A lawyer-verified adverse treatment (`adverse_verified`) is stated above the summary. Machine readings are never
    shown as fact.
- **Decision, provisional:** the disclaimer is a versioned id (`nizam.disclaimer/1`, t4.DISCLAIMER) whose words the
  client renders (`lib/domain/disclaimers.dart`). No counsel-approved text exists yet, so the wording is provisional
  and marked as such: "Legal information, not legal advice. Nizam-e-Qanoon is not a lawyer and does not act for you.
  For advice on your own matter, consult an advocate." An unknown id falls back to a plain statement, so a generated
  surface is never shown without one. Counsel's text replaces it under the same id, or a new version.
- **Tests:**
  - The app fixture gains the real route's response for its judgment (recorded through the API, state
    `not_summarised`).
  - `test/precedent_test.dart` (+3, and the contract decode): a verified summary shows its headings, the record's
    citation and the disclaimer; incomplete and pending are quiet notices with no retry and no fragment; no summary
    held reads as before.
  - `flutter analyze`: no issues. All 39 app tests pass.
- **Recorded in:** this entry; docs/JUDGMENT-SUMMARY.md S-5 row; apps/mobile/lib/{presentation/judgment.dart,
  data/library_repository.dart, state/library_state.dart, domain/disclaimers.dart},
  apps/mobile/test/{precedent_test.dart, fixtures/precedent-responses.json}.

### D-293 · 2026-12-06 · Judgment summaries S-5: stored once and read by everyone; job queue, worker, route; the disposition kept from the writer (corrects D-291)
Area: L2 storage, L5 worker, L6 route for judgment summaries (docs/07 §11; D-288–D-292) · Status: storage, worker and route built; the app view (S-5d) next; S-4 re-run on Kaggle
- **Decision (docs/07 does not settle it):** a judgment summary takes no user input, since its inputs are a released
  judgment and the pipeline. So it is generated once per judgment text and pipeline, verified, stored and served to
  every reader, like docs/05's precomputed explainers. What changes with the day it is read (each law's status now,
  later history, authority) is never stored; the reader computes it live (D-291). Reading never generates: the
  anonymous container binds no durable writer (docs/11), and with no identity yet, an operator enqueues summaries.
  A signed-in request path waits for L6 identity.
- **Built:**
  - **0153** `job`: docs/07 §11's columns. Work is leased with `FOR UPDATE SKIP LOCKED`, one open job per input digest
    (idempotent enqueue), RLS forced with no policy as in 0151. Also `judgment_summary`: append-only, each row naming
    its INV-3 run, the pipeline key, its outcome (verified blocks with the records' citations, or incomplete with
    reasons, or failure with a code).
  - **0154** `source_digest`: a summary is found by what the writer read (paragraph texts, provision versions), not by
    the packet digest, which includes `status_now` as at the day built. Without it, a law repealed later would have
    hidden every summary citing it.
  - `nizam/storage/summary_store.py` (SQL), `nizam/workers/summary_jobs.py`:
    - `enqueue`; `run` against the pinned writer;
    - `import` of a Kaggle run through the same `generate()`, only when the source digest and the compiled prompt are
      unchanged (INV-3: the record holds the prompt the model read).
    - A provider fault is retried with backoff within `max_attempts`, then the job is dead. A quality outcome is
      stored as it is, with no retry (docs/07 §11). A refusal before the writer closes the job as failed.
    - The model call holds no transaction (docs/07 §6).
  - `generate_recorded()` returns the run id beside the outcome; `generate()` is unchanged. A summary run records the
    summary's own policy and schema in its pipeline (it recorded the answer's before), and its reply may run to 8,000
    tokens.
  - `summary_view()` and `GET /v1/precedent/judgments/{id}/summary` (`SummaryPage`): the live records, plus the
    summary's state (verified / incomplete / failure / pending / not_summarised / refused). An incomplete summary shows
    no blocks; a failure shows only its code. The Dart models are regenerated.
- **Correction to D-291:** D-291 said the recorded disposition in `packet.coverage` "is not compiled into the prompt".
  It was: the coverage reaches the writer in FINDINGS. The outcome check would then have compared the parser's reading
  with itself, and a wrong reading would have been copied. `prompt.RECORDS_ONLY` now keeps `disposition` out of the
  model's view. Statute prompts have no such key and stay byte-identical (`022ba933…`).
  - The S-4 run started at 11:49 on account 6 was built with the disposition visible. I stopped it, deleted the
    kernel, and kept its inputs as `finetune/s4dev-withdrawn-disposition-shown`.
  - The same 63 judgments were rebuilt (0 of 63 prompts now show a disposition) and re-pushed; the run started at
    12:01.
- **Tests:** `tests/test_judgment_summary_s5.py` (11), every database test in one rolled-back transaction:
  - the disposition never reaches the writer;
  - a job runs once, stored with its run and its own policy, append-only;
  - provider faults retried, then dead, nothing stored;
  - a quality failure stored and not retried;
  - another pipeline's job is not run;
  - an expired lease is re-leased and the dead worker cannot complete it;
  - the route: records with no summary; a verified summary with the records' citations and quotes that are the
    judgment's exact words; found on any day; authority for a forum; 404 before the decision; reading writes nothing.
  Every generation, summary, API and fine-tuning suite passes. Chunk 00's statute prompts are byte-identical.
- **Recorded in:** this entry; docs/JUDGMENT-SUMMARY.md §3b; infra/postgres/migrations/0153–0154;
  nizam/storage/summary_store.py, nizam/workers/summary_jobs.py, nizam/domain/precedent/summary.py,
  nizam/generation/{generate,prompt}.py, nizam/api/precedent.py, openapi/library-preview.json,
  apps/mobile/lib/contracts/library_models.g.dart, tools/generate_library_contract.py.

### D-292 · 2026-12-06 · Judgment summaries S-4 tooling; a law + judgment example must keep a judgment claim
Area: L4 evaluation and fine-tuning data (D-279, D-281, D-286, D-288) · Status: built; S-4's run on Kaggle in progress (its result is the next entry)
- **S-4 tool** `tools/kaggle/summary_e2e.py`:
  - `sample` draws a stratified dev sample of non-Supreme-Court judgments. Per court, up to two per band of body text
    (short ≤ 15k characters, medium ≤ 50k, long ≤ 150k, the one-pass ceiling), ordered by md5(seed‖id) so the sample
    is reproducible. A later test sample excludes it with `--exclude`. Each judgment gets `summary_packet` and a
    `judgment_summary` prompt.
  - `grade` runs every reply through the served checks (T0, the renderer, T1 with the outcome check, T4) and reports
    by court and band.
  - The dev sample is 63 judgments from all 11 courts other than the Supreme Court (22 short, 21 medium, 20 long), the
    longest prompt 154,040 characters. It runs on Kaggle account 6 (`gen_chain.sh 6 … sm 00`) with 64k slots.
- **The kernel's reply limit** (`gen_smoke_kernel.py`): `max_tokens` comes from config.json, default 2,000 as before.
  Summaries run at 8,000 so no reply is cut (owner rule: nothing trimmed). Kernels already pushed are unaffected.
- **Grading is task-aware** (`tools/finetune/grading.grade(task=…)`, `model_compare_grade.py` reads the prompt's
  task). For a summary, the legal answer's governing-rule, community-scope and drafting-convention requirements are not
  applied. Term retention (the court's and the law's own words kept) is read for both. A verified summary with every
  claim passing is clean. One whose outcome claim was dropped is served but never a training target.
- **The precedent example rule** (D-286, now in code): in `select_examples.select`, a legal-answer prompt whose packet
  holds judgment paragraphs yields an example only from a clean reply that keeps at least one rendered claim citing a
  judgment (`Grade.judged_rendered`). A reply that verifies by dropping every judgment claim is counted as
  `VERIFIED_NO_JUDGMENT_CLAIM`. It is never the SFT target, and it can be a DPO rejected reply against one that keeps
  the judgment. Statute-only prompts are selected exactly as before. P3's chunks are graded with this rule.
- **Tests:**
  - `tests/test_finetune_precedent_select.py` (3): the judgment-keeping reply is chosen; a judgment-dropping reply
    gives no example; a statute-only prompt is unchanged.
  - `tests/test_judgment_summary_s3.py`: a verified summary grades clean; one with a contradicting outcome does not.
  - `tests/test_finetune_pipeline.py`: the language-pair test now uses a statute-only packet, which is what it tests;
    its old fixture held a judgment, which the new rule excludes.
  - All 75 fine-tuning and summary tests pass.
- **Recorded in:** this entry; tools/kaggle/{summary_e2e.py, gen_smoke_kernel.py, model_compare_grade.py},
  tools/finetune/{grading.py, select_examples.py}, the tests named.

### D-291 · 2026-12-06 · Judgment summaries, slice S-3 built: everything citable comes from records
Area: L5 precedent records and L4 verification for judgment summaries (D-288–D-290) · Status: S-3 built; S-4 (Qwen4 on a non-Supreme-Court dev sample) next
- **Built:**
  - `summary_records(judgment_id, as_of, forum)` in `nizam/domain/precedent/summary.py` returns
    `SummaryRecords | SummaryRefusal`. It reuses the judgment reader and the recorded authority rules (A24) and adds no
    new query of its own. It holds:
    - the citation, court, seat, case number, cases decided, dates as shown (D-124), bench, parties as displayed and
      privacy (D-131), neutral citation and source;
    - the laws applied, each with `status_now` as at the asked day;
    - the recorded disposition, with the court's sentence it was read from;
    - authority, only for a named forum;
    - the later history (a machine-read reversal withheld, D-159) and adverse treatments (verified ones only as
      facts).
    A judgment decided after `as_of` is refused (INV-5).
  - **T1_OUTCOME:** a summary's `outcome` claim that names a result is rejected when none of the results it names
    fits the recorded disposition. It sits in T1 so its verdict is in the INV-3 record. `disposed`, `adjourned` and an
    unrecorded disposition are not checked. The recorded disposition travels in `packet.coverage`, which is in the
    digest but not in the prompt.
- **Corrected (S-1):** `summary_packet` read each provision's `status_now` at the decision date, so a law repealed
  after the decision was marked unchanged. It now takes the asked day (`as_of`, today by default) for the status only.
  The provision text and the packet's own `as_of` stay at the decision date.
- **Measured:**
  - Of 61,068 released non-Supreme-Court judgments, 33,586 (55%) carry a recorded result that the outcome check reads.
    12,961 are `disposed` or `adjourned`, and 14,521 have no disposition.
  - None of the 28,216 dated statute references names a version that has since been superseded, so `amended_since`
    does not occur yet. 22 non-Supreme-Court judgments cite a law repealed after their decision, and the test reads
    three of them.
- **Why:** docs/JUDGMENT-SUMMARY.md §1 assigns every citable part to records. The recorded disposition is a parser
  reading (`nizam/corpus/judgment.py _disposition`), so a disagreement only drops the optional claim, and the reader
  still sees the court's sentence.
- **Tests:** `tests/test_judgment_summary_s3.py` (19): the outcome rule, without the database (agreeing, contradicting,
  not checked, each disposition's words); and against the database (records match the judgment reader, refused before
  the decision, authority only for a forum, withheld names stay withheld, a machine-read reversal withheld, a law
  repealed since marked `not_operative` today with the court's text unchanged). Every generation and summary suite
  passes (251). Chunk 00's statute prompts are byte-identical (`022ba933…`).
- **Recorded in:** this entry; docs/JUDGMENT-SUMMARY.md §3 and §3a; nizam/domain/precedent/summary.py,
  nizam/generation/t1.py, tests/test_judgment_summary_s3.py.

### D-290 · 2026-12-06 · Judgment summaries, slice S-2 built: the checks a summary passes
Area: L4 verification for judgment summaries (D-288, D-289) · Status: S-2 built; S-3 (records) next
- **Built:**
  - `draft.propose` validates a reply against its task's own schema. A summary claim is `source_stated`, with no risk
    tags and no missing_facts.
  - **T0** (`support_errors`):
    - every summary claim's quote must be found in its cited item (an invented quote refuses the whole summary);
    - a `law_applied` claim must cite a provision (the packet's provisions are exactly the judgment's resolved
      citations);
    - every other summary claim must cite one of the judgment's paragraphs.
  - **T1:** numbers, modality, negation and place as for answers. The answers' applies check (D-282) is not applied
    to a summary, which is about the judgment itself.
  - **T4:**
    - `summary_rules`: "held" outside the holding block rejects the claim (`T4_HELD_OUTSIDE_HOLDING`). It runs in
      `register()`, so its verdicts are in the INV-3 record.
    - The summary gate requires a verified `case_facts` claim and a verified `holding` claim. Other blocks may lose
      claims.
- **Tests:** `tests/test_judgment_summary_s2.py` (6):
  - a faithful summary verifies;
  - an invented quote refuses it;
  - "held" in case_facts is rejected, and then the facts are missing;
  - law_applied without a provision is refused, and so is a holding without the judgment;
  - a summary without its holding is incomplete;
  - a number the judgment does not state is rejected, and applies is not used.
  Every generation suite passes (236). Chunk 00's statute prompts are byte-identical.
- **Recorded in:** this entry; nizam/generation/{draft,t0,t1,t4}.py, tests/test_judgment_summary_s2.py.

### D-289 · 2026-12-06 · Judgment summaries, slice S-1 built: the task's contract, its own prompt, and the packet from a judgment id
Area: L4/L5 judgment summaries (D-288, docs/JUDGMENT-SUMMARY.md) · Status: S-1 built; S-2 (checks) next
- **Built:**
  - `contracts.py`: task `judgment_summary` with its own block kinds and a schema `nizam.summary/1`. Every support
    carries its quote (the contract refuses one without); no missing_facts. A summary request must hold the
    judgment's paragraphs. The legal answer's schema is unchanged.
  - `prompt.py`: `SUMMARY_POLICY` (`nizam.summary-policy/1`), compiled only for this task:
    - the blocks in order, facts and holding required;
    - quote first; nothing past the cited words;
    - "held" only in holding;
    - no names, numbers, dates or citations, which are rendered from records;
    - no authority words; withheld names never guessed.
  - `nizam/domain/precedent/summary.py`:
    - `summary_packet(judgment_id)`: every released body paragraph as shown, in order (role `paragraph`), plus the
      provisions it cites that resolve, each at the version the court read (the link's, else operative on the
      decision date), with title and status now;
    - as_of = the decision date;
    - a judgment over 150,000 characters of body text is refused `TOO_LONG_FOR_ONE_PASS` (S-6), never cut.
- **Measured:**
  - An Islamabad High Court judgment gives 18 paragraphs and 13 cited provisions (a 52,632-character prompt).
  - The longest released judgment (1,665,666 characters) is refused.
  - Chunk 00's statute prompts are byte-identical. Tests: `tests/test_judgment_summary_s1.py` (4); the generation
    suites pass (182).
- **Recorded in:** this entry; nizam/generation/{contracts,prompt,packet}.py, nizam/domain/precedent/summary.py.

### D-288 · 2026-12-06 · The judgment-summary task, designed: its own schema, records for everything citable, one pass for 99.9% of judgments
Area: L4 task, L5/L6/L7 path (D-279) · Status: proposed (docs/JUDGMENT-SUMMARY.md); built slice by slice
- **Why now:** D-279's order. Precedent answers are measured (D-284–D-287), and their training answers (P3) are being
  generated.
- **Proposed:**
  - Task `judgment_summary` with its own block kinds (case_facts, issues, arguments, holding, reasoning,
    observations, law_applied, outcome) and its own schema and policy. The legal answer's schema and policy are
    untouched, so statute and precedent prompts stay byte-identical.
  - Packet: one released judgment's body paragraphs, as shown (D-131), plus the provisions it cites that resolve, as
    read at the decision date.
  - Rendered from records: court, bench, date, case number, parties as displayed; laws applied with their status now;
    the recorded outcome; authority for a named forum; verified later history.
  - Checks: T0 and T1 reused, plus a summary gate: facts and holding required, "held" only in holding, the laws
    applied among the judgment's own citations, the outcome agreeing with the recorded disposition.
- **Measured for it:** 64,203 of 64,273 released judgments (99.9%) are at most 150,000 characters of body text,
  about 45k tokens, one pass in a 64k slot. The median is 4,257 characters; p99 58,433. The other 70, up to 1.67M
  characters, are read section by section (S-6). Nothing is trimmed.
- **Supreme Court:** summarised in service; never in a training set (ai-train=no).
- **Recorded in:** docs/JUDGMENT-SUMMARY.md (slices S-1 to S-6).

### D-287 · 2026-12-06 · Correction to D-286: the "added details" are in the cited paragraphs; no faithfulness filter is needed
Area: L4 precedent answers, P3 training data (D-286) · Status: decided (corrects D-286 point 3)
- **What D-286 said:** some j2 facts claims added a detail their quote does not hold ("returned unpaid"; "the trial and
  appellate courts dismissed"; "held the confession inadmissible"), so a faithfulness filter was proposed and the
  precedent examples were held.
- **What was found, checking the cited items' whole text:** each detail is in the paragraph the claim cites ("dismiss"
  in the land-sale judgment's facts, "returned … unpaid" in the cheque judgment's facts, "inadmissible" in the
  confession judgment's paragraph). D-286's read compared the claims with their quotes only. The policy lets a claim
  state what its cited item states, the quote anchoring it, and T1 reads it against the whole item (D-204).
- **Decided:** no faithfulness filter. The precedent examples are not held. They are kept by D-286's rule 2: verified,
  and keeping at least one rendered judgment claim. D-286's points 1 and 2 stand.
- **Recorded in:** this entry.

### D-286 · 2026-12-06 · j2 measured against j1: the explanation improves, use does not; P3 is written under j2, and a precedent example must keep a judgment claim
Area: L4 precedent answers, P3 training data (D-284, D-285) · Status: decided; faithfulness filter proposed, to be measured
- **Measured (P2, the same 69 law + judgment packets, Qwen4, 2× T4; j2 with 64k slots):**

  | | j1 | j2 |
  |---|---|---|
  | verified answers | 54 | 51 |
  | answers using a judgment | 33 | 31 |
  | verified answers keeping a judgment claim | 21 | 22 |
  | claims opening with the case's facts | 8 | 27 |
  | prompts over the slot | 1 | 0 |

  The extra incomplete answers under j2 are mostly undisclosed statutory conflicts, unrelated to the judgments. On
  69 questions, differences of 1 to 3 are noise.
- **Read (author):**
  - j2 explains a judgment as facts, then holding (the dental-surgeon consumer case; diyat valued at the date of the
    final judgment), and uses "observed" for restatements of the law.
  - Some facts claims add a detail their quote does not hold: "returned unpaid"; "the trial and appellate courts
    dismissed"; "held the confession inadmissible", quoted only from the facts. T1 catches numbers and modality,
    not such words.
- **Decided:**
  1. j2 is the served judgment section, and P3 is generated under it.
  2. A P3 example is kept only if its answer verifies AND keeps at least one rendered judgment claim. This is
     rejection sampling for use: the base writer drops the judgments in about half of the packets.
  3. Proposed: before P3's examples are accepted, a faithfulness filter on judgment claims only. The writer is asked
     whether the quoted words state everything the claim says. It is used only if it agrees with the author's
     reading of the P2 claims; until then, the precedent examples wait.
- **Recorded in:** this entry; `p2devj2/` (answers, the read); nizam/generation/prompt.py (j2 served since D-285).

### D-285 · 2026-12-06 · P2 read: Qwen4 explains judgments faithfully but uses them in half the packets; judgment section j2; 64k slots
Area: L4 precedent answers (D-280, D-282, D-284) · Status: j2 built; measured against j1 before P3's answers are written
- **P2 (golden dev, GPU profile, situation gate with the writer's stored labels, Qwen4, policy /8+j1):**
  - 245 law contexts passed; judgments passed the situation gate in 69 (28%). 207 candidates below the labelled first
    5 had no stored label and were left out.
  - Answers: 54 of 69 verified (41 clean), 402 of 420 claims rendered; 8 judgment claims rejected by the applies
    check. One prompt passed the 32k slot (HTTP 400).
  - **Qwen4 wrote an interpretation block in only 33 of 69.**
  - Read by the author (about 50 judgment claims):
    - every claim quotes the court's words and follows them; no case names, numbers, dates or authority words;
    - the checks caught "took over two years" (T1) and judgments on another provision (applies);
    - "held" is loose in about 5 claims (restatements of the law);
    - a few claims go a word past their quote ("so the suit was time-barred");
    - one answer gave a 1996 reading of an appeal provision since amended, unmarked.
- **Decided (j2, compiled only when the packet holds a judgment; statute prompts byte-identical, chunk 00 checked):**
  - the gate has chosen the judgments, so the writer explains them;
  - per judgment, one claim of the case's facts quoting a facts item, then the holding quoting the interpretation
    item, saying nothing past the quoted words;
  - "held" only for the court's decision on its question, else "observed";
  - a judgment whose units the court read on a since-replaced text carries the fact `decided_on_an_earlier_text`, and
    the claim says so;
  - a judgment claim must concern a provision the rule claims cite.
  - Law + judgment prompts get 64k slots. Nothing is trimmed.
- **Next:** P2 again on the same 69 packets under j2 (Kaggle), compared with j1 on interpretation use, verified,
  applies rejections and a read of the claims. P3's training answers are generated under the better section.
- **Recorded in:** this entry; nizam/generation/prompt.py (JUDGMENT_SECTIONS j1, j2), nizam/domain/precedent/packet.py,
  tools/kaggle/precedent_e2e.py, `p2dev/` (answers and the read).

### D-284 · 2026-12-06 · The situation gate, adopted provisionally: Qwen4 judges "same situation" on judgments that cite the answer's law (precision .900 on fresh pairs)
Area: L5 precedent context for law answers (D-276, D-277, D-282) · Status: adopted, provisional (two-person review, then test once)
- **What was measured** (golden dev only; rule and addenda committed before each step's labels were read):
  - The writer's labels (Qwen4-35B-A3B, 1,265 pairs, Kaggle) agree with the author's blind 40 on same situation
    versus not at .825. The precondition (≥ .80) passed.
  - Ceiling: 101 of 253 dev law questions (40%) have a same-situation judgment among the first 5.
  - Score-based gates (8B reranker, 8B similarity, cites-law, binding, rank; ridge logistic, out of fold by
    family): no set reached answered precision .90. The best top 20 was .85. Rule A–E failed.
  - The writer as judge, exploratory (author's blind 80):
    - its "same situation" alone: .850 [.739, .919] on 60;
    - with the judgment citing one of the question's first 10 statute units in the 8B space: .925 [.801, .974] on
      40;
    - without that: .700.
  - **Confirmation** on 80 fresh pairs never read before, labels hidden: the rule's 60 passes were right in **54:
    .900 [.799, .953]**. The rule passed at its bar exactly.
- **Adopted (provisional):** a judgment joins a law answer iff it cites a unit of the passed law context (its
  `interprets` is not empty) and the writer, asked the labelling prompt (`evals/situation_pairs.py`: schema-bound,
  greedy), labels it same_situation. The answer's claims then also pass the applies check (D-282).
  - Coverage on dev: 68 of 253 law questions (27%) carry a judgment. 38% of passing judgments are the Supreme Court's:
    shown, never trained on.
  - Cost: one writer call per candidate judgment (at most 5) before the answer is written.
  - Its misses are a court's other point (a recount appeal for a voter's challenge, a cause-of-action ruling for a
    limitation question) or another law's copy (KP's women's-property Act for an Islamabad question).
- **Provisional until:** two people review the labelled pairs (docs/10). Then the golden test split is scored once.
  A precision under .90 there withdraws it.
- **Recorded in:** this entry; `evals/results/situation-gate-rule-2026-12-06.json` and its two addenda;
  `finetune/situation-dev/` (labels, blind sheets, keys).

### D-283 · 2026-12-06 · The served GPU path end to end with Qwen4 writing: 31 of 38 verified, about 58 s an answer on T4s
Area: L3+L4 served path (D-239, D-278) · Status: measured
- **Run (`e2e39q4`, rerun for D-278):** the 39 comparison questions, from fresh inputs.
  - 8B question vectors made on Kaggle; the space check against the corpus encoding gave min cosine 1.000.
  - 8B reranker (NF4) scores for 1,900 passages.
  - The real `retrieve()` replaying both models, then Qwen4-35B-A3B writing on 2× T4 under policy /8, graded by
    the production checks.
  - The earlier attempt replayed stale scores: 15 questions fell to `unreranked` and abstained. They were not
    scored. The export now sends the glossed dense texts too (`e063afa`).
- **Search:** 38 of 39 passed the GPU gate. smoke-04 (minimum marriage age in Sindh) abstained,
  INSUFFICIENT_EVIDENCE. Median packet 27.5 items, 6.5 laws, 55,000 characters. Overlap with the CPU packet: Jaccard
  .23.
- **Writer, same 38 questions:**
  - GPU packets: **31 verified, 30 clean**, 200 of 201 claims rendered. Refusals: 5 quoted words not found in the
    item, 2 incomplete (one undisclosed "notwithstanding" conflict, one with no verified rule).
  - CPU packets (`qwen4p8`): 33 verified, 33 clean.
  - Qwen3.8-27B's run on 1 Dec (`e2e39`: older policy, corpus and scores, so not like for like): 36 of 39 on GPU
    packets.
- **Time per stage (Kaggle T4, a stand-in for the serving GPU):**
  - question encoder 90 ms;
  - database stages, gate and assembly 2.1 s p50 (4.3 s p95, this host);
  - 8B reranker 15.0 s per 50 passages;
  - Qwen4 writing 40.4 s p50 (68 s p95);
  - checks about 1–2 s.
  - **About 58 s an answer at the median.**
- **Read:** Qwen4's misses on the served path are the failure the fine-tune targets: 5 of 7 are a quote that is not
  the item's words. On the larger GPU packets it misses 2 more than on CPU packets. No search or check change
  follows from this run.
- **Recorded in:** this entry; `evals/results/e2e-gpu-qwen4-2026-12-06-{report,compare}.json`.

### D-282 · 2026-12-06 · The "applies" check: a judgment claim stands only if the judgment reads a provision the answer's rule claims cite
Area: L4 verification (ANSWER-COMPOSITION stage 6, check 3; D-276, D-280) · Status: built
- **Rule:** a claim citing a judgment paragraph is rejected (`T1_APPLIES`) unless that judgment cites, by its resolved
  statute citations, a provision unit cited by one of the answer's surviving rule, qualification or conditional
  claims. If such a rule claim fails its own checks, the judgment claim resting on it fails too.
  The judgment is optional to an answer, so the law answer stands without it: T4 still requires a short answer and a
  rule.
  Checks 3(b)–(d) hold by construction:
  - (b) authority words are rendered from records, and T0 refuses the model's;
  - (c) verified adverse judgments never enter the packet;
  - (d) precedent search returns only judgments decided by as_of.
- **Built:**
  - `PacketItem.reads`: the packet's units the judgment cites, from `PrecedentItem.interprets` (version notes over
    the law context's units).
  - It enters the digest and the stored record only when non-empty, so a statute-only packet digests, delimits and
    compiles exactly as before. Chunk 00 recompiled: byte-identical again.
  - `t1.apply` reads statute claims first (a stable order, so a statute-only draft keeps its order and verdicts),
    then judgment claims against the units the surviving rule claims cite.
  - Production `generate()` and the training grader share `t1.apply`, so P3's examples obey the rule.
- **Tests:** `tests/test_generation_applies.py` (5): a judgment reading the rule's provision stands; one on another
  provision is rejected and the answer still verifies; one with no recorded reading is rejected; a rule claim
  rejected by T1 does not count; a statute-only draft is unchanged.
  `test_generation_g1_t1` now expects C3 to fall with C2, the rule claim it rested on. All generation suites pass.
- **Recorded in:** this entry; nizam/generation/{packet,t1}.py, nizam/domain/precedent/packet.py, tests.

### D-281 · 2026-12-06 · The training set is assembled once, at the end; answers are regenerated only where their prompt or its evidence changed
Area: fine-tuning data (D-273–D-275, D-279, D-280; FINETUNE-PLAN §0.5) · Status: standing
- **Owner (6 Dec):** whether adding precedent and summary batches to the statute batches would skew the dataset, and
  whether it is better to rebuild all packs and batches once everything is built.
- **Decided:** skew is a property of the training mix, set when the set is assembled, not of when answers were
  generated. One final assembly pass, after precedent answers and judgment summaries are built:
  1. Every example is checked again against the final corpus and checks (local, no GPU). An answer whose quoted text
     or rendered record changed (garble repairs, re-segmentation) is dropped and regenerated, and only that one.
  2. The situation gate runs over every training question. Where it passes, the question's law + judgment packet is
     generated too, so combined examples occur as often as service will show them.
  3. The mix is chosen deliberately: by task (statute answer, precedent answer, summary), hard family, language,
     place, court and the held-out split, each share recorded, no court or family over-represented. The Supreme
     Court is excluded from training text.
  4. A change to a shared rule, the answer schema or the statute packets' assembly forces a recompile of every prompt
     and the regeneration of every changed one. The owner is told before that happens.
- **Why not regenerate everything now:** the statute prompts are byte-identical under today's code (D-280), so
  regenerating them costs about 70 T4-hours for the same inputs. The judgment and summary instructions are compiled
  only where a judgment is present (D-275).
- **Recorded in:** this entry; docs/FINETUNE-QWEN4.md (order).

### D-280 · 2026-12-06 · A judgment enters the packet with its facts; judgment-only instructions in a section compiled only for packets holding one
Area: L5 precedent context, L4 packet and prompt (ANSWER-COMPOSITION stage 4; D-275, D-276, D-279) · Status: built (P2's packet)
- **Why:** a judgment entered the packet as one paragraph, the one search matched (usually the court's reading of the
  law). The writer could quote the holding correctly and still misstate the situation, which the owner's rule now
  turns on (D-276).
- **Built:**
  - `JudgmentRead.opening_paragraph_ids`: a judgment's first two released body paragraphs of 80 characters or more.
    A judge's name line or "ORDER" is passed over.
  - `context_for` gives each item its `opening`: shown text with withheld names replaced (D-131), cited from records
    by `paragraph_hits`, the matched paragraph not repeated.
  - `packet_items` puts them first, as items of role `facts` (new in `JUDGMENT_ROLES`), then the matched paragraph
    as `interpretation`. Each is a citable paragraph (INV-4).
  - `prompt.JUDGMENT_SECTION` (j1): what the two roles are; describe the case only from facts and the decision only
    from the interpretation item; "held" for words that decide, "observed" otherwise; never the case name, number,
    parties, judge or date; never an authority word; statute first; use a judgment only where its facts are like
    the question's and it applies the same law. It is compiled only when the packet holds a judgment paragraph, and
    the prompt's policy version then reads `nizam.policy/8+j1`.
- **Measured:**
  - Chunk 00 of `full1q4`, recompiled with the new code, is byte-identical to the copy being answered (sha256
    `022ba933…`): the statute training answers stay valid.
  - On "The passport office wants to cancel my passport. Do they have to hear me first?" (GPU search, Sindh), the
    High Court of Sindh judgment arrives as para 1 (the petitions over the Exit Control List), para 2 (the
    petitioner's case) and para 20 (s.8 Passports Act, a show-cause notice), each cited from records.
  - Tests: `tests/test_precedent_opening.py` (5), and the generation suites pass (129).
- **Next (P2):** both measures on Kaggle with Qwen4. Combined packets for dev law questions whose judgments pass the
  situation gate, graded by the checks; the judgment claims read by hand.
- **Recorded in:** this entry; nizam/storage/judgment_read.py, nizam/domain/precedent/{context,packet}.py,
  nizam/generation/{packet,prompt}.py, tests/test_precedent_opening.py, tests/test_generation_p1.py.

### D-279 · 2026-12-06 · Owner: a judgment-summary task, built end to end after precedent answers; the one fine-tune covers it
Area: L4/L5 tasks and build order (D-275, D-276, D-278; contracts.py's planned `judgment_summary`) · Status: standing
- **Owner (6 Dec):** "yes add it after precedent answers bulid it fully end to end and u can use any or tools not
  just the writer if needed also fine tuning should consider it as task so finetuning is done keeping it in mind".
- **Order:**
  1. precedent answers: the situation gate (D-276/D-277), P2 combined packets, P3 training answers;
  2. **the judgment summary, end to end:**
     - the task contract;
     - a judgment-only prompt section;
     - the packet of a released judgment: its paragraphs as shown, withheld names replaced (D-131);
     - the checks: quotes located; T1 against the paragraphs; "held" only for the operative part, "observed"
       otherwise;
     - rendering from records: court, bench, date, case key, the statutes the linker resolved, authority for a
       forum, verified later history;
     - long judgments: section by section, or a larger slot, measured;
     - an L6 route and the app's view;
     - a test set read by people;
  3. **one fine-tune, last,** on every task the writer performs: statute answers, precedent answers, judgment
     summaries.
  The fine-tune's data, families and held-out split are planned with all three in view (FINETUNE-PLAN,
  FINETUNE-QWEN4).
- **Tools:** any tool may serve a step where it measures better than the writer (the 8B reranker or chooser, the
  linker, the database, a deterministic extractor), each recorded with its measurement. The writer still holds no
  tools on the answer path (D-187): the orchestrator calls them and hands it one sealed packet.
- **Rules carried over:**
  - Supreme Court text may be summarised in service but never enters a training set (ai-train=no). Its summaries
    are not training examples.
  - An uploaded document that is not in the corpus is untrusted and has no records to render from. It gets a
    separate, labelled mode, not this task.
- **Recorded in:** this entry; docs/FINETUNE-QWEN4.md (order).

### D-278 · 2026-12-06 · Owner: Qwen4-35B-A3B replaces Qwen3.8-27B as the writer, for everything, now
Area: L4 writer and every job that runs it (supersedes D-201's writer choice, D-222 C6, D-267, D-269's "ours stays"; D-268's condition) · Status: owner decision
- **Owner (6 Dec):** "as of now it is offically replaced we will use qwen4 for everything replace in docs replace
  everywhere also if needed to run things again for qwen4 run those things".
- **The writer:**
  - Qwen4-35B-A3B, `ggml-org/Qwen4-35B-A3B-GGUF` Q4_K_M at rev `06c1bf2` (three files, 32.9 GB);
  - llama.cpp `8b8de44` (the first build that reads `qwen4exp`);
  - the n-gram table in host RAM (`-ot per_layer_token_embd=CPU`);
  - thinking off (`chat_template_kwargs.enable_thinking=false`, read by its served template);
  - JSON-schema grammar;
  - the same pinned-model adapter (`OpenAICompatProvider`, which names no model).
  Measured as served (D-269): 69 of 79 verified, held-out 36 of 40, 43 s median on 2× T4, 21.3 GiB loaded.
- **Changed in code:**
  - `gen_smoke_kernel.py`'s default writer and default llama.cpp build;
  - `gpu_e2e.py`'s writer;
  - the situation-gate labeller (`evals/situation_pairs.py`);
  - the provider note and a test fixture's id.
  The 27B-only tools (Colab/Kaggle QLoRA, TPU writer, speed and smoke kernels) carry a "superseded" header and stay
  as the record.
- **Changed in docs:**
  - MODEL-EVALUATIONS (at-a-glance row and §3 decision);
  - WRITER-QWEN4-COMPARISON;
  - FINETUNE-PLAN (status);
  - FINETUNE-QWEN4;
  - PRODUCTION-READINESS-PLAN (as-built notes: writer, stack, model table, §8 figures);
  - CLAUDE.md.
  The 27B's measurements stay as history, marked as such.
- **Run again for Qwen4:**
  - the training answers (all 20 chunks, `full1q4`, D-273/D-274; chunks 00–12 had been the 27B's);
  - the situation labels: the 27B job was stopped 40 minutes in and relaunched on Qwen4;
  - the served GPU path end to end (`gpu_e2e`, D-239), whose writer step was the 27B's.
  Not rerun:
  - the question texts the 27B wrote (situations, twins, coverage questions): they are inputs, and their answers are
    being written by Qwen4;
  - the checks, gates and retrieval, which do not depend on the writer.
- **Adoption rule from now:** a tuned writer is compared with base Qwen4 (FINETUNE-PLAN §0.5), not with the 27B.
- **Recorded in:** the files above; D-201, D-222, D-267, D-268 and D-269 marked superseded.

### D-277 · 2026-12-06 · Owner: the GPU profile is the main choice; the situation gate is built and fitted for it; the statute training packs are not redone
Area: L5 precedent context (D-276), serving profile (D-099, D-101), fine-tuning data (D-273–D-275) · Status: building
- **Owner (6 Dec):** "use gpu for these things our main choice is gpu bulid according to that"; and asked whether the
  batch packs must be redone.
- **Packs: not redone.**
  - The 6,389 statute prompts were built on the GPU profile's packets, and under D-275 they compile as served.
  - Where the situation gate later adds judgments to a law question, the combined packet is a new example of the
    precedent round (P3). The statute-only example stays right for a statute-only packet.
- **The situation gate is built for the GPU profile.** Its candidates are precedent search in the 8B space. Its
  features are 8B similarities and Qwen3-Reranker-8B scores. Its calibration is fitted for the GPU profile. The CPU
  profile keeps today's precedent gate (no law answer carries a judgment there) until a CPU fit is measured.
- **Built (`evals/situation_pairs.py`, `evals/situation_features.py`):**
  - 253 golden dev law questions (the 8B question vectors replayed from the corpus run's Kaggle encoding) × the first
    5 judgments = 1,265 pairs, as shown (withheld names replaced). 481 are Supreme Court pairs: labelled for
    measurement, never training text.
  - Labels: the writer Qwen3.8-27B reads every pair whole (64k slots; the longest is 196k characters) on Kaggle, as
    a second session beside the chunk jobs (two GPU sessions an account).
  - Features: Qwen3-Reranker-8B scores for the paragraph and each facts paragraph (Kaggle). Locally, 8B
    similarity to the paragraph, the facts and the best chunks, and whether the judgment cites one of the question's
    first 10 units in the statutes' 8B space.
  - Author's blind labels on 40 pairs (before any model label): 11 same situation, 17 related, 12 unrelated. Mean 8B
    paragraph similarity 3,165 / 3,043 / 2,782. "Cites the law" is 0 for every unrelated pair.
- **Rule fixed before the fit:**
  - positive = same_situation;
  - fitted on dev pairs, cross-validated by question;
  - τ for answered precision ≥ .90;
  - the writer's labels used only if they agree with the author's blind 40 at ≥ .80 on same_situation versus not;
  - test scored once, after the freeze;
  - provisional until two people review the labels.
- **Recorded in:** this entry; `finetune/situation-dev/`.

### D-276 · 2026-12-06 · Owner: a judgment joins a law answer where its situation is similar; today's precedent gate passes no law question (CPU 0/60, GPU 0/60)
Area: L5 precedent context, ANSWER-COMPOSITION stage 3 (D-173, D-174, D-275) · Status: rule standing; the gate for it to be built and measured
- **Measured (P1, 6 Dec):** 60 golden dev law questions through the answer path. The statute gate passed 26 on the
  CPU. The precedent gate passed **0 on the CPU** (p .42–.44, τ .462) and **0 on the GPU 8B search** (p .44–.46,
  τ .489). The 8B question vectors were replayed from the corpus run's own Kaggle encoding (`out-q8law`), not
  re-encoded.
  The gate reads one feature, the top fused score. It was fitted on questions that ask what courts held, where that
  score runs higher. On a law question it never clears τ, whatever the judgment.
- **Read:** the first judgments are sometimes the same situation:
  - a Multan voter-list question finds the Lahore High Court on a citizen's right to be listed;
  - a threat to kill in Islamabad finds the Islamabad High Court on s.506(ii);
  - a Christian marriage finds the Federal Constitutional Court.
  Sometimes they are unrelated: an abusive-husband question in Quetta finds a Supreme Court election-affidavit
  order. The one score cannot tell these apart, so the gate is right to refuse all of them.
- **Owner (6 Dec):** "precedence should connect on which there is a similar scenerio".
- **Decided (rule):** a judgment joins a law answer only when its situation is similar to the asker's, and it
  applies or reads the same law, by a calibrated decision, never by the model.
  - Until that decision is fitted on labelled dev pairs and passes its rule (answered precision ≥ .90 on dev, then
    test once), law answers carry no judgment and say so in the coverage line (INV-2).
  - Questions that ask what courts held keep the existing precedent gate.
- **Next:**
  1. The dev pairs: each dev law question's first judgments on the GPU search, labelled by reading as same situation
     and applies / related / unrelated. Provisional until two people review.
  2. A feature study on those labels: the score of the matched paragraph, its similarity to the judgment's facts,
     whether the judgment cites the answer's provisions, the court's authority. Then a fitted "situation" gate.
  Supreme Court paragraphs may be shown in service but never enter a training packet (ai-train=no).
- **Recorded in:** this entry; `finetune/precprobe-dev60{,-gpu}.json`.

### D-275 · 2026-12-06 · Owner: fine-tuning is the last step; precedent answers are built before it
Area: L4/L5 build order and fine-tuning (D-268, D-272–D-274; ANSWER-COMPOSITION §8) · Status: standing
- **Owner (6 Dec):** "i think we should have fine tuning as last step this bulit before it". Here "this" is the
  precedent part of an answer: judgment paragraphs in the packet, and the writer's `interpretation` block.
- **Decided:**
  - The writer is fine-tuned once, at the end, on statute and precedent examples together, so one served adapter
    does both. The Colab training run waits for the precedent build. The Colab probe (memory, time) may still run
    before it: it measures, it does not train the writer.
  - The Qwen4 statute generation (`full1q4`, D-273/D-274) runs on: its prompts stay valid, because the policy
    already carries the judgment rules in every prompt (/8: authority words, statute controls, the `interpretation`
    block).
  - **Rule for the precedent build:** a new instruction that only concerns judgments goes in a section compiled
    only when the packet holds a judgment paragraph. A statute-only packet then compiles byte for byte as under /8,
    and the 12,778 statute answers being generated stay training data.
- **Already built:**
  - `context_for` and the precedent gate (D-173, D-174);
  - `packet_items` (judgment paragraphs with court, date, authority for the forum, names withheld) into
    `from_grounding(extra_items=...)`;
  - the policy's judgment rules and the `interpretation` block;
  - the renderer's paragraph reads; T0's authority-word rule.
- **The slices left, in order:**
  1. P1 probe: law questions through `retrieve()` then the gated precedent context, as an answer is built. How
     often precedent joins, from which courts, and the combined packet.
  2. P2: both writers on combined packets (Kaggle), graded. The precedent checks (quote located in the paragraph,
     authority wording, "applies") read on real replies; gaps fixed.
  3. P3: the precedent training set. Questions whose answer turns on a court's reading of a provision, through the
     same path. Held out by law. No Supreme Court paragraph ever (ai-train=no), filtered at export.
  4. P4: the combined golden stratum (ANSWER-COMPOSITION S3): review sheets built here, reading by people.
  5. Then Qwen4 generates P3's answers, and the single fine-tune runs on everything.
- **Recorded in:** this entry; docs/FINETUNE-QWEN4.md (order).

### D-274 · 2026-12-06 · Owner: every chunk on every account now, not chunks 00–01 first
Area: fine-tuning data (D-273) · Status: running
- **Owner (6 Dec):** "shouldn't we push all possible on all possible slots available for faster generation?"
- **Decided:** all 20 chunks of `full1q4` are recompiled under policy /8 (chunks 00–01 byte-identical to the copies
  already running). A scheduler (`sched3`, the pattern of D-268's) gives each free account the next chunk, one push
  at a time, as the owner's queue rule says. A refused account is retried after 30 minutes.
  D-273's reading of chunks 00–01 is kept as a report, not as a gate.
- **Why:**
  - Qwen4 is the target (D-268), and even its failures become preference pairs, so no reading of 00–01 would stop
    the run;
  - the kernel path is the one that served 79 prompts in `qwen4p8`;
  - a crash shows in minutes, so the risk to GPU hours is small, and they are a weekly allowance.
- **Recorded in:** this entry; `full1q4/manifest.json`.

### D-273 · 2026-12-06 · Owner: Qwen4 answers the training prompts again from chunk 00, under policy /8; chunks 00–01 first
Area: fine-tuning data (D-268, D-269, D-272; FINETUNE-QWEN4) · Status: running (chunks 00–01); the rest waits on their reading
- **Owner (6 Dec):** "yes start chunks 00-01 on qwen4", after the plan in reply: Qwen4 answers every training prompt
  again from chunk 00.
- **What is redone, and what is kept:** only the answers are redone. The questions and their packets, the evidence
  that passed the gate when the question was built, are kept. So are Qwen3.8-27B's checked answers from chunks
  00–12. Per prompt:
  - Qwen4 clean → its own answer is the example;
  - only Qwen3.8 clean → Qwen3.8's answer is the example, and a pair against Qwen4's failure;
  - neither clean → dropped.
- **Why again:**
  - the preference pairs must be Qwen4's own mistakes;
  - the prompts must be the served policy (/8; full1 was exported under /7);
  - its own clean answers change its style least, and it already verifies 36 of 40 unseen (D-269).
- **How:** `tools/finetune/recompile_chunks.py` compiles each prompt of a chunk again from its stored packet, by
  today's compiler, keeping qid and k (two answers each: one greedy, one at 0.7). Check: the recompiled EVIDENCE text
  equals the exported one byte for byte, 648 of 648. The packets hold statute provisions only (21,476 items, no
  judgment).
  Output: `finetune/full1q4/` (manifest names /8 and its source). `gen_smoke_kernel.py` now serves the configured
  slots if the cards hold them, else half as many, down to one, never a shorter context; the slots served are
  recorded. Qwen4 had only been served with one slot.
- **Read before the rest:** Qwen4's clean rate on chunks 00–01 against Qwen3.8's on the same prompts (80.6% and
  83.3%), with Qwen3.8's answers re-graded under today's checks. Estimate: about 3.5 h per chunk against 10 h.
- **Recorded in:** this entry; tools/finetune/recompile_chunks.py; tools/kaggle/gen_smoke_kernel.py.

### D-272 · 2026-12-05 · Qwen4 Kaggle probe: block attention exact, the adapter serves as trained, training needs a GPU with more shared memory than a T4
Area: L4 fine-tuning (D-268, D-270, D-271) · Status: decided (measured); training measurements move to Colab
- **Read in the code first:** transformers 5.26 quantizes only `nn.Linear` in 4-bit, so Qwen4's 3-D experts would
  stay 16-bit (64 GB). The probe uses its own NF4 expert module (bitsandbytes NF4, dequantized in forward and
  backward). Transformers' sparse attention builds a dense n×n mask, which on a T4 needed 12.95 / 27.1 / 51.1 GB at
  the median, p90 and longest example (probe 1). Replaced by `qsa_blocks`, the same selection computed 1,024 queries
  at a time. llama.cpp merges DeltaNet's qkv and z projections into one tensor (`attn_qkv_gate`), so a PEFT adapter
  is refused unmerged. `merge_lora` stacks A on the rank and puts B block-diagonal, scaled ×2 (llama's per-tensor
  alpha/rank).
- **Measured (probe 2, Kaggle 2× T4, 67 min; `tools/evidence/qwen4-probe-2026-12-05/`):**
  - Block attention on the 4 real layers: error 0.0, top-1 1.000 (CPU test with a budget of 8: logits error 0.0,
    gradient 2.5e-7).
  - NF4 experts: KL .0026 mean, .0175 p99 (4-layer copy, so top-1 .815 on a flat distribution says little).
  - The f32 GGUF of the 4-layer copy with our merged adapter gives HF fp32's greedy tokens 8 of 8, without and with
    the LoRA.
  - The full-size adapter (500 tensors, 50 MB) loads on the served Q4_K_M. At zero it gives identical text; it costs
    ~13% of generation speed (40.9 → 35.5 tokens/s), with no prefill cost.
  - The compat template equals the official encoder on 3 of 3 examples.
  - **Training not measured:** fla 0.6.1's DeltaNet backward needs 69,640 bytes of shared memory per block in bf16
    and fp16; a T4 has 65,536.
- **Decided:** the serving path (convert, `merge_lora`, `--lora` on Q4_K_M) is settled. The training ladder, seconds
  per step and system RAM are measured on Colab. Its first cell reads the GPU's shared memory per block.
  The parity log-probability comparison compared nothing (JSON string keys); fixed.
- **Recorded in:** docs/FINETUNE-QWEN4.md §7a–7c; tools/kaggle/qwen4_probe_kernel.py, qwen4_probe_worker.py.

### D-271 · 2026-12-05 · How Qwen4 would be fine-tuned on Colab Pro: 4-bit experts, attention + shared-expert LoRA, offload to RAM (proposed)
Area: L4 fine-tuning design (D-268, D-270; FINETUNE-PLAN) · Status: proposed, until the Colab probe measures it
- **Read from Qwen4's own files (5 Dec, rev `849378c`):** 56.82B parameters. 32.2B of the "35B" are 10,240 routed
  experts (256 a layer, 8 per token, 2048 → 512). 20.5B are a bigram/trigram lookup table at layer 2. About 3.06B work
  per token (attention 1.30B, experts 1.13B, output head 0.51B). The residual stream is 4 branches wide; the DeltaNet
  state is float32. Llama.cpp serves the Jinja template shipped "for backward compatibility", not the official chat
  encoding.
- **Measured:** Qwen4's tokenizer gives the same token ids as Qwen3.8-27B's on 791 of 791 training questions; Urdu
  script 2.50 characters a token, Roman Urdu 3.21, English 4.35.
- **Proposed:** LoRA on attention and the shared expert (router, n-gram table, head and vision frozen). Experts in 4-bit.
  N-gram table and saved activations offloaded to RAM; experts block-swapped from RAM only on a GPU too small for
  them. Full-length examples. Loss and the output head on answer tokens only. One pass first; checkpoints to Drive.
  The adapter is served with llama.cpp `--lora` on the Q4_K_M base (no merge).
- **Why:** under D-270 the budget is one Colab GPU. Qwen4's ~3B active parameters make a pass about a ninth of
  Qwen3.8-27B's compute; its 32B of frozen experts are the memory problem, and 4-bit plus offload answers it.
- **Recorded in:** docs/FINETUNE-QWEN4.md (§7: the probe that turns every estimate into a measurement).

### D-270 · 2026-12-05 · Owner: no rented GPU for fine-tuning; train on Colab Pro or less
Area: L4 fine-tuning resources (FINETUNE-PLAN §4; D-268) · Status: standing
- **Owner (5 Dec):** a rented GPU (H200, about $40–130 a round) is too expensive; the writer is fine-tuned on Colab
  Pro or on something cheaper (Kaggle's free quota).
- **What follows:** the training is sized to one Colab Pro GPU (an A100 80 GB when Colab gives one; L4 24 GB
  otherwise), resumable across sessions, checkpoints to Drive. Nothing is trimmed (owner's earlier rule): the budget
  is met by the model, the precision and the number of passes, never by cutting an example.
- **Why it favours Qwen4:** about 3.8B of its parameters work per token against 27.8B for Qwen3.8-27B, so a training
  pass costs roughly a seventh of the compute (arithmetic, not measured). On one Colab GPU, Qwen3.8-27B's rounds would
  take several times the hours.
- **First, a probe (about 1–2 A100 hours):** Unsloth's Qwen4 path in 4-bit (QLoRA; Unsloth lists QLoRA for Qwen4,
  not verified on our data) and, if that fails, bf16 with layers swapped to RAM: peak GPU memory and RAM at 15,000
  and 30,000 tokens (our median and longest), seconds per step, a checkpoint saved and resumed, and the adapter
  converted to GGUF and loaded by llama.cpp with `--lora` on the 4-bit base (no merge of 113 GB of weights needed).
  The real cost of a round is computed from the probe, not estimated.
- **Then:** one supervised pass on the 3,313 examples; the tuned adapter evaluated free on Kaggle T4s (base Q4_K_M +
  adapter) on the held-out laws and golden dev; preference training only if the first pass helps.
- **Recorded in:** this entry; FINETUNE-PLAN's addendum after the probe.

### D-269 · 2026-12-05 · Policy /8 and two checker fixes; re-test: ours 37/39, Qwen4 33/39; on 40 held-out questions Qwen4 36, ours 34
Area: L4 generation (D-202, D-235, D-267, D-268) · Status: decided (measured); its writer decision superseded by D-278
- **Policy /8** (`nizam/generation/prompt.py`), from the failures read in `qwen4cmp`:
  - the no-citation rule now covers every text the model writes, `missing_facts` questions included;
  - it covers the provision the question itself names ("This provision provides", never "Section 12 provides");
  - Part, Chapter and Schedule numbers are added to the forbidden list;
  - no quote of one or two words; a lead-in quote carries the words that hold the rule;
  - one law per claim;
  - a condition is not a duty ("applies only if", not "must", unless the quote says "shall" or "must");
  - a last check of every text before the reply ends.
- **Checker fixes** (`tools/finetune/conventions.py`, the D-235 conventions check), both false positives found in
  `qwen4cmp`:
  - "three times the amount" is a multiplier with the unit "times", so it is no longer matched to "three years";
  - "is not limited to" and an "only" in another sentence no longer count as calling an inclusive definition
    exhaustive.
- **Comparison export:** the LAWS block is matched by its own lines and set aside on both sides of the drift check
  (`policy_ab_export.py`). Held-out prompts built under /7 had been reported as drifted.
- **Tools:** `gen_smoke_kernel.py` records peak GPU and host memory (MemWatch). `compare_answers_md.py` writes every
  answer word for word, with its outcome and quotes; labels are rendered from the packet (INV-1).
- **Measured** (`qwen4p8`, Kaggle 2× T4, one llama.cpp build `8b8de44`, Q4_K_M, thinking off, grammar, greedy):

  | | the 39 | the 39 without the 2 drifted packets | held-out 40 | all 79 verified / clean | median s |
  |---|---|---|---|---|---|
  | ours (Qwen3.8-27B) | 37 | 36 / 37 | 34 | 71 / 66 | 124 |
  | Qwen4-35B-A3B | 33 | 32 / 37 | 36 | 69 / 66 | 43 |

  - Paired: 5 against 1 on the 39, 3 against 5 held out.
  - GPU loaded: 20.9 against 21.3 GiB.
  - Qwen4's refusals are format rules: quotes under 3 words (4), quoted words not in the evidence (3), no verified
    short answer (3).
- **Decided:** policy /8 is the served policy; ours stays the writer (C6, D-268's aim unchanged). On unseen laws
  Qwen4 is level, and its failures are what the fine-tune targets.
- **Recorded in:** docs/WRITER-QWEN4-COMPARISON.md §6a; docs/MODEL-EVALUATIONS.md §3;
  evals/results/modelcmp-qwen4p8-2026-12-05.json; docs/writer-answers/policy8-2026-12-05.md.

### D-268 · 2026-12-05 · Owner: improve Qwen4-35B-A3B to be the writer; batches after 12 paused; the 39 prompts are no longer an exam
Area: L4 writer choice and training data (supersedes D-267's "Qwen3.8-27B stays" as the target of fine-tuning; D-187, FINETUNE-PLAN) · Status: superseded in part by D-278 (Qwen4 is the writer now, not on condition)
- **Owner (5 Dec, 16:35):** make Qwen4-35B-A3B the writer by improving it, and pause the batches started recently.
- **Done:** the scheduler is stopped; batch 13 (account 7, started 10:40, about 6 h in) was cancelled, nothing fetched;
  batches 14–19 are not pushed. Batches 07–12 (started 06:25–06:38) ran on, because they were minutes from their end;
  batch 10 had already landed at 16:18. Their Qwen3.8-27B answers stay training data: checked answers from the
  stronger model teach the smaller one.
- **Qwen4's 8 failures on the 39 are all rule-following, none is law:** 5 claims name a unit or a law's year in their
  text ("Section 1", "section 2", "Part II", "Ordinance, 1971"); 1 support quote under 3 words; 2 answers whose
  short-answer claim failed (one by CITATION_DRIFT). These are what grounded fine-tuning fixes best.
- **The 39 prompts are no longer an exam for a tuned model:** 28 of their 39 questions (every `tq-` one) are in the
  full-run training prompts (`full1`, 6,389). A tuned writer is judged as FINETUNE-PLAN §0.5 says: held-out laws,
  golden dev, golden test once; of the 39, only 11 stay unseen (the 9 smoke prompts, `tq-00008`, `tq-00016`).
- **The path, in order, each step measured before the next:**
  1. The rest of the training answers (chunks 13–19 and the 36-prompt top-up) are written by Qwen4 itself: its clean
     replies become examples and its failures become preference pairs against a clean reply, so the pairs aim at its
     own mistakes; at about 2.5× the speed. Needs the generation kernel to take the Qwen4 config (D-267's split GGUF).
  2. A memory probe before any rental: bf16 LoRA on Qwen4 at our full lengths (training examples median about 53,000
     characters, p90 78,000, max 104,000; owner: no trimming). The only published recipe (Unsloth) trains attention
     only at 1,024 tokens and gives no memory figure for this model.
  3. bf16 LoRA (not on Kaggle T4s: no bf16), then merged, converted to GGUF (llama.cpp `8b8de44` reads `qwen4exp`;
     a merged checkpoint's conversion is unproven), Q4_K_M, graded tuned 4-bit against base 4-bit.
  4. **Adopted only if** the tuned Qwen4 verifies more than Qwen3.8-27B on the held-out sets with no failure class
     worse (FINETUNE-PLAN §0.5). Until then Qwen3.8-27B stays the served writer.
- **Not promised:** 39 of 39. Our own writer verifies 35; the target is to beat it on unseen questions.
- **Recorded in:** this entry; FINETUNE-PLAN gets an addendum when the memory probe settles feasibility.

### D-267 · 2026-12-05 · Qwen4-35B-A3B on our 39 prompts: 31 verified against our writer's 35, 2.5× faster; the writer stays
Area: L4 writer choice (D-187, D-201, D-222 C6; owner asked for the bake-off, 5 Dec; owner delegates to the recommended option) · Status: superseded by D-278
- **What:** Qwen4-35B-A3B (released 4 Dec 2026, Apache-2.0; mixture of experts, about 3B active of 35B, plus a 20B
  n-gram table; 56–57B on disk) answered the same 39 prompts as `writercmp3`, byte for byte: Kaggle 2× T4,
  ggml-org Q4_K_M (rev `06c1bf2`), thinking off, schema grammar, greedy, llama.cpp `8b8de44`. Graded by the
  production checks; the references were regraded the same day.
- **Result:** verified 31 of 39 (clean 28) against Qwen3.8-27B's 35 (33) and Gemma-4-31B's 29. Paired against ours
  0 to 4 (p = .125): it verified no question ours missed. Its refusals are ours in kind: 5 claims with a written
  provision or year. Median 50 s and 842 output tokens an answer against 123 s and 907; 21.3 GiB loaded on the two T4s.
- **Decided:** C6 stands. Qwen3.8-27B stays the writer and the generator of the training answers. Qwen4 is noted as
  the fast candidate, to re-run if the fine-tuned writer loses its comparison or a fine-tuning path for it exists.
  Not controlled for the llama.cpp build (references on `f6d944f`); Qwen4 scored lower, so a control would not change this.
- **The pause:** the owner held new training batches until the result (5 Dec, 05:20); batches 07–10, started
  05:10–05:17 on accounts 3, 4, main and 6, were cancelled about 15 minutes in and re-queued, nothing fetched. With
  this result the batches resume on Qwen3.8-27B. Batch 06 (account 7) ran on.
- **Kaggle hours, observed:** accounts 2, 3, 4, main and 6 were refused at 04:30–04:31 PST on Sat 5 Dec and accepted
  from 05:02. Kaggle publishes no reset time; this is one observation.
- **Also:** chunk 04 (account 5): 596 answers, 26 prompts not started before the time budget, 234 examples, 118
  pairs; chunk 05 (account 6): 638 answers, 5 not started, 266 examples, 121 pairs. Chunks 00–05: **1,543 examples,
  717 pairs**; 36 prompts not started, listed in `full1/not-started.tsv` for a top-up run.
- **Recorded in:** docs/MODEL-EVALUATIONS.md §3; `evals/results/modelcmp-qwen4cmp-2026-12-05.json`;
  `tools/kaggle/gen_smoke_kernel.py` (a model may be a split GGUF: `extra_files` beside the first shard).

### D-266 · 2026-12-04 · The law-word check: the 800 new definition questions are not generated; chunk 01 graded
Area: fine-tuning data generation (D-257, D-259, D-265; owner delegates to the recommended option) · Status: standing
- **The check D-257 set, read on chunks 00 and 01 as D-259 planned:** on lw1's 68 prompts the untrained writer's verified
  answers keep the law's own terms 0.970 on average, every term in 93%, and 96% of the prompts give an example. On the
  template questions beside them: 0.960, 84%, 85%. Over chunks 00 to 03 (129 lw1 prompts): 0.966 and 90%. The writer
  already keeps the terms on law-word questions, so the new ones would teach what it does.
- **Done:** lw2's 700 prompts (what was left of the 800 after the clean-up pass) are not generated. Chunks 20 and 21 (lw2
  only) moved to `full1/dropped-lw2/`; chunk 19 keeps its 233 prompts from the other sets, its exported copy kept there
  too, with how to restore it. About 22 GPU hours saved (700 prompts at the export's 10 h per 324). Nothing of them had been pushed.
- **Not affected:** lw1's own prompts stay in every chunk, and its language pairs (D-235) still come from them.
- **Chunk 01:** 648 answers, none failed; 270 examples (83.3%), 127 pairs. Chunk 02 (account 5): 638 answers, 5 prompts not
  started before the time budget (listed in `full1/not-started.tsv`); 262 examples of 319 (82.1%), 119 pairs. Chunks
  00 to 03: **1,043 examples from 1,296 prompts**, 478 pairs.
### D-265 · 2026-12-04 · The first two chunks of the full run graded: 511 examples from 648 prompts; two accounts out of GPU hours
Area: fine-tuning data generation (D-259, D-261) · Status: standing
- **Grading a chunk** (`tools/finetune/gather_replies.py OUT EXPORT SETS CHUNK...`, then `select_examples.py OUT`): the
  chunk's prompts carry no packet, so the packet and question come from the sets the export was built from
  (`finetune/fresh`, not the older copies: one prompt of chunk 00 exists only there). The example keeps the chunk's own
  messages. A prompt without a packet, a qid in two sets, a reply to a prompt not in the chunk or a chunk not fetched is
  refused. Checked: all 648 prompts compile again word for word from the gathered packet (policy /7).
- **Chunk 00:** 648 answers, none failed; 261 examples (80.6%), 110 preference pairs. **Chunk 03:** 648, none failed;
  250 examples (77.2%), 122 pairs. By set over both: hard 188 of 260 (72%), law words 59 of 62 (95%), template 202 of
  244 (83%), situations 47 of 62 and 15 of 20.
- **The law-word check (D-257, D-259):** on lw1's 62 prompts the untrained writer keeps the law's terms in its verified
  answers 0.959 on average, all of them in 87%; on the template questions 0.964 and 84%. It already keeps the terms
  there, which points to dropping the 800 new questions (lw2, chunks 19–21). Read again when chunk 01 lands, as planned.
- **Hours:** the main account and account 2 reached Kaggle's 30-hour weekly GPU limit (chunks 04 and 05 refused at push,
  nothing queued). Chunk 01 runs on account 6, chunk 02 on account 5.
- **4 Dec, 02:00:** drive E: went offline for a while; the local watchers stopped, the Kaggle jobs ran on. Re-attached by
  status, nothing pushed twice.
- Where: tools/finetune/gather_replies.py, tests/test_gather_replies.py.

### D-264 · 2026-12-04 · The TPU writer failed its rule: the free TPU writes no training answers
Area: fine-tuning data generation (D-260, D-261) · Status: standing
- **Result** (`evals/results/tpu-writer-2026-12-04.json`; the np4 check's 100 prompts, the one citing a replaced unit
  dropped from both arms, graded against its `base` replies): every request replied, and fast, at 1,857.6 answers an
  hour (100 prompts in 194 s; start-up apart: 2,720 s download, 730 s to serve). But **clean 2 against 71, verified 2
  against 75**: 69 clean replies lost, none gained, none word for word the same. The rule allowed 3. It fails.
- **Not a prompt fault:** each prompt reached the model at exactly the GPU's token count, under the same schema.
- **What the replies do wrong:** 17 of 100 answer the bribery worked example in the system prompt instead of
  the question (the GPU, none); 44 of the 69 losses are a rule claim without its quote or a quote not in the evidence
  it cites; 25 replies name a law or section in the claim text. They are also short: 50,447 tokens over 100 replies
  against 89,239.
- **Why, not known:** bf16 should do no worse than the 4-bit GGUF, so the fault is likely in the engine, not the weights.
  D-260 recorded that TPU v5e is "experimental" in vLLM TorchTPU and no 27B hybrid model is validated on it. Not chased:
  the GPUs carry generation (D-261), and a new try would need a new run under the same rule.
- Where: tools/kaggle/np4_grade.py (an ARM_RESULTS ARM_CONFIG pair grades another run's configuration against `base`,
  with the TPU rule's 20 answers an hour), tests/test_np4_grade.py.

### D-263 · 2026-12-04 · The database's state is a generated document; the stale schema and state docs brought to 4 Dec
Area: process/docs (extends D-262; docs/03 §11, SCHEMA.md) · Status: standing
- **New, generated:** `docs/DATABASE-STATE.md`, by `tools/db_state_report.py`, read-only from the live catalogue. It holds the
  overview (size, Postgres, collation, extensions, settings, WAL, migrations checked against git both ways), exact corpus
  counts, the space of every table and materialized view (table data, indexes, long values, rows, dead rows, last vacuum),
  health (invalid indexes, unchecked constraints, large never-scanned indexes, RLS, roles), every migration with its sha256,
  and the full schema: every column, constraint, index, trigger, policy, view definition, function, enum and sequence. Never
  edited by hand. It is what is *there*; SCHEMA.md stays what each table *means*, and where they differ on a column the
  generated file is right.
- **Why:** SCHEMA.md described the database of 17 Nov (53 tables, 103 migrations, 4.8 GB). 42 tables and views were
  unnamed in it, among them everything from 0139 to 0148, and its enum list lacked `division` and three types. A hand-kept
  count goes stale within a day (the tripwire lesson in CLAUDE.md); a generated one does not.
- **Brought to 4 Dec:** SCHEMA.md (header; `operative_provision` gains 0146's verified-invalidation filter; the smaller
  evidence tables named; `source_not_law`; the citator, facets and judgment-prune tables 0139–0149; the views to query;
  enums from the catalogue; migrations). CLAUDE.md's measured facts (10,809 laws, 1,200,068 provisions, 64,273 judgments,
  14.6 GB) and repo layout. Regenerated from the database: AGENT-CONTEXT.md, PENDING-REGISTER.md (1,643 laws to work on),
  law-register/.
- **Database, 4 Dec 00:09–00:40:** 14.6 GB (table data 8.2, indexes 6.0); 153 migrations, none missing; 740 indexes, none
  invalid; no unchecked constraint; no dead-row backlog; WAL 1.7 GB. The chunk fingerprint equals the 3 Dec clean-up pass's
  (`1160408:-1235045991521`): nothing recorded since.
- **Found, not changed:** `law_citation_count` (0107, the library's order) was measured on 17 Nov; the 467 laws released
  since have no row. Rebuilding it is `tools/measure_law_citations.py`, a corpus-derived job left for a quiet corpus. Only the
  owner role `nizam` exists, so the six RLS-forced generation tables have no policies yet (an application role is L6 work).
- **Where:** `tools/db_state_report.py`, `docs/DATABASE-STATE.md`, `docs/SCHEMA.md`, `CLAUDE.md`.

### D-262 · 2026-12-03 · The transfer kit carries the models again; its space check follows the real database; the database read healthy
Area: process/deploy (extends D-087; D-098, D-099, D-101) · Status: standing
- **Fixed in `build_kit.sh`:** it listed only the files at the top of each export. The query encoder, its GPU bundle and the
  rerankers have lived in folders since 19–20 Nov, so a kit built after that would have carried them empty, and the new
  laptop could have served lexical search only. It now walks the folders, checks every file's size inside the zip, and refuses
  a zip whose encoder or reranker is missing. No kit was built between, so no teammate received a faulty one.
- **Fixed in `SETUP-NIZAM.ps1`:** it asked for 20 GB free, from a 5 GB database. The cluster is about 16 GB now and the two
  copies stay beside it: 35 GB plus the size of the zip. The audit's count is no longer written into it.
- **Parser:** the repair lane's change to `nizam/corpus/segment.py`, on which laws 8955 and 7156 stand, was uncommitted. The
  kit ships committed code only, so it was reviewed, tested with the whole suite, and committed on its own.
- **Database, read 3 Dec 21:17–21:23** (`/mnt/e/nizam-data/status-2026-12-03/`): audit 59 of 59; 10,809 released laws; 740
  indexes, none invalid; no unchecked constraint; all 1,160,408 law chunks and 770,840 judgment chunks with their vectors;
  every source file read, no page gap. 15 GB. Five tables held 7–11% dead rows from the repairs and are vacuumed before the export.
- Where: tools/teammate-kit/{build_kit.sh, SETUP-NIZAM.ps1}, SETUP.md.

### D-261 · 2026-12-03 · The np4 check passed its rule: training answers are generated four at once
Area: fine-tuning data generation (D-254, D-257, D-258) · Status: standing
- **Result** (`evals/results/np4-check-2026-12-03.json`; 100 prompts, one citing a replaced unit dropped from both arms):
  every np4 request replied; verified 75 one at a time, 73 at four; clean 71 and 68. The rule allowed a drop of 3 on
  each, so it passes, **on clean exactly at its limit**.
- **What was lost:** three clean replies, none gained. The two arms wrote 46 of 99 replies word for word the same. The three
  took another wording part way and the checks refused each: a claim naming "Chapter V", a quote that is not in
  the unit it cites, a conflict left undisclosed. Three against none is also what chance gives one time in four, so this neither shows a real
  loss nor rules out a small one.
- **What it can cost:** a refused reply never becomes an example, so four at once can lower the yield by a few prompts in a
  hundred, not let a worse answer into training. This is generation of training answers only: it says nothing about serving.
- **Speed:** 51.6 answers an hour against 33.8 (1.53x); with two replies a prompt 65.0 against 38.9 (1.67x, 24 prompts).
- **Built:** `gen_smoke_kernel.py` takes `parallel` and `llama_cpp` from config.json (a worker per slot, each slot keeping the
  whole 32,768 tokens, a prompt's two replies in order on one worker, the prompts not started in time listed). The export
  sets four and the tested commit ee467158, and estimates 70 s and 41 s of session time for a first and a further reply.
- Where: tools/kaggle/gen_smoke_kernel.py, tools/finetune/full_export.py, tools/kaggle/np4_grade.py.

### D-260 · 2026-12-03 · Owner: the writer is tried on Kaggle's free TPU for part of the training answers, under a rule written first
Area: fine-tuning data generation (D-251, D-254, D-258) · Status: test running
- **Why now:** the plan said the fast serving engines have no TPU kernel for the writer's Gated DeltaNet layers. Read again on
  3 Dec, that is out of date: vLLM TorchTPU (announced 20 Oct 2026; 0.33.0 on PyPI) has them, and JSON-schema output on TPU.
- **What its documents do not say:** TPU v5e, the Kaggle type, is "experimental", with no nightly matrix; no 27B dense hybrid
  is listed as validated (Qwen3.5-27B: manual v7x runs only); no memory or speed figure for one on v5e.
- **D-251 stands:** this is generation only. Training on the free TPU stays closed.
- **Test** (`tools/kaggle/tpu_writer_kernel.py`): Qwen/Qwen3.8-27B in bf16, 8 chips, 32,768 tokens of context, nothing
  trimmed, no fp8 cache; three settings that differ only in how much work shares the chips at once, the first that answers
  the longest prompt is kept; then the np4 check's 100 prompts. The replies cannot be today's word for word (bf16, not the
  4-bit GGUF), so they are graded against the np4 check's `base` replies.
- **Rule** (`evals/results/tpu-writer-rule-2026-12-03.json`, before any reply): usable if every request replied, clean and
  verified each within 3 of base, and at least 20 answers an hour. Otherwise the TPU writes no training answers.
- Where: tools/kaggle/tpu_writer_kernel.py, tools/finetune/chains/tpu_writer.sh, docs/FINETUNE-PLAN.md (the corrected note).

### D-259 · 2026-12-03 · The clean-up pass over every training set: 8,807 prompts, none on a replaced unit; the first full export, 14,178 answers
Area: fine-tuning data (D-253, D-257, D-261) · Status: standing; generation started 3 Dec
- **The pass** (`tools/finetune/chains/fresh_pass.sh`, 17:35–21:08): on a still corpus (its chunk fingerprint checked between
  steps), every set's slates were rebuilt, the 3,590 question and passage pairs no earlier run had scored were scored in one
  NF4 job on Kaggle, and every import was run again through the real `retrieve()`. The old sets are kept.
- **Result:** 8,807 prompts (template 2,817, law words 646, the 800 new definition questions 715, situations 591 and 1,047,
  hard 2,991). 42,208 cited units, all released today (169 prompts of the old sets cited a replaced one); no qid in two sets.
- **Refused, and dropped, not patched:** 148, 73, 85, 7, 34 and 258 in that order, most of them by the gate
  (INSUFFICIENT_EVIDENCE) or because the law or the named section was not among what search returned. 128 hard prompts
  fell because a section they must see was not retrieved.
- **Known limit:** five situations that today's gloss would change keep the vectors they were encoded with.
- **The export** (`/mnt/e/nizam-data/finetune/full1`): policy /7; the misread-text list regenerated on today's corpus
  (12,345 provisions); 36 prompts built on a misread section left out; 305 of held-out laws kept for choosing the
  checkpoint; hard prompts capped at 3,000 (1,377 left out, listed). **7,089 prompts, two answers each, 14,178 answers, 22
  chunks, about 219 GPU hours** at D-261's measured speed.
- **Order:** the export sorted by qid, which put one kind of question in each chunk. It now uses a fixed shuffle, and
  `--last` puts the 800 new questions in the last chunks: the first two chunks hold 68 of the older law-word questions, and
  if the untrained writer already keeps the law's terms on them, the new ones can be dropped before they are generated.
- Where: tools/finetune/chains/{fresh_pass,gen_chain}.sh, tools/finetune/full_export.py.

### D-258 · 2026-12-03 · np4 is tested on 100 prompts under a rule written first
Area: fine-tuning data generation (D-252, D-254, D-257; owner: no loss of quality or accuracy) · Status: test running
- **Question:** may training answers be generated four at once (llama-server `-np 4`)? On 16 prompts it was 1.37x faster; 6
  replies were word for word today's and one clean answer was lost, one gained, which proves nothing either way.
- **Test** (Kaggle account 5, 2x T4): 100 prompts drawn with seed 258 from what will be generated (the five sets after the
  3,000 cap, the first test's 16 left out): 41 hard, 23 medium, 36 easy; 7 of them situations, where the pool holds about
  14% (the draw was not repeated). One greedy reply each from `base` (one at a time) and `np4`, both on llama.cpp
  ee467158, whose 16 replies were byte for byte today's build's. Then both on the first 24 prompts with two replies
  each, for hours only.
- **Rule** (`evals/results/np4-rule-2026-12-03.json`, before any reply): adopt if every np4 request returned a reply,
  clean(np4) >= clean(base) - 3 and verified(np4) >= verified(base) - 3, over the same prompts. Otherwise one at a time.
  The packets graded are those snapshotted now (`embed/np4check-packets.jsonl`), so the freshness pass cannot move them.
- **Known limit:** 100 prompts see only a drop of several points.
- Where: tools/kaggle/{speed_kernel,speed_export}.py.

### D-257 · 2026-12-03 · Owner: two answers for every question, 800 more definition questions, hard prompts capped at 3,000
Area: fine-tuning data (D-233, D-235, D-254; owner, 3 Dec) · Status: standing; the 800 questions wait for a quiet corpus
- **Two answers each** for easy, medium and hard (`difficulty.CANDIDATES`, was 1 / 2 / 4). No extra tries for hard ones: some
  hard questions will have no clean reply and drop out; the loss is reported per family after generation.
- **At most 3,000 hard prompts** at export (`full_export.py --hard-cap 3000`, `cap_hard`). A situation's English, Urdu and
  Roman Urdu prompts stay or go together; places are shared equally between the strata (each hard family, the
  situations, v1, lw1), so small families are kept whole; the choice is a hash, the same on every run. The prompts left
  out are listed in OUT/over-cap.jsonl. On today's sets, before the freshness pass and the held-out laws:

  | stratum | H1 | H2 | H3 | H4 | H6 | H7 | situations | v1 | lw1 | all |
  |---|---|---|---|---|---|---|---|---|---|---|
  | hard now | 930 | 636 | 789 | 396 | 142 | 74 | 1,237 | 150 | 12 | 4,366 |
  | kept | 558 | 558 | 555 | 396 | 142 | 74 | 555 | 150 | 12 | 3,000 |

  8,070 prompts become 6,704; at two each, 13,408 answers, about 346 session-hours at pilot3's 117 s / 69 s.
- **800 more "means" definitions** (`law_words_questions.py --more-means 800 --exclude .../lw1` -> `finetune/lw2`): laws lw1's
  definition questions do not ask about, new terms first, no misread unit, no amending law. "includes" definitions are
  nearly used up (241 under the same rules, 200 asked) and the base writer already reads the drafting conventions right
  about 99% of the time; its language gap is keeping the law's own terms (about 90%, one pilot, other question types).
- **Check before the set is generated in full:** the first answers are generated for law-word questions; if the untrained
  writer already keeps the terms there, the 800 are not worth their hours and are dropped.
- **Accounts:** the owner confirms that the holders of accounts 5 and 6 agreed (3 Dec). Closes D-254's open line.
- Where: tools/finetune/{difficulty,full_export,law_words_questions}.py; tests/test_finetune_cap.py.

### D-256 · 2026-12-03 · The 1968 Standing Orders record carries the wrong Gazette attachment

Area: corpus repair · Status: source gap declared, replay pending an as-made copy

- Document 9513 is labeled as West Pakistan Ordinance VI of 1968. All seven scans are pages 637–643 of the 23 December 1975 Gazette. The issue contains the Labour Laws (Amendment) Ordinance, XXVI of 1975, and the beginning of the next instrument. Schedule row 5 cites the 1968 Ordinance as an amended law.
- Official refetch 257 returned the identical file. Source gap 125 records the missing as-made copy. The released Pakistan Code consolidation, 2950, is a separate edition. The 1968 Gazette folios are 1922-A to 1922-L. The archive catalogue lists two May 1968 Extraordinary volumes, serials 906 and 907. [Pakistan Code consolidation](https://pakistancode.gov.pk/pdffiles/administrator5b5a573f3bc475ac52eaf06c3dba6c45.pdf) · [KP Archives catalogue](https://www.kpdal.gov.pk/AOPAC/index.php?p=pub&per=25&pg=429)
- Separately staged the two-page reading of 5278 for the batch after the five queued replays. Its dry run builds all four sections, the preamble, both first subsections and the three definitions. The recorder accepted all 21 readings.

### D-255 · 2026-12-03 · Thirteen OCR repairs verified live and five more scan readings prepared

Area: corpus repair · Status: thirteen replays verified, corpus-wide refresh running

- The previous refresh lacked 15,252 GPU vectors. Re-fetching the completed private Kaggle output recovered the shard, and the preflight matched all missing chunk IDs and the active model revision. After the load, the corpus audit passed, including A22. The refresh now validates the downloaded shard before applying it and retries a failed fetch.
- Replayed and checked documents 9296, 9393, 6844, 8934, 7067, 7758, 7156, 6886, 7055, 8211, 8955, 9000 and 9116. All thirteen are present in the release view. The standard release count query returned 10,809. Each document passed the section census and leak scan. The Sales Tax Act now has 40 sections, with the clipped words in section 38(3) marked against source gap 123.
- Prepared four complete readings for 8877, 5241, 5527 and 5701. Document 5701 now builds all 23 sections from six pages, including its printed section 2(3-A) and both branches of the payment proviso. The reading retains the printed source edition. The later substitution in section 1(3) is tracked separately with the [1984 amending Ordinance](https://sindhlaws.gov.pk/setup/publications_SindhCode/PUB-15-000668.pdf).
- The refetch for 8996 returned the same two images. The second is folio 2334, a land schedule belonging to the previous instrument. Source gap 124 records the missing continuation after folio 2335. The reading marks the break in section 2(a) and excludes folio 2334.
- The tracked queue contains 1,300 distinct documents, with 55 complete and 1,245 remaining at this checkpoint. See [repair-status.csv](text-quality/repair-status.csv).

### D-254 · 2026-12-03 · The speed test read: at best 1.4x, and not word for word the same; the answer count is 22,662, not 13,000
Area: fine-tuning data generation (D-252, D-253; owner: no trimming, no loss of quality) · Status: measured; no configuration adopted
- **Result** (16 untrimmed prompts, one greedy reply each, 2x T4, llama.cpp; `evals/results/speed-d252-2026-12-03.json`,
  `tools/kaggle/speed_grade.py`; pinned build f6d944f6, master ee467158):

  | configuration | answers/h | speed | identical replies | verified | clean | memory per card |
  |---|---|---|---|---|---|---|
  | base_pinned (today) | 28.1 | 1.00 | 16 of 16 | 12 | 11 | 10.1 / 10.8 GB of 15.4 |
  | base_master | 28.0 | 1.00 | 16 | 12 | 11 | same |
  | ubatch2048 | 25.9 | 0.92 | 3 | 10 | 9 | |
  | tensor split | 33.2 | 1.18 | 2 | 10 | 9 | 10.4 / 10.4 GB |
  | ngram_simple | 31.3 | 1.12 | 5 | 10 | 9 | |
  | ngram_mod | 30.2 | 1.08 | 4 | 12 | 12 | |
  | np4 (four at once) | 38.4 | 1.37 | 6 | 11 | 11 | 13.4 / 14.1 GB |
  | np4 + ngram_simple | 39.7 | 1.42 | 3 | 10 | 9 | 13.4 / 14.2 GB |
  | row split | did not start ("device CUDA0 does not support split buffers") | | | | | |
  | mtp | did not start (the GGUF holds no MTP layers) | | | | | |
- **Two statements of mine were wrong.** The 4-10x estimate given before the test: the best measured is 1.42x. And D-252's
  "lossless by design": everything that changes batching, the split or the drafting changed most greedy replies (only the
  newer build alone kept all 16), because floating-point order moves close choices. Same weights, different text.
- **What the grades can and cannot say.** 16 prompts cannot separate 9 clean from 11; a two-case difference is noise here,
  and so is np4's one lost, one gained. There is no evidence np4 hurts, and no proof that it does not.
- **Speculation helps little:** ngram_simple's drafts were accepted about 21-24% of the time in the last requests logged.
- **The workload recounted** from the landed sets' difficulty tiers (easy 1, medium 2, hard 4): 8,070 prompts, of them
  4,366 hard, make 22,662 answers, about 540 session-hours at pilot3's 117 s / 69 s; a flat 2 makes 16,140 and about
  420 hours. The plan's ~13,000 and ~380 hours assumed fewer hard prompts. np4 would bring 540 to about 395 hours if its
  gain also held for repeated tries of one prompt, which this test did not measure.
- **Open, for the owner:** whether to spend a larger comparison (about 100 prompts) on np4 before using it, and whether to
  cut the number of answers (a cap on the hard families, or a flat 2) or rent.
- **Accounts:** the owner has not yet confirmed that the holders of accounts 5 and 6 agreed; no further job runs on either
  until then.

### D-253 · 2026-12-03 · The GPU rebuild landed: 8,070 prompts; two corrections; a freshness pass before the export
Area: fine-tuning data (D-236, D-239, D-248) · Status: standing; the freshness pass waits for the corpus to be still
- **Landed** (all policy /7, every question id in one set only; `rb_finish.sh`, 05:08):

  | set | prompts | easy / medium / hard | refused |
  |---|---|---|---|
  | v1gpu (2,965 template questions) | 2,816 | 1,867 / 799 / 150 | 149 gate |
  | lw1gpu (719 law-word questions) | 646 | 343 / 291 / 12 | 62 gate, 11 seed unit not in the packet |
  | v3gpu2 (204 situations, 3 languages) | 591 | 0 / 129 / 462 | 7 seed law not retrieved |
  | v3gpu (350 situations, 1 Dec) | 1,050 | not re-tiered here | see D-239 |
  | hard1-import | 2,967 | 0 / 0 / 2,967 | 243 |

  The top-up was small: 145 new pairs of 181,619 for the rebuild, 98 of 68,546 for hard1.
- **Correction 1 (D-248's follow-up and commit 62bde08 gave the wrong cause).** hard1's 248 RETRIEVAL_DEGRADED refusals were
  put down to repaired passages. Measured afterwards: only 46 of the 248 questions need a new pair, and 202 have exactly
  the slate they had first. 218 of the 248 passed on the second import. The likely cause is that the first import ran
  (14:16-14:57) while the other lane's recording and refresh were changing chunks and vectors, so retrieval built
  passing slates; that timing is an inference, not a proof. Rule from now on: no import while a replay or its
  refresh runs.
- **Correction 2 (mixed gate calibration).** The gate caches its calibration per process. v3gpu (1 Dec) and hard1's first 915
  situations were judged by the gpu-nf4 calibration D-248 replaced (tau .714491); the rest by the new one (.663215). The
  packets do not record it. How many verdicts differ is not measured.
- **Stale citations.** Of 38,162 cited units 53 are no longer released (replays renumber 29 multi-instrument laws, D-247), and
  81 prompts cite one: 72 in v3gpu, 9 in hard1-import. They must not be trained on as they stand.
- **Decision:** one freshness pass immediately before `full_export`, with no replay running: rebuild slates, top up, and
  re-import v3gpu and hard1 whole (the current calibration, the current units), then refuse any prompt whose packet
  cites a unit the release does not serve. It needs local hours and a small Kaggle job, no new question encoding
  except for glossed texts. It is not run yet, because the garble lane is still recording.
- Where: tools/finetune/{topup,build_prompts,rewrite_import}.py, tools/finetune/chains/rb_finish.sh.

### D-252 · 2026-12-03 · Making the writer faster without changing what it writes: support read, a lossless speed test
Area: fine-tuning data generation, serving (D-203, D-251; owner, 3 Dec: "don't trim input or output, don't hurt any
quality or accuracy") · Status: test running; nothing adopted until its replies are compared
- **Measured today (pilot3, 2× T4, llama.cpp, Q4_K_M):** a median answer reads 16,951 tokens at ~475 tokens/s (36 s) and
  writes 894 at 11.0 tokens/s (81 s): 117 s, or 69 s when the prompt was just read. ~13,000 candidates ≈ 380 GPU-hours.
- **Support, read 3 Dec (sources: GitHub issues and the llama.cpp docs, not release notes):**
  - vLLM on a T4 is out for this model: Qwen3.5's Gated DeltaNet Triton kernel does not compile for sm_75 in bf16
    (strands-labs/strands-decider #113) and vLLM 0.17 hangs on Qwen3.5-27B on T4s (vllm-project/vllm #36589). Staying on
    llama.cpp also keeps the very same GGUF weights.
  - llama.cpp (docs/speculative.md, tools/server/README.md): `--split-mode {none,layer,row,tensor}` (row and tensor
    use both cards on every layer; tensor is experimental); `-np` slots with continuous batching (default on);
    `--ctx-checkpoints` (default 32 per slot) for prompt reuse on hybrid models; `--spec-type` ngram-simple / ngram-mod
    (drafts copied from the prompt and the reply so far) and draft-mtp (the model's own MTP head).
  - Reported hybrid-model problems, so nothing is assumed: draft-model speculation 2.2–2.4× slower on Qwen3.5
    (llama.cpp #32776), crashes under parallel load (#20222), slot-local checkpoints (#22942), rollback fixed by
    recurrent-state checkpoints (#20075).
- **Lossless by design:** the same GGUF and revision, the same 16 untrimmed training prompts (8 hard1, 8 v3gpu, seed 252),
  the same request (json_schema, temperature 0, thinking off, max_tokens 2000). Speculative drafts are checked by the
  model itself; split mode, batch sizes and slots change only how the same arithmetic is scheduled. Replies are compared
  word for word with the baseline's; any that differ (floating-point order can change a greedy choice) are graded by
  the production checks before a configuration is adopted. No input or output is trimmed.
- **Configurations:** base_pinned (today's), base_master, ubatch2048, row, tensor, np4, ngram_simple, ngram_mod, mtp,
  np4_ngram; 35 minutes each at most (`tools/kaggle/speed_kernel.py`, `speed_export.py`; account 5, Kaggle 2× T4).
- Accounts 5 and 6 added (owner's tokens, 3 Dec; files only, kg.sh `KG_ACCOUNT=5|6`).

### D-251 · 2026-12-02 · The free TPU is closed for the writer's fine-tune; training waits for a rented GPU
Area: fine-tuning host (D-245) · Status: standing; the spend is the owner's decision
- **tpusmoke4** (the diagnostic D-245 allowed, Kaggle TPU v5e-8, torch_xla 2.8): the weights now shard as meant
  (6.26 GiB per chip sharded, 0.48 GiB replicated, none of the 1,441 tensors left whole), yet the first training
  step at 1,024 tokens still runs out of memory (192 MB asked, 50.8 MB free of a chip's 16 GiB). About 10 GiB per chip
  goes to training state and compiled buffers, not to the weights; making it fit would mean writing the trainer's
  sharding by hand, not changing a setting. The memory report itself also failed (an SPMD device check).
- **Decision (D-245's plan):** no further TPU runs. Round 1 trains on a rented GPU in bf16 (docs/FINETUNE-PLAN.md),
  at the prices vendor-verifier read on 2 Dec (RunPod Community A100 80GB $1.19–1.39/h, H100 PCIe $1.99/h, per second,
  prepaid from $10; about 6–15 GPU-hours, $12–30). Renting is the owner's spend to approve.
- Evidence: /mnt/e/nizam-data/embed/out-tpusmoke4/out/run.log; tools/kaggle/tpu_smoke_kernel.py.

### D-250 · 2026-12-02 · Verified corpus replays and the next scan-checked batch

Area: L1 corpus (D-241, D-242, D-247) · Status: standing

- Verified four more replays in release (5572, 6138, 8874 and 8813), and applied the citation corrections for 5817 and 5774. The released count returned to 10,809 after each replay. The 5774 replay required retiring one older whole-block reading that conflicted with the new source text.
- The Finance Act schedule keeps both printed columns as schedule text, with the three printed conditions under their proviso. A reviewed clause opener can use a valid long romanette, allowing the Essential Supplies Act to cite schedule item (xxv) independently. The Public Offices Order's proclamation recital uses its exact block and normalized text hash.
- Eleven repairs passed scan review and dry runs and are queued for recording. Document 9296 uses the visible text of Gazette page 242 with clipped words marked […]. Official acquisition attempt 255 returned the identical PDF. Source gap record 123 covers the right edge of s.38(3).
- Corpus ledger at this point: 42 completed (30 scan replays or earlier readings and 12 verified consolidated copies) out of 1,300 tracked laws. Eleven repairs are staged within the 1,258 still open. Evidence, queue and the status CSV carry the exact document IDs.

### D-249 · 2026-12-02 · Corpus repair checks and the General Clauses Act source gap

Area: L1 corpus (D-241, D-242, D-247) · Status: standing

- Revalidate the entire ready queue in read-only mode before recording. Check the prototype's section count, subsection paths and footnote leakage. Supersede only the patch records whose printed layout changed. A failed replay must stop before a hold can be lifted.
- The first batch reread 18 laws from their scans and returned all 18 to release. The released count was 10,809 after each replay. The full refresh rebuilt judgment links, facets, golden sets and 15,556 GPU vectors and completed the corpus audit. Further citation fixes for 5817 and 5774 were queued after the live section census and duplicate-path check.
- For 8538, official acquisition attempt 254 returned the identical PDF. The source jumps from Gazette page 560 to 562. Sections 3 and 4 and the opening of section 5 are missing. Record 122 documents the gap and retains the as-made expression in release. The scan, its hashes and the declaration are referenced in `tools/evidence/declare-source-incompleteness-8538.sql`.
- Evidence and status are in `tools/evidence/ocr-garble-2026-12-02/` and `docs/text-quality/repair-status.csv`.

### D-248 · 2026-12-02 · D-238's test read once: glossed GPU queries adopted, the within-law pass not; the GPU rebuild of the template and CPU-built questions
Area: L3 serving (D-238, D-180, D-182) and fine-tuning data (D-236, D-239; owner: get the corpus, search and training questions settled) · Status: standing
- **Test, read once** (195 cases; calibrations frozen on dev before any test score, `gate-cal-wl-{arm}-2026-12-02.json`; rules
  `within-law-rule-2026-12-01.json` and `dense-gloss-rule-2026-12-01.json`; evidence `evals/results/gate-eval-test-wl-*`,
  `paired-test-wl-*`):

  | arm | passed | answered precision | unanswerable recall | strict abstention precision | paired vs base (174 cases) |
  |---|---|---|---|---|---|
  | base | 175 | .9314 [.884, .9603] | .857 | .900 | — |
  | within | 178 | .9213 [.8723, .9526] | .762 | .941 | NDCG@10 +.0008 [−.0075, .0109]; r50 +.0115 [0, .0259] (3 better, 0 worse); NDCG 3 better, 9 worse |
  | gloss | 175 | .9314 [.884, .9603] | .857 | .900 | NDCG@10 +.0004 [−.0064, .0082]; sufficient +1 case (S9-U05 0 → 1) |
  | gloss + within | 179 | .9162 [.8664, .9486] | .714 | .938 | NDCG@10 0.0 [−.0076, .0086]; r50 +.0115 |
- **Glossed GPU queries: adopted.** Every dev rule held (all-cases NDCG@10 +.0016 [−.0040, .0079]; glossed cases' recall@50
  .852 → .963; sufficient +2 cases; refit gate coverage .9697 vs .9733) and the test moved nothing for the worse
  (passes and precision unchanged, one more sufficient bundle). Built: `candidates.dense_text(spec, windows)` encodes
  "question (law words)" where the slate is dense alone (`windows` False, the GPU profile); `NIZAM_DENSE_GLOSS=on|off`
  still forces either way, as the measurement's arms did. The CPU profile is unchanged (its BM25 windows read the glosses).
  The `gpu-nf4` gate calibration is now the glossed refit (features top, margin; tau .663215; dev coverage .9697, out-of-fold
  precision .9517); the fp16 `gpu` entry and the CPU entries are untouched (the fp16 host gets the glossed text under the
  old calibration, an Urdu-only change not measured, and flagged here). Test: `test_a_glossed_question_carries_its_gloss_…`.
  Harnesses that replay a base arm without gloss must set `NIZAM_DENSE_GLOSS=off` from now on.
- **Within-law pass: not adopted, against the letter of its rule.** Its dev and test conditions were met (dev NDCG@10 +.0050
  [−.0056, .0181], sufficient not down, refit coverage .9848; test 178 ≥ 165 passed, precision CI overlapping .934). But the rule did
  not count the other standing line: docs/10's unanswerable recall ≥ .85 held at .857 without it and falls to .762 with it
  (two to three more of 21 unanswerable questions answered), answered precision falls .931 → .921, and the gain is +3
  passes and +1.2 points of recall@50 for up to 8 more reranked passages (+16% of the 8B's work). Wrong answers to
  unanswerable questions are the failure this product weighs most (INV-2), so the pass stays off (`WITHIN_LAW` None on both
  devices) and the code stays. This is a conservative reading the owner may reverse: the arm's calibration and test files are kept.
- **GPU rebuild of the template and CPU-built questions** (D-236's reason: only ~22.6% of provisions in a CPU packet appear in the
  GPU packet): `gpu_import.py template` (questions that are not rewrites: v1 2,965, lw1 719, v3's 204 CPU-built situations;
  each listed as asked and with its gloss), `gpu_import.py questions --only-kept`, `build_prompts.py --gpu` and
  `rewrite_import.py --only-kept`. One Kaggle encoding (account 2), then the NF4 reranker's pairs in shards of about 35,000 across
  the free accounts (`rb_chain.sh`, `rb_worker.sh`, one job per account, a shard claimed by `mkdir`). Scores are keyed by
  text, so a later corpus change needs only a small top-up. hard1's import (slates built before this change) ran without the
  gloss; English situations are almost never glossed.
- Where: nizam/retrieval/candidates.py, nizam/retrieval/gate_calibration.json, tests/test_dense_profiles.py,
  tools/finetune/{gpu_import,build_prompts,rewrite_import}.py, evals/results/{gate-eval,paired}-test-wl-*.

### D-247 · 2026-12-02 · Owner: my hand readings are final; VLM-drafted laws are corrected page by page against the scan; the work is handed over in writing
Area: owner ruling, L1 corpus (D-241, D-242, D-246) · Status: standing
- **Owner, 2 Dec:** "your reading is correct and considered final": a law read by hand is recorded and released on that
  one reading, with no second reader (no VLM cross-check of the hand readings). The VLM drafts of batch 1 are checked
  and corrected by the reader, page by page, against the scan; each is then recorded and released.
- **What a draft needs.** Nine laws were corrected. Every one needed real fixes, so no draft is recorded unread:
  - numbering read as "(r)", "I.", "II." for "(1)", "1.", "11.";
  - sub-items duplicated or scrambled (s.7(a)(iii) of the Control of Shipping Ordinance, s.4(2) of the Requisitioned Land
    Ordinance);
  - the page's own text labelled a side note;
  - the end of another instrument mixed in (a Gazette issue prints several);
  - the last page's signatures dropped;
  - one invented line (a Sind Act of 1937: "Reported by M. P. Patel (16th June, 1937)", on a page that carries a
    handwritten note instead).
- **Handwriting on a scan is not law.** Struck-through words, a margin amendment and a "Repealed by" line (Sind Special
  Tribunal Act 1948 and others) are not read into the text. The printed words are read as printed, and the law is listed
  for a verified status or amendment check (`queue/status-checks.txt`).
- **Counts at the handover** (`docs/text-quality/HANDOFF.md`):

  | | Laws |
  |---|---:|
  | Fixed and released by a hand reading | 8 |
  | Fixed by a link to the consolidated twin | 12 |
  | Read and checked, waiting to be recorded | 9 |
  | Left to read | 1,271 (42 hand-priority, 135 of VLM batch 1, 588 other current, 506 not current) |

  The 42 correct my earlier "41": the Sindh Child Marriages Rules, though read by hand, were never on the most-cited list.
- **The handover.**
  - `docs/text-quality/HANDOFF.md` (the lane, the reading conventions, the traps, the running jobs, what must not be
    committed, what is not verified);
  - the scripts with repo paths in `tools/evidence/ocr-garble-2026-12-02/` (`readproto.sh`, `vprep.sh`, `record_queue.sh`,
    `protosec.py`, `leakchk.py`, `footnotes_out.py`) and the queue in `queue/`;
  - `evals/wl_test_d238.sh`, a restart-safe copy of the D-238 test: the running copy stops without re-running the arms
    if round 5 still has pending pairs, and this one loops until a run has none.
- **Recorded in batches, not one by one.** A batch costs one downstream refresh (a full judgment relink, about 1h50m), so
  the nine are recorded together once the D-238 test has finished.
- Where: docs/text-quality/HANDOFF.md; tools/evidence/ocr-garble-2026-12-02/; evals/wl_test_d238.sh.

### D-246 · 2026-12-02 · VLM batch 1 drafted; its drafts are a better base, not a reading; every page is still checked against its image
Area: L1 corpus (D-076, D-241) · Status: standing
- **`vlmeasy1`** (Qwen3-VL-8B, `vlm3_kernel.py`, two crops at 200 dpi, Kaggle account 3) drafted all 144 easy laws:
  449 pages, a median 68 s a page, 10 hours.
- **The drafts compared with the current text** (`tools/evidence/ocr-garble-2026-12-02/vlm_diff.py`, word-aligned per
  page):
  - Median agreement .854 (quartiles .768 and .908).
  - 10,113 disagreements, about 22 a page.
  - Read on a sample of 40:
    - most are the draft repairing a garble ("ihe" → the, "anvthmg" → anything, "gorrcrr urrcnt undcr" →
      "government under");
    - but the draft also drops printed lines ("13 except as provided in rule", "fines", "by the");
    - and it sometimes reads a different word.
  - No page can take the draft unread.
- **Rule** (as D-076): the draft is the starting text of a page reading. Each page is read against its render, the
  draft is corrected, and the reading goes through the lane of D-242 (pin, prototype, record, verify). The VLM saves
  typing, not reading.
- **The classifier's "both" class (7,432) is too coarse.** It counts short tokens as words. It gives the order of
  work only and decides nothing.
- Where: tools/evidence/ocr-garble-2026-12-02/vlm_diff.py; /mnt/e/nizam-data/ocr/kaggle/out-vlmeasy1/out/<doc>/vlm.json.

### D-245 · 2026-12-02 · TPU run 3 out of memory at 1,024 tokens; one diagnostic run, then a rented GPU; rental prices read; A26 fixed by a full judgment relink
Area: fine-tune host (D-208, D-210, D-241), L1 serving (D-242) · Status: standing; the host decision waits for `tpusmoke4` and the owner
- **`tpusmoke3`** (Kaggle TPU v5e-8):
  - It loaded the 27B in bf16 and placed it on 8 chips.
  - The memory read after placing failed under SPMD ("device != spmd_device_str"), so the figure was not taken.
  - The ladder stopped at its first and smallest length, 1,024 tokens: "Attempting to allocate 192.00M … 50.80M free".
  - So the weights as placed fill a chip before any activation. The 1,441 tensors left replicated (a whole copy on
    every chip) are the likely cause.
- **`tpusmoke4`**, one diagnostic run:
  - It lists every replicated tensor over 1M elements, the bytes replicated, and the sharded bytes per chip.
  - It skips the ladder when the weights alone need more than 13.5 GiB of a chip's 16.
  - If one fix (sharding what was replicated) fits, the ladder runs once more. Otherwise training moves to a rented
    GPU (D-210's fallback). No further TPU hours go to guessing.
- **Rented-GPU prices, read 2 Dec 2026 by `vendor-verifier`:**

  | Provider | GPU | $/hour | Billing |
  |---|---|---|---|
  | RunPod Community | H100 PCIe 80 GB | 1.99 | per second |
  | RunPod Community | H100 SXM | 2.69 | per second |
  | RunPod Community | A100 80 GB | 1.19–1.39 | per second |
  | RunPod Secure | H100 SXM | 4.39 | per second |
  | Lambda | H100 PCIe | 3.79 | one-minute increments |
  | Lambda | H100 SXM | 4.89 | one-minute increments |

  - RunPod is prepaid from $10 and needs one hour of credit to start a pod.
  - Vast.ai and Colab prices could not be read (marketplace console; HTTP 403). Kaggle sells no GPU tier (third-party
    sources only).
  - The plan's 6–15 GPU-hours cost about $12–30 on a RunPod Community H100 PCIe.
  - The spend is an owner decision.
- **A26 failed after the D-242 batch:** 863 judgment links pointed at provisions the replays retired.
  - `after_repair.sh` ran the judgment linker incrementally ("judgments to link: 0"). It now runs `--rebuild`, as A26
    needs one linker over the release (about 1h45m).
  - The four queued readings (8624, 6841, 5688, 9345) are recorded before it, so one rebuild covers all of them.
  - The other chain steps passed:
    - links;
    - privacy (1,980 redacted);
    - facets;
    - heading census;
    - golden 10/10 with 0 problems;
    - GPU top-up of 15,555 chunks.
- Where: tools/kaggle/tpu_smoke_kernel.py; tools/evidence/ocr-garble-2026-12-02/after_repair.sh.

### D-244 · 2026-12-02 · The fine-tune export leaves out questions whose own provision is misread
Area: fine-tune data (D-227, D-233, D-240) · Status: standing
- `tools/finetune/full_export.py` reads `docs/text-quality/garble-units.csv` (method /2) and leaves out a prompt when
  its seed provision (the unit the question was built from) is misread, at the unit or at any node under it. The
  export refuses without the scores unless `--allow-unscored` is given.
- **Measured** (prompts left out under three rules):

  | Rule | v1 (of 2,540) | v3 (of 612) | v3gpu (of 1,050) |
  |---|---|---|---|
  | any item | 80 | 18 | 111 |
  | any node of a governing item | 255 | 54 | 192 |
  | **seed only** | **4** | **6** | **3** |

  The seed-only rule is chosen. Elsewhere in a packet a misread item is a distractor at worst. Only verified replies
  become examples, and T0 locates every quote in the record, so it is the check that keeps garbled words out of
  quotes, not this filter.
- Where: tools/finetune/full_export.py.

### D-243 · 2026-12-02 · Policy /7 adopted; T0 reads a space before a word's hyphen as nothing; GPU packets confirmed under /7
Area: L4 prompt and checks (D-226, D-234, D-238, D-239, D-240) · Status: standing
- **`pol7ab`** (214 prompts, one reply each at temperature 0, against /4's k=0 under the same checks):

  | | /4 | /7 |
  |---|---|---|
  | verified | 175 | **192** |
  | clean | 165 | **181** |
  | T0 FORBIDDEN_CONTENT | 17 | 8 |
  | T0 SUPPORT_INVALID | 17 | 9 |
  | ANSWER_INCOMPLETE_AFTER_VERIFICATION | 5 | 5 |

  - D-226's rule is met: verified and clean rise, and no refusal class grows.
  - Clean flips: 32 became clean and 16 stopped being clean. A one-reply A/B moves a lot by chance; the totals decide.
  - **/7 is adopted, with /5's LAWS block inside it.** It is already `POLICY_VERSION` in `nizam/generation/prompt.py`.
- **The same 39 questions under /7:**
  - GPU-built packets (D-239): 36 verified, 36 clean.
  - CPU-built packets (`pol7ab`'s 39): 35 verified, 34 clean.

  The GPU path is not worse; the margin is within one-reply noise.
- **T0 (`locate`)** reads an extraction space before a word's hyphen as nothing ("re -enacted" in GCA 1897 s.24, and
  2,714 units in 900 laws like it). This completes D-240's pending change.
  - It applies to both sides, quote and record, and the span returned is still the record's own text.
  - A hyphen is still not nothing ("reenacted" refuses), and neither is a space ("re enacted" refuses). A dash
    standing between words is untouched.
  - Test: `test_a_space_before_a_words_hyphen_is_no_space`. 223 generation tests pass.
- **Regraded with the fix:**
  - `pol7ab` is unchanged (192 and 181).
  - On the 39, tq-00012 now verifies.
  - tq-00278 now fails with CITATION_DRIFT on E19 (National Accountability Ordinance s.10). This is not the
    writer: today's `post_replay_sequence` (the D-242 batch) re-materialized multi-instrument document 4497 as it does
    on every run, which gave its provisions new ids after the packet was built. The renderer refuses a retired
    version, as it must.
  - Training packets are therefore built only after the corpus settles: after `after_repair` and the D-238 test.
- Where: nizam/generation/t0.py (`_view`); tests/test_generation_d234_checks.py;
  /mnt/e/nizam-data/embed/out-pol7ab/out/compare.json.

### D-242 · 2026-12-02 · Hand-read repairs: the lane, margin notes as headings, faded words marked, missing pages declared; the corpus frozen while a test runs
Area: L1 corpus (released-law repair; D-076, D-080, D-240, D-241) · Status: standing
- **The lane** (`tools/evidence/ocr-garble-2026-12-02/`):
  1. Read every page from its render. Write the whole law as `read-DOC.unpinned.txt` (every printed line; furniture
     in the page note).
  2. `pinread` (lines pinned to blocks by word alignment) → `pagewrite` → `specover` → `blockfix`.
  3. `proto.py`: the worker's own dry run with the readings in memory. It must build the printed sections, with S7 0.
  4. `repair_doc.sh`:
     - hold;
     - retire the law's older patches (`retire_before.py`: the reading re-states every page and its set-asides, and an
       older patch on a re-read block makes the replay fail "matched 0 blocks");
     - record and replay with an approved release change naming the owner ruling;
     - adjudicate;
     - run the verifier chain;
     - for a law the text-quality verifier does not read, a guarded lift row, as
       `hold-6548-7585-2026-11-12.sql`.

     It stops loudly if the law is not released at the end (owner: keep them released).
  5. `after_repair.sh`, once per batch: post-replay sequence, links, judgment relink and privacy, facets and heading
     census, golden rebuild, GPU top-up, audit.
- **Margin notes are read as the heading of their section, word for word** ("1. Short title, extent and
  commencement.—(1) …"), the form the Pakistan Code consolidated texts print them in.
  - Each page note says so.
  - A margin note that repeats a defined term beside a definition is set aside, and so is a margin citation
    ("West Pakistan Ordinance I of 1955").
  - D-080's reviewed margin rules need per-section data and an owner citation, which does not scale to dozens of
    Gazette laws. They remain for laws whose notes must stay marginal.
- **The Gazette issue's own "PART I / Acts, Ordinances, President's Orders and Regulations" is set aside** as the
  Gazette's division, not the law's (as D-076). In 5286 it had opened a Part I over the whole Ordinance.
- **Unnumbered group headings that a block shares with a section's text** ("POWERS AND FUNCTIONARIES",
  "MISCELLANEOUS") are set aside and named in the page note, so they never run on as a section's last words. They
  are not citable units.
- **Faded or lost words are marked `[…]` and never guessed** (owner, 2 Dec: "read it yourself; if not, record it
  like that"). Sindh Child Marriages Restraint Rules: rr.19(5), 20(1) and 40(e). Each gap is listed in
  `docs/text-quality/repair-status.csv`.
- **A page missing from the source is declared, not bridged.**
  - The West Pakistan General Clauses Act 1956 copy lacks Gazette page 561: ss.3–4 and the head of s.5.
  - The last lines of s.5 on p.562 are set aside so that they do not join s.2(70).
  - A dated refetch and a `source_incompleteness` declaration follow, as for document 1121.
- **Done:**

  | Doc | Law | Sections before → after |
  |---|---|---|
  | 4611 | Sindh Child Marriages Restraint Rules 2016 | 31 → 44 (page 5 a mirrored scan) |
  | 5286 | Removal from Service (Special Powers) Ordinance 2000 | 12 → 16 |
  | 7811 | West Pakistan Board of Revenue Act 1957 | 5 → 11 |
  | 8538 | West Pakistan General Clauses Act 1956 | 13 → 26 (3 lost with the missing page) |

  Each is released again and verified (character-perfect where an independent extractor applies; no leaks).
- **The corpus is frozen while a test is measured.**
  - The D-238 test run found 2,118 new pairs in its third round, because these replays changed passages under it.
    It was stopped.
  - It is rerun on one settled corpus after `after_repair` finishes, including the GPU top-up.
  - From now on no replay runs while a retrieval measurement is open. Readings and prototypes, which are read-only,
    continue.
- Where: tools/evidence/ocr-garble-2026-12-02/{repair_doc.sh,after_repair.sh,retire_before.py,census.py,proto.py};
  docs/text-quality/repair-status.csv; .artifacts/recrawl-queue/specs/read-{5286,7811,8538}.unpinned.txt.

### D-241 · 2026-12-02 · Owner: the fine-tuned writer first, the garbled-text repair second; misreads measured on scans only; 11 more twins; TPU run 2 out of memory
Area: owner ruling, L1 corpus (D-029, D-240), fine-tune (D-208, D-210) · Status: standing
- **Owner, 2 Dec:** "keep all released; you read by hand the top-priority ones and give the easy ones to the VLM so it
  can do others; divide this task; this is 2nd priority, main is have model ready after finetune."
  - The fine-tune track comes first.
  - The repair runs in gaps and on idle Kaggle quota.
  - No law is left held: it is held only for the moment of its own replay and released again in the same session.
  - Earlier the same day the owner rejected a blanket re-OCR ("you would have to do most yourself").
- **The score, method /2** (`tools/text_quality.py`):
  - **Why /1 was replaced.** Read against the laws the courts rely on most, /1's unknown-word share flagged correct
    rare words ("labia majora", "promisors", "plebiscite", drug names).
  - **What /2 counts instead: misreads.**
    - A word clean laws never use that is one edit (up to 5 letters) or two edits (longer) from a clean word used
      100+ times ("cnsure" → ensure, "sholl" → shall).
    - A word split by a space when both halves are non-words ("univer sity").
    - A first draft also counted "shall be" as a split "shallbe"; that was fixed before any figure was used.
  - **Flags:** a provision is flagged at 2+ misreads making up 6%+ of its words, or at 60% unknown words (a mirrored
    page).
  - **Checks:** the PPC, CrPC, CPC, Limitation Act and Contract Act get 0 flags.
  - **Corpus:** 12,434 provisions, 299 of them mirrored, in 1,505 laws (939 current and served), on 6,768 pages.
- **Scans only** (`tools/evidence/ocr-garble-2026-12-02/scan_pages.py`):
  - 6,397 flagged pages are scans: lane E4, or a page image under an OCR text layer.
  - 371 are born-digital vector text. A "misread" there is the publisher's own misprint ("District Public Safetry
    Commossion" in the Police Act, "Gilgil-Bultistan" in the DRAP Act), and as printed it stays.
  - The repair queue is 1,289 laws (783 current) and 5,954 scanned pages, 4,022 of them in current laws.
- **11 more as-made texts served through their consolidated twins (D-029).** Pairs read from the printed number,
  long title and the consolidated text's own substitution notes (`twin_candidates.py`, `REVIEWED_PRINTED_NUMBERS`):
  - CPC 1908 (9642 → 4463) and CrPC 1898 (9321 → 4501);
  - Tolls (Army) Act 1901 and Petroleum Products Ordinance 1961;
  - Transgender Persons Act 2018 and HBFC (Repeal) Act 2018;
  - Public Debt Act 1944 and Minimum Wages Ordinance 1969;
  - Family Courts Act 1964, Weights and Measures Act 1967, and Cost and Management Accountants Act 1966.

  Results:
  - 9513 → 2950 was refused: its as-made long title is another law's.
  - Serving after `refresh_serving.py`: 10,746 laws, 8,687 current.
- **The split** (owner):
  - **The first VLM batch:** 144 easy current laws (6 pages or fewer, cited by fewer than 10 laws and judgments),
    449 pages, `vlmeasy1` on Kaggle account 3 with Qwen3-VL-8B (`vlm3_kernel.py`, two crops at 200 dpi).
  - **Every draft is checked before it is recorded.** Where the draft agrees with the current text it is accepted;
    each disagreement is read against the page image. Then the dry-run tree, re-scoring and the release lane follow.
  - **Hand-read:** the laws relied on most (reliance 10 or more first).
- **TPU (D-208):** `tpusmoke2` placed the 27B model on 8 chips (402 sharded and 1,441 replicated parameters). It then
  failed in the first forward pass at 4,096 tokens: one chip had 2.82 GB free and the DeltaNet fallback's
  `solve_triangular` program wanted 3.52 GB.
  - `tpusmoke3` measures instead of guessing: per-chip memory after placing the weights, then 1,024, 2,048 and 4,096
    tokens, each with an eval loss and 3 training steps, stopping at the first length that fails.
  - If the plan's 8,192 tokens cannot fit, training moves to a rented GPU (D-210's fallback).
- Where: tools/text_quality.py (/2); tools/evidence/ocr-garble-2026-12-02/{scan_pages,twin_candidates}.py;
  tools/record_consolidated_twins.py; tools/kaggle/tpu_smoke_kernel.py; tools/kaggle/kg.sh (`ocrdelete`).

### D-240 · 2026-12-02 · The three end-to-end refusals read; the as-made University Act served through its twin; the Sindh Child Marriages Restraint Rules read page by page; a garbled-text score for the corpus
Area: L1 corpus (released-law repair, D-029, D-076), L4 checks (T0, D-225) · Status: twin link and score standing; the Sindh Rules' replay waits for three page-edge passages; the T0 change waits for `pol7ab`'s grade
- **The three refusals of D-239 read** (`evals/results/gpu-e2e39-failures-2026-12-02.json`). None was the writer
  inventing law:
  - **smoke-04:** the record of the Sindh Child Marriages Restraint Rules 2016, r.3, is a Tesseract reading ("must
    cnsure … arée aged 1&8").
  - **tq-00013:** the University of Islamabad Act 1973, s.11, as made, is a Gazette scan's own poor text layer
    ("Pro-Chancelior … pestonie"), with a running head inside sub-section (1).
  - **tq-00012:** the General Clauses Act 1897, s.24, has an extraction space before a word's hyphen ("re -enacted").
    2,714 active units in 900 laws carry it.
- **Not done, and why:**
  - No fuzzy quote matching: it would pass "1&8" for "18".
  - No rule telling the writer to copy misspellings: that would print garbled law as a quotation.
- **T0 (pending):** `locate()` will read a space before an in-word hyphen as nothing, as D-225 does for the space after
  a line-end hyphen. What is printed is still the record's own span. The change is made after `pol7ab` is graded, so
  /7 and /4 are judged by one checker; then both are regraded.
- **The University of Islamabad Act 1973 (doc 7248, Act No. XXVIII of 1973, as made) is linked to the Quaid-e-Azam
  University Act 1973 (doc 4258, the Pakistan Code consolidated text of the same Act)** under D-029.
  - Both texts print "ACT NO. XXVIII OF 1973" with the same long title, and the consolidated text records the rename.
    The stored numbers are missing on both, so the automatic match never paired them.
  - `tools/record_consolidated_twins.py` gains `REVIEWED_PRINTED_NUMBERS` (basis `same_number_year_title_reviewed`,
    with the printed lines as evidence) and `--only DOC`. `--only` records one pair: the WAPDA pair (9841 → 2437)
    that the tool also finds was listed, not recorded.
  - `refresh_serving.py`: 10,757 laws served, 8,694 current. `operative_provision` now serves 4258 only. The garbled
    as-made text stays citable and is no longer served. It also ends the two copies tq-00013's packet held.
- **The Sindh Child Marriages Restraint Rules 2016 (doc 4611) are read page by page** against 130–260 dpi renders
  (`tools/evidence/ocr-garble-2026-12-02/edits-4611-*.json`; tools `render.py`, `crop.py`, `mirror.py`,
  `merge_edits.py`, `proto.py`, `tree_dump.py`).
  - **Page 5 is a mirrored scan.** Rules 10(2) to 12 were served as reversed gibberish ("sevoge zifl 10 19d …").
    It is read from the page flipped back.
  - **The served tree was broken:** 31 rules of the 44 printed. Garbled punctuation ("9," and "Police. (1)") kept rules
    from opening; chapters were "V1" and "il"; one rule 7 was rule 17; the Gazette's "PART-I" head opened a second
    Part.
  - **Prototype** (the worker's own dry run with the readings in memory, never written): all 44 printed rules (1–45;
    the Gazette prints no rule 30), Chapters I, II, III, VI, IV and IV as printed, S7 0.
    - Reviewed overrides: chapter openers for "Chapter I" and "Chapter-IV" (p9), and a printed rule opener for "32"
      (no stop after the number).
    - As printed and kept: duplicate items "(iii)" and "(vi)", and the second "Chapter – IV".
  - **Waits:** the scan cuts the right edge of rules 19(5), 20(1) and 40(e), in blocks 964850, 964851 and 964987. No
    word there is guessed.
    - The only other copy found is on the Sindh Judicial Academy site behind a bot check. The automated download was
      refused and was not worked around. The owner is asked to read it in a browser.
    - A search excerpt, "(1) In the case of … is not within the", is a lead, not a reading.
  - Then: hold, record (`txgo`), replay, verifiers, `post_replay_sequence`, chunks re-cut and embedded in both spaces,
    links, and golden rebuild.
- **A garbled-text score for the corpus** (`tools/text_quality.py`, `docs/text-quality/`):
  - **The method:**
    - A word is known when 3 clean (E2, printable ≥ 0.999) released laws use it: 45,562 words.
    - A provision of 8 or more words is flagged at 15% unknown, and "mirrored" at 60%.
    - Laws are ranked by garbled provisions × (1 + ln(1 + citing laws + judgment references)).
  - **The results:**
    - 10,496 of 892,796 scored provisions are flagged (1.2%), 940 of them mirrored or reversed.
    - 16,095 provisions carry a Gazette running head.
    - 1,358 laws are affected, 1,333 of them served: lane E2 722, E4 609, E3 27.
  - **Read:** 23 of 25 flags drawn at random are misread text (.92). The 2 misses are correct rare words (timber
    species, "Sunni Majlis-e-Awkaf").
  - **First in rank:** Finance Act 1999 (1,552 of 2,000 flagged), Finance Act 2020, Finance Act 2025, Competition
    Ordinance 2007, Companies Ordinance 2016.
  - **Repair order** (README): first a consolidated twin where one exists, then page readings, with running heads
    as their own batch.
- Where: tools/text_quality.py; docs/text-quality/; tools/record_consolidated_twins.py; tools/evidence/ocr-garble-2026-12-02/;
  evals/results/gpu-e2e39-failures-2026-12-02.json.

### D-239 · 2026-12-02 · The 39 comparison questions end to end on the GPU profile; the CPU-refused situations through the GPU gate; the within-law measurement's second round
Area: L3 GPU retrieval (D-099, D-180, D-182), L4 writer and checks (D-187, D-202), fine-tune data (D-236) · Status: measured; the GPU-vs-CPU-packet accuracy comparison under the same policy waits for `pol7ab`; D-238's rules not yet applied
- **The 39 end to end on the GPU profile** (`tools/kaggle/gpu_e2e.py`; report `evals/results/gpu-e2e39-2026-12-02.json`).
  It is the first answer made through the served GPU search rather than a CPU-built packet. The question vectors
  come from the 8B encoder (q8 on a T4) and the reranker scores from the 8B in NF4 at 800 × 50 (Kaggle account 4).
  `retrieve()` ran on this host with both replayed. The writer was Qwen3.8-27B Q4_K_M, temperature 0, one reply,
  policy /7:

  | Step | Result |
  |---|---|
  | Search + gate (gpu-nf4 calibration) | 39 / 39 PASS, 0 abstained; packet median 28 items from 6 laws |
  | Writer | 39 / 39 answered |
  | Checks T0, T1, T4 (T2 off) | **36 verified, 36 clean**; 3 T0 SUPPORT_INVALID (smoke-04, tq-00012, tq-00013: words quoted that the cited item does not hold) |
  | Renderer | 192 / 192 claims rendered from records |

  - The GPU and CPU packets share a median of 22.6% of their items (Jaccard).
  - **Provisional comparison, not decisive:** the same 39 on CPU-built packets under policy /5 (`pol5ab`) gave 33
    verified and 32 clean. 6 replies improved on the GPU packets (2 truncations, 1 forbidden content, 3 quotes) and
    2 fell (smoke-04, tq-00013). The policies differ, so the decision waits for `pol7ab`, whose 214 prompts hold the
    same 39 under /7.
  - **Time on Kaggle T4s, a proxy for the serving host:**

    | Stage | p50 | p95 / max |
    |---|---|---|
    | Encoder | 0.09 s | 0.09 s |
    | Database stages, gate, assembly (this host) | 2.1 s | 4.1 s |
    | Reranker, 50 passages NF4 | 17.7 s | 18.7 s |
    | Writer | 108.7 s | 154.6 s / 174.6 s |

    - The dense window on the 8B space dominates the database stages (p50 1.0 s, max 7.3 s).
    - The writer is about 85% of the answer's time and the reranker about 14%. On T4s the path is far over docs/10's
      p95 < 4 s. §8 of the readiness plan scales it to other cards; nothing else is measured.
  - **Space:**
    - writer 20.9 GB on 2 × T4 (10.1 + 10.8 GB; the file is 19.4 GB);
    - prompt median 15,063 tokens, max 24,356;
    - output median 889 tokens, max 1,567.
  - "Verified" means grounded in the cited law by the automatic checks. It is not a lawyer's judgment that the reading
    is right (readiness plan A1).
- **The CPU-refused situations through the GPU gate** (D-236's move; `tools/finetune/rewrite_import.py --gpu`):
  - Of the 383 rewritten situations the CPU gate refused, the GPU gate passes 380.
    - **350 kept**, with the seed law in the packet, giving 1,050 prompts (`/mnt/e/nizam-data/finetune/v3gpu`): 775
      hard and 275 medium; 699 Urdu, 339 quantity, 261 proviso, 183 "prescribed", 45 long unit, 24 conflict.
    - **30 dropped** because the seed law was not retrieved.
    - **3 refused** by the gate.
  - The 211 situations the CPU had already kept were not sent to Kaggle, so on this run they are marked
    RETRIEVAL_DEGRADED and are not answered. INV-2 holds: one lacked a vector and was served `lexical_only`, then
    refused. For one profile throughout, those 211 go through the GPU path before the final export.
- **D-238's measurement, round 2:**
  - Round 1 ran all four dev arms (base, within, gloss, glosswithin).
  - The within arms left 41 and 62 cases pending: 472 pairs in all. In round 1 those cases' base slates had not yet
    been scored, so the pass never reached them. This is not nondeterminism: the unit search orders its ties by id.
  - The 472 pairs are being scored (`rrwithin2`, main account). Then both within arms rerun, the four arms are
    compared (`evals/features_paired.py`), and each is refitted (`gate_fit --reach`, written to scratch, never
    serving).
  - D-238's two rules decide. Nothing is adopted before that.
- Where: tools/kaggle/gpu_e2e.py; tools/kaggle/kg.sh (`rrdelete`: deletes a rerank kernel only while it is queued);
  evals/results/gpu-e2e39-2026-12-02.json.

### D-238 · 2026-12-01 · Policy /5 graded; the GPU gate's wrong-law answers read; a within-law pass and glossed GPU queries built, off until measured
Area: L4 prompt (D-226, D-234), L3 GPU retrieval (D-099, D-101, D-189, D-232) · Status: standing; /5's decision waits for `pol7ab`; both retrieval changes are off until their rules are met
- **Policy /5 (`pol5ab`, 214 prompts, one reply each at temperature 0, against /4's k=0 under today's checks):**

  | | /4 | /5 |
  |---|---|---|
  | verified | 175 | 178 |
  | clean | 165 | 169 |
  | T0 FORBIDDEN_CONTENT (citations) | 17 | 5 |
  | T0 SUPPORT_INVALID (quotes) | 17 | 26 |
  | T0 TRUNCATED | 0 | 2 |
  | ANSWER_INCOMPLETE | 5 | 3 |

  - D-226's rule ("no other refusal class grows") is **not met**: the quote refusals and truncations grew.
  - Read: most visible quote refusals join two places with "..." (/7's target). Three quote a law's name from the
    LAWS block as if it were the law's words (tq-00077, tq-00236, tq-00305): /5's own cost, a rule for /8.
  - 27 replies became clean and 23 stopped being clean. A one-reply A/B moves a lot by chance.
  - **Decision:** /5 is not adopted alone. /7 holds /5's block, so `pol7ab` is judged by the same rule against /4.
    If /7 passes, the LAWS block stays inside it.
- **Wrong-law answers** (`evals/results/wrong-law-dev-gpu-2026-12-01.json`; dev only, the served `gpu-nf4`
  calibration in-sample: 260 passed, 11 without a necessary unit; test untouched):
  - everyday words the GPU path never connects (zamin → surety, ECL, "take back permission" → licence, "swap" →
    exchange, "call a witness" → summon): 5;
  - right law, wrong section (TPA ss.111 and 118, Negotiable Instruments Act s.31): 3;
  - right section ranked 15th: 1;
  - questions no law answers (a "best" hospital, a custody prediction): 2.
- **Found:** on the GPU profile the alias (D-105) and lay (D-189) glosses reach nothing. The GPU slate is dense
  alone (SLATE_WINDOWS gpu = False), and the encoder reads the question as asked. All 31 Urdu dev questions carry a
  gloss. D-237's marriage-age probe measured the CPU profile.
- **Built: the within-law pass** (`nizam/retrieval/within_law.py`, owner's fix 2):
  - It reads the first 2 laws of the reranked bundle.
  - Inside each, it runs an exact dense scan of the law's chunks with the question's own vector, plus a search of the
    law's own headings and marginal notes, never a Part or Chapter. The two are fused by RRF.
  - Up to 4 new operative units per law are scored by the same reranker and merged by score.
  - It never removes a slate unit. Cited questions are left alone. A scoring failure leaves the slate as reranked,
    marked in the trace.
  - Probe: the plot swap finds TPA s.118 first inside the law, and the bounced cheque finds Negotiable Instruments
    Act s.31 first. Elections Act and defamation are not helped: their law is not in the top two.
  - **Off on both devices** (`WITHIN_LAW`). The gate was calibrated without these units.
  - Rule written before any score: `evals/results/within-law-rule-2026-12-01.json`.
- **Built: glossed GPU queries** (`candidates.dense_text`, `NIZAM_DENSE_GLOSS=on`, owner's fix 3, first step):
  - A glossed question is encoded as "question (law words)". The reranker still reads the question as asked.
  - Off until `evals/results/dense-gloss-rule-2026-12-01.json` is met.
  - The bulk vocabulary (more lay and Roman Urdu rows) is built only if glosses help the GPU at all.
- **Harness:**
  - `evals/gate_features.py` gains `--gpu-precision`, `--gpu-scores`, `--gpu-questions` and `--within`. Units the
    pass adds that lack a replayed score become pending Kaggle pairs.
  - `evals/features_paired.py` compares two runs case by case: NDCG@10, recall@10, recall@50 and sufficient, with
    paired bootstrap.
- **Tests:** `tests/test_within_law.py` (adds only; merged by score; cited first; a cited question untouched; a
  failure unchanged and marked; off in serving; heading search never returns a chapter; the in-law dense scan reads
  one law). Retrieval tests: 128 pass.
- Where: nizam/retrieval/{within_law,rerank,candidates,lexical}.py, nizam/storage/unit_search.py
  (`generation`, `law_dense_hits`, `law_heading_hits`); evals/gate_features.py, evals/features_paired.py.

### D-237 · 2026-12-01 · The baseline's 4 failures and 3 unclean replies read; the GPU-profile import built; "age of marriage" finds the child-marriage laws
Area: L3 lay terms (D-189), fine-tuning checks and data (D-235, D-236) · Status: standing; the community-scope prompt rule waits for policy /8
- **Owner:** build the GPU import, and look into the 4 failures and 3 unclean replies (Q4_K_M on the 39 comparison
  prompts: 35 verified, 32 clean).
- **The 7, read:**
  - **4 failures, all T0 citations:** "Ordinance, 1971", "Ordinance, 1977" (a year in a law's title), "section 2",
    "sub-section (8" (a number from an item's words). These are policy /5's target, measured by `pol5ab`.
  - **tq-00014:** a claim counting items ("the two provisions"). This is /7's target, measured by `pol7ab`.
  - **smoke-06 (PPC s.302) was the convention check's own error** (D-235): "the twenty-five-year imprisonment
    option does not apply" names the option and does not state the term.
    - Fixed: a number joined to its unit and followed by a word for the rule itself (option, period, limit,
      provision, ...) is a name.
    - "faces a three-year sentence" is still refused. Tested both ways.
  - **smoke-04, a real and grave error:** asked "the minimum age of marriage for a girl in Sindh", the writer answered
    18 from the Sindh Hindus Marriage Act alone. The scope check caught it.
    - **Search:** the Sindh Child Marriages Restraint Act 2013 is in the corpus and in force, but was not retrieved.
      The question says "age of marriage", and the law says "child marriage".
    - **Lay table row** (D-189's mechanism, read against the Act's own words: s.2 a child is under eighteen; ss.3–5
      punish it): `child marriage <- age of marriage, marriage age, marriageable age, age to marry, age for marriage,
      underage marriage, under age marriage, early marriage`.
    - **Probe** (CPU profile):
      - the Sindh question's packet now leads with the Child Marriages Restraint Act ss.2, 4, 5;
      - "What is the age of marriage for a boy in Punjab?" abstained before and now passes on the Punjab Child
        Marriage Restraint Act 2026;
      - "my daughter is 15, can she be married in Balochistan?" still abstains (a situation: the GPU import's case).
    - **Dev 276** (`evals/results/lay-terms-on-dev-2026-12-01.json` against 29 Nov's): recall@10 and @50 are
      identical. Hybrid NDCG@10 .4482 → .4483; ranked .5260 → .5255.
      - Only 2 cases changed, and neither uses the row: S6-U01 is Roman Urdu with no lay word, and S7-C14 has no
        marriage-age words. They move with the corpus changes since 29 Nov.
      - No dev question uses the wording, so dev shows no regression and does not measure the gain. A marriage-age
        case belongs in the next golden set.
    - **Writer:** a rule for policy /8 (not changed in /7 while `pol7ab` measures it): a law limited by its title to
      one community (Hindus, Christians, Sikhs, Parsis) must say whom it covers. If the question is about everyone
      and only that law is in the evidence, say so in a coverage_limit.
- **GPU-profile import, built** (D-236's decision):
  - `tools/finetune/gpu_import.py questions` writes the situations (whitespace as `query.parse` reads them) and the
    16-question dev check set.
  - Kaggle `q8push` encodes them with Qwen3-Embedding-8B at the GPU space's revision.
  - `gpu_import.py pairs`:
    - checks the space first (the dev questions re-encoded against the reference bundle, cosine ≥ 0.99, D-169);
    - builds each slate as `ranked()` does with the vectors replayed;
    - writes the passages cut as `rerank()` cuts them (800 × 50, D-180).
  - Kaggle `KG_QUANT=nf4 rrpush` scores them.
  - `rewrite_import.py --gpu OUT --rerank-scores F`:
    - calls the real `retrieve()` with both replayed: the reranker is keyed `nf4`, so the gate reads the `gpu-nf4`
      calibration;
    - refuses any context that degraded (a missing vector or score falls back to a mode with its own calibration);
    - tags every row with its profile and as-of date.
  - **Dry run** on 3 reference questions with stand-in scores: space check 1.0; 150 pairs at 800 × 50; every
    retrieve reported `nf4`, 800 characters and gate `gpu-nf4`, with nothing degraded.
  - **Chained:**
    - rewrite1's 383 CPU abstentions on account 3 after `pol5ab`;
    - hard1's 1,399 questions on account 4 after `hard1`.
- Where: nizam/retrieval/aliases.py; tools/finetune/{conventions,gpu_import,rewrite_import}.py;
  tests/test_finetune_{terms,hard}.py.

### D-236 · 2026-12-01 · The writer stays 4-bit; the CPU gate refuses most situations, so the situation and hard-family imports move to the GPU profile
Area: L4 writer precision (C12), fine-tuning data (D-230, D-235) · Status: 4-bit standing; GPU-profile import to be built
- **`quantcmp`** (the 39 comparison prompts, policy /4, graded under today's checks):

  | File | Verified | Clean | Median seconds |
  |---|---|---|---|
  | Q4_K_M (baseline) | 35 | 32 | 123 |
  | Q6_K | 32 | 32 | 137 |
  | Q8_0 | 33 | 32 | 165 |
  | UD-Q4_K_M | 33 | 30 | 114 |

  None is better, and the 6- and 8-bit files are slower. **The writer stays Q4_K_M** (C12 decided; D-230's rule
  was 4-bit unless the others are clearly better). The KV cache stays 16-bit.
- **`rewrite1` import:**
  - 600 rewrites: 594 pass the language and citation checks.
  - **383 abstain (INSUFFICIENT_EVIDENCE)**, 7 drift to another law, 6 are rejected.
  - **204 kept**, giving 612 prompts (en, ur, roman; tiers 129 medium, 483 hard).
  - **Not a bug:** neither importer sets the GPU service addresses, so both ran the CPU profile (bge-m3 and the int8
    reranker), as `build_prompts` does. Abstentions are spread evenly through the run.
  - **By origin form:** citizen 72/211, professional 98/278, lookup 25/76, open 8/18, punishment 1/17. Everyday
    situations are what the CPU gate passes least: it was fitted for 0.95 answered precision and passes 55 test
    questions, against the GPU profile's 170 (D-175, D-181).
- **Decision:**
  - The situation and hard-family imports (v3, `hard1`) are retrieved on the **GPU profile**: Qwen3-Embedding-8B
    question vectors, the NF4 8B reranker and the `gpu-nf4` gate calibration, as the writer's production host serves
    them (D-178, D-232).
    - Reasons: the writer only ever runs on the GPU host, so its training packets should come from that host's
      path, and the CPU gate would refuse most of the hard families too.
    - Batch, without a live host: question vectors encoded on Kaggle, candidates built here, the reranker's scores
      computed on Kaggle, then the real `retrieve()` and gate here with both replayed. This is the path the GPU
      figures were measured on (`evals/precomputed_encoder.py`, `precomputed_reranker.py`, `gate_features.py`).
    - The gate's threshold is never lowered for training data (INV-2): a question the GPU gate refuses is not
      trained.
  - The CPU-profile v3 prompts (612) are kept. v1 and the law words stay CPU-profile: their template questions pass
    there, and packets differ between profiles only in which units rank in.
- Where: docs/MODEL-EVALUATIONS.md (writer row, run log); /mnt/e/nizam-data/finetune/v3 (questions, prompts,
  abstained); FINETUNE-PLAN §0.6 (to update when built).

### D-235 · 2026-12-01 · The complete fine-tune plan: answering and the law's words; hard families built; pipeline bugs fixed
Area: fine-tuning data and plan (owner; D-207, D-209, D-211, D-233, D-234) · Status: standing; R1 waits on pol5ab, the /7 A/B, rewrite1 and tpusmoke2
- **Owner:**
  - research, review the code, fix every problem so the model improves;
  - further fine-tune updates may be done;
  - the hard-question plan is approved;
  - give a complete plan for both the law's words and answering, from our database.
- **Research** (FINETUNE-PLAN §0.2), each finding with its consequence:
  - Raw-text continued training hurts answering, and reading tasks keep it (AdaptLLM, ICLR 2024).
  - Our ~70M tokens are far below continued-pretraining scale (SaulLM-7B: 30B).
  - LoRA lags full fine-tuning most in continued pretraining.
  - Repetitive synthetic data harmed SaulLM-54B/141B.
  - RAFT's distractors.

  So the law's words are taught as grounded reading tasks in the answer format, never raw text.
- **Pipeline bugs found in review, fixed:**
  - **DPO pairs were never trimmed:** 12–23k-token prompts, unfit for the training sequence. They were also never
    re-graded or filtered for held-out laws and gold. `trim_pair` now:
    - cuts both replies to one packet holding both replies' evidence;
    - rewrites both replies' handles;
    - requires the chosen reply still clean and the rejected one still failing.
    - On pilot3, 47 of 64 pairs survive at 8,192 tokens.
  - **The per-law cap kept a law's first 12 examples:** it now keeps base-failed, then hard, then medium
    (`cap_order`).
  - **`trim_examples` read `seed_provision` from every question:** v3 rows have none, so every coverage example
    would have crashed it. It now reads the named law. `rewrite_import` now writes the seed section and family.
- **Law's words:**
  - **`conventions.py` checks:** a ceiling stated as fixed, a dropped floor, an inclusive definition called
    exhaustive, and a fiction stated as fact. They are part of `Grade.clean`.
    - Read on pilot3's 284 clean replies: first 16 hits, of which the check's own false readings were fixed ("not
      be less than", "as deemed appropriate", a saving clause, "within", a range). That left 3: 1 true, 2
      debatable.
    - The base writer already reads conventions right about 99% of the time. Its gap is term retention.
  - **`law_words_questions.py`:** W1 is 400 definitions, half "includes"; a term must be defined in ≥2 laws, which
    drops OCR misprints. W2 is 319 convention sections. Template-built, through the real `retrieve()`.
  - **Language pairs:** two clean replies, term retention gap ≥ 0.3. Pilot3 gives 13, and 6 keep the gap after
    trimming.
- **Hard families, built:**
  - `hard_export.py` gives H1–H4, H6 and H7: 1,399 seeds, briefs read and four bad seed classes fixed. H5 (date)
    is left.
  - `rewrite_import` keeps a question only if the packet holds every need unit, with twins for H1–H4.
  - `difficulty.py` has family features.
- **The plan** (FINETUNE-PLAN §0):
  - five sources (v1, v3, hard families, law words, second pass): about 13,000 candidates, about 3,500–4,000 SFT
    examples, about 2,100 preference pairs;
  - rounds R1 (SFT) → R2 (SFT + DPO) → R3 (targeted, generated for whatever class remains);
  - measures per aim, family, language and place; ship only if tuned 4-bit beats base 4-bit with no class worse;
  - about 3 weeks of generation on four free accounts (about 2 with C9's shorter output); R1 can start at about
    week 1.5.
- **Tests:** `tests/test_finetune_hard.py` (new), `test_finetune_pipeline.py` (pairs, cap order, language pairs) and
  `test_finetune_terms.py` (conventions). Generation and fine-tuning tests all pass.
- Where: tools/finetune/{conventions,hard_export,law_words_questions}.py (new), grading.py, select_examples.py,
  trim_examples.py, rewrite_import.py, difficulty.py, full_export.py; docs/FINETUNE-PLAN.md §0, §1, §3.5c–d, §7.

### D-234 · 2026-12-01 · Why replies are not clean: checker bugs fixed, policy /7 for the writer's errors, a plan for hard questions
Area: L4 checks (T0, T1), prompt, fine-tuning data (owner; D-204, D-217, D-225, D-228, D-233) · Status: standing (checks); /7 awaits its A/B; hard families planned
- **Owner:** look into why so many replies are not clean, and plan many more difficult questions. There are far too
  few.
- **Measured:** pilot3's 127 unclean replies of 400 were each read and classed (FINETUNE-PLAN §3.5b). About one in
  eight was the checker's fault.
- **T0 locator** (`t0._view`, `locate`):
  - U+2010, U+2011, U+2012 and U+2212 read as "-".
  - A quote holding no item label and no law's number is located a second time against the record with those left
    out. Two exceptions:
    - a label that is a reference still counts ("sub-section (3)", "5(a)", "section 282B (2)", "clauses (a) and
      (b)");
    - a quote that keeps a label must keep the record's label (D-217's "unless (b)" is still refused).
  - The span returned is the record's own text.
  - Effect: 10 of the 59 refused quotes are the law's words and now pass.
- **T1:**
  - Spelt fractions in any spacing or number ("two- thirds", "two third"). Ordinals are never fractions.
  - A power granted without "may" counts as the source's permission ("with power … to", "competent to").
  - A claim's "may extend (up) to" is a ceiling, not a permission, when the source states a ceiling.
  - The opposite errors are still refused: "shall" never becomes "may", and an added permission is refused.
- **Result:** the same 400 replies re-graded give **273 → 284 clean** (68% → 71%), rejected claims 19 → 12. The
  hard tier is unchanged at 50%: what remains is the writer's.
- **Policy /7** (contains /6):
  - rule 3 no longer says "Never quote" against "Quote first";
  - a quote is one unbroken run: no "...", and two places means two supports;
  - no added or changed word; only a list label or a law's number may be left out;
  - every answer has a quoted rule claim;
  - "shall/may" only from the quote, and a condition stays a condition;
  - no counting of items;
  - coverage notes only in coverage_limit.

  It is A/B'd against the /5 winner on the same 214 prompts before the full export.
- **Hard questions** (FINETUNE-PLAN §3.5c):
  - v1 has 106 hard prompts of 2,540 (4%), and only 90 seeds touch a conflict, against 3,934 resolved conflict
    links in the corpus.
  - Planned: seven families built to be hard (conflict, exception, missing fact, place, earlier date, chain,
    partial answer) plus Urdu twins, each kept only if its packet holds what makes it hard.
  - Phase 1 is 1,500 prompts plus about 450 twins. The structural hard share rises from 4% to about 40%.
  - Cost: about 170 session-hours, partly paid by generating only about 1,000 of v1's easy prompts. That is about
    +1.2 weeks, or +0.6 at half size.
- Where: nizam/generation/t0.py, t1.py, prompt.py; tests/test_generation_d234_checks.py, test_generation_p1.py;
  docs/FINETUNE-PLAN.md §3.5b–c.

### D-233 · 2026-12-01 · What was left before the training set is built: legal language, difficulty, the full export; definition pruning measured and refused
Area: L4 prompt, fine-tuning data (owner; D-207, D-211, D-225–D-231; C9) · Status: standing (policy /6 awaits its A/B)
- **Owner:** build what is left before the training set. Training must include difficult examples, must actually
  improve the writer, and must teach Pakistan's legal language. Then state the full set, how it is built, and what
  takes a week.
- **C9 step 2, definitions only when used: measured and NOT adopted.**
  - A rule keeping a definition only when its term appears in the question or the other evidence, iterated, kept
    92% of the pilot's 4,358 definitions. It cut evidence by about 4% (33,562 → 32,091 characters, median).
  - It would have dropped 2 definitions that replies cited, one in a clean reply.
  - Assembly already admits only in-scope definitions. Reverted.
- **C9 step 4, FINDINGS: adopted.** `omitted` and `continued_definitions` reach the model as counts. `omitted` is
  counted by role and reason ("governing: budget": 2), which is what a coverage_limit needs. The provision ids stay
  in the packet record.
  - The median FINDINGS was 1,197 characters, mostly these ids (p90 3,099).
- **Legal language:**
  - **Policy /6** adds: keep the law's own terms ("prescribed", "notified", "offence", "cognizable",
    "gratification", "public servant", "court martial", "khula", "mutation"), and gloss an everyday word in
    brackets ("gratification (a bribe)").
  - **Measure:** `tools/finetune/legal_terms.py` counts term retention, the law's terms in a claim's quote that the
    claim keeps.
    - The terms are each packet's own defined terms (everyday words such as "person" or "Government" excluded) plus
      a lexicon of Pakistani legal practice.
    - Inflections count as kept ("imprisoned" keeps "imprisonment").
    - Base writer, pilot3 clean replies: **90%** (1,284 of 1,434). The misses that matter are "prescribed",
      "offence", "court martial", "notified".
  - `grading.Grade` carries `terms_kept`/`terms_seen`. Selection prefers higher retention among clean replies.
- **Difficulty** (`tools/finetune/difficulty.py`):
  - **Packet-wide features failed:** 190 of 200 pilot prompts came out "hard".
  - The score is now read from the seed unit and the question, weighted by the pilot's clean rates:
    - conflict 2 (46% vs 70%);
    - open 2 (53% vs 72%);
    - long unit 1;
    - prescribed 1;
    - Urdu 1 (provisional);
    - proviso and quantity 0: no harder, quantity even easier.
  - **Tiers:** easy 76%, medium 62%, hard 50% clean in the pilot. These weights were fitted on the pilot, so the
    coverage set's grades re-check them.
  - **The base writer's own failure overrides once graded:** 98 of 200 pilot prompts failed at least once.
- **Difficulty enters the set** (FINETUNE-PLAN §3.5a):
  - k by tier (1/2/4);
  - a second pass of 2 more tries for prompts with no clean reply;
  - a selection quota: ≥40% of examples from prompts the base failed, ≥35% medium and hard;
  - DPO pairs from the mixed prompts;
  - a sequence ceiling of 12,288 tokens if the training host allows, so the long, complex examples stay.
- **Built for the full run:**
  - `gen_smoke_kernel.py` reads a per-prompt `k`;
  - `tools/finetune/full_export.py` recompiles every prompt under the policy in code, sets held-out laws aside,
    gives each prompt its tier's k, and packs session-sized chunks.
  - **Dry run on v1:** 2,251 prompts to generate, 289 held out, 3,161 candidates, 92.7 estimated session-hours,
    10 chunks.
- **The full set:**
  - about 3,700–4,300 prompts (v1 2,540 plus v3 about 1,200–1,800);
  - about 400 held out;
  - about 6,200–7,700 candidates;
  - **about 2,400–2,800 SFT examples and about 1,200 preference pairs.**
- **What takes a week:** generation, about 200–220 T4-pair hours against about 120 a week from four free accounts
  (Kaggle's quota is about 30 GPU-hours a week each, third-party reports). So **about 1.7–1.9 weeks**, or about 1.4
  with shorter output. Everything else is hours, plus the people steps in parallel.
- **Quota built:** `select_examples.py --quota` (`apply_quota`) drops only examples that are easy on both counts
  (all candidates clean, easy tier) until the shares hold. It never pads a short stratum.
  - Re-selected pilot3 with it and with term retention: 171 examples, 69 pairs, base-failed share .404,
    medium-and-hard .409. The quota is met with nothing dropped. Earlier outputs are kept in `pilot3/before-d233/`.
- **Tests:** `tests/test_finetune_terms.py` (counts not ids; defined terms; retention; generic words; the quota).
  Generation and fine-tuning tests: 211 pass.
- Where: nizam/generation/prompt.py (policy /6, `_model_coverage`); tools/finetune/{legal_terms,difficulty,
  full_export}.py, grading.py, select_examples.py; tools/kaggle/gen_smoke_kernel.py; docs/FINETUNE-PLAN.md §3.5a.

### D-232 · 2026-12-01 · The GPU reranker is served in 4-bit (NF4) by default
Area: L3 serving (D-101, D-180, D-182; owner) · Status: standing; supersedes D-182's "fp16 unless one card"
- **Owner:** the reranker is 4-bit if it gives the same results as 16-bit.
- **Evidence (D-182, D-180):**
  - Qwen3-Reranker-8B in NF4 against fp16 at 800 × 50: dev NDCG@10 +0.5 [−1.4, +2.3], an interval that holds zero.
  - Test, scored once with each mode's own gate calibration: NF4 passed 167 at answered precision .934; fp16 passed
    168 at .941. One answer and .007 of precision, both inside the noise of 195 test cases.
  - NF4 halves the weights' memory. It is not faster on a T4 (23.3 s per 50 at 1,600 characters, D-182).
- **Decision:** NF4 is the served default. The question encoder is already NF4 (D-169), so both 8B retrieval models
  now serve 4-bit. The fp16 bundle stays for a host that chooses it.
- **Built:**
  - `RemoteReranker` reads `models/reranker-gpu-nf4` when `NIZAM_GPU_RERANKER_DIR` is unset, so the gate takes the
    `gpu-nf4` calibration (keyed `…@nf4`).
  - The client still checks the host's `/health` precision and refuses a mismatch, as D-182 built.
  - `gpu_service.py`'s start command names the nf4 bundles.
  - `encoder-bundle.sh` gives the fp16 bundle its own variable (`NIZAM_GPU_RERANKER_FP16_DIR`) and checks each
    bundle's precision before export, so a served-bundle path can never be exported under the wrong name.
- **Test:** `test_the_gpu_reranker_defaults_to_the_4bit_bundle`. Reranker, GPU-service and gate tests: 50 pass.
- Where: nizam/inference/reranker.py, nizam/inference/gpu_service.py, infra/scripts/encoder-bundle.sh;
  tests/test_rerank.py; docs/MODEL-EVALUATIONS.md, docs/PRODUCTION-READINESS-PLAN.md §7.

### D-231 · 2026-12-01 · Model doc brought up to date; the training example measured after trimming; the build's readiness stated
Area: models register, fine-tuning data (D-212, D-224, D-227–D-230) · Status: standing
- **docs/MODEL-EVALUATIONS.md:**
  - "At a glance" now lists every model in service with its pinned name, served precision, runtime, host, deciding
    figure and status;
  - the stale Urdu-helper row (Hy-MT3-7B "recommended") is replaced by C1's decision (none), and §5 is marked
    superseded;
  - register rows added: C12 (writer precision), C13 (coverage set), C14 (speculative decoding), C15 (claim judge),
    C16 (second retrieval);
  - C9 moved to "next, before the full run";
  - the run log holds 1 Dec's jobs.
- **Pilot3 trimmed** (`trim_examples.py`, 8,192 tokens) and re-graded under today's checks. 171 → 145 trained:
  - 22 too long, 4 citing gold, 0 failing the re-grade;
  - the policy is about 3,450 tokens, 42% of each example;
  - evidence 8 items (p50), reply about 860 tokens and 6 claims, whole about 7,800 tokens.

  FINETUNE-PLAN §3.5 has the table.
- **Open, to decide before the full run:** the 13% too-long examples are the complex answers. Raise the ceiling to
  12,288 tokens or shorten the policy (C9).
- **Readiness to build the full training set:** not yet. Blocking:
  1. the final prompt (`pol5ab` result; C9's prompt-side steps);
  2. the coverage set's import and a native Urdu sample review;
  3. the lawyer's first 50;
  4. the training host (`tpusmoke2`), which sets the sequence ceiling.

  Ready: the packets (2,540), the selection, trimming and grading tools, and the coverage pipeline.
- Where: docs/MODEL-EVALUATIONS.md; docs/FINETUNE-PLAN.md §3.5; <CORPUS_ROOT>/finetune/pilot3/{train,heldout}.jsonl,
  trim_report.json.

### D-230 · 2026-12-01 · Architectures studied; the chosen stack kept; GPU speed and memory measured and scaled; quantisation A/B; the coverage set's pipeline
Area: L3–L4 architecture, serving, fine-tuning data (owner request; D-187, D-224, D-227, D-229) · Status: standing
  (the coverage set's prompts and the quantisation choice wait on their runs)
- **Architectures** (PRODUCTION-READINESS-PLAN §6):
  - Self-RAG, CRAG, GraphRAG/HippoRAG 2, agentic RAG, long context against RAG, and serving engines were read
    against our design.
  - **Kept:** retrieve, rerank, a calibrated gate and deterministic checks outside the model. The tools stay with the
    orchestrator (D-187).
  - **Taken:**
    - a bounded one-hop second pass over the law's own references (A3, CRAG/IRCoT-shaped);
    - a separate claim judge (A2, Self-RAG's critique, kept outside the model).
  - **Not taken:**
    - model-driven tool loops on the answer path (INV-2, INV-3);
    - learned entity graphs, because the statute's references are exact;
    - long context across the corpus.
  - **Later:** vLLM or SGLang at scale, once Gated DeltaNet support is verified.
- **Chosen architecture and models:** as built, PRODUCTION-READINESS-PLAN §7.
- **Speed and memory measured** (pilot3, 2× T4, llama.cpp, Q4_K_M):
  - decode 11.0 tokens/s, prefill about 475 tokens/s;
  - a median answer takes 117 s uncached and 69 s with its prompt cached;
  - loaded 20.9 GB at a 32k context, on a 19.4 GB file.

  Qwen3.8-27B has 16 full-attention layers of 64, so its cache is about 64 KB per token. **The KV cache stays 16-bit:**
  8-bit saves about 1 GB.
- **Other GPUs, estimated** by scaling decode with verified memory bandwidth at the T4's measured 67% efficiency, and
  prefill pessimistically the same way:
  - A10 ≤62 s per answer, L40S ≤43, RTX 4090 ≤37, RTX 5090 ≤21, A100 ≤19, H100 ≤11 (§8);
  - ±30% until a card is measured.
- **Quantisation rule (owner):** serve the smallest build whose answers are not measurably worse.
  - `quantcmp` (account 2) runs Q6_K (22.0 GB), Q8_0 (28.6 GB, keys 8-bit to fit two T4s) and unsloth UD-Q4_K_M
    (16.6 GB) on the 39 prompts. Same /4 messages, so the served Q4_K_M's 35/39 is the baseline.
  - The retrieval 8Bs already serve 4-bit with no loss (D-169, D-182).
- **Coverage set** (D-229 §5.2; owner: add before the full run):
  - `tools/finetune/rewrite_export.py`: 600 built packets whose seed section is in the packet. One seed per law,
    up to 4 for GB/ICT/AJK; held-out laws and the pilot's prompts excluded.
    - By place: fed 98, Punjab 98, Sindh 98, KP 97, Balochistan 89, ICT 59, AJK 50, GB 11. GB is limited by the
      packets that exist; more GB needs new GB seed questions.
  - The writer (Kaggle `rewrite1`, account 4, temperature 0.7) writes for each seed:
    - a first-person situation question in English;
    - the same question in Urdu script;
    - the same question in Roman Urdu.
  - `tools/finetune/rewrite_import.py` checks scripts and T0's citation rules, then runs the English situation through
    the real `retrieve()`. It keeps a rewrite only if the gate passes and the packet holds the seed's law, and
    compiles three prompts (English, Urdu, Roman Urdu) on that same passing evidence.
    - **Why Urdu takes the English packet:** the writer only ever sees passing evidence. Whether Urdu passes the gate
      as asked is C8, an L3 matter. Serving always retrieves for the question as asked (C2).
  - Proven end to end on stand-in replies: a citation and a non-JSON reply were refused; a valid one gave 3 prompts
    under policy /5.
  - **Before training:** a native Urdu reader checks a sample of the Urdu and Roman Urdu questions.
  - **Precedent examples wait** for the precedent context in the packet (ANSWER-COMPOSITION S3 onward).
- **Queue rule** (owner): `kg.sh embeddelete NAME` deletes a kernel only while it is QUEUED.
- Where: docs/PRODUCTION-READINESS-PLAN.md §6–§8; tools/finetune/{rewrite_export,rewrite_import}.py;
  tools/kaggle/kg.sh; data in <CORPUS_ROOT>/finetune/v3/; Kaggle datasets nizam-quantcmp-20261201 (account 2) and
  nizam-rewrite-20261201 (account 4), both private.

### D-229 · 2026-12-01 · Production-readiness plan: accuracy first, measured against lawyers; the training set needs coverage, not count
Area: L4–L6 planning, fine-tuning (owner request; D-187, D-211, D-225, D-227, D-228) · Status: proposed (plan)
- **Owner request:** study how today's specialised legal assistants achieve accuracy, then plan the model, the
  system and production with evidence. Priority: accuracy and correctness, then time, then memory.
- **Evidence:**
  - The independent Stanford study (JELS 2025) found the leading commercial legal RAG tools gave false or
    misgrounded answers 17–33% of the time.
  - The vendors' answers are verification against records (Shepard's Verify, KeyCite) and evaluation against
    lawyer-written ideal answers.
  - IRCoT (iterative retrieval), Lost in the Middle (evidence position), RAFT (distractor training), Gekhman (new
    knowledge raises hallucination), LIMA (about 1,000 examples teach form) and LoRA forgetting each map to one
    item in the plan.
- **Plan** (`docs/PRODUCTION-READINESS-PLAN.md`):
  - **Accuracy:**
    - A1, a lawyer-labelled oracle set (the biggest gap; nothing else measures a checked-but-wrong claim);
    - A2, a strict judge on risk-tagged claims, adopted only if it beats its false rejects;
    - A3, one bounded, orchestrator-run second retrieval for what the governing units refer to (22 of the 35
      citation refusals were such references), never a loop and never a lower threshold;
    - A4, policy /5;
    - A5, the personal-law ranking (C5);
    - A6, the Urdu gate (C8);
    - A7, stored-answer invalidation.
  - **Time:** prefix cache, shorter output, smaller packet, speculative decoding, and the serving GPU, which is the
    decisive one: 91 s on T4s is not interactive.
  - **Memory:** a q8_0 KV cache, NF4 reranker, smaller packets.
  - **Production:** the answer route, failure shapes, monitoring from the INV-3 record, red-team and golden set in CI.
- **Training data, measured on 1 Dec:**
  - 0 of 2,965 questions are in Urdu or Roman Urdu;
  - none describes a situation (1,618 begin "What does the law say about");
  - 0 of 2,540 packets hold a judgment;
  - GB 22, ICT 90.

  The count (about 2,170 clean) is enough for form, per LIMA and RAFT. The coverage is not. Proposed additions:
  about 400 Urdu and Roman Urdu questions, 500 scenarios, 300 High Court precedent examples (no SC text, no
  withheld names), and GB and ICT raised to 60. Each goes through `retrieve()` as asked, and an abstention is not
  trained.
- **Is more data needed?** A learning curve (25/50/100%) decides, not a guess.
- **Re-checking the examples:**
  - re-graded under the checks current at training time;
  - a 5% lawyer sample, with a stop if more than 2% are wrong;
  - a stratum check.
- **Owner decisions asked:**
  1. coverage set before the full run (recommended);
  2. the A2 judge's time cost;
  3. which serving host to measure first.
- Where: docs/PRODUCTION-READINESS-PLAN.md; CLAUDE.md (documents table).

### D-228 · 2026-12-01 · Policy /5: a LAWS list names each law without its year, and the policy covers citations from the question and from an item's own words (C11; measuring)
Area: L4 prompt (docs/05 §4.1; D-202, D-205, D-225, D-227; register C11) · Status: proposed, A/B running
- **The 35 pilot replies refused for a citation (D-225), read one by one:**
  - **22 repeated a number that the cited item's own words give for another provision or law:** "sections 123
    and 124 of the Evidence Act, 1872", "subject to sub-section (2)", "Chapter XVI", "Schedule I", "the Companies
    Act, 2017".
  - **9 repeated a citation the question gave:** "What does section 20 …", "the Stamp Act, 1899".
  - **4 named a law from the evidence with its year.** In two of them two laws share a name (the Income-Tax
    Ordinances of 1979 and 2001), so the year was the only way to tell them apart.

  The policy said only "never write a citation". The model had the record's labels ("Patents Ordinance, 2000,
  s. 76") and nothing else to name a law by.
- **Policy /5** (`nizam/generation/prompt.py`):
  - **LAWS block** after the manifest. Each law in the packet gets one line: the name a claim may write, then its
    handles. The name (`law_name`) is the record's title without its year, its "(XLV of 1860)" number, a regulator's
    leading SRO number or a portal note.
    - An all-capital title is put in title case.
    - Two laws of one name become "the earlier …" and "the later …".
    - Three or more share one line, with an instruction to name them together or each by what it does.
    - A name that would still break INV-1 is withheld, and the item's law is "this law".
    - Over the 3,290 titles in the training packets, 23 get no name. All are SRO or notification titles that cite
      inside themselves.
  - **Rule 2:** a law is named only as LAWS names it.
  - **Two new "mistakes the system refuses":**
    - repeating a citation the question gives;
    - repeating a number an item's words give. The claim says "the provisions of the Evidence Act it names" and
      puts those words in its quote, which the renderer prints from the record, so the reader still sees them.
  - The law names are covered by the delimiter check like every other data run.
- **INV-1 is unchanged.** The names are data from records, and each is checked against T0's rules before it is
  shown. T0 still refuses any citation the model writes.
- **Measurement (A/B, `pol5ab`, account 3, running):**
  - prompts: the 39 comparison prompts plus the 200 pilot prompts, 214 distinct;
  - recompiled by `tools/kaggle/policy_ab_export.py`, which proves each user message differs from the stored one
    only by the LAWS block. Two other differences are set aside: the delimiter nonce, and the assembly timings,
    which D-216 removed after these prompts were built;
  - one reply per prompt at temperature 0, against the /4 replies at temperature 0.
  - **Baseline /4, graded with today's checks:** 39 set 35 verified, 32 clean, 4 citation refusals; pilot k=0 from
    `pilot3/graded.json`.
  - **Adopt if** citation refusals fall, verified and clean do not fall, and no other refusal class grows.
    Otherwise /4 returns.
- **Found on the way:** every built training prompt (`finetune/v1`, built on 30 Nov) still carries the assembly
  timings in FINDINGS. The full run recompiles every prompt, so they go then.
- Where: nizam/generation/prompt.py (`law_name`, `laws_block`, POLICY); tests/test_generation_p1.py;
  tools/kaggle/policy_ab_export.py; Kaggle dataset nizam-pol5-20261201 (private, account 3).

### D-227 · 2026-12-01 · The full training run takes all 2,540 packets × 2, after the prompt is final; D-225's projection corrected
Area: L4 fine-tuning (D-207, D-209, D-211, D-225; register C9, C11) · Status: standing
- **Correction to D-225:** its projection used 1,542 packets, a count taken while the build was still running
  (D-210). The finished build (`finetune/v1`) has **2,965 questions → 2,540 packets, 425 abstained**:
  - by form: citizen 1,039, professional 1,002, lookup 272, open 169, punishment 58;
  - by place: fed 1,070, Punjab 373, Sindh 373, KP 305, Balochistan 206, AJK 101, ICT 90, GB 22.

  At the pilot's 85.5% that is **about 2,170 clean examples** before the 12-per-law cap and the gold rule (D-211),
  not 1,300. Two candidates per packet at 91 s cost **about 128 T4-pair hours** (2,540 × 2), or 118 hours if the
  pilot's 200 are kept.
- **Owner: every packet is used** ("full training examples all"). The 425 abstentions cannot become examples: the
  writer is never called when the gate abstains (INV-2), so nothing could teach it to answer them.
- **Order: the prompt is fixed before the full run.** An example is the reply to a prompt, so anything that changes
  what the writer sees or writes makes data already generated stale. Before the full run:
  1. **C11, policy /5:** each law gets a yearless short name in the manifest, and a rule covers a citation the
     question itself gives. Measured on dev: verified answers, and refusals for citations.
  2. **C9 steps 2–5:**
     - definitions are sent only when used;
     - the evidence budget is measured at about 25,000 characters;
     - FINDINGS drops its id lists;
     - shorter output keys (a contract change, its own decision).
     Each step is kept only if dev shows no loss. Steps 1 (prefix cache) and the host's settings are serving-only
     and do not touch the data.
  3. **The lawyer's first 50 pilot examples.** A class of wrong-but-passing answer found there gets a check before
     2,500 more prompts are generated.

  Not blocking:
  - **Checker improvements** ("not stated here", "the provision does not specify"; a coverage claim naming the
    Islamabad authority). The candidates are stored, so they are re-graded at no GPU cost, as D-225 did.
  - **Question wording**, unchanged.
- If policy /5 or C9 changes the prompt, the pilot's 200 are generated again with the rest.
- Where: docs/FINETUNE-PLAN.md §3.5 and §7.

### D-226 · 2026-12-01 · The TPU test ran: the 27B loads and takes LoRA on Kaggle's v5e-8 host, then failed moving its weights to the chips; fixed and queued again
Area: L4 fine-tuning hardware (D-206, D-208) · Status: standing
- **`tpusmoke1`** (main account, TPU v5e-8) left the queue on 1 Dec and ran for 41 minutes before failing.
  - **It worked up to the move to the chips:**
    - the host has 8 TPU devices and 377.8 GiB RAM (torch 2.8.0, torch_xla 2.8.0, libtpu 0.0.17);
    - Qwen3.8-27B (pinned revision) loaded in bf16 as `Qwen3_5ForCausalLM`; most of the 40 minutes was the
      18-file download from Hugging Face (39.5 min), and reading the weights took under a second;
    - LoRA r=16 went on every text linear layer, the Gated DeltaNet projections included: 116.7M trainable of 27.0B;
    - the 8 training examples were built at 4,096 tokens, with replies of 453–1,139 tokens.
  - **It failed in `to_tpu`** on `p.data = p.data.to(dev)`: "Attempted to call `variable.set_data(tensor)`, but
    `variable` and `tensor` have incompatible tensor type". Torch 2.8 does not let a CPU parameter's data be swapped
    for an XLA tensor in place. No TPU step ran, so whether the DeltaNet fallback compiles on XLA is still unknown.
- **Fix:** `to_tpu` replaces each parameter with a new `Parameter` made on the device. It moves them one at a
  time and shards each one at once, so the host never holds a second copy, and a tied weight moves only once.
  Buffers are replaced the same way.
- **Re-queued as `tpusmoke2`** (main). Same dataset (`tpusmoke-20261130`), same pass rule: a finite loss that falls
  over 10 steps.
- **Open:** the 40-minute download comes back on every run. If the TPU passes, the weights should be attached as a
  private Kaggle input so they are not downloaded each time.
- Where: tools/kaggle/tpu_smoke_kernel.py (`to_tpu`); docs/MODEL-EVALUATIONS.md §3 and §9; docs/FINETUNE-PLAN.md.

### D-225 · 2026-12-01 · The pilot: 171 of 200 prompts give a clean example (85.5%) after three checker defects are fixed; the writer's own errors are left to fine-tuning
Area: L4 checks, fine-tuning (D-202, D-204, D-207, D-211, D-217, D-218; FINETUNE-PLAN decision point 2; register C11) · Status: standing
- **`pilot3`** (Kaggle account 3, 2× T4, Qwen3.8-27B Q4_K_M, thinking off):
  - 200 prompts × 2 candidates from `pilot-20261130`; all 400 replies ended with "stop";
  - the Kaggle copy's messages are identical to the full build's for all 200 prompts;
  - median 91 s per answer (p90 140 s), 10.2 GPU-hours in all;
  - prompts median 17,370 tokens (max 27,161), replies median 824 (max 1,811).
- **Graded by `select_examples.py` (production checks, T2 off):**
  - 149 of 200 prompts gave a clean example (74.5%), with 70 preference pairs.
  - Reading the rejections showed that the checks, not the writer, caused most of the loss. Three defects were
    fixed.
- **Defect 1, T1_NEGATION on coverage_limit (31 of 52 rejected claims):**
  - Policy rule: "if those rules are not an item, say the detail is in rules that are not before you
    (coverage_limit)". T1 rejected that very sentence, because no cited provision says "not".
  - Fix: in a coverage_limit claim only, a negation of the evidence is set aside: "not before you/me", "not provided
    in the evidence", "the items before you do not …".
  - It never reaches across a comma, semicolon, sentence end or another negation. So "No appeal lies against the
    order, and the items do not list the rules" still fails on its first "No".
- **Defect 2, T1_PLACE on a place the cited law names:**
  - Examples: "the High Court for the Islamabad Capital Territory has its principal seat at Islamabad" (Art. 198);
    "the Chief Ministers of Punjab, Khyber Pakhtunkhwa, Sindh and Balochistan are members"; the Islamabad
    Healthcare Regulation Act by its own title.
  - The rule asked only whether the place was the sources' jurisdiction or the packet's territory. Every other T1
    rule asks whether the source states the word.
  - Fix: a place named in the cited items' words, labels or headings passes. Any other place is still refused.
- **Defect 3, the quote locator (8 candidates), each case the law's own words:**
  - a quote begun mid-sentence starts in lower case where the record's sentence or heading starts in capitals.
    Fix: the first letter's case is free; every later character still counts;
  - a soft hyphen (U+00AD) where the page printed "ex-officio". Fix: read as a hyphen;
  - a word broken at a line's hyphen ("powers-of- attorney"). Fix: the space after a hyphen is dropped on both sides;
  - the OCR's "l[" for an amendment marker's "1[" (PPC s.419 "l[seven] years"). Fix: ignored, but only where "l"
    is not part of a word.
- **Re-graded with the fixes:**
  - **171 of 200 (85.5%)**, 69 pairs;
  - by question form: citizen 37/44, lookup 39/44, open 33/44, professional 40/44, punishment 22/24;
  - all 45 newly clean candidates' newly passing claims were read by the author, and all are correct;
  - three borderline coverage wordings stay refused: "not stated here", "the provision does not specify",
    and a coverage claim naming an authority its cited items do not.
- **The writer's own errors, left to rejection sampling and fine-tuning (no repair prompt, docs/05):**
  - A quote not in its item (41 candidates): paraphrased or joined (32 quotes), with an ellipsis (11), or under
    the wrong handle (11).
  - Citations in claims (35, INV-1, C11):
    - section, sub-section or Part numbers: 20, of which 12 are on lookup questions;
    - a law's title with its year: 15.
  - No verified rule claim (17); a conflict not disclosed (3).
- **What it means for the full run:**
  - At 85% yield, the 1,542 packets give about 1,300 examples. The plan estimated 1,500–1,800 from about 2,000.
  - At about 1.5 GPU-minutes per answer, two candidates per prompt cost about 77 T4-pair hours. That is
    several accounts' weekly quota.
  - The lawyer's first 50 (decision point 2) are still to come.
- Earlier model comparisons are not re-graded. Every model was graded by the same checks, and the fixes only
  admit correct claims.
- Where:
  - code: nizam/generation/t0.py (`_IGNORABLE`, `_view`, `locate`), nizam/generation/t1.py
    (`_ABSENT_FROM_EVIDENCE`, `check(block_kind, names)`, `apply`);
  - tests: tests/test_generation_p1.py, tests/test_generation_g1_t1.py;
  - results: evals/results/pilot3-grade-2026-12-01.json;
  - docs: docs/FINETUNE-PLAN.md §3.5 and §7, docs/MODEL-EVALUATIONS.md C11 and §9;
  - data: <CORPUS_ROOT>/finetune/pilot3 (`sft.jsonl`, `dpo.jsonl`, `graded.json`).

### D-224 · 2026-12-01 · Embeddings: both kept -- Qwen3-Embedding-8B is the best permitted embedder (.770; Urdu .956); bge-m3 the best CPU-sized
Area: models, retrieval (D-098, D-099, D-213, D-220; register C7) · Status: standing
- **`slatecmp4`** (Kaggle 2× T4, account 4): the four last-token embedders, tokenised as their model cards do (no
  appended end token, D-220). The code path matches sentence-transformers on Qwen3-Embedding-0.6B (minimum cosine
  0.9998). Scored with every valid `slatecmp3` row on the D-101 dev slates
  (`evals/results/rerank-slatecmp4-dev-2026-12-01.json`).
- **Served GPU slate, NDCG@10:**
  - Qwen3-Embedding-8B **.770** (Latin .751, Urdu script .956, Roman Urdu .860);
  - Linq-Embed-Mistral .754 (CC-BY-NC, excluded);
  - e5-mistral .686, gte-Qwen2 .667, arctic-l-v2 .658, bge-m3 .647, me5-large .604, Qwen3-0.6B .560;
  - unranked .704.
- **CPU slate, CPU-sized models:** bge-m3 .555, arctic-l-v2 .545, me5-large .541, Qwen3-0.6B .538.
- **Decision:** keep Qwen3-Embedding-8B (GPU) and bge-m3 (CPU); D-098 and D-099 stand.
  - arctic-embed-l-v2 (Apache-2.0) is noted for the CPU. It is within a point of bge-m3 and far better on Roman Urdu
    (.652 against .138, n = 5), so it is worth a full corpus recall test if CPU Roman Urdu becomes the priority.
- **With D-220 and D-222, every model role is now decided:** writer, embedders, reranker, no Urdu helper, and the
  T2 checker off.
- Limits: a slate-ranking proxy, not corpus recall; 108 dev cases, 7 Urdu-script and 5 Roman Urdu.
- Where: docs/MODEL-EVALUATIONS.md §1, C7, §9; tools/kaggle/slate_scores_kernel.py.

### D-223 · 2026-12-01 · Saul-7B inside its context: 0 of 39 either way, out; the writer at a 4,000-character budget: 31 of 39
Area: models, evaluation (D-217, D-218; register C9, C10, C11) · Status: standing
- **`legalsmall`** (Kaggle main, 2× T4): the 39 questions re-assembled under `NIZAM_EVIDENCE_CHARS=4000` (D-218).
  Saul-7B ran with the grammar and without it, and Qwen3.8-27B ran too, on the same prompts. Every reply came from
  the model named.
  - Prompt lengths: Saul median 8,141 tokens (5,891–9,756), context 10,240; Qwen median 7,590.
- **Saul-7B: 0 of 39 with the grammar, 0 of 39 without.**
  - The noise of `legalcmp4` is gone, and its claims are sensible.
  - With the grammar: 19 paraphrased where the policy requires the law's exact words (P1, D-202); 11 wrote
    citations; 7 had no quoted rule claim; 2 were cut off.
  - Without it: 23 were not valid JSON or had the wrong shape, and 14 were cut off.
  - **C10 closed:** Saul-7B is out. Three legal LLMs, measured fairly, verified 1, 0 and 0.
- **Qwen3.8-27B at 4,000 characters: 31 of 39** (26 clean), against 35 at the served 50,000. Paired: 6 lost, 2
  gained.
  - The prompt fell from a median 18,905 to 7,590 tokens; the time per answer from 123 s to 86 s on a T4.
  - 7 of its 8 failures are citations in claims, mostly coverage-limit claims naming law it was not given. A budget
    cut raises C11's habit.
  - This is a C9 data point, not a decision: 4,000 is too low, and step 3 measures about 25,000 on dev after the
    models are final.
- Where: docs/MODEL-EVALUATIONS.md §7.5, C4, C10; evals/results/modelcmp-legalsmall-2026-12-01.json.

### D-222 · 2026-12-01 · Writer bake-off: Qwen3.8-27B kept (35 of 39); Gemma-4-31B (28) is the backup writer
Area: models, generation (D-187, D-198, D-201, D-212; register C6) · Status: superseded by D-278 (the writer is Qwen4-35B-A3B)
- **`writercmp3`** (Kaggle 2× T4, account 2, llama.cpp Q4_K_M, grammar on, greedy): Gemma-4-31B-it, Qwen3.6-27B and
  Mistral-Small-3.2-24B, on the same 39 prompts as `legalcmp4` (39 of 39 identical messages). Every reply came from
  the model named. Graded by the production checks after D-218.
- **Verified / clean:**
  - Qwen3.8-27B **35 / 28**;
  - Gemma-4-31B 28 / 26;
  - Qwen3.6-27B 14 / 12;
  - Mistral-Small 12 / 11.
- **Paired** (one verified, the other not): ours against Gemma 10 to 3 (exact sign test p ≈ .09), against Qwen3.6
  22 to 1, against Mistral 24 to 1.
- Gemma's 3 wins are the three prompts where ours wrote a citation into a claim (C11). Its own losses:
  - citations in claims (5);
  - quotes not in the law (3);
  - claims T1 rejected ("18 years" and a duty on the marriage-age question; "two-thirds" its source does not
    state).
  - It is about 20% slower per answer on a T4.
- **Decision (C6):** keep Qwen3.8-27B (D-201 stands). Gemma-4-31B-it is the backup base if the fine-tuned writer
  fails its comparison (FINETUNE-PLAN §5). Qwen3.6-27B and Mistral-Small-24B are dropped: they wrote citations in 16
  and 14 replies.
- Where: docs/MODEL-EVALUATIONS.md §3, C6, §9, §11; evals/results/modelcmp-writercmp3-2026-12-01.json.

### D-221 · 2026-12-01 · SaulLM-54B: 0 of 39 -- faithful to the evidence, but no JSON, writes citations, never stops; the writer stays
Area: models, evaluation (D-212, D-217; register C4) · Status: standing
- **`legalcmp5`** (Kaggle 2× T4, account 2): SaulLM-54B-Instruct Q3_K_M, no grammar (D-217), on the same 39 prompts.
  Every reply came from the model named.
- **Result:** 0 of 39.
  - All 39 ran to the 2,000-token limit (`T0 TRUNCATED`), in prose with a heading "Answer:". None is a JSON object;
    8 mention "blocks".
  - It wrote section numbers (31) and years (35) itself. In 7 it went on to invent a next "user" turn and answer it.
- **Read closely:** its rules were right and its law lines real. All 14 lines it presented as the law's text are in
  the evidence, under the law it named; e.g. the Punjab Rented Premises Act s.7 and s.20 on smoke-03, the eviction
  question gpt-oss answered wrongly from memory.
- **C4:** the writer stays. Three legal LLMs on the same 39 prompts verified 1, 0 and 0, against 35 for the writer.
  SaulLM-54B would need fine-tuning on our format and is twice the writer's size. The last item is Saul-7B inside
  its context (`legalsmall`, C10).
- Where: docs/MODEL-EVALUATIONS.md §7.3, C4, §9; evals/results/modelcmp-legalcmp5-2026-12-01.json.

### D-220 · 2026-12-01 · Rerankers: ours stays (.832; bge-v2-gemma .822 noted); embedding rows for last-token models invalid, rerun
Area: models, evaluation (D-101, D-213, D-215; register C7) · Status: standing
- **`slatecmp3`** (Kaggle 2× T4, account 4): all 9 models ran, each in its own process. They were scored by
  `evals/rerank_eval.py` on the D-101 dev slates with the D-101 runs (`out-rr1`, `out-rr2`) and mxbai (`slatecmp2`).
- **Rerankers, served GPU slate, NDCG@10:**
  - Qwen3-Reranker-8B **.832** (ours);
  - bge-reranker-v2-gemma .822;
  - Qwen3-Reranker-4B .782;
  - mxbai .685;
  - unreranked .704.
  - The D-101 rule keeps ours. bge-v2-gemma is within 1.0 on NDCG@10 but 1.1 on MRR, and is much worse on Roman
    Urdu (.507 against .867, n = 5). Its HF tag is Apache-2.0, but it is built on gemma-2b (Gemma terms).
  - **Decision:** keep ours. bge-v2-gemma is noted as the candidate for a smaller GPU host, subject to the licence
    and more Urdu cases.
- **Embeddings as slate rankers.**
  - Valid rows: Linq-Embed-Mistral .754 (CC-BY-NC-4.0, excluded), arctic-embed-l-v2 .658, bge-m3 .647, me5-large
    .604. None that may be used beats the unranked slate.
  - **Defect.** For the last-token models the kernel appended `tok.eos_token` after the tokenizer's own end.
    Qwen3-Embedding ends each text with `<|endoftext|>` but declares `<|im_end|>`, so the pooled vector was wrong:
    our served 8B scored .542.
  - The four affected models (Qwen3-Embedding-8B and -0.6B, gte-Qwen2-7B, e5-mistral-7b) are rerun with each card's
    tokenisation (`slatecmp4`), with a check of the code path against sentence-transformers on the 0.6B. Their
    `slatecmp3` rows are withdrawn.
- Where:
  - tools/kaggle/slate_scores_kernel.py (no appended end token; the sentence-transformers check);
  - docs/MODEL-EVALUATIONS.md §1, §2, C7; evals/results/rerank-slatecmp3-dev-2026-12-01.json.

### D-219 · 2026-12-01 · Test (a) closed: Urdu 9 of 12 against a faithful English translation 10 of 12, same evidence
Area: models, evaluation (D-215, D-216, D-218; register C1) · Status: standing
- `urdutr` (Kaggle main, 2× T4, Qwen3.8-27B Q4_K_M) asked the author's faithful English translation of each of test
  (a)'s 12 Urdu questions, on the same packets (proved identical, D-216).
- Verified 10 of 12 (9 clean), against 9 of 12 as asked in Urdu (8 clean, graded after D-218) and 8 of 12 for the
  topic label.
- Every case verified in Urdu also verified in English. The only English-only case, S2-U04, failed in Urdu because
  the writer wrote "section 5" (INV-1, C11), not because it misread the question.
- **C1 test (a) is closed:** the writer needs no helper to read Urdu or Roman Urdu questions. Test (b), its Urdu
  answers read by a native reader, stays open.
- Limits: 12 cases; author translations; the CPU gate passes few Urdu questions as asked (C8), so retrieval used the
  English meaning.
- Where: docs/MODEL-EVALUATIONS.md §8.1 and C1; evals/results/urdu-writer-test-a-2026-11-30.json
  (`translation_rerun`).

### D-218 · 2026-11-30 · The writer's six failures read: two were checker defects (fixed), four are citations in claims; Saul-7B rerun inside its context; token plan registered
Area: generation, models, evaluation (D-190, D-192, D-202, D-204, D-217; register C9–C11) · Status: standing
- **The six failed replies in `legalcmp4`, each read against its evidence:**
  - **T0 quote locator (fixed).** The Provident Funds Act s.5 prints "unless___" before clause (a); the model
    quoted "unless (a) such nomination …". A dash run (`___`, `—`, `–`, `⸻`) now reads as a space on both sides when
    locating. The slice is still the record's own text, and a hyphen is still a hyphen (tests).
  - **T1 quantities (fixed).** "fined between ten thousand and one hundred thousand rupees" was read as 110,000.
    An "and" now joins only a smaller part ("two thousand and fifty", "one lakh and fifty thousand"). When the words
    after it reach the scale already reached, a new number starts (tests).
  - **Four model errors**, all INV-1: a law's title with its year (2), "sub-section (8)" (1), and the user's own
    "section 20" (1). The fix is fine-tuning on clean answers. A yearless short name per law in the manifest and a
    rule-2 line for citations in the question are to be measured on dev (C11, policy /5).
  - **No repair prompt:** docs/05 rules one out.
- **Regraded with the fixes:**
  - `legalcmp4`: Qwen 33 → **35 of 39** verified, 26 → 28 clean;
  - test (a): Urdu as asked 8 → **9 of 12** against English 8;
  - `legalcmp1` and `legalcmp2`: unchanged.
  - D-216's and D-217's figures are as graded then.
- **Saul-7B inside its context (C10, owner).**
  - The 39 questions were re-retrieved with the same scope; assembly admits evidence by its own rank under
    `NIZAM_EVIDENCE_CHARS`. At 50,000 it reproduced all 39 packets item for item.
  - At 4,000 the prompts are a median 22,394 characters (about 7,000 tokens).
  - `legalsmall` runs Saul-7B with and without the grammar, and Qwen, on those same prompts. Saul's context is
    10,240; results are reported by prompt length.
- **Token budget plan (C9, owner: after the models are final).**
  - Measured: median 18,905 tokens in; reading 34% of the time and writing 66% on 2× T4.
  - Verified answers cite a median 4% of the evidence.
  - Five steps, each kept only on dev evidence: prefix cache, definitions by use, a smaller budget, the FINDINGS id
    lists dropped, a shorter output.
- Where:
  - nizam/generation/t0.py (`_DASH_RUN`), nizam/generation/t1.py (`_numbers_in_run`);
  - tests/test_generation_p1.py, tests/test_generation_g1_t1.py;
  - tools/kaggle/small_packet_export.py;
  - docs/MODEL-EVALUATIONS.md (C9–C11, §7.3–7.5, §8.1, §10);
  - evals/results/modelcmp-legalcmp4-2026-11-30.json (regraded), evals/results/urdu-writer-test-a-2026-11-30.json.

### D-217 · 2026-11-30 · Legal LLMs on all 39 prompts: the writer 33, gpt-oss-20B 1, Saul-7B 0; SaulLM-54B rerun without grammar
Area: models, evaluation (D-212, D-214, D-215; register C4) · Status: standing
- **`legalcmp4`** (Kaggle 2× T4, after the D-214 guards; every reply's model checked against its alias). The prompts
  are the 39 that gpt-oss-20B Indian-legal answered in `legalcmp2`, graded by the production checks.
  - **Qwen3.8-27B:** 33 verified, 26 clean, 178 of 185 claims. The smoke 9: 9 verified, 8 clean.
  - Qwen's failures: 4 wrote a law's year or a section number into a claim (T0, INV-1), 1 quoted words not in the
    law, 1 was incomplete. These are the fine-tuning targets.
  - **Saul-7B-Instruct: 0 of 39.** The prompts run 11,383–27,314 tokens. Saul-7B is Mistral-7B v0.1, with a 4,096
    sliding window (its config.json). Under the schema grammar it wrote digit runs (13) or claims with empty support.
- **SaulLM-54B was not measured.**
  - llama.cpp could not initialise the schema grammar for the mradermacher Q3_K_M GGUF; it also warned "token pieces
    do not match the text". All 39 requests were rejected (HTTP 400) before generation.
  - Rerun as `legalcmp5`. The kernel's per-model `"grammar": false` sends no `response_format`; the schema stays in
    the system prompt, unenforced. `model_compare_grade.py` removes a ```json fence before grading (`unfence`). A
    grammar-bound reply has none, so earlier grades are unchanged.
- **C4 stands:** the writer stays. SaulLM-54B's result will be added when `legalcmp5` finishes.
- Where:
  - tools/kaggle/gen_smoke_kernel.py (`grammar`), tools/kaggle/model_compare_grade.py (`unfence`);
  - docs/MODEL-EVALUATIONS.md §7.3, C4, §9; evals/results/modelcmp-legalcmp4-2026-11-30.json.

### D-216 · 2026-11-30 · Test (a): the writer reads Urdu questions as well as English; T0's apostrophe defect and prompt timings fixed
Area: generation, models, evaluation (D-190, D-204, D-215; register C1) · Status: standing
- **Test (a)** (`urduwriter`, Kaggle 2× T4, Qwen3.8-27B Q4_K_M, thinking off, greedy):
  - The dev split's 31 Urdu questions were each retrieved once, using the English meaning, on the CPU profile. 12
    passed the gate.
  - On each packet the writer answered the question as asked (7 Urdu script, 5 Roman Urdu) and its English
    `intendedMeaning`. Only the question differed; the answers were graded by the production checks.
  - Verified: **8 of 12 in Urdu, 8 of 12 in English**; clean 7 and 7. Each form alone verified 2 cases.
  - The failures are quote errors (a quoted phrase not in the law) in both languages.
  - **C1:** the writer needs no helper to read the question. The default stays "no helper" (D-215, C1 revised).
  - Limits:
    - 12 cases;
    - the English side is a topic label, not a question. A rerun with the author's faithful translations on the same
      packets (`urdutr`) is running;
    - test (b), Qwen's own Urdu answers read by a native reader, is open.
- **T0 quotation defect, found in grading.**
  - Two English answers were refused as quotations. The pattern opened a "quotation" at the apostrophe of "Women's"
    and closed it at the next one ("'s property complaint under the Punjab Enforcement of Women'").
  - Now a straight or curly single mark opens a quotation only after a non-word character, and closes one only
    before a non-word character. A real quotation in single marks is still refused (tests).
  - Before the fix test (a) read 8 against 6. Regrading `legalcmp1` and `legalcmp2` changed nothing.
- **Prompt timings.**
  - The same evidence, assembled twice, gave different prompt bytes: the FINDINGS line carried `assembly_ms`, and the
    delimiter nonce is derived from the packet digest, which held the timings.
  - Keys ending `_ms` no longer reach the prompt or its nonce. The packet digest (INV-3) still holds everything the
    packet held.
  - Now the same evidence compiles to the same prompt, which lets a rerun prove its packets identical (24 of 24).
- Where:
  - nizam/generation/t0.py (`quotation`); nizam/generation/prompt.py (`_model_coverage`, `_nonce`);
    tests/test_generation_g0.py;
  - tools/kaggle/urdu_writer_export.py (`--translations`), tools/kaggle/urdu_writer_translations.json;
  - docs/MODEL-EVALUATIONS.md §8.1 and C1; evals/results/urdu-writer-test-a-2026-11-30.json.

### D-215 · 2026-11-30 · Benchmark results so far: legal LLMs below the writer; the Urdu helper and the claim checker each lose to a rival
Area: models, evaluation (D-196, D-200, D-201, D-211, D-213) · Status: standing; the changes are registered in
docs/MODEL-EVALUATIONS.md ("Changes to make" C1–C7) and applied when each component is built
- **Legal LLMs (C4).**
  - On the same 9 smoke questions (policy /4), Qwen3.8-27B verified **9 of 9** (8 clean, 47 of 47 claims) and
    gpt-oss-20B Indian-legal verified **0 of 9** (1 of 39 overall).
  - The legal model answered in one unquoted sentence from memory. It wrote section numbers itself, refused at T0
    (INV-1), and dropped the exceptions.
  - On Lahore eviction it stated the wrong law: "only under … CPC section 96" (CPC s.96 is about appeals). The
    Punjab Rented Premises Act s.15 makes non-payment within thirty days a ground for eviction.
  - Our checks refused every one of its bad answers. The writer stays; Saul-7B and SaulLM-54B are pending
    (`legalcmp4`).
- **Urdu helper (C1, C2).**
  - The dev split's 31 Urdu questions were each translated and searched by L3's hybrid (CPU profile). Recall@50:
    GemmaX2-28-9B .710, Gemma-4-E4B .677, MADLAD-400-7B .645, Hy-MT3-7B .645 (Roman Urdu .60, last). The Urdu
    question as asked scored .774, against a ceiling of .774 for its English intended meaning.
  - Hy-MT3 read *zamanat* (bail) as a deposit.
  - **Decision:** Urdu questions are searched as written, and translation never feeds retrieval. The helper serves
    only the writer's English question and the Urdu rendering. **D-200's recommendation is withdrawn:** the helper
    is GemmaX2-28-9B (Gemma licence to be checked for commercial use) or Gemma-4-E4B (Apache-2.0), after a native
    reader checks a sample.
  - English → Urdu rendering was not measured; it needs that reader.
- **Claim checker (C3).**
  - 164 pairs: 66 correct claims of the clean smoke answers, with the law text they cite, and 98 wrong twins
    (negation 48, number 23, modal 27). The threshold was fixed on half the claims and scored on the other half.
  - AUROC: ModernBERT-large-zeroshot-v2.0 .856 (accuracy .819), bge-m3-zeroshot-v2.0 .766, mDeBERTa (ours) .720
    (.627), xlm-roberta-large-xnli .638.
  - Modal swaps are the weakest kind for all four (AUROC ≤ .68), and T1 checks shall/may deterministically.
  - **Decision:** T2 stays off (D-201, D-211), since none is fit to gate alone. If a model checker returns,
    ModernBERT-large replaces mDeBERTa, exported, checked against fp32 and calibrated on lawyer labels.
- **Retrieval note (C5):** the general marriage-age question retrieved the Sindh Hindus Marriage Act first. To
  investigate in L3.
- **Pending (C6, C7):** the writer bake-off (`writercmp3`) and the embeddings and rerankers (`slatecmp2`).
- **Limits:** small sets (9 and 39 prompts, 31 Urdu questions, 164 claim pairs); provisional golden sets; synthetic
  wrong claims; author-read labels, not a lawyer's.
- Where: docs/MODEL-EVALUATIONS.md ("Changes to make", §4, §7, §8, §9);
  evals/results/{modelcmp-legalcmp1,modelcmp-legalcmp2,translation-compare,nli-compare}-2026-11-30.json.

### D-214 · 2026-11-30 · Multi-model kernel defect: a stale server answered for the next model; Saul-7B's first result withdrawn
Area: models, evaluation (D-212, D-213) · Status: standing
- **Defect, found in grading `legalcmp1`:** all 9 replies recorded for Saul-7B came from Qwen3.8-27B. Every reply
  carries the serving model's name, and the 9 "saul-7b" rows read `qwen3.8-27b-q4km`.
  - `gen_smoke_kernel.py` started each llama-server under a shell and, between models, killed only the shell. The
    previous server kept port 8080, the next model's health check reached it, and its prompts were answered by the
    old model.
  - SaulLM-54B's own server then failed: "couldn't bind HTTP server socket".
- **Withdrawn:** the Saul-7B figures from `legalcmp1` (9 of 9 answered, 8 verified). They are Qwen's second pass, not
  Saul's.
  - Also affected: `writercmp1` after its first model. Its Gemma, Qwen3.6 and Mistral rows are Qwen's, and are not
    used.
  - Valid: the first model of each run (Qwen3.8-27B in `writercmp1` and `legalcmp1`; gpt-oss-20B Indian-legal in
    `legalcmp2`).
- **Fix:**
  - each model gets its own port, and its server runs `exec`'d in its own session, so the whole group is stopped
    between models;
  - the server must list the expected model in `/v1/models` before any prompt is sent;
  - a reply whose `model` differs from the expected one is recorded as an error, never as that model's answer;
  - after each model, nothing named llama-server survives.
- **Rerun:** `writercmp2` (Gemma-4-31B-it, Qwen3.6-27B, Mistral-Small-3.2-24B, 39 prompts) on the fixed kernel. Saul-7B
  and SaulLM-54B are rerun when a slot frees.
- **Also found:** queued Kaggle jobs hold an account's slots without starting: the main account's `pilot1` and
  `tpusmoke1`, and account 3's `slatecmp` and `translatecmp`. The CLI cannot cancel them, so the owner cancels them
  in the Kaggle UI. Freshly pushed jobs start at once.
- Where: tools/kaggle/gen_smoke_kernel.py (`stop`, `serve`, `post`); evals/results to follow in the benchmark entries.

### D-213 · 2026-11-30 · The model benchmark: four comparable models per role, on our own data, scored by our own measures
Area: models, evaluation (D-098–D-212) · Status: standing (method; the results are the next entries)
- **Decision (owner, 30 Nov):** each of our model choices is tested against comparable models of a similar size, on
  our own data and with our own scoring. A choice stands only if it is at least as good as its rivals. All
  candidates were verified on the Hugging Face API on 30 Nov: licence, size, context, revision.
  - **Writer, 24–31B, Q4_K_M:** Qwen3.8-27B (ours) against Gemma-4-31B-it, Qwen3.6-27B and Mistral-Small-3.2-24B
    (all Apache-2.0).
    - **39 prompts:** the 9 smoke questions under policy /4, plus 30 built training packets taken round-robin over
      the five question forms (`tools/kaggle/compare_export.py`).
    - One session, one JSON schema, temperature 0; graded by the production checks (`model_compare_grade.py`).
    - Kernel `writercmp1`, Kaggle account 2.
  - **Legal LLMs (owner: two legal models and two top general models of their size):**
    - legal: SaulLM-54B (Q3_K_M) and gpt-oss-20B Indian-legal (Q4_K_M; Indian statute law, the nearest legal
      system), on the same 39 prompts (`legalcmp2`);
    - general: Qwen3.8-27B and Gemma-4-31B, carried over from `writercmp1`;
    - Saul-7B, from `legalcmp1` (9 prompts), as a side note.
    - LegalEvolver-Qwen3-8B was excluded: it is trained on Chinese law.
  - **Embeddings and rerankers, on the reranker bake-off's dev slates** (D-101: 108 answerable cases, 11,346
    question–passage pairs, the gold kept on the laptop):
    - An embedding model ranks each slate by cosine, and `evals/rerank_eval.py` scores every model alike (NDCG@10,
      MRR@10).
    - 7–8B embedders: Qwen3-Embedding-8B (ours), gte-Qwen2-7B-instruct, e5-mistral-7b-instruct and
      Linq-Embed-Mistral (CC-BY-NC, a reference only).
    - CPU-sized embedders: bge-m3 (ours), multilingual-e5-large-instruct, Qwen3-Embedding-0.6B and
      snowflake-arctic-embed-l-v2.0.
    - Rerankers: Qwen3-Reranker-8B (ours, measured in D-101) against bge-reranker-v2-gemma (2.5B),
      mxbai-rerank-large-v2 (1.5B) and jina-reranker-m0 (2.4B, CC-BY-NC).
      - No other open reranker near 8B could be run fairly on 2× T4: bge-reranker-v2.5-gemma2 (9.2B) has no
        model-parallel loader in its library, and ctxl-rerank-v2-6b is CC-BY-NC-SA. The 0.6B and 4B Qwen
        rerankers and bge-v2-m3 are already measured.
    - Kernel `tools/kaggle/slate_scores_kernel.py`: fp16, pooling per model card, the statutes' task text on
      questions only.
  - **Urdu helper:** Hy-MT3-7B (recommended) against MADLAD-400-7B, GemmaX2-28-9B and Gemma-4-E4B, each with its
    model card's prompt (`translate_kernel.py`).
    - Input: the dev split's 31 Urdu golden questions (11 in Urdu script, 20 in Roman Urdu).
    - Judged by what the helper is for: each English rendering is searched by L3's hybrid, and recall of the gold
      units is compared with the Urdu question as served today and with the case's English intended meaning, the
      ceiling (`evals/translation_eval.py`).
  - **Claim checker:** mDeBERTa-v3 XNLI (ours) against bge-m3-zeroshot-v2.0, xlm-roberta-large-xnli and
    ModernBERT-large-zeroshot-v2.0, on the CPU (`evals/nli_compare.py`).
    - Correct claims: every claim of the clean smoke answers, with the law text it cites.
    - Wrong twins of each: negation, number and modal edits. 164 pairs.
    - Reported: AUROC, and accuracy at a threshold fixed on the even-numbered claims and scored on the odd ones.
- **Kaggle allows 2 batch GPU sessions per account** (the error "Maximum batch GPU session count of 2 reached").
  - Runs are spread over account 2 (darashikohbodla) and account 3 (dbzzakriya, a teammate's, with the owner's
    consent; D-211).
  - Account 3 also reported "Maximum batch CPU session count of 1": it may not be phone-verified for GPUs. Its
    run records its GPUs.
- **Limits, stated:**
  - small sets: 39 writer prompts, 108 slate cases, 31 Urdu questions, 164 claim pairs;
  - provisional golden sets, κ not yet measured;
  - the claim labels rest on our checks and an author reading, not a lawyer;
  - SaulLM-54B runs at 3-bit to fit.
- Where: tools/kaggle/{compare_export,slate_scores_kernel,translate_kernel,translate_export}.py;
  evals/{nli_compare,translation_eval}.py; evals/rerank_eval.py (sizes of the new slugs); docs/MODEL-EVALUATIONS.md.

### D-212 · 2026-11-30 · A record of every model evaluated; the legal-domain LLMs (SaulLM) tested against the writer
Area: models, evaluation (D-098–D-211) · Status: standing
- **Decision (owner, 30 Nov):** `docs/MODEL-EVALUATIONS.md` records every model tested on our data or considered,
  by role, with its measured figure, its decision and its D-number: embeddings, rerankers, the writer, the claim
  checker, the Urdu helper, OCR and legal LLMs. A new measurement gets its own decision entry and then a line there;
  no figure is edited by hand.
- **Legal-domain LLMs: the test.**
  - **Models.** Equall's SaulLM family is the established open legal LLM line, MIT licensed. Verified 30 Nov from
    the Hugging Face API:
    - **Saul-7B-Instruct-v1** (Mistral-7B base, March 2024; 32,768 positions, 4,096 sliding window), tested at Q4_K_M
      (mradermacher GGUF d29201363c90);
    - **SaulLM-54B-Instruct** (Mixtral 8×7B base, July 2024; 32,768), tested at Q3_K_M (GGUF 80fb1eaf4929), since
      Q4_K_M (26.5 GB) leaves no room for its cache on 2× T4;
    - SaulLM-141B is too large for any host available.
  - **Against Qwen3.8-27B Q4_K_M, in the same session** (`legalcmp1`, Kaggle account 2):
    - the 9 smoke questions rebuilt under policy /4 (`legalcmp-20261130`, private);
    - one JSON schema, temperature 0;
    - graded by the production checks (`tools/kaggle/model_compare_grade.py`).
  - **Fairness:** the Saul models' chat template has no system role, so the policy text heads the first user turn,
    word for word (`merge_system`).
- `gen_smoke_kernel.py` now takes a list of models from `config.json` ({repo, file, rev, alias, ctx, flags,
  merge_system}) and runs them one after another on the same prompts. A model that fails never stops the next.
  Without `models` it serves the pinned Qwen3.8-27B, as every earlier run did.
- **Observed:** account 2 started its kernel at once, while the main account's TPU and GPU kernels had been queued
  for hours. This points to the main account's quota, not to Kaggle's capacity.
- Results: the next entry.
- Where: docs/MODEL-EVALUATIONS.md; tools/kaggle/{gen_smoke_kernel,model_compare_grade}.py; CLAUDE.md (documents
  table).

### D-211 · 2026-11-30 · Training-data audit: only clean replies, no golden evidence, a law cap, a scope rule; T2 not a filter; teammates' accounts
Area: L4 fine-tuning (D-207–D-210; docs/10) · Status: standing
- **Audit of the 2,540 built packets** (2,965 questions; 425 abstained, all `INSUFFICIENT_EVIDENCE`; 0 packet errors):
  - the seed section or its parts are in the packet for 87.9% (open questions 55%, as intended, since they name no
    law); the seed's law is in it for 90.5%;
  - packets hold 30 items at the median, 53 at p90 and 95 at most;
  - 1,167 laws lead the packets, the Penal Code most often (44);
  - **309 packets (12.2%) hold a golden gold unit (435 items).**
- **Decision: a training example must be clean** (`tools/finetune/grading.py`, `Grade.clean`):
  - verified by the production gate;
  - **every claim passed.** `select()` used to keep any VerifiedAnswer, but the gate may verify an answer after
    dropping a rejected claim, and the training target is the raw reply, so that claim would have been taught;
  - at least one claim rests on a governing or qualifying provision;
  - a law whose title limits it to a minority community (Hindu, Christian, Sikh, Parsi, Ahmadi, Kalash) is cited
    only in an answer that names the community. Smoke run 3, smoke-04 had answered "the minimum age of marriage
    for a girl in Sindh is 18" from the Sindh Hindus Marriage Act alone.
    - Muslim personal law is left out: requiring the word dropped correct talaq answers (smoke-08).

  An open question prefers the clean reply that asks the deciding fact or branches on it. On the smoke replies,
  12 of 13 verified stay clean; only smoke-04 drops.
- **Never the exam:** an example whose reply cites a golden gold unit (any node under a gold path, sets 1–10) is
  dropped, and no gold unit is kept as a distractor (`trim_examples.cites_gold`, `trim(exclude=…)`).
- **At most 12 examples per law** (`--per-law`), so the big codes do not dominate.
- **T2 is not a filter** (opt-in `--t2`). On the 8 verified smoke-run-3 replies, mDeBERTa NLI at τ .389 rejected 6.
  Nearly every claim it rejected was correct:
  - a verbatim copy of its quote at entailment 0.03 (smoke-03 C5);
  - the exceptions of Arts. 10(3) and 25(3) and PPC s.489F read as contradictions (0.86–0.98);
  - talaq's ninety days and the pregnancy proviso of MFLO s.7.

  Only the Hindu-law over-generalisation was a real fault, and the scope rule above now catches it
  deterministically. This confirms D-201 (T2 off) for the data as well as for serving.
- **Teammates' Kaggle accounts (owner, 30 Nov):** the six teammates' own accounts generate candidates in parallel,
  each owner consenting. Tokens live in files, never in chat or code: `C:/Users/bilaa/.kaggleN/access_token` and
  `username`, read by `kg.sh` under `KG_ACCOUNT=N`. Kaggle's terms forbid one person operating several accounts:
  the owner was told so, and each owner's consent is the condition.
- **Tests:** `tests/test_finetune_pipeline.py`, now 16 cases. New: a verified reply with a rejected claim is not
  clean; an open question prefers the reply that asks; a golden gold unit is never trained on nor kept as a
  distractor; a minority personal law must be named.
- Where: tools/finetune/{grading,select_examples,trim_examples}.py; tools/kaggle/kg.sh; docs/FINETUNE-PLAN.md §3.5;
  tests/test_finetune_pipeline.py.

### D-210 · 2026-11-30 · Training route: 4-bit QLoRA on Colab Pro's A100, driven from Claude Code through the Colab MCP server
Area: L4 fine-tuning (D-206, D-208, D-209) · Status: standing (owner: Colab Pro; supersedes D-208's fallback of a rented 48 GB GPU in part)
- **Decision (owner, 30 Nov):** the writer's training runs as **4-bit QLoRA** with Unsloth on one bf16 GPU, Colab Pro's
  A100 (an L4 if no A100 is free), unless the Kaggle TPU smoke test passes first. The TPU route stays bf16 LoRA (D-208).
  The served writer stays Q4_K_M, and the ship rule stays tuned 4-bit against base 4-bit (D-187).
  - Why 4-bit fits here: Unsloth's guide gives QLoRA of Qwen3.8-27B at about 24 GB (16-bit LoRA needs more than
    36 GB). Kaggle's T4s failed for want of memory (16 GB a card) and bf16, not because of 4-bit (D-206).
  - Cost, from third-party figures that disagree (Google publishes no per-GPU rate): Colab Pro is $9.99 for 100
    compute units, reported at about 5.4 units an hour on an A100 40GB and about 1.7 on an L4. The full run is
    estimated at 8–15 A100 hours, roughly 45–80 units. The measurement below replaces that estimate before any full
    run starts.
  - Disconnects (third-party, not Google's figures): Pro sessions run up to about 24 hours with an idle timeout
    of about 90 minutes; background running after the tab is closed is reported to be Pro+ only. So the tab stays
    open, and the run saves a checkpoint to Drive about every 30 minutes and resumes from the newest after a drop.
- **How it runs:**
  - `tools/colab/qlora_train.py` and its data travel in a **private Kaggle dataset** (`nizam-colab-*`, privacy
    checked by `kg.sh dsup`). A notebook cell (`tools/colab/fetch_cell.py`) downloads it into
    `/content/nizam-finetune` with the owner's Kaggle token, read from Colab's Secrets (`KAGGLE_API_TOKEN`), never
    printed or written into the notebook.
    - The laptop's Drive for desktop was first tried and rejected: on 30 Nov its sync engine was 306,351 operations
      behind, so a new folder had not reached Drive after more than 15 minutes.
  - The measure and train cells are two lines each (set `NIZAM_MODE`, `exec` the file). Claude Code adds and runs
    cells through Google's Colab MCP server (`googlecolab/colab-mcp`, local `.mcp.json`).
  - **Checkpoints and the adapter go to Drive** (`MyDrive/nizam-finetune/run1`). Colab writes Drive directly, so the
    laptop's sync queue does not matter.
    - The server's first start took 38 s against a 30 s startup limit, which is why it failed to connect earlier.
      It was pre-downloaded, and its limit raised to 180 s.
  - **measure:** four optimizer steps (32 sequences of up to 8,192 tokens) on the 8 smoke replies that passed every
    production check, trimmed by the real trimmer (`tools/colab/measure_export.py`). It reports seconds per step,
    peak memory and loss, and projects the full run's hours, compute units and checkpoint interval.
  - **train:** `train.jsonl` from `trim_examples.py`, LoRA r=32 and alpha 32 on every text linear layer (the Gated
    DeltaNet projections included). Learning rate 1e-4, cosine, 3% warmup; 2 epochs; effective batch 8 (1 × 8
    accumulation); 8-bit AdamW; loss on the reply tokens only, masked through the production chat template with
    thinking off.
    - An example whose template does not extend its prompt is skipped, never guessed.
    - LoRA dropout is 0 (Unsloth's fast path), a change from the plan's 0.05.
    - The adapter is saved to Drive. Serving is planned as the adapter applied to the base Q4_K_M in llama.cpp
      (merge optional); the tuned-vs-base comparison measures the result either way.
  - The base is pinned: `unsloth/Qwen3.8-27B-unsloth-bnb-4bit` at revision 8aa5f05d26b7205477066e1449e0af13f762a299.
- **Checked on 30 Nov:**
  - The Colab MCP connection worked: Claude Code edited and ran cells in the owner's notebook (CPU runtime, no
    Pro yet) and mounted Drive.
  - CPU pre-check of the pinned model's chat template with thinking off: it extends the prompt exactly, token for
    token. The reply part is the JSON plus `<|im_end|>`, so the loss also teaches the model to stop.
  - The pilot (200 prompts × 2, `pilot-20261130`, private) was pushed to Kaggle's T4s as `pilot1`.
  - The packet build stood at 1,542 prompts, 161 abstentions (9.5%) and 0 packet errors.
- Where: tools/colab/{qlora_train,measure_export,fetch_cell}.py; docs/FINETUNE-PLAN.md §4; data under
  <CORPUS_ROOT>/finetune/colab, Kaggle dataset nizam-colab-20261130 (private); outputs in Drive nizam-finetune/.

### D-209 · 2026-11-30 · The packet's item ceiling follows assembly; training packets trimmed with distractors; the pilot kernel
Area: L4 generation and fine-tuning (D-107, D-190, D-207, D-208) · Status: standing
- **Defect found by the packet build:** a passing context for "What does the law say about facilities for making
  complaints?" held 72 evidence items (10 governing, 3 qualification, 3 reference, 56 definitions).
  `from_grounding()` refused it ("72 items exceed the packet's 60"). In production, `generate()` would have failed
  on an answer the gate had passed.
  - Cause: assembly caps whole units at 20 (`MAX_UNITS`) but in-scope definitions only by its 50,000-character
    budget (D-107), and definitions are short (the shortest here: 56 characters). `MAX_ITEMS = 60` rested on a
    wrong reading ("~50 units").
  - **Decision:** `MAX_ITEMS = 250`, a sanity ceiling and not a selection. The prompt's size is bounded by the
    character budget, not by the item count.
  - Regression: `tests/test_generation_g0_db.py`, a passing context of many short definitions still becomes a
    packet, with one item per evidence unit.
  - `build_prompts.py` now records a context L4 cannot take in `errors.jsonl` and continues, so that such defects
    are counted rather than stopping the build.
- **Trimming (FINETUNE-PLAN §3.3), `tools/finetune/trim_examples.py`:**
  - each verified example keeps every cited item (support handles and `turns_on`), plus a random 30–50% of the
    other items as distractors;
  - distractors are dropped at random until the recompiled prompt and the reply fit `--max-tokens` (8,192 by
    default, at 3.4 characters a token as measured on the smoke prompts);
  - items stay whole and in packet order; handles are renumbered and the reply rewritten to match;
  - the pair is graded again through the production checks and kept only if still VERIFIED;
  - if the cited items alone do not fit, there is no example.

  **Held out by law:** md5(law id) % 10 == 0 on the seed's law. Such questions are never trained on; their full
  production prompts are kept for choosing the checkpoint.
- **Pilot (FINETUNE-PLAN §7 decision point 2):**
  - `tools/kaggle/pilot_export.py` takes N built prompts, round-robin over the question forms, never from a
    held-out law, and writes `prompts.jsonl`, `config.json` and `manifest.json` for a private dataset.
  - `gen_smoke_kernel.py` reads `prompts.jsonl` as well as `prompts.json`. With `config.json` it writes K replies a
    prompt, the first at temperature 0 and the rest at T with seeds 1..K−1, in `candidates.jsonl` (the format
    `select_examples.py` reads). No new prompt starts after the time budget, so the session ends with its output
    saved. Without `config.json` it behaves as the smoke runs did.
- **Tests:** `tests/test_finetune_pipeline.py`, now 12 cases. New: trimming keeps every cited item in order, takes
  30–50% distractors, and rewrites support and `turns_on` handles; distractors are dropped to fit, with no example
  when the cited items alone overflow; held-out laws are a fixed tenth; the pilot samples every form and never a
  held-out law.
- Where: nizam/generation/packet.py (`MAX_ITEMS`); tools/finetune/{trim_examples,build_prompts}.py;
  tools/kaggle/{pilot_export,gen_smoke_kernel}.py; tests/test_generation_g0_db.py, tests/test_finetune_pipeline.py;
  docs/FINETUNE-PLAN.md §3.3.

### D-208 · 2026-11-30 · The fine-tuning plan: bf16 LoRA on the TPU, served as Q4_K_M; questions v2 stratified by drafting pattern
Area: L4 fine-tuning (D-187, D-206, D-207; docs/10) · Status: standing; superseded in part by D-210 (the fallback is Colab Pro's A100 in 4-bit)
- **Decision:** `docs/FINETUNE-PLAN.md` is the plan for fine-tuning the writer (Qwen3.8-27B). Its targets come from
  the failures the smoke runs measured (D-203–D-205): T0 refusals, a quote from the wrong item, the wrong block kind,
  a law named with its year, over-long replies. Two behaviours the prompt can only ask for are also targets: asking
  for the deciding fact, and saying what the evidence does not cover. Teaching the model law is not a target.
- **4-bit (owner):** the served writer is 4-bit (Q4_K_M, as in the smoke runs). Training is not 4-bit:
  - QLoRA cannot run on the TPU, because bitsandbytes is CUDA-only;
  - it is not needed, because the v5e-8's 8 × 16 GB holds the bf16 model.

  So: **bf16 LoRA, merge, quantise to Q4_K_M**. The evaluation compares tuned 4-bit with base 4-bit on the same
  llama.cpp server, so any quantisation loss is measured. A tuned model ships only if it beats its base on verified
  answers with no failure class worse (D-187).
- **Where:** the Kaggle TPU v5e-8 (20 hours available, owner) if the TPU smoke test passes; otherwise one rented bf16
  GPU of 48 GB or more (D-206).
  - `kg.sh tpupush NAME DATASET FILE` pushes a kernel with `--accelerator TpuV5E8`.
  - `tools/kaggle/tpu_smoke_kernel.py` loads the model in bf16 under SPMD, puts LoRA r=16 on every text linear
    layer, and shards each parameter on its first dimension divisible by 8. It trains 10 AdamW steps on 8 verified
    run-3 replies (dataset `tpusmoke-20261130`, private, made by `tpu_smoke_export.py`), on 4,096-token sequences
    with reply-only loss, and reports loss before and after, compile time, seconds per step and memory per chip.
  - The Gated DeltaNet layers run transformers' torch fallback (the fla kernels are GPU-only). Whether XLA compiles
    that fallback, and how fast it runs, is what the smoke test decides.
  - Candidate generation stays on GPUs: no TPU serving kernels for Gated DeltaNet.
- **Questions v2** (`build_questions.py`; FINETUNE-PLAN §3.1):
  - **Acts, Ordinances, Orders and constitutions only.** Rules, regulations, notifications and SROs gave service
    posts and form headings ("driver (BPS-04)", "Section Officers in S&GAD").
  - **ICT:** the corpus has no ICT jurisdiction of its own (ICT laws are federal), so ICT is drawn from federal laws
    whose title names Islamabad. ICT had 0 questions before; it now has 120.
  - **Each drafting pattern the policy teaches gets at least 7% of a place's questions** before the plain fill. The
    patterns are "subject to", "as may be prescribed", "means", "includes", "shall be deemed", "notwithstanding",
    "within N days/months/years", "not (be) less than", "may extend to" and "Provided that". They are read from the
    section's current words with its sub-sections and provisos.
  - **About 10% are deliberately open:** a heading that several laws of the place share, asked without its law, so
    that `missing_facts` and conditional branches are learnt from real packets.
  - **Headings nobody asks** are skipped: general rule-making powers, "not to invalidate" clauses, "amendment of …",
    headings that are posts or office lists, mostly-capital headings, and headings with an amendment marker left in.
  - **Titles are written as people write them:** the doubled leading "The" is removed, all-capital titles are put
    in title case (roman numerals and bracketed short forms stay in capitals), the portal's "Baln" is spelt out, and
    "(… website … dated …)" notes are dropped.
  - Result: **2,965 questions**: citizen 1,324, professional 1,010, open 294, lookup 278, punishment 59. By place:
    fed 1,200, Punjab 450, Sindh 450, KP 360, Balochistan 240, ICT 120, AJK 120, GB 25. Each pattern appears in
    202–526 questions; 82 seeds were excluded as near gold.
- **Tests:** `tests/test_finetune_pipeline.py`, now 8 cases. New: titles and headings read as a person asks; every
  pattern gets its quota even when it sits behind 100 plain sections; open questions only from shared headings.
- Where: docs/FINETUNE-PLAN.md; tools/finetune/build_questions.py; tools/kaggle/{tpu_smoke_kernel,tpu_smoke_export}.py,
  tools/kaggle/kg.sh (`tpupush`); tests/test_finetune_pipeline.py; CLAUDE.md (documents table).

### D-207 · 2026-11-30 · The writer's training-data pipeline: corpus questions, real packets, rejection sampling by the production checks
Area: L4 fine-tuning (D-187, D-206; docs/10) · Status: standing
- **Decision:** `tools/finetune/` builds the training data in four stages. Rejection sampling: only replies that pass
  every production check become examples (arXiv 2402.04315: more efficient and effective than RL for attributable
  text).
  1. **`build_questions.py`:** about 3,000 questions from released, current sections with a heading, a fixed md5
     sample spread by place (fed 40%, Punjab 15, Sindh 15, KP 12, Balochistan 8, ICT 4, AJK 4, GB 2).
     - Three forms: "What is the punishment for …?" from punishment/penalty headings; "What does the law / the
       <Act> say about …?"; and one in ten a section lookup.
     - **A section that is a gold unit of any golden case (sets 1–10, dev and test), lies inside one or contains
       one, is never a seed** (docs/10: training never sees the exam).
  2. **`build_prompts.py`:** each question through the real `retrieve()`, then the exact compiled prompt.
     Resumable. A question that abstains is recorded, not trained on. A packet holding Supreme Court text is refused
     (D-144).
  3. **`generate_candidates.py`:** K candidates per prompt through the production adapter: pinned model, inlined
     schema, thinking off, no tools. `propose()` gains a `temperature` for sampling; answers stay at 0.
  4. **`select_examples.py`:** every candidate graded by `tools/finetune/grading.py` (T0 with quotes located, the
     renderer against the database, T1, T4), the same path as a served answer. It writes:
     - `sft.jsonl`: the best verified reply per prompt, as chat messages;
     - `dpo.jsonl`: chosen against a failure, with its reason (the optional preference round);
     - `report.json`: yield rate and failure reasons.

     A lawyer spot-checks a sample of `sft.jsonl` before any training.
- **Tests:** `tests/test_finetune_pipeline.py`, 6 cases: gold exclusion inside, beside and above a unit; the three
  question forms; K candidates sampled and resumable; selection keeps the best verified reply and pairs it with a
  failure; no verified candidate, no example; Supreme Court text refused.
- **Where the stages run:** 1, 2 and 4 on the laptop (the database). Stage 3 needs the served writer: on the rented
  bf16 GPU (D-206), or on Kaggle's llama-server for a small pilot (60–184 s an answer on a T4).
- Where: tools/finetune/{__init__,grading,build_questions,build_prompts,generate_candidates,select_examples}.py,
  nizam/generation/draft.py (`temperature`); tests/test_finetune_pipeline.py. Data under <CORPUS_ROOT>/finetune/.

### D-206 · 2026-11-30 · The writer cannot be fine-tuned on Kaggle's T4s; training needs a bf16 GPU; inference on Kaggle works
Area: L4 fine-tuning (D-187; docs/05 §13) · Status: standing (measured)
- **Measured:** `qlorahf1` and `qlorahf2`, transformers 5.24.1 + PEFT 0.22.0 + bitsandbytes 0.50.2 nf4, fp16
  compute, Qwen/Qwen3.8-27B at commit 37561816e66b.
  - **It loads across both T4s** (`device_map="auto"`, `max_memory` 14/11 GiB). LoRA r=16 attaches to every
    language-model linear layer, the Gated DeltaNet projections included: 116,727,808 trainable.
  - **Its forward pass is numerically broken in fp16:** the loss on the reply tokens, before any training, was
    `[nan, nan, nan, 0.148, 0.099, nan, nan, nan]` for the 8 examples. The model is bf16-trained, and the T4 has no
    bf16. This is the "4-bit on DeltaNet" report's symptom, on this hardware.
  - **Memory:** even with logits kept for the reply only (run 1 had run out computing 248,320-wide logits for
    every prompt position), the first training step ran out of memory on cuda:1.
  - Unsloth's 22.3 GB 4-bit build would not split across the cards at all (D-204, D-205).
- **Decision:**
  - **Fine-tuning runs on a rented bf16-capable GPU** (Ampere or newer), one card of about 48 GB or more for QLoRA
    on the 27B. The card and its price are to choose, verified online when it is chosen; no price is assumed here.
  - **Inference for testing stays on Kaggle**, which works (D-203–D-205). But at 60–184 s per answer on a T4,
    generating the rejection-sampling training answers there is slow, so that generation also belongs on the
    rented GPU.
- **Why:** measured, not assumed. Two free runs settled what the sources disagreed about. The Unsloth claim of
  2× T4 QLoRA did not hold for this build, and fp16 on the T4 cannot carry this model's forward pass.
- Where: tools/kaggle/qlora_smoke_hf_kernel.py (logits for the reply only, the placement, the NaN record); this
  entry.

### D-205 · 2026-11-30 · Smoke run 3 under policy /3: 7 of 9 verified, 8 of 9 after a register fix; policy /4
Area: L4 (D-203, D-204; docs/05 §7, §8.1) · Status: standing
- **Measured (run 3, the same 9 real prompts, Qwen3.8-27B Q4_K_M, thinking off, policy /3, max_tokens 2,000):**
  - replies 453–1,139 tokens, 66–148 s on the T4; none truncated;
  - **7 of 9 verified; 40 of 41 claims pass**, against run 2's 0 of 9 under policy /2 and its checks;
  - the policy-/3 lessons held: no law named with its year, no `interpretation` block for a statute, no overlong
    reply.
- **The two failures, read:**
  - **A false positive of ours (fixed):** T4's register rule refused "notwithstanding the equality guarantee": the
    Constitution's guarantee, not a promised outcome.
    - "guarantee" is now refused only where it predicts an outcome ("conviction is guaranteed", "guarantees you
      will win").
    - The register tests keep five refusals and add two of the law's own uses.
  - **A genuine model error, rightly refused:** a claim quoted the words of PPC s.309 (waiver of qisas) under
    s.311's handle. Shown, it would have attributed one section's words to another. Policy /4 adds the lesson: the
    quoted words must be in the item whose handle is given.
- **Regrade of run 3 with the register fix: 8 of 9 verified, 41 of 41 claims pass.** The ninth is the miscited
  quote, refused.
- **Fine-tuning on Kaggle:** Unsloth's `Qwen3.8-27B-unsloth-bnb-4bit` (22.3 GB) would not load on 2× T4 in two
  runs. It placed the whole build on cuda:0, with `device_map="balanced"`, with `device_map="auto"` and both cards'
  `max_memory`, and with `offload_layers="auto"`. Run `qlorahf1` tries the standard stack (transformers + PEFT +
  bitsandbytes nf4 quantized on load, split across both GPUs) with a disk check first.
  - The 4-bit-on-DeltaNet question is still unanswered.
- **Verified is not legally correct:** these are the system's own checks. Support and legal correctness are
  measured on the lawyer-labelled set (D-201).
- Where: nizam/generation/t4.py (register), prompt.py (policy /4); tools/kaggle/qlora_smoke_hf_kernel.py;
  tests/test_generation_g2_t4.py, tests/test_generation_p1.py.

### D-204 · 2026-11-30 · The smoke test's first answers: three check fixes, three prompt lessons (policy /3)
Area: L4 (D-202, D-203; docs/05 §7) · Status: standing · Supersedes D-202's "T1 reads a quoting claim against its
quote"
- **Measured (run 2, Kaggle 2× T4):**
  - Qwen3.8-27B Q4_K_M under llama.cpp f6d944f6d5d3, thinking off (`--chat-template-kwargs`), served at about
    10 GB per card.
  - 9 real prompts of 11,898–22,737 tokens; replies 398–1,500 tokens, 60–184 s each. The T4 is not serving hardware.
  - **Graded through the real pipeline: 0 of 9 verified.**
- **What failed, read claim by claim** (`out-gensmoke2/graded.json`):
  - **Our checks, too strict (fixed):**
    1. **T1 against the quote alone** (D-202) rejected faithful claims. A provision states its force in a stem ("A
       landlord may seek eviction of the tenant if–") and its condition in a clause, and the model quoted the
       clause. "twenty-five years" sat outside the quoted words; so did Art. 25(2)'s "shall".
       **Now:** T1 reads the whole cited items; the quote proves the claim's anchor exists (T0).
    2. **The locator tripped on the record's markup:** "sub-section 2[(3)]" (an amendment marker) and
       "“fasad-fil-arz”" (curly quotes), which the model rightly left out. **Now:** `locate()` ignores amendment
       markers and quotation marks on both sides, and returns the record's own span.
    3. **A short quoted term** ('legal remuneration') was refused as a quotation. **Now:** a quotation is five or
       more quoted words; a defined term in quotes is how law is written about.

    **Regrade of the same replies with these fixes: 5 of 9 verified, 30 of 30 claims pass.**
  - **The model's own mistakes (policy /3 teaches them; fine-tuning trains them out):**
    - a law named with its year ("the Sindh Hindus Marriage Act, 2016");
    - an `interpretation` block used for a statute's own definition, twice (it is for judgment paragraphs only);
    - one reply past its 1,500-token limit.

    Policy /3 states all three. The claim limit is 8, one sentence each; `propose()` max_tokens is 2,000.
- **Corpus finding (open, not a defect of ours):** PPC s.302(b) reads "punished with death for imprisonment for life
  as ta'zir" in BOTH official copies held: Pakistan Code (doc 4441, page 106) and Punjab Code (doc 4458, page 103).
  The model wrote "death or imprisonment for life", departing from the printed text. The true reading needs a
  lawyer or the Gazette; the corpus stays as its sources print it.
- **QLoRA run 1 failed on placement, not on 4-bit:** Unsloth put the whole 22.3 GB build on cuda:0 (14.4 GB free).
  Run 2 passes both cards' memory (`device_map="auto"`, `max_memory`), and falls back to `offload_layers="auto"`.
- Where: nizam/generation/t0.py (`locate`, `_view`, quotation rule), t1.py, prompt.py (policy /3), draft.py;
  tools/kaggle/{gen_smoke_kernel,qlora_smoke_kernel,gen_smoke_grade}.py; tests/test_generation_p1.py,
  tests/test_generation_g0.py.

### D-203 · 2026-11-30 · The writer smoke test on Kaggle; thinking off by a fixed setting; the prompt shows only facts that bear on the law
Area: L4, GPU tooling (D-187, D-199, D-202; docs/05 §5) · Status: standing (results recorded when the kernels report)
- **Decision:** before fine-tuning, a free Kaggle smoke test answers three questions:
  - does Qwen3.8-27B serve on 2× T4 with our structured output;
  - how fast does it answer;
  - does 4-bit QLoRA train it without breaking (Unsloth says it fits 24 GB with no loss; a practitioner reports
    4-bit broken on its Gated DeltaNet layers).
- **Tools:**
  - `tools/kaggle/gen_smoke_export.py`: invented questions through the real `retrieve()`, giving the real packets and
    the exact compiled prompts. 9 prompts; the khula question abstained.
  - `gen_smoke_kernel.py`: builds llama.cpp's llama-server (CUDA sm_75, `GGML_CUDA_NO_VMM` because Kaggle's image
    has no linkable driver library) and serves `ggml-org/Qwen3.8-27B-GGUF` Q4_K_M (commit c1869413dece) across both
    T4s. It sends each prompt exactly as the adapter does, thinking off.
  - `qlora_smoke_kernel.py`: `unsloth/Qwen3.8-27B-unsloth-bnb-4bit` (commit 8aa5f05d26b7), LoRA r=16 on every
    linear layer. Loss before, 10 steps, loss after; peak memory per GPU; one generation after training.
  - `gen_smoke_grade.py` grades every reply locally through the real T0 (quotes located), the renderer against the
    database, T1 and T4.
  - `kg.sh smokepush`. The dataset `nizam-gensmoke-20261130` is confirmed private.
- **Adapter:** `OpenAICompatProvider(extra_body=…)`, a fixed per-deployment setting sent with every request.
  Qwen3.8's thinking is turned off with `{"chat_template_kwargs": {"enable_thinking": false}}`, per its model card.
  It refuses tools, tool_choice, functions, response_format, model, messages and stream (docs/05 §4.1).
- **Prompt (found by the export):** the compiled prompts were 52,000–106,000 characters. Per-item record facts
  (source sha256, url, ids, tracking fields) were 8,000–35,000 of them: noise for the model.
  - The prompt now shows only `MODEL_FACTS`: kind, year, place, status, currency, dates, and for judgments court,
    date and authority.
  - The packet still holds every fact for the record and the renderer.
  - Prompts are now 45,600–78,200 characters, mostly the evidence itself.
- **Tests:** `test_generation_p1.py` (the prompt carries no record-only fact; the packet keeps them);
  `test_generation_g2_provider.py` (thinking off by `extra_body`; no tool can be added). 153 generation tests pass.
- Where: tools/kaggle/{gen_smoke_export,gen_smoke_kernel,qlora_smoke_kernel,gen_smoke_grade}.py, tools/kaggle/kg.sh;
  nizam/generation/providers/openai_compat.py, nizam/generation/prompt.py (`MODEL_FACTS`).

### D-202 · 2026-11-30 · Prevention P1: quote first, then claim; the statute book's drafting rules in the policy
Area: L4 (docs/05 §3, §4.1, §6, §7; D-201) · Status: standing
- **Decision:** the writer is made to state only what its law says, before any check runs. There are three
  mechanisms, all in code, at no model cost.
  - **Quote first** (schema `nizam.draft/2`):
    - A support may carry `quote`, the exact words of the item the claim rests on.
    - Rule, qualification, conditional_application, procedure, interpretation and conflict claims must carry one
      (`QUOTE_REQUIRED`), of at least 3 words.
    - **T0 locates it in the cited item** (the same words in order, any whitespace between; case and punctuation
      count). A quote not in the item is an invented law, and the whole reply is refused (`SUPPORT_INVALID`).
    - The located span becomes the record's own quotation, and the renderer still refuses a cut word.
    - In the schema, `support` precedes `text`, so under constrained decoding the model commits to its evidence
      before it words the claim. This is attribute first, then generate (Slobodkin et al., ACL 2024). Post-hoc
      citation is often unfaithful to what the model used (arXiv 2412.18004, SIGIR 2025).
  - **T1 reads a quoting claim against its quote,** not the whole item: its "three years", its "shall", its "not"
    must be in the words it quoted.
  - **Policy `nizam.policy/2`:**
    - "Your own knowledge of the law is not evidence": detectors and writers let prior legal knowledge override the
      text (arXiv 2610.10971).
    - The drafting rules below, each measured in the released statute book on 30 Nov (count of current provision
      texts of 1,139,517):

      | pattern | count | rule given |
      |---|---|---|
      | "subject to" | 35,890 | it yields: conflict block when both are in the answer |
      | "as may be prescribed" | 25,681 | the detail is in rules; say so if they are not an item |
      | "means" / "includes" | 17,292 / 7,331 | never "only" for "includes" |
      | "shall be deemed" | 15,089 | "is treated as" |
      | "notwithstanding" | 14,091 | it prevails |
      | "within N days/months" | 12,577 | exact, tagged deadline |
      | "not less than" | 9,377 | keep the minimum |
      | "may extend to" | 8,876 | "up to", a maximum |
      | "Provided that" | 8,723 | a qualification, never dropped |
      | previous sanction / consent | 5,561 | state the permission |
      | "either description" / "or with fine, or with both" | 1,422 / 1,280 | keep all three penalties |
      | "Explanation" | 824 | keep its effect |

    - A worked example built from the stored text of PPC s.161. It passes T0 and T1 itself (tested), so the model
      is shown a reply the system accepts.
- **Why:** D-201 puts prevention first. A model that must copy the law's words before writing cannot cite words the
  law does not hold, and code proves it. The drafting rules cover the patterns where a correct paraphrase most often
  goes wrong.
- **Tests:** `tests/test_generation_p1.py`, 13 cases:
  - the policy's example passes T0 and T1;
  - support is generated before text;
  - quotes are located across line breaks, never across words or case;
  - an invented or too-short quote refuses the reply;
  - four block kinds must quote, and a short answer need not;
  - T1 against the quote rejects "three years" when the quote does not hold it;
  - the policy states the rules.

  The database test refuses an invented quotation on real law. The G0–G2 fixtures now quote, as a real reply must.
- **Measured later:** how often the writer's quotes are found and its claims pass, on the bake-off with the served
  Qwen3.8-27B.
- Where: nizam/generation/contracts.py (`quote`, `QUOTE_REQUIRED`, `MIN_QUOTE_WORDS`, field order), t0.py
  (`locate`), draft.py, t1.py, prompt.py (policy /2, `EXAMPLE_ITEM`, `EXAMPLE_REPLY`); tests/test_generation_p1.py and
  the updated G0–G2 tests.

### D-201 · 2026-11-30 · Four models, checks up to T1, no claim-checking model for now; prevention first
Area: L4 (docs/05 §7, §8.3, §12; D-196, D-199, D-200) · Status: owner decision (30 Nov) · Supersedes in part D-200 · Its writer choice superseded by D-278
(mDeBERTa's back-translation check) and D-199 (mDeBERTa on the GPU)
- **Decision (owner):**
  - **Approved:** Qwen3-Embedding-8B, Qwen3-Reranker-8B, Qwen/Qwen3.8-27B (writer), tencent/Hy-MT3-7B (Urdu
    helper).
  - **The checks run up to T1:** T0, the renderer (citations from records, drift, exact quotes) and T1. T4's code
    rules also stay: the register guard and the whole-answer veto, which are not a model.
  - **No claim-checking model for now.** mDeBERTa (T2) is off by default (`NIZAM_T2=off`) and kept, not deleted.
  - The effort goes into **prevention**: the writer is made to produce only claims its law supports, through
    researched prompt rules, evidence packaging, grounding techniques and legal drafting conventions, read against
    the corpus and the codebase.
  - Once the 7B and the 27B are running and measured, the owner chooses whether a checker is needed, and which one.
    It is added only if the measurement shows claims T0–T1 miss.
- **Consequences, recorded so they are not lost:**
  - docs/05's release bars still stand (claim support ≥ 0.97). With no automatic support check, the bake-off
    measures support by human labels on the oracle-context set before anything ships.
  - Urdu: with no back-translation check, an Urdu rendering is shown beside its English claim and labelled a machine
    translation, until a check exists. Enacted text stays verbatim English (docs/05 §8.3).
- **Code:** `generate()` runs T2 only when `NIZAM_T2=on` or `t2_check=True`. The record's pipeline says
  `t2_mode: off (D-201)`, and replay follows it.
  - `tests/test_generation_g2_t4.py`: the default skips T2 and records that it did.
- Where: nizam/generation/generate.py; tests/test_generation_g2_t4.py.

### D-200 · 2026-11-30 · An Urdu helper beside the writer (Hy-MT3-7B), the writer answers in English, T3 waits
Area: L4 model selection and bilingual rendering (docs/05 §8.3, §7 T3, §13 G3; D-187, D-196, D-199) · Status: owner
direction (30 Nov); the model is recommended, and the bake-off and native review decide · Superseded in part by D-201
(no back-translation check by mDeBERTa for now); superseded in part by D-215 (Hy-MT3-7B withdrawn as the helper)
- **Decision (owner, 30 Nov):** an ~8B quantised model supports Qwen3.8-27B in Urdu. Recommended: `tencent/Hy-MT3-7B`
  (commit 769b1a2c00af), a translation specialist.
  - **The writer works in English**, its strongest language. Hy-MT3-7B does three things:
    - turns an Urdu (or Roman Urdu) question into English for the writer, keeping the original;
    - renders each verified English claim into Urdu, with the legal glossary as fixed terms (the D-105 alias
      table: طلاق, ضمانت, قتل عمد …);
    - translates that Urdu back to English.
  - **mDeBERTa (D-196)** then requires the back-translation and the English claim to entail each other both ways. A
    claim whose Urdu fails is shown in English, marked "Urdu not available", never in an unchecked Urdu. Enacted
    text stays verbatim English, and Urdu is labelled explanation (docs/05 §8.3).
  - **The writer is not its own T2.** A model checking its own claims tends to agree with itself (docs/05 cites
    Huang et al., ICLR 2024); mDeBERTa stays T2.
  - **The T3 LLM checker is deferred** to G3, as docs/05 §13 places it. It is added for high-risk claims only, if
    the bake-off shows errors that T0–T2 miss.
- **Why Hy-MT3-7B** (verified 30 Nov):
  - **Hugging Face API:** Apache-2.0, 7.5B, Urdu tagged, released 17 Nov 2026, with official FP8 and GGUF builds.
    Urdu is one of the 33 core languages it has carried since Hy-MT2, not one of the 69 added in Hy-MT3.
  - **Its paper** (arXiv 2611.27673, Tencent's own figures; 33-language FLORES-200 averages, no Urdu-only figure),
    non-thinking:

    | model | EN↔33 languages | low-resource↔EN | Legal domain |
    |---|---|---|---|
    | Hy-MT3-7B | 93.64 | 90.35 | 91.69 |
    | Gemma-4-31B | 93.23 | 85.82 | 87.88 |
    | Index-Translate-9B (Apache-2.0; Urdu not tagged) | 92.49 | 87.95 | 88.05 |
    | Gemma-4-E4B (8B) | 88.29 | 68.42 | 84.77 |
    | Qwen3.8-27B (non-thinking) | 85.44 | 78.78 | 88.18 |

    Qwen3.8-27B in the mode we use translates markedly worse, which is the measured reason for the helper.
  - **UrduMMLU** (understanding, not translation; ≤ 25B): Gemma-2-9B-IT 55.28, Ministral-3-8B 54.77, Qwen3-8B 50.97.
    The Urdu-targeted Qalb-1.0-8B and Alif-1.0-8B score 34.8 and 34.7, so they are not candidates.
  - **The CPU fallback** can use `tencent/Hy-MT3-1.8B` (Apache-2.0, 1.8B, Urdu tagged).
- **Fit (arithmetic, to measure):** Qwen3.8 ≈ 17 GB at Q4, Hy-MT3-7B ≈ 4.5 GB, the two 8B retrieval models ≈ 10 GB,
  mDeBERTa ≈ 0.6 GB. About 32 GB plus working memory, so one 48 GB card, with room for a T3 checker later.
- **Open:**
  - Urdu quality on legal text: a native Urdu reviewer reads a sample of the bake-off's renderings. It is vendor
    data so far, and the model is two weeks old.
  - Roman Urdu input to Hy-MT3: Roman Urdu is not a language code it lists, so it is to be tested.
  - Whether Gemma-4-31B writing Urdu directly beats the translate path: the bake-off measures both.
- Where: this entry.

### D-199 · 2026-11-30 · Qwen3.8-27B is a co-finalist writer; it runs with thinking off; mDeBERTa's GPU role is earned
Area: L4 model selection (D-198, D-196; docs/05 §4.1, §5) · Status: standing; the bake-off decides · Supersedes
D-198's order
- **Decision:** the writer bake-off has two finalists of equal standing:
  - `google/gemma-4-31B-it`, paired with checker `Qwen/Qwen3-14B`;
  - `Qwen/Qwen3.8-27B` (commit 37561816e66b), paired with checker `google/gemma-4-12B-it`.

  The checker is always from the other family. Qwen3.8 is served with **thinking off** (non-thinking mode, per
  request): docs/05 §4.1 asks for claims, never chain-of-thought, and the latency budget cannot carry it.
- **Why (verified 30 Nov):**
  - **Its own model card** (Hugging Face, commit 37561816e66b):
    - Apache-2.0, 27.8B dense, with a vision encoder.
    - A hybrid of 48 linear-attention and 16 full-attention layers, so the per-token cache grows on 16 layers only,
      cheap for long packets.
    - 262,144 tokens native, extendable to 1M with YaRN. Official FP8 weights. vLLM and SGLang.
    - Thinking is on by default and can be turned off per request.
    - Against Qwen3.6-27B: IFBench (instruction following) 79.5 vs 69.1, CoWorkBench (long office tasks including
      law) 70.7 vs 61.0, HLE 30.8 vs 24.0, GPQA 89.2 vs 87.8. It reports no multilingual benchmark and does not
      mention Urdu.
  - **Languages:** the Qwen3.5 family's official announcement and card raise coverage to 201 languages and dialects.
    That Qwen3.8, built on Qwen3.5, keeps it is stated only by a third-party site. No source names Urdu.
  - **Urdu:** Qwen3.8 is not yet on UrduMMLU. Its predecessor Qwen3.6-27B scores 69.22, Urdu-prompt humanities
    55.71, against Gemma-4-31B's 76.38 and 63.25.
  - **Head to head:**
    - Translation is near-tied (Hy-MT3, arXiv 2611.27673: Gemma 79.81, Qwen3.8 79.52).
    - A small mechanical multilingual test passed Gemma 14 of 18 and Qwen3.8 13 of 18 (kingy.ai, not
      native-reviewed).
  - **Known problems** (HF discussions 97 and 103, Hacker News, Simon Willison via codersera, cruciblemark):
    - Thinking defaults to the highest effort and uses 5–10× the reasoning tokens of comparable models.
    - Some complex tasks loop for 20–30 minutes.
    - Some reports find hallucination inside the reasoning.

    These are thinking-mode problems, which we do not use. Its non-thinking quality is unpublished, so the
    bake-off measures it.
  - **Size:** Q4 ≈ 17 GB, reported.
- **So:** Qwen3.8 is likely the stronger instruction-follower (the format discipline our T0 enforces), and Gemma is
  the stronger in Urdu (the equity claim). Only our own test, in non-thinking mode, decides between them.
- **mDeBERTa (D-196):** the CPU fallback's T2 always. On the GPU it stays only if the bake-off shows it catches
  failures the LLM checker misses (a cheap first filter, milliseconds on a GPU). Otherwise it is dropped from the GPU.
- Where: this entry; D-198 marked.

### D-198 · 2026-11-30 · The writer and the checker: recommended candidates (Gemma-4-31B-it writes, Qwen3-14B checks)
Area: L4 model selection (D-187; docs/05 §5, §7 T2/T3, §12.3) · Status: recommended; the bake-off decides ·
Superseded in part by D-199 (Qwen3.8-27B is a co-finalist, not the fallback)
- **Decision (owner asked for a recommendation, 30 Nov):** these candidates enter the bake-off, in this order.
  - **Writer:** `google/gemma-4-31B-it`.
  - **Checker** (T2 on the GPU for every claim, and T3 attacking risky ones), from a different family:
    `Qwen/Qwen3-14B`.
  - **Fallback pair** if Gemma loses our own test: `Qwen/Qwen3.8-27B` writes and `google/gemma-4-12B-it` checks.
    The families still differ.
  - mDeBERTa (D-196) stays the CPU fallback's T2, and stays the GPU's T2 unless the checker beats it on the
    lawyer-labelled set.
- **Verified 30 Nov** (Hugging Face API: licence, size, context, commit; and the UrduMMLU leaderboard, MBZUAI,
  mbzuai-nlp.github.io/UrduMMLU, zero-shot accuracy %):

  | model | licence | params | context | commit | UrduMMLU overall / Humanities (Urdu prompt) |
  |---|---|---|---|---|---|
  | google/gemma-4-31B-it | Apache-2.0 | 31.3B dense | 262,144 | 842da3794eaa | 76.38 / 63.25, best open model ≤ 35B |
  | Qwen/Qwen3.8-27B (Aug 2026) | Apache-2.0 | 27.8B | 262,144 | 37561816e66b | not yet listed |
  | Qwen/Qwen3.6-27B | Apache-2.0 | 27.8B | — | — | 69.22 / 55.71 |
  | google/gemma-4-12B-it | Apache-2.0 | 12.0B | — | — | not listed |
  | Qwen/Qwen3-14B | Apache-2.0 | 14.8B | 40,960 | 40c069824f42 | not listed (Qwen3-8B about 50) |
  | mistralai/Ministral-3-14B-Instruct-2512 | Apache-2.0 | 13.9B | 262,144 | d5c22c88d8d8 | the 8B is 54.77; Urdu is not in its 11 listed languages |

  - Gemma 4 is described as trained on over 140 languages (Google's model card; vLLM's Gemma 4 announcement), but
    no listing names Urdu. The Urdu evidence is UrduMMLU's measurement.
  - Olmo-3.1-32B lists English only. Mistral-Small-3.x-24B does not list Urdu.
- **Why:**
  - Urdu is the product's equity claim (docs/10 bilingual parity), and Gemma-4-31B leads open models of this size on
    Urdu humanities, the subjects nearest to legal language.
  - Apache-2.0 allows a commercial product and fine-tuning.
  - 262k context holds a 50,000-character packet with room to spare.
  - The checker must not share the writer's blind spots, so it comes from another family (docs/05 §12.3:
    independent verifier).
  - Ministral is not preferred because it does not list Urdu.
- **Fit (arithmetic, to measure):** at 4-bit, Gemma 31.3B ≈ 16–17 GB, Qwen3-14B ≈ 8 GB, the two 8B retrieval models
  ≈ 5 GB each, mDeBERTa fp16 ≈ 0.6 GB. About 35 GB plus working memory, so one 48 GB card.
- **Note on Urdu answers:** docs/05 §8.3 makes Urdu and English two renderings of the same proposition ids. So the
  checker verifies the proposition against the law, and a bilingual-equivalence check covers the Urdu rendering.
  The 7–14B checkers' weaker Urdu (≈50–55 on UrduMMLU) matters less there than it would for the writer.
- **Open (the bake-off, G2's exit):** writers {Gemma-4-31B-it, Qwen3.8-27B, Qwen3.6-27B} and checkers {Qwen3-14B,
  Gemma-4-12B-it, Ministral-3-14B} on the oracle-context set. Measured: support, Urdu parity, register, latency on
  the serving GPU. Then QLoRA on the winner, which ships only if it beats its own base (D-187). Each model is pinned
  to a full commit when served.
- Where: this entry.

### D-197 · 2026-11-29 · G2c: T4 (register, whole-answer veto, escalation) and generate(), the full pipeline
Area: L4 (docs/05 §3.1, §7 T4, §8.1, §8.2, §11; INV-2, INV-3) · Status: standing
- **Decision:**
  - **`nizam/generation/t4.py`:**
    - **`register()`** rejects a claim that tells the user what to do ("you should / must / need to"),
      recommends ("I / we recommend, advise, suggest"), or predicts an outcome ("you will win", "will certainly",
      "guaranteed"). The reason is `T4_REGISTER`; the register is "the law provides" (docs/05 §8.1).
    - **`gate()`**, the answer-level veto, after every tier. The result is `ANSWER_INCOMPLETE_AFTER_VERIFICATION`
      with its reasons unless all of these hold:
      - a verified `short_answer` claim and a verified `rule` claim remain;
      - no `qualification` claim was rejected (dropping a proviso misleads);
      - a statutory conflict between two units the answer cites is disclosed in a verified `conflict` block.

      Background blocks (interpretation, conditional_application, procedure, coverage_limit) may lose claims; the
      dropped claims are listed with their reasons.
    - **`VerifiedAnswer`** (docs/05 §3.1, as built) holds:
      - the scope, repeated from the packet and never the model's;
      - the verified blocks only;
      - the records' citations for the handles they cite;
      - the missing-fact questions and the conflicts;
      - the escalation reasons, and the disclaimer id `nizam.disclaimer/1` (counsel-approved text, rendered by L7,
        never model-authored).
    - **Escalation (§8.2):** a verified claim tagged liberty, deadline, custody, eviction, family_status or
      irreversible_transfer, or a question about arrest, bail, custody, eviction, a deadline or violence (English,
      Roman Urdu, Urdu), sets the reasons. The referral routes are maintained data, rendered by L6/L7, never
      generated.
  - **`nizam/generation/generate.py: generate()`** runs propose (T0) → render → T1 → T2 → T4 register → T4 gate.
    - A non-anonymous request is recorded on every outcome, sealed with the pipeline it ran (T2's model key, T4,
      the outcome). An anonymous request is never recorded.
    - `record.replay()` follows the recorded pipeline (T2 with the same model key, else a `t2_model` mismatch;
      then T4).
- **Why:** docs/05 §7, "claim pass is necessary but not sufficient"; §8, the information boundary and escalation.
  This closes G2's code.
- **G2's exit gate is NOT yet met.** It needs:
  - the D-187 model served and chosen;
  - the oracle-context set (lawyer-labelled) for faithfulness, Urdu parity and register;
  - T2's recalibration on those labels.
- **Tests:** `tests/test_generation_g2_t4.py`, 15 cases:
  - five advice or prediction phrasings refused, three of the law's own phrasings kept;
  - a verified answer holds only verified claims with record citations;
  - no short answer → incomplete; a rejected qualification → incomplete; an undisclosed conflict → incomplete;
  - liberty escalation by tag and by question;
  - generate() for an anonymous request records nothing, and a failure passes through;
  - a generated run is recorded and replays exactly through render, T1, T2 and T4.
- Where: nizam/generation/t4.py, nizam/generation/generate.py, nizam/generation/record.py (`replay` follows the
  pipeline); tests/test_generation_g2_t4.py.

### D-196 · 2026-11-29 · G2b: T2, a multilingual NLI model checks each claim's support; served in fp32
Area: L4 verification, shared inference (docs/05 §7 T2; D-098 precedent; INV-2) · Status: standing (calibration
provisional) · Superseded in part by D-215 (ModernBERT-large-zeroshot is the checker if T2 returns)
- **Decision:** T2 is `MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7`, pinned at
  `b5113eb38ab63efdd7f280f8c144ea8b13f978ce`, served on the CPU in **fp32**.
  - Verified 29 Nov from the Hugging Face API: MIT licence, Urdu in its XNLI table, labels entailment / neutral /
    contradiction, 512 tokens.
  - Chosen because a 2025 study found a small XLM-R checker beat 7–12B LLM judges at multilingual claim verification
    (Shcharbakova et al., arXiv 2507.20700).
  - **`nizam/inference/nli.py: OnnxNLI`** uses onnxruntime, tokenizers and numpy (no torch). It refuses a bundle
    whose files do not hash to `nli.json`'s recorded sha256, or whose labels are out of order.
  - **`tools/nli_bundle.py`** fetches every file from the pinned commit and records its sha256.
  - **`nizam/generation/t2.py: apply()`** cuts each cited text into windows that fit the model with the claim (line
    ends first, overlapping by a line), and scores each window as premise against the claim.
    - A claim passes iff some window's entailment ≥ τ.
    - Otherwise `T2_CONTRADICTED` (contradiction ≥ 0.5; this only chooses the reason) or `T2_NOT_SUPPORTED`.
    - The best scores are kept in the verdict.
    - No calibration for the loaded model@revision@precision → every claim `T2_UNCALIBRATED`: an uncalibrated
      check passes nothing (INV-2).
- **int8 failed, so fp32 is served:**
  - The repository's own int8 graph scored a sentence against itself at entailment .515, where fp32 gives .942,
    and agreed with fp32 on 64% of 200 corpus pairs.
  - Three int8 graphs of our own (`tools/nli_quantize.py`: MatMul per channel, per tensor, feed-forward only, the
    embeddings left fp32) all collapsed to near-even scores.
  - fp32 costs 224–230 ms per pair on the laptop's 4 threads. An answer of ~5 claims × ~2 windows is ~2.3 s of T2
    on the CPU, which is over docs/05's p95 4 s together with retrieval and generation.
  - The repository's int8 graph is kept as `model-repo-int8.onnx`, never served. `onnx` is declared as the `export`
    extra (tooling only).
- **Measured provisionally** (`evals/t2_synthetic.py`): no lawyer-labelled claim set exists, so pairs are built from
  300 released provisions.
  - Supported: a sentence as written, and the same after "The provision states that".
  - Unsupported: a number changed, a negation inserted, a sentence of an unrelated law.
  - Split 2:1 by provision: τ = 0.3894 is calibrated on dev for 0.95 precision; test scored once.
  - Results (`evals/results/t2-synthetic-model-fp32-2026-11-29.json`; the repository int8 run is
    `t2-synthetic-2026-11-29.json`):

    | test (361 pairs) | passed |
    |---|---|
    | precision / support recall | .979 / .864 |
    | copied sentence | 59 of 81 |
    | framed sentence | 81 of 81 |
    | number changed | 0 of 42 |
    | negation inserted | 0 of 76 |
    | unrelated law | 3 of 81 |

  - **These pairs are easier than a model's paraphrases,** and τ is marked PROVISIONAL in
    `t2_calibration.json`. The oracle-context set (lawyer-labelled, docs/05 §12.1) recalibrates it before G2's
    exit.
  - A long sentence scored against an exact copy of itself is sometimes not entailed (22 of 81), while the framed
    copy is (81 of 81). The model's behaviour on verbatim copies is to look at; real claims are paraphrases.
- **Open:**
  - Speed: static int8 with calibration data, run on Kaggle; or the smaller multilingual MiniLM, measured; or T2 on
    the GPU host.
  - Urdu parity is measured on lawyer-labelled pairs (docs/05 §8.3); the synthetic set is English.
  - Citation necessity (docs/05 T2: "each citation also tested for necessity").
- **Tests:**
  - `tests/test_generation_g2_t2.py` (fake model): windows fit, cut at lines and overlap; support passes;
    contradicted and unsupported claims rejected with their codes; uncalibrated passes nothing; a claim already
    rejected is not scored.
  - `tests/test_generation_g2_t2_model.py` (the real model; skipped without the bundle): on s.161 a paraphrase
    passes, an inserted "not" is contradicted, an unrelated claim is rejected.
- Where: nizam/inference/nli.py, nizam/generation/t2.py, nizam/generation/t2_calibration.json; tools/nli_bundle.py,
  tools/nli_quantize.py; evals/t2_synthetic.py; tests/test_generation_g2_t2.py, tests/test_generation_g2_t2_model.py;
  pyproject.toml (`export` extra); bundle at <CORPUS_ROOT>/models/nli.

### D-195 · 2026-11-29 · G2a: the self-hosted generator's adapter, OpenAI-compatible and pinned
Area: L4 provider port (docs/05 §5, §4.1; D-187; ADR-2) · Status: standing
- **Decision:** `nizam/generation/providers/openai_compat.py: OpenAICompatProvider(base_url, model)`, the D-187
  model's adapter. It speaks the OpenAI-compatible chat-completions API that vLLM and llama.cpp's llama-server both
  serve, in plain HTTP (httpx). No vendor SDK is imported (.importlinter provider-port).
  - **One request:** messages plus `response_format: {type: json_schema, json_schema: {name, schema, strict}}`. No
    tools, functions or other fields (docs/05 §4.1).
    - The schema's `$ref`s are inlined: llama.cpp converts only a subset of JSON Schema to its grammar.
    - Decoding to the schema is an aid, never trust: T0 validates every reply (a well-formed but wrong reply is
      `SCHEMA_INVALID`).
  - **Pinned model:**
    - The model id is mandatory.
    - `GET /v1/models` must list exactly that id (checked once per provider), and every reply's `model` must equal
      it.
    - A request for another snapshot is refused. A different or "latest" model is `MODEL_NOT_PINNED`, never a
      silent swap (docs/05 §5).
  - **Typed outcomes, no retry:**
    - timeout, transport error, HTTP 5xx or 429, a refused request (4xx), an unreadable reply, or an attempted tool
      call → `PROVIDER_UNAVAILABLE`;
    - `length` → `TRUNCATED`;
    - a refusal or content filter → `PROVIDER_REFUSAL`.
- **Verified 29 Nov** (not recalled):
  - vLLM's OpenAI-compatible server supports `response_format` with `json_schema` by default; the older
    `guided_json` was removed in v0.12.0 (docs.vllm.ai, structured outputs).
  - llama-server converts the schema to a grammar per request and supports a subset of JSON Schema
    (ggml-org/llama.cpp issue 11847; the chat-completions API reference).

  The serving engine and the model are still to choose. The adapter fits both engines.
- **Tests:** `tests/test_generation_g2_provider.py`, 15 cases on httpx's mock transport:
  - the good path, and a body of messages and an inlined schema only;
  - model pinning three ways; length, refusal, tool call;
  - 500, 429, 400, timeout, connect error;
  - a schema-conforming but wrong reply refused by T0;
  - the model list read once.
- Where: nizam/generation/providers/openai_compat.py; tests/test_generation_g2_provider.py; pyproject.toml
  (`generation` extra: httpx).

### D-194 · 2026-11-29 · G1c: the INV-3 generation record, append-only and sealed, with exact replay
Area: L4 generation, L2 storage, security (docs/05 §1.1, §10, §10.1; docs/11; INV-3) · Status: standing
- **Decision:** migrations 0151–0152 and `nizam/generation/record.py` + `nizam/storage/generation_record.py`.
  - **Tables:**
    - `prompt_artifact`: the full prompt and schema, by sha256.
    - `generation_run`: request, scope, the user's question, the whole packet with texts, the retrieval decision
      with scores, the outcome or failure code, the pipeline versions, and `record_sha256` sealing it all.
    - `provider_completion`: the raw reply.
    - `answer_claim`: each claim with its status.
    - `answer_claim_evidence`: handle, role, node, pinned versions, span.
    - `verification_result`: every verdict in order.

    docs/SCHEMA.md has the table.
  - **Anonymous:** `build()` raises `PermissionError` for an anonymous request, so nothing is written. L6's anonymous
    container binds no recorder.
  - **Security:**
    - Row-level security is forced with no policy: deny by default until L6's identity.
    - A trigger refuses every UPDATE, and refuses DELETE unless the transaction sets `nzq.erasure = 'approved'`.
    - No foreign key into the corpus: a stored answer outlives a prune of retired revisions. 0152 indexes the run's
      prompt key (the D-183 lesson).
  - **Replay** (`replay(request_id)`) returns the STORED reply, never a new one (docs/05 §1.1).
    - It rebuilds the packet and the prompt from the store and proves both digests.
    - It runs the reply back through T0, the renderer and T1, and compares claims and verdicts field by field.
    - A replay whose reads differ (a version since retired) reports the mismatch.
- **Why:** INV-3 (every answer replayable). docs/05 §13 G1's exit gate is "persisted replay 100%".
- **Tests:**
  - `tests/test_generation_g1_record.py`: anonymous refused; every claim, relation and verdict held; the seal is
    deterministic and breaks on any change; a stored packet keeps its digest; record → read → exact replay; a
    drifted replay reported; UPDATE and DELETE refused; RLS forced.
  - `tests/test_generation_g0_db.py`: a real retrieved packet rendered against the live database, recorded and
    replayed exactly.
  - Tests erase their own rows through the erasure setting, and leave none.
- **Found:** 0149 and 0150 were applied to the database by hand on 28–29 Nov but not recorded in `schema_migration`.
  The runner recorded them on 29 Nov; both are idempotent.
- **Open:**
  - The prune workflow (D-024) must keep the versions stored answers cite.
  - `answer_artifact`, `answer_dependency` and invalidation come with verified answers (G2–G4).
- Where: infra/postgres/migrations/0151_generation_record.sql, 0152_generation_run_prompt_index.sql;
  nizam/generation/record.py, nizam/generation/packet.py (`to_record`, `from_record`),
  nizam/storage/generation_record.py; tests/test_generation_g1_record.py; docs/SCHEMA.md.

### D-193 · 2026-11-29 · G1b: T1, a claim's numbers, modality, negation and place against its sources' words
Area: L4 verification (docs/05 §7 T1) · Status: standing
- **Decision:** `nizam/generation/t1.py: apply(rendered, packet)` checks each rendered claim against the texts of the
  items it cites. Amendment footnotes are not sources: they print the values a law replaced. A failure rejects the
  claim with a deterministic reason.
  - **`T1_QUANTITY`:** every number, duration, amount or fraction the claim states is in a cited text. Digits and
    words are both read ("three years" = "3 years", "one lakh rupees", "one-third", "25 per cent"), and the unit must
    agree. A bare "one" is English ("no one"), not a quantity.
  - **`T1_MODALITY`:** a duty (shall, must, is required to) needs a duty in the source, and a permission (may, can,
    is entitled to) needs a permission. "shall" never becomes "may", nor "may" "shall".
  - **`T1_NEGATION`:** a negated claim needs a negation in its source, or the statute's exclusion wording (other
    than, except, unless, save, notwithstanding).
  - **`T1_PLACE`:** a claim naming a province or territory cites that place's law, or the packet is scoped to it.
  - Every verdict is kept (`RenderedDraft.verdicts`: claim, tier, pass or reject, reason). The renderer's verdicts
    come first.
- **Why:** docs/05 §7 T1, "numbers, dates, durations and amounts; negation; shall/may". Dates are already
  forbidden in claim text (T0), and identity, version and as_of are proved by the renderer (D-192). Whether a claim
  is supported is T2's (multilingual NLI) and T3's.
- **Tests:** `tests/test_generation_g1_t1.py`, 23 cases: quantities in digits and words; a wrong figure or unit;
  shall↔may both ways; negation with and without a source negation; exclusion wording; a province outside scope;
  apply() rejecting only the failing claim.
- **Open:** T1's false-rejection rate on real model claims is measured when a model writes them (G2, on the
  oracle-context set). The rules are deliberately conservative: a wrongly rejected claim is dropped, never shipped.
- Where: nizam/generation/t1.py, nizam/generation/render.py (`verdicts`); tests/test_generation_g1_t1.py.

### D-192 · 2026-11-29 · G1a: the database renderer (citations from records, exact quotations, drift is a defect)
Area: L4 generation (docs/05 §6, §11, §13 G1; INV-1, INV-5) · Status: standing
- **Decision:** `nizam/generation/render.py: render(draft, packet, reader) -> RenderedDraft`. For every handle a
  draft uses, the record is re-read through L2 and must prove it is the evidence the model read:
  - **Provision:** every version the packet pinned is still law at the packet's date and place
    (`EvidenceSession.live_versions`, read through operative_provision). Versions are immutable, so the same version
    means the same words.
  - **Judgment paragraph:** still released (`v_release_judgment_paragraph`), and its shown text (withheld names
    replaced, D-131) equal to the packet's. The official source link is read from `judgment_source`
    (`JudgmentRead.source_urls`).
  - A handle that fails is a **drift**. Every claim citing it is rejected (`CITATION_DRIFT`) and the drift is listed
    in `defects` for the alert (docs/05 §11). Which rejected claims are material is T4's (G2). Nothing is repaired.
  - A **quotation** is `item.text[start:end]`, the span the model asked for. A span starting or ending inside a word
    is rejected (`QUOTE_SPLITS_A_WORD`).
  - A `ResolvedCitation` carries handle, kind, node id, the record's label and heading, unit or judgment, as_of and
    territory, pinned versions, source url, sha256 and pages, and the law's facts.
  - `PacketItem` gains `node_ids` (aligned with `version_ids`) and `source`. The digest covers both.
- **Why:** docs/05 §6, "the database, not the model, names the law", and G1's exit gate, "citation and quote
  exactness 1.00".
- **Tests:** `tests/test_generation_g1_render.py`, 9 cases: exact slices, a provision no longer law, a changed or
  withdrawn paragraph, word-cutting spans, a draft from another packet, one read for all pinned versions.

  The database test renders a real packet. Its quotation, with assembly's line labels removed, is a run of the
  law's own words, re-read from operative_provision independently of the packet; the versions are the pinned ones.
- **Next:** G1b (T1: numbers and durations, shall/may, negation), then G1c (INV-3 persistence and replay).
- Where: nizam/generation/render.py, nizam/generation/packet.py; nizam/storage/evidence_read.py (`live_versions`),
  nizam/storage/judgment_read.py (`source_urls`); tests/test_generation_g1_render.py, tests/test_generation_g0_db.py.

### D-191 · 2026-11-29 · A question that is only a citation passes on its resolution, not on how it is written
Area: L3 gate (docs/04 Stage 0, §8; INV-2; D-097, D-106, D-175) · Status: standing (owner agreed, 29 Nov)
- **Decision:** `gate.exact_citation()` adds one rule to `gate()`, applied when the calibrated p is below τ. The
  question passes, with the bundle, when all of these hold:
  - it holds a citation and no content word beyond it (frame words, Roman Urdu frame words and the lookup words
    "say / text / provide / mean / section / article" are allowed);
  - every citation resolved, with no alternates and nothing unresolved;
  - the bundle holds exactly one unit per citation, from the citation path.

  The gate records `rule: exact_citation`, the units, and the model's p (INV-3); confidence is 1.0. Anything else (a
  further content word, a provincial copy beside the federal one, no law named, two units for one citation) goes
  to the calibrated gate as before. This is not a lowered threshold: docs/04 Stage 0 makes a citation a direct
  fetch ("100% precision, no model involved"). The decision is the resolution's.
- **Why:** on the CPU, "s.302 PPC" abstained (p .645) while "section 302 Pakistan Penal Code" passed (.961). The
  reranker scores a pair, and a bare citation gives it almost no words, so its score swung with phrasing:
  "s.161 PPC" passed, "section 161 PPC" did not. How a citation is written must not decide whether it is served.
- **Measured:** no golden question is a bare citation (dev: 0 cases, `evals/exact_citation_eval.py`). So
  `evals/exact_citation_probe.py` builds 160 lookups from the corpus: 8 units of each of 5 codes, 4 phrasings each.
  Results in `evals/results/exact-citation-probe-2026-11-29.json`:

  | | lookups | passed before | passed now | by the rule | wrong |
  |---|---|---|---|---|---|
  | PPC | 32 | 7 | 32 | 25 | 0 |
  | CrPC | 32 | 7 | 32 | 25 | 0 |
  | CPC | 32 | 8 | 32 | 24 | 0 |
  | QSO | 32 | 0 | 0 | 0 | 0 |
  | Constitution | 32 | 20 | 20 | 0 | 2 |

  The rule passed 74 lookups, all correct.
- **Open (found by the probe, not caused by the rule):**
  - **QSO and the Constitution are each served from two copies:** 4166 + 8636 (the Ministry of Law archive) and
    4419 + 4434 (the Punjab Code's compilation). Their citations carry alternates, so the rule stands aside, as
    designed. This is D-135's open version-modelling item ("two texts of one law, both served as current"); it now
    also blocks the citation fast path for those two laws.
  - **Law-first phrasing is not parsed:** "Constitution Article 40" reads as "Article 40, no law named". The
    calibrated CPU gate then passed it on the Twenty-seventh Amendment Act's s.20: a false pass. The citation
    grammar (shared with the judgment linker) should read "<law> Article N"; that is its own slice.
  - "s.302 and s.304 PPC": the first citation does not inherit "PPC", so it is unresolved, and the question goes
    to the calibrated gate.
- Where: nizam/retrieval/gate.py (`exact_citation`, `LOOKUP_WORDS`); tests/test_gate.py;
  evals/exact_citation_eval.py, evals/exact_citation_probe.py.

### D-190 · 2026-11-29 · G0 built: the sealed packet, the claim-graph contract, the prompt compiler and the T0 boundary
Area: L4 generation (docs/05 §3, §4.1, §6, §7 T0, §13 G0; ANSWER-COMPOSITION §5, §9; D-187) · Status: standing
- **Decision:** `nizam/generation/` holds G0. It is the boundary every model reply crosses, or does not. No model
  is needed to test it.
  - **Packet** (`packet.py`):
    - `from_grounding()` takes a passing `GroundingContext` only. Given an Abstention it raises `TypeError` (INV-2).
    - Items are the assembly's evidence in legal order. Each item's key is the provision node it is (INV-4); it
      also carries the version ids it was read from (INV-5) and the record label, which the model reads and may
      never write.
    - Judgment paragraphs are added by L5 (`nizam/domain/precedent/packet.py: packet_items`), which refuses an
      ungated context. A machine-read treatment awaiting review is never a fact in it.
    - Handles are E1…En, request-local (docs/05 §6).
    - `digest()` is the packet's sha256.
  - **Contract** (`contracts.py`):
    - **One pydantic model** is both the JSON Schema 2020-12 handed to the provider and the validator of its reply
      (strict, `extra=forbid`, bounded). The handle field is narrowed per request to that packet's handles.
    - **Tasks:** `legal_answer` only. `procedure_walkthrough` and `document_fill` come with their L5 producers,
      which a teammate is building. A task that is not built is refused, not stubbed.
    - **Block kinds:** docs/05's kinds plus **`interpretation`** (ANSWER-COMPOSITION §9.2: its claims cite at least
      one judgment paragraph).
    - **New: `missing_facts`**, at most 3 questions to the user. Each names the handles whose application it
      decides. This is how "who received the bribe?" is asked; the branches are `conditional_application` claims.
    - **`DraftBlock.required` is not the model's:** T4 assigns materiality (G2).
    - A pydantic dependency is declared as the `generation` extra.
  - **Prompt compiler** (`prompt.py`):
    - Policy and schema first, then task and scope, manifest, evidence, findings, and the question last
      (docs/05 §4.1).
    - Every data block is delimited with a nonce derived from the packet digest, so a replay is the same bytes and
      no text can close a block early.
    - Control and bidirectional characters are removed. The zero-width non-joiner Urdu uses is kept.
  - **T0** (`t0.py`), with no repair and no partial acceptance:
    - Strict JSON: one object, no duplicate keys, no NaN.
    - Then the schema, then the words. No provision reference (English or Urdu), law title with its year, law
      number, law report, case number or name, date, URL, markup, or quotation.
    - Judgment-only treatment words (persuasive, overruled, good law, per incuriam) are refused everywhere.
      "binding" and "followed" are refused only where a claim speaks of a judgment, because statutes use them too.
    - Then support: every claim supported (except `coverage_limit`); spans inside their item; `rule` and
      `qualification` cite provisions only; ids unique.
  - **`propose()`** (`draft.py`) makes one provider call. Its outcomes are typed: `TRUNCATED`, `PROVIDER_REFUSAL`,
    `PROVIDER_UNAVAILABLE`, `SCHEMA_INVALID`, `FORBIDDEN_CONTENT`, `SUPPORT_INVALID`. The raw completion is kept
    either way, for G1's INV-3 record.
  - **Providers:** `ScriptedProvider` and `ReplayProvider` (stored completion by exact prompt bytes). The D-187
    model's adapter is added when its serving engine is chosen.
- **Why:** docs/05 §13 G0, "malformed/forged output cannot cross the adapter; no external model required in CI".
  The rest of L4 (renderer, verification, persistence) and the teammate's document and procedure work build on
  this contract.
- **Tests:** 61 pure tests in `tests/test_generation_g0.py`:
  - forged handles, extra fields, bounds, unsupported claims, bad spans, a rule citing a judgment;
  - 22 citation, URL, date, quote, markup, treatment and bidi cases refused;
  - 6 ordinary legal wordings accepted ("2000 rupees", "2 (two) years", "shall be binding on the parties");
  - truncation, refusal, timeout; replay; prompt order and injection containment; INV-2; L5 items.

  2 database tests in `tests/test_generation_g0_db.py`: a packet from a real `retrieve()` names only operative
  versions and answers through its handles, and an ungated precedent context is refused. The 7 import-linter
  contracts are kept, now with `nizam.generation` checked.
- **Found on the way (open):** on the CPU profile the bare citation "s.302 PPC" abstains (p .645 < τ .807), while
  "section 302 Pakistan Penal Code" passes (.961). The citation fast path should not depend on how the citation is
  written; this is to look at in L3.
- Where: nizam/generation/{__init__,packet,contracts,prompt,t0,draft}.py, nizam/generation/providers/{__init__,fake}.py,
  nizam/domain/precedent/packet.py; tests/test_generation_g0.py, tests/test_generation_g0_db.py; pyproject.toml
  (`generation` extra); docs/05 §13 ("As built 29 Nov 2026").

### D-188 · 2026-11-29 · The portal's own repeal note is read for every kind of law, not only Acts
Area: corpus, serving (status recorder, 0088 currency; D-103, owner presumption 16 Nov) · Status: standing
- **Decision:** `tools/record_status.py` reads the official portal's catalogue note "(Repealed by …)" / "(Repeal by …)"
  (`portal_marks_repealed`) for every kind of law. Before, only the Act path read it (`screen()`).
  - An Ordinance inside a protected window (Art. 270A, 270AA, a pre-1973 regime), a Regulation or an Order whose
    enabling law is not linked took another path and fell to the owner's presumption of force.
  - The note now replaces only that presumption. A dated lapse or an established repeal stays as recorded.
  - Basis `portal_repeal_note` (already in `NOT_PRESUMED`), served as `not_current`, reason
    `official_portal_marks_repealed`.
- **Why:** found by a bribery probe on 29 Nov. The Cantonments Ordinance, 2002, whose catalogue title prints
  "(Repealed by Act No. XLVII of 2023)", was served as current law. A reader shown a repealed law as in force is the
  worst failure the product has (docs/02).
- **Done 29 Nov:** 19 presumptions replaced (17 Ordinances, 1 Order, 1 Regulation). 10 laws changed from current to
  not current; the other 9 were already not current by a recorded repeal.
  - The 10: 1288 Securities and Exchange Ordinance 1969; 1655 Regional Development Finance Corporation Ordinance 1985;
    2715 Associated Press of Pakistan (Taking over) Ordinance 1961; 3084 Capital Territory Local Government Ordinance
    1979; 3446 Islamabad Wildlife Ordinance 1979; 3588 Cantonments Local Government (Elections) Ordinance 2002;
    4212 the Federal Bank for Cooperatives Regulation; 4398 Cantonments Ordinance 2002; 7977 Salary of Judges of
    Superior Court Order 2003; 11036 an AJK law "(Repealed vide Act XVIII of 2020)".
  - Serving refreshed: 10,758 laws served, **8,695 current** (was 8,705). Doc 7520, the as-made Gazette text of the
    Cantonments Ordinance, is served through its consolidated twin 4398 and follows it.
  - As before for an undated repeal, `not_current_from` is the capture date; the repeal's own date is not guessed.
- Where: tools/record_status.py (`portal_marks_repealed`, the Ordinance and subordinate paths);
  tests/test_record_status.py.

### D-187 · 2026-11-29 · The answer generator is a self-hosted, fine-tuned 27–32B model in 4-bit, the one language model for every L4 task
Area: generation, inference, deployment (docs/05 §3, §5, §8; docs/06; ANSWER-COMPOSITION §5, §8; ADR-2) ·
Status: standing (owner decision) · Supersedes the self-hosting bullet of docs/05 §5 and, for the generator, ADR-2's
"no generator LoRA for MVP"
- **Decision (owner, 29 Nov):** L4's language model is self-hosted on the GPU host. It is an open-weight model of
  27–32B parameters, served in 4-bit and fine-tuned for Pakistani law. It is the core language model of the product.
  It writes:
  - grounded answers (`legal_answer`, `provision_explainer`);
  - judgment summaries (`judgment_summary`);
  - **procedure walk-through scripts** ("simulation"): new task `procedure_walkthrough`;
  - **the wording of a document's slots** ("fill docs"): new task `document_fill`, replacing `draft_phrase`.
- **How it uses RAG and tools (the boundary that keeps INV-1/INV-2):**
  - The model calls nothing. The L6 orchestrator routes the question, calls `retrieve()`, and calls the L5 services
    (precedent context, limitation engine, calculators, procedure tables, the document factory's clause selection).
    It hands the model one sealed packet. This is docs/05 §2.1 and §4.1 unchanged: no tools, no search, no network.
  - A procedure walk-through is the steps, forum, deadlines and documents of a procedure, each step a verified claim
    on a procedure source or an L5 result. It never predicts an outcome, finds facts or gives tactics in the user's own
    matter (docs/05 §8).
  - A document fill writes only the slots the document factory opens (the facts as the user stated them, a recital).
    The clauses are chosen by L5 rules. The PDF/LaTeX/HTML rendering is a template run by code, with no model.
  - Nothing is answered without a passing gate. When `retrieve()` abstains, the model is not called.
- **Fine-tuning:** QLoRA on the grounded task: packet in, claim graph with evidence handles out, in English and Urdu,
  with coverage-limit and abstention-shaped cases.
  - Data is built from the corpus and kept only when it passes our own T0–T2 verifier, with a lawyer-read sample.
  - Never on Supreme Court text (D-144, ai-train=no); every other court's terms are checked before its text is used.
  - Never on the golden test split.
  - Raw-statute pretraining is not the plan: it teaches answering from memory, which L4 forbids, and goes stale with
    every amendment (INV-5).
  - A tuned checkpoint ships only if it beats its own base model on the dev split. Test is scored once.
- **Which model does what (as of this decision):**
  - Query encoder: bge-m3 int8 (CPU) or Qwen3-Embedding-8B nf4 (GPU) (D-098, D-099, D-169).
  - Candidates: BM25 (pg_search) and dense, fused.
  - Reranker: Qwen3-Reranker-8B nf4 (GPU) or distilled mMiniLM (CPU) (D-101, D-181, D-182). **It stays:** the gate
    is calibrated on its scores, and it keeps the generator's packet to the best ~50 units.
  - Gate: logistic, calibrated on dev, no LLM (D-175).
  - Precedent paragraph chooser: the 8B (D-176).
  - Generator: the D-187 model.
  - T2 support check: a small multilingual NLI model (to choose, docs/05 T2).
  - T3 adversarial check: a model of a **different family** from the generator (docs/05 §12.3, independent verifier;
    to choose).
- **Why:** sensitive legal questions stay on our own host (docs/11). Urdu behaviour can be trained and measured. Cost is
  a fixed host rather than per token at scale. Fine-tuning the generator is a measurable thesis contribution (base vs
  tuned on the oracle-context track).
- **Sizing (arithmetic, to be measured):** 32B × 4 bits ≈ 16 GB of weights, plus the KV cache for a ~12–15k-token
  packet (assembly's 50,000-character budget), plus the two 8B models in nf4. Plan a ≈48 GB GPU host. A 24 GB card is
  tight for the generator alone. Latency (docs/05 §1.1: p50/p95 < 1.5/4 s) must be measured on the serving GPU: the 8B
  reranker alone took 21–24 s per 50 passages on a T4. No price is asserted; vendor-verifier before purchase.
- **Open:** the base model (27–32B candidates and a ~14B control, by licence, Urdu quality and oracle-context
  faithfulness); the serving engine; the NLI and T3 models; the GPU host; the fine-tuning GPU (a 32B QLoRA run with long
  sequences is likely beyond Kaggle's 2×T4).
- Where: docs/05-generation-and-grounding.html §5 ("As decided 29 Nov 2026"); this entry.

### D-186 · 2026-11-29 · D-185's open items closed: Articles 24 and 101, the Punjab copy's Schedule, and a printed kind kept inside its numbering
Area: corpus, linking (docs/02 §5; docs/03b §4; SEGMENTATION-PROFILES "As built 29 Nov"; D-185) · Status: standing
- **Decision:** the remaining open items from D-185 are closed in one slice. This decides the Punjab open question
  recorded with D-185.
  - **Federal Articles 24 and 101:** they now print description, period, then starting point. Rule: *own trailing
    piece*. One later-column piece of a row's own first block is allowed, if it is the last words of that block and
    the block is not shared with another row. Pages 20 and 30 were re-read (2 readings), and the 2 D-185 readings
    they replace were retired (`tools/evidence/retire-limitation-federal-p20-p30-2026-11-29.sql`).
  - **The Punjab copy (doc 4006):** its First Schedule is repaired by D-185's route, read from its own pages.
    - 37 page readings in `tools/evidence/limitation-schedule-punjab-2026-11-29/`, built line by line, because
      this copy's blocks are short word-lines.
    - 186 Articles (federal's 185 plus Punjab's 162A), under three Divisions and fourteen Parts.
    - 31 leaked page-foot notes set aside.
    - A false "s.3" opened by an amendment note is read as s.3's text (`source_text_units`).
    - s.29 regains sub-sections (2)–(4).
  - **Segmenter rules (every profile, data-gated):**
    - A reviewed container may name `text`, a heading that is the lead piece of a row's anchor block. It opens the
      Part, and then the row opens from the same block.
    - A lettered grid label may print a hyphen ("150-A").
    - Container text is compared without case.
    - A grid row's parent lookup ignores Articles.
    - Contents matching: a schedule Article no longer competes with a body section of the same number. Punjab's
      contents rows 30–32 "[Repealed]" had been left unmatched (TOC 0.909 → 1.000).
  - **Linker /12 (`nizam.judgment_links/12`):** a printed "section N" or "Article N" inside the law's own numbering
    of that kind (N ≤ the highest such label held) never falls to the other kind's unit. It stays unresolved.
    Beyond that range the courts' loose usage stands, as under /11. `Session.kind_ceiling` reads the range.
- **Why:** this is the same harm as D-185. A starting point shown out of order, or a Punjab Article shown under the
  wrong Part with its cells missing, can make a reader miss a limitation period. A "section 30" link that lands on
  Article 30 shows a reader a different rule from the one the court cited.
- **Done 29 Nov:**
  - **Federal:** new instrument 86ffa047 (was 39bde2d8). The tree diff shows 293 units equal; only `art_24` and
    `art_101` changed. TOC 1.000.
    - Honest note: the first re-record of pages 20 and 30 was refused as identical to a retired reading, because the
      recorder's identity check reads retired rows too. For a few minutes the law was released with those two pages
      segmented by default (170 Articles, instrument 277bf3fe). It was re-read with fresh locators
      (`relocate.py`), re-held and replayed before anything downstream ran.
  - **Punjab:** new instrument 3c207d12. 311 provisions: 186 Articles, 3 Divisions, 14 Parts, 33 sections and 35
    sub-sections. Every Article holds a period. No header, heading or note is left inside an Article. Verifiers
    pass and TOC is 1.000. Compared with the federal copy, only wording differs (e.g. "Ditto.", and Act citations
    moved to footnotes).
  - **Downstream:** `post_replay_sequence`; 15,721 chunks re-cut and embedded in both spaces (bge-m3 on the laptop;
    the 8B on a private Kaggle T4, dataset `nizam-topup-20261129b`); law links /9; every judgment relinked under
    /12. Privacy rebuilt (2,204 judgments in the four categories, unchanged); facets, heading census and golden
    sets rebuilt.
  - **Links:** statute citations resolved 329,310 → 329,305 of 437,377. Every "section 30/31" citation of the
    Limitation Act (29) now resolves to the body's section, none to an Article. Judgments reach the Punjab copy
    1,671 times, 843 of them to its Articles; the federal copy 3,827 times.
- **Open:** the structured `limitation_article` table stays expert double-entry (docs/03b §4).
- Where: nizam/corpus/segment.py; nizam/storage/{citations,unit_search}.py; nizam/workers/judgment_links.py;
  tools/evidence/limitation-schedule-2026-11-28/{build_readings.py,readings.json,relocate.py,
  readings-2026-11-29-p20-p30.json}; tools/evidence/limitation-schedule-punjab-2026-11-29/;
  tools/evidence/{retire-limitation-federal-p20-p30,hold-limitation-schedules}-2026-11-29.sql;
  docs/SEGMENTATION-PROFILES.md ("As built 29 Nov 2026"); tests/test_reviewed_schedule_articles.py,
  tests/test_citation_unit_word.py.

### D-185 · 2026-11-29 · The Limitation Act 1908's First Schedule repaired as Articles; the printed word chooses Article or section
Area: corpus, linking, serving (docs/02 §5; docs/03b §4; SEGMENTATION-PROFILES "As built 28 Nov"; D-024, D-136, D-184) ·
Status: standing
- **Decision:** the federal Limitation Act 1908 (doc 4237) was repaired under the released-document repair route. Its
  First Schedule is now a schedule of 185 Articles under three Divisions and their Parts. Each Article's three cells
  (description, period, the time from which the period begins to run) are its own row's, read from the page.
  This decides the open question recorded on 28 Nov.
- **Why:** judgments cite this copy more than 4,400 times. Before the repair the third column was shifted one row
  throughout: Article 17 ended with Article 18's "The date of the refusal to complete". A reader shown the wrong
  starting point beside the right Article could miss a limitation period, which is docs/13's first-order harm.
  Today's segmenter, under every profile, rebuilt the same wrong tree.
- **Segmenter (every profile, data-gated; nothing changes without a reading):**
  - `source_reviewed_grid_rows` now takes kind `article`. A row's label may carry a printed marker ("3[", a glued
    superscript). Several rows may share a first block, each starting at its printed prefix. A cell may be a piece
    (`{"block", "text"}`) of a block, and the pieces must tile their block exactly.
  - `source_reviewed_grid_apparatus` names the header pieces that tile a block but belong to no row: the repeated
    table header, "contd." lines and stars.
  - `source_reviewed_containers` opens a Division or a Part under an explicit parent. The block must print the label
    and heading, with only the named apparatus besides; `continued_block_id` takes a heading printed over two blocks.
    A schedule given Divisions moves to the root, and a schedule printed after it becomes its sibling.
  - Every reviewed container and row must open where printed, or the build fails. Grid-row Articles are never retyped
    to clauses beneath a schedule.
  - New provision kind `division` (migration 0150, path `div_`).
- **The readings:** 35 page readings in `tools/evidence/limitation-schedule-2026-11-28/readings.json`, built from
  block geometry by `build_readings.py`. Each row's cells were read against the page renders. Five leaked footnotes
  were set aside.
- **Done 28–29 Nov:**
  - **Replay:** held (`tools/evidence/hold-limitation-schedule-2026-11-28.sql`), replayed with an approved release
    change, and released again.
    - New instrument 39bde2d8 (was f034431f): 316 provisions, including 185 Articles, 3 Divisions, 3 schedules and
      14 Parts. Every Article holds a period.
    - Verifiers pass (character precision 1.00000).
    - The tree diff shows the body's 106 units identical except s.32, which lost the schedule heading, a footnote
      and the table's first row.
  - **Serving:** `post_replay_sequence` ran: 10,758 laws served, 8,705 current.
  - **Search:** 15,430 chunks were re-cut and embedded in both spaces (bge-m3 on the laptop; the 8B on a private
    Kaggle T4 pair, 0.11 h).
  - **Links:** the law link tables were rebuilt (`nizam.links/9`). Facets and the heading census were rebuilt,
    because 110 facet rows still named the old ids.
- **Linker /11 (`nizam.judgment_links/11`):** where a law holds both a section and a schedule Article under one
  label, the printed word ("Art."/"Article" vs "s."/"section") chooses between them. The resolver's cache key
  includes that word. Every judgment was relinked, because A26 requires one linker.
  - Statute citations resolved: 329,141 → 329,310 of 437,377.
  - Links to the Limitation Act: 4,421 → 4,624. 2,486 printed "Article" land on Articles. Two read "Articles 4",
    which the schedule does not hold, and land on s.4.
  - 194 printed "section N" land on Article N, because the Act holds no section N. Most are N > 32, the courts' own
    loose usage for an Article. 27 of them are "section 30"/"section 31", sections the body does not hold.
  - Privacy was rebuilt: the four categories still total 2,204 judgments (family 798, medical 16, minor 333,
    sexual offence 1,057).
- **Serving and client:**
  - The library's section index lists the Articles inside a schedule, grouped "FIRST SCHEDULE · Part VI — Three
    years." or by Division. The law shows 218 units, with citations rendered "Limitation Act, 1908, Art. 181".
  - Chunking skips `division` in a unit label.
  - The app captions a Division as it does a schedule (`law_units.dart`, test added).
- **Checked 29 Nov:**
  - Audit 59 of 59 criteria pass.
  - The full Python test suite passes (2,738 passed, 42 skipped).
  - Golden sets 1–10 and both precedent sets rebuild with 0 problems; set 1's two Article 113 cases were re-pointed
    to `…sch_FIRST_SCHEDULE.div_FIRST_DIVISION.pt_VI.art_113`.
  - API: 1,289 decisions cite the law, 181 of them Article 181.
- **Open:**
  - Articles 24 and 101 hold the right cells, but print the period after the starting point. These are 2 of 185;
    the fix is a cell-order reading at the next replay of this law.
  - The 27 "section 30/31" links.
  - The Punjab copy (doc 4006) still needs its own repair slice (below).
  - The structured `limitation_article` table stays expert double-entry (docs/03b §4).
  - An emulator check of the reader.
- Where: nizam/corpus/segment.py, nizam/workers/segment.py, tools/record_curation_patch.py,
  tools/materialize_multi_instrument.py; infra/postgres/migrations/0150_provision_kind_division.sql;
  nizam/storage/{chunking,library_read,citations}.py, nizam/workers/judgment_links.py;
  apps/mobile/lib/domain/law_units.dart; tools/evidence/limitation-schedule-2026-11-28/,
  tools/evidence/hold-limitation-schedule-2026-11-28.sql; docs/SEGMENTATION-PROFILES.md ("As built 28 Nov 2026");
  tests/test_reviewed_schedule_articles.py, tests/test_citation_unit_word.py, apps/mobile/test/law_units_test.dart;
  evals/golden/build_set1.py.

### D-183 · 2026-11-28 · Retired revisions pruned under D-024, judgment reads included; the judgment side's foreign keys indexed
Area: L2 storage (docs/03; D-024, D-071, D-125, D-146) · Status: standing
- **Decision:** the retired statute revisions and, for the first time, the retired judgment reads are removed from
  `nizam_clean`. This follows D-024: an archive, a restore of it proved in isolation, then the live prune. Revisions
  any evidence names are kept. The owner approved this scope on 27 Nov: retired revisions yes; extraction text blocks
  of replaced reads no, they are evidence and are kept.
- **Judgment reads get their own chain of custody:** migration 0148 adds `judgment_revision_archive_manifest`, one row
  per removed read. Each row holds:
  - its archive batch and its own record (jsonb);
  - the active read from the same file (sha256) that succeeds it;
  - the opinions, paragraphs and lineage rows removed with it.
  
  `tools/prune_retired_judgments.sql` keeps any retired read that is:
  - named by a treatment, invalidation candidate, recorded outcome, relation, lineage (lower side, or upper side when
    reviewed), case or statute reference, reporter citation, chunk, display, sensitivity, subject or link-state row;
  - holding a paragraph that an authority rule, invalidation or treatment names;
  - without an active successor from the same file.
  
  Machine-candidate lineage above a pruned read goes with it. `judgment_document` and `judgment_block` are never
  touched.
- **Migration 0149 adds seven foreign-key indexes.** Postgres indexes a foreign key's referenced side, never its
  referencing columns. Seven referencing columns on the judgment side had no index:
  - statute and case references by paragraph;
  - case references by judgment;
  - paragraphs by opinion;
  - lineage and lineage links by the upper judgment;
  - invalidation candidates by judgment.
  
  So each deleted paragraph made the check scan 437k statute and 205k case references. The first proof stopped after
  5 h 14 min in one DELETE; with the indexes it took under 4 min. Two of the indexes also serve reads on every judgment
  page: a judgment's cited cases, and the lineage above it. The live judgment prune refuses to run without all seven.
- **The restore proof** (`tools/test_prune_retired.sh`) restores the archive into `nizam_prune_verify` and runs both
  prunes. It checks two fingerprints before and after:
  - the statute side's source, evidence and release signature;
  - the judgment side's sources, documents, blocks, active reads, release views, references, chunks, treatments,
    invalidations, outcomes and active lineage, plus an md5 of every active paragraph's text.
  
  Then it runs the full audit. The restore now builds indexes with no parallel workers, because a parallel HNSW build
  keeps its graph in the container's 1 GB `/dev/shm`. On 27 Nov that filled it and failed a live query with DiskFull.
- **Done 28 Nov:**
  - **Archive:** `nizam_clean-20261127T180735Z.dump` (3.67 GB, sha256 96ee337d…aff), moved out of the snapshot
    rotation to `/mnt/e/nizam-data/archives/prune-2026-11-28/` with its `.sha256`. Batch rows keep the `/snapshots/`
    path the scripts were run with.
  - **Proof** passed at 09:53.
  - **Statute side:** 1,116 retired instrument revisions archived, with 115,822 provisions, 112,525 versions,
    120,023 provision blocks and 2,129 contents rows. 1,657 retired revisions kept (1,043 for identity resolution).
  - **Judgment side:** 47,026 retired reads archived, with 744,137 paragraphs, 47,513 opinions and 1,991
    machine-candidate lineage rows. 37 kept.
  - **Release signatures:** unchanged (64,273 judgments released; 1,042,856 released paragraphs).
  - **Space:** the pruned tables were rewritten (`VACUUM FULL`) and the rest vacuumed. The database went from
    16.69 GB to 15.17 GB.
  - **Audit:** 59 of 59 criteria pass; precedent route tests pass.
- **The run was interrupted twice.** At 00:55 on 28 Nov Windows ran out of memory and the WSL service hung; a reboot
  fixed it. The live database was untouched, because the prune had only ever run on the scratch copy. The second stop
  was the missing indexes. Each time the proof was re-run from the start.
- Where: infra/postgres/migrations/0148_judgment_revision_archive_manifest.sql, 0149_judgment_foreign_key_indexes.sql;
  tools/prune_retired_judgments.sql, tools/prune_retired_judgments_live.sh, tools/test_prune_retired.sh.

### D-184 · 2026-11-27 · Precedent in the app: a Judgments tab, a judgment reader, and the decisions citing a law
Area: client, serving (docs/08 §content classes, docs/13; PRECEDENT-MODEL §2, §6; D-122, D-125, D-131, D-159–D-161) ·
Status: standing
- **Decision:** the app reads judgments the way it reads laws, and each points to the other.
  - **A Judgments tab** (the fourth destination, labelled; Heritage moves to the fourth place). It has a search box
    (`/v1/precedent/search`, discovery, no gate) and every court with what is held of it: judgments and years, a court
    with none held listed as such. A court opens its judgments newest first, undated last, paged by keyset cursor.
  - **A judgment reader** (`/judgment/:id`), in this order:
    - the record: court, parties as published, the citation, the date or why there is none (D-124), bench, outcome;
    - why names are withheld, with each category's recorded basis (D-131);
    - the laws it cites, grouped by law. Each unit opens the law reader at that unit, and is marked when its text was
      amended since the decision or is not in force on the chosen date ("the court read the law of its day");
    - the text with printed paragraph numbers and opinion headings;
    - the cases it cites (a held one opens), the other decisions in its case, the decision it heard on appeal, what
      the courts above did, and the later judgments citing it.
    - A search hit opens with its passage shown first and highlighted.
  - **"Decisions citing this section"** below a unit's text, and **"Decisions citing this law"** on the law page, above
    its long lazy section list. Both show the number held, newest first by default (owner, 27 Nov), with "Most
    relevant" (D-161's order: construing judgments, apex courts, then newest) as the other choice, five shown and a
    full paged list.
- **Rules carried into the app:**
  - What a judgment did to the decision below (`judgment_lineage.outcome`) is a machine reading, so the judgment page
    now withholds it until a lawyer verifies it, as history and cited-by already did (PRECEDENT-MODEL §2). Until this
    entry the judgment route returned it raw.
  - Every list states what it was drawn from (`coverage_note`): "a short list is not proof that nothing else was
    decided" (D-122).
  - Every read carries `as_of`. A judgment decided after the chosen date is a 404 that says so, not "revision
    unavailable".
  - Offline is a quiet waiting line ("the law above is unaffected"), never an error: precedent is network-required
    content (docs/08).
- **Serving:**
  - The precedent routes are typed (23 models; the Dart contract is regenerated), so internal columns (parser,
    document ids, raw parties) no longer leave the API.
  - New: `GET /v1/precedent/courts`, `GET /v1/precedent/courts/{court}/judgments`, `GET /v1/law/instruments/{id}/judgments`.
    `GET /v1/law/provisions/{id}/judgments` gains `order` (default `recent`) and `offset`, with an exact `total`
    (second copies excluded, D-125).
  - `JudgmentRead.citing()` serves a unit or a whole law, any copy included (D-136).
  - The court index is cached per release fingerprint, as search's coverage is (D-167).
  - A precedent warm-up runs at API start, because the first search took 15 s cold.
  - The judgment page's `case` field is `case_record` (`case` is a Dart keyword).
- **Measured** (laptop, live database):
  - Court index 278 ms (cached after); a court's page 60–130 ms.
  - Decisions citing s.302 PPC (2,849 held): 269 ms newest, 134 ms relevant.
  - The whole Penal Code (13,397 decisions): 467 ms.
  - A judgment 437 ms; cited-by 102 ms; history 53 ms.
- **Open:** the Limitation Act 1908's First Schedule articles are segmented as `section` units, so "Article 159 of the
  Limitation Act" links correctly but renders "s. 159". That is a corpus labelling defect to repair with a replay, not
  in the client.
- Where: nizam/api/precedent.py, nizam/api/library.py (warm-up), nizam/storage/judgment_read.py (`citing`, `courts`,
  `court_judgments`), tools/generate_library_contract.py, openapi/library-preview.json; apps/mobile lib/presentation/
  {precedent,judgment}.dart, reader.dart, library.dart, lib/state/library_state.dart, lib/data/library_repository.dart,
  lib/design/components.dart (navigation), lib/main.dart (routes); tests/test_precedent_routes.py, apps/mobile/test/
  precedent_test.dart (fixture recorded from the API: a Lahore High Court judgment, no Supreme Court text, D-144).

### D-182 · 2026-11-27 · The 8B reranker in 4-bit (NF4): adopted for a one-card GPU host, beside fp16
Area: L3 rerank, GPU profile (D-101, D-165, D-178) · Status: standing (provisional golden sets); superseded in part by D-232 (NF4 is now the default)
- **Decision:** the GPU host may serve Qwen3-Reranker-8B in NF4 (D-165's configuration: NF4, fp16 compute, double
  quantisation; the output head unquantised).
  - It has its own gate calibration, mode `gpu-nf4`, keyed `Qwen/Qwen3-Reranker-8B@77d193c7…@nf4`. An fp16 host keeps
    mode `gpu` (D-180).
  - Precision is part of the reranker's identity (`RerankerInfo.precision`, `reranker_key()`), so neither precision's
    calibration ever gates the other's scores.
- **Why:** fp16 held ~15 GiB of the GPU service's 25 GiB peak (D-178). In 4-bit the 8B reranker loads on one 16 GB
  T4 with the 4-bit encoder beside it, where fp16 needed two cards. The owner asked for it.
- **Rule** (`evals/results/reranker-nf4-rule-2026-11-27.json`, written before any 4-bit score):
  - Step 1: law dev NDCG@10 against fp16 ≥ −1 point, with the CI lower bound ≥ −2 (ADR-1d's line, as D-169 used).
  - Step 2: the gate refitted on dev with 4-bit scores must reach coverage within 2 points of fp16's .973. Then test
    is read once against D-175's GPU row.
  - For step 2's test reading I applied D-180's written criterion: the answered-precision CI overlaps .941 and passes
    ≥ 165. The nf4 rule named the row (170, .941) but no margin.
- **Measured** (law dev, 276 cases, paired bootstrap 10,000; all 26,712 nf4 pairs finite):
  - Step 1 at 1,600 characters: NDCG@10 .815 → .819, +0.4 [−1.2, +2.1]; recall@50 unchanged.
  - At 800 characters (the served length, D-180): +0.5 [−1.4, +2.3] against fp16 at 1,600.
  - Dev gate at nf4 + 800: coverage .954 at out-of-fold precision .950, 262 of 283 passed. Passes.
  - **Test, read once:** 167 passed at .934 [.886, .963]; coverage .963; unanswerable recall .952; strict abstention
    precision .714; ECE .062. Passes; adopted.
  - The cost: one test pass and a little precision against fp16 at 800 (168, .941), well inside each other's
    intervals. The calibration error is higher (.062 against .029).
- **Speed:** 4-bit is no faster. On a Kaggle T4, 50 passages at 1,600 characters took 23.3 s p50 on one card,
  against fp16's 24.5 s on two. bitsandbytes dequantises in each matrix multiply, so 4-bit buys memory, not
  latency. It is the configuration for a 16–24 GB card, not for speed.
- **Serving:**
  - `models/reranker-gpu-nf4` holds `reranker.json` (precision nf4) and `reference.json`: 6 questions × 12 passages
    scored by the NF4 8B, so the client's Spearman check is made against a 4-bit host's scores.
  - fp16 and nf4 rank alike, so the reference check cannot tell them apart. `RemoteReranker` therefore also reads the
    service's `/health`, and refuses a host whose reported precision differs from its bundle's. A server that reports
    none (TEI) is not refused for that.
  - `gpu_service.RerankerBackend` loads nf4 from `reranker.json`.
  - `./nz export` ships the bundle, checked by SHA256SUMS.
- Where: nizam/inference/reranker.py (`precision`, `reranker_key`, `/health` check), nizam/retrieval/gate.py
  (`mode_of`), nizam/retrieval/rerank.py (trace `precision`), evals/gate_features.py, tools/kaggle/rerank_kernel.py
  (`KG_QUANT=nf4`), infra/scripts/encoder-bundle.sh; tests/test_rerank.py, test_gate.py, test_gpu_service.py;
  evals/results/reranker-nf4-dev.json, reranker-nf4-800-dev.json, gate-fit-dev-nf4800.json,
  gate-calibration-candidate-nf4800.json, gate-test-nf4800-2026-11-27.json.

### D-180 · 2026-11-27 · The 8B reads 800 characters per passage, still 50 deep (shipped); fewer passages failed
Area: L3 rerank, GPU profile (D-101) · Status: standing (provisional golden sets)
- **Decision:** `RERANK_INPUT["gpu"]` is now (800, 50): the 8B reranker reads each of the first 50 units cut at 800
  characters, where it read 1,600 since D-101.
  - A gate calibration now names the passage length it was fitted at (`passage_chars`). `mode_of` gates only that
    length, so a 1,600-character host meets no calibration and abstains `RETRIEVAL_DEGRADED`; it is never misjudged.
- **Why:** the 8B is the GPU profile's binding latency. At 1,600 characters a passage is ~480 tokens with the prompt;
  at 800, ~280. On a Kaggle T4 that is 12.6 s for 50 passages against 24.5 s.
- **First lever, depth** (`evals/results/gpu-depth-rule-2026-11-27.json`): fewer passages failed. Depth 30 scored
  −0.7 [−2.6, +0.9] against 50 on dev, under the CI line. 10 and 20 scored worse. The 8B needs all 50.
- **Second lever, length** (`gpu-chars-rule-2026-11-27.json`, written before any 800-character score):
  - Ranking on law dev: .815 → .814, −0.1 [−1.7, +1.3]; recall@50 unchanged. Passes.
  - Gate rule (written before any 800-character gate feature): dev coverage ≥ .953 at ≥ .95 out-of-fold precision.
    Then test once against D-175's row: the CI overlaps .941 and passes ≥ 165.
  - Dev: coverage .965 at .951, 264 of 283 passed.
  - **Test, read once:** 168 passed at **.941 [.894, .967]**; coverage .963; unanswerable recall .952; strict
    abstention precision .741 (D-175: .80); ECE .029. → **Shipped.**
- **A defect found on the way:** `gate_features.py` wrote the passages it lacked scores for at a fixed 1,600
  characters, whatever the reranker read. The first 800-character gate run (Kaggle `gate800`, 13,388 pairs) scored
  the wrong text, and was discarded before any feature was read from it. Pending passages are now cut at
  `RERANK_INPUT["gpu"][0]`.
- Where: nizam/retrieval/rerank.py (`RERANK_INPUT`), nizam/retrieval/gate.py (`passage_chars`),
  nizam/retrieval/gate_calibration.json (mode `gpu`), evals/gate_features.py; tests/test_rerank.py, test_gate.py;
  evals/results/gpu-depth-dev-{10,20,30,50}.json, gpu-chars-dev-800.json, gate-fit-dev-gpu800.json,
  gate-calibration-candidate-gpu800.json, gate-test-gpu800-2026-11-27.json.

### D-177 · 2026-11-27 · A per-layer weight-merge search for the CPU reranker: measured, not adopted
Area: L3 rerank, CPU profile (D-171, D-175) · Status: not adopted
- **Idea:** model merging, chosen per part rather than by one global ratio as interpolation (WiSE-FT) does.
  - Two of D-171's fine-tunes (listwise; listwise+bce) were merged into the base with 28 coefficients: two models ×
    14 parts (embeddings, layers 0–11, head).
  - Search: random search plus hill-climbing on half A of the training validation set, scored on half B. The top 3
    were exported int8 (`tools/kaggle/rerank_merge_kernel.py`).
- **Why it might help:** the weight study found the fine-tunes change each layer by 0.4–0.7%, the top FFN by ~9%,
  and the embeddings carry 18% of the change. A merge can keep the useful layers' change and drop the rest.
- **Dev, today's corpus** (gate under the reach addendum, ≥ .95 out-of-fold precision, the CPU criterion of D-175 and
  D-181):

  | CPU reranker | NDCG@10 | Gate passes |
  |---|---|---|
  | base | .510 | 89 |
  | distilled (served, D-181) | .520 | 108 |
  | merge finalist 1 (validation B .815) | .532 | 76 |
  | merge finalist 2 | .530 | 67 |
  | merge finalist 3 | .529 | 80 |

- **Reading:** the merges rank best of all, but each one lowers the gate's passes. That is the same pattern as every
  ranking fine-tune (D-171, D-175).
  - Ranking-only objectives reorder passages but leave the scores less separable for the gate.
  - Distillation (D-181) transfers the 8B's confidence too, and that is what the gate reads.
  - No test reading: no finalist met the dev criterion.
- Where: tools/kaggle/rerank_merge_kernel.py, kg.sh (`rrmergepush`); evals/results/rerank-merge-dev-cpu-m{1,2,3}.json,
  gate-fit-dev-reach-merge-m{1,2,3}.json.

### D-181 · 2026-11-27 · The CPU reranker distilled from the 8B: adopted (ranks better and the gate answers more)
Area: L3 rerank, CPU profile (docs/04 §6; D-101, D-171) · Status: standing (provisional golden sets)
- **Why this one:** D-171's fine-tunes on the courts' citations ranked better, but every one made the CPU gate pass
  fewer questions (base 89 dev passes; ft1 73, ft2 72–80, D-175). They learned an order, not a confidence the gate
  could read.
- **Distillation** (`tools/kaggle/rerank_train_kernel.py`, loss `distill`):
  - The teacher is Qwen3-Reranker-8B. It scored 30,145 (question, passage) pairs from the courts' citation groups
    (D-171's pairs).
    - No Supreme Court text (ai-train=no); the Balochistan High Court excluded.
    - Teacher means: positives 4.44, negatives −0.87; 9.2% of negatives score above the median positive.
  - The student is the served mMiniLM-L12. Loss: KL to the teacher's softmax over each group, plus 0.5 × MSE on its
    logits.
  - a0.5 is the trained weights averaged half-and-half with the base, exported int8 ONNX.
- **Dev** (today's corpus, gate under the reach addendum, D-175):

  | | NDCG@10 | Gate passes at ≥ .95 | Coverage |
  |---|---|---|---|
  | base | .510 | 89 | .489 |
  | distilled a1 | .520 | 105 | .575 |
  | **distilled a0.5** | .520 | **108** | **.592** |

- **Rule** (`evals/results/distill-rule-2026-11-27.json`, written after dev and before any test reading): adopt a0.5
  iff, on test:
  - gate passes > 46 (D-175's CPU row) at answered precision ≥ .915, and
  - NDCG@10's CI lower bound against the base ≥ −2.
- **Test, read once** (195 cases; NDCG over the 174 answerable):
  - NDCG@10 .446 → .467, +2.2 [+0.6, +3.8]; MRR@10 +2.9 [+0.8, +5.1]; recall@10 unchanged.
  - Gate: **55 passed at .927 [.827, .971]**, coverage .537; unanswerable recall 1.0. → **Adopted.**
- **Served:**
  - `models/reranker` is the distilled bundle (`validation.json` records its sha256 and these figures). The base is
    kept at `models/reranker-base-mminilm`.
  - The served calibration's `cpu` mode is the distilled model's, keyed by its identity
    (`...mMiniLMv2-L12-H384-v1+nizam-judgment-citations-v2-distill-a0.5@1427fd65`).
  - A host still running the base reranker meets no calibration for it and abstains `RETRIEVAL_DEGRADED`
    (docs/04 §9.2); it never misjudges.
  - `./nz export` ships the new bundle. A live `retrieve()` check reads the new τ (.807).
- **Reading:** the CPU gate is still under its 0.95 target (.927 on test), as since D-106. It is now the CPU's best
  row: D-111 answered 55 at .909, D-175's base 46 at .935.
- Where: tools/kaggle/rerank_train_kernel.py; evals/results/distill-rule-2026-11-27.json,
  distill-test-ndcg-{base,a0.5}.json, gate-test-ft4-d-a0.5.json, gate-calibration-reach-ft4-d-a0.5.json,
  rerank-ft4-dev-cpu-d-*.json; nizam/retrieval/gate_calibration.json; /mnt/e/nizam-data/models/reranker.

### D-176 · 2026-11-27 · The paragraph a found judgment presents: chosen by the 8B on the GPU profile
Area: L3 precedent search (docs/PRECEDENT-MODEL.md; docs/ANSWER-COMPOSITION stage 3) · Status: standing (provisional gold)
- **Problem:** precedent search finds the right judgment more often than it presents the right paragraph of it. On
  dev, the paragraph it shows is a gold paragraph in .542 of the gold judgments in its top 10; the pool of candidates
  holds one in .979.
- **Candidates** (`evals/precedent_paragraphs.py`):
  - search's own paragraph;
  - the judgment's body paragraphs nearest the question in the profile's embedding space, up to 6.
  - The judgment order is never changed; only the paragraph shown for each judgment.
- **Rule:** adopt a chooser only if its paired 95% CI against search's paragraph is above 0 on precedent dev v2, then
  read test once. The rule was stated before the 8B scores were read; it was filed afterwards
  (`paragraph-chooser-rule-2026-11-27.json` says so).
- **Dev** (48 gold judgments with paragraph gold):

  | Chooser | Right | vs search |
  |---|---|---|
  | search | .542 | |
  | nearest | .542 | +0.0 |
  | CPU reranker | .521 | −2.1 |
  | **8B reranker** | **.750** | **+20.8 [+8.3, +33.3]** |
  | pool ceiling | .979 | |

- **Budget** (`paragraph-budget-rule-2026-11-27.json`, fixed before any smaller budget was computed): the fewest pairs
  within one case of the full chooser, still above search.
  - Chosen: J = 10 judgments × P = 3 candidates, about 29 pairs a question instead of 58. Dev .729, +18.8 [+6.2, +31.2].
  - Every gold judgment rank matters: J = 3 or 5 lose 8–10 points.
- **Test, read once** (26 judgments with paragraph gold):

  | Chooser | Right | vs search |
  |---|---|---|
  | search | .654 | |
  | 8B, J=10 × P=3 (served) | .769 | +11.5 [+0.0, +26.9] |
  | 8B, full pool (P=7) | .808 | +15.4 [+3.8, +30.8] |
  | nearest | .731 | +7.7 [+0.0, +19.2] |
  | CPU reranker | .615 | −3.8 |

- **Reading:** the 8B chooser helps on test as on dev. At the served budget the interval touches 0 at 26 cases, and
  the full pool is the stronger choice at twice the GPU time.
  - `NIZAM_CHOOSER_CANDIDATES` (default 3) lets a fast GPU host serve 7.
  - The CPU profile keeps search's paragraph: neither CPU chooser beat it.
- **Served** (`nizam/retrieval/precedent.py: choose_paragraphs`):
  - When precedent search ran in the GPU space and the GPU reranker is configured, the first 10 judgments' candidates
    are scored by the 8B with the judgment-passage instruction (`RemoteReranker.score(..., instruction=)`).
  - A failure keeps search's paragraphs; the trace says why, and records pairs, moved and ms.
  - Replaying the dev 8B scores through the served code reproduces the budget figure exactly: .729 on the same 48,
    29.3 pairs a question.
- Where: nizam/retrieval/precedent.py, nizam/inference/reranker.py; tests/test_paragraph_chooser.py (3 tests: order
  never changes, a failing reranker keeps search's paragraphs, the CPU profile never chooses);
  evals/precedent_paragraphs.py (pool `--split`, score-cpu, report, budget);
  evals/results/paragraph-{chooser,budget}-rule-2026-11-27.json, paragraph-chooser-test-2026-11-27.txt.

### D-175 · 2026-11-27 · The gate refitted on today's corpus under the "reach" addendum; shipped (and what did not help)
Area: L3 gate (docs/04 §8; D-102, D-106, D-111) · Status: standing (provisional golden sets)
- **Corpus drift:** the gate's 21 Nov features differ from today's in 123 of 305 dev bundles (judgment-era repairs,
  relinks and re-cut chunks since D-111). A calibration fitted on stale features is compared against the wrong
  bundles. Every comparison below is on features recomputed on today's corpus, for every mode.
- **The "reach" addendum** (`evals/results/gate-rule-addendum-reach-2026-11-27.json`, written before any fit under
  it). The classifier is fitted only on dev cases that reach it in service, so a case a scope veto declines first is
  left out of its rows.
  - Kept in, a vetoed case is a negative the classifier never meets in service, and it raised the CPU threshold.
  - The vetoes, the features, the fit and the targets are unchanged.
- **Dev fit** (`gate-calibration-candidate-d175.json`, `gate-fit-dev-d175.json`, 283 scored cases):

  | Mode | Set | τ | Out-of-fold precision | Coverage of sufficient | Passed |
  |---|---|---|---|---|---|
  | GPU (8B) | F1 | .723 | .951 | .973 | 267 |
  | CPU | F4 | .852 | .955 | .489 | 89 |
  | Unreranked | F2 | .833 | .900 | .207 | 40 |

- **Test, read once** (195 cases), against the served calibration on the same test features:

  | Mode | Served (D-111) | Refit (D-175) |
  |---|---|---|
  | GPU | 162 passed, .944 [.898, .971], coverage .939, strict abstention precision .61, ECE .040 | **170, .941 [.895, .968], coverage .982, strict abstention precision .80, ECE .029** |
  | CPU | 54, .907 [.801, .960] (5 wrong) | 46, .935 [.825, .978] (3 wrong) |
  | Unreranked | 20, 1.0 | 28, 1.0 |

  Unanswerable recall is .95 or better in every mode, as before.
- **Shipped:** `nizam/retrieval/gate_calibration.json` is the refit. A live `retrieve()` check decided four questions
  the same way under both calibrations.
- **Reading:**
  - GPU: 8 more answered at the same precision, and abstentions are now right 80% of the time (docs/10 wants .90).
  - CPU: answers less often but is wrong less often. It is still under the 0.95 target (open, as since D-106).
- **Measured on 27 Nov and not adopted** (dev only; CPU gate passes on today's features unless stated). Each run
  had its rule fixed first:
  - **Fine-tuned CPU rerankers** (D-171), compared fairly on today's corpus: base 89 passes, ft1 73, ft2 listwise+bce
    80, ft2 bce 72. Each ranks better and passes fewer.
  - **Interpolating** base and fine-tune weights (WiSE-FT): coverage fell steadily toward the fine-tune, with no
    middle point above the base.
  - **CPU rerank depth and length** (`cpu-depth-sweep-rule-2026-11-27.json`; 600×15, 450×20, 350×30 against 800×10):
    within ±2 passes of the base. 800×10 stays.
  - **GPU rank blend** (the 8B score blended with the fused rank): worse at every weight.
  - **HyDE** (a drafted answer's 8B vector as the dense query): within-50 recall +0.7 [−1.4, +2.9]; 6 cases rescued,
    4 lost.
  - **Urdu depth 100** (rerank 100 units for Urdu-script and Roman Urdu questions): NDCG@10 +5.3 [−1.9, +15.3],
    +2 of 31 into the bundle. It leans positive and is unproven at 31 cases, so it is kept as an open lead.
  - **The GPU's misses are retrieval misses:** 13 of 15 dev misses have no gold in the top 50. Gold within the top
    50 / 100 / 200 is .957 / .978 / .982, and Urdu .81 / .90.
- Where: evals/gate_fit.py (`--reach`), evals/gate_features.py (`--cpu-input`, the ds-gate-z replay),
  evals/rerank_slates.py (`--k`, `--strata`, `--slates`), evals/gate_eval.py (`--calibration`);
  evals/results/gate-{rule-addendum-reach,calibration-candidate-d175,fit-dev-d175,test-d175,test-served-today}*.json
  and the features files of 27 Nov; nizam/retrieval/gate_calibration.json.

### D-178 · 2026-11-27 · The GPU host's inference service: both 8B models behind the clients' own protocols, proved on a GPU
Area: L3 inference / deployment (docs/04 §9.2; D-099, D-101, D-165, D-169) · Status: standing
- `nizam/inference/gpu_service.py` (FastAPI, one process, one GPU job at a time) serves:
  - **`POST /v1/embeddings`** (OpenAI form): Qwen3-Embedding-8B at the bundle's model, commit and precision; last-token
    pooling, L2-normalised; the client applies the query template.
  - **`POST /rerank`** (TEI form): Qwen3-Reranker-8B in fp16, logit(yes) − logit(no) of the model card's prompt, as
    the D-101 bake-off scored it. The client builds the user turn (`qwen_document`); the service adds the fixed
    prefix and suffix.
  - **`GET /health`**: models, commits, precision, devices.
  - It is built on the stack the figures were measured with (transformers + bitsandbytes), so the served vectors and
    scores are the measured ones. It decides nothing; an error is "dense or reranker unavailable" to the client.
- **Precision:** the encoder is served in 4-bit (NF4, fp16 compute, double quantisation), as D-169 decided. An nf4
  host does not reproduce the fp16 reference vectors (cosine .977 < the client's 0.99 check). So a 4-bit host is
  checked against its own bundle, `models/encoder-gpu-nf4` (`precision: nf4`; 276 dev questions encoded in NF4 on a
  Kaggle T4, D-165).
  - The API then sets `NIZAM_GPU_ENCODER_DIR` to that bundle, with `NIZAM_GPU_ENCODER_URL` and
    `NIZAM_GPU_RERANKER_URL` pointing at the service.
  - `./nz export` and restore carry the nf4 bundle beside the fp16 one (`infra/scripts/encoder-bundle.sh`; same
    model and commit as the active GPU generation, or refused). Round trip checked.
- **Proof** (`tools/kaggle/gpu_service_kernel.py`, Kaggle 2× T4, 27 Nov): the service started with both models, then
  the real clients (`RemoteEncoder`, `RemoteReranker`) were built against it, so their own same-space checks ran.

  | Check | Result |
  |---|---|
  | Encoder check (nf4 refs) | passed; cosine min and mean 1.0 over 40 dev questions |
  | Reranker check (Spearman ≥ 0.98 vs the bake-off) | passed |
  | Load (download + both models) | 288 s |
  | Question encode p50 / p95 | 125 / 133 ms |
  | Rerank 10 / 50 passages × 1,600 chars | 3.8 s / 21.4 s |
  | VRAM after load / peak, both cards | 19.8 / 25.0 GiB (encoder ~5 GiB, reranker ~15 GiB + activations) |

- **Reading:**
  - The service is correct.
  - On a T4 it is too slow: 50 reranked passages, the served GPU depth, take 21 s against docs/10's p95 < 4 s. The
    depth is measured next (D-180).
  - Both models need ~25 GiB at peak, so one 24 GB card is marginal: a 48 GB card or two 24 GB cards fit.
- The HTTP contract is tested through the real clients against fake backends: `tests/test_gpu_service.py`, 4 tests.
  A faithful service passes; a wrong encoder or a reversed reranker is refused.
- Kaggle uploads of folders need `KG_DIR_MODE=zip` (`kg.sh dsup`); the kernel unpacks a zip that Kaggle keeps.
- Where: nizam/inference/gpu_service.py; tests/test_gpu_service.py; tools/kaggle/gpu_service_kernel.py, kg.sh
  (`gpusvcpush`, `KG_DIR_MODE`); infra/scripts/encoder-bundle.sh; /mnt/e/nizam-data/models/encoder-gpu-nf4.

### D-179 · 2026-11-27 · The app's law search: POST /v1/search and POST /v1/citations/resolve
Area: L6 API (docs/07 §B2, the contract's `search` group: "search returns scope and degradation") · Status: standing
- **`POST /v1/search`** takes `{q, as_of?, territory?, limit 1..20}` and returns L3's ranked units,
  `nizam.retrieval.rerank.ranked`.
  - The path is chosen by configuration: the 8B GPU path when the GPU service is configured, else the CPU path.
  - `mode` says which path served (dense generation, reranker model@revision and device) and any degradation.
  - Each result carries:
    - `provision_id` and `version_id`;
    - a citation rendered from the record (`render_citation`, INV-1);
    - heading, law, kind, year and jurisdiction;
    - a 420-character snippet read through `operative_provision` at `as_of` (INV-5);
    - `via_citation`.
  - A unit with no record-rendered citation is not shown.
- **Search is discovery, not an answer** (INV-2 governs `POST /v1/answers`, L4 onwards). The response is
  `kind: law_discovery` with a fixed note: not legal advice and not an answer.
- **Scope rule** (the docs did not set one; proposed and recorded here):
  - a territory searches its own law plus federal law;
  - ICT's law is federal law, so ICT searches federal law only;
  - no territory searches every place's law.
  - Extent at the place is the view's job, through `nzq.territory`.
- **A court-decision question** (the statute veto's `source` finding, D-170) is not searched. It returns
  `refer_to: "precedent"` with no results, and the app sends it to `/v1/precedent/search`.
  - A question about another country's law (`place`) is not searched either: Pakistani sections listed for it would
    read as its answer.
  - Other findings (time, records, statistics, live figures) are reported in `scope_findings`, with the gate's
    public reason and suggestions, and the search still runs: the law on the matter is still worth finding.
- **`POST /v1/citations/resolve`** takes `{citation, as_of?, territory?}` and resolves the text with the citation
  grammar (`nizam.storage.citations`, D-097, D-127).
  - A resolved unit is returned only when the view serves it at that date and place. Otherwise it is
    `unresolved: not_operative`.
  - A citation naming no law ("Art. 199") stays unresolved, as D-127 rules.
  - Text with no citation in it is a 422.
- **Serving details:**
  - `create_app` registers the routes when it builds its own repositories; fake-repository tests leave them off.
  - The development CORS origin now allows POST.
  - A background warm-up loads the encoder and reranker at start: the cold first search took 14.6 s, about 2 s
    warm on the laptop's CPU path (27 Nov 2026).
- **Seen on real queries, not yet changed:**
  - A law held in two copies (the federal and a provincial MFLO; the PPC's "(Under Review)" compilation copy, D-135)
    appears twice. Both stay served. Each later copy carries `copy_of`, the rank of the first: same title without
    brackets or years, same year, same label without spaces or hyphens. The app may group them; collapsing copies
    remains a version-modelling item.
  - "PAKISTAN PENAL CODE, 1860, clause 489-F" is a unit segmented as a clause: a corpus item.
  - CPU Roman Urdu ranking is weak: "talaq ke baad iddat" puts Hudood s.7 first.
- The responses are typed models (`SearchPage`, `LawHit`, `SearchMode`, `ScopeNotice`, `CitationPage`,
  `ResolvedCitation`), so the app's Dart contract is generated from them (`tools/generate_library_contract.py`).
  - Regenerating it also brought `openapi/library-preview.json` up to date with the precedent routes; it had drifted
    since D-118.
  - `--check` passes; `flutter analyze` is clean.
- Where: nizam/api/search.py, nizam/api/library.py; tests/test_search_api.py (10 tests, against the database);
  tools/generate_library_contract.py, openapi/library-preview.json, apps/mobile/lib/contracts/library_models.g.dart.

### D-174 · 2026-11-27 · S2, the precedent gate: a precedent context is cited only when it passes
Area: L5 precedent (docs/ANSWER-COMPOSITION §5 stage 3 step 6; INV-2) · Status: standing (draft gold; provisional)
- The rule was fixed before any score: `evals/results/precedent-gate-rule-2026-11-27.json`.
  - Unit: the first 5 judgments `context_for` presents (law join off, D-173).
  - Label: a necessary gold judgment among them. It under-counts: the gold names some answering judgments, not
    all, so precision is a lower bound.
  - Features: top, margin, agree, binding_top.
  - Fit: leave-one-family-out ridge logistic regression per profile (the statute gate's functions). τ is set for
    0.90 answered precision, falling back to 0.80, with at least 10% coverage, or no calibration ships.
- A forum veto runs first: the question asks what a named forum held, and the forum is not a recorded court (a
  tribunal, a family court, an ombudsman) → `COURT_NOT_HELD`, before any search.
  - `gate.forum_asked`: question words match in any case; the forum keeps its capitals.
  - The first version missed a capital "What". The fix was found on dev's tribunal case, before the fit.
- Served: `context_for(gate=True)`, the default.
  - A passed context is `gated=True` and may be cited.
  - Otherwise a `PrecedentAbstention` (`INSUFFICIENT_PRECEDENT`, `PRECEDENT_GATE_UNCALIBRATED`,
    `NO_PRECEDENT_FOUND`, `COURT_NOT_HELD`) with its nearest judgments apart, as leads.
  - A profile with no fit never passes. Calibration: `nizam/domain/precedent/gate_calibration.json`.
- Fitted on dev (89 cases: 87 scored, 1 vetoed, 1 empty):

  | Profile | Features | τ | Out-of-fold answered precision | Coverage of sufficient |
  |---|---|---|---|---|
  | CPU | `top` | .462 | 1.0 (14 of 14) | .311 (14 of 45) |
  | GPU (8B) | `top` | .489 | 1.0 (14 of 14) | .298 |

- Test, read once (57 cases):

  | Profile | Passed | Wrong | Answered precision | Coverage of sufficient | Unanswerable declined |
  |---|---|---|---|---|---|
  | CPU | 5 | 0 | 1.0 [.57, 1.0] | .192 | 2 of 2 |
  | GPU | 5 | 0 | 1.0 [.57, 1.0] | .179 | 2 of 2 |

  The tribunal veto and before-coverage both held.
- Reading: a cautious gate, as intended. An answer cites judgments for about one precedent question in five and
  otherwise says no judgment answers clearly enough, with the leads apart.
  - Coverage will rise as the gold is completed by the legal review (the label under-counts) and as ranking
    improves.
  - Intervals are wide at 57 cases.
- Where: nizam/domain/precedent/gate.py, context.py; evals/precedent_gate.py; tests/test_precedent_context.py
  (14 tests); evals/results/precedent-gate-{rule,fit-dev,test-cpu,test-gpu}-2026-11-27.json, features files.

### D-171 · 2026-11-27 · The CPU reranker fine-tuned on the courts' citations: ranks better, not adopted (its gate answers a quarter as often)
Area: L3 retrieval (CPU profile; ADR-2's fine-tuned reranker) · Status: standing; the model is kept, not served
- Training data (`tools/rerank_train_pairs.py`):
  - A query is a sentence of a released judgment citing a provision the linker resolved, with every statute and
    case citation cut out.
  - Each group is the served CPU slate (hybrid, bge-m3) at the build date, in the court's territory. Positives are
    the slate units holding a provision the sentence cites. Negatives are up to 7 of the slate's first 20 other
    units, none overlapping a unit the paragraph cites. Passages are cut at 800 characters, as served.
  - Excluded:
    - the Supreme Court (ai-train=no, D-144);
    - the Balochistan High Court (a robots.txt-disallowed path, D-139);
    - judgments with names withheld (D-131);
    - the precedent golden judgments and their cases (D-133, D-168);
    - sentences in a reporter's headnote style (D-120).
  - Every other court's robots.txt was read on 27 Nov. None restricts training (SHC's states no signal).
  - Result: 3,970 groups (train 3,631, val 339, split by judgment), from 10,000 sampled sentences. Uploaded as a
    private Kaggle dataset, checked private (D-170).
- Training (`tools/kaggle/rerank_train_kernel.py`, T4):
  - Model: mmarco-mMiniLMv2-L12 at the served revision; 2 epochs; listwise softmax cross-entropy; lr 2e-5.
  - Early stopping on val: MRR .540 → .775.
  - Exported int8 per channel, as D-101 did (fp32 correlation .997, 119 MB).
- Measured, served CPU path, paired bootstrap:

  | Split | NDCG@10 | MRR@10 | recall@10, @50 |
  |---|---|---|---|
  | law dev (276) | .510 → .539, +2.9 [+0.6, +5.2] | +3.9 [+0.8, +7.1] | unchanged (it reorders the first 10) |
  | test, read once (174) | .446 → .481, +3.5 [+0.9, +6.2] | +4.6 [+1.1, +8.2] | |

  Latency is unchanged (rerank p50 780 against 851 ms).
- The gate (D-106 procedure; GPU and unreranked calibrations unchanged by the refit):
  - Fitted on dev, the new model's scores separate sufficient bundles less well. The fit chose feature set `top`
    with τ .927.
  - Out-of-fold coverage of sufficient cases: .13, against .54 for the current model.
  - On test (read once):

    | Model | Passed | Answered precision | Coverage of sufficient | Wrong answers |
    |---|---|---|---|---|
    | Fine-tuned | 15 of 195 | .933 [.702, .988] | .147 | 1 |
    | Current (D-111) | 55 | .909 [.804, .961] | .516 | 5 |

  - Unanswerable recall: 1.0 for both.
- Decision: **not adopted**. The CPU profile keeps the current reranker and calibration.
  - Better order does not reach the reader, because the gate would answer a quarter as many questions at a
    precision the intervals cannot tell apart.
  - Lowering the 0.95 target would change the gate's rule after reading test (D-102 forbids it).
- Kept:
  - the model, in `/mnt/e/nizam-data/models/reranker-ft1`, not shipped;
  - the candidate calibration, in `evals/results/gate-calibration-candidate-ft1.json`;
  - the tooling.
- Next, if taken up: a retrain with a pointwise term beside the listwise loss, so the scores stay comparable across
  questions (what the gate reads). Measured on dev first. A new test read needs its own decision.
- Also: `evals/gate_eval.py --calibration` (a candidate, without touching the served file).
  `evals/merge_gate_features.py` now compares a veto by what it decided (code, kind, matched words), not its
  wording (D-170 had reworded one).
- Where: tools/rerank_train_pairs.py, tools/kaggle/rerank_train_kernel.py, tools/kaggle/kg.sh (`rrtrainpush`),
  tests/test_rerank_train_pairs.py; evals/results/rerank-ft-{dev,test}-cpu-{base,ft1}.json,
  gate-fit-dev-ft1-2026-11-27.json, gate-test-ft1-2026-11-27.json, gate-calibration-candidate-ft1.json.

### D-173 · 2026-11-27 · S1, the precedent context: built; the law join measured and not adopted
Area: L5 precedent (docs/06 §5) / L3 precedent search · Status: standing (dev only; test not read)
- Built (D-172's S1):
  - `nizam/domain/precedent/` (L5, docs/01 Figure 20): `context_for(question, as_of, forum, seed) →
    PrecedentContext | PrecedentAbstention` (`COURT_NOT_HELD`, `NO_PRECEDENT_FOUND`).
  - It calls precedent search once. It adds the forum's authority per judgment, adverse status as at as_of
    (`JudgmentRead.adverse_status`), a version note per seed unit (`version_notes`), coverage, and `interprets`:
    which of the answer's sections each judgment cites.
  - Adverse status: a lawyer-verified overruling, per incuriam, disapproval or reversal on appeal excludes the
    judgment, recorded in the trace. A machine reading is carried as `awaiting_review`.
  - `gated=False`: the result is discovery until the precedent gate (S2) exists. Nothing may be generated from it
    (INV-2).
  - `seed_from()` takes the units of a passed statute context, or the units the statute gate found nearest; a veto
    gives none.
- Measured: the law join, where the statute units choose judgments. Precedent dev v2, 87 answerable cases, paired
  bootstrap against search alone.
  - Seeds: the passed statute bundle (20 of 89 cases pass the CPU gate), or the served statute order's first 10
    (all 89).
  - Uses: a fifth RRF generator ordered by the question (`citing_paragraphs_by_question`, Hamming on the same sign
    bits) or by treatment and date, or only a vote for judgments already found, like D-154's binding vote.
  - No form helped:

    | Profile | Variant | hit@10 | MRR@10 | recall@50 |
    |---|---|---|---|---|
    | CPU | passed bundle, question order | +0.0 | −2.7 [−6.1, +0.1] | +0.0 |
    | CPU | passed bundle, role order | −1.1 | −2.5 | +0.0 |
    | CPU | discovery, question order | −4.6 [−10.3, 0] | −5.9 [−10.6, −1.7] | −1.5 |
    | CPU | discovery, role order | −6.9 [−13.8, −1.1] | −6.1 | −0.4 |
    | CPU | passed bundle, vote | −1.1 | −3.2 [−7.0, −0.1] | +0.0 |
    | CPU | discovery, vote | −1.1 | −4.9 [−9.7, −0.7] | +0.0 |
    | 8B | discovery, question order | +0.0 | −4.1 | −2.9 [−6.9, 0] |
    | 8B | discovery, role order | −1.1 | −3.7 | −3.6 [−7.5, −0.6] |
    | 8B | discovery, vote | −2.3 | −3.1 | −0.6 |

  - The one gain: provision questions on the 8B rose .636 → .727, which is one case.
- Why D-172's study over-predicted (+7 to +8 points of candidate recall): it counted a judgment found if it was
  anywhere among ALL judgments citing the units, often hundreds. The served search keeps 50, and the join's picks
  displace better ones.
  - Questions naming a section already reach those judgments through the "cited" generator.
  - Citing the same section is not a relevance signal beyond what the search's other generators read.
- Decision:
  - The join is off by default (`context_for(law_join=False)`; `search(context_provisions=None)` is exactly the
    D-167 search). The seed still marks `interprets` and the version note, so the answer packet knows which
    judgments apply its sections.
  - ANSWER-COMPOSITION §5 stage 3 carries an as-measured note.
  - The code stays, with its options, for a later measurement: the 8B provision case, or a larger dev set.
- Where: nizam/domain/precedent/; nizam/retrieval/precedent.py (`context_provisions`, `law_order`, `law_use`);
  nizam/storage/judgment_read.py (`citing_paragraphs_by_question`, `adverse_status`, `version_notes`);
  evals/precedent_eval.py (`lawctx`, `--law-context`, `--law-seed`, `--law-order`, `--law-use`);
  tests/test_precedent_context.py; evals/results/precedent-lawjoin-dev-*.json.

### D-172 · 2026-11-27 · Law and precedent in one answer: the composition design (proposed)
Area: L3–L6 (docs/01 §5, docs/05, docs/06) · Status: **proposed**, for the team's review before L4 starts
- Asked by the owner (27 Nov): research how to combine the law and judgments with reasoning, then write it down.
  The design is `docs/ANSWER-COMPOSITION.md`.
- Measured for it (`evals/law_precedent_join_study.py`, dev splits only):
  - 72.6% of statute-dev gold units are cited by some judgment, 43.2% interpreted, quoted or challenged.
  - On precedent dev, "law first, then the judgments citing it" reaches the gold judgment in 45.2% of cases alone.
    Added to precedent search, candidate recall rises .712 → .795 (CPU) and .767 → .836 (8B). It is strongest on
    provision questions (.91).
  - Only 8.4% of judgment → law links carry a dated version, so "the court read an earlier text" can seldom be
    told.
- Proposed:
  - Seven stages: route, law evidence (L3), precedent evidence (L5 `IPrecedent.contextFor`: law join + search,
    time, authority, treatment, version note, own gate), sealed packet, claim-graph generation with an
    `interpretation` block, verification (exists, faithful, applies), display.
  - A precedent abstention on a law question becomes a coverage-limit block, not an answer abstention.
  - Authority words are rendered from L5's finding, never written by the model.
  - Statute text controls a disagreeing paragraph, shown as a conflict.
  - Equal binding conflicts are shown, not resolved.
- Contract changes proposed, not made: `IPrecedent.contextFor` (docs/06), block kind `interpretation`
  (docs/05), L6 orchestration order (docs/01).
- Next slice if agreed: S1, the precedent context in L5, measured on precedent dev v2.
- Why: the external audits (doc §4) find the same failure everywhere: a real citation that does not support the
  claim, worst on jurisdiction- and time-specific questions. The design checks support per claim and keeps as_of,
  territory and authority deterministic.
- Where: docs/ANSWER-COMPOSITION.md; evals/law_precedent_join_study.py;
  evals/results/join-study-2026-11-27.json.

### D-170 · 2026-11-27 · The statute search's "court decision" veto names precedent search; every Kaggle upload is checked private
Area: L3 retrieval (docs/04 §8) / tooling · Status: standing (owner asked for both, 27 Nov)
- The statute search's source veto (D-102) still told readers "Court judgments are not in the library yet". That
  was false since D-116 (64,273 judgments released by D-157).
  - The veto stays. The statute search (`retrieve()`) answers from statutes only. A question asking what a court
    decided must not be answered from sections, and INV-2's two values are unchanged.
  - Its public reason now says the search answers from the law itself and that a court's decision is answered by
    searching the judgments. Its first suggestion is to search the court judgments.
  - The abstention's gate record carries `refer_to: "precedent"`. The caller (L5/L6, not built yet; no API route
    serves `retrieve()`) can send the question to `/v1/precedent/search`. This is a route for the caller, never a
    retry inside L3.
  - The statute golden sets' judgment questions still correctly expect this search to abstain. Their "why" notes
    ("no judgments yet") are history and are not rewritten.
- Kaggle (owner: "I don't want them public"): both accounts were checked on 27 Nov. Every one of the 46 datasets
  and 81 notebooks answers 403 to a visitor with no credentials.
  - Control: a known public dataset answers 200. Kaggle reports ours `isPrivate: true`.
  - Every upload since October was created private. `kg.sh` never passes `--public`, and every kernel's metadata
    sets `is_private: true`.
  - Now `kg.sh dsup` asks Kaggle after each upload and exits 3, loudly, if the dataset is not private. `kg.sh
    privacy` repeats the no-credentials check over a whole account.
- Where: nizam/retrieval/scope.py (`source_veto`), nizam/retrieval/gate.py (`PUBLIC`, `retrieve`),
  tests/test_gate.py; tools/kaggle/kg.sh (`dsup`, `privacy`).

### D-169 · 2026-11-27 · The 4-bit question encoder passes the reranked check: the GPU host serves it in 4-bit
Area: L3 retrieval / deployment (GPU host) · Status: standing (closes D-165's open condition)
- D-165 required that before a 4-bit (NF4) question encoder serves, the reranked path is measured once, as ADR-1d
  did. Now measured, on law dev (276 questions):
  - The served GPU path: the citations-then-dense slate, 50 units at 1,600 characters, Qwen3-Reranker-8B. The 8B
    reranker scored the 15,417 distinct pairs of both slates on Kaggle, split across the two accounts
    (`ds-lawrr-union`). `lexical_benchmark --impls ranked` replays them with fp16 and with 4-bit question vectors.
  - Results, paired bootstrap, 4-bit minus fp16:

    | Metric | fp16 | 4-bit | Difference, 95% CI |
    |---|---|---|---|
    | NDCG@10 | .813 | .815 | +0.2 [−1.1, +1.4] |
    | MRR@10 | .778 | .780 | +0.2 [−1.0, +1.4] |
    | recall@10 | .937 | .938 | +0.2 |
    | recall@50 | .953 | .955 | +0.2 |

  - ADR-1d's bound is 2 NDCG points after reranking. The 4-bit encoder's whole interval lies within ±1.4.
- Decision: the GPU host runs the question encoder in 4-bit (NF4). The owner's rule (26 Nov) applies: 4-bit if the
  difference is barely any.
  - It needs half the VRAM (6.9 GiB peak against about 13.9) and is 32 ms slower per question on a T4 (D-165). The
    passages stay fp16-made, with no re-embedding.
  - fp16 and 8-bit remain allowed. The precision in use is recorded with the host's deployment, as D-165 set.
- Also measured: the 8B profile on the widened precedent dev split (D-168), 89 cases, with question vectors
  encoded on Kaggle in fp16 (`bundle-precedent-v2-fp16`; the 35 questions shared with D-166's bundle encode
  identically).
  - Overall: hit@10 .655, MRR@10 .422, recall@50 .784, paragraph@10 .534. The CPU profile's figures are .609,
    .392, .739 and .600.
  - By stratum, the 8B profile lifts named provisions (.364 → .636) and issues (.609 → .674). Urdu stays .429 and
    authority .25.
  - Temporal falls (.60 → .20), but on 5 cases. It is the next thing to read.
- Where: evals/results/lawrr-dev-gpu-{fp16,nf4}.json, precedent-eval-dev-v2-gpu.json;
  /mnt/e/nizam-data/rerank/ds-lawrr-union (pairs, joined scores).

### D-168 · 2026-11-27 · The precedent golden set widened to 145 cases (set 2), split so set 1's families never move
Area: L3 evaluation (docs/10 §4, PRECEDENT-MODEL §6) · Status: standing (draft gold: A0 authoring + A3 resolution;
legal review A1/A2 and κ still need two human annotators)
- Decision: `evals/golden/build_precedent2.py` adds 87 cases in 39 new families (FP2-*) to set 1's 58, for 145.
  - Every court held is covered: SC, LHC, SHC, PHC, IHC, FSC, FCC, AJKSC and the GB SAC and CC.
  - Strata: issue 37, case lookup 15, provision 11, Urdu and Roman Urdu 10, temporal 6, authority 6,
    unanswerable 2.
  - It leans on the paths D-133 found weak. Case numbers are typed as lawyers type them ("CP 5364/2024 Supreme
    Court", "IHC W.P. No. 2155/2026"). Named provisions and Urdu-script questions are the other two.
- How gold is found: as set 1 (D-133). A plain SQL text match lists paragraphs, dated judgments first, and the author
  reads the paragraph in full. It is never found by the precedent search it measures.
  - Each proposition states what the court held, not counsel's argument.
  - Every necessary paragraph is checked by regex against its released text. Every necessary judgment existed at the
    case's as_of. The GB Chief Court case is asked on 27 Nov, because the undated judgment exists from its landing
    (D-124).
  - FSC, FCC, AJK and GB cases ask no authority question (forum None): `expected_status` reads Arts. 189 and 201 only.
- Unanswerable: two tribunals the corpus does not record, the Federal Service Tribunal and the Customs Appellate
  Tribunal (`court_not_held`). This is the open case D-157 named.
- The split (`evals/precedent_eval.py split`): a family already placed keeps its side. New families are placed by
  the same sha256 rule among themselves, first 60% dev.
  - The old code ranked new families among all families and rewrote the rule text, which would have dropped the
    hand placements D-138 to D-157 recorded. Now the rule text is kept and extended.
  - Every set 1 family kept its side. Set 2 has 23 families in dev and 16 in test, with one tribunal case on each
    side.
  - New totals: dev 89 cases (49 families), test 57 (33).
- Baseline, dev v2, CPU profile (`evals/results/precedent-eval-dev-v2-cpu.json`):
  - Overall: hit@10 .609, MRR@10 .392, recall@50 .739, paragraph@10 .600; 1 of 2 abstain cases declined.
  - By stratum (hit@10): case lookup 1.0 (14), issue .609 (46), temporal .60 (5), Urdu .429 (7), provision .364
    (11), authority .25 (4).
  - The new test cases are not read. The 8B profile's question vectors are being made on Kaggle
    (`ds-q8-precedent-v2`, texts only, no gold).
- Why: 58 cases were too few to tell the weak paths apart. Set 1 had 5 Urdu cases in all, so one case moved an
  Urdu figure by 20 points or more. A decision on precedent ranking needs intervals that exclude zero.
- Where: evals/golden/build_precedent2.py, golden-pk-v1-precedent2.draft.{jsonl,md}, split-precedent-v1.json;
  evals/precedent_eval.py (`make_split`).

### D-167 · 2026-11-27 · Precedent reranking measured and not adopted; candidate blends confirmed per profile; precedent search 21% faster
Area: L3 retrieval (precedent, statutes) / performance · Status: standing (dev only; test not read)
- **Precedent reranking (not adopted).** `evals/precedent_rerank.py` takes the served search's 50 judgments per dev
  question, each with the paragraph it was found by. It scores them with Qwen3-Reranker-8B on Kaggle (`rrpush`;
  new `KG_TASK` instruction: "retrieve the court judgment passages that answer it"; the statutes' instruction is
  unchanged by default).
  - Results, 35 answerable:

    | Order | hit@10 | MRR@10 | recall@10 | paragraph@10 |
    |---|---|---|---|---|
    | search | .714 | .444 | .700 | .478 |
    | reranked | .600 | .412 | .567 | .605 |
    | search and rerank fused | .686 | .427 | .643 | .500 |

    It is the same for the 4-bit and CPU slates.
  - Why: the reranker judges a judgment by one paragraph, while search ranks it on several (and on the binding vote
    D-154 adds). The reranker chooses paragraphs better and judgments worse. It is also 26.5 s for 50 passages on a
    T4.
  - Open: keep search's judgment order and use a fast reranker to choose which paragraph of each judgment to show.
- **Blending, statutes:** on law dev (276), `cited_dense` (citations then dense, no BM25 windows) minus hybrid,
  paired bootstrap 95% CI:

  | Profile | NDCG@10 | recall@10 | recall@50 |
  |---|---|---|---|
  | 8B fp16 | +10.9 [+6.2, +15.4] | +9.8 | −0.2 [−2.4, +2.0] |
  | 8B 4-bit | +9.1 [+4.7, +13.5] | +7.1 | +0.9 |
  | CPU (bge-m3) | −3.6 | −7.8 | −8.0 [−12.5, −3.4] |

  The GPU profile is also about 250 ms faster.
  - This confirms D-101's served slate (`rerank.SLATE_WINDOWS = {"gpu": False, "cpu": True}`), now without the
    reranker too: `retrieve()` already serves it on both profiles. No code changed. `candidates()` called directly
    stays hybrid; the benchmark gains a `cited_dense` impl.
- **Blending, precedent:** without its BM25 generator, recall@50 falls 5.7 points (CI [−12.9, 0.0]) on both the 8B
  and CPU spaces, so precedent search keeps BM25. Unlike statutes, its dense space does not cover what BM25
  finds.
- **Latency:** precedent search now records per-stage ms in its trace. Dev p50: BM25 ~1,000, dense ~490,
  statutes-cited ~195, coverage ~125.
  - The BM25 window asks the index alone. `kind` and `decided_on` were predicates pg_search read from the heap
    for every candidate, about 110k buffer reads. Now it over-fetches and filters in Python.
  - Coverage is cached per process, keyed by the release's fingerprint (latest created_at and retired_at, and the
    row count), so a landing or re-read refreshes it.
  - On dev every metric is identical (hit@10 .714, MRR .444, recall@50 .790, paragraph@10 .478), and p50 drops
    2,111 → 1,660 ms (−21%).
- Where: evals/precedent_rerank.py; tools/kaggle/rerank_kernel.py (`__TASK__`); tools/kaggle/kg.sh (`KG_TASK`);
  evals/lexical_benchmark.py (`cited_dense`); nizam/retrieval/precedent.py (`stage_ms`, `bm25=`, `_coverage`
  cache); nizam/storage/judgment_read.py (`bm25_paragraphs`); evals/results/precedent-rerank-dev-qwen3-8b.json,
  blend-law-dev-*.json, blend-precedent-dev-*.json.

### D-166 · 2026-11-26 · The 8B judgment space is loaded, and precedent search reads it with the GPU encoder
Area: L2 storage / L3 retrieval (precedent) · Status: standing (results of D-158)
- Loaded: four Kaggle runs (24 shards, two accounts; about 12 passages/s, 0.73–0.77 h a shard, no non-finite row)
  gave 760,516 judgment vectors. 2,876 exported chunks were skipped, removed by re-reads during the run, as the
  loader's text-compare rule (D-158) intends.
  - A one-shard top-up gave the 10,324 chunks made since (the FSC landing, re-reads). Its dev questions
    reproduced the generation at cosine 1.00000.
  - Every judgment chunk now has its generation-2 vector, and `ix_judgment_chunk_embedding_gpu_hnsw` was built in
    182 s.
- Measured on precedent dev (35 answerable), with the 8B question vectors from Kaggle replayed
  (`precedent_eval --gpu-vectors`), against the CPU space:
  - hit@10 .686 → .714;
  - MRR@10 .422 → .449;
  - recall@50 .738 → .790;
  - leaks 0.
  The sample is small, and test was not read. The served path uses the GPU space wherever `NIZAM_GPU_ENCODER_URL`
  is set (D-158), and the CPU space otherwise, marked.
- Incident: the loader's HNSW build (maintenance_work_mem 1 GB, parallel workers) filled the container's 1 GB
  `/dev/shm` while relink /10 ran beside it.
  - The relink stopped at 45,500 of 64,273 with `DiskFull` and rolled back whole, so nothing was half-written.
  - It was restarted alone.
  - Rule kept: an index build of this size runs on its own, never beside a relink.
- Where: tools/load_judgment_embeddings_gpu.py; judgment_chunk_embedding_gpu; evals/results/quant-precedent-dev-*.json.

### D-165 · 2026-11-26 · The question encoder may run in 8-bit or 4-bit; the stored fp16 vectors are not re-embedded
Area: L3 retrieval / deployment (GPU host) · Status: measured, decision for the serving host
- Question: can a quantized Qwen3-Embedding-8B encode questions against passages embedded once in fp16, so a smaller
  GPU serves it and nothing is re-embedded?
- Measured on a Kaggle T4 (`tools/kaggle/query8b_quant_kernel.py`, bitsandbytes 0.50.2; `kg.sh q4push`):
  - Vectors against fp16, on 108 generation dev questions:
    - 8-bit cosine min .973, mean .996, signs 97.3%;
    - 4-bit (NF4) min .910, mean .977, signs 93.1%.
    Neither meets the same-space rule (cosine ≥ 0.999), as expected. The search results decide.
  - Memory and speed (single question, T4):

    | Encoder | VRAM | p50 |
    |---|---|---|
    | fp16 | about 13.9 GiB peak per card | 87.6 ms |
    | 8-bit | 8.0 GiB peak | 233.5 ms |
    | 4-bit | 6.9 GiB peak | 119.9 ms |

    Quantization saves memory and costs speed on this card.
  - Law dev, all 276 questions; paired bootstrap of the difference from fp16, 95% CI:
    - 8-bit: no difference on any metric (dense NDCG@10 +0.2 [−0.8, +1.1]; hybrid recall@50 −0.4 [−1.4, +0.7]).
    - 4-bit, hybrid (the served candidates): no difference (NDCG@10 −0.1 [−1.1, +0.8]; recall@50 −0.9
      [−2.4, +0.4]).
    - 4-bit, dense alone: recall@50 the same (+0.2), ranking lower (NDCG@10 −1.9 [−3.4, −0.5]; MRR@10 −2.2
      [−4.0, −0.5]).
  - Precedent dev (8B judgment space): fp16 hit@10 .714, recall@50 .790; 8-bit .714, .795; 4-bit .743, .776.
    Indistinguishable at 35 questions.
- Decision: the corpus vectors stay fp16-made, with no re-embedding.
  - The serving host may run the question encoder in fp16 (default), 8-bit (no measurable loss, slower), or 4-bit
    (half the VRAM; candidates' recall unchanged; dense-only ranking about 2 points lower, which the reranker
    reorders anyway).
  - The choice is the host's VRAM, recorded with the host. This is a measured, recorded exception to the
    same-space rule for the question side only. Passage vectors are always embedded at the generation's own
    precision.
  - Before a 4-bit encoder serves, the reranked path is measured once as ADR-1d did. Fine-tuning is not
    needed for this (the user's question, 26 Nov).
- Where: tools/kaggle/query8b_quant_kernel.py; tools/kaggle/kg.sh (`q4push`);
  evals/results/quant-statute-dev-{fp16,int8,nf4}.json, quant-precedent-dev-*.json.

### D-164 · 2026-11-26 · Fewer unresolved law citations: a judgment's own short forms, schedule articles, hyphens, six aliases
Area: L1 precedent (linking) / L3 citation path · Status: standing
- The survey (law_not_held, 26 Nov) read the largest unresolved names. Four causes were found, each with a rule
  that guesses nothing.
  - **A judgment's own short form.** "Section 19 of the 2001 Ordinance" is the most common unresolved form: thousands
    of citations, printed as a bare year. The same year is a different law in each judgment, so it is never an
    alias.
    - The judgment defines it: "Financial Institutions (Recovery of Finances) Ordinance, 2001 ('the 2001
      Ordinance')", "(hereinafter 'the 2017 Act')". `judgment_linking.defined_short_forms` reads each judgment's
      definitions before its citations.
    - A definition counts only when the full name before it has the same year and kind. One defined for two laws in
      a judgment is dropped.
    - A citation printing the year and that kind resolves to the full name (`law_basis` inherited, "defined in this
      judgment").
    - One fixed reading: "the 1973 Constitution" is the Constitution of Pakistan.
    - Sampled on 400 judgments: 1,333 of 1,976 bare-year citations read through a definition, and the names read
      right ("1940 Act" → Arbitration Act 1940).
  - **A schedule's article.** "Article 151 of the First Schedule to the Limitation Act" names the Limitation Act, and
    the unit is looked for in its First Schedule.
    - The copies differ: Punjab's marks it (`.sch_FIRST_SCHEDULE`). The federal copy marks its Second and Third but
      keeps the First's articles as sections, where "29" is both s.29 and Article 29.
    - So a unit inside the marked schedule of that ordinal is taken. In a copy that does not mark it, the label is
      taken only if it is the law's only unit of that label. A shared label is never chosen between: a test caught
      Article 29 resolving to Punjab's s.29 before the rule read schedule units of any kind.
  - **A hyphen a title prints.** "Cooperative Societies Act" printed, "Co-operative" titled: the title search reads
    the hyphen as two words. A fixed list of such words (co-operative, pre-emption, co-ordination, re-organisation) is
    tried. A Sindh judgment now resolves to Sindh's copy.
  - **Six reviewed aliases** (sheet `law-aliases-2026-11-26-d164`, read; the loader verified each), each recorded
    with the passage read:
    - IRRO 2001 → Islamabad Rent Restriction Ordinance;
    - C.A.A. Ordinance → Pakistan Civil Aviation Authority Ordinance 1982 (not the Chhamb Area Ordinance offered);
    - PM&DC Act 2022;
    - S.B.P. Act → SBP Act 1956;
    - Telecom Act → Pakistan Telecommunication (Re-organization) Act 1996;
    - I.C.T.-L.G. Act → ICT Local Government Act 2015.
    "DHA Act" is ambiguous (Islamabad, Lahore and Karachi each have one), and NEPRA's federal Act is not held (only
    a Punjab copy). The 40 bare-year rows are left to the short-form rule.
- Retrieval's citation fast path is the same resolver. The golden citation set is unchanged: full 400 + 5 alternates
  of 406, alias 100/100, bare 77/77, WRONG 0.
- Linker /10 (with D-162) relinked every judgment (26–27 Nov):
  - statute citations resolved 324,530 → 329,141 of 437,377;
  - "law not held" 31,085 → 26,299;
  - case citations resolved 33,047 → 34,153;
  - reviewed aliases 322, resolving 13,439 citations.
  Audit 59/59; tests 2,675 passed.
- Not done here, with reasons:
  - The Representation of the People Act 1976 (850 citations) is not held: Pakistan Code fails its TLS check.
  - The Punjab Local Government Act 2013 (317, repealed) has an official PDF and is an acquisition, a law landing
    with its own pipeline.
  - The Sindh Land Revenue Act 1967 (242) has no official text: an owner question.
- Where: nizam/storage/judgment_linking.py (`defined_short_forms`, `short_form_of`, `FIXED_SHORT_FORMS`);
  nizam/storage/citations.py (`_SCHEDULE_OF`, `_schedule_units`, `_HYPHENS`); nizam/workers/judgment_links.py (/10);
  docs/alias-review/law-aliases-2026-11-26-d164.*, fill_2026-11-26-d164.py; tests/test_citation_forms.py,
  test_judgment_parse.py.

### D-163 · 2026-11-26 · Facets, first slice: subject_matter for laws by title rule, and a judgment's subjects from the laws it cites
Area: L2 data model (docs/03b facets) / L3 precedent filter · Status: standing (docs/03b §8.1's first step)
- Decision: migration 0147 adds `taxonomy_version`, `instrument_facet` (docs/03b §6.1) and `judgment_subject`.
  - The last is proposed here: docs/03b defines no judgment facet. A judgment's areas are read from the laws it
    cites, so precedent can be filtered by area.
  - jurisdiction and instrument_type are columns already, and life_stage is read as at a date through
    `operative_provision`. None is copied, where it would go stale.
- subject_matter v1 (`nizam.storage.facets`): 22 areas, assigned only where the short title decides (§8: "rule where
  the short title decides; classifier otherwise"), with the words that decided it. A title that decides none is
  unassigned, never guessed. Each value carries its vocabulary version.
  - Read by sampling 40: 37 right before three fixes. A body's "constitution" ("Prosecution Service (Constitution,
    Functions and Powers)") is not the Constitution; "Sugar Factories Control" is not labour law; "Public Health
    Engineering" rules are not health.
  - Built: 5,335 of 10,809 laws assigned after the fixes (5,398 before them), family 132 laws, tax 633, …
- A judgment's subjects: the subjects of its resolved statute citations, weighted by role (interpreted, challenged
  or quoted 3; cited 2; charge 1). A subject with at least a third of the weight is kept, with its share. Built over
  41,424 judgments after relink /10 (family 660 on the first build).
- Search: each precedent hit carries `subjects`, and `subject=` narrows to judgments in that area, as a named court
  does (a user's filter, not a ranking change).
- Audit A37: every value is in its version's vocabulary, over released laws and judgments, under one builder.
- Open, by docs/03b §8.1: competence, legal_origin and the citizen_situation taxonomy (hand-curated, ~70
  advocate-hours); provision-level facets; a classifier for the unassigned half.
- Where: infra/postgres/migrations/0147_facets.sql; nizam/storage/facets.py; nizam/workers/facets.py;
  nizam/retrieval/precedent.py (`subject`); nizam/api/precedent.py (`SUBJECTS`); tools/audit/criteria.sql (A37);
  tests/test_facets.py.

### D-162 · 2026-11-26 · The courts' own citations widen the law-report index: neutral citations, the Islamabad listing, Lahore's file names
Area: L1 precedent (links) · Status: standing (extends D-150)
- Decision: the citation grammar reads the courts' neutral citations as citations: the Supreme Court's "2022 SCP
  313", the Lahore High Court's "2015 LHC 3623", the Islamabad High Court's "2020 IHC 146" (judgments print 223,
  167 and 8 of them). The law-report index takes three more of the courts' own sources (`reporter_index/2`):
  - the Supreme Court listings' neutral column, which was "not read" before (3,980 cells);
  - the Islamabad listing's own citation for each judgment it lists ("2023 PTD 603", "2015 CLC 1066"; "Citation
    Awaited" is not read);
  - the Lahore High Court's file names, which are its neutral citations ("2021LHC3320.pdf" is "2021 LHC 3320", the
    form its judgments cite). Only names of exactly that form are read.
- Built: 14,281 citations (2,195 before): LHC 8,011, SCP 3,098, SCMR 1,601, PLD 703, CLC 211, …
  - 217 claimed by two decisions are dropped, never chosen between.
- Checked by reading 12 neutral citations in judgments against the judgment indexed. Seven are confirmed by the
  parties printed beside the citation ("Coca-Cola" with "Coca Cola"; "Rehana Nazir v. DPO Gujrat" with "… v.
  District Police Officer"), and none contradicts.
- Linker /10 (with D-164) resolves the citing references, and treatments (D-160) follow them.
  - After the relink: 14,150 distinct citations indexed, and 33,739 citing references resolved through the index.
  - Case citations resolved in all: 34,153.
  - Treatments: 498 (applied 479, distinguished 19).
- Where: nizam/storage/judgment_linking.py (`_SERIES`); nizam/workers/reporter_index.py (/2: `ihc_listed`,
  `lhc_named`); nizam/workers/judgment_links.py; tests/test_judgment_parse.py.

### D-161 · 2026-11-26 · Struck-down and repugnant provisions: machine candidates for a lawyer, served only once verified
Area: L1 precedent → L2 serving (`invalidated_by`) · Status: standing (PRECEDENT-MODEL §4.3, §2.2; docs/03b)
- Decision: a judgment's own words striking down a provision, or declaring it repugnant to the Injunctions of Islam
  (Art. 203D), become a machine candidate. Only a lawyer-verified review changes what `operative_provision` serves.
  Migration 0146 adds:
  - `judicial_invalidation_candidate`, derived by `nizam.workers.invalidation_candidates`. It covers every
    resolved statute citation of a released judgment whose sentence the grammar
    (`nizam.storage.treatment.invalidation_of`) reads.
  - `judicial_invalidation_review`, append-only evidence. A verified row must give the provision (a reviewer may
    correct the candidate's), its extent (`whole`, or `words` with the words read down), the effective day (the
    decision's or the day it names, Art. 203D(2)(b)) and the appeal state (203D(2) proviso).
    - It is keyed by the sentence's words, the citation as printed and the reading, so it survives a judgment's
      re-read and a law's re-segmentation.
  - `mv_provision_invalidation`: the latest reviews that are verified and `whole`. `operative_provision` stops
    serving such a unit, and everything under it, from its effective day, as it does a repealed unit (0102).
    - A `words` extent does not remove the unit.
    - `tools/refresh_serving.py` refreshes the snapshot.
    - `invalidation_coverage` stays `not_tracked`, because only judgments held are read.
- The grammar, measured by reading:
  - The Constitution (and the AJK Interim Constitution and GB Order) is never the invalidated instrument. Its
    Article is the measure ("unconstitutional, against Article 25") or the jurisdiction ("struck down … under
    Article 199").
  - Refused, each seen in the first read:
    - a party's prayer ("prayed that section 4C … be declared unconstitutional");
    - a power or hypothetical ("can be struck down", "if Section 6 … is declared void");
    - "need not be struck down";
    - an order made under a provision ("the order passed under Section 552 Cr.P.C is declared void").
  - Each candidate is marked `own` (the court's act: "are hereby declared repugnant") or `reported` (another
    decision's act: "were declared repugnant in PLD 1994 SC 1"). A report names the decision a reviewer then
    reads.
- Built: 134 candidates (struck down 121, declared repugnant 13; own 90, reported 44). Examples:
  - the FSC Riba judgment's SBP Act s.25(2)(a);
  - NAB Ordinance s.9(b) (PLD 2001 SC 607, reported);
  - CrPC s.197 and Limitation Act s.28 (reported repugnant);
  - Punjab Pre-emption Act provisions.
  No review exists yet, so nothing served changed: 0 units in the snapshot.
  - After relink /10: 140 candidates (struck down 127, declared repugnant 13; own 92, reported 48).
- Review: `invalidation_candidates --sheet docs/invalidation-review` writes the sheet, with the FSC listing's own
  "law challenged" and remarks for FSC judgments. `tools/invalidation_review_load.py` appends a lawyer's decisions
  and refuses a verified row without its provision, extent or day.
- Read: the "cases on this section" route (`/v1/law/provisions/{id}/judgments`) carries `judicial_status`. It states
  only verified readings, with extent and effective day, and counts the candidates awaiting review.
  - The same route now lists the judgments construing the provision first: interpreted, challenged or quoted, then
    cited, then charged under it. Within each, an apex court's come before a High Court's, then the newest. It
    listed newest first before, so a passing mention ranked above a construction.
- Proof: `tests/test_judicial_invalidation.py`, in a transaction rolled back.
  - A candidate alone changes nothing.
  - A verified whole-unit review stops the unit being served from its effective day.
  - A review cannot be changed or removed, and a verified one must say what it establishes.
- Audit A36: candidates only over the release; the snapshot exactly the verified whole-unit reviews; one builder.
- Where: infra/postgres/migrations/0146_judicial_invalidation.sql; nizam/storage/treatment.py;
  nizam/workers/invalidation_candidates.py; tools/invalidation_review_load.py; tools/refresh_serving.py;
  nizam/storage/judgment_read.py (`judicial_status`); nizam/api/precedent.py; tests/test_judicial_invalidation.py,
  test_treatment.py; docs/invalidation-review/.

### D-160 · 2026-11-26 · Case treatments are read from the citing court's own words; negative ones wait for a lawyer
Area: L1 precedent (links) / L5 citator groundwork · Status: standing (PRECEDENT-MODEL §2.1, built by grammar)
- Decision: for every resolved case citation of a released judgment, the sentence holding it is read by
  `nizam.storage.treatment`.
  - A treatment read is a `case_treatment` row (0145), derived by `nizam.workers.case_treatments`. Every row is a
    machine candidate.
  - Vocabulary §2.1's, with polarity a fixed map: applied, followed, approved (positive); explained, distinguished
    (neutral); overruled, per_incuriam, disapproved (negative). "Doubted" is not read: here "doubt" is the benefit
    of the doubt far more often.
- Why the grammar is strict, from a survey of the 33,047 resolved case citations:
  - "the objection is overruled";
  - "X was overruled in Y" (a third case's treatment);
  - "in the following manner";
  - counsel's "relied upon" and "contended … per incuriam".
  The court's own words in the citation's sentence are required, and a sentence reporting a party's case is never
  a treatment.
- Measured by reading (author check, 26 Nov), with each misleading form dropped before the rule was kept:
  - passive "approved" read 0/4 ("the census is approved");
  - "it was explained in X" is X explaining the law;
  - passive "followed" was mostly a third case following X;
  - "is distinguishable" read 6/6 and 6/6 in two samples, and present-tense "reliance is placed upon" 12/12.
- A structural rule: a court bound by another cannot overrule, disapprove or hold per incuriam that court's case.
  Both negatives first read were High Courts reporting the Supreme Court ("PLD 2009 SC 460 was per incuriam …"). A
  negative reading by a court ranked below the treated court is therefore skipped as a report (court_class: apex
  above shariat and high courts).
- Built: 487 treatments (applied 469, distinguished 18), no negative one.
- Review: `case_treatment_review` is append-only evidence (trigger), keyed by the evidence sentence's words, the case
  treated and the treatment, so a decision outlives every rebuild.
  - `case_treatments --sheet DIR` writes the negative readings awaiting review; `tools/treatment_review_load.py`
    appends a reviewer's decisions.
  - A negative treatment is shown only when lawyer_verified (§2; docs/06 §5.1). Until then the cited-by item
    counts it as `treatments_awaiting_review`.
- Read: each cited-by item (`/v1/precedent/judgments/{id}/cited-by`) carries `treatments`.
- Audit A35: rows only over released resolved citations; each review status the latest review; one builder.
- Limits: treatments are found only where a case citation resolves (33,047). Wider law-report indexes (D-161 on)
  widen them. Run order: after judgment_links.
- Where: infra/postgres/migrations/0145_case_treatment.sql; nizam/storage/treatment.py;
  nizam/workers/case_treatments.py; tools/treatment_review_load.py; nizam/storage/judgment_read.py
  (`citing_judgments`); tools/audit/criteria.sql (A35); tests/test_treatment.py, test_cited_by.py.

### D-159 · 2026-11-26 · Appeal chains are linked to the judgments below, and a judgment shows its later history
Area: L1 precedent (links) / L6 API · Status: standing (PRECEDENT-MODEL §3.5's `lower_judgment_id`, built)
- Decision: `judgment_lineage` (the parser's reading of "against the judgment dated … passed by the Lahore High
  Court in Cr.A. No.652-J of 2016") is resolved to the case below, and to its judgment where exactly one held
  decision of that case is of the printed date.
  - Stored in `judgment_lineage_link` (0143), derived and rebuilt by `nizam.workers.lineage_links`. A parser row is
    never updated in place.
  - The court below is the one printed. An AJK or GB apex court's "the (…) High Court" is its one court below
    (AJKHC, GBCC), marked `sole_court_below`. The Supreme Court's bare "the High Court" names none and is not read.
  - The case line is read by the case grammar every reader uses, in the court below's own forms, so a lineage and a
    citation of one case give one key.
  - No date is inferred. An undated copy, or several decisions with none of the printed date, is `case_held`, with
    the case and no judgment.
  - Keys are not loosened. "123-J" (the jail register) and "123" stay different cases; 23 such near-misses were
    left unmatched.
- First build (2,318 lineage rows of released judgments): 73 resolved to the judgment below, 112 to its case only.
  - 1,472 name a case the corpus does not hold (LHC 670, PHC 276, AJKHC 176, …): only a slice of each High Court's
    decisions is held.
  - 307 name a court not recorded (service tribunals, "this Court"); 354 are not read.
- A second, labelled source: the Islamabad High Court's listing records the Supreme Court's later outcome for 44 of
  its judgments (Upheld 37, Set Aside 5, Remanded 2; D-156 kept those fields).
  - `judgment_recorded_outcome` (0144, `nizam.workers.recorded_outcomes`) holds 42 of them for released
    judgments, as the court's own words, with the date and the Supreme Court file it links.
  - Our appeal chains find none of the 42, because those Supreme Court decisions are not held: each source covers
    what the other cannot.
- Read: `JudgmentRead.later_history(judgment_id, as_of)` and
  `GET /v1/precedent/judgments/{id}/history?as_of=`. Each item says its source (`upper_judgment` or
  `court_record`) and whether it singles out this judgment or only its case.
  - Only what the court above had decided by `as_of` is shown.
  - A court record carries no citation, since no upper judgment is held to render one from (INV-1).
  - A reversal read by machine (set aside, reversed, modified, remanded) is listed with its outcome withheld,
    "awaiting lawyer review", until `lawyer_verified` (PRECEDENT-MODEL §2; docs/06 §5.1).
  - Affirmed, dismissed and leave-refused outcomes are shown.
  - A court's own listed outcome is its published record, not a machine reading, so it is shown, labelled as the
    court's record.
- Audit A34: every lineage row of a released judgment is linked once; none outside the release; a judgment below is
  a released decision of the case named; recorded outcomes are of released judgments; one builder.
- Run order after a landing: judgment_cases, then lineage_links and recorded_outcomes, then reporter_index and
  judgment_links.
- Open, measured not decided: 83 undated judgments below are dated by the court above's printed "judgment dated …",
  inside their own bounds. Taking that date would be a new dating rule (D-124 takes only the judgment's own print).
  It is left for its own decision.
- Where: infra/postgres/migrations/0143_judgment_lineage_link.sql, 0144_judgment_recorded_outcome.sql;
  nizam/workers/lineage_links.py, recorded_outcomes.py; nizam/storage/judgment_read.py (`later_history`);
  nizam/api/precedent.py; tools/audit/criteria.sql (A34); tests/test_lineage_links.py.

### D-158 · 2026-11-26 · Judgment chunks are embedded in the GPU generation's space (Qwen3-Embedding-8B), beside their CPU vectors
Area: L2 storage / L3 retrieval (precedent) · Status: standing (results to be recorded when the runs are loaded)
- Decision: every judgment chunk also gets the GPU generation's vector (generation 2, Qwen3-Embedding-8B @1d8ad4ca,
  D-099), the space statute chunks already hold (chunk_embedding_gpu).
  - One generation per device stays shared by laws and judgments (D-121's rule for the CPU side), so one question
    vector searches both.
  - Why: for statutes, the 8B space lifted hybrid recall@50 from .76 to .96 and Urdu to 1.0 (D-099). Urdu
    precedent questions are the weak path on the CPU space (D-133, D-137).
- Storage: migration 0141 adds `judgment_chunk_embedding_gpu`. It holds a chunk id (`ON DELETE CASCADE`: a re-read
  rebuilds chunks with new ids, and their vectors go with them), the generation and `bits bit(4096)`. Its HNSW
  index is built by the loader after the first load.
- The run: `tools/judgment_embed8b_export.py` writes the chunks lacking a GPU vector (763,392 on 26 Nov) in
  embed_inputs.py's format, with the generation's dev questions.
  - The unchanged shard kernel (`embed8b_kernel.py`) runs 24 shards as four Kaggle runs, two per account.
  - `KG_BITS=1`, new: the kernel saves each shard as packed sign bits (512 B a row, not 8 KB). That is exactly
    what bit(4096) stores, so nothing kept is lost, and the download is about 390 MB, not 6.3 GB.
- The loader (`tools/load_judgment_embeddings_gpu.py`) refuses unless:
  - the shards verify (tools/kaggle/shards.py);
  - the runs are the active GPU generation's model, commit and template, and their dev questions reproduce its
    vectors (cosine ≥ 0.999);
  - every exported chunk that still exists and lacks a vector has exactly the passage text the run embedded,
    compared character for character.
  A chunk removed by a re-read during the run is skipped, and one made since is a later top-up. The rule is the
  statutes' "exactly the chunks lacking", made safe for a run that takes hours while judgments land.
- Audit A33: every row is of the active GPU generation, and once the table holds any row every judgment chunk has
  one.
- Search: `precedent.search` with a 4096-dimension encoder (the GPU host's service, or precomputed question vectors
  in evaluation) searches `judgment_chunk_embedding_gpu`. Until its vectors are loaded it searches the CPU space,
  and the trace says so; it is never passed off as the GPU path.
  - `evals/precedent_eval.py --gpu-vectors` replays 8B question vectors made on Kaggle (q8push), as the statute
    benchmark does.
- Where: infra/postgres/migrations/0141_judgment_chunk_embedding_gpu.sql; tools/judgment_embed8b_export.py;
  tools/load_judgment_embeddings_gpu.py; tools/kaggle/embed8b_kernel.py (`BITS`); tools/kaggle/kg.sh
  (`KG_BITS`); nizam/storage/judgment_read.py (`dense_paragraphs_gpu`); nizam/retrieval/precedent.py;
  evals/precedent_eval.py; tools/audit/criteria.sql (A33); tests/test_precedent_query.py.

### D-157 · 2026-11-26 · The Federal Shariat Court's judgments are landed from its own site; a seat letter after a slash is part of a case number
Area: L1 precedent (acquisition, courts, case identity) · Status: standing (D-139's "crawl every court's own site")
- Source: federalshariatcourt.gov.pk. Its robots.txt disallows only /wp-admin/. It publishes four lists, read by
  `data/fsc_judgments_scraper.py` at 3 s a request:
  - the Shariat petitions table (`shariatjudgment2.2.php`, 160 rows), each with its case number, parties,
    citation, decision date, author, the **law challenged** and the remarks;
  - its criminal appeals (392) and Shariat suo motu (2), from the public `judgments_api.php` its own pages call
    with an empty search;
  - its landmark page (21, mostly the petitions again).
  - Result: 569 distinct files, 538 fetched; the court's server answers 404 for 29 and timed out on 2.
  - The law challenged is kept as the court's own words, in the listing. It is the evidence a later
    `invalidated_by` reading starts from (docs/03b; PRECEDENT-MODEL §4.3, lawyer-verified only), never itself a
    ruling.
- The court: it was already recorded (0118, Art. 203C), and Art. 203GG's rule (authority_rule 6, 7) binds the High
  Courts and their subordinate courts on its Chapter 3A questions.
  - Migration 0142 adds its six case types as its headers and lists print them: Shariat Petition ("Sh.P."),
    Shariat Suo Moto, Criminal Appeal, Jail Criminal Appeal, Criminal Revision, Criminal Murder Reference. Case
    lines were observed on page 1 of 247 files (`fsc-case-forms.json`).
- **The case grammar reads a seat letter after a slash** ('Criminal Appeal No.01/K OF 2022'; Lahore's bail
  register 'Crl. Misc. No.853/B/2014'), as it read '-K' (D-128).
  - Measured over all 63,992 released case lines first: 106 read differently, all newly read (no year was read
    before), and **none that was read moves**. Three stay unread.
  - Parser /17; the 106 judgments were re-read with `--only` (LHC 95, IHC 6, SC 4, AJKHC 1).
- Parser /17 also names the court of a letter-spaced heading ("I N T H E F E D E R A L S H A R I A T C O U R T").
  The names are compared with the spaces taken out, only when such a run is printed and the plain match failed.
  - An OCR misreading ("COU~T", "FEDE~L") is not repaired. Those files are held: their text layer is an old OCR,
    and they wait for the OCR lane.
- Landed (`--court FSC --source-id pk-fsc-judgments`): 537 distinct files, **281 released**, 104 of them undated.
  - Held 137: 82 with a court name misread in an old OCR text layer, 35 with no JUDGMENT/ORDER heading, 15 at J3,
    5 unreadable.
  - Needs OCR: 98. Reprints, not landed: 15. Duplicates: 6.
- Every recorded court now has released judgments.
  - The golden set's last "court not held" case (P1-X04, FSC) is replaced by P1-I40, an answerable FSC question
    (the Riba judgment, Sh.P. 30-L of 1991, paras 46, 161, 140), kept in the test split as P1-I38 was.
  - The coverage-gap test now looks for any recorded court with no judgment.
  - P1-X06 ("before coverage") moves from 1 January 1995 to 1 January 1980: the FSC's judgments reach back to
    27 May 1981.
  - P1-X07, a second before-coverage case (1 June 1979), is added to the test split, so abstention is still
    measured on test (docs/10).
  - Open: a court the corpus does not record (a family court, a tribunal) is not yet a typed coverage gap.
- Where: data/fsc_judgments_scraper.py; infra/postgres/migrations/0142_fsc_case_types.sql;
  nizam/storage/case_key.py (`_ITEM`); nizam/corpus/judgment.py (/17, `_court`); tests/test_judgment_case.py,
  test_judgment_parse.py, test_precedent_query.py; evals/golden/build_precedent1.py, split-precedent-v1.json.

### D-156 · 2026-11-26 · The Islamabad High Court's judgments are landed from the court's own listing
Area: L1 precedent (acquisition, courts) · Status: standing (D-139's "crawl every court's own site")
- Source: mis.ihc.gov.pk lists the decisions the court marks "approved for reporting" and "important" through its own
  public JSON service, `ihc.asmx/srchDecisionClms`, by case year. There is no captcha and no login, and robots.txt
  is absent.
  - `data/ihc_judgments_scraper.py` read case years 1990–2026 at 3 s a request: 3,515 decisions. 3,437 files were
    fetched in two runs. Of the 78 not fetched, 47 are refused with an HTTP error and 31 loop on a redirect, at the
    server.
  - Kept from the listing: the court's own record (case number, bench, author, listed date, subject, section,
    citation identifiers, and the Supreme Court's later appeal status and result).
  - Never kept: the headnote fields `O_IHC_HEADNOTE` and `O_SC_HEADNOTE` (D-120).
- The court: it was already recorded (0118, Art. 198). Art. 201's high-court rule (authority_rule 4, 5) already
  reaches its subordinate courts in ICT.
  - Migration 0140 adds its 21 case types as its headers print them: `tools/observe_case_forms.py` over 1 in 3
    files, with the number found printed in 894 of 1,090 headers. The observer now also reads the listing's
    'Type-num-year' form.
  - Short forms never seen printed ("t r", "m r", "str") are not recorded.
- Parser /16 reads its "ANNOUNCED IN AN OPEN COURT ON 17.04.2023" line. The same form dated 25 undated Lahore
  judgments, which were re-read with `--only`.
  - The blank form ("Announced in the open Court on this ______ day of May 2025") dates nothing. It is how most of
    the court's uploaded copies close.
- Landed (`--court IHC --source-id pk-ihc-judgments`): 3,424 distinct files, and **2,736 released**, 1,243 of them
  undated and 1,237 marked approved for reporting.
  - Held: 370 (164 with no header or a misread one, e.g. "ISTAMABAD", "ISLAMABADHIGH"; 135 with no
    JUDGMENT/ORDER heading; 71 at J3).
  - Needs OCR: 291. Reprints, not landed: 18. Duplicates: 9.
  - Links: 26,598 statute citations and 2,973 case citations resolved in the new judgments. Privacy rebuilt: 1,888
    judgments with names withheld.
  - Released judgments in all: **63,992**, 14,164 undated.
- Checked against the court's listing: 2,685 of 2,743 judgments agree on case number (its digits) and year.
  - Most of the rest are files deciding connected cases (the header names one, the listing another), or an
    objection case numbered later as a writ petition.
  - A few are text-layer misreads ("2O13"). None is guessed.
- **The listing's date is not taken as a decision date.** It agrees with the printed date in 1,389 of 1,495 dated
  judgments, and 72 differ by more than a week, so it is not the date of decision. The 1,243 undated judgments stay
  undated under D-124; the listed date is kept in the listing.
- Golden set: P1-X02 ("the IHC is not held") is replaced by P1-I39, an answerable IHC question (W.P. 2904/2016,
  paras 13, 22), kept in dev as D-138 did.
  - Two test tripwires listing "the courts held" were rewritten as rules: the citation opens with its own court's
    name, and gold is never in a court the set declares not held.
- Chunks: 63,661 new judgment chunks are embedded on a Kaggle T4 (D-132, second account; the first was at its
  two-session limit), loaded with `--load`. The sweep found none missing.
- After: audit 54/54 pass; dev (35 answerable, with P1-I39) hit@10 .686, MRR@10 .42, recall@50 .738, leaks 0
  (`precedent-eval-dev-d156.json`).
- Where: data/ihc_judgments_scraper.py; infra/postgres/migrations/0140_ihc_case_types.sql;
  tools/observe_case_forms.py; nizam/corpus/judgment.py (/16); tests/test_judgment_parse.py,
  test_precedent_query.py, test_judgment_db.py, test_precedent_golden.py; evals/golden/build_precedent1.py,
  split-precedent-v1.json.

### D-155 · 2026-11-26 · A judgment "card" is not embedded: measured on dev, it does not help
Area: L3 retrieval (precedent) · Status: measured, not adopted
- The question: should a judgment's headers and titles be embedded, so that a judgment can be found by meaning as a
  whole and not only by its paragraphs?
  - The law side already does this. Every law chunk embeds its act title and heading path in its context prefix
    (D-098).
  - Judgment chunks embed their court and case line in their prefix (D-121). Parties are names and are not
    embedded.
- What was tried: one card per shown judgment (61,191), built from records only and with no names: court, case
  type, year (or "date not printed"), disposition, and the six laws it applies most with their four most-cited
  units. Each card was embedded with the CPU encoder (bge-m3 sign bits, 12.8 cards/s). Cards ranked by Hamming
  distance as a fourth RRF generator, voting at the judgment.
- Measured on dev (D-153 harness, 34 answerable cases):
  - hit@10 .588 → .559;
  - MRR@10 .334 → .315;
  - recall@50 .701 → .672;
  - p50 latency +540 ms.
  Seven cases moved, three of them down, and Urdu recall@50 fell .5 → 0. Test was not read.
- Why it fails: a card says what a judgment is about in a dozen words, and the questions ask what it holds. The
  laws a card names are already a generator, and a better one: the cited path reads them exactly.
- Kept: nothing in the schema. The prototype (`card_proto.py`, `card_eval.py`) and its vectors stay in
  /mnt/e/nizam-data/embed/cards/ (not released). The run is in evals/results/precedent-eval-dev-d155-card.json.

### D-154 · 2026-11-26 · For a forum, the judgments that bind it take one more vote in precedent search
Area: L3 retrieval (precedent) · Status: standing (the docs set no order by authority; this records one)
- Decision: when a precedent question is asked for a forum (`Subordinate(territory)` or a court), the fused
  candidates whose court binds that forum on `as_of` take one more reciprocal-rank vote, in their fused order
  (1/(60+n) for the n-th binding judgment).
  - Bindingness comes from the recorded rules (`authority.load`, Arts. 189, 201, 203, 203GG, A24), never from a
    court's name.
  - A persuasive judgment keeps its place, and none is removed: the same judgments come back, only reordered. The
    hit carries `binding` among its generators.
- Why: after the High Courts landed (D-138–D-148), the corpus held six times the judgments D-137 was measured on.
  Generic questions ("bail under 489-F", "a temporary injunction") then filled the first ten with other provinces'
  High Courts, ahead of the court whose rulings bind the reader. docs/PRECEDENT-MODEL §5 records which court binds
  which, and search had not used it.
- Measured on dev (D-153 harness):
  - hit@10 .588 → .676;
  - MRR@10 .334 → .415;
  - recall@10 .544 → .647;
  - recall@50 .701 → .730.
  Twelve cases improved and one fell: P1-F01, by design. A KP court's gold there is a Lahore judgment, persuasive
  for it, and binding Peshawar and Supreme Court judgments now come first; it stays within the first 50.
  - paragraph@10 fell .556 → .452, because the judgments that now enter the ten are found by a non-gold
    paragraph.
  - Leaks 0, p50 1.06 s.
- Test, scored once (21 answerable): hit@10 .667, MRR@10 .423, recall@10 .667, recall@50 .881, paragraph@10 .615,
  leaks 0.
  - D-137's reading was .65 / .371 / .625 / .90 / .75, on a sixth of today's corpus and 20 cases. It is not a paired
    comparison.
  - Provisional: the gold is a draft (A1/A2).
- Where: nizam/retrieval/precedent.py (`search`); tests/test_precedent_query.py;
  evals/results/precedent-eval-{dev,test}-d154.json (the dev baseline without the vote: -dev-d151.json).

### D-153 · 2026-11-26 · Precedent gold names the file read; a re-read is followed by its bytes
Area: evaluation (precedent golden set) · Status: standing
- Decision: a precedent gold unit's `judgmentDocumentId` names the file read when the gold was written. Both the
  builder (`evals/golden/precedent_common.py`) and the harness (`evals/precedent_eval.py`) resolve it through that
  document's sha256 to the judgment released now from the same bytes.
  - A gold paragraph is still found by its printed number and checked against its words, so a re-read can move an
    id but never what the gold says.
- Why: the D-146 re-read gave the gold judgments new documents. The harness then mapped every gold judgment to
  nothing, and the dev run of 26 Nov read hit@10 .18 (D-137's dev was .78). The loss was in the instrument, not the
  search.
- Done: `build_precedent1.py` was rebuilt at d7c1a94 with 0 problems and the same gold paragraphs. Some LHC gold
  judgments now carry the dates D-146 read.
  - Dev now reads hit@10 .588, MRR@10 .334, recall@50 .701 (`precedent-eval-dev-d151.json`). Below D-137's .78 on a
    sixth of the corpus: D-154 takes that up.
- Where: evals/golden/precedent_common.py (`_judgment`); evals/precedent_eval.py (`_doc_to_judgment`);
  evals/golden/golden-pk-v1-precedent1.draft.*.

### D-152 · 2026-11-26 · A paragraph number printed in Urdu digits is kept in Western digits
Area: L1 precedent (parsing) · Status: standing
- Decision: judgment parser /15 keeps a paragraph or footnote number printed in Extended Arabic-Indic or Arabic-Indic
  digits ('۱.', '۲.') as the number read, in Western digits ('1', '2').
  - The number is the one printed, so none is invented (INV-1).
  - Its form is the one every identifier takes, so "para 2" of the citation and of the stored row agree.
- Why: Python's `\d` reads Urdu digits, so parser /12 stored '۱'…'۷' as the printed numbers of one Lahore judgment
  (W.P. No.46741 of 2021, `2021LHC3320.pdf`). The test that numbers are digits 1–999 failed on it.
- Done: that one file was re-read with `--only`. Its earlier reading was retired, its 55 chunks re-embedded, and
  cases, reporter index, links and privacy were rebuilt. No released paragraph number is now outside Western digits.
- Where: nizam/corpus/judgment.py (PARSER /15); tests/test_judgment_parse.py.

### D-151 · 2026-11-26 · Law aliases, third sheet: 128 printed names read and tied to held laws
Area: L1 precedent (linking) · Status: standing (the D-134 process)
- Decision: the sheet `docs/alias-review/law-aliases-2026-11-26.csv` was read. It lists 181 printed law names that
  resolved to no held law, each seen in 3 or more judgments or 10 or more citations. For each, its forms, candidates
  and passages were read (decisions in `docs/alias-review/fill_2026-11-26.py`).
  - **128 aliases were loaded** (`law_alias`, 316 in all), and the loader verified each one. Examples:
    - SBCO / SBCA 1979 → Sindh Buildings Control Ordinance;
    - SCNS / Sindh CNS Act 2024;
    - SAA 2013 → Sindh Arms Act;
    - IPOP Act 2012;
    - "MSO 2001" → Pakistan Merchant Shipping Ordinance;
    - "DHA Order" → Pakistan Defence Officers Housing Authority Order 1980;
    - "Act IX of 1991" → Punjab Pre-emption Act 1991;
    - "ATC Act 1997" s.21-H → Anti-Terrorism Act 1997.
  - Each was decided from its passage. "MPO Ordinance" in Sindh judgments is the Maintenance of Public Order
    Ordinance (preventive detention), not the Motion Pictures Ordinance the resolver offered. "Sindh Tax Act, 1990"
    is the Sales Tax Act (the judgment speaks of FBR input-tax adjustment).
  - 53 were not aliased: not held 27, ambiguous 15, historical 7, foreign 2, not a law 2. Not held are the laws
    judgments cite that the corpus lacks: Sindh's own Land Revenue Act 1967, General Clauses Act, Maintenance of
    Public Order and Pure Food Ordinances 1960, Board of Revenue Act 1957, the federal CNS (Amendment) Acts 2022
    and 2024, the Azad Penal Code, and the AJK Civil Servants Act 1976. They are acquisition work, not aliases.
  - Two refusals by the loader were kept, never forced:
    - document 9361 holds three laws, so the KDA Order alias points at document 9246, which holds the Order alone;
    - SPP (REO) 2010's title search finds its amending Ordinance first, so it stays ambiguous.
- Why: D-134's process. An alias grows only from evidence a person reads.
- Where: docs/alias-review/law-aliases-2026-11-26.csv and fill_2026-11-26.py; law_alias.

### D-150 · 2026-11-26 · A law-report index from the court's own listing: reporter citations resolve to the case
Area: L1 precedent (linking, search) · Status: standing
- Decision: migration 0139 adds `reporter_citation`. Each row ties a reporter citation the Supreme Court publishes
  for its own judgment ('2026 SCMR 715', 'PLD 2016 SC 1', and the second series a cell may print) to that judgment
  and its lead case.
  - **Source:** the citation columns of its search listing (D-148) and of its "Last 25" listing (D-144).
  - **Builder:** `nizam.workers.reporter_index`. It rebuilds the table from the listings and the release.
  - **Key:** the judgment linker's own grammar and `judgment_linking.reporter_key`, with the court folded ('SC',
    'S.C.', 'Supreme Court' → SC), so the citing text and the listing agree by construction.
  - **One decision, several files:** a decision listed under several files (its short order and reasons, or connected
    cases decided together) keeps its citation when one claimant's case line covers every claimant's lead. Otherwise
    it is dropped, never guessed between: 53 dropped, 9 kept this way.
  - **Built on 26 Nov:** 2,195 citations (SCMR 1,601, PLD 554, …).
- **Linker /8:** a reporter citation resolves through the index to the case, and to its one decision where it has
  one, as a case-number citation does (D-125). Before this, all 174,657 reporter-style citations were 'not_held'.
- **Precedent search:** a question printing a reporter citation finds that case first, as a printed case number
  does (D-137).
- **Audit A32:** every row names a released judgment and a recorded case, every citation names one case, and one
  builder made the table.
- Identifiers only: no headnote or other reporter text is stored (D-120).
- Measured (relink /8, 26 Nov): 29,621 of 167,574 reporter citations in judgments now resolve to a case through
  the index. Before it, every one was 'not_held'. 2,065 distinct citations are indexed. Case citations resolved in
  all: 30,047 (426 by case number).
- Run order after a judgment landing: judgment_cases, then reporter_index, then judgment_links.
- Open: the court's own neutral citation ('2025 SCP 399', 3,815 rows) is not read by the grammar. It would key
  judgments citing it once they do.
- Where: infra/postgres/migrations/0139_reporter_citation.sql; nizam/workers/reporter_index.py;
  nizam/storage/judgment_linking.py; nizam/workers/judgment_links.py; nizam/retrieval/precedent.py;
  tools/audit/criteria.sql (A32); tests/test_precedent_query.py.

### D-149 · 2026-11-26 · A printed law name resolves by how well a title fits it, before the court's territory
Area: L3 retrieval / L1 linking (citations) · Status: standing (corrects D-128's ordering)
- Decision: `citations.resolve` searches laws whose title holds every printed word. For a name printed in a judgment
  or a question, with no code alias or reviewed alias, it now ranks the candidates by `name_fit` before the session's
  order (served, the court's territory, federal, reliance):
  1. the same name, once a province prefix, a year, plural endings and a one-word bracket (an acronym, "(ATA)")
     are set aside;
  2. the name as one run within the title ('Indian Limitation Act');
  3. its words in order with others between them;
  4. the words only somewhere. This is never a resolution.
  A bracket of two or more words is the law's own words, so it lends nothing to another name. 25 candidates are
  read, where 10 were before.
  A name printed as an acronym ("PEMRA Ordinance", "FIA Act", "OGRA Ordinance") is also read as the title's bracket
  acronym plus its kind. The fit is taken over both the short and the display title (`name_fit_any`). A plural is
  folded only for words longer than three letters ("Laws" → "Law", never "ss").
- Why: three wrong-law links were found on 26 Nov.
  - 48 Peshawar citations of "section 5 of the Limitation Act" had resolved to KP's School Bags (Limitation of
    Weight) Act 2020.
  - 12 AJK citations had resolved to an LLP adaptation Act.
  - 52 Sindh citations of "Sales Tax Act" had resolved to the Sindh Sales Tax on Services Act.
  The court's territory was preferred over the fit of the name. Retrieval's citation fast path is the same code, so
  a question asked with KP selected would have been misrouted too.
  - A first version of the rule refused acronym names and "Muslim Family Law Ordinance". The relink showed this, and
    the acronym and plural readings were added before the rule was kept.
- Measured: the golden citation set is unchanged (full 399 + 6 alternates of 406, the same one unresolved as on
  24 Nov; alias 100/100; bare 77/77; WRONG 0).
  - Every judgment was relinked under /8 on 26 Nov. Of 393,519 statute citations, 295,513 resolve, 24,426 name a
    law not held, and 79,586 are also linked to another copy. The privacy rebuild left 1,748 judgments with names
    withheld. A26, A29 and A30 pass.
- Where: nizam/storage/citations.py (`name_fit`, `name_fit_any`, `_fit_words`); nizam/storage/unit_search.py
  (`instrument_titles`); tests/test_name_fit.py; linker /8.

### D-148 · 2026-11-25 · The Supreme Court's judgment search is crawled in a visible browser with the owner present to answer any captcha
Area: L1 precedent (acquisition) · Status: standing (owner ruling; amends D-144's "open listing only")
- Decision: `data/scp_search_crawler.py` drives the search in a visible Chrome window on its own fresh profile, not
  the owner's. The owner is present, and if the site shows a captcha challenge, the owner answers it in that window.
  - Each search is the form's own submit, run in the owner's window.
  - Paging is the grid's own postback.
  - The script never solves, bypasses or replays a captcha token. The site's reCAPTCHA v3 scores the window as it
    would any visitor.
  - It runs one search per case year (2026 back to 1980) at 100 rows a page, 4 s apart. Every page is saved
    (`search/y<year>-p<n>.html`) and every row recorded with its judgment and upload dates (`search/rows.jsonl`).
  - Files neither archive holds are queued in the site archive's listing. They are downloaded by
    `data/scp_judgments_scraper.py` from the open `/Judgments/` folder and landed as D-144's were.
- Why: the owner ruled to crawl the search with a person answering any challenge. D-144 had read only the open "Last
  25" listing, which left the uploads of 7 Sep–3 Nov unreachable. The rows' judgment dates can also date Supreme
  Court judgments the archive holds as undated (D-124), as records, never guesses.
- Unchanged: robots.txt says ai-train=no, so this text never enters a training set (D-144). No headnote or reporter
  text is used (D-120).
- As run on 25 Nov:
  - The search lists 3,865 files across case years 1980–2026. No case is listed for 1980–1992 except one in 1993
    and six in 1996. No challenge appeared.
  - 3,737 of the listed files were already held: 3,711 in the September archive and 26 in the site archive.
  - Of the 128 new files, 124 were downloaded.
  - The file with a space and an "&" in its name ("ICA3 &4-2011DT2011.pdf") gets 400 from the server however its
    name is encoded. Three Const.P. 42 files on the September archive's retry list return 404.
  - 79 new Supreme Court judgments were released, 8 of them undated; 5 files need OCR and 2 are held.
  - Of 136 parsed files, 133 have a case number that agrees with the court's listing. One differs: CMAs 3685-3686
    of 2012 in HRC 7734-G of 2009, keyed to the HRC case, as the archive's other copy of that order is. Two listing
    rows print no number to compare.
  - The listing's judgment dates cover only 4 of the 316 undated Supreme Court judgments, so no "listed date" basis
    is added.
- Crawler lessons:
  - At 100 rows a page, responses were cut short, so it pages at 50.
  - An Urdu-version row's tagline can link the main judgment, so links inside taglines are not rows.
  - The refusal message sits hidden in every page, so only a visible one counts. The owner confirmed the stalls on
    25 Nov were the connection, not the site.
- Where: data/scp_search_crawler.py; E:/nizam-data/acquire/scp/search/.

### D-147 · 2026-11-25 · Sub-section (1) opens in GB Order ss.7, 51, 77 and 91, closing D-145's open item; rule F's third form
Area: L1 corpus (released-law repair) · Status: standing (closes D-145's open item)
- Decision: the four GB Order 2018 sections (doc 11635) that D-145 left open are read and recorded, and the law
  replayed with no law text changed: 742 → 746 provisions.
- Two shapes, each read on its page (renders under .artifacts/first-subsection-2026-11-25/renders):
  - **ss.7 and 91:** the heading runs to a second line, where the dash and (1) are printed and the sub-section's
    words follow ("void.-(1) Any law ..."). Rule F's first form already cuts that block; it had not been read.
  - **ss.51 and 77:** (1) closes the heading's line, and the words open the next line ("... circumstances.- (1)" /
    "The seat of a member ..."). **Rule F gains a third form** (`_K6_HYPHEN_SUB_AT_END`), tried only where neither
    earlier form finds a place: it cuts after the dash when (1) is the block's last text.
- s.51's clauses (a)–(e) now sit under s.51(1), where the page prints them; before, they hung on s.51 beside
  (2)–(4).
- Recorder trap: a reading whose locator line is the same text as an earlier patch's locator on that page is
  refused as "already recorded", even when it carries a different rule. Page 52's reading is therefore located by
  the heading's first line.
- Tests: tests/test_k6_rules_fg.py covers the second form (D-145) and the third.
- Where: nizam/corpus/segment.py; tools/evidence/first-subsection-2026-11-25/build_readings_d147.py and
  readings-d147.json.

### D-146 · 2026-11-25 · Parsers /13 and /14: orders with no heading open at their date line or wrapped column header; Sindh's header decision date; every court's undated judgments re-read
Area: L1 precedent (PRECEDENT-MODEL §3) · Status: standing
- Decision: three reads are added and one is refused.
  - **/13 `Order Dated:` opens an order that prints no heading.** A line that is only "Order Dated: <date>" (the GB
    Supreme Appellate Court's bench orders; some High Court orders) closes the header. The order begins after it, as
    an order of the court, and the line dates it (date_of_order, the /12 rule). It applies only where no heading,
    column header or author line is found. A date inside a sentence ("the impugned order dated ...") is never such a
    line.
  - **/13 the order sheet's column header, wrapped or misread.** "Date Order with signature of" / "Hon'ble Judge" over
    two lines; "srgnature"; "Judge" cut to "JUDG" or "jud" (Sindh).
  - **/13 author lines and dates:** "ZULFIQAR ALI SANGI, J;-" is an author line, but only as "J;-": a Sindh bench line
    prints "Muhammad Saleem Jessar J; Adnan-ul-Karim Memon, J;". A soft hyphen (U+00AD) separates a date's parts in
    some GB files ("08­06­2010").
  - **/14 Sindh's header line "Date of hearing & decision:" / "Date of hearing and Judgment:"** dates the judgment
    (date_of_decision), as "Date of hearing and order" already did. A hearing date alone never does.
  - **Refused: "FAZAL SUBHAN. J.-"** (a stop between the name and J). The Peshawar files that print it are OCR'd text
    layers, and their case lines read wrong: 17 of 21 differed from the case their own file name gives ("W.P No.
    79-A of 2015" read as 79-N/2019). They stay held for the OCR lane. A file name is evidence, never a source of
    the case key.
- **Re-read and landed (25 Nov):**
  - **/12 over every court's undated judgments** (8,488 files; Lahore was re-read under D-142): 88 gained a date
    (Sindh 68, Peshawar 16, the Supreme Court 4), and 2 Peshawar files were caught as law-report reprints. The AJK
    and GB courts' undated judgments print no decision date: a blank day ("__.01.2017", "-----1.2019") or only a hearing.
    They stay undated, bounded by the hearing or the case year (D-124).
  - **/13 over the 1,658 files held for 'no heading'**: 341 released (Sindh 248, GB SAC 86, Lahore 6, Peshawar 1), 6
    as duplicates of judgments already held. The rest stay held: separate opinions issued as files of their own (the
    Supreme Court), orders with no marker where their header ends, and OCR'd scans.
  - **/14 over the 632 undated files printing the line:** 602 Sindh judgments and 1 Lahore judgment dated.
  - **Released: 61,177 judgments** (60,826 before, plus 22 from the Supreme Court's site, D-144), **12,938 undated**.
- Why: these were the gaps D-142 left open. Each rule was read against a sample of the files it would release, before
  applying it.
- Open: undated Lahore (4,996) and Sindh (6,267) judgments, other header forms (a label and its date in separate
  columns), and the OCR lane for Peshawar's text-layer scans.
- Where: nizam/corpus/judgment.py (`_ORDER_DATED` as an opener, `_ORDER_COLUMNS`, `_AUTHOR`, `_D_NUM`/`DATE`,
  `_DATE_OF_DECISION`); tests/test_judgment_parse.py.

### D-145 · 2026-11-25 · Sub-Article (1) printed on its heading's line opens in the AJK Interim Constitution and the GB Order
Area: L1 corpus (released-law repair) · Status: standing (closes D-140's open item)
- Decision: where an Article or section prints its number, its heading closed by a dash, and "(1)" on one line, the
  reviewed rule `reviewed_hyphen_first_subsection` (rule F, doc 4450) cuts the block after the dash so that sub-Article
  (1) opens. Recorded by 30 page readings (tools/evidence/first-subsection-2026-11-25/), and both laws replayed and
  released again with no law text changed:
  - AJK Interim Constitution 1974 (doc 11875): 15 Articles (1, 5, 7, 12, 18, 19, 28, 30, 39, 42, 51, 51-A, 52, 53, 57);
    697 → 712 provisions.
  - GB Order 2018 (doc 11635): 17 sections; 725 → 742 provisions.
  - Clauses and provisos printed under (1) move into it: Art. 52(1)(a)–(b) had hung on Art. 52 itself, beside
    52(2)–(5); s.108(1)'s proviso had sat after s.108(4).
- **Rule F gains a second form**, tried only where its first finds no place, so a block it already cut keeps that
  cut. It accepts:
  - a note marker before or after (1) ("President.- 1[(1) There", "etc.- (1) 3[Subject", "Assembly.- 2[(1)] The");
  - a heading closed inside its amendment bracket ("quorum.-] (1) Subject");
  - a space before the dash, or an underscore for it ("Commission. – (1)There", "Jurisdiction._ (1) Without");
  - a line end anywhere in that run.
- Why: Art. 42(1), the AJK Supreme Court's own founding words, had no unit, so a citation of "Art. 42(1)" could resolve
  only to the whole Article (INV-4). Within each law it was mixed: 52 AJK Articles and 56 GB sections already had their
  (1).
- Open: GB ss.7, 51, 77 and 91 print the heading and "(1)" in one block and the sub-section's words in the next. The
  rule cuts within one block, so they are unchanged. Other laws may print the same shape; not surveyed. (Closed by
  D-147.)
- Note: both replays' recorded approval reasons read "D-144: …". That was the number before the Supreme Court crawl took
  it, and the reason is this entry. Afterwards, these were rebuilt:
  - the chunks: 16,589 re-cut and embedded on the CPU; the GPU vectors wait for the Kaggle run;
  - the law link tables;
  - judgment links pointing at retired provision ids: 8,606 judgments relinked, their law re-segmented here and in
    earlier replays;
  - 53 alias evidence passages, re-pointed.
- Where: nizam/corpus/segment.py (`_K6_HYPHEN_SUB_MARKED`); tools/evidence/first-subsection-2026-11-25/.

### D-144 · 2026-11-25 · The Supreme Court's own site is crawled through its open listing only; its text never enters a training set
Area: L1 precedent acquisition (D-139; PRECEDENT-MODEL §0, §7) · Status: standing
- Decision: the Supreme Court is crawled from what scp.gov.pk serves without a block
  (`data/scp_judgments_scraper.py`, surveyed 25 Nov 2026):
  - **www.supremecourt.gov.pk is refused.** It answers 403 to every path, robots.txt included (an Akamai denial).
    The court's site is www.scp.gov.pk.
  - **robots.txt** allows every path to a generic client and signals `search=yes, ai-train=no, use=reference`; it
    says nothing on ai-input. It disallows the named AI crawlers.
  - **The judgment search is not used.** /JudgmentsSearch is protected by reCAPTCHA, and a block is never
    circumvented (D-139). The September archive (`scp_judgments.zip`, 3,750 files) was gathered through that search
    with a captcha-solving browser extension. That route is not repeated.
  - **The open listing is /LatestJudgments**: the last 25 uploads, each row giving the case number, title, author
    judge, judgment date and upload date, and some a tagline. The crawler keeps every row it has ever seen
    (`listing.jsonl`), so running it regularly keeps the court current from now on.
  - **Files are fetched from /Judgments/<file>.pdf.** The September manifest's 16 failed files are served there under
    the same names. 12 were already held, 1 is fetched now, and 3 are gone (404: `const.p._42_*`).
  - The advocates' portal (portal.scp.gov.pk) needs a sign-in, and is not used.
- **Landed:** 26 new files (none already held), 22 judgments released, 4 of them undated, as printed. The gates held 3:
  - a file with no heading;
  - a header naming no court in its first lines;
  - a case line with no year (J3).
  1 is a scan for the OCR lane. The archive is `scp_site_judgments.zip` under source `pk-scp-judgments`.
- **Not reachable:** judgments uploaded between the September archive (7 Sep, 25 from 2026) and the current listing
  (the earliest upload in it is 3 Nov). The listing shows only the last 25 and the search is behind reCAPTCHA. Owner
  question: ask the court for access, or accept the gap.
- **ai-train=no is kept.** This court's text is searched, quoted and cited (search=yes, use=reference), but never put
  into a training or fine-tuning set. That includes the reranker fine-tuning ADR-2 plans: Supreme Court passages may
  be scored as evaluation gold, never trained on. Training data built later must filter on court SC (and
  `pk-scp-judgments`).
- Why: D-139's owner ruling covers the AI opt-out for search. The captcha and the training signal are lines the ruling
  did not cross.
- Where: data/scp_judgments_scraper.py; /mnt/e/nizam-data/scp_site_judgments.zip.

### D-143 · 2026-11-25 · The Government of Gilgit-Baltistan Order 2018 is repaired from page readings
Area: L1 corpus (released-law repair) · Status: standing (closes D-141's open item)
- Decision: the GB Order 2018 (document 11635, observation 15449, released with the D-113 GB drop) is re-segmented
  with 86 page readings (tools/evidence/gb-order-2026-11-25/build_readings.py) and released again: 725 provisions
  (723 before), 122 sections, S7 0. The GB courts' words (D-141) are still found (A24).
  - **82 folios set aside.** Each page prints its own number at its foot, and the text layer read it into the
    sentence crossing the page ("If in respect of any financial year it is found- 37"; also in s.75's Explanation
    and s.84(10)(c)). Test: the block is only the page's number, its lowest block, in the bottom quarter, inside a
    provision.
  - **The false Article 78 removed.** The wrapped line "Article 78 of the Constitution of Islamic Republic of Pakistan:"
    ends s.70(5)'s sentence (reviewed_text_unit), and its proviso ("Provided that the Federal Government shall provide
    funds to the Council") is s.70(5)'s. "78 GB Order" now resolves to s.78 alone.
  - **Parts IV and XI opened.** "PART. IV-THE GOVERNMENT" and "PART. XI-THE JUDICATURE" print a stop after PART, which
    the reviewed part opener now takes (only reviewed openers; D-140's quote rule beside it). ss.75–91 sit under Part
    XI, and s.74(3) ends at its own words.
  - **The Second Schedule opened** (reviewed_schedule_heading): it had been read into the First.
  - Left as printed: the copy prints no Part V heading (Part IV is followed by Part VI), and "CHAPTER" on page 4 with
    no number. No label is invented.
- Why: leakscan reported this law clean, yet it served page numbers inside the GB courts' own provisions and a false
  unit beside their binding rule. leakscan tests running heads, margin citations and notes, not folios or wrapped
  cross-references, which is open (a folio test would have found these).
- Where: nizam/corpus/segment.py (`_ro_label_rx` part: `part\.?`); tools/evidence/gb-order-2026-11-25/.

### D-142 · 2026-11-25 · The court sites' judgments are landed: AJK, GB, Lahore, Peshawar and Balochistan; parsers /11 and /12
Area: L1 precedent (PRECEDENT-MODEL §3, §7) · Status: standing (closes D-139's crawls)
- Decision: the archives D-139 crawled are landed through the ordinary gates.

  | Court | Files | Released (undated) | Held | OCR lane | Reprints |
  |---|---:|---:|---:|---:|---:|
  | AJK Supreme Court | 958 | 673 (220) | 72 | 147 | — |
  | AJK High Court | 262 | 203 (5) | 28 | 30 | — |
  | GB Supreme Appellate Court | 748 | 556 (416) | 161 | 21 | — |
  | GB Chief Court | 154 | 22 (5) | 7 | 124 | — |
  | Lahore HC (new on its site) | 5,141 | +4,079 | 648 | 145 | 263 |
  | Peshawar HC (new on its site) | 144 | +92 | 38 | 14 | — |
  | Balochistan HC | 2,000 | +0 | — | — | all |

  - **60,826 judgments released** (55,229 before): Lahore 8,057, Peshawar 2,680.
  - **Balochistan's own site adds nothing.** Its per-judge pages serve 2,000 files byte-identical to the law-report
    archive already held (2,000 distinct sha256 in 4,001 source rows): PLC, P Cr. L J, MLD and CLC reprints, which
    D-120 does not land. It stays at 30.
  - Peshawar: 46 links on the court's own pages serve no PDF (truncated file names); they are a gap at the source.
  - Lahore's site also serves law-report reprints (263, caught by the D-120/D-138 gates). The /12 re-read caught 17
    more among Lahore judgments released before and retired them.
- **Case types and names (0138)**, as each court's own headers print them, folded as the parser folds. The GB
  Supreme Appellate Court's "under objection" registers are their own numbering series, so they are their own types.
  Court alias keys are folded too (0137): "Gilgit-Baltistan" is "gilgit baltistan".
- **Parser /11** (dates as these courts print them):
  - the AJK and GB seats (Muzaffarabad, Mirpur, Kotli, Rawalakot, Gilgit, Skardu) sign a judgment
    ("JUDGE / Mirpur, / 22.01.2018"); a blank day ("__.04.2019") stays undated;
  - GB: "Date of detail judgment", "Date of delivery of detail judgment", "Date of detail order", "Announced:-";
  - a line that is wholly an order's own date ("ORDER DATED: - 21.03.2019") dates it, last in the order of evidence
    and never against a conflict. "impugned order dated …" inside a sentence never does.
- **Parser /12** (a case number on evidence only):
  - **Defect found in released records.** 30 Sindh judgments printed "CP D101of 2012" (register letter and "of"
    glued), and the year 2012 was taken as the case number. "CRIMINAL APPEAL UNDER SECTION 417 CR.P.C" (GB Chief
    Court) gave case number 417. "Criminal Appeal N~2019" gave 2019.
  - The shared case grammar (storage/case_key.py) now reads an upper-case register letter glued to its digits, so
    the judgment row and its case key still agree (D-138). A number with no "No.", no year and no reading by that
    grammar is no case number: J3 holds it.
  - The 285 released judgments with no case year were re-read: Sindh's 30 now read D-101 of 2012, and the
    section-number and garbled readings are held.
  - Lahore's "Dates of hearing" (plural) bounds an undated judgment from below, and "Announced in open Court today
    i.e. 02.02.2011" dates it. Every undated Lahore judgment was re-read (5,066).
- Open:
  - **Headingless bench orders** (court line, case line, "PRESENT:-" with counsel, then the order and the signatures,
    no "ORDER" heading and no author line) are held: about 1 GB Supreme Appellate Court file in 9, and many of
    Lahore's 356 such holds. Taking them needs a header-end rule.
  - Many GB and Lahore judgments print only a hearing date. They are released undated with the hearing as their
    lower bound (D-124), never guessed.
  - Undated judgments of the other courts, read before /12, have not been re-read for its plural-hearing and
    "today i.e." forms.
  - The 16,557 law chunks re-cut by post-replay step 2 (multi-expression laws get new ids on every run) and the new
    judgment chunks wait for the one Kaggle run (A27, and A21/A22 for the GPU space).
- Where: migration 0138; nizam/corpus/judgment.py (/11, /12); nizam/storage/case_key.py (`_LEAD`);
  tests/test_judgment_parse.py, tests/test_judgment_case.py; E:/nizam-data/acquire/work/ (land, re-read lists, logs).

### D-141 · 2026-11-25 · The AJK and GB courts are recorded; every binding rule names the territories its words reach
Area: L2 precedent data (PRECEDENT-MODEL §1, §1.4) · Status: standing
- Decision: four courts join the registry (migration 0137), each resting on words in a released law (A24):
  - **AJKSC**, the Supreme Court of Azad Jammu and Kashmir (AJK Interim Constitution 1974 Art. 42, observation 15688,
    released D-140) and **AJKHC**, the High Court of Azad Jammu and Kashmir (Art. 43);
  - **GBSAC**, the Gilgit-Baltistan Supreme Appellate Court (Government of Gilgit-Baltistan Order 2018 s.75,
    observation 15449) and **GBCC**, the Gilgit-Baltistan Chief Court (s.84).
  - D-139 said the GB Order was "to acquire". It was already released (landed with the D-113 GB drop); the GB
    Government portal's copy staged today has the same sha256 as the held file.
- **Binding rules** (`authority_rule`, basis `dated_text`, from the day each text is served: AJK 12 May 2026, the
  archived copy's capture; GB 12 Sep 2026):
  - AJK Art. 42-B: the Supreme Court binds "all other Courts in Azad Jammu and Kashmir"; Art. 44-B: the High Court
    binds "all courts subordinate to it", subject to Art. 42-B.
  - GB s.78: the Supreme Appellate Court binds "all other Courts in the Gilgit-Baltistan"; s.88: the Chief Court binds
    "all Courts subordinate to it", printed "Subject to Section 60" (likely a misprint for s.78; quoted as printed).
  - Neither text prints a superintendence clause ("supervise and control"), so no `court_superintendence` row is
    seeded for ajk or gb. Which High Court a subordinate court answers to is then unrecorded, and "courts subordinate
    to it" answers NotRecorded there. A rule reaching "all other courts in" the territory needs no such record.
- **Each rule now records the territories its words reach** (`authority_rule.territories`). Before this, the resolver
  read "all other courts" as every court in the registry. Seeding the AJK and GB courts would have made a Supreme
  Court of Pakistan decision "binding" on the AJK courts, an AJK Supreme Court decision binding on the Lahore High
  Court, and Art. 201 ("any decision of a High Court") a rule for the AJK High Court.
  - 0118's rules print "in Pakistan" (Arts. 189, 201, 203GG). They reach `fed` (the federation's own courts) and the
    territories Art. 1(2)(a)–(b) names: the four Provinces and the Islamabad Capital Territory.
  - The AJK rules reach `ajk`; the GB rules reach `gb`.
  - A rule speaks only for deciding courts inside its reach (a class rule included). A receiving court outside every
    applicable rule's reach is **NotRecorded**, with the reason, never NotBinding. Whether an AJK or GB court is a
    "court in Pakistan" under Art. 1(2)(c) is a legal question no record in the corpus answers.
- Why: courts are data and bindingness is a dated rule read from the text (D-116). A rule's printed place is part of
  its words; reading it as everywhere was the silent default the registry could no longer carry.
- Found: the GB Order 2018 as released had defects leakscan does not catch:
  - page numbers (folios) in 57 provisions, including s.75's Explanation and s.84(10)(c);
  - a wrapped cross-reference read as a unit `art_78` beside s.78;
  - Part XI's heading ("PART. XI-THE JUDICATURE") swallowed into s.74(3), so ss.75–91 sat under Part X.
  Its court rows quote clean words and cite by observation and label, so the repair replay kept them. Repaired the
  same day (D-143).
- Where: migration 0137; nizam/storage/authority.py (`Rule.territories`, the reach test, superintendence only for
  `courts_subordinate_to_deciding`); tests/test_authority.py.

### D-140 · 2026-11-25 · The AJK Interim Constitution 1974 is landed and released; a provision's own numbered paragraphs are rebuilt from a reviewed reading
Area: L1 corpus (docs/02 §5; segmenter rules) · Status: standing
- Decision: the AJK Interim Constitution (staged D-096) is landed (observation 15688, document 11875) and released:
  97 Articles (1–59 and 38 lettered), 697 provisions, five Schedules, S7 33 → 0, leakscan clean.
- **Why it was blocked.** Art. 4(4) "The Rights" prints its 24 rights as paragraphs "1. Security of person.-" …
  "24. Preservation of language, script and culture.-", indented one step (x0 216) from the Articles (x0 144), in the
  same "N. Heading.-" grammar. The law prints no contents page with a text layer (pages 1–11 are scans) to compare
  headings against. So the walk read right 5 as the section after Article 4, rights 6–24 as Articles 6–24, and the
  real Articles 5–24 as clauses: 33 repeated labels, every right misfiled.
- **New reviewed rule `reviewed_paragraph_run`** (key `source_paragraph_runs`): a reading names the owner (sub-Article
  (4) of Article 4), the run's openers and every block of the run, in reading order.
  - The walk never sees those blocks, so the real Articles follow Article 4 in sequence.
  - The run is rebuilt under its owner: one clause per opener, with its "(1)" sub-paragraphs, "(a)" and "(i)" items,
    provisos (an open proviso takes the lettered items after it) and explanations nested inside it. Unmarked blocks
    continue the deepest open node. As the walk does for a law without contents, the leading amendment marker is not
    kept and the heading stays in the text.
  - Data-gated, so it is inert without a reading. Fail-closed: an opener out of sequence, an unnamed opener inside
    the run, a wrong owner, or a block that is not body text refuses the parse.
  - Known to the recorder, the worker merge and the multi-instrument dry run (the key-registry tests pin this).
- **The reviewed part opener takes a part heading printed in quotes** ("‘PART-A’", the Third Schedule); its closing
  quote is not part of the heading. Only reviewed openers are affected; no recorded patch's prefix starts with a
  quote.
- **110 page readings** (tools/evidence/ajk-ic-2026-11-25/build_readings.py, renders and sha256 in each):
  - the paragraph run;
  - ten amendment footnotes the parser read as clauses ("1. Subs. by the (Thirteenth Amdt.) Act, 2018", at the
    Articles' margin below each page's rule);
  - 104 page numbers read into the law's text, each the page minus 11 and the lowest block of its page. Their tops
    sit at 79.8% of an A4 page, so ajk_folio_patch.py's 80% line, made for the AJK Code's letter pages, would have
    missed them;
  - the Third, Fourth and Fifth Schedule headings printed behind their amendment marker ("1[THIRD SCHEDULE");
  - Article 30-A, printed with no stop after its number; and the Third Schedule's quoted Parts A and B.
- Found and left open:
  - Where a heading runs into "(1)" with no space ("Supreme Court of Azad Jammu and Kashmir.-(1) There shall be"),
    sub-Article (1) stays in the Article's own text (13 Articles). The text is whole; only "Art. 42(1)" is not
    addressable alone. This is the segmenter's existing inline-split grammar, rarer in Pakistan's Constitution (1 of
    8), and a corpus-wide question.
  - Post-replay step 2 refused to re-materialise document 4347 expression 3 (5 paths). It is the open drift item
    "'Part I' read as '1'", not this change: no patch on 4347 carries a reviewed part opener or a paragraph run.
- Why: the AJK courts' founding provisions are Arts. 42, 42-B, 43 and 44-B (D-139). It is also AJK's constitution,
  and its rights are its most cited text.
- Where: nizam/corpus/segment.py (`paragraph_run_shape_ok`, `_apply_paragraph_run`, the hold-out before the walk,
  the part opener's quote and stop); nizam/workers/segment.py; tools/record_curation_patch.py;
  tools/materialize_multi_instrument.py; tests/test_paragraph_run.py; tools/evidence/ajk-ic-2026-11-25/.

### D-139 · 2026-11-25 · Every court's own site is crawled; the Federal Constitutional Court is landed; Balochistan's files are fetched against robots.txt by owner ruling
Area: L1 precedent acquisition (docs/02 §4, PRECEDENT-MODEL §0, §7) · Status: standing (in progress: crawls running)
- Decision (owner, 25 Nov 2026): the official websites of the courts already held and of the courts not yet held are
  crawled, including the AJK and GB courts; Balochistan's law-report reprints are not used for now (D-120 holds).
  - **The Supreme Court's site opts out of AI** (scp.gov.pk robots.txt: `ai-train=no`, named AI crawlers
    disallowed). The owner ruled it is crawled: the corpus is searched and cited, not trained on.
  - **Balochistan's judgment files sit under `/media/`, which bhc.gov.pk's robots.txt disallows.** Its newer portal
    signs every visitor in with guest credentials built into its script; that route was not used. Owner's choice
    (asked, 25 Nov): fetch `/media/` anyway, slowly (3 s between files). The listing pages are not disallowed.
  - How every crawler behaves: one request at a time with a pause, a generic client name and nothing identifying the
    project or its people; no path a robots.txt disallows, except the owner's Balochistan ruling; no block
    circumvented. ajkhighcourt.gok.pk sends an incomplete certificate chain: the missing RapidSSL intermediate is
    fetched from the certificate's own AIA URL and verification stays on.
- **Federal Constitutional Court (fccp.gov.pk): landed.** The site is a single-page app over a public JSON API
  (`/api/public/site/publications/judgement`, cursor paged; files at `/api/public/site/files/<sha256>`). 140 files,
  each matching the sha256 the API names; 134 released (6 undated), 6 held: 4 long consolidated headers, 2 separate
  opinions (a dissenting and an additional note) issued as files of their own, to be joined to their judgment later.
  - Case types as its headers print them (0136): its own (F.C.P.L.A., F.C.R.P.) and the Supreme Court's for the cases
    transferred to it under the 27th Amendment (C.P.L.A., C.A., C.R.P., C.M.A., Suo Moto, Crl. Org. P., Crl. R.P.).
    A transferred case is keyed under the FCC, the court that decided it (D-125); its earlier Supreme Court record is
    not joined (open).
  - Parser /9: the FCC's 'JUDGMENT OF THE COURT' heading and 'JUSTICE <NAME>:' author line (upper case and a colon,
    so a bench line is never an author).
- **Crawled, by court** (`data/<court>_judgments_scraper.py`, each writing `<court>_judgments.zip` with a manifest the
  worker reads; 25 Nov):

  | Court | Source | Listed | Downloaded | Landed |
  |---|---|---:|---:|---|
  | Lahore HC | data.lhc.gov.pk approved-for-reporting, current and former judges, per year | 9,716 | running | after the crawl; held files skipped by sha256 |
  | Peshawar HC | Reported Judgments, per year | 5,888 | running | after the crawl |
  | Balochistan HC | per-judge reported and significant judgments | 24 judges | running (slow) | after; reprints caught by the gate |
  | AJK Supreme Court | WordPress REST API: posts (some linking Google Drive files the court posted) and uploads | 960 | 959 | after its court is recorded |
  | AJK High Court | the judgment search, both tabs; per-year counts equal the all-years search | 262 | 262 | after its court is recorded |
  | GB Supreme Appellate Court | the static Judgments.html | 752 | 750 (2 links 404 on the court's page) | after its court is recorded |
  | GB Chief Court | the ASP.NET search, every bench and date, each 'View PDF' postback | 154 | 154 | after its court is recorded |

  - The Supreme Court (supremecourt.gov.pk) refused the survey's fetcher (403); not yet crawled.
  - Lahore's listing serial ('2026LHC9081') numbers every Lahore judgment of the year; approved-for-reporting is a
    subset of it. Sindh's portal reports 79,724 uploads by current judges, 87% orders; not yet compared per judge.
- **The AJK and GB courts wait on their founding texts.** A court row cites the provision that creates it (A24).
  - AJK Interim Constitution 1974 (staged, D-096): Art. 42 (Supreme Court), 42-B (binding on all AJK courts), 43
    (High Court), 44-B (binding on subordinate courts). Its 33 unsettled repeated labels are read: the rights Art. 4
    numbers 1–24 (printed indented) were taken for Arts. 5–24 (printed at the margin), and footnotes below the rule
    ('1. Sub Article (1) has been amended two times') for clauses. Settled by `tools/adjudicate_s7_from_source.py`
    readings once landed, then released.
  - GB: the Government of Gilgit-Baltistan Order 2018 appears in force (the Supreme Court's 17 Jan 2019 judgment
    directed a replacement that no source shows was promulgated). s.75 (Supreme Appellate Court), s.78 (binding), s.84
    (Chief Court), s.88 (binding). Official copy: the GB Government portal, without a gazette header; whether it
    carries the 2020 amendment is unconfirmed. To acquire.
- **Law-report notes** (research, 25 Nov; legal-source-scout): a headnote is the publisher's editorial work, likely
  protected (Copyright Ordinance 1962 s.2(p); Eastern Book Co v D.B. Modak, SC India 2008, persuasive), and carries no
  precedential weight (only the decision binds, Arts. 189, 201; 2021 SCMR 1492 as reported). The judgment itself is
  reproducible (s.57(1)(q)(ii)) unless its court prohibits it. Reprint text is not used (D-120); reporter citations
  are kept as identifiers only.
- Golden set: P1-X05 asked what the FCC decided and expected "not held"; it became false, so it is replaced in the
  **test** split (the only test change since D-133, made because its premise failed, not to tune) by P1-I38: the FCC
  holds it may punish contempt under Arts. 204 and 189 (C.P.L.A. 5312/2024 ¶1, ¶6). The FCC text carries a stray
  watermark word ('PAKISTAN') inside sentences: an extraction defect, open.
- Why: coverage is a first-class fact (D-122). The FCC's decisions bind every court, the Supreme Court included.
- Where: data/{fcc,lhc,phc,bhc,sacgb,ajkhc,ajksc,gbcc}_judgments_scraper.py; migration 0136; nizam/corpus/judgment.py
  (/9 `_AUTHOR_TITLED`, `_author`); tests/test_judgment_parse.py; E:/nizam-data/acquire/<court>/ (probes, logs).

### D-138 · 2026-11-25 · The High Courts of Sindh and Balochistan are landed; a judgment agrees with its own case line
Area: L1 precedent (PRECEDENT-MODEL §3, §7) · Status: standing
- Decision: the owner asked for the Sindh and Balochistan archives in E:/nizam-data to be landed.
  - **Sindh: 45,371 judgments released** from 56,227 PDFs and 4,279 official HTML pages (60,506 sources): 6,929
    undated (D-124), 2,272 held, 5,223 scans waiting for OCR, 1,806 duplicates, 2 reprints. The HTML pages are lane
    E1 (docs/02 §4, 0135), read by the same parser through MuPDF's HTML layout.
  - **Balochistan: 30 released.** 1,936 of its 2,001 files are law-report reprints (PLD, YLR, CLC, PCr.LJ, ...), not
    landed (D-120); 32 are scans; 2 held. Its own copies are being crawled (D-139).
  - Case types as each court's headers print them (0132–0134, `tools/observe_case_forms.py`); manifests keyed by file
    name and by sha256; `--held any` re-reads every held file; `--only FILE` re-reads named files after a rule changed.
- **The register letter is part of a Sindh case number**: 'C.P. No. D-1544 of 2026' (division bench) is not 'S-1544'
  (single bench). The case-line grammar keeps it (`D-1544`), with no leading zero after it (`D-01` → `D-1`); 0135 lets
  `judicial_case.case_number` hold it.
- **A judgment agrees with its own case line** (new audit A31):
  - Parser /8 takes the case number and year from the case builder's grammar (`read_case_line`) over the same stored
    words, so they agree by construction. 23,286 judgments read before (23,205 Sindh, 45 SC, 28 LHC, 8 PHC) were
    re-read: `header_differs` 23,286 → 0.
  - Parser /7: a decision date before the case's own year is not taken; the judgment is undated, bounded by its case
    year. 61 judgments carried one (48 Sindh); 56 became undated, 5 carry a case year after today, which is the
    misread part. A31 asserts both rules.
- Parser /7 also reads Sindh's 'ORDER WITH THE SIGNATURE OF THE JUDGE' order sheets, 'Announced on', 'hearing and
  order', 'Dated:' order dates; /6 catches a law report's masthead and its site's URL as a reprint. /10: a reading with
  no body paragraph is held, not released (A25; Sindh C.P. D-649/2020).
- Fallout fixed: the linker prunes the links of judgments a re-read retired (A26: 2,261 statute and 1,165 case rows);
  the privacy builder (/2) redacts every withheld name in the line shown, one-word names included, and `redact` counts
  a three-letter name (A29: a header joining two bail applications showed the second case's victim); alias 201's
  evidence re-pointed to its re-read paragraph (A30, withdrawn and re-inserted); a zip member's time is never later
  than now (it is local time, read as UTC).
- Golden set: P1-X01 (SHC) and P1-X03 (BHC) asked about courts "not held"; replaced in dev by P1-I36 (Sindh, personal
  bona fide need, SRPO 1979: FRA 07/2025 ¶14, CP S-276/2024 ¶14) and P1-I37 (Balochistan, the Special Assistants Act
  2018 struck down: CP 1381/2018 ¶14). The test split is unchanged.
- Open: paragraph numbers printed on a line of their own are sometimes taken as furniture, merging paragraphs (seen in
  SHC CP S-1015/2025; every court shows bare-number furniture, not all of it wrong): a margin-position slice. Sindh's
  2,272 held files (1,351 J3: no case line matching a recorded type; 712 no heading or author line).
- Measured: 55,229 judgments released (SHC 45,371, LHC 3,996, SC 3,105, PHC 2,593, FCC 134, BHC 30); 365,048 new
  passages exported for the GPU (`judgment_chunk --export`, D-132), embedded once the D-139 crawls land. Audit 53
  criteria: A27 waits for that load.
- Where: migrations 0132–0135; nizam/corpus/judgment.py (/6–/10), judgment_case.py; nizam/storage/case_key.py,
  judgment_write.py, privacy.py; nizam/workers/judgments.py, judgment_links.py, judgment_privacy.py;
  tools/observe_case_forms.py; tools/audit/criteria.sql (A31); evals/golden/build_precedent1.py,
  split-precedent-v1.json; tests.

### D-137 · 2026-11-24 · Precedent search reads the case and the court a question names, and windows judgments, not paragraphs
Area: L3 precedent search (docs/04 §6, PRECEDENT-MODEL §4, D-133) · Status: standing
- Decision: the owner asked to fix the judgment-search gaps D-133 and D-136 found before the Sindh and Balochistan
  judgments land.
  - **A case named by its number ranks first** (`precedent.cases_named`). The question is read by the case-line
    grammar after any held court's printed case-type form, anywhere in the question ("Supreme Court Civil Appeal
    No. 415 of 2018"). The grammar (`read_case_line`) moved verbatim from `nizam/corpus/judgment_case.py` to
    `nizam/storage/case_key.py`, so L3 reads L2; corpus re-exports it. Only held case keys are used, and that case's
    judgments rank above any found by likeness, as the citation fast path does for statutes.
  - **The court a question asks for** (`precedent.courts_named`). It is read from the court names and observed
    header forms (`court_alias`), folding "of Pakistan", Sind/Sindh and Baluchistan/Balochistan. A court counts as
    asked for when the question opens with it, when a verb of deciding follows it ("what has the Sindh High Court
    held"), or when its judgments are named ("the Supreme Court's precedent", "judgments of the Peshawar High
    Court"). A court mentioned in passing ("a ceiling after the Federal Shariat Court's decision") is not.
    - One held court asked for narrows the search to it.
    - A court not held returns no hit and a typed `coverage_gap` (court, name, reason): no other court's judgment
      is shown as its view. This is the precedent gate D-133 found missing, for coverage. Search stays discovery
      and passes no answer gate (INV-2 governs answers).
  - **The cited window is of judgments** (`citing_paragraphs`): each judgment by its best citing paragraph (role,
    then mentions) before the window. Counted in paragraphs, a few judgments crowded the rest out (D-136, dev S04).
  - **Urdu, measured and not adopted.** Two variants were tried on dev and neither helped: the statute path's gloss
    (D-105) in the lexical query, with an English dense rendering (MRR on the two Urdu dev cases .167 → .100); and
    the statute lexical query, which drops the question's frame and lost S04. Precedent search keeps the question
    as asked. The measured route for Urdu is the 8B space (D-099: Urdu r@50 1.0 for statutes), not yet built for
    judgments.
- Measured, golden-pk-v1-precedent1 (provisional: the gold is a draft; dev chose, test run once):

  | | Dev, D-136 → D-137 | Test, D-133 → D-137 |
  |---|---|---|
  | hit@10 | .688 → .781 | .650 → .650 |
  | MRR@10 | .391 → .441 | .390 → .371 |
  | recall@50 | .771 → .849 | .900 → .900 |
  | paragraph@10 | .477 → .435 | .692 → .750 |
  | Case lookup | 1/3 → 3/3 | 0/1 → 1/1 |
  | Courts not held, declined | 0/3 → 3/3, plus the 1995 date | 0/2 → 2/2 |
  | Urdu | 1/2 → 1/2 | 0/3 → 0/3 |

  - On test, one provision question (S01, s.22-A(6) CrPC) left the top 10. The test comparison also spans D-134 to
    D-136's relinks.
  - Tests: `tests/test_precedent_query.py` (the asking rule, case keys, the coverage gap); 81 pass.
- Why: a lawyer who types a case number expects that case. A question about a court the corpus does not hold must
  say so rather than answer with other courts' judgments (D-122: coverage is a first-class fact).
- Where: nizam/retrieval/precedent.py (`courts_named`, `cases_named`, `coverage_gap`, `_coverage`);
  nizam/storage/case_key.py; nizam/corpus/judgment_case.py; nizam/storage/judgment_read.py (`citing_paragraphs`);
  evals/precedent_eval.py (`declined`, `coverage_gap`); evals/results/precedent-eval-{dev,test}-d137.json;
  tests/test_precedent_query.py.

### D-136 · 2026-11-24 · A High Court's citation is linked to the law's federal text and its own province's copy, where they are one provision
Area: L2 linking, citation resolver, judgment readers (PRECEDENT-MODEL §4.1, D-097, D-128) · Status: standing
- Decision: item 5, which the owner asked for "fully end to end" ("for 5 we will link with both"). The rules:
  - **The resolver finds the province's copy** (`citations.resolve(..., copies_in=)`). The Lahore and Peshawar
    linkers pass their territory. A law named by a federal alias (PPC, CPC, QSO, MFLO, a reviewed alias) is also
    looked up in Punjab or KP, and that copy joins the alternates after the federal resolution (D-097: federal
    first, typed ambiguity). Retrieval passes nothing, so it is unchanged.
  - **One law in two copies** (`same_law`):
    - the same words once case, punctuation, "the" and "No." are folded;
    - a year or a kind word counts only when both titles print one;
    - two printed years that differ are two laws.

    "Pakistan Penal Code" and "Pakistan Penal Code, 1860" are one law. "Code of Criminal Procedure, 1898" and the
    pre-1947 archive "The Code of Criminal Procedure Act, 1898" are not.
  - **A copy is linked only where its unit is the same provision** (linker `nizam.judgment_links/7`):
    - the same label at the same depth;
    - content words of heading and opening text overlapping by at least half, with boilerplate ("whoever … shall be
      punished with imprisonment") set aside;
    - only federal law and the court's own territory (no AJK copy under a Lahore judgment); the Supreme Court
      federal only.
  - **Readers read every copy.** `citing_paragraphs` (the precedent "cited" generator) and `provision_judgments`
    ("cases on this section") match `dst_provision_id` or any alternate, using a GIN index on `alternates` (0131).
    A26 now also requires every alternate to be released law.
- What reading the copies found:
  - **The Punjab copy is not always the same text.** Punjab's PPC is an older reprint. Its s.489-F is a prize-bond
    offence, and its ss.375/376 read "repealed by the Offence of Zina (Enforcement of Hudood) Ordinance, 1979,
    s.19". These are refused (tests).
  - **Where a provincial primary differs from the federal unit** (570 citations: the Family Courts Act 1964, the
    Police Order 2002, the CNSA, the Limitation Act), the provincial text is the province's amended law. D-128's
    territory-first primary stands there, and the federal unit is correctly not tied to it.
  - **The archive CrPC.** 731 "302/324 Cr.P.C." citations had resolved, under /6, into the pre-1947 archive text
    (`historical`) because the current Code has no unit so labelled. Most are PPC sections attributed to the wrong
    code. They are now `unit_not_found`, which is not a guess.
- Measured, all 9,694 judgments relinked under /7:
  - Resolved 109,007 of 146,182; under /6, 109,887 (the 880 difference is the archive-CrPC links above).
  - 40,167 citations are also linked to another copy, 7,594 of them Lahore citations filed under the Punjab copy.
  - A dry run on 160 High Court judgments, read: copies linked include Punjab PPC ss.34, 11 and 295-A. Copies
    refused include PPC ss.375/376 (Punjab stub), Police Order s.18 (different provisions), unserved as-made
    copies with no text, and units at different depths.
  - **Privacy rebuilt from the new links** (`nizam.judgment_privacy/1`): no judgment lost a redaction. Two gained
    one (family law now resolved), for 572 judgments and 1,282 names.
  - Precedent dev, against /5 (test not rerun): hit@10 .719 → .688, MRR@10 .382 → .391, recall@50 .786 → .771,
    paragraph@10 .413 → .477.
    - The one hit lost is S04 ("judgments on s.489-F PPC"). Its gold judgment is still linked, but the cited
      generator's window counts paragraphs, so judgments with many citing paragraphs now crowd it out of the top
      200 (open).
    - S03 rose from rank 10 to 1.
  - `./nz audit` 52/52; 168 tests pass; golden citations 580/581, 0 wrong.
- Why: a Lahore lawyer reading the Punjab Code's s.34 should find the Lahore judgments on s.34. A province's
  different provision under the same number must never collect them.
- Where: infra/postgres/migrations/0131_jsr_alternates_index.sql; nizam/storage/citations.py (`same_law`,
  `copies_in`), judgment_linking.py (`same_provision`), judgment_read.py; nizam/workers/judgment_links.py;
  tools/audit/criteria.sql (A26); tests/test_citation_guesses.py, test_judgment_db.py;
  evals/results/precedent-eval-dev-d136.json.

### D-135 · 2026-11-24 · D-134's open items closed: the rare names read, "of the Act." refers back by kind, compilation copies kept
Area: L2 citation resolver and linking, corpus identity (D-134, D-127, PRECEDENT-MODEL §4.1) · Status: standing
- Decision: the owner asked to "close these open fully". D-134 left three items open.
  1. **The 1,584 rarer printed names** were put on a second sheet (`docs/alias-review/law-aliases-2026-11-24-tail.csv`).
     `alias_review.py build --name tail` skips every name already decided on an earlier sheet. There were 1,597
     rows, decided as follows:
     - **472** one judgment and no year: decided by D-134's rule (a judgment's own short name).
     - **417** with no candidate law at all, by initials or title: not held.
     - **584** whose candidates matched neither on initials and year nor on every word, year and province: those
       candidates are other laws.
     - **128** strong proposals, every one read: **107 aliases**, 21 refused. The refused include a kind that
       differs (an "Act, 1963" against a held Ordinance), a misprint naming two Orders, and three names that are the
       held title itself.
     - **New loader rule:** an alias never sits on a key that is the held title folded ("Specific Relief Act 1877"
       with a stray apostrophe). Such an alias would override the title search, and its territory preference, for
       every correct citation of the law.
     - **Active aliases: 188.**
  2. **"of the Act." refers back** (`judgment_linking.back_reference`, linker /6). A stopped kind word, optionally
     with "the said/same/aforesaid" and a year ("Article 79 of the Order, 1984"), inherits the judgment's last-named
     law when the kind and the printed year agree. "The amending/principal/repealed Act" never inherits. A
     kind-only name is no longer remembered as the judgment's last law, which used to block later bare citations.
     D-127's refusal to look such a name up by title is unchanged. Only the judgment's own named law is taken.
  3. **The 34-law compilation (document 4497) and its kind.** All six multi-law documents were compared with their
     single-law twins: 17 pairs, word-level similarity of the current released text.
     - Only one pair is the same text: the Sindh Local Government (Local Fund Budget) Rules 2001, 3389 against 2985,
       10 units, similarity 1.000.
     - The other 16 differ (0.44–0.98). They are different consolidations: the NAO 2008 against 2026, the Civil
       Servants Act 2016 against 2025, and the reverse for the Service Tribunals Act (2014 in the compilation, 1981
       standalone).
     - So `duplicate_of` (0062) does not apply: it would withdraw a different text of a law. Every route the corpus
       has skips a released copy by design, and none is built here for one 10-unit rule.
     - No fixed preference between the copies is safe either, since each order picks an older text somewhere.
     - The resolver keeps the copies of one law as one law, the others as alternates (D-136 checks them).
     - The underlying defect is two different texts of one law, both served as current. It is registered below as
       a version-modelling item.
- Measured, all 9,694 judgments relinked under /6 (statute citations):

  | | /5 (D-134) | /6 |
  |---|---:|---:|
  | Resolved | 99,708 | 109,887 |
  | Law not held | 7,044 | 8,361 |
  | No law named | 32,618 | 19,561 |
  | Unit not found | 6,812 | 8,373 |

  - Read: 30 stopped references that now inherit, all correct (kind and year agree), and 20 links through tail
    aliases, all correct.
  - "Law not held" rose by inheritance of named laws the corpus does not hold. "Unit not found" rose where a law
    is now named but the section is not in it.
- Why: every printed name of a law that a person can read as one law should link, and none that cannot. A back
  reference inherited by kind is the judgment's own words, not a guess.
- Where: tools/alias_review.py (`--name`, decided-key skip, title-key rule); docs/alias-review/*-tail.*;
  nizam/storage/judgment_linking.py (`back_reference`, `may_inherit` year); nizam/workers/judgment_links.py;
  tests/test_citation_guesses.py. D-127 is partly superseded on inheritance only.

### D-134 · 2026-11-24 · Law aliases from a review sheet; a title stops at its sentence; a law is inherited only by its own kind
Area: L2 citation resolver (shared by L3 and the judgment linker), schema, linking (PRECEDENT-MODEL §4.1, D-127) ·
Status: standing
- Decision: the owner asked for item 4, the alias review sheet, "fully end to end". D-127 had left two kinds of miss
  "for an alias slice": practitioner abbreviations (NAB Ordinance, ITO 2001, STA 1973) and spellings the title
  search does not join (Qanoon-e-Shahadat, Sindh/Sind).
  - **The grammar first** (`nizam/storage/citations.py`). Of the 17,420 citations recorded `law_not_held`, most were
    not names at all:
    - **A title stops at its sentence's end**, a word or year and its full stop before the next capital. The stop is
      kept, so "of the Act." stays a kind of law (D-127). It also stops before the next citation's unit word ("the
      General Clauses Act and Article 4"). The scan then resumes at the cut, so the next citation is read.
    - **Trailing parentheses are dropped** ("(V of 1908)", "(Act XLV of 1860)", "(Cr.P.C.)", '("FIO")'). A year
      printed only inside them is kept: "Contempt of Court Ordinance (Ordinance V of 2003)" is the 2003 Ordinance.
    - A sub-clause swallowed ahead of the name is dropped: "Article 8(1) and (2) of the Constitution".
    - Re-read under these rules: 11,099 name only a kind of law, 687 find their law by its title, 319 match a code
      alias, and 5,315 remain.
  - **The review sheet** (`tools/alias_review.py build`, `docs/alias-review/law-aliases-2026-11-24.csv`, .md). Each
    printed name still unmatched in 3 or more judgments or 10 or more citations is a row: 172 rows, carrying counts,
    printed forms, three passages and up to three candidate laws (by initials or trigram). Each row was decided by
    reading its passages and the candidate's title in the corpus:
    - 81 alias, 34 ambiguous, 30 not held, 13 foreign, 11 not a law, 3 historical.
    - **Rules:**
      - an alias needs two judgments, or a year that makes the name unique (a short name one judgment defines is
        its own);
      - a year that disagrees is not corrected ("Specific Relief Act, 1977");
      - act numbers ("Act V of 1962"), First Schedule Articles of the Limitation Act, and names without their
        province ("Cooperative Societies Act, 1925") stay unresolved.
  - **`law_alias` (0130)**:
    - **What a row holds:** key (`law_key`), printed forms, the law by source document with the title and
      jurisdiction the resolver searches, basis, evidence passages, sheet, reviewer and date.
    - **Rules:** one active row per key; rows are withdrawn, never deleted.
    - **Who reads it:** `resolve()` reads it after the code aliases, for retrieval and the linker alike.
    - **Loading:** `load` refuses a row unless the document holds one law, its title finds that law (or a
      same-titled copy) first, a printed year is the title's, and every evidence passage is a released paragraph
      printing the form.
  - **Inheritance (0121) is checked by kind.** Reading 40 alias links found two wrong, both inherited:
    - "Section 25 of the Hisba Bill" took the NAB Ordinance;
    - "section 3 of the Ordinance" took the PC Act.

    Now a citation whose printed title names something that is not a law never inherits, and one naming only a
    kind ("of the Ordinance", "of the Code") inherits only a last-named law of that kind
    (`judgment_linking.may_inherit`). A sample of 30 links this stopped were all corrections: "Article 13(2) of the
    Order" no longer takes the Constitution, and "section 65 of the Act" no longer takes the CrPC.
  - **Linker `nizam.judgment_links/5`; audit A30** (aliases name one held law, evidence printed, none left
    unapplied).
- Measured, 24 Nov 2026, all 9,694 judgments relinked (statute citations):

  | | /3 (D-128) | /4: grammar and aliases | /5: + inheritance by kind |
  |---|---:|---:|---:|
  | Resolved | 99,384 | 103,758 | 99,708 |
  | Law not held | 17,420 | 7,755 | 7,044 |
  | No law named | 21,164 | 27,018 | 32,618 |
  | Unit not found | 7,916 | 7,651 | 6,812 |
  | Total | 145,884 | 146,182 | 146,182 |

  - Resolved through a reviewed alias: 2,694.
  - **The resolved count under /5 is close to /3, but the links differ.** About 4,000 links gained from the grammar
    and aliases replace about 4,000 inherited links of the wrong kind, now removed.
  - Samples read: 40 alias links, all 38 with the law named correct (the 2 wrong were inherited, fixed above); 30
    inherited links under /5, all correct.
  - The golden citation check is unchanged: 580 of 581, 0 wrong.
  - Precedent search on dev is unchanged within noise: hit@10 .719 → .719, MRR@10 .376 → .382, paragraph@10 .435 →
    .413. Test was not rerun.
  - `./nz audit` passes 52/52.
- Open (also in the open questions):
  - "of the Act." with a full stop still never inherits (D-127), even where the kind matches ("section 55 of the
    Act." after the Land Acquisition Act).
  - Document 4497 is a 34-law compilation repeating the NAO, the Civil Servants Act and the Service Tribunals Act.
    It is not marked `duplicate_of`, and the title search prefers its copies.
  - 1,584 rarer printed names (2,222 citations) are not on the sheet.
- Why: a law named in a judgment and not linked hides that judgment from "cases on this section". A wrong link is
  worse than none (D-127), so every alias rests on reading, and inheritance now checks the kind of law named.
- Where: infra/postgres/migrations/0130_law_alias.sql; nizam/storage/citations.py, unit_search.py
  (`Session.law_alias`), judgment_linking.py (`may_inherit`); nizam/workers/judgment_links.py; tools/alias_review.py;
  docs/alias-review/; tools/audit/criteria.sql (A30); tests/test_citation_guesses.py, test_judgment_db.py,
  test_historical_expression.py; evals/results/precedent-eval-dev-d134.json.

### D-133 · 2026-11-24 · A precedent stratum of the golden set: 58 questions, gold at judgment paragraphs
Area: evaluation (docs/10 §4–§5, INV-4; docs/PRECEDENT-MODEL.md §8 build order step 5) · Status: standing
- Decision: the owner asked for item 3, a test set for judgment search, after item 2.
  `evals/golden/build_precedent1.py` builds `golden-pk-v1-precedent1`: 58 cases over the Supreme Court and the
  Lahore and Peshawar High Courts.
  - **Gold** is judgment paragraphs. Each is named by its source document id and one paragraph (printed number or
    `#ordinal`), or the whole judgment for a case lookup. Court, case, date and text come from records. docs/10
    already says labels end at judgment paragraphs; this is that rule applied.
  - **Strata (the docs did not fix them for precedent; this sets them):**
    - issue 35 (SC 15, LHC 10, PHC 10);
    - authority 1, temporal 3, case_lookup 4, provision 4;
    - Urdu and Roman Urdu 5, each in its English case's family;
    - unanswerable 6: five courts not held, and one date (1 Jan 1995) before any held judgment existed.
  - **Found by reading, not by the system:** gold paragraphs were picked by plain SQL text match
    (`peek_judgment.py`) and read. The gold names some of the judgments that answer, not all, so no precision is
    reported.
  - **Checks in the builder (`precedent_common.py`):**
    - each gold judgment existed at `as_of`, and each trap did not;
    - each answer case's regexes match its gold paragraphs;
    - abstain codes are checked against the release;
    - the author's binding-status reading (Art. 189 binds every court to the SC; Art. 201 binds a High Court's own
      subordinate courts) is compared with the recorded rules, and any difference is reported.
  - **Split by family, not by case.** docs/10 §4 requires it, and the statute split (D-098) does not do it.
    Families are ordered by sha256 within answerable and unanswerable, and the first 60% are dev: 36 dev cases, 22
    test. Recorded in `split-precedent-v1.json`.
  - **Harness:** `evals/precedent_eval.py` reports the following over `precedent.search` with the case's forum:
    - hit@10, MRR@10, recall@10 and recall@50 over gold judgments;
    - paragraph@10;
    - leaks;
    - authority agreement;
    - what an unanswerable query returns.
- Measured, 24 Nov 2026 (provisional: the gold is a draft; no tuning was done; test run once), hybrid:

  | Split | Answerable | hit@10 | MRR@10 | recall@50 | paragraph@10 | Leaks | Authority (agree / disagree / not recorded) | p50 |
  |---|---:|---:|---:|---:|---:|---:|---|---:|
  | Dev | 32 | .719 | .376 | .786 | .435 | 0 | 33 / 0 / 1 | 0.75 s |
  | Test | 20 | .650 | .390 | .900 | .692 | 0 | 19 / 0 / 1 | 0.80 s |

  - **Issue questions:** hit@10 .81 dev and .79 test.
  - **A case asked by its number:** found in 1 of 4. Precedent search has no case-number fast path, though the
    grammar exists (`judgment_case.read_case_line`).
  - **Provision questions** rank low (dev MRR .07).
  - **Urdu and Roman Urdu:** found in 1 of 5. The same questions in English are found.
  - **Courts not held:** each returns 50 judgments of other courts. Search is discovery and passes no gate, so a
    precedent gate (docs/04 §6, not built) must decline to present them as the asked court's view.
  - **The 1995 question** returns nothing, which is correct.
  - **Authority before 13 Nov 2025:** the recorded rules give the SC's authority as `not_recorded` (three cases at
    2023 and 2025 dates). Rules exist only where a dated text of Arts. 189 and 201 is held: 2016, and from 13 Nov
    2025 (SC) and 19 Jun 2026 (High Courts). This is D-116 refusing rather than guessing. Closing it needs dated
    Constitution texts for 2017–2025.
- Why: no precedent claim can be tuned or defended without the instrument (docs/10). The precedent gate and any
  ranking change need dev figures first.
- Where: evals/golden/{build_precedent1.py, precedent_common.py, peek_judgment.py, split-precedent-v1.json,
  golden-pk-v1-precedent1.draft.jsonl/.md, README.md}; evals/precedent_eval.py;
  evals/results/precedent-eval-{dev,test}.json; tests/test_precedent_golden.py.

### D-132 · 2026-11-24 · Judgment chunks are embedded on a Kaggle GPU in generation 1, as the statutes were
Area: L2 retrieval storage, judgment chunks (docs/PRECEDENT-MODEL.md §6.1, D-098, D-121) · Status: standing
- Decision: the owner asked "can't we do on kaggle gpu?" when the CPU run over the Lahore and Peshawar paragraphs
  was slow. The run moved to the GPU, under generation 1's rule:
  - The model is BAAI/bge-m3 at the pinned commit, with its own CLS pooling, 512 tokens, fp16 and normalised. The
    stored vector is the sign of the first 1,024 dimensions. The statute chunks were embedded the same way on a
    Kaggle T4 (D-098, `tools/kaggle/embed_kernel.py`). Queries stay int8 ONNX on the CPU.
  - `nizam.workers.judgment_chunk --export DIR` writes every chunk a released body or footnote paragraph should have
    and does not. The passage is written exactly as the CPU encoder reads it (`passage_text`), and the row it becomes
    is written beside it. A paragraph a stopped run left half-chunked is completed, not skipped.
  - `tools/kaggle/judgment_embed_kernel.py` (pushed by `kg.sh jembedpush`) embeds them. `--load EXPORT RUN --apply`
    COPYs the bits into `judgment_chunk` under the one active CPU generation and the same chunker.
- Measured, 24 Nov 2026:
  - 111,182 chunks were embedded on a T4 in about 25 minutes. The other 113,341 of the 224,523 were embedded earlier
    on the laptop.
  - Same space, checked: on 40 random passages, the GPU fp16 bits and the laptop's int8 encoder differ in a median
    61 of 1,024 bits for the same passage, against 366 for different passages.
  - A27 passes, and `./nz audit` passes 51/51.
  - Changes to tests: `test_a_named_section_reaches_the_judgments_that_cite_it` assumed every hit was a Supreme Court
    judgment. It now asserts the recorded rule per court: a Punjab subordinate court is bound by the SC and the
    Lahore High Court, and a Peshawar judgment reaches it as `not_binding`.
- Why: generation 1 is defined by the model, revision, pooling and sign rule, not by the device. The statutes already
  live in this space through a GPU run, so judgments embedded the same way are searched by the same query vector.
- Where: nizam/workers/judgment_chunk.py (`_missing`, `export`, `load`); tools/kaggle/judgment_embed_kernel.py;
  tools/kaggle/kg.sh (`jembedpush`); tests/test_judgment_db.py.

### D-131 · 2026-11-24 · Names are withheld in sexual-offence, minor, family and medical judgments, on a recorded basis
Area: owner ruling, schema, L2 readers, L3 precedent search, privacy (docs/PRECEDENT-MODEL.md §6.3, D-122) · Status: standing
- Decision: the owner asked for item 2, the party-name rules, "end to end". D-122 had set the rule: parties_raw is
  internal, the parties shown are redacted for sensitive categories, each category names its basis from the corpus
  or is marked product policy, and party names are not a search key.
  - **The bases, read in the served laws on 24 Nov 2026** (0128, `sensitive_category_source`). They are cited as the
    court records are (observation, ordinal, unit label, exact words). The migration refuses a quote that is not
    printed, and A29 asserts it on every run.

    | Category | Kind | What the corpus says |
    |---|---|---|
    | Sexual offence | statute | PPC s.376A(1) forbids publishing what identifies the victim of an offence under ss.354A, 376, 376A, 377, 377B; its Explanation exempts judgments **in law journals** only. The Anti-Rape (Investigation and Trial) Act 2021 s.26(1): "No person shall disclose or reveal the identity of any victim" |
    | Minor | follows statute | Juvenile Justice System Act 2018 s.13(1) forbids publishing a juvenile's identity; its Explanation says publishing a High Court or Supreme Court judgment is not an offence. Withheld anyway, following the section's purpose |
    | Family | product policy | no provision found (searched) |
    | Medical | product policy | none found for judgments (the Sindh HIV and AIDS Act covers a child tested for HIV, which is narrower) |

  - **What marks a judgment** (`sensitive_category_rule`, data, not code):
    - a resolved citation of a category's law (PPC ss.354A/376/376A/377/377B, the Anti-Rape Act, the Zina Ordinance
      s.10, the Juvenile Justice Acts, the Guardians and Wards Act, the Family Courts Acts, MFLO, the Dissolution of
      Muslim Marriages Act, the Dowry Acts, the mental health and HIV Acts);
    - words in the header ("Judge Family Court", "minor", "through his father", "of unsound mind");
    - for a sexual offence only, the offence named in the body ("zina-bil-jabr", "rape", "prosecutrix"; 0129).
      Measured: 240 judgments speak of the offence and only 122 cite the section in a resolving form. "Minor" is
      too common a word ("minor discrepancies") for the body rule.

    Marking leans towards over-marking, because a wrong mark only hides a name.
  - **What is withheld** (`nizam.judgment_privacy/1`, `judgment_sensitivity` and `judgment_display`, derived and
    rebuilt from the release):
    - the parties line shown, the first "A v. B" in the header, keeps a side only when it names no person (the
      State, a government, an office, a company); any side that names a person is withheld whole;
    - names withheld (internal, never returned): the persons on the parties line; for a sexual offence, the persons
      the body names as victim, prosecutrix or abductee, and every "Mst."/"Miss" name; in every marked judgment,
      the persons named as a minor or juvenile ("minor Zaryab Khan", "his minor son namely Arsalan").
  - **What readers do** (`nizam.storage.privacy`, `judgment_read`, `precedent`):
    - every paragraph and search hit returned replaces each withheld name with "[name withheld]". A one-word name
      that is a common word ("Ali") is replaced only in a sexual-offence judgment, where the victim's identity is
      statutory;
    - the judgment page and hits carry `parties_display` and `privacy`: whether names are withheld, and each
      category with its kind and recorded basis;
    - a precedent search naming a withheld person (the whole name, or two of its words) never returns that judgment;
      the trace counts such refusals.
  - judgment.parties_display (0119) stays unused: the judgment row is append-only evidence.
  - Run order after a judgment release: cases, then the linker, then this builder.
- Result (9,694 released judgments; audit A29):

  | | Judgments |
  |---|---:|
  | Names withheld | 570 |
  | of which sexual offence | 264 |
  | of which family | 270 |
  | of which minor | 97 |
  | of which medical | 3 |
  | Names withheld, in all | 1,278 |
  | Parties line not read (none printed in a form found) | 2,466 |

  Measured after redaction over all 264 sexual-offence judgments: no "Mst."/"Miss" name and no "victim namely …"
  name remains (3,231 replacements). Reading samples found and fixed five defects before release:
  - a side carrying header words beside a person was judged an institution and shown. Now any person withholds
    the side;
  - "Judge" cut an office short;
  - case lines and column labels stuck to names;
  - child victims were missed;
  - a sentence opener was taken as a name.

  Two patterns also backtracked without end on Peshawar's OCR text (a dash run, a space run) and were rewritten,
  with tests.
- Limits, stated: a name the text never ties to a party line, "victim", "minor" or an honorific is not found.
  Judgments with no parties line read get only their body names withheld. A party's name stays searchable in a
  judgment of no category (D-122's general "not a search key" is enforced only where names are withheld; open
  question below).
- Why: s.376A(1) and the Anti-Rape Act make a victim's identity a legal matter for this product, which is not a law
  journal. The other categories follow the law's purpose or D-122's policy, and say which.
- Where: infra/postgres/migrations/0128_judgment_privacy.sql, 0129_privacy_body_words.sql; nizam/storage/privacy.py;
  nizam/workers/judgment_privacy.py; nizam/storage/judgment_read.py; nizam/retrieval/precedent.py;
  tools/audit/criteria.sql (A29); tests/test_privacy.py, tests/test_judgment_db.py.

### D-130 · 2026-11-23 · Peshawar High Court lands; a text layer must be readable (J9); a register lists all that is not added
Area: owner ruling, L1 parser, schema, linking, process (docs/PRECEDENT-MODEL.md §7 step 6) · Status: standing
- Decision: the owner asked for the Peshawar High Court "end to end fully", and for everything not added (laws and
  judgments, scans and the rest) to be written down for later.
  - **Only the court's own folder is read.** `judgments_peshawar_high_court.zip` also carries the whole SC archive,
    the SECP and FBR law files and GB codes. `nizam.workers.judgments --member-prefix
    judgments_peshawar_high_court/` reads only that folder, and only a manifest inside it. Another set is never
    recorded as this court's, and another set's URL is never attached to this court's file.
  - **0126, case types, as observed.** 25 types read from the case lines of the court's headers, with every
    printed spelling seen (the bail application alone prints as "Cr.Misc.BA", "Cr.M(BA)", "Cr.MBA", "BA", "Bail
    Petition" and more). A name the court never prints is not invented: "F.A.B." (banking appeals) keeps its
    printed name, and "COC" is contempt. **0127:** the court's name as its own templates type it ("PESHAWAR HIGH
    OURT", "PESHAWARHIGH COURT", letter-spaced). OCR garble is not made an alias.
  - **The parser, `nizam.judgment/5`:**
    - **Gate J9, a readable text layer.** Many Peshawar files are scans carrying the court's own rough OCR ("IN
      TIIE PESIIAWAR IIIGII COUITT"). Such text is not released as citable. A file whose words (three letters or
      more, at least 200 counted) are less than 90% known goes to the OCR lane with its score. "Known" means found
      in a word list built from the typed text of released SC judgments (`tools/build_judgment_vocab.py`, words in
      at least 3 judgments, 22,956 words; versioned with the parser). The check runs before the court or heading is
      looked for. Measured on full text before the threshold was set: every clean Lahore file scores 0.94 or more,
      and about one Peshawar file in ten falls below, some to 0.35. Of the judgments already released (SC and
      LHC), one falls below; it stays released and is listed for an OCR re-read.
    - Peshawar's decision date: "Announced. 14.11.2017", "Announced: 13.10.2020", "ANNOUNCED. Dated: 22/07/2015",
      "Announced. Dt: 18.5.2016". Undated Peshawar judgments fell from 79% to 27% with this alone. The same form
      dates about 1% more of a Lahore sample, so Lahore is not re-read.
    - Peshawar's order-sheet column header, "Order or other Proceedings with Signature of Judge(s)".
    - A reprint whose series letters are spaced ("P L D 2011 Peshawar 120") is caught (D-120).
  - **Links:** a Peshawar judgment's bare title resolves to KP law first, then federal law, in KP's served
    text (D-128's territory rule).
  - **The register** (`tools/pending_register.py` → `docs/PENDING-REGISTER.md`, `docs/pending/laws.csv`,
    `docs/pending/judgments.csv`) is generated from the database and the staging lists, never edited by hand,
    and rerun after any landing. A staging row whose file has since landed is dropped by its sha256.
- Result, Peshawar High Court (5,713 files in the court's folder, 5,704 distinct):

  | Outcome | Files |
  |---|---:|
  | Released | 2,593 |
  | of which dated ("Announced", "decided on", date of order) | 1,900 |
  | of which undated (D-124) | 693 |
  | To OCR: no text layer | 1,598 |
  | To OCR: text layer not readable (J9) | 193 |
  | To OCR: too thin, or Urdu | 27 |
  | Law-report reprints, not landed (D-120) | 653 |
  | Held: court not printed or garbled (298), no heading (200), no case line (141) | 639 |
  | Duplicate | 1 |

  A sample of 30 dated readings was read against their printed phrase: every date was the one printed. No dated
  Peshawar judgment has a hearing after its decision.
- Why: the owner asked for Peshawar end to end. A garbled text layer released as citable text would put misread
  section numbers and names into links and answers. Sending it to OCR is the honest route (INV-1). The register
  turns "what is left" into a list that can be worked down.
- Where: infra/postgres/migrations/0126_phc_case_types.sql, 0127_phc_court_aliases.sql; nizam/corpus/judgment.py,
  nizam/corpus/data/judgment_vocab.txt; nizam/workers/judgments.py; tools/build_judgment_vocab.py,
  tools/pending_register.py; docs/PENDING-REGISTER.md, docs/pending/; tests/test_judgment_parse.py.

### D-129 · 2026-11-23 · L3's measured figures stand under D-126; custom plans cost no measurable latency
Area: L3 evaluation (docs/RETRIEVAL-STATE-2026-11-21.md) · Status: standing
- Decision: the open question D-126 raised, whether L3's figures were taken under generic plans, is closed. No
  figure changes.
  - **Measured on dev** (golden split v1, 276 answerable cases; `evals/lexical_benchmark.py` through a wrapper that
    restores the old connection options). BM25, fused lexical and hybrid were run under both plan modes. All 276 result
    lists are identical in every arm, so recall, MRR and NDCG agree to every digit:

    | Arm | recall@10 | recall@50 | NDCG@10 |
    |---|---:|---:|---:|
    | BM25 | .248 | .393 | .165 |
    | Fused lexical (D-097) | .438 | .607 | .296 |
    | Hybrid (D-098) | .620 | .768 | .450 |

    Hybrid recall@50 is .768 against .765 on 21 Nov. The difference comes from laws added since (D-113, D-115), not
    from plans. Test was not run (it is scored once per decision, and nothing here is a decision about retrieval).
  - **Latency,** hybrid on an idle machine, three runs: custom 1,083 ms p50 (1,429 p95), generic allowed 1,050 ms
    (1,298), custom again 914 ms (1,200). Two runs of the same setting differ by more than the two settings do, so
    custom plans have no measurable cost. A first run that appeared ~500 ms slower overlapped a Lahore dry run on the
    same machine, and is discarded.
- Why: the retrieval path's pg_search body windows evidently did not hit the generic-plan fault that the
  title lookup did. The fix (D-126) stays, because the title lookup is on the same connections.
- Where: evals/results/dev-plans-{auto,custom}-2026-11-23.json, dev-latency-{custom,auto,custom2}-2026-11-23.json.

### D-128 · 2026-11-23 · The Lahore High Court lands: its case types, its two layouts, its territory for links
Area: owner ruling, L1 parser, schema, linking (docs/PRECEDENT-MODEL.md §7 step 6) · Status: standing
- Decision: the owner asked to start with the Lahore High Court. Its archive is ingested by the Supreme Court
  pipeline, with these additions.
  - **0124, case types and names, as observed.** 31 case types with their printed forms, read from the case lines
    of 4,299 headers in `lahore_HC_judgements.zip`. A full name the headers do not print is taken from the
    archive's own category label: PTR is "P. for Tax Reference"; C.O. is "Civil Original (Commercial)"; Crl. Org.
    is "Criminal Original", contempt. Two printed forms of the court's name are observed aliases: letter-spaced
    (15 headers) and "LAHORE HIGH C OURT" (2).
  - **0125:** a case number's registry suffix may be up to three letters ('2143-CB', cancellation of bail;
    '4-RWP'). Before, two different cases could share one key.
  - **The parser, `nizam.judgment/4`.** Readings already released stay as they were read.
    - "ORDER SHEET" and "JUDGMENT SHEET" are form titles, not opinion headings.
    - **Order sheet** (form HCJD/C-121): the order begins at the first line opening with a date, within 25
      lines of the column header "Order with signatures of Judge … where necessary". Lines before it (case line,
      parties, column labels) are header. Its decision date is that **date of order**. A sheet that opens another
      proceeding with a different date (a date line followed by an appearance line) holds several orders, and is
      released undated with that reason.
    - **Judgment sheet:** the hearing date, the counsel list and sometimes the case line are printed between the
      JUDGMENT heading and the author line. They are header.
    - The author line may omit its comma ("Raheel Kamran J:-", "AHMAD NADEEM ARSHAD-J,").
    - Decision dates also read: "Signed on 25.02.2025" (signed_at); "pronounced on 13.03.2023" (announced);
      "decided on 12th March, 2015" in the header (date_of_decision).
    - A case line opening "Case No." or an enumerator ("1. Crl. Appeal No.646 of 2013") is read. The bench printed
      in the header is the seat (Multan, Bahawalpur, Rawalpindi).
    - **A lone "Judge" line** closes an opinion only near the end of the text, or when what follows reads as a
      closing or a new opinion. Narrow order-sheet columns wrap "the learned Civil / Judge / Sahiwal", and the rest
      of the order had gone into the closing, out of the searchable body.
    - A law-report reprint that opens with its series ("PLJ 2020 Lahore 555 (DB)") is caught (D-120).
  - **Cases decided together, from the header** (`nizam.judgment_cases/2`, both courts). A High Court prints each
    case it decides on its own line ("Murder Reference No.290 of 2015 … Criminal Appeal No.1112-J of 2015"), and
    752 of 3,996 Lahore headers list more than one. Every case line of the court's own types in the header becomes
    a `joined` case of the judgment, with its own type and year. A case line is not read when it is the case below
    or the case an application is made in. That means it is preceded by "in", "against", "from", "passed", "vide"
    or "impugned", or it sits in a parenthesis opened by such words ("(Against the judgment … passed by the Lahore
    High Court in Criminal Appeal No.300-J/2013 and Murder Reference No.138/2011)"), or its form is part of another
    name ("Murder Reference"). Read: a sample of 25 Lahore and 30 Supreme Court header joins, after the
    parenthesis rule, all cases decided in that judgment. The first SC sample had shown the two lower-court
    patterns now refused.
  - **Links in the court's territory** (`nizam.judgment_links/3`, PRECEDENT-MODEL §4.1). A bare title in a
    Lahore judgment resolves to Punjab's law first, then federal law, and the version linked is the one served in
    Punjab on the decision date (`nzq.territory`). Supreme Court judgments are unchanged: federal first, no
    territory. `unit_search.Session` takes the preference order, and its default stays federal, so retrieval is
    unchanged.
- Result, Lahore High Court archive (4,557 files, 4,550 distinct):

  | Outcome | Files |
  |---|---:|
  | Released | 3,996 |
  | of which dated | 1,478 |
  | of which undated (D-124): a hearing date and nothing else printed | 2,518 |
  | Held: no heading and no court printed (2013 order sheets), or not this court (the Service Tribunal) | 199 |
  | Held: J3, no case line read | 40 |
  | Law-report reprints, not landed (D-120) | 197 |
  | Waiting for OCR (D-114) | 117 |
  | Duplicate | 1 |

  - Most Lahore judgment sheets leave "Announced in open Court on ______" blank and print only the date of
    hearing. They are released undated, never dated from the hearing or the folder year.
  - The archive's file timestamps are all September 2026 (the download), so an undated Lahore judgment is bounded
    by its hearing date below and September 2026 above. That is wide, but true. A portal recrawl with the court's
    own decision dates would narrow it.
  - A sample of 30 dated readings was read against their printed phrase, and every date was the one printed.
- Why: the Lahore High Court is Punjab's highest court and the court most of the corpus's users answer to (Art.
  201, recorded). Every rule above is read from the court's own pages, and nothing is dated by a guess (INV-1).
- Where: infra/postgres/migrations/0124_lhc_case_types.sql, 0125_case_number_suffix.sql; nizam/corpus/judgment.py;
  nizam/corpus/judgment_case.py; nizam/storage/unit_search.py; nizam/workers/judgment_links.py;
  tests/test_judgment_{parse,case}.py.

### D-127 · 2026-11-23 · A citation that names only a kind of law, or a law of another year, is not resolved by a guess
Area: L2 citation resolver (shared by L3 and the judgment linker), linking · Status: standing; partly superseded by
D-135 (a kind-only name may inherit the judgment's own last-named law of that kind)
- Decision: `nizam.storage.citations.resolve` refuses two guesses. Both used to resolve, because the title search
  returned whatever matched and the most relied-on law won.
  - **A kind word is not a name.** "Section 4 of the Act.", "the Act, 2013", "the Amending Act" and "the said
    Ordinance of 1979" name no law. They are left unresolved, "no law named … not guessed", and the linker records
    `no_law_named`. Before this, 722 citations of "the Act." went to the Trusts Act 1882, "section 14 of the Act,
    1940" to the Arbitration Act 1940, and "section 24 of the Act, 2013" to the Trade Organizations Act 2013.
  - **A printed year must agree.** When the name carries a year and the law's title prints one, the two must be
    equal. "Family Courts Act of 1964" no longer resolves to the AJK Family Courts Act 1993. "Representation of the
    People Act, 1976" (264 citations; not held) no longer reaches the 1957 Act, "Sindh Civil Servants Act, 1973"
    (not held under that title) no longer reaches the Housing Foundation Act 2005, and "Evidence Act, 1872" no
    longer reaches the Indian Museum Act 1887.
  - A title that prints no year is still accepted ("Pakistan Penal Code, 1860" → the Pakistan Penal Code). The
    reprint fallback, which drops the year, keeps the same year rule.
- Result, the SC judgments relinked under D-126 and D-127 (`nizam.judgment_links/2`, 53,091 statute citations):

  | | 22 Nov (/1, generic plans) | 23 Nov, custom plans | 23 Nov, + D-127 |
  |---|---:|---:|---:|
  | Resolved | 41,960 | 38,853 | 36,034 |
  | Law not held | — | 6,647 | 7,457 |
  | No law named | — | 2,437 | 6,554 |
  | Unit not found | — | 5,154 | 3,046 |

  The 22 Nov figure included links that resolved only because the title filter did not filter (D-126), and the
  guesses above. A random sample of 40 resolved links read 40 correct. Relinking 207 judgments in reverse order
  now changes none of them. The golden citation check is unchanged: 581 queries, 580 correct, 0 wrong.
  - Misses that remain and are honest:
    - practitioner abbreviations with no recorded alias (NAB Ordinance, STA 1973, ITO 2001, ROPA, NRO, COCA,
      CSA). Aliases grow only from evidence a person reads (PRECEDENT-MODEL §4.1);
    - spellings the title search does not join ("Sindh Rented Premises Ordinance, 1979" against the held "Sind";
      "Qanoon-e-Shahadat" against "Qanun-e-Shahadat").

    Both are an alias slice, not a guess.
- Why: a citation linked to the wrong law is worse than one left unresolved (docs/04 R0, INV-1). Through "cases on
  this section" it puts a judgment under a provision it never read.
- Where: nizam/storage/citations.py (`_KIND_ONLY`, `_YEAR`); nizam/workers/judgment_links.py; tests/
  test_citation_guesses.py. A26's resolved figure is now 36,034 of 53,091.

### D-126 · 2026-11-23 · Every connection plans each statement for its own parameters (pg_search is not exact under a generic plan)
Area: L2 storage, linking, L3 (nizam/storage/db.py) · Status: standing
- Decision: `dsn()` sets `plan_cache_mode = force_custom_plan` on every connection the package opens: workers,
  readers, retrieval and the API pools.
  - **Found** relinking the judgments for D-125. The statute links resolved 41,940, against 41,960 the day before,
    with no change to the linker's statute code. Relinking 207 judgments in reverse order changed 4 of them.
  - **Cause:** psycopg prepares a statement on the server after five executions, and Postgres may then reuse a
    generic plan. Under a generic plan, pg_search 0.25.6's operators are not exact:
    - the match-all title search (`&&&`) stopped filtering. In the linker's own order, from the 26th judgment,
      "Pakistan Penal Code" put the Constitution first, so every s.302 PPC citation of that run (952) went
      unresolved;
    - "Section 4 of the Act. Finally" was linked to Article 4 of the Constitution;
    - run directly, the same query failed with `unrecognized node type`.

    The resolver caches each (law, label) for a run, so one bad lookup spread to every later citation of that
    section, and which lookup went bad depended on the order.
  - **Measured** (302 printed law names, three passes in one transaction):

    | Parallel workers | Plan cache | Result |
    |---|---|---|
    | 2 | auto | error (`unrecognized node type`) |
    | 0 | auto | error (`unrecognized node type`) |
    | 2 | force custom | 0 titles unstable; "Act. Finally" matches nothing |
    | 0 | force custom | 0 titles unstable; "Act. Finally" matches nothing |

    A first reading blamed parallel workers, and a serial wrapper was tried. The table shows parallelism is
    irrelevant: the serial run still lost s.302 PPC. The wrapper was removed.
  - **Checks:** a test makes many varied title lookups on one connection, then asserts "Act. Finally" matches
    nothing and s.302 PPC resolves to the Pakistan Penal Code. The judgments were relinked under the fix.
- Why: a citation resolved to the wrong law is the worst failure the citation path has (docs/04 R0). Planning each
  statement costs well under a millisecond here. The same operators carry L3's BM25 windows and citation fast path,
  so the fix belongs on the connection, not in one caller.
- Where: nizam/storage/db.py (`dsn`); tests/test_judgment_db.py. The corpus browser and the MCP database server
  (tools/) open their own connections and are not covered.

### D-125 · 2026-11-23 · One record per case: a short order and its reasons are joined by their case, not merged
Area: owner ruling, schema, L1 builder, linking, serving (docs/PRECEDENT-MODEL.md §3.3) · Status: standing
- Decision: the owner asked for item 1, "one record per case", to be built fully end to end. It corrects §3.3, which
  had a short order and its detailed reasons as "one judgment with two opinions".
  - **Kept:** one judgment per file read (D-118). A short order and its reasons stay two judgments, each with its
    own printed date. Merging them would move one file's paragraphs under the other's date partition, give the
    citations a date that is not theirs, and retire readings that are correct.
  - **What joins them is the case (0123):**
    - `judicial_case` is keyed `<court>/<type>/<number>/<year>` from the printed case line (`SC/CA/1507/2024`; no
      leading zeros). The key is built from words, never a row id, so rebuilding never breaks a stored reference
      (the INV-4 rule, read for cases).
    - `judgment_case`: the lead case, and the cases of the same type and year printed beside it ('Nos. 545 to 550
      of 2015'; ranges up to 500 are expanded, a wider one keeps its ends). A number of another type in the line
      ('and CMA No. 2382') is an application in the case, not another case.
  - **The case line is read by its own grammar** (`nizam/corpus/judgment_case.py`). It reads the lead number after
    the type's printed form, and the year that closes the list. The header parser's `case_number` and `case_year`
    differ for 44 judgments. I read all 44 and the grammar was right each time ('CMA No.1652/2013 in SMC No.16 of
    2011' is CMA 1652 of 2013, not 2011). The case line is the record, and the difference is kept
    (`header_differs`). A line with no number ('No. Nil') or no year closing it is not placed in a case, and its
    state row says which.
  - **Reasons for a short order** (`judgment_relation` `reasons_for`):
    - the court's own statement, read in the first three and last four body paragraphs: "the above are the
      reasons for our short order dated 22.4.2024", "… of even date", "… announced by us on 31.05.2013";
    - the short order's date is recorded with its basis (printed, even date, earlier in the paragraph, not
      printed);
    - a statement inside a quotation (the court quoting an earlier order) is not read;
    - the short order is linked only when the case holds exactly one other judgment decided that day, and that
      judgment's own record marks it as a short order: an opinion headed SHORT ORDER, or "for reasons to be
      recorded later".
  - **Copies** (`copy_of`): two judgments of one case whose bodies overlap at 0.90 or more (word 5-gram Jaccard), on
    the same day when both are dated. The longer body is kept. `v_shown_judgment` leaves the copy out of lists and
    search; opened directly, it names the copy kept.
  - **Case citations resolve to the case** (`nizam.judgment_links/2`): "Civil Appeal No. 984 of 2018" resolves
    when the case is held, however many decisions it has. `dst_judgment_id` is set only when the case holds one,
    and a judgment citing its own case is `own_case`. Under /1 a case with several orders was 'ambiguous', and a
    number was matched only through the header parser's fields.
  - **Readers:**
    - the judgment page carries `case`: the cases decided, the other decisions with dates as shown (D-124), the
      reasons statement both ways, and copies;
    - `GET /v1/precedent/cases/{court}/{type}/{number}/{year}` serves one case's decisions on or before `as_of`,
      and the judgments citing it;
    - precedent hits carry `case_key`, `gives_reasons` and `short_order_on`; coverage counts cases.
  - **Audit A28:** the tables are exactly the release under one builder, and relations stay inside their case and
    rule.
- Result, SC (rebuilt from the 3,105 released judgments):

  | | Count |
  |---|---:|
  | Judgments placed in a case | 3,031 |
  | Not placed: no number printed / no year read | 10 / 64 |
  | Cases (with those decided together) | 6,935 |
  | Joined-case memberships | 4,316 |
  | Reasons statements | 326 |
  | of which the short order held and linked | 18 |
  | of which dated by print / even date / the paragraph / not printed | 100 / 155 / 15 / 56 |
  | Second copies | 1 |
  | Header readings that differ (case line kept) | 44 |

  Precision, author-read: a first sample of 40 reasons statements read 38 correct. The faults were a quotation and
  "of today", and both are fixed. A fresh sample of 40 after the fixes read 40 correct, and all 18 linked short
  orders are short orders by their own words. The copy threshold sits in a gap: one pair scores 0.999 and the next
  0.52.
- Why:
  - The case is what lawyers cite and what later layers resolve to: the citator (§4.2), lineage (§3.5), and "this
    case's other orders".
  - Keying it by printed words keeps every stored reference stable across rebuilds.
  - Two dated files stay two dated facts (INV-1). A short order's printed date is the decision announced, and the
    reasons' own date is when they were given.
- Where: infra/postgres/migrations/0123_judicial_case.sql; nizam/storage/case_key.py; nizam/corpus/judgment_case.py;
  nizam/workers/{judgment_cases,judgment_links}.py; nizam/storage/judgment_read.py; nizam/retrieval/precedent.py;
  nizam/api/precedent.py; tests/test_judgment_{case,db}.py; tools/audit/criteria.sql (A28); docs/SCHEMA.md,
  docs/CORPUS-CRITERIA.md.

### D-124 · 2026-11-23 · A judgment with no usable decision date is released marked undated, never dated by a guess
Area: owner ruling, schema, L1 parser, linking, serving (docs/PRECEDENT-MODEL.md §3) · Status: standing
- Decision: the owner ruled "release the undated marked as undated". It supersedes D-118's J1 hold.
  - **Who:** a judgment that prints no decision date, or prints dates that contradict each other (two signed dates,
    or a hearing after the date read).
  - **0122:** `decided_on_basis = 'undated'`, with `undated_reason`, and `decided_on_printed` NULL.
    `ck_judgment_undated` ties the three together.
  - **The date column:** `decided_on` stays the partition key and the research-date filter, so it cannot be NULL.
    For an undated judgment it holds the **latest possible day**: the day the court's archive was first observed
    holding the bytes (`judgment_source.observed_at`). A research date before that never returns the judgment, the
    conservative reading of INV-5 for case law. That day is never shown as the decision date.
    - `v_release_judgment.decision_date` is NULL for an undated judgment.
    - The readers render "date of decision not printed", with `decided_no_later_than` and `decided_not_before`
      beside it.
  - **`decided_not_before`:** the printed date of hearing, else 1 January of the case year. A hearing date that is
    the one in conflict is not used.
  - **Links:** an undated judgment's citations are linked with no version (`not_dated`), because the text the court
    read cannot be chosen without the date. "Cases on this section" lists dated judgments first and undated ones last.
  - **Coverage:** `v_judgment_coverage` counts undated judgments in one row with year NULL. Search reports them as
    `undated`.
  - **The parser `nizam.judgment/3`:** only the files held at J1 were re-read (`--held J1`). No released judgment was
    retired. Reading those files found three reader defects:
    - a closing date line ("LAHORE / 12.02.2026") had opened a false paragraph "12", hiding the date. `_PARA` now
      refuses a number followed by a digit;
    - "22d December" was not read;
    - a hand-filled blank ("ANNOUNCED ON _14th _January, 2011") was not read.

    No released judgment had the false paragraph (checked: 0 body paragraphs opening on the rest of a date).
  - **Audit A25** now also asserts that every undated judgment's latest-possible day equals the archive's first
    observation, and that none of its links claims a version.
- Result, SC archive:

  | Of the 327 held at J1 | Judgments |
  |---|---:|
  | Dated after the reader fixes | 13 |
  | Released undated | 314 |
  | of which "no printed date" | 283 |
  | of which conflicting dates | 31 |
  | of which bounded by a hearing date | 180 |
  | of which bounded by the case year | 131 |
  | of which with no lower bound | 3 |

  Released SC judgments are now 3,105; 193 files are still held (court not resolved, no heading, J3).
  Linking the 327: 9,977 citations resolved, all `not_dated` for the undated ones.
- Why:
  - A judgment the court published is evidence of the law, so withholding it for a missing date lost precedent.
  - Guessing a date would break INV-1: a decision date is a rendered fact.
  - The latest-possible day is the only bound that is certainly true, and using it as the filter can hide a
    judgment from an early research date but can never show one before it existed.
- Where: infra/postgres/migrations/0122_undated_judgments.sql; nizam/corpus/judgment.py;
  nizam/storage/{judgment_write,judgment_read}.py; nizam/workers/{judgments,judgment_links,judgment_chunk}.py;
  nizam/retrieval/precedent.py; tests/test_judgment_{parse,db}.py; tools/audit/criteria.sql (A25).

### D-123 · 2026-11-22 · Supreme Court precedent landed end to end: courts, judgments, links to the law, search, routes
Area: owner ruling, L1/L2 schema, linking, L3, L6 (docs/PRECEDENT-MODEL.md) · Status: standing
- Decision: the owner asked to add precedent starting with the Supreme Court, "fully end to end". Built in order,
  each slice tested before the next.
  - **0118, courts and authority (D-116).** 8 courts, 5 superintendence rows, 6 jurisdictions and 7 binding rules,
    each citing its source by (observation, ordinal, unit, exact words). The migration refuses a seed whose words
    are not printed, and audit A24 asserts the same on every run. `nizam/storage/authority.py` resolves
    `Binding | NotBinding | NotRecorded` as at the research date.
  - **0119, the judgment ladder.** `judgment_source → judgment_document → judgment_block → judgment →
    judgment_opinion → judgment_paragraph`, with `judgment_lineage`, `case_type` (19 SC types, seen in the archive),
    the statute and case reference tables, and release views.
    - **A ladder of its own** (correction to D-118 §3.1, which said judgments enter by the statute ladder):
      criteria C1–C9 assert that every block of a landed observation belongs to a provision of a law, which no
      judgment is. Sharing source_observation, blob and document would have failed about ten criteria.
    - **Partitions:** judgment and judgment_paragraph are partitioned by decision date (a catch-all before 2010,
      then 2010–2027), created ahead of time.
  - **The parser `nizam.judgment/2`** (nizam/corpus/judgment.py) reads the header, opinions, printed paragraph
    numbers in sequence, footnotes, furniture and closing. The decision date comes from the closing ("Announced …
    on", "<place>, the <date>", or "Date of decision"), never from the hearing, a filename or the year folder: the
    folder is the case year, and `c.p._600_2020` was decided on 26 Jan 2023.
  - **The archive** (`scp_judgments.zip`): 3,750 files, 3,744 distinct.

    | Outcome | Files | Detail |
    |---|---:|---|
    | Released | 2,778 | |
    | Held | 520 | no printed decision date (J1) 327; court not resolved 70, mostly a separate note or an "order of the court" filed alone, or a damaged header; no heading 63; no case number (J3) 59; unreadable 1 |
    | Waiting for OCR | 438 | no text layer 423, a thin layer 8, Urdu 7 (the D-114 lane) |
    | Duplicate (J6) | 8 | |

    Check: of 248 parsed files whose names carry a date, 188 agree. Most of the rest name a later release of
    reasons, not the decision. The printed words are stored with every date (`decided_on_printed`).
  - **Links (D-119), as built:**
    - The grammar moved to `nizam/storage/citations.py`, not `nizam/shared/`. `.importlinter` contract 3 keeps
      domain logic out of shared/, and storage is importable by both L3 and the workers.
    - **0121:** a bare citation ("section 497(2)") takes the law the judgment last named for the same kind of unit,
      recorded `inherited` with the citation it came from. In a 150-judgment dry run this lifted resolved citations
      from 1,733 to 3,328 of 3,800. No default law is assumed.
    - The version is read through `operative_provision` at the decision date (INV-5). Most of the codes are served
      only from capture because an amendment is undated (the PPC, for one), so most links are `not_dated`. The
      reader says "the text this court read is not held" rather than showing today's text as the court's.
  - **0120, search:**
    - BM25 on the partitioned `judgment_paragraph` (pg_search 0.25.6 propagates a parent's index; tested on this
      build).
    - `judgment_chunk`: offsets into paragraphs, with the CPU bge-m3 generation's sign bits and HNSW. One table:
      correction to D-121's "partitioned", since one court is not yet large.
    - `nizam/retrieval/precedent.py` fuses BM25, dense and "judgments citing the provision the question names"
      by RRF (k = 60), one hit per judgment.
    - Each hit carries its binding status for a named forum, the law it read with whether that text is still
      operative, and the coverage searched. It is discovery, not an answer, and passes no gate (INV-2).
  - **Routes:** `/v1/precedent/search`, `/v1/precedent/judgments/{id}`, `/v1/law/provisions/{id}/judgments`,
    `/v1/precedent/authority`, `/v1/precedent/coverage`.
  - **Audits A25–A27:** the judgment ladder, the links, and the chunks are each exactly the release.
- Not done, and why:
  - **The 8B GPU space for judgments** (D-121): the Kaggle top-up reads `chunk` only and needs a judgment input
    path.
  - **Treatments, invalidations, the citator and proposition review** (D-117, docs/06 §5).
  - **Party display redaction rules:** `parties_display` is NULL everywhere, and party names are never served or
    searched (D-122).
  - **Short orders and detailed reasons** are separate judgments per file, linked to nothing yet. D-118 calls them
    one judgment with two opinions; merging them needs a case-identity rule.
  - **A precedent stratum in the golden set** and a calibrated precedent gate.
  - **The 438 scans.**
  - **The mobile screens.**
- Why this order: each slice reads the one before (docs/PRECEDENT-MODEL.md §7). The SC first, as the owner asked
  and as §7 recommends: the cleanest archive, the only one with source URLs, and the most binding court held.
- Where: migrations 0118–0121; nizam/corpus/judgment.py; nizam/storage/{authority,citations,judgment_write,
  judgment_read,judgment_linking}.py; nizam/workers/{judgments,judgment_links,judgment_chunk}.py;
  nizam/retrieval/precedent.py; nizam/api/precedent.py; tests/test_{authority,judgment_parse,judgment_db}.py;
  tools/audit/criteria.sql (A24–A27); logs in E:/nizam-data/acquire/judgments-sc-*.log.

### D-122 · 2026-11-22 · Precedent coverage is shown with every answer; party names are redacted by category; no judge analytics
Area: serving, security (docs/06 §5.1, docs/11) · Status: standing
- Decision:
  - `v_judgment_coverage` (court × year: held, source, last crawl, gaps) travels with every precedent answer and
    `AuthoritySignal`. "No adverse treatment found" is always qualified by it.
  - `parties_display` is redacted for sensitive categories (family, sexual offences, minors, medical). Each category
    cites its statutory basis from the corpus, or is marked as product policy.
  - Party names are not a search key.
  - Judges are recorded for bench composition and authorship only: no per-judge outcome statistics, no prediction.
- Why:
  - The inventory is very uneven: Sindh's 55,075 files hold no text, and FCC, IHC, BHC, FSC, AJK and GB are absent.
    An absence of evidence over that coverage must never read as "good law".
  - docs/06 forbids predicting a judge.
- Where: docs/PRECEDENT-MODEL.md §6.2–6.3.

### D-121 · 2026-11-22 · Judgment chunks and vectors are their own tables, in the same embedding generations
Area: schema, retrieval (docs/03 §3, docs/04 §6) · Status: standing
- Decision:
  - `judgment_chunk` holds offsets into `judgment_paragraph.text`, partitioned by `decided_on`. It carries its own
    bge-m3 `bit(1024)` column, plus `judgment_chunk_embedding_gpu` (`bit(4096)`). Each space has its own HNSW and
    BM25.
  - The encoders and generations are the statutes' own, so one query vector searches both.
  - Citations above L2 are judgment paragraphs (INV-4).
- Why:
  - `chunk` is defined against `provision_version`, and A20–A22 assert it equals the statute release.
  - A judgment span must never pass the statute gate; precedent mode needs its own calibrated gate.
  - Date partitions prune.
- Where: docs/PRECEDENT-MODEL.md §6.1.

### D-120 · 2026-11-22 · Law-reporter reprints are not landed; their citation is kept as an identifier
Area: corpus, owner delegation (nizam-corpus copyright line, docs/04 §R0) · Status: standing
- Decision:
  - A judgment file that opens with a reporter citation and editorial headnote is recorded as a non-authoritative
    copy and not landed. Detection: a reporter citation in the first lines plus at least four `---` separators,
    with a person reading the borderline cases.
  - Its citation ("2014 MLD 446") becomes a `reporter_ref` alias on the judgment once the official copy is held, and
    the official copy is recrawled.
- Why: headnotes are the reporter's copyright. A 150-file first-page sample found them in 0 SC files, 12 LHC files
  and 13 PHC files, roughly 900 files across both High Courts.
- Where: docs/PRECEDENT-MODEL.md §5; docs/DEFERRED-SOURCES.md item 7 (measured 22 Nov).

### D-119 · 2026-11-22 · Judgments link to the provision version in force on the decision date, by one shared citation grammar
Area: linking (docs/03b §6, D-097, D-108) · Status: standing
- Decision:
  - **`judgment_statute_reference`:**
    - a derived table, linker `nizam.judgment_links/1`, rebuilt from the release, with audit A24;
    - it resolves each printed citation ("S. 302(b) PPC", "u/s 497 Cr.P.C.", "Article 199") to the deepest unit and
      to **the version valid on `decided_on`** in the deciding court's territory;
    - it records `role` (charge, quoted, challenged, interpreted, cited) and the resolution state;
    - `amended_since` and `repealed_since` are computed at read time.
  - **`judgment_case_reference`** resolves cited cases by (court, case number, year) or a reporter alias.
  - **`judicial_invalidation`**, lawyer-verified, feeds `legal_edge` `invalidated_by`, effective from the date the
    decision sets (Art. 203D(2)(b)) and held back while an FSC appeal lies (203D(2) proviso).
  - The grammar and aliases of `nizam/retrieval/citations.py`, and the title resolver of `nizam/storage/linking.py`,
    move to `nizam/shared/` so that L3 and the L1/L2 worker share one copy.
- Why:
  - A court reads the law as it stood when it decided. A judgment on a since-substituted section must say so.
  - Two citation grammars would drift.
  - A worker importing L3 breaks the layer rule.
- Where: docs/PRECEDENT-MODEL.md §4.

### D-118 · 2026-11-22 · A judgment has opinions; paragraphs cite by printed number; no decision date, no landing
Area: schema (docs/03 §2.5, docs/06 §5.2) · Status: standing; the J1 hold ("no decision date, no landing") Superseded by D-124
- Decision: judgments enter by the statute ladder (observation → blob → document → text_block). The new tables:
  - **`judgment`** (partitioned): `court_code`, `seat`, `decided_on` with its printed basis, the case type and
    number, the jurisdiction invoked, the bench kind and size, `reported_flag`, and a neutral citation only when
    printed.
  - **`judgment_opinion`:** judgment of court, majority, concurring, dissent, short order, detailed reasons. A short
    order and its later reasons are one judgment.
  - **`judgment_paragraph`:** `printed_no` or NULL; the citation falls back to the page, never an ordinal (INV-1).
  - **`judgment_translation`** for official Urdu translations.
  - **`judgment_lineage`** (appeal, revision, review; affirmed, reversed …).
  - **`case_type`.**
  - **Gates J1–J8.** A judgment with no printed decision date is held, never dated from the upload or the filename.
- Why:
  - docs/06 filters evidence by opinion, but docs/03 had no opinion table.
  - The SC archive holds short orders and detailed reasons as separate files of one case.
  - A synthetic paragraph number is a generated citation.
- Where: docs/PRECEDENT-MODEL.md §3.

### D-117 · 2026-11-22 · Two treatment vocabularies (case and provision); appeal history is lineage, not treatment
Area: schema, L5 (docs/03 §1.1, docs/06 §5) · Status: standing · Supersedes docs/03 §1.1's `treatment` enum
- Decision:
  - **`case_treatment`:** cited, applied, followed, approved, explained, distinguished, doubted, disapproved,
    overruled, per_incuriam. Polarity is a fixed map, not a stored column.
  - **`provision_treatment`:** cited, applied, interpreted, upheld, read_down, struck_down, declared_repugnant.
  - "Affirmed" and "reversed" move to `judgment_lineage`.
  - Negative treatments, invalidations and reversals display only when `lawyer_verified`.
- Why:
  - docs/03 (7 values) and docs/06 (11 values) conflicted. docs/06 owns treatment (docs/04 §6.5).
  - A case's appeal outcome and a later court's view of its reasoning are different facts.
  - A stored polarity could contradict its treatment.
- Where: docs/PRECEDENT-MODEL.md §2.

### D-116 · 2026-11-22 · Courts are data; whether a decision binds is a dated rule read from the Constitution's text
Area: schema, serving (docs/03 §1.1, docs/04 §6.1, docs/06 §2.1) · Status: standing · Supersedes docs/03 §1.1's `court` enum
- Decision: the tables are `court`, `court_seat`, `court_alias` (observed headers only), `court_jurisdiction`,
  `court_superintendence` and `authority_rule`.
  - **`authority_rule`** stores binding rules only. Each has a validity under EXCLUDE (no overlaps), and exactly one
    source: a provision version or a judgment paragraph.
  - **Seeds, read from served records:**
    - Art. 189 of the 2016 copy: SC binds all courts.
    - The 27th Amendment Act s.34 (commenced 2025-11-13), substituting Art. 189: FCC binds all courts including the
      SC (189(1)), and the SC binds all courts except the FCC (189(2)).
    - Art. 201: a High Court binds its subordinate courts, subject to Art. 189, with Art. 203 for "subordinate".
    - Art. 203GG: the FSC binds the High Courts and their subordinate courts, subject to 203D/203F.
  - **Gaps:** a gap between dated texts is filled only from amendment records.
  - **Not recorded:** the AJK and GB courts (their constitutions are not held) and the bench rules (case law).
  - **The resolver** returns `Binding | NotBinding | NotRecorded`, read as at the research date.
- Why:
  - The enum had no FCC, no AJK or GB courts, and no dates. docs/04 §6.1 marked it stale.
  - Art. 189 changed on 13 Nov 2025, so whether an SC decision binds depends on the date.
  - Every rule must be replayable from a record (INV-1, INV-3).
- Where: docs/PRECEDENT-MODEL.md §1. Version ids of the seeds are in §1.3.

### D-115 · 2026-11-22 · A notification with no numbered paragraphs is one citable unit, "Notification"
Area: L1 segmentation, L2 schema and serving (docs/02 §5, docs/03 §2, docs/03b §3) · Status: standing
- Decision: the owner asked for the leftovers of D-113 to be fixed ("fix these also"). 307 regulator texts were
  blocked because their operative words sit in one unnumbered paragraph: an SRO or SECP notification ("In exercise
  of the powers conferred by ... is pleased to direct that ..."). The segmenter read that paragraph as preface, so
  no unit held law.
  - **New provision kind `notification`** (migration 0117). Its label is the word the page prints over it,
    "Notification", never a number. The citation renders as "<title>, Notification" from records (INV-1); the path is
    `<prefix>.notif_Notification`. Its depth is 3, a section's grammar rank.
  - **New profile `notification-v1`** = default + two rules:
    - `gazette_masthead_part`: the Gazette's "PART II / Statutory Notification(s)" masthead is a printing head, not
      a Part of the law. Its blocks become preface and its children are lifted to the root unchanged.
    - `notification_unit`: from the number line ("S.R.O. 123(I)/2024", "No. ...") or a NOTIFICATION heading
      through to the formula's paragraph end, the closing file number or the signature, the paragraph is one unit;
      the law's numbered items (clauses, sub-paragraphs), and every unit that is not a schedule, form, appendix or
      annexure, go under it.
  - It applies only to documents pinned to `notification-v1` before their first parse (`pin_segmentation_profile.py
    --observations`). No released law changes, because released laws replay under their own pin.
  - Serving code knows the kind: chunking, unit search, the Kaggle embed inputs, assembly, `library_read`
    (`render_citation`), the mobile `law_units`.
- Result, 22 Nov 2026:
  - Of the 292 notification-shaped texts the rule fires on 238; preflight under the profile predicted 240 clean. One
    hidden draft was excluded and one more is not a law, so 238 were landed (`recrawl-2026-11-22/1`, observations
    15450–15687) and all 238 passed the gates (10,572 → 10,810). 237 carry one `notification` unit; the 238th,
    the SECP Unit Linked Products Fund Rules 2015, has rules, and the rule stands aside.
  - D-113's first-page sweep, run over the 238, found two more drafts behind ordinary titles: doc 11711 (SRO
    1247(I)/2017, "objections or suggestions ... within seven days of placement of the draft") and doc 11796 (S.R.O.
    1349(I)/2025, "DRAFT AMENDMENTS ... comments, if any"). They are recorded `source_not_law` (0116;
    `tools/record_not_law.py`, now idempotent). Mentions of "draft", "circular" or "guidelines" inside operative
    text were read and are law. **Released: 10,808** (236 notifications and rules).
  - The status and date recorders (record_enacted_dates, record_commencement, record_status, then
    apply_instrument_metadata) are not part of `post_replay_sequence.sh` and had not run since D-113. Run now: 154
    enactment dates and 18 commencements recorded, 456 laws presumed in force under the owner presumption (16 Nov),
    D-113's 230 among them. **Current: 8,242 → 8,700.**
  - Retrieval: the chunk table follows the release (A20); 18,154 chunks were re-cut or added (split-document
    re-materialisation re-cuts about 17.6k each run) and embedded on the CPU; the 8B GPU vectors are topped up on
    Kaggle (A22). Links rebuilt; golden sets 1–10 rebuilt with 0 problems.
  - That Rules text carried a false section: page 4 prints "... set out as Annexure 2. A life insurer may ...", the
    text layer breaks after "Annexure", and "2." opened a section "2" holding the rest of rule 7. It was held, read
    from the page (`tools/evidence/annexure-wrap-2026-11-22/`, a text reading joining the wrapped line), replayed
    (sections 16 → 15, S7 0) and re-verified. A scan of all 238 for a section opening on a continuation found no
    other.
- Not done here, and why:
  - The wrapped-reference guard (`_REFERENCE_LINE_END`) does not list "Annexure", "Schedule", "Form" or
    "Appendix" as reference nouns. Adding them changes the default profile's output, so it waits for a new profile
    and a corpus-wide count of the docs it would change. Open question.
  - Still blocked from the drops: 88 texts with repeated section numbers (S7) need a decision per document against
    the page; about 65 have no structure the rule recognises; 6 FBR 2026 consolidations need a rule for a newer
    consolidation of a law already served, which docs/03 does not have.
- Why one unit, not one unit per sentence or a synthetic "paragraph 1":
  - The notification is the citable act. Gazette practice cites "Notification No. S.R.O. ..." for the whole text.
  - A number the page does not print is a generated citation (INV-1). A label the page prints is not.
- Where:
  - nizam/corpus/segment.py (`gazette_masthead_part`, `notification_unit`, profile `notification-v1`, path
    abbreviation `notif`); infra/postgres/migrations/0117_notification_unit.sql;
  - nizam/storage/chunking.py, unit_search.py, library_read.py; nizam/retrieval/assembly.py;
    tools/kaggle/embed_inputs.py; tools/pin_segmentation_profile.py (`--observations`);
    apps/mobile/lib/domain/law_units.dart;
  - tests/test_notification_unit.py; tools/evidence/hold-annexure-wrap-2026-11-22.sql; tools/record_not_law.py.
- Process rule: `tools/post_replay_sequence.sh` gains step 4a3, the status chain (enacted dates → commencement →
  statutory repeals → status → apply repeals → apply metadata), before 4b refreshes serving. A landing can no longer
  release laws without the owner's presumption of force.

### D-114 · 2026-11-22 · Scans are read by Google Document AI and released where a second engine agrees
Area: owner ruling, L1 lane E4 (docs/02 §4) · Status: standing · Supersedes D-034 (scans not landed)
- Decision: the owner asked for the held scans to be read with Google Document AI ("use this for quick correct ocr of
  docs and release further quickly") and gave the processor: Document OCR, region us,
  `projects/189384242594/locations/us/processors/537ddf134d0c28d0`. D-034's rule that scans are not landed ends.
  - **Reader.** `nizam/corpus/ocr_docai.py` produces lane E4's `ExtractedDocument` unchanged in shape:
    - each paragraph is a block, in PDF points of the original page;
    - each block's confidence is its tokens' mean, and the document's mean is token-weighted;
    - the metadata keys `verify_ocr` reads keep their meaning;
    - the extractor names the processor version, so a newer model is a new revision.
  - **Requests.** PDFs are cut into 15-page parts, the online limit read from the limits page on 22 Nov 2026. Every
    response is kept gzip-compressed under `E:/nizam-data/ocr/docai/<version>/<sha256>/`. A re-run, or the landing
    after a preflight, reads the stored response and never pays for the page twice.
  - **Credentials.** Application Default Credentials. Only the PDF bytes and the processor name leave the laptop.
  - **Run.** `nizam.workers.ocr --engine docai` (threads, because it is network-bound); `pipeline.sh` takes
    `OCR=1 OCR_ENGINE=docai`.
- **Verification: an independent second reader.** Tesseract reads every scan on the laptop
  (`tools/acquire/second_read.py`, the existing `ocr_pdf` unchanged). `nizam/corpus/crossread.py` compares the two
  readings page by page:
  - character recall and precision over letters and digits, both at least .90;
  - ordered word-bigram precision of the release reading, at least .70, which catches interleaved columns.

  A page the second reader could not read (under 80 characters) does not vote. `verify_ocr` (v7) adds the cross-read
  as a problem for every Document AI revision without a page-read assertion. `preflight_segment.py --ocr docai
  --second-read DIR` predicts the same before landing. Every other gate is unchanged: confidence .70, legal-token rate
  .25, 40 words a page, S7, contents, leakscan.
- **Thresholds.** They are provisional. They were fixed before any Document AI output was seen, from Tesseract's
  measured confidence on the first AJK sample (.88–.95). They are recalibrated once, on dev pages that were page-read,
  and the change is logged. They are never tuned per document. A page that disagrees is named for a page read, not
  averaged away.
- Why:
  - Lane E2's acceptance is two independent libraries agreeing over the same bytes. Two OCR engines that share no
    model agreeing on a page is the same kind of evidence.
  - Page-reading every page as D-076 did does not scale to 1,000+ laws. The D-076 rule stays for any page the two
    engines dispute.
  - Not measured: Document AI's own accuracy on these scans, and its price. The pricing page did not load on
    22 Nov 2026, so no price is quoted here.
- Where:
  - nizam/corpus/ocr_docai.py, nizam/corpus/crossread.py, nizam/workers/ocr.py (`--engine`), nizam/workers/verify_ocr.py
    (`_crossread`, VERIFIER 7);
  - tools/acquire/second_read.py, tools/acquire/preflight_segment.py (`--ocr`, `--second-read`), tools/recrawl/pipeline.sh;
  - tests/test_ocr_docai.py, tests/test_crossread.py.

### D-113 · 2026-11-21 · The held-back regulator sources: the binding text-layer instruments landed; drafts, guidance and scans not
Area: owner ruling, L1 acquisition and release (docs/02 §2, §8; docs/DEFERRED-SOURCES.md items 1–5) · Status: standing
- Decision: the owner said "add data of these all as much as u can". This takes up D-100's held list, apart from
  judgments, which wait for their own pipeline. Five drops were taken; the bytes come from the September zips in
  E:/nizam-data:
  - FBR codes;
  - FBR Customs SROs (the copy in the Peshawar bundle, whose manifest names each file's URL);
  - SECP;
  - PSX;
  - GB.

  Each landed file carries:
  - its official URL from the drop's manifest (`canonical_url`);
  - its zip member and scraper run (`source_metadata.drop`);
  - the date the scraper fetched it (`fetched_at`), which opens provision validity.

  FBR, SECP and PSX land as `pk-federal`, as the Ministry of Law's DRS files did. Their hosts join the allow-list.
  - **The two GB laws** (Civil Servants Act 2011; Government of Gilgit-Baltistan Order 2018) have no manifest. They
    were fetched live from gilgitbaltistan.gov.pk on 21 Nov and are byte-identical to the zip, so they carry that URL.
- **What counts as law** (the recommendations in DEFERRED-SOURCES, taken):
  - **Landed:** Acts, Ordinances, Rules, Regulations, SRO notifications, and the PSX Rule Book.
  - **Not landed:** SECP circulars, guidelines and directives, and every other PSX file (notices, forms, policies,
    schedules of charges). These are regulator guidance, not legislation.
  - **Drafts are never law.** 172 drafts were left out on their titles before landing.
  - **Held laws are left out** on the 19 Nov comparison. A "possible match" counts as held unless its title amends
    something, because an amending instrument is a different instrument from the one it amends.
- **The same file twice, or an older dated consolidation:** only the newest of each instrument is staged
  (`tools/acquire/stage_drops.py`).
- **The gates were unchanged:** stage, then `preflight_segment.py`, then `select_landing.py` (text layer; clean or
  leaky), then `land_missing.py --staged`, then `tools/recrawl/pipeline.sh`.
  - **251 landed:** 9 FBR, 27 Customs SROs, 213 SECP, 2 GB. PSX's Rule Book was blocked: its rules repeat labels
    (S7 = 20).
  - All 251 passed verification: 248 character-perfect, the worst precision .99917, and none for text review.
  - All 251 segmented and were released; the release rose from 10,342 to 10,593. Two fixes were needed on the way:
    - **Extraction:** a media box with a fractional origin ('[0 .02 598.3 846.72]') made PyMuPDF refuse the crop box,
      and 29 SROs failed. Boxes agreeing within a point are now treated as the same page (`nizam/corpus/extract.py`).
      Only files that used to fail can change.
    - **Staging:** "Amended upto" no longer reads as an amending instrument.
- **Not law after all: 21 taken back out** (migration 0116 `source_not_law`). A first-page sweep of every landed law
  found:
  - 19 drafts published for consultation, whose titles do not say so ("The following draft of the X Regulations …
    proposed to be made … objections or suggestions");
  - one SECP circular;
  - one press release.

  Each is recorded with the printed words and their block, and `v_release_instrument` leaves them out. A hold would
  have been untruthful, and 0065 needs an authoritative counterpart the corpus does not have. The release stands at
  10,572: +230 laws.
- **Kinds.** The title outranks the catalogue, so amending SROs were typed `rules` or `regulation`, and one
  `constitution`. 62 were corrected to `notification` or `sro` by 0101 assertions, each quoting the printed
  NOTIFICATION or S.R.O. line (`tools/record_drop_kinds.py`). A principal "X Regulations, 2015" made by SRO keeps
  its kind.
- **Left (docs/DEFERRED-SOURCES.md, updated):**
  - **Scans:** 266 in these drops (FBR 7, Customs 11, SECP 248) plus the 16 GB Act scans, and the earlier 874 AJK
    and 151 GB scans.
  - **Text-layer files the segmenter cannot yet structure:** 410.
    - 290 are notifications with no numbered sections. Their operative lead-in falls outside every unit, so they need
      a rule serving an unnumbered notification as one unit with its paragraphs.
    - The rest repeat labels (S7) or fail evidence.
  - **The six FBR 2026 consolidations of laws held** (Customs, Sales Tax, Federal Excise, the Income Tax Ordinance
    twice, the Finance Act 2026). These need the newer-consolidation rule docs/03 lacks.
- Where:
  - tools/acquire/stage_drops.py, select_landing.py (drop provenance); tools/recrawl/land_missing.py;
  - nizam/workers/recover_acquisition.py (allow-list); nizam/corpus/extract.py;
  - infra/postgres/migrations/0116_source_not_law.sql; tools/record_not_law.py, tools/record_drop_kinds.py;
  - E:/nizam-data/acquire/drops-2026-11-21/ (staged, preflight, select and excluded files per drop).

### D-112 · 2026-11-21 · ADR-1d after reranking: the CPU generation keeps its sign bits
Area: architecture (ADR-1d, D-005), L2 vectors, L3 dense generator · Status: standing; settles D-098 item 4 for bge-m3
- Decision: the CPU generation (bge-m3, `bit(1024)` in `chunk.embedding`) keeps binary storage. Measured after
  reranking, as D-005 requires, binary costs 0.6 NDCG@10 points, inside the 2-point allowance.
- **The float arm is exact.** D-098 stored no float vectors, and a sample would only approximate float retrieval, so
  the whole corpus (1,132,254 chunks) was re-embedded in float on a Kaggle T4.
  - `tools/kaggle/embed_kernel.py` gained `KG_KEEPFLOAT=1` and `KG_REV`. The revision is pinned to the generation's
    own commit 5617a9f6, because the kernel had embedded the hub head before.
  - It took 1.52 h. It returns, per dev question, the served window (900 chunks) nearest by float cosine and by
    Hamming on the same vectors' sign bits.
  - The questions went without gold (`evals/adr1d_export.py`). A smoke run proved the space first: 0.99998 bit
    agreement with `chunk.embedding` over 20,000 chunks.
- **The two arms** (`evals/adr1d_eval.py`, dev, 276 answerable questions):
  - **binary** is the served `dense_units` over the stored bits;
  - **float** is the float window collapsed by the same rule.

  Both pass serving's INV-5 gate, keep 50 units, and are reranked as served on the CPU profile (int8 mMiniLM over the
  first 10 units at 800 characters).
  - **Same space:** the run's Hamming window against an exact scan of the stored bits has Jaccard .985 on average
    (min .946, 28 questions). The few differences are passages that replays added, embedded by the CPU int8 encoder.

  | (float − binary, paired bootstrap) | float | binary | difference [95% CI] |
  |---|---|---|---|
  | dense NDCG@10 | .451 | .416 | +3.5 [+1.1, +6.0] |
  | dense recall@50 | .750 | .703 | +4.7 [+1.5, +8.2] |
  | **reranked NDCG@10** | .461 | .455 | **+0.6 [−1.7, +2.9]** |
  | reranked MRR@10 | .437 | .434 | +0.3 [−1.9, +2.6] |
- **Reading it honestly.**
  - Before reranking, the sign bits cost real ranking quality, a significant 3.5 NDCG and 4.7 recall@50 points,
    confirming D-098's dense-only finding.
  - The reranker recovers almost all of the NDCG. The rule is met on the point estimate, but the interval's upper end
    (2.9) does not exclude a cost above 2 points.
  - The recall@50 loss stays in the dense generator. In serving it is partly carried by the hybrid's lexical side,
    which this dense-only arm leaves out.
  - docs/10 §7.1 also asks that "Recall@50 passes" (≥ 0.90). The CPU profile misses it with float vectors too: dense
    alone .750, the served hybrid .764 on dev (D-098). That is a limit of the CPU profile, not of the storage. Binary's
    own share is the 4.7 points above.
  - Consequences: binary stays, and the halfvec fallback is not built. If the CPU reranker's depth grows beyond 10
    (a faster host, D-101), the check re-runs: the deeper the reranker reads, the more the dense window's recall
    matters.
- **The GPU generation (Qwen3-Embedding-8B) is not re-measured here.**
  - Its served path already re-ranks the Hamming window against stored halfvecs at precision (`rescore_dims`, 0112).
  - Dense-only, its sign bits lost nothing (D-099: bits r50 .968 against float .940).
  - A float re-embedding of the corpus would take about 11 GPU-hours. It is recorded as not measured, and low risk.
- Where: evals/adr1d_export.py, evals/adr1d_eval.py, evals/results/adr1d-dev-2026-11-21.json;
  tools/kaggle/embed_kernel.py, tools/kaggle/kg.sh (KG_KEEPFLOAT, KG_REV); run nizam-embed-run-adr1dfull (account 2),
  data /mnt/e/nizam-data/embed/{ds-adr1d-20261121, out-adr1dfull}.

### D-111 · 2026-11-21 · Gate refit on the repaired corpus (gate v2 rule, unchanged)
Area: L3 gate (docs/04 §8), evaluation (docs/10) · Status: standing; supersedes D-106's calibration only, not its rule
- Decision: the gate is refitted, because D-109 shifted the Urdu questions' CPU features and D-110 changed the corpus
  and the bundles. Nothing in the rule changed: gate-rule-2026-11-20 and its D-106 addenda, the same F1–F4 candidate
  sets, leave-one-family-out, the 0.95 target with the 0.90 fallback. Dev was fitted and test scored once.
- **Features were recomputed for all 500 cases in all three modes.**
  - The D-110 replays and post-replay re-materialisations re-identify units. The 8B vectors of the 17,635
    re-chunked passages were topped up on Kaggle (A22), and 2,300 GPU pairs with new passage text were scored by
    Qwen3-Reranker-8B (`rerank/out-rrg3-8b`).
  - Two runs writing one features file each keep only their own modes, so the GPU modes ran into their own file
    and were joined by `evals/merge_gate_features.py`.
- **The fit** (dev, out of fold) chose the same sets as D-106:

  | mode | set | τ (was) | precision | pass | sufficient (was) |
  |---|---|---|---|---|---|
  | CPU | F4 | .766 (.761) | .951 | 101 | 177 (173) |
  | GPU | F1 | .744 (.671) | .957 | 253 | 261 |
  | unreranked | F2, the .90 fallback | .792 | .905 | 21 | — |
- **Test, scored once with the frozen calibration (gate v2 → now):**

  | mode | passed | answered precision | coverage of answerable | wrong passes |
  |---|---|---|---|---|
  | GPU | 166 → 162 | .940 → .944 [.898, .971] | .948 → .925 | 10 → 9 |
  | CPU | 55 → 55 | .909 → .909 [.804, .961] | — | — |
  | unreranked | 18 → 20 | 1.0 → 1.0 | — | 0 |

  - GPU unanswerable recall is .952 (L3 scope 1.0). Strict abstention precision fell from .69 to .61: the higher τ
    abstains on four more answerable questions.
  - All of these moves are inside the intervals. The CPU gate still misses 0.95 on test by its point estimate (open
    since D-102).
- Where: nizam/retrieval/gate_calibration.json; evals/results/gate-features-{dev,test}-2026-11-21.json,
  gate-fit-dev-2026-11-21.json, gate-{dev,test}-2026-11-21.json; evals/gate_features.py (GPU_SCORES gains
  ds-gate-y / out-rrg3-8b), evals/merge_gate_features.py.

### D-110 · 2026-11-21 · Retrieval close-out, part 1: conflicts, coverage per sub-question, lead-in scope, held room rejected, footnote false sections repaired
Area: owner ruling, L3 assembly (docs/04 §7), L2 links (docs/03b), L1 corpus repair · Status: standing
- Decision: the owner asked to "do till before held back sources … fix everything fully end to end and check too". The
  order was the plan given beforehand: conflicts, room for every gated unit, Explanation scope, corpus repairs,
  sub-questions, the gate refit, ADR-1d, then the close report. This entry covers the first five; D-111 and D-112
  cover the rest.
  1. **Conflicts in the packet** (docs/04 §7 `ConflictSet`). When one admitted item says "notwithstanding" another
     admitted item, or is "subject to" one, `GroundingContext.conflicts` records
     `{prevails, over, kind, said_by}`, read from `provision_reference`. It carries ids and the edge only. The words
     are the units' own and are rendered from their records (INV-1), so no composed "section N" string is built.
     (The first draft built one; it hard-coded "section", which is wrong for Articles.)
     - **Read on dev.** A fixed-seed sample of 12 recorded conflicts was read against the law: 10 were right. The 2
       errors were one pattern, "shall be subject to the penalties provided in sections 494 and 495 of the Pakistan
       Penal Code" (Parsi Marriage Act s.5, Special Marriage Act s.16). That is a liability, not precedence, so
       linker `nizam.links/9` reads it as `refers_to`. After the rebuild, GPU dev records 183 conflicts in 91 of
       276 cases (CPU: 144 in 75).
  2. **Room held for every gated unit: measured and rejected.** The variant held room for every governing unit of up
     to 8,000 characters ahead of the additions. On dev, GPU results did not change at all. On CPU, one necessary unit
     (S1-P09) and one text check (S5-U04) were lost, because the additions pushed out carried more than the low-ranked
     units let in. The case that motivated it (S5-C02) did not change. `select()` admits in priority order, as before.
  3. **Lead-in scope** (`linking.lead_in`, linker `nizam.links/8`). "In this Part, unless the context otherwise
     requires,—", or an "Explanation.—For the purposes of this section,—", is printed as its own sibling before the
     definitions it governs. A definition whose own words name no scope now takes the scope from that lead-in. The walk
     skips sibling definitions, never other words. This closes the open question from D-108's one test error: Punjab
     Labour Code s.404's "company" was whole-law and is now scoped to s.404. After the rebuild: 469 definitions
     scoped to a division, 69,696 to the law, 1,865 to the unit.
  4. **Footnotes that opened false sections: seven laws repaired.** The notes printed below a page rule were read as
     law, and a note number opened a section:
     - CrPC "1327-A" held s.4(1)(i)–(w) and s.4(2);
     - in the General Clauses Act, "1CI", "3CI" and "1I" held s.3(37a)–(59);
     - five more laws had one each.
     - **Readings, all page-read.** Every page's notes block in the GCA is apparatus. A no-cut and set-aside reading
       handles p9's mixed block. A line-wrap reading fixes p5's "(3) of section 94". Openers cover 23 inserted
       definitions that had run on inside their neighbours, among them (8ab) "Federal Government" and (43a)
       "Provincial Government". Neither had its own unit, so neither had a `provision_definition` row; assembly offers
       GCA definitions as defaults to every federal law.
     - **The segmenter variant.** `reviewed_lettered_insertion_subsection` is data-gated and acts only through a
       reading. `reviewed_printed_rule_opener` accepts a lower-case lettered sub-section label (`8ab`, `43ai`,
       `34a1`). It also accepts an opening quote after a sub-section label ("(8) “British possession.”"), a bare note
       marker before "(N)" for sub-sections ("4(20)"), and a starred marker before a lettered insertion ("*5[(43a)").
       No recorded reading could have used these forms (each would have raised), so no other tree changes.
     - **Proof and procedure.** Each law was proved by a tree diff and word conservation. Every lost word was note text
       or an opener's own label and marker, and none was gained except 1992's s.1 heading. Then: a hold, a replay
       with `--approve-release-change`, the verifiers (character recall and precision 1.00000), and the full
       post-replay sequence. All ten golden sets were rebuilt from the live corpus (457 units, 0 problems), because a
       replay re-identifies provisions (D-069). 27 CrPC gold units had pointed at retired rows.
     - **Queued, not repaired:**
       - 6625: its notes use the rules' own "N." style, so more false rules are likely;
       - 3712: the print typesets a note as "15. The words and comma.–";
       - 7416, 8481 and 9315: OCR label misreads;
       - other pages' notes inside the text of 1992, 2840, 3717, 3958 and 4301.

       The detection query: released sections whose label is `^\d{1,2}(CI|Cl|C1)$`, or `^\d{1,2}I$` with an empty or
       "e., …" heading, or whose heading opens "The words" or "Enforced in". ATA s.21I and the like are real.
  5. **Coverage per sub-question** (docs/04 §7; the gate's "coverage of several sub-questions").
     - **Splitting.** `query.sub_questions()` splits a text only when two or more of its sentences end in "?" or "؟".
       The statements before the first question are context every sub-question carries. A sentence ends only before a
       capital, an Urdu letter, a quote or a bracket, so "s. 302" and "Art. 184(3)" never split.
     - **Lexical support, recorded but not judged.** Assembly records, for each sub-question, the admitted units (not
       definitions) that carry at least two of the asked sentence's own content terms (5-letter stems; shared context
       left out). The first build drew a `coverage.partial` verdict from it.
     - **Dev withdrew that verdict.** Of 305 dev cases, 3 ask more than one question, and 2 of them reach assembly.
       Both split correctly, and both were called partial. Both were wrong, because the bundle answers each second
       question in other words:
       - "What does the court look at?" is answered by the minor's welfare;
       - "Do I have to say why I want it?" is answered by "need not give reasons".

       Word overlap cannot see a paraphrase, so `partial` is not emitted. A coverage verdict needs a calibrated judge
       (a cross-encoder per sub-question, with multi-issue gold to fit it on), and both are open.
     - The mechanism is unit-tested, and the dev run checks that no single question splits. It does not change the
       gate, and it retrieves nothing per sub-question.
- Measured on dev (`evals/results/assembly-dev-2026-11-21d.json`: linker /9, the bundles rebuilt from the repaired
  corpus, the D-111 gate). The test split is spent for assembly (D-107, D-108), so it was not re-scored.
  - **GPU, answerable:** necessary units .935 in the bundle, .942 assembled; relevant .370 → .457; text checks .952.
    None lost, 0 INV-5 violations, p50 155 ms, p95 243 ms.
  - **CPU:** necessary units .610 → .620 assembled, i.e. 181 of 292, against 178–179 before D-110; checks .688
    (was .684).
  - **The gate's passing cases:** GPU necessary .966 (249 cases); CPU .951 (99 cases).
  - **Sub-questions:** 2 dev questions split (above). No single question split.
- Where:
  - nizam/retrieval/assembly.py (conflicts, sub_question_coverage), gate.py (GroundingContext.conflicts),
    query.py (sub_questions);
  - nizam/storage/linking.py (lead_in), nizam/workers/links.py (nizam.links/8);
  - nizam/corpus/segment.py (`reviewed_lettered_insertion_subsection`);
  - tools/evidence/footnote-sections-2026-11-21/ (readings, renders), tools/evidence/hold-footnote-sections-2026-11-21.sql;
  - tests/test_assembly*.py, test_linking.py, test_lettered_insertion_subsection.py, test_query_understanding.py;
  - evals/golden/golden-pk-v1-set1..10 (rebuilt); docs/CORPUS-STATE-2026-11-17.md.

### D-109 · 2026-11-21 · Urdu query understanding: Urdu-script places, 26 more concepts, the Roman Urdu frame
Area: owner ruling, L3 query understanding (docs/04 R0) · Status: standing
- Decision: three changes to how an Urdu-language question is read. English questions are unchanged.
  1. **Places** (`nizam/retrieval/places.py`). Urdu-script names of the provinces, territories, capitals and largest
     cities: پنجاب, سندھ, اسلام آباد, آزاد کشمیر, گلگت بلتستان, لاہور, کراچی, پشاور … In a longer name the longer
     match wins: میرپور خاص is Sindh, not AJK's Mirpur. Plain "KP" is added; "KPK" was already there. Before this, an
     Urdu question set no territory, so a Punjab question was searched in every jurisdiction.
  2. **The alias index** (`nizam/retrieval/aliases.py`) gains 26 concepts found missing on dev (general vocabulary,
     not tuned to one question):
     - possession and dispossession (qabza, قبضہ), girl and boy, age words and number words ("solah saal" → sixteen
       years);
     - ECL, grounds, lawful and unlawful, swara/wanni and jirga (PPC s.310A prints "swara" and "wanni");
     - birth, magistrate, deprived, online → electronic information system, dishonour, and fraud in its oblique Urdu
       forms (دھوکے).
     - "zamin" alone is land; "ka/ki/ke zamin" is a surety. They had folded together.
  3. **The Roman Urdu frame.** A Roman Urdu question's function words (hai, mein, ka, ke, ne, kya …) leave its lexical
     query, as English frame words already do. `NIZAM_ROMAN_FRAME=off` is the ablation.
- Measured, CPU hybrid (scoped like D-105), dev:
  - Urdu script (11 cases): r@10 .636 → .773, r@50 .818 → 1.000;
  - Roman Urdu (20 cases): .30 → .35 and .50 → .60;
  - English (245 cases): identical;
  - overall: r@50 .750 → .765, NDCG@10 .445 → .453.
  The frame alone was neutral (identical recall, NDCG +.0003); it is kept because it is cheap and keeps rare words
  from being diluted.
- **Test, once: no gain.**
  - Urdu script (5 cases) was unchanged at .80 / .80.
  - Roman Urdu (14 cases): r@10 .464 → .393, which is one question leaving the top 10; r@50 unchanged at .464.
  - Overall NDCG .397 → .395.

  The dev gain did not carry over to 19 test Urdu questions, and at that size neither direction is distinguishable
  from noise. The places change is right by construction for serving. The harness scopes each question by its gold
  jurisdiction, so it cannot show that change.
- **The gate was not refitted.** The CPU features of the 31 dev and 19 test Urdu questions shift slightly with the
  new lexical queries. The calibration stays gate-v2 until the next refit (open).
- Where: nizam/retrieval/places.py, aliases.py, query.py; tests/test_aliases.py, tests/test_query_understanding.py;
  evals/results/dev-hybrid-d109{-base,-noframe,}-2026-11-21.json, test-hybrid-d109-2026-11-21.json.

### D-108 · 2026-11-21 · The links a provision's words make, as derived tables; assembly reads them
Area: owner ruling, L2 storage (docs/03b §1.1, §10), L3 retrieval (docs/04 §4, §7) · Status: standing
(docs/SCHEMA.md "provision_reference …"; docs/03b, docs/04 as built)
- Decision: the owner asked to "complete retrieval end to end … research intelligently and improve". The first
  dependency was the edges docs/03b names as extractable from text: `defines`, `refers_to`, `subject_to`,
  `notwithstanding`.
  - **Built as derived index tables**, rebuilt from the release under one named rule (`linker`, `nizam.links/7`), as
    `chunk` is (0108), and not as source-keyed evidence. They are a deterministic parse of released text: a replay
    re-derives them, and nothing is decided there that a person must review. Migrations 0114 (provision_reference,
    provision_definition, provision_link_state; legal_edge gains the four kinds) and 0115 (in_heading).
  - **Built by** `nizam/workers/links.py` from the pure rules in `nizam/storage/linking.py`. They are rebuilt whole in
    about 5 minutes, or relinked law by law when a law's versions change or a row points outside the release.
  - **Audit A23** asserts they are exactly the release under one linker, with nothing pointing outside it. Its first
    form, NOT EXISTS against the release views, ran over 30 minutes; set differences take about 100 seconds.
- **The rules** are in docs/SCHEMA.md. Each came from reading samples on dev, through seven linker versions:
  - **Edge kinds.** The phrase is the edge kind; it governs only what it names, and stops at a new clause.
  - **The word printed.** Rules number their own units as rules, so a bare "section 25" in a subordinate instrument
    is its parent Act's.
  - **Other laws.**
    - A reference to another law resolves only when exactly one released law matches the printed title and year.
    - "The Ordinance" means the parent only if the parent is an Ordinance.
    - A run of references shares its trailing law.
    - Footnote markers before a title are tolerated ("the 2Guardian and Wards Act").
  - **Labels.** "Article 23" is never a section; decimal ("12.1"), spaced ("295 C") and hyphenated ("4-A") labels are
    read; "sub-section 4" is not section 4.
  - **Headings.** A schedule's heading "[See section 5]" is read (0115).
  - **Amending laws.** An amending law (Amendment, Adaptation, Repealing, Finance Act) contributes no definitions, and
    its section numbers name the law it amends.
  - **Definition scope.** "In this Act" is the law. "In this Chapter/Part" is that division, for the units printed
    after the definition. A Chapter the tree lacks keeps the definition to its own unit.
  - **Flattened definitions.** A definition stopping at a dash or colon takes its following siblings ("namely:__"
    followed by (i), (ii)); the dashes statutes print are all read.
- **First build** (21 Nov 2026), 10,342 laws:
  - **References:** 166,321. Same law: 67,459 resolved, 22,108 not. Another law: 14,491 resolved, 62,263 not (laws not
    held, OCR damage, amending text).
  - **Definitions:** 72,030 (69,772 whole-law, 462 division, 1,796 unit), 1,977 continued into their siblings.
- **Precision**, read against the text on random samples (author-checked, not a lawyer's review):
  - same-law references: 28/30 on a fresh seed after the third linker, 19/20 on a third seed;
  - cross-law references: 28/30, then 19/20;
  - definition scopes: 25/25.
  Each error found was fixed in the next linker version and is covered by tests/test_linking.py.
- **Graph expansion is not a candidate generator.** On dev, of the necessary gold units the top 50 missed, 1 of 13 on
  the GPU path and 3 of 76 on the CPU path were one link from the top 10. A generator would add 9–27 neighbours per
  question to the reranker slate for at most that. So docs/04 §4's graph and definition generators are the
  completeness pass of assembly (docs/04 §7), which now reads the tables:
  - qualifications and references, in printed order, into the same law and into others;
  - **provisions that say "notwithstanding" a bundle unit**, which prevail over it (up to 3);
  - definitions from the law, then the parent Act (empowers), then the jurisdiction's own General Clauses Act
    (`defaults_from`, at most 3 per unit). The Act is federal 1897 or the Punjab/KP 1956 copies; Sindh, Balochistan,
    AJK and GB hold none, and none is guessed.
  - Drafting words ("section", "year") and too-general words ("person", place names) are never attached from a
    General Clauses Act.
- **Assembly measured.** The rule is D-107's; the budget is unchanged at 50,000 characters.

  | | necessary | relevant | text checks | p50 / p95 |
  |---|---|---|---|---|
  | dev, GPU bundles | 275/292 (=) | 21/46 (=) | 238/250 (=) | 233/398 → 145/236 ms |
  | dev, CPU bundles | 178 → 179/292 | 10 → 9/46 | 171/250 → 172/250 | p95 1,472 → 893 ms |
  | test (once), GPU | 169/182 (=) | 17/27 (=) | 147 → 146/155 | 227/376 → 154/248 ms |
  | test (once), CPU | 103/182 (=) | 8/27 (=) | 95/155 (=) | p95 725 → 783 ms |

  - No necessary unit the bundle held was lost; 0 INV-5 violations in either split.
  - **The lost test text check** (S9-U05) and the dev relevant unit (S5-C02) are budget trade-offs. The packet filled
    (49,947 characters, 25 items skipped) and a bundle unit holding the text was crowded out by earlier units' new
    additions.
  - A dev attempt to defer each unit's definitions past every unit's references cost two necessary units and was
    reverted.
  - **New kinds of addition, read on dev** (10 per kind):
    - cross-law references 10/10;
    - prevailing provisions 8/10, one fixed in linker 7, one unreadable OCR;
    - parent-law definitions 9/10, fixed in linker 7;
    - General Clauses Act definitions 10/10.
  - **All additions on test** (final version, once): 39/40. The error was a "company" definition of s.404 of the
    Punjab Labour Code reaching s.165; the section's own scope words are in a sibling Explanation the rule does not
    read.
- **Latency.** The view by version ids is 47 ms of the ~150 ms, and the delegation records and the General Clauses
  Acts are now read once per process. The rest is row fetching. The subtree closure (provision_ancestor), LATERAL
  and ltree forms all took 14–18 ms for a 605-row bundle on this laptop.
- Where:
  - infra/postgres/migrations/0114_provision_links.sql, 0115_provision_reference_in_heading.sql;
  - nizam/storage/linking.py, nizam/workers/links.py, nizam/storage/evidence_read.py, nizam/retrieval/assembly.py;
  - tools/audit/criteria.sql (A23);
  - tests/test_linking.py, tests/test_links_db.py, tests/test_assembly*.py;
  - evals/results/assembly-{dev,test}-2026-11-21.json;
  - evals/golden/review/assembly-additions-test-2026-11-21.json, assembly-new-kinds-dev-2026-11-21.json;
  - docs/SCHEMA.md, docs/03b, docs/04 §4.

### D-107 · 2026-11-20 · Evidence assembly: whole units, with their definitions, qualifications and references
Area: owner ruling, L3 retrieval (docs/04 §7), L2 reads · Status: standing (docs/04 §7 as built)
- Decision: the owner asked for context assembly "completely end to end", tested for accuracy.
  `nizam/retrieval/assembly.py: assemble()` runs inside `retrieve()` after the gate passes and changes nothing the
  gate decided:
  - `GroundingContext.items` keeps the bundle the gate judged (INV-3). Its type is renamed `BundleItem`: docs/04
    §7's `EvidenceItem` is the assembled item.
  - `GroundingContext.evidence` holds the assembled items, in the law's own order.
  - `GroundingContext.coverage` records what was skipped and why, with step timings and what is not built.
  - If no bundle unit is law at `as_of` any more (the corpus changed between the two reads), `retrieve()` abstains
    (`INSUFFICIENT_EVIDENCE`, stage `assembly`). INV-2 holds: still exactly two values.
- **The reads** (`nizam/storage/evidence_read.py`, L2). Text and law facts come only from `operative_provision`,
  asked by version ids. Structure (ids, paths, labels, pages, order) comes from the base tables, as a pre-filter that
  never decides what is law.
  - The view by ids took 7 ms under a generic plan and 35 ms under a custom one. Per-unit `LATERAL` reads of the
    view took 20 s (the join trap). So the evidence session plans generically. It reads no `pg_search` index, so
    D-097's custom-plan rule does not apply.
  - Amendment footnotes come from `v_amendment_reference_current`, filtered by the laws' source observations, which
    the view's `DISTINCT ON` takes inside it (170 → 60 ms).
- **The rules** (docs/04 §7: governing rule first, then what it needs, then corroboration). Each item records its
  inclusion reason:
  1. Every bundle unit is admitted **whole**: every operative sub-section, clause, proviso, explanation and
     illustration, in printed order. Never half a section.
  2. **A Part or Chapter in the bundle is replaced by its sections.** Retrieval maps a match on its heading to the
     division itself; 56 dev cases had one. A division is not a citable unit (INV-4), and whole it swallowed the
     bundle's own sections: it lost 6 necessary units on dev. The replacement takes sections not already in the
     bundle, in printed order: at most 5, within a quarter of the budget, skipping '[Omitted]' stubs.
  3. **Qualifications:** up to 3 units of the same law the unit is "subject to", "notwithstanding", "save as / except
     as provided in" or "without prejudice to".
  4. **Definitions:** up to 8 per unit, by first use. A definition is a clause of the same law that defines a word
     the unit uses (means, includes, denotes, signifies, has the meaning). One definition is kept per word: the
     narrowest scope that reaches the unit.
     - **Scope comes from the opening words:**
       - "In this Act" reaches the whole law, so Art. 260 reaches back.
       - "In this Chapter/Part" reaches the units of that division printed after the definition.
       - "In this section" stays inside the unit.
       - A named Chapter the tree lacks reaches no further than the definition's own unit.
     - **Words that name an instrument** ("Act", "Code", "Rules") count only as "the/this/said Act", never as the
       last word of another law's title.
     - **An amending or Finance law contributes no definitions.**
     - **A definition that stops mid-sentence** ("means--", "namely:__") with no sub-clauses takes its following
       siblings until the next definition (at most 15 nodes, 3,000 characters). The segmenter often flattens sub-items
       into siblings. A definition still empty after that is dropped and recorded.
  5. **References and schedules:** up to 3 more units or schedules of the same law that the unit names. A reference
     to another law is counted but not followed. Such a reference is one followed by "of the X Act", or with a law
     title earlier in the same sentence, or any reference in an amending law.
  6. **What each item carries:**
     - a citation in the server's form (`library_read.render_citation`, D-070: "…, s. 2(1)(e)", "…, Art. 25" for a
       constitution's sections);
     - its Part and Chapter, and the law's facts at `as_of` in the territory;
     - up to 12 printed amendment footnotes, and up to 5 instruments made under it (`empowers`, 0089);
     - its source URL, file sha256 and pages.
  7. **The budget selector** admits in that priority order. It skips an item that does not fit (it never cuts one)
     and never repeats what an admitted unit already holds. A whole unit replaces a clause of it admitted earlier.
     The first governing unit is always admitted, and if it alone exceeds the budget that is recorded. At most 20
     whole units are admitted (docs/04 §7); definitions are bounded by the per-unit cap and the budget.
- **Budget: 50,000 characters** (about 12.5k tokens). docs/05 §5.2 sets no figure. The rule
  (`evals/results/assembly-rule-2026-11-20.json`, written before any metric) took the smallest multiple of 5,000 at
  or above the dev p90 of the unconstrained GPU packet, 48,593 characters.
- **Measured** (provisional: golden sets are drafts). The arms are `passages` (what the reranker read), `units` (the
  bundle whole) and `assembled`; answerable questions; GPU bundles; test assembled once on the frozen version (sha256
  7d0a42c5…):

  | | dev 276: necessary / relevant / text checks | test 174: necessary / relevant / text checks |
  |---|---|---|
  | passages | 273/292 · 17/46 · 236/250 | 166/182 · 15/27 · 147/155 |
  | bundle whole | 273/292 · 17/46 · 237/250 | 166/182 · 15/27 · 147/155 |
  | **assembled** | **275/292 · 21/46 · 238/250** | **169/182 · 17/27 · 147/155** |

  - **No necessary unit the bundle held was lost** in either split or mode. On the CPU bundles: dev necessary 174 →
    178, test 100 → 103.
  - **INV-5:** every node of every packet was re-asked of `operative_provision` independently: 0 violations.
  - **Additions read against the law** (M4, 40 by a fixed seed; author-checked, not a lawyer's review):
    - dev round 1: 37/40; round 2, after the first fixes: 38/40; round 3, the final version: 40/40;
    - **test, once, on the frozen version: 38/40.** Both test errors were flattened definitions (Copyright Ordinance
      s.2(m), s.2(zf)). The continuation rule above was added after test for exactly that, and was measured on dev
      only.
  - **Size:** p50 20k and p90 42k characters per GPU packet; about 13 units and 11 definitions. The CPU bundles run
    larger, and 4 dev packets exceed the budget on their first unit alone.
  - **Latency:** assembly p50 about 230 ms and p95 about 400 ms (GPU bundles); CPU p95 0.7–1.5 s. docs/04 §9's
    "validate / assemble / gate ≤ 25 ms" is not met (open).
- Why: docs/04 §7, "retrieve narrow; assemble complete". A clause alone can mislead: the proviso, the definition of
  "employer", or the section "subject to" which it applies sit outside the match.
- Where:
  - nizam/retrieval/assembly.py; nizam/storage/evidence_read.py;
  - nizam/retrieval/gate.py (`BundleItem`, `GroundingContext.evidence` and `coverage`, `retrieve(assemble=)`);
  - tests/test_assembly.py, tests/test_assembly_db.py;
  - evals/assembly_eval.py; evals/results/assembly-rule-2026-11-20.json, assembly-dev-sizes-2026-11-20.json,
    assembly-{dev,test}-2026-11-20.json; evals/golden/review/assembly-additions-dev-2026-11-20-r{1,2,3}.json and
    assembly-additions-test-2026-11-20.json;
  - docs/04 §7.

### D-106 · 2026-11-20 · Gate v2: three more scope vetoes, a refit on the 500-case split, and the degraded mode gated
Area: owner ruling, L3 retrieval (docs/04 §8, §9.2), evaluation · Status: standing (supersedes D-102's calibration
and its "unreranked abstains" outcome; D-102's decision order is unchanged)
- Decision: the last of the owner's "do all … end to end" improvements to D-102's gate. A second addendum to the gate
  rule (`evals/results/gate-rule-addendum-scope-2026-11-20.json`) was written before the 500-case features existed
  and before any refit. It adds three vetoes and fixes the refit; nothing else in the rule changes.
  - **Three scope vetoes** (`nizam/retrieval/scope.py`), after time, source and place, all → `CORPUS_GAP` with their
    own public reason. Each is tied to a legal noun or a counted noun, never to a mention (D-102):
    - **records:** a particular person's, property's or company's record ("is there an FIR against my CNIC", "is my
      name on the ECL", "does <Name> hold a licence"). Records are not in the library.
    - **statistics:** "how many" + a counted noun (cases, FIRs, complaints, marriages…) + a filing verb (registered,
      filed, reported, decided). "How many days do I have to appeal?" passes.
    - **live:** a live figure (an exchange, policy or market rate or price; gold, petrol, the air quality index;
      what something is worth) with today, now, current or latest. "What is the current minimum wage?" asks the law
      in force and passes.
  - **The refit.** Features were recomputed for all 500 cases (D-104) in all three modes. That run used the corpus
    after D-103 and the alias index (D-105). The 8B GPU path now covers every case: 15,971 pairs were scored on
    Kaggle (`rrg2-8b`, all finite; only questions and passages left the laptop). The same selection was used (F1–F5,
    leave-one-family-out log loss on dev 305) with the same threshold rule. `gate_calibration.json` is now
    `gate-v2-2026-11-20`.
- Dev, out of fold (`evals/results/gate-fit-dev-2026-11-20.json`):

  | mode | features | log loss | τ | target | passed / 305 | answered precision | coverage of sufficient |
  |---|---|---|---|---|---|---|---|
  | **gpu** (Qwen3-Reranker-8B) | top | .232 | .671 | .95 | 262 | .950 | .954 (261) |
  | **cpu** (int8 mMiniLM) | top, margin, agree | .506 | .761 | .95 | 100 | .950 | .549 (173) |
  | **unreranked** (fused order) | top, margin | .587 | .798 | **.90** (fallback) | 20 | .900 | .104 (173) |

  On 120 dev cases (D-102), unreranked plateaued near .77. On 305 it reaches the 0.90 fallback at 10.4% coverage,
  just above the rule's 10% floor. So the degraded mode now answers its clearest questions, under its own threshold
  (docs/04 §9.2), instead of always abstaining.
- **Test, scored once** after the calibration was frozen (`evals/results/gate-test-2026-11-20.json`, 195 cases: 174
  answerable, 21 unanswerable). Provisional: golden sets are drafts, κ not measured.

  | test 195 | passed | answered precision (Wilson 95%) | coverage of sufficient | of answerable | unanswerable abstained (L3 scope) | ECE |
  |---|---|---|---|---|---|---|
  | **gpu** | 166 | **.940** [.893, .967] | .957 | .948 | 20 / 21 (19 / 19) | .044 |
  | **cpu** | 55 | **.909** [.804, .961] | .505 | .316 | 21 / 21 (19 / 19) | .067 |
  | **unreranked** | 18 | **1.0** [.824, 1.0] | .182 | .103 | 21 / 21 (19 / 19) | .094 |

  On D-102's own 80 test cases, for comparison (reporting only):

  | mode | D-102 | gate v2 |
  |---|---|---|
  | gpu | 72 at .944 | 71 at .958 |
  | cpu | 18 at .833 | **29 at .862** |
  | unreranked | 0 | **10 at 1.0** |

  - **GPU wrong answers (10).** Each is a passed bundle that lacks a necessary unit (S2-C06, S4-C05, S6-C17, S6-R01,
    S7-C10, S8-C03, S8-R04, S8-U04, S9-R06), plus S4-X05, a guarantee request that is L6's professional-review case.
    S3-X04, D-102's statistics miss, is now vetoed. The GPU's only unanswerable miss is S4-X05.
  - **The CPU gate is still under 0.95 on test,** but its interval now contains the target. On the same 80 cases it
    answers 29 where D-102 answered 18. Urdu on the CPU still passes almost nothing (Roman Urdu 1 of 14).
  - **Vetoes fired on no answerable case** in dev or test. On test they abstained 13 times with the right code: time
    3, source 4, place 2, records 2, statistics 2.
  - **Authorship caveat.** The lead wrote both the golden cases (test included) and the veto patterns, so the veto
    rows are optimistic. The honest measure is the classifier alone: on test it caught 17 of 21 unanswerable
    questions on the GPU and 20 of 21 on the CPU.
  - **docs/10's abstention targets** (precision ≥ .90 and recall ≥ .85 on the unanswerable stratum):
    - recall is met on test in every mode (GPU .952);
    - strict abstention precision is not (GPU .690, because 7 of 29 GPU abstentions are on answerable questions whose
      bundle was sufficient).
- **8B reranker latency, a proxy** (slice 7; `rrg2-8b` `latency-qwen3-8b.json`; Kaggle T4, fp16, one question's
  passages micro-batched at 16,384 tokens, 20 questions):

  | passages | p50 | p95 |
  |---|---|---|
  | 10 | 4.5 s | 8.5 s |
  | 50 | 24.5 s | 30.6 s |

  On a T4 the 8B reranker is far outside docs/10's 1.5 s p50, so it is not serveable as measured. A T4 is not the
  serving host. Whether an L4/A10-class GPU with TEI or vLLM batching meets the budget stays open.
- Housekeeping:
  - D-102's gate result files moved to `evals/results/prior/*-d102.json`. The current names hold v2.
  - The fitted files' "provisional" label wrongly read "golden sets 1-4". It was corrected in `gate_fit.py`,
    `gate_features.py` and `gate_eval.py`, and fit and eval were re-run: the numbers are identical. The calibration's
    sha256 is 689639a6….
  - `gate_features`' MultiReranker reads a grown pairs file only up to each score file's length.
- Why: D-102's CPU gate fell from .952 out-of-fold on 120 dev cases to .833 on test. Its recorded remedy was more dev
  cases, never test-driven tuning, and D-104 supplied them. D-102's error analysis also found question kinds no
  statute answers (live figures, record lookups, statistics), which only a scope rule can refuse honestly.
- Where:
  - nizam/retrieval/scope.py (records_veto, statistics_veto, live_veto, veto order);
  - nizam/retrieval/gate.py (PUBLIC reasons for CORPUS_GAP:records, :statistics, :live);
  - nizam/retrieval/gate_calibration.json;
  - evals/{gate_features.py, gate_fit.py, gate_eval.py};
  - evals/results/gate-rule-addendum-scope-2026-11-20.json, gate-features-{dev,test}-2026-11-20.json,
    gate-fit-dev-2026-11-20.json, gate-{dev,test}-2026-11-20.json, prior/;
  - tests/test_scope.py; docs/04 §8, §9.2.

### D-105 · 2026-11-20 · The legal alias index: Urdu and Roman Urdu questions gain English legal words
Area: owner ruling, L3 query understanding (docs/04 R0) · Status: standing
- Decision: `nizam/retrieval/aliases.py` maps about 150 legal concepts to the English words the statute book uses.
  They cover family, property, criminal, labour, money, procedure and public law, in Roman Urdu spellings and Urdu
  script. `query.parse` adds those words to the lexical (BM25) query of a question written in Urdu: Urdu script, or
  Roman Urdu recognised by at least two of its function words (hai, mein, kya, ka, ki, ke…).
  - **An English question is never changed;** no dev English question was.
  - **The question's own words stay.** Only an Urdu-script question, which the English index cannot read at all, is
    searched by its gloss alone.
  - **Spelling variants meet:** k/q, doubled letters, aa/ee/oo, a trailing h. Phrases match before their parts
    ("haq mehr", "makan malik"). Urdu script is matched word by word, with diacritics, the zero-width non-joiner and
    Urdu punctuation removed.
  - **Dense search and the reranker still read the question as written.** The GPU path's 8B vectors are keyed by
    exact text, and its slate has no BM25 windows, so the GPU path is unchanged.
  - `NIZAM_ALIASES=off` is the ablation arm.
- Why: docs/04 R0, "Roman Urdu is first-class". On the CPU path, Roman Urdu questions found the needed law in the
  top 50 for only 10% of dev cases: no CPU generator read them (D-101).
- Measured on the CPU hybrid. The vocabulary is general; dev questions showed gaps (loanwords in Urdu script,
  pabandi, zimmedar, izzat…) that were filled with general terms. The test split was run once, after:

  | | dev 276 r@10 / r@50 / NDCG@10 | test 174 (once) r@10 / r@50 / NDCG@10 |
  |---|---|---|
  | aliases off | .592 / .714 / .434 | .526 / .687 / .377 |
  | **aliases on** | **.611 / .750 / .445** | **.558 / .707 / .397** |
  | Roman Urdu | .10 / .10 → .30 / .50 (20) | .21 / .29 → .46 / .46 (14) |
  | Urdu script | .55 / .64 → .64 / .82 (11) | .40 / .60 → .80 / .80 (5) |

  English rows are identical with and without. Latency is unchanged (dev p50 914 → 842 ms).
- Not done: docs/04's 400–600 concepts (the table has about 150); Urdu-script place names for territory detection; a
  paired bootstrap (the Urdu strata are 20 and 14 cases).
- Where: nizam/retrieval/aliases.py, nizam/retrieval/query.py (QuerySpec.gloss); tests/test_aliases.py;
  evals/results/{dev,test}-hybrid-aliases-{off,on}-2026-11-20.json.

### D-104 · 2026-11-20 · Golden sets 5–10: the 500-case set is complete in draft
Area: owner ruling, evaluation (docs/10 §4) · Status: standing (evals/golden/README.md)
- Decision: the owner asked for every improvement to D-102's gate, end to end. The first is more cases. The D-102 CPU
  gate was fitted on 120 dev cases (12 unanswerable), and its out-of-fold .952 fell to .833 on test. Six new sets of
  50 bring the golden set to its 500-case target:

  | set | area |
  |---|---|
  | 5 | property and land |
  | 6 | criminal law and procedure II |
  | 7 | family and personal status II |
  | 8 | public law |
  | 9 | commerce, money and private lending |
  | 10 | welfare and regulation by place, and Gilgit-Baltistan |

  - **Built the same way as sets 1–4.** Cases were authored from the law's own text read with `peek.py`, never from
    system output (stage A0). Every provision is resolved and checked served on the case's date in its territory
    (A3). Every answer case has `check` phrases found in its necessary text. Each set keeps the strata mix: 20
    citizen, 12 professional, 8 procedural, 5 Urdu/Roman Urdu, 5 unanswerable. Families stay inside their set and do
    not reuse sets 1–4's topics.
  - **New traps.** Each case names the law a system must not serve for it, where there is one:
    - the ICT women's-property Act for a Punjab question;
    - the federal narcotics Act in Sindh (repealed there by Sindh's own 2024 Act);
    - each province's private-loan interest ban for the others;
    - the federal environmental penalty in KP (repealed there, D-103).
  - **New unanswerable kinds,** from D-102's error analysis: market and live figures, register lookups, a false
    premise (an Act that does not exist), outcome predictions, future budgets, and foreign law in several forms.
  - **Built clean.** All ten sets report problems 0, and none fails an existing check. Set 3 keeps its two known
    observations: the Punjab texts of the Child Marriage Restraint Act 1929 and the Defamation Ordinance 2002 are
    correctly refused before their capture.
  - **Split** (`evals/golden/split.py`, D-098's rule, unchanged; no existing case moved):
    - dev 305 cases (254 answer, 22 conditional, 29 unanswerable);
    - test 195 (161, 13, 21).
- Deliberately left out of the new sets, each recorded in its builder's docstring:
  - articles changed by the 26th and 27th Amendments' court provisions;
  - the Transgender Persons Act (parts declared repugnant by the Federal Shariat Court; appeal status unverified);
  - the Christian marriage ages and the Divorce Act 1869 (their amendment status is unverified);
  - Sindh's disability Act (mis-segmented);
  - GB pre-emption after s.6 (labels shifted);
  - Punjab labour law (below).
- Still draft: stages A1 and A2 (two legal annotators, κ, a senior advocate) are not done. Every figure measured on
  these sets stays provisional (D-095).
- Where: evals/golden/build_set{5..10}.py, golden-pk-v1-set{5..10}.draft.{jsonl,md}, split-v1.json, README.md;
  evals/golden/review/gate-error-notes-2026-11-20.md (two cases where the draft gold may be narrower than the law).

### D-103 · 2026-11-20 · Repeal recorders read plurals and own-province wordings: 32 missed repeals recorded
Area: L1/L2 corpus rule (repeals, INV-5) · Status: standing (docs/SCHEMA.md "Where a law runs")
- Found by the gate's error analysis (D-102). Test case S4-C05 asks about maternity pay in Peshawar. The system
  served the West Pakistan Maternity Benefit Ordinance, 1958, which the KP Maternity Benefits Act, 2013 s.18
  repeals "in its application to the province of the Khyber Pakhtunkhwa". 62 of the Ordinance's provisions were
  operative in KP. That is repealed law served as in force, the failure INV-5 exists to prevent. Two misses
  compounded:
  - the clause names "Maternity Benefit**s** Ordinance" (the held title is singular);
  - the KP place pattern did not take "the province **of the** Khyber Pakhtunkhwa" (Punjab's did).
- Decision. Both recorders keep their rules and gain three narrow readings, each tested
  (tests/test_territorial_repeal_clause.py, tests/test_statutory_repeal.py):
  1. **Plural fallback.** When the exact title and year find no law, a title equal but for plural endings
     (`fold_plural`) may match, still requiring a single law (or twins) and recording "title equal but for a
     plural".
  2. **Own-province wordings** (territorial):
     - "the province of the …" for every province;
     - "Balochistan Province";
     - "its applicability to …";
     - footnote brackets ("the 2[Khyber Pakhtunkhwa]");
     - a provincial Act's "the province" / "this province" for itself.
     Also fixed: the `||` the clause reader joins its two halves with was left on the place.
  3. **A qualifier naming only the repealer's own province** (statutory). It repeals the whole of that province's
     own copy (the Balochistan copy of the 1958 Ordinance); any other qualifier is still skipped.
- Recorded, every clause read before applying:
  - **23 territorial repeals.** Among them: the Pakistan Environmental Protection Act 1997, Payment of Wages Act
    1936, Mental Health Ordinance 2001, Employment of Children Act 1991 (KP and Sindh), Explosive Substances Act
    1908 and Zakat and Ushr Ordinance 1980 in KP; the Maternity Benefit Ordinance 1958 in KP and Balochistan; the
    Probation of Offenders Ordinance 1960 in Balochistan; the Glanders and Farcy Act 1899 in Punjab.
  - **9 statutory repeals.** Among them: the Punjab Agricultural Produce Markets Ordinance 1978, the Sind Drug
    Advertisement Control Act 1948, and Balochistan's and KP's own copies of two pre-1970 laws.
  - Then `apply_statutory_repeals`, `refresh_serving`, and the audit: **44 of 44 pass**. Current laws went from
    8,246 to 8,242. The 1958 Ordinance's provisions operative in KP went from 62 to 0.
- Still unread, reported by the recorder: 16 qualifiers name places it does not read (Turbat University campuses,
  Karachi lists, "the tribal areas of the province of Balochistan"). Each needs a page read, not a rule.
- The gate's features (D-102) were measured before this fix; the next refit measures the corrected corpus.
- Where: tools/record_territorial_repeals.py (PLACE, OWN_PROVINCE, LEAD, place_of, the plural fallback);
  tools/record_statutory_repeals.py (fold_plural, the own-province copy rule); tests above;
  docs/CORPUS-STATE-2026-11-17.md; CLAUDE.md.

### D-102 · 2026-11-20 · The sufficiency gate: vetoes, a calibrated classifier per reranker, and retrieve()
Area: owner ruling, L3 retrieval, evaluation · Status: standing (docs/04 §8, §9.2, as built)
- Decision: the owner asked to "build the gate end to end fully and improve it and test it". L3 now has its port,
  `nizam.retrieval.gate.retrieve(question, Filters) -> GroundingContext | Abstention`. It has exactly two values
  (INV-2): no retry at a lower threshold, no fallback, no low-confidence third result. It decides in this order,
  and each step is recorded in the result's `gate` dict with the retrieval trace (INV-3):
  1. **Scope vetoes, before any search** (`nizam/retrieval/scope.py`, docs/04 §8 "time / place / source"). Pure
     rules over the question:
     - time: `as_of` after today, or a question about what the law *will be* ("What will the slabs be in 2029?")
       → `NO_VALID_VERSION`;
     - source: what a court, tribunal or ombudsman decided, case law, or a law-report citation → `CORPUS_GAP` (no
       judgments yet, D-100);
     - place: a body of law of a foreign place ("labour laws in Saudi Arabia", "Indian law", "UAE visa") with no
       Pakistani place in the question → `CORPUS_GAP`.
     A mention is not a veto. Facts abroad ("my husband lives in Saudi Arabia"), procedure ("appeal the judgment of
     the civil court") and future facts ("rent due next month") pass. Latin script only for now.
  2. **The served retrieval** (`ranked()`, D-101). Nothing found → `INSUFFICIENT_EVIDENCE`.
  3. **Territory veto** (docs/04 §10.3). No territory given or found while the bundle's first 5 units hold
     provincial laws of two or more provinces → `JURISDICTION_UNRESOLVED`, asking for the province
     (`unit_search.Session.instrument_jurisdictions`).
  4. **The calibration of the mode that actually ran.** Reranked modes are matched by the reranker's model and
     revision; unreranked is matched by its slate's dense space. A mode with none → `RETRIEVAL_DEGRADED`
     (docs/04 §9.2). No mode borrows another's threshold.
  5. **p = sigmoid(w·z + b) over the bundle's features; pass iff p ≥ τ.** Below τ → `INSUFFICIENT_EVIDENCE`, with the
     5 nearest units attached as `nearest`, never as evidence. Every abstention carries a public reason and an
     actionable suggestion (docs/04 §8.1).
  A `GroundingContext` holds identities and scores of the first 10 units (the bundle). Assembly into whole provisions
  with definitions (docs/04 §7) is the next component.
- How it was fitted: by a rule written before any gate score existed (`evals/results/gate-rule-2026-11-20.json`).
  - **Label.** "Sufficient" means the case expects an answer and every proposition's necessary unit is in the first
    10 served units. Abstain cases are always insufficient.
  - **Model.** Logistic regression in numpy (standardised, L2 λ = 1). Serving needs no library and no model file:
    `nizam/retrieval/gate_calibration.json` is data.
  - **Selection.** Leave-one-family-out cross-validation on dev (120 cases), lowest out-of-fold log loss.
  - **Threshold.** τ is the smallest out-of-fold probability giving answered precision ≥ 0.95 with ≥ 5 passing
    (fallback 0.90 below 10% coverage; none below that).
  - **Inputs.** `evals/gate_features.py` runs the served path for answerable and abstain cases alike. The GPU mode
    replays 8B question vectors and Qwen3-Reranker-8B scores from Kaggle. The 20 abstain questions were encoded
    (q8x1: dev re-encode cosine 1.0) and their 974 pairs scored (rrg-8b: complete, then OOM in the latency step as in
    D-101); only questions and passages left the laptop.
  - **One addendum, on dev, before its feature existed** (`gate-rule-addendum-agree-2026-11-20.json`). The first fit
    passed 7 of 120 dev cases on the CPU, and the rule had omitted docs/04 §8.1's "generator agreement". The addendum
    added `agree`: how many generators (lexical, dense, citation) rank the lead unit in their first 10. Test had not
    been scored in any mode.

  | dev, out-of-fold | chosen features | log loss | τ | passed | answered precision | coverage of sufficient |
  |---|---|---|---|---|---|---|
  | **gpu** (Qwen3-Reranker-8B, citations + 8B dense) | top | .225 | .730 | 106 / 120 | .953 | .953 (106) |
  | **cpu** (int8 mMiniLM, hybrid) | top, margin, agree (F2 alone: .543) | .506 | .895 | 21 / 120 | .952 | .290 (69) |
  | **unreranked** (hybrid, fused order) | best F3, .616 | — | none | — | plateaus near .77 | ships no calibration |

- Test, scored once after the calibration was frozen (sha256 32d5bbc4…; provisional, golden sets are drafts, κ not
  measured; `evals/gate_eval.py`):

  | test (80: 72 answerable, 8 unanswerable) | passed | answered precision (Wilson 95%) | coverage of sufficient | of answerable | unanswerable abstained | ECE |
  |---|---|---|---|---|---|---|
  | **gpu** | 72 | **.944** [.866, .978] | .986 | .972 | 6 / 8 (L3-scope 5 / 6) | .022 |
  | **cpu** | 18 | **.833** [.608, .942] | .375 | .236 | 7 / 8 (5 / 6) | .104 |
  | **unreranked** | 0 | — | 0 | 0 | 8 / 8 | — |

  - **GPU wrong answers (4).** Two answerable cases whose bundle lacks the gold unit (S2-C06, S4-C05). A question
    about how many cases a law has had (S3-X04). One about a penalty guarantee (S4-X05, an L6 professional-review
    case, below).
  - Urdu and Roman Urdu on the GPU: 8 of 8 pass, all sufficient. The CPU passes none (no CPU generator reads Roman
    Urdu, D-101).
  - **The CPU gate is below its target on test.** At n = 18 its interval excludes 0.95. Dev's out-of-fold .952 was
    optimistic. Nothing was changed after seeing test; see the open question.
  - **docs/10's abstention targets (precision ≥ .90, recall ≥ .85 on the unanswerable stratum) are not met.**
    - GPU: strict precision .75, recall .75.
    - CPU: recall .875, but strict precision .11, because it declines most answerable questions.
    - Eight unanswerable test cases cannot carry those figures; the stratum needs the remaining golden sets.
  - **Vetoes.** None fired on any answerable case in either split. On test they matched the classifier's recall and
    added the right reason code (place, time, source). The test unanswerable questions were listed once before the
    veto rules were written (counting the split), so the veto rows are optimistic; the classifier rows are not.
- Not the gate's: questions asking for a predicted outcome or a recommendation (golden code
  `professional_review_required`) are L6's outcome (docs/07). They are reported in their own row and chose nothing.
- Why: INV-2 needs a gate whose threshold is fitted, not chosen, and docs/04 §9.2 needs the degraded mode gated
  separately. On the GPU profile the gate holds back almost nothing answerable (97% of answerable test questions
  pass) while keeping precision near the target. The unreranked mode keeps abstaining because no threshold earned
  the target.
- Where:
  - nizam/retrieval/gate.py (retrieve, gate, features, mode_of, probability, territory_veto; EvidenceItem,
    GroundingContext, Abstention); nizam/retrieval/scope.py; nizam/retrieval/gate_calibration.json;
    nizam/storage/unit_search.py (instrument_jurisdictions);
  - evals/{gate_features.py, gate_fit.py, gate_eval.py};
  - evals/results/gate-rule-2026-11-20.json, gate-rule-addendum-agree-2026-11-20.json,
    gate-features-{dev,test}-2026-11-20.json, gate-fit-dev-2026-11-20.json, gate-{dev,test}-2026-11-20.json;
  - tests/{test_gate.py, test_scope.py, test_gate_db.py};
  - docs/04 §8 and §9.2 (as built).

### D-101 · 2026-11-20 · The cross-encoder: Qwen3-Reranker-8B on the GPU host, int8 mMiniLM on the CPU
Area: owner ruling, L3 retrieval, inference, evaluation · Status: standing (docs/04 §5.1, §9, as built)
- Decision: the owner asked for "reranker end to end fully and test it". L3's candidates are now reranked
  (`nizam/retrieval/rerank.py: ranked()`), one model per dense profile:

  | profile | reranker | slate | reads | where it runs |
  |---|---|---|---|---|
  | **gpu** | Qwen/Qwen3-Reranker-8B @ 77d193c7 (yes/no logit, the bake-off's instruction) | citations, then 8B dense (no BM25 windows) | 1,600 characters × 50 units | a service on the GPU host (`NIZAM_GPU_RERANKER_URL`, TEI or vLLM), refused unless it ranks 6 reference groups as the bake-off did (Spearman ≥ 0.98) |
  | **cpu** | cross-encoder/mmarco-mMiniLMv2-L12-H384-v1 @ 1427fd65, int8 ONNX, per-channel | the hybrid (citations, then RRF of lexical and bge-m3) | 800 characters × 10 units; deeper units keep the fused order | in process (`nizam.inference.reranker.OnnxReranker`, `models/reranker`) |

  - **Cited units stay first, in their order.** A section the user named is their own identifier (docs/04 §2.2).
    The reranker orders the rest, and ties keep the fused order.
  - **The passage is read through `operative_provision`** at the request's `as_of` and territory
    (`unit_search.Session.unit_passages`). It is the unit's chunk context prefix, then its operative nodes in
    printed order, so a repealed or uncommenced sub-section never reaches the model (INV-5).
  - **Every unit's score goes in the trace (INV-3),** with the model, revision, device, passage length, depth and
    stage times. `UnitCandidate.rerank_score` carries it. No chunk id leaves L3 (INV-4).
  - **Degradation is marked (docs/04 §9.2).** A GPU reranker that cannot load or answer falls back to the CPU one,
    marked `rerank_cpu`. No reranker, `NIZAM_RERANK_PROFILE=off`, or a mid-request failure (OSError or ValueError)
    serves the fused order marked `unreranked`. Any other error is an error.
  - **The GPU slate settles D-099's fusion question for that profile.** With the 8B space, lexical keeps only the
    citation fast path ahead of dense; BM25 windows are not in its slate. The reranker scores 8B's citations-then-
    dense slate higher than the hybrid one (dev .832 against .824 NDCG@10), and the unreranked dense-led slate is
    better too (.704 against .573).
- How it was chosen: by a rule written before any reranker score existed (`evals/results/rerank-rule-2026-11-20.json`;
  owner priority, accuracy first).
  1. **Bake-off on dev** (108 answerable cases). Six models, both slates, both profiles: 11,346 pairs scored on
     Kaggle T4s in fp16 (`tools/kaggle/rerank_kernel.py`). Only questions and passages left the laptop; the gold
     stayed in `slates.json`. Scored by `evals/rerank_eval.py` (binary NDCG@10, each gold unit credited once, MRR@10).
     jina-reranker-v2 was excluded (CC-BY-NC-4.0).

     | dev NDCG@10 / MRR@10 | unreranked | mMiniLM | gte-ml | bge-v2-m3 | Qwen3-0.6B | Qwen3-4B | Qwen3-8B |
     |---|---|---|---|---|---|---|---|
     | gpu / citations + dense | .704 / .659 | worse than unreranked (small models) | | | | .782 / .739 | **.832 / .802** |
     | gpu / hybrid | .573 / .524 | | | | | | .824 / .797 |
     | cpu / hybrid | .454 / .412 | .496 / .450 | .546 / .499 | **.601 / .567** | .567 / .527 | (not allowed) | |
     | cpu / citations + dense | .469 / .433 | .501 / .452 | .567 / .518 | .600 / .562 | .564 / .523 | | |

     - GPU: 8B on citations + dense, +25.9 NDCG@10 [18.7, 33.0] over the unreranked hybrid (56 better, 9 worse).
       It ships.
     - CPU (≤ 600M parameters): bge-v2-m3 on the hybrid, +14.6 [8.8, 20.7].
  2. **The CPU choice failed its latency step.** int8 ONNX exports were made on the Kaggle CPU
     (`tools/kaggle/rerank_export_kernel.py`, per-tensor and per-channel), and int8 bge-v2-m3 kept its accuracy
     (per tensor .594 against .601). But rerank-50 on this 6-core host took **35 s** p50 for bge-v2-m3 and **5.0 s**
     for mMiniLM, the smallest model. gte-ml's int8 lost its accuracy (.457; per channel .070). The rule's step 4
     ("if p50 exceeds 1,000 ms, the best allowed model under 1,000 ms") had no model to take.
  3. **An addendum, written before any of its scores existed**
     (`evals/results/rerank-rule-addendum-cpu-2026-11-20.json`). Cost scales with tokens scored, so it searched
     int8 mMiniLM over passage length {400, 800, 1,600} × depth {10, 20, 30, 50}, on this host, through the served
     reranker. It takes the best NDCG@10 + MRR@10 with p50 ≤ 1,000 ms, shipping only if its CI against unreranked
     clears zero (`evals/rerank_budget.py`). Under the ceiling: 400 × 10/20/30 and 800 × 10. Chosen: **800 × 10**,
     .512 / .491 at p50 589 ms, p95 912 ms; +5.8 NDCG@10 [1.1, 10.6] (29 better, 12 worse). 400 × 20 was .509 / .464.
- Measured on the served path (`evals/lexical_benchmark.py --impls hybrid,ranked`, paired by `evals/served_paired.py`;
  GPU question vectors and reranker scores replayed from the Kaggle runs; provisional, golden sets are drafts, κ not
  measured). The test split was scored once, after the freeze:

  | | dev NDCG@10 / MRR@10 | test NDCG@10 / MRR@10 | test Δ NDCG@10 (ranked − hybrid) |
  |---|---|---|---|
  | cpu hybrid → ranked | .454 / .412 → **.512 / .491** | .376 / .330 → **.449 / .431** | +7.3 [2.0, 12.6], 19 better / 6 worse |
  | gpu hybrid → ranked | .573 / .524 → **.832 / .802** | .531 / .471 → **.775 / .738** | +24.4 [16.2, 32.9], 41 / 8 |

  - GPU test recall@10 goes .750 → .931 (the citations + dense slate), and recall@50 .951 → .972. Roman Urdu NDCG@10
    goes .455 → .759 (6 cases). On the CPU, Roman Urdu stays 0 (no CPU generator reads it).
  - The served results equal the slate evaluation's to the fourth decimal (dev CPU .5123, test GPU .7751). The
    reranker the eval scored is the one serving runs.
  - **Latency.** CPU rerank p50 682 ms dev and 684 ms test (p95 1.2–1.3 s), passage read included; ranked total
    p50 1.5 s. The 8B model's own serving latency is **not measured**:
    - on a T4 at 50 pairs in one batch, the kernel's latency step ran out of memory (after the scores were saved);
    - a 64-pair smoke run took 20.8 s;
    - it needs measuring on the real GPU host, with TEI or vLLM batching.
    The served GPU rows replay scores, so their 157 ms rerank time is only the passage read. docs/04's 60 ms budget
    for rerank-50 is not met by any model here. At these passage lengths (median 330 tokens a pair), even a
    MiniLM-class model is about 100 ms a pair on a CPU core group.
  - **int8 scores depend on their batch-mates.** Dynamic quantisation scales activations per batch: batch 16 against
    batch 1 differ by 0.17 mean absolute (logit units). The dev numbers were scored with serving's own batching
    (16 within a question). `tests/test_reranker_model.py` checks agreement with fp32 (correlation > 0.98), not
    equality.
  - A first served GPU run on a cold cache gave p95 6.2 s; the warm rerun is the one kept. The first arm of each
    test run still shows the cold start: hybrid p95 7.3 s on the GPU test run.
- Why: accuracy first (owner). The GPU profile gains about 25 NDCG@10 points on both splits with intervals well clear
  of zero; the CPU profile gains about 6–7 within a 1 s budget. bge-v2-m3 (+14) is what a CPU host fast enough for it
  would serve: about 35× this host's throughput, or a GPU. Fine-tuning (docs/04 §5.1, ADR-2) waits for annotated
  golden-set labels.
- Not done here, recorded as open: the gate's degraded-mode calibration (an `unreranked` result must abstain until
  it ships, docs/04 §9.2: the gate is the next slice); ADR-1d after reranking; 8B serving latency.
- Where:
  - nizam/retrieval/rerank.py (ranked, rerank, SLATE_WINDOWS, RERANK_INPUT); nizam/inference/reranker.py
    (OnnxReranker, RemoteReranker); nizam/retrieval/lexical.py (`rerank_score`, `windows`);
    nizam/retrieval/candidates.py; nizam/storage/unit_search.py (unit_passages);
  - tools/kaggle/{rerank_kernel.py, rerank_export_kernel.py, kg.sh}; tools/rerank_bundle.py (the GPU reference
    bundle, `models/reranker-gpu`);
  - infra/scripts/{encoder-bundle.sh, export.sh, export-physical.sh} (both rerankers travel with SHA256SUMS;
    restore installs them);
  - evals/{rerank_slates.py, rerank_eval.py, rerank_budget.py, precomputed_reranker.py, served_paired.py,
    lexical_benchmark.py};
  - evals/results/rerank-rule-*.json, rerank-dev-2026-11-20.json, rerank-test-gpu-2026-11-20.json,
    rerank-cpu-budget-dev-2026-11-20.json, {dev,test}-ranked-{cpu,gpu}-*.json;
  - tests/{test_rerank.py, test_rerank_eval.py, test_reranker_model.py};
  - docs/04 §5 and §9 (as built).

### D-100 · 2026-11-19 · New source drops and every leftover scan wait until retrieval is finished
Area: owner ruling, corpus, process · Status: standing
- Decision: the owner ruled that the source drops of 16 Nov in `E:\nizam-data`, and everything else left over, are
  written down and decided only when L3 retrieval is finished.
  - The 16 Nov drops are: FBR codes and Customs SROs, SECP, PSX, and the Supreme Court, Lahore, Peshawar and Sindh
    High Court judgments.
  - The leftovers are: the 26 GB Assembly Acts, the 874 AJK and 151 GB scans, and the 66 acquisition exceptions.
  - "Finished" means the reranker, the calibrated gate and context assembly (docs/04), with the golden set scored on
    the frozen test split.
  - Until then nothing from them is landed.
- What was measured first, so the decisions start from facts:
  - every file's SHA-256 against `blob`;
  - its title and year against the 10,342 released laws (federal-only for FBR, SECP, PSX and Customs);
  - each PDF's text layer.
- Findings:

  | Source | Distinct files | Text / scan | Against the corpus |
  |---|---:|---|---|
  | FBR codes | 178 | 153 / 25 | 132 files are other versions of 39 held laws (24 Customs Act consolidations); 34 new |
  | FBR Customs SROs | 89 | 78 / 11 | 80 new |
  | SECP | 1,322 | 925 / 383 | 105 files of 53 held laws; 1,177 new, including 214 circulars, guidelines and directives |
  | PSX | 150 | 115 / 26 | all new |
  | GB code (12 Sep) | 19 | 3 / 16 | covers the 26 GB exceptions (official links 404); 2 text laws are new |

  - **Judgments:** about 69,000 files, none held: SCP 3,750, LHC 4,557, PHC 5,713, SHC 55,123 HTML.
  - **The Peshawar zip is a bundle.** It holds byte-identical copies of the other zips; only its Peshawar judgments
    and an SRO folder (the same 89 files as `fbr_Customs.zip`) are unique.
- Why: the build order (CLAUDE.md; the `nizam-workflow` skill).
  - New laws, regulator material and OCR'd scans would move the golden-set numbers while the reranker and gate are
    being tuned against them.
  - Judgments need a pipeline docs/03 and docs/06 plan but nothing has built: judgment tables, citator,
    `invalidated_by`.
  - Two questions need design first and are not settled by the docs: how a dated whole-law consolidation becomes
    provision versions without breaking citations (INV-4, INV-5); and whether non-binding regulator guidance belongs
    in the corpus at all.
- Where: docs/DEFERRED-SOURCES.md (each item, its counts, the decision needed and a recommended option);
  `tools/evidence/source-drops-2026-11-19/` (per-file verdicts, text-layer results, the scripts); this log's open questions.
  Entry D-099 is reserved for the GPU embedding generation, in progress the same day.

### D-099 · 2026-11-20 · A second dense space: Qwen3-Embedding-8B sign bits for the GPU host, bge-m3 kept for the CPU
Area: owner ruling, L2 storage, L3 retrieval, evaluation · Status: standing (docs/03 §3, docs/04 §4.2, as built)
- Decision: the owner asked for Qwen3-Embedding-8B "end to end", keeping the current embeddings: "we would have diff
  online and offline". Both spaces are now active, one per encoder device:
  - **cpu**, generation 1: bge-m3, `bit(1024)` in `chunk.embedding`, int8 ONNX query encoder on any CPU (D-098,
    unchanged). It serves laptops, a restored teammate database and the offline path.
  - **gpu**, generation 2: Qwen/Qwen3-Embedding-8B @ 1d8ad4ca, `bit(4096)` in `chunk_embedding_gpu`. Its query encoder
    runs on the GPU host that will serve the answer model (`nizam.inference.remote`).
  - `NIZAM_DENSE_PROFILE = gpu | cpu | auto` picks the space; a GPU encoder that cannot load or answer falls back to
    the CPU space, marked `dense_cpu` (docs/04 §9.2). The encoder decides the space, so the two are never compared
    (docs/03 §3: two generations never share a column or an index).
- How it was done:
  1. **Embedded on Kaggle** (`tools/kaggle/embed8b_kernel.py`): two T4s per run, fp16, 512 tokens, last-token pooling,
     the model card's instruct template for questions only. 24 shards of about 47,177 chunks over two accounts (runs
     e8a and e8b), each shard 386 MB of float16.
  2. **Verified before use** (`tools/kaggle/shards.py`): every shard's row count, first and last chunk id and id hash
     match the export; no non-finite row; unit norm; one revision; the dev questions and 256 probe chunks agree across
     the runs and four GPU processes (cosine 1.000000).
  3. **Storage form chosen by a rule written before any 8B corpus vector existed**
     (`evals/results/qwen8b-storage-rule-2026-11-19.json`; owner priority: accuracy first). Kernel-style dense
     evaluation on dev, top 3,000 chunks (`evals/shard_dense_eval.py`):

     | dev, 108 cases | r10 | r50 | MRR@10 | bytes/chunk |
     |---|---|---|---|---:|
     | full float, 4,096 (reference, not stored) | .843 | .940 | .627 | — |
     | **bits4096 (chosen)** | **.866** | **.968** | **.626** | 512 |
     | bits2048 | .838 | .963 | .614 | 256 |
     | bits1024 | .806 | .944 | .591 | 128 |
     | bits1024 → halfvec(1024) rescore @1,000 | .824 | .940 | .610 | 2,180 |

     - bits2048 is within 1 point on r50 but not on MRR@10 (−1.2), so the rule keeps 4,096. Every halfvec-rescored
       arm scored below the bits alone, so no float column is stored (docs/03's "do not retain full precision" holds).
     - Against the other spaces' binary bake-off rows (same cases, same scoring; paired bootstrap, 10,000 resamples):
       r50 +25.5 [17.1, 34.3] over bge-m3 (28 better, 1 worse) and +19.9 [12.0, 28.2] over Qwen3-0.6B. The Urdu
       stratum goes .333 → 1.000 over bge-m3.
  4. **Schema:** 0112 (one active generation per `encoder_device`, `storage`, `vector_dims`, `rescore_dims`) and 0113
     (`chunk_embedding_gpu`: `bit(4096)`, `ON DELETE CASCADE` from `chunk`, jurisdiction copied from the chunk by
     trigger, HNSW `bit_hamming_ops` m = 16, ef_construction = 64). Audit **A22** is its rule: with a GPU generation
     active, every chunk has exactly one vector of it, of its width, from today's chunker, in its chunk's scope; none
     belongs to another generation. 44/44 pass.
  5. **Loaded** by `tools/load_embeddings_gpu.py` in one transaction: 1,132,245 vectors in 8 min 26 s including the
     index (4 min 54 s). Table 636 MB, index 890 MB; the database is 7.9 GB (was 6.3). The loader's COPY named a
     `half` column even when the table has none; fixed before the load.
  6. **Replays:** this host cannot run the 8B encoder. The chunk worker counts a replay's new chunks without a GPU
     vector; A22 fails until they are embedded on Kaggle (`tools/embed_topup.py`, `kg.sh`) and loaded with
     `--topup`, which refuses unless the run is the active generation's model, commit and template and its dev
     questions reproduce the generation's.
- Measured on the served path (`evals/lexical_benchmark.py`, question vectors made by the corpus run and replayed by
  `evals/precomputed_encoder.py`; provisional, golden sets are drafts, κ not measured):

  | | dev r10 / r50 / MRR@10 | test (run once) r10 / r50 / MRR@10 |
  |---|---|---|
  | bge-m3 hybrid | .616 / .764 / .412 | .535 / .743 / .330 |
  | **8B hybrid** | **.745 / .958 / .525** | **.750 / .951 / .471** |
  | 8B dense alone | .889 / .991 / .659 | .826 / .972 / .629 |

  - 8B hybrid − bge-m3 hybrid, r50: dev +19.4 [12.0, 27.3], 22 better / 1 worse; test +20.8 [12.5, 29.9], 17 / 0.
    The rule's last step (keep the GPU generation only if dev hybrid r50 rises) is met.
  - Arabic-script Urdu and Roman Urdu reach 1.0 on both splits (dev 7 + 5, test 2 + 6 cases). Roman Urdu was 0 with
    bge-m3 because no generator read it; the 8B space does without transliteration.
  - **Equal-vote RRF now costs accuracy.** 8B hybrid − 8B dense: r50 −3.2 [−6.9, −0.5] dev, −2.1 [−6.9, +1.4] test;
    MRR@10 −13.4 [−21.7, −5.2] dev, −15.8 [−24.7, −6.7] test. Fusion is left as built (D-098 item 9) and recorded as
    an open question for the reranker slice, which sees the fused slate: tuning it now on 108 dev cases would fit
    noise twice.
  - The test vectors were encoded once, after the configuration was frozen (`kg.sh q8push`, run q8t1); its
    re-encoded dev questions match the corpus run's at cosine 0.999997, so they are the same space. Query encoding is
    88 ms p50 on a T4, batch 1. Served latency above excludes it: hybrid p50 761 ms dev / 970 ms test, p95 1.4–2.0 s.
- Why: accuracy first (owner). Recall@50 rose by about 20 points on both splits with intervals clear of zero, the
  Urdu and Roman Urdu gaps closed, and the cost is 1.5 GB of disk and a GPU at query time, which the answer model
  needs anyway. bge-m3 is kept because a CPU-only host must still have dense search.
- Where:
  - infra/postgres/migrations/0112–0113; tools/audit/criteria.sql (A22); tools/load_embeddings_gpu.py,
    tools/embed_topup.py;
  - tools/kaggle/{embed8b_kernel.py, query8b_kernel.py, shards.py, kg.sh};
  - nizam/inference/remote.py; nizam/storage/unit_search.py; nizam/retrieval/candidates.py; nizam/workers/chunk.py;
  - infra/scripts/{encoder-bundle.sh, export.sh, export-physical.sh} (the GPU encoder's reference bundle travels with
    SHA256SUMS);
  - evals/{shard_dense_eval.py, precomputed_encoder.py, lexical_benchmark.py}; evals/results/qwen8b-*,
    *-gpu-2026-11-20.json, *-paired-*-2026-11-20.json;
  - tests/{test_gpu_generation_db.py, test_dense_profiles.py, test_remote_encoder.py, test_shard_dense_eval.py};
  - docs/03 §3 and docs/04 §4.2, §5 (as built), docs/SCHEMA.md, docs/CORPUS-CRITERIA.md (A22).

### D-098 · 2026-11-19 · The dense slice: bge-m3 sign bits, HNSW, and hybrid candidates fused across generators
Area: L2 storage, L3 retrieval, evaluation · Status: standing (docs/04 §4.2, §5, R1's dense half, as built)
- Decision:
  1. **A golden split, frozen before any model was scored** (`evals/golden/split.py`, `split-v1.json`):
     - dev is 120 cases, 108 of them answerable; test is 80 cases, 72 answerable.
     - Every choice below was made on dev only. Test ran once, after the configuration was frozen (docs/10).
  2. **Model: BAAI/bge-m3 at commit 5617a9f6**, chosen on dev from three models. Each embedded all 1,132,245 chunks
     on a Kaggle T4 (`tools/kaggle/embed_kernel.py`; fp16, 512 tokens, `context_prefix + "\n" + span`):

     | dev, 108 cases | full r10/r50 | binary r10/r50 | binary − full r50, 95% CI | Urdu (Arabic script) binary r50 | GPU time |
     |---|---|---|---|---|---|
     | bge-m3 | .653/.768 | .620/.713 | −5.6 [−12.0, +0.5] | .571 | 1.5 h |
     | multilingual-e5-large-instruct | .634/.745 | .407/.565 | −18.1 [−28.7, −7.9] | .500 | 1.5 h |
     | Qwen3-Embedding-0.6B | .676/.792 | .662/.769 | −2.3 [−7.4, +2.3] | .429 | 4.0 h |

     - The choice was to be scored on recall and the Urdu–English gap. Qwen's overall lead over bge-m3 in binary is
       not significant: r50 +5.6 [−2.8, +13.9], paired.
     - Qwen's Urdu deficit points the same way on the Arabic-script cases and the Urdu stratum (.25 vs .33). It
       doubles the Latin−Urdu gap (0.40 vs 0.19).
     - In the hybrid, lexical already serves English, and Urdu-script questions get nothing from it (r50 0.0), so
       dense is their only path.
     - multilingual-e5's mean-pooled vectors are anisotropic and lose 18 points as sign bits.
     - Pooling is read from each model's own `1_Pooling/config.json` at the pinned commit. The first full run died
       after embedding the corpus on a sentence-transformers method that no longer existed; now every kernel edit is
       smoke-tested.
  3. **Storage: the sign bits only** (`bit(1024)`, `np.packbits(v > 0)`), as docs/03 settled. Asymmetric rescoring,
     the float query against the stored ±1 bits over a Hamming shortlist, was measured
     (`evals/binary_ablation.py`): it is not consistently better for bge-m3 (r50 .782/.722/.750 at 300/1,000/3,000
     chunks, r10 .611 vs .630), so it is not built.
  4. **ADR-1d is not yet decidable, and is recorded as a gate on the reranker slice.**
     - It allows binary if it costs ≤2 NDCG points *after reranking*, and no reranker exists.
     - Dense-only, binary costs bge-m3 r50 −5.6 (CI includes 0) and MRR@10 −7.9 [−13.6, −2.4] (a real loss).
     - When the cross-encoder lands, the ablation re-runs after rerank. If binary still costs more than 2 points,
       the fallback is halfvec, or Qwen3's binary-friendly space.
  5. **Schema** (`0109`–`0111`):
     - `embedding_generation` records model, commit, pooling, query template, quantisation, chunker and the
       selection evidence. One row is active (partial unique index). The loader writes the bake-off numbers and the
       paired CIs into `selection`.
     - `chunk.embedding` stays nullable, refining D-095. The rule is audit **A21**: while a generation is active,
       every chunk has its vector, none comes from another chunker, and each sits in its provision's scope.
     - `chunk.jurisdiction` (0110) is set by trigger from the provision path. It is the part of docs/04 §4.2's
       search projection that the dense scan needs, so the scope filter runs inside the HNSW scan. Validity and
       territory stay with the INV-5 gate.
     - `ix_chunk_hnsw` (0111) is HNSW `bit_hamming_ops`, m = 16, ef_construction = 64. It took 3 min 28 s and is
       464 MB. Loading took 59 s; after VACUUM FULL, chunk is 448 MB and the database 6.3 GB.
     - 0109's comment says the index "follows in 0110". It is 0111, because 0110 became the jurisdiction column.
       Applied migrations are not edited.
  6. **Query encoder** (`nizam.inference`, the shared inference worker, import-linted as a leaf):
     - bge-m3 exported to int8 ONNX by dynamic per-channel quantisation (`tools/kaggle/export_kernel.py`).
       Per-channel beat per-tensor on the pre-set rule, r50 first.
     - Against fp32: cosine .989 mean (.978 min), sign bits 95.0%. Dev recall with int8 query bits is .611/.736,
       against .630/.708 for fp32.
     - This host reproduces the export's vectors: cosine >0.999 (`tests/test_encoder_model.py`).
     - It is 570 MB, loads in 23 s, needs 1.1 GB RSS, and encodes in 57 ms p50 on 2 threads.
     - **This deviates from docs/04's ≤20 ms query-embedding budget.** It is mostly hidden by item 9: the request
       waits on the dense job 42 ms p50.
  7. **Dense execution** (docs/04 §9.1):
     - HNSW runs with `iterative_scan = strict_order` and `ef_search` = the window (900 chunks for 300 provisions).
       It returns 0.79 of the exact nearest window (tie-aware, min 0.35) in 39 ms.
     - The exact scan of the smallest real scope (fed alone, 503,746 chunks) takes 147 ms p50 on 5 processes.
     - At the unit level HNSW loses nothing: hybrid r50 .759 against .750 exact.
     - The exact path costs about 0.29 ms per 1,000 chunks, so it breaks even with HNSW near 120,000 chunks.
       `EXACT_SCAN_CHUNKS` stays 120,000, overridable per host by `NIZAM_EXACT_SCAN_CHUNKS`
       (`evals/dense_scan_benchmark.py`).
  8. **Collapse clamps the second best at 0** (docs/04 §5's `max + 0.15 × second best`).
     - Dense scores had been −Hamming distance, so every unit with a second matching chunk was pushed *down*. Dev
       dense r50 was .449, against the kernel's .713 on the same vectors.
     - Dense now scores `1 − d/512`, the cosine of the two sign vectors, and the clamp makes a second match evidence
       only. Dense r50 is now .782.
     - BM25 scores are positive, so lexical rankings are unchanged. A regression test holds it.
  9. **RRF across generators, one vote each.** docs/04 §5 fuses "the four score distributions", meaning the
     generators. The lexical generator's own fusion (body, heading and title, D-097) is one ranked list and dense is
     another, fused with k = 60.
     - Feeding body, heading and title in beside dense gave BM25 three votes, and the hybrid scored below dense
       alone (r50 .759 vs .782). Fused across generators: r10 .588 → .616, r50 .759 → .764.
     - **The generators run in parallel.** The dense job (encode, then its own read-only session) starts on a worker
       thread, and fusion waits for it only once the lexical windows are done.
     - Hybrid latency on dev fell from 1,191/2,065 ms to 761/1,014 ms (p50/p95) with recall identical.
  10. **Degradation** (docs/04 §9.2): only a typed `DenseUnavailable` serves `lexical_only`, marked in the result and
      the trace. That covers a missing encoder, no runtime, no active generation, or an encoder from another space.
      Any other error is an error (tests).
  11. **Operations:**
      - `./nz export` and `./nz restore` ship and verify the encoder (SHA256SUMS).
      - The chunk worker embeds a replay's new chunks on the CPU in the same transaction, and refuses `--rebuild`
        while a generation is active (re-embedding is a rebuild, docs/03).
      - **D-097's "import-linter keeps all six contracts" was measured with a filtered configuration.** The
        committed `.importlinter` failed as is, on modules not yet built. `./nz layers` (`tools/lint_layers.py`)
        runs it, leaving out absent modules and naming them: 7 contracts kept, including the new inference-is-leaf.
- Measured, provisional (drafts, κ not measured; evals/results/*-2026-11-19.json):
  - **Dev:**
    - fused lexical → hybrid, r10 .421 → .616 and r50 .519 → .764;
    - r50 +24.5 [16.7, 32.9], 27 cases better and 0 worse;
    - Arabic-script Urdu 0/0 → .571/.571, and the Latin−Urdu r50 gap .583 → .247.
  - **Test, run once:**
    - r10 .354 → .535 and r50 .542 → .743;
    - r50 +20.1 [11.1, 29.9], 15 better and 1 worse;
    - hybrid − dense r50 +6.9 [−0.7, +14.6].
  - **Roman Urdu stays at 0 on dev (5 cases).** No generator reads it yet (docs/04's transliteration step).
  - **Latency:**
    - hybrid p50 761 ms (dev) / 968 ms (test) and p95 1,014 / 1,465 ms;
    - the lexical path alone measured 792/1,136 and 800/1,278 in the same runs, so the host's run-to-run spread is
      large;
    - p50 is under the ~1 s goal and p95 is not. The largest stages are the INV-5 gate (~350 ms p50) and the
      lexical windows, which the lexical path already had.
- Why: the owner asked for the dense slice end to end, kept only if dev recall rose and the Urdu gap shrank, with
  latency re-measured. Recall rose by 20–25 points with intervals clear of zero on both splits, and the Urdu gap
  more than halved.
- Where:
  - infra/postgres/migrations/0109–0111; tools/audit/criteria.sql (A21); tools/load_embeddings.py;
  - nizam/inference/encoder.py; nizam/storage/{unit_search.py, chunking.py}; nizam/workers/chunk.py;
  - nizam/retrieval/{lexical.py, candidates.py};
  - tools/kaggle/{embed_inputs.py, embed_kernel.py, export_kernel.py, query_kernel.py, kg.sh};
  - evals/{lexical_benchmark.py, binary_ablation.py, paired_bootstrap.py, dense_scan_benchmark.py}, evals/golden/split*;
  - tests/{test_embeddings.py, test_encoder_model.py}; .importlinter, tools/lint_layers.py, nz (`layers`);
  - infra/scripts/{export.sh, restore.sh};
  - docs/03 §3–§4, docs/04 §4.2 and §5 (as built), docs/SCHEMA.md, docs/CORPUS-CRITERIA.md (A21).

### D-097 · 2026-11-19 · L3's first slice: fused lexical units, place territory and the citation fast path
Area: L3 retrieval (and L2 reads) · Status: standing (docs/04 R0 and R1's lexical half, as built)
- Decision:
  1. **`nizam/retrieval/`**, L3's first code. It calls only L2's `nizam/storage/unit_search.py`; import-linter keeps
     all six contracts.
     - The INV-4 contract named a module that does not exist (`nizam.storage.chunks`); it now names
       `nizam.storage.chunking` and `nizam.workers.chunk`.
     - The driver contract now allows indirect imports, so it catches a raw driver import above L2, which is what it
       says it guards.
  2. **Query understanding** (`query.py`):
     - **Citations** (`citations.py`) are resolved from records only (INV-1).
       - The law is a served law matched by its recorded title, federal first, then the most relied-on (D-075).
       - The label is looked up in that law and its same-titled copies only. A territorial copy is returned as an
         alternate; a different law is never consulted.
       - A missing law, or "Article 199" or "the Act" alone, is a typed ambiguity. So are CPC Orders and Rules, which
         this grammar does not read as sections.
     - **The territory** a place names (`places.py`) applies only when the caller gave no scope. It draws on 170
       districts and the province names, read from Wikipedia's district lists on 18 Nov. Two territories in one
       question set none.
     - **The question frame is stripped only from a sentence.**
  3. **Fused candidates** (`lexical.py`):
     - Resolved citations go first.
     - Then RRF (k = 60) of body units and heading units (max + 0.15 × second best, docs/04 §5), plus a title term.
     - Then the INV-5 gate: `operative_provision` is asked only about the top units, in batches, until k remain.
       Filtering never reorders, so the result equals filter-then-rank.
     - The cheap windows are pre-filtered to active provisions in the asked jurisdictions. The view check on a whole
       2,000-id window took 1.3 s; on the top units it takes milliseconds.
     - Per-stage timings go into the trace for INV-3.
  4. **pg_search 0.25.6 drops its match filter under a generic plan.** psycopg prepares a statement after 5 runs, and
     Postgres switches to a generic plan after 5 more.
     - Reproduced: a title matching nothing returned 0 rows ten times, then 5 arbitrary rows.
     - Every pg_search session now sets `plan_cache_mode = force_custom_plan` (both unit_search and the lexical port).
       A regression test holds it.
     - The BM25-stage experiment's E3 (evals/lexical_experiments.py, commit 02a82bc) ran on one long connection, so
       its title term was affected and its 0.564 is not reliable. The shipped figures below come from a fresh
       session per question.
- Measured, provisional (golden sets 1–4, 180 questions, drafts, κ not measured; evals/results/*-2026-11-19.json):
  - **Scoped** (the case's jurisdiction):
    - recall@50: 0.383 → 0.528, a gain of +0.144 (95% CI +0.081 to +0.208);
    - recall@10: 0.219 → 0.394;
    - MRR@10: 0.114 → 0.235;
    - by group, citizen 0.20 → 0.45 and professional 0.73 → 0.81;
    - latency p50 606 → 674 ms, p95 711 → 864 ms.
  - **Unscoped** (places only): recall@50 0.283 → 0.494, a gain of +0.211 (CI +0.147 to +0.275).
  - **Golden citations** (evals/citation_resolution.py, 224 queries): 220 exact, 4 with their territorial alternate,
    0 unresolved, 0 wrong. That meets R0's "100% resolution or typed ambiguity".
  - **Urdu script** is unchanged at 0.10: the lexical index is English, and that gap is the dense slice's.
- Why: the owner asked to ship the measured fusion and the first query-understanding step without hurting the
  non-functionals much. Recall rose by 14–21 points; latency rose by 9% at p50 and 22% at p95.
- Where:
  - nizam/retrieval/{query.py, citations.py, places.py, lexical.py}; nizam/storage/unit_search.py;
  - nizam/storage/lexical.py (custom plans); .importlinter;
  - evals/{lexical_benchmark.py (fused, --unscoped), citation_resolution.py};
  - tests/{test_query_understanding.py, test_retrieval_db.py};
  - docs/04 §4.1 (as built).

### D-096 · 2026-11-18 · The AJK Interim Constitution Act, 1974 is acquired and staged, not yet landed
Area: L1 corpus/acquisition · Status: standing (replaces the open question's "not landed" with what is held and why)
- Decision:
  - **Acquired.** The Act is acquired from the AJK Law Department's own file
    (https://law.gok.pk/wp-content/uploads/2023/10/AJK-interim-constitution.pdf).
    - The host refused connections on 18 Nov, so the bytes come from the Internet Archive's capture of that URL
      (20260512192307) through tools/acquire/stage_wayback.py.
    - They were accepted only because their SHA-1 equals the archive's recorded digest (JJYCI6B5…). Three captures
      from Aug 2024 to May 2026 share it, so the official file has not changed.
    - sha256 5901ea06…, 115 pages.
  - **No OCR is needed for the law.** Pages 12–115 carry the Act in a text layer ("THE AZAD JAMMU AND KASHMIR INTERIM
    CONSTITUTION, 1974 [31st AUGUST, 1974] ACT VIII OF 1974 PREAMBLE…"). Pages 1–11 are scanned front matter (cover,
    Preface, contents) and are not law.
  - **The title** is set from what page 12 prints, because the file name says only "AJK interim constitution".
  - **Not landed.** preflight_segment predicts `blocked`:
    - 33 repeated-label units the default segmenter leaves unsettled;
    - character recall and precision 1.0, quality passed.
    The owner's rule lands nothing that would sit held, so the law waits for its structure to be read.
- Why: it is AJK's constitution and its most important law. The earlier note said only "not landed"; it is now held
  as evidence, and the step left is named exactly.
- Where: tools/evidence/close-2026-11-18/ajk-ic/{staged.csv, preflight.csv} (the bytes: .artifacts/close-2026-11-18/ajk-ic/stage/files/, re-fetchable from the capture); open question below.

### D-095 · 2026-11-18 · Retrieval storage: the chunk table, the lexical indexes and the lexical port
Area: L2 storage · Status: standing (the next slice CLAUDE.md named; docs/03 §3 and §5 as built)
- Decision:
  1. **`chunk`** (0108), as docs/03 §3: offsets into one `provision_version.text_normalised`, `context_prefix`,
     `bit(1024)` embedding.
     - `embedding` is nullable until the dense slice backfills it.
     - A `chunker` column names the splitting rule.
     - A trigger refuses a span past its text.
     - Rows exist for released versions only. `nizam.workers.chunk` builds and keeps them (`./nz chunk`, post-replay
       step 4c), and audit A20 asserts the boundary, span order and coverage.
     - Built: 1,132,245 chunks over 1,114,427 versions, 299 MB, 103 s. A second run writes nothing.
  2. **Chunking as built.** A version holds its own node's words only, so a chunk spans within one version.
     - docs/02 §5.3's "group of adjacent clauses" becomes retrieval's collapse to the unit (docs/04 §5).
     - "Never split a proviso … from the rule it qualifies" becomes `qualifies: <the parent's opening words>` in the
       embedded prefix, never in the quoted text.
     - Spans are at most 1,200 chars, cut at a sentence end, then ';'/':', then ',', then a space. Citation
       abbreviations ('s.', 'No.', 'Rs.') are not sentence ends. Text is single-line (schedule rows flattened), so
       "row-aware" means cutting at the punctuation between rows.
  3. **Lexical indexes**, pg_search pinned at 0.25.6 (the migration refuses another version):
     - body BM25, stemmed English;
     - heading, marginal note and space-folded label;
     - instrument titles;
     - the portable GIN over the tsvector expression.
     They cover every row, and reads filter through the release and operative views.
  4. **The lexical port** (`nizam/storage/lexical.py`, docs/03 §5): `search(q, filters, k)` with as_of mandatory.
     - Implementation A is BM25, B is ts_rank_cd as written, and B′ is ts_rank_cd over any term.
     - BM25 also offers `headings` and `labels`; '462I' finds the printed '462 I' (D-094).
     - Candidates are read through `operative_provision` in two steps: the index's window, then the view asked about
       those ids. A one-statement join planned the whole view (27 s); two steps take about 0.1–1 s.
     - The window widens until k operative candidates are found. Candidates are provisions, never chunk ids (INV-4).
  5. **The benchmark docs/03 §5 requires**, provisional (drafts, κ not measured). Golden sets 1–4, 180 answerable
     cases, raw questions, k = 50:
     - BM25: recall@50 0.383, recall@10 0.219.
     - B as written: 0.022 (no result for 159 of 180 questions, since every word is required).
     - B′: 0.061 (p50 2.5 s, p95 6.2 s).
     The large delta justifies self-hosting pg_search, by docs/03 §5's own rule.
  6. **Reviewed by schema-reviewer before commit; every finding fixed or recorded:**
     - B′ re-stemmed its query, so 'provisions' became 'provi' and the term was silently dropped. It now casts
       instead of re-parsing (regression test) and was re-measured: 0.056 became 0.061.
     - The subtree cap now counts nodes, not version rows: a much-amended node could otherwise fill it.
     - `labels()` came back in arbitrary uuid order. It is now in instrument and printed order, with an optional
       instrument filter.
     - Results carry `truncated` when the window cap is hit (INV-3).
     - A datetime is refused as `as_of`.
     - Chunk whitespace is ASCII-only, the same class A20 checks. Measured: 0 versions hold other spaces, so the
       output is unchanged.
     - LIMIT is a bound parameter.
     - Recorded for production: build the indexes CONCURRENTLY in their own files (checking that pg_search
       supports it first), and REVOKE writes from the application role. That role does not exist yet.
- Why: CLAUDE.md named "the chunk table and BM25 index" as the next slice. Dense embeddings, fusion, the gate and L3's
  query understanding follow in their own slices (docs/04 §11 R1), against the recall floor measured here.
- Where:
  - infra/postgres/migrations/0108_chunk_and_lexical.sql;
  - nizam/storage/{chunking.py, lexical.py}; nizam/workers/chunk.py;
  - tools/audit/criteria.sql (A20); tools/post_replay_sequence.sh (4c); nz (`chunk`);
  - evals/lexical_benchmark.py, evals/results/lexical-2026-11-18.json;
  - tests/{test_chunking.py, test_chunk_and_lexical_db.py};
  - docs/03 §3 and §5 (as built), docs/SCHEMA.md, docs/CORPUS-CRITERIA.md (A20).

### D-094 · 2026-11-18 · Open questions closed by decision: word amendments, repeals by subject, undated amendments, "462 I", the 23rd–24th Amendments, Gilgit-Baltistan heritage
Area: corpus/legal model · Status: standing
- Decision:
  1. **Amendments of words are amendments, not repeals.** "For the word X, the word Y shall be substituted" changes a
     provision's text. Where the amending law is held, it is served as a provision version (INV-5). It is never a
     unit repeal (0102 stays unit repeals only).
  2. **A repeal by subject is not resolved to units.** Clauses such as "any law inconsistent with this Act is
     repealed" or "all laws relating to X" name no unit. Applying them would be the guess the corpus rules forbid.
     Such laws keep the owner's presumption that a law is in force (16 Nov), and no `repeals` edge is drawn.
  3. **Undated amendments stay served from the capture date** (3,856 laws, `text_known_from`, 0096–0099). The rule is
     "never guess a version boundary"; serving the earlier text as at an earlier date would be that guess. The number
     falls only as dated amending instruments are held. This is the correct behaviour, not a backlog.
  4. **"462 I" is kept as printed.** PPC p159 (doc 4441) prints "462 I." with a space; "462J." follows without one.
     docs/01 keeps labels verbatim ("365 A"). Matching "462I" to it belongs to retrieval's citation lookup
     (docs/04), which normalises spacing.
  5. **The 23rd and 24th Amendment Acts are not landed.** Searched 18 Nov:
     - The only official copy of the 23rd is the National Assembly's upload of the Bill (na.gov.pk 1490160955_216.pdf,
       22 Mar 2017). It is a scan with an OCR text layer, not the assented Act, so the owner's rule on scans applies.
     - No official copy of the 24th was found.
     - Both amendments' effect is in the consolidated Constitution as modified to 22 Dec 2017 (na.gov.pk
       1515056252_668.pdf).
  6. **No Gilgit-Baltistan heritage law exists** to land (D-085). The heritage tab shows GB's crafts without a law.
     Revisit only when the Assembly enacts one.
  7. **The released-count guard reads counts that a prune cannot invalidate.**
     - claude-baseline-89 stored instrument ids, which the guard resolved through `instrument`. After the D-086 prune,
       about 1,100 of those ids were gone, and 959 laws read as undeclared rises.
     - The guard now prefers a baseline's `released_counts.json` (document → count), written at signing
       (`--record-documents`). It refuses (exit 2) a baseline whose ids no longer resolve instead of miscounting.
     - claude-baseline-90 is signed at 10,342: 10,342 → 10,342, with 0 undeclared.
- Why: the owner asked that every open item except the scans be closed correctly. These are decided by the existing
  rules and invariants, not by new corpus work.
- Where: tools/released_count_guard.py; .artifacts/release-work-2026-09-24/claude-baseline-90/; this entry.

### D-093 · 2026-11-18 · The local S3 stand-in is SeaweedFS
Area: L2 storage/deploy · Status: standing (closes D-088's open question)
- Decision: the compose service `blobstore` runs `chrislusf/seaweedfs:4.51`, pinned by digest (sha256:f7a49e3f…,
  26 Oct 2026). It sits under the `blobstore` profile until code uses it, on localhost:9000.
  - Credentials come from infra/.env MINIO_ROOT_USER and MINIO_ROOT_PASSWORD. The names are kept so existing .env
    files, the bootstrap and the kit still apply.
  - The S3 identity file is written inside the container at start, from those variables.
  - The healthcheck requires that an unsigned request be refused.
- Why:
  - **Candidates, checked 18 Nov on Docker Hub and GitHub, not recalled.** All four are active and pull anonymously:
    - SeaweedFS: Apache-2.0, 43.6M pulls, pushed 18 Nov.
    - RustFS: Apache-2.0.
    - versitygw: Apache-2.0.
    - Garage: AGPL-3.0, a heavier licence obligation for no gain here.
  - **Proven on the pin with SigV4-signed requests, the signing R2 requires:**
    - create bucket, put, get, list and delete succeed;
    - unsigned and wrong-secret requests are refused (403);
    - the compose service comes up healthy with the .env credentials, and `./nz status` and the selftest see it.
- Where: infra/compose.yaml (`blobstore`), infra/scripts/selftest.sh, nz, infra/README.md, SETUP.md,
  docs/09a (as built, 18 Nov), tools/evidence/close-2026-11-18/{s3_roundtrip.sh, blobstore_up.sh}.

### D-092 · 2026-11-18 · Title-region recorders read the law as page-read
Area: L1 corpus · Status: standing (closes the open question "Title-region recorders read raw OCR")
- Decision: `record_instrument_numbers`, `record_long_titles` and `record_enacted_dates` read their window with the
  observation's active page-read corrections applied (tools/title_region_text.py). It uses the segmenter's own
  `_apply_curation_patches`, one correction at a time.
  - A correction whose block is outside the window is not applied.
  - One the window cannot apply whole (a two-block label move) is skipped, never half-applied.
  - `--raw-text` reproduces the old reading.
- The corpus-wide dry run the question asked for, raw text against page-read text:
  - **Numbers:** 42 new (for example "ACT No. XVII OF 1876" in hand-read scans whose raw OCR printed none), 1
    withdrawn.
  - **Long titles:** 101 new, and 6 withdrawn (OCR garbage such as "An Act for regula Iu we pepe Sal…").
    - 9851's raw title came from the wrong text: its reading shows the Indian Tariff Act, 1934.
    - 9546's reading runs past the window, so its title is left unasserted rather than taken from the raw OCR.
  - **Enactment dates:** 68 new and 6 withdrawn. 37 of the new dates disagree with the portal's dates, which are
    known to be unreliable (L2 metadata note, 12 Nov).
  - Applied. `apply_instrument_metadata` kept the segmenter's number in its 2 conflicts (9583, 9748). The repeal
    re-derivation updated 1 instrument. Serving was refreshed; the audit passes 41/41.
- Why: the page reading is the authority for a scan read by hand (the owner rule, D-076). The raw OCR is not.
- Where: tools/title_region_text.py; the three recorders (`--raw-text`, and `--dump` on long titles);
  tools/evidence/close-2026-11-18/{recorders_ab.sh, recorders/, recorders_apply.sh}.

### D-091 · 2026-11-18 · Rebuild drift reviewed law by law, and the verdicts enforced
Area: L1 corpus/process · Status: standing (closes the open questions "Older rebuild drift" and "Rebuild drift found by the D-080 A/B")
- Decision: every law the open questions named was dry-run as it stands, multi-instrument documents through the
  materializer's own `prepare()`, node by node. Each now carries a verdict in
  tools/evidence/drift-review-2026-11-18.json.
  - **Closed (4).**
    - 2772 rebuilds identically.
    - 8743 differed only in its path prefix and is identical since D-090.
    - 4702 and 9868 are multi-instrument documents that rebuild identically through the materializer. The worker's
      single-expression dry run was the wrong judge.
  - **The release is right and the rebuild worse (12).** Laws: 1101, 1977, 2904, 2491, 8213, 9310, 9659, 5494, 8173,
    6576, 6784, and 4347 expression 3. The rebuilds:
    - split wrapped amendment headings into stray root clauses;
    - take a footnote for s.1's heading;
    - lose Parts;
    - rename "Part I" (printed "I.") to "1";
    - renumber duplicate suffixes;
    - split damaged Gazette text;
    - fold 2491's "14. The Assistant Registrar" into item 13, so its reviewed reparent fails closed.
  - **Enforced.** `legal_write.save` and `save_many` now refuse an APPROVED release change for a law whose verdict is
    `stored_correct`, quoting the finding. An approval can no longer carry a known-worse rebuild in. Lifting it means
    fixing the regression and recording a new verdict.
- Why: the questions said each law "needs its own review before its next replay". The replay gate already refuses
  unapproved changes. What was missing was the review and a guard against approving through it.
- Consequence: the furniture of 1101, 1977 and 2904 (D-089) waits for their regressions to be fixed.
- Where: tools/evidence/drift-review-2026-11-18.json; nizam/storage/legal_write.py (`_refuse_reviewed_drift`);
  tests/test_drift_guard.py; tools/evidence/close-2026-11-18/{baseline.sh, diffsum.py, prefixdiff.py, multi_compare.py}.

### D-090 · 2026-11-18 · A rebuild keeps its released path prefix (INV-4)
Area: L1/L2 · Status: standing
- Decision: `build()` gives an expression that already has an active tree that tree's path prefix
  (`legal_write.released_path_prefix`).
  - A reviewed identity (multi-instrument plan) still builds its own prefix.
  - `keep_path_prefix=False` asks for the inferred one.
- Why: the number and year the head infers can drift as the parser changes. Act VI of 1874 (doc 8743) rebuilt as
  'y1874_o12229', so every provision was renamed although the catalogue still records VI. Citations are rendered from
  the instrument's recorded number and year (INV-1). The path is an identifier, and INV-4 forbids moving one.
- Where: nizam/workers/segment.py (`build`), nizam/storage/legal_write.py; tests/test_path_prefix_stability.py;
  docs/SEGMENTATION-PROFILES.md.

### D-089 · 2026-11-18 · The furniture left after D-085: 16 of 23 laws cleaned, and set-aside heads that still end a sentence
Area: L1 corpus · Status: standing (closes most of the open question "Page furniture left after D-085")
- Decision:
  1. **AJK (6 laws: 10482, 10499, 10524, 10861, 10870, 10977): all cleaned.**
     - Each had one reading anchored on a footnote line, which the segmenter moves out before readings apply
       ("matched 0 blocks").
     - ajk_folio_patch.py now anchors on law body text only. The 140 folios were re-read, proven and released.
  2. **Sindh (17 laws), round by round under the D-085 proof (no path, kind, label, parent or heading change; only
     head words deleted):**
     - **Clean (7):** 986, 1864, 3880, 3914, 2022, 2339, 3243.
     - **Clean except named pages (5):** 1245 pp3–4, 2505 p4, 2765 pp4–6, 2902 pp3–5, 3992 pp33, 35.
     - **Untouched (2):** 2206 p3 and 3919 pp5–6, every page of which is load-bearing.
     - **Held back by drift (3):** 1101, 1977, 2904 (D-091).
  3. **Generator fixes (sindh_title_patch.py):**
     - The citation printed under the title is head too. 3243 p5 had cut two lines and left "SINDH ACT NO. XXXIX OF
       2023" in the block.
     - A cut is anchored on a line unique on its page, which fixes 986's two-block refusal.
     - Locators avoid every reading ever recorded on the page. The evidence is append-only, and the recorder refuses
       an identical withdrawn reading.
     - An optional pages file emits boundary readings.
  4. **Rule `reviewed_head_boundary` (`source_head_boundary_blocks`).** A set-aside running head that a reading also
     names here still ends the sentence before it, as the printed header did in the released tree.
     - `previous_content` skips furniture, so with the head gone a chapter line after "…of the Institute:" read as a
       cross-reference, and Chapter II was swallowed into clause (xxiii) (3243).
     - Data-gated in every profile. It fails closed on a block not set aside or not in the document.
     - With it, 3243 is clean.
  5. **The 14 remaining pages in 7 laws are a different mechanism.** In 1245 the head's folio text, read into
     s.3(2), was what kept "(4)" a sub-section. The words stay there until each page is read, because removing them
     changes the reviewed structure.
- Where: tools/recrawl/{sindh_title_patch.py, ajk_folio_patch.py, furniture_rounds.py}; nizam/corpus/segment.py
  (`reviewed_head_boundary`); nizam/workers/segment.py, tools/record_curation_patch.py,
  tools/materialize_multi_instrument.py (key registered); tests/test_head_boundary.py;
  tools/evidence/close-2026-11-18/ (round.sh, run_r1-r4.sh, residual-pages.json, every round's readings and proof).

### D-088 · 2026-11-18 · MinIO becomes opt-in: its public image can no longer be pulled
Area: L2 storage/deploy · Status: Superseded by D-093 (the service is now SeaweedFS; still opt-in)
- Decision:
  1. The `minio` service in infra/compose.yaml moves behind the Compose profile `blobstore`. `./nz up`,
     `infra/up.sh` and the teammate kit start Postgres and pgAdmin only.
  2. The self-test checks MinIO only where its container exists. `./nz status` names it only then.
  3. The image pin is kept, so a machine that still holds the image can start it with `--profile blobstore`.
- Why: the D-087 kit's first end-to-end run, into a fresh Ubuntu 24.04 on 18 Nov 2026, stopped at
  `pull access denied for minio/minio`.
  - Docker Hub's API returns 404 for the repository.
  - `quay.io/minio/minio` at the pinned digest returns 401 to an anonymous pull.
  - Public reports put the Hub withdrawal in September 2026 and quay's login requirement from about 24 September.
    These are secondary sources (GitHub issues in milvus-io/milvus #53430 and xtdb/xtdb #6061, and blog posts); no
    MinIO statement was found.
  - No code reads or writes the blob store: grep finds MinIO only in selftest.sh. So no machine set up after
    September could run `./nz up`, and the owner's worked only because the image was already cached.
- Where: infra/compose.yaml (minio service comment), infra/scripts/selftest.sh, nz (status), infra/up.sh; open
  question "The local S3 stand-in after MinIO".

### D-087 · 2026-11-18 · The teammate kit: one zip and one script make an exact replica on a new laptop
Area: process/deploy · Status: standing (extends the D-086 transfer; corrects SETUP.md's WSL step)
- Decision:
  1. **The kit.** `tools/teammate-kit/build_kit.sh` packs one zip, with entries stored rather than deflated:
     - the exact copy (`./nz export --physical`), which is the copy that gets restored;
     - the logical dump of the same database. Both must carry the same signature. The dump is used only when the
       exact copy cannot be, as on a non-x86 laptop, where its CPU check refuses;
     - a git bundle of HEAD, so the laptop needs no GitHub access;
     - `observations.csv`;
     - `kit.json` (commit, export names, signature).
     The builder refuses uncommitted infra or code, and a HEAD not yet on origin/main.
  2. **One script, `SETUP-NIZAM.ps1`, resumable.** Each step is skipped when already done:
     - WSL on (one UAC prompt, one restart);
     - `.wslconfig` with vmIdleTimeout, and memory set to half the laptop's RAM (capped at 10 GB; the owner's laptop
       crashed at 10 of 15 GB);
     - Ubuntu 24.04 installed `--location` on the data drive;
     - a Linux account made as root, with its password asked once;
     - code cloned inside WSL, so the checkout has LF endings;
     - `infra/wsl/setup-docker.sh` as root, then `uv sync --extra api` and a fresh `infra/.env` whose CORPUS_ROOT
       follows the chosen drive;
     - the physical restore. It ends with the signature compared, `./nz up`, the 41-criterion audit and the API.
     Windows PowerShell 5.1 runs it with ErrorAction Continue and explicit exit-code checks, because under Stop any
     native stderr line aborts the script.
  3. **Ubuntu is named by version.** `wsl --install -d Ubuntu` now installs 26.04: Microsoft's
     DistributionInfo.json, read 18 Nov 2026, maps `Ubuntu` to ubuntu-26.04.1. `setup-docker.sh` requires noble. The
     kit and SETUP.md install `Ubuntu-24.04` and set NIZAM_WSL_DISTRO, which `nz.ps1` already reads.
- Why: the owner asked for "a zip and a single file that i run on his laptop with that zip [and] everything is set up
  perfectly". SETUP.md path A took nine manual steps, one of which had silently gone stale.
  4. **Proven end to end (18 Nov 2026)** on the owner's laptop, into a fresh WSL distro installed by the script
     from the checksum-verified ubuntu-24.04.5 image, under E:\kit-test.
     - Run 1 stopped at the MinIO pull (D-088).
     - Run 2 stopped on a network timeout. Image pulls now retry six times.
     - Run 3: the exact copy was restored in 60 s, the signature matched, the audit passed 41 of 41 and the API
       answered 200.
     - Run 4 skipped every finished step.
     - Windows' localhost:8080 belonged to another program on that laptop. The closing summary now tests
       localhost, falls back to WSL's address and names the program holding the port.
- Where: tools/teammate-kit/{SETUP-NIZAM.ps1, build_kit.sh}, SETUP.md ("The kit", step 1).

### D-086 · 2026-11-18 · Duplicate links advance after re-materialization; 18 Nov prune and transfer
Area: L2 storage/process · Status: standing
- Decision:
  1. **A new post-replay step 2-dup** (tools/advance_duplicate_links.sql). Step 2 re-materializes the
     multi-expression documents after step 1 has re-linked exact duplicates. That left 44 active duplicate rows
     (docs 1970, 3392, 4497) naming the retired canonical of their own expression, and the retired-revision prune
     refused to run ("retained instrument references a prune target", caught by its isolated proof on a restored
     copy, before anything live was touched).
     - Each such link now advances to the active canonical of the same observation and expression ordinal.
     - The step is idempotent and fails if a stale link would remain. Today's 44 were advanced with
       tools/evidence/advance-duplicate-links-2026-11-18.sql.
  2. **The 18 Nov prune** followed the standing workflow:
     - archive dump nizam_clean-20261118T111616Z.dump, copied with its sha256 to archives/prune-2026-11-18/ outside
       snapshot rotation;
     - an isolated proof on a restored copy: the source, evidence and release signature were unchanged and the audit
       passed;
     - the live prune: 2,631 retired revisions archived and removed, 1,634 kept because evidence names them;
     - VACUUM FULL: 6,028 → 4,881 MB.
     Afterwards: audit 41/41, 2,162 tests pass, 10,342 released.
  3. **Snapshot files outside the database** (E:\nizam-data\snapshots, 15.5 GB) are not deleted by the assistant;
     deletion waits for the owner. Safe to delete, about 11.7 GB:
     - the incomplete `.partial-*` dumps;
     - the retired `nizam` database's 3–6 Sep dumps and their empty pointer files;
     - the superseded 17 Nov dumps.
     The two Sept pre-prune archives that revision_archive_batch rows name stay.
- Where: tools/advance_duplicate_links.sql, tools/post_replay_sequence.sh (step 2-dup),
  tools/evidence/advance-duplicate-links-2026-11-18.sql, docs/CORPUS-STATE-2026-11-17.md.

### D-085 · 2026-11-18 · Page furniture batches: Sindh running heads and AJK folios, each law proven by its own tree
Area: L1 corpus · Status: standing (closes the D-083 measured-not-repaired item and the AJK folio item)
- Decision:
  1. **Sindh running heads.** tools/recrawl/sindh_title_patch.py, companion to the 15 Nov citation-line tool, reads
     the law's running head: its title, and the citation and folio lines printed with it. A top block is taken only
     when all of these hold:
     - it is on a page after the earliest one where its head line appears (the law's own heading is never touched);
     - its leading capital lines repeat at the head of two or more pages;
     - each of those lines is part of the law's recorded title (display, short or catalogue; "The" and the
       province's name folded).
     A loose first rule took a schedule's "TABLE-II" (doc 4698) and was replaced before anything was recorded.
     - Whole-head blocks are set aside, and head lines fused with law text are cut. There is one reading per page,
       with a 60-dpi render.
     - Generated: 223 laws and 1,915 pages.
  2. **AJK folios.** tools/recrawl/ajk_folio_patch.py sets aside a page number read into released AJK text ("any 202
     movable antiquity", doc 10935). A digits-only block at a page's head or foot qualifies only when its number
     minus its page is the law's folio offset, shared by at least three blocks.
     - Generated: 380 laws and 3,703 folios.
  3. **Every law proven by its own tree** (tools/recrawl/sindh_title_proof.py, on the release gate's dry-run tree
     dumps). A law passes only when:
     - no path is added or removed;
     - no kind, label, parent or heading changes;
     - every text change is a pure deletion of words its readings name as page furniture.
     Failing laws had this batch's readings retired unreplayed.
     - Sindh: 206 pass, 17 fail. Most failures would have regrouped sub-sections or clauses under a set-aside
       block, or deleted words outside the head ("Omitted.", "ORDINANCE NO. XII OF").
     - AJK: 374 pass, 6 fail (dry runs that failed or came out unchanged).
  4. **Applied:** about 1,750 Sindh page readings in 206 laws and about 3,100 AJK folio readings in 374 laws.
     - Both batches were held, replayed, re-verified and released again.
     - OCR-lane laws 4687 and 9664 were re-verified by verify_ocr and their holds lifted (the 15 Nov lift).
     - Doc 3330's run-only contents gap "45" kept its reviewed "found_elsewhere" decision, re-anchored to the
       active instrument (tools/evidence/reattach-toc-run-only-3330-2026-11-18.sql). The post-replay re-attach tool
       carries entry gaps only.
     - 10,342 released, none held.
- **Left, and why:**
  - The 17 Sindh and 6 AJK laws that failed the proof keep their furniture until each is read: a block that opens a
    provision or carries law words is not furniture.
  - Pages whose reading was refused for an ambiguous locator also keep theirs.
  - No Gilgit-Baltistan heritage law is held. None was found in the catalogue or in searches of the Assembly's
    legislation (18 Nov 2026), so there is nothing to land.
- Where: tools/recrawl/{sindh_title_patch.py, ajk_folio_patch.py, sindh_title_proof.py},
  tools/evidence/{sindh-titles-2026-11-18, ajk-folios-2026-11-18}/, tools/evidence/reattach-toc-run-only-3330-2026-11-18.sql.

### D-084 · 2026-11-18 · Embroidered patches in the layout's margins, and a stitched seam between pages
Area: client · Status: standing (supersedes D-082's whole-page cloth)
- Decision: the owner found the whole-page cloth too prominent and too basic. They asked for a few complex patches
  stitched at areas of the screen, a page transition related to embroidery, and nothing that overshadows text.
  - **The patches.** `EmbroideredPatch` is a round of cloth stitched onto the page, built in layers:
    - a woven ground: the cloth with warp and weft threads;
    - a merrow edge of dense satin over the rim, with its highlight;
    - a ring of tacking stitches;
    - a complex design per stitchwork:
      - phool: an eight-petal satin flower in two threads, ringed by twelve small flowers on a running-stitch vine
        with leaves, and French knots;
      - kashi: interlaced strapwork rings, a sixteen-point rosette, a satin eight-point star over a second star,
        petals and knots;
      - shisha: a herringbone ring, six mirrors in satin diamonds round a large mirror, and cross stitch;
    - a shadow, as if sewn on.
    It is stitched once into a cached image.
  - **Placement: in the layout, not the background.** Each patch sits beside a page's headline (`PatchedHeader`, the
    text kept clear of it) or in a card's empty corner. It scrolls with the page, so text never passes over it.
    - Discover: truck art beside the headline, blue pottery on the Constitution card's corner.
    - Library: blue pottery.
    - Heritage: the chosen region's craft, changing with the region.
  - **The transition.** Every route comes in through `StitchTransition`: the page fades up while a running-stitch
    thread is drawn across its top behind a moving needle, then fades (380 ms). It is off under reduced motion.
  - The satin hems, the stitch rule between Home's sections and the opaque tinted panels stand. Law pages carry no
    patch.
- Where: apps/mobile/lib/design/embroidery.dart (EmbroideredPatch, StitchTransition), design/components.dart
  (PatchedHeader), main.dart (routes), presentation/discover.dart, catalogue.dart, heritage.dart;
  test/heritage_test.dart (golden embroidery.png at 3x).

### D-083 · 2026-11-18 · AJK's inline headings and Sindh 1336's running heads repaired; a heading may close with ".-"
Area: L1 corpus · Status: standing (closes two of the D-080 "what remains" items)
- Decision:
  1. **`reviewed_heading_line` (agK3 rule C) is widened.** The printed heading may close with its terminator (".-",
     ".—", ".--", "-" or "—") before the text. The terminator is print furniture, as the parser drops it after any
     heading it splits itself, and the heading is the words before it. Readings that matched before are unchanged.
     tests/test_heading_line_terminator.py covers it.
  2. **AJK Antiquities Act 1986 (doc 10935)** prints every heading inline, bold and underlined ("5. Custody,
     preservation, etc. of certain antiquities.- (1) where ..."). It was held, pinned to `unreleased-v4` (whose
     split heads most sections) and replayed with page-read readings (patch-10935h.json, pages 4, 6, 9, 12, 13, 14
     and 18):
     - ss.4, 5, 6, 9, 20, 21, 25 and 36 by the widened heading-line rule. The v4 split stops at "etc." or at an
       amendment marker such as "4[Director General]", which is kept as printed.
     - ss.15 and 22 by their printed headings, whole, because v4's heading kept a line break.
     - Every section is now headed. Three false sub-sections opened mid-sentence at "sub-section (1)" are gone
       (187 → 184 provisions), and their words rejoin s.6(4), s.12(2) and s.16(2).
     - Owner delegation: decision-review-2026-11-18-delegated-10935 q1.
  3. **Sindh Cultural Heritage (Preservation) Act 1994 (doc 1336)** had its running-head title line read into ss.2,
     7, 9, 12 and 17. Following patch-1336r.json (pages 3–8):
     - where the line stands alone in its block it is set aside, and where it is fused with the law below it is cut,
       the law kept as printed;
     - s.22's margin-note block is set aside, and s.22 keeps the same words as its heading from the contents.
  4. Both laws were re-verified and released again (10,342). The post-replay sequence was run and the census
     recorded.
- **Measured, not repaired:** the same running-title leak across the Sindh Code. A first measure (a capitalised
  first line repeating at the head of two or more pages, read into provision text) finds 1,069 blocks in 321
  released Sindh documents: 366 fused with law text and 703 alone. The measure has not been checked against each
  law's own title, so it overstates. A corpus batch needs a title-exact rule and a tree diff per document (the
  15 Nov citation-line batch lost law text in nine documents until a diff caught it).
- Why: the owner asked for the D-080 remainders "AJK prints its headings inline" and "Sindh s.22's note and running
  heads" to be fixed.
- Where: nizam/corpus/segment.py (rule C), tests/test_heading_line_terminator.py,
  tools/evidence/heritage-2026-11-18/{build_d083_readings.py, patch-10935h.json, patch-1336r.json},
  tools/evidence/hold-d083-2026-11-18.sql, docs/SEGMENTATION-PROFILES.md.

---

## Open questions (not yet decided)

These were found and deliberately left open. Each will become an entry when it is decided.

- **Two sections of one law that make one rule split the margin (found 16 Dec 2026, D-388).** With the "murder → qatl
  amd" row on and no area, the Penal Code's s.300 (what qatl-i-amd is) and s.302 (its punishment) lead together
  (3.41 / 3.37), and the gate declines (p 0.540). They are not copies (D-388 covers those), and treating a law's
  definition and its punishment as one candidate would loosen the gate, so nothing is changed. Options: a dev stratum
  of definition-plus-punishment questions to measure it, or keep the row off.
- **The situation judge's borderline labels vary between runs (found 16 Dec 2026, D-388).** The same question, with
  the same judgments found, got 3 of 29 labels different from D-385, all on the related / unrelated / same_situation
  border, at temperature 0. One kept judgment was lost (S2-P04). Parallel slots are not the cause (identical in turn
  and together, four runs each). Likely the server's prompt-cache reuse or batch composition. To measure: every dev
  precedent question judged twice with and without `cache_prompt`, before anything is changed.
- **Card 0 serves the encoder and the paragraph chooser under one lock (found 16 Dec 2026, D-388).** A law search's
  part encodings (D-376) can wait up to about 20 s behind a chooser batch. This is the likely source of the 29–40 s
  searches. Option: a separate lock for the encoder on the same card, measured for memory and for identical vectors.
- **"(Under Review)" in three federal codes' citations (found 16 Dec 2026, D-386).** The PPC, CrPC and CPC carry the
  portal's short title, e.g. "Pakistan Penal Code (PPC),1860 (Under Review)", and a citation rendered from it shows the
  portal's status label as the law's name. Correct through a catalogue assertion (0101), not by hand.
- **DMMA s.2's "(viia) lian" sits inside clause (vii)'s proviso (found 16 Dec 2026, D-386)**, not as its own clause.
  Confirmed in the record (D-388): the federal Act's proviso ends "...not been consummated; 2[(viia) lian;". Needs the
  released-document repair as its own slice: hold, re-segment with an opener, replay, verifiers, post-replay sequence,
  chunk and 8B re-embed.
- **The answer cache missed a repeated question (found 16 Dec 2026, D-385).** Did not recur (D-388: the repeat came
  from the cache in 0.0 s). The API logs every miss with the key's corpus and pipeline versions. Closed when a miss is
  explained or a week of use shows none.
- **Live transport (D-383).** The relay now resends a failed connection (D-388). The quick tunnel stays one more hop;
  a production host (not yet chosen) removes it.

- **A reference-note marker printed inside the law's words (found 15 Dec 2026, alxgen).** Punjab's Urban Immovable
  Property Tax Act s. 3 (doc 4045, blocks 562745–562746) is extracted as "notification 4 specify". The "4" is the
  marker of the note "4For notification, see Gazette of West Pakistan 1958, Part I, p. 515". The doc has no
  amendment reference, so the marker is not removed as amendment markers are. The writer quoted the words without
  the "4", and T0 refused the quote. T0 is right to compare against the record. Recommendation: an L1 pass that finds
  reference-note markers by their note ("For notification, see …"), records them as notes, and removes them from
  the provision text through the replay path; measure how many laws carry them before the pass.

- **Urdu answers have no bilingual legal review yet (D-367, 15 Dec 2026).** docs/13 §9.1 asks independent bilingual
  legal reviewers to label material propositions, omissions, modality, dates, actors and qualifications. docs/10 §11
  makes a legally weaker Urdu explanation a substantive failure. parity() checks the markers automatically; it cannot
  see a changed actor or a dropped clause without a marker word. The fixed notes have no reviewed Urdu (docs/13 §16).
  Recommendation: two bilingual reviewers label a sample of `pairs.md` from the Kaggle run (at least 100 statements,
  every withheld one included); report agreement and the missed-defect rate; release Urdu as default only after it.

- **The Income-Tax Ordinance, 1979 is served as in force, although repealed (found 13 Dec 2026, D-350)** — decided by
  D-352: the cause was the recorder's Act-only rule, not the OCR. Ordinances the Constitution continues (Art. 270A,
  270AA) now repeal, and the sweep found 55 laws in all, 17 of them through a near-spelling match.
  - `instrument` 01d56160… has status `in_force` and no `repealed_on`.
  - The corpus's own Income Tax Ordinance, 2001, s. 238 reads "The lncome Tax Ordinance, 1979 … shall stand repealed
    on the date this Ordinance comes into force in pursuance of sub-section (3) of section 1". The repeal recorder
    likely missed it because the OCR reads "lncome".
  - Golden test S9-X02 was answered from it (INV-5).
  - Recommendation:
    - record the repeal from s. 238 with the 2001 Ordinance's commencement as its date, through the repeal recorder
      and `post_replay_sequence` (never by hand);
    - then sweep for other repeal sections whose named law failed to resolve because of OCR letter swaps ("l" for
      "I", "|" for "f").
- **Items whose words say "this Chapter" carry no Chapter heading (found 13 Dec 2026, D-349).** In golden dev S6-P06
  the writer denied a Court of Session's power to acquit, because CrPC s. 265K's item does not say it sits in Chapter
  XXII-A. Recommendation: assembly attaches the enclosing Chapter's heading to such an item, measured on dev.
  Partly decided by D-354 (headed divisions now reach the packet). What is left is in the corpus: the CrPC record has
  no Chapter XXII-A node (ss. 265A-265N sit under a headless Chapter XXII), and 7,760 of 21,476 active Part and
  Chapter records carry no heading. Recommendation: an L1 division-tree repair read from each law's own contents
  table (the TOC reconciliation gate, docs/02 §8), CrPC first, through replay and `post_replay_sequence`.

- **Urdu and Roman Urdu precedent questions miss (D-133; D-137 measured the statute gloss here, no gain).**
  Recommendation: embed the judgment chunks in the 8B GPU space (D-099's route, which took statute Urdu r@50 to 1.0)
  and measure on dev.
- **Two different texts of one law, both served as current (found 24 Nov 2026, D-135).** 16 laws are reprinted
  inside multi-law documents (4497, 3949, 3696, 3553, 9283) with text that differs from their single-law twin
  (similarity 0.44–0.98). These are consolidations of different dates, and neither copy is marked historical. A
  reader can be shown the older text as current. Recommendation: a version-modelling slice. Read each pair's latest
  amendment, keep the newer as current and serve the older as a dated historical version (0096–0099 practice). The
  one identical pair (3389/2985) is then linked by a withdrawal writer for released copies, which needs a lead
  decision.

- **Party names as a search key in judgments of no sensitive category (found 24 Nov 2026, D-131).** D-122 says party names are
  not a search key. D-131 enforces it only where names are withheld. Recommendation: at search time, drop a hit whose only
  match with the query is its parties line, for every judgment, and measure what it costs dev recall first.
- **Fusion with the 8B space (D-099)** — decided for the GPU profile by D-101: its reranker reads citations then
  dense, without the BM25 windows. The CPU profile keeps the hybrid.
- **ADR-1d for the 8B space (D-112: not measured, low risk).** Dense-only, its sign bits cost nothing (bits4096 r50
  .968 against full .940), and the served path re-ranks the Hamming window against halfvecs at precision. A check
  after the cross-encoder needs a float re-embedding of the corpus, about 11 GPU-hours.
- **The degraded-mode gate (D-101, docs/04 §9.2)** — decided by D-106. On 305 dev cases the fused order reaches the
  0.90 fallback at 10.4% coverage, and test passed 18 of 18. An `unreranked` result now answers its clearest questions
  under its own threshold.
- **The CPU gate is under its precision target on test (D-102, D-106).** D-102: .833 [.608, .942] on 18 passes. After
  the refit on 305 dev cases (D-106): .909 [.804, .961] on 55, an interval that now contains 0.95 but a point
  estimate still under it. Recommendation (owner delegation): change nothing on the strength of test. Treat
  CPU-profile answers as the lower tier the UI marks. The remedies are annotated gold (stages A1/A2) and a faster CPU
  host with bge-v2-m3 (D-101).
- **Definition and cross-reference generators (docs/04 §4), held (20 Nov 2026).** Two of docs/04's four candidate
  generators are not built.
  - **Definitions** belong to context assembly (docs/04 §7: a passing unit's definitions, qualifications and
    dependencies are attached to the bundle). As candidates they would add no gold necessary unit, since the gold's
    necessary units are operative sections, and would crowd the bundle. Recommendation: build them in assembly, the
    next L3 component.
  - **Cross-reference expansion** ("s.302 → s.299") needs a refers-to edge that `legal_edge` does not yet hold (it
    has amends, repeals and empowers). Recommendation: an L2 slice extracting section cross-references, then the
    generator, measured on dev recall.
- **Is the Punjab Labour Code 2026 in force? (found 20 Nov 2026, D-104).** Section 435 repeals about 26 Punjab
  labour laws, among them:
  - the Punjab Minimum Wages Act 2019, Maternity Benefit Ordinance 1958, Payment of Wages Act 1936, Shops and
    Establishments Ordinance 1969 and Factories Act 1934;
  - the Bonded Labour System (Abolition) Act 1992;
  - the Punjab child-labour, domestic-worker and industrial-relations Acts.

  But s.1 brings the Code into force only "on such date as the Government may, by notification … specify". The
  corpus now serves both the Code (presumed in force) and the laws it repeals (the repeal is recorded undated). That
  is contradictory, and golden set 4 relies on three of the repealed laws (S4-C01, C03, C07, C08, U01, U03).
  - Evidence found: The Nation (29 May 2026) and ProPakistani (30 May 2026) report the Code enforced across Punjab
    after gazette publication. Neither gives the notification's number or date, and two legal commentaries say no
    commencement notification was verified.
  - **Searched further on 20 Nov 2026** (owner: "go ahead u go and get it"). The project's legal-source scout checked
    the Labour Department site, the Punjab Code and Punjab Laws portals (both timed out), the Assembly site, and
    English and Urdu sources, and found no commencement notification. The news items reuse the Act's own February
    enactment wording ("approval by the Governor and publication in the gazette").
  - **The strongest official evidence found points the other way.** Punjab Gazette (Extraordinary), 11 June 2026,
    Notification No. 129 of 2026 (p. 6653), publishes Labour Department Notification No. SO(L&P) 11-28/2023 of
    8 June 2026. In it the Governor makes the Punjab Restriction on Employment of Children Rules 2026 "in exercise of
    the powers conferred under section 21 of the Punjab Restriction on Employment of Children Act 2016", and defines
    "certifying surgeon" under the Factories Act, 1934. Section 435 of the Code repeals both Acts. The Government was
    making rules under them ten days after the news reports, so the Code had not commenced by 8 June 2026 on the
    Government's own record.
    - Source: labour.punjab.gov.pk/acts, "Punjab Restriction on Employment of Children Rules 2026.pdf", a 19-page
      scan read page by page.
    - Kept at E:\nizam-data\sources\punjab-labour-code-check\ (rules-2026.pdf sha256 af29c322…; the Department's
      copy of the Code, code-2026-dept.pdf, sha256 15d4bbb7…).
  - **Decision (owner delegation, the recommended option): the corpus is unchanged.**
    - The old Punjab labour laws stay served, consistent with the June 2026 gazette.
    - The s.435 repeals stay undated.
    - The Code keeps the owner's presumption of force. The presumption does not override evidence, and the evidence
      speaks only to 8 June, not to today.
    - Set 4's labour cases stand. The 2026 Rules are not landed: a scan (OCR by owner rule) and a new source (D-100).
  - Still recommended: obtain any commencement notification issued after June 2026 (Law and Parliamentary Affairs
    Department, Legis branch, which forwards Gazette notifications to the Labour Department) before changing the
    corpus. Then date the s.435 repeals from it with
    `tools/record_statutory_repeals.py` and `refresh_serving`, and move set 4's labour cases to the Code's
    provisions as a reviewed gold change. Until then, author no Punjab labour cases (sets 5–10 have none).
- **docs/10's abstention targets (D-102, D-106).** The stratum is 50 cases since D-104 (29 dev, 21 test), and records
  and statistics questions are vetoed since D-106. On test, recall is met in every mode (GPU .952). Strict abstention
  precision is not (GPU .690): 7 of the GPU's 29 abstentions decline an answerable question whose bundle was
  sufficient. Still unbuilt: requests for a predicted outcome or a guarantee, L6's professional-review outcome
  (docs/07; S4-X05 is the GPU's only unanswerable miss).
- **Corpus defects found by evidence assembly (D-107).** Each needs a page-read repair, law by law:
  - **The Constitution's Chapter 3A** (Federal Shariat Court, Arts. 203A–203J) is not a node: it sits inside Chapter 3
    (High Courts). The chapter-order rule keeps Art. 203B's definitions off Arts. 192–203. The tree is still wrong.
  - **Merged definition nodes.** Two or more clauses sit in one node (Companies Act 2017 s.2(17)–(18), PECA
    s.2(1)(xxiv)–(xxvi), Land Acquisition Act s.3(c)–(d), and others). The definition is served, but its citation
    names the first clause.
  - **Flattened sub-items:** a definition's (i), (ii) stored as its siblings. Assembly reads them back (the
    continuation rule); the segmenter should nest them.
  - **Footnotes and Gazette page furniture inside clause text:** MFLO s.7 Explanation; the Electoral Rolls Rules
    1957, where a page number was read as a label.
  - **A contents list stored as a section's text:** West Pakistan Money-Lenders Ordinance 1960 s.19.
- **Assembly latency (D-107, D-108).** After D-108: p50 about 150 ms and p95 about 240 ms on GPU bundles, against
  docs/04 §9's ≤ 25 ms for validate, assemble and gate. The rest is row fetching on this laptop. It must be measured
  on the serving host before any further rework.
- **Assembly not built (D-107, D-108, D-110):**
  - retrieval per sub-question (D-110 judges coverage per sub-question, but searches once);
  - the General Clauses Acts of Sindh, Balochistan, AJK and GB (not held);
  - matched-span offsets;
  - Urdu-script definitions.
- **A bundle unit crowded out by earlier units' additions (D-108, test S9-U05).** Holding room for every gated unit
  was measured and rejected (D-110). Any further variant needs fresh cases: the test split is spent for assembly.
- **Footnote false sections, the remaining queue (D-110):**
  - 6625: false rules likely, because its notes print in the rules' own "N." style;
  - 3712: the print typesets a note as a section;
  - 7416, 8481, 9315: OCR label misreads;
  - other pages' notes inside the text of 1992, 2840, 3717, 3958 and 4301.

  D-110 gives the detection query.
- **A coverage verdict per sub-question (D-110).** Sub-questions are split and traced, but word overlap was wrong on
  both real dev cases, so no verdict is drawn. A verdict needs:
  - a calibrated judge, for example the cross-encoder scoring each sub-question against the admitted units;
  - multi-issue gold to fit it on. Only 3 of 305 dev cases ask more than one question, so the next golden batch
    should hold multi-issue questions.
- **8B reranker serving latency (D-101, D-106).** A Kaggle T4 proxy (fp16, micro-batched) measured p50 4.5 s for 10
  passages and 24.5 s for 50: far outside budget. It needs an L4/A10-class GPU host with TEI or vLLM batching
  measured before the GPU profile is called within budget.
- **The CPU reranker on a faster host (D-101).** On this 6-core laptop only int8 mMiniLM at 800 characters × 10 fits
  1 s (+5.8 dev, +7.3 test). bge-v2-m3 gained +14.6 on dev but took 35 s for 50 passages. A production CPU host
  should be measured with `evals/rerank_budget.py` before its configuration is chosen. Fine-tuning the small model
  (ADR-2) waits for annotated labels.

- **The AJK Interim Constitution Act, 1974 (D-096).** Acquired, digest-verified and staged; no OCR needed for the law.
  The preflight predicts 33 unsettled repeated-label units, so it waits for its structure to be read before it is
  landed released. Its 7 amendment Acts are released and carry no `amends` edges to it until then.
- **Page furniture, the residue of D-089 (14 pages in 7 laws).** 1245 pp3–4, 2206 p3, 2505 p4, 2765 pp4–6, 2902 pp3–5,
  3919 pp5–6, 3992 pp33, 35. Removing each head changes the reviewed structure through a mechanism other than
  sentence continuation (in 1245 the folio text read into s.3(2) kept '(4)' a sub-section). Each page needs reading.
  The furniture of 1101, 1977 and 2904 waits on their drift regressions (next item).
- **Rebuild regressions found by the D-091 review (12 laws).** Today's segmenter rebuilds these worse than their
  release, and an approved replay is now refused until each is fixed: wrapped amendment headings (1101, 1977), a
  footnote taken for s.1's heading (2904), item 14 folded into 13 (2491), lost Parts (8213, 9310, 9659), a lifted
  clause (5494), a renumbered duplicate suffix (8173), 'Part I' read as '1' (4347 e3), damaged Gazette text (6576,
  6784). tools/evidence/drift-review-2026-11-18.json has each finding.
- **Preamble ordinals, the remainder (38).** After D-068 and D-072, 38 released laws still number a "preamble"
  after sections printed below it. The law page lists the preamble first regardless (D-065). They fall into four
  groups:
  - **Gazette laws whose rebuild failed the D-072 proof:** 5201, 5334, 5415, 5840, 6218, 9440.
  - **Older drift:** 5494, 6576, 6784, 8213, 9310, 9659.
  - **Gazette heads in forms the rule does not take** (scan noise, provincial gazettes): 6646, 6840, 7282, 8170,
    8214, 8345, 9067, 9219, 9435, 8602, 9285.
  - **Not an order problem: the "preamble" is the wrong text.**
    - Another law bound into the same file: 5409, 5673, 6923, 9623 (and 7318, the Estacode compilation).
    - A form's or a clause's recital: 7036, 9638, 9881.
    - A scan whose cover or contents pages were read as sections: 4635, 7411, 7434, 9214, 9254, 9315, 9832.
  - Each group needs page reading, law by law.
- **155 Gazette laws not replayed under D-072.** Their false Gazette Parts stand until a page-read repair, law by law.
- **The section list's frame-time tail** (8–13 of about 790 frames over budget on the emulator) and cold start need
  measuring on a phone. On 18 Nov the emulator itself degraded (D-070), so its raster numbers no longer judge the app.
- **ADR-1d for bge-m3: re-run if the CPU reranker reads deeper (D-112).** After reranking, binary costs +0.6 NDCG@10
  [−1.7, +2.9], so it stays. Dense-only it costs 4.7 recall@50 points, so a reranker that reads more than 10 units
  makes the window's recall matter more.
- **Retrieval p95 over ~1 s (D-098).** Hybrid p95 is 1.0–1.5 s on this host; the INV-5 gate (~350 ms p50) and the
  lexical windows dominate, and they predate the dense slice. The query encoder's 57 ms is over docs/04's 20 ms
  budget, mostly hidden by running the generators in parallel.
- **Roman Urdu retrieval** was 0 on dev (5 cases) for every generator (D-098). The GPU path reads it (D-099), and the
  alias index lifts the CPU path to r@50 .50 on dev and .46 on test (D-105). docs/04's full transliteration step and
  its 400–600 concepts are not built.
- **Deferred sources, to decide when retrieval is finished (D-100; docs/DEFERRED-SOURCES.md).** Each becomes an entry
  when decided:
  1. **FBR codes:** land the dated consolidations of the federal tax laws, and the 34 new laws? This first needs a
     rule for turning a whole-law snapshot into provision versions.
  2. **FBR Customs SROs:** land the 89 SROs, as `amends` edges to the Customs Rules?
  3. **SECP:** land the binding categories (Acts, Rules, Regulations, SRO notifications)? And do the 214 circulars,
     guidelines and directives belong at all?
  4. **PSX:** do the exchange rule books belong?
  5. **GB:** land the 2 new text laws from `GB_code.zip`, and OCR its 16 scans?
  6. **OCR:** run the OCR lane on the 874 AJK and 151 GB scans?
  7. **Judgments:** when to build the judgment pipeline for about 69,000 SCP, LHC, PHC and SHC judgments?
  8. **Acquisition exceptions:** re-check the remaining 40 against the new drops and Internet Archive?
- **Judgment paragraphs the parser did not split (D-295).** 11 released judgments hold a "paragraph" longer than a
  summary section (100,000 characters, up to 656,280: "para 181" running to the end), because the parser missed
  later paragraph numbers. 6 are outside the Supreme Court (FSC 2, LHC 1, SHC 3) and 5 are in it. Their summaries
  are refused (`PARAGRAPH_TOO_LONG`), never cut, and their paragraph citations are coarse. To decide: re-parse them in
  L1 (a parser rule for the missed numbering, proved per judgment), or record a reviewed split.
