"""qwen4_lora_gguf_check.py LLAMA_CPP_DIR OUT : the writer's LoRA, converted to GGUF, is applied by llama.cpp exactly as
if it were merged into the weights (D-344, FINETUNE-QWEN4 §8: "convert_lora_to_gguf does not support qwen4exp").

qwen4_train.py saves a PEFT adapter on the text-only model (model.layers.N.{linear_attn.in_proj_qkv, in_proj_z, out_proj,
self_attn.q/k/v/o_proj, mlp.shared_expert.gate/up/down_proj}). llama.cpp's converter reorders the linear-attention value
heads and, in the base model, writes in_proj_qkv and in_proj_z as one tensor; an adapter whose names or row order miss
that is refused, or loads and silently answers as some other model. So the check is numeric, on CPU, on a tiny random
Qwen4 in Qwen's layout with Qwen4's real tokenizer (qwen4_train_check.tiny_checkpoint's shapes, the real vocabulary):

  1. the tiny checkpoint, and a LoRA on it from qwen4_train.py itself (one step, so the names are the trainer's), its
     values then set large and random so the adapter moves the logits visibly
  2. convert_hf_to_gguf.py (base, f32) from LLAMA_CPP_DIR, and convert_qwen4_lora.py (adapter, f32): llama.cpp's
     convert_lora_to_gguf.py with the qkv + gate merge the base has; and the same checkpoint with every LoRA merged
     into its weight (W += alpha/r * B @ A), converted as a plain base
  3. llama-server (LLAMA_CPP_DIR/build-cpu/bin): the base with the adapter loaded unapplied, its scale set per request
     (the field the comparison uses), 0 and 1; and the merged base with no adapter. The top 20 log-probabilities of the
     next token after 40 token ids
  4. reported, not gated: transformers' own Qwen4 (float32) on the same ids, base and merged

Pass: the adapter at scale 1 gives the merged base's top 20 tokens with every log-probability within 1e-4, scale 0
gives the base's, and the adapter visibly moves the output (the top 20 changes, or a shared token moves > 1e-2). Measured 12 Dec 2026 (llama.cpp
8b8de44): 1e-6 at scale 1, 0.0 at scale 0. Against transformers the base agrees within ~5e-3; the merged model agrees as closely on
attention and the shared expert, and less closely when linear-attention values change (llama.cpp's merged-weight model
and its LoRA agree exactly there, so that gap is the two implementations' own, not the adapter's). Prints one JSON
line, exit 1 on a failure. Run with a Python that has torch, transformers==5.26.0, peft, and the real Qwen4 tokenizer
files in --tokenizer.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request

import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qwen4_train as T  # noqa: E402
import qwen4_train_check as C  # noqa: E402

# the real vocabulary and one MTP layer (the converter needs both); what llama.cpp assumes of the real model, scaled to
# the tiny one: the PLE width is the hidden size (2048 and 2048), and interleaved multi-axis rope over part of each head
# (real: head 256, factor .25, sections [11, 11, 10] = 64 / 2; tiny: head 16, factor .5, sections [2, 1, 1] = 8 / 2)
REAL = dict(vocab_size=248320, eos_token_id=248044, mtp_num_hidden_layers=1, ple_embed_dim=64, partial_rotary_factor=0.5,
            rope_parameters=dict(mrope_interleaved=True, mrope_section=[2, 1, 1], partial_rotary_factor=0.5,
                                 rope_theta=10000000, rope_type="default"))


def tiny(d: str, tokenizer: str):
    """qwen4_train_check's tiny Qwen4 with Qwen4's real vocabulary and one MTP layer declared (the converter needs both),
    and the real tokenizer files beside it"""
    from transformers.models.qwen4_moe import configuration_qwen4_moe as cq
    orig = cq.Qwen4MoeConfig.__init__

    def init(self, text_config=None, **kw):
        if isinstance(text_config, dict):
            text_config = {**text_config, **REAL}
        orig(self, text_config=text_config, **kw)
    cq.Qwen4MoeConfig.__init__ = init
    try:
        C.tiny_checkpoint(d)
    finally:
        cq.Qwen4MoeConfig.__init__ = orig
    cfg = json.load(open(f"{d}/config.json"))
    cfg["architectures"] = ["Qwen4MoeForConditionalGeneration"]
    json.dump(cfg, open(f"{d}/config.json", "w"), indent=1)
    for f in ("tiktoken.model", "tokenizer_config.json", "tokenization_qwen4.py", "encoding_qwen4.py"):
        if os.path.exists(f"{tokenizer}/{f}"):
            shutil.copy(f"{tokenizer}/{f}", d)
    shutil.copytree(f"{tokenizer}/tokenizer-compat", f"{d}/tokenizer-compat", dirs_exist_ok=True)


def adapter(d: str, out: str) -> dict:
    """the trainer's adapter (one step: its names, shapes and config), then large random values"""
    from safetensors.torch import load_file, save_file
    T.train(C.A(f"{out}/run", d, model=C.fresh_model(d), rows=C.rows(2), fresh=True))
    src = f"{out}/run/adapter"
    sd = load_file(f"{src}/adapter_model.safetensors")
    g = torch.Generator().manual_seed(11)
    sd = {k: (torch.randn(v.shape, generator=g) * 0.3).contiguous() for k, v in sd.items()}
    os.makedirs(f"{out}/adapter", exist_ok=True)
    save_file(sd, f"{out}/adapter/adapter_model.safetensors", metadata={"format": "pt"})
    shutil.copy(f"{src}/adapter_config.json", f"{out}/adapter/")
    return sd


def merged_reference(d: str, sd: dict, ids: torch.Tensor):
    from transformers import AutoModelForImageTextToText
    cfg = json.load(open(f"{d}/../adapter/adapter_config.json"))
    scale = cfg["lora_alpha"] / cfg["r"]
    ref = AutoModelForImageTextToText.from_pretrained(d, dtype=torch.float32).eval()
    with torch.no_grad():
        base = torch.log_softmax(ref(input_ids=ids, use_cache=False).logits[0, -1], -1)
        params = dict(ref.named_parameters())
        n = 0
        for k in sd:
            if ".lora_A." not in k:
                continue
            mod = k.removeprefix("base_model.model.").replace(".lora_A.weight", "")       # model.layers.N.x.y
            w = params[mod.replace("model.layers.", "model.language_model.layers.", 1) + ".weight"]
            w += scale * sd[k.replace(".lora_A.", ".lora_B.")] @ sd[k]
            n += 1
        tuned = torch.log_softmax(ref(input_ids=ids, use_cache=False).logits[0, -1], -1)
    return base, tuned, n


def convert(llama: str, d: str, out: str) -> dict:
    env = {**os.environ, "PYTHONPATH": f"{llama}/gguf-py"}
    r1 = subprocess.run([sys.executable, f"{llama}/convert_hf_to_gguf.py", d, "--outtype", "f32", "--no-mtp",
                         "--outfile", f"{out}/base.gguf"], capture_output=True, text=True, env=env)
    here = os.path.dirname(os.path.abspath(__file__))
    r2 = subprocess.run([sys.executable, f"{here}/convert_qwen4_lora.py", llama, "--base", d, "--outtype", "f32",
                         "--no-lazy", "--outfile", f"{out}/lora.gguf", f"{out}/adapter"],
                        capture_output=True, text=True, env=env)
    for r, what in ((r1, "base"), (r2, "lora")):
        if r.returncode:
            raise RuntimeError(f"convert {what} failed: {r.stderr[-3000:]}")
    names = [x.split(",")[0].split(":hf-to-gguf:")[-1].strip() for x in r2.stderr.splitlines() if ".lora_a" in x]
    return dict(lora_tensors=len(names) * 2, lora_names=sorted({n.split(".", 2)[2] for n in names}))


def merged_checkpoint(d: str, sd: dict, out: str) -> str:
    """the checkpoint with every LoRA merged into its weight, in Qwen's own layout and file split"""
    from safetensors import safe_open
    from safetensors.torch import save_file
    cfg = json.load(open(f"{out}/adapter/adapter_config.json"))
    scale = cfg["lora_alpha"] / cfg["r"]
    delta = {}
    for k in sd:
        if ".lora_A." in k:
            mod = k.removeprefix("base_model.model.").replace(".lora_A.weight", "")
            delta[mod.replace("model.layers.", "model.language_model.layers.", 1) + ".weight"] = \
                scale * sd[k.replace(".lora_A.", ".lora_B.")] @ sd[k]
    m = f"{out}/merged"
    shutil.copytree(d, m)
    hit = 0
    for f in glob.glob(f"{m}/*.safetensors"):
        with safe_open(f, "pt") as s:
            t = {k: s.get_tensor(k) for k in s.keys()}
        if any(k in delta for k in t):
            hit += sum(k in delta for k in t)
            save_file({k: (v + delta[k] if k in delta else v).contiguous() for k, v in t.items()}, f,
                      metadata={"format": "pt"})
    assert hit == len(delta), (hit, len(delta))
    return m


def served(llama: str, model: str, lora: str | None, scales: tuple, ids: list, log: str, port: int) -> dict:
    srv = glob.glob(f"{llama}/build-cpu/bin/llama-server")[0]
    args = [srv, "-m", model, "-c", "512", "-np", "1", "--port", str(port), "--host", "127.0.0.1", "-t", "4"]
    if lora:
        args += ["--lora", lora, "--lora-init-without-apply"]
    p = subprocess.Popen(args, stdout=open(log, "w"), stderr=subprocess.STDOUT)
    try:
        for _ in range(120):
            time.sleep(1)
            if p.poll() is not None:
                raise RuntimeError("llama-server exited: " + open(log).read()[-3000:])
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as r:
                    if r.status == 200:
                        break
            except Exception:                                   # noqa: BLE001
                pass
        res = {}
        for scale in scales:
            body = dict(prompt=ids, n_predict=1, n_probs=20, temperature=0, cache_prompt=False,
                        post_sampling_probs=False)
            if lora:
                body["lora"] = [dict(id=0, scale=scale)]
            req = urllib.request.Request(f"http://127.0.0.1:{port}/completion", data=json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=120) as r:
                d = json.load(r)
            res[scale] = {int(t["id"]): float(t["logprob"]) for t in d["completion_probabilities"][0]["top_logprobs"]}
        return res
    finally:
        p.kill()
        p.wait()


def same(a: dict, b: dict) -> dict:
    return dict(same_top=set(a) == set(b), max_abs_err=max(abs(a[i] - b[i]) for i in a if i in b) if set(a) & set(b) else None)


def compare(ref: torch.Tensor, got: dict) -> dict:
    want = set(torch.topk(ref, len(got)).indices.tolist())
    err = max(abs(float(ref[i]) - lp) for i, lp in got.items())
    return dict(same_top=want == set(got), max_abs_err=err)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("llama")
    ap.add_argument("out")
    ap.add_argument("--tokenizer", default="/mnt/e/nizam-data/q4idx")
    a = ap.parse_args()
    shutil.rmtree(a.out, ignore_errors=True)
    os.makedirs(a.out)
    d = f"{a.out}/ckpt"
    tiny(d, a.tokenizer)
    sd = adapter(d, a.out)
    conv = convert(a.llama, d, a.out)
    m = merged_checkpoint(d, sd, a.out)
    env = {**os.environ, "PYTHONPATH": f"{a.llama}/gguf-py"}
    r = subprocess.run([sys.executable, f"{a.llama}/convert_hf_to_gguf.py", m, "--outtype", "f32", "--no-mtp",
                        "--outfile", f"{a.out}/merged.gguf"], capture_output=True, text=True, env=env)
    if r.returncode:
        raise RuntimeError("convert merged failed: " + r.stderr[-3000:])
    ids = torch.randint(1000, 200000, (1, 40), generator=torch.Generator().manual_seed(3))
    lo = served(a.llama, f"{a.out}/base.gguf", f"{a.out}/lora.gguf", (0.0, 1.0), ids[0].tolist(),
                f"{a.out}/server-lora.log", 8191)
    mg = served(a.llama, f"{a.out}/merged.gguf", None, (1.0,), ids[0].tolist(), f"{a.out}/server-merged.log", 8192)[1.0]
    bs = served(a.llama, f"{a.out}/base.gguf", None, (1.0,), ids[0].tolist(), f"{a.out}/server-base.log", 8193)[1.0]
    base, tuned, merged = merged_reference(d, sd, ids)
    r = dict(conv, lora_pairs=merged, lora_vs_merged=same(lo[1.0], mg), unapplied_vs_base=same(lo[0.0], bs))
    common = set(mg) & set(bs)                # a large adapter can replace the whole top 20
    r["adapter_effect"] = dict(top20_shared=len(common),
                               max_shared_shift=max((abs(mg[i] - bs[i]) for i in common), default=None))
    moved = len(common) < len(mg) or (r["adapter_effect"]["max_shared_shift"] or 0) > 1e-2
    r["transformers"] = dict(base=compare(base, bs), merged=compare(tuned, mg))
    r["ok"] = (r["lora_vs_merged"]["same_top"] and r["lora_vs_merged"]["max_abs_err"] < 1e-4
               and r["unapplied_vs_base"]["same_top"] and r["unapplied_vs_base"]["max_abs_err"] < 1e-4
               and moved and merged * 2 == len(sd)
               and "attn_qkv_gate.weight.lora_a" in conv["lora_names"])
    print(json.dumps(r))
    return 0 if r["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
