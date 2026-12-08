# Legal RAG and release lane

## What is live by default

The demo uses packet-only State counsel. It is the safe mode: the displayed
argument and citations are authored in the case packet, not invented by a
language model. Set `NQ_COUNSEL_FREEFORM=1` only for clearly labelled practice
experiments. The response already carries the warning that it is not lawyer
verified.

The supplied `D:\corpus\teammate-kit` is an audited Nizam-e-Qanoon snapshot,
not a folder of text files. Its manifest records 10,291 serving laws and
1,156,433 serving provisions. Restore it with its own `SETUP-NIZAM.ps1`; that
is a system-wide WSL/Docker setup and is intentionally not run by this project.
When its API is running at `http://127.0.0.1:8080`, this service exposes:

```text
GET /legal-rag/search?q=identification&limit=4
```

It calls only that corpus's `/v1/law/search` and exact-provision endpoints,
returns source URL/hash, jurisdiction, status, as-of date, and source text,
and fails closed when the library is unavailable. It never searches the web.
Retrieved material is research, not a live courtroom authority: a reviewer must
copy a checked proposition into the case packet before a model can cite it.
That boundary is what prevents RAG from turning a plausible but unreviewed
statute into a false courtroom claim.

`evaluation/candidate_gold/ahmed_primary_v0_10.json` begins the source-linked
candidate-gold set. Each case records an official source URL, the packet
authority it tests, a deliberately unsafe reply that must be rejected, and a
safe form that must remain usable. The test suite turns every documented model
failure into a permanent regression check. It is not renamed `gold` until the
propositions receive legal review.

## Kaggle

Kaggle T4 accelerates Qwen inference or embedding/index experiments; it does
not make legal reasoning correct. Run the existing optional free-form experiment
there only after making a private dataset containing the approved packet and
corpus-derived, reviewer-approved test set:

```powershell
cd D:\fyp\ml\courtroom_corpus
python kaggle\run_counsel_pipeline_kaggle.py --tag rag_v010 --model Qwen/Qwen3-14B --freeform
```

Do not upload real client files or the corpus database publicly. The packet-only
demo does not need a GPU.

## Versioning

Use semantic versions from `v0.1.0` onward. The existing history has
`v0.1.0`, then `v0.4.0` through `v0.9.0`; it honestly records that `v0.2.0`
and `v0.3.0` were never cut, rather than pretending they existed. From here,
each releasable milestone gets the next version and an annotated tag.
`CHANGELOG.md` is the human record; Git tags are the immutable checkpoints.
Candidate work from `0.10.0` through `0.14.3-candidate` is not released;
the former `v0.10.0` release plan is superseded. No release tag is created until
corpus restore, retrieval tests, adversarial legal evaluation, and legal review
are complete.

An annotated pre-release tag such as `v0.14.3-candidate` may freeze an
internally tested candidate. Do not create or push a final release tag while
the legal-review gate remains pending.
When the gate and release audit pass, assign the next semantic version in the
changelog, make a narrow commit for that audited scope, and tag that commit.

## Honest status

This is a useful educational moot-court practice prototype, not something that
performs like a real court. The reported Qwen3-14B read found 3 clearly wrong
answers out of 12 in free-form mode; RAG cannot erase that result without a new,
independently reviewed evaluation. A real-court claim requires lawyer sign-off,
representative held-out tests, and a formal governance decision.
