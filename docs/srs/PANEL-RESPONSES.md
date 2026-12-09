<!--
Source of the panel-response document. tools/srs/build_panel.py turns it into Nizam-e-Qanoon-Panel-Responses.docx
and .pdf. Syntax as the SRS: "# " heading, "## " sub-heading, "> " the panel's words, "- " bullet, "| |" table,
**bold**, [text](https://...) link. Every figure is from the database, the code or the decision log (D-NNN).
-->

# Introduction

At Presentation I the evaluation panel raised one overall concern about validation and five questions. This document
answers each one from the system as it is built: the code, the database and the measurements recorded in the
decision log. For every question it gives the answer, the justification for the design choice, how the system caters
for it, the measured evidence, what is still open, and where it is specified in the SRS (version 2.0).

| # | Panel's question | Our answer in one line | SRS v2.0 |
|---|---|---|---|
| 0 | Can we verify that the model finds the right laws and judgments and applies them correctly, without fabricating references? | The model cannot write a reference at all; it answers only when the evidence passes a calibrated gate; every claim is checked against its source before it is shown; accuracy is measured on held-out questions | 2.5, 2.8, 4.3, 5.2, 5.4 |
| 1 | How is the credibility and authenticity of the source data verified? | Official sources only, every file recorded with its address, date and hash, text checked against an independent extractor, and a 59-criterion audit before anything is released | 4.9, 5.5 |
| 2 | Can the outputs be validated as correct? | Yes, at three levels: automatic checks before display, measurement on held-out questions, and a source the user can open for every sentence, with a stored record of every answer | 4.3, 5.2 |
| 3 | Who is the target user: common people or practising lawyers? | Both, through one grounded engine: citizens and lawyers are the primary users, and a reading mode sets the depth, never the law | 2.3 |
| 4 | What makes it better or different from international legal-AI tools for Pakistan? | Pakistani law of every territory read as at a date, Pakistan's own precedent rules, Urdu and Roman Urdu questions, and citations that cannot be invented | 1.6 |
| 5 | How often is the knowledge base updated, and how are amendments and rulings added? | A pipeline that adds a new law, amendment or judgment as a new dated version without breaking any stored citation; a daily, weekly and monthly cadence is planned for production | 4.9, docs/02 §9 |

# 0. Validation: the right law, applied correctly, with no fabricated references

> How can we verify that the model identifies the relevant laws and court decisions and correctly explains how they
> apply to a user's case? People may rely on its responses; incorrect interpretations or fabricated legal references
> could mislead users and have serious consequences.

**Answer.** We do not ask anyone to trust the language model. The design takes every step where a model is dangerous
out of its hands, and measures the steps that remain.

**Justification.** Retrieval alone does not make legal AI safe. A Stanford study of the leading commercial legal
research tools found that they still gave hallucinated answers 17 to 33 per cent of the time, counting both invented
sources and real sources that do not say what the answer claims (Magesh et al., Journal of Empirical Legal Studies,
2025; recorded in docs/PRODUCTION-READINESS-PLAN.md). So the safeguards must be structural, not a request in a prompt,
and the remaining risk must be measured.

**How the system caters for it.**

- **Finding the law is not the model's job.** Word search (BM25), meaning search (Qwen3-Embedding-8B) and a reranker
  (Qwen3-Reranker-8B) choose the provisions. They read only through one database view, operative_provision, which
  returns the text in force on the chosen date and in the chosen area. A repealed, not-yet-commenced or out-of-area
  provision cannot be returned (INV-5, FR-LIB-3, NFR-SAF-3).
- **No answer without enough evidence.** A calibrated gate decides whether the provisions found are enough. If not,
  the system abstains and shows what it searched. There is no retry at a lower threshold and no fallback to the
  model's memory (INV-2, FR-ASK-1, FR-ASK-2).
- **The model cannot invent a reference.** It returns identifiers only. Every section number, case citation and date a
  user sees is filled in from the database. A reply in which the model writes a citation, a date or a link is rejected
  whole (INV-1, FR-ASK-3).
- **Every claim is checked against the words of its source before it is shown** (FR-ASK-4):
  - T0, structure: each claim must cite an item that was retrieved and quote words that item actually contains;
  - T1, meaning: numbers, durations, amounts, negation ("shall" against "shall not"), place, and "subject to"
    qualifiers in the claim must match the source;
  - T4, register and completeness: no claim may tell the user what to do; the answer must keep its governing rule;
    a conflict between two provisions must be disclosed. A reply that fails is not shown.
- **Court decisions are cited only where they fit.** A judgment paragraph is cited only when the precedent gate finds
  that it concerns the same situation (FR-ASK-11) and only if that judgment applies a provision the answer's rule
  cites (the "applies" check, D-282). Whether a judgment binds a court follows dated rules read from Articles 189, 201
  and 203GG of the Constitution (FR-JDG-8).
- **Application to a user's facts is explained, not decided.** Answers state what the law provides, never what the
  user should do (BR-1, NFR-SAF-4). Where the answer turns on a fact the user did not give, the system lists the
  questions that fact raises (FR-ASK-10). Questions about arrest, bail, eviction, custody, deadlines or violence are
  flagged for escalation (FR-ASK-12).
- **Every answer can be replayed.** The question, filters, retrieved items with their scores, the gate's decision, the
  prompt's hash, the model version and every check result are stored (INV-3, FR-ASK-5).

**Evidence.** Measured on the project's golden sets (500 questions with known answers, split 305 for development and
195 for test; the test split is scored once):

| Measure | Result | Source |
|---|---|---|
| Search finds the right provision in its top 50 (recall@50) | .951 on test (target .90) | D-099, D-224 |
| Ranking quality of the top 10 (NDCG@10) | .775 on test (target .75) | D-101 |
| Answers the gate let through that had enough evidence (answered precision) | .941 (170 of 195 test questions passed the gate) | D-175 |
| Questions the corpus cannot answer, correctly refused | .952 | D-175 |
| Citations filled in from records, not by the model | 192 of 192 claims | D-239 |
| End-to-end answers that passed every check | 36 of 39; the writer Qwen4: 69 of 79 | D-239, D-269 |
| Judgment search: right judgment in the top 50 | .900 on test (provisional gold) | D-137 |
| Judgment paragraph chosen correctly | .769 | D-176 |
| A lawyer's review of 579 claims in the training answers | 545 faithful (94.1%); each error class was fixed in the check that let it through, and the set was not used | D-316 |

**What is still open.**

- The golden sets were written and text-checked by the team; agreement between two annotators (Cohen's kappa) is not
  yet measured, and the lawyer-labelled set that closes generation's exit gate is still being prepared.
- The gate is cautious: strict abstention precision is .74 on test against a target of .90 (D-180), so it refuses some answerable
  questions. The remedy is more annotated data, never a lower threshold.
- The remaining risk is a real source attached to a claim it does not fully support. T0 and T1 target it; a full
  entailment check (T2) is switched off because every claim-checking model tested rejected correct legal claims (best
  AUROC .856 on 164 claims; D-201).

# 1. Credibility and authenticity of the source data

> The system relies heavily on digitized data; how do you verify the credibility and authenticity of the source data
> being fed in?

**Answer.** Only official government and court sources are used. Every file is traced to where and when it was
fetched, its text is checked against an independent extractor, and no law is released until it passes 59 audit
criteria. Where the evidence is missing, the system says so instead of guessing.

**Justification.** An answer can be no better than the text behind it. A wrong or out-of-date statute served as
current is the worst failure a legal tool can make, so authenticity is enforced before release, not repaired after.

**How the system caters for it.**

- **Official sources only.** Pakistan Code for federal law, the four provincial code portals, the Islamabad, AJK and
  Gilgit-Baltistan assemblies and gazettes (Gilgit-Baltistan from archived official captures, D-046), and the websites
  of twelve courts. Law-report headnotes and editorial text (PLD, SCMR) are never stored (BR-3).
- **Every file is traceable.** Each document records its source address, fetch time and SHA-256 hash (FR-ADM-1):
  10,887 source observations, and 66 declared acquisition exceptions, each with its dated attempts and the error seen.
- **Extraction is verified.** For every comparable document, character recall and precision are at least 0.999
  against an independent extractor.
- **Scanned laws wait.** The 874 AJK and 151 Gilgit-Baltistan laws that exist only as scans are not released until
  their reading is checked against the page image (FR-ADM-5).
- **A 59-criterion audit gates every release** (FR-ADM-3): numbering in sequence, contents matched against the body,
  duplicates, cross-references, dates and status. All 59 pass (./nz audit).
- **Status and dates only from printed evidence.** A law is marked repealed only on an exact match in a held text
  (D-021); dates come only from the printed law (D-038). Where force cannot be verified, the law is presumed in force
  and labelled "Treated as in force", never shown as verified (BR-6). A law with an undated amendment (3,856 of them)
  is served only from its capture date, never for an earlier date (FR-LIB-4).
- **Court rulings do not change the law on their own.** A judgment's words striking down a provision are only a
  candidate until a lawyer verifies them (FR-JDG-9, D-161).
- **Evidence is append-only.** A correction retires the old version and adds a new one (BR-2), so every served text
  can be traced to its source. 147 exact duplicates are linked to one copy (FR-ADM-6), and every law or judgment not
  yet added is listed with the reason (the pending register, FR-ADM-7).

**What is still open.** Official portals can lag the Gazette; the scans wait for checked OCR (TBD-9).

# 2. Validating that the outputs are correct

> Is there a way to validate that the suggestions or outputs are actually correct?

**Answer.** Yes, at three levels: automatic checks before any answer is shown, measurement on held-out questions, and
verification by the user and by an auditor afterwards.

**Justification.** No single check is enough for law. Automatic checks catch errors at the moment of answering;
held-out measurement shows how often they fail; and a visible source lets the reader confirm the answer for
themselves, which the advocates we interviewed asked for (Appendix D, finding F-1).

**How the system caters for it.**

- **Before display:** the checks T0, T1 and T4 (section 0). A reply that fails is not shown, and when the writer is
  unavailable the system says so rather than answering another way (FR-ASK-9).
- **Measured offline:** 500 golden questions, including questions the corpus cannot answer, scored on a test split
  that is never used for tuning (section 0).
- **Verifiable by the user:** every sentence ends in a numbered source; one tap opens the provision's exact text as it
  stood on the date asked, with its status (FR-ASK-3). An abstention says what was searched and shows the nearest
  provisions apart from any answer (FR-ASK-2).
- **Auditable afterwards:** the stored record lets anyone replay a disputed answer exactly (FR-ASK-5).
- **Reviewed by a lawyer:** a lawyer's review of 579 claims found 545 faithful; every class of error found was fixed in
  the check that let it through (D-316). A lawyer-labelled test set is the next gate.
- **No suggestions about the user's own matter.** The system deliberately does not recommend actions (BR-1); the
  Nomosphere verdict is labelled practice, never a prediction (FR-SIM-3).

# 3. The target user

> Clarify your target user: is this assisting common people or practising lawyers?

**Answer.** Both, by design. Citizens and lawyers are the two primary user classes; law students and judges are
served by the same functions (SRS 2.3). One grounded engine serves everyone, and a reading mode (Everyday, Student,
Lawyer, Judge) changes how much detail is shown, never the law used (FR-ASK-7).

**Justification.** The same safeguards protect both groups, so building one engine keeps the correctness guarantees
identical for a citizen and an advocate. The need is on both sides: Pakistan has about 2.26 million pending cases
(Law and Justice Commission, 2024) and about 150 million mobile broadband users, while lawyers told us they need
references they can trust (Appendix D). Under the Legal Practitioners and Bar Councils Act 1973 only advocates
practise law, so the system assists and never replaces a lawyer (BR-1).

| User | What they get |
|---|---|
| Citizen | Plain answers in their own words; questions in English, Urdu or Roman Urdu; reviewed document templates with a checklist of where and how to submit; urgent matters flagged; a notice that this is information, not advice |
| Lawyer | Citations resolved directly ("section 302 PPC"); law read as at the date of the facts; judgments linked to the provisions they cite at the decision date; binding precedent ranked first; appeal history and later decisions citing a judgment |
| Law student | The library and search, and Nomosphere, the practice courtroom |
| Judge | The law as it stood on a date, and the precedent that binds the court |

# 4. Comparison with international legal-AI tools

> Compare against existing international legal-AI tools: what specifically makes yours better or different for the
> Pakistani context?

**Answer.** International tools are built for other legal systems and on proprietary reporters. Nizam-e-Qanoon is built
on Pakistan's own official law, with the territorial, temporal and constitutional rules Pakistani law needs, in the
languages Pakistanis ask in, with citations that cannot be invented.

**Justification.** The tools compared in Presentation I (Harvey, Casetext/CoCounsel, PakLawSite, Wakeel.org, general
AI chat) either do not cover Pakistani law or do not ground their answers in held sources (SRS 1.6). Even the leading
commercial legal research tools still hallucinate 17 to 33 per cent of the time (Magesh et al., 2025).

| What Pakistan needs | What Nizam-e-Qanoon does | Where |
|---|---|---|
| Law of every territory | 10,809 laws of the federation, four provinces, ICT, AJK and Gilgit-Baltistan; 64,273 judgments from 12 courts | 4.1, 4.4 |
| The right province's law | A rule is answered under its own territory's law; AJK law never falls back to federal law (D-036) | FR-ASK-6 |
| Law as it stood on a date | Every provision is versioned with its validity; an earlier date gets the earlier text, or a refusal where it is unknown | FR-LIB-3, FR-LIB-4 |
| Pakistan's precedent rules | Binding force read from Articles 189, 201 and 203GG, dated; Federal Shariat Court repugnancy (Art. 203D) served only after a lawyer verifies it | FR-JDG-8, FR-JDG-9 |
| Urdu and Roman Urdu | Questions answered as written, with no translation step; the embedder scores .956 on Urdu | FR-ASK-13, 2.8 |
| No invented citations | Citations filled in from records by construction (192 of 192); a published abstention rate | INV-1, NFR-SAF-1 |
| Citizens' everyday needs | 44 reviewed Pakistani document templates with province-specific submission steps; a practice courtroom | 4.5, 4.6 |
| Control of the models | Open-weight models served by the team (on Kaggle GPUs in testing, on hosting the team chooses in production, TBD-2); no commercial AI service receives users' questions | 2.8 |

**Where international tools are ahead, honestly.** They have far larger teams, editorial citators (KeyCite,
Shepard's) and lawyer-written evaluation sets, and they are moving to multi-step research agents (recorded in
docs/PRODUCTION-READINESS-PLAN.md). Our figures are measured on our own test set and are not directly comparable to
theirs.

# 5. Updating the knowledge base

> How often will the knowledge base be updated, and what is the process for incorporating new amendments or court
> rulings as law changes?

**Answer.** The process is built and has been run repeatedly: a new law, amendment or judgment is added as a new dated
version, without overwriting the old one or breaking any stored citation. Today each update is started by the team;
the production schedule is planned as daily, weekly and monthly jobs (docs/02 §9) and starts once production hosting
is chosen (TBD-2).

**Justification.** Law changes constantly, and a question about last year must still get last year's law. So an
amendment never edits text in place: it closes the old version's validity and opens a new one, and the database
refuses two versions that overlap in time.

**The process for a new amendment or law.**

- The source is fetched; a file with a known hash changes nothing, a new one is recorded with its address, time and
  hash.
- The text is extracted and segmented into provisions; recorders read status, commencement and repeal from the printed
  text.
- Each changed provision gets a new version with its own validity dates; the previous version keeps its dates, so past
  dates still get the old text.
- The 59-criterion audit runs; a failing law is held for repair, a passing one is released. A release may raise the
  number of laws served, never lower it (D-017).
- The new text is embedded on the GPU host, and the answer and search caches change their key with the corpus, so no
  answer made before the change is served after it (D-341).

**The process for a new court ruling.** Each court has its own crawler. A new judgment is parsed into paragraphs,
names the law requires are withheld, and its statute citations are linked to the provisions as they stood on its
decision date. Its appeal chain and the decisions it treats are updated. Words striking down a provision go to a
lawyer before they change what is served (D-161). The pending register is regenerated.

**Planned cadence for production (docs/02 §9).**

| Job | How often | What it covers |
|---|---|---|
| Legislature and Gazette watch | Daily | New Acts, ordinances, rules, SROs and commencement notices |
| Superior-court watch | Daily | New judgments and corrected opinions |
| Code-portal reconciliation | Weekly | New or changed consolidated statutes and rules in every territory |
| Completeness reconciliation | Monthly | Numbering gaps, duplicates, unresolved citations, stale sources |

**Track record.** The corpus grew from 4,084 released laws in September to 10,342 on 17 November and 10,809 now; a
portal recrawl on 13 and 14 November added newly published laws; the 25th to 27th Constitutional Amendments were added
on 18 November; and 64,273 judgments were added between 22 and 28 November, each linked at its decision date.

# Where to verify

Every document named here is in the project's shared folder, readable by anyone with the link:
[SRS v2.0 references](https://drive.google.com/drive/folders/1nAxzJliTjH42Rc6JtY3hEAN3UnZ7QEmC). The decision log
([D-001 to D-343](https://docs.google.com/document/d/1aEAuLnmfI72I7cEhfP-_dSolpirE8Zbn93Fxv0XHHGw/view)) holds every
measurement quoted above, and the [models evaluated](https://docs.google.com/document/d/1qBaaLw5rn855AMvr-Q9mud1gl0HN3VgWRKjdZdjqCM4/view)
document holds every model result.
