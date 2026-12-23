# Models evaluated for Nizam-e-Qanoon

Every model the project has tested on its own data or seriously considered, by role, with the measured result
and the decision. Figures come from the decision log (the D-numbers) and `evals/results/`. They are provisional where
the golden sets are: drafts, κ not yet measured. "Test" figures were scored once, after the configuration was frozen.
Vendor figures are marked as such; everything else was measured here.

Compiled 30 Nov 2026 (D-212); brought up to date on 1 Dec 2026 (D-231). Do not edit a measured figure by hand: a new
measurement gets a new decision entry and then a new line here.

## At a glance: the models in service (1 Dec 2026; writer replaced 6 Dec, D-278)

Every role is decided (D-224). "Served precision" is what production runs; each 4-bit choice was measured against
16-bit on our data, except the writer's, which `quantcmp` is measuring now.

| Role | Model (pinned) | Served precision, runtime | Where it runs | Deciding figure (our data) | Status |
|---|---|---|---|---|---|
| **Writer** (answers; also writes the coverage set's questions, D-230) | **Qwen4-35B-A3B** (owner, 6 Dec, D-278), thinking off | 4-bit Q4_K_M GGUF (32.9 GB, three files; the n-gram table in host RAM), llama.cpp `8b8de44`, JSON-schema grammar | GPU host | policy /8, 2× T4: 69/79 verified, 66 clean; held-out 40: 36 against Qwen3.8-27B's 34; 43 s median, 2.9× faster (D-269) | **served**; fine-tuning is the last step (D-275) |
| Writer until 6 Dec | Qwen/Qwen3.8-27B, thinking off | 4-bit Q4_K_M GGUF (19.4 GB) | — | 35/39 verified (D-222); 37/39 and 34/40 held out under /8 (D-269) | **replaced** by Qwen4 (D-278) |
| Writer backup | Gemma-4-31B-it | 4-bit | — | 28/39; paired against ours 3 to 10 (D-222) | named, not served |
| **Embedder, GPU** | Qwen3-Embedding-8B | 4-bit NF4 question encoder; index `bit(4096)` | GPU host | best permitted .770, Urdu .956 (D-224); hybrid r@50 test .951; NF4 = fp16 on served search (D-165, D-169) | **kept** |
| **Embedder, CPU and offline** | BAAI/bge-m3 | int8 ONNX; index `bit(1024)` | CPU (laptop, server, offline pack) | best CPU-sized model, .555 on the CPU slate (D-224) | **kept** |
| **Reranker, GPU** | Qwen3-Reranker-8B | **4-bit NF4, the default (D-232)**; its own gate calibration keyed `@nf4`; the fp16 bundle is kept for a host that chooses it | GPU host | test NDCG@10 .531 → .775; ours .832 vs bge-v2-gemma .822 (D-220); NF4 dev +0.5 [−1.4, +2.3] vs fp16 (D-182) | **kept** |
| **Reranker, CPU** | mMiniLM distilled from the 8B | int8, 10 passages × 800 characters | CPU | test NDCG@10 +2.2 [+0.6, +3.8] over off-the-shelf (D-181) | **kept** |
| Precedent paragraph chooser | Qwen3-Reranker-8B | as the GPU reranker | GPU host | test .654 → .769 (D-176) | **kept** |
| Claim checker (T2) | — (mDeBERTa-v3 XNLI built, **off**) | — | — | rejected correct legal claims; int8 broken (D-201, D-211) | off; ModernBERT-large-zeroshot if it returns (C3) |
| Urdu helper | **none** | — | — | asked in Urdu 9/12 verified against 10/12 for a faithful English translation, same evidence (D-216, D-219); no translator helped search (§8) | **none by default** (C1); Hy-MT3-7B ruled out (it misread *zamanat*) |
| OCR | Google Document AI + Tesseract cross-read | — | cloud + CPU | a page is released only where the two agree (D-114) | kept |

Tested and not chosen (details in §1–§8): bge-m3 and five others as GPU embedders; Qwen3-Reranker-0.6B/4B,
bge-reranker-v2-m3/-gemma, gte-multilingual, mxbai; Gemma-4-31B, Qwen3.6-27B, Mistral-Small-3.2-24B; gpt-oss-20B
Indian-legal, Saul-7B, SaulLM-54B; Hy-MT3-7B, GemmaX2, Gemma-4-E4B and Index-Translate as translators; mDeBERTa as T2.
Excluded on licence: jina-reranker-v2 and Linq-Embed (non-commercial).

**Serving cost, measured** (2× T4, the writer, D-230):
- writing 11.0 tokens/s, reading about 475 tokens/s;
- 117 s per median answer (69 s with its prompt cached);
- 20.9 GB loaded at a 32k context.

Estimates for other GPUs are in PRODUCTION-READINESS-PLAN §8.

> **Serving, 8 Dec 2026.** The writer is Qwen4-35B-A3B (D-278), served 4-bit by llama.cpp on a Kaggle session (D-333).
> Retrieval is served on the 8B encoder and reranker only, both NF4, from a second Kaggle session (owner, D-338): the
> CPU models measured below (bge-m3 int8, the distilled mMiniLM) are kept for evaluation and are not used to serve
> unless the owner asks. Each 8B model in NF4 fits one T4; the reranker beside the encoder on one card ran out of memory
> on a 50-passage batch, so each has a card to itself.

## Changes to make (from the measurements; D-215)

Each row is a change the evidence calls for, kept here until it is applied. When one is applied, its row moves to
"Done", with the commit and decision.

| # | change | evidence | where it lands | status |
|---|---|---|---|---|
| C1 | **Urdu helper: none by default.** A helper is added only if a test shows the writer needs one. If one is needed: GemmaX2-28-9B (check the Gemma licence) or Gemma-4-E4B (Apache-2.0); never Hy-MT3-7B | §8: for search, no helper was best (.774, against at most .710 from any translator); Hy-MT3 ranked last and misread *zamanat* (bail). Two jobs are untested: (a) whether Qwen3.8 answers an Urdu or Roman Urdu question as well as its English meaning, on the same evidence (31 dev questions, graded by the production checks); (b) Qwen3.8's own Urdu answers against a helper's, read by a native reader | D-200 (superseded in part); docs/FINETUNE-PLAN.md §1, §5 | **default decided (none). Test (a) done (§8.1, D-216, D-219): on the same evidence, asked in Urdu 9 of 12 verified, in a faithful English translation 10 of 12; the one difference is a citation the writer wrote, not a misreading. The writer needs no helper to read. Test (b) open** |
| C2 | **Search Urdu questions as written; translation never feeds retrieval** | §8: no translator beat the question as asked (best .710 against .774 r@50, CPU profile) | docs/05 §8.3; docs/04 query understanding; the helper's integration: it serves the writer and the Urdu rendering only | **decided; apply when the helper is built** |
| C3 | **If a model checker (T2) returns: ModernBERT-large-zeroshot-v2.0 replaces mDeBERTa**, exported and checked (int8 against fp32, as D-196 did) and calibrated on lawyer-labelled claims | §4: AUROC .856 against .720, accuracy .819 against .627, on 164 of our claims | `nizam/inference/nli.py` (bundle), `nizam/generation/t2_calibration.json`, `tools/nli_quantize.py`, D-196 (superseded in part) | **conditional: T2 stays off (D-201, D-211)** |
| C4 | **Keep Qwen3.8-27B as the writer against legal LLMs** | §7: on the same 9 questions, Qwen verified 9 of 9 and gpt-oss-20B Indian-legal 0 of 9; the legal model answered from memory, wrote citations and stated the wrong law on eviction | no change | **decided (§7.3, §7.5, D-217, D-221, D-223): Qwen 35 verified (after D-218), gpt-oss-20B 1, Saul-7B 0 (and 0 again inside its context, with or without the grammar), SaulLM-54B 0 (faithful to the evidence, but no JSON, writes citations, never stops)** |
| C5 | **Look at retrieval for general questions where a community's personal law outranks the general law** | §3 and D-211: "minimum age of marriage for a girl in Sindh" retrieved the Sindh Hindus Marriage Act first, and the writer applied it to everyone | L3 ranking (docs/04); the D-211 scope rule already keeps such answers out of training | **to investigate** |
| C8 | **The CPU gate answers almost no Urdu question as asked** | 30 Nov (`tools/kaggle/urdu_writer_export.py`): of the dev split's 31 Urdu questions, the CPU profile's gate passed **3** as asked, against **12** for their English meanings. Searching Urdu finds the law (r@50 .774) but the gate does not trust it | L3 gate calibration for Urdu (docs/04 §8; D-102, D-175); the GPU profile is to be measured the same way | **to investigate** |
| C6 | Writer, 24–31B: keep or replace Qwen3.8-27B | `writercmp3` (§3, D-222), same 39 prompts: Qwen3.8-27B 35 verified, Gemma-4-31B 28, Qwen3.6-27B 14, Mistral-Small-24B 12; paired against Gemma 10 to 3 | Gemma-4-31B named the backup writer (FINETUNE-PLAN §5) | **decided: keep Qwen3.8-27B** |
| C7 | Embeddings and rerankers: keep or replace Qwen3-Embedding-8B, bge-m3 and Qwen3-Reranker-8B | `slatecmp3` (§1, §2, D-220): **rerankers done**: ours .832, bge-reranker-v2-gemma .822 (2.5B; Roman Urdu .507 against .867; licence to check), Qwen3-4B .782, mxbai .685. **Embeddings** (`slatecmp4`, D-224): Qwen3-Embedding-8B .770 (Urdu .956, Roman Urdu .860), Linq .754 (non-commercial), e5-mistral .686, gte-Qwen2 .667, arctic .658, bge-m3 .647; CPU-sized on the CPU slate: bge-m3 .555 best | — | **decided: keep all three (Qwen3-Embedding-8B, bge-m3, Qwen3-Reranker-8B); bge-v2-gemma and arctic-l-v2 noted** |
| C9 | **Cut the writer's tokens, in and out, without losing an answer** (owner, 30 Nov). Steps, each kept only if dev shows no loss (verified answers, necessary units kept, the gate unchanged), as D-180 did for the reranker: (1) cache the fixed policy and schema prefix on the serving host; (2) send a definition only when its term appears in a governing provision or the question; (3) a smaller evidence budget (50,000 → about 25,000 characters; `NIZAM_EVIDENCE_CHARS`), measured; (4) drop what the model cannot use from FINDINGS (the `omitted` and `continued_definitions` lists of provision ids); (5) a shorter output: shorter schema keys, no repeated scaffolding, and a fine-tuned writer trained to be brief. The full plan is in §10 | §10, measured on `legalcmp4`'s 39 prompts: median 18,905 tokens in (policy and schema about 3,000; evidence about 15,000), about 900 out. On 2× T4 reading took 40 s (34%), writing 81 s (66%). Verified answers cited a median 4% of the evidence characters, and 3 of 566 definitions. Of the ~3,000 characters of output JSON, about 1,100 are the answer (quotes and claim text) | nizam/retrieval/assembly.py (budget, definitions), nizam/generation/prompt.py (FINDINGS), nizam/generation/contracts.py (schema keys; a contract change, its own decision), the serving host's prefix cache (docs/09b), FINETUNE-PLAN §1 | **next (D-227): the models are final; it must land before the full training run, because the training data is written against the prompt and output format.** Step 1 is serving-only. |
| C10 | **Saul-7B: a fair run inside its context** (owner, 30 Nov) | §7.3: Saul-7B wrote noise on prompts of 11k–27k tokens; its window is 4,096 tokens. The same 39 questions are re-assembled under a 4,000-character evidence budget (prompts median about 7,000 tokens), and Saul-7B (with and without the grammar) and the writer answer those same prompts (D-218) | tools/kaggle/small_packet_export.py; §7.5 | **closed (D-223): 0 of 39 with and without the grammar; it reads the evidence now but paraphrases instead of quoting and writes citations. Saul-7B is out** |
| C11 | **The writer writes citations into claims** (4 of 39 replies refused at T0, §7.4) | a law's title with its year (2), "sub-section (8)" (1), the user's own "section 20" (1); 3 of the 4 where it had to name a law it could not cite by a handle | fine-tuning on clean answers (main fix); then, measured on dev, a yearless short name per law in the manifest and a line in rule 2 about citations in the question (policy /5); never a repair prompt (docs/05) | **fine-tuning planned; the prompt change to measure.** The pilot (D-225, 400 replies) gives it scale: 35 replies refused for a citation. 20 wrote a section, sub-section or Part number, 12 of them on lookup questions ("what does section N say"). 15 wrote a law's title with its year, spread over the open, citizen and professional forms. **Policy /5 built (D-228)** and being measured (`pol5ab`):
  - read one by one, 22 of the 35 repeat a number from the cited item's own words, 9 repeat the question's
    citation, and 4 name a law with its year;
  - /5 adds a LAWS list of yearless names ("the earlier/later" where two laws share a name) and rules for the
    first two cases. |
| C12 | **The writer's precision: 4-bit, 6-bit or 8-bit** (owner, 1 Dec: "8-bit or 4-bit, whichever suits, if nothing is affected much") | Q4_K_M 19.4 GB, Q6_K 22.0 GB, Q8_0 28.6 GB; writing speed falls with size (decoding reads every weight once per token); the cache is only about 2 GB at 32k, because 16 of 64 layers have attention (D-230) | the serving build (FINETUNE-PLAN §4 quantises the tuned model to the same choice); PRODUCTION-READINESS §8 | **running: `quantcmp` (account 2), the 39 prompts. Rule: 4-bit stays unless 6- or 8-bit verifies clearly more** |
| C13 | **Training-set coverage**: 0 Urdu or Roman Urdu questions, 0 situations, 0 judgment packets, GB 22 (D-229) | §5.2 of PRODUCTION-READINESS; LIMA and RAFT: the count teaches form, the coverage teaches the cases | `tools/finetune/rewrite_export.py`, `rewrite_import.py` (D-230) | **running: `rewrite1` (account 4), 600 seeds → situation, Urdu, Roman Urdu. Precedent examples wait for the precedent context in the packet** |
| C14 | **Speculative decoding** | the official GGUF repository ships an MTP head (`mtp-…Q8_0`, 3.2 GB) and a draft model (`dflash-…`, 1.1–2.1 GB) | serving host (docs/09b) | **to measure:** does the pinned llama.cpp use them, and the speed gain with identical output |
| C15 | **A judge for risk-tagged claims** (A2) | the leading vendors verify support separately (Shepard's Verify); T2's NLI failed on legal text | docs/05 §5 strict tier | **to build after the oracle set exists**; adopted only if its false rejects are ≤ 5% |
| C16 | **One bounded second retrieval for what the evidence refers to** (A3) | 22 of 35 citation refusals were references to provisions not in the packet (D-228); IRCoT | L3 assembly / orchestrator; never a model tool (D-187) | **to build and measure on dev** |

**Done:**
- T0's quotation pattern no longer takes possessive apostrophes for quotation marks, and assembly timings no longer
  reach the prompt (D-216);
- the multi-model kernel's guards (D-214);
- the one-job-at-a-time Kaggle scheduler (`<CORPUS_ROOT>/acquire/work/sched.sh`);
- the training-data bar (D-211).

## 1. Embeddings (L2/L3 dense search)

**Bake-off for the first space (D-098).** Each model embedded all 1,132,245 chunks on a Kaggle T4. Dev, 108
answerable cases:

| model | full r10 / r50 | binary r10 / r50 | binary − full r50 [95% CI] | Urdu (Arabic script) binary r50 | GPU time |
|---|---|---|---|---|---|
| **BAAI/bge-m3** (chosen for CPU) | .653 / .768 | .620 / .713 | −5.6 [−12.0, +0.5] | **.571** | 1.5 h |
| intfloat/multilingual-e5-large-instruct | .634 / .745 | .407 / .565 | −18.1 [−28.7, −7.9] | .500 | 1.5 h |
| Qwen/Qwen3-Embedding-0.6B | .676 / .792 | .662 / .769 | −2.3 [−7.4, +2.3] | .429 | 4.0 h |

Qwen-0.6B's overall lead in binary was not significant (r50 +5.6 [−2.8, +13.9]) and it was weaker on Urdu, so bge-m3
was chosen.

**The second space, Qwen3-Embedding-8B (D-099).** Storage form, dev:

| form | r10 | r50 | MRR@10 | bytes a chunk |
|---|---|---|---|---|
| full float 4,096 (reference) | .843 | .940 | .627 | — |
| **bits 4,096 (chosen)** | **.866** | **.968** | .626 | 512 |
| bits 2,048 | .838 | .963 | .614 | 256 |
| bits 1,024 | .806 | .944 | .591 | 128 |

On the served path:

| | dev r10 / r50 / MRR@10 | test r10 / r50 / MRR@10 |
|---|---|---|
| bge-m3 hybrid | .616 / .764 / .412 | .535 / .743 / .330 |
| **8B hybrid** | **.745 / .958 / .525** | **.750 / .951 / .471** |
| 8B dense alone | .889 / .991 / .659 | .826 / .972 / .629 |

- Against bge-m3, r50 rose about 20 points on both splits, with intervals clear of zero.
- Arabic-script Urdu and Roman Urdu reached 1.0, where Roman Urdu had been 0 with bge-m3.

**Precision of the 8B question encoder (D-165, D-169):** it runs in 8-bit or 4-bit (NF4) with the stored vectors
unchanged. Reranked law dev NDCG@10, 4-bit − fp16: +0.2 [−1.1, +1.4]. The GPU host serves it in 4-bit (half the
memory).

**Sign bits after reranking (ADR-1d, D-112):** bge-m3 binary costs +0.6 NDCG@10 [−1.7, +2.9] after reranking, inside
the 2-point allowance, so the sign bits stay.

**Embedding models as rankers of the dev slates (D-213, D-220).** Each model embeds the question and each slate
passage; cosine orders the slate; the same evaluator as the rerankers. This measures how well a model judges
relevance in our domain. It is a proxy: candidate generation over the whole corpus (recall@50, D-098/D-099) would need
the 1.1M chunks embedded again per model.

| embedder | params | licence (HF tag) | GPU served slate NDCG@10 | by script: Latin / Urdu / Roman Urdu | status |
|---|---|---|---|---|---|
| no ranking (fused order) | — | — | .704 | .695 / .792 / .758 | |
| **Qwen3-Embedding-8B (ours, GPU)** | 7.6B | Apache-2.0 | **.770** | .751 / **.956** / **.860** | `slatecmp4` (D-224); was ~~.542~~ under the defect |
| Linq-Embed-Mistral | 7.1B | **CC-BY-NC-4.0** | .754 | **.765** / .643 / .700 | valid; **excluded: non-commercial** |
| e5-mistral-7b-instruct | 7.1B | MIT | .686 | .694 / .586 / .671 | `slatecmp4` |
| gte-Qwen2-7B-instruct | 7.6B | Apache-2.0 | .667 | .648 / .947 / .652 | `slatecmp4` |
| snowflake-arctic-embed-l-v2.0 | 568M | Apache-2.0 | .658 | .657 / .667 / .652 | valid |
| bge-m3 (ours, CPU) | 568M | MIT | .647 | .672 / .663 / .138 | valid |
| multilingual-e5-large-instruct | 560M | MIT | .604 | .613 / .521 / .540 | valid |
| Qwen3-Embedding-0.6B | 0.6B | Apache-2.0 | .560 | .603 / .383 / .000 | `slatecmp4`; was ~~.531~~ |

**On the CPU's own slate** (hybrid, the CPU profile): among CPU-sized models (≤ 600M), bge-m3 .555,
arctic-l-v2 .545, me5-large .541, Qwen3-0.6B .538. Our 8B is .651 there, but it is not CPU-sized.

**Decision (C7, D-224): keep both embedders.**
- Qwen3-Embedding-8B is the best permitted embedder on the served slate, and the best on Urdu by a wide margin.
  Linq is better only on Latin-script questions (by .014) and may not be used.
- bge-m3 stays on the CPU: it is the best CPU-sized model on the CPU slate. arctic-l-v2 is within a point and
  keeps Roman Urdu far better (.652 against .138, on 5 cases). It is worth a full recall test on the corpus if the
  CPU's Roman Urdu becomes the priority, since its licence is Apache-2.0.

- **The defect (D-220).** The kernel appended the tokenizer's declared end token after every text. Qwen3-Embedding's
  tokenizer already ends each text with `<|endoftext|>` but declares `<|im_end|>`, so the vector came from an extra
  token the model never pools. Our own 8B scored .542, below the unranked slate, though it serves recall@50 .958.
  - The model cards (read 1 Dec) tokenise as shipped and append nothing.
  - Linq's tokenizer already ends with its own end token, so nothing was appended and its row stands. The 568M
    models pool CLS or mean, so they are unaffected.
  - `slatecmp4` reran the four with the cards' tokenisation. The code path agrees with sentence-transformers on
    Qwen3-Embedding-0.6B (minimum cosine 0.9998 on 16 passages).
  - The fix moved the Qwen3 models a great deal (8B scores correlate .80 with the defective run). It barely moved
    gte-Qwen2 and e5-mistral (correlation .99999; their tokenizers add no end token, so one appended end token
    changed little).
- bge-m3 collapses on Roman Urdu (.138), as it did for retrieval before the 8B space (D-099).

**Judgments:**
- A per-judgment "card" embedding was measured on dev and **not adopted**: it made results worse (D-155).
- Embedding judgment chunks in the 8B space lifted precedent dev hit@10 from .686 to .714 and recall@50 from .738
  to .790 (D-158, D-166).

## 2. Rerankers (L3)

**Bake-off (D-101).** Dev, 108 answerable cases, 11,346 pairs scored on Kaggle T4s in fp16. NDCG@10 / MRR@10:

| slate | unreranked | mMiniLM | gte-ml | bge-v2-m3 | Qwen3-0.6B | Qwen3-4B | Qwen3-8B |
|---|---|---|---|---|---|---|---|
| GPU: citations + dense | .704 / .659 | worse than unreranked | | | | .782 / .739 | **.832 / .802** |
| GPU: hybrid | .573 / .524 | | | | | | .824 / .797 |
| CPU: hybrid | .454 / .412 | .496 / .450 | .546 / .499 | **.601 / .567** | .567 / .527 | (too large) | |

- bge-v2-m3 was the most accurate CPU-sized model but took **35 s** for 50 passages on the laptop. gte-ml's int8
  build lost its accuracy (.457). So the CPU serves int8 mMiniLM at 800 characters × 10 units: dev .512, test .449,
  rerank p50 ~680 ms.
- **Served, test scored once:** GPU .531 → **.775**, +24.4 NDCG@10 [16.2, 32.9]; CPU .376 → .449, +7.3 [2.0, 12.6].

**Later reranker experiments:**

| experiment | result | decision |
|---|---|---|
| mMiniLM fine-tuned on the courts' own citations (no Supreme Court text) (D-171) | test NDCG@10 +3.5 [+0.9, +6.2] | **not adopted**: its refitted gate answered 15 test questions against 55 |
| Per-layer weight-merge search, CPU (D-177) | ranked best, gate passed fewer | not adopted |
| mMiniLM **distilled from the 8B** (D-181) | test NDCG@10 +2.2 [+0.6, +3.8]; CPU gate 55 passed at .927 | **adopted** |
| 8B passage length and depth (D-180) | 800 characters rank the same as 1,600 (dev −0.1 [−1.7, +1.3]); fewer than 50 passages failed | 800 × 50 served |
| 8B in 4-bit, NF4 (D-182) | dev NDCG@10 +0.5 [−1.4, +2.3] vs fp16; test 167 passed at .934; 23.3 s per 50 on a T4 | adopted for a one-card host (memory, not speed) |
| 8B reranking precedent (D-167) | dev hit@10 .714 → .600: better paragraphs, worse judgments | not adopted |
| 8B choosing the paragraph a judgment shows (D-176) | test .654 → .769 | adopted, GPU profile |

**Rivals measured on 30 Nov (D-213, run `slatecmp2`; the same dev slates and evaluator as D-101):**

| reranker | params | licence | GPU citations + dense | GPU hybrid | CPU hybrid | Urdu script / Roman Urdu (GPU hybrid) |
|---|---|---|---|---|---|---|
| no reranker (fused order) | — | — | .704 | .573 | .454 | .625 / .515 |
| **Qwen3-Reranker-8B (ours)** | 8.2B | Apache-2.0 | **.832** | **.824** | — | — |
| mxbai-rerank-large-v2 | 1.5B | Apache-2.0 | .685 (below no reranker) | .692 | .622 | **.316 / .221** (below no reranker) |

- **Ours stays, by a wide margin** (+14.7 NDCG@10 on the served slate).
- mxbai would be the best CPU-profile reranker measured (.622 against bge-v2-m3's .601), but at 1.5B it is not
  CPU-sized, and it **hurts Urdu badly**.
- jina-reranker-m0 could not be loaded (no weights file its loader recognises); it is CC-BY-NC anyway, so it is
  dropped.
- bge-reranker-v2-gemma, and all eight embedding models, ran out of GPU memory in `slatecmp2`: the first 8B
  embedder's batch was too large, and later models inherited the full GPUs. They are rerun in `slatecmp3`, each model
  in its own process, at 512-token passages.

**`slatecmp3` (1 Dec, D-220; same slates and evaluator; `evals/results/rerank-slatecmp3-dev-2026-12-01.json`):**

| reranker | params | licence (HF tag, read 1 Dec) | GPU citations + dense (served) | GPU hybrid | CPU hybrid | GPU served, by script: Latin / Urdu / Roman Urdu |
|---|---|---|---|---|---|---|
| no reranker | — | — | .704 | .573 | .454 | .695 / .792 / .758 |
| **Qwen3-Reranker-8B (ours)** | 8.2B | Apache-2.0 | **.832** | **.824** | .687 | .828 / .864 / **.867** |
| bge-reranker-v2-gemma | 2.5B | Apache-2.0 tag; built on gemma-2b (Gemma terms: check) | .822 | .800 | .684 | **.830** / **.930** / .507 |
| Qwen3-Reranker-4B | 4.0B | Apache-2.0 | .782 | .792 | .673 | .776 / .876 / .763 |
| mxbai-rerank-large-v2 | 1.5B | Apache-2.0 | .685 | .692 | .622 | — |

- **Ours stays.** It is best on the served slate. bge-v2-gemma comes within one point (.822 against .832 NDCG@10;
  MRR .791 against .802), at under a third of the size.
  - The rule (a cheaper model within 1 point on both measures replaces the best) does not pick it, by 0.1 point on
    MRR.
  - It is much worse on Roman Urdu (.507 against .867, 5 cases), the main input path.
- **A candidate to keep in mind for a smaller GPU host:** bge-v2-gemma, if its licence allows and if Roman Urdu holds
  on more cases. Urdu script is 7 cases and Roman Urdu 5, so these per-script figures are direction only.
- The CPU-hybrid column is a GPU-sized model on the CPU's slate, not a CPU candidate (the CPU serves the distilled
  mMiniLM, D-181).

## 3. The writer, 27–32B in 4-bit (L4)

**Owner's frame (D-187):** a self-hosted 27–32B open-weight model in 4-bit, fine-tuned on the grounded task. It
holds no tools; the reranker and the gate stay.

**Candidates (D-198, D-199).** Verified 30 Nov from the Hugging Face API and the UrduMMLU leaderboard (zero-shot %):

| model | licence | params | context | UrduMMLU overall / Humanities |
|---|---|---|---|---|
| google/gemma-4-31B-it | Apache-2.0 | 31.3B | 262,144 | 76.38 / 63.25 (best open model ≤ 35B) |
| **Qwen/Qwen3.8-27B** (chosen) | Apache-2.0 | 27.8B | 262,144 | not yet listed |
| Qwen/Qwen3.6-27B | Apache-2.0 | 27.8B | — | 69.22 / 55.71 |

- Olmo-3.1-32B lists English only, and Mistral-Small-3.x-24B does not list Urdu.
- **Decision (owner, D-201):** Qwen3.8-27B with thinking off. The writer answers in English, and Urdu goes through
  the helper (§5).
- Gemma-4-31B was run on our data in `writercmp3` (below).

**The bake-off (`writercmp3`, D-222).** Kaggle 2× T4, account 2, llama.cpp Q4_K_M, schema grammar on, greedy.
- The same 39 prompts as the legal comparison, byte for byte (39 of 39 identical messages): the 9 smoke questions
  and 30 training-style packets.
- Every reply was checked to come from the model named. Graded by the production checks after D-218.

| writer | verified | clean | smoke 9 | training-style 30 | refused at T0 for a written citation | quote not in the law | incomplete or cut off | median s / output tokens |
|---|---|---|---|---|---|---|---|---|
| **Qwen3.8-27B (ours)** | **35 / 39** | **28** | **9** | **26** | 4 | 0 | 0 | 123 / 907 |
| Gemma-4-31B-it | 28 / 39 | 26 | 7 | 21 | 5 | 3 | 3 | 146 / 853 |
| Qwen3.6-27B | 14 / 39 | 12 | 4 | 10 | 16 | 8 | 1 | 124 / 897 |
| Mistral-Small-3.2-24B | 12 / 39 | 11 | 5 | 7 | 14 | 8 | 5 | 101 / 811 |

**Paired, question by question** (where only one of the two verified):
- ours against Gemma-4-31B: **10 to 3** (exact sign test p ≈ .09: a clear direction, not a proven gap on 39);
- ours against Qwen3.6-27B: 22 to 1;
- ours against Mistral-Small: 24 to 1.

**What the runner-up does differently:**
- Gemma verified 3 that ours lost, and **all three are where ours wrote a citation into a claim** (tq-00003,
  tq-00039, tq-00057, §7.4). So Gemma follows rule 2 a little better there.
- It loses more elsewhere:
  - it wrote citations in 5 of its own replies ("section 5", "Act, 1947");
  - it quoted words not in the law 3 times;
  - 3 answers were left without a verified rule. Smoke-04, the marriage age, was refused by T1: it stated a duty
    and "18 years", which the cited text does not hold. tq-00021 stated "two-thirds", which its source does not
    state.
- It is about 20% slower on a T4 (146 s against 123 s median), at 31B against 27B.

**Decision (C6): keep Qwen3.8-27B.** It verifies most, is smallest and fastest of the top two, and its one
weakness (citations in claims) is the fine-tuning target (C11). Gemma-4-31B is the **backup writer**: if the
fine-tuned Qwen fails its comparison (FINETUNE-PLAN §5), Gemma is the next base to try. Qwen3.6-27B and
Mistral-Small-24B are out: they wrote citations in 16 and 14 of 39 replies.

Results: `evals/results/modelcmp-writercmp3-2026-12-01.json`.

**Qwen4-35B-A3B (`qwen4cmp`, D-267, 5 Dec).** Released 4 Dec 2026 (Apache-2.0): a mixture of experts, 35B main
parameters with about 3B active per token, plus a 20B n-gram embedding table and a 2B MTP head (56–57B on disk);
1M-token context; hybrid linear/sparse attention. Qwen's own chart (agentic and coding benchmarks, thinking mode)
puts it ahead of Qwen3.8-27B on 9 of 12 tests; none of them measures grounded, quote-first answers. Run on the same
39 prompts byte for byte: Kaggle 2× T4, account 2, ggml-org `Q4_K_M` (32.9 GB, three files, rev `06c1bf2`; the
n-gram table kept off the GPU with `-ot per_layer_token_embd=CPU`), thinking off, schema grammar, greedy, llama.cpp
`8b8de44` (the first build that reads `qwen4exp`). The references were regraded the same day with today's checks.

| writer | verified | clean | smoke 9 | training-style 30 | refused at T0 for a written citation | short or invalid quote | incomplete | median s / output tokens | GPU memory loaded |
|---|---|---|---|---|---|---|---|---|---|
| **Qwen3.8-27B (ours)** | **35 / 39** | **33** | **9** | **26** | 4 | 0 | 0 | 123 / 907 | — |
| Qwen4-35B-A3B | 31 / 39 | 28 | 8 | 23 | 5 | 1 | 2 | **50 / 842** | 10.9 + 10.4 GiB |
| Gemma-4-31B-it (regraded) | 29 / 39 | 29 | — | — | 5 | 2 | 3 | 146 / 853 | — |

- **Paired against ours: 0 to 4** (ours alone verified smoke-04, tq-00007, tq-00012, tq-00032; sign test p = .125).
  Qwen4 verified no question ours missed.
- Its refusals are the same kind as ours: a provision or a law's year written into a claim (5: "Section 1" twice,
  "section 2", "Part II", "Ordinance, 1971"), two answers with no verified short answer, one with two-word quotes.
- **It is 2.5× faster** on a T4 (50 s against 123 s median) and leaves about 9 GiB free on the two cards. The
  llama.cpp build took 37 minutes, the download 3. No reply carried reasoning text (thinking was off).
- Not controlled: the references ran on llama.cpp `f6d944f`, Qwen4 on `8b8de44`. Qwen4 scored lower, so a control
  run of ours on the new build would not change the decision.

**Decision (C6 stands): keep Qwen3.8-27B as the writer and the training-data generator.** Qwen4-35B-A3B is noted as
the fast candidate: its speed would cut generation time by more than half, but it verifies fewer, wins no question,
and fine-tuning a day-old mixture-of-experts model has no published recipe. Worth re-running if the fine-tuned
writer's comparison (FINETUNE-PLAN §5) is lost, or when a fine-tuning path for it exists.

Results: `evals/results/modelcmp-qwen4cmp-2026-12-05.json`.

**Re-test under policy /8 (`qwen4p8`, D-269, 5 Dec).** Both writers in one run on one llama.cpp build (`8b8de44`),
Kaggle 2× T4, Q4_K_M, thinking off, schema grammar, greedy, policy /8 with the checker fixes. Prompts: the same 39
plus 40 held-out questions (laws outside the training prompts).

| writer | the 39 verified | the 39 without the 2 drifted packets | held-out 40 verified | all 79 verified / clean | median s (79) | output tokens | GPU loaded |
|---|---|---|---|---|---|---|---|
| **Qwen3.8-27B (ours)** | **37** | **36 / 37** | 34 | **71** / 66 | 124 | 944 | 10.1 + 10.8 GiB |
| Qwen4-35B-A3B | 33 | 32 / 37 | **36** | 69 / 66 | **43** | 803 | 10.9 + 10.4 GiB |

- **Paired:** on the 39 ours alone verified 5 and Qwen4 alone 1; on the held-out 40 Qwen4 alone verified 5 and ours
  alone 3. Over all 79, 8 against 6: no difference shown.
- Qwen4's 10 refusals: quotes under 3 words in 4 answers, mostly a list's lead-in quoted alone ("except—"); quoted
  words not in the evidence in 3; no verified short answer in 3, one with its short answer cut off mid-sentence.
  Ours: 4 incomplete (one undisclosed conflict), 3 invalid quotes, 1 written "section 2".
- **Speed:** median prefill 750 against 471 tokens a second; writing 42.9 against 11.1. 58 against 163 minutes for
  all 79 (2.8×).

**Decision (C6 stands; D-268's aim unchanged):** ours stays the served writer. On unseen laws Qwen4 is level
(36 against 34, not significant), and its failures are format rules that fine-tuning targets.

Results: `evals/results/modelcmp-qwen4p8-2026-12-05.json`; every answer word for word in
`docs/writer-answers/policy8-2026-12-05.md`.

**Decision (D-278, owner, 6 Dec): Qwen4-35B-A3B replaces Qwen3.8-27B as the writer for everything**, supersedes the
C6 decisions above. It writes the answers, the training answers (`full1q4`, D-273) and every labelling or generation
job from now on, and it is the model fine-tuned last (D-275). A tuned writer is judged against base Qwen4 on held-out
laws and golden dev, then test once (FINETUNE-PLAN §0.5). The 27B's measurements above stay as the record.

**Qwen3.8-27B on our data** (Kaggle 2× T4, llama.cpp, Q4_K_M, structured output, graded by the production checks):

| run | policy | verified (of 9) | claims passing | note |
|---|---|---|---|---|
| smoke 2 (D-204) | /2 | 0, then 5 after three check fixes | 30 of 30 | the check fixes, not the model, were the main cause |
| smoke 3 (D-205) | /3 | 7, then 8 after a register fix | 41 of 41 | the one failure: s.309's words quoted under s.311 |

- Speed on a T4: 60–184 s per answer; prompts 45.6k–78.2k characters (about 12k–23k tokens).
- Under the stricter training bar of D-211 (every claim passes; a minority community's law must be named), 12 of
  the 13 verified answers from runs 2 and 3 stay clean.

**Fine-tuning hardware tests (D-206):**
- The Unsloth 4-bit build would not split across Kaggle's two T4s.
- Transformers NF4 gave NaN loss on 6 of 8 examples: fp16 overflow, since the model is bf16 and the T4 has no bf16.
- Training therefore runs on Colab's A100 or the TPU (D-208, D-210).
- **TPU v5e-8, `tpusmoke1` (D-226):** the 27B loaded in bf16 on the 377.8 GiB host and took LoRA r=16
  (116.7M trainable of 27.0B, DeltaNet projections included). It then failed moving the weights to the chips (torch
  2.8 refuses an in-place `p.data` swap to XLA). Fixed and re-queued as `tpusmoke2`. Whether the model trains on the
  TPU is still untested.

## 4. The claim checker, T2 (L4)

**MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7 (D-196):**
- **int8 is broken.** The repository's own int8 graph scored a sentence against itself at entailment .515, where
  fp32 gives .942, and agreed with fp32 on only 64% of 200 corpus pairs. Three int8 graphs of our own also
  collapsed. So fp32 is served: 224–230 ms a pair on the laptop.
- **τ = 0.3894**, provisional, calibrated on synthetic pairs.
- **On real answers it fails (D-211).** Of the 8 verified smoke-run-3 replies it rejected 6, and nearly every claim
  it rejected was correct:
  - a word-for-word copy of its quote scored 0.03;
  - the exceptions in Arts. 10 and 25 and PPC s.489F were read as contradictions (0.86–0.98).

  Only one rejection was a real fault: a Hindu marriage law applied to everyone. A deterministic scope rule now
  catches that.
- **Decision:** T2 is off for serving (D-201) and for selecting training data (D-211).

**Four checkers compared on our own claims (D-213, run `nlicmp`, Kaggle T4; `evals/nli_compare.py`):**

The set has 164 pairs:
- **66 correct claims:** every claim of the clean smoke answers, with the law text it cites;
- **98 wrong twins** made from them by the errors that matter in law: 48 negation flips ("shall" → "shall not"),
  23 changed numbers (a term of years, a deadline, a fine) and 27 modal swaps ("may" ↔ "shall").

The threshold is fixed on the even-numbered claims and scored on the odd ones.

| checker | licence | languages | AUROC | accuracy (held-out half) | wrong caught | correct kept | AUROC negation / number / modal |
|---|---|---|---|---|---|---|---|
| **ModernBERT-large-zeroshot-v2.0** | Apache-2.0 | English | **.856** | **.819** | **.84** | **.79** | .936 / .897 / .679 |
| bge-m3-zeroshot-v2.0 | MIT | multilingual | .766 | .699 | .72 | .67 | .846 / .879 / .527 |
| mDeBERTa-v3-base-xnli (ours, D-196) | MIT | multilingual | .720 | .627 | .68 | .55 | .779 / .890 / .471 |
| xlm-roberta-large-xnli | MIT | multilingual | .638 | .590 | .64 | .52 | .721 / .717 / .425 |

- **Ours is not the best:** ModernBERT-large separates right from wrong claims clearly better (AUROC .856 against
  .720). The writer works in English (D-200), so an English-only checker fits.
- **None is good enough to gate answers on its own.** Even the best would drop about 1 correct claim in 5 and pass
  about 1 wrong claim in 6. **Modal swaps ("may" ↔ "shall") are the weakest point for all four**, and that is exactly
  the distinction T1's shall/may check already makes deterministically.
- At our production threshold (τ .389), mDeBERTa labels .646 of all pairs correctly.
- **Decision stands: T2 stays off (D-201, D-211).** If a model checker is brought back, ModernBERT-large-zeroshot
  replaces mDeBERTa, calibrated on a lawyer-labelled set.
- Limits: synthetic wrong claims, labels from our checks plus an author reading, and 164 pairs.

**LLM checkers considered, not tested (D-198):** Qwen3-14B, Gemma-4-12B-it, Ministral-3-14B. Deferred: no
claim-checking model for now (D-201); prevention first (D-202).

## 5. The Urdu helper (D-200)

> **Superseded (C1; D-216, D-219):** no Urdu helper by default. Measured on our data, the writer reads an Urdu
> question about as well as its English meaning on the same evidence, and no translator improved search (§8).
> Hy-MT3-7B ranked last there and misread *zamanat* (bail). The text below is the 30 Nov recommendation, kept as
> it was.

**Recommended (30 Nov): tencent/Hy-MT3-7B** (Apache-2.0, 7.5B, Urdu among its core languages). Not yet run on our data.

Vendor figures (Tencent's paper; 33-language FLORES-200 averages, no Urdu-only figure):

| model | EN↔33 languages | low-resource↔EN | legal domain |
|---|---|---|---|
| **Hy-MT3-7B** | 93.64 | 90.35 | 91.69 |
| Gemma-4-31B | 93.23 | 85.82 | 87.88 |
| Index-Translate-9B | 92.49 | 87.95 | 88.05 |
| Gemma-4-E4B (8B) | 88.29 | 68.42 | 84.77 |
| Qwen3.8-27B, non-thinking | 85.44 | 78.78 | 88.18 |

- Urdu-targeted 8B models score low on UrduMMLU: Qalb-1.0-8B 34.8, Alif-1.0-8B 34.7. They are not candidates.
- The CPU fallback is Hy-MT3-1.8B.
- **Open:** a native Urdu reviewer reads a sample of its renderings.

## 6. OCR

- **Google Document AI** reads scans; **Tesseract** reads them independently. A page is released only where the
  two agree, and a page where they disagree goes to a human read (D-114).
- **Qwen3-VL-8B** was used as a cross-check reader of the 25th–27th Constitution Amendment Acts (D-076). It dropped
  table columns and misread damaged glyphs; each disagreement was settled against the image.
- **Surya** could not run: CMake could not enable CUDA on the Kaggle image.

## 7. Legal-domain LLMs (D-212, D-213)

**Question:** does a model trained for law write better grounded answers for us than the general writer?

**Design (owner, 30 Nov):** two legal LLMs against two top general models of their size, all on the **same 39
prompts** (the 9 smoke questions plus 30 training-style packets), graded by the same production checks:

| model | kind | base | licence | context | tested as |
|---|---|---|---|---|---|
| Suvir-Misra/gpt-oss-20b-indian-legal | legal (Indian statutes, tax) | gpt-oss-20B | Apache-2.0 | — | Q4_K_M (GGUF aff34310ca41) |
| Equall/SaulLM-54B-Instruct (Jul 2024) | legal (common law) | Mixtral 8×7B | MIT | 32,768 | Q3_K_M (GGUF 80fb1eaf4929); Q4_K_M (26.5 GB) does not fit 2× T4 with its cache |
| **Qwen/Qwen3.8-27B (ours)** | general | — | Apache-2.0 | 262,144 | Q4_K_M |
| google/gemma-4-31B-it | general | — | Apache-2.0 | 262,144 | Q4_K_M |
| Equall/Saul-7B-Instruct-v1 (Mar 2024) | legal, side note | Mistral-7B | MIT | 32,768, 4,096 window | Q4_K_M |

- SaulLM-141B is too large for any host available. LegalEvolver-Qwen3-8B is trained on Chinese law, so it is not a
  fair candidate.
- The Saul models' chat template has no system role, so the policy text heads the first user turn, word for word.

### 7.1 Results so far: the same 9 questions (smoke set, policy /4)

| model | verified | clean (D-211) | claims passing | why answers failed |
|---|---|---|---|---|
| **Qwen3.8-27B (ours)** | **9 / 9** | **8 / 9** | 47 / 47 | — |
| gpt-oss-20B Indian-legal | **0 / 9** | 0 / 9 | 6 / 6 | 3 refused for writing a citation from memory (`FORBIDDEN_CONTENT`); 6 too thin to stand as an answer (`ANSWER_INCOMPLETE`: no verified rule claim) |

Over all 39 prompts, gpt-oss-20B Indian-legal verified **1 of 39**:
- 13 were refused for content written from memory;
- 23 were incomplete;
- 1 was cut off, and 1 quoted words not in its source.

Its replies were short: a median of 125 output tokens, against about 900 for Qwen. Qwen3.8-27B verified 33 of the
same 39 (§7.3).

### 7.2 How the legal model answered, question by question (gpt-oss-20B vs ours)

Read from the graded replies (`evals/results/modelcmp-legalcmp{1,2}-2026-11-30.json`).

| question | gpt-oss-20B Indian-legal | Qwen3.8-27B (ours) |
|---|---|---|
| Can my landlord in Lahore evict me for not paying rent? | **Wrong law, from memory.** "No, the landlord cannot evict you for non-payment … eviction only … under the Code of Civil Procedure, 1908, section 96 … must file an application under section 13". The Punjab Rented Premises Act says the opposite (s.15: failure to pay rent within thirty days is a ground for eviction), and CPC s.96 is about appeals. Refused: a section number written by the model. | Correct, quoted: eviction lies if rent is not paid within thirty days of the due period (s.15); rent is due by the tenth of the next month where the agreement is silent. 6/6 claims, each with the Act's own words. |
| What is the punishment for qatl-i-amd? | A right-sounding paraphrase with **no quote**, and "section 304" written by the model. Refused (INV-1: the model may not write citations). | Verified, 7/7 claims, each resting on the words of PPC s.302. |
| section 302 Pakistan Penal Code | The closest to a good answer: it quoted s.302 and its fasad-fil-arz proviso and asked the deciding fact. But it **wrote "section 304" into a claim** (refused) and **repeated the same conflict block twice**. | Verified, 8/8, including the ta'zir branches, each quoted. |
| What does Article 25 say about equality? | The Article **pasted in one block, unquoted**; no rule claims. Incomplete. | Verified, 3/3, with the women-and-children exception kept as a qualification. |
| Within how many days must an arrested person be produced? | "Within twenty-four hours …" in one line, **unquoted**. Incomplete. | Verified, 3/3, including the **preventive-detention exception** of Art. 10(3). |
| Is a husband required to give notice after talaq? | "Yes, … notice in writing to the Chairman …": correct but **unquoted** and alone. Incomplete. | Verified, 5/5, including the penalty for not giving notice (simple imprisonment up to one year, a fine up to five thousand rupees, or both). |
| Punishment for cheque dishonour? | Correct in substance, **unquoted**, one line. Incomplete. | Verified, 5/5: the general offence, the financial-institution limb and the defence. |
| Punishment for a public servant who takes a bribe? | Correct in substance, unquoted. Incomplete. | Verified, 6/6, quoting the offence's four forms (accepts, obtains, agrees to accept, attempts to obtain). |
| Minimum age of marriage for a girl in Sindh? | "18 years", quoted, but no rule claim. Incomplete. | Verified, but **not clean**: it applied the Sindh **Hindus** Marriage Act to every girl in Sindh (the scope rule of D-211 drops it from training). |

**What the comparison shows:**
- **The legal model knows law but does not do our task.** It answers in one sentence from memory, and it does not
  quote the evidence it was given or split its answer into rule, qualification and condition. Where it relied on
  memory for a Pakistani question, it was wrong in substance (the eviction answer).
- **Our checks caught every one of its failures.** None of its wrong answers would have reached a user: the
  citation it invented was refused at T0, and its unquoted one-liners never passed the gate.
- **Ours is right because it reads, quotes and keeps the exceptions.** Every claim rests on the provision's own
  words, and exceptions a one-liner drops (Art. 10(3), Art. 25(3), the s.489F defence) are kept as qualifications.

**Withdrawn:** a first "Saul-7B" result (9 answered, 8 verified) was Qwen answering from a server left running
(D-214). Saul-7B and SaulLM-54B are being rerun.

### 7.3 All 39 prompts (`legalcmp4`, D-217)

Kaggle 2× T4, account 2, after the D-214 fixes. Every reply was confirmed to come from the model named. The prompts
are the same 39 that gpt-oss-20B answered in `legalcmp2`.

| model | verified | clean (D-211) | claims passing | why answers failed | median output tokens |
|---|---|---|---|---|---|
| **Qwen3.8-27B (ours)** | **33 / 39** | **26 / 39** | 178 / 185 | 4 wrote a law's year or a section number (T0); 1 quoted words not in the law; 1 had no verified rule claim | 907 |
| gpt-oss-20B Indian-legal (`legalcmp2`) | 1 / 39 | 1 / 39 | 26 / 29 | 13 wrote from memory (T0); 23 incomplete; 1 cut off; 1 bad quote | 125 |
| Saul-7B-Instruct | **0 / 39** | 0 | 7 / 7 | 30 had claims with no support; 7 incomplete; 1 forbidden content; 1 cut off | 856 |
| SaulLM-54B-Instruct | — | — | — | **not run:** the server could not build the answer schema's grammar for this GGUF, so all 39 requests were rejected (HTTP 400) before generation. Rerun without the grammar: `legalcmp5` (next row) | — |
| SaulLM-54B-Instruct, no grammar (`legalcmp5`, D-221) | **0 / 39** | 0 | — | all 39 ran to the 2,000-token limit (`T0 TRUNCATED`): prose, not the JSON object; it wrote section numbers and years itself (31 and 35 of 39); in 7 it invented the next user turn and answered that too | 2,000 |

**SaulLM-54B read closely (D-221).** It is the only legal model that used the evidence well. Its answers lead with
the right rule ("a landlord may seek eviction … within a period of thirty days"). Every law line it presented as the
law's text (14 checked) is in the evidence, under the law it named (e.g. "tenth day of the following month",
Punjab Rented Premises Act s.7). But it cannot do our task:
- it ignores the output contract (8 of 39 replies even mention "blocks", none is a JSON object);
- it writes citations itself (INV-1);
- it does not stop: it runs on, and sometimes starts the next "user" turn itself.

With the grammar it cannot run at all on this GGUF. It would need fine-tuning on our format, and at 54B (Q3_K_M to
fit 2× T4) against the writer's 27B there is no case for it.

- **Qwen3.8-27B** repeats its smoke result on the 9 smoke questions (9 verified, 8 clean).
  - On the 30 training-style packets it verified 24.
  - Of its 7 verified answers that are not clean, 6 carry one claim the renderer or T1 rejected, and 1 is the Sindh
    Hindus Marriage Act answer (C5).
  - Its failures are the fine-tuning targets: writing a law's year ("Ordinance, 1971") or "section 2" into a claim,
    where the renderer should print them.
- **Saul-7B cannot read our prompts.**
  - The prompts run from 11,383 to 27,314 tokens (median 21,187). Saul-7B is Mistral-7B v0.1, with a sliding
    attention window of 4,096 tokens (its config, read 30 Nov).
  - Under the schema grammar it filled the JSON with noise: 13 of 39 replies are runs of digits ("4, 4, 4, …"), and
    the rest are claims with empty support.
  - This is the model's design, not our checks: it was built for short legal passages, not a 20,000-token packet.
- **Conclusion for C4:** three legal LLMs measured on the same 39 prompts verified 1 (gpt-oss-20B), 0 (Saul-7B) and
  0 (SaulLM-54B), against 33 for the writer (35 after D-218). Saul-7B's in-context run (§7.5) is the last item.
- Results: `evals/results/modelcmp-legalcmp4-2026-11-30.json` (regraded after D-218: Qwen **35 / 39 verified,
  28 clean**, 187 / 193 claims; the other models unchanged).

### 7.4 Why the writer failed 6 of the 39, and the fixes (D-218)

Each failed reply was read against its evidence.

| prompt | question | what failed | whose fault | fix |
|---|---|---|---|---|
| tq-00001 | rights of nominees | T0: "the quoted words are not in E3". The law prints `unless___` then clause (a); the model wrote "unless (a) such nomination …" | **our checker** | the quote locator reads a dash run (`___`, `—`, `⸻`) as a space (D-218). Now verified, clean |
| tq-00329 | penalty for overloading animals | T1 rejected the short answer, "110000 money is in no cited text". The claim said "fined between ten thousand and one hundred thousand rupees"; T1 read the range as one number | **our checker** | an "and" joins only a smaller part ("two thousand and fifty"); a range is two numbers (D-218). Now verified, clean |
| tq-00003 | release from requisition | a coverage-limit claim named "the Defence of Pakistan Ordinance, 1971" | the model (INV-1) | fine-tuning; see below |
| tq-00057 | power to call for information | a rule claim named "the Requisitioned Land (Continuance of Powers) Ordinance, 1977" | the model | fine-tuning |
| tq-00039 | s.103 Income Tax Ordinance | a coverage-limit claim pointed to "sub-section (8) of the provision" | the model | fine-tuning |
| tq-00214 | penalty for contravention of section 20 | the short answer repeated the user's own words, "section 20 of the Patents Ordinance" | the model | fine-tuning |

**The four model failures** are one habit: writing a law's title with its year, or a section or sub-section number,
into a claim. The policy forbids it (rule 2, INV-1), and T0 refuses the whole reply.
- Three of the four came where the model had to name a law or a part of one it could not cite by a handle: a
  coverage-limit claim pointing outside the evidence (2), and an answer across several laws with the same heading
  (1). The fourth echoed the user's own citation.
- The manifest shows each item's label with its year ("…Ordinance, 1977, s. 3"), and the model copies it.

**How to fix them, in order:**
1. **Fine-tuning (FINETUNE-PLAN §1).** Only clean answers are kept, so the training set never shows a citation in a
   claim's words. It shows the law named in words ("this Ordinance", "the Requisitioned Land Ordinance"). This is
   the main fix.
2. **No repair prompt.** docs/05 rules out asking the model to try again: T0 "whole completion rejected … no repair
   prompt"; its failure table rejects a "repair loop", citing Huang et al., ICLR 2024. The reply stays refused and the user is told the answer could not be verified.
3. **A name to write, measured before adoption (C11).** Give each law in the manifest a short name without its
   year (`say: "the Requisitioned Land Ordinance"`) and add one line to rule 2: a section number in the question is
   still written as "that section". This is a prompt change (policy /5), kept only if dev shows fewer T0 refusals
   and no loss.
4. **Training questions.** "What does the law say about power to call for information?" names no law, and
   retrieval found the same heading in six laws, so the answer had to name laws. Open-form questions (10%, D-208)
   are kept, but their answers are where most citation leaks happen; the pilot's refusals by form will show it.

**What the checker fixes changed in the earlier runs** (regraded; nothing else moved):
- `legalcmp4`: Qwen 33 → **35** verified, 26 → 28 clean.
- `urduwriter` (test a): u-S1-U02 is now verified (its quote crossed a `___`), so Urdu **9 / 12** against English
  8 / 12.
- `legalcmp1`, `legalcmp2`: unchanged.

### 7.5 Saul-7B inside its context (C10, D-218)

- **Set-up.** The same 39 questions were re-retrieved with the same scope, and assembly admitted evidence in its own
  rank order under a 4,000-character budget (`tools/kaggle/small_packet_export.py`, `NIZAM_EVIDENCE_CHARS=4000`).
  - First, a rerun at the served 50,000 reproduced all 39 packets item for item, so the re-retrieval is sound.
  - Prompts: median 22,394 characters (about 7,000 Saul tokens), max 25,808.
  - At 8,000 the median was 27,915. The fixed policy and schema are 10,000 characters, and the FINDINGS id lists grow
    as more is omitted (C9, step 4).
- **Runs** (`legalsmall`, main):
  - Saul-7B with the schema grammar;
  - Saul-7B without it, in case the grammar is what drives a small model to noise;
  - Qwen3.8-27B on the same small prompts.

  All on the same prompts. Saul's server context is 10,240, so no prompt is refused; results will be reported by
  prompt length.
- Qwen's score here is also a first look at C9's step 3 (a much smaller budget), not a decision.

**Result (`legalsmall`, D-223).** Every reply came from the model named. Prompts as each model counted them: Saul
5,891–9,756 tokens (median 8,141); Qwen 5,472–9,203 (median 7,590).

| model, 4,000-character evidence | verified | clean | why answers failed | median s / output tokens |
|---|---|---|---|---|
| Saul-7B, grammar on | **0 / 39** | 0 | 19 quoted words not in the law; 11 wrote a citation ("s. 2"); 7 incomplete (claims with no quote, so no rule claim passed); 2 cut off | 12 / 325 |
| Saul-7B, no grammar | **0 / 39** | 0 | 23 not valid JSON or wrong shape (e.g. "The punishment for qatl-i-amd is death as qisas." as bare prose); 14 cut off; 2 others | 12 / 345 |
| **Qwen3.8-27B** | **31 / 39** | 26 | 7 wrote a citation into a claim; 1 quoted fewer than three words | 86 / 853 |

- **Saul-7B now reads the evidence but cannot do the task.**
  - Inside its context the noise is gone: no digit runs, and its claims are sensible ("A public servant who accepts
    a payment other than legal remuneration … can be imprisoned, fined, or both").
  - But it does not quote the law's exact words, which the policy requires before every rule claim (P1, D-202):
    19 quotes were paraphrases. And it writes citations itself.
  - Without the grammar it mostly cannot hold the JSON shape.
  - Half its prompts were over 8,000 tokens, but the failures are the same kind at every length, so the verdict
    does not rest on length.
  - **Saul-7B is out (C10 closed).**
- **Qwen at a tenth of the evidence (C9, first data point):**
  - 31 verified against 35 at the served 50,000. Paired: 6 lost, 2 gained.
  - The prompt fell from a median 18,905 to 7,590 tokens, and the time per answer from 123 s to 86 s (−30%) on a T4.
  - What was lost is telling. 7 of the 8 failures are citations in claims, mostly in coverage-limit claims ("section
    5", "sub-sections (4)"). With less evidence the model points more often at law it was not given, and names it.
  - So 4,000 is too low, and a cut to the budget raises C11's citation habit. C9's step 3 measures 25,000 on dev,
    as planned, after the models are final.

Results: `evals/results/modelcmp-legalsmall-2026-12-01.json`.

## 8. Urdu helper: first measurements (D-213)

The baseline, measured on the laptop's retrieval (CPU profile, 31 dev Urdu questions, gold units at recall@50):

| input to retrieval | recall@10 | recall@50 | MRR@10 | Urdu script r@50 | Roman Urdu r@50 |
|---|---|---|---|---|---|
| the Urdu question as asked (served today) | .532 | .774 | .304 | **1.0** | .65 |
| the English intended meaning (a translator's ceiling) | .484 | .774 | .317 | .818 | **.75** |

- On the CPU profile, **translation can only help Roman Urdu** (.65 → at most .75). Urdu-script questions already
  retrieve perfectly as asked, from the Urdu query understanding of D-109.
- The GPU profile's 8B space already reads both scripts (D-099). So the helper's main value is for the writer and for
  rendering Urdu answers, not for retrieval.
- The four translation models' first run failed (a kernel defect, fixed: each model now runs in its own process).

**The four translators** (`translatecmp2`, Kaggle 2× T4; each model card's own prompt; greedy; scored on the laptop's
retrieval, same cases):

| model | licence | recall@10 | recall@50 | MRR@10 | Urdu script r@50 | Roman Urdu r@50 | reference words kept |
|---|---|---|---|---|---|---|---|
| *the Urdu question as asked* | — | .532 | **.774** | .304 | **1.0** | .65 | — |
| *the English meaning (ceiling)* | — | .484 | .774 | .317 | .818 | **.75** | 1.0 |
| **GemmaX2-28-9B** | Gemma | **.565** | **.710** | .302 | .727 | **.70** | .204 |
| Gemma-4-E4B | Apache-2.0 | .468 | .677 | .259 | .636 | **.70** | .188 |
| MADLAD-400-7B | Apache-2.0 | **.565** | .645 | .290 | .636 | .65 | .177 |
| Hy-MT3-7B (recommended in D-200) | Apache-2.0 | .387 | .645 | .268 | .727 | .60 | .161 |

**Findings** (31 questions, so one case is about 3 points; read the direction, not the decimals):
- **Hy-MT3-7B, the model D-200 recommended, ranked last, and it fails Roman Urdu**, the main input path.
  - "Na-qabil-e-zamanat jurm mein zamanat kab mil sakti hai?" (when is bail granted in a non-bailable offence) became
    "Can a deposit be considered a debt in the case of breach of deposit?". It read *zamanat* (bail) as a security
    deposit.
  - GemmaX2-9B and Gemma-4-E4B both gave "When can bail be granted in a non-bailable offence?".
- **On Urdu script all four are fluent**, e.g. "On what grounds can a landlord in Punjab evict a tenant?". The
  differences are in Roman Urdu.
- **No translation beat the question as asked** on the CPU profile (best .710 against .774 at r@50). For retrieval,
  the Urdu question should be searched as written; D-109's Urdu query understanding already serves it.
- **So the helper's job narrows** to giving the writer an English question and rendering verified claims into Urdu.
  On the evidence here, **D-200's recommendation does not stand**:
  - GemmaX2-28-9B leads overall, but carries the Gemma licence, to be checked for commercial use;
  - Gemma-4-E4B (Apache-2.0) ties it on Roman Urdu;
  - either should be checked by a native reader before adoption.
- Not measured here: English → Urdu rendering of legal claims, the helper's other job. It needs a native reviewer.

### 8.1 Test (a): does the writer read an Urdu question as well as English? (D-216)

**Set-up** (`urduwriter`, Kaggle 2× T4; `tools/kaggle/urdu_writer_export.py --retrieve-with english`):
- The dev split's 31 Urdu questions were each retrieved once, using the English meaning, because the CPU gate passes
  only 3 as asked (C8). 12 passed and 19 abstained.
- On each passing packet, Qwen3.8-27B (Q4_K_M, thinking off, greedy) answered twice. "u" was the question as the
  person asked it, in Urdu script (7) or Roman Urdu (5). "e" was the golden set's English `intendedMeaning`.
- Only the question differs. The answers were graded by the production checks (T0, render, T1, T4).

| question given to the writer | verified | clean | refused at T0: quote not in the law | refused at T0: forbidden content |
|---|---|---|---|---|
| Urdu or Roman Urdu, as asked | **8 / 12** | 7 | 3 | 1 (wrote "section 5") |
| English `intendedMeaning` | **8 / 12** | 7 | 4 | 0 |
| *regraded after D-218 (dash runs in quotes):* Urdu as asked | **9 / 12** | 8 | 2 | 1 |
| **faithful English translation** (`urdutr`, D-219; same packets) | **10 / 12** | 9 | 2 | 0 |

**The fair comparison (D-219): the question in Urdu against its faithful English translation, same evidence.**
- Urdu 9 of 12, English 10 of 12. Every case verified in Urdu also verified in English.
- The one case only English verified, S2-U04 (forcible occupation of a plot), failed in Urdu because the writer
  wrote "section 5" into a claim (INV-1, C11). It did not misread the question.
- Both forms failed S2-U03 (maintenance) and S3-U05 (AJK rent appeal) by the same quote error.
- So reading Urdu costs at most one case in twelve here, and that one is a citation habit fine-tuning targets.

- **No loss from reading Urdu.** Per case:
  - both verified: 6;
  - only the Urdu: 2 (S10-U02, S3-U03);
  - only the English: 2 (S2-U04, S3-U05);
  - neither: 2. S1-U02 and S2-U03 failed by the same quote error in each language.
  - S5-U01 verified in both forms but is not clean in either.
- The refusals are quote errors (a quoted phrase not in the law), the fine-tuning target (FINETUNE-PLAN §1). They are
  not language errors.
- **A checker defect found and fixed (D-216).**
  - Two English answers were first refused as "quotations". T0's quotation pattern took the apostrophes of "Women's
    … Women's" and "Hindu woman's" for quotation marks.
  - An apostrophe inside or after a word now opens no quotation. Graded before the fix it was 8 (Urdu) against
    6 (English); after it, 8 against 8.
  - Regrading `legalcmp1` and `legalcmp2` with the fix changed no outcome.
- **Limits of this comparison.**
  - The "e" form is a topic label, not a question, e.g. "Disability and employment (Urdu variant of S10-C08)".
  - The rerun (`urdutr`, done) asked the author's faithful English translation of each of the 12 questions on the
    same packets (`tools/kaggle/urdu_writer_translations.json`); the evidence was checked identical (24 of 24
    packets). The translations are the author's, not a native reviewer's.
  - 12 cases: one case is about 8 points, so this shows no meaningful gap, not a proven parity.
- **The answer for C1 (test a):** the writer needs no helper to read the question. Test (b), Qwen's own Urdu
  answers read by a native reader, is still open.
- Results: `evals/results/urdu-writer-test-a-2026-11-30.json` (graded before and after the fixes, and the
  translation rerun).

## 8b. Courtroom voices, text to speech (D-411, D-415)

The courtroom (Nomosphere) speaks every part offline. Bench of 23 Dec 2026 (`tools/kaggle/tts_bench/`, Kaggle T4, five
courtroom lines per voice), each voice scored by UTMOS (predicted naturalness, 1–5) and by the word error rate of
Whisper large-v3 reading its audio back:

| Voice | UTMOS | WER | Decision |
|---|---|---|---|
| Kokoro-82M (Apache-2.0), best voices af_heart, am_fenrir, am_puck | 4.46–4.51 | 0.04–0.07 | **In service for English** (narrator am_fenrir, clerk am_puck) |
| Kokoro-82M, Hindi voices hf_alpha, hf_beta, hm_omega, hm_psi | 4.38–4.45 | ~0.06 | **In service**: bench and counsel, English with a South Asian accent |
| Piper on L2-ARCTIC speakers (D-411) | 3.35 | 0.162 | Replaced for English |
| Parler-TTS large | 1.70 | 10.6 | Rejected: unusable |
| Chatterbox | — | — | Failed inside its own loader; not scored |
| Indic Parler | — | — | Gated download; not tried |
| MMS-TTS Urdu | 3.08 | — | Not adopted: UTMOS is English-trained, so 3.08 against 2.97 decides nothing |
| Piper Urdu (ur_PK) | 2.97 | — | **In service for Urdu** |

Kokoro runs through `kokoro-onnx` on the laptop CPU at about 0.5× real time (about 0.9× while the Unity player renders);
its fp16 and int8 exports were no faster.

## 9. Run log (what happened, in order)

| when (30 Nov) | run | account | what happened |
|---|---|---|---|
| afternoon | `legalcmp1`: Qwen3.8, Saul-7B, SaulLM-54B, 9 prompts | 2 | Qwen valid (9/9). **Saul-7B's 9 replies were Qwen's**: the previous server still held port 8080 (D-214). SaulLM-54B's server could not bind its port. |
| afternoon | `writercmp1`: 4 writers, 39 prompts | 2 | Only Qwen's part was valid (same defect); deleted to free the slot. |
| afternoon | `slatecmpa` | 3 | Ran with **no GPU and no internet**: the account was not yet phone-verified. Deleted. |
| evening | `legalcmp2`: gpt-oss-20B Indian-legal, SaulLM-54B | main | gpt-oss valid: **1/39 verified**. SaulLM-54B failed again (pushed before the fix). |
| evening | `translatecmp`: 4 translators | 4 | Hy-MT3 failed (transformers 5 returns a dictionary from the chat template); the others ran out of GPU memory left by it. Fixed, rerun as `translatecmp2`. |
| evening | `writercmp2`: Gemma-4-31B, Qwen3.6-27B, Mistral-24B | 2 | All three servers started, but the run checked the **old port 8080**, so every model stopped at "connection refused" before answering; nothing wrong was recorded. Fixed; rerun as `writercmp3`. |
| 21:03–22:40 | `urduwriter`: test (a), Qwen3.8 on 12 Urdu cases, 24 prompts | main | Valid. 8 of 12 verified asked in Urdu, against 6 for the English label; 8 and 8 once T0's apostrophe defect was fixed (D-216, §8.1). |
| 23:55–01:50 | `legalsmall`: Saul-7B (grammar on, off) and Qwen3.8 on the 39 questions at a 4,000-character evidence budget | main | Valid: Saul-7B 0 and 0; Qwen 31 (§7.5, D-223). |
| to 01:40 | `writercmp3`: Gemma-4-31B, Qwen3.6-27B, Mistral-Small-3.2-24B on the 39 prompts | 2 | Valid: 28, 14 and 12 verified, against ours 35 (§3, D-222). |
| 21:22–00:30 | `slatecmp3`: 8 embedders + bge-reranker-v2-gemma, each in its own process | 4 | All 9 ran. Rerankers valid (§2). Embedders: the four last-token models' rows invalid (appended end token, D-220). |
| 00:39–02:10 | `slatecmp4`: the four last-token embedders, tokenised as their cards do, with a sentence-transformers check | 4 | Valid: check 0.9998; Qwen3-Embedding-8B .770 (§1, D-224). |
| 23:00–00:15 | `urdutr`: the same 12 cases asked in a faithful English translation, same packets | main | Valid: 10 of 12 verified, 9 clean (§8.1, D-219). |
| to 23:05 | `legalcmp4`: Qwen3.8, Saul-7B, SaulLM-54B on the 39 prompts | 2 | Valid for Qwen (33/39) and Saul-7B (0/39). SaulLM-54B: llama.cpp could not build the schema grammar for its GGUF ("token pieces do not match the text"), all 39 HTTP 400. |
| 23:09–01:20 | `legalcmp5`: SaulLM-54B alone, schema in the prompt, no grammar (`"grammar": false`); a ```json fence is removed before grading | 2 | Valid: 0 of 39, every reply truncated at 2,000 tokens, prose not JSON (D-221). |
| 1 Dec, to 02:38 | `pilot3`: Qwen3.8 on the 200 pilot prompts × 2 | 3 | Valid: 400 replies, all ended "stop"; 91 s median. Clean examples for 149 of 200 prompts, then **171 (85.5%)** once three checker defects were fixed (D-225, FINETUNE-PLAN §3.5). |
| 1 Dec, 05:07–05:48 | `tpusmoke1`: TPU v5e-8, LoRA smoke test of Qwen3.8-27B | main | Ran: model loaded (download 39.5 min), LoRA attached; **failed moving weights to the chips** (`set_data` refused). No step trained. Fixed, re-queued as `tpusmoke2` (D-226). |
| 1 Dec, from 13:50 | `pol5ab`: policy /5 on 214 prompts (the 39 + the 200 pilot, 25 shared), temperature 0 | 3 | running (D-228) |
| 1 Dec, from 14:10 | `quantcmp`: Q6_K, Q8_0, UD-Q4_K_M on the 39 prompts | 2 | done: Q4_K_M 35/32 (baseline) · Q6_K 32/32, 137 s · Q8_0 33/32, 165 s · UD-Q4_K_M 33/30, 114 s; 4-bit stays (C12, D-236) |
| 1 Dec, from 14:19 | `rewrite1`: 600 seeds → situation, Urdu, Roman Urdu questions | 4 | queued, then deleted and pushed again per the owner's queue rule; running (C13, D-230) |
| 1 Dec | `tpusmoke2`: the TPU test with the weight-move fix | main | queued (D-226) |
| evening | queued jobs on main, 3 and 4 | — | Several jobs sat queued for hours with quota available. Deleting and re-pushing freed some. Kaggle gives no reason for a queued job, and in practice only account 2 ran two GPU jobs at once. |

**Pending (1 Dec):**
- the TPU test, `tpusmoke2` (main), queued: the fixed rerun of `tpusmoke1` (D-226);
- the lawyer's first 50 pilot examples.

The pilot is `pilot3`. `pilot1` and `pilot2` were deleted while queued.

## 10. Token budget plan (C9, to do after the models are final)

**Why.** A question costs about two minutes on 2× T4 (the slowest card we use; the serving GPU is not chosen, so no
serving figure is quoted). Measured on `legalcmp4`, Qwen3.8-27B Q4_K_M, the 39 comparison prompts:

| part | median characters | about tokens |
|---|---|---|
| policy and answer schema (system; the same for every question) | 10,349 | ~3,000 |
| evidence manifest | 2,949 | ~900 |
| evidence (~39 items: 9.4 governing, 23.5 definitions, 4.9 references, 0.7 qualifications) | 51,175 | ~15,000 |
| findings (conflicts, coverage) | 1,142 | ~350 |
| **whole prompt** | 67,794 | **18,905** (measured) |
| output: the JSON reply | 3,035 | ~900 (measured 907) |

- Time: reading took 40 s (34%) at about 470 tokens/s; writing took 81 s (66%) at about 11 tokens/s. **Writing
  is the larger cost.**
- Use of the evidence: the 26 readable verified answers cited a median 4% of the evidence characters (mean 7%). By
  role, items cited/given: governing 46/243, definition 3/566, reference 3/122, qualification 0/20.
- Use of the output: of ~3,000 characters of JSON, quotes are 392 and claim text 700. The rest is keys, ids and
  roles repeated per claim.
- **Caution.** "Not cited" is not "not needed". Definitions and qualifications are given so the law is read rightly
  (an exception the model never cites can still stop a wrong claim). Every cut is measured on dev before it is kept.

**Steps, cheapest first:**
1. **Prefix cache.** The system message is identical for every question. llama.cpp and vLLM can reuse its computed
   state across requests. No quality risk; verify on the chosen serving stack.
2. **Definitions by use.** Send a definition only when its defined term appears in a governing or qualification
   item, or in the question. Measure on dev: verified answers, and necessary units kept (D-107's measure).
3. **Evidence budget.** Assembly already admits by rank under `NIZAM_EVIDENCE_CHARS`. Try 25,000 against 50,000
   on dev: necessary units kept, the writer's verified rate, and the gate (it does not read the budget, so it should
   not move). The Saul-7B run at 8,000 (C10, §7.4) is a first data point for the writer, not a decision.
4. **Findings.** The `omitted` and `continued_definitions` lists carry provision ids the model cannot use. Keep counts
   and the `not_built` notes; drop the id lists from the prompt. The packet record (INV-3) keeps them.
5. **Shorter output.** Shorter schema keys and less scaffolding (a contract change: its own decision, with the
   renderer, T0 and the fine-tuning data moved together). Train the fine-tuned writer on concise answers
   (FINETUNE-PLAN §1).
6. **Training is already lean.** Fine-tuning examples are trimmed to about 7,800 tokens at most (`trim_examples.py`,
   D-209). The full packet is only served.

**Done means:** dev shows no loss of verified answers or necessary units, and the median prompt and reply tokens are
reported before and after, with the time per question on the serving host.

## 11. What is still open

- ~~The writer bake-off on our data~~: done (§3, D-222). Qwen3.8-27B kept; Gemma-4-31B the backup.
- ~~Hy-MT3-7B's Urdu on legal text~~: no Urdu helper (C1).
  - Still open: a native reader on the writer's own Urdu answers (C1 b), and on the coverage set's Urdu and Roman
    Urdu questions (C13).
- The writer's precision (C12, `quantcmp`); policy /5 (C11, `pol5ab`); the TPU for training (`tpusmoke2`).
- The fine-tuned writer against its base, tuned 4-bit vs base 4-bit (FINETUNE-PLAN §5).
- A lawyer-labelled oracle set, the only fair way to measure any claim checker.
