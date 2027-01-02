# Nizam-e-Qanoon · نظامِ قانون

**Pakistan's intelligent legal infrastructure.** A bilingual (English / Urdu / Roman Urdu), offline-capable platform
over the statute book and judicial precedent of the Federation, the four provinces, Islamabad Capital Territory,
Azad Jammu & Kashmir and Gilgit-Baltistan. Every answer it gives is grounded in a provision or a judgment held in its
own database, cited from that record, and stated as the law stood on a given date in a given territory. When it
cannot ground an answer, it says so.

Final Year Project, Faculty of Computer Science and Engineering, GIK Institute. Four developers.

> **Not legal advice.** Nizam-e-Qanoon states what the law provides. It never tells a person what to do in their own
> matter (Legal Practitioners and Bar Councils Act). Statute text is shown verbatim from official sources; an Urdu
> rendering is an explanation, never the statute.

---

## Contents

1. [What it does](#1-what-it-does)
2. [Where the project stands](#2-where-the-project-stands-december-2026)
3. [The five invariants](#3-the-five-invariants)
4. [Architecture](#4-architecture)
5. [The corpus](#5-the-corpus-l1)
6. [Storage](#6-storage-l2)
7. [Retrieval](#7-retrieval-l3)
8. [Generation and grounding](#8-generation-and-grounding-l4)
9. [Domain services](#9-domain-services-l5)
10. [The API](#10-the-api-l6)
11. [The mobile app](#11-the-mobile-app-l7)
12. [Models](#12-models)
13. [Evaluation](#13-evaluation)
14. [Fine-tuning the writer](#14-fine-tuning-the-writer)
15. [Getting started](#15-getting-started)
16. [Running everything](#16-running-everything)
17. [Tests and audits](#17-tests-and-audits)
18. [Repository layout](#18-repository-layout)
19. [The documents](#19-the-documents)
20. [How we work](#20-how-we-work)
21. [Sources, copyright and privacy](#21-sources-copyright-and-privacy)

---

## 1. What it does

| For | It provides |
|---|---|
| **Citizens** | Ask a question in English, Urdu or Roman Urdu ("meri dukaan seal kar di gayi") and get what the law provides, each sentence tied to the provision it rests on, with what still needs to be known (`missing_facts`) asked back. |
| **Lawyers and students** | Every released law in force, section by section, as at any date; citation lookup (`s.302 PPC`, `Art. 184(3)`, `PLD 2016 SC 1`); judgments of twelve courts linked to the provisions they cite; who cited a judgment, its appeal history and its treatment. |
| **Everyone** | Fill-in legal documents (affidavits, applications, agreements) with a checklist of how and where to submit them; a library that works offline. |
| **Students** | **Nomosphere**, a virtual courtroom: practise a hearing (examination, objections, closing, appellate rounds) before an AI bench, grounded in a fixed case record and the corpus. |

What it will not do: invent a citation, answer from model memory, or answer at all when retrieval cannot find a
provision that passes its calibrated gate. Abstaining is a first-class outcome, shown with what was searched.

---

## 2. Where the project stands (December 2026)

| Layer | State |
|---|---|
| **L1 Corpus** | Done. 10,809 laws released, 0 held; 64,273 judgments from 12 courts. |
| **L2 Storage** | Done. PostgreSQL 17 with temporal serving, BM25, two dense vector spaces, link tables. |
| **L3 Retrieval** | Closed for the statute book (`docs/RETRIEVAL-STATE-2026-11-21.md`); precedent search, rerank and gate built. |
| **L4 Generation** | G0–G2 built: sealed evidence packets, typed answers, database-rendered citations, checks T0/T1/T4 (T2 optional). The writer, Qwen4-35B-A3B, is served 4-bit on Kaggle; its LoRA fine-tune (198 steps, held-out loss 0.0564, D-344) writes the grounded answers since 12 Dec (D-346): on golden dev it verified 209 of 268 answers against the base model's 195, both 4-bit on one server; on golden test, run once for reporting, 126 of 175 against 135 (D-347), so over both splits the two are level. After the checks' false rejections were fixed (D-349, D-350), it verifies 242 of 268 on golden dev and 144 of 175 on golden test; with the writer's prompt at policy/10 and T1/3 (D-351), 247 of 268 on golden dev (level, p 0.46); with T1/4 (D-352), 248 of 268. The courtroom and judgment summaries use the base model. |
| **L5 Services** | Precedent context and gate built; **document factory** built (templates, Word/PDF, checklist, management); **Nomosphere** courtroom simulation (service, Unity client, app entry), which hears Urdu and English through whisper-large-v3-turbo, served in 8 bits on the GPU host (D-431, D-442). |
| **L6 API** | Library, search, citation, **answers** (the gate, the writer, the checks), precedent and documents routes (FastAPI), with an answer and search cache. |
| **L7 Clients** | Flutter app: the Ask Nizam chat, header search, library and reader, judgments, the Simulation (Nomosphere) tab, documents. |

Measured facts (4 Dec 2026, `docs/DATABASE-STATE.md`):

- **10,809 laws** released: federal 4,026 · Sindh 2,004 · AJK 1,443 · Punjab 1,366 · Balochistan 1,030 · KP 911 · GB 29.
  8,715 current, 1,422 no longer in force, 672 historical.
- **1,200,068 released provisions** from 201,177 sections and Articles; 1,734,978 provision versions.
- **64,273 judgments** (Sindh HC 45,615 · Lahore HC 8,063 · Supreme Court 3,205 · Islamabad HC 2,736 · Peshawar HC 2,679 ·
  AJK SC 673 · GB SAC 632 · Federal Shariat Court 281 · AJK HC 203 · Federal Constitutional Court 134 · Balochistan HC 30 ·
  GB Chief Court 22); 92,014 cases; 1,043,456 paragraphs; 437,377 statute citations, 329,628 resolved to a provision.
- **Retrieval storage:** 1,160,408 law chunks and 770,840 judgment chunks, each with its vectors; 170,896 provision
  references; 73,436 scoped definitions.
- **Database:** 14.6 GB, 158 migrations (0000–0157), **59 audit criteria, all passing**.
- **Decisions logged:** 338 (`docs/DECISION-LOG.md`).

---

## 3. The five invariants

These are rejection criteria. A design that breaks one is wrong however well it performs.

| | Rule | How it is enforced |
|---|---|---|
| **INV-1** | **No generated citation.** Section and Article numbers, case citations, dates and URLs come from database records. | The model emits evidence handles (`E3`) only; the renderer substitutes the citation from the record. The T0 check refuses any citation-like text, URL, date or authority word the model writes itself. |
| **INV-2** | **No answer without a passing gate.** | `retrieve()` returns `GroundingContext \| Abstention`, nothing else. No retry at a lower threshold, no fallback to model knowledge. |
| **INV-3** | **Every answer is replayable.** | Query, filters, retrieved IDs and scores, gate decision, prompt hash, model version and check results are written to an append-only, sealed record (row-level security forced; anonymous sessions are never recorded). |
| **INV-4** | **Provisions are the citable unit.** | Chunks are an L2 detail (offsets into a provision version); nothing above L2 sees a chunk id, so re-chunking never breaks a citation. |
| **INV-5** | **Law is answered as at a date.** | Every read goes through the `operative_provision` view with `nzq.as_of` (and optionally `nzq.territory`) set; repealed, uncommenced, struck-down or out-of-extent text cannot appear in a result. |

A layer calls only the layer directly below it (plus the shared inference worker); `./nz layers` checks the import
boundaries.

---

## 4. Architecture

```
 L7  Clients         Flutter app (Android, web)  ·  offline pack
          │  HTTPS / JSON (OpenAPI: openapi/library-preview.json)
 L6  API             FastAPI: /v1/law · /v1/search · /v1/citations · /v1/precedent · /v1/documents
          │
 L5  Domain services precedent context + gate · document factory · (limitation, calculators: planned)
          │
 L4  Generation      sealed packet → prompt → writer (Qwen4-35B-A3B) → typed answer → checks T0/T1/T2/T4
          │           → database renderer (citations, quotations) → INV-3 record
 L3  Retrieval       query understanding → citation fast path → BM25 + dense + links → RRF
          │           → cross-encoder rerank → calibrated gate → assembly (whole units + definitions + links)
 L2  Storage         PostgreSQL 17: operative_provision, chunk, BM25 (pg_search), pgvector HNSW, link tables
          │
 L1  Corpus          scrapers → PyMuPDF extraction / OCR → segmentation → enrichment → QA gates → release
```

- **Shared inference worker** (`nizam/inference/`): the query encoder and reranker on the CPU (int8 ONNX), or the
  8B encoder and reranker behind a GPU service (`nizam/inference/gpu_service.py`); the NLI checker for T2.
- **Two profiles, one served:** a CPU profile (bge-m3 + mMiniLM) and a GPU profile (Qwen3-Embedding-8B +
  Qwen3-Reranker-8B, 4-bit NF4), each with its own calibrated gate. **The GPU profile is the one served** (owner,
  D-338): the CPU gate answers about 3 in 10 answerable questions, the GPU gate about 9 in 10 at the same precision.
  The CPU models stay for evaluation only (`NIZAM_CPU_MODELS=off` when serving).

---

## 5. The corpus (L1)

**Sources.** Official portals only: Pakistan Code, the provincial law portals (Punjab, Sindh, KP, Balochistan),
ICT, AJK and GB legislative sites, FBR and SECP notifications, and the courts' own websites for judgments. Every
catalogued item either landed or carries a declared, evidence-backed acquisition exception (66 of them).

**Pipeline** (`nizam/corpus/`, `nizam/workers/`, `tools/`):

1. **Acquire** (`data/*_scraper.py`): content-addressed source blobs, observations with dates and errors.
2. **Extract** with PyMuPDF and its coordinates (footnote zones, indents, fonts); OCR only as a fallback lane
   (Google Document AI with a Tesseract cross-read; a Kaggle GPU for the Constitution amendment Acts).
3. **Segment** on Pakistani numbering grammar (`302`, `337A`, `365 A`, `184(3)`, roman chapters, schedules as tables),
   reconciled against each law's own table of contents.
4. **Enrich:** footnotes bound positionally, `Ins./Subs./Om.` parsed into amendment events (raw note kept),
   enactment, commencement, extent and repeal recorded, the General Clauses Act defaults applied.
5. **Release** only through quality gates (`docs/CORPUS-CRITERIA.md`) and the audit (`./nz audit`, 60 criteria).

**Judgments** (`nizam/corpus/judgment*.py`, `nizam/storage/judgment_*.py`): courts are data, with dated binding rules
read from the Constitution (Arts. 189, 201, 203, 203GG) and the AJK and GB founding texts; one record per case
(`SC/CA/1507/2024`); paragraphs; statute citations linked to the provision as it stood on the decision date;
reporter citations resolved through a law-report index; appeal chains; treatments in the courts' own words;
withheld names in sexual-offence, minor, family and medical matters (redacted on every read, unsearchable by name).

Two rules the corpus taught: **evidence is append-only** (a re-extraction retires the old revision, never deletes
it), and **a criterion asserts a rule, not today's count**.

---

## 6. Storage (L2)

PostgreSQL 17 (ParadeDB image, digest-pinned) with `vector`, `pg_search`, `ltree`, `btree_gist`, `pg_trgm`,
`pgcrypto`. Schema lives only in migrations (`infra/postgres/migrations/`).

- **Temporal correctness in the schema:** an `EXCLUDE USING gist` constraint makes overlapping validity intervals for
  one provision impossible to insert.
- **`operative_provision`** is the only read path for law: it filters repeal, commencement, invalidation and
  territorial extent at the requested date.
- **Chunks store offsets** into a provision version, never a second copy of the text; binary vectors (`bit(1024)` for
  bge-m3, `bit(4096)` for the 8B space) with HNSW indexes.
- **Link tables** (`defines`, `refers_to`, `subject_to`, `notwithstanding`; amendments, repeals) are derived from the
  release and audited to match it exactly.
- Meaning of every table: `docs/SCHEMA.md`; the live schema and counts: `docs/DATABASE-STATE.md` (generated).

---

## 7. Retrieval (L3)

`nizam/retrieval/` — `retrieve(QuerySpec) -> GroundingContext | Abstention`.

1. **Query understanding:** citation grammar first (direct fetch, no model), places and territory, Roman Urdu
   normalisation, law aliases (422), lay words mapped to the statute's own words ("bribe" → "gratification").
2. **Candidates:** BM25 over provisions, dense search in the active vector space, definition and cross-reference links.
3. **Fusion** by reciprocal rank (k = 60), never by mixing raw scores.
4. **Rerank:** Qwen3-Reranker-8B on the GPU profile (50 passages × 800 characters); a distilled int8 mMiniLM on the CPU.
5. **Gate:** scope vetoes (court decisions, live figures, out-of-corpus), then a logistic gate per reranker,
   calibrated on the dev split for 0.95 answered precision.
6. **Assembly:** whole units with their in-scope definitions, qualifications, references, conflicts
   (`notwithstanding` / `subject to`), law facts and sources, under a 50,000-character budget.

Precedent search (`nizam/retrieval/precedent.py`) runs BM25 and dense over judgment paragraphs, gives judgments that
bind the asked-about forum an extra vote, and the 8B model chooses each judgment's best paragraph on the GPU profile.

Headline figures (golden split v1, test scored once; details and intervals in `docs/RETRIEVAL-STATE-2026-11-21.md`
and `docs/DECISION-LOG.md`):

| | CPU profile | GPU profile |
|---|---|---|
| Hybrid recall@50 | .743 | .951 |
| NDCG@10 after rerank | .449 (+2.2 points with the distilled reranker, D-181) | .775 |
| Gate: answered precision | .927 (55 answered) | .941 (170 answered) |
| Golden citations resolved | 224 / 224, none wrong | same |

---

## 8. Generation and grounding (L4)

`nizam/generation/` — `generate()` turns a passing `GroundingContext` into a typed, checked, rendered answer.

- **Sealed packet** (`packet.py`): the evidence with E-handles, the question, the date and territory; the writer holds
  no tools and sees nothing else.
- **One contract** (`contracts.py`): a pydantic model that is both the provider's JSON Schema and the validator. Blocks:
  `short_answer`, `rule`, `qualification`, `conditional_application`, `procedure`, `conflict`, `interpretation`,
  `coverage_limit`; plus `missing_facts`.
- **Quote first, then claim** (P1): each claim carries the exact words of its source; an invented quotation refuses
  the reply.
- **Checks:** T0 boundary (no citations, URLs, dates, quotes or authority words of the model's own), T1 (numbers,
  periods, shall/may, negation, place, polarity, dropped conditions, attribution, law names), T2 cross-lingual NLI
  (mDeBERTa-v3, optional: `NIZAM_T2=on`), T4 register (no advice in the user's own matter, whole-answer veto).
- **Renderer** (`render.py`): citations and quotations from the database; drift between claim and record rejects it.
- **Record** (`record.py`, migrations 0151–0152): the INV-3 replay record, append-only and sealed.
- **Provider port** (`providers/`): an OpenAI-compatible adapter for the self-hosted writer (`NIZAM_WRITER_URL`); no
  vendor SDK anywhere else.

`docs/L4-INTERFACE-FOR-L5.md` is the contract for building services on top of L4.

---

## 9. Domain services (L5)

- **Precedent** (`nizam/domain/precedent/`): the precedent context for an answer, a situation gate and a precedent gate
  (a judgment is cited only when it passes), judgment summaries.
- **Document factory** (`nizam/domain/documents/`, data in `data/documents/`): reviewed Word templates filled in a
  Jinja sandbox, Word and PDF output (LibreOffice), in-app preview, paper sizes, a checklist with a sourced
  step-by-step submission procedure, and template management (upload, approve, remove) behind an admin token.
  Full guide: [docs/FEATURE_DOCUMENTATION.md](docs/FEATURE_DOCUMENTATION.md).
- **Nomosphere, the courtroom simulation** (`simulation/`, `unity/`, `ml/courtroom_corpus/`; D-323 onwards): an
  evidence-grounded virtual courtroom for practice, an educational prototype on a fictional appeal (*Ahmed Khan v.
  The State*). A FastAPI service (`simulation/service`, port 8100) is authoritative for the hearing's state, the
  record, citations and scoring; the bench and counsel speak only from a curated case packet, and statutes they cite
  are quoted word for word from the corpus. Clients: the Unity courtroom (`unity/`, Unity 6000.0.25f1) and a Flutter
  courtroom app (`simulation/courtroom_app`); the main app opens it from the Discover intro. An optional Kaggle GPU
  backend serves the model for supervised demonstrations (`ml/courtroom_corpus/kaggle/live_backend/`). Guides:
  [simulation/README.md](simulation/README.md), [unity/README.md](unity/README.md). Not legal advice; formal legal
  review of its case packet is pending.
- Planned (docs/06): limitation engine, court-fee and stamp-duty calculators, procedure guides.

---

## 10. The API (L6)

FastAPI, `nizam/api/` (entry point `nizam.api.library:create_app`). The contract is
[openapi/library-preview.json](openapi/library-preview.json), from which the app's Dart client is generated.

| Group | Routes |
|---|---|
| Law library | `GET /v1/law/instruments`, `/v1/law/instruments/{id}`, `/children`, `/sections`, `/judgments`; `GET /v1/law/provisions/{id}`, `/text`, `/neighbours`, `/judgments`; `GET /v1/law/search`; collections `popular`, `constitution`, `heritage` |
| Search and answers | `POST /v1/search` (the combined retrieval, most relevant first; discovery, not an answer), `POST /v1/citations/resolve`, `POST /v1/answers` (retrieve → gate → the writer → the checks; answers from every area when none is chosen; cached) |
| Precedent | `GET /v1/precedent/search`, `/courts`, `/courts/{court}/judgments`, `/judgments/{id}` (+ `/cited-by`, `/history`, `/summary`), `/cases/{court}/{type}/{number}/{year}`, `/authority`, `/coverage` |
| Documents | `GET /v1/documents/categories`, `/templates`, `/templates/{id}`, `/templates/{id}/checklist`, `/health`; render and preview; admin `/admin/templates` (token) |

The API never writes to the corpus; the application role has no write grant on corpus tables.

---

## 11. The mobile app (L7)

Flutter, `apps/mobile/` (Flutter 3.29). Seven sublayers (presentation → state → domain → data → local/remote →
platform); a widget never imports a repository or a platform service.

Footer: **Discover · Library · Judgments · Simulation · Documents.**

- **Discover:** Ask Nizam (the chat's entry), the Nomosphere intro (a 720p loop decoded only while on screen), the
  Constitution, documents, most-consulted laws, title search, jurisdictions and the craft of the day (Heritage, the
  crafts and makers' law by region, opens from it).
- **Ask (chat):** ask in your own words; an area filter (remembered on the device) or all areas; the sections found
  appear in seconds, then the written answer in plain prose with numbered sources, or the abstention with the areas
  to ask again.
- **Header search** on every tab: laws from the combined retrieval, judgments, and a written answer on request.
- **Library and reader** (statute text with status banners, as-at date), **Judgments** (search, courts, cited-by,
  history), **Simulation** (the Nomosphere hearing), **Documents** (search, form, checklist, preview, management).

Design: the stamp-paper palette (parchment, pine, brass, oxide), Spectral for law text, Karla for interface, Noto
Nastaliq Urdu for every Urdu run, Western digits in every statutory identifier, bidi isolates around foreign runs
(`docs/12-design-system.html`, `docs/13-ux-and-interaction-architecture.html`). Setup: [apps/mobile/README.md](apps/mobile/README.md).

---

## 12. Models

Every model was measured on our own data before adoption (`docs/MODEL-EVALUATIONS.md`).

| Role | Model | Where |
|---|---|---|
| Query and passage encoder (CPU) | bge-m3, int8 ONNX, sign-bit vectors | laptop / VPS |
| Query and passage encoder (GPU) | Qwen3-Embedding-8B, 4-bit NF4 for queries | GPU host |
| Reranker (CPU) | mMiniLM cross-encoder, distilled from the 8B, int8 | laptop / VPS |
| Reranker (GPU) | Qwen3-Reranker-8B (fp16 or NF4) | GPU host |
| Writer | **Qwen4-35B-A3B**, self-hosted, 4-bit, LoRA fine-tuned on the grounded task (D-278, D-187) | GPU host |
| Urdu in and out | tencent/Hy-MT3-7B | GPU host |
| Faithfulness check (T2) | mDeBERTa-v3 multilingual NLI, fp32 | CPU |
| Scan reading | Google Document AI + Tesseract cross-read | batch |

No model is trained on Supreme Court text: the Court's site says `ai-train=no` (D-144).

---

## 13. Evaluation

`evals/` holds the instruments; nothing is tuned without them.

- **Golden sets 1–10:** 500 statute cases (dev 305 / test 195), stratified: citizen scenarios, professional lookups,
  procedure, Urdu and Roman Urdu, and a deliberately unanswerable stratum to measure abstention honestly.
- **Precedent golden set:** 145 cases with gold at judgment paragraphs, split by family.
- **Rules:** the test split is scored once per decision; confidence intervals by paired bootstrap
  (`evals/paired_bootstrap.py`); every figure and its file is recorded in the decision log.
- Harnesses: `gate_eval.py`, `rerank_eval.py`, `precedent_eval.py`, `assembly_eval.py`, `exact_citation_eval.py`,
  `binary_ablation.py` (ADR-1d: binary vectors cost +0.6 NDCG@10 after reranking, within noise) and more.

---

## 14. Fine-tuning the writer

Plan: `docs/FINETUNE-PLAN.md` (targets from measured failures) and `docs/FINETUNE-QWEN4.md` (how, on Colab).

- **Data** (`tools/finetune/`): questions built from the corpus, answers rejection-sampled from the base writer and
  kept only when every check passes; a quota of questions the base failed and of medium/hard ones; template
  questions capped at 15%; two language versions per situation; no withheld-name judgment, no Supreme Court text, no
  golden question; examples a lawyer flagged excluded. Whole-set audit: `tools/finetune/audit_set.py`.
- **The trained set (assembly-6, D-319):** 3,153 examples, 49.8 M tokens, longest 48,013 tokens; 62 held out by law
  and judgment.
- **Training** (`tools/kaggle/qwen4_train.py`, notebook built by `tools/kaggle/colab_bundle.py`): LoRA r16 on attention
  and the shared expert, 4-bit NF4 experts, one pass, AdamW 1e-4 with cosine decay, batch 16, torch.compile on the
  residual path, checkpoints to Google Drive every 30 minutes with automatic resume.
- **Acceptance:** the adapter on the 4-bit served model is compared against the untuned 4-bit model on the held-out
  set, the golden questions and the full check pass. It ships only if it wins.
- **Outcome:** held-out laws level (50 → 49 of 62), golden dev 195 → 209 of 268, golden test 135 → 126 of 175; no
  difference is significant. The owner shipped it for grounded answers on the dev result (D-346, D-347);
  `NIZAM_WRITER_LORA=off` serves the base.

---

## 15. Getting started

**Machine:** Windows 11 with WSL2 (Ubuntu 24.04), 16 GB RAM (8 GB is enough for client work), ~60 GB free on a
data drive that is not `C:` (the database alone is 14.6 GB). Docker Engine runs
inside WSL (not Docker Desktop). Full guide: **[SETUP.md](SETUP.md)**.

```powershell
git clone https://github.com/bilalahmadsheikh/NIZAM-E-QANOON.git E:\Nizam_e_Qanoon
wsl -d Ubuntu
```
```bash
cd /mnt/e/Nizam_e_Qanoon
./nz bootstrap        # Docker Engine, uv, infra/.env with fresh passwords, Postgres + pgAdmin, migrations
```

`bootstrap` stops once after installing Docker and asks for `wsl --shutdown`; reopen WSL and run it again.

**Get the database** (building the corpus from source takes days; a teammate's copy takes minutes):

| | Dump (recommended) | Exact copy |
|---|---|---|
| Sender | `./nz export` | `./nz export --physical` |
| Receiver | `./nz restore exports/<name>/<name>.dump` | `./nz restore --physical exports/physical-<stamp>` |
| Restore time | minutes (indexes rebuilt) | about a minute |

Both carry every table, view, function, index and the migration history, and are checked by sha256, database name
and corpus signature. Supabase's 500 MB free tier cannot hold the 14.6 GB database (`docs/03a-capacity-plan.html`).

**Python environment** (uv, Python 3.12):

```bash
uv sync --extra api --extra dev --extra generation --extra inference --extra documents
```

---

## 16. Running everything

Everything goes through `./nz` in WSL (or `.\nz.ps1` in PowerShell).

```bash
./nz up               # start the database, migrate, verify
./nz status           # what is running, what is in the database
./nz api start        # the API on port 8080 (status | stop | restart)
./nz psql             # SQL prompt (read law through operative_provision with SET nzq.as_of = '2026-12-01')
./nz browse           # the corpus browser: source PDF beside extracted text
./nz audit-clean      # every release criterion
./nz state-clean      # completeness and quality report
./nz snapshot         # a snapshot now (automatic after changes)
./nz down             # stop; data is kept
```

**The app:**

```powershell
cd apps\mobile
flutter pub get
flutter run --dart-define=API_BASE_URL=http://<WSL-IP>:8080     # WSL IP from: wsl hostname -I
```

**Live, with the GPU models** (Kaggle sessions; tokens stay in files, never printed):

```bash
bash tools/kaggle/nq_live.sh push                   # Qwen4: the writer and Nomosphere's model (~20 min to load)
KG_ACCOUNT=8 bash tools/kaggle/nq_live.sh gpupush   # the 8B encoder + reranker (~20 min)
KG_ACCOUNT=7 bash tools/kaggle/nq_live.sh speechpush   # optional: spoken Urdu and English, whisper-large-v3-turbo in 8 bits (D-442), and the court's live voices (D-454)
bash tools/kaggle/nq_connect.sh                     # (KG_SPEECH_ACCOUNT=7 before it when the speech session runs) local relays, the API with the writer and 8B retrieval, Nomosphere on :8100
```

**Nomosphere on its own:** `cd simulation && python -m uvicorn service.app.main:app --port 8100` (dependencies in
`simulation/service/requirements.txt`; `NQ_LLM_MODE=scripted` for a labelled offline demo), then open `unity/` in
Unity 6000.0.25f1 or run `simulation/courtroom_app` (needs Flutter with Dart 3.8 or later).

**Documents without the database** (for demos): `python tools/documents_dev_server.py` (add `--drafts` to serve drafts).

**What `nq_connect.sh` sets:** the 8B host (`NIZAM_GPU_ENCODER_URL`, `NIZAM_GPU_RERANKER_URL`, `NIZAM_GPU_TOKEN`),
the writer (`NIZAM_WRITER_URL`, `NIZAM_WRITER_TOKEN`), `NIZAM_CPU_MODELS=off`; T2 stays off unless `NIZAM_T2=on`.
Without the 8B host, search serves `lexical_only` and `unreranked`, marked, and answers say the gate could not run;
without the writer, `/v1/answers` answers 503 `WRITER_UNAVAILABLE`.

Never expose the development API to the internet: it binds to the local network and carries no authentication yet.

---

## 17. Tests and audits

```bash
.venv/bin/python -m pytest -q tests/        # ~3,300 tests (pure functions and database tests)
./nz layers                                 # layer import boundaries
./nz audit                                  # 59 corpus and serving criteria
cd apps/mobile && flutter analyze && flutter test
python -m pytest -q simulation/service/tests  # Nomosphere service (its own environment: simulation/service/requirements*.txt)
```

Retrieval, prompt or corpus changes also re-run the golden set; a regression in NDCG@10 or faithfulness blocks the
change (`docs/10-evaluation-and-quality.html`).

---

## 18. Repository layout

```
nizam/                  the Python package
  corpus/               extraction, OCR, segmentation, judgment parsing
  storage/              database reads and writes, linking, chunking, lexical search, privacy
  retrieval/            query understanding, candidates, fusion, rerank, gate, assembly, precedent search
  generation/           packet, contract, prompt, providers, checks T0/T1/T2/T4, renderer, record
  inference/            CPU encoder and reranker, NLI, the GPU service and its client
  domain/precedent/     precedent context, gates, summaries
  domain/documents/     the document factory
  api/                  FastAPI routes
  workers/              batch jobs: linking, embedding, privacy, recorders
apps/mobile/            the Flutter app
simulation/             Nomosphere: courtroom service, legal case packets, evaluation, the courtroom Flutter app
unity/                  the Unity courtroom client
ml/courtroom_corpus/    the courtroom's Kaggle live backend and corpus tools
infra/                  compose file, Postgres image and config, migrations 0000–0157, scripts
data/                   scrapers and document templates (source archives are gitignored)
tools/                  audit SQL, recorders, repair kits, fine-tuning, Kaggle/Colab runners, generators
evals/                  harnesses, golden sets, results
tests/                  pytest suite
openapi/                the API contract
docs/                   the specification set and the decision log
nz · nz.ps1             the one command
```

---

## 19. The documents

The documents in `docs/` are the contract; where the code diverged they carry an "as built" note rather than a quiet
edit.

| Doc | Covers |
|---|---|
| [00-complete-specification](docs/00-complete-specification.html) | Everything in one file |
| [01-master-architecture](docs/01-master-architecture.html) | Layers, domain model, interfaces, UML/C4 views, ADRs |
| [02-corpus-and-ingestion](docs/02-corpus-and-ingestion.html) | Sources, extraction, segmentation, enrichment, quality gates |
| [03-data-and-storage](docs/03-data-and-storage.html) · [03a](docs/03a-capacity-plan.html) · [03b](docs/03b-legal-data-model.html) | Schema, capacity, legal data model |
| [04-retrieval](docs/04-retrieval.html) | Query understanding, candidates, fusion, rerank, the gate |
| [05-generation-and-grounding](docs/05-generation-and-grounding.html) | Provider port, typed answers, verification |
| [06-domain-services](docs/06-domain-services.html) | Citator, limitation, calculators, documents, procedures |
| [07-backend-api](docs/07-backend-api.html) | HTTP contract, identity, orchestration, audit, SLOs |
| [08-client-architecture](docs/08-client-architecture.html) | Surfaces, sublayers, offline pack, bidi, accessibility |
| [09a](docs/09a-local-environment.html) · [09b](docs/09b-production-deployment.html) | Local environment; production and pricing |
| [10-evaluation-and-quality](docs/10-evaluation-and-quality.html) | Golden set, metrics, ablations, CI gates |
| [11-security-and-privacy](docs/11-security-and-privacy.html) | Threat model, anonymous mode, RLS, evidence integrity |
| [12-design-system](docs/12-design-system.html) · [13-ux](docs/13-ux-and-interaction-architecture.html) | Visual system; journeys and content |
| [DECISION-LOG](docs/DECISION-LOG.md) | Every decision, D-001 onwards, with why and where it is recorded |
| [RETRIEVAL-STATE](docs/RETRIEVAL-STATE-2026-11-21.md) · [PRECEDENT-MODEL](docs/PRECEDENT-MODEL.md) · [ANSWER-COMPOSITION](docs/ANSWER-COMPOSITION.md) | L3 as closed; judgments; law + precedent in one answer |
| [FINETUNE-PLAN](docs/FINETUNE-PLAN.md) · [FINETUNE-QWEN4](docs/FINETUNE-QWEN4.md) · [MODEL-EVALUATIONS](docs/MODEL-EVALUATIONS.md) | Fine-tuning; every model tested |
| [SCHEMA](docs/SCHEMA.md) · [DATABASE-STATE](docs/DATABASE-STATE.md) · [CORPUS-CRITERIA](docs/CORPUS-CRITERIA.md) | Table meanings; live schema and counts; release criteria |
| [PENDING-REGISTER](docs/PENDING-REGISTER.md) · [SOURCES-NOT-HELD](docs/SOURCES-NOT-HELD-2026-11-26.md) | What is not yet in the corpus, and why |
| [law-register/](docs/law-register/) · [corpus-atlas](docs/corpus-atlas.html) | Every released law by place; the project in charts |

---

## 20. How we work

- **One small component at a time, finished** (runs on real data, tested including the failure it prevents, enforces
  the invariants it touches, matches its document) before the next starts. Dependency order: L1 → L7.
- **Every decision is logged** in `docs/DECISION-LOG.md` in the same change (date, area, status, decision, why, where).
  Past entries are never rewritten; a new entry supersedes an old one.
- **No external fact from memory:** prices, limits, model details and the status of any Pakistani law are verified.
- **Schema only through migrations;** the Postgres image is digest-pinned so a laptop and the server cannot drift.
- **Branches:** work happens on a branch and is merged to `main` after the tests pass; commits carry a
  `Co-Authored-By` trailer where an assistant took part.
- **Secrets** live in `infra/.env` and other ignored files, never in the repository (`.env.example` lists the
  variables).

---

## 21. Sources, copyright and privacy

- **Statutes and judgments** come from official government and court sites. Law-report headnotes and editorial
  matter (PLD, SCMR, YLR, …) are third-party copyright: reporter citations are stored as identifiers, never their
  prose.
- **The Supreme Court's site opts out of AI training** (`ai-train=no`): its text is served for reading and search but
  never enters a training set.
- **Withheld names:** judgments in sexual-offence, minor, family and medical matters are redacted on every read, and a
  search naming a withheld person never finds them (each category on a basis read from the law: PPC s.376A, the
  Anti-Rape Act 2021 s.26, the Juvenile Justice System Act s.13, or product policy).
- **Users:** anonymous mode binds no durable writer at all; query text is never logged for anonymous sessions;
  telemetry drops sensitive strings rather than truncating them (`docs/11-security-and-privacy.html`).
- **Licence:** not yet chosen; until one is, all rights are reserved by the authors. The document templates' licence
  is recorded as unknown and must be settled before publication.
