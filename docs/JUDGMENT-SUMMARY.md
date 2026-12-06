# Judgment summaries (proposed, D-288)

6 December 2026. Written for the team. It designs the writer's second task: a grounded summary of one released judgment. The owner set the order (D-279): after precedent answers, built end to end, and trained in the same single fine-tune.

**Status: proposed.** Slices S-1 to S-6 below are built one at a time; each slice's measurement is recorded in the decision log.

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

## 4. Rules carried over

- Supreme Court judgments may be summarised in service. Their text and their summaries never enter a training set (ai-train=no, D-144).
- A user-uploaded document that is not in the corpus has no records to render from. It is untrusted, gets a separate labelled mode, and is not this task.

## 5. Slices

| Slice | What | Measured by |
|---|---|---|
| S-1 | contract (task, block kinds, schema), packet builder from a judgment id, summary-only prompt section | tests; a statute prompt's bytes unchanged |
| S-2 | checks: T0/T1 reused, the summary gate | tests including the failures each check exists to stop |
| S-3 | the renderer's header and records (court, case, date, parties, laws applied with status now, outcome, authority, later history) | tests against the database |
| S-4 | Qwen4 on a dev sample of non-Supreme-Court judgments (Kaggle), graded, read by the author | verified share; claims read faithful |
| S-5 | the API route and the app view | contract tests; the screen |
| S-6 | judgments over one pass: section by section, then combined | the 70 long ones |
| then | training summaries (no Supreme Court) into the single fine-tune (D-279, D-281) | the final assembly's mix |
