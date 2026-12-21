"""The courtroom adapter's second phase on Modal (D-403): the same trainer (tools/kaggle/qwen4_train.py) and pinned
packages as the Colab run (D-402), on a private Modal Volume in place of Google Drive.

  bench   load the model once; check that padded passes give the loss and LoRA gradients of one example at a time on
          the real model and kernels (from the phase-1 adapter, so every LoRA weight has a gradient); time a pass of
          B examples of median length for B = 1, 2, 4, 8, 12, 16 (stops at the first out-of-memory); writes
          /vol/bench/<gpu>.json
  train   qwen4_train.py train from the phase-1 adapter (--init-adapter) over DATA, batched (--batch-tokens), resumable
          from the Volume; the time box counts every session, so a preemption cannot overrun it; the Volume is committed
          every 2 minutes

Volume `nizam-court` (private to the workspace):
  /data/p2/{train,heldout}.jsonl   the 2,273 examples phase 1 did not reach, the held-out 68
  /adapter-court-1/                the phase-1 adapter (adapter_config.json, adapter_model.safetensors)
  /runs/<name>/                    checkpoints, logs, adapter, summary
  /bench/<gpu>.json

  modal run --detach tools/modal/court_train_modal.py --what bench --gpu A100-80GB
  modal run --detach tools/modal/court_train_modal.py --what train --gpu A100-80GB --batch-tokens 12288 \
      --batch-max 8 --accum 8 --deadline-minutes 240

Prices (the account's, `modal billing rates`, 21 Dec 2026): A100 40 GB $2.19/h, A100 80 GB $2.69/h, CPU $0.0473 a
physical core an hour, memory $0.008 a GiB an hour (billed on the larger of the request and the use); no region is
set, so no region multiplier.
"""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import threading
import time

import modal

KAGGLE = pathlib.Path(__file__).resolve().parents[1] / "kaggle"
CPU, MEMORY_MIB = 4, 64 * 1024                               # the run's host peak was 47 GiB (D-402)
GPU_PER_HOUR = {"A100-40GB": 2.19, "A100-80GB": 2.69}         # the account's rates, 21 Dec 2026
CPU_PER_CORE_HOUR, MEMORY_PER_GIB_HOUR = 0.0473, 0.008

app = modal.App("nizam-court-train")
vol = modal.Volume.from_name("nizam-court", create_if_missing=True)
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("torch==2.15.0", "transformers==5.26.0", "peft==0.22.0", "bitsandbytes==0.50.2", "accelerate",
                 "flash-linear-attention==0.6.1", "tiktoken", "safetensors", "huggingface_hub>=0.25", "sentencepiece",
                 "jinja2>=3.1.6")
    .add_local_file(KAGGLE / "qwen4_train.py", "/root/code/qwen4_train.py")
    .add_local_file(KAGGLE / "qwen4_probe_worker.py", "/root/code/qwen4_probe_worker.py")
)
CODE, SRC = "/root/code", "/root/q4src"


def _committer(stop: threading.Event, every: float = 120.0):
    while not stop.wait(every):
        try:
            vol.commit()
        except Exception as e:                               # noqa: BLE001 - a commit retried at the next tick
            print("volume commit failed:", e, flush=True)


@app.function(image=image, gpu="A100-80GB", cpu=CPU, memory=MEMORY_MIB, volumes={"/vol": vol}, timeout=45 * 60,
              scaledown_window=2, max_containers=1)
def bench(gpu_name: str = "A100-80GB", sizes: str = "1,2,4,8,12,16") -> dict:
    import statistics

    import torch
    sys.path.insert(0, CODE)
    import qwen4_probe_worker as W
    import qwen4_train as T
    t0 = time.time()
    a = T.args(["train", "--data", "/vol/data/p2", "--out", "/vol/runs/bench", "--src", SRC,
                "--init-adapter", "/vol/adapter-court-1"])
    os.makedirs(a.out, exist_ok=True)
    rows = T.tokenized(a.data, a.out, a.src, "train.jsonl")
    model, info = T.load_model(a.src, a.layers, a.device, nf4=a.nf4, shard_dir=a.shard_dir, dtype=a.torch_dtype)
    model, pinfo = T.prepare(model, a)
    info.update(pinfo, **T.init_adapter(model, a.init_adapter, a.rank, a.alpha))
    model.train()
    W.CKPT["gpu_budget"] = int(24 * 2**30)
    params = [p for p in model.parameters() if p.requires_grad]
    med = statistics.median(len(r["ids"]) for r in rows)
    near = sorted(rows, key=lambda r: abs(len(r["ids"]) - med))
    rep = dict(gpu=gpu_name, gpu_name=torch.cuda.get_device_name(0), load_seconds=round(time.time() - t0, 1),
               median_tokens=med, torch=str(torch.__version__), info={k: v for k, v in info.items() if k != "preflight"})

    def grads():
        g = {n: p.grad.detach().float().clone() for n, p in model.named_parameters() if p.grad is not None}
        for p in params:
            p.grad = None
        return g

    # 1. the same four examples, one at a time and in one padded pass (their lengths differ, so padding is real)
    four = sorted(near[:4], key=lambda r: len(r["ids"]))
    one = 0.0
    for r in four:
        loss = T.reply_loss(model, r["ids"], r["n_prompt"], a.device)
        (loss / 4).backward()
        one += float(loss) / 4
    g1 = grads()
    losses = T.batch_reply_loss(model, four, a.device)
    (losses.sum() / 4).backward()
    g2 = grads()
    cos = min(float(torch.nn.functional.cosine_similarity(g1[k].flatten(), g2[k].flatten(), dim=0)) for k in g1
              if g1[k].norm() > 0)
    rel = max(float((g1[k] - g2[k]).norm() / (g1[k].norm() + 1e-12)) for k in g1)
    rep["equivalence"] = dict(lengths=[len(r["ids"]) for r in four], loss_one=one, loss_batch=float(losses.sum()) / 4,
                              loss_rel=abs(one - float(losses.sum()) / 4) / one, grads=len(g1), same_params=set(g1) == set(g2),
                              min_cosine=cos, max_rel=rel)
    print("equivalence", json.dumps(rep["equivalence"]), flush=True)

    # 2. a pass of B examples near the median length: compiled once (first pass), then timed twice
    rep["sizes"] = []
    for b in [int(x) for x in sizes.split(",")]:
        g = near[:b]
        try:
            for k in range(3):
                W.CKPT.update(used=0, gpu_bytes=0, host_bytes=0)
                torch.cuda.reset_peak_memory_stats()
                torch.cuda.synchronize()
                t = time.time()
                T.batch_reply_loss(model, g, a.device).sum().backward()
                torch.cuda.synchronize()
                sec = time.time() - t
                grads()
                if k == 0:
                    first = sec
            row = dict(batch=b, padded_tokens=T.padded_tokens(g), first_seconds=round(first, 1),
                       seconds=round(sec, 2), seconds_per_example=round(sec / b, 2),
                       peak_gib=round(torch.cuda.max_memory_allocated() / 2**30, 2))
        except torch.OutOfMemoryError as e:
            row = dict(batch=b, padded_tokens=T.padded_tokens(g), oom=str(e)[:200])
            grads()
            torch.cuda.empty_cache()
        print("size", json.dumps(row), flush=True)
        rep["sizes"].append(row)
        if "oom" in row:
            break
    rep["total_seconds"] = round(time.time() - t0, 1)
    os.makedirs("/vol/bench", exist_ok=True)
    json.dump(rep, open(f"/vol/bench/{gpu_name}.json", "w"), indent=1)
    vol.commit()
    return rep


@app.function(image=image, gpu="A100-80GB", cpu=CPU, memory=MEMORY_MIB, volumes={"/vol": vol}, timeout=30 * 60,
              scaledown_window=2, max_containers=1)
def equiv(gpu_name: str = "A100-80GB") -> dict:
    """D-403: is a padded pass the same training signal as one example at a time, on the GPU? The GPU's kernels sum in
    an order that depends on the shape, so bf16 gradients differ a little between any two shapes. The noise floor is
    one at a time run twice; a padded pass is right if it differs from one at a time no more than that floor does.
    Two sets: four of like length, and four of clearly different lengths (real padding)."""
    import statistics

    import torch
    sys.path.insert(0, CODE)
    import qwen4_probe_worker as W
    import qwen4_train as T
    a = T.args(["train", "--data", "/vol/data/p2", "--out", "/vol/runs/bench", "--src", SRC,
                "--init-adapter", "/vol/adapter-court-1"])
    rows = T.tokenized(a.data, a.out, a.src, "train.jsonl")
    model, _ = T.load_model(a.src, a.layers, a.device, nf4=a.nf4, shard_dir=a.shard_dir, dtype=a.torch_dtype)
    model, _ = T.prepare(model, a)
    T.init_adapter(model, a.init_adapter, a.rank, a.alpha)
    model.train()
    W.CKPT["gpu_budget"] = int(24 * 2**30)
    params = [p for p in model.parameters() if p.requires_grad]

    def grads():
        g = {n: p.grad.detach().float().clone() for n, p in model.named_parameters() if p.grad is not None}
        for p in params:
            p.grad = None
        return g

    def one_at_a_time(rs):
        loss = 0.0
        for r in rs:
            x = T.reply_loss(model, r["ids"], r["n_prompt"], a.device)
            (x / len(rs)).backward()
            loss += float(x) / len(rs)
        return loss, grads()

    def batched(rs):
        x = T.batch_reply_loss(model, rs, a.device)
        (x.sum() / len(rs)).backward()
        return float(x.sum()) / len(rs), grads()

    def compare(g1, g2):
        keys = sorted(g1)
        v1, v2 = torch.cat([g1[k].flatten() for k in keys]), torch.cat([g2[k].flatten() for k in keys])
        total = float(v1.norm())
        per = []
        for k in keys:
            n1 = float(g1[k].norm())
            cos = float(torch.nn.functional.cosine_similarity(g1[k].flatten(), g2[k].flatten(), dim=0)) if n1 else 1.0
            per.append(dict(name=k, cos=cos, rel=float((g1[k] - g2[k]).norm()) / (n1 + 1e-12), share=n1 / total))
        worst = sorted(per, key=lambda d: d["cos"])[:6]
        return dict(global_cos=float(torch.nn.functional.cosine_similarity(v1, v2, dim=0)),
                    global_rel=float((v1 - v2).norm()) / total,
                    below_099=sum(d["cos"] < 0.99 for d in per), below_090=sum(d["cos"] < 0.90 for d in per),
                    share_below_099=sum(d["share"] ** 2 for d in per if d["cos"] < 0.99) ** 0.5,
                    median_cos=statistics.median(d["cos"] for d in per), worst=worst)

    med = statistics.median(len(r["ids"]) for r in rows)
    like = sorted(sorted(rows, key=lambda r: abs(len(r["ids"]) - med))[:4], key=lambda r: len(r["ids"]))
    spread = [min(rows, key=lambda r: abs(len(r["ids"]) - t)) for t in (700, 900, 1100, 1300)]
    rep = dict(gpu=gpu_name)
    for name, rs in (("like_lengths", like), ("different_lengths", spread)):
        l1, g1 = one_at_a_time(rs)
        l2, g2 = one_at_a_time(rs)
        l3, g3 = batched(rs)
        rep[name] = dict(lengths=[len(r["ids"]) for r in rs], loss_one=l1, loss_one_again=l2, loss_batch=l3,
                         noise_floor=compare(g1, g2), batch_vs_one=compare(g1, g3))
        print(name, json.dumps(rep[name]), flush=True)
    os.makedirs("/vol/bench", exist_ok=True)
    json.dump(rep, open(f"/vol/bench/equiv-{gpu_name}.json", "w"), indent=1)
    vol.commit()
    return rep


@app.function(image=image, gpu="A100-80GB", cpu=CPU, memory=MEMORY_MIB, volumes={"/vol": vol}, timeout=40 * 60,
              scaledown_window=2, max_containers=1)
def diag(gpu_name: str = "A100-80GB") -> dict:
    """D-403: equiv found padded passes off on the GPU (global cosine 0.89 against a floor of 0.9999) while the CPU
    check matched exactly. One load; two examples of different length; each test compares LoRA gradients with one
    example at a time, overall and layer by layer (the backward runs from the top layer down, so the first layer that
    disagrees names the part at fault). Tests: the same example twice in one pass; one example padded; then the GPU-only
    parts switched off one after another (compile, fla's DeltaNet kernels, the host checkpoint, the blocked sparse
    attention). Every test is written to /vol/bench/diag-<gpu>.json as it finishes."""
    import functools
    import inspect
    import re
    import statistics
    import traceback

    import torch
    import torch.nn.functional as F
    sys.path.insert(0, CODE)
    import qwen4_probe_worker as W
    import qwen4_train as T
    from transformers.models.qwen4_moe import modeling_qwen4_moe as mq
    a = T.args(["train", "--data", "/vol/data/p2", "--out", "/vol/runs/bench", "--src", SRC,
                "--init-adapter", "/vol/adapter-court-1"])
    rows = T.tokenized(a.data, a.out, a.src, "train.jsonl")
    model, _ = T.load_model(a.src, a.layers, a.device, nf4=a.nf4, shard_dir=a.shard_dir, dtype=a.torch_dtype)
    model, pinfo = T.prepare(model, a)
    T.init_adapter(model, a.init_adapter, a.rank, a.alpha)
    model.train()
    W.CKPT["gpu_budget"] = int(a.ckpt_gpu_gib * 2**30)        # as trained (24 GiB of layer inputs on the GPU)
    params = [p for p in model.parameters() if p.requires_grad]
    r1 = min(rows, key=lambda r: abs(len(r["ids"]) - 900))
    r2 = min(rows, key=lambda r: abs(len(r["ids"]) - 1100))
    rep = dict(gpu=gpu_name, prepare=pinfo, lengths=[len(r1["ids"]), len(r2["ids"])],
               n_prompt=[r1["n_prompt"], r2["n_prompt"]], tests={})

    def grads():
        g = {n: p.grad.detach().float().clone() for n, p in model.named_parameters() if p.grad is not None}
        for p in params:
            p.grad = None
        W.CKPT.update(used=0)
        return g

    def single(rs):
        ls = []
        for r in rs:
            x = T.reply_loss(model, r["ids"], r["n_prompt"], a.device)
            (x / len(rs)).backward()
            ls.append(float(x))
        return ls, grads()

    def batched(rs):
        x = T.batch_reply_loss(model, rs, a.device)
        (x.sum() / len(rs)).backward()
        return [float(v) for v in x], grads()

    def padded(r, extra):
        ids = torch.cat([r["ids"].long(), torch.full((extra,), T.PAD_ID, dtype=torch.long)])
        x = ids.to(a.device).unsqueeze(0)
        p, m, n = r["n_prompt"], len(r["ids"]), len(ids)
        out = model(input_ids=x, logits_to_keep=n - (p - 1), use_cache=False)
        loss = F.cross_entropy(out.logits[0, 0:m - p, :].float(), x[0, p:m])
        loss.backward()
        return [float(loss)], grads()

    def cos(u, v):
        return float(F.cosine_similarity(u, v, dim=0)) if float(u.norm()) else 1.0

    def compare(g1, g2):
        keys = sorted(g1)
        v1, v2 = torch.cat([g1[k].flatten() for k in keys]), torch.cat([g2[k].flatten() for k in keys])
        layers = {}
        for k in keys:
            m = re.search(r"layers\.(\d+)\.", k)
            layers.setdefault(int(m.group(1)) if m else -1, []).append(k)
        per_layer = {}
        for i in sorted(layers):
            a1 = torch.cat([g1[k].flatten() for k in layers[i]])
            a2 = torch.cat([g2[k].flatten() for k in layers[i]])
            per_layer[i] = round(cos(a1, a2), 5)
        per = sorted(((cos(g1[k].flatten(), g2[k].flatten()), k) for k in keys))
        return dict(global_cos=round(cos(v1, v2), 6), global_rel=round(float((v1 - v2).norm() / v1.norm()), 5),
                    same_params=set(g1) == set(g2), below_099=sum(c < 0.99 for c, _ in per),
                    median_cos=round(statistics.median(c for c, _ in per), 5),
                    per_layer=per_layer, worst=[(round(c, 4), k.split("base_model.model.")[-1]) for c, k in per[:5]])

    def record(name, fn):
        t = time.time()
        try:
            res = fn()
        except Exception as e:                                # noqa: BLE001 - one test failing leaves the others
            res = dict(error=f"{type(e).__name__}: {e}", trace=traceback.format_exc()[-1500:])
            for p in params:
                p.grad = None
        res["seconds"] = round(time.time() - t, 1)
        rep["tests"][name] = res
        print(name, json.dumps(res), flush=True)
        os.makedirs("/vol/bench", exist_ok=True)
        json.dump(rep, open(f"/vol/bench/diag-{gpu_name}.json", "w"), indent=1)
        vol.commit()

    def suite(tag, full):
        def run():
            ls1, g1 = single([r1, r2])
            ls3, g3 = batched([r1, r2])
            out = dict(loss_one=ls1, loss_batch=ls3, batch_vs_one=compare(g1, g3))
            if full:
                ls2, g2 = single([r1, r2])
                ls4, g4 = batched([r1, r2])
                out.update(loss_one_again=ls2, loss_batch_again=ls4, floor_one=compare(g1, g2),
                           floor_batch=compare(g3, g4))
                lsa, ga = single([r1])
                lsd, gd = batched([r1, r1])
                out.update(dup_loss=[lsa, lsd], dup_vs_one=compare(ga, gd))
                lsp, gp = padded(r1, 200)
                out.update(pad_loss=[lsa, lsp], pad_vs_one=compare(ga, gp))
            return out
        record(tag, run)

    # 0. as trained: compile residual, fla, host checkpoint, blocked sparse attention
    suite("0_as_trained", True)
    # 1. eager
    W.apply_compile("none")
    suite("1_eager", False)
    # 2. eager, DeltaNet on the torch reference instead of fla's kernels
    fla_chunk = mq.torch_chunk_gated_delta_rule
    mq.torch_chunk_gated_delta_rule = inspect.unwrap(fla_chunk)
    rep["torch_chunk"] = f"{mq.torch_chunk_gated_delta_rule.__module__}.{mq.torch_chunk_gated_delta_rule.__name__}" \
                         f" unwrapped={mq.torch_chunk_gated_delta_rule is not fla_chunk}"
    suite("2_eager_torch_deltanet", False)
    # 3. and torch's own checkpoint in place of the host checkpoint
    from transformers.modeling_layers import GradientCheckpointingLayer
    for m in model.modules():
        if isinstance(m, GradientCheckpointingLayer) and getattr(m, "gradient_checkpointing", False):
            m._gradient_checkpointing_func = functools.partial(torch.utils.checkpoint.checkpoint, use_reentrant=False)
    suite("3_plus_torch_checkpoint", False)
    # 4. and transformers' own sparse attention
    W.qsa_blocks(False)
    W.set_attn(model, "sdpa")
    suite("4_plus_dense_qsa_sdpa", False)
    # 5. fla back on, everything else as in 4 (is fla alone enough to break it?)
    mq.torch_chunk_gated_delta_rule = fla_chunk
    suite("5_fla_only", False)
    return rep


@app.function(image=image, gpu="A100-80GB", cpu=CPU, memory=MEMORY_MIB, volumes={"/vol": vol}, timeout=40 * 60,
              scaledown_window=2, max_containers=1)
def numerics(gpu_name: str = "A100-80GB") -> dict:
    """D-403, after diag: one example padded on its own moved its gradients as far as batching did (cosine 0.91), with
    no layer where they break, only a steady drift from the top layer down. Is that the GPU's bf16 arithmetic (whose
    rounding depends on the shape) flipping the experts some tokens are routed to, or does something read later
    positions? For one example, each variant against the compiled pass of it alone: the gradient cosine; per layer, the
    share of its tokens routed to a different set of experts; and the outputs (KL over the answer, and the largest
    change in the first 16 positions, which see only 16 tokens). Variants: the same pass again; eager (no compile:
    the same arithmetic in another order, a floor for 'equally right'); padded by 64 and 200; twice in one pass; beside a
    longer example; and eager with the torch DeltaNet in place of fla's kernels, alone and padded."""
    import torch
    import torch.nn.functional as F
    sys.path.insert(0, CODE)
    import qwen4_probe_worker as W
    import qwen4_train as T
    import transformers.integrations.hub_kernels as hk
    a = T.args(["train", "--data", "/vol/data/p2", "--out", "/vol/runs/bench", "--src", SRC,
                "--init-adapter", "/vol/adapter-court-1"])
    rows = T.tokenized(a.data, a.out, a.src, "train.jsonl")
    model, _ = T.load_model(a.src, a.layers, a.device, nf4=a.nf4, shard_dir=a.shard_dir, dtype=a.torch_dtype)
    model, _ = T.prepare(model, a)
    T.init_adapter(model, a.init_adapter, a.rank, a.alpha)
    model.train()
    W.CKPT["gpu_budget"] = int(a.ckpt_gpu_gib * 2**30)
    params = [p for p in model.parameters() if p.requires_grad]
    r1 = min(rows, key=lambda r: abs(len(r["ids"]) - 900))
    r2 = min(rows, key=lambda r: abs(len(r["ids"]) - 1100))
    p1, m1 = r1["n_prompt"], len(r1["ids"])
    experts = [m for m in model.modules() if isinstance(m, W.NF4Experts)]
    rec = {"on": False, "idx": []}
    for e in experts:
        e.register_forward_pre_hook(lambda mod, args: rec["idx"].append(args[1].detach().to("cpu"))
                                    if rec["on"] else None)
    rep = dict(gpu=gpu_name, length=m1, n_prompt=p1, experts_hooked=len(experts), variants={})

    def ids_for(kind):
        """the batch for a variant: rows of token ids (right-padded), and r1's row"""
        base = r1["ids"].long()
        if kind.startswith("pad"):
            extra = int(kind[3:])
            return [torch.cat([base, torch.full((extra,), T.PAD_ID, dtype=torch.long)])], 0
        if kind == "dup":
            return [base, base], 0
        if kind == "beside":
            n = max(m1, len(r2["ids"]))
            rows_ = [base, r2["ids"].long()]
            return [torch.cat([x, torch.full((n - len(x),), T.PAD_ID, dtype=torch.long)]) for x in rows_], 0
        return [base], 0

    def run(kind):
        xs, row = ids_for(kind)
        x = torch.stack(xs).to(a.device)
        n = x.shape[1]
        # outputs and routing, forward only
        rec["on"], rec["idx"] = True, []
        with torch.no_grad():
            full = model(input_ids=x, use_cache=False).logits[row]
            span = torch.cat([full[:16], full[p1 - 1:m1 - 1]])       # the first 16 positions, then the answer's
            lp = F.log_softmax(span.float(), dim=-1).cpu()
            del full, span
        rec["on"] = False
        routes = [i.view(x.shape[0], n, -1)[row, :m1].sort(dim=-1).values for i in rec["idx"]]
        # r1's loss and gradient (its rows only; the other example's loss is not in it)
        keep = n - (p1 - 1)
        out = model(input_ids=x, logits_to_keep=keep, use_cache=False)
        loss = F.cross_entropy(out.logits[row, 0:m1 - p1, :].float(), x[row, p1:m1])
        loss.backward()
        g = {k: p.grad.detach().float().clone() for k, p in model.named_parameters() if p.grad is not None}
        for p in params:
            p.grad = None
        W.CKPT.update(used=0)
        return dict(loss=float(loss), lp=lp, routes=routes, g=g)

    def cos(u, v):
        return float(F.cosine_similarity(u, v, dim=0)) if float(u.norm()) else 1.0

    def against(ref, v):
        keys = sorted(ref["g"])
        g1 = torch.cat([ref["g"][k].flatten() for k in keys])
        g2 = torch.cat([v["g"][k].flatten() for k in keys])
        flips = [round(float((ra != rb).any(dim=-1).float().mean()), 4) for ra, rb in zip(ref["routes"], v["routes"])]
        kl = (ref["lp"].exp() * (ref["lp"] - v["lp"])).sum(-1)               # per kept position
        first = (ref["lp"][:16] - v["lp"][:16]).abs().amax().item()
        return dict(loss=v["loss"], loss_ref=ref["loss"], grad_cos=round(cos(g1, g2), 5),
                    grad_rel=round(float((g1 - g2).norm() / g1.norm()), 4),
                    routing_flip_mean=round(sum(flips) / len(flips), 4) if flips else None,
                    routing_flip_by_layer=flips, kl_answer_mean=float(kl[16:].mean()),
                    kl_first16_max=float(kl[:16].max()), max_abs_logprob_first16=first)

    def save():
        os.makedirs("/vol/bench", exist_ok=True)
        json.dump(rep, open(f"/vol/bench/numerics-{gpu_name}.json", "w"), indent=1)
        vol.commit()

    def variant(name, ref, kind):
        t = time.time()
        try:
            res = against(ref, run(kind))
        except Exception as e:                                # noqa: BLE001
            import traceback
            res = dict(error=f"{type(e).__name__}: {e}", trace=traceback.format_exc()[-1500:])
            for p in params:
                p.grad = None
        res["seconds"] = round(time.time() - t, 1)
        rep["variants"][name] = res
        print(name, json.dumps({k: v for k, v in res.items() if k != "routing_flip_by_layer"}),
              "flips", res.get("routing_flip_by_layer"), flush=True)
        save()

    ref = run("single")                                        # compiled, alone: the reference
    rep["ref_loss"] = ref["loss"]
    variant("again", ref, "single")
    variant("pad64", ref, "pad64")
    variant("pad200", ref, "pad200")
    variant("dup", ref, "dup")
    variant("beside_longer", ref, "beside")
    W.apply_compile("none")
    variant("eager", ref, "single")
    eager = run("single")
    variant("eager_pad200_vs_eager", eager, "pad200")
    calls = {"n": 0}

    def exporting():
        calls["n"] += 1
        return True
    hk.is_torchdynamo_exporting = exporting                  # every hub/fla wrapper takes its torch path
    variant("eager_torchdelta", ref, "single")
    tdelta = run("single")
    variant("eager_torchdelta_pad200_vs_itself", tdelta, "pad200")
    variant("eager_torchdelta_dup_vs_itself", tdelta, "dup")
    rep["torch_path_calls"] = calls["n"]
    save()
    return {k: v for k, v in rep.items()}


@app.function(image=image, gpu="A100-80GB", cpu=CPU, memory=MEMORY_MIB, volumes={"/vol": vol}, timeout=24 * 3600,
              scaledown_window=2, max_containers=1)
def train(name: str, flags: list[str], gpu_name: str = "A100-80GB") -> dict:
    out = f"/vol/runs/{name}"
    os.makedirs(out, exist_ok=True)
    # what court_status.py needs to say how far the run is and what it has cost (one line a session)
    with open(f"{out}/sessions.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(dict(start=time.time(), gpu=gpu_name, gpu_per_hour=GPU_PER_HOUR[gpu_name], cpu=CPU,
                                memory_gib=MEMORY_MIB // 1024, flags=flags)) + "\n")
    vol.commit()
    stop = threading.Event()
    threading.Thread(target=_committer, args=(stop,), daemon=True).start()
    cmd = [sys.executable, f"{CODE}/qwen4_train.py", "train", "--data", "/vol/data/p2", "--out", out, "--src", SRC,
           "--init-adapter", "/vol/adapter-court-1", *flags]
    print(" ".join(cmd), flush=True)
    with open(f"{out}/console.log", "a", encoding="utf-8") as log:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        for line in p.stdout:
            print(line, end="", flush=True)
            log.write(line)
            log.flush()
        rc = p.wait()
    stop.set()
    vol.commit()
    summary = json.load(open(f"{out}/summary.json")) if os.path.exists(f"{out}/summary.json") else None
    return dict(rc=rc, heldout=(summary or {}).get("heldout"), state=(summary or {}).get("state"))


@app.local_entrypoint()
def main(what: str = "bench", gpu: str = "A100-80GB", name: str = "court-2p", batch_tokens: int = 12288,
         batch_max: int = 8, accum: int = 8, deadline_minutes: int = 240, ckpt_gpu_gib: int = 24,
         sizes: str = "1,2,4,8,12,16"):
    if what == "bench":
        print(json.dumps(bench.with_options(gpu=gpu).remote(gpu, sizes), indent=1))
    elif what == "numerics":
        print(json.dumps(numerics.with_options(gpu=gpu).remote(gpu), indent=1, default=str))
    elif what == "diag":
        print(json.dumps(diag.with_options(gpu=gpu).remote(gpu), indent=1))
    elif what == "equiv":
        print(json.dumps(equiv.with_options(gpu=gpu).remote(gpu), indent=1))
    elif what == "train":
        flags = ["--compile", "residual", "--ckpt-gpu-gib", str(ckpt_gpu_gib), "--ckpt-minutes", "10", "--keep", "3",
                 "--accum", str(accum), "--batch-tokens", str(batch_tokens), "--batch-max", str(batch_max),
                 "--deadline-minutes", str(deadline_minutes), "--deadline-reserve-minutes", "10"]
        fn = train.with_options(gpu=gpu, timeout=(deadline_minutes + 25) * 60)
        print(json.dumps(fn.remote(name, flags, gpu), indent=1, default=str))
    else:
        raise SystemExit(f"what: bench or train, not {what!r}")
