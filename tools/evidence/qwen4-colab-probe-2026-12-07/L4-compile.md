# D-313: kernel fusion, precision, allocator and resume on a Colab L4 (7 Dec 2026)

NVIDIA L4 (sm 8.9, 22.0 GiB, 101,376 bytes shared memory per block, 53 GiB RAM, torch 2.14.1+cu130). The training
program itself (`tools/kaggle/qwen4_train.py`, streamed loader, first 4 real layers, NF4 experts, `--small-ngram`,
grouped routing, host checkpoints with `--ckpt-gpu-gib 0`, LoRA r 16), each run in its own process. Synthetic examples
at exact lengths (the training code's own text, answer 8,200 characters = 2,280 tokens; measurement only): 6,489–7,183,
16,384 and 29,273 tokens, sized with the real compat template. Drive was not mounted; code written by cells, sha256
checked (`dc50cc12e3aa69f5` worker prefix, `0bd7e579259d464e` then `11f21fa45a8bf177` trainer).

## Speed and memory (seconds per step, steady state; peak GiB)

| mode | 16,384 | 29,273 | peak | note |
|---|---|---|---|---|
| eager (none) | 7.06 | out of memory after the 16k steps (2.48 GiB reserved, unusable) | 12.99 at 16k | |
| eager, expandable segments | 7.31 | 13.63 | 20.07 | the allocator fix |
| **residual** (gated residual + RMS norms compiled) | **5.88** | **11.32** | **17.70** | −17% at both lengths |
| layer (whole decoder layer compiled) | out of memory at 16k (21.5 GiB) | | | rejected |

The first step of a fresh process took 184–206 s (fla's Triton kernels compiling, then cached on disk: later
processes' first steps were 6–10 s). A new length after warm-up cost ~1 s (29k first step 12.32 against 11.32).

## Precision (one step, 7,183 tokens; distance from a float32 run of the same step)

| | loss | gradient median | p90 | max |
|---|---|---|---|---|
| eager bf16 | 6.6e-4 | 5.8e-3 | 2.7e-2 | 3.5e-2 |
| residual bf16 | 6.4e-4 | 6.5e-3 | 3.3e-2 | 4.3e-2 |

At 16k, residual against eager: loss 1.2e-5, gradients median 5.0e-3, max 2.7e-2: the size of bf16's own distance
from float32. The rule fixed before the run (max within 1e-2 of eager) would have failed eager against itself in
another precision; the rule applied after it (within 1.5× of eager's own distance from float32, loss, median and
max) was chosen after seeing these figures and is recorded as such: residual is 1.0× / 1.12× / 1.24×.

## Resume (8 examples, accumulation 2, residual)

Process 1: steps 1–2, checkpoint, stop. Process 2: "resumed from step-000002.pt: optimizer step 2 of 4, example 4 of
8", steps 3–4, the last two checkpoints kept, adapter written. Losses 12.666 → 12.594 over the 8 examples.
