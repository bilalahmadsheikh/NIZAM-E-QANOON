# Nizam-e-Qanoon

Pakistan's first intelligent legal infrastructure — a bilingual, offline-capable platform over the
statutory corpus and judicial precedent of the federation and four provinces, and (owner decision,
14 Nov 2026) Islamabad Capital Territory, Azad Jammu & Kashmir and Gilgit-Baltistan — docs/02 §2.2
already listed the AJK and GB assemblies as P1 sources. Final Year Project, GIKI FCSE, four developers.

**Where things stand (2 Jan 2027).** Each layer as built; the full history, with every figure, is in
`docs/DECISION-LOG.md` (D-001 to D-498) and the live counts in `docs/DATABASE-STATE.md`.

- **L1 corpus — done.** 10,809 laws released, none held (federal, the four provinces, ICT, AJK, GB), each served as at a
  date and in a territory through `operative_provision`; 64,273 judgments from 12 courts, case records, paragraphs,
  statute citations linked at the decision date (329,628 of 437,377 resolved), appeal chains, treatments, withheld names
  (D-116–D-166). Scans (874 AJK, 151 GB) wait for OCR by owner rule; everything not held is in `docs/PENDING-REGISTER.md`
  and `docs/SOURCES-NOT-HELD-2026-11-26.md`. `./nz audit`: 61 criteria.
- **L2 storage — done.** PostgreSQL 17, migrations 0000–0164, chunks as offsets, BM25 (pg_search), two dense spaces
  (bge-m3 `bit(1024)`, Qwen3-Embedding-8B `bit(4096)`), link tables, the INV-3 generation record (0151–0152).
- **L3 retrieval — closed for the statute book** (`docs/RETRIEVAL-STATE-2026-11-21.md`): `retrieve() ->
  GroundingContext | Abstention`, citation fast path, fusion, rerank, calibrated gate, assembly; precedent search with a
  binding vote and the 8B paragraph chooser. **Serving (owner, D-338): the 8B GPU encoder and reranker only, from a
  Kaggle session; the laptop's CPU models are never used unless the owner asks** (`NIZAM_CPU_MODELS=off`). With no area
  chosen the province veto steps aside and the answer covers every area found (D-337); the threshold never moves (INV-2).
- **L4 generation — G0–G2 built** (D-190–D-202): sealed packet, one contract, prompt compiler, T0/T1/T4 (T2 optional),
  database renderer, INV-3 record, OpenAI-compatible adapter. The writer is **Qwen4-35B-A3B** (D-278), served 4-bit by
  llama.cpp on Kaggle 2×T4 (D-333). Its LoRA fine-tune on assembly-6 (3,153 examples, D-319) **finished all 198 steps on 11 Dec**
  (D-344): held-out loss 0.0564. **Shipped for grounded answers on 12 Dec (owner, D-346):** against the base, both
  4-bit on one server, golden dev verified answers rose 195 → 209 of 268, and held-out laws were unchanged (50 → 49 of
  62). Golden test, run once for reporting (D-347), went the other way, 135 → 126 of 175 (p 0.21): over both
  golden splits base and tuned are level (330 against 335 of 443). T1/2 (D-349) then fixed eight checks that
  refused faithful claims, and D-350 disclosed "subject to"/"notwithstanding" links from the record and fixed four
  more. D-351 shipped policy/10 (the writer's mistakes named, "only if" as T1 reads it) and T1/3: 247 of 268 on
  golden dev, level with policy/8 (p 0.46); golden test, policy/8's replies re-graded, 145 of 175. D-352's T1/4
  (no negation from a definitions formula or a footnote number; the reader's own measure beside the law's): 248 of
  268 on golden dev; 144 of 175 on test, its two ITO 1979 answers now refused because that law is recorded repealed.
  The live session holds the adapter unapplied (`nizam-writer-lora` dataset, sha256-checked); the writer pins it and
  turns it on per request (`nizam/generation/writer_adapter.py`, `NIZAM_WRITER_LORA=off` for the base). The
  courtroom and judgment summaries stay on the base (`docs/FINETUNE-QWEN4.md` §7h).
  **The answer layer (D-353–D-381, `docs/ANSWER-LAYER-PLAN.md`):** no adversarial check (owner); judgments join live
  answers through the situation gate (D-355, measured free D-372); Chapter/Part lines (D-354, D-363); follow-ups each
  behind their own gate (D-361); "How this was found" and every answer's time in the INV-3 record (D-362, D-366);
  answers in Urdu checked against their English (D-367, D-377, D-378); a case named by number answered from that
  judgment (D-374); a several-question text searched one question at a time, on by default (D-376, D-380, D-382: both parts
  covered 29 → 40 of 48 on the tuned writer). No gate threshold moved (D-371). No fallback while a GPU model is down: the reply says the
  models are down (owner, D-364); the Judgments tab's own search too, which had used the laptop's encoder (D-416). Stored and offline answers are planned only (D-370). Judgment parser /18 (D-381). Judgment search
  runs beside law search on a second reranker copy, four writer slots (D-388: median answer 136 → 107 s, nothing shown changed). The
  encoder has its own GPU stream (D-389); the writer's prompt cache, turned off in D-389, saved nothing live and is back at the
  server's default; the judge keeps it (D-390). The judge's labels are remembered per exact input, so a question shows the same judgments every time,
  and an encoder or reranker request that stalls is sent once more (D-391). A larger writer batch and an early judge were measured and not adopted: no gain, and a
  larger batch changed the text; an answer still takes ~110 s median (D-392). Speculative decoding, no-mmap and the embeddings on the
  GPUs were measured and rejected (D-394; its draft models are separate files, tried since: D-452); so was the CUDA VMM memory pool (D-396). The writer's server now reads its per-layer token embeddings into RAM at start rather than from disk on first use: reading 1.9× faster, text byte-identical (D-397). While an answer is made, the app lists each finished step with its time and the step at work (D-398); the writer now streams for progress only: how far it has read, points and words drafted, the sections it is citing, never its text (D-399: text byte-identical 12 of 12, ~0.5 s). Writer experts on the CPU were measured and rejected (D-400). A judgment claim that fails T0 is withheld and the law answer
  stands, the reader told and the record kept (owner, D-395: dev 74 → 78 of 82).
  An English answer is then written once more for the reader (D-423, `nizam/generation/reply.py`): a short answer, plain
  sections, what the law allows next and one question; every sentence checked by rules, the verified claims kept behind
  it and shown wherever a sentence fails.
  The answer states the rule itself, never Yes or No, and shows from the records the law's lists whole, what each cited
  law applies to, how an application is heard and the other laws on the subject, each a link into the app's reader (D-424,
  `nizam/retrieval/law_frame.py`). Measured live on one L40S: 41.3 GiB of GPU memory and 22.3 GiB of RAM with eight people
  asking at once (median 131 s; 69 s with four).
- **L5 services:** precedent context, situation and precedent gates, judgment summaries; the document factory (D-320–
  D-322); Nomosphere, the courtroom simulation (D-323–D-332, `simulation/`, `unity/`). Its own adapter (D-401): the
  lawyer's hearing set (owner: may train, stays private) plus 84 High Court criminal-appeal turns, built as the live
  bench turn (`tools/finetune/court/`, `court-2`: 2,697 train). First run on a Colab A100 40 GB, 21 Dec (D-402):
  424 judge turns in 53 steps (16.4 s an example, mostly a fixed cost per example, so the rest did not fit);
  held-out loss 3.46 → 2.54 against the base, every task lower. Second phase on Modal, batched (D-403: batching
  proved equivalent, no gradient crosses rows): the other 2,273 judge and counsel turns in 77 min, 1.56 s an example,
  ~$4.68; held-out 2.54 → 2.45, no task worse (`court-2p`, private; `tools/modal/`).
  Compared on Kaggle (D-404) it fails: 40 of 113 bench turns would fail live against the base's 20, 39 of them
  repetition loops learnt from the hearing transcripts' speech; `NQ_COURT_ADAPTER` stays off. D-404 also found every
  request naming no adapter got all of them at 1.0 (the courtroom ran on the writer's since D-346); the proxy now names each.
  DRY ends the loops but not the fragments (D-405: 3 live failures against 20, yet the base is the better judge read by
  hand); courtroom fine-tuning is paused. Whole case-diary hearings benchmarked as served (D-406, 30 hearings, three
  languages): Urdu hearings were always lost; four fixes (English renderings for assessment, the bench answering in
  checked Urdu, narrow marker repair, outside authorities masked) take failed turns 4 → 0, outside authorities named
  13 → 1, verdicts differing by language 10 → 0 cases, Urdu replies in Urdu 0 → 38 of 50. The verdict and the recap
  follow counsel into Urdu too, built and checked in English, then translated (D-407: recaps 10 of 10, verdict pieces 60 of 65). Unity now draws that Urdu (it could not: TextMeshPro neither joins the letters nor reads right
  to left), shaped by `UrduText` and checked outside the editor, 60 of 60 fixed labels as the offline tool made them (D-408).
  The witness is examined as the Qanun-e-Shahadat Order sets it, with objections ruled live from Articles 71, 133–138, 148
  and 161 read from the corpus (D-409, `simulation/EXAMINATION-AND-OBJECTIONS.md`). The courtroom then became a live
  game (D-410): an action rail, a camera director, counsel who move, and a hearing report. Every part now has its own
  offline voice: South Asian English speakers, and Piper's Urdu voices for Urdu lines (D-411). The built player is
  driven by files (`unity/Tools/nq_play.py`), with no editor needed. A narrator now tells the case before court sits;
  the witness answers from her own fixed account of facts, and the hearing ends in a judgment (acquittal, life or
  death) that turns on what the examination drew out and the lines argued in closing, its law and authorities
  rendered from their records (D-412). The objection window is 6 s, and the player can set it from 3 to 30 s or no
  limit. The interface follows docs/12's dark room: Spectral for what the court says, Karla for the controls, a sheen
  and a brass focus rim on every control, springs on press (D-413). The trial now follows the Code from the charge and
  plea (ss.265-D, 265-E) through the accused's examination under s.342 to the summing up (s.265-G); the law it cites is
  read whole from the corpus; the judgment credits only what the defence drew out; the trial has its own case file;
  the prologue plays over a drone; the characters' generated face normals, read as smudges, are flattened (D-414). The English parts now speak in Kokoro's
  voices (UTMOS 4.4–4.5 against 3.35 for the voices they replace), a line said sentence by sentence while the next is
  made; the case file's own lines are made at start-up and kept, so the story and the charge never wait; section
  numbers and years are read as counsel say them (D-415).
  **Since 28 Dec** (`simulation/LIVE-TRIAL.md`, `docs/COURT-VOICES.md`): objections are always on screen and the court never
  stops for them; the player is defence counsel, State counsel or the Judge, over a short, medium or long hearing with up to
  five witnesses; the text of a law named in court opens at the right; hints are read from the records (D-429). The room has
  procedural surfaces, softbox and practical lights, air, water and steam, in linear colour (D-430). Counsel speaks at any
  moment, Urdu read on a GPU session by whisper-large-v3-turbo, served in 8 bits (D-431, D-438, D-442), Urdu questions understood without a model (D-433). The court is bilingual
  by default, full Urdu or English by choice (D-435). It is played by touch on a phone (D-439).
  A typed question is now answered aloud in 6 to 10 s, not 35 to 44 (D-454): the player is heard at once, the court's steps run
  together, and the live voices are made on the speech session's GPU (`speechpush`, `KG_SPEECH_ACCOUNT`).
- **L6 API:** law library, `/v1/search`, `/v1/citations/resolve`, `/v1/answers` and `/v1/answers/stream` (D-334, D-358; judgments join through the situation gate, D-355; Chapter names and judgment cards from records, D-354, D-356; with an answer and search cache,
  D-336), `/v1/precedent/*`, `/v1/documents/*`.
- **L7 app (Flutter, `apps/mobile`):** Discover (Ask Nizam chat, Nomosphere intro, Constitution, documents), Library,
  Judgments, Simulation, Documents; header search over the combined retrieval; answers in plain prose with numbered
  sources; an area filter remembered on the device (D-336, D-337). Four readers, each with their own view and prompt (D-432); an answer outlives its page, can
  be stopped, asked again and shared (D-436); a question can be asked aloud and is checked before it is sent (D-437).
- **Running it live:** `tools/kaggle/nq_live.sh` (push the Qwen4 and GPU-retrieval sessions; two per account allowed)
  and `tools/kaggle/nq_connect.sh` (relays past an unreachable Cloudflare edge, API and courtroom restarted on them,
  D-335). The app is built with `API_BASE_URL=http://<WSL-IP>:8080` and `NOMOSPHERE_BASE_URL=http://<WSL-IP>:8100`.
- **Open:** golden-set review sheets and κ not yet annotated; G2's exit gate waits for the lawyer-labelled oracle set;
  CPU-only hosting has no gate that answers enough (owner rule above); production hosting not chosen.
- **AMD (D-443, `tools/amd/README.md`):** the same model server for one MI300X, beside the NVIDIA one; not yet run on an AMD card.
- **Read live, 31 Dec (D-445):** a ruling about a shop no longer answers about a house, "bail before arrest" finds s.498, no reply line is cut.
  An inheritance answer now says first that the Succession Act's shares do not cover a Muslim's property (D-447); two faithful
  wordings the claim checks refused now pass (D-448).
  An Urdu fine-tune of the speech model looks better and waits for a test on real voices (D-446).
- **T4 speed (D-444, D-449–D-451):** the reranker reads its 50 sections in five runs, the shared opening once (10.1 s a call against 17.9 s; no
  golden-dev decision moved); a writer session starts from a kept llama-server in about 7 minutes, not 45. The writer's own settings gave no gain; a draft model does
  (D-452: 69 tokens a second written against 41, golden dev 250 against 249), on by default since it was timed live: whole answers 104 → 75 s, D-456; `NQ_WRITER_DRAFT=0` turns it off).
- **Tested as a reader and as a lawyer, 2 Jan (D-455):** typed law names and "Order VII Rule 11 CPC" are found; a refused FIR finds CrPC s.22-A(6); a
  declined question is offered to the judgment search; the Police Act 1861 is no longer current law in the provinces.
- **Three faults closed, 2 Jan:** one faulty statement is left out alone and no longer refuses the whole answer (D-457: golden dev 249 → 252 of 268); a
  question in Urdu or Roman Urdu is also searched in English through its own gate (D-458: 20 of 20 on dev Roman Urdu, and fewer wrong passes);
  footnotes, decimal rates and numbers inside sentences no longer open sections, 62 laws (D-459; unchanged passages keep their vectors, D-461).
- **The product seen from its readers (D-462–D-469):** built from `docs/DEMAND-RESEARCH.md`. A paper asked for in the chat is filled from what the person writes
  and ends as Word or PDF (`/v1/documents/assist`); 18 new papers, **drafts until a person approves them** (`tools/papers/`); starting points for each
  reader; every page read on a phone; request limits and a hearing that belongs to its player. The courtroom has three trials (murder, narcotics, online blackmail: D-466, D-492), and a case is a folder
  of data (`simulation/legal/cases/<case>/`); all three play in the built player, the third without recorded voices yet (D-498).
  The time there is to file is found and its last day counted from the law's own words (`nizam/domain/limitation/`, `/v1/limitation/*`, D-469);
  the court fee and the court or office to go to are read the same way (`nizam/domain/court_fee/`, `forum/`, D-476, D-477), with the steps
  the law prints before, during and after a case (D-478, D-479), and a criminal or civil case stage by stage in each area's own law (`nizam/domain/course/`, `/v1/courses`, D-495). Hearing dates and last days are kept on the phone only, with no account (D-480);
  court calendars and the stamp and registration calculators of docs/06 §8 are not built. An answer links the page for its own trouble (D-474).
  Without a GPU session speaking, the courtroom makes voices ahead only for the case somebody opens (D-475).
- **Asked live as each reader, 2 Jan (D-483–D-493):** a term the law defines is found by its definition (D-484); a court's words are shown with its case (D-485); a slip of the press in an official copy is told
  beside the text, never corrected in it (`nizam/storage/printed_slips.yaml`, D-487); a person hurt at work is told where to claim and by when (D-488); a number copied from the cited law is said without its
  number and the claim kept (D-489); both links come even when a question gets no answer (D-490); a section one province has dropped says so, with its Act (D-496), and one it changed for itself says that (D-497); three over-strict checks eased (D-491: 449 stored live replies 335 → 337 verified, golden dev unchanged).
  Stored golden packets name versions replaced in D-459: grade them with their own versions taken as live.

---

## How to work here

**Build one small component at a time, completely, before starting the next.**

This is the standing rule, and it overrides any instinct to sketch the whole system. A prompt that
names several things is a prompt to decompose, pick the first slice, and take it all the way to done —
not to produce nine half-built files.

- Depth over breadth, always. One finished parser beats an outline of seven modules.
- Finish means finished: it runs, it is tested, it enforces the invariants it touches, and its
  behaviour matches the doc it came from.
- Work in dependency order. L1 corpus → L2 storage → L3 retrieval → L4 generation → L5 services →
  L6 API → L7 clients. Building L3 against a corpus that is not yet trustworthy wastes both.
- If the next step is unclear, say so and pick the smallest defensible slice rather than widening.

The full procedure — decomposition, definition of done, when to stop — is in the `nizam-workflow`
skill. Load it when implementing anything.

**Every decision traces to a document.** Cite the doc and section when you make one (`docs/03 §2.3`).
If the docs do not cover it, say so explicitly rather than inventing a convention — then propose one
and record it. The documents are the contract; code that contradicts them is a defect in one or the
other, and which one is a decision, not an accident.

**Every decision is logged in `docs/DECISION-LOG.md`, in the same change that makes it.** This covers
a design or architecture choice, a corpus or linking rule, a schema or serving convention, a client
behaviour, a process rule, and every owner ruling. Append the next `D-NNN` entry in the file's format:
date, area, status, then the decision, why, and where it is recorded. Never rewrite a past entry. To
change a decision, add a new entry that supersedes it, and mark the old one `Superseded by D-NNN`.
Routine work that follows an existing decision is not logged; cite the entry instead. An open question
goes in the log's last section until it is decided.

**Never assert an external fact from memory.** Vendor prices, free-tier limits, extension
availability, model pricing, and the current status of any Pakistani statute are all things that
changed during this project and were quoted wrongly at first. Verify, or delegate to
`legal-source-scout` / `vendor-verifier`.

---

## The five invariants

These are rejection criteria. A design that violates one is wrong regardless of how well it performs.

| | Rule |
|---|---|
| **INV-1** | **No generated citation.** Section numbers, article numbers, case citations, dates and URLs are rendered from database records. The model emits identifiers only. |
| **INV-2** | **No answer without a passing gate.** `retrieve()` returns `GroundingContext \| Abstention` — two-valued. No third return, no retry at a lower threshold, no fallback to model knowledge. |
| **INV-3** | **Every answer is replayable.** Query, filters, retrieved IDs with scores, gate decision, prompt hash, model version, verifier result — persisted for every response. |
| **INV-4** | **Provisions are the citable unit.** No chunk identifier above L2. Re-chunking must never break a stored citation. |
| **INV-5** | **Law is answered as at a date.** Every retrieval carries `as_of`. Read `operative_provision`, never the base table. |

Layer rule: a layer calls **only** the layer immediately below it, plus the shared inference worker.

---

## The documents

| Doc | Covers |
|---|---|
| `01-master-architecture` | Layers, domain model, interface contracts, 20 UML/C4 views, ADR index |
| `02-corpus-and-ingestion` | Sources, extraction, segmentation, enrichment, quality gates (§8 as built: 43 criteria, docs/CORPUS-CRITERIA.md) |
| `03-data-and-storage` | Schema, extensions, indexes, publish transaction, migrations |
| `03a-capacity-plan` | Measured corpus sizing, free-tier analysis, hosting ladder |
| `03b-legal-data-model` | 14 legal edge types, 9 facets, schedules as tables, SQLite projection |
| `04-retrieval` | Query understanding, candidates, fusion, rerank, the gate |
| `05-generation-and-grounding` | Provider port, typed answers, verification cascade, offline answers |
| `06-domain-services` | Citator, limitation engine, calculators, document factory, procedures |
| `07-backend-api` | HTTP contract, identity, orchestration, audit, sync engines, SLOs |
| `08-client-architecture` | Four surfaces, seven sublayers, offline pack, bidi, accessibility |
| `09a-local-environment` | Machine requirements, the one-time build job, bootstrap |
| `09b-production-deployment` | Consumption model, provider pricing, capacity, operations |
| `10-evaluation-and-quality` | Golden set, metrics, ablations, CI gates |
| `11-security-and-privacy` | Classification, threat model, anonymous proof, RLS, evidence integrity |
| `12-design-system` | Stamp-paper palette, Spectral/Karla, spacing, components |
| `13-ux-and-interaction-architecture` | Journeys, answer anatomy, uncertainty, voice, content system |
| `DECISION-LOG.md` | Every decision so far (D-001 onwards) with why and where it is recorded; append on every new one |
| `RETRIEVAL-STATE-2026-11-21.md` | L3 closed: what L4 receives from `retrieve()`, every test-once figure against docs/10, what is open, how to re-measure |
| `PRECEDENT-MODEL.md` | Judgments, decided 22 Nov 2026 (D-116–D-122). Covers courts as data and dated authority rules read from Arts. 189/201/203/203GG; case and provision treatments; opinions, paragraphs, lineage; judgment → provision links at the decision date; reporter reprints; judgment search tables; coverage and privacy; build order |
| `ANSWER-COMPOSITION.md` | Proposed (D-172): how the law and judgments make one grounded answer. Seven stages from route to display, the precedent context in L5, the `interpretation` block, per-claim checks (exists, faithful, applies), the join study's figures, external research, build order S1–S7 |
| `ANSWER-LAYER-PLAN.md` | Proposed (D-353): the answer layer as built against what the field's assistants have; judgments in live answers, Chapter names, full case citations from records, inline sources, follow-ups, speed; no adversarial check (owner) |
| `SPEED-PARALLEL-AND-RERANKER.md` | Measured 16 Dec (D-387): where an answer's time goes, why law and judgment search run in order (one GPU lock, the same 8B reranker in both), the parallel options and their trade-offs, and the reranker's worth on golden dev (NDCG .675 → .834; 88 → 252 right answers at 95% precision); §7–8 (D-388): judgment search beside law search on a second reranker copy, median answer 136 → 107 s, and what each stage could still save; §9 (D-389): the encoder's stream, the writer's prompt cache, the split tested; §10 (D-390): the judge's cache, a live batch, cache-off withdrawn |
| `FINETUNE-PLAN.md` | Proposed (D-208): fine-tuning the writer (planned on Qwen3.8-27B; the writer is Qwen4-35B-A3B since D-278, its training in FINETUNE-QWEN4): targets from measured failures, rejection-sampled data from the corpus, distractor-trimmed packets, bf16 LoRA on the TPU or a rented GPU, 4-bit served and compared, decision points |
| `FINETUNE-QWEN4.md` | Fine-tuning the writer, Qwen4-35B-A3B, on Colab (D-271 onwards): 4-bit experts, attention + shared-expert LoRA, the measurements, the training set (assembly-6, D-319), the run (finished 11 Dec, D-344: held-out loss 0.0564) and what decides whether it ships |
| `WRITER-QWEN4-COMPARISON.md` | Qwen3.8-27B against Qwen4-35B-A3B on the same prompts (D-267, D-269): accuracy, speed, memory; the owner then made Qwen4 the writer for everything (D-278) |
| `MODEL-EVALUATIONS.md` | Every model tested on our data or considered, by role (embeddings, rerankers, writer, checker, Urdu helper, OCR, legal LLMs), with the measured result and the decision (D-212) |
| `PRODUCTION-READINESS-PLAN.md` | Proposed (D-229): what the field's legal assistants do and the evidence; our gaps in priority order (accuracy, time, memory, production) with fixes and measures; training-data coverage, the learning curve, re-checking examples |
| `PENDING-REGISTER.md` | Every law and judgment not yet added, with why and what it needs (scans, holds, reprints, recrawls, courts not held); generated by `tools/pending_register.py`, rows in `docs/pending/*.csv` |
| `DEFERRED-SOURCES.md` | Historical (D-100, 21 Nov): what was held until retrieval was finished; most of it has since landed (D-113–D-166), what is still open is in `PENDING-REGISTER.md`: FBR, SECP, PSX and GB drops, the AJK/GB scans, ~69k judgments, the acquisition exceptions; each with counts, the decision needed and a recommendation |
| `COURT-VOICES.md` | How the courtroom's people speak (D-434): what the shows and the advocates teach, recorded and live voices, the accent, making the voice pack |
| `DEMAND-RESEARCH.md` | What people in Pakistan bring to legal helplines and search for, by reader, each figure with its source; what the next features are chosen from (D-463) |
| `API-LOGS.md` | What the API records about each request and what it never does (D-427) |
| `corpus-atlas.html` | The project explained with charts (corpus, database structure, search results, what is left), figures as measured 19 Nov 2026; open in a browser |
| `law-register/` | Every released law by name, one table per place, and `laws.csv` (35 columns per law); generated by `tools/law_register.py`, never edited by hand |
| `NOMOSPHERE-INTEGRATION.md` | How the courtroom simulation joins the app and its services (D-323 onwards); `simulation/README.md` and `unity/README.md` run it |
| `README.md` (root) | The project end to end for a new reader; `docs/FEATURE_DOCUMENTATION.md` is the document factory's own guide |
| `DATABASE-STATE.md` | The database as it stands: overview, exact corpus counts, space per table, health, migrations, and the full schema (every column, constraint, index, view, function, enum); generated by `tools/db_state_report.py`, never edited by hand. SCHEMA.md says what the tables mean |

Skills mirror these: `nizam-invariants` (always), `nizam-corpus`, `nizam-database`,
`nizam-retrieval`, `nizam-generation`, `nizam-services`, `nizam-api`, `nizam-client`,
`nizam-security`, `nizam-design`, `nizam-ux`, `nizam-evals`, `nizam-deploy`, `nizam-workflow`.

Agents: `legal-source-scout`, `vendor-verifier`, `grounding-reviewer`, `schema-reviewer`,
`corpus-auditor`, `client-reviewer`, `eval-runner`.

---

## Measured facts

From the built corpus (`nizam_clean`), measured 4 Dec 2026 (`docs/DATABASE-STATE.md`, generated by
`tools/db_state_report.py`, has every figure below and the full schema). These supersede the 17 Nov figures
(10,342 laws, 1,172,566 provisions, 4.8 GB) and the September checkpoints (4,687 expressions, 4,084 released).
`docs/CORPUS-STATE-2026-11-17.md` has the 17 Nov table:

- **10,809 laws released, 0 held**: federal 4,026 · Sindh 2,004 · AJK 1,443 · Punjab 1,366 ·
  Balochistan 1,030 · KP 911 · GB 29 (`docs/law-register/`). Another 147 active rows are exact duplicates linked by
  `duplicate_of`. 63 as-made Gazette texts are served through their consolidated twin, so 10,746 are served directly
- **Currency: 8,536 current, 1,551 not current (repealed, lapsed, replaced or superseded), 658 historical** of 10,745
  served (27 Dec, D-422: the repeal recorders read titles past their lead-ins, list items and "the provisions of X
  relating to <province>": 268 more whole repeals, 82 more territorial; a repeal only the official print notes, 0162)
  (pre-1947 archive texts and laws of places outside Pakistan); an as-made text carries its twin's currency.
  Laws whose force could not be verified are presumed in force (owner decision, 16 Nov). The presumption never
  covers a pre-1947 archive text of any kind
- **Repeals at unit level:** 48 rows in 20 laws on 2 Jan (D-496), 34 units in 12 on 17 Nov, repealed by a later law (0102), and 16 units in 2 laws that a
  whole repeal excepts and so stay law (0103, e.g. Companies Ordinance 1984 Part VIIIA). Catalogue year and
  kind are corrected from the law's own text (0101). Measured 17 Nov
- **10,887 source observations; 66 declared acquisition exceptions**, each with dated attempts
  and the observed error. C1 asserts the rule
- **10,681 active documents · 139,229 released pages · 278,322,665 released characters**
- **1,200,068 released provisions** (1,229,997 active, 586,553 retired and kept as evidence) from **201,177 released
  sections and Articles**: tree expansion **5.97×**, not the 3.2× estimated. 1,734,978 provision versions
- **Judgments: 64,273 released** (14,268 undated) from 12 courts — Sindh 45,615 · Lahore 8,063 · Supreme Court 3,205
  · Islamabad 2,736 · Peshawar 2,679 · AJK SC 673 · GB SAC 632 · FSC 281 · AJK HC 203 · FCC 134 · Balochistan 30 ·
  GB CC 22. 92,014 cases, 1,043,456 paragraphs; 437,377 statute citations, 329,628 resolved; 14,281 reporter
  citations indexed
- **Retrieval storage:** 1,160,408 law chunks, every one with both a bge-m3 and an 8B vector; 770,840 judgment
  chunks, every one with an 8B vector; 170,896 provision references (83,553 resolved to a unit or schedule); 73,436
  scoped definitions; 422 law aliases
- **Database on disk: 14.6 GB on 4 Dec** (table data 8.2 GB, indexes 6.0 GB, long values 0.4 GB; migrations now
  through 0157; audit 59/59 on 3 Dec). The largest table is `judgment_block` (2.7 GB); then the 8B law vectors
  (1.6 GB with their HNSW index), `provision_version` (1.4 GB), the 8B judgment vectors (1.0 GB), `chunk` (1.0 GB)
  and `provision` (0.96 GB). It was 15.17 GB on 28 Nov after the D-183 prune from 16.69 GB (archive in
  `/mnt/e/nizam-data/archives/prune-2026-11-28/`), 7.9 GB on 20 Nov and 4.8 GB on 17 Nov. Transfer is the teammate
  kit (D-262, 3 Dec: an 11.9 GB zip holding a 7.1 GB byte-exact cluster copy and a 4.0 GB dump, both restore-tested,
  audit 59/59 on the copy), or `./nz export` / `./nz export --physical`. **Supabase's 500 MB free tier does not hold
  it** — see 03a §2A
- **Older-date serving (17 Nov):** 6,398 laws can be served before their capture date. For the other
  3,856, an amendment is undated, so the text is served only from capture
  (`text_known_from`, 0096–0099)
- **A1/A2 hold for every comparable document** (character recall and precision ≥ 0.999 against
  an independent extractor)
- **Golden sets 1–10: 500 cases (dev 305 / test 195), text-checked, 0 build problems; κ not yet measured**
- Production needs **~14 GB RAM**, well under one core at 50k MAU. RAM buys latency, not
  correctness. These are 09b planning figures, computed before the corpus doubled
- A single €21–40 VPS carries **50,000–100,000 MAU**; at scale infrastructure is ~3% of the
  bill. Also a 09b planning figure

---

## Repo layout

```
docs/          the specification set — the contract, plus SCHEMA.md, CORPUS-CRITERIA.md, DECISION-LOG.md,
               FEATURE_DOCUMENTATION.md (the document factory) and proposal/ (the FYP proposal and scope documents)
nizam/         the package: corpus/, storage/, retrieval/, generation/, inference/, domain/ (precedent, documents),
               api/, workers/, shared/
apps/mobile/   the Flutter app
simulation/    Nomosphere: the courtroom service, case packets, evaluation, its Flutter app; unity/: the 3D courtroom
ml/            the courtroom's Kaggle live backend (serve_qwen4.py, launch_live_qwen4.py, tunnel_relay.py)
openapi/       the API contract the app's Dart client is generated from
infra/         compose file, Postgres image, migrations (0000–0164), scripts (snapshot, export, restore)
tools/         audit SQL, recorders, repair kits, finetune/, kaggle/ (nq_live.sh, nq_connect.sh, the training notebook)
tests/         pure-function and database tests; the segmenter's regressions live here
evals/golden/  golden sets 1–10 and the precedent sets (build_set*.py, draft JSONL, blank review sheets)
data/          scrapers + source archives (archives gitignored, 1.6 GB)
.claude/       skills and agents
nz  ·  nz.ps1  one command: up status api psql extract ocr verify audit state browse test snapshot export restore
logs/          service and run logs (ignored); .scratch/ and .review/ are the tools' working folders (ignored)
```

To hand the database to a teammate: `./nz export`, send the folder, and they run
`./nz restore exports/<name>/<name>.dump`. For a byte-exact copy, use
`./nz export --physical` and `./nz restore --physical exports/physical-<stamp>`
(SETUP.md path A).

Schema lives in migrations in git, never in a GUI. The Postgres image is digest-pinned so a laptop
and the server cannot drift. Commits end with the `Co-Authored-By` trailer; branch before pushing.

Two rules the corpus taught, both after shipping the mistake:

- **Source and decision evidence is append-only.** Re-extracting or re-segmenting first *retires*
  the previous revision (`is_active`, `supersedes_*_id`, `retired_at`). Superseded derived trees may
  be pruned only by the archive-manifest plus restore-proof workflow; current-state queries still
  use active views, and application queries use the narrower release views.
- **A criterion that encodes today's measurement is a tripwire, not a test.** Two were written as
  fixed counts and both failed on healthy data within a day. Assert the rule; report the number.
