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

- **Supervisors and the evaluation panel:** sections 1 and 2, then the diagrams in Appendix B.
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

| Reference | Location |
|---|---|
| IEEE SRS template (as supplied by the course) | srs_template-ieee (official).doc |
| Master architecture, docs 01-13 of the project | docs/ in the project repository |
| Decision log, D-001 to D-343 | docs/DECISION-LOG.md |
| Database state (generated from the live database) | docs/DATABASE-STATE.md |
| Retrieval state and measurements | docs/RETRIEVAL-STATE-2026-11-21.md |
| Document factory guide | docs/FEATURE_DOCUMENTATION.md |
| Nomosphere integration | docs/NOMOSPHERE-INTEGRATION.md, simulation/README.md |
| Diagram sources (PlantUML) and app screenshots | docs/srs/diagrams/, docs/srs/wireframes/ |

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
- **Nomosphere:** practise arguing a fictional appeal before an AI judge and opposing counsel.
- **Accounts (planned):** sign in to keep saved laws, questions and documents.
- **Offline pack (planned):** read and search laws without a network connection.
- **Corpus pipeline:** collect, extract, segment, check and release laws and judgments.

![Use case diagram](docs/srs/figures/02-use-case.png)

## User Classes and Characteristics

| User class | Characteristics | Main functions |
|---|---|---|
| Citizen | Little legal knowledge; may prefer Urdu or Roman Urdu; uses a phone | Ask Nizam, documents, reading the law |
| Law student | Learning to find and read law | Library, search, judgments, Nomosphere |
| Lawyer | Needs exact provisions and judgments quickly | Search, library, judgments, documents |
| Judge | Needs the law as it stood on the date of the facts, and the precedent | Library as at a date, judgments |
| Administrator (team) | Technical; maintains the corpus and the templates | Release laws and judgments, review templates |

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
  text is never used to train a model, because the court's website forbids it.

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
  licences.

# External Interface Requirements

## User Interfaces

The app follows the project's design system (docs/12): warm parchment backgrounds, pine green and brass, Spectral for
legal text and Karla for the interface. Every screen has the same header (search, account, light or dark theme) and a
bottom bar with five tabs: Discover, Library, Judgments, Simulation and Documents. Reading screens carry a scope band
with the reading mode, the area and the date the law is read at. An abstention, an offline page or a degraded result is
shown as an outcome in plain words, never as an error.

The figures below are screenshots of the built app. The sign-in screen is a proposal; it is drawn but not connected.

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

![Nomosphere, the practice courtroom](docs/srs/wireframes/13-simulation-offline.png)

![Sign in (proposed)](docs/srs/wireframes/12-sign-in.png)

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
REQ FR-SRCH-2: The system shall combine word search and meaning search and rerank the top results with the 8B reranker. (Built)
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

## Document Factory

### Description and Priority

Fill a reviewed legal document template with the user's own facts, download it, and follow a checklist of what to do
next, including where and how to submit it. Priority: Medium. Status: Built. 44 templates in 9 categories are served,
each approved by a named reviewer. The model writes nothing in a document.

Under development: typesetting with XeLaTeX for Urdu and mixed-direction documents (docs/06), more templates, and
submission guides for Sindh, Khyber Pakhtunkhwa and Balochistan (only Punjab has guide data now; the others say so).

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
REQ FR-DOC-8: The system shall typeset Urdu and mixed-direction documents. (Planned, TBD-7)

## Nomosphere Courtroom Simulation

### Description and Priority

The user argues the fictional appeal Ahmed Khan v. The State as counsel for the appellant. An AI judge and opposing
counsel respond, citing only the curated case packet and the law corpus. Priority: Low. Status: Built.

### Stimulus/Response Sequences

- The user opens Simulation. The system checks that the courtroom model is ready.
- The user writes a submission and addresses the court. The judge and opposing counsel reply; any law cited is quoted
  from the corpus.
- When arguments close, the user asks for the judgment, which is labelled as practice, not a prediction.

### Functional Requirements

REQ FR-SIM-1: The system shall run a hearing in turns between the user, the judge and opposing counsel. (Built)
REQ FR-SIM-2: Law cited in a hearing shall be quoted from the corpus, not from model memory. (Built)
REQ FR-SIM-3: The verdict shall be presented as practice feedback, never as a prediction of a real case. (Built)
REQ FR-SIM-4: When the model is not ready, the system shall say so and offer to check again. (Built)
REQ FR-SIM-5: The user may open the optional 3D courtroom app if it is installed. (Built)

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

Known gap: strict abstention precision is .61 against a target of .90; the gate refuses some answerable questions. It
needs annotated golden data (TBD-5), not a lower threshold.

## Security Requirements

- **NFR-SEC-1:** Production traffic shall use HTTPS. (Planned)
- **NFR-SEC-2:** Secrets (API tokens, Kaggle and tunnel tokens, the template admin token) shall be kept in files or a
  secret store, never in code, logs or commits. (Built)
- **NFR-SEC-3:** The application's database role shall have no write access to corpus tables. (Planned)
- **NFR-SEC-4:** Account passwords and tokens, once accounts are built, shall follow current OWASP guidance; tokens
  shall be kept in the phone's secure keystore. (Planned)
- **NFR-SEC-5:** Every upload of project data to a GPU host shall be private. (Built)

## Software Quality Attributes

- **Correctness:** the corpus audit (59 criteria) passes; character recall and precision of extraction are at least
  0.999 against an independent extractor.
- **Replayability:** every answer can be reconstructed from its stored record (FR-ASK-5).
- **Maintainability:** the layer rule is checked in code; the schema lives in migrations (0000-0157) in git; diagrams
  are generated from text, the data models from the live schema.
- **Testability:** the server and app have automated tests; the app's tests compare screens with reference images.
- **Portability:** the database moves between machines by dump or byte-exact copy (./nz export and ./nz restore).
- **Usability:** touch targets at least 48 dp; light and dark themes; reduced motion is honoured.

## Business Rules

- **BR-1:** The system gives legal information, not legal advice. Only licensed advocates practise law.
- **BR-2:** Released legal evidence is append-only: a correction retires the old version and adds a new one.
- **BR-3:** Only official government and court texts are stored; reporter headnotes and editorial text are not.
- **BR-4:** Supreme Court text is never used to train a model.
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
4. **TBD-4:** the exact GPT model used for the transcription packets (recorded only as GPT/ChatGPT/Codex).
5. **TBD-5:** annotation of the golden sets by two people and the agreement (kappa); the lawyer-labelled set for the
   writer's exit gate.
6. **TBD-6:** submission-guide data for Sindh, Khyber Pakhtunkhwa and Balochistan.
7. **TBD-7:** Urdu and mixed-direction typesetting of documents (XeLaTeX or an equally tested engine).
8. **TBD-8:** whether to add general spelling correction to search (see Appendix D, F-3).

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
| F-3 | Search fails on misspelled words | ID-1, ID-2 | Partly adopted | Roman Urdu spelling variants folded; meaning search does not rely on exact words; no general spelling correction (TBD-8) |
| F-4 | Answers too long or too short | ID-3, ID-4 | Adopted | Reading modes set answer depth (FR-ASK-7) |
| F-5 | Wants the laws behind a proposition, with citations and judgments | ID-3, ID-4 | Adopted | Judgment-to-law links at the decision date; decisions citing a law or section (FR-LIB-6, FR-JDG-2) |
| F-6 | Unreported judgments are slow to obtain | ID-1 | Adopted | 64,273 judgments collected from twelve court websites |
| F-7 | AI drafting needs many corrections; lawyers want control | ID-1, ID-2, ID-3 | Adopted | Reviewed templates filled with the user's own facts; no AI writing in documents; editable Word output |
| F-8 | Save a matter and update its facts | ID-1 | Planned | With accounts (FR-ACC-4) |
| F-9 | The tool must assist, not control | ID-1, ID-3 | Adopted | Information register and advice check (NFR-SAF-4, BR-1) |
| F-10 | Predict the next proceeding; advise on presenting a case | ID-3, ID-4 | Not adopted | Outside the information-only rule (BR-1). Nomosphere offers practice; its verdict is labelled practice, not prediction (FR-SIM-3) |

#A Appendix E: Team Contributions

| Member | Contribution |
|---|---|
| Wali Mohammad Khan (2023756) | Collected the statute PDFs and the judgments; built the scrapers; found and recorded each source's details |
| Bilal Ahmad Sheikh (2023162) | Designed the database and the retrieval-augmented answer pipeline with its vector store; loaded all data into it, including the OCR and VLM readings |
| Muhammad Muzzammil Idrees (2023481) | Collected the documents; built the document factory end to end: templates, the filling method and the submission guides |
| Muhammad Ammar (2023375) | Built Nomosphere, the courtroom simulation, end to end |
| All members | Contributed data for fine-tuning the writer; researched and tested the AI models together and chose them; each built their own part of the app, combined at the end |
