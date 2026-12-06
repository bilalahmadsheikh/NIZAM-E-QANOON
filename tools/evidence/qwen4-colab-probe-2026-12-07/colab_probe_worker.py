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

CUT = "/content/tmp/q4cut"
EXAMPLES = "/content/tmp/examples_tok.json"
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
    model.enable_input_require_grads()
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
    for s in range(start, start + a.steps):
        torch.cuda.reset_peak_memory_stats(0)
        torch.cuda.synchronize()
        t = time.time()
        with ctx():
            loss = reply_loss(model, ids, n_prompt)
        loss.backward()
        if s == start:
            # B starts at zero, so at the first step only the B matrices get a gradient: a layer whose B got none
            # was cut out of the graph (a checkpoint that dropped its input's grad)
            bs = [(n, p) for n, p in model.named_parameters() if p.requires_grad and ".lora_B" in n]
            info["lora_B_with_grad"] = sum(p.grad is not None and bool(p.grad.abs().sum() > 0) for _, p in bs)
            info["lora_B_total"] = len(bs)
            info["lora_B_without_grad"] = [n for n, p in bs if p.grad is None or not bool(p.grad.abs().sum() > 0)][:20]
        opt.step()
        opt.zero_grad(set_to_none=True)
        torch.cuda.synchronize()
        steps.append(dict(step=s + 1, loss=float(loss), seconds=round(time.time() - t, 2),
                          peak_alloc_gib=round(torch.cuda.max_memory_allocated(0) / 2**30, 3),
                          peak_reserved_gib=round(torch.cuda.max_memory_reserved(0) / 2**30, 3)))
        print("step", steps[-1], flush=True)
    if a.save:
        torch.save(dict(lora=get_peft_model_state_dict(model), opt=opt.state_dict(), step=start + a.steps), a.save)
        info["checkpoint_bytes"] = os.path.getsize(a.save)
    info["steps"] = steps
    info["host_peak_mib"] = vm_hwm_mib()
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


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=("train", "qsacheck"))
    ap.add_argument("--attn", default="blocks", choices=("blocks", "transformers"))
    ap.add_argument("--ids")
    ap.add_argument("--lora")
    ap.add_argument("--out")
    ap.add_argument("--layers", type=int, default=4)
    ap.add_argument("--example", type=int, default=0)
    ap.add_argument("--mode", default="plain", choices=("plain", "offload"))
    ap.add_argument("--dtype", default="bf16", choices=("bf16", "fp16"))
    ap.add_argument("--steps", type=int, default=1)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--tokens", type=int, default=0)
    ap.add_argument("--save")
    ap.add_argument("--resume")
    a = ap.parse_args()
    try:
        r = dict(ok=True, **dict(train=train, qsacheck=qsacheck)[a.what](a))
    except Exception as e:                                       # noqa: BLE001
        import traceback
        r = dict(ok=False, error=repr(e)[:2000], trace=traceback.format_exc()[-3000:],
                 peak_alloc_gib=round(torch.cuda.max_memory_allocated(0) / 2**30, 3) if torch.cuda.is_available()
                 else None)
    print("RESULT " + json.dumps(r, default=str), flush=True)
    sys.exit(0)
