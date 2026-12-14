# The answer layer: what is built, what is missing, and the plan (D-353)

Written 14 Dec 2026 for the owner and the team. Status words: *built* (in the served code), *built, not served*
(code and measurements exist, the live route does not use it), *proposed* (not built). Each slice below follows
CLAUDE.md: one at a time, finished, tested and measured before the next.

The owner's rulings this plan follows:

- **No adversarial check (D-353).** The strict tier T3, a second model call that tries to refute a claim (docs/05 §5,
  G3; ANSWER-COMPOSITION stage 6), is dropped. Nothing below depends on it.
- **The writer is Qwen4-35B-A3B with the shipped adapter (D-346).** Retrieval runs only on the 8B GPU models (D-338).
- **Production hosting is out of scope here.**

---

## 1. What a reader sees today, and why it falls short

A served answer (`POST /v1/answers`, D-334) is plain prose, grouped by block, with a number after each claim and a
"Sources" list at the end: `Code of Criminal Procedure, 1898, s. 265K: <heading>`.

| What the reader should see | Today | Why |
|---|---|---|
| The law's name, the section **and its Chapter or Part** | Law and section only | Retrieval works out each unit's Parts and Chapters (`assembly.py`, `Evidence.divisions`), but `packet.from_grounding` drops them. Neither the writer nor the citation sees "Chapter XXII-A". This is also the open D-349 question (S6-P06 denied a Court of Session's power to acquit). |
| **How courts have read the law**: the case, the court, the judges, the date, what happened, what the court held, what it relied on | **Never in a live answer** | `/v1/answers` builds its packet from the law results alone (`from_grounding(ctx)`, no judgment items). Everything else exists: the precedent context (S1, D-173), the situation gate (D-284), judgment packet items with facts and holding (D-280, D-285), the `interpretation` block, the applies check (D-282), and 211 law + judgment training examples in the shipped adapter (D-300). It was measured and trained, never connected to the route. |
| Citations **inside the sentence**, as general assistants write them ("Under section 265K of the Code…") | A bracketed number after the claim | INV-1: the writer may not write a section number, so the names come only from the records. They can be placed in the sentence by the renderer (§3, A4). |
| The quoted words highlighted when a source is opened | The whole provision opens, nothing marked | The app pushes `/provision/<id>` without the span. |
| An answer in seconds | 61–73 s | Reranker ~15 s, writer ~40–55 s on Kaggle T4s (D-283). |

## 2. What specialised legal assistants have, against what we have

From PRODUCTION-READINESS-PLAN §1 (sourced there; vendor descriptions are the vendors' own) and the docs/05, docs/13
designs. "Ours" is as built today.

| Capability | The field | Ours | Plan item |
|---|---|---|---|
| Citations that exist and are rendered from records | Lexis+ AI, Westlaw, CoCounsel resolve citations against their citators | **Built**: INV-1, the renderer, T0 | — |
| A check that the source supports the claim | Shepard's Verify checks status, quotations and support | **Built** in part: quotes located, T1 (numbers, modality, negation, place), applies check. T2 (meaning) is off | D2 |
| Case law used to explain the statute | All of them, with the case named, court, date | **Built, not served** | B1–B3 |
| Case citation card: parties, number, court, judges, date, outcome, reporter citation | Standard | Records hold every field (`judgment`: `parties_display`, `case_no_printed`, `bench_printed`, `disposition`, `neutral_citation`; `reporter_citation`; `judgment_recorded_outcome`; `judgment_statute_reference`; `judgment_case_reference`). The answer shows "court, case, decided, para" only | A2, A3 |
| Treatment flags (overruled, followed) | Shepard's / KeyCite | Verified-only treatments are recorded (D-159, D-160); never a whole-case badge (docs/06 §5.1) | A2 |
| Inline citations in the prose, with a tap to the source | General assistants and the legal ones | Numbered markers | A4 |
| Highlighted quotation in the source | Standard | No | A6 |
| Follow-up questions in one conversation | Standard | Each question stands alone; "It depends on" questions are shown but not answerable | C1 |
| Progress while it works; fast answers | Standard | One wait of about a minute | C2, E1–E3 |
| A research trail: what was searched, what was found, what was left out | CoCounsel research logs | The INV-3 record holds it; not shown | C3 |
| Status of each source (in force, amended, repealed; judgment on an earlier text) | Standard | Status is in the records and the reader; not on the answer's sources | C4 |
| Deadline first (limitation) | Some | No limitation service in L5 yet (docs/06) | C5 |
| Multi-step research: follow the provision the evidence refers to | Harvey's agentic research; IRCoT | One retrieval; 22 of 35 citation refusals were references outside the packet (D-228) | C6 |
| Precedent questions answered directly ("what have courts held on…", "PLD 2016 SC 1") | Standard | Precedent search and summaries exist (`/v1/precedent/*`, D-288); no grounded answer | B3 |
| Verified answers cached and served offline | — | Exact-repeat cache only (D-336); no stored-answer tier | E2, E3 |
| Lawyer-measured accuracy | CoCounsel against lawyer "ideal responses" | Only our own checks; no oracle set | P1 |

## 3. The target answer

One question, one answer, in this order (docs/13 answer anatomy; ANSWER-COMPOSITION stage 5). Everything in *italics*
is rendered from records; the rest is the writer's words, checked.

> **Short answer.** A Court of Session may acquit the accused before the defence is called, if it finds no evidence
> that the accused committed the offence. [1]
>
> **The law.** Under *section 265K of the Code of Criminal Procedure, 1898 (Chapter XXII-A, Trial before High Courts
> and Courts of Session)*, the court may acquit at any stage if it considers there is no probability of the accused
> being convicted. [1]
>
> **How courts have read it.** In *Muhammad A. v. The State, Criminal Appeal No. 123 of 2019, Lahore High Court
> (Justice X and Justice Y), decided 12 Mar 2021*, the accused had applied for acquittal after the prosecution's
> first witness. [2] The court held that the power may be used before all the evidence is recorded. [3] *The court
> relied on: CrPC s. 265K, s. 249A; PLD 2016 SC 1. Binding on courts in Punjab; persuasive elsewhere.*
>
> **Exceptions and conditions.** …  **It depends on.** Has the prosecution closed its evidence?
>
> **Sources.** [1] *Code of Criminal Procedure, 1898, s. 265K · Chapter XXII-A · in force at 14 Dec 2026* ·
> [2][3] *Lahore High Court, Crl. A. 123/2019, decided 12 Mar 2021, paras 2, 14 · PLD 2021 Lah 45*

(The case, judges and citation above are placeholders that show the form, not records.)

What makes it safe: the writer emits handles only; every name, number, date, judge, outcome and authority word above
is read from the database at the answer's date (INV-1, INV-5); a judgment appears only if it passed the precedent
gates and reads a provision the answer's rule cites (D-282); withheld names stay withheld (D-131); a judgment with a
verified adverse treatment never enters (D-159).

## 4. The plan

### Part A: show the law and the cases fully (no change to the writer's training)

| # | Slice | What is built | Measured by / done when |
|---|---|---|---|
| **A1** | **Chapter and Part in every provision** (closes the D-349 open question) | `from_grounding` carries `Evidence.divisions` into the packet item (a fact the writer sees in the item's head line) and into the rendered citation: `Code of Criminal Procedure, 1898, s. 265K (Chapter XXII-A, Trial before …)`. API `citations[h].divisions`; app source row. | Unit tests; golden dev regraded on Kaggle (one GPU retrieval + one writer run): S6-P06 answered, verified count not lower than 248 (paired). The statute prompt changes, so this is measured, not assumed |
| **A2** | **The judgment card, from records** | A renderer for judgment citations: parties as displayed (withheld names respected), case number as printed, court, bench as printed, decision date (or "not printed", D-124), disposition, neutral citation, reporter citations held for it, paragraph number(s), the authority finding for the reader's forum, verified later history (`judgment_recorded_outcome`, lineage), and "decided on an earlier text of s. X" (D-285). API `citations[h].judgment`; app card and judgment sheet. | First a coverage count per field over released judgments (a field shown only where held). Tests for withheld names, undated judgments, missing bench. Done when every field on the card traces to a column |
| **A3** | **"The court relied on"** | Under each judgment: the provisions it cites (`judgment_statute_reference`, resolved, at its decision date) and the cases it cites (`judgment_case_reference`, resolved to a held judgment or a reporter citation). Rendered, never written by the model. | Tests; read 20 cards against the judgment text |
| **A4** | **Citations inside the sentence** | **A4a (no model change):** the renderer opens each rule claim with its source's prose form ("Under section 265K of the Code of Criminal Procedure, 1898, …") and each judgment claim with the case ("In *X v. Y* (Lahore High Court, 12 Mar 2021), …") when the claim cites one source; otherwise markers as now. **A4b (with the next fine-tune, D1):** the writer places reference tokens `{E3}` in the sentence; T0 allows a token only for a handle the claim cites; the renderer replaces it with the prose form. | A4a: read 50 dev answers for grammar; verified counts unchanged (display only). A4b: dev regrade after the training round; verified not lower |
| **A5** | **The answer's layout** | App: short answer, the law, how courts read it, exceptions, it depends on, sources; deadline block first when C5 exists. Block kinds already exist; this is grouping and headings. | `client-reviewer`; emulator screenshots, English and Urdu |
| **A6** | **Highlighted quotation** | The source tap opens the provision or paragraph scrolled to the quoted span, highlighted (docs/13 provenance sheet, two taps). | Widget test; emulator |

### Part B: judgments in live answers

| # | Slice | What is built | Measured by / done when |
|---|---|---|---|
| **B1** | **Wire the precedent context into `/v1/answers`** | L6 orchestrates (ANSWER-COMPOSITION §9.3): after `retrieve()` passes, `context_for(question, as_of, forum, gate=False, **seed_from(law))`, the situation gate (D-284: the judgment cites a unit of the law context and the writer labels it same situation; at most 5 candidates), then `packet_items` into `from_grounding(ctx, extra_items, precedent_coverage)`. A precedent abstention is not an answer abstention: the answer carries the coverage line ("the library holds … courts, years"). The precedent decisions go into the INV-3 record. Cache key gains the precedent profile. | Golden dev end to end on Kaggle: share of answers carrying a judgment (P2: 27% of law contexts), verified answers not lower than 248, applies rejections counted, judgment claims read by hand (50), added time per answer |
| **B2** | **Make the writer use the judgments it is given** | P2 measured the base writer dropping them in about half the packets (D-285, D-300). First measure the shipped adapter (it trained on 211 law + judgment examples). If use is still low: the j2 instruction tightened, then the next fine-tune round (D1). | Of answers whose packet holds a judgment, the share keeping a rendered judgment claim |
| **B3** | **Precedent questions answered directly** | Route (ANSWER-COMPOSITION stage 1): "what have courts held on …", a case number, a reporter citation → precedent search + the precedent gate (D-174) → an answer whose blocks are `interpretation` claims, each judgment on its card (A2), its holding from the paragraph, and the stored summary (D-288) linked. | Precedent dev v2 (89 cases): gated precision ≥ .90; answers verified; read 30 |
| **B4** | **Conflicting judgments** | Two judgments of equal authority disagreeing make a `conflict` block showing both; the answer never chooses (ANSWER-COMPOSITION §10, a legal rule not yet encoded). | Tests with a constructed pair; any dev case found |

### Part C: what the field's assistants have and we lack

| # | Slice | What is built | Done when |
|---|---|---|---|
| **C1** | **Follow-ups in a conversation** | A thread: the next question carries the earlier scope (area, date) and any "It depends on" fact the reader answered, as text added to the query; each turn re-retrieves and passes its own gate (INV-2). The "It depends on" questions become answerable chips. Anonymous mode keeps the thread in memory only (docs/11). | Dev pairs of question + follow-up (a new small set, 30); no turn answers without its own passing gate |
| **C2** | **Progress, not one long wait** | The found law (titles, sections, chapters) is shown at once from the search result; the explanation appears when verified. Unverified text is never streamed (T0 checks the whole reply). | Emulator; time to first useful screen under 5 s on the Kaggle path |
| **C3** | **"How this was found"** | A sheet from the INV-3 record: area and date searched, laws and judgments considered, the gate's decision, what was left out and why (coverage). | Every field from the record; no query text stored in anonymous mode |
| **C4** | **Status on every source** | In force at the date, amended on (date), repealed (never cited), judgment on an earlier text; the record's own status (INV-5). | Tests on a repealed and an amended unit |
| **C5** | **Deadline first** | A limitation service in L5 (docs/06) reading the Limitation Act 1908 schedule (repaired, D-185/D-186) and the special laws' periods; a deadline block above the answer where one applies (docs/13). A separate L5 slice, after A–B. | Its own golden cases (limitation questions in sets 1–10) |
| **C6** | **Follow what the evidence refers to** | Bounded second pass in the orchestrator, not a model tool (D-187): units the passed provisions refer to ("as provided in section 12") are fetched through the citation path and added to the packet. | Dev: citation refusals of the D-228 kind fall; verified not lower |

### Part D: checking and training, without an adversarial check

| # | Slice | What | Done when |
|---|---|---|---|
| **D1** | **Second fine-tune round** | Targets measured mistakes: quotes not word for word, dropped judgment claims (B2), advice questions answered (S9-X02), reference tokens (A4b). The refused claims become negatives; rejection sampling as D-286. Only after A1, B1, A4b's prompt are fixed, so the training prompts match the served ones. | Dev against the current adapter (paired), then golden test once (D-347 practice) |
| **D2** | **Meaning check where words are not enough** | T2 (or the writer as a support labeller, as the situation gate did) on negation, "only" and judgment-holding claims only, measured for precision on dev before use. Not a refuting judge (D-353). | Precision ≥ .95 on the claims it would refuse; otherwise not adopted |

### Part E: speed and cost (docs/05 G4, without T3)

| # | Slice | What | Done when |
|---|---|---|---|
| **E1** | **Writer time** | Prefix cache on the policy and schema, shorter output keys, KV cache q8_0, the judgment-labelling calls in parallel slots (PRODUCTION-READINESS §3 T1–T4). | Seconds per answer on the same dev prompts; verified unchanged |
| **E2** | **Provision explainers** | Batch-written once per provision, verified by the same checks, stored with their dependencies; served instantly in the reader and as an answer's first screen. | Precision of a read sample ≥ .95; invalidated when a provision changes |
| **E3** | **Stored verified answers and the offline tier** | `stored_answer` (verifier score floor, docs/03), keyed on intent, area and date; dropped in the same transaction when a cited provision or judgment changes; shipped in the signed pack (docs/08). | Stale served = 0 by audit criterion; cache precision ≥ .95 |

### People (in parallel; only the team can do these)

| # | What | Unblocks |
|---|---|---|
| **P1** | Annotate the golden review sheets; measure κ; build the lawyer-labelled oracle set (100 dev, 100 test answers, each claim marked correct / misgrounded / incomplete / wrong) | G2's exit gate; any defensible accuracy figure |
| **P2** | Two-person review of the situation gate's labelled pairs (D-284), then golden test once | The situation gate stops being provisional |
| **P3** | The combined golden stratum: 50 law questions whose gold names both the provisions and the judgment paragraphs (ANSWER-COMPOSITION S3) | B1 and B3 measured against gold, not only by our checks |

## 5. Order

1. **A1**: Chapter and Part. Small, closes an open question, and changes the prompt, so it lands before anything is
   measured on top of it.
2. **B1**: judgments in live answers, with **B2** measured in the same run.
3. **A2 + A3**: the judgment card and "relied on".
4. **A5 + A6 + A4a + C4**: the app's answer, the highlighted quote, inline sources, status. (One client slice each.)
5. **C2, E1**: progress and writer time.
6. **B3, B4**: precedent questions answered; conflicts shown.
7. **C1, C3**: follow-ups and the research trail.
8. **D1** (with A4b), then **D2** if needed.
9. **E2, E3**: explainers, stored answers, offline tier.
10. **C5, C6**: the limitation service and the second pass, each its own L5/L3 slice.

P1–P3 run alongside from now. Each GPU measurement uses the Kaggle sessions under the queue rules (push once and
watch; copies on several accounts allowed, keep whichever starts first).

## 6. As built (updated as each slice lands)

| Slice | State | Entry |
|---|---|---|
| A1 Chapter and Part | Built: packet, prompt ("In:" under the head line), citation, API, app source row. Only divisions whose record has a heading are shown (36% of Part and Chapter records have none; CrPC has no Chapter XXII-A node, an L1 repair left open). Golden dev, paired on the same 268 packets: 249 verified with the lines, 244 without (13 against 8 discordant, p 0.38); kept | D-354, D-363 |
| B1 judgments in live answers | Built: `precedent_for` (context, situation gate on the base writer, packet items), INV-3 record, precedent note and coverage; `NIZAM_ANSWER_PRECEDENT=off`. Golden dev with B2 measured on Kaggle | D-355 |
| A2 + A3 judgment card, relied on | Built: `JudgmentRead.cards`, records only; coverage per field measured (outcome 76%, parties 38%, reporter 19%, bench 11%) | D-356 |
| A4a, A5, A6, C4 | Built in the app: law named in the sentence, judgments under their case, quoted words highlighted in the reader, every source's recorded standing | D-357 |
| C2 progress | Built: `/v1/answers/stream` (scope, found, precedent, answer); the chat's second search removed | D-358 |
| E1 writer time | Next, measured on Kaggle | — |
| B3 precedent questions | Built: the route (case number, "judgments on", the source veto), the precedent gate, judgments-only packets (pj1), T4 short answer + interpretation; routes 34 of 34 case and provision questions and no answerable law question | D-359 |
| B4 conflicting judgments | Built: recorded treatments between an answer's judgments; negative ones only once verified, shown never resolved. No negative or verified treatment is recorded yet | D-360 |
| C1 follow-ups | Built: `follow_up` (earlier question, facts given; never the earlier answer), each turn behind its own gate; the app's Follow up and fact chips | D-361 |
| C3 how this was found | Built: `trail` on every reply from the record's objects; the app's sheet | D-362 |
