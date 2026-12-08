# Courtroom quality gate

This is the repeatable test lane for the moot-court prototype. It tests the
software contract and documented legal-safety regressions; it does **not**
certify legal advice or real-court readiness.

Run the same checks locally from the repository root:

```powershell
python -m pip install -r simulation/service/requirements.txt -r simulation/service/requirements-test.txt
python tools/pipeline_monitor.py --no-obsidian --stage simulation-verify --stage simulation-tests --stage simulation-trace --timeout 180

cd simulation/courtroom_app
flutter pub get
cd ../..
python tools/pipeline_monitor.py --no-obsidian --stage flutter-analyze --stage flutter-tests --timeout 180
```

Each run writes a timestamped JSON report and per-stage stdout/stderr logs under
`artifacts/pipeline-reports/`. A nonzero result means either a check failed or a
required tool was unavailable; the report identifies which.

The service gate checks packet invariants, API error paths, closed-packet
citations, RAG failure behaviour, deterministic end-to-end courtroom flow, and
the source-linked candidate-gold legal traps. The latter remains *candidate*
gold until the recorded propositions receive Pakistani-law review. The Flutter
gate runs static analysis and client tests using local mock HTTP servers; it
does not contact a real LLM or legal corpus.

GitHub Actions runs the same service and Flutter gates for changes affecting the
simulation. It uploads the retained reports even when a stage fails.

For an actual Qwen free-form run, the Kaggle counsel runner also exercises every
candidate-gold item and saves `counsel_candidate_gold_<tag>.json`. Its summary
uses `coverage_complete`, never a generic `complete`, and explicitly records
that it is development regression evidence rather than independent legal
evidence. It records
the final source plus any model drafts rejected by the guard. This measures
closed-packet containment; it is not a claim that the model is legally correct.
