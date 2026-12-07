"""D-311: the two training fixes in qwen4_probe_worker.py checked on CPU against the code they replace.

  routing     NF4Experts.forward_sorted and forward_grouped against forward (the per-expert loop), with dense
              stand-ins for the NF4 weights: sorted gives the same output and gradients (to hidden states and routing
              weights) exactly; grouped to float32 rounding (it sums the k slots in one reduction).
  checkpoint  a tiny random Qwen4 (transformers 5.26: DeltaNet, indexed attention, PLE with its n-gram table, 4
              hyper-connection streams, MoE) with LoRA on the training targets: loss and every LoRA gradient with no
              checkpointing, with transformers' checkpointing, and with the host checkpoint (_HostCheckpoint) must
              agree. B is set non-zero so the A matrices get gradients too.

Run with a Python that has torch, transformers==5.26.0 and peft: prints one JSON line, exit 1 on a mismatch.
"""
import json
import os
import sys

import torch
import torch.nn.functional as F

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qwen4_probe_worker as W  # noqa: E402


def routing_check(seed=0, n=300, h=16, inter=24, experts=8, k=2, group=32):
    g = torch.Generator().manual_seed(seed)
    m = W.NF4Experts.__new__(W.NF4Experts)
    torch.nn.Module.__init__(m)
    m.num_experts, m.act_fn = experts, F.silu
    m.gu = [(torch.randn(2 * inter, h, generator=g), None) for _ in range(experts)]
    m.dn = [(torch.randn(h, inter, generator=g), None) for _ in range(experts)]
    real = W._DeqLinear

    class Dense:                                             # x W^T with W given dense: only the routing differs
        @staticmethod
        def apply(x, w, _qs):
            return x @ w.t()

    W._DeqLinear, W.EXPERT_GROUP = Dense, group            # group < experts: several gathers a layer
    try:
        x0 = torch.randn(n, h, generator=g)
        logits = torch.randn(n, experts, generator=g)
        logits[:, experts - 1] -= 50                         # one expert never chosen: the loop skips it, so must sorted
        w0, idx = torch.softmax(logits, -1).topk(k, -1)
        outs = []
        for fwd in (m.forward, m.forward_sorted, m.forward_grouped):
            x, w = x0.clone().requires_grad_(), w0.clone().requires_grad_()
            y = fwd(x, idx, w)
            (y * torch.linspace(-1, 1, h)).sum().backward()
            outs.append((y.detach(), x.grad, w.grad))
    finally:
        W._DeqLinear, W.EXPERT_GROUP = real, 32
    rel = lambda a, b: float((a - b).norm() / b.norm())
    return dict(output_equal=torch.equal(outs[0][0], outs[1][0]), grad_x_equal=torch.equal(outs[0][1], outs[1][1]),
                grad_w_equal=torch.equal(outs[0][2], outs[1][2]),
                max_abs=float((outs[0][0] - outs[1][0]).abs().max()),
                # grouped sums the k slots in one reduction: equal to float32 rounding, not bit for bit
                grouped_rel=[rel(outs[2][i], outs[0][i]) for i in range(3)])


def tiny_model():
    from transformers.models.qwen4_moe.configuration_qwen4_moe import Qwen4MoeTextConfig
    from transformers.models.qwen4_moe.modeling_qwen4_moe import Qwen4MoeForCausalLM
    cfg = Qwen4MoeTextConfig(vocab_size=512, hidden_size=64, num_hidden_layers=4, num_attention_heads=4,
                             num_key_value_heads=1, head_dim=16, linear_key_head_dim=16, linear_value_head_dim=16,
                             linear_num_key_heads=2, linear_num_value_heads=4, moe_intermediate_size=32,
                             shared_expert_intermediate_size=32, num_experts=8, num_experts_per_tok=2, hc_count=4,
                             hc_lowrank=8, ple_layer_ids=[2], ple_embed_dim=16, ngram_vocab_size_base=1024,
                             split_ngram_parts=4, indexer_n_heads=2, indexer_kv_heads=1, indexer_head_dim=16,
                             indexer_budget=16, indexer_compress_ratio=4, eos_token_id=1, pad_token_id=0)
    torch.manual_seed(0)
    return Qwen4MoeForCausalLM(cfg).float()


def checkpoint_check(t=48, answer=12):
    from peft import LoraConfig, get_peft_model
    base = tiny_model()
    state = {k: v.clone() for k, v in base.state_dict().items()}
    ids = torch.randint(2, 512, (1, t), generator=torch.Generator().manual_seed(1))
    results = {}
    for name in ("none", "transformers", "host"):
        model = tiny_model()
        model.load_state_dict(state)
        if name != "none":
            model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
        switched = W.use_host_checkpoint(model) if name == "host" else 0
        model.enable_input_require_grads()
        # the text-only model names its layers model.layers.N (the probe's multimodal one, model.language_model...)
        targets = W.LORA_TARGETS.replace(r"language_model\.", "")
        model = get_peft_model(model, LoraConfig(r=4, lora_alpha=8, lora_dropout=0.0, target_modules=targets,
                                                 task_type="CAUSAL_LM"))
        with torch.no_grad():
            g = torch.Generator().manual_seed(2)
            for n, p in model.named_parameters():
                if ".lora_B" in n:
                    p.copy_(torch.randn(p.shape, generator=g) * 0.05)
        model.train()
        out = model(input_ids=ids, logits_to_keep=answer + 1, use_cache=False)
        logits = out.logits[:, :-1, :]
        loss = F.cross_entropy(logits.reshape(-1, logits.shape[-1]), ids[:, t - answer:].reshape(-1))
        loss.backward()
        grads = {n: p.grad.clone() for n, p in model.named_parameters() if p.requires_grad and p.grad is not None}
        results[name] = (float(loss), grads, switched,
                         sum(1 for n, p in model.named_parameters() if p.requires_grad))
    ref_loss, ref, _, n_trainable = results["none"]
    report = dict(trainable=n_trainable, lora_grads=len(ref), host_layers_switched=results["host"][2])
    for name in ("transformers", "host"):
        loss, grads, _, _ = results[name]
        diff = max(float((grads[k] - ref[k]).abs().max()) for k in ref) if set(grads) == set(ref) else None
        report[name] = dict(loss_diff=abs(loss - ref_loss), same_params=set(grads) == set(ref), max_grad_diff=diff,
                            max_rel=max(float((grads[k] - ref[k]).norm() / (ref[k].norm() + 1e-12)) for k in ref)
                            if set(grads) == set(ref) else None)
    return report


if __name__ == "__main__":
    r = dict(routing=routing_check(), routing_seed1=routing_check(seed=1, n=97, k=3, group=3), checkpoint=checkpoint_check())
    ok = (all(r[k]["output_equal"] and r[k]["grad_x_equal"] and r[k]["grad_w_equal"] and max(r[k]["grouped_rel"]) < 1e-5
              for k in ("routing", "routing_seed1"))
          and r["checkpoint"]["host_layers_switched"] == 4 and r["checkpoint"]["lora_grads"] > 0
          and all(r["checkpoint"][m]["same_params"] and r["checkpoint"][m]["loss_diff"] < 1e-6
                  and r["checkpoint"][m]["max_rel"] < 1e-5 for m in ("transformers", "host")))
    r["ok"] = ok
    print(json.dumps(r))
    sys.exit(0 if ok else 1)
