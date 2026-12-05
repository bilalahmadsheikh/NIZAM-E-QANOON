# SUPERSEDED (D-278, owner 6 Dec 2026): the writer is Qwen4-35B-A3B for everything. This tool trained, smoke-tested or served
# Qwen3.8-27B and is kept as the record of the runs that used it. The Qwen4 path: docs/FINETUNE-QWEN4.md, tools/kaggle/qwen4_probe_*.py,
# tools/kaggle/gen_smoke_kernel.py (its default writer is Qwen4).
# Kaggle kernel (D-205): 4-bit QLoRA on Qwen3.8-27B across BOTH T4s with the standard stack (transformers + PEFT +
# bitsandbytes nf4), since Unsloth placed its 22.3 GB build on one card in runs 1 and 2 (D-204).
# Pushed by `tools/kaggle/kg.sh smokepush NAME DATASET qlora_smoke_hf_kernel.py`; same dataset as qlora_smoke_kernel.
#
#   1. disk check: the original weights are ~56 GB; stop cleanly if the session cannot hold them;
#   2. load Qwen/Qwen3.8-27B (pinned) quantized to nf4 on load, fp16 compute (the T4 has no bf16), split across both
#      GPUs by max_memory, the vision tower left out of training;
#   3. LoRA r=16 on the language model's linear layers, the Gated DeltaNet projections included;
#   4. loss before, 10 steps, loss after; per GPU peak memory; seconds per step; one generation after training.
import glob
import json
import os

os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")       # run 1: fragmentation advice
import shutil  # noqa: E402
import subprocess
import time
import traceback

OUT = "/kaggle/working/out"
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, "run.log"), "a")
MODEL, REV = "Qwen/Qwen3.8-27B", "37561816e66b5b9153b1b64c10968c18c1e6f4a0"
CACHE = "/kaggle/tmp/hf"
SEQ = 3072
res = {"stages": {}}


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
        res["stages"][name] = dict(ok=False, seconds=round(time.time() - t, 1), error=repr(e),
                                   trace=traceback.format_exc()[-4000:])
        say("FAILED", name, repr(e))
        save()
        raise


def disk():
    os.makedirs(CACHE, exist_ok=True)
    free = {p: round(shutil.disk_usage(p).free / 2**30, 1) for p in ("/kaggle/tmp", "/kaggle/working", "/")
            if os.path.exists(p)}
    res["disk_free_gib"] = free
    say("disk free GiB", free)
    if free.get("/kaggle/tmp", 0) < 60:
        raise RuntimeError(f"not enough disk for the ~56 GB original weights: {free}")


def install():
    # causal-conv1d compiled from source for 29 minutes in run 1; transformers falls back to torch without it
    r = subprocess.run("pip install -q -U 'transformers>=5.17' 'peft>=0.21' 'bitsandbytes>=0.50' accelerate "
                       "'huggingface_hub>=0.25' flash-linear-attention 2>&1 | tail -n 3",
                       shell=True, capture_output=True, text=True)
    say(r.stdout[-800:])
    import importlib.metadata as md
    res["versions"] = {}
    for p in ("transformers", "peft", "bitsandbytes", "accelerate", "torch", "flash-linear-attention", "causal-conv1d"):
        try:
            res["versions"][p] = md.version(p)
        except md.PackageNotFoundError:
            res["versions"][p] = None


def load():
    import torch
    import transformers
    from peft import LoraConfig, get_peft_model
    from transformers import AutoTokenizer, BitsAndBytesConfig
    q = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.float16,
                           bnb_4bit_use_double_quant=True, llm_int8_skip_modules=["visual", "vision", "lm_head"])
    n = torch.cuda.device_count()
    cls = getattr(transformers, "AutoModelForImageTextToText", None) or transformers.AutoModelForCausalLM
    model = cls.from_pretrained(MODEL, revision=REV, cache_dir=CACHE, quantization_config=q, torch_dtype=torch.float16,
                                # run 1 filled cuda:1 (the output layer's card): it gets headroom for the logits
                                device_map="auto", max_memory={0: "14GiB", 1: "11GiB", "cpu": "28GiB"} if n == 2
                                else {i: "13GiB" for i in range(n)} | {"cpu": "28GiB"},
                                low_cpu_mem_usage=True)
    res["model_class"] = type(model).__name__
    res["placement"] = sorted({str(p.device) for p in model.parameters()})
    tok = AutoTokenizer.from_pretrained(MODEL, revision=REV, cache_dir=CACHE)
    names = sorted({n_.split(".")[-1] for n_, m in model.named_modules()
                    if m.__class__.__name__ in ("Linear", "Linear4bit") and not any(
                        v in n_ for v in ("visual", "vision", "lm_head"))})
    res["linear_layer_names"] = names
    model.gradient_checkpointing_enable()
    model.enable_input_require_grads()
    model = get_peft_model(model, LoraConfig(r=16, lora_alpha=16, lora_dropout=0.0, target_modules=names,
                                             task_type="CAUSAL_LM"))
    res["trainable_params"] = sum(p.numel() for p in model.parameters() if p.requires_grad)
    return model, tok


def examples(tok):
    prompts = json.load(open(glob.glob("/kaggle/input/**/prompts.json", recursive=True)[0], encoding="utf-8"))
    reply = json.load(open(glob.glob("/kaggle/input/**/example_reply.json", recursive=True)[0], encoding="utf-8"))
    out = []
    for p in prompts[:8]:
        msgs = [{"role": "system", "content": p["messages"][0]["content"][:6000]},
                {"role": "user", "content": p["messages"][1]["content"][:5000]}]
        prompt = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=False)
        full = prompt + json.dumps(reply, ensure_ascii=False) + (tok.eos_token or "")
        ids = tok(full, return_tensors="pt", truncation=True, max_length=SEQ)
        n_prompt = len(tok(prompt, truncation=True, max_length=SEQ)["input_ids"])
        labels = ids["input_ids"].clone()
        labels[:, :n_prompt] = -100
        out.append((ids["input_ids"], ids["attention_mask"], labels))
    res["example_tokens"] = [int(x[0].shape[1]) for x in out]
    return out


def first_device(model):
    return next(p.device for p in model.parameters())


def reply_loss(model, i, a, l):
    """the loss on the reply tokens only: logits are kept for the reply alone (run 1 ran out of memory computing
    248,320-wide logits for every prompt position), in fp32, as next-token cross-entropy"""
    import torch
    d = first_device(model)
    n_prompt = int((l[0] == -100).sum())
    keep = i.shape[1] - n_prompt + 1                               # the last prompt position predicts the first reply
    out = model(input_ids=i.to(d), attention_mask=a.to(d), logits_to_keep=keep)
    logits = out.logits[:, :-1, :].float()
    target = i[:, n_prompt:].to(logits.device)
    return torch.nn.functional.cross_entropy(logits.reshape(-1, logits.shape[-1]), target.reshape(-1))


def mean_loss(model, exs):
    import torch
    model.eval()
    with torch.no_grad():
        return [float(reply_loss(model, i, a, l)) for i, a, l in exs]


def train(model, exs, steps=10):
    import torch
    model.train()
    d = first_device(model)
    opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=2e-4)
    for g in range(torch.cuda.device_count()):
        torch.cuda.reset_peak_memory_stats(g)
    res["steps"] = []
    for s in range(steps):
        i, a, l = exs[s % len(exs)]
        t = time.time()
        loss = reply_loss(model, i, a, l)
        loss.backward()
        opt.step()
        opt.zero_grad(set_to_none=True)
        res["steps"].append(dict(step=s + 1, loss=float(loss), seconds=round(time.time() - t, 2)))
        say("step", s + 1, float(loss), round(time.time() - t, 2), "s")
        save()
    res["peak_gib_per_gpu"] = [round(torch.cuda.max_memory_allocated(g) / 2**30, 2)
                               for g in range(torch.cuda.device_count())]


def generate(model, tok, exs):
    import torch
    model.eval()
    d = first_device(model)
    i, a, l = exs[0]
    n_prompt = int((l[0] == -100).sum())
    with torch.no_grad():
        g = model.generate(input_ids=i[:, :n_prompt].to(d), attention_mask=a[:, :n_prompt].to(d), max_new_tokens=300,
                           do_sample=False)
    text = tok.decode(g[0, n_prompt:], skip_special_tokens=True)
    res["generation"] = text
    try:
        json.loads(text)
        res["generation_is_json"] = True
    except ValueError:
        res["generation_is_json"] = False


stage("disk", disk)
stage("install", install)
model, tok = stage("load", load)
exs = stage("examples", lambda: examples(tok))
res["loss_before"] = stage("loss_before", lambda: mean_loss(model, exs))
stage("train", lambda: train(model, exs))
res["loss_after"] = stage("loss_after", lambda: mean_loss(model, exs))
stage("generate", lambda: generate(model, tok, exs))
save()
say("done", res.get("loss_before"), "->", res.get("loss_after"))
