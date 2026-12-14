# Stored and offline answers: the plan (proposed, 15 Dec 2026, D-370)

Status: **proposed, not built** (owner, 15 Dec: "plan 9 only yet"). Nothing here changes the running system. Each
section names the document it comes from. The owner's choices are in §4. The build order in §6 starts only once those
are settled.

## 1. What the documents ask for

- **docs/08 §3.4, CDR-13: an offline answer tier.** About 12,000 canonical questions, each mapped to a stored answer
  that was verified on the server, with its citations, the provisions it depends on and its corpus version. It is
  shipped in the signed pack: 12 MB to download, 27 MB on disk. The device matches a question against the
  canonical questions. On a hit it shows the stored answer *and the canonical question it matched*. On a miss it
  abstains offline and queues the question. Target: 55% of citizen queries at 95% precision. The similarity threshold
  is "calibrated exactly as τ is calibrated in L3, because returning a stored answer for a question it does not
  actually match would be a fabrication by a different route".
- **docs/08 §3.4 invalidation:** "Every stored answer records the provisions it cites and the corpus version it was
  generated against. A pack patch that amends any cited provision carries an INVALIDATE operation for every dependent
  answer."
- **docs/03 §3.1:** `stored_answer (canonical_question, question_embedding bit(1024), jurisdiction, blocks,
  cited_provisions, corpus_version, verifier_score, CHECK (verifier_score >= 0.97))`. The publish transaction deletes
  every stored answer whose cited provisions it changed.
- **docs/05 §9.1:**
  - an exact verified-artifact cache, reused only when intent, scope, exact dates, the evidence fingerprint, the
    conflict and coverage findings, language, register and every pipeline version all match;
  - a curated answer tier;
  - "A semantic nearest match may nominate an artifact, but it never authorizes reuse … disable semantic reuse for
    precedent/conflict, limitation, liberty/custody and other high-risk scenarios until separately proven safe."
- **docs/05 §9.2 corrects docs/03:** one `verifier_score` and `cited_provisions[]` "cannot express judgment/schedule
  dependencies or per-claim proof". Normalise into dependency, claim, claim-evidence, verification-result and
  invalidation records, and invalidate in the publishing transaction. Only all-pass blocks are admitted offline.
- **docs/05 §11, docs/07:** while the provider is down, a current exact artifact may be served. A reviewer can withdraw
  an artifact at once, and its dependants with it. History is never overwritten.
- **docs/05 G4 exit gate:** cache and pack precision ≥ 0.95; stale answers served = 0; release review complete.

## 2. What exists today

| Piece | State |
|---|---|
| Every answer's full record (INV-3) | Built: `generation_run` (0151–0152) holds the packet, prompt, reply, every claim and every verdict, plus (D-366) times and (D-367) the Urdu step. It replays exactly. **It is the per-claim proof docs/05 §9.2 asks for, already normalised.** |
| Exact answer cache | Built, in memory (D-336, D-341). Keyed on question, date, place, language, reading level, writer model, the corpus write counter and the pipeline hash. Lost on restart; never shared between processes |
| Verified answers in bulk | Built as evaluation only: golden dev 249 of 268 verified (A1, D-363), produced by the Kaggle batch path (`gen_smoke_kernel.py`) and graded through the production checks (`tools/finetune/grading.py`) |
| `stored_answer` table | **Not built**: no migration holds it |
| Offline pack (law text on the phone) | **Not built**: the SRS scope (D-342) lists it as planned; no pack builder exists in `tools/` |
| On-device encoder | **Not built**, and see §4 D2: the owner's rule on CPU models |
| T2 (the entailment score behind `verifier_score`) | **Off** (owner, D-201). A claim passes T0, render, T1 and T4 or it is dropped; no score exists to compare with 0.97 |

## 3. What the design has to get right

1. **INV-2.** A stored answer was produced behind a passing gate. Serving it must never become a way round the
   gate: the match decides only *whether this stored answer is the answer to this question*, and that decision is
   calibrated like τ (docs/08). A miss is an abstention offline, or the live path online. A lowered match
   threshold is the same defect as a lowered τ.
2. **INV-5, the date.** A stored answer is as at its run's `as_of`. Serving it for another date is sound only while,
   at the asked date, every unit it cites is in the same operative version **and** no other unit would now enter
   the evidence. The second condition is the hard one: a new Act or a newly commenced section is not among the
   answer's dependencies, so dependency invalidation alone (docs/08) does not catch it. §5.3 proposes the fingerprint
   docs/05 §9.1 names: the gate's evidence set, recomputed for each stored question on each corpus release.
3. **INV-1, INV-3.** A stored answer is an INV-3 record and the server's rendering of it; the pack copies the
   rendered citations from records. Nothing is re-rendered on the device from model text.
4. **High-risk strata (docs/05 §9.1).** Liberty or custody, limitation deadlines, precedent and conflict answers are
   not reused by similarity until proven safe separately. On today's tags that means any answer whose T4 `escalation`
   is set, any answer with judgment claims, and any with a recorded conflict. They are served only on an exact match
   or not at all.
5. **The corpus has no single publish transaction.** docs/03's "delete stored_answer in the publish transaction"
   assumes one. Here the corpus changes through replay, relink and refresh tools (`post_replay_sequence.sh` and the
   recorders). Invalidation must therefore be keyed to something every write path changes. D-341 already relies on
   such a thing: the corpus write counter cannot be forgotten. Per-artifact work then happens in a release step.

## 4. Decisions that are the owner's

| # | Question | Options | Recommendation |
|---|---|---|---|
| D1 | What comes first | (a) server-side artifact store and exact reuse, then the offline tier; (b) the offline tier first | **(a)**. It needs no pack, no device model and no new matching. It makes repeat questions instant online, and it survives restarts, unlike D-336's memory cache. It is also the store the pack is later cut from |
| D2 | How a phone matches a question offline | (a) an on-device encoder (docs/08: 384-dim, a CPU model on the phone); (b) lexical only: FTS5 over the canonical questions and the glossary, with the matched question always shown; (c) no offline answers, the law pack only | **Owner's call.** The standing rule is no CPU models until the owner says so (D-338, D-364), and (a) is one. (b) keeps the rule, but its precision at 0.95 is unmeasured; measure it before choosing (§6 S4) |
| D3 | Which questions are stored | (a) the golden sets' answerable questions; (b) plus per-section canonical questions written for the most-read laws; (c) plus questions mined from consented, non-anonymous use | Start with **(a)** to prove the path, then **(b)**. (c) needs docs/11's consent rules and never anonymous mode (nizam-security) |
| D4 | What "verified" means for admission | docs/03's `verifier_score >= 0.97` (T2, off since D-201) or every claim passing every tier that ran | **Every claim passed** T0, render, T1, T4 and, for Urdu, parity (D-367), with no claim dropped and the pipeline versions recorded. The CHECK becomes "a run whose outcome is verified and whose dropped list is empty" |
| D5 | Dates | (a) current law only (`as_of` = the release date, re-made each release); (b) any date inside each dependency's validity window | **(a)** offline. Online, an exact match carries its own `as_of` in the key, as D-341 does |
| D6 | Who may withdraw an artifact | a named reviewer, append-only (docs/07) | As docs/07: append-only withdrawals with a reason; one withdrawal also blocks the pack copy |

## 5. Proposed shape (for review, no migration yet)

### 5.1 Records

- `answer_artifact`: one stored answer.
  - Columns: `id`, `run_id` (the INV-3 `generation_run` it was rendered from), `canonical_question`,
    `question_norm` (the normalised text the exact key uses), `as_of`, `territory`, `jurisdictions`, `language`,
    `reading_level`, `pipeline_version`, `corpus_counter` (D-341), `evidence_fingerprint` (§5.3), `risk`
    (escalation, judgments, conflict), `rendered jsonb` (the API reply exactly as served), `created_at`.
  - A CHECK, through a trigger on the run: the run's outcome is verified and nothing was dropped (D4).
- `answer_artifact_dependency`: (`artifact_id`, `kind`: provision version | judgment paragraph | schedule row,
  `ref`). Filled from the run's evidence and citations; judgments and schedules included, as docs/05 §9.2 asks.
- `answer_artifact_event`: append-only. Events: `withdrawn` with reviewer and reason, `invalidated` with the release
  and the changed dependency, `reverified` with the release and the fingerprint. An artifact is servable only while
  its latest event allows it. Nothing is deleted, so a disputed answer can still be shown as it was (docs/11 evidence
  integrity).

### 5.2 Online reuse (S1)

The live path looks up an exact key first: `question_norm`, `as_of`, place, language, reading level,
`pipeline_version`. It serves the artifact only when its latest event is `created` or `reverified` and
`corpus_counter` equals the live counter, or a `reverified` event covers the live counter. Otherwise it answers live.
The reply says it is a stored answer and when it was made. This replaces D-336's in-memory answer cache, with the
same key and a persistent store.

### 5.3 Release step (S2)

After every corpus change (a new counter value), one job:
1. invalidates every artifact with a dependency whose provision version is no longer operative at its `as_of`, or
   whose judgment paragraph is withdrawn;
2. for each remaining artifact, re-runs **retrieval only**, on the 8B GPU path. It compares the gate decision and the
   evidence set (unit and version ids) with `evidence_fingerprint`. If they are equal it records `reverified`; if
   not, `invalidated` with the difference. This catches the new Act that dependency invalidation misses (§3.2).
   Cost: one retrieval per stored question per release (golden dev: ~1.6 s laptop database plus ~13 s of reranking
   on a T4 per question, measured 14 Dec), so the tier's size is bounded by GPU time per release. That is a reason
   to keep it to thousands of questions, not tens of thousands, until the reranker is faster.

### 5.4 Offline tier (S3, S4)

The pack's `answer`, `answer_question` and (only if D2 = a) `answer_vec` tables are cut from servable,
non-high-risk artifacts with `as_of` = the pack's build date. They are signed with the pack (docs/08 §3.2), and
patches carry INVALIDATE ops from the S2 events. The device shows the canonical question matched, the pack version
and the build date inline (docs/08). A miss is an offline abstention with the question queued.

## 6. Build order and the measurements that gate each step

| Step | What | Done when (measured) |
|---|---|---|
| S1 | Records of §5.1 and online exact reuse (§5.2), filled from live and batch runs | Migration reviewed (schema-reviewer). A replay of an artifact's run is exact. Two tests: a stale artifact (counter moved, not reverified) is never served; a withdrawn one is never served. D-336's answer cache removed in favour of it |
| S2 | The release step (§5.3) as a Kaggle batch | On a release that amends a cited unit, every dependant is invalidated. On a release that adds a relevant unit (replayed from a past release), the fingerprint catches it. Stale served = 0 over a replay of the last N releases |
| S3 | Batch generation of the D3 set on Kaggle (the A1 path), admitted per D4 | Admission rate reported per stratum. Each admitted artifact replays exactly |
| S4 | Offline matching, per D2, measured on golden dev's citizen stratum before any pack ships | Match precision ≥ 0.95 at the chosen threshold, with a confidence interval, coverage reported per language and stratum (docs/08, docs/10). If (b) lexical cannot reach 0.95, the owner chooses between (a) and (c) |
| S5 | Pack answer tier and patches | Pack integrity suite (docs/08 §12). A tampered patch is refused. An INVALIDATE removes the answer on the device |

## 7. Risks

- **A stored answer outliving its law** (docs/08's "cache of law that no longer exists"). Mitigated by D5(a) offline,
  dependency invalidation, and the evidence fingerprint re-run each release. Measured by S2's replay, never assumed.
- **A near match served as the answer.** Mitigated by the match being calibrated like τ, the canonical question
  always shown, and high-risk answers on exact match only.
- **Cost per release** of re-verifying by retrieval grows with the tier. It is bounded by keeping the tier small and
  reported in S2.
- **The on-device encoder decision (D2).** It blocks the offline semantic tier, not S1 to S3.
