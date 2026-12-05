# Our writer (Qwen3.8-27B) against Qwen4-35B-A3B

5 December 2026. Written for the owner, to decide whether Qwen4-35B-A3B can replace our writer (D-267, D-268).

> **Decided (6 Dec, D-278, owner): Qwen4-35B-A3B is the writer for everything from now on.** Below, "ours" means
> Qwen3.8-27B, the writer until then; its figures stay as the record of the comparison.

Every figure marked **measured** comes from two runs: the same 39 prompts, byte for byte, on Kaggle 2× T4, through
llama.cpp, Q4_K_M, thinking off, schema grammar on, greedy, graded by our production checks.
- Ours: `legalcmp4`, regraded 5 Dec.
- Qwen4: `qwen4cmp`.

Figures marked **computed** are arithmetic from parameter counts. Figures marked **not measured** are open.

## 1. The answer in short

| Question | Answer |
|---|---|
| Which is more accurate today? | **Ours, narrowly.** First run: 35 of 39 against 31. Re-test under policy /8 (§6a): 37 of 39 against 33, but on 40 held-out questions Qwen4 verified 36 against ours' 34. Over all 79 it is 71 against 69, with 66 clean each, and no difference is shown. |
| Which is faster? | **Qwen4, by 2.5×.** Median 50 s per answer against 123 s. It writes 3.8× faster (43 against 11 tokens a second). |
| Which needs more memory? | **About the same on the GPU** (21.3 against 20.9 GiB loaded). Qwen4 also keeps about 10–12 GB in system RAM, and its file is 70% larger (32.9 against 19.4 GB). |
| Does Qwen4 need 4-bit? | **On the hardware we have, yes.** In full precision it is about 113 GB, against 56 GB for ours. Whether 8-bit would answer better is not measured. For ours, 6-bit and 8-bit were no better (D-236). |
| Are Qwen4's answers correct? | **Mostly.** All 8 of its failures are rule-breaking that our checks caught, not wrong law. Reading the answers our checks flagged showed one wrong statement they did not catch (§7). |
| Can it replace ours? | **It has (D-278, owner, 6 Dec).** The comparison said: not clearly better as it is, level on unseen laws (36 against 34), its failures the kind fine-tuning fixes best. A tuned Qwen4 is now judged against base Qwen4. |
| Must the training set be rebuilt? | **Partly.** The questions, evidence packets and checked answers we already have carry over. Its own replies for preference pairs, its chat format and its token lengths must be redone (§9). |

## 2. The two models

| | Qwen3.8-27B (ours) | Qwen4-35B-A3B |
|---|---|---|
| Released | 2026 (chosen 30 Nov, D-201) | 4 Dec 2026 |
| Licence | Apache-2.0 | Apache-2.0 |
| Design | dense: every parameter used for every token | mixture of experts: 256 experts, 8 routed + 1 shared per token |
| Parameters | 27.8B, all active | 35B main, **about 3B active per token**, plus a 20B n-gram table and a 2B MTP head (56–57B on disk) |
| Attention | Qwen3.8 hybrid | hybrid: Gated DeltaNet plus Qwen Sparse Attention |
| Context | 262,144 tokens | 1M tokens |
| llama.cpp support | yes (`f6d944f` used) | from `8b8de44` (5 Dec), model type `qwen4exp` |
| Vendor benchmarks | — | Qwen's chart puts it ahead of Qwen3.8-27B on 9 of 12 (agentic and coding, thinking mode). None measures grounded, quote-first answers, so they say little about our task |
| Fine-tuning recipe | standard (LoRA on all linear layers, FINETUNE-PLAN) | Unsloth guide (published since 4 Dec): attention-only LoRA, 1,024 tokens, no memory figure for this model |

## 3. Memory

**Measured on 2× T4 (15 GiB each), Q4_K_M, 32k context:**

| | Qwen3.8-27B | Qwen4-35B-A3B |
|---|---|---|
| Model file | 19.4 GB, one file | 32.9 GB, three files |
| GPU memory loaded | 10.1 + 10.8 = **20.9 GiB** | 10.9 + 10.4 = **21.3 GiB** |
| System RAM | small (all layers on GPU) | the n-gram table is kept off the GPU (`-ot per_layer_token_embd=CPU`): about **10–12 GB**, by subtraction, not measured directly |

**Computed, at other precisions** (parameters × bytes; KV cache extra):

| Precision | Qwen3.8-27B | Qwen4-35B-A3B |
|---|---|---|
| bf16 (full) | ~56 GB | ~113 GB |
| 8-bit (Q8_0) | 28.6 GB (measured file) | ~60 GB |
| 6-bit (Q6_K) | 22.0 GB (measured file) | ~46 GB |
| 4-bit (Q4_K_M) | 19.4 GB (measured file) | 32.9 GB (measured file) |

**What host each needs to serve 4-bit:**
- **Ours:** about 21 GiB of GPU memory with a 32k context.
- **Qwen4:** either about 21 GiB of GPU plus about 11 GB of RAM (as run here), or about 35 GB of GPU with everything on it.
- **Only a mixture of experts allows this:** experts can sit in system RAM while the GPU holds the rest, because only about 3B parameters work per token. That could let Qwen4 run at 8-bit on a modest GPU with a lot of RAM. **Not measured.**

**For training (bf16 LoRA)** both need a large rented GPU; Kaggle's T4s cannot train in bf16 (they gave NaN, D-264).
- Ours: roughly 56 GB of weights plus activations.
- Qwen4: roughly 113 GB of weights. Unsloth's only figures, for a related model at 1,024 tokens, were 75–83 GiB on a 96 GB card.
- Our examples average 13,000–20,000 tokens. **Qwen4's training memory at our lengths is not known**, so a probe comes before any rental.

## 4. Is 4-bit necessary?

- **Ours:** 4-bit is measured to be enough. On these 39 prompts, Q6_K verified 32, Q8_0 33 and Q4_K_M 35, and the larger ones were slower (`quantcmp`, D-236).
- **Qwen4:**
  - 4-bit is **necessary on the hardware we have.** 8-bit (~60 GB) does not fit 2× T4 plus Kaggle's RAM.
  - Whether 8-bit would answer better is **not measured**. Mixture-of-experts models are said to be more sensitive to quantisation, but we have not measured that on Qwen4.
  - If we adopt it, the served precision is decided as ours was: 4-bit against 8-bit on the same prompts, on a host that holds both.

## 5. Speed (measured, 2× T4, Q4_K_M)

| | Qwen3.8-27B | Qwen4-35B-A3B | Qwen4 faster by |
|---|---|---|---|
| Evidence read per prompt (median tokens) | 18,905 | 18,916 | — |
| Reading speed (prefill, tokens a second, median) | 473 | 631 | 1.3× |
| Reading time (median) | 39.9 s | 28.4 s | 1.4× |
| Answer length (median output tokens) | 907 | 842 | — |
| Writing speed (tokens a second, median) | 11.2 | 42.9 | **3.8×** |
| Writing time (median) | 80.7 s | 19.4 s | 4.2× |
| **Whole answer, median** | **123 s** | **50 s** | **2.5×** |
| Whole answer, 90th percentile / slowest | 151 s / 167 s | 69 s / 93 s | 2.2× / 1.8× |
| All 39 answers | 77 min | 33 min | 2.4× |

- Qwen4 is faster because only about 3B parameters work per token. Reading the evidence is now most of its time (28 of 50 s).
- **Training-data generation:** a batch of 648 replies takes ours about 10.7 hours. Qwen4 should take about 4–5 hours (**estimate**, scaled by 2.4×).
- **Speeds on a production GPU are not measured.** Both would be faster than on a T4, and the gap could differ.
- **A free speed gain for ours, noticed here:** ours prints its JSON with indentation, which spends output tokens on spaces. Qwen4 prints compact JSON, so it writes more claims (median 6 against 5) in fewer tokens. A compact-JSON grammar for ours is worth measuring.

## 6. Accuracy (measured, the 39 prompts)

| | Qwen3.8-27B | Qwen4-35B-A3B |
|---|---|---|
| **Verified answers** (served after every check) | **35 / 39** | 31 / 39 |
| **Clean** (verified, every claim passed, fit to train on) | **33** | 28 |
| Smoke questions (9 real user questions) | 9 | 8 |
| Training-style questions (30) | 26 | 23 |
| Claims kept of claims made | 192 / 193 | 204 / 211 |
| Refused: a section, part or law's year written into a claim | 4 | 5 |
| Refused: a quote under 3 words | 0 | 1 |
| Left without a verified short answer | 0 | 2 |
| Quotes from the law | 191 | 209 |
| Exceptions and provisos stated (qualification claims) | **42** | 31 |
| Law's own terms kept in the claim | 0.872 | 0.896 |
| Drafting conventions flagged (D-235) | 0 | 5, in 3 answers (4 on reading are our checker's mistakes; §7) |

**Question by question, where the two differ:**

| Question | Ours | Qwen4 |
|---|---|---|
| smoke-04 minimum marriage age, Sindh | verified | **no verified short answer** (two claims stated a duty the law does not) |
| tq-00007 delegation of powers | verified | **refused:** two quotes of 2 words |
| tq-00012 continuance of existing orders | verified | **refused:** wrote "Part II" in a claim |
| tq-00032 s.17 Security of Pakistan Act | verified | **refused:** repeated "Section 17 of the Security of Pakistan Act, 1952" in its answer |
| tq-00014 clearing member as principal | verified, one claim dropped ("2" not in the law) | verified, clean |
| tq-00057 power to call for information | refused ("Ordinance, 1977") | no verified short answer (CITATION_DRIFT) |

- **Both failed** tq-00003, tq-00039 and tq-00214, and both failed them the same way: a section or a law's year written into a claim.
- **Paired:** ours alone verified 4 questions and Qwen4 alone verified 0 (sign test p = .125).
- **These 39 can no longer judge a fine-tuned model.** 28 of the 39 questions are in our training prompts (D-268). A tuned model is judged on held-out laws and the golden dev set.

## 6a. Re-test under policy /8, with 40 held-out questions (D-269, 5 Dec)

The same Kaggle 2× T4 run served both writers on one llama.cpp build (`8b8de44`), so the build difference noted in
§6 is gone. Policy /8 and the checker fixes applied to both.

| | Qwen3.8-27B (ours) | Qwen4-35B-A3B |
|---|---|---|
| The 39: verified | **37** | 33 |
| The 39 without the 2 drifted packets (smoke-07, tq-00057) | **36 / 37** | 32 / 37 |
| **Held-out 40** (laws not in the training prompts): verified | 34 | **36** |
| All 79: verified / clean | **71** / 66 | 69 / 66 |
| Paired, the 39 / held-out 40 | 5 alone / 3 alone | 1 alone / 5 alone |
| Median seconds per answer | 124 | **43** (2.9×) |
| Reading / writing speed (tokens a second, median) | 471 / 11.1 | 750 / 42.9 |
| All 79 answers | 163 min | 58 min |
| GPU memory loaded | 10.1 + 10.8 GiB | 10.9 + 10.4 GiB |

- **On unseen laws Qwen4 is level with ours** (36 against 34; 5 against 3 paired, not significant). On the 39 ours
  is ahead, but 28 of those are its training prompts' questions.
- **Qwen4's 10 refusals are format rules:**
  - 4 have quotes under 3 words, mostly a list's lead-in quoted alone ("except—"), with each item quoted separately;
    ours quotes the lead-in and the first item together;
  - 3 have quoted words that are not in the evidence;
  - 3 have no verified short answer. In tq-00007 its short answer runs long and stops mid-sentence.
- **Ours failed** 4 as incomplete (one leaves a "notwithstanding" conflict undisclosed), 3 on invalid quotes, and
  1 because it wrote "section 2" into a claim.
- Every answer, word for word: `docs/writer-answers/policy8-2026-12-05.md`.

## 7. How each answers

**Both write the same JSON structure:** a short answer, rules, qualifications, each claim tied to an evidence handle and a quote. The style differs.

**Same question, both verified (smoke-01, "What is the punishment for qatl-i-amd?").** Each writer's short answer:
- **Ours:** "The punishment for qatl-i-amd is death as qisas, death or imprisonment for life as ta'zir, or imprisonment
  up to twenty-five years, subject to the conditions in the provision."
- **Qwen4:** "A person who commits qatl-i-amd may be punished with death as qisas, or with death for imprisonment for
  life as ta'zir, or with imprisonment up to twenty-five years, depending on the circumstances."

Qwen4 copies the law more literally: "death for imprisonment for life" is the printed text's own slip. It also adds the definition of the offence as a rule (6 claims against ours' 5). Ours states more exceptions: 42 qualifications on the 39 prompts against Qwen4's 31.

**Qwen4's typical failure (tq-00032, "What does section 17 of the Security of Pakistan Act, 1952 provide?"):**
- **Qwen4** opened with "Section 17 of the Security of Pakistan Act, 1952 bars courts from…". Under INV-1 a citation is rendered from our records, never written by the model, so T0 refused the whole answer.
- **Ours** wrote "The provision bars courts from questioning orders…" and passed.

Ours makes the same mistake too (4 refusals of this kind), just less often. This is the fine-tuning target for either model.

**Is Qwen4 correct? What reading the flagged answers showed:**
- Our convention checker flagged 5 Qwen4 claims. Read against the law, **4 are the checker's mistakes**:
  - "not less than three years" was flagged as a ceiling stated as fixed, but it is the law's own floor;
  - "is not limited to money; it includes…" was flagged as calling an inclusive definition exhaustive, but it says the opposite.

  The checker misfires on Qwen4's phrasing, so it is fixed (and re-run on both writers) before any training set is built from Qwen4's replies.
- **One flag hides a real error our checks missed.** In smoke-06, Qwen4 wrote that where fasad-fil-arz applies "only death as qisas or death as ta'zir applies". The law allows "death or imprisonment for life as ta'zir", so the answer drops imprisonment for life. Ours wrote "only the death or ta'zir punishments apply", which is less exact but not wrong.
- This is one reading, not a full audit. Nobody has yet read all 78 answers against the law; that is the lawyer's oracle set's job (FINETUNE-PLAN §0.5).

## 8. Can Qwen4 be improved to beat ours?

**Why it may work:**
- Every one of its 8 failures is a rule our checks enforce: a written citation, a short quote, a duty the law does not state. Grounded fine-tuning teaches exactly these.
- It already keeps the law's terms slightly better (0.896 against 0.872) and quotes more.

**What stands in the way:**
1. **Memory at our lengths.** Training examples are a median of about 53,000 characters, 78,000 at the 90th percentile and 104,000 at most. The owner's rule is no trimming, and the published recipe trains on 1,024 tokens. A memory probe at full length decides whether one rented GPU is enough.
2. **Which layers learn.** The recipe trains attention only and leaves the experts frozen. LoRA on the experts needs transformers ≥ 5.26 and peft ≥ 0.22, a figure from one adapter author, not verified.
3. **Getting it back into llama.cpp.** The merged model has to be converted to GGUF and quantised. llama.cpp reads `qwen4exp`, but converting a fine-tuned checkpoint is unproven.
4. **It starts behind.** Fine-tuning improves both models, so Qwen4 has to gain at least 4 more answers than ours does.

**39 of 39 is not a realistic promise.** The target is to verify more than ours on unseen questions, with no failure class worse.

## 9. If we switch: what happens to the training set

| Part | Reused or redone |
|---|---|
| Questions and evidence packets (6,389 prompts, `full1`) | **reused**: they do not depend on the model |
| Checked answers from Qwen3.8-27B (2,065 examples from chunks 00–06 and 10; 07–09, 11, 12 landing) | **reused** as teaching examples: a stronger model's checked answers teach a smaller one |
| Preference pairs | **redone with Qwen4's own replies**, so each pair corrects a mistake Qwen4 itself makes |
| Chunks 13–19 and the 36-prompt top-up | **written by Qwen4** (D-268) |
| Chat format, end-of-text token, token counts | **redone** with Qwen4's tokenizer and template (cheap, no GPU) |
| Held-out laws, gold exclusions, no Supreme Court text | **unchanged** |
| Convention checker | **fixed first**: it misfires on Qwen4's wording (§7) |

## 10. Not measured yet

- Qwen4 at 8-bit, and served with its experts in RAM.
- Either model's speed on a production GPU.
- Qwen4's bf16 LoRA memory at 13,000–20,000 tokens.
- ~~Converting a tuned Qwen4 to GGUF.~~ Measured (D-272): it converts after a merge step, and serves the same
  tokens as it trains.
- Urdu answers: both are asked in English, with Urdu through the helper (D-201).
- A lawyer's reading of both writers' answers.

## Sources

- `evals/results/modelcmp-qwen4cmp-2026-12-05.json`: Qwen4 grades.
- `legalcmp4`, regraded 5 Dec: ours.
- `docs/MODEL-EVALUATIONS.md` §3; D-201, D-222, D-236, D-267, D-268.
- [Unsloth Qwen4 fine-tuning guide](https://unsloth.ai/docs/models/qwen4/train).
