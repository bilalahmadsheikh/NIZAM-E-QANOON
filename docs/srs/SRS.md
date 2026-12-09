<!--
Source of the SRS (D-342). tools/srs/build_srs.py fills the official IEEE template (docs/srs/template-ieee.docx) from
this file. Syntax: "# " chapter (auto-numbered), "## " section (auto-numbered), "### " sub-section (numbered by the
builder), "#A " appendix heading, "- " bullet, "| a | b |" table (first row is the header), "REQ <id>: text" a
requirement, "![caption](path)" a figure, a blank line ends a paragraph. Every figure in here traces to the database
(docs/DATABASE-STATE.md), the code, or docs 01-13 and the decision log.
-->

# Introduction

## Purpose

This document specifies the software requirements of Nizam-e-Qanoon, version 2.0. It covers the whole product: the
mobile app, the server and its database, the corpus pipeline that builds the database, and Nomosphere, the courtroom
simulation. It replaces version 1.1 of 7 December 2026, which described an earlier plan.

## Document Conventions

- Each requirement has an identifier (for example FR-LIB-1), a priority (High, Medium or Low) and a status.
- **Built** means the requirement is implemented and tested in the current code. **Planned** means it is in scope but
  not yet built.
- "Shall" marks a requirement. Figures in the text are measured from the built system unless they are marked as a
  target.
- A requirement inherits the priority of its feature unless it states its own.

## Intended Audience and Reading Suggestions

- **Supervisors and the evaluation panel:** sections 1 and 2, then the diagrams in Appendix B, the requirement-to-design mapping in Appendix F and
  the work breakdown in Appendix G.
- **Developers:** sections 2.5, 3 and 4, and the data models in Appendix B.
- **Testers:** sections 4 and 5. Each requirement states whether it is built.
- **Legal reviewers:** sections 2.3, 5.2 and 5.5, which set the limits of what the system may say.

## Product Scope

Nizam-e-Qanoon is a mobile app that lets people in Pakistan find, read and understand the law. It holds the statutes of
the federation, the four provinces, Islamabad Capital Territory, Azad Jammu and Kashmir and Gilgit-Baltistan, and the
judgments of twelve courts. Every law is shown as it stood on a chosen date. A user can ask a question in their own
words and receive an answer written only from the law found for it, with each sentence linked to its source; when the
law found is not enough, the app says so instead of guessing. The app also fills common legal documents and explains
where and how to submit them, and offers a practice courtroom.

The goal is to make the law reachable to citizens, law students, lawyers and judges without the errors that make
general AI tools unsafe for legal use: invented citations, out-of-date law and advice presented as fact.

## References

Every reference is a project document. Each is linked to a copy in the project's shared folder, which anyone with the
link can read: [all references](https://drive.google.com/drive/folders/1nAxzJliTjH42Rc6JtY3hEAN3UnZ7QEmC).

| Reference | Location in the repository |
|---|---|
| [IEEE SRS template (as supplied by the course)](https://drive.google.com/file/d/1INSLSCPWI-z8vubcbUSnOn7dmAm_fK81/view) | srs_template-ieee (official).doc |
| [Master architecture, docs 01-13 of the project](https://drive.google.com/drive/folders/1kads4O6PhrDadm4HrbMyOkYUA0QPK48V) | docs/ |
| [Decision log, D-001 to D-343](https://docs.google.com/document/d/1aEAuLnmfI72I7cEhfP-_dSolpirE8Zbn93Fxv0XHHGw/view) | docs/DECISION-LOG.md |
| [Database state (generated from the live database)](https://drive.google.com/file/d/1x2QD_AdYV7xf6PCSi-fDXuXdm_ozH5DQ/view) | docs/DATABASE-STATE.md |
| [Retrieval state and measurements](https://docs.google.com/document/d/1JszzH-pjgRx7GozKDuTd5a1dFkQvYOxn3QRoBEdj4_k/view) | docs/RETRIEVAL-STATE-2026-11-21.md |
| [Document factory guide](https://docs.google.com/document/d/1x3OPCQVQx_IVoZo9J6YbPxlLui8au4lFovhDc2aqFr4/view) | docs/FEATURE_DOCUMENTATION.md |
| [Nomosphere integration](https://docs.google.com/document/d/1I3GtuSPZpQkbrnTfmUBcpmSPXl2J8vwudsYR7_eD35Q/view) and [Nomosphere guide](https://docs.google.com/document/d/1RX_Ixi_yVo1rG16Gv5RuMSS4p4x4sJFiM8tcbMbVnm8/view) | docs/NOMOSPHERE-INTEGRATION.md, simulation/README.md |
| [Diagram sources (PlantUML) and app screenshots](https://drive.google.com/file/d/1_LSmV-rXUhWumDjRVXl053BmjjmQi29d/view) | docs/srs/diagrams/, docs/srs/wireframes/, docs/srs/screens/ |
| [Models evaluated, with every result](https://docs.google.com/document/d/1qBaaLw5rn855AMvr-Q9mud1gl0HN3VgWRKjdZdjqCM4/view) | docs/MODEL-EVALUATIONS.md |
| [Project Scope Document, proposal and Presentation I](https://drive.google.com/drive/folders/1VxrHYglew1KNA4sMmz-lpWSh_uhLMjbz) | docs/proposal/, docs/Nizam_e_Qanoon_fyp0_final.pptx |

## Requirement Gathering

The requirements came from six sources. Each requirement in sections 4 and 5 traces to at least one of them.

| Method | What was done | What it produced |
|---|---|---|
| Advocate interviews | Four practising advocates interviewed (Appendix D) | Citations only from records (FR-ASK-3), meaning search (FR-SRCH-2), reading modes (FR-ASK-7), reviewed document templates (FR-DOC-1), saved matters (FR-ACC-4) |
| Existing systems | Five legal tools and general AI chat compared (Presentation I; table below) | Urdu and Roman Urdu questions (FR-SRCH-3), the evidence gate (FR-ASK-2), law as at a date (FR-LIB-3), documents and practice in one app |
| Problem and user study | Presentation I: 2.26 million pending cases (Law and Justice Commission, 2024); legal hallucination in public AI models above 58% (Dahl et al., 2024); four user groups: citizens, lawyers, judges, law students | The user classes (2.3) and the rule that no answer is given without evidence (NFR-SAF-1) |
| Corpus and source analysis | Building the corpus showed what the data needs: 3,856 laws have an undated amendment (17 Nov 2026); AJK law must not fall back to federal law; 147 exact duplicates; 874 AJK and 151 GB laws exist only as scans | FR-LIB-4, FR-ADM-5, FR-ADM-6, BR-6 |
| Legal and policy documents | Legal Practitioners and Bar Councils Act 1973; the copyright of law reports; the Supreme Court website's opt-out from AI training | BR-1, BR-3, BR-4 |
| Measurement and owner decisions | Every model was tested on the project's own golden sets (2.8); every choice is in the decision log (D-001 to D-343) | Model choices, the performance and quality figures (5.1, 5.4), the scope (D-032, D-342) |

Existing systems compared in Presentation I (a dated snapshot: features as each product states them, not tested
by us; the last row is this system as built):

| System | Pakistani law | AI answers | Urdu | Source gate | Offline | Documents | Practice court |
|---|---|---|---|---|---|---|---|
| Pakistan Code (government) | Yes | No | Limited | n/a | No | No | No |
| PakistanLawSite (PLD) | Yes, case law | No | Limited | n/a | No | No | No |
| PakLawSite | Partial | Yes | Yes | Unclear | No | Paid drafting | No |
| Wakeel.org | Yes | Yes | Yes | Claimed | No | Templates | No |
| Harvey / Casetext | No (US, UK) | Yes | No | Partial | No | Yes | No |
| General AI chat | Weak | Yes | Yes | No | No | Drafting | No |
| **Nizam-e-Qanoon** | **Yes, 10,809 laws and 64,273 judgments** | **Yes** | **Questions** | **Yes** | **Planned** | **Yes, 44 templates** | **Yes** |

The gap found: no single tool combines Pakistani law of every territory, Urdu questions, answers that only cite held
sources, documents and practice.

# Overall Description

## Product Perspective

Nizam-e-Qanoon is a new, self-contained product. It does not replace an existing system. Figure 1 shows the system in
its surroundings: the people who use it, the official websites its laws and judgments come from, the AI transcription
used for scanned pages, and the GPU host that runs its AI models.

![System context diagram (Level-0 data flow)](docs/srs/figures/01-context.png)

Inside, the system is built in seven layers (Figure 2). Each layer calls only the layer below it. The corpus pipeline
(L1) builds the database (L2); retrieval (L3) finds the law for a question; generation (L4) writes the answer; domain
services (L5) hold the document factory and the courtroom; the API (L6) serves the app (L7).

![High-level architecture](docs/srs/figures/08-architecture.png)

## Product Functions

- **Law library:** browse and read every released law, by place and kind, as it stood on any date.
- **Combined search:** one search over laws by words, by meaning and by citation.
- **Ask Nizam:** a written answer to a legal question, built only from retrieved law, or a clear statement that the law
  found is not enough.
- **Judgments:** read judgments of twelve courts, the laws each one cites, and the decisions that cite a law.
- **Document factory:** fill a reviewed legal document template, download it, and follow a checklist of where and how
  to submit it.
- **Nomosphere:** practise arguing fictional cases before an AI judge and opposing counsel, in a 3D courtroom.
- **Accounts (planned):** sign in to keep saved laws, questions and documents.
- **Offline pack (planned):** read and search laws without a network connection.
- **Corpus pipeline:** collect, extract, segment, check and release laws and judgments.

![Use case diagram](docs/srs/figures/02-use-case.png)

## User Classes and Characteristics

| User class | Characteristics | Size (Presentation I) | Main functions |
|---|---|---|---|
| Citizen | Little legal knowledge; may prefer Urdu or Roman Urdu; uses a phone | 251 million people, about 150 million on mobile broadband (PBS 2023, PTA 2026) | Ask Nizam, documents, reading the law |
| Law student | Learning to find and read law | 150+ law colleges (HEC, Pakistan Bar Council) | Library, search, judgments, Nomosphere |
| Lawyer | Needs exact provisions and judgments quickly, and references that can be trusted | 200,000+ enrolled advocates | Search, library, judgments, documents |
| Judge | Needs the law as it stood on the date of the facts, and the precedent | About 4,000 judges, 2.3 million pending cases (LJCP 2024) | Library as at a date, judgments |
| Administrator (team) | Technical; maintains the corpus and the templates | The project team | Release laws and judgments, review templates |

Citizens and lawyers are the most important classes. A reading mode (Everyday, Student, Lawyer, Judge) sets how much
detail answers and pages show. It changes density only, never the law shown.

## Operating Environment

- **App:** Android phones, built with Flutter. Tested on a Pixel 8a emulator running Android 16. An optional 3D
  courtroom app (Unity) can be installed beside it.
- **Application server:** Linux with Docker. PostgreSQL 17 (with pgvector, pg_search, ltree, btree_gist and pg_trgm),
  the Nizam API (Python 3.12, FastAPI) and the Nomosphere service. In testing this runs on a Windows laptop under WSL2.
- **GPU host:** runs the embedding model, the reranker and the writer. Testing uses Kaggle sessions with two NVIDIA T4
  GPUs. Production will use cloud GPU servers or the team's own hardware (TBD-2).

## Design and Implementation Constraints

- **Five invariants** (docs/01) apply to every layer:
  - no generated citation: every section number, case citation, date and link is rendered from database records;
  - no answer without a passing gate: retrieval returns either evidence or an abstention, never anything else;
  - every answer is replayable from its stored record;
  - provisions, not text chunks, are the unit a user can cite;
  - law is always read as at a date, through one database view (operative_provision).
- **Layer rule:** a layer calls only the layer below it. A code check (import-linter) enforces it.
- **Database:** about 14.6 GB, too large for free managed database tiers. It needs PostgreSQL extensions that managed
  services do not offer (pg_search), so it is self-hosted.
- **GPU models:** answers and full search need the GPU host. The laptop's CPU models are not used for serving (owner
  rule, D-338); without the GPU host, search falls back to words only and says so.
- **Sources:** only official government and court texts are stored. Reporter headnotes are not copied. Supreme Court
  judgment text from the court's website is never used to train a model, because the website opts out of AI training.

## User Documentation

- In-app guidance on every screen: what the screen does, the status of each law, and why an answer was refused.
- The project README and SETUP guide for developers and teammates.
- The document factory guide (docs/FEATURE_DOCUMENTATION.md) and the Nomosphere guide (simulation/README.md).

## Assumptions and Dependencies

- Laws whose force could not be checked against an official status source are presumed in force and labelled
  "Treated as in force" (owner decision, 16 November 2026).
- The official law portals and court websites stay reachable for updates.
- A GPU host is available whenever answers, full search or the courtroom are needed.
- The open-weight models used (Qwen3-Embedding-8B, Qwen3-Reranker-8B, Qwen4-35B-A3B) stay available under their
  licences. Models with a non-commercial licence are not used (jina-reranker-v2, Linq-Embed-Mistral).

## AI Models

Every model was chosen by a comparison on the project's own data (golden sets of 500 questions with known answers,
and the same 39 answer prompts for every writer), against at least one alternative. The language model has no tools:
the server retrieves the law, checks it and hands the writer one sealed packet. Full results are in
docs/MODEL-EVALUATIONS.md; the figure in Appendix B shows how the models work together.

Models in service:

| Role | Model | How it runs | Deciding result on our data |
|---|---|---|---|
| Writer (answers, courtroom) | Qwen4-35B-A3B, thinking off | 4-bit (Q4_K_M), llama.cpp, JSON-schema output, GPU host | 69 of 79 answers verified; on 40 unseen questions 36 against 34 for Qwen3.8-27B; 43 s median, 2.9 times faster (D-269); made the writer by the owner (D-278) |
| Embedder | Qwen3-Embedding-8B | 4-bit question encoder; stored as 4,096 sign bits | Best permitted embedder (.770; Urdu .956); search recall@50 .951 on the test split against .743 for bge-m3 (D-099, D-224) |
| Reranker | Qwen3-Reranker-8B | 4-bit (NF4), top 50 passages of 800 characters | NDCG@10 .531 to .775 on the test split; .832 against .822 for the runner-up (D-101, D-220) |
| Judgment paragraph chooser | Qwen3-Reranker-8B | as the reranker | Right paragraph .654 to .769 (D-176) |
| Evidence gate | Calibrated classifier over retrieval signals, with scope vetoes | Server | 170 of 195 test questions answered at .941 precision; unanswerable questions refused .952 (D-175) |
| Lexical search and citations | BM25 (pg_search) and a citation grammar | Database | 224 of 224 golden citations resolved, none wrong |
| Scanned pages | Tesseract 5, Surya-2, Qwen3-VL-8B; transcription packets read by GPT and Claude; hand reading | Batch, never on a request | A page is released only after it is checked against the image |

Models tested and not chosen:

| Role | Model | Result on our data | Why not |
|---|---|---|---|
| Writer | Qwen3.8-27B | 35 of 39 verified; 123 s median | Writer until 6 Dec; Qwen4 as accurate on unseen laws and 2.9 times faster |
| Writer | Gemma-4-31B-it | 28 of 39 | Fewer verified, slower; named backup |
| Writer | Qwen3.6-27B; Mistral-Small-3.2-24B | 14 and 12 of 39 | Wrote citations into 16 and 14 replies |
| Legal-domain models | gpt-oss-20B Indian-legal; Saul-7B; SaulLM-54B | 1, 0 and 0 of 39 | Answered from memory, wrote their own section numbers, or could not keep the output format |
| Embedder | Linq-Embed-Mistral; e5-mistral-7b; gte-Qwen2-7B; arctic-embed-l-v2; multilingual-e5-large; Qwen3-Embedding-0.6B | .754, .686, .667, .658, .604, .560 | Below Qwen3-Embedding-8B (.770); Linq non-commercial |
| Embedder (CPU) | BAAI/bge-m3 | .647; recall@50 .743 | Kept for evaluation only; the laptop's models are not used to serve (D-338) |
| Reranker | bge-reranker-v2-gemma; Qwen3-Reranker-4B; mxbai-rerank-large-v2 | .822, .782, .685 | Below .832; weak on Roman Urdu |
| Reranker (CPU) | mMiniLM distilled from the 8B; bge-reranker-v2-m3 | test .449 + 2.2; .601 but 35 s for 50 passages | Not used to serve (D-338) |
| Claim checker | ModernBERT-large-zeroshot; bge-m3-zeroshot; mDeBERTa-v3-xnli; xlm-roberta-large-xnli | AUROC .856, .766, .720, .638 on 164 claims | Each rejects correct legal claims; claims are checked by deterministic rules instead |
| Urdu translator | GemmaX2-28-9B; Gemma-4-E4B; MADLAD-400-7B; Hy-MT3-7B | recall@50 .710, .677, .645, .645 against .774 for the question as asked | No translator helped search; Urdu questions are searched as written |

Fine-tuning: the writer's LoRA fine-tune on 3,153 checked examples built from the corpus (D-319) is paused at step
110 of 198 and resumes on a new Colab account. A tuned writer replaces the base model only if it does better on
unseen laws. For Nomosphere, a separate fine-tuning set was built from transcripts of the full audio of public Supreme
Court hearings, so that the bench and counsel speak as real hearings do.

# External Interface Requirements

## User Interfaces

The app follows the project's design system (docs/12): warm parchment backgrounds, pine green and brass, Spectral for
legal text and Karla for the interface. Every screen has the same header (search, account, light or dark theme) and a
bottom bar with five tabs: Discover, Library, Judgments, Simulation and Documents. Reading screens carry a scope band
with the reading mode, the area and the date the law is read at. An abstention, an offline page or a degraded result is
shown as an outcome in plain words, never as an error.

The figures below are screenshots of the built app, in the order a user meets them. The sign-in screen comes first; it
is a proposal, drawn but not yet connected (TBD-1).

![Sign in (proposed)](docs/srs/wireframes/12-sign-in.png)

![Discover: the home screen, with Ask Nizam](docs/srs/wireframes/01-discover.png)

![Library: every law, most cited first](docs/srs/wireframes/02-library.png)

![A law: its status and the decisions that cite it](docs/srs/wireframes/03-law.png)

![A law's sections](docs/srs/wireframes/04-law-sections.png)

![Reading a section as at the chosen date](docs/srs/wireframes/05-reader.png)

![The Constitution](docs/srs/wireframes/14-constitution.png)

![Combined search](docs/srs/wireframes/15-search-lexical.png)

![Judgments: the courts held](docs/srs/wireframes/06-judgments.png)

![A court's judgments, newest first](docs/srs/wireframes/07-court.png)

![A judgment and the laws it cites](docs/srs/wireframes/08-judgment.png)

![Documents: choose a template](docs/srs/wireframes/09-documents.png)

![Filling a document](docs/srs/wireframes/10-document-form.png)

![After filling: how and where to submit](docs/srs/wireframes/11-document-checklist.png)

Nomosphere, the practice courtroom, opens from the Simulation tab as its own landscape app:

![Nomosphere: the case and the hearing menu](docs/srs/screens/20-nomosphere-menu.png)

![Nomosphere: counsel's opening submission](docs/srs/screens/21-nomosphere-submission.png)

![Nomosphere: the bench weighs the submission and questions counsel](docs/srs/screens/22-nomosphere-bench.png)

## Hardware Interfaces

- The app needs a phone with a touch screen and a network connection. The offline pack (planned) will need storage
  space for the laws downloaded (TBD-3).
- The server needs about 15 GB of disk for the database and, as a planning figure, about 14 GB of RAM.
- The GPU host needs CUDA GPUs. In testing, one session with two 16 GB T4s runs the writer at 4-bit and a second
  runs the two 8B retrieval models, one per GPU.

## Software Interfaces

| Component | Interface | Data exchanged |
|---|---|---|
| PostgreSQL 17 | SQL through psycopg | Laws, provisions, versions, judgments, vectors, answer records |
| GPU host: retrieval | HTTP, OpenAI-compatible and custom endpoints | Question text in; 8B vectors and reranker scores out |
| GPU host: writer | HTTP, OpenAI-compatible chat API (llama.cpp) | Sealed evidence packet in; structured answer with identifiers out |
| LibreOffice (optional) | Command line | Word document in; PDF and preview images out |
| Nomosphere service | HTTP JSON (/ready, /diaries, /turns, /verdict) | Submissions in; judge and counsel turns out |
| Unity courtroom (optional) | Android intent | Opens the 3D courtroom app |

## Communications Interfaces

- The app talks to the API and to Nomosphere over HTTP with JSON bodies. The API is versioned under /v1 and described
  by an OpenAPI file from which the app's client is generated.
- In testing, the server reaches the Kaggle GPU host through a token-protected tunnel and a local relay. Tokens are
  kept in files and are never logged.
- Production traffic shall use HTTPS (NFR-SEC-1).

# System Features

## Law Library

### Description and Priority

Browse every released law and read it as it stood on a chosen date, in a chosen area. Priority: High. Status: Built.
The library holds 10,809 released laws (federal 4,026, Sindh 2,004, AJK 1,443, Punjab 1,366, Balochistan 1,030, KP
911, GB 29) with 1,200,068 released provisions.

### Stimulus/Response Sequences

- The user opens Library, picks a place or kind, or types a title or subject. The system lists matching laws, most
  cited first.
- The user opens a law. The system shows its status (in force, not current, historical) and its sections.
- The user opens a section. The system shows its text as at the chosen date, with the previous and next sections.
- The user changes the date or area in the scope band. The system shows the text that applied then and there.

### Functional Requirements

REQ FR-LIB-1: The system shall list released laws filtered by place and kind, ordered by how many other laws cite them. (Built)
REQ FR-LIB-2: The system shall show each law's status at the chosen date, with "Treated as in force" where force is presumed and not verified. (Built)
REQ FR-LIB-3: The system shall show the text of a provision as it stood on the chosen date and in the chosen area, read only through the operative_provision view. (Built)
REQ FR-LIB-4: When a law's text is not known before a date, the system shall say so rather than show a later text for an earlier date. (Built)
REQ FR-LIB-5: The system shall show the Constitution by Parts, Chapters and Articles. (Built)
REQ FR-LIB-6: The system shall show, on each law and section, the judgments held that cite it. (Built)
REQ FR-LIB-7: Every law and answer page shall show the date and area it is read at (the scope band); the area chosen is remembered on the phone. (Built)
REQ FR-LIB-8: The system shall show, for each region, its heritage and the laws that protect it, each read in its own territory. (Built, priority Low)

## Combined Search

### Description and Priority

One search box in the header searches laws by words (BM25), by meaning (8B embeddings) and by citation, and ranks the
results together. Priority: High. Status: Built.

### Stimulus/Response Sequences

- The user types words or a citation such as "section 302 PPC". A citation goes straight to the provision; other text
  is searched by words and meaning, reranked, and shown with judgments in a separate list.
- If the GPU host is down, the system searches by words only and says so in plain words.

### Functional Requirements

REQ FR-SRCH-1: The system shall resolve a recognised citation directly to its provision without a model. (Built)
REQ FR-SRCH-2: The system shall combine word search and meaning search, only over law in force at the chosen date and area, and rerank the top 50 passages with the 8B reranker. (Built)
REQ FR-SRCH-3: The system shall understand Roman Urdu and Urdu legal terms through an alias index and spelling-variant folding. (Built)
REQ FR-SRCH-4: When the GPU host is unavailable, the system shall fall back to word search and tell the user that results may be less complete. (Built)
REQ FR-SRCH-5: The system shall show judgments matching the query apart from the laws. (Built)

## Ask Nizam

### Description and Priority

The user asks a legal question in their own words. The system finds the law, checks that it is enough, and writes a
plain answer in which every sentence is linked to a provision. Priority: High. Status: Built. Appendix B shows
the flow ("how an answer is given") and the models.

### Stimulus/Response Sequences

- The user types a question and may choose an area and a reading mode.
- The system retrieves the provisions in force on the date. The gate decides whether they are enough.
- If not, the system abstains: it says what it searched and shows the nearest provisions apart from any answer.
- If so, the writer drafts an answer from the evidence only. Checks verify every claim. Citations are rendered from the
  database. The user taps a numbered source to read it.

### Functional Requirements

REQ FR-ASK-1: The system shall answer only from provisions retrieved for the question; it shall never answer from model memory. (Built)
REQ FR-ASK-2: The system shall abstain when the calibrated gate does not pass, and shall show what it searched and the nearest provisions. (Built)
REQ FR-ASK-3: The writer shall emit identifiers only; every section number, citation and date shown shall be rendered from database records. (Built)
REQ FR-ASK-4: Every claim shall be checked against its cited source (schema, rules and advice checks) before it is shown; a reply that fails shall not be shown. (Built)
REQ FR-ASK-5: The system shall store, for every answer, the question, filters, retrieved items with scores, gate decision, prompt hash, model version and check results. (Built)
REQ FR-ASK-6: With no area chosen, the system shall answer from every area found, each rule under its own law. (Built)
REQ FR-ASK-7: The reading mode shall set the depth of the answer without changing the law used. (Built)
REQ FR-ASK-8: A question about judgments shall be routed to precedent search, never answered from statutes. (Built)
REQ FR-ASK-9: When the writer is unavailable, the system shall say so and shall not answer by another path. (Built)
REQ FR-ASK-10: Where the answer depends on a fact the question does not give, the system shall list the questions that fact raises. (Built)
REQ FR-ASK-11: A judgment paragraph shall be cited in an answer only when the precedent gate finds that it concerns the same situation. (Built)
REQ FR-ASK-12: A question about arrest, bail, eviction, custody, a deadline or violence shall be marked for escalation, with the reason, in the answer record. (Built on the server; shown in the app: Planned)
REQ FR-ASK-13: Questions in Urdu script or Roman Urdu shall be searched and answered as written, without a translation step; the answer is in English (Built). An Urdu rendering of the answer is TBD-6.

## Judgments and Precedent

### Description and Priority

Read judgments of twelve courts, the laws each one cites, and the decisions citing a law. Priority: High. Status: Built.
64,273 judgments are released (Sindh High Court 45,615, Lahore 8,063, Supreme Court 3,205, Islamabad 2,736, Peshawar
2,679, AJK Supreme Court 673, GB Supreme Appellate Court 632, Federal Shariat Court 281, AJK High Court 203, Federal
Constitutional Court 134, Balochistan 30, GB Chief Court 22).

### Stimulus/Response Sequences

- The user opens Judgments and picks a court, or describes a dispute. The system lists judgments, newest first or by
  relevance.
- The user opens a judgment. The system shows its details, the laws it cites (as they stood on the decision date) and
  its full text.

### Functional Requirements

REQ FR-JDG-1: The system shall list each court with the number and years of judgments held. (Built)
REQ FR-JDG-2: The system shall link each judgment's statute citations to the provision as it stood on the decision date. (Built)
REQ FR-JDG-3: The system shall search judgments by a described situation. (Built)
REQ FR-JDG-4: The system shall withhold names that the law requires to be withheld. (Built)
REQ FR-JDG-5: An outcome read by machine shall never be shown as a fact. (Built)
REQ FR-JDG-6: The system shall show a judgment's summary only when it was made once, passed every check and is stored; each point cites its paragraph, and a summary not yet ready is said so. (Built)
REQ FR-JDG-7: The system shall show a judgment's appeal history and the later judgments that cite it, with a note of what the collection covers. (Built)
REQ FR-JDG-8: Whether a judgment binds a court shall follow dated rules read from the Constitution; judgments that bind the chosen forum rank higher in precedent search. (Built)
REQ FR-JDG-9: A judgment's words striking down a provision, or declaring it repugnant, shall stop that provision being served only after a lawyer verifies them. (Built)

## Document Factory

### Description and Priority

Fill a reviewed legal document template with the user's own facts, download it, and follow a checklist of what to do
next, including where and how to submit it. Priority: Medium. Status: Built. 44 templates in 9 categories are served,
each approved by a named reviewer. The model writes nothing in a document.

Under development: typesetting with XeLaTeX for Urdu and mixed-direction documents (docs/06, TBD-5), more templates,
and submission guides for Sindh, Khyber Pakhtunkhwa and Balochistan (TBD-4; only Punjab has guide data now; the
others say so).

### Stimulus/Response Sequences

- The user picks a template, fills the form and creates the document. The server checks each field and fills the
  template.
- The user downloads a Word file, or a PDF and a preview where the server has LibreOffice.
- The user opens the checklist and chooses a province. The system lists the steps that apply, with sources.

### Functional Requirements

REQ FR-DOC-1: The system shall serve only templates approved by a named reviewer. (Built)
REQ FR-DOC-2: The system shall validate every field and name the field that is wrong, without repeating its value. (Built)
REQ FR-DOC-3: The system shall fill the template deterministically: the same values give the same document. (Built)
REQ FR-DOC-4: The system shall not store or log the values a user types. (Built)
REQ FR-DOC-5: The system shall give a checklist of applicable steps (stamp paper, signing, witnesses, attestation, where to submit) with their sources. (Built)
REQ FR-DOC-6: Where a fact (a fee, a stamp value) is not known, the checklist shall say so rather than guess. (Built)
REQ FR-DOC-7: Administrators shall upload, review, replace and remove templates with an admin token. (Built)
REQ FR-DOC-8: The system shall typeset Urdu and mixed-direction documents. (Planned, TBD-5)

## Nomosphere Courtroom Simulation

### Description and Priority

The user argues a fictional case as counsel in a 3D courtroom. The built-in case is the appeal Ahmed Khan v. The
State; further practice cases (criminal, family, labour and commercial) can be chosen, and new ones made in the case
builder. An AI judge and opposing counsel respond, citing only the case packet and the law corpus. Priority: Low.
Status: Built.

### Stimulus/Response Sequences

- The user opens Simulation, chooses a case and begins the hearing. The system checks that the courtroom model is
  ready.
- The user types or speaks a submission. The judge and opposing counsel reply; any law cited is quoted from the corpus.
  The case file, case diary and hearing transcript are open throughout.
- When arguments close, the user asks for the judgment, which is labelled as practice, not a prediction.

### Functional Requirements

REQ FR-SIM-1: The system shall run a hearing in turns between the user, the judge and opposing counsel. (Built)
REQ FR-SIM-2: Law cited in a hearing shall be quoted from the corpus, not from model memory. (Built)
REQ FR-SIM-3: The verdict shall be presented as practice feedback, never as a prediction of a real case. (Built)
REQ FR-SIM-4: When the model is not ready, the system shall say so and offer to check again. (Built)
REQ FR-SIM-5: The user may open the optional 3D courtroom app if it is installed. (Built)
REQ FR-SIM-6: The user shall be able to choose a practice case or build a new one; every case is fictional and labelled so. (Built)
REQ FR-SIM-7: The user shall be able to speak a submission, and to read the case file, the case diary and the transcript of the hearing so far. (Built)

## Accounts

### Description and Priority

Sign in to keep one's own laws, questions and documents across devices. Priority: Medium. Status: Planned. The sign-in
screen is designed (section 3.1); the sign-in method is not yet chosen (TBD-1). Reading laws and judgments shall never
require an account.

### Stimulus/Response Sequences

- The user opens Account and signs in or creates an account.
- Signed in, the user saves a law, a question or a document's facts, and finds them later on any device.
- The user deletes the account, and the system deletes everything it holds for that user.

### Functional Requirements

REQ FR-ACC-1: The system shall let a user create an account and sign in by the method chosen in TBD-1. (Planned)
REQ FR-ACC-2: A signed-in user shall be able to save laws and judgments. (Planned)
REQ FR-ACC-3: A signed-in user shall be able to keep the history of their questions and answers. (Planned)
REQ FR-ACC-4: A signed-in user shall be able to save a matter's facts and document values and update them later. (Planned)
REQ FR-ACC-5: Deleting an account shall delete all data held for it. (Planned)
REQ FR-ACC-6: Every reading function shall work without signing in. (Built)

## Offline Pack

### Description and Priority

Download a signed pack of laws to the phone and read and search them without a network. Priority: Medium. Status:
Planned.

### Stimulus/Response Sequences

- The user downloads the pack for the areas they choose.
- Offline, the user browses, searches by title and words, and reads laws; each page shows the pack's date.
- Ask Nizam, judgments, documents and the courtroom say that they need a connection.

### Functional Requirements

REQ FR-OFF-1: The system shall build a signed pack of released laws and verify its signature on the phone before use. (Planned)
REQ FR-OFF-2: Offline, the app shall browse, search and read the laws in the pack. (Planned)
REQ FR-OFF-3: Every offline page shall show the pack's build date. (Planned)
REQ FR-OFF-4: Functions that need the server shall say so offline instead of failing. (Planned)

## Corpus Pipeline and Release

### Description and Priority

Collect laws and judgments from official websites, extract and segment them, check them, and release them to the
database. Priority: High. Status: Built. Appendix B shows the flow and the states of a law.

### Stimulus/Response Sequences

- Scrapers fetch documents and record each source. Text is extracted with PyMuPDF; scanned pages are read by OCR
  (Tesseract, Surya, Qwen3-VL) and corrected through AI transcription (GPT and Claude) and by hand.
- The segmenter builds each law's tree of provisions; recorders add status, dates and repeals.
- The audit runs; a failing law is held and repaired. A passing law is released, embedded on the GPU host and served.

### Functional Requirements

REQ FR-ADM-1: The system shall record, for every document, its source address, fetch time and checksum. (Built)
REQ FR-ADM-2: Re-extracting a document shall retire the previous version, never overwrite it. (Built)
REQ FR-ADM-3: No law shall be released unless every audit criterion passes (59 criteria, all passing on 3 December 2026). (Built)
REQ FR-ADM-4: Judgment citations of statutes shall be linked at the decision date. (Built)
REQ FR-ADM-5: Scanned laws shall wait for OCR and checking before release. (Built)
REQ FR-ADM-6: Exact duplicate laws shall be linked to one copy and served through it. (Built)
REQ FR-ADM-7: Every law and judgment not yet added shall be listed with the reason and what it needs (the pending register). (Built)

# Other Nonfunctional Requirements

## Performance Requirements

Measured on the testing setup (laptop server, Kaggle 2x T4 GPU host). Production figures depend on TBD-2.

| ID | Requirement | Measured | Status |
|---|---|---|---|
| NFR-PERF-1 | Reading a provision's text shall take under 1 s on the server | about 10 ms in the database | Met |
| NFR-PERF-2 | A search shall return within 10 s when warm | about 8.6 s warm | Met on test host |
| NFR-PERF-3 | A new written answer shall arrive within 60 s | writer median 50 s plus retrieval; about 2.5 min end to end through the testing tunnel | Not met on test host |
| NFR-PERF-4 | A repeated question shall be answered from the reply cache at once, while the corpus and code are unchanged | cache keyed on corpus and code versions (D-341) | Met |
| NFR-PERF-5 | The app shall keep every frame under 16.7 ms while scrolling a law | reader: none over; section list: 8-13 of about 790 frames over (17 Nov 2026) | Partly met |

## Safety Requirements

The harm to avoid is a person acting on wrong law. These requirements prevent it:

- **NFR-SAF-1:** No answer shall be shown without a passing gate; an abstention is shown instead. Measured on the test
  split: answered precision .941 (170 of 195 passed, D-175); unanswerable questions refused .952.
- **NFR-SAF-2:** No citation shall be produced by a model (FR-ASK-3). Measured: 192 of 192 claims rendered from records
  in the 39-question end-to-end run (D-239).
- **NFR-SAF-3:** A repealed, not-yet-commenced or out-of-area provision shall never be served as operative (FR-LIB-3).
- **NFR-SAF-4:** Answers shall state what the law provides and shall never advise the user what to do in their own
  matter. An advice check (T4) blocks advice.
- **NFR-SAF-5:** Every generated surface shall carry a notice that it is information, not legal advice.
- **NFR-SAF-6:** A failure shall only narrow what the system does, and say so: no failure may lower the gate's
  threshold, skip a check or answer by another route. Search without the GPU host is labelled as word search only.
- **NFR-SAF-7:** A law whose text is not known before a date shall never be served for that earlier date (FR-LIB-4).

Known gap: strict abstention precision is .74 on test (D-180) against a target of .90; the gate refuses some answerable questions. The
remedy is more annotated test data, never a lower threshold.

## Security Requirements

- **NFR-SEC-1:** Production traffic shall use HTTPS. (Planned)
- **NFR-SEC-2:** Secrets (API tokens, Kaggle and tunnel tokens, the template admin token) shall be kept in files or a
  secret store, never in code, logs or commits. (Built)
- **NFR-SEC-3:** The application's database role shall have no write access to corpus tables. (Planned)
- **NFR-SEC-4:** Account passwords and tokens, once accounts are built, shall follow current OWASP guidance; tokens
  shall be kept in the phone's secure keystore. (Planned)
- **NFR-SEC-5:** Every upload of project data to a GPU host shall be private. (Built)
- **NFR-SEC-6:** Retrieved law and judgment text shall be treated as data in the prompt; the writer shall have no
  tools, network or database access, and never receives a secret. (Built)
- **NFR-SEC-7:** Template upload, review and removal shall require the administrator token. (Built)
- **NFR-SEC-8:** Names in sexual-offence, minor, family and medical judgments shall be withheld, and a search naming
  a withheld person shall not find the judgment (FR-JDG-4). (Built)

## Software Quality Attributes

- **Correctness:** the corpus audit (59 criteria) passes; character recall and precision of extraction are at least
  0.999 against an independent extractor.
- **Accuracy (test split, scored once):** search recall@50 .951 (target .90); reranked NDCG@10 .775 (target .75);
  answered precision .941; every citation in 192 of 192 checked claims rendered from records.
- **Replayability:** every answer can be reconstructed from its stored record (FR-ASK-5).
- **Maintainability:** the layer rule is checked in code; the schema lives in migrations (0000-0157) in git; diagrams
  are generated from text, the data models from the live schema.
- **Testability:** the server and app have automated tests; the app's tests compare screens with reference images.
- **Portability:** the database moves between machines by dump or byte-exact copy (./nz export and ./nz restore).
- **Usability:** touch targets at least 48 dp; light and dark themes; reduced motion is honoured. The app's own text
  is in English (an Urdu interface is TBD-8) and questions are typed (spoken questions are TBD-7).

## Business Rules

- **BR-1:** The system gives legal information, not legal advice. Only licensed advocates practise law.
- **BR-2:** Released legal evidence is append-only: a correction retires the old version and adds a new one.
- **BR-3:** Only official government and court texts are stored; reporter headnotes and editorial text are not.
- **BR-4:** Supreme Court judgment text taken from its website, which opts out of AI training, is never used to train a
  model.
- **BR-5:** Only administrators release laws and approve document templates.
- **BR-6:** Laws whose force is not verified are presumed in force and labelled so.

# Other Requirements

- **Language:** questions may be asked in English, Urdu or Roman Urdu. Statutory text is shown in its enacted language.
  Section numbers always use Western digits.
- **Legal:** the platform states the date and area every law is read at, and the sources of every answer.
- **Data:** the database is PostgreSQL 17; every schema change is a migration in git; the database image is pinned so
  that a laptop and a server cannot differ.

#A Appendix A: Glossary

| Term | Meaning |
|---|---|
| Abstention | The system's refusal to answer when the law found is not enough; shown with what was searched |
| As at a date | Reading a law as it stood on a given date |
| BM25 | A ranking method for word search |
| Embedding | A vector that represents the meaning of a text, used for meaning search |
| Gate | The calibrated check that decides whether retrieved law is enough to answer |
| GPU host | The machine with GPUs that runs the AI models |
| INV-1 to INV-5 | The five system invariants (section 2.5) |
| OCR | Optical character recognition: reading text from scanned pages |
| operative_provision | The database view that returns only provisions in force at a date and in an area |
| Precedent | Earlier judgments that bear on a question |
| Provision | A citable unit of law: a section, sub-section, Article, clause or schedule entry |
| RAG | Retrieval-augmented generation: writing an answer from retrieved text |
| Reranker | A model that re-orders search results by relevance |
| Released | A law or judgment that passed every check and is served |
| VLM | Vision-language model, used here to read scanned pages |

#A Appendix B: Analysis Models

![Class diagram: the domain model](docs/srs/figures/03-class.png)

![Entity-relationship diagram: laws (generated from the live schema)](docs/srs/figures/04a-erd-laws.png)

![Entity-relationship diagram: judgments (generated from the live schema)](docs/srs/figures/04b-erd-judgments.png)

![Entity-relationship diagram: answer records (generated from the live schema)](docs/srs/figures/04c-erd-answers.png)

![Sequence diagram: search and read a law](docs/srs/figures/05a-seq-search-read.png)

![Sequence diagram: prepare a document](docs/srs/figures/05b-seq-document.png)

![Sequence diagram: a Nomosphere hearing](docs/srs/figures/05c-seq-nomosphere.png)

![Activity diagram: how an answer is given, part 1: from the question to the gate](docs/srs/figures/06a1-activity-answer.png)

![Activity diagram: how an answer is given, part 2: from the gate to the answer](docs/srs/figures/06a2-activity-answer.png)

![Activity diagram: the corpus pipeline, part 1: acquiring and reading a law](docs/srs/figures/06b1-activity-corpus.png)

![Activity diagram: the corpus pipeline, part 2: segmenting, auditing and releasing a law](docs/srs/figures/06b2-activity-corpus.png)

![State machine: an answer](docs/srs/figures/07a-state-answer.png)

![State machine: a law](docs/srs/figures/07b-state-law.png)

![Component diagram](docs/srs/figures/09-component.png)

![Deployment diagram](docs/srs/figures/10-deployment.png)

![The AI models and how they work together](docs/srs/figures/11-ai-models.png)

#A Appendix C: To Be Determined List

1. **TBD-1:** the sign-in method for accounts.
2. **TBD-2:** production hosting: cloud GPU servers or the team's own hardware, and the application server.
3. **TBD-3:** the offline pack's areas and size on the phone.
4. **TBD-4:** submission-guide data for Sindh, Khyber Pakhtunkhwa and Balochistan.
5. **TBD-5:** Urdu and mixed-direction typesetting of documents (XeLaTeX or an equally tested engine).
6. **TBD-6:** Urdu answers: how verified English claims are rendered in Urdu (by the writer or a translation model),
   shown beside the enacted English text and labelled as explanation, and checked by a native Urdu reader first.
7. **TBD-7:** spoken questions: on-device speech-to-text for Urdu and Roman Urdu; the engine is not chosen.
8. **TBD-8:** an Urdu user interface (the app's own text is in English today).
9. **TBD-9:** release of the 874 AJK and 151 Gilgit-Baltistan laws held only as scans, once their OCR is checked.

#A Appendix D: Advocate Interviews

Four practising advocates were interviewed in semi-structured interviews about how they research and draft, where
current tools (PakLawSite, ChatGPT) fail them, and what would make them trust an AI tool. Interviewees are identified
by number only, because consent to publish names was not recorded.

| ID | Interviewee | Main points |
|---|---|---|
| ID-1 | Practising advocate | Keyword search fails on a sentence and on spelling mistakes; references do not always match the report; wants to save a matter and update its facts; hesitant to let AI draft; unreported judgments are slow to obtain |
| ID-2 | Practising advocate | ChatGPT makes mistakes, so every reference is checked by hand; no search with spelling mistakes; AI drafts the prayer poorly |
| ID-3 | Advocate, 6 years' experience | AI citations are always wrong; answers too brief or drafts too detailed; wants the laws behind a proposition and advice on presenting a case; AI should not control the lawyer |
| ID-4 | Advocate, 3 years' experience | AI answers are long and irrelevant; reported judgments do not exist; wants relevant citations and judgments, a prediction of the next proceeding and advice on presenting the case |

Each finding was checked against the built system:

| # | Finding | Interviews | Decision | How it is met |
|---|---|---|---|---|
| F-1 | AI tools invent or misquote citations and judgments | All | Adopted | Citations rendered from records (FR-ASK-3); every claim checked (FR-ASK-4); judgments only from those held |
| F-2 | Keyword search fails on a sentence | ID-1 | Adopted | Combined word and meaning search (FR-SRCH-2); Ask Nizam |
| F-3 | Search fails on misspelled words | ID-1, ID-2 | Partly adopted | Roman Urdu spelling variants folded; meaning search does not rely on exact words; no general spelling correction yet |
| F-4 | Answers too long or too short | ID-3, ID-4 | Adopted | Reading modes set answer depth (FR-ASK-7) |
| F-5 | Wants the laws behind a proposition, with citations and judgments | ID-3, ID-4 | Adopted | Judgment-to-law links at the decision date; decisions citing a law or section (FR-LIB-6, FR-JDG-2) |
| F-6 | Unreported judgments are slow to obtain | ID-1 | Adopted | 64,273 judgments collected from twelve court websites |
| F-7 | AI drafting needs many corrections; lawyers want control | ID-1, ID-2, ID-3 | Adopted | Reviewed templates filled with the user's own facts; no AI writing in documents; editable Word output |
| F-8 | Save a matter and update its facts | ID-1 | Planned | With accounts (FR-ACC-4) |
| F-9 | The tool must assist, not control | ID-1, ID-3 | Adopted | Information register and advice check (NFR-SAF-4, BR-1) |
| F-10 | Predict the next proceeding; advise on presenting a case | ID-3, ID-4 | Not adopted | Outside the information-only rule (BR-1). Nomosphere offers practice; its verdict is labelled practice, not prediction (FR-SIM-3) |

#A Appendix E: Team Contributions

Each member owned one part of the system end to end, and each built that part's screens in the app; the AI models
and the fine-tuning data were shared. All four worked from September 2026. The main repository's git record (28 August
to 9 December 2026) holds 394 commits by Bilal Ahmad Sheikh; Muhammad Ammar and Muhammad Muzzammil Idrees built their
parts on their own branches from September and merged them between 5 and 8 December (19 commits at the merge); Wali
Mohammad Khan's scrapers and collected sources entered the repository through the shared corpus commits. Decisions are numbered in docs/DECISION-LOG.md (D-001 to D-343).

**Wali Mohammad Khan (2023756): sources and collection**

- Found the official source for every law and court: Pakistan Code, the four provincial codes, the Sindh Urdu and
  Sindhi texts, the ICT, AJK and Gilgit-Baltistan assemblies and gazettes, and the websites of twelve courts.
- Built the scrapers in data/: the statute scrapers for the federal and provincial codes, and the judgment scrapers
  for the Supreme Court, Federal Shariat Court, Federal Constitutional Court, the five High Courts and the AJK and
  Gilgit-Baltistan courts.
- Collected the statute PDFs (10,887 source observations) and the judgments (64,273 released from 12 courts) and
  recorded each source's details: address, date of capture and file hash, so every law and judgment can be traced to
  where it came from (FR-ADM-1). Recorded each source's terms, including the Supreme Court website's opt-out from AI training
  (BR-4), and kept reporter headnotes out (BR-3).

**Bilal Ahmad Sheikh (2023162): database, corpus processing and the answer pipeline**

- Designed the architecture (seven layers, five invariants; D-001 to D-012) and the PostgreSQL database: 158
  migrations, laws as dated provisions served through operative_provision, judgments, paragraphs, citations, appeal
  chains and the answer record.
- Turned the collected files into the released corpus: text extraction, OCR and VLM reading of scanned pages, the
  segmenter for Pakistani numbering, amendment and repeal evidence, currency of every law, judgment parsing and
  privacy, and the audit of 59 criteria that every release must pass.
- Built retrieval and generation: BM25 and the two vector stores, the citation fast path, fusion, the reranker, the
  calibrated gate, the judgment search with the binding vote, the sealed packet, the prompt compiler, the claim checks
  and the replay record; and the 500-case golden sets that measure them.
- Built the API (law library, search, answers, precedent), the Flutter app shell and its Discover, Library, Judgments
  and Ask Nizam screens, the Kaggle live-serving scripts, the teammate database kit and the writer's fine-tune.

**Muhammad Muzzammil Idrees (2023481): the document factory**

- Researched which legal documents matter most to citizens and advocates, why each is needed, and what each must
  contain to be accepted officially; this chose the documents the factory covers.
- Collected the legal document forms and wrote the 44 templates in 9 categories, each with its fields, a named
  reviewer and a checklist.
- Built the factory end to end: the backend (/v1/documents routes, nizam.domain.documents and the data pack), the
  filling method that puts the user's facts into the template without AI writing, Word and PDF output, paper sizes,
  in-app preview and the step-by-step submission procedure with Punjab's guide data (D-320 to D-322).
- Built the Documents section of the app (search, form, checklist, saved documents) and the home documents card, and
  wrote the factory's guide (docs/FEATURE_DOCUMENTATION.md).

**Muhammad Ammar (2023375): Nomosphere, the courtroom simulation**

- Transcribed the full audio of publicly available Supreme Court hearings and built from it a fine-tuning dataset
  for the simulation, so the bench and counsel speak as real hearings do.
- Designed the hearing: the built-in appeal (Ahmed Khan v. The State, Criminal Appeal 247/2026, Lahore High Court),
  the practice cases and the case builder for new ones, the roles of bench and opposing counsel, turns, the hearing
  transcript, adjournment and the practice verdict, each kept to its case packet.
- Built the courtroom service (/ready, diaries, turns, verdict), its quotation of statutes from the released corpus,
  the fixes for repeated bench replies and false concessions, and the run monitor (append-only log, optional HMAC).
- Built the Simulation section of the app, the Unity 3D courtroom and its Android build, voice in the courtroom, the Kaggle live launcher with its tunnel
  time limit, and the app's entry points: the 4K intro on Discover, Choose Case and the app theme (D-323 to D-332).

**All members**

- Researched the AI models together and tested the candidates on the project's own data (section 2.8); the results
  and choices are in docs/MODEL-EVALUATIONS.md.
- Contributed examples to the writer's fine-tuning set (3,153 examples, D-319) and ran Kaggle sessions on six
  accounts for embedding, reranking and live serving.
- Each member built their own section of the app from September; the sections were combined into one app on 7 and 8
  December 2026.

#A Appendix F: Requirement-to-Design Mapping

Each row starts from a feature a user sees and its requirements, then names the part of the design that delivers it,
where that part is built, and the diagrams in this document that show it.

| Feature and requirements | How the design meets them | Where it is built | Diagrams |
|---|---|---|---|
| Law Library (FR-LIB-1 to 8; NFR-SAF-3, 7) | Every law is read through one database view, operative_provision, which returns only the text in force on the chosen date and in the chosen area; the Library screens show it under the scope band | Code: nizam/storage/library_read.py, nizam/api/library.py. API: /v1/law/* | Architecture; class; ERD: laws; sequence: search and read; state: a law |
| Combined Search (FR-SRCH-1 to 5) | A citation goes straight to its provision; other text is searched by words and by meaning, merged, and reranked by the 8B reranker on the GPU host; without the GPU host, words only, and the screen says so | Code: nizam/retrieval/ (query, candidates, rerank). API: /v1/search, /v1/citations/resolve | Component; AI models; sequence: search and read |
| Ask Nizam (FR-ASK-1 to 13; NFR-SAF-1, 2, 4, 6) | The gate decides whether the law found is enough; if it is, the writer gets one sealed packet and returns identifiers only, every claim is checked, and citations are filled in from the database; every answer is stored for replay | Code: nizam/retrieval/gate.py and assembly.py, nizam/generation/. API: /v1/answers | Activity: how an answer is given; state: an answer; AI models; ERD: answer records |
| Judgments and Precedent (FR-JDG-1 to 9) | Judgments, paragraphs and statute links are stored and linked at the decision date; precedent search ranks binding courts higher; summaries are stored only after they pass every check | Code: nizam/retrieval/precedent.py, nizam/domain/precedent/. API: /v1/precedent/* | ERD: judgments; class; component |
| Document Factory (FR-DOC-1 to 8) | Reviewed templates are filled with the user's values by fixed rules, with no AI writing; each field is validated; the checklist and submission guide come from recorded sources | Code: nizam/domain/documents/, nizam/api/documents.py. API: /v1/documents/* | Sequence: prepare a document; component |
| Nomosphere (FR-SIM-1 to 7) | A courtroom service runs the hearing from each case packet and quotes law from the corpus; the Unity app is the 3D courtroom on the phone | Code: simulation/service/, unity/. API: Nomosphere /ready, /turns, /verdict | Sequence: a Nomosphere hearing; deployment |
| Accounts (FR-ACC-1 to 6) | Planned: sign-in and saved items; built now: every reading function works without an account | Sign-in screen designed; method not chosen (TBD-1) | Use case; sign-in screen (section 3.1) |
| Offline Pack (FR-OFF-1 to 4) | Planned: a signed SQLite copy of the laws on the phone | Not built yet (TBD-3) | Deployment |
| Corpus Pipeline (FR-ADM-1 to 7) | Scrapers record every source; text is extracted or read by OCR, segmented into provisions, audited against 59 criteria, and only then released | Code: nizam/corpus/, tools/, the ./nz audit command | Activity: the corpus pipeline; state: a law; ERD: laws |
| Performance, security and quality (section 5) | The GPU host runs the models; answers and searches are cached; secrets stay in files; each layer calls only the layer below | Code: nizam/inference/, nizam/storage/generation_record.py | Deployment; architecture; ERD: answer records |

#A Appendix G: Project Management and Work Breakdown

**Process.** The work followed the layer order L1 corpus, L2 storage, L3 retrieval, L4 generation, L5 services, L6
API, L7 app, one small component at a time, finished and tested before the next began (D-012). Every design choice
and owner ruling was written in the decision log in the same change that made it. Each member worked on a branch and
the branches were merged into main; the database was shared as a tested teammate kit (D-087, D-262). A change to the
corpus had to pass the audit (59 criteria) and a change to retrieval had to be measured on the golden sets. GPU work
ran on Kaggle (six accounts, two sessions each) and the fine-tune on Colab.

**Tools.** The first distribution of tasks among the four members was planned in Notion. From then on GitHub was the
project management tool: a GitHub Projects board ([Nizam-e-Qanoon: work breakdown](https://github.com/users/bilalahmadsheikh/projects/1), public
and linked to the repository) holds every work package below with its owner, dates and status;
the repository holds the code, the documents and this SRS; each
member's work is a branch, merged into main when it passes its tests; every commit is dated and names its author and
the decision it carries out, so the table below is read from the commit history. The decision log (docs/DECISION-LOG.md)
records each task's decision, owner ruling and result. Kaggle and Colab run the GPU work.

**Allocation.** Each member owned the part they built from the start: Wali the sources, Bilal the database, corpus
and answer pipeline, Muzzammil the document factory, Ammar Nomosphere, each with its section of the app, worked on in
parallel from September. Model research and fine-tuning data were shared.

**Completed work.** Dates are from the decision log and the git history.

| ID | Work package | Owner (support) | Dates | Output | Decisions |
|---|---|---|---|---|---|
| 1 | Architecture, invariants and the specification documents (01 to 13) | All | 28 to 30 Aug | Seven layers, five invariants, ADR index | D-001 to D-012 |
| 2 | Source survey and scrapers for the federal and provincial codes | Wali | Aug to Sep | Statute PDFs for five places | D-009 |
| 3 | Extraction, segmentation, audit and release of the statute book | Bilal (Wali) | Sep to Oct | Released laws; audit criteria | D-013 to D-023 |
| 4 | Simulation fine-tuning set: full audio of public Supreme Court hearings transcribed | Ammar | Sep to Oct | Hearing transcripts and a fine-tuning set for the bench and counsel | Before the merge (D-323) |
| 5 | Document research: which legal documents matter, why, and what each must contain to be accepted officially | Muzzammil | Oct to Nov | The documents the factory covers, with their official requirements | Before the merge (D-320) |
| 6 | Data layer: dated provisions, operative_provision, amendments, repeals, currency | Bilal | 11 to 17 Nov | Laws served as at a date and place | D-024 to D-051 |
| 7 | ICT, AJK and Gilgit-Baltistan sources and landing | Wali (Bilal) | 14 to 15 Nov | Three more places | D-032 to D-036 |
| 8 | Golden sets 1 to 10 (500 cases) | All | 16 to 21 Nov | Test and development splits | D-045, D-104 |
| 9 | First app slices: library and reader | Bilal | 17 to 18 Nov | Library on the emulator | D-052 onwards |
| 10 | Retrieval: BM25, two vector stores, reranker, gate, assembly | Bilal | 19 to 21 Nov | retrieve() closed for the statute book | D-097 to D-112 |
| 11 | Judgment scrapers for twelve courts | Wali | 22 to 26 Nov | 64,273 judgments collected | D-116 to D-146 |
| 12 | Judgments in the database: cases, paragraphs, citations, appeal chains, treatments, search | Bilal (Wali) | 22 to 28 Nov | Precedent search with the binding vote | D-116 to D-183 |
| 13 | Nomosphere on the mobile app: Unity 3D courtroom, courtroom service, practice cases and case builder, hearing transcript, voice, verdict, Simulation section | Ammar | 1 Nov to 8 Dec | The full courtroom simulation in the app | D-323 to D-332 |
| 14 | Generation G0 to G2: packet, contract, prompt compiler, checks, replay record | Bilal | 29 Nov | Sealed answer pipeline | D-187 to D-202 |
| 15 | Model research and bake-offs (writers, embedders, rerankers, checkers, OCR) | All | 30 Nov to 6 Dec | Models chosen; Qwen4 the writer | D-212, D-267, D-278 |
| 16 | Fine-tuning data and the writer's LoRA run | All | 1 to 8 Dec | 3,153 examples; run at step 110 of 198 | D-234, D-271, D-319 |
| 17 | Document factory: 44 templates built, filling method, backend, Documents section, submission guides | Muzzammil | 1 to 8 Dec | 44 templates in 9 categories | D-320 to D-322 |
| 18 | Judgment summaries and the precedent gates | Bilal | 6 to 8 Dec | Verified stored summaries | D-288 to D-302 |
| 19 | Integration and live serving: answers API, cache, area filter, Kaggle relay | All | 7 to 8 Dec | App answering live on Qwen4 | D-333 to D-337 |
| 20 | This SRS | All | 9 Dec | Version 2.0 | D-342, D-343 |

The same work packages on the GitHub Projects board, each with its owner, status and dates:

![The GitHub Projects board: every work package with its owner, status and dates](docs/srs/screens/30-project-board.png)
