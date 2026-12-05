# SUPERSEDED (D-278, owner 6 Dec 2026): the writer is Qwen4-35B-A3B for everything. This tool trained, smoke-tested or served
# Qwen3.8-27B and is kept as the record of the runs that used it. The Qwen4 path: docs/FINETUNE-QWEN4.md, tools/kaggle/qwen4_probe_*.py,
# tools/kaggle/gen_smoke_kernel.py (its default writer is Qwen4).
# Colab cell (D-210): 4-bit QLoRA of the writer, Qwen3.8-27B, with Unsloth on one bf16 GPU (A100 or L4).
# Travels with its data in a private Kaggle dataset (nizam-colab-*), which tools/colab/fetch_cell.py downloads into
# /content/nizam-finetune with the owner's Kaggle token from Colab's Secrets (the laptop's Drive for desktop sync was
# 306k operations behind on 30 Nov). The notebook cell is then two lines, run from Claude Code via the Colab MCP server:
#     import os; os.environ["NIZAM_MODE"] = "measure"
#     exec(open("/content/nizam-finetune/qlora_train.py").read())
#
#   check    no GPU: tokenizes the examples through the production chat template and checks every reply mask and
#            length. Free on a CPU runtime; run it before paying for a GPU.
#   measure  four optimizer steps (32 sequences) on measure_examples.jsonl: seconds per step, peak memory, loss, and
#            the projected hours and compute units of the full run. About 1-2 compute units.
#   train    the full run (docs/FINETUNE-PLAN.md §4) on train.jsonl, a checkpoint every NIZAM_SAVE_STEPS optimizer
#            steps to Drive, resumed automatically from the newest one after a disconnect.
#
# Why 4-bit here: the served writer is 4-bit (Q4_K_M), and one 24-40 GB bf16 GPU holds the 4-bit model with LoRA
# (Unsloth: QLoRA of Qwen3.8-27B in ~24 GB; 16-bit LoRA needs >36 GB). Kaggle's T4s cannot: 16 GB a card and no
# bf16 (D-206). The data: statute text and generated questions with replies that passed every production check (D-207);
# no Supreme Court text (D-144), no user data. The loss is on the reply tokens only.
import json
import math
import os
import subprocess
import time

MODE = os.environ.get("NIZAM_MODE", "measure")
assert MODE in ("check", "measure", "train"), MODE
MODEL, REV = "unsloth/Qwen3.8-27B-unsloth-bnb-4bit", "8aa5f05d26b7205477066e1449e0af13f762a299"
# the versions that installed cleanly on Colab's Python 3.13 on 30 Nov (CPU pre-check); pinned so a rerun is the same
PINS = ("unsloth==2026.11.12 unsloth_zoo==2026.11.12 transformers==5.17.0 trl==1.15.0 peft==0.21.2 "
        "bitsandbytes==0.50.2")
SEQ = 8192                      # the trimmed packets fit 8,192 tokens (tools/finetune/trim_examples.py)
LORA_R, LORA_ALPHA = 32, 32     # FINETUNE-PLAN §4; dropout 0 keeps Unsloth's fast path
LR, EPOCHS, ACCUM = 1e-4, 2, 8  # effective batch 8
WARMUP = 0.03                   # transformers 5: a float below 1 in warmup_steps is a ratio of the total steps
SAVE_STEPS = int(os.environ.get("NIZAM_SAVE_STEPS", "25"))   # from the measurement: about every 30 minutes
DRIVE = "/content/drive/MyDrive/nizam-finetune"              # checkpoints and the adapter (Colab writes Drive itself)
SRC = os.environ.get("NIZAM_SRC", "/content/nizam-finetune")  # the inputs, from the private Kaggle dataset
DATA = os.environ.get("NIZAM_DATA") or (f"{SRC}/train.jsonl" if MODE == "train" else f"{SRC}/measure_examples.jsonl")
OUT = os.environ.get("NIZAM_OUT") or (f"{DRIVE}/run1" if MODE == "train" else f"/content/out-{MODE}")
CU_PER_HOUR = {"A100": 5.4, "L4": 1.7}   # community-reported Colab burn rates, not Google's figures: recheck in the UI
res = {"mode": MODE, "model": MODEL, "revision": REV, "seq": SEQ, "data": DATA}


def say(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def save():
    os.makedirs(OUT, exist_ok=True)
    json.dump(res, open(f"{OUT}/results.json", "w"), indent=1, default=str)


# ---- 0. the GPU, Drive and the packages ------------------------------------------------------------------------
assert os.path.exists(DATA), f"missing {DATA}: run the fetch cell first (tools/colab/fetch_cell.py)"
gpu = subprocess.run("nvidia-smi --query-gpu=name,memory.total --format=csv,noheader", shell=True,
                     capture_output=True, text=True).stdout.strip()
res["gpu"] = gpu
say("mode", MODE, "| GPU:", gpu or "none")
if MODE != "check":
    assert gpu and "T4" not in gpu, "needs a bf16 GPU with 24 GB or more (A100 or L4): Runtime > Change runtime type"
    if MODE == "train" and not os.path.isdir("/content/drive/MyDrive"):
        from google.colab import drive
        drive.mount("/content/drive")
    subprocess.run(f"pip install -q {PINS}", shell=True, check=True)
import importlib.metadata as md  # noqa: E402

res["versions"] = {p: md.version(p) for p in ("unsloth", "transformers", "torch", "peft", "bitsandbytes", "trl")
                   if p in {(d.metadata["Name"] or "").lower() for d in md.distributions()}}
say("versions", res["versions"])

# ---- 1. the model, 4-bit, with LoRA on every text linear layer (the Gated DeltaNet projections included) ---------
if MODE == "check":
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(MODEL, revision=REV)
else:
    import torch
    from unsloth import FastLanguageModel  # imported before transformers' trainer: Unsloth patches it
    t0 = time.time()
    model, tok = FastLanguageModel.from_pretrained(MODEL, revision=REV, max_seq_length=SEQ, load_in_4bit=True)
    linear = sorted({n.split(".")[-1] for n, m in model.named_modules()
                     if m.__class__.__name__ in ("Linear", "Linear4bit") and "visual" not in n and "vision" not in n
                     and not n.endswith("lm_head")})
    res["linear_layer_names"] = linear
    model = FastLanguageModel.get_peft_model(model, r=LORA_R, lora_alpha=LORA_ALPHA, lora_dropout=0.0,
                                             target_modules=linear, use_gradient_checkpointing="unsloth",
                                             random_state=7)
    res["trainable_params"] = sum(p.numel() for p in model.parameters() if p.requires_grad)
    res["load_seconds"] = round(time.time() - t0)
    say("loaded in", res["load_seconds"], "s; LoRA on", linear, "trainable", res["trainable_params"])


# ---- 2. examples: the production chat template, thinking off, loss on the reply only ----------------------------
def encode(messages):
    prompt = tok.apply_chat_template(messages[:-1], tokenize=False, add_generation_prompt=True, enable_thinking=False)
    full = tok.apply_chat_template(messages, tokenize=False, enable_thinking=False)
    if not full.startswith(prompt):
        return None, "template does not extend the prompt"     # never guess a mask
    p_ids = tok(prompt, add_special_tokens=False)["input_ids"]
    ids = tok(full, add_special_tokens=False)["input_ids"]
    if ids[:len(p_ids)] != p_ids:
        return None, "prompt tokens are not a prefix"
    if len(ids) > SEQ:
        return None, f"{len(ids)} tokens > {SEQ}"
    return dict(input_ids=ids, labels=[-100] * len(p_ids) + ids[len(p_ids):]), None


rows = [json.loads(x) for x in open(DATA, encoding="utf-8")]
data, why = [], {}
for r in rows:
    e, reason = encode(r["messages"])
    if e is None:
        why[reason] = why.get(reason, 0) + 1
    else:
        data.append(e)
lens = sorted(len(e["input_ids"]) for e in data)
res.update(examples=len(data), skipped=why, mean_tokens=round(sum(lens) / max(1, len(lens))),
           max_tokens=lens[-1] if lens else 0, reply_tokens_mean=round(
               sum(sum(1 for t in e["labels"] if t != -100) for e in data) / max(1, len(data))))
say(len(data), "examples; skipped", why, "| tokens mean", res["mean_tokens"], "max", res["max_tokens"],
    "| reply tokens mean", res["reply_tokens_mean"])
assert data, "no example fits"

if MODE == "check":
    tail = tok.decode(data[0]["input_ids"][-12:])
    res["first_example_tail"] = tail                   # the reply's end: JSON then the end-of-turn token
    say("first example ends with:", repr(tail))
    save()
    say("CHECK PASSED" if not why else "CHECK: some examples skipped (see above)")
else:
    from transformers import Trainer, TrainerCallback, TrainingArguments

    class Rows(torch.utils.data.Dataset):
        def __init__(self, xs):
            self.xs = xs

        def __len__(self):
            return len(self.xs)

        def __getitem__(self, i):
            return self.xs[i]

    def collate(batch):                                # batch size 1: no padding
        x = batch[0]
        return dict(input_ids=torch.tensor([x["input_ids"]]), labels=torch.tensor([x["labels"]]),
                    attention_mask=torch.ones(1, len(x["input_ids"]), dtype=torch.long))

    class Clock(TrainerCallback):
        def __init__(self):
            self.t = None

        def on_step_begin(self, args, state, control, **kw):
            self.t = time.time()

        def on_step_end(self, args, state, control, **kw):
            res.setdefault("steps", []).append(dict(step=state.global_step, seconds=round(time.time() - self.t, 1),
                                                    peak_gib=round(torch.cuda.max_memory_allocated() / 2**30, 1)))
            save()

        def on_log(self, args, state, control, logs=None, **kw):
            if logs and "loss" in logs:
                res.setdefault("loss", []).append(dict(step=state.global_step, loss=logs["loss"]))

    # ---- 3. train ---------------------------------------------------------------------------------------------
    measure = MODE == "measure"
    args = TrainingArguments(
        output_dir=OUT, per_device_train_batch_size=1, gradient_accumulation_steps=ACCUM, learning_rate=LR,
        lr_scheduler_type="cosine", warmup_steps=WARMUP, num_train_epochs=EPOCHS, max_steps=4 if measure else -1,
        bf16=True, optim="adamw_8bit", logging_steps=1, save_strategy="no" if measure else "steps",
        save_steps=SAVE_STEPS, save_total_limit=3, report_to="none", remove_unused_columns=False, seed=7)
    trainer = Trainer(model=model, args=args, train_dataset=Rows(data), data_collator=collate, callbacks=[Clock()])
    resume = (not measure and os.path.isdir(OUT)
              and any(d.startswith("checkpoint-") for d in os.listdir(OUT)))
    res["resumed"] = resume
    torch.cuda.reset_peak_memory_stats()
    trainer.train(resume_from_checkpoint=True if resume else None)
    res["peak_gib"] = round(torch.cuda.max_memory_allocated() / 2**30, 1)

    # ---- 4. report, or keep the adapter -------------------------------------------------------------------------
    if measure:
        secs = [s["seconds"] for s in res["steps"][1:]] or [s["seconds"] for s in res["steps"]]
        per_step = sum(secs) / len(secs)               # the first step carries warm-up
        full_examples = int(os.environ.get("NIZAM_TRAIN_EXAMPLES", "1700"))
        steps = math.ceil(full_examples * EPOCHS / ACCUM)
        hours = steps * per_step / 3600
        kind = "A100" if "A100" in gpu else "L4" if "L4" in gpu else None
        res["projection"] = dict(seconds_per_step=round(per_step, 1), steps=steps, hours=round(hours, 1),
                                 examples=full_examples,
                                 compute_units=round(hours * CU_PER_HOUR[kind]) if kind else None,
                                 save_steps_for_30_min=max(1, round(1800 / per_step)))
        say("PROJECTION", res["projection"], "peak GiB", res["peak_gib"], "loss", res.get("loss"))
    else:
        model.save_pretrained(f"{OUT}/adapter")
        tok.save_pretrained(f"{OUT}/adapter")
        say("adapter saved to", f"{OUT}/adapter")
    save()
    say("done")
