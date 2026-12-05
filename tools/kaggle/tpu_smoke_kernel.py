# SUPERSEDED (D-278, owner 6 Dec 2026): the writer is Qwen4-35B-A3B for everything. This tool trained, smoke-tested or served
# Qwen3.8-27B and is kept as the record of the runs that used it. The Qwen4 path: docs/FINETUNE-QWEN4.md, tools/kaggle/qwen4_probe_*.py,
# tools/kaggle/gen_smoke_kernel.py (its default writer is Qwen4).
# Kaggle TPU v5e-8 kernel (D-208): can Qwen3.8-27B be LoRA-trained on Kaggle's free TPU?
# Pushed by `tools/kaggle/kg.sh tpupush NAME DATASET tpu_smoke_kernel.py`; DATASET holds train_examples.jsonl
# (tools/kaggle/tpu_smoke_export.py: the smoke run's 8 replies that passed every production check, real prompts).
#
# The T4s failed (D-206): no bf16 (NaN) and too little memory. The TPU has bf16 and 8 x 16 GB, so:
#   1. environment: torch / torch_xla versions, TPU devices, host RAM, disk;
#   2. load Qwen/Qwen3.8-27B (pinned) in bf16 on the host, no 4-bit (bitsandbytes is CUDA-only; not needed here);
#   3. LoRA r=16 on the language model's linear layers, Gated DeltaNet projections included (the DeltaNet layers run
#      transformers' plain-PyTorch fallback: flash-linear-attention's Triton kernels are GPU-only);
#   4. move to the TPU one parameter at a time, each sharded over the 8 chips along its first divisible dimension
#      (SPMD, FSDP-style); the batch of 8 examples is sharded one per chip;
#   5. every example exactly SEQ tokens (the prompt trimmed in the middle of its evidence, the verified reply kept
#      whole at the end): no padding; loss on the reply tokens only, logits kept for the reply window alone;
#   6. loss before, 10 AdamW steps, loss after: the first step's seconds (XLA compile) apart from the rest;
#      per-chip memory. Finite and falling loss = the TPU can train this model.
import glob
import json
import os
import subprocess
import time
import traceback

os.environ.setdefault("PJRT_DEVICE", "TPU")
OUT = "/kaggle/working/out"
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, "run.log"), "a")
MODEL, REV = "Qwen/Qwen3.8-27B", "37561816e66b5b9153b1b64c10968c18c1e6f4a0"
SEQ, KEEP = 4096, 1280          # tokens per example; the reply window the loss reads (replies were 453-1,139 tokens)
STEPS = 10
# tpusmoke2 (2 Dec) failed in the FIRST forward at SEQ 4096: one chip had 2.82 GB free and the DeltaNet fallback's
# solve_triangular program wanted 3.52 GB. tpusmoke3 measures the ceiling instead of guessing it: per-chip memory after
# the weights are placed, then each length in turn (eval loss, then STEPS_LADDER training steps), stopping at the first
# that does not fit. Training data are only real when a length the plan needs (8,192) fits, or the plan changes.
LADDER = [int(x) for x in os.environ.get("NZ_TPU_SEQS", "1024,2048,4096").split(",")]
STEPS_LADDER = 3
res = {"stages": {}, "seq": SEQ, "keep": KEEP, "ladder": LADDER}


def say(*a):
    m = time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a)
    print(m, flush=True)
    LOG.write(m + "\n")
    LOG.flush()


def save():
    json.dump(res, open(os.path.join(OUT, "results.json"), "w"), ensure_ascii=False, indent=1, default=str)


def stage(name, fn):
    t = time.time()
    try:
        out = fn()
        res["stages"][name] = dict(ok=True, seconds=round(time.time() - t, 1))
        save()
        return out
    except Exception as e:                                         # noqa: BLE001
        res["stages"][name] = dict(ok=False, seconds=round(time.time() - t, 1), error=repr(e)[:1500],
                                   trace=traceback.format_exc()[-5000:])
        say("FAILED", name, repr(e)[:400])
        save()
        raise


def env():
    import shutil
    info = {}
    try:
        import psutil
        info["host_ram_gib"] = round(psutil.virtual_memory().total / 2**30, 1)
    except Exception:                                              # noqa: BLE001
        info["host_ram_gib"] = None
    info["disk_free_gib"] = {p: round(shutil.disk_usage(p).free / 2**30, 1) for p in ("/kaggle/tmp", "/kaggle/working",
                                                                                     "/") if os.path.exists(p)}
    r = subprocess.run("pip list 2>/dev/null | grep -i -E '^(torch|torch[-_]xla|jax|libtpu|transformers|peft) '",
                       shell=True, capture_output=True, text=True)
    info["preinstalled"] = r.stdout.strip().splitlines()
    res["env"] = info
    say("env", info)


def install():
    r = subprocess.run("pip install -q -U 'transformers>=5.17' 'peft>=0.21' accelerate 'huggingface_hub>=0.25' "
                       "2>&1 | tail -n 3", shell=True, capture_output=True, text=True)
    say(r.stdout[-600:])
    try:
        import torch_xla  # noqa: F401
    except ImportError:
        import torch
        v = torch.__version__.split("+")[0]
        r = subprocess.run(f"pip install -q 'torch_xla[tpu]=={v}' -f https://storage.googleapis.com/libtpu-releases/"
                           f"index.html 2>&1 | tail -n 3", shell=True, capture_output=True, text=True)
        say("torch_xla install:", r.stdout[-600:])
    import importlib.metadata as md
    res["versions"] = {}
    for p in ("torch", "torch_xla", "transformers", "peft", "accelerate", "libtpu", "libtpu-nightly"):
        try:
            res["versions"][p] = md.version(p)
        except md.PackageNotFoundError:
            pass


def devices():
    import torch_xla.runtime as xr
    xr.use_spmd()
    n = xr.global_runtime_device_count()
    res["tpu_devices"] = n
    say("TPU devices", n)
    return n


def load():
    import torch
    import transformers
    from peft import LoraConfig, get_peft_model
    from transformers import AutoTokenizer
    cache = "/kaggle/tmp/hf" if os.path.exists("/kaggle/tmp") else "/root/hf"
    tok = AutoTokenizer.from_pretrained(MODEL, revision=REV, cache_dir=cache)
    model = None
    for cls in (transformers.AutoModelForCausalLM, getattr(transformers, "AutoModelForImageTextToText", None)):
        if cls is None:
            continue
        try:
            model = cls.from_pretrained(MODEL, revision=REV, cache_dir=cache, torch_dtype=torch.bfloat16,
                                        low_cpu_mem_usage=True)
            break
        except Exception as e:                                     # noqa: BLE001
            res.setdefault("load_attempts", []).append(f"{cls.__name__}: {repr(e)[:400]}")
    if model is None:
        raise RuntimeError("no model class loaded the checkpoint")
    res["model_class"] = type(model).__name__
    res["delta_net_backend"] = sorted({type(m).__name__ for m in model.modules() if "Delta" in type(m).__name__ or
                                       "Linear" in type(m).__name__ and "Attention" in type(m).__name__})
    names = sorted({n.split(".")[-1] for n, m in model.named_modules()
                    if isinstance(m, torch.nn.Linear) and not any(v in n for v in ("visual", "vision", "lm_head"))})
    res["lora_targets"] = names
    model.gradient_checkpointing_enable()
    model.enable_input_require_grads()
    model = get_peft_model(model, LoraConfig(r=16, lora_alpha=16, lora_dropout=0.0, target_modules=names,
                                             task_type="CAUSAL_LM"))
    res["trainable_params"] = sum(p.numel() for p in model.parameters() if p.requires_grad)
    res["total_params"] = sum(p.numel() for p in model.parameters())
    return model, tok


def to_tpu(model, n):
    import numpy as np
    import torch
    import torch_xla
    import torch_xla.core.xla_model as xm
    import torch_xla.distributed.spmd as xs
    mesh = xs.Mesh(np.arange(n), (n, 1), ("fsdp", "model"))
    dev = xm.xla_device()
    # tpusmoke1 (1 Dec) failed here on `p.data = p.data.to(dev)`: torch 2.8 refuses set_data between a CPU tensor
    # and an XLA tensor ("incompatible tensor type"). So each parameter is replaced by a new Parameter made on the
    # device, one at a time and sharded at once, so the host never holds a second copy; a tied weight is moved once.
    sharded = replicated = 0
    moved = {}
    for mod in model.modules():
        for name, p in list(mod._parameters.items()):
            if p is None:
                continue
            if id(p) not in moved:
                q = torch.nn.Parameter(p.detach().to(dev), requires_grad=p.requires_grad)
                dim = next((d for d in range(q.dim()) if q.dim() >= 2 and q.shape[d] % n == 0), None)
                if dim is not None and q.numel() >= 1_000_000:
                    xs.mark_sharding(q, mesh, tuple("fsdp" if d == dim else None for d in range(q.dim())))
                    sharded += 1
                else:
                    replicated += 1
                moved[id(p)] = q
                xm.mark_step()
            mod._parameters[name] = moved[id(p)]
        for name, b in list(mod._buffers.items()):
            if b is not None:
                mod._buffers[name] = b.to(dev)
    xm.mark_step()
    res["params_sharded"], res["params_replicated"] = sharded, replicated
    # tpusmoke3 (2 Dec): even at 1,024 tokens one chip had 50 MB free before the first step, so the weights are not
    # what sharding meant them to be. List every replicated tensor over 1M elements (a whole copy on each chip) and the
    # bytes replicated in all; tpusmoke4 stops here if they cannot fit beside one chip's share of the sharded weights.
    rep_list, rep_bytes, shard_bytes = [], 0, 0
    for name, p in model.named_parameters():
        nb = p.numel() * p.element_size()
        try:
            spec = torch_xla._XLAC._get_xla_sharding_spec(p)   # '' when replicated
        except Exception:                                        # noqa: BLE001
            spec = "?"
        if spec in ("", "{replicated}") or "replicated" in str(spec):
            rep_bytes += nb
            if p.numel() >= 1_000_000:
                rep_list.append((name, list(p.shape), round(nb / 2**20, 1)))
        else:
            shard_bytes += nb
    res["replicated_gib"] = round(rep_bytes / 2**30, 2)
    res["sharded_gib_total"] = round(shard_bytes / 2**30, 2)
    res["sharded_gib_per_chip"] = round(shard_bytes / n / 2**30, 2)
    res["replicated_large"] = sorted(rep_list, key=lambda x: -x[2])[:60]
    say("replicated GiB", res["replicated_gib"], "sharded GiB per chip", res["sharded_gib_per_chip"],
        "largest replicated", res["replicated_large"][:8])
    save()
    return mesh, dev


def examples(tok, n, seq=None, keep=None):
    global SEQ, KEEP
    if seq:
        SEQ, KEEP = seq, keep
    import torch
    rows = [json.loads(x) for x in open(glob.glob("/kaggle/input/**/train_examples.jsonl", recursive=True)[0],
                                        encoding="utf-8")]
    ids, masks = [], []
    for r in (rows * ((n // len(rows)) + 1))[:n]:
        prompt = tok.apply_chat_template(r["messages"][:-1], tokenize=False, add_generation_prompt=True,
                                         enable_thinking=False)
        p_ids = tok(prompt, add_special_tokens=False)["input_ids"]
        a_ids = tok(r["messages"][-1]["content"] + (tok.eos_token or ""), add_special_tokens=False)["input_ids"]
        a_ids = a_ids[:KEEP - 1]
        room = SEQ - len(a_ids)
        if len(p_ids) > room:                                      # trim the middle: keep policy head, question tail
            head, tail = int(room * 0.6), room - int(room * 0.6)
            p_ids = p_ids[:head] + p_ids[-tail:]
        x = (p_ids + a_ids)[-SEQ:]
        if len(x) < SEQ:
            raise ValueError("an example is shorter than SEQ; padding is not used in this test")
        m = [0] * (SEQ - len(a_ids)) + [1] * len(a_ids)
        ids.append(x)
        masks.append(m)
    res["examples"] = dict(count=n, reply_tokens=[sum(m) for m in masks])
    return torch.tensor(ids), torch.tensor(masks)


def loss_fn(model, X, M):
    import torch
    out = model(input_ids=X, logits_to_keep=KEEP)
    logits = out.logits[:, :-1, :].float()
    target = X[:, -KEEP + 1:]
    mask = M[:, -KEEP + 1:].float()
    ce = torch.nn.functional.cross_entropy(logits.reshape(-1, logits.shape[-1]), target.reshape(-1),
                                           reduction="none").reshape(target.shape)
    return (ce * mask).sum() / mask.sum()


def run(model, mesh, dev, X, M):
    import torch
    import torch_xla.core.xla_model as xm
    import torch_xla.distributed.spmd as xs
    X, M = X.to(dev), M.to(dev)
    xs.mark_sharding(X, mesh, ("fsdp", None))
    xs.mark_sharding(M, mesh, ("fsdp", None))
    model.eval()
    t = time.time()
    with torch.no_grad():
        lb = loss_fn(model, X, M)
        xm.mark_step()
        res["loss_before"] = float(lb.cpu())
    res["eval_seconds_incl_compile"] = round(time.time() - t, 1)
    say("loss before", res["loss_before"], res["eval_seconds_incl_compile"], "s")
    save()
    model.train()
    opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=1e-4)
    res["steps"] = []
    for s in range(STEPS):
        t = time.time()
        loss = loss_fn(model, X, M)
        loss.backward()
        opt.step()
        opt.zero_grad(set_to_none=True)
        xm.mark_step()
        lv = float(loss.detach().cpu())
        res["steps"].append(dict(step=s + 1, loss=lv, seconds=round(time.time() - t, 1)))
        say("step", s + 1, lv, round(time.time() - t, 1), "s")
        save()
    try:
        res["tpu_memory"] = xm.get_memory_info(dev)
    except Exception as e:                                         # noqa: BLE001
        res["tpu_memory"] = repr(e)[:200]
    model.eval()
    with torch.no_grad():
        la = loss_fn(model, X, M)
        xm.mark_step()
        res["loss_after"] = float(la.cpu())
    say("loss after", res["loss_after"])


def memory(dev, label):
    import torch_xla.core.xla_model as xm
    try:
        info = xm.get_memory_info(dev)
    except Exception as e:                                         # noqa: BLE001
        info = repr(e)[:200]
    res.setdefault("memory", {})[label] = info
    say("memory", label, info)


def ladder(model, mesh, dev, tok, n):
    """each length: eval loss + STEPS_LADDER steps; the first that fails ends the ladder (longer ones cannot fit)"""
    global STEPS
    STEPS = STEPS_LADDER
    res["ladder_results"] = []
    for seq in LADDER:
        keep = min(1280, seq // 2)
        entry = {"seq": seq, "keep": keep}
        res["ladder_results"].append(entry)
        try:
            X, M = examples(tok, n, seq, keep)
            for k in ("loss_before", "loss_after", "steps", "eval_seconds_incl_compile"):
                res.pop(k, None)
            run(model, mesh, dev, X, M)
            entry.update(ok=True, loss_before=res.get("loss_before"), loss_after=res.get("loss_after"),
                         steps=res.get("steps"), eval_seconds=res.get("eval_seconds_incl_compile"))
            memory(dev, f"after_seq_{seq}")
        except Exception as e:                                     # noqa: BLE001
            entry.update(ok=False, error=repr(e)[:600])
            say("ladder stops at", seq, repr(e)[:300])
            save()
            break
        save()


stage("env", env)
stage("install", install)
n = stage("devices", devices)
model, tok = stage("load", load)
mesh, dev = stage("to_tpu", lambda: to_tpu(model, n))
memory(dev, "after_to_tpu")
_need = res.get("replicated_gib", 0) + res.get("sharded_gib_per_chip", 0)
if _need > 13.5:      # v5e: 16 GB HBM per chip; leave room for activations, else the ladder only re-proves the OOM
    res["ladder_skipped"] = f"weights alone need {_need:.1f} GiB per chip (replicated {res.get('replicated_gib')})"
    say("ladder skipped:", res["ladder_skipped"])
    save()
else:
    stage("ladder", lambda: ladder(model, mesh, dev, tok, n))
save()
say("done", [(e["seq"], e.get("ok"), e.get("loss_before"), e.get("loss_after"))
             for e in res.get("ladder_results", [])])
