# SUPERSEDED (D-278, owner 6 Dec 2026): the writer is Qwen4-35B-A3B for everything. This tool trained, smoke-tested or served
# Qwen3.8-27B and is kept as the record of the runs that used it. The Qwen4 path: docs/FINETUNE-QWEN4.md, tools/kaggle/qwen4_probe_*.py,
# tools/kaggle/gen_smoke_kernel.py (its default writer is Qwen4).
# Kaggle kernel (D-203): does 4-bit QLoRA train Qwen3.8-27B on Kaggle's 2x T4, and does it break the model?
# Pushed by `tools/kaggle/kg.sh smokepush NAME DATASET qlora_smoke_kernel.py`; DATASET holds prompts.json and
# example_reply.json from tools/kaggle/gen_smoke_export.py.
#
# The sources disagree: Unsloth says QLoRA fits the 27B in 24 GB on 2x T4 "with no accuracy loss"; a practitioner
# reports 4-bit broken on its Gated DeltaNet layers. So, recording everything:
#   1. load unsloth/Qwen3.8-27B-unsloth-bnb-4bit at its pinned commit across both GPUs;
#   2. attach LoRA adapters (r=16) to every linear layer, the DeltaNet projections included;
#   3. the loss on 8 short examples BEFORE training, then 10 training steps (one example a step, prompt tokens
#      masked), then the loss AFTER: finite and falling means 4-bit training works on this architecture;
#   4. per GPU peak memory and seconds per step;
#   5. one generation after training, thinking off, kept verbatim: is it still the model, and is it JSON?
# The examples teach only the reply's form (the policy's own example reply); this measures the mechanics, not quality.
import glob
import json
import os
import subprocess
import time
import traceback

OUT = "/kaggle/working/out"
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, "run.log"), "a")
MODEL, REV = "unsloth/Qwen3.8-27B-unsloth-bnb-4bit", "8aa5f05d26b7205477066e1449e0af13f762a299"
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


def install():
    r = subprocess.run("pip install -q unsloth 2>&1 | tail -n 3", shell=True, capture_output=True, text=True)
    say(r.stdout[-800:])
    import importlib.metadata as md
    res["versions"] = {p: md.version(p) for p in ("unsloth", "transformers", "torch", "peft", "bitsandbytes")
                       if _has(md, p)}


def _has(md, p):
    try:
        md.version(p)
        return True
    except md.PackageNotFoundError:
        return False


def load():
    import torch
    try:
        from unsloth import FastModel as Loader
    except ImportError:
        from unsloth import FastLanguageModel as Loader
    # run 1 (30 Nov): device_map="balanced" put the whole 22.3 GB on cuda:0 (14.4 GB free). The loader is told the
    # memory of BOTH cards; if it still cannot split, it streams the layers that do not fit from host RAM
    n = torch.cuda.device_count()
    attempts = [dict(device_map="auto", max_memory={i: "13GiB" for i in range(n)} | {"cpu": "24GiB"}),
                dict(device_map="balanced", offload_layers="auto")]
    model = tok = None
    for kw in attempts:
        try:
            model, tok = Loader.from_pretrained(MODEL, revision=REV, max_seq_length=SEQ, load_in_4bit=True, **kw)
            res["load_kwargs"] = {k: str(v) for k, v in kw.items()}
            break
        except Exception as e:                                     # noqa: BLE001
            res.setdefault("load_attempts", []).append(dict(kwargs={k: str(v) for k, v in kw.items()},
                                                            error=repr(e)[:600]))
            say("load attempt failed:", repr(e)[:300])
    if model is None:
        raise RuntimeError("no load placement worked; see load_attempts")
    res["placement"] = sorted({str(p.device) for p in model.parameters()})
    res["loader"] = Loader.__name__
    linear = sorted({n.split(".")[-1] for n, m in model.named_modules() if m.__class__.__name__ in (
        "Linear", "Linear4bit") and "visual" not in n and "vision" not in n})
    res["linear_layer_names"] = linear
    model = Loader.get_peft_model(model, r=16, lora_alpha=16, lora_dropout=0.0, target_modules=linear,
                                  use_gradient_checkpointing="unsloth", random_state=7)
    trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
    res["trainable_params"] = trainable
    return Loader, model, tok


def examples(tok):
    prompts = json.load(open(glob.glob("/kaggle/input/**/prompts.json", recursive=True)[0], encoding="utf-8"))
    reply = json.load(open(glob.glob("/kaggle/input/**/example_reply.json", recursive=True)[0], encoding="utf-8"))
    out = []
    for p in prompts[:8]:
        sys_msg, user = p["messages"][0]["content"], p["messages"][1]["content"]
        msgs = [{"role": "system", "content": sys_msg[:6000]}, {"role": "user", "content": user[:5000]}]
        prompt = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=False)
        full = prompt + json.dumps(reply, ensure_ascii=False) + (tok.eos_token or "")
        ids = tok(full, return_tensors="pt", truncation=True, max_length=SEQ)
        n_prompt = len(tok(prompt, truncation=True, max_length=SEQ)["input_ids"])
        labels = ids["input_ids"].clone()
        labels[:, :n_prompt] = -100
        out.append((ids["input_ids"], ids["attention_mask"], labels))
    res["example_tokens"] = [int(x[0].shape[1]) for x in out]
    return out


def mean_loss(model, exs):
    import torch
    model.eval()
    with torch.no_grad():
        ls = [float(model(input_ids=i.to(model.device), attention_mask=a.to(model.device),
                          labels=l.to(model.device)).loss) for i, a, l in exs]
    return ls


def train(model, exs, steps=10):
    import torch
    model.train()
    opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=2e-4)
    for d in range(torch.cuda.device_count()):
        torch.cuda.reset_peak_memory_stats(d)
    res["steps"] = []
    for s in range(steps):
        i, a, l = exs[s % len(exs)]
        t = time.time()
        loss = model(input_ids=i.to(model.device), attention_mask=a.to(model.device), labels=l.to(model.device)).loss
        loss.backward()
        opt.step()
        opt.zero_grad(set_to_none=True)
        res["steps"].append(dict(step=s + 1, loss=float(loss), seconds=round(time.time() - t, 2)))
        say("step", s + 1, float(loss), round(time.time() - t, 2), "s")
        save()
    res["peak_gib_per_gpu"] = [round(torch.cuda.max_memory_allocated(d) / 2**30, 2)
                               for d in range(torch.cuda.device_count())]


def generate(Loader, model, tok, exs):
    import torch
    try:
        Loader.for_inference(model)
    except Exception:                                              # noqa: BLE001
        model.eval()
    i, a, l = exs[0]
    n_prompt = int((l[0] == -100).sum())
    with torch.no_grad():
        g = model.generate(input_ids=i[:, :n_prompt].to(model.device), attention_mask=a[:, :n_prompt].to(model.device),
                           max_new_tokens=400, do_sample=False)
    text = tok.decode(g[0, n_prompt:], skip_special_tokens=True)
    res["generation"] = text
    try:
        json.loads(text)
        res["generation_is_json"] = True
    except ValueError:
        res["generation_is_json"] = False


stage("install", install)
Loader, model, tok = stage("load", load)
exs = stage("examples", lambda: examples(tok))
res["loss_before"] = stage("loss_before", lambda: mean_loss(model, exs))
stage("train", lambda: train(model, exs))
res["loss_after"] = stage("loss_after", lambda: mean_loss(model, exs))
stage("generate", lambda: generate(Loader, model, tok, exs))
save()
say("done", res.get("loss_before"), "->", res.get("loss_after"))
