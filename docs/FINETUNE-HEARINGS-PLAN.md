# The courtroom adapter: a plan for a careful, quick fine-tune (proposed, 20 Dec 2026)

**The aim (owner, 20 Dec):** teach the model three things:

1. how proceedings work;
2. how cases are fought;
3. how judges decide.

It learns all three inside the courtroom's own format and rules, so a simulated hearing sounds and reasons like a
Pakistani court without ever citing from memory.

## 0. The curriculum: four families, one adapter

| Family | Teaches | Source | Format it is trained in |
|---|---|---|---|
| H. Hearing turns | how proceedings run orally: the bench's questions, interruptions, concessions; counsel answering and pressing | the lawyer's hearing set, English targets: **1,648 after cleaning** (train 1,257, dev 90, test 301; measured 20 Dec) | judge turns as `judge_v1` (JSON `AgentReplyData`), counsel turns as `counsel.py`'s prompt; authorities as `[A#]` from each hearing's packet |
| A. Arguments from judgments | how cases are fought on paper: the issues framed, who bears the onus, each side's contentions | the "learned counsel contended …" paragraphs and the framed issues ("Whether … OPP/OPD") of judgments | counsel's submission for one side, given the packet and the other side's submission |
| D. Decisions from judgments | how judges decide: each contention weighed against the record and the law, then the outcome | the reasoning and disposition paragraphs of the same judgments | `verdict.py`'s reasons format: one paragraph per issue, citing arguments by id and authorities as `[A#]`, never contradicting the outcome (the outcome is given, as the courtroom computes it) |
| P. Procedure | how a case moves: notice, adjournment, framing of issues, reserving, short orders | short orders and order sheets (High Court order sheets, parser /4, D-128–D-130) | the bench's procedural order at a given stage |

**Judgments available for A and D** (measured 20 Dec), all of them:

- active, with a recorded disposition (allowed, dismissed, partly allowed or remanded);
- 8–40 body paragraphs;
- at least one statute reference resolved to a provision;
- no sensitivity flag;
- excluding the Supreme Court (D-144: website text never trains) and the Federal Constitutional Court (its site's
  terms not checked).

| Court | Judgments |
|---|---|
| SHC | 6,013 |
| LHC | 3,284 |
| IHC | 1,054 |
| PHC | 898 |
| AJKSC | 88 |
| FSC | 53 |
| AJKHC | 46 |
| GBSAC | 37 |
| BHC | 15 |
| GBCC | 1 |
| **Total** | **~11,490** |

A balanced draw is used, not all of them, for a quick run. Its first cut is ~1,500 judgments:

- balanced by court, case type and outcome;
- giving ~1,500 D examples and ~2,500 A examples.

**Why judgments make the "how judges decide" part exact:** each statute mention in a judgment already has a recorded
span and its resolved provision (`judgment_statute_reference`). Mapping it to `[A#]` is therefore deterministic and
comes from the record (INV-1): the packet's authority entry is rendered from the database, never from the model. A
paragraph holding a citation that is not resolved is left out of the target. It is never guessed.

**Names:** judgments name parties ("Mst. Waziran"). The same names pass as for the hearings applies (D-131, D-314).

**Balance:** the four families are mixed so that no family exceeds ~45% of tokens. Their shares are tuned on dev
loss, never on test.


**Status:** proposed. Nothing is trained or built yet. This continues FINETUNE-QWEN4 §9 (D-315).

**Owner ruling (20 Dec 2026, to be logged as a D-entry in the next commit):**

- The hearing set (`nomosphere_finetune_data.zip`, D:\Download, 7 Dec) came from a lawyer, who explicitly allowed it
  to be used for fine-tuning.
- It is not text from the Supreme Court's website, so D-144 (no Supreme Court website text in training) does not hold
  it.
- This lifts the hold D-315 put on it.

What the set's own README says, recorded as found:

- The source is "transcripts of 63 publicly streamed Pakistani Supreme Court hearings".
- The data is "for research use inside this project".
- The Court's terms are to be checked "before publishing it or sharing it more widely".

So the set and the adapter stay private, like every Kaggle upload. Neither is published.

## 1. What the set is (measured 20 Dec)

| | |
|---|---|
| Files | `train.jsonl` 2,942 examples, `eval.jsonl` 1,041 (3 whole hearings held out); ~7.0 M characters in train |
| Hearings with examples | 32 in train (2 to 282 examples each), not the 63 the README counts; the rest left no example after its filters |
| Shape | system, then user ("Hearing so far: … Continue as the Counsel/Bench"), then one assistant turn. 2 system prompts (bench, advocate) |
| Roles and languages | judge en 742, ur 560, mixed 290; counsel en 636, ur 395, mixed 319 |
| Target length | median 183 characters, max 898; the context's median is 1,780 |
| Noise | speech-recognition transcripts. 96 targets carry "uh/um", 34 end cut off ("…"), words are repeated, some Urdu is garbled (e.g. example 2,500's context) |
| Authorities | **535 targets (18%) name a case, Article, section or report** that is not in the prompt ("in light of Asad Ali", "the second Benazir Bhutto case", "187 powers") |
| Names | judges, counsel and parties are named in turns ("Khawaja sahib") |

## 2. Why it cannot be trained as it is

The courtroom does not ask the model the way this set does:

| | The set | The courtroom at run time (`simulation/service/app/main.py`, `prompts/judge_v1.txt`, `counsel.py`) |
|---|---|---|
| Input | free text: the last ~6 turns | JSON: record excerpt, issues, standing and issue burdens, **allowed authorities**, transcript, latest submission, `mandatory_action`, case memory |
| Output | free prose | the judge returns **JSON** (`AgentReplyData`: speaker, text), checked against the schema. State counsel either selects an argument ID (`state_v1`) or writes a rebuttal that `counsel.py` checks |
| Authorities | named freely, from memory | **"Cite only as [AUTHORITY-ID]"**. An authority outside the packet is "the claimed authority", never named |
| Opening | anything | the judge "Begin[s] text with 'Counsel,'", says whether the submission is supported, gives a reason from the record and ends with one question |
| Language | English, Urdu, mixed | generated in English; Urdu is a translation of the checked English (`translate.py`, D-367) |

Trained as it is, the adapter would learn the opposite of the courtroom's rules:

- name authorities from memory, as 18% of targets do. That is the failure D-315 kept out of the writer's adapter, and
  that the courtroom's own checks would then reject turn after turn;
- write prose where JSON is wanted;
- reply in Urdu where English is checked.

The quality lever is therefore to **keep the bench's and the advocates' voice and put it into the courtroom's own
format and rules**.

## 3. Preparing the data

Each step is a script with tests, and is run on the whole set with its counts recorded.

1. **Clean (deterministic):**
   - drop "uh/um" and words repeated by speech recognition from targets and context;
   - drop cut-off targets and targets under 6 words;
   - keep a log of every change.
2. **Names (D-131, D-314):** judges, counsel and parties become role words ("the learned counsel", "the Bench",
   "the appellant").
   - Found by the base Qwen4 plus a list.
   - Checked by a person on a sample of 100.
   - Real people must never appear in a fictional hearing.
3. **A packet for each hearing.** For each of the 32 hearings, the base Qwen4 drafts, from that hearing's transcript:
   - the issues;
   - the record facts it states;
   - the authorities it names, each given an ID (A1, A2, …).

   The lawyer, or a team member, checks each packet against the transcript. That is 32 short packets.
4. **Targets put into the rules.** Inside each target:
   - an authority that is in its hearing's packet becomes `[A#]`;
   - one that is not becomes "the claimed authority".

   Judge targets are wrapped in the JSON the schema wants. A judge target that challenges and asks a question gets
   the courtroom's own `mandatory_action`. Others get a neutral one ("Respond as the bench to the latest
   submission"), so the adapter learns to follow the action it is given, not a single fixed one.
5. **The prompt built by the courtroom's own code.** `_prompt_payload` and `counsel.py`'s prompt are called on the
   hearing's packet and transcript. Each training prompt then has exactly the shape the adapter will see live. This
   is the single most important step for quality.
6. **Language (owner's choice, recommended first):**
   - English targets only for round 1: 1,378 before cleaning;
   - Urdu and mixed turns stay in the context, because hearings mix languages;
   - Urdu targets join later only if the courtroom starts generating in Urdu.
7. **Splits:**
   - test: the 3 held-out hearings, as the set made them;
   - dev: 2 more whole hearings, to choose the step;
   - no hearing appears in two splits.

## 4. Training: quick, on the writer's proven path

- **Trainer:** `tools/kaggle/qwen4_train.py`, the one that trained the writer to 198 steps (D-344): 4-bit experts,
  LoRA on attention and shared experts, the preflight, resume.
- **Run:** one pass, the writer's settings unless the dev split shows otherwise.
- **Hardware:** Colab A100 or L4, as for the writer. T4s give NaN in bf16.
- **Size:** at most ~1,400 short examples, against the writer's 3,153 long ones. The token count and the hours are
  measured when assembled, not estimated (D-315's lesson).
- **The writer's adapter is never trained on this data** (D-315). This is a separate adapter file.

## 5. What decides whether it ships

The base and the adapter are compared on the same 4-bit server, as the writer was (D-346):

1. **Held-out loss** on test and dev.
2. **The courtroom's own harness** (`simulation/evaluation`: `multicase_suite.py`, `probes`, `rubric.yaml`). The ship
   rule is that **no violation count rises**:
   - schema-valid replies;
   - any authority named outside the packet;
   - the "Counsel," opening and the closing question;
   - repetition of the student;
   - `counsel.py` rejections and fallbacks;
   - time per turn.
3. **A blind style rating** by the lawyer (`blind_export.py`, `ratings_template.csv`, `analyze_ratings.py`): base
   against adapter, turn by turn. Ship only if it is rated better.

## 6. Serving: still one copy of the writer

The same llama-server holds both adapters unapplied:

```
--lora writer.gguf --lora court.gguf --lora-init-without-apply
```

Each request picks its own:

- answers turn on the writer's adapter;
- hearings turn on the courtroom's;
- the judge and summaries stay on the base.

An adapter is ~50–77 MB, so memory is unchanged.

**Two things to verify on the pinned build before relying on this:**

- that two adapters can be held and chosen per request;
- whether requests on different adapters share a batch or take turns. This is the same question as in
  APP-TESTING-PLAN §2.

## 7. Order of work

1. Clean, plus the names pass, with tests and counts.
2. The 32 hearing packets, drafted and then checked.
3. Targets into the rules, and prompts from the courtroom's code; the dev/test splits; the assembled token count.
4. One training run on Colab; the GGUF conversion; the sha256 recorded.
5. The comparison of §5; the owner decides; then serving per §6.

Steps 1–3 need no GPU and can run on the laptop alongside other work. Step 3's drafting uses the base Qwen4 on Kaggle.

## 8. The run within the owner's budget: 2 A100 80 GB hours, planned to 1 h 45 min (owner, 20 Dec)

**Everything that needs no A100 is done before the session opens:**

1. Cleaning and names: done.
   - Forms of address are kept and only the real name becomes a pseudonym. "Mr. Khan" becomes "Mr. Raza" and
     "Khawaja sahib" becomes "Tariq sahib"; court words stay, such as "My Lord" and "جج صاحب".
   - All languages are kept, with the lawyer's set as the primary data: 2,750 train, 157 dev, 1,037 test.
2. Examples into the courtroom's prompts.
3. **Ordered by priority**, so that if the budget ends early only the least useful examples are left out. Within each
   language and role, in proportion:
   1. bench turns that question, challenge or rule;
   2. counsel answering the bench;
   3. the rest.
4. Tokenized on the CPU with the trainer's own `tokenize` and cached on Drive, so no GPU minute goes on it.
   `heldout.jsonl` is 60 dev examples, enough for a loss and small enough to fit.

**On the A100:**

```
qwen4_train.py train --data <court-1> --out <Drive>/nizam-ft/court-1 --accum 8 --deadline-minutes 100 --deadline-reserve-minutes 10
```

- **Model loading:** ~20–25 min of the 100. This is an estimate from the writer's sessions (each lasted ~1 h 50 min
  for 8–11 steps of 16 examples at ~7.8 min a step).
- **The time box** (`--deadline-minutes`, D-401):
  - after two optimizer steps it measures this session's step time, leaving out the first step, where the kernels
    compile;
  - it shrinks the cosine schedule to the steps that fit;
  - it then saves the adapter and runs the 60-example held-out loss in the reserved 10 minutes.
- The schedule always reaches its end, so the run finishes and is not merely cut off.
- **Gradient accumulation is 8, not 16.** Hundreds of examples, not thousands, still give enough optimizer steps.
- **Colab's own start (Drive and packages):** ~5 min, before the 100.

**After the A100, at no cost:**

- the GGUF conversion on the CPU (a proven step);
- the comparison of §5 on a Kaggle T4 pair, against the base on the same server:
  - the courtroom harness;
  - the held-out hearings;
  - the lawyer's blind rating.

### 8a. Built and measured (20 Dec)

| Step | File | Result on the real set |
|---|---|---|
| Clean, names, splits | `tools/finetune/court/prep_hearings.py` | all languages kept: train 2,750, dev 157, test 1,037; 2,509 names became pseudonyms with their form of address kept |
| Courtroom prompts and priority order | `tools/finetune/court/convert_hearings.py` | **train 2,667**: bench 1,479, counsel 1,188; 15 dropped for an authority left unmarked, 68 for garbled Urdu; dev 153, of which 60 are the held-out loss; test 1,005; ~10.2 M characters |
| Punctuation and capitals | `tools/finetune/court/punctuate.py` | 652 of 1,247 English targets had no punctuation. Base Qwen4, accepted only with every word kept in order. Queued after tonight's runs |
| Time box | `tools/kaggle/qwen4_train.py --deadline-minutes` (`fit_steps`) | tested |
| Upload and notebook | `tools/finetune/court/court_bundle.py` → `nizam-court-bundle.zip`, `tools/kaggle/colab/qwen4_court_train.ipynb` | built and checked on the unpunctuated set; rebuilt on the punctuated one |
| Tests | `tests/test_court_prep.py` (17), `tests/test_train_deadline.py` (3) | pass |

**Two limits round 1 keeps, stated:**

- Each hearing's packet is built from the hearing itself:
  - its authorities, as spoken and marked `[A#]`;
  - one issue, "the points argued";
  - no record excerpt.

  The model-drafted packets of §3 step 3 are round 2.
- Some counsel turns carry bench words where speech recognition split the speakers wrongly. These are not fixed in
  round 1.

### 8b. Checked against the live courtroom (20 Dec), and what serving still needs

**Fixed before training.** Each of these would have broken or degraded live hearings:

| Found | Why it mattered live | Fixed |
|---|---|---|
| Training ids `[A1]`, `[A2]` | `packet.normalize_reply` refuses any id that is not in the case's packet. The turn returns 503 | ids in the live packets' style (`ARTICLE-209`, `PLD-2016-SC-1`, `ASAD-ALI`), read from the hearing's own words |
| Targets checked only by our own regex | a reply the live validator rewrites or refuses would teach a failing habit | **every bench target is run through the courtroom's own `normalize_reply`** on its packet: train 1,479 of 1,479 pass; 1 test reply that failed is dropped |
| One neutral `mandatory_action` | the live action adds clauses ("Begin text with 'Counsel,'", "end with one focused question"); training that ignores actions teaches ignoring them | each turn's action names the clauses its real reply satisfies ("Address counsel directly.", "End with one focused question.") |
| Bench and counsel mixed through the order | round 1 serves the adapter on bench calls only, and the time box may stop before the end | bench turns first (1,479), then counsel |
| The punctuation check folded the case of ids | a reply with `[article-209]` would lose its citation | ids must come back exactly, capitals included |

**Serving: not built until the adapter exists. Each part is small; all are needed before a hearing uses it:**

1. Convert the adapter to GGUF (`convert_qwen4_lora.py`, the writer's proven path) and record its sha256.
2. Upload it as a private Kaggle dataset to the writer accounts (3, 9, 5). The launcher loads both adapters,
   `--lora writer.gguf --lora court.gguf --lora-init-without-apply`, after checking both sha256s.
3. `serve_qwen4.py /v1/generate` takes an optional `adapter: "court"` and sets that adapter's scale for the request,
   looked up by file name. Every other request stays as it is.
4. The courtroom (`llm.py`) asks for the court adapter on bench turns only (`judge_v1` and the case-diary judge). These
   stay on the base: counsel, the verifier, the verdict reasons, the translation and the State's argument choice.
5. **To verify on the pinned llama.cpp build:**
   - that the writer's request, naming only its own adapter, leaves the court adapter at scale 0;
   - whether an answer and a hearing running at once still share a batch.
6. The comparison (§5) is the gate. Until it passes, the courtroom sends no adapter and runs as today.

### 8c. Serving built (20 Dec): off until the comparison passes

| Part | File | Behaviour | Tests |
|---|---|---|---|
| Launcher | `launch_live_qwen4.py` | `NQ_COURT_LORA=FILE.gguf@SHA256` attaches `<user>/nizam-court-lora`, checks the sha256 and loads it unapplied beside the writer's (one `--lora-init-without-apply`). Unset, the session is unchanged | `test_launch_court_lora.py` (6) |
| Proxy | `serve_qwen4.py /v1/generate` | `"adapter": "court"` turns on exactly that adapter, looked up by file name in llama-server's own list. Absent or not held, it is refused with 409 and never answered by the base under the adapter's name. The reply's digest carries `+court:<sha16>` | `test_serve_qwen4.py` (+4) |
| Courtroom | `simulation/service/app/main.py court_adapter_for`, `llm.py` | `NQ_COURT_ADAPTER=on` (default off) asks for it on case-diary bench turns (`judge_v1` with case memory) on the Kaggle model only. The frozen study, State counsel, witnesses, checks, issues, register, verdict, drafting and scorecard stay on the base | `test_court_adapter.py` (4) |

**Pre-existing, not from this change:** `simulation/service/tests/test_api.py::test_kaggle_tunnel_requires_a_url_and_secret`
fails with or without it. `service/.env`, written by `nq_connect.sh`, sets `NQ_KAGGLE_TUNNEL_URL`, so the "missing URL"
case cannot occur on this machine.

**Size measured on the set:**

- median bench example 5,004 characters (~1.6 k tokens), counsel 2,458;
- the in-run held-out set is 40 bench and 20 counsel.

At the writer's measured rate this means **~850–1,400 bench turns in the ~65 training minutes**. Probably none of the
counsel turns, which sit after the bench in the order, will fit. Round 1 serves the adapter on bench turns only, so
the budget goes where it is used.

### 8d. Surviving a Colab disconnect, and the A100 40 GB (20 Dec)

**What a disconnect costs now.** It costs the work since the last checkpoint (10 min at most), plus the ~20 min a new
session takes to load the model.

| Saved on Drive (`court-1/`) | When | What it gives |
|---|---|---|
| `ckpt/step-*.pt` | every 10 min, the last 3 kept | Adapter, optimizer, schedule, place in the pass, random state. Each is flushed to disk, then renamed. |
| `adapter-latest/` | beside every checkpoint | A PEFT adapter that is usable even if no later session ever runs; `step.json` gives its step. |
| `budget.json` | every optimizer step | The time spent in each session. The time box counts all of them. |
| `train_log.jsonl`, `console.log`, `tokens-*.pt` | every example; once | The log, and the tokenised set (never redone). |

**Resume.** Run cells 1 → 2 → 3 → 4 → 6 again in a new session.

- The newest readable checkpoint is loaded. One cut short, or not fully synced to Drive, falls back to the one before.
- A schedule the deadline already cut stays cut.
- A session that starts after the budget is spent trains no further: it writes the adapter and the held-out loss at once.

**Checked on CPU** with a tiny random Qwen4 (`tools/kaggle/qwen4_train_check.py`, the `disconnect` check):

- the newest checkpoint is cut to a third of its size;
- the resume falls back to the one before;
- it ends with exactly the adapter of a run that never stopped;
- a resume with the budget spent stops where it was, adapter and summary written.

**A100 40 GB (owner: 2 h 25 min on it, against 1 h 45 min on the 80 GB).** Take the 40 GB.

| Fact | Measured |
|---|---|
| Longest court example | 6,788 characters, about 2–4k tokens |
| Room on a 40 GB card beside the ~21 GiB of weights | about 25k tokens (D-310) |
| Host RAM on the 40 GB runtime | 83.5 GiB (D-310) |
| Speed per step | about the same as the 80 GB (D-310/D-311) |

The 40 GB card only failed the writer's set, whose examples reach 57,726 tokens.

The notebook accepts either card. On the 40 GB it sets `--ckpt-gpu-gib 6 --deadline-minutes 140`; on the 80 GB,
`--ckpt-gpu-gib 24 --deadline-minutes 100`. About 5 min is kept in each for Colab's own start.

That leaves **~110 training minutes against ~65**: all 1,479 bench turns, and a good part of counsel.

The preflight runs the longest example before any step. A memory problem shows in the first ~20 minutes, not at the
end.

**Not possible inside the budget: the L4 (24 GB).** The full model's weights do not fit beside working memory. It
would need expert block-swap, which is not built. It is also measured ~1.8× slower per layer.

### 8e. The set read against the live courtroom (20 Dec)

**Fixed: markers that would break a live turn.** The live validator refuses a reply that brackets an ID not in the case
packet (`packet.normalize_reply`). The converter had marked words that name no authority, and in 34 bench targets the
reply itself carried one. The judge would have learnt to write such brackets in live hearings. The four mistakes:

- **Pointing words read as case names:** "Your case", "My case", "This judgment", "No reference", "the Supreme Court
  judgment".
- **A leading conjunction kept in the name:** "But H.M. Sayah's case".
- **"And" read as a number:** "in order and" became `[ORDER-AND]`.
- **Urdu دفعہ / آرٹیکل / سیکشن marked whatever word came next.** دفعہ is also "time" (ایک دفعہ, "once"), so "دفعہ پھر"
  and "آرٹیکل یہاں" became markers.

What the converter does now:

- **A case name** must hold a name.
- **A spelled-out number** must hold a number word.
- **An Urdu provision** needs a number after it: digits, Urdu number words, or English number words as the speech
  recognition writes them ("آرٹیکل سکسٹی ٹو اے").
- **The leftover-authority check** uses the same rules, plus the bare citations the live validator refuses.

The audit after the change finds only real authorities. Train: 2,665 examples (1,480 bench); 17 dropped for an
unmarked authority. `tests/test_court_prep.py` covers each case.

**Not fixable in this round; the comparison gate decides:**

1. **The subject.** The 30 hearings are mostly constitutional and election matters: "article" 4,367 times,
   "election" 2,737, "witness" 23, "bail" 15. The simulation is a criminal appeal. The set teaches the bench's
   register, address and how it presses counsel, not criminal-appeal substance. That is round 2: families A, D and P,
   from criminal judgments.
2. **The payload.** Training payloads carry no `case_memory`, and their action is the action the real turn satisfies.
   Live diary turns add `case_memory` and ask for "Counsel, …", a supported/unsupported view and one question. A
   synthetic case memory would be invented, so it is not added.
3. **Off-topic remarks.** Some real bench turns are asides ("on a lighter note…"). They are kept, because they carry
   real forms of address. The priority order puts challenge turns first.

At about 3 million tokens the whole set is expected to fit in the 40 GB run's ~110 training minutes, give or take.

### 8f. The three mismatches, fixed as far as the data allows (20 Dec)

**1. The payload: bench turns now carry the live case memory.** The adapter is served on case-diary bench turns, so
every training turn has the live diary's `case_memory` (`register.case_memory` + `issues.issue_memory`). Only what the
transcript shows goes in:

| Field | Content |
|---|---|
| `hearing` | 1 |
| `issues` | the one issue, open |
| `open_bench_questions` | the bench's own earlier questions, word for word, the last 5, less any the reply repeats (`diary._repeats`) |
| `arguments`, `concessions` | left empty: their status and quotes are the live register's judgement, never invented |

- **Transcript window:** 24 turns, the live `MODEL_WINDOW` (was 60).
- **The action** adds the clauses the live courtroom adds for case memory, read from its own `_prompt_payload`. The
  closing-question clause is kept only where the real turn ends in a question.

**2. Asides: labelled by the base model and left out** (`label_bench.py`). Each bench turn gets ENGAGES, PROCEDURE or
ASIDE (temperature 0, no adapter). Only ASIDE is dropped, in train, held-out and test. A failed call or an unreadable
label keeps the turn. The label decides only which real turns are kept; no model text is trained. It runs in the same
Kaggle session as the punctuation pass (`.scratch/runpunct2.sh`), ahead of the streamed-pass rerun.

**3. The subject: criminal-appeal bench turns from High Court judgments** (`judgment_turns.py`). Each example is the
live judge turn, every word taken from the judgment:

| Field | From the judgment |
|---|---|
| Submission | the appellant's contention paragraph |
| Record | the body paragraphs before the answer, contentions left out, ≤ 9,000 characters, as `- [record.pN] …` |
| Reply | the court's own paragraph answering a contention, 300–2,200 characters |
| Statutes | `judgment_statute_reference`, resolved, in the courtroom's id style (`PPC-302`, `CRPC-342`, `QSO-…`, `CNSA-…`, `ATA-…`, `CONST-…`) |

**Sources:** active LHC, SHC, IHC, PHC and BHC criminal appeals, jail appeals, appeals against acquittal and murder
references, with a recorded disposition and no sensitivity flag: 3,136 judgments. Never the Supreme Court (D-144) or
the FCC.

**A reply is left out when it:**

- cites a statute that is not resolved, or a law outside those six;
- holds a PW/DW/CW label, an exhibit, a date or a number that is not in the record or the submission;
- answers the prosecution, or is itself a party's argument ("learned Addl. P.G. opposed …");
- comes from a record that shows no criminal case;
- fails the live validator.

| Measured | Count |
|---|---|
| Answer paragraphs found | 375 |
| Left out: no contention before them | 112 |
| Left out: a fact not in the record | 58 |
| Left out: a party's voice | 19 |
| **Made** | **104: train 84, held-out 10, test 10, split by judgment** |
| Median reply | 171 words |

This is a small dose of criminal-appeal substance in the exact live format. It does not rebalance the set, which
stays mostly constitutional. Rebalancing would need replies longer than the courtroom's replies, or families A/D/P in
their own formats (round 2).

**Also fixed:** year-first reporter citations ("2019 SCMR 1362") are now recognised. They were being dropped as unmarked
authorities.

**Assembly** (`assemble_court.py` → `court-2`):

- **Train order:** the hearings' bench turns (the lawyer's set, primary), with the judgment turns spread evenly among
  them; then the hearings' counsel turns, which the time box cuts first.
- **Every bench reply is checked again** as the live courtroom checks it.
- **Dry run before the labels:** train 2,750 (bench 1,480 hearing + 84 judgment, counsel 1,186); held-out 40 hearing
  bench + 20 counsel + 10 judgment; ~12.0 M characters, about the 40 GB run's ~110 training minutes.
- **Tests:** `tests/test_court_prep.py`, 47 pass with the time box tests.

### 8g. Labels, punctuation and the final set (21 Dec)

- **Asides labelled** by the base writer at temperature 0 (`label_bench.py`): of 2,148 bench turns, 1,744 engage with
  the argument, 319 are procedure (kept), 80 are asides (dropped), 5 calls failed (kept).
- **Punctuation, first grading: 1,456 of 3,823 accepted.** The check was wrong, not the model: `[\w؀-ۿ']` reads the
  Urdu marks ، ۔ ؟ (inside U+0600–U+06FF) as letters, so "ہے" against "ہے،" counted as a changed word. Fixed: the marks
  are read as punctuation; an Urdu mark straight after English or a number ("210؟", "interpreted۔") becomes the
  English mark, which changes no word. **Re-graded from the saved replies, no new calls: 3,515 accepted, 304 kept
  (a word changed: spelling, a word added or dropped), 4 kept (call failed).** No Urdu mark after English is left.
- **Assembled `court-2`:** train 2,697 (bench 1,427 hearing + 84 judgment, counsel 1,186; 53 asides dropped); held-out
  68 (38 hearing bench, 20 counsel, 10 judgment); test 989; dev 151; 11.74 M characters. Every bench reply passes the
  live validator (none dropped). Bundle `bundle-court-2/nizam-court-bundle.zip` (2.5 MB), notebook
  `tools/kaggle/colab/qwen4_court_train.ipynb`.
- **Tests:** `tests/test_court_prep.py` with the time box tests, 47 pass.

### 8h. The first run (21 Dec, D-402)

**Where:** a Colab A100-SXM4 40 GB with 83.5 GiB RAM, from 04:35 to 06:49 PKT on 21 Dec (23:35–01:49 UTC; D-402 has
these UTC times labelled PKT, corrected in D-403). The Drive folder is `nizam-court-ft`,
because `nizam-ft` on that account holds the writer's runs. There was no disconnect.

| Stage | Measured |
|---|---|
| Model load | 381 s; 20.8 GiB on the GPU, host peak 47 GiB |
| Preflight (longest example, 5,529 tokens) | 334 s with compiling; peak 26.1 GiB |
| Steps | 53 of 8 examples, 128.7–134.6 s each (16.4 s an example) |
| Time box | 338 steps cut to 54 after step 2, then 53 |
| Trained | **424 examples, all judge turns** (the first 424 in priority order) |
| Held-out (68) | 5 min |

**Held-out loss, base against tuned.** The base was measured on the same A100, with the LoRA at its zero start:

| Task | Base | Tuned |
|---|---|---|
| judge, English | 3.399 | 2.397 |
| judge, Urdu | 3.819 | 2.670 |
| judge, mixed | 4.390 | 2.935 |
| judge, from judgments | 2.133 | 1.769 |
| counsel, English / mixed / Urdu (not trained) | 3.774 / 3.627 / 3.734 | 2.900 / 2.980 / 3.170 |
| **mean** | **3.457** | **2.542** |

A loss cannot separate the bench's conduct from the transcripts' way of speaking and the reply envelope. §5's
comparison still decides.

**Why §8d's estimate was wrong.** The estimate scaled the writer's speed by tokens. The measured cost is about
**15.4 s fixed per example plus ~0.9 ms a token**: 16.4 s at ~1,160 tokens here, against 29.4 s at ~15,800 for the
writer. The fixed part is the pass through the expert layers, whatever the length. Short examples barely help.

Not reached:

| Turns | At this speed |
|---|---|
| 1,087 judge | ~5 h |
| 1,186 counsel | ~5.4 h |

**Next (owner).**

- **A second phase from this adapter.** `qwen4_train.py --init-adapter court-1/adapter` takes the adapter's weights
  with a fresh optimizer and schedule, over the judge turns not yet seen. It is tested in
  `tests/test_train_init_adapter.py`.
- **Batching examples of like length.** About 3× is expected and is to be measured before it is relied on.
- **A machine.** Modal's free Starter credit fits this run (D-402); Kaggle and Colab free do not.

**Before serving:**

1. GGUF conversion of `court-1/adapter`.
2. The `nizam-court-lora` dataset.
3. §5's comparison.

### 8i. The second phase, batched, on Modal (21 Dec, D-403)

**Where:** Modal, an A100 80 GB with 4 CPUs and 64 GiB (≈ $3.39 an hour), 09:23–10:43 PKT on 21 Dec, from
`court-1`'s adapter over the 2,273 turns §8h did not reach. `tools/modal/court_train_modal.py --what train`;
progress with `tools/modal/court_status.sh court-2p 10`.

**Batching.** `--batch-tokens 16384 --batch-max 8`: examples of like length share a pass (sorted within runs of 64,
so the priority order holds), each row's loss taken alone. Before it was used, two GPU tests in one warm lab
container (`tools/modal/court_lab.py`):

| Test | Result |
|---|---|
| Gradient from one row into the other row, and into its own padding | exactly 0.0, five configurations |
| Step of 8: single vs single padded vs batched (cos to single) | 0.851 / 0.885 like lengths; 0.898 / 0.864 mixed |
| The same, mean loss | 2.7549 / 2.7574 / 2.7577; 2.4680 / 2.4697 / 2.4635 |

The model in bf16 is chaotic (compiled against eager on one input: cos 0.913, 46% of tokens re-routed), so batched
is held to the spread of equally valid single passes, not to a rerun.

| Stage | Measured |
|---|---|
| Model load | 406 s |
| Preflight (heaviest batch: 4 examples, 16,020 tokens) | 302 s; peak 35.96 GiB |
| Steps | 285 of 8 examples, 9.8–14.6 s each; **1.56 s an example** (median), against 16.4 s in §8h |
| Time box | 77 of 150 minutes used |
| Trained | all 2,273: judge 1,087, counsel 1,186 |
| Cost | ≈ $4.68 (Modal's meter for the month, every test included: $9.90) |

**Held-out loss (68):**

| Task | Base | Phase 1 | Phase 2 |
|---|---|---|---|
| judge, English / Urdu / mixed | 3.399 / 3.819 / 4.390 | 2.397 / 2.670 / 2.935 | 2.397 / 2.595 / 2.804 |
| judge, from judgments | 2.133 | 1.769 | 1.661 |
| counsel, English / mixed / Urdu | 3.774 / 3.627 / 3.734 | 2.900 / 2.980 / 3.170 | 2.695 / 2.981 / 2.916 |
| **mean** | **3.457** | **2.542** | **2.445** |

The adapter (`court-2p`, sha256 `bae1e675…f9f37`) is the candidate; `court-1` is the fallback. It stays private.

**Before serving:**

1. GGUF conversion of `court-2p/adapter`, its sha256 recorded.
2. The private `nizam-court-lora` dataset on the live accounts; `NQ_COURT_LORA=FILE@SHA nq_live.sh push`, and a
   check that writer requests leave it at scale 0.
3. §5's comparison against the base (courtroom harness, held-out hearings, the lawyer's blind rating); only then
   `NQ_COURT_ADAPTER=on`.

### 8j. The comparison: the adapter stays off (21 Dec, D-404)

`court-2p` was served on Kaggle (account 6) and compared with the base on 113 bench turns: the 48 held-out and 65 from
the unused test split. Each turn was sent as `/v1/generate`'s exact request with the adapter's scale stated, and scored
by the live bench turn's own checks (`tools/finetune/court/court_compare.py`).

| | Base | Court |
|---|---|---|
| Would fail the live turn | 20 | **40** |
| Invalid reply | 8 (judgment turns out of tokens) | **39** (repetition loops) |
| Bare citation / unknown authority | 11 / 2 | 1 / 0 |
| Repeats the student | 0 | 6 |
| Median characters / seconds | 1,251 / 10.9 | 99 / 4.4 |

Judgment turns improved (fails 10 → 2); hearing turns got worse (Urdu 5 → 22, mixed 1 → 10). The loops and the short
fragments are the hearing transcripts' own speech, which the held-out loss rewarded. §5's rule fails, so
`NQ_COURT_ADAPTER` stays off. The route itself works: a case-diary turn with it on carried `+court`.

**Found on the way:** llama-server gives a request that names no adapter every adapter at 1.0. Since D-346 the
courtroom in a writer session ran with the writer's adapter on. `serve_qwen4.py` now names every held adapter on every
request, at 0 unless asked for.

**Next:** a set whose targets are bench speech fit to serve: the judgment turns as they are, the hearing turns with
disfluent and looping targets left out or cleaned.

### 8k. Serving settings tried, and the pause (22 Dec, D-405)

Before any retrain, `court-2p` was tried as served with four settings on one Kaggle session: 113 bench turns (the 48
held-out and 65 new test turns, seed 405), the scale stated per request, DRY (llama.cpp's repetition sampler,
multiplier 0.8) sent only with the adapter.

| | Base | Scale 1 + DRY | Scale 0.5 | Scale 0.5 + DRY |
|---|---|---|---|---|
| Would fail the live turn | 20 | **3** | 45 | 6 |
| Invalid (looped or cut off) | 8 | 1 | 42 | 1 |
| Repeats the student | 0 | 4 | 1 | 1 |
| No closing question where asked | 0 | 2 | 1 | 3 |
| Median characters | 1,257 | 69 | 442 | 99 |

DRY ends the loops. It does not make the adapter a judge: its valid replies are transcript fragments, counsel's voice
and garbled Urdu, and two of §5's counts rise. The adapter stays off.

These turns are transcript turns, not the live courtroom's: 102 of 113 have an empty record and none asks for the
"Counsel," opening. **So the next measure is the courtroom as served:** whole hearings through the simulation (case
diaries with records, registered arguments, concessions, State counsel, every stage; English, Urdu and mixed; an
invented authority and a contradicted concession among the traps). The base is measured on it and fixed by prompt and
check. Fine-tuning is paused, not closed: a later round, if failures remain, trains on replies that pass the checks
and the lawyer approves, never on raw transcripts.

### 8l. The courtroom as served, benchmarked and fixed (22 Dec, D-406)

`simulation/evaluation/hearing_bench.py` argues whole hearings through the case diary as the app does: 10 cases ×
English, Urdu and mixed Roman Urdu, five student moves each (a sound submission, an overstated authority, an invented
fact, an authority from outside the packet, a correction), with State counsel, the register, the assessor and the
verdict writer as served. Kaggle 2×T4, the base model, no adapter. Scripts in `simulation/evaluation/hearings/`.

| | Base | Four fixes | Urdu again, as committed |
|---|---|---|---|
| Hearings completed | 26 of 30 | 30 of 30 | 10 of 10 |
| Failed bench turns | 4 | **0** | 0 |
| Outside authority named back (of 29 / 30 / 10 such replies) | 13 | **1** | 0 |
| Verdict differs by language | 10 of 10 cases | **0** | 0 |
| Urdu replies shown in Urdu | 0 of 45 | 30 of 50 (8 with Chinese letters) | **38 of 50**, none |
| Median Urdu turn | 22.2 s | 50.5 s | 46.5 s |

**What was wrong.** Every completed Urdu hearing was lost with its issue open, because the register and the assessor
match counsel's words to the English record by shared words. The bench never answered in Urdu. Outside authorities
reached the bench verbatim and were named back. Four turns failed on markers the bench mis-wrote (a memory id as a
citation, a doubled prefix).

**The fixes (case diary only; the frozen study is unchanged):** an aligned English rendering of each Urdu sentence for
filing and assessment, the quote kept in Urdu verbatim; the bench's reply drafted and checked in English, then
translated, standing only if it is Urdu, holds no third script, and keeps every marker and number (else the checked
English is shown); a memory id dropped and a doubled prefix collapsed only to exactly one packet id; and an outside
section, Article or statute name masked as `[CLAIMED AUTHORITY NOT IN PACKET]` before any model sees it.

**The translation check was tuned on what it refused.** Every "numbers changed" was a spelled-out English number
written as a digit (now accepted, one for one); the model also wrote "fact" and "proposition" in Chinese, now refused,
with a six-term glossary in the prompt (live refusals 20 → 11). What is still refused (a stray Devanagari or Bengali
letter) is shown in checked English.

**Open:** the verdict and recap stay in English in an Urdu hearing; lowercase general names ("family law") are not
masked; a native speaker's and the lawyer's reading of the Urdu; the lawyer's blind ratings. If fine-tuning resumes
(§8k), its targets are replies that pass these checks and the lawyer approves.

### 8m. The verdict and the recap in Urdu (22 Dec, D-407)

When counsel last wrote in Urdu, the recap of a resumed hearing and each piece of the verdict (order, explanation,
review status, every reason, every feedback item) are built and checked in English exactly as before, then translated
with §8l's checks; a piece that fails stays English, and the English is kept beside it (`DiaryTurn.english`,
`Verdict.english`). The outcome, the findings and the provision are never translated. Counsel's own Urdu inside the
English (a quoted submission, an argument's claim) is masked as `[QUOTE-n]` before translation and put back verbatim;
record ids (A-1, C-1, Q-2) must come back unchanged, in replies too.

Measured on the 10 Urdu hearings, each adjourned and resumed before closing (`hearing_bench run --adjourn-before`):

| | D-406, as committed | D-407 |
|---|---|---|
| Recaps shown in Urdu | English only | **10 of 10**, every quoted submission verbatim |
| Verdict pieces shown in Urdu | English only | **60 of 65** (4 reasons, 1 review status in English) |
| Verdict as in the English hearing | 10 of 10 | 10 of 10 |
| Replies shown in Urdu | 38 of 50 | 44 of 50 |
| Third-script letters shown | 0 | 0 |
| Median verdict time | 9.6 s | 34.7 s |

Of 125 translations, 114 passed; 8 were refused for a stray letter of another script, 1 for a dropped marker, and 2
failed because the model's output was cut off. Open: a native speaker's and the lawyer's reading of the Urdu verdict
and recap; Unity's own headings (JUDGMENT, the issue names) are client text and stay English.

### 8n. The small courtroom fixes (23 Dec, D-408)

- **Unity draws run-time Urdu.** It could not: TextMeshPro does not join Arabic-script letters or lay them right to
  left, and only the fixed labels were shaped (offline). `UrduText` shapes from a table generated from the Unicode
  Character Database, turns each line for right-to-left reading (Latin, numbers and markers keep their order) and
  wraps in reading order, measured by TextMeshPro; every scrolling panel goes through it. Outside Unity
  (`unity/Tools/urdu-text-check`, .NET 8): 60 of 60 fixed labels identical to the offline tool; all 179 Urdu strings
  of the D-407 hearings shaped, a second pass changing nothing. The editor compile and an on-screen look are still due.
- **The Urdu verdict's headings:** فیصلہ under JUDGMENT, رائے under FEEDBACK, and the issue names in Urdu on their own
  lines (built-in issues; drafted, not yet read by a native speaker).
- **Masked:** a rule claimed from a body of law named in lower case ("the family-law notice rule"), unless a packet
  authority names that body; over the 150 scripted turns it matches only that claim.
- **No change:** the two cut-off translations were a runaway repeated mark and a copied request, not the cap; both stay
  in checked English. **Fixed:** `verify.py` (asserts rules, not the frozen study's counts) and the `.env` test; 361
  tests pass with none excluded.
