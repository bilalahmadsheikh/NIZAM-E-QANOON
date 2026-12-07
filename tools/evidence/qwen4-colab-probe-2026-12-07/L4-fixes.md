# D-311: the two training fixes on a Colab L4 (7 Dec 2026)

NVIDIA L4 (sm 8.9, 22 GiB, 101,376 bytes shared memory per block, 53 GiB RAM); same stack and 4-layer cut as
`README.md` (real weights, NF4 experts, block attention, LoRA r 16, bf16, synthetic content at real lengths: 7,778
prompt + 2,233 answer tokens). Code: `tools/kaggle/qwen4_probe_worker.py` (`--experts loop|sorted|grouped`,
`--expert-group`, `--mode plain|offload|resid`, `--ckpt-gpu-gib`, `--profile`, `census`); CPU check
`tools/kaggle/qwen4_fix_check.py` (passes: sorted bit-identical, grouped to 4e-8, host checkpoint gradients identical
to no checkpointing and to transformers' checkpointing on a tiny random Qwen4 with every layer type).

## Same results (one step at 8,192 tokens, LoRA A seeded; relative gradient difference over the 25 non-zero B grads)

| against the old code (loop, plain) | loss | median | max | bit-identical tensors of 50 |
|---|---|---|---|---|
| the old code again (noise floor) | identical | 4.8e-4 | 2.9e-3 | 31 |
| sorted routing | identical | 4.8e-4 | 2.9e-3 | 31 |
| sorted + host checkpoint | identical | 4.6e-4 | 3.0e-3 | 31 |
| grouped (32) + host checkpoint | identical | 9.4e-4 | 3.3e-3 | 28 |

The first comparison, before the seed, differed by 1.4 (median) in every pair, the old code against itself included:
PEFT draws LoRA A at random per run. Fixed with `torch.manual_seed(0)` before `get_peft_model`.

## Speed (seconds per step, steady state) and peak GPU memory, GiB

| 4 layers | 16,384 tokens | 29,273 tokens |
|---|---|---|
| old: loop, plain | 8.17 (13.26) | |
| old: loop, offload | 9.20 (13.00) | out of memory |
| sorted, plain | 7.78 (13.12) | |
| sorted, host checkpoint | 7.65 (12.99) | 15.05 (20.13) |
| grouped (all experts in one gather), host checkpoint | 6.69 (13.74) | out of memory |
| grouped (index_add, one gather), host checkpoint | 6.91 (13.25) | out of memory |
| **grouped (32 experts a gather), host checkpoint** | **6.92 (12.99)** | **13.20 (20.14)** |
| grouped (16 a gather), host checkpoint | 6.93 (12.99) | 13.24 (20.14) |

One layer, 16k: loop 1.81 s; sorted + host 1.70; grouped (one gather) 1.45. Two layers sorted + host: 3.50.

## Where the time goes (profile, one layer at 16k)

- Loop routing: elementwise kernels dominate: 532 bf16 adds (265 ms) and 523 fills (68 ms): the backward of
  `hidden_states[tok]` once per expert, each a zero-filled [tokens, 2,048] gradient added to the total. The per-expert
  syncs (sorted removes them) were worth 5%. NF4 dequantisation is not among the top kernels.
- Grouped routing: the adds fall to 47 ms. What remains is spread over transformers' Qwen4 code: fp32 elementwise
  work on the hyper-connection streams, dtype copies (~150 ms), the log-softmax over the 248,320-token vocabulary
  (~70 ms forward and backward), and the expert matmuls (`aten::mm`, ~210 ms). Fusing those needs `torch.compile` or
  custom kernels, not routing.

## Memory: what the backward keeps (census, 4 layers, 8,192 tokens)

- offload (what `save_on_cpu` moved): 4,122 MiB: the fp32 logits [2,233 x 248,320] 2,115 MiB, the lm_head weight
  970 MiB (a parameter, not extra), 5 layer inputs [1, 8,192, 8,192] bf16 640 MiB, the mixer's fp32 input 256 MiB.
- host checkpoint: 3,610 MiB: the same less four layer inputs, which go to the host at exactly 16 KB per token per
  layer (0.15 / 0.5 / 1.0 / 1.79 GiB at 2k / 8k / 16k / 29k for 4 layers).
- Old offload host peak grew with length (12.9 → 15.1 GB, 2k → 16k); with the host checkpoint it stays at the load
  peak (10.4 GB).
