"""D-313: qwen4_train.py checked on CPU before any GPU hour, on a tiny random Qwen4 saved the way Qwen's checkpoint is
(multimodal names model.language_model.* and model.visual.*, fused 3D experts, the n-gram table split into parts,
several shard files with an index).

  load      the streamed loader (meta model, shard by shard, vision skipped) against transformers' own from_pretrained
            of the same checkpoint: identical logits (float32, dense experts)
  compile   loss and every LoRA gradient of one training example under --compile none, residual and layer: equal to
            float32 rounding
  disconnect (D-401) a checkpoint cut short falls back to the one before; adapter-latest; the time box over sessions
  resume    4 optimizer steps in one run, against 2 steps, a checkpoint, a fresh model and 2 more: the same losses and
            the same final adapter, exactly
  shards    a shard-order trap: the n-gram parts are joined in numeric order (shard_2 before shard_11)
  batch     (D-403) one step's examples padded into passes of 3 and of 6 against one at a time: the same step loss
            and the same summed LoRA gradients; the passes as planned under a token cap

Run with a Python that has torch, transformers==5.26.0, peft and accelerate: prints one JSON line, exit 1 on a mismatch.
"""
import json
import os
import shutil
import sys
import tempfile
import time

import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qwen4_probe_worker as W  # noqa: E402
import qwen4_train as T  # noqa: E402


def tiny_checkpoint(d: str):
    from transformers.models.qwen4_moe.configuration_qwen4_moe import Qwen4MoeConfig
    from transformers.models.qwen4_moe.modeling_qwen4_moe import Qwen4MoeForConditionalGeneration
    text = dict(vocab_size=512, hidden_size=64, num_hidden_layers=4, num_attention_heads=4, num_key_value_heads=1,
                head_dim=16, linear_key_head_dim=16, linear_value_head_dim=16, linear_num_key_heads=2,
                linear_num_value_heads=4, moe_intermediate_size=32, shared_expert_intermediate_size=32, num_experts=8,
                num_experts_per_tok=2, hc_count=4, hc_lowrank=8, ple_layer_ids=[2], ple_embed_dim=16,
                ngram_vocab_size_base=1024, split_ngram_parts=16, indexer_n_heads=2, indexer_kv_heads=1,
                indexer_head_dim=16, indexer_budget=16, indexer_compress_ratio=4, eos_token_id=1, pad_token_id=0)
    vision = dict(depth=1, hidden_size=32, intermediate_size=64, num_heads=2, out_hidden_size=64, patch_size=4,
                  num_position_embeddings=16)
    cfg = Qwen4MoeConfig(text_config=text, vision_config=vision)
    torch.manual_seed(0)
    m = Qwen4MoeForConditionalGeneration(cfg).float()
    with torch.no_grad():                                    # non-zero norms and table, so a misplaced row shows
        for n, p in m.named_parameters():
            if p.dim() == 1 or "ngram_embedding" in n:
                p.copy_(torch.randn_like(p) * 0.1)
    # written as Qwen's checkpoint is (its index, read 7 Dec): experts fused ([E, out, in], not one tensor an expert,
    # which is what save_pretrained would write), the table as split_ngram_parts parts named shard_i, many files; the
    # parts are spread over the files out of order, so a loader that trusted file order would misplace rows
    from safetensors.torch import save_file
    os.makedirs(d, exist_ok=True)
    cfg.save_pretrained(d)
    sd = {k: v.contiguous() for k, v in m.state_dict().items()}
    tk = next(k for k in sd if k.endswith("ngram_embedding.weight"))
    for i, part in enumerate(sd.pop(tk).chunk(cfg.text_config.split_ngram_parts, 0)):
        sd[tk.replace(".weight", f".shard_{i}.weight")] = part.contiguous()
    keys = sorted(sd, key=lambda k: hash(k) % 1000)          # a scrambled, fixed assignment to files
    files = 7
    wm = {}
    for f in range(files):
        name = f"model-{f + 1:05d}-of-{files:05d}.safetensors"
        part = {k: sd[k] for k in keys[f::files]}
        save_file(part, f"{d}/{name}", metadata={"format": "pt"})
        wm.update({k: name for k in part})
    json.dump(dict(metadata={}, weight_map=wm), open(f"{d}/model.safetensors.index.json", "w"))
    return cfg


def load_check(d: str) -> dict:
    from safetensors import safe_open
    from transformers import AutoModelForImageTextToText
    keys = set()
    for f in os.listdir(d):
        if f.endswith(".safetensors"):
            with safe_open(f"{d}/{f}", "pt") as s:
                keys |= set(s.keys())
    parts = sorted(k for k in keys if ".ngram_embedding.shard_" in k)
    ref = AutoModelForImageTextToText.from_pretrained(d, dtype=torch.float32).eval()
    ours, info = T.load_model(d, 4, "cpu", nf4=False, shard_dir=d, dtype=torch.float32)
    W.ROUTING = "grouped"
    W._DeqLinear = T._Dense
    ours.eval()
    ids = torch.randint(2, 512, (1, 40), generator=torch.Generator().manual_seed(3))
    with torch.no_grad():
        a = ref(input_ids=ids, use_cache=False).logits
        b = ours(input_ids=ids, use_cache=False).logits
    ta = ref.model.language_model.layers[1].ple.ple_embedding.ngram_embedding.weight
    tb = ours.model.layers[1].ple.ple_embedding.ngram_embedding.weight
    return dict(parts=len(parts), vision_keys=sum(k.startswith("model.visual.") for k in keys),
                table_equal=torch.equal(ta, tb), shards=info["shards"], tensors=info["tensors"],
                logits_rel=float((a - b).norm() / a.norm()), top1_equal=bool((a.argmax(-1) == b.argmax(-1)).all()))


class A:                                                     # the training options a test sets
    def __init__(self, out, src, **kw):
        a = T.args(["train", "--out", out, "--src", src, "--shard-dir", src, "--device", "cpu", "--layers", "4",
                    "--experts-dtype", "bf16", "--accum", "2", "--ckpt-minutes", "0", "--no-eval", "--rank", "4",
                    "--alpha", "8"])
        a.__dict__.update(kw)
        self.__dict__.update(a.__dict__)


def rows(n=8, t=48, answer=12):
    g = torch.Generator().manual_seed(5)
    return [dict(qid=f"x{i}", task="statute", ids=torch.randint(2, 512, (t + i,), generator=g, dtype=torch.int32),
                 n_prompt=t + i - answer) for i in range(n)]


def fresh_model(d):
    m, _ = T.load_model(d, 4, "cpu", nf4=False, shard_dir=d, dtype=torch.float32)
    return m


def compile_check(d: str, tmp: str) -> dict:
    out = {}
    for mode in ("none", "residual", "layer"):
        g = f"{tmp}/g-{mode}.pt"
        a = A(f"{tmp}/c-{mode}", d, compile=mode, model=fresh_model(d), rows=rows(2), grads_out=g, stop_after_steps=1,
              fresh=True)
        T.train(a)
        out[mode] = torch.load(g)
    W.apply_compile("none")
    ref = out["none"]
    rep = {}
    for mode in ("residual", "layer"):
        gr = out[mode]["grads"]
        rep[mode] = dict(loss_diff=abs(out[mode]["loss"] - ref["loss"]), same_params=set(gr) == set(ref["grads"]),
                         max_rel=max(float((gr[k] - ref["grads"][k]).norm() / (ref["grads"][k].norm() + 1e-12))
                                     for k in ref["grads"]))
    rep["lora_grads"] = len(ref["grads"])
    return rep


def resume_check(d: str, tmp: str) -> dict:
    def adapter(out):
        from safetensors.torch import load_file
        return load_file(f"{out}/adapter/adapter_model.safetensors")

    def losses(out):
        return [json.loads(x)["loss"] for x in open(f"{out}/train_log.jsonl")]
    one = f"{tmp}/r-one"
    T.train(A(one, d, model=fresh_model(d), rows=rows(8), fresh=True))
    two = f"{tmp}/r-two"
    T.train(A(two, d, model=fresh_model(d), rows=rows(8), fresh=True, stop_after_steps=2))
    T.train(A(two, d, model=fresh_model(d), rows=rows(8)))       # a new model and optimizer: resumes from step 2
    a1, a2 = adapter(one), adapter(two)
    return dict(steps=json.load(open(f"{two}/summary.json"))["state"]["opt_step"], losses_one=losses(one),
                losses_two=losses(two), losses_equal=losses(one) == losses(two),
                adapter_equal=set(a1) == set(a2) and all(torch.equal(a1[k], a2[k]) for k in a1),
                checkpoints_kept=len(T.checkpoints(two)))


def disconnect_check(d: str, tmp: str) -> dict:
    """D-401: what a Colab disconnect leaves behind, and the resume that follows.

    cut      the newest checkpoint is cut short (never reached Drive whole): the resume falls back to the one before
             and ends with exactly the adapter of a run that never stopped
    latest   a usable adapter is written beside every checkpoint (adapter-latest, with its step)
    budget   the time box counts every session: a session that resumes after the budget is spent trains no further,
             saves the adapter and evaluates at once, and the cut schedule stays cut"""
    from safetensors.torch import load_file
    ref = f"{tmp}/d-ref"
    T.train(A(ref, d, model=fresh_model(d), rows=rows(8), fresh=True))
    cut = f"{tmp}/d-cut"
    T.train(A(cut, d, model=fresh_model(d), rows=rows(8), fresh=True, stop_after_steps=2))
    latest = json.load(open(f"{cut}/adapter-latest/step.json"))
    newest = T.checkpoints(cut)[-1]
    with open(newest, "r+b") as f:                           # a write cut short by the disconnect
        f.truncate(os.path.getsize(newest) // 3)
    T.train(A(cut, d, model=fresh_model(d), rows=rows(8)))
    a1, a2 = load_file(f"{ref}/adapter/adapter_model.safetensors"), load_file(f"{cut}/adapter/adapter_model.safetensors")

    spent = f"{tmp}/d-spent"
    T.T_START = time.time()
    T.train(A(spent, d, model=fresh_model(d), rows=rows(8), fresh=True, stop_after_steps=3, deadline_minutes=60,
              deadline_reserve_minutes=1))
    b = json.load(open(f"{spent}/budget.json"))
    b["sessions"][0]["start"] -= 3600                        # that session ran an hour: the budget is spent
    json.dump(b, open(f"{spent}/budget.json", "w"))
    T.T_START = time.time()                                  # a new session (a new process on Colab)
    T.train(A(spent, d, model=fresh_model(d), rows=rows(8), deadline_minutes=60, deadline_reserve_minutes=1))
    s = json.load(open(f"{spent}/summary.json"))["state"]
    return dict(fell_back=os.path.basename(newest), adapter_equal=set(a1) == set(a2) and
                all(torch.equal(a1[k], a2[k]) for k in a1), latest_step=latest["opt_step"],
                spent_steps=s["opt_step"], spent_cut=bool(s.get("deadline_cut")), spent_total=s["total_steps"],
                sessions=len(json.load(open(f"{spent}/budget.json"))["sessions"]),
                spent_adapter=os.path.exists(f"{spent}/adapter/adapter_model.safetensors"))



def batch_check(d: str, tmp: str) -> dict:
    """D-403: padded passes give one step's loss and gradients as one example at a time does (float32, dense experts).
    Six examples of six lengths and six prompt lengths, one optimizer step of all six; sort_chunk 6 keeps them in the
    one step, so only the passes differ."""
    out = {}
    for name, kw in (("one", {}), ("three", dict(batch_tokens=10**6, batch_max=3, sort_chunk=6)),
                     ("six", dict(batch_tokens=10**6, batch_max=6, sort_chunk=6))):
        g = f"{tmp}/b-{name}.pt"
        T.train(A(f"{tmp}/b-{name}", d, model=fresh_model(d), rows=rows(6), accum=6, stop_after_steps=1, fresh=True,
                  step_grads_out=g, **kw))
        out[name] = torch.load(g)
    ref = out["one"]
    rep = {}
    for name in ("three", "six"):
        gr = out[name]["grads"]
        rep[name] = dict(loss_diff=abs(out[name]["loss"] - ref["loss"]), same_params=set(gr) == set(ref["grads"]),
                         max_rel=max(float((gr[k] - ref["grads"][k]).norm() / (ref["grads"][k].norm() + 1e-12))
                                     for k in ref["grads"]))
    rs = rows(6)                                             # lengths 48..53 under a cap of 150 padded tokens:
    rep["plan"] = [[len(r["ids"]) for r in m] for m in T.micro_batches(rs, 150, 8)]   # 3 x 50, 2 x 52, then 53 alone
    rep["plan_ok"] = rep["plan"] == [[48, 49, 50], [51, 52], [53]] and \
        [[len(r["ids"]) for r in m] for m in T.micro_batches(rs, 10**6, 4)] == [[48, 49, 50, 51], [52, 53]]
    rep["lora_grads"] = len(ref["grads"])
    return rep

if __name__ == "__main__":
    tmp = tempfile.mkdtemp()
    try:
        d = f"{tmp}/ckpt"
        tiny_checkpoint(d)
        r = dict(load=load_check(d))
        r["compile"] = compile_check(d, tmp)
        r["resume"] = resume_check(d, tmp)
        r["disconnect"] = disconnect_check(d, tmp)
        r["batch"] = batch_check(d, tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    ok = (r["load"]["parts"] == 16 and r["load"]["table_equal"] and r["load"]["logits_rel"] < 1e-5
          and r["load"]["top1_equal"]
          and all(r["compile"][m]["same_params"] and r["compile"][m]["loss_diff"] < 1e-5 and r["compile"][m]["max_rel"] < 1e-4
                  for m in ("residual", "layer"))
          and r["resume"]["losses_equal"] and r["resume"]["adapter_equal"] and r["resume"]["steps"] == 4
          and r["disconnect"]["adapter_equal"] and r["disconnect"]["latest_step"] == 2
          and r["disconnect"]["spent_steps"] == 3 and r["disconnect"]["spent_cut"]
          and r["disconnect"]["spent_total"] == 3 and r["disconnect"]["sessions"] == 2
          and r["disconnect"]["spent_adapter"]
          and all(r["batch"][m]["same_params"] and r["batch"][m]["loss_diff"] < 1e-5 and r["batch"][m]["max_rel"] < 1e-4
                  for m in ("three", "six"))
          and r["batch"]["plan_ok"])
    r["ok"] = ok
    print(json.dumps(r, default=str))
    sys.exit(0 if ok else 1)
