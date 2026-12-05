# Fine-tuning Qwen4-35B-A3B on Colab Pro (proposed)

5 December 2026. Written for the owner and the team. It records how Qwen4-35B-A3B would be fine-tuned as the writer under the owner's budget rule: Colab Pro or less, no rented GPU (D-268, D-270).

**Status: proposed.** Nothing here has run yet. Every memory and time figure is arithmetic until the Colab probe (§6) measures it.

**Sources:**
- Qwen4's `config.json`, its model card and its tokenizer README, read from Hugging Face on 5 Dec (repo `Qwen/Qwen4-35B-A3B`, revision `849378c`, 56,823,261,843 parameters in bf16).
- Our own tokenizer measurement.
- Our training-set counts.

## 1. What Qwen4 is made of

**From the model card and `config.json`:**

| Part | Configuration | Parameters |
|---|---|---|
| Layers | 40, hidden size 2048, laid out as 10 × (3 × Gated DeltaNet → MoE, then 1 × Qwen Sparse Attention → MoE) | — |
| Routed experts | 256 per layer, 8 chosen per token; each a SwiGLU of 2048 → 512 → 2048 | 32.2B (92% of the "35B") |
| Shared expert | 1 per layer, also 512 wide, used by every token | 0.13B |
| Router | 2048 → 256 per layer | 0.02B |
| Gated DeltaNet (linear attention, 30 layers) | 16 query/key heads and 32 value heads of 128; conv kernel 4; recurrent state kept in **float32** (`mamba_ssm_dtype`) | ~1.0B |
| Qwen Sparse Attention (10 layers) | 16 query and 2 key/value heads of 256, sigmoid output gate, rotary on a quarter of each head; an indexer (4 heads + 1 shared key, dim 128) picks 2,048 tokens or 512 blocks to attend to | ~0.29B |
| Gated residual | 4 branches, bottleneck rank 256 | ~0.1B |
| Token embedding and output head | 248,320 vocabulary × 2048, not shared | 1.02B |
| **N-gram embedding** | 10,000,000 bigram/trigram rows × 2048, added at layer 2: a lookup, no matrix work | **20.5B** |
| MTP head | 1 layer (full attention + MoE), for drafting tokens ahead | 2B (card) |
| Vision encoder | 27 layers, 1152 wide (not used by us) | ~0.4B |

My arithmetic from `config.json` adds up to 56.5–57.7B, depending on the MTP head's exact size. Hugging Face lists 56.82B.

**Active per token: about 3.06B.**

| Share | Part | Parameters |
|---|---|---|
| 42% | Attention | 1.30B |
| 37% | 8 routed experts + the shared expert | 1.13B |
| 17% | Output head | 0.51B |
| ~4% | The rest | — |

The n-gram rows and the token embedding are lookups and cost almost nothing.

**Three facts that matter for training:**
1. **Memory is dominated by experts that are mostly idle.** 32.2B of the 35B are experts, and any token can reach any expert, so all of them must be loaded. Each token's compute uses about a tenth of the parameters.
2. **The residual stream is 4 branches wide** (gated residual). The activations saved for the backward pass are therefore about 4 × 2048 values per token, not 2048. That is about 10 GB at 15,000 tokens and 20 GB at 30,000, if they stay on the GPU.
3. **The DeltaNet state is float32.** The fp16-only T4s are ruled out for this reason as well as for having no bf16.

**Thinking control:** the card says `enable_thinking=False` is the same as `reasoning_effort="off"`. Our runs used it and no reply carried reasoning text.

**Chat format:** Qwen4's official chat encoding is a Python module (`encoding_qwen4.py`, needs `tiktoken` and `trust_remote_code`). A Jinja template is shipped only "for backward compatibility" (`tokenizer-compat/`), and that template is what llama.cpp serves. **Training must format every example exactly as the server will**, so the template is fixed by rendering it and comparing against llama.cpp's own prompt.

## 2. Tokenizer: the same as our writer's

The README says Qwen4 uses the Qwen3.5 series' vocabulary. Measured on 791 of our training questions, Qwen4 and Qwen3.8-27B produce **identical token ids on all 791**. Both report a vocabulary of 248,077 as loaded (padded to 248,320 in the model).

| Text | Characters per token |
|---|---|
| English training-style questions | 4.35 |
| Situations (plain English) | 4.77 |
| Roman Urdu questions | 3.21 |
| **Urdu-script questions** | **2.50** |
| Whole evidence prompts | 3.44 |

An Urdu question costs about 1.7× the tokens of an English one of the same length. Questions are short and the evidence is English, so this changes example length by well under 1%.

Our training examples (prompt + answer) are about **15,000 tokens at the median, 22,500 at the 90th percentile and 30,000 at the longest**.

## 3. What we teach: legal behaviour and language, not law

**What the writer must learn is how to read and write law from the evidence it is given.** The law itself comes from the sealed packet at answer time (INV-1, INV-5). A model that memorised the statute book would answer from stale law, so no training target asks it to.

**Legal behaviour, by family.** Training examples graded clean after batches 00–12 (3,313 examples and 1,527 preference pairs in all):

| Family | What it teaches | Examples |
|---|---|---|
| Training-style questions (`tq`) | quote first; no written citations; the law's own terms; "the law provides", never advice | 1,351 |
| Law words (`lw`, W1–W2) | keep "prescribed", "cognizable", "gratification" and the like; the everyday word once, in brackets | 389 |
| H1 conflict | "notwithstanding" prevails, "subject to" yields; a conflict block | 192 |
| H2 exception decides | the proviso or "except" clause decides the answer; never drop it | 278 |
| H3 missing fact | the answer turns on a fact not given: conditional branches plus missing_facts | 279 |
| H4 place | the province's or territory's own law, not another's | 218 |
| H6 chain | offence in one section, punishment or definition in another | 73 |
| H7 partial answer | "as may be prescribed" in rules not held: the rule plus a coverage limit | 34 |
| H5 earlier date | the version in force at `as_of` | **0: an open owner decision** |

The family rows overlap with the language rows below: a hard question can also be Urdu or a situation. The drafting conventions run through every family: a ceiling ("may extend to") is a maximum, a floor stays a floor, "includes" is not exhaustive, "deemed" is a fiction, provisos are kept. They are checked on every answer, by `conventions.py` (fixed 5 Dec, D-269) and T1.

**Language.** The writer answers in English (D-201). Its job in Urdu and Roman Urdu is to understand the question, map everyday words to the law's terms ("zamanat" → bail), and answer correctly.

| Language | Examples | Pairs |
|---|---|---|
| Urdu script (`ur`) | 464 | 259 |
| Roman Urdu (`ro`) | 457 | 262 |
| Plain-English situations (`sc`) | 652 | 330 |
| English training-style (`tq`) | 1,351 | 566 |
| Law words (`lw`) | 389 | 110 |

Urdu and Roman Urdu together are 28% of the examples, and every metric is reported per language (FINETUNE-PLAN §0.5). Urdu answers would be a separate decision: Urdu claim text over English quotes needs T1 to read Urdu numbers and modal words, which it does not do today.

## 4. How it is trained

| Setting | Choice | Why |
|---|---|---|
| Method | LoRA adapters; the base stays frozen | the only affordable way, and the base keeps what it knows |
| Base precision | **4-bit (QLoRA) for the experts** if Unsloth's Qwen4 path supports it; attention, shared expert, embeddings and head in bf16 | experts are 92% of memory and frozen |
| LoRA targets, round 1 | Gated DeltaNet in/out projections, sparse-attention q/k/v/o, the shared expert (gate/up/down) | our failures are behaviour (written citations, short quotes, a condition written as a duty); Unsloth's own recipe trains attention only |
| LoRA targets, later only if needed | routed experts (needs transformers ≥ 5.26, peft ≥ 0.22, one adapter author's figure) | adds memory and adapter size; only if round 1 leaves a measured class short |
| Never trained | the router (it decides which experts work: training it risks routing collapse), the n-gram table, embeddings, output head, MTP head, vision | frozen. The vision encoder is not loaded at all |
| Rank / alpha / dropout | 16 / 16 / 0 first (Unsloth's recipe), 32 if the probe has room | FINETUNE-PLAN R1 asked for 32 |
| Learning rate | 1e-4, cosine, warm-up 3% | as FINETUNE-PLAN R1 |
| Sequence | **full length, never trimmed** (owner); batch 1, gradient accumulation 16, no packing | Unsloth: packing on this architecture needs model-specific fixes |
| Loss | on the answer tokens only; the output head is run only on those (about 1,000 of 15,000 tokens) | saves the 17% of per-token compute the head costs on every evidence token, and the 248,320-wide logits |
| Passes | **1 pass first** (not 2); preference training (DPO, β 0.1, reference = adapter off) only if the first pass clearly helps | the budget is met by passes, never by cutting an example |
| Checkpoints | every 200 steps to Google Drive; resume across Colab sessions (24 h at most on Pro, often less) | Colab cuts sessions |
| Format | the exact template llama.cpp serves, thinking off | §1 |

**After training:**
- **No merge.** Merging would need the full 70 GB bf16 base plus the 41 GB n-gram table.
- The adapter is converted to GGUF (`convert_lora_to_gguf.py`) and served on top of the 4-bit base with llama.cpp's `--lora`. **Converting a Qwen4 adapter is unproven:** the probe tests it.
- Evaluation runs free on Kaggle's T4s: base Q4_K_M plus the adapter, on held-out laws, golden dev and golden test once.

## 5. Memory, and where offloading helps

**The weights to load (training, language part only; no vision, no MTP):**

| Part | bf16 | 8-bit | 4-bit (NF4) |
|---|---|---|---|
| Routed experts (32.2B) | 64.4 GB | 32.2 GB | ~18.1 GB |
| Everything else in the language model (2.6B) | 5.1 GB | — | — (kept bf16) |
| N-gram table (20.5B) | 41 GB | 20.5 GB | — |

**What can be offloaded, and what it costs:**

| What | Where to | Cost | Use it? |
|---|---|---|---|
| **N-gram table** | system RAM (Unsloth's guide does this), or memory-mapped from disk | a few thousand rows read per step; negligible | **yes, always**: 41 GB never touches the GPU |
| **Saved activations** (gradient checkpoints, 10–20 GB at our lengths, §1) | system RAM (Unsloth's offloaded checkpointing) | a copy per layer, overlapped with compute; small | **yes** |
| **Frozen expert weights** ("block swap": layers wait in RAM and stream to the GPU forward and backward) | system RAM | each step moves every swapped layer over PCIe twice. 4-bit experts: ~36 GB a step, about 1.5 s; bf16: ~129 GB, about 5 s. Unsloth measured 6.9 s a step with 32 layers swapped on a related model | **only where the GPU is too small**: the L4, or bf16 experts on the A100 |
| Optimizer state | — | LoRA's is a few hundred MB | not needed |
| Everything to NVMe (DeepSpeed ZeRO-Infinity) | Colab's disk | far slower | last resort |

**What fits on each Colab GPU (arithmetic, to be measured):**

| GPU | Plan | GPU memory | System RAM needed |
|---|---|---|---|
| **A100 80 GB** | 4-bit experts on GPU, n-gram table and checkpoints in RAM | ~23 GB weights + ~10–20 GB working = **~35–45 GB**: fits with room | ~45–60 GB (table 41 GB + checkpoints) |
| A100 80 GB, if 4-bit experts fail | bf16 experts, about a third of layers block-swapped | ~60–70 GB | ~65–80 GB, and Colab's RAM may be too small: then the table is memory-mapped from disk |
| A100 40 GB | 4-bit experts on GPU, everything else offloaded | ~30–38 GB: tight at 30,000 tokens | as above |
| **L4 24 GB** | 4-bit experts **block-swapped** from RAM, n-gram table on disk | ~8–12 GB | ~20–40 GB |

**Colab's system RAM is not confirmed.** Third-party sources give 25–52 GB for high-RAM runtimes, and the A100 runtimes may have more. The probe reads it. If RAM is short, the n-gram table is memory-mapped from disk (Colab's disk is about 78 GB or more, by one source).

## 6. Time and cost (estimates; the probe replaces them)

**Compute per token:** forward ≈ 2 × 2.55B FLOPs (the output head only on answer tokens). Training ≈ 3× forward: one forward, one backward for activations and LoRA, one recompute. That is about 1.5 × 10¹⁰ FLOPs a token.

**One SFT pass:** 3,313 examples ≈ 53 million tokens ≈ 8 × 10¹⁷ FLOPs.

| GPU | Effective rate assumed (4-bit and MoE overheads) | Hours a pass | Compute units (Colab) | ≈ $ |
|---|---|---|---|---|
| A100 80 GB | 15–45 TFLOPS | 5–15 | 37–112 (7.5 an hour) | 4–11 |
| L4 24 GB, block swap | 6–18 TFLOPS | 12–37 | 21–70 (1.7–1.9 an hour) | 2–7 |

- **The L4 may be the cheaper path.** It is slower, but it burns about a quarter of the units an hour.
- **A preference pass** costs about 1.2–1.5× an SFT pass: two answers per pair plus the reference forward.
- **Colab Pro** is $9.99 a month for 100 units, and extra units are $10 per 100 (McCormick, checked Mar 2026). So one SFT pass fits one month's units on either GPU. SFT plus preference fits about two months, or one month plus ~$10.
- **The same pass on Qwen3.8-27B** (27.8B active) is about 9× the compute: about 45–135 A100 hours. That is why Qwen4 is the model that can be trained on Colab.

## 7. The probe (first, about 1–2 hours, ~10–15 units)

A Colab notebook that runs start to finish with no input:
1. Records the GPU, its memory, system RAM and disk.
2. Loads Qwen4 language-only through Unsloth with 4-bit experts. If that fails, bf16 experts with block swap. Records which worked.
3. Moves the n-gram table to RAM, or memory-maps it if RAM is short.
4. Trains 10 steps on our real examples at 15,000 tokens (median) and 10 at 30,000 (longest). Records peak GPU memory, peak RAM and seconds per step.
5. Saves a checkpoint to Drive, restarts the Python process, resumes it and confirms the loss continues.
6. Saves the adapter, converts it to GGUF and loads it with `llama-server --lora` on the Q4_K_M base. Answers one prompt to prove it runs.
7. Writes a `probe.json` with every figure.

Its output fixes the GPU (A100 or L4), the precision, the offload plan and the exact cost of a pass. It also confirms the adapter can be served.

## 8. Risks

| Risk | If it happens |
|---|---|
| Unsloth's 4-bit path does not quantise Qwen4's fused experts | bf16 experts with block swap on the A100; or 8-bit experts (torchao) |
| Colab gives neither an A100 nor an L4 | wait or retry; the T4 cannot train this model (no bf16, fp32 DeltaNet state) |
| `convert_lora_to_gguf` does not support `qwen4exp` | merge on CPU from disk (slow, one-off), or wait for llama.cpp |
| The tuned adapter on the 4-bit base answers worse than the base | the comparison catches it (tuned 4-bit against base 4-bit, FINETUNE-PLAN §0.5); nothing ships |
| The MTP head drafts worse for the tuned model | only matters if speculative decoding is adopted (C14); measure acceptance then |
