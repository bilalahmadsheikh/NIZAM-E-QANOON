# Fine-tuning Qwen4-35B-A3B on Colab Pro (proposed)

5 December 2026. Written for the owner and the team. It records how Qwen4-35B-A3B would be fine-tuned as the writer under the owner's budget rule: Colab Pro or less, no rented GPU (D-268, D-270).

**Owner, 6 Dec (D-278): Qwen4-35B-A3B is the writer for everything**, so the tuned model is compared with base Qwen4,
not with Qwen3.8-27B.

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

### 7a. Settled by reading the code, before any run (5 Dec, D-272)

Read from transformers v5.26.0 (`modeling_qwen4_moe.py`, `integrations/bitsandbytes.py`,
`quantizers/quantizer_bnb_4bit.py`, `conversion_mapping.py`), llama.cpp `8b8de44` (`conversion/qwen4exp.py`,
`conversion/qwen.py`, `convert_lora_to_gguf.py`, `src/llama-adapter.cpp`, `src/models/qwen4exp.cpp`) and the header
of the GGUF we serve (`ggml-org/Qwen4-35B-A3B-GGUF@06c1bf2`):

1. **transformers' 4-bit loading does not quantise the experts.** They are two 3D `nn.Parameter`s per layer
   (`experts.gate_up_proj` [256, 1024, 2048], `experts.down_proj` [256, 2048, 512]). The bitsandbytes quantizer
   quantises `nn.Linear` only (`param_needs_quantization` asks for `bnb.nn.Linear4bit`). So "load in 4-bit" leaves
   32.2B parameters in 16 bit (64 GB). §4's 4-bit experts therefore need our own module: each expert quantised to NF4
   by bitsandbytes and dequantised only for the experts a step uses, again in the backward pass
   (`NF4Experts`, `tools/kaggle/qwen4_probe_worker.py`). Whether Unsloth does this for Qwen4 is unknown. The probe
   tries it last.
2. **The n-gram table is kept off the GPU by transformers itself** (`_no_placement_params`; its lookup runs where the
   table lives). §5's "table in RAM" needs no code. The checkpoint stores it as 128 parts joined at load
   (`split_ngram_parts`). `ple_layer_ids` is 1-based: the table belongs to layer index 1.
3. **A LoRA on DeltaNet's input projections cannot be served as converted.** The served GGUF stores `in_proj_qkv`
   and `in_proj_z` as one merged tensor, `attn_qkv_gate` [2048 → 12,288], and `in_proj_b`/`in_proj_a` as
   `ssm_beta_alpha`. The converter deliberately does not merge LoRA tensors (`hasattr(data, "get_lora_A_B")`).
   llama.cpp refuses an adapter tensor with no same-named base tensor ("does not exist in base model").
   - **The fix is exact.** Stack the two A matrices on the rank and put the two B matrices on the block diagonal. The
     product is the same update for both halves.
   - **The rank doubles.** llama.cpp scales by alpha / rank per tensor, so B is doubled.
   - The probe proves this numerically (`merge_lora` in `tools/kaggle/qwen4_probe_kernel.py`).
   - `in_proj_b`/`in_proj_a` are not targeted.
4. **MTP:** a checkpoint without MTP weights converts with `--no-mtp`. The adapter converter reads only the base's
   config, so a full-size adapter converts with `--base-model-id` and no weights downloaded.

5. **Measured by probe run 1 (Kaggle 2× T4, 5 Dec, `nizam-embed-run-qwen4probe1`):**
   - **transformers' sparse attention is dense.**
     - The indexer's top-k picks become a full n × n mask, built through an n × n int32 tensor. Attention then
       runs on all n × n scores: 12.95 GB at 14.7k tokens, 27.1 GB at 21.3k and 51.1 GB at 29.3k. It grows with the
       square of the length, although each query reads about 2,048 keys.
     - Every training run and the 4-bit check ran out of memory there. Colab would have hit the same wall.
     - **The fix:** `qsa_blocks` in the worker. It uses the same picks and computes 1,024 queries at a time,
       recomputing them in the backward pass. The indexer's scores are computed in blocks without autograd (they
       only choose indices).
     - **Checked on CPU against transformers' own code** (tiny random Qwen4, 200 tokens, budget 16): identical
       logits, layer-3 gradients within 2.5e-7, 14 block calls (7 forward, 7 recomputed). A control with a
       different budget differs by 23%.
   - **The fla DeltaNet backward kernel does not fit a T4 in fp16.** It needs 69.6 KB of shared memory; the T4
     has 64 KB. The A100 and L4 have more. bf16 on the T4 is untested (it never reached a backward pass).
   - **The real token counts at the median, p90 and longest example:** 14,737 / 21,339 / 29,273, of which 507 /
     744 / 1,469 are answer tokens.
   - **LoRA plan:** 250 target modules, 19.2M parameters at r 16.
   - **Conversion works:** `convert_lora_to_gguf` converts Qwen4 adapters, at 4 layers and at full size
     (50 MB, f16). The merge joined all 30 DeltaNet layers.
   - **A bug in the probe:** its parity and serving stages could not start llama-server. The kernel's own process
     held GPU memory the server needed (14.5 of the T4's 14.9 GB on card 0). Every GPU step now runs in its own
     process.

### 7b. The Kaggle probe first (owner, 5 Dec: "test these on kaggle first intelligently then move to colab with all the ans")

Free 2× T4 cannot hold the whole model. The probe therefore tests the parts that decide the Colab run, and each answer
transfers:

| Question | How the probe answers it on a T4 | What carries to Colab |
|---|---|---|
| Do NF4 experts train, and how much do they move the model? | layers 0–3 with their real weights (shards 11–13, 31–33); MoE output and final hidden state relative error, KL, bf16 against NF4 | the expert module and its error |
| Memory at full length | LoRA training of the 4 real layers at the median, p90 and longest example (51k, 76k, 101k characters), checkpoints on the GPU against offloaded to RAM; 2-layer runs give the per-layer slope | peak = fixed + 40 × per-layer, read off the measurements |
| Does the loss fall; is fp16 finite; do resumed runs continue? | 6 steps; 3 in fp16; 3 + save + 3 in a fresh process | the training loop and checkpoint format |
| Does every LoRA module get a gradient through the checkpoint? | count of LoRA B matrices with a gradient after step 1 | the checkpoint setting |
| Is the adapter served correctly? | the 4-layer copy converted by llama.cpp's own script (f32) against HF in fp32, without and with a LoRA. The LoRA's effect on the log-probabilities must agree | the conversion + merge pipeline, unchanged |
| Does a full-size adapter load into the served Q4_K_M, and what does it cost? | zero adapter (must equal no adapter) and a small random one, on a policy /8 question; prefill and generation speed | the serving command |
| Which tokens does llama.cpp see? | the compat Jinja template against the official encoder on the 3 examples | training uses the template the server renders |

What a T4 cannot answer, and Colab's first cell reads:
- seconds per step on the A100 or L4 (the T4 is slower and lacks bf16 tensor cores);
- Colab's system RAM (the 41 GB table plus offloaded checkpoints).

### 7c. What probe 2 measured (Kaggle 2× T4, 5 Dec, 67 minutes; `probe.json` in `tools/evidence/qwen4-probe-2026-12-05/`)

| Question | Measured | Reading |
|---|---|---|
| Block attention on the real layers | 4 real layers, 2,048 tokens: hidden-state relative error 0.0, log-probability difference 0.0, top-1 1.000; peak 4.76 GiB (transformers) vs 4.56 GiB (blocks) | Same output. At 2,048 tokens the selection keeps every key (budget 2,048), so this run proves the block mechanics. The CPU test (budget 8) proved the selection |
| NF4 experts | 8,192 tokens: MoE output relative error per layer .035, .130, .143, .194; final hidden .094; KL mean .0026, p99 .0175; top-1 .815 | KL is small. The 4-layer copy has a random n-gram table and no later layers, so its distribution is flat and top-1 is fragile. The effect on answers is read from the tuned adapter's answers, not from here |
| Training (memory, loss, resume, gradients) | **not measured.** The DeltaNet backward (fla 0.6.1 `chunk_gated_delta_rule_bwd_wy_dqkg`) needs 69,640 bytes of shared memory per block in bf16 too; a T4 has 65,536 | A T4 cannot train Qwen4 with fla. The training rows move to Colab; its first cell reads the GPU's shared memory per block before anything loads |
| Adapter served the same as trained | 4-layer copy, fp32: llama.cpp (f32 GGUF + our merged adapter) gives HF's greedy sequence exactly, 8 of 8 tokens, without and with the LoRA; the LoRA changes HF's sequence from step 2, and llama.cpp follows it | Conversion and `merge_lora` are right. The unmerged adapter is refused, as read in the code (`blk.0.attn_gate.weight` not in base). The log-probability comparison compared nothing (JSON string keys against int keys); fixed in the kernel |
| Full-size adapter on the served Q4_K_M | 500 tensors, 30 merged layers, 50 MB. Zero adapter: identical text to no adapter. Small random one: different text. One policy /8 question (18,415 prompt tokens): prefill 270 / 248 / 285 tokens/s, generation 40.9 → 35.5 / 35.2 tokens/s | The adapter loads and is exact at zero. It costs about 13% of generation speed and nothing measurable in prefill (T4, n-gram table in RAM) |
| Tokens | compat template = official encoder on 3 of 3 examples (14,230 / 20,595 / 27,804 prompt tokens) | Training uses the template the server renders |

**Order (owner, D-275):** fine-tuning is the last step. The precedent part of an answer (judgment paragraphs in
the packet, the `interpretation` block) is built and its training questions generated first; then one fine-tune runs
on statute and precedent examples together. The statute answers (`full1q4`, D-273/D-274) are generated meanwhile:
judgment-only instructions are compiled only into packets holding a judgment, so statute prompts stay as under /8.
Then (owner, D-279) the judgment-summary task is built end to end, and the one fine-tune trains all three tasks:
statute answers, precedent answers, judgment summaries (no Supreme Court text in any training set). The training
set is assembled once, at the end (D-281): every example re-checked against the final corpus, the situation gate
run over every training question, the mix by task, family, language, place and court chosen and recorded; answers
are regenerated only where their prompt or evidence changed.

Left for Colab's first run, in this order: the training ladder (2k → 57,726 tokens, the longest assembled example, D-305; 29,273 was the longest real prompt when the ladder was set, and nothing is cut) on the 4 real layers, then the
40-layer load, seconds per step and system RAM. The fla kernel needs a GPU with more than 68 KB of shared memory
per block.

### 7d. What the Colab A100 40 GB measured (7 Dec, D-310; `tools/evidence/qwen4-colab-probe-2026-12-07/`)

The training rows §7c could not measure, on the 4-layer cut (real weights, NF4 experts, block attention, LoRA r 16,
bf16), with synthetic content of real lengths:

| Question | Measured | Reading |
|---|---|---|
| Does training run (fla backward)? | yes: the A100 has 166,912 bytes shared memory per block | §7c's blocker was the T4 only |
| Gradients, loss, resume | every LoRA B gets a gradient; loss 12.69 → 11.50 in 6 steps; resumed in a fresh process it continues (12.21 / 11.88 / 11.47 against 12.23 / 11.91 / 11.50) | the loop and checkpoint format are right |
| Memory against length | 4 layers: 13.3 GiB at 16k, 20.6 at 29k, 27.3 at 41k, out of memory at 57,726 (plain and offload). **One layer alone: 28.1 GiB at 57,726**; two layers: out of memory | the peak is one layer's working memory during its recompute and backward, which grows with length; weights add ~0.48 GiB a layer (fixed ~1.9) |
| Offload | lowers the peak by under 0.7 GiB; host memory +86 MB per 1,000 tokens per layer | `save_on_cpu` saves far more than the checkpoint inputs: at 40 layers and 57.7k it would need ~200 GB of host memory |
| Seconds per step | ~1.1 s per layer at 16k, ~1.5 s at 57.7k (one DeltaNet layer) | at 40 layers ~45-60 s a step; dominated by the per-expert NF4 dequantisation loop (256 experts, three passes a step), not by FLOPs |

**Readings for the plan:**
- **A100 40 GB cannot train the set as it is.** The full model's weights are ~21 GiB, leaving ~18 GiB of working
  memory: about 25k tokens. The longest examples (summaries, up to 57,726 tokens) need ~26 GiB of working memory
  for one layer, and nothing is cut (owner). The run needs an **A100 80 GB** (~21 + ~30 GiB at 57.7k).
- **Before a paid run, two engineering items:** (1) the expert loop: dequantise a layer's experts in one call and
  run them as one grouped matmul, or the pass costs ~70 A100 hours instead of §6's estimate; (2) checkpoint storage:
  offload only each layer's residual-stream input (hyper-connection streams), not every saved tensor. Both can be
  built and checked on the 4-layer cut on a cheaper GPU than the A100, if its shared memory per block exceeds fla's
  69.6 KB (the Colab L4's is not yet read: the probe's first cell reads it).
- Still to measure on the A100 80 GB: the 40-layer load (streamed layer by layer: the bf16 model plus the 41 GB table
  does not fit 83.5 GiB of RAM through `from_pretrained`), seconds per step and peak at full depth, GGUF conversion of
  the full adapter.

### 7e. The two fixes, built and measured on a Colab L4 (7 Dec, D-311; `tools/evidence/qwen4-colab-probe-2026-12-07/L4-fixes.md`)

**Correction to §7d:** the per-step time was **not** the NF4 dequantisation (a guess, not profiled). The profile shows
the backward of `hidden_states[tok]` once per expert: 256 zero-filled [tokens, 2,048] gradients added to the total, a
layer a step. Removing the per-expert syncs alone gained 5%.

| | Built | Same results | Measured (4 layers, L4) |
|---|---|---|---|
| Expert routing | `--experts grouped`: the (slot, token) rows sorted by expert once, gathered once per 32 experts, each expert's output added with `index_add_` | loss identical; gradients within twice the run-to-run noise (median 9.4e-4 against 4.8e-4) | 16k: 8.17 → 6.92 s a step (−15%); 29k: 15.05 → 13.20 s (−12%); peak unchanged |
| Checkpoint storage | `--mode resid`: each layer keeps only its input (16 KB a token), on the host or, up to `--ckpt-gpu-gib`, on the GPU; recomputed in the backward | identical gradients on CPU; on the GPU within the noise | host +16 KB a token a layer, exactly (old offload grew ~5×); fits 29k where offload ran out of memory; 16k 7.65 s against offload's 9.20 |

**What it means for the pass:** at ~1.7 s a layer a step on the L4 at 16k (about 0.95 s on an A100, which ran the old
code 1.8× faster than the L4), 40 layers take ~38 s a step at the median length: ~50 A100 hours a pass (from ~60
with the old routing; the ~70 in §7d used the A100 40 GB per-layer time). The rest of the time is transformers' Qwen4
code (fp32 hyper-connection arithmetic, dtype copies, the 248k-vocabulary log-softmax): the next lever is kernel
fusion (`torch.compile` on the decoder layer), measured before any paid run. Checkpoint inputs at 57.7k tokens are
~37 GB for 40 layers: on an A100 80 GB (~21 GiB weights, ~26–30 GiB working memory) about 25 GiB of them can stay on
the GPU and the rest go to host memory beside the n-gram table.

### 7f. The training program, the set read in full, and the notebook (7 Dec, D-313)

**The training set, read example by example** (`tools/finetune/audit_set.py`, assembly-4: 4,549 examples):

| Checked | Found |
|---|---|
| reply parses and validates against its task's contract; every handle in the manifest | all |
| advice words, a reply repeated under two ids, a training question in a golden set | none |
| Python reprs in prompts | **all 111 law + judgment prompts**: `precedent_coverage` was `str()` of each court's row (`datetime.date(…)`, `Decimal('…')`), in the served prompt too. Fixed in `coverage_of` (one plain line a court); the 498 precedent prompts recompiled (only that line differs) and answered again |
| withheld names (D-131) | the redaction misses spelling variants of a withheld name (an FSC 1983 Zina judgment prints the accused persons' names while its parties line withholds them), and 65 of 1,980 withheld lists hold non-names ("Mardan", "Advocate"). Every example whose packet holds a judgment with withheld names is now kept out of training (24); the builder's repair is open |
| language versions of one situation | English, Urdu and Roman Urdu versions share the same evidence in all 1,039 groups; the English replies are 91% alike (median). At most two versions a situation are kept, the language dropped rotated: −737 examples, −15.3% of the tokens (assembly-4's measure) |
| internal fields in FINDINGS (`budget_chars`, `used_chars`, a "D-110" note) | in every prompt, served alike; not fixed now (every answer would be regenerated) |
| Gazette running heads in evidence | 967 prompts; a corpus repair, served alike |

**The training program** (`tools/kaggle/qwen4_train.py`): the streamed 40-layer load §7d asked for (meta model,
shard by shard, experts quantised to NF4 on the GPU, the n-gram table into one host tensor in numeric part order, the
shard deleted after use, vision and MTP never read); D-311's grouped routing and layer-input checkpoints; LoRA r 16
/ alpha 16 on §4's targets; AdamW 1e-4, 3% warm-up, cosine; batch 1 × accumulation 16; a checkpoint to Drive every 30
minutes, resumed by itself; the adapter in PEFT format and the held-out loss at the end. Its CPU check
(`qwen4_train_check.py`, a tiny random Qwen4 saved in Qwen's layout, n-gram parts scattered over files out of order):
the loader's logits equal transformers' `from_pretrained` exactly; 2 steps + checkpoint + a fresh model + 2 steps
equal 4 steps exactly (losses and adapter); tokens: the answer decodes back to the stored reply + `<|im_end|>` on 5 of
5 real examples, the prompt ending in the served `<|im_start|>assistant\n<think></think>`.

**Kernel fusion** (`--compile residual|layer`, `apply_compile` in the worker): on CPU both give the eager loss and
LoRA gradients within 7e-7. **Measured on the L4** (D-314, `tools/evidence/qwen4-colab-probe-2026-12-07/L4-compile.md`):
`residual` takes a step at 16k tokens from 7.06 to 5.88 s and at 29k from 13.63 to 11.32 s (−17%), with a lower peak
(17.7 against 20.1 GiB at 29k); `layer` runs out of memory at 16k and is rejected. Against a float32 run of the same
step, residual bf16 is as far as eager bf16 is (loss 6.4e-4 against 6.6e-4; gradients median 6.5e-3 against 5.8e-3,
max 4.3e-2 against 3.5e-2): bf16 rounding either way. The run uses `residual` (the trainer's default). Also found:
every example has its own length, and without expandable segments a 29k example after 16k ones ran out of memory
(2.5 GiB reserved and unusable); the trainer now sets `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`. A fresh
process's first step takes ~3 minutes (fla's kernels compile, then are cached).

**Pass estimate with the fusion:** ~38 s a step at the median length on an A100 (§7e) × 0.83 ≈ 32 s; with assembly-5's
smaller set (§7f's two-version rule, −15% tokens) about **35 A100 hours a pass** (from ~50).

**The notebook** (`tools/kaggle/colab/qwen4_train.ipynb`, the same cells in the Colab notebook): one upload,
`nizam-train-bundle.zip` (data + code, each file's sha256 checked), built by `tools/kaggle/colab_bundle.py`.

### 7g. Where the hours go, and what a further cut costs (7 Dec, D-315)

Measured on the dry assembly with both owner-approved cuts (assembly-5's rules, the old precedent answers standing
in): **3,878 steps, 62.1 M tokens, ~34 A100 hours** (~38 s a step at the median, D-311, × 0.83 with the fusion, D-314).

| Of every example | Share | Hours |
|---|---|---|
| evidence and question | 69% | ~23 |
| the fixed system prompt (policy + schema, identical in every example) | 24% | 8.1 |
| the answer (the only tokens with a loss) | 6.8% | 2.3 |

By task: statute 28.7 h, summaries 2.7, law + judgment 2.5. By length: 10–20k tokens 21.4 h, 20–30k 10.4 h. The time is
reading evidence; nothing in a prompt is cut (owner), and caching the shared system prompt across steps would stop
gradients through it (the answer attends to its keys and values, which the LoRA changes), so it is not exact.

The two cuts (easy questions the base already passed; at most 8 examples a law) saved ~1 hour, not the 4.5 measured
one by one: dropping easy non-template examples let the 15% template cap keep more templates. Further cuts, each
measured on that set: counting law + judgment and summaries once (−2.6 h); medium questions the base passes (−4.7 h);
at most 6 a law (−3.5 h), at most 4 (−5.9 h); the remaining template family (−3.7 h). Reaching 20 hours needs most of
them together and removes the medium and hard practice the fine-tune is for. The review-driven filter (D-316) removes
unfaithful examples and shortens the run by itself; a faster GPU is the other lever (to be priced).

**As built (8 Dec, D-319): to 28 hours.** Assembly-5 (D-318) was 3,540 steps, ~31.1 h. Measured by real dry
assemblies, not estimates: at most 7 a law −0.3 h, at most 6 −0.9 h (the assembler's law key counts more laws than the
estimate's, so few reach the cap). The lever that works: **medium questions the base writer answered clean on every
try are dropped** (their target is one of the base's own clean replies, so they teach little and cost a full step),
except one per law that would otherwise have none (125 anchors). With at most 6 a law: **assembly-6, 3,153 steps,
50.8 M tokens, ~27.7 A100 hours**; base-failed share .636, medium or hard .838 after the drop; all 8 jurisdictions and
8 question forms kept; Urdu 436 → 410 and Roman Urdu 458 → 449 (the drop falls mostly on English scenarios); hard
1,984 → 1,922 (the per-law cap); law + judgment and summaries still counted twice; longest example 57,726 tokens.

### 7h. The run (8 Dec 2026, assembly-6, D-319)

**Training started on a Colab A100 80 GB** with assembly-6 (3,153 examples, 49.8 M tokens by the tokenizer, longest
48,013): the preflight on the longest example peaked at 61.0 GiB of 79 GiB (host 49.6 GB of 167); steady speed about
29.4 s an example (~7.5 min an optimizer step of 16); loss averaged over ten steps fell from 0.074 (steps 1–10) to 0.059
(steps 91–100). Checkpoints went to Drive every ~30 minutes, the newest two kept, each holding the whole run so far (the
adapter, AdamW's moments, the data position and fingerprint, the random state; verified on step-000012/016).

**The first account's compute ended at step ~110 of 198** (example ~1,760). `step-000110.pt` is on that account's Drive
(`nizam-ft/run-1/ckpt/`). To resume on another account: share the `nizam-ft` folder (Editor), add a shortcut in the new
account's My Drive, open `tools/kaggle/colab/qwen4_train.ipynb` on an A100 and run cells 1–4 and 6; the trainer refuses to
resume if the training data's fingerprint differs. About 12 hours of training remain; then the held-out loss and the
comparison against the base model on the 4-bit served build decide whether the adapter ships (FINETUNE-PLAN §0.5).

**Finished on a second account, 11 Dec 2026 (D-344).** The second account opened the first account's `nizam-ft` folder
through a shortcut, so the run, its checkpoints and its log never moved. It took three A100 80 GB sessions:

| Session | Resumed from | Trained | Ended |
|---|---|---|---|
| 10 Dec, 16:40 UTC | `step-000110.pt` (example 1,760) | steps 111–121 | the runtime was lost at ~18:17 UTC |
| 10 Dec, 19:15 UTC | `step-000118.pt` | steps 119–129 | the runtime was lost at ~21:03 UTC |
| 11 Dec, 11:09 UTC | `step-000126.pt` (example 2,016) | steps 127–198 | finished at 20:19 UTC |

- **The resume is exact.** Step 119 was trained twice, in two separate sessions, and gave loss 0.0716 both times.
  Step 127 gave 0.0690 in the second session and 0.0688 in the third. Each session's preflight peaked at 61.18 GiB.
- **The two lost sessions** each ended about 1 h 50 min after starting. The 9-hour session that finished ran with the
  tab kept open and the laptop kept awake.
- **One fix to the trainer.** On a fresh machine with the tokens already cached on Drive, the trainer never fetched
  the model's config, because only tokenizing fetched it. `load_model` now fetches it when `config.json` is missing.
  The bundle on Drive still holds the old trainer, so the Colab sessions ran `qwen4_train.source_files(SRC)` before
  cell 6. A bundle rebuilt by `colab_bundle.py` carries the fix.

**The result** (`run-1/summary.json`):
- **Training loss:**
  - the step loss stayed between 0.05 and 0.07 from step ~90 to the end;
  - steps 189–198 averaged 0.065, against 0.059 for steps 91–100;
  - the last step held one example, since 3,153 = 197 × 16 + 1.
- **Held-out loss on 62 examples** (871,548 tokens, longest 32,284), from laws never trained on:
  - **0.0564 overall**;
  - statute answers 0.0483;
  - judgment summaries 0.0670.
- **The adapter** is at `nizam-ft/run-1/adapter` in PEFT 0.22.0 format: `adapter_model.safetensors` is 76,747,704
  bytes, holding 500 LoRA tensors and 19,169,280 trainable parameters, with r 16 and alpha 16 on §4's targets. The
  final checkpoint is `step-000198.pt`.
- **What this shows:** the base model's loss on the same held-out set was not measured, so these figures do not show
  how much the fine-tune changed. The ship decision is still FINETUNE-PLAN §0.5: the tuned 4-bit model against the
  base 4-bit model on the same server, on held-out laws and then golden dev. Before that, `convert_lora_to_gguf` must
  read Qwen4's adapter (§8).

**The comparison, and the ship (12 Dec 2026, D-345, D-346).** Base and tuned answered every prompt from one
llama-server: the adapter was loaded unapplied, each request set its scale, and the prompt cache was off. Every reply
was graded by T0, the database renderer, T1 and T4.

| | Prompts | Base verified | Tuned verified | Base clean | Tuned clean |
|---|---|---|---|---|---|
| Held-out laws: statute answers | 35 | 32 | 29 | 27 | 25 |
| Held-out laws: judgment summaries | 27 | 18 | 20 | 13 | 14 |
| **Golden dev** (packets from the served GPU search and gate) | 268 | **195** | **209** | 129 | 143 |
| **Golden test** (run once, for reporting, D-347) | 175 | **135** | **126** | 89 | 92 |

- **Held-out laws:** no effect. 8 replies went pass→fail and 7 fail→pass. The adapter is active: no tuned reply equals
  its base reply.
- **Golden dev** (deciding):
  - 35 replies went fail→pass and 21 pass→fail (exact McNemar p = 0.08);
  - answers withheld as incomplete fell 49 → 35;
  - one reply repeated a chapter number from its own quote in its claim text (T0 refused it): forbidden content 0 → 1;
  - over both rounds every failure class has the same count.
- **Shipped by the owner for `/v1/answers` (D-346).** The live session loads the adapter unapplied after checking its
  sha256. The writer pins it (`GET /lora-adapters`) and turns it on per request. Each reply records
  `qwen4-35b-a3b-q4km+writer-lora-assembly6-step198.gguf@25e15a176a4a3a83`.
- **Stays on the base:**
  - the courtroom, which sends no adapter;
  - judgment summaries, until a summary comparison: 27 prompts are too few, and a new summary key would retire the
    63 stored summaries.
- **Golden test** (run once, for reporting, 13 Dec, D-347):
  - 25 replies went pass→fail and 16 fail→pass (exact McNemar p = 0.21);
  - incomplete answers rose 30 → 35; one more forbidden-content reply, refused by T0;
  - pooled over golden dev and test (443 prompts): base 330, tuned 335 verified;
  - **so the adapter is not shown to be better or worse than the base.** The dev gain did not hold on the frozen
    split. The ship stands as the owner's ruling (D-346); `NIZAM_WRITER_LORA=off` with `--no-lora` restores the
    base.
- **Kept shipped by the owner after the golden test (13 Dec, D-348).**
- **The checks then fixed (13 Dec, D-349, T1/2).** Eight T1 rules were rejecting faithful claims (each read against
  its source). Re-grading the same replies, the shipped writer verifies 224 of 268 on golden dev (was 209) and 133 of
  175 on golden test (was 126). The base model moves 195 → 210 and 135 → 140. No verified answer was lost.
- **Then D-350 (13 Dec).** A "subject to"/"notwithstanding" link between cited sections is disclosed from the record
  instead of refusing the answer. Short quotes beside full ones are accepted, quotes are found past the record's
  joined and split words, and a cut-off missing-fact question is dropped. The shipped writer verifies 242 of 268 on
  golden dev and 144 of 175 on golden test (base 233 and 150); no verified answer was lost. The 26 dev answers left
  are mostly the writer's mistakes, which policy/9 (D-351) targets.
- **Then D-351 (13 Dec): policy/10 and T1/3.** The writer's prompt names the mistakes golden dev showed (a provision
  quoted from memory, a quote "corrected", a "does not" no item states, the reader's number without the law's) and no
  longer teaches the "only if" that T1 refuses. Generated afresh on golden dev, the shipped writer verifies 247 of 268
  (policy/8's replies: 242; p 0.46, so level, not shown better), with the most clean answers (191) and the fewest
  claims dropped (87). Two more false refusals were fixed in T1 (a law's own title read as a negation; a number
  printed round an amendment marker). Golden test was not run again (spent); policy/8's replies re-graded verify 145
  of 175.
- **Then D-352 (13 Dec): T1/4 and the repeals.** A definitions section's opening formula and a citation's "No." no
  longer count as the source's negation (S1-C06), a footnote number no longer as its quantity, and the reader's own
  measure is accepted beside the law's of that unit (Urdu and Roman Urdu questions too). Golden dev: 248 of 268.
  Golden test, re-graded: 144 of 175. Its two answers from the Income-Tax Ordinance, 1979 now fail, because D-352
  records that law repealed by the Income Tax Ordinance, 2001.

## 9. A second adapter for the court simulation (proposed, D-315)

The simulation (judge and advocate dialogue) is a different behaviour from the writer's: the writer answers "the law
provides", quotes its evidence and cites only through handles; a simulated judge or advocate speaks in a voice and
argues. Mixed into one adapter, the dialogue data would pull the writer towards uncited authority ("in light of Asad
Ali …"), the failure INV-1 and the checks exist to prevent. **Proposal:** a separate LoRA adapter on the same 4-bit
base, trained after the writer, loaded only for simulation requests (llama.cpp can hold several adapters and set each
one's scale per request: to verify on the pinned build); the writer adapter is never trained on dialogue.

**Its data, not yet:** the offered set (`nomosphere_finetune_data.zip`, 2,942 judge/advocate turns, ~2 M tokens, ~1 A100
hour) is transcribed from 63 streamed hearings of the Supreme Court of Pakistan. The Supreme Court is in no training
set (D-144: the Court's own site says ai-train=no), and the set's own README asks for the Court's terms to be checked.
It needs an owner decision, or other data: simulated hearings written by our own writer from the non-Supreme-Court
judgments we hold (their facts, issues and arguments), or another court's recordings where its terms allow. Either
way the turns name parties and counsel, so the withheld-name rules (D-131, D-314) apply before training.

## 8. Risks

| Risk | If it happens |
|---|---|
| Unsloth's 4-bit path does not quantise Qwen4's fused experts | bf16 experts with block swap on the A100; or 8-bit experts (torchao) |
| Colab gives neither an A100 nor an L4 | wait or retry; the T4 cannot train this model (no bf16, fp32 DeltaNet state) |
| `convert_lora_to_gguf` does not support `qwen4exp` | **Happened in part (D-345):** it converts, but skips the qkv + gate merge the base has, and llama.cpp refuses the result. `tools/kaggle/convert_qwen4_lora.py` adds the merge; `qwen4_lora_gguf_check.py` shows the result equals the merged-weight model to 1e-6 |
| The tuned adapter on the 4-bit base answers worse than the base | the comparison catches it (tuned 4-bit against base 4-bit, FINETUNE-PLAN §0.5); nothing ships. **Measured (D-346):** no worse on held-out laws, better on golden dev (195 → 209 of 268); shipped for grounded answers |
| The MTP head drafts worse for the tuned model | only matters if speculative decoding is adopted (C14); measure acceptance then |
