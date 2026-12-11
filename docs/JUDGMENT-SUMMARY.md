# Judgment summaries (proposed, D-288)

6 December 2026. Written for the team. It designs the writer's second task: a grounded summary of one released judgment. The owner set the order (D-279): after precedent answers, built end to end, and trained in the same single fine-tune.

**Status: proposed.** Slices S-1 to S-6 below are built one at a time; each slice's measurement is recorded in the decision log.

> **Update, 8 Dec 2026.** S-1 to S-5 are built (D-289–D-294, D-302): the contract and packet, the checks, records for
> everything citable, the S-4 measurement (Qwen4 verified 31 of 63 on the dev sample, D-296), storage with a job
> queue, worker and route (migrations 0153–0156), and the summary in the app's judgment screen. S-6 (judgments
> longer than one pass) is measured on section/2 and waits for the fine-tune (D-299, D-301). The fine-tune finished on
> 11 Dec (D-344, `FINETUNE-QWEN4.md` §7h); its comparison against the base model is next.

## 1. What a summary is

A summary is a claim graph like an answer (docs/05 §3), never prose. Every claim quotes the judgment's own words first. Everything a reader could cite comes from records, never from the model.

| Part | Source |
|---|---|
| Court, bench, decision date, case number, parties as displayed | **records** (`paragraph_hits`, `judgment_case`, `judgment_display`; withheld names stay withheld, D-131) |
| What happened (`case_facts`) | writer, quoting the judgment's facts paragraphs |
| The question(s) before the court (`issues`) | writer, quoting the paragraph that frames them |
| What each side argued (`arguments`, optional) | writer, quoting |
| What the court decided (`holding`) | writer, quoting the operative paragraph; the only block that may say "held" |
| Why (`reasoning`) | writer, quoting |
| Remarks in passing (`observations`) | writer, quoting; "observed", never "held" |
| Laws applied (`law_applied`) | **records**: the judgment's resolved statute citations (linker, D-119), each provision as the court read it (its version at the decision date), marked if amended or repealed since (`statutes_cited.status_now`); the writer's claim cites the provision item and the paragraph applying it |
| Outcome (allowed, dismissed, remanded) | **records** where the judgment's disposition is recorded; otherwise the writer, quoting the final paragraph |
| Binding or persuasive, and for which courts | **records** (the recorded rules, A24), only when the request names a forum |
| Later history (appealed, overruled) | **records**, only lawyer-verified treatments as fact (docs/06 §5.1) |

## 2. Shape

- **Task** `judgment_summary`, with its own block kinds and its own schema. The legal answer's schema and policy do not change, so the statute and precedent prompts stay byte-identical.
- **Packet:**
  - the judgment's released body paragraphs, all of them, as shown;
  - the provisions it cites that resolve, as items of kind `provision` (their text at the decision date).
  Judgment text is DATA (docs/11 §6).
- **Length:** 64,203 of 64,273 released judgments (99.9%) are at most 150,000 characters (about 45k tokens) and are read in one pass with a 64k slot. The other 70 (up to 1.67M characters) are read section by section and combined (S-6). Nothing is trimmed.

## 3. Checks

- **T0** (as for answers): schema; quotes located in the cited item; no case name or number, date, citation, URL or authority word in claim text.
- **T1** (as for answers): numbers, durations, shall/may and negation, read against the cited paragraphs.
- **Summary gate** (a T4 variant), all required:
  - a verified `case_facts` claim and a verified `holding` claim;
  - "held" only inside `holding`;
  - every `law_applied` claim cites a provision the judgment's records cite;
  - the `outcome` agrees with the recorded disposition where one exists.

  *As built (D-291):* the outcome check runs in T1 (`T1_OUTCOME`), so its verdict is in the INV-3 record. An `outcome`
  claim that names a result is rejected when none of the results it names fits the recorded one ("allowed and
  remanded" fits a recorded `allowed` or `remanded`; "leave refused" fits `leave_refused` or `dismissed`). The recorded
  disposition is the parser's reading of the order's last two paragraphs, so rejecting only drops an optional claim, and
  the view still shows the recorded disposition with the court's own sentence. `disposed`, `adjourned` and an
  unrecorded disposition are not checked. Of 61,068 released non-Supreme-Court judgments, 33,586 (55%) carry a result
  that is checked.

### 3a. The records a summary shows (S-3, as built)

`summary_records(judgment_id, as_of, forum)` returns `SummaryRecords | SummaryRefusal`. It reuses the judgment reader
(`JudgmentRead.judgment`, `later_history`, `adverse_status`) and the recorded authority rules. Nothing in it comes from
the writer:

- the citation, court, seat, case number as printed, the cases decided (`case_key`, D-125), the dates as shown (an
  undated judgment shows its bounds, never a date, D-124), the bench as printed, the parties as displayed and the
  privacy categories (D-131), the neutral citation and the source;
- the laws applied, most mentioned first, each with `status_now` as at the asked day: `same_text`, `amended_since`,
  `not_operative` (repealed, uncommenced or out of extent) or `text_at_decision_not_held`;
- the outcome: the recorded disposition, with the sentence it was read from and its basis;
- authority, only when a forum is named;
- the later history: a machine-read reversal is listed with its outcome withheld until a lawyer verifies it (D-159);
- adverse treatments: `verified` ones are facts, the others are `awaiting_review`.

A judgment decided after `as_of` is refused (INV-5). The packet (S-1) now takes the asked day as well. Its provision
text and its own `as_of` stay at the decision date, and only each provision's `status_now` is read at the asked day.
S-1 read the status at the decision date too, which marked a law repealed since as unchanged.

### 3b. Stored once, read by everyone (S-5, as built, D-293)

A summary takes no user input: its inputs are a released judgment and the pipeline. So it is made once per judgment
text and pipeline, verified, stored, and served to every reader, like the precomputed explainers of docs/05. Reading
never generates.

- **Storage** (0153, 0154): `judgment_summary` is append-only. Each row names its INV-3 run (`generation_run`), its
  pipeline key (summary policy, schema, writer, checks) and two digests. `packet_digest` is the exact packet, for the
  record. `source_digest` covers the paragraphs' texts and the provisions' versions, and is what a reader looks up by,
  because `status_now` changes with the day asked and the writer never reads it.
- **Jobs** (0153, docs/07 §11): `job`, with its columns as docs/07 specifies. Work is leased with `FOR UPDATE SKIP
  LOCKED`; an expired lease returns the job to the queue. A provider fault is retried with backoff within
  `max_attempts`. A quality outcome (T0 refusal, truncation, an incomplete summary) is stored as it is, never retried.
  A refusal before the writer (too long, no text) closes the job as failed.
- **Worker** `python -m nizam.workers.summary_jobs`:
  - `enqueue` (by judgment or court);
  - `run` (the pinned writer at `NIZAM_WRITER_URL`);
  - `import` (a Kaggle run's replies, replayed through the same `generate()`). A reply is imported only if the
    judgment's source digest and the compiled prompt are unchanged since.
- **Who enqueues:** an operator. The anonymous container binds no durable writer (docs/11), and identity does not exist
  yet, so no reader's request writes. A signed-in request path comes with L6 identity.
- **Route** `GET /v1/precedent/judgments/{id}/summary?as_of=&forum=&forum_territory=` returns `SummaryPage`:
  - the records, live as at `as_of` (§3a);
  - the summary's state: `verified` (the blocks, each claim's exact quotes, the records' citations), `incomplete`
    (reasons only, no blocks), `failure` (its code only), `pending`, `not_summarised` or `refused`;
  - the disclaimer and a note.
  The Dart models are regenerated (`tools/generate_library_contract.py`).
- **Records only:** the recorded disposition reaches the outcome check but never the writer. `prompt.RECORDS_ONLY`
  keeps it out of FINDINGS, so the writer finds the outcome in the judgment's own words.

### 3c. Judgments longer than one pass (S-6, as built, D-295)

- **Sections:** `summary_sections()` splits the body into consecutive sections of whole paragraphs, each at most
  100,000 characters. Each section carries every provision the judgment cites (at most 23k characters measured), so
  the largest prompt is about 165k characters (about 50k tokens) in a 64k slot. Every paragraph is in exactly one
  section. Nothing is trimmed.
- **A paragraph longer than a section** is refused (`PARAGRAPH_TOO_LONG`), never cut. Such a paragraph is a
  segmentation defect: the parser missed a paragraph number, as with "para 181" of 656k characters. 11 of the 70 long
  judgments have one (6 of 32 outside the Supreme Court, 5 of 38 in it); they wait for an L1 re-parse.
- **Each section** is summarised under the summary policy plus a section addendum (`nizam.summary-policy/1+section/1`,
  compiled only for a section packet). It summarises only what the section says, writes facts or a decision only where
  the section states them, and needs at least one verified claim, not facts and holding.
- **Joined** by `combine()`, with no further model call. Every section must verify, because a joined summary missing
  a section could leave out what decided the case. Blocks are merged by kind, claims kept in reading order (`S2-C4`),
  and handles renumbered into one sequence. The joined summary needs a verified case_facts claim and a verified
  holding claim, like any summary.
- **Stored** as one `judgment_summary` row (0155 `section_runs`: every section's INV-3 run, in order). It is found by
  the digest of all sections.

## 4. Rules carried over

- Supreme Court judgments may be summarised in service. Their text and their summaries never enter a training set (ai-train=no, D-144).
- A user-uploaded document that is not in the corpus has no records to render from. It is untrusted, gets a separate labelled mode, and is not this task.

## 5. Slices

| Slice | What | Measured by |
|---|---|---|
| S-1 | contract (task, block kinds, schema), packet builder from a judgment id, summary-only prompt section | tests; a statute prompt's bytes unchanged |
| S-2 | checks: T0/T1 reused, the summary gate | tests including the failures each check exists to stop |
| S-3 | the renderer's header and records (court, case, date, parties, laws applied with status now, outcome, authority, later history) | tests against the database. **Built (D-291):** `summary_records()` in `nizam/domain/precedent/summary.py` |
| S-4 | Qwen4 on a dev sample of non-Supreme-Court judgments (Kaggle), graded, read by the author | verified share; claims read faithful |
| S-5 | the API route and the app view | contract tests; the screen. **Storage, worker and route built (D-293):** §3b. **App view built (D-294)** |
| S-6 | judgments over one pass: section by section, then combined | the 70 long ones. **Built (D-295):** §3c |
| then | training summaries (no Supreme Court) into the single fine-tune (D-279, D-281) | the final assembly's mix |
