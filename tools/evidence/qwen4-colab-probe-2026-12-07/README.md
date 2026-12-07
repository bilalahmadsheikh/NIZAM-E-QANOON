# Qwen4 training probe on Colab A100 40 GB (7 Dec 2026, D-310)

`colab_probe_driver.py` and `colab_probe_worker.py` ran on a Colab A100-SXM4-40GB (sm 8.0, 166,912 bytes shared memory
per block, 83.5 GiB RAM, 235 GB disk; torch 2.14.1+cu130, transformers 5.26.0, peft 0.22.0, bitsandbytes 0.50.2,
flash-linear-attention 0.6.1, triton 3.8.0). The worker is `tools/kaggle/qwen4_probe_worker.py` without its quant
and hfref modes, paths moved to `/content/tmp` (sha256 403953be…; driver 99bf331e…, both checked on Colab).

Model: layers 0-3 of Qwen/Qwen4-35B-A3B@849378c with their real weights, experts NF4 (`NF4Experts`), the n-gram
table random at its real row width, block sparse attention (`qsa_blocks`), LoRA r 16 on the 25 targets of 4 layers,
bf16. Content: synthetic (the probe's own source text, 7,778 prompt + 2,243 answer tokens; the answer as long as the
longest real answer, 8,161 characters). Rungs above that length repeat the prompt tokens. Memory and time depend
on length, not wording; nothing here measures learning quality.

Peak GPU memory allocated, GiB (step 2; weights on the GPU: 1 layer 2.38, 2 layers 2.89, 4 layers 3.83):

| tokens | 4 layers, plain | 4 layers, offload | 1 layer | 2 layers |
|---|---|---|---|---|
| 2,499 | 10.44 | 10.10 | | |
| 8,192 | 11.25 | 10.12 | | |
| 16,384 | 13.25 | 13.00 | 9.95 | 12.30 |
| 29,273 | 20.60 | 20.16 | | |
| 40,960 | 27.28 | 26.65 | | |
| 57,726 | OOM (36.8 at failure) | OOM (35.9) | 28.09 | OOM (35.9) |

Seconds per step (step 2): 4 layers plain 3.20 / 3.67 / 4.52 / 6.61 / 9.23; offload 3.68 / 4.34 / 5.47 / 8.01 / 10.9;
1 layer 1.05 (16k), 1.54 (57.7k); 2 layers 2.13 (16k). The first step of the first process took 218 s (kernel
compilation; later processes reuse the cache: ~7 s).

Host peak: plain 10.4 GB; offload 13.0 GB at 2.5k rising to 23.7 GB at 41k (~86 MB per 1,000 tokens per layer).

Checks: block attention = transformers' attention at 2,048 tokens (hidden-state error 0.0, log-probabilities 0.0,
top-1 1.000); every LoRA B matrix gets a gradient at step 1 (25/25, 12/12, 6/6); loss over 6 steps at 2e-4
12.688 → 12.629 → 12.475 → 12.231 → 11.905 → 11.501; saved after 3 steps (checkpoint 23 MB) and resumed in a fresh
process: 12.205 / 11.881 / 11.466 against 12.231 / 11.905 / 11.501 (bf16 non-determinism).
