# Worker for tools/kaggle/qwen4_probe_kernel.py (D-272): one GPU measurement per process, so every peak is clean and
# an out-of-memory error ends one measurement, not the run. Prints one line "RESULT <json>" last.
#
#   train  --layers L --example I --mode plain|offload --dtype bf16|fp16 --steps N [--save P] [--resume P]
#          LoRA training of the first L layers of the 4-layer cut, experts in NF4, on example I at full length;
#          loss on the answer tokens only; per-step loss, seconds, peak GPU memory.
#   quant  --example I --tokens T
#          the same 4 layers with experts in bf16, then in NF4: how far each layer's MoE output and the final
#          hidden state move (relative error), and the next-token distributions (KL, top-1 agreement).
#
# The n-gram table stays in host memory (as transformers places it, _no_placement_params); everything else is on
# cuda:0 only, because Colab gives one GPU.
import argparse
import contextlib
import json
import os
import sys
import time

import torch
import torch.nn.functional as F
import torch.utils.checkpoint

CUT = "/kaggle/tmp/q4cut"
EXAMPLES = "/kaggle/tmp/examples_tok.json"
DEV = "cuda:0"
LORA_TARGETS = (r".*language_model\.layers\.\d+\.(linear_attn\.(in_proj_qkv|in_proj_z|out_proj)"
                r"|self_attn\.(q_proj|k_proj|v_proj|o_proj)|mlp\.shared_expert\.(gate_proj|up_proj|down_proj))")


def vm_hwm_mib():
    for line in open("/proc/self/status"):
        if line.startswith("VmHWM:"):
            return int(line.split()[1]) // 1024
    return None


class _DeqLinear(torch.autograd.Function):
    """y = x W^T with W kept in NF4: dequantised in the forward pass and again in the backward pass, so no full-
    precision copy of an expert outlives its matmul (the experts are frozen: no gradient for W)"""

    @staticmethod
    def forward(ctx, x, packed, qs):
        import bitsandbytes.functional as bf
        ctx.packed, ctx.qs = packed, qs
        return x @ bf.dequantize_4bit(packed, qs).to(x.dtype).t()

    @staticmethod
    def backward(ctx, g):
        import bitsandbytes.functional as bf
        return g @ bf.dequantize_4bit(ctx.packed, ctx.qs).to(g.dtype), None, None


class NF4Experts(torch.nn.Module):
    """Qwen4MoeTextExperts with every expert quantised to NF4 (blocksize 64, double-quantised scales) by
    bitsandbytes. transformers' own 4-bit path quantises nn.Linear only, so it would leave these 3D tensors in 16 bit
    (32.2B parameters, 64 GB): this is the module the Colab run uses for all 40 layers."""

    def __init__(self, dense, device):
        super().__init__()
        import bitsandbytes.functional as bf
        self.num_experts = dense.num_experts
        self.act_fn = dense.act_fn
        self.gu, self.dn = [], []
        for e in range(self.num_experts):
            for src, dst in ((dense.gate_up_proj, self.gu), (dense.down_proj, self.dn)):
                w = src[e].detach().to(device, torch.bfloat16 if src.dtype == torch.float32 else src.dtype)
                dst.append(bf.quantize_4bit(w, blocksize=64, compress_statistics=True, quant_type="nf4"))
        self.nbytes = sum(p.numel() * p.element_size() + q.absmax.numel() * q.absmax.element_size()
                          for p, q in self.gu + self.dn)

    def forward(self, hidden_states, top_k_index, top_k_weights):
        if ROUTING == "grouped":
            return self.forward_grouped(hidden_states, top_k_index, top_k_weights)
        if ROUTING == "sorted":
            return self.forward_sorted(hidden_states, top_k_index, top_k_weights)
        out = torch.zeros_like(hidden_states)
        with torch.no_grad():
            mask = F.one_hot(top_k_index, num_classes=self.num_experts + 1).permute(2, 1, 0)
            hit = torch.greater(mask.sum(dim=(-1, -2)), 0).nonzero()
        for e in hit:
            e = int(e[0])
            if e == self.num_experts:
                continue
            pos, tok = torch.where(mask[e])
            x = hidden_states[tok]
            gate, up = _DeqLinear.apply(x, *self.gu[e]).chunk(2, dim=-1)
            y = _DeqLinear.apply(self.act_fn(gate) * up, *self.dn[e])
            out.index_add_(0, tok, (y * top_k_weights[tok, pos, None]).to(out.dtype))
        return out

    def forward_sorted(self, hidden_states, top_k_index, top_k_weights):
        """D-311 fix 1: the same experts, in the same order, on the same rows, without the per-expert host syncs
        (forward() pays one int() and one torch.where per expert, ~512 a layer a pass) and without the
        [experts+1, k, tokens] int64 one-hot (~1 GB at 57.7k tokens). The (slot, token) pairs are sorted by expert
        once, p-major as torch.where(mask[e]) lists them; one .tolist() of the counts is the only sync."""
        n = top_k_index.shape[0]
        out = torch.zeros_like(hidden_states)
        with torch.no_grad():
            flat = top_k_index.t().reshape(-1)                       # slot-major: i = slot * n + token
            order = torch.argsort(flat, stable=True)
            counts = torch.bincount(flat, minlength=self.num_experts + 1).tolist()
            pos_all, tok_all = order // n, order % n
        start = 0
        for e, c in enumerate(counts):
            if c and e < self.num_experts:
                pos, tok = pos_all[start:start + c], tok_all[start:start + c]
                x = hidden_states[tok]
                gate, up = _DeqLinear.apply(x, *self.gu[e]).chunk(2, dim=-1)
                y = _DeqLinear.apply(self.act_fn(gate) * up, *self.dn[e])
                out.index_add_(0, tok, (y * top_k_weights[tok, pos, None]).to(out.dtype))
            start += c
        return out

    def forward_grouped(self, hidden_states, top_k_index, top_k_weights):
        """D-311 fix 1, as profiled on the L4: the loops' cost was not the syncs (sorted: 5%) but the backward of
        hidden_states[tok] once per expert, each a zero-filled [tokens, hidden] gradient added to the total (256
        full-size fills and adds a layer a step). Here every (slot, token) row and its routing weight are gathered once
        and split by expert (torch.split: its backward is one concatenation); each expert adds its rows into the output
        with index_add_, whose backward is a small index_select. The same experts, rows, products and summation order
        as forward() and forward_sorted(). (A first version concatenated the outputs and summed over the k slots: 18%
        faster but ~1.5 GiB more at 29k tokens; out of memory on the L4 where this fits.)"""
        n = top_k_index.shape[0]
        out = torch.zeros_like(hidden_states)
        with torch.no_grad():
            flat = top_k_index.t().reshape(-1)                       # slot-major: i = slot * n + token
            order = torch.argsort(flat, stable=True)
            counts = torch.bincount(flat, minlength=self.num_experts + 1).tolist()
            pos_all, tok_all = order // n, order % n
        # one gather per group of EXPERT_GROUP experts: all experts at once held [n*k, hidden] for the whole loop
        # (0.96 GB at 29k tokens: out of memory on the L4 where the per-expert loop fits); a group holds 1/8 of it
        start = 0
        for g0 in range(0, self.num_experts, EXPERT_GROUP):
            cs = counts[g0:min(g0 + EXPERT_GROUP, self.num_experts)]
            end = start + sum(cs)
            if end > start:
                tg, pg = tok_all[start:end], pos_all[start:end]
                rows, weights = hidden_states[tg], top_k_weights[tg, pg]
                for i, (xe, te, we) in enumerate(zip(torch.split(rows, cs), torch.split(tg, cs),
                                                     torch.split(weights, cs))):
                    if xe.shape[0]:
                        e = g0 + i
                        gate, up = _DeqLinear.apply(xe, *self.gu[e]).chunk(2, dim=-1)
                        y = _DeqLinear.apply(self.act_fn(gate) * up, *self.dn[e])
                        out.index_add_(0, te, (y * we[:, None]).to(out.dtype))
                del rows, weights
            start = end
        return out


ROUTING = "loop"                                         # set by --experts loop|sorted|grouped (D-311)
EXPERT_GROUP = 32                                        # --expert-group: experts per gather in grouped routing


class _HostCheckpoint(torch.autograd.Function):
    """D-311 fix 2: a layer checkpoint that keeps only the layer's positional tensor inputs (the residual stream), in
    host memory, and recomputes the layer in the backward pass. `save_on_cpu` around the whole forward (the "offload"
    mode) moved every saved tensor to the host, ~86 MB per 1,000 tokens per layer; here a layer costs its inputs only.
    Keyword arguments (position embeddings, masks) stay as the layer was given them, shared by every layer. As in
    torch's reentrant checkpoint, gradients reach the parameters inside the layer and the positional inputs; dropout
    is 0, so no RNG state is replayed."""

    @staticmethod
    def forward(ctx, run, *args):
        ctx.run, ctx.spec, host = run, [], []
        for x in args:
            if torch.is_tensor(x):
                nbytes = x.numel() * x.element_size()
                if x.is_cuda and CKPT["used"] + nbytes <= CKPT["gpu_budget"]:
                    h = x.detach()                           # within the GPU budget: kept where it is
                    CKPT["used"] += nbytes
                    CKPT["gpu_bytes"] += nbytes
                else:
                    h = torch.empty(x.shape, dtype=x.dtype, device="cpu", pin_memory=x.is_cuda)
                    h.copy_(x, non_blocking=True)
                    CKPT["host_bytes"] += nbytes
                ctx.spec.append((True, x.device, x.requires_grad))
                host.append(h)
            else:
                ctx.spec.append((False, x, None))
        ctx.host = host
        with torch.no_grad():
            return run(*args)

    @staticmethod
    def backward(ctx, *grads):
        it, inputs = iter(ctx.host), []
        for is_t, v, req in ctx.spec:
            if is_t:
                x = next(it).to(v, non_blocking=True).detach()
                inputs.append(x.requires_grad_(req))
            else:
                inputs.append(v)
        ctx.host = None
        with torch.enable_grad():
            out = ctx.run(*inputs)
        outs = out if isinstance(out, tuple) else (out,)
        pairs = [(o, g) for o, g in zip(outs, grads) if torch.is_tensor(o) and o.requires_grad and g is not None]
        if pairs:
            torch.autograd.backward([o for o, _ in pairs], [g for _, g in pairs])
        return (None, *[x.grad if torch.is_tensor(x) and x.requires_grad else None for x in inputs])


# --ckpt-gpu-gib: how much of the layer inputs may stay on the GPU in one step (the rest go to host memory); "used" is
# reset at each step. At 57.7k tokens one layer's input is ~0.94 GB (4 hyper-connection streams x 2,048 x bf16), so
# the 40 layers' ~37 GB are split between an 80 GB card's free memory and the host (beside the 41 GB n-gram table)
CKPT = {"gpu_budget": 0, "used": 0, "gpu_bytes": 0, "host_bytes": 0}


def host_checkpoint(run, *args):
    return _HostCheckpoint.apply(run, *args)


def use_host_checkpoint(model):
    """every checkpointed layer (transformers' GradientCheckpointingLayer) calls host_checkpoint instead of torch's
    checkpoint; returns how many layers were switched"""
    from transformers.modeling_layers import GradientCheckpointingLayer
    n = 0
    for m in model.modules():
        if isinstance(m, GradientCheckpointingLayer) and getattr(m, "gradient_checkpointing", False):
            m._gradient_checkpointing_func = host_checkpoint
            n += 1
    return n


BLOCK = 1024
_ORIG = {}


def qsa_blocks(on=True, block=BLOCK):
    """Qwen4's sparse attention without the n x n tensors (D-272). transformers 5.26 turns the indexer's top-k picks
    into a full boolean mask (built through an n x n int32 tensor) and runs dense attention on it: on the probe's T4
    that was 12.95 GB at 14.7k tokens and 51 GB at 29.3k, growing with the square of the length, although each query
    reads only ~2,048 keys. Here the same picks give the same attention, computed for 1,024 queries at a time and
    recomputed in the backward pass, and the indexer's scores (which only choose indices: no gradient reaches them)
    are computed without autograd, in blocks. on=False restores transformers' code."""
    import math
    from transformers import AttentionInterface
    from transformers.masking_utils import build_selection_mask
    from transformers.models.qwen4_moe import modeling_qwen4_moe as mq
    if not _ORIG:
        _ORIG["mask"] = mq.build_attention_mask_from_topk
        _ORIG["indexer"] = mq.Qwen4MoeTextQSAIndexer.forward
    if not on:
        mq.build_attention_mask_from_topk = _ORIG["mask"]
        mq.Qwen4MoeTextQSAIndexer.forward = _ORIG["indexer"]
        return

    def attn(module, query, key, value, attention_mask, scaling, dropout=0.0, indices=None, **kw):
        kvl = key.shape[-2]
        key = mq.repeat_kv(key, module.num_key_value_groups)
        value = mq.repeat_kv(value, module.num_key_value_groups)

        def one(qb, idx):
            m = build_selection_mask(idx, kvl).unsqueeze(1)          # [B, 1, block, kv]
            return F.scaled_dot_product_attention(qb, key, value, attn_mask=m, scale=scaling)

        outs = []
        for s in range(0, query.shape[-2], block):
            qb, idx = query[:, :, s:s + block], indices[:, s:s + block]
            if torch.is_grad_enabled():
                outs.append(torch.utils.checkpoint.checkpoint(one, qb, idx, use_reentrant=False))
            else:
                outs.append(one(qb, idx))
        return torch.cat(outs, 2).transpose(1, 2).contiguous(), None

    AttentionInterface.register("qsa_blocks", attn)

    def mask(config, topk_indices, query_states, kv_length):
        if config._attn_implementation == "qsa_blocks":
            return None
        return _ORIG["mask"](config, topk_indices=topk_indices, query_states=query_states, kv_length=kv_length)

    def indexer(self, hidden_states, position_embeddings, attention_mask, cache=None, **kwargs):
        if cache is not None:                                        # generation: transformers' own path
            return _ORIG["indexer"](self, hidden_states, position_embeddings, attention_mask, cache=cache, **kwargs)
        with torch.no_grad():                                        # transformers' code, scores in blocks
            batch_size, seq_length, _ = hidden_states.shape
            hidden_shape = (batch_size, seq_length, -1, self.index_head_dim)
            group_size = self.compress_ratio
            cos, sin = position_embeddings
            qk = self.index_qk_proj(hidden_states)
            q, k = torch.split(qk, [self.index_n_heads * self.index_head_dim,
                                    self.index_kv_heads * self.index_head_dim], dim=-1)
            q = self.q_layernorm(q.reshape(*hidden_shape))
            q = mq.apply_rotary_pos_emb(q, cos=cos, sin=sin, unsqueeze_dim=2)
            k = k.reshape(*hidden_shape).squeeze(2)
            rope_dim = cos.shape[-1]
            states = torch.cat((k, cos.expand(batch_size, -1, -1), sin.expand(batch_size, -1, -1)), dim=-1)
            groups, _tail = mq.prepare_compression_groups(states, attention_mask, group_size=group_size, tail=None)
            keys, cos_groups, sin_groups = groups.split([self.index_head_dim, rope_dim, rope_dim], dim=-1)
            k = self.k_layernorm(keys.float().mean(dim=2).to(k.dtype))
            k = mq.apply_rotary_pos_emb(k.unsqueeze(2), cos=cos_groups[:, :, 0], sin=sin_groups[:, :, 0],
                                        unsqueeze_dim=2).squeeze(2)
            kt = k.transpose(-1, -2).float().unsqueeze(1)
            scores = torch.empty(batch_size, seq_length, kt.shape[-1], device=q.device, dtype=torch.float32)
            for s in range(0, seq_length, block):
                scores[:, s:s + block] = (torch.matmul(q[:, s:s + block].float(), kt).relu().sum(dim=-2)
                                          / math.sqrt(self.index_head_dim))
            return mq.select_compression_indices(scores, attention_mask, self.token_budget, group_size=group_size)

    mq.build_attention_mask_from_topk = mask
    mq.Qwen4MoeTextQSAIndexer.forward = indexer


_EAGER = {}


def apply_compile(mode: str) -> str:
    """D-313: kernel fusion for what D-311's profile left: transformers' fp32 hyper-connection arithmetic, dtype copies
    and small elementwise kernels. Patched at class level (torch.compile of the class's forward, dynamic shapes), so
    one graph serves all 40 layers: parameters are graph inputs (inline_inbuilt_nn_modules), not guarded by identity.
      none      eager, as D-311
      residual  the gated residual (hyper-connection) modules and the RMS norms
      layer     the whole decoder layer, with the parts that cannot or should not be traced left eager: the NF4 experts
                (data-dependent routing, bitsandbytes), DeltaNet (fla's Triton kernels), the sparse attention (blocked
                and checkpointed, D-272) and the PLE layer (its n-gram lookup runs on the host)
    Returns the mode applied. Calling it again with another mode restores eager first."""
    from transformers.models.qwen4_moe import modeling_qwen4_moe as mq
    for (cls, name), fn in _EAGER.items():                 # back to eager
        setattr(cls, name, fn)
    _EAGER.clear()
    if mode == "none":
        return mode
    import torch._dynamo
    torch._dynamo.config.cache_size_limit = max(torch._dynamo.config.cache_size_limit, 64)

    def patch(cls, name, new):
        _EAGER.setdefault((cls, name), getattr(cls, name))
        setattr(cls, name, new)

    if mode == "residual":
        for cls in (mq.Qwen4MoeTextGatedResidual, mq.Qwen4MoeTextRMSNorm, mq.Qwen4MoeTextRMSNormGated):
            patch(cls, "forward", torch.compile(cls.forward, dynamic=True))
    elif mode == "layer":
        for cls in (NF4Experts, mq.Qwen4MoeTextGatedDeltaNet, mq.Qwen4MoeTextAttention, mq.Qwen4MoeTextPLELayer):
            patch(cls, "forward", torch.compiler.disable(cls.forward))
        patch(mq.Qwen4MoeTextDecoderLayer, "forward", torch.compile(mq.Qwen4MoeTextDecoderLayer.forward, dynamic=True))
    else:
        raise ValueError(f"compile mode {mode!r}")
    return mode


def set_attn(model, name):
    if hasattr(model, "set_attn_implementation"):
        try:
            model.set_attn_implementation(name)
            return
        except Exception:                                            # noqa: BLE001
            pass
    for c in (model.config, getattr(model.config, "text_config", None)):
        if c is not None:
            c._attn_implementation = name


def load(layers, dtype, nf4=True):
    from transformers import AutoModelForImageTextToText
    t = time.time()
    model = AutoModelForImageTextToText.from_pretrained(CUT, dtype=dtype, device_map={"": "cpu"},
                                                        low_cpu_mem_usage=True)
    lm = model.model.language_model
    if layers < len(lm.layers):
        lm.layers = lm.layers[:layers]
        lm.config.num_hidden_layers = layers
        lm.config.layer_types = lm.config.layer_types[:layers]
    expert_bytes = 0
    if nf4:
        for layer in lm.layers:
            q = NF4Experts(layer.mlp.experts, DEV)
            expert_bytes += q.nbytes
            layer.mlp.experts = q
    lm.to(DEV)
    model.lm_head.to(DEV)
    tables = [m for n, m in model.named_modules() if n.endswith("ple_embedding.ngram_embedding")]
    for m in tables:
        m.to("cpu")
    torch.cuda.synchronize()
    info = dict(load_seconds=round(time.time() - t, 1), nf4_expert_bytes=expert_bytes,
                weights_on_gpu_gib=round(torch.cuda.memory_allocated(0) / 2**30, 3),
                ngram_table_device=[str(next(m.parameters()).device) for m in tables])
    return model, info


def examples():
    return json.load(open(EXAMPLES, encoding="utf-8"))


def reply_loss(model, ids, n_prompt):
    x = torch.tensor([ids], device=DEV)
    keep = len(ids) - n_prompt + 1                          # the last prompt position predicts the first answer token
    out = model(input_ids=x, logits_to_keep=keep, use_cache=False)
    logits = out.logits[:, :-1, :].float()
    return F.cross_entropy(logits.reshape(-1, logits.shape[-1]), x[:, n_prompt:].reshape(-1))


def train(a):
    from peft import LoraConfig, get_peft_model, get_peft_model_state_dict, set_peft_model_state_dict
    dtype = dict(bf16=torch.bfloat16, fp16=torch.float16)[a.dtype]
    model, info = load(a.layers, dtype)
    if a.attn == "blocks":
        qsa_blocks(True)
        set_attn(model, "qsa_blocks")
    info["attn"] = a.attn
    # offload: the reentrant checkpoint saves each layer's input through autograd's saved-tensor hooks, which
    # save_on_cpu moves to pinned host memory; the non-reentrant one keeps them on the GPU (plain)
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": a.mode == "offload"})
    if a.mode == "resid":                                    # D-311 fix 2: only each layer's inputs, on the host
        info["host_checkpoint_layers"] = use_host_checkpoint(model)
    info["experts"] = a.experts
    info["compile"] = apply_compile(a.compile)               # D-313
    model.enable_input_require_grads()
    torch.manual_seed(0)                                     # LoRA A is drawn at random: the same A in every run
    model = get_peft_model(model, LoraConfig(r=16, lora_alpha=32, lora_dropout=0.0, target_modules=LORA_TARGETS,
                                             task_type="CAUSAL_LM"))
    info["trainable_params"] = sum(p.numel() for p in model.parameters() if p.requires_grad)
    info["lora_modules"] = sorted({n.split(".lora_A")[0].rsplit(".", 1)[-1] for n, _ in model.named_parameters()
                                   if ".lora_A" in n})
    opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=a.lr)
    start = 0
    if a.resume:
        ck = torch.load(a.resume, map_location=DEV, weights_only=False)
        set_peft_model_state_dict(model, ck["lora"])
        opt.load_state_dict(ck["opt"])
        start = ck["step"]
    ex = examples()[a.example]
    ids, n_prompt = ex["ids"], ex["n_prompt"]
    if a.tokens and a.tokens < len(ids):
        # a memory-against-length point (measurement only, never training data): the whole answer, and the start
        # of the prompt up to the length asked
        keep = max(a.tokens - (len(ids) - n_prompt), 256)
        ids, n_prompt = ids[:keep] + ids[n_prompt:], keep
    info.update(example=a.example, tokens=len(ids), answer_tokens=len(ids) - n_prompt, mode=a.mode,
                dtype=a.dtype, layers=a.layers)
    ctx = (lambda: torch.autograd.graph.save_on_cpu(pin_memory=True)) if a.mode == "offload" \
        else contextlib.nullcontext
    model.train()
    steps = []
    CKPT["gpu_budget"] = int(a.ckpt_gpu_gib * 2**30)
    for s in range(start, start + a.steps):
        CKPT.update(used=0, gpu_bytes=0, host_bytes=0)
        torch.cuda.reset_peak_memory_stats(0)
        torch.cuda.synchronize()
        t = time.time()
        prof = (torch.profiler.profile(activities=[torch.profiler.ProfilerActivity.CPU,
                                                   torch.profiler.ProfilerActivity.CUDA])
                if a.profile and s == start + a.steps - 1 else contextlib.nullcontext())
        with prof:
            with ctx():
                loss = reply_loss(model, ids, n_prompt)
            loss.backward()
        if a.profile and s == start + a.steps - 1:           # D-311: where the last step's GPU time goes
            ka = sorted(prof.key_averages(), key=lambda e: -e.self_device_time_total)
            total = sum(e.self_device_time_total for e in ka) or 1
            info["profile"] = [dict(name=e.key[:90], calls=e.count, gpu_ms=round(e.self_device_time_total / 1000, 1),
                                    share=round(e.self_device_time_total / total, 3)) for e in ka[:20]]
            info["profile_gpu_ms"] = round(total / 1000, 1)
        if s == start:
            # B starts at zero, so at the first step only the B matrices get a gradient: a layer whose B got none
            # was cut out of the graph (a checkpoint that dropped its input's grad)
            bs = [(n, p) for n, p in model.named_parameters() if p.requires_grad and ".lora_B" in n]
            info["lora_B_with_grad"] = sum(p.grad is not None and bool(p.grad.abs().sum() > 0) for _, p in bs)
            info["lora_B_total"] = len(bs)
            info["lora_B_without_grad"] = [n for n, p in bs if p.grad is None or not bool(p.grad.abs().sum() > 0)][:20]
            if a.grads_out:                                  # D-311: the first step's loss and LoRA gradients, to compare
                torch.save(dict(loss=float(loss), grads={n: p.grad.detach().float().cpu() for n, p in
                                                          model.named_parameters() if p.grad is not None}), a.grads_out)
        opt.step()
        opt.zero_grad(set_to_none=True)
        torch.cuda.synchronize()
        steps.append(dict(step=s + 1, loss=float(loss), seconds=round(time.time() - t, 2),
                          peak_alloc_gib=round(torch.cuda.max_memory_allocated(0) / 2**30, 3),
                          peak_reserved_gib=round(torch.cuda.max_memory_reserved(0) / 2**30, 3),
                          ckpt_gpu_gib=round(CKPT["gpu_bytes"] / 2**30, 3),
                          ckpt_host_gib=round(CKPT["host_bytes"] / 2**30, 3)))
        print("step", steps[-1], flush=True)
    if a.save:
        torch.save(dict(lora=get_peft_model_state_dict(model), opt=opt.state_dict(), step=start + a.steps), a.save)
        info["checkpoint_bytes"] = os.path.getsize(a.save)
    info["steps"] = steps
    info["host_peak_mib"] = vm_hwm_mib()
    return info


def quant(a):
    """bf16 experts first, then the same model with the experts quantised in place"""
    model, info = load(4, torch.bfloat16, nf4=False)
    qsa_blocks(True)
    set_attn(model, "qsa_blocks")
    model.model.language_model.to(DEV)                       # the dense experts too (6.4 GB for 4 layers)
    for n, m in model.named_modules():
        if n.endswith("ple_embedding.ngram_embedding"):
            m.to("cpu")
    ex = examples()[a.example]
    ids = torch.tensor([ex["ids"][:a.tokens]], device=DEV)
    lm = model.model.language_model
    caught = {}

    def hook(i):
        def f(_m, _inp, out):
            caught[i] = (out[0] if isinstance(out, tuple) else out).detach().float().cpu()
        return f

    hs = [layer.mlp.register_forward_hook(hook(i)) for i, layer in enumerate(lm.layers)]

    def run():
        caught.clear()
        with torch.no_grad():
            o = model(input_ids=ids, logits_to_keep=1024, use_cache=False, output_hidden_states=True)
        return (dict(caught), o.hidden_states[-1].float().cpu(), F.log_softmax(o.logits.float(), -1).cpu())

    dense_moe, dense_h, dense_lp = run()
    for layer in lm.layers:
        q = NF4Experts(layer.mlp.experts, DEV)
        layer.mlp.experts = q
    torch.cuda.empty_cache()
    q_moe, q_h, q_lp = run()
    for h in hs:
        h.remove()

    def rel(x, y):
        return float((x - y).norm() / y.norm())

    p = dense_lp.exp()
    kl = (p * (dense_lp - q_lp)).sum(-1)
    info.update(tokens=a.tokens,
                moe_output_rel_error=[round(rel(q_moe[i], dense_moe[i]), 5) for i in sorted(dense_moe)],
                final_hidden_rel_error=round(rel(q_h, dense_h), 5),
                kl_mean=round(float(kl.mean()), 6), kl_p99=round(float(kl.quantile(0.99)), 6),
                top1_agreement=round(float((dense_lp.argmax(-1) == q_lp.argmax(-1)).float().mean()), 4),
                host_peak_mib=vm_hwm_mib())
    return info


def qsacheck(a):
    """the block attention against transformers' own, on the same 4 layers and the same tokens: they must agree to
    bf16 rounding"""
    model, info = load(4, torch.bfloat16)
    ex = examples()[a.example]
    ids = torch.tensor([ex["ids"][:a.tokens]], device=DEV)

    def run():
        with torch.no_grad():
            o = model(input_ids=ids, logits_to_keep=256, use_cache=False, output_hidden_states=True)
        return o.hidden_states[-1].float().cpu(), F.log_softmax(o.logits.float(), -1).cpu()

    torch.cuda.reset_peak_memory_stats(0)
    h0, l0 = run()
    peak0 = torch.cuda.max_memory_allocated(0)
    qsa_blocks(True)
    set_attn(model, "qsa_blocks")
    torch.cuda.reset_peak_memory_stats(0)
    h1, l1 = run()
    peak1 = torch.cuda.max_memory_allocated(0)
    info.update(tokens=a.tokens, hidden_rel_error=round(float((h1 - h0).norm() / h0.norm()), 6),
                logprob_max_abs=round(float((l1 - l0).abs().max()), 5),
                top1_agreement=round(float((l1.argmax(-1) == l0.argmax(-1)).float().mean()), 4),
                peak_gib_transformers=round(peak0 / 2**30, 3), peak_gib_blocks=round(peak1 / 2**30, 3))
    return info


def hfref(a):
    """the HF reference for the llama.cpp parity check, fp32 across both cards; with --lora, the adapter's update is
    added to the weights (W + alpha/r B A). Writes the greedy steps with top-20 log-probabilities to --out"""
    from safetensors.torch import load_file
    from transformers import AutoModelForImageTextToText
    model = AutoModelForImageTextToText.from_pretrained(CUT, dtype=torch.float32, device_map="auto",
                                                        max_memory={0: "13GiB", 1: "13GiB", "cpu": "20GiB"})
    ids = json.load(open(a.ids))
    out = {}
    for tag in ("base", "lora"):
        if tag == "lora":
            lt = load_file(f"{a.lora}/adapter_model.safetensors")
            cfg = json.load(open(f"{a.lora}/adapter_config.json"))
            sc = cfg["lora_alpha"] / cfg["r"]
            with torch.no_grad():
                for k in lt:
                    if ".lora_A." in k:
                        name = k[len("base_model.model."):].split(".lora_A.")[0]
                        mod = model.get_submodule(name)
                        b = lt[k.replace(".lora_A.", ".lora_B.")].to(mod.weight.device)
                        mod.weight += sc * (b @ lt[k].to(mod.weight.device))
        seq, steps = list(ids), []
        with torch.no_grad():
            for _ in range(8):
                lo = model(input_ids=torch.tensor([seq]).to("cuda:0"), logits_to_keep=1, use_cache=False).logits[0, -1]
                lp = torch.log_softmax(lo.float(), -1)
                v, i = lp.topk(20)
                steps.append(dict(id=int(i[0]), top={int(x): float(y) for x, y in zip(i, v)}))
                seq.append(int(i[0]))
        out[tag] = steps
    json.dump(out, open(a.out, "w"))
    return dict(written=a.out, base_ids=[s["id"] for s in out["base"]], lora_ids=[s["id"] for s in out["lora"]])


def census(a):
    """D-311: what one training forward keeps for the backward pass, grouped by shape (each storage once), under
    the --mode given: the tensors autograd's saved-tensor hooks see are what "offload" moved to the host"""
    from peft import LoraConfig, get_peft_model
    global ROUTING
    ROUTING = a.experts
    model, info = load(a.layers, torch.bfloat16)
    qsa_blocks(True)
    set_attn(model, "qsa_blocks")
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": a.mode != "plain"})
    if a.mode == "resid":
        use_host_checkpoint(model)
    model.enable_input_require_grads()
    model = get_peft_model(model, LoraConfig(r=16, lora_alpha=32, lora_dropout=0.0, target_modules=LORA_TARGETS,
                                             task_type="CAUSAL_LM"))
    ex = examples()[a.example]
    ids, n_prompt = ex["ids"], ex["n_prompt"]
    if a.tokens and a.tokens < len(ids):
        keep = max(a.tokens - (len(ids) - n_prompt), 256)
        ids, n_prompt = ids[:keep] + ids[n_prompt:], keep
    seen, groups = set(), {}

    def pack(t):
        key = (t.untyped_storage().data_ptr(), t.device.type)
        if key not in seen:
            seen.add(key)
            g = groups.setdefault((tuple(t.shape), str(t.dtype), t.device.type), [0, 0])
            g[0] += 1
            g[1] += t.untyped_storage().nbytes()
        return t

    model.train()
    with torch.autograd.graph.saved_tensors_hooks(pack, lambda t: t):
        loss = reply_loss(model, ids, n_prompt)
    top = sorted(groups.items(), key=lambda kv: -kv[1][1])[:25]
    info.update(tokens=len(ids), mode=a.mode, layers=a.layers, saved_total_mib=round(sum(v[1] for v in groups.values())
                / 2**20, 1), saved_groups=[dict(shape=k[0], dtype=k[1], device=k[2], count=v[0],
                                                mib=round(v[1] / 2**20, 1)) for k, v in top], loss=float(loss))
    return info


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=("train", "quant", "qsacheck", "hfref", "census"))
    ap.add_argument("--experts", default="loop", choices=("loop", "sorted", "grouped"),
                    help="D-311 fix 1: sorted routing; grouped: one gather and one scatter a layer")
    ap.add_argument("--grads-out", help="D-311: save the first step's loss and LoRA gradients here")
    ap.add_argument("--ckpt-gpu-gib", type=float, default=0.0, help="D-311 resid mode: layer inputs kept on the GPU")
    ap.add_argument("--profile", action="store_true", help="D-311: profile the last step's GPU time by kernel")
    ap.add_argument("--expert-group", type=int, default=32, help="D-311: experts per gather (grouped routing)")
    ap.add_argument("--compile", default="none", choices=("none", "residual", "layer"), help="D-313: kernel fusion")
    ap.add_argument("--attn", default="blocks", choices=("blocks", "transformers"))
    ap.add_argument("--ids")
    ap.add_argument("--lora")
    ap.add_argument("--out")
    ap.add_argument("--layers", type=int, default=4)
    ap.add_argument("--example", type=int, default=0)
    ap.add_argument("--mode", default="plain", choices=("plain", "offload", "resid"))
    ap.add_argument("--dtype", default="bf16", choices=("bf16", "fp16"))
    ap.add_argument("--steps", type=int, default=1)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--tokens", type=int, default=0)
    ap.add_argument("--save")
    ap.add_argument("--resume")
    a = ap.parse_args()
    ROUTING, EXPERT_GROUP = a.experts, a.expert_group
    try:
        r = dict(ok=True, **dict(train=train, quant=quant, qsacheck=qsacheck, hfref=hfref, census=census)[a.what](a))
    except Exception as e:                                       # noqa: BLE001
        import traceback
        r = dict(ok=False, error=repr(e)[:2000], trace=traceback.format_exc()[-3000:],
                 peak_alloc_gib=round(torch.cuda.max_memory_allocated(0) / 2**30, 3) if torch.cuda.is_available()
                 else None)
    print("RESULT " + json.dumps(r, default=str), flush=True)
    sys.exit(0)
