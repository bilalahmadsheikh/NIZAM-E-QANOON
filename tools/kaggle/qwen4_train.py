"""qwen4_train.py: the writer's LoRA fine-tune, Qwen4-35B-A3B on one GPU (FINETUNE-QWEN4 §4; D-310, D-311, D-313).

  python qwen4_train.py train    --data DIR --out DRIVE_DIR [options]   one pass over DIR/train.jsonl, resumable
  python qwen4_train.py tokenize --data DIR --out DRIVE_DIR             the token cache only (CPU)
  python qwen4_train.py eval     --data DIR --out DRIVE_DIR             held-out loss of the last checkpoint

What it does, in order (each step what the probes measured):
  1. Tokens: every example as llama.cpp serves it (the compat chat template, thinking off; FINETUNE-QWEN4 §7c: the
     template equals the official encoder): prompt = system + user with the generation prompt, answer = the assistant
     text + <|im_end|>. Nothing is trimmed (owner). Cached in OUT, keyed by the data file's sha256.
  2. The model, streamed shard by shard (§7d: the bf16 model and the 41 GB n-gram table do not fit host memory through
     from_pretrained): the text-only model is built on the meta device; each shard is downloaded, its tensors placed
     (experts quantised to NF4 on the GPU, expert by expert; the n-gram table into one host tensor; the rest bf16 on
     the GPU) and the shard deleted, so the disk holds one shard at a time. Vision and MTP weights are never read.
  3. Training as D-311 measured it: grouped expert routing, block sparse attention, each layer's input kept for the
     backward (on the GPU up to --ckpt-gpu-gib, the rest pinned on the host), LoRA r 16 on the DeltaNet in/out
     projections, sparse-attention q/k/v/o and the shared expert; loss on the answer tokens only, the output head run
     on those alone. --compile picks the kernel fusion D-313 measured.
  4. AdamW, lr 1e-4, linear warm-up over 3% of the optimizer steps then cosine to zero; batch 1, gradient accumulation
     16 (each example weighs the same).
  5. A checkpoint (adapter, optimizer, schedule, position in the pass, RNG states, the log) every --ckpt-minutes at an
     optimizer-step boundary, written to OUT/ckpt as a temporary file then renamed, the last --keep kept. A new session
     resumes from the newest one by itself: the same examples in the same order, the step it stopped at.
  6. At the end: the adapter in PEFT format (OUT/adapter), the held-out loss (OUT/eval.jsonl), the run summary
     (OUT/summary.json). GGUF conversion (with the DeltaNet LoRA merge, §7a.3) is a separate, proven step.
Every micro-step writes one line to OUT/train_log.jsonl: loss, tokens, seconds, peak GPU memory, host checkpoint bytes.
"""
from __future__ import annotations

import argparse
import contextlib
import glob
import hashlib
import json
import math
import os
import random
import shutil
import re
import sys
import time

# D-313 (L4): every example has its own length, so freed blocks of one length do not fit the next: a 29,273-token
# example ran out of memory after three 16,384-token ones with 2.5 GiB reserved but unusable (the same example fits a
# fresh process at 20.1 GiB, D-311). Expandable segments let the allocator grow and reuse blocks across sizes.
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")

import torch  # noqa: E402
import torch.nn.functional as F  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qwen4_probe_worker as W  # noqa: E402

REPO, REV = "Qwen/Qwen4-35B-A3B", "849378c"
LORA_TARGETS = W.LORA_TARGETS.replace(r"language_model\.", "")      # the text-only model names layers model.layers.N
SMALL_NGRAM_BASE = 4099                                              # --small-ngram: the cut's small random table


T_START = time.time()        # --deadline-minutes counts from the process start (model loading included)


def fit_steps(done: int, total: int, steady: list[float], elapsed: float, deadline_s: float, reserve_s: float) -> int:
    """The steps that fit before the deadline (D-401, the courtroom adapter's 1 h 45 min A100 budget): the median of
    the steady steps (every session's first step is left out: kernels compile there; kept across resumes in the
    checkpoint), the reserve kept for saving and the held-out loss. Never fewer than the steps already done; never
    more than the pass has."""
    if not steady:
        return total
    est = sorted(steady)[len(steady) // 2]
    fit = done + int(max(0.0, deadline_s - elapsed - reserve_s) // est)
    return max(done, min(total, fit))


def budget_used(sessions: list[dict], now: float, t_start: float) -> float:
    """Seconds of the time box spent over every session of this run (D-401): each earlier session from its process
    start to its last recorded step, this one from its start to now. A disconnected session counts up to its last
    record, so a resume spends what is left of the budget, not a new one."""
    earlier = sum(max(0.0, x["last"] - x["start"]) for x in sessions if x["start"] != t_start)
    return earlier + max(0.0, now - t_start)


def write_json(path: str, obj) -> None:
    """Write through a temporary file, flushed to disk, then renamed: a disconnect leaves the old file or the new one"""
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(obj, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(path + ".tmp", path)


def say(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def host_rss_gib() -> float | None:
    try:
        return round(int(open("/proc/self/statm").read().split()[1]) * os.sysconf("SC_PAGE_SIZE") / 2**30, 2)
    except (OSError, ValueError, AttributeError):
        return None


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


# ---------------------------------------------------------------------------------------------------------- tokens
def source_files(src: str):
    from huggingface_hub import snapshot_download
    snapshot_download(REPO, revision=REV, local_dir=src,
                      allow_patterns=["*.json", "*.py", "tiktoken.model", "tokenizer-compat/*"])


def encoder(src: str):
    from transformers import PreTrainedTokenizerFast
    tc = json.load(open(f"{src}/tokenizer-compat/tokenizer_config.json"))
    tok = PreTrainedTokenizerFast(tokenizer_file=f"{src}/tokenizer-compat/tokenizer.json")
    tmpl = tc.get("chat_template") or open(glob.glob(f"{src}/tokenizer-compat/*.jinja")[0]).read()

    def ids(x):
        if hasattr(x, "keys"):
            x = x["input_ids"]
        x = list(x)
        return list(x[0]) if x and isinstance(x[0], (list, tuple)) else x

    def encode(messages: list) -> tuple[list, int]:
        assert [m["role"] for m in messages] == ["system", "user", "assistant"], [m["role"] for m in messages]
        p = ids(tok.apply_chat_template(messages[:2], chat_template=tmpl, tokenize=True, add_generation_prompt=True,
                                        enable_thinking=False))
        a = tok(messages[2]["content"] + "<|im_end|>", add_special_tokens=False)["input_ids"]
        return p + a, len(p)
    return encode


def tokenized(data: str, out: str, src: str, name: str) -> list[dict]:
    """[{qid, task, ids (int32 tensor), n_prompt}] for DATA/NAME, from the cache when the file is unchanged"""
    path = f"{data}/{name}"
    key = sha256(path)[:16]
    cache = f"{out}/tokens-{name.split('.')[0]}-{key}.pt"
    if os.path.exists(cache):
        return torch.load(cache, weights_only=False)
    source_files(src)
    encode = encoder(src)
    rows = []
    t = time.time()
    for x in open(path, encoding="utf-8"):
        r = json.loads(x)
        ids, n_prompt = encode(r["messages"])
        rows.append(dict(qid=r["qid"], task=r["task"], ids=torch.tensor(ids, dtype=torch.int32), n_prompt=n_prompt))
    torch.save(rows, cache + ".tmp")
    os.replace(cache + ".tmp", cache)
    n = [len(r["ids"]) for r in rows]
    say(f"tokenized {name}: {len(rows)} examples, {sum(n):,} tokens (max {max(n):,}) in {time.time() - t:.0f}s")
    return rows


# ----------------------------------------------------------------------------------------------------------- model
class _Dense(torch.autograd.Function):
    """x W^T with W dense and frozen: --experts-dtype bf16 (CPU checks), the same module and routing as NF4"""

    @staticmethod
    def forward(ctx, x, w, _qs):
        ctx.save_for_backward(w)
        return x @ w.to(x.dtype).t()

    @staticmethod
    def backward(ctx, g):
        (w,) = ctx.saved_tensors
        return g @ w.to(g.dtype), None, None


def expert_placeholder(old, n: int):
    m = W.NF4Experts.__new__(W.NF4Experts)
    torch.nn.Module.__init__(m)
    m.num_experts, m.act_fn = n, old.act_fn
    m.gu, m.dn, m.nbytes = [None] * n, [None] * n, 0
    return m


def pack_experts(m, which: str, w: torch.Tensor, device, nf4: bool, dtype=torch.bfloat16):
    """one layer's fused expert tensor [experts, out, in] into the placeholder, one expert at a time"""
    dst = m.gu if which == "gate_up_proj" else m.dn
    for e in range(w.shape[0]):
        x = w[e].to(device, torch.bfloat16 if nf4 else dtype)
        if nf4:
            import bitsandbytes.functional as bf
            q = bf.quantize_4bit(x, blocksize=64, compress_statistics=True, quant_type="nf4")
            m.nbytes += q[0].numel() * q[0].element_size() + q[1].absmax.numel() * q[1].absmax.element_size()
            dst[e] = q
        else:
            dst[e] = (x, None)
            m.nbytes += x.numel() * x.element_size()


def load_model(src: str, layers: int, device: str, nf4: bool = True, small_ngram: bool = False,
               shard_dir: str | None = None, keep_shards: bool = False, dtype=torch.bfloat16):
    """the text-only Qwen4, streamed (module docstring, step 2). shard_dir: read shards already on disk there (CPU checks
    and reruns) instead of downloading them. Returns (model, info)."""
    from accelerate import init_empty_weights
    from accelerate.utils import set_module_tensor_to_device
    from safetensors import safe_open
    from transformers import AutoConfig
    from transformers.models.qwen4_moe.modeling_qwen4_moe import Qwen4MoeForCausalLM
    t0 = time.time()
    if not os.path.exists(f"{src}/config.json"):   # a fresh machine with the tokens cached: tokenize never fetched them
        source_files(src)
    cfg = AutoConfig.from_pretrained(src)
    tc = cfg.text_config if hasattr(cfg, "text_config") else cfg
    if layers < tc.num_hidden_layers:
        tc.num_hidden_layers, tc.layer_types = layers, tc.layer_types[:layers]
    if small_ngram:
        tc.ngram_vocab_size_base = SMALL_NGRAM_BASE
    prev = torch.get_default_dtype()
    torch.set_default_dtype(dtype)
    try:
        with init_empty_weights(include_buffers=False):
            model = Qwen4MoeForCausalLM(tc)
    finally:
        torch.set_default_dtype(prev)
    lm = model.model
    for layer in lm.layers:
        layer.mlp.experts = expert_placeholder(layer.mlp.experts, tc.num_experts)
    tables = {n: m for n, m in model.named_modules() if n.endswith("ple_embedding")}
    table_rows = {}
    for n, m in tables.items():
        rows, width = m.ngram_embedding.weight.shape
        if small_ngram:                                      # the probes' small random table (lookups only)
            g = torch.Generator().manual_seed(7)
            w = (torch.randn(rows, width, generator=g) * 0.02).to(dtype)
        else:
            w = torch.empty(rows, width, dtype=dtype)                    # filled from the shards below
        m.ngram_embedding.weight = torch.nn.Parameter(w, requires_grad=False)
        table_rows[n] = [0, rows]
    index = json.load(open(f"{src}/model.safetensors.index.json"))["weight_map"]

    def target(key: str) -> str | None:
        if key.startswith(("model.visual.", "mtp.")):
            return None
        name = key.replace("model.language_model.", "model.", 1)
        m = re.match(r"model\.layers\.(\d+)\.", name)
        if m and int(m.group(1)) >= layers:
            return None
        if small_ngram and ".ple.ple_embedding." in name:   # the small table keeps its own computed buffers
            return None
        return name

    shards = sorted({f for k, f in index.items() if target(k)})
    placed, expert_parts, table_parts = 0, 0, 0
    for i, f in enumerate(shards):
        path = f"{shard_dir or src}/{f}"
        if not os.path.exists(path):
            from huggingface_hub import hf_hub_download
            hf_hub_download(REPO, f, revision=REV, local_dir=src)
            path = f"{src}/{f}"
        with safe_open(path, "pt") as s:
            for key in s.keys():
                name = target(key)
                if name is None:
                    continue
                w = s.get_tensor(key)
                m = re.match(r"(model\.layers\.\d+)\.mlp\.experts\.(gate_up_proj|down_proj)$", name)
                if m:
                    pack_experts(model.get_submodule(m.group(1) + ".mlp.experts"), m.group(2), w, device, nf4, dtype)
                    expert_parts += 1
                    continue
                m = re.match(r"(.+\.ple_embedding)\.ngram_embedding\.shard_(\d+)\.weight$", name)
                if m:
                    # transformers joins the parts in numeric order (shard_2 before shard_11; core_model_loading's
                    # dot_natural_key, Concatenate over split_ngram_parts): part i holds rows i*per .. (i+1)*per
                    tbl = model.get_submodule(m.group(1)).ngram_embedding.weight
                    part, parts = int(m.group(2)), tc.split_ngram_parts
                    per = tbl.shape[0] // parts
                    if tbl.shape[0] % parts or w.shape != (per, tbl.shape[1]) or part >= parts:
                        raise RuntimeError(f"n-gram part {part}: shape {tuple(w.shape)}, table {tuple(tbl.shape)}, "
                                           f"{parts} parts")
                    with torch.no_grad():
                        tbl[part * per: (part + 1) * per].copy_(w)
                    table_parts += 1
                    continue
                set_module_tensor_to_device(model, name, device, value=w.to(dtype)
                                            if w.is_floating_point() else w)
                placed += 1
        if not keep_shards and not (shard_dir and path.startswith(shard_dir)):
            os.remove(path)
        say(f"shard {i + 1}/{len(shards)} {f}: {placed} tensors, {expert_parts} expert parts, {table_parts} table parts"
            + (f", GPU {torch.cuda.memory_allocated() / 2**30:.1f} GiB" if torch.cuda.is_available() else ""))
    # computed buffers (rotary, the small table's hashing) to the device; the n-gram table stays on the host
    for name, b in list(model.named_buffers()):
        if b.device.type == "meta":
            raise RuntimeError(f"buffer {name} was never materialised")
        if str(b.device) != str(torch.device(device)):
            mod, _, leaf = name.rpartition(".")
            model.get_submodule(mod).register_buffer(leaf, b.to(device),
                                                     persistent=leaf not in model.get_submodule(mod)._non_persistent_buffers_set)
    missing = [n for n, p in model.named_parameters() if p.device.type == "meta"]
    empty = [f"layer {i}" for i, layer in enumerate(lm.layers)
             if any(x is None for x in layer.mlp.experts.gu + layer.mlp.experts.dn)]
    if missing or empty:
        raise RuntimeError(f"not loaded: {missing[:10]} {empty[:10]}")
    if not small_ngram and tables and table_parts != tc.split_ngram_parts * len(tables):
        raise RuntimeError(f"the n-gram table: {table_parts} parts read of {tc.split_ngram_parts * len(tables)}")
    info = dict(load_seconds=round(time.time() - t0, 1), layers=layers, shards=len(shards), tensors=placed,
                expert_parts=expert_parts, table_parts=table_parts, small_ngram=small_ngram, nf4=nf4,
                expert_bytes=sum(layer.mlp.experts.nbytes for layer in lm.layers),
                gpu_gib=round(torch.cuda.memory_allocated() / 2**30, 2) if torch.cuda.is_available() else None,
                host_peak_mib=W.vm_hwm_mib())
    say("loaded", info)
    return model, info


def prepare(model, a):
    """block attention, host checkpoints, kernel fusion, LoRA (seeded): the D-311 training setup"""
    from peft import LoraConfig, get_peft_model
    W.ROUTING, W.EXPERT_GROUP = a.experts, a.expert_group
    if not a.nf4:
        W._DeqLinear = _Dense
    W.qsa_blocks(True)
    W.set_attn(model, "qsa_blocks")
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    switched = W.use_host_checkpoint(model)
    W.apply_compile(a.compile)
    model.enable_input_require_grads()
    torch.manual_seed(a.seed)
    model = get_peft_model(model, LoraConfig(r=a.rank, lora_alpha=a.alpha, lora_dropout=0.0,
                                             target_modules=LORA_TARGETS, task_type="CAUSAL_LM"))
    trainable = [p for p in model.parameters() if p.requires_grad]
    return model, dict(host_checkpoint_layers=switched, trainable_params=sum(p.numel() for p in trainable),
                       lora_tensors=len(trainable), compile=a.compile, experts=a.experts)


def init_adapter(model, path: str, rank: int, alpha: int) -> dict:
    """D-402: a second phase starts from a finished adapter (a PEFT folder): its LoRA weights, with a fresh optimizer
    and its own schedule over new examples. A checkpoint in --out still wins (it was trained from these weights)."""
    from peft import set_peft_model_state_dict
    from safetensors.torch import load_file
    cfg = json.load(open(f"{path}/adapter_config.json"))
    if (cfg.get("r"), cfg.get("lora_alpha")) != (rank, alpha):
        raise SystemExit(f"{path} is r {cfg.get('r')} alpha {cfg.get('lora_alpha')}, this run r {rank} alpha {alpha}")
    sd = load_file(f"{path}/adapter_model.safetensors")
    res = set_peft_model_state_dict(model, sd)
    missing = [k for k in getattr(res, "missing_keys", []) if "lora_" in k]
    unexpected = list(getattr(res, "unexpected_keys", []))
    if missing or unexpected:
        raise SystemExit(f"{path} does not fit this model: {len(missing)} LoRA weights missing, "
                         f"{len(unexpected)} unexpected (e.g. {(missing + unexpected)[:3]})")
    return dict(init_adapter=path, tensors=len(sd))


def reply_loss(model, ids: torch.Tensor, n_prompt: int, device) -> torch.Tensor:
    x = ids.to(device, torch.long).unsqueeze(0)
    keep = x.shape[1] - n_prompt + 1                        # the last prompt position predicts the first answer token
    out = model(input_ids=x, logits_to_keep=keep, use_cache=False)
    logits = out.logits[:, :-1, :].float()
    return F.cross_entropy(logits.reshape(-1, logits.shape[-1]), x[:, n_prompt:].reshape(-1))


PAD_ID = 0


def batch_reply_loss(model, rs: list, device) -> torch.Tensor:
    """D-403: several examples in one pass, each padded on the right to the longest; one loss an example, the mean over
    its own answer tokens, as reply_loss. The model is causal (attention, DeltaNet, the convolution and the n-gram
    lookup read only earlier positions), so padding after an example never reaches it, and padding is in no loss.
    Logits are kept from the earliest answer position of the batch to the end; each example reads its own span."""
    n = max(len(r["ids"]) for r in rs)
    x = torch.full((len(rs), n), PAD_ID, dtype=torch.long)
    for b, r in enumerate(rs):
        x[b, :len(r["ids"])] = r["ids"].long()
    x = x.to(device)
    start = min(r["n_prompt"] for r in rs) - 1               # the first position whose logits any example needs
    out = model(input_ids=x, logits_to_keep=n - start, use_cache=False)
    losses = []
    for b, r in enumerate(rs):
        p, m = r["n_prompt"], len(r["ids"])
        logits = out.logits[b, p - 1 - start: m - 1 - start, :].float()
        losses.append(F.cross_entropy(logits, x[b, p:m]))
    return torch.stack(losses)


def sort_chunks(rows: list, chunk: int) -> list:
    """D-403: within each run of CHUNK examples (the set's priority order kept between runs), shortest first, so that
    the examples of one step are of like length and pad little"""
    out = []
    for s in range(0, len(rows), chunk):
        out += sorted(rows[s:s + chunk], key=lambda r: len(r["ids"]))
    return out


def micro_batches(step_rows: list, batch_tokens: int, batch_max: int) -> list[list]:
    """D-403: a step's examples, in order, cut into passes of at most BATCH_MAX examples and BATCH_TOKENS padded tokens
    (examples x the longest); an example longer than BATCH_TOKENS goes alone"""
    groups, cur = [], []
    for r in step_rows:
        longest = max([len(r["ids"])] + [len(c["ids"]) for c in cur])
        if cur and (len(cur) >= batch_max or (len(cur) + 1) * longest > batch_tokens):
            groups.append(cur)
            cur = []
        cur.append(r)
    if cur:
        groups.append(cur)
    return groups


def padded_tokens(group: list) -> int:
    return len(group) * max(len(r["ids"]) for r in group)


# ------------------------------------------------------------------------------------------------------- schedule
def lr_at(step: int, total: int, base: float, warmup: float) -> float:
    w = max(1, math.ceil(warmup * total))
    if step < w:
        return base * (step + 1) / w
    return base * 0.5 * (1 + math.cos(math.pi * min(1.0, (step - w) / max(1, total - w))))


# ---------------------------------------------------------------------------------------------------- checkpoints
def checkpoints(out: str) -> list[str]:
    return sorted(glob.glob(f"{out}/ckpt/step-*.pt"))


def save_checkpoint(out: str, model, opt, state: dict, keep: int):
    from peft import get_peft_model_state_dict
    os.makedirs(f"{out}/ckpt", exist_ok=True)
    path = f"{out}/ckpt/step-{state['opt_step']:06d}.pt"
    rng = dict(torch=torch.get_rng_state(), python=random.getstate(),
               cuda=torch.cuda.get_rng_state_all() if torch.cuda.is_available() else None)
    with open(path + ".tmp", "wb") as f:                     # flushed to disk before the rename (D-401)
        torch.save(dict(lora=get_peft_model_state_dict(model), opt=opt.state_dict(), state=state, rng=rng), f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(path + ".tmp", path)
    for old in checkpoints(out)[:-keep]:
        os.remove(old)
    # D-401: a usable adapter beside every checkpoint, so the run's work survives even if no later session comes
    tmp = f"{out}/adapter-latest.tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    model.save_pretrained(tmp)
    json.dump(dict(opt_step=state["opt_step"], total_steps=state["total_steps"], next_example=state["next_example"]),
              open(f"{tmp}/step.json", "w"))
    shutil.rmtree(f"{out}/adapter-latest", ignore_errors=True)
    os.replace(tmp, f"{out}/adapter-latest")
    return path


def load_checkpoint(path: str, model, opt):
    from peft import set_peft_model_state_dict
    ck = torch.load(path, map_location="cpu", weights_only=False)
    set_peft_model_state_dict(model, ck["lora"])
    opt.load_state_dict(ck["opt"])
    torch.set_rng_state(ck["rng"]["torch"])
    random.setstate(ck["rng"]["python"])
    if ck["rng"].get("cuda") and torch.cuda.is_available():
        torch.cuda.set_rng_state_all(ck["rng"]["cuda"])
    return ck["state"]


# ----------------------------------------------------------------------------------------------------------- train
def held_out_loss(model, rows: list, device) -> dict:
    model.eval()
    losses = []
    with torch.no_grad():
        for r in rows:
            losses.append(float(reply_loss(model, r["ids"], r["n_prompt"], device)))
    model.train()
    return dict(n=len(losses), mean=sum(losses) / max(1, len(losses)),
                by_task={t: sum(l for l, r in zip(losses, rows) if r["task"] == t) /
                         max(1, sum(r["task"] == t for r in rows)) for t in sorted({r["task"] for r in rows})})


def train(a):
    os.makedirs(a.out, exist_ok=True)
    device = a.device
    rows = a.rows if getattr(a, "rows", None) is not None else tokenized(a.data, a.out, a.src, "train.jsonl")
    if a.pick_tokens:                                        # benchmarks: the real example nearest each length
        want = [int(x) for x in a.pick_tokens.split(",")]
        rows = [min(rows, key=lambda r: abs(len(r["ids"]) - n)) for n in want for _ in range(a.pick_repeat)]
    if a.max_examples:
        rows = rows[:a.max_examples]
    data_key = a.data_key
    if a.batch_tokens:                                       # D-403: like lengths together, so a pass pads little
        rows = sort_chunks(rows, a.sort_chunk)
        data_key = f"{a.data_key}|sorted{a.sort_chunk}"
    total_steps = math.ceil(len(rows) / a.accum)
    model, info = (a.model, {}) if getattr(a, "model", None) is not None else \
        load_model(a.src, a.layers, device, nf4=a.nf4, small_ngram=a.small_ngram, shard_dir=a.shard_dir, dtype=a.torch_dtype,
                   keep_shards=a.keep_shards)
    model, pinfo = prepare(model, a)
    info.update(pinfo)
    if a.init_adapter:                                       # D-402: phase 2 from phase 1's adapter
        info.update(init_adapter(model, a.init_adapter, a.rank, a.alpha))
        say("initialised from", a.init_adapter)
    params = [p for p in model.parameters() if p.requires_grad]
    opt = torch.optim.AdamW(params, lr=a.lr, betas=(0.9, 0.999), weight_decay=0.0)
    state = dict(next_example=0, opt_step=0, total_steps=total_steps, examples=len(rows), data=data_key)
    ck = [] if a.fresh else checkpoints(a.out)
    for path in reversed(ck):                                # D-401: newest first; one cut short falls back a step
        try:
            loaded = load_checkpoint(path, model, opt)
        except Exception as e:                               # noqa: BLE001 - a truncated or unsynced file
            say(f"checkpoint {path} unreadable ({type(e).__name__}: {e}); trying the one before")
            continue
        if loaded.get("data") != data_key or loaded["examples"] != len(rows):
            raise SystemExit(f"{path} was made from other data ({loaded.get('data')}, {loaded['examples']} examples): "
                             f"use another --out, or --fresh")
        state = loaded
        total_steps = state["total_steps"]                   # D-401: a schedule cut by the deadline stays cut
        say(f"resumed from {path}: optimizer step {state['opt_step']} of {total_steps}, "
            f"example {state['next_example']} of {len(rows)}")
        break
    else:
        if ck:
            raise SystemExit(f"no checkpoint in {a.out}/ckpt could be read: start again with --fresh, or another --out")
    # D-401: the time box is kept across sessions in OUT/budget.json, so a resume spends only what is left
    budget_path = f"{a.out}/budget.json"
    sessions = [] if a.fresh or not os.path.exists(budget_path) else json.load(open(budget_path))["sessions"]
    sessions.append(dict(start=T_START, last=time.time()))
    if a.deadline_minutes:
        write_json(budget_path, dict(deadline_minutes=a.deadline_minutes, sessions=sessions))
        say(f"time box: {budget_used(sessions, time.time(), T_START) / 60:.1f} of {a.deadline_minutes} min used "
            f"over {len(sessions)} session(s)")
    steady = list(state.get("steady_seconds", []))
    log = open(f"{a.out}/train_log.jsonl", "a", encoding="utf-8")
    model.train()
    last_save = time.time()
    W.CKPT["gpu_budget"] = int(a.ckpt_gpu_gib * 2**30)
    if a.preflight and state["next_example"] < len(rows):
        # D-314: the longest example's forward and backward once, before any step (no optimizer step; gradients
        # dropped): memory too tight for it fails here, in the first minutes, not hours later where the example falls
        if a.batch_tokens:                                   # D-403: the heaviest pass the plan makes
            g = max((m for s in range(state["next_example"], len(rows), a.accum)
                     for m in micro_batches(rows[s:s + a.accum], a.batch_tokens, a.batch_max)), key=padded_tokens)
        else:
            g = [max(rows, key=lambda x: len(x["ids"]))]
        r = g[0]
        W.CKPT.update(used=0, gpu_bytes=0, host_bytes=0)
        if torch.cuda.is_available():
            torch.cuda.reset_peak_memory_stats()
        t = time.time()
        if a.batch_tokens:
            batch_reply_loss(model, g, device).sum().backward()
        else:
            reply_loss(model, r["ids"], r["n_prompt"], device).backward()
        opt.zero_grad(set_to_none=True)
        info["preflight"] = dict(qid=r["qid"], examples=len(g), tokens=padded_tokens(g), seconds=round(time.time() - t, 1),
                                 peak_gib=round(torch.cuda.max_memory_allocated() / 2**30, 2)
                                 if torch.cuda.is_available() else None,
                                 ckpt_gpu_gib=round(W.CKPT["gpu_bytes"] / 2**30, 2),
                                 ckpt_host_gib=round(W.CKPT["host_bytes"] / 2**30, 2), host_rss_gib=host_rss_gib())
        say("preflight (the longest example, no step):", info["preflight"])
    i = state["next_example"]
    first = True
    session_steps = 0

    def cut(total_steps: int) -> int:                        # the schedule shrinks to the steps the budget holds
        if not a.deadline_minutes:
            return total_steps
        sessions[-1]["last"] = time.time()
        write_json(budget_path, dict(deadline_minutes=a.deadline_minutes, sessions=sessions))
        fit = fit_steps(state["opt_step"], total_steps, steady, budget_used(sessions, time.time(), T_START),
                        a.deadline_minutes * 60, a.deadline_reserve_minutes * 60)
        if fit < total_steps:
            say(f"deadline: {fit} of {total_steps} steps fit ({a.deadline_minutes} min over every session, "
                f"{a.deadline_reserve_minutes} kept for saving and the held-out loss)")
            state.update(total_steps=fit, deadline_cut=True)
        return min(total_steps, fit)

    total_steps = cut(total_steps)                           # a resume past the budget saves and evaluates at once
    while i < len(rows) and state["opt_step"] < total_steps:
        t_step = time.time()
        step_rows = rows[i: i + a.accum]
        for g in opt.param_groups:
            g["lr"] = lr_at(state["opt_step"], total_steps, a.lr, a.warmup)
        acc = 0.0
        if a.batch_tokens:                                   # D-403: the step's examples in a few padded passes
            for g in micro_batches(step_rows, a.batch_tokens, a.batch_max):
                W.CKPT.update(used=0, gpu_bytes=0, host_bytes=0)
                if torch.cuda.is_available():
                    torch.cuda.reset_peak_memory_stats()
                    torch.cuda.synchronize()
                t = time.time()
                losses = batch_reply_loss(model, g, device)
                (losses.sum() / len(step_rows)).backward()
                if torch.cuda.is_available():
                    torch.cuda.synchronize()
                sec = time.time() - t
                acc += float(losses.detach().sum()) / len(step_rows)
                for r, loss in zip(g, losses.detach().tolist()):
                    log.write(json.dumps(dict(
                        example=i, qid=r["qid"], task=r["task"], tokens=len(r["ids"]),
                        answer=len(r["ids"]) - r["n_prompt"], loss=round(loss, 5), seconds=round(sec / len(g), 2),
                        batch=len(g), batch_tokens=padded_tokens(g), batch_seconds=round(sec, 2),
                        opt_step=state["opt_step"], lr=opt.param_groups[0]["lr"],
                        peak_gib=round(torch.cuda.max_memory_allocated() / 2**30, 2)
                        if torch.cuda.is_available() else None,
                        ckpt_gpu_gib=round(W.CKPT["gpu_bytes"] / 2**30, 3),
                        ckpt_host_gib=round(W.CKPT["host_bytes"] / 2**30, 3), host_rss_gib=host_rss_gib()
                    )) + "\n")
                    i += 1
                log.flush()
        for r in ([] if a.batch_tokens else step_rows):
            W.CKPT.update(used=0, gpu_bytes=0, host_bytes=0)
            if torch.cuda.is_available():
                torch.cuda.reset_peak_memory_stats()
                torch.cuda.synchronize()
            t = time.time()
            loss = reply_loss(model, r["ids"], r["n_prompt"], device)
            (loss / len(step_rows)).backward()
            if torch.cuda.is_available():
                torch.cuda.synchronize()
            if first and a.grads_out:                        # the first example's loss and gradients, to compare
                torch.save(dict(loss=float(loss), grads={n: p.grad.detach().float().cpu() for n, p in
                                                          model.named_parameters() if p.grad is not None}), a.grads_out)
            first = False
            acc += float(loss) / len(step_rows)
            log.write(json.dumps(dict(
                example=i, qid=r["qid"], task=r["task"], tokens=len(r["ids"]), answer=len(r["ids"]) - r["n_prompt"],
                loss=round(float(loss), 5), seconds=round(time.time() - t, 2), opt_step=state["opt_step"],
                lr=opt.param_groups[0]["lr"],
                peak_gib=round(torch.cuda.max_memory_allocated() / 2**30, 2) if torch.cuda.is_available() else None,
                ckpt_gpu_gib=round(W.CKPT["gpu_bytes"] / 2**30, 3), ckpt_host_gib=round(W.CKPT["host_bytes"] / 2**30, 3),
                host_rss_gib=host_rss_gib()
            )) + "\n")
            log.flush()
            i += 1
        if a.step_grads_out and state["opt_step"] == 0:      # D-403 tests: the first step's gradients, unclipped
            torch.save(dict(loss=acc, grads={n: p.grad.detach().float().cpu() for n, p in model.named_parameters()
                                             if p.grad is not None}), a.step_grads_out)
        torch.nn.utils.clip_grad_norm_(params, a.clip)
        opt.step()
        opt.zero_grad(set_to_none=True)
        if torch.cuda.is_available() and hasattr(torch._C, "_host_emptyCache"):
            # D-314: the host checkpoint pins buffers of a new size every example; the pinned cache settled at ~1.8x
            # a step's buffers on the L4 (30 random sizes): emptied every optimizer step, so host memory stays one
            # step's worth beside the n-gram table
            torch._C._host_emptyCache()
        session_steps += 1
        if session_steps > 1:                                # each session's first step compiles: left out
            steady.append(time.time() - t_step)
        state.update(next_example=i, opt_step=state["opt_step"] + 1, last_loss=acc, steady_seconds=steady[-64:])
        total_steps = cut(total_steps)
        say(f"step {state['opt_step']}/{total_steps}  examples {i}/{len(rows)}  loss {acc:.4f}  "
            f"lr {opt.param_groups[0]['lr']:.2e}")
        if a.stop_after_steps and state["opt_step"] >= a.stop_after_steps:
            save_checkpoint(a.out, model, opt, state, a.keep)
            say("stopped after", state["opt_step"], "steps (--stop-after-steps)")
            return dict(info, state=state, stopped=True)
        if time.time() - last_save >= a.ckpt_minutes * 60 or i >= len(rows) or state["opt_step"] >= total_steps:
            say("checkpoint", save_checkpoint(a.out, model, opt, state, a.keep))
            last_save = time.time()
    model.save_pretrained(f"{a.out}/adapter")
    summary = dict(info, state=state, adapter=f"{a.out}/adapter")
    if a.data and os.path.exists(f"{a.data}/heldout.jsonl") and not a.no_eval:
        ev = held_out_loss(model, tokenized(a.data, a.out, a.src, "heldout.jsonl"), device)
        open(f"{a.out}/eval.jsonl", "a").write(json.dumps(dict(opt_step=state["opt_step"], **ev)) + "\n")
        summary["heldout"] = ev
    json.dump(summary, open(f"{a.out}/summary.json", "w"), indent=1, default=str)
    say("done", json.dumps(summary, default=str)[:2000])
    return summary


def args(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=("train", "tokenize", "eval"))
    ap.add_argument("--data", help="the assembly: train.jsonl, heldout.jsonl")
    ap.add_argument("--out", required=True, help="checkpoints, logs, adapter (Google Drive)")
    ap.add_argument("--src", default="/content/q4src", help="config, tokenizer and (streamed) shards")
    ap.add_argument("--shard-dir", help="read shards from here instead of downloading them")
    ap.add_argument("--keep-shards", action="store_true", help="keep downloaded shards (benchmarks run the model again)")
    ap.add_argument("--device", default="cuda:0")
    ap.add_argument("--layers", type=int, default=40)
    ap.add_argument("--small-ngram", action="store_true", help="tests: a small random n-gram table")
    ap.add_argument("--experts-dtype", default="nf4", choices=("nf4", "bf16"))
    ap.add_argument("--dtype", default="bf16", choices=("bf16", "fp32"), help="tests: fp32 is the precision reference")
    ap.add_argument("--experts", default="grouped", choices=("loop", "sorted", "grouped"))
    ap.add_argument("--expert-group", type=int, default=32)
    ap.add_argument("--compile", default="residual", choices=("none", "residual", "layer"),
                    help="D-313: residual measured on the L4: -17% a step, less memory, within bf16 rounding of eager")
    ap.add_argument("--ckpt-gpu-gib", type=float, default=24.0, help="layer inputs kept on the GPU, the rest on host")
    ap.add_argument("--rank", type=int, default=16)
    ap.add_argument("--alpha", type=int, default=16)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--warmup", type=float, default=0.03)
    ap.add_argument("--accum", type=int, default=16)
    ap.add_argument("--clip", type=float, default=1.0)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--ckpt-minutes", type=float, default=30)
    ap.add_argument("--keep", type=int, default=2)
    ap.add_argument("--max-examples", type=int, default=0, help="tests: the first N examples only")
    ap.add_argument("--deadline-minutes", type=float, default=0, help="D-401: stop where the budget ends (from start)")
    ap.add_argument("--deadline-reserve-minutes", type=float, default=10, help="kept for the adapter and held-out loss")
    ap.add_argument("--pick-tokens", help="benchmarks: e.g. 16384,29273: the real example nearest each length")
    ap.add_argument("--pick-repeat", type=int, default=3, help="benchmarks: each picked example this many times")
    ap.add_argument("--stop-after-steps", type=int, default=0, help="tests: checkpoint and stop after N steps")
    ap.add_argument("--grads-out", help="tests: the first example's loss and LoRA gradients")
    ap.add_argument("--fresh", action="store_true", help="ignore existing checkpoints in --out")
    ap.add_argument("--no-eval", action="store_true")
    ap.add_argument("--batch-tokens", type=int, default=0,
                    help="D-403: examples of like length in one pass, up to this many padded tokens (0: one at a time)")
    ap.add_argument("--batch-max", type=int, default=8, help="D-403: at most this many examples in one pass")
    ap.add_argument("--sort-chunk", type=int, default=64, help="D-403: examples sorted by length within each run of N")
    ap.add_argument("--step-grads-out", help="tests: the first optimizer step's gradients before clipping")
    ap.add_argument("--init-adapter", help="D-402: start from this finished adapter (PEFT folder), fresh optimizer")
    ap.add_argument("--no-preflight", dest="preflight", action="store_false",
                    help="skip the longest example's trial forward/backward at the start (D-314)")
    a = ap.parse_args(argv)
    a.nf4 = a.experts_dtype == "nf4"
    a.torch_dtype = dict(bf16=torch.bfloat16, fp32=torch.float32)[a.dtype]
    a.data_key = sha256(f"{a.data}/train.jsonl")[:16] if a.data and os.path.exists(f"{a.data}/train.jsonl") else None
    return a


def main(argv=None):
    a = args(argv)
    if a.what == "tokenize":
        for name in ("train.jsonl", "heldout.jsonl"):
            tokenized(a.data, a.out, a.src, name)
        return 0
    if a.what == "eval":
        model, _ = load_model(a.src, a.layers, a.device, nf4=a.nf4, small_ngram=a.small_ngram, shard_dir=a.shard_dir,
                              keep_shards=a.keep_shards)
        model, _ = prepare(model, a)
        from peft import set_peft_model_state_dict
        ck = checkpoints(a.out)[-1]
        set_peft_model_state_dict(model, torch.load(ck, map_location="cpu", weights_only=False)["lora"])
        ev = held_out_loss(model, tokenized(a.data, a.out, a.src, "heldout.jsonl"), a.device)
        print(json.dumps(dict(checkpoint=ck, **ev)))
        return 0
    train(a)
    return 0


if __name__ == "__main__":
    with contextlib.suppress(KeyboardInterrupt):
        raise SystemExit(main())
