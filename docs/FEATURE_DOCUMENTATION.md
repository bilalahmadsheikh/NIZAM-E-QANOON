# Feature: the document factory (Legal Documents)

A citizen picks a legal document (an affidavit, an agreement, a letter, a notice, …), fills a form, downloads it as
a Word file (or PDF), and gets a checklist for what comes next: stamp paper, signing, witnesses, attestation, and
where to submit it. 44 reviewed templates in 9 categories ship with it, and 18 more (D-464) are **drafts until a person
approves them**. It is the "document factory" of `docs/06 §9`, decision **D-320** in `docs/DECISION-LOG.md`. A paper can also be
asked for in the chat, which fills it from what the person writes (D-462).

It is a feature of its own. The law search, judgments and answers are untouched; the documents need **no database,
no migration, no embeddings and no model**. The chat assistant uses the writer, when it is up, only to copy details out of a
message; with every model down it asks for one detail at a time.

> The app prepares documents and explains the process. It is not legal advice. Court pleadings and petitions
> (`needs_lawyer`) show a prominent notice first: *"This document is usually drafted, signed and filed by an advocate.
> Use it as a draft and have it reviewed."*

---

## 1. Architecture

```
Flutter app (apps/mobile)                        FastAPI (nizam/api/library.py: create_app)
  Documents tab / home card                        └─ nizam/api/documents.py        /v1/documents/*   (L6)
  presentation/documents*.dart, document_*.dart        └─ nizam/domain/documents/  DocumentService    (L5)
  state/documents_state.dart   (Riverpod)                  catalog · validation · rendering · process
  data/documents_repository.dart (http)  ── HTTP ──►       pdf · management · settings
  platform/document_files.dart (save/open/share)           └─ data/documents/  files, no database
```

Layers follow the repository rule (`api → domain`; `.importlinter`, 7 contracts kept). Documents are files:

| Piece | What it does |
|---|---|
| `catalog.py` | Reads `data/documents/templates/<category>/<id>/`; re-reads when file timestamps change (no restart needed); search; categories from `categories.yaml` and folder names. |
| `validation.py` | Checks the form's values against the template's field rules; returns field-by-field messages that never repeat the value. |
| `rendering.py` | Fills `template.docx` with docxtpl in a sandboxed Jinja environment (autoescape on). Optional e-stamp top margin. |
| `pdf.py` | DOCX → PDF with LibreOffice headless, a small worker pool, temp files deleted. |
| `process.py` | Builds the checklist from `process/` profiles and per-template mappings plus `reference/` rules; returns only the steps that apply. |
| `management.py` | Upload, review, replace, remove, with safeguards (below). |
| `service.py` | The one facade the API uses. |

**Process data.** Each execution step (stamp paper, witnesses, thumb impression, attestation, registration) is
`required`, `not_required`, `depends` or `unknown`, with a reason and a source URL. `depends`/`unknown` show as
"Check with the office or an advocate". Stamp values live only in `reference/stamp_values.yaml`, never in a template.
Process data is **Punjab only** and each fact carries `source_url` and `last_verified`. Unknown values stay `null`
and are listed under `open_questions`.

**Privacy (docs/11).** The backend is stateless: form values are used to build the response and are never stored,
logged or echoed (a validation error names the field, never the value). The app keeps no form data after the form
screen is left, and deletes its temporary file copies when the user leaves the form and at the next start.

## 2. File structure

Backend and data:

```
nizam/domain/documents/     settings catalog validation rendering process pdf errors management service
nizam/api/documents.py      /v1/documents routes, Pydantic models, scoped error handlers
nizam/api/library.py        create_app(..., documents=None); CORS adds DELETE, X-Documents-Admin-Token, Content-Disposition
data/documents/
  categories.yaml           category id -> display name and icon (a category without an entry is named from its folder)
  templates/<category>/<id>/{template.docx, template.json, sample.json}
  process/profiles/*.yaml   shared authorities (bank, civil-court, nadra, …)
  process/<id>.yaml         per template: profile, overrides, open_questions
  reference/                stamp_values.yaml, kind_defaults.yaml
  schema/                   template.json schema, process schema
  _backups/ _incoming/      created by management; git-ignored
tools/documents_dev_server.py   the real API without the database (for demos and the app)
tests/test_documents_api.py  tests/test_documents_management.py
```

App (`apps/mobile`):

```
lib/domain/documents_models.dart, documents_validators.dart
lib/data/documents_repository.dart      DocumentFailure (extends LibraryFailure)
lib/platform/document_files.dart        save / open / share / pick template
lib/state/documents_state.dart          providers (search, detail, checklist, province, admin token in memory only)
lib/presentation/documents.dart (tab) · document_form.dart · document_fields.dart · document_checklist.dart · documents_manage.dart
test/documents_test.dart  test/documents_live_test.dart  test/fixtures/documents-responses.json
```

Modified existing files: `lib/main.dart` (4 routes), `lib/design/components.dart` (fifth navigation tab,
`LibraryScaffold.showScope`), `lib/presentation/discover.dart` (home card), `lib/state/library_state.dart`
(`apiBaseUrl` constant), `pubspec.yaml`/`pubspec.lock`, `pyproject.toml` (`documents` extra), `.env.example`,
`.gitignore`, `docs/DECISION-LOG.md`.

## 3. Install and run the whole app

```powershell
# 1. Backend packages (the documents extra is optional: without it the API still starts, /v1/documents/* is 404)
pip install -e ".[api,documents]"          # or: uv sync --extra api --extra documents
# 2. PDF output needs LibreOffice (soffice). Word output does not.
#    If soffice is not on PATH:  $env:SOFFICE_PATH = "C:\Program Files\LibreOffice\program\soffice.exe"

# 3a. Normal: the full API with the database (SETUP.md), the documents routes come with it
./nz api
# 3b. Documents only, no database (law routes answer 503):
python tools/documents_dev_server.py --lan --admin-token "<choose-a-long-random-value>"
#     add --drafts to also serve drafts while testing

# 4. The app
cd apps/mobile
flutter pub get
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8080        # Android emulator (default)
flutter run --dart-define=API_BASE_URL=http://<PC-LAN-IP>:8080     # a real phone on the same Wi-Fi
```

**Android build requirements (checked on an emulator, Windows).** The project's Android toolchain is pinned (AGP 8.7.0,
Gradle 8.10.2, Kotlin 1.8.22), so it needs the Flutter it was written for and an older JDK than a new machine may have:

- **Flutter 3.29.2** (see `apps/mobile/README.md`). Flutter 3.50 refuses Gradle 8.10.2 and its Gradle plugin cannot work
  with AGP 8.7.0. A second SDK can sit next to your own: `git clone --depth 1 --branch 3.29.2 https://github.com/flutter/flutter.git %USERPROFILE%\flutter-3.29.2`,
  then call `%USERPROFILE%\flutter-3.29.2\bin\flutter.bat` for this project only.
- **JDK 17 to 21.** Gradle 8.10.2 cannot run on JDK 24 or 25 (the JDK bundled with a current Android Studio is 25).
  Install Temurin 21, and while building add one local line to `apps/mobile/android/gradle.properties`
  (do not commit it): `org.gradle.java.home=C:/path/to/jdk-21`.
- The first build downloads Gradle, the NDK and build-tools (it took about 28 minutes the first time; later builds are fast).
- Emulator: start any AVD, run the backend, and use `--dart-define=API_BASE_URL=http://10.0.2.2:8080`
  (`10.0.2.2` is the PC from inside the emulator; the server needs no `--lan` for that).

Open the app → **Documents** tab (fifth tab, `/documents`) or the "Documents" card on the home screen.
Interactive API docs: `http://127.0.0.1:8080/docs` (tags *documents* and *management*).

## 4. Usage guide

1. **Find:** Documents tab → search ("cnic", "rent", "bank") or pick a category.
2. **Fill:** open a template → fill the form. Required fields are marked `*`; the server's messages appear under the
   field. **Paper size to print on** is preselected (A4, Legal or Foolscap), with a note saying whether an official
   source states that size and links to what was read. "Leave space for the e-stamp header" adds room at the top of
   page 1; type the height you measured on your stamp paper, or leave it empty for the template's own.
3. **Preview:** *Create document* → **Preview before downloading** shows the pages inside the app (tap one to zoom).
   The first preview after the server starts can take about a minute. Needs LibreOffice on the server.
4. **Download and print:** save, share or "Open with…" the Word file or PDF. Print on the chosen size at
   **Actual size (100%)**, not "Fit to page". To change paper or answers, use *Change my answers*.
5. **Checklist:** the steps that apply, including **How and where to submit, step by step**, with source links and a
   province switch (only Punjab has data; other provinces say so).

## 5. API (`/v1/documents`)

| Method | Path | Notes |
|---|---|---|
| GET | `/health` | `{templates, allow_drafts, pdf_available, management_enabled}` |
| GET | `/categories` | categories with at least one served template |
| GET | `/templates?category=&q=` | every word of `q` must match title/purpose/keywords/category/kind |
| GET | `/templates/{id}` | fields, validation rules, signing areas, advocate notice, source and licence, and `paper` (`recommended`, `verified`, `advice`, `sources`, `options` with mm sizes) |
| POST | `/templates/{id}/render?format=docx\|pdf` | body `{"values": {...}, "estamp_margin": false, "top_margin_mm": null, "paper_size": null}` (`a4`, `legal`, `foolscap`; null keeps the template's A4); returns the file (`Content-Disposition`, `Cache-Control: no-store`) |
| POST | `/templates/{id}/preview` | same body; `{"pages": [base64 PNG], "page_count", "paper_size"}`, at most 12 pages, `no-store`; 503 without LibreOffice |
| GET | `/templates/{id}/checklist?province=punjab` | ordered steps, applicability, sources, links, open questions |
| POST | `/assist` | the chat's assistant (D-462): `message`, and the `template_id`, `values` and `asked` field the app holds. Returns whether a paper is asked for, which, the values read, the next question, and, when complete, that it is ready to render. Nothing is stored or logged; CNIC and phone numbers are masked before a model sees the message |
| GET | `/admin/templates` | all templates with review status (token) |
| POST | `/admin/templates` | multipart: `file` (.docx or .zip), `metadata` (JSON), `replace` (bool) (token) |
| POST | `/admin/templates/{id}/review` | `{"status": "approved\|draft\|rejected", "reviewer": "...", "note": "..."}`; approving needs `reviewer` (token) |
| DELETE | `/admin/templates/{id}` | 204; the folder moves to `_backups/` (token) |

Admin routes need the header `X-Documents-Admin-Token`. They answer 404 `management_disabled` when no token is set on
the server, and 401 when it is wrong. Errors: `{"detail": {"code", "message", "fields": [{"field", "message"}]}}`
(422 for bad values, 404 unknown or draft template, 413 too large, 503 PDF without LibreOffice).

## 6. Database

None. No tables, no migrations, no embeddings. State is files under `data/documents/`; review status is
`review.status` in each `template.json`. The corpus database is not read or changed.

## 7. Environment variables

All in `.env.example`; none is required.

| Variable | Default | Meaning |
|---|---|---|
| `NIZAM_DOCUMENTS` | `on` | `off` leaves `/v1/documents` out of the API |
| `NIZAM_DOCUMENTS_DIR` | `<repo>/data/documents` | where the files live |
| `NIZAM_DOCUMENTS_ALLOW_DRAFTS` | `false` | serve templates that are not approved (testing only) |
| `NIZAM_DOCUMENTS_ADMIN_TOKEN` | unset | turns template management on; never commit a real value |
| `NIZAM_DOCUMENTS_PDF_WORKERS` | `2` | simultaneous LibreOffice conversions |
| `NIZAM_DOCUMENTS_MAX_BODY_BYTES` | `200000` | largest render request |
| `NIZAM_DOCUMENTS_MAX_UPLOAD_BYTES` | `5000000` | largest upload |
| `SOFFICE_PATH` | `soffice` on PATH | LibreOffice for PDF |
| app: `--dart-define=API_BASE_URL` | `http://10.0.2.2:8080` | backend address |

## 8. Dependencies

Python (`documents` extra in `pyproject.toml`): python-docx, docxtpl, PyYAML, jsonschema, python-multipart, pymupdf
(preview images). LibreOffice (system) for PDF and preview. Flutter: file_picker 8.3.7, share_plus 10.1.4, open_filex 4.7.0, path_provider 2.1.5
(pinned to the repository's Android toolchain; newer releases need newer AGP/Kotlin).

**Manual step:** `uv.lock` was not regenerated (uv was not available while integrating). Run `uv lock` once and commit it.

## 9. Adding, updating and removing documents

Where they are: `data/documents/templates/<category>/<id>/`. A **category is just a folder**: a new folder with a
valid template appears in the app with a display name made from the folder name
(`consumer_rights` → "Consumer Rights"; add it to `categories.yaml` for a custom name or icon).

A template is `template.docx` containing `{{ field_key }}` placeholders, plus `template.json` (id, category, title,
purpose, keywords, fields with type/label/required/validation, execution areas, layout, `source` with origin and
licence, `needs_lawyer`, `review`, and `area` when the paper is written for one area's law, D-473). Copy an existing template as the model; `data/documents/schema/template.json`
is the schema. The original legal wording stays as it is; only blanks become placeholders.

### A. From the app (recommended)
Documents tab → **Manage templates** (needs the admin token, typed in the screen, kept in memory only):
1. **Upload** a `.docx` (the app asks for title, category, kind) or a `.zip` with `template.docx` + `template.json`
   (+ optional `sample.json`, `process.yaml`). It arrives as **draft**.
2. **Review** it (the draft is served only to the server with drafts on): *Approve* with your name. Citizens see it
   at once. *Reject* or *Send back to draft* hides it.
3. **Replace** = upload the same id again with *replace*: the old folder goes to `_backups/`, the new one is a draft
   again and must be re-approved.
4. **Remove**: the folder moves to `_backups/`, the template disappears from the app.

### B. With curl / PowerShell
```powershell
$h = @{ "X-Documents-Admin-Token" = $env:NIZAM_DOCUMENTS_ADMIN_TOKEN }
$u = "http://127.0.0.1:8080/v1/documents"
# upload a package
curl.exe -H "X-Documents-Admin-Token: $env:NIZAM_DOCUMENTS_ADMIN_TOKEN" -F "file=@my-template.zip" "$u/admin/templates"
# or a bare .docx with metadata
curl.exe -H "X-Documents-Admin-Token: $env:NIZAM_DOCUMENTS_ADMIN_TOKEN" -F "file=@lease.docx" `
  -F 'metadata={"title":"Rent Notice","category":"civil_law","document_kind":"legal_notice"}' "$u/admin/templates"
# approve (reviewer is required)
Invoke-RestMethod -Method Post -Headers $h -ContentType application/json "$u/admin/templates/rent-notice/review" `
  -Body '{"status":"approved","reviewer":"Your Name"}'
# remove
Invoke-RestMethod -Method Delete -Headers $h "$u/admin/templates/rent-notice"
```

### C. By hand (files)
Put the folder under `data/documents/templates/<category>/<id>/`, set `"review": {"status": "approved", "reviewed_by":
"…", "reviewed_on": "YYYY-MM-DD"}` in `template.json` (or run with drafts on), and add `data/documents/process/<id>.yaml`
(`template_id`, `category`, `profile`, `overrides`, `open_questions`). The catalogue notices the change; no restart
and **no embeddings or index to regenerate**. Check with `GET /v1/documents/templates/<id>`.

### D. In code (`tools/papers/`, D-464)
The 18 papers added on 2 Jan 2027 are written in Python, one file per subject, so the Word file, `template.json`, the sample and the
process file are made together:
```bash
python tools/papers/build.py          # writes data/documents/templates/** and process/**
python tools/papers/build.py --law    # also checks every section a paper cites against the released corpus (needs the database)
```
A cited section must exist, be in force, and hold the words the paper relies on. A built paper is always a draft: approve it as in A or B.

### Safeguards on uploads
id and category must be lower-case slugs; macros, ActiveX, external relationships and oversized zip parts are refused;
`template.json` is validated against the schema; every placeholder must be a declared field; the sample must render;
patterns must compile; an upload is always `draft`. Fees and stamp values never go in a template.

### Process data
Edit `data/documents/process/profiles/<authority>.yaml` (shared) or `process/<id>.yaml` (one template). Each fact needs
`source_url` and `last_verified` from an official page; unknown stays `null` and goes under `open_questions`.
Stamp values: `reference/stamp_values.yaml` only.

A profile's `procedure` is the ordered list behind "How and where to submit": each step has `text` and, where one was
found, `source_url`, `source_type`, `last_verified` and `note`. A step without a source is labelled as general
guidance. `procedure_note` says what could not be confirmed. Paper sizes and the suggestion per profile are in
`reference/paper.yaml`; set `verified: true` only when an official source states the size for that use.

## 10. Tests

```powershell
python -m pytest tests/test_documents_api.py tests/test_documents_management.py -q     # paper, preview and procedure included
python -m pytest tests/test_papers.py tests/test_papers_law_db.py -q                   # the 18 papers; the second needs the database
python -c "from importlinter.cli import lint_imports_command as c; c()"                # layer contracts
cd apps/mobile; flutter test test/documents_test.dart                                  # 21 tests
# live contract test against a running server (use a COPY of the data: it adds and removes a template)
python tools/documents_dev_server.py --port 8091 --admin-token dev-token --data-dir <copy of data/documents>
flutter test test/documents_live_test.dart --dart-define=DOCUMENTS_LIVE_URL=http://127.0.0.1:8091 --dart-define=DOCUMENTS_LIVE_TOKEN=dev-token
```

## 11. Troubleshooting

| Symptom | Cause / fix |
|---|---|
| Documents tab says it can't load | wrong `API_BASE_URL`, backend not running, or the phone is not on the PC's network (`--lan`, firewall) |
| `/v1/documents/*` is 404 | the `documents` extra is not installed (the log says so) or `NIZAM_DOCUMENTS=off` |
| A new template does not appear | it is a draft (approve it, or run with `--drafts`), or its `template.json` failed validation |
| PDF or preview fails with 503 | LibreOffice not found: install it or set `SOFFICE_PATH`; Word still works. Preview also needs `pymupdf` (the `documents` extra) |
| "Open with…" does nothing useful | the phone has no app for that file type; use *Preview before downloading* |
| Management screen says "not enabled" / 401 | no token on the server / wrong token |
| `lxml` import blocked on Windows | Smart App Control can block unsigned wheels; use a signed Python build or turn the policy off |
| Upload refused | the message names the reason (macro, size, schema, undeclared placeholder, sample does not render) |

## 12. Limits and future updates

- Process facts are **Punjab only**; English only (`language` is on every template for Urdu later).
- **Paper and procedure, not confirmed (D-321):** the size of stamp paper under Rs 500 and the height of any stamp
  header are not published officially; High Court petition paper size is unconfirmed; the NADRA replacement-card and
  succession steps rest on unofficial guides; legal notices and commercial agreements have no official procedure.
  No lawyer has reviewed any of it. Verify before relying on it.
- Template licence/origin is recorded as supplied by the project supervisor, licence `unknown`: settle before publication.
- The admin token is a single shared secret with no rate limiting; keep management off on a public host, or put it behind a gateway.
- Verified on an Android emulator (API 37), debug build: search, form, validation, date picker, Word file creation
  and saving through Android's file dialog (the saved file held the typed values). Not verified: a release build, a
  physical phone, opening a .docx/.pdf in another app (the emulator has none), the full API
  against the corpus database. The four screenshot tests that show the navigation bar (discover, discover_tall,
  heritage, reader) were regenerated with Flutter 3.29.2 because the bar now has a fifth tab; with that SDK the whole
  app suite passes (58 passed, 5 live tests skipped unless a server is named).
- Next: more provinces' process data, Urdu templates, saving a form draft on the device (privacy decision needed),
  a signed-in management role instead of the token.
