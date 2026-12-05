# Kaggle kernel (D-272): can Qwen4-35B-A3B be LoRA-trained on one Colab GPU, and served by llama.cpp with the
# adapter? Every question the Colab run would otherwise discover at a cost is answered here, in pieces, on a free
# 2x T4 (D-270: no rented GPU). Pushed by `tools/kaggle/kg.sh smokepush NAME DATASET qwen4_probe_kernel.py`;
# DATASET holds qwen4_probe_worker.py, examples.jsonl (3 graded SFT examples at the median, p90 and longest length)
# and prompt.json (one policy /8 question with its packet).
#
# Stages (each recorded in out/probe.json, a failure does not stop the next unless it needs its output):
#   env        GPUs, RAM, disk, CPU, library versions
#   build      llama.cpp at the served commit, in the background (llama-server)
#   skeleton   the whole model on the meta device: parameters by group, module names and types for layers 0, 1, 3,
#              every nn.Linear name a LoRA can target
#   encoding   the official encoder (tiktoken) and the compat Jinja template that llama.cpp serves: same ids?
#   cut        layers 0-3 with their real weights (shards 11-13, 31-33, 20.5 GB), the n-gram table replaced by a
#              small random one of the same row shape (the real one is 41 GB in bf16): a 4-layer Qwen4
#   quant      NF4 experts against bf16 experts on real hidden states (worker)
#   train      memory and time of LoRA training at full length: 3 examples x plain/offload, 2-layer runs for the
#              per-layer slope, 6 steps for the loss, fp16, save/resume (worker)
#   parity     HF fp32 against llama.cpp f32 on the 4-layer copy, without and with a LoRA, the LoRA converted by
#              llama.cpp's own script and its merged pairs (attn_qkv + attn_gate) joined as the served GGUF has them
#   prod       a full-size adapter (zero and small random) loaded into the served Q4_K_M: does it load, is the zero
#              adapter identical to no adapter, and what does the adapter cost in speed
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback
import urllib.request

OUT = "/kaggle/working/out"
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, "run.log"), "a")
TMP = "/kaggle/tmp"
os.makedirs(TMP, exist_ok=True)
REPO, REV = "Qwen/Qwen4-35B-A3B", "849378c"
GGUF_REPO, GGUF_REV = "ggml-org/Qwen4-35B-A3B-GGUF", "06c1bf2"
GGUF_FILES = [f"Qwen4-35B-A3B-Q4_K_M-0000{i}-of-00003.gguf" for i in (1, 2, 3)]
LLAMA_CPP = "8b8de44"
LC = f"{TMP}/llama.cpp"
SRC, CUT = f"{TMP}/q4src", f"{TMP}/q4cut"
CUT_SHARDS = [f"model-000{i:02d}-of-00033.safetensors" for i in (11, 12, 13, 31, 32, 33)]
NGRAM_BASE = 4099                     # the cut's n-gram heads: ~4.1k rows each instead of ~10M (row width unchanged)
LORA_RE = re.compile(r"language_model\.layers\.\d+\.(linear_attn\.(in_proj_qkv|in_proj_z|out_proj)"
                     r"|self_attn\.(q_proj|k_proj|v_proj|o_proj)|mlp\.shared_expert\.(gate_proj|up_proj|down_proj))$")
res = {"stages": {}}
DATA = os.path.dirname((glob.glob("/kaggle/input/**/qwen4_probe_worker.py", recursive=True) or ["/x/y"])[0])


def say(*a):
    m = time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a)
    print(m, flush=True)
    LOG.write(m + "\n")
    LOG.flush()


def sh(cmd, **kw):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True, **kw)


def save():
    json.dump(res, open(os.path.join(OUT, "probe.json"), "w"), ensure_ascii=False, indent=1, default=str)


def stage(name, fn):
    t = time.time()
    say("== stage", name)
    try:
        out = fn()
        res["stages"][name] = dict(ok=True, seconds=round(time.time() - t, 1))
        return out
    except Exception as e:                                         # noqa: BLE001
        res["stages"][name] = dict(ok=False, seconds=round(time.time() - t, 1), error=repr(e)[:3000],
                                   trace=traceback.format_exc()[-4000:])
        say("FAILED", name, repr(e)[:500])
        return None
    finally:
        save()


def free_mib():
    m = {}
    for line in open("/proc/meminfo"):
        k, v = line.split(":")
        m[k] = int(v.split()[0]) // 1024
    return dict(total=m["MemTotal"], available=m["MemAvailable"])


# ---------------------------------------------------------------- env, build, install
def env():
    res["env"] = dict(
        gpus=sh("nvidia-smi --query-gpu=name,memory.total,compute_cap --format=csv,noheader").stdout.strip(),
        ram_mib=free_mib(), cpus=os.cpu_count(),
        disk_free_gib={p: round(shutil.disk_usage(p).free / 2**30, 1) for p in (TMP, "/kaggle/working")},
        python=sys.version.split()[0], data_dir=DATA)
    say(res["env"])


def build():
    r = sh(f"git clone -q https://github.com/ggml-org/llama.cpp {LC} && git -C {LC} checkout -q {LLAMA_CPP}")
    assert r.returncode == 0, r.stderr[-2000:]
    flags = ("-DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=75 -DGGML_CUDA_NO_VMM=ON -DLLAMA_CURL=OFF "
             "-DCMAKE_BUILD_TYPE=Release -DCMAKE_LIBRARY_PATH=/usr/local/cuda/lib64/stubs")
    r = sh(f"cd {LC} && cmake -B build {flags} 2>&1 | tail -n 5 && cmake --build build -j 4 --target llama-server "
           "2>&1 | tail -n 5")
    res["build_tail"] = r.stdout[-1500:]
    assert os.path.exists(f"{LC}/build/bin/llama-server"), "llama-server did not build"
    sh(f"tar -czf /kaggle/working/llama-bin-{LLAMA_CPP}-sm75.tgz -C {LC}/build bin")


BUILD = {}


def build_bg():
    t = time.time()
    try:
        build()
        BUILD["ok"] = True
    except Exception as e:                                         # noqa: BLE001
        BUILD["ok"], BUILD["error"] = False, repr(e)[:2000]
    BUILD["seconds"] = round(time.time() - t)


def install():
    pins = ("transformers==5.26.0 peft==0.22.0 bitsandbytes==0.50.2 accelerate flash-linear-attention==0.6.1 "
            "tiktoken safetensors 'huggingface_hub>=0.25' sentencepiece xgrammar")
    r = sh(f"pip install -q {pins} 2>&1 | tail -n 3")
    say(r.stdout[-800:])
    import importlib.metadata as md
    res["versions"] = {}
    for p in ("torch", "transformers", "peft", "bitsandbytes", "accelerate", "flash-linear-attention", "triton",
              "causal-conv1d", "tiktoken"):
        try:
            res["versions"][p] = md.version(p)
        except md.PackageNotFoundError:
            res["versions"][p] = None
    # in a child process: the kernel's own process never opens CUDA (run 1 held GPU memory that llama-server lacked)
    r = sh(f"{sys.executable} -c \"import torch; print(torch.version.cuda, torch.cuda.is_bf16_supported())\"")
    res["versions"]["cuda"], res["bf16_supported"] = (r.stdout.split() + [None, None])[:2]
    say(res["versions"], "bf16", res["bf16_supported"])


# ---------------------------------------------------------------- skeleton
GROUPS = [("routed_experts", r"\.mlp\.experts\."), ("ngram_table", r"ngram_embedding"),
          ("shared_expert", r"\.mlp\.shared_expert(_gate)?\."), ("router", r"\.mlp\.gate\."),
          ("deltanet", r"\.linear_attn\."), ("sparse_attention", r"\.self_attn\."), ("ple_other", r"\.ple\."),
          ("hyper_connections", r"hyper_connection"), ("embed", r"embed_tokens"), ("lm_head", r"^lm_head"),
          ("vision", r"\.visual\."), ("mtp", r"mtp")]


def skeleton():
    import torch
    from transformers import AutoConfig, AutoModelForImageTextToText
    cfg = AutoConfig.from_pretrained(REPO, revision=REV)
    res["config_text_keys"] = {k: v for k, v in cfg.text_config.to_dict().items() if k != "layer_types"}
    res["config_language_model_only"] = getattr(cfg, "language_model_only", None)
    with torch.device("meta"):
        m = AutoModelForImageTextToText.from_config(cfg)
    res["model_class"] = type(m).__name__
    counts = {}
    for n, p in m.named_parameters():
        g = next((g for g, rx in GROUPS if re.search(rx, n)), "other")
        counts[g] = counts.get(g, 0) + p.numel()
    res["params_by_group"] = dict(sorted(counts.items(), key=lambda kv: -kv[1]))
    res["params_total"] = sum(counts.values())
    res["buffers"] = sorted({n.split(".")[-1] for n, _ in m.named_buffers()})
    layers = {}
    for n, mod in m.named_modules():
        mm = re.match(r"model\.language_model\.layers\.(\d+)\.(.*)", n)
        if mm and mm.group(1) in ("0", "1", "3") and mm.group(2):
            shapes = {k: list(v.shape) for k, v in mod.named_parameters(recurse=False)}
            layers.setdefault(mm.group(1), []).append([mm.group(2), type(mod).__name__, shapes])
    res["layer_modules"] = layers
    res["linear_names"] = sorted({n.split(".")[-1] for n, mod in m.named_modules()
                                  if isinstance(mod, torch.nn.Linear) and "language_model" in n})
    targets = {n: (mod.in_features, mod.out_features) for n, mod in m.named_modules()
               if isinstance(mod, torch.nn.Linear) and LORA_RE.search(n)}
    res["lora_target_count"] = len(targets)
    res["lora_params_r16"] = sum(16 * (i + o) for i, o in targets.values())
    say("params", res["params_total"], res["params_by_group"])
    say("lora targets", len(targets), "params r16", res["lora_params_r16"])
    return targets


# ---------------------------------------------------------------- encoding
def load_examples():
    return [json.loads(l) for l in open(f"{DATA}/examples.jsonl", encoding="utf-8")]


def _ids(x):
    """apply_chat_template returns a list, or a BatchEncoding (not a dict subclass) in transformers 5"""
    if hasattr(x, "keys"):
        x = x["input_ids"]
    x = list(x)
    return list(x[0]) if x and isinstance(x[0], (list, tuple)) else x


def encoding():
    """token ids for the worker: the compat Jinja template (what llama.cpp renders) with thinking off; the official
    encoder is compared, not used, because the served model reads the Jinja rendering"""
    from huggingface_hub import snapshot_download
    snapshot_download(REPO, revision=REV, local_dir=SRC,
                      allow_patterns=["*.json", "*.py", "*.md", "tiktoken.model", "tokenizer-compat/*"])
    from transformers import AutoTokenizer, PreTrainedTokenizerFast
    tc = json.load(open(f"{SRC}/tokenizer-compat/tokenizer_config.json"))
    compat = PreTrainedTokenizerFast(tokenizer_file=f"{SRC}/tokenizer-compat/tokenizer.json")
    tmpl = tc.get("chat_template") or open(glob.glob(f"{SRC}/tokenizer-compat/*.jinja")[0]).read()
    out, cmp_ = [], []
    try:
        official = AutoTokenizer.from_pretrained(SRC, trust_remote_code=True)
    except Exception as e:                                         # noqa: BLE001
        official, res["official_tokenizer_error"] = None, repr(e)[:1000]
    for ex in load_examples():
        msgs = ex["messages"]
        p_ids = compat.apply_chat_template(msgs[:2], chat_template=tmpl, tokenize=True, add_generation_prompt=True,
                                           enable_thinking=False)
        p_ids = _ids(p_ids)
        a_ids = compat(msgs[2]["content"] + "<|im_end|>", add_special_tokens=False)["input_ids"]
        full = compat.apply_chat_template(msgs, chat_template=tmpl, tokenize=True, enable_thinking=False)
        full = _ids(full)
        row = dict(qid=ex["qid"], prompt_tokens=len(p_ids), answer_tokens=len(a_ids),
                   full_equals_prompt_plus_answer=(full[:len(p_ids) + len(a_ids)] == p_ids + a_ids))
        if official is not None:
            try:
                o = official.apply_chat_template(msgs[:2], tokenize=True, add_generation_prompt=True,
                                                 enable_thinking=False)
                o = _ids(o)
                row["official_prompt_tokens"] = len(o)
                row["official_equals_compat"] = o == p_ids
                row["first_difference"] = next((i for i, (x, y) in enumerate(zip(o, p_ids)) if x != y), None)
            except Exception as e:                                 # noqa: BLE001
                row["official_error"] = repr(e)[:500]
        cmp_.append(row)
        out.append(dict(qid=ex["qid"], ids=p_ids + a_ids, n_prompt=len(p_ids)))
    res["encoding"] = cmp_
    res["prompt_head_text"] = compat.decode(out[0]["ids"][:40])
    json.dump(out, open(f"{TMP}/examples_tok.json", "w"))
    say(cmp_)
    return out


# ---------------------------------------------------------------- the 4-layer cut
def cut():
    import torch
    from huggingface_hub import hf_hub_download
    from safetensors import safe_open
    from safetensors.torch import save_file
    for f in CUT_SHARDS:
        hf_hub_download(REPO, f, revision=REV, local_dir=SRC)
    say("shards downloaded", shutil.disk_usage(TMP).free // 2**30, "GiB free")
    cfg = json.load(open(f"{SRC}/config.json"))
    t = cfg["text_config"]
    t["num_hidden_layers"], t["layer_types"] = 4, t["layer_types"][:4]
    t["ngram_vocab_size_base"] = NGRAM_BASE
    os.makedirs(CUT, exist_ok=True)
    keep = re.compile(r"^(lm_head\.|model\.language_model\.(embed_tokens|hyper_connection_mixer|norm)\.|"
                      r"model\.language_model\.layers\.[0-3]\.)")
    skip = re.compile(r"ngram_embedding\.shard_|ple_embedding\.(layer_multipliers|ngram_heads_offsets|"
                      r"ngram_heads_vocab_sizes)")
    tensors = {}
    for f in CUT_SHARDS:
        with safe_open(f"{SRC}/{f}", "pt") as s:
            for k in s.keys():
                if keep.match(k) and not skip.search(k):
                    tensors[k] = s.get_tensor(k)
    # the n-gram table and its hash constants, built by transformers' own module for the small base so the HF
    # model, the checkpoint and llama.cpp's converter agree; the table is random (N(0, 0.02)), its row width real
    from transformers import AutoConfig
    from transformers.models.qwen4_moe import modeling_qwen4_moe as mq
    json.dump(cfg, open(f"{CUT}/config.json", "w"), indent=1)
    tcfg = AutoConfig.from_pretrained(CUT).text_config
    ng = mq.Qwen4MoeTextNGramEmbedding(tcfg, tcfg.ple_embed_dim, layer_idx=1, ple_layer_index=0)
    pre = "model.language_model.layers.1.ple.ple_embedding."
    tensors[pre + "layer_multipliers"] = mq._build_layer_multipliers(ng.unigram_vocab_size, ng.ngram_size, 0, ng.seed)
    tensors[pre + "ngram_heads_offsets"] = torch.tensor(ng.head_offsets, dtype=torch.long)
    tensors[pre + "ngram_heads_vocab_sizes"] = torch.tensor(ng.head_vocab_sizes, dtype=torch.long)
    rows, width = ng.ngram_embedding.weight.shape
    parts = tcfg.split_ngram_parts
    assert rows % parts == 0, (rows, parts)
    g = torch.Generator().manual_seed(7)
    table = (torch.randn(rows, width, generator=g) * 0.02).to(torch.bfloat16)
    for i, chunk in enumerate(table.chunk(parts, 0)):
        tensors[f"{pre}ngram_embedding.shard_{i}.weight"] = chunk.contiguous()
    save_file(tensors, f"{CUT}/model.safetensors", metadata={"format": "pt"})
    for f in glob.glob(f"{SRC}/*.json") + glob.glob(f"{SRC}/*.py") + [f"{SRC}/tiktoken.model"]:
        if os.path.basename(f) not in ("config.json", "model.safetensors.index.json"):
            shutil.copy(f, CUT)
    shutil.copytree(f"{SRC}/tokenizer-compat", f"{CUT}/tokenizer-compat", dirs_exist_ok=True)
    res["cut"] = dict(tensors=len(tensors), bytes=os.path.getsize(f"{CUT}/model.safetensors"),
                      ngram_rows=rows, ngram_width=width, real_multipliers=None)
    # the real hash multipliers depend on the seed and the vocabulary, not the base: they must match the original's
    with safe_open(f"{SRC}/model-00033-of-00033.safetensors", "pt") as s:
        real = s.get_tensor(pre + "layer_multipliers")
    res["cut"]["real_multipliers"] = real.tolist() == tensors[pre + "layer_multipliers"].tolist()
    del tensors, table
    for f in CUT_SHARDS:
        os.remove(f"{SRC}/{f}")
    say(res["cut"])


# ---------------------------------------------------------------- worker runs
def worker(*args, timeout=5400):
    cmd = [sys.executable, f"{DATA}/qwen4_probe_worker.py", *map(str, args)]
    t = time.time()
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired as e:
        return dict(ok=False, error=f"timeout after {timeout}s", args=list(map(str, args)),
                    stdout=(e.stdout or b"")[-2000:].decode("utf-8", "replace") if isinstance(e.stdout, bytes)
                    else str(e.stdout)[-2000:])
    line = next((l for l in reversed(p.stdout.splitlines()) if l.startswith("RESULT ")), None)
    r = json.loads(line[7:]) if line else dict(ok=False, error="no result", rc=p.returncode,
                                                stderr=p.stderr[-3000:], stdout=p.stdout[-2000:])
    r["wall_seconds"] = round(time.time() - t, 1)
    r["args"] = list(map(str, args))
    say("worker", args, "->", {k: r.get(k) for k in ("ok", "error", "steps", "weights_on_gpu_gib", "kl_mean")})
    return r


def qsacheck():
    res["qsacheck"] = worker("qsacheck", "--example", 0, "--tokens", 2048)


def quant():
    res["quant"] = worker("quant", "--example", 0, "--tokens", 8192)


LADDER = (2048, 4096, 8192, 12288, 16384, 20480, 29273)


def train():
    """memory against length on the longest example (its whole answer, the prompt's start up to the length): a T4
    holds what it holds, the rest is read off the curve; Colab measures full length. Layers 1, 2 and 4 separate a
    DeltaNet layer, the n-gram layer and the sparse-attention layer"""
    runs = res.setdefault("train_runs", [])
    first = worker("train", "--layers", 4, "--example", 2, "--mode", "offload", "--steps", 2, "--tokens", 2048)
    runs.append(first)
    save()
    if not first.get("ok"):
        return                                                 # nothing longer can work either: the error says why
    for mode in ("offload", "plain"):
        for n in LADDER:
            r = worker("train", "--layers", 4, "--example", 2, "--mode", mode, "--steps", 2, "--tokens", n)
            runs.append(r)
            save()
            if not r.get("ok"):
                break
    for layers in (1, 2):
        for n in (8192, 16384):
            runs.append(worker("train", "--layers", layers, "--example", 2, "--mode", "offload", "--steps", 2,
                               "--tokens", n))
            save()
    res["loss_run"] = worker("train", "--layers", 4, "--example", 0, "--mode", "offload", "--steps", 6,
                             "--lr", "2e-4", "--tokens", 8192)
    save()
    # save after 3 steps, resume in a fresh process for 3 more: the losses must match the 6-step run's 4-6
    ck = f"{TMP}/ck.pt"
    res["resume_a"] = worker("train", "--layers", 4, "--example", 0, "--mode", "offload", "--steps", 3,
                             "--lr", "2e-4", "--tokens", 8192, "--save", ck)
    res["resume_b"] = worker("train", "--layers", 4, "--example", 0, "--mode", "offload", "--steps", 3,
                             "--lr", "2e-4", "--tokens", 8192, "--resume", ck)


# ---------------------------------------------------------------- llama.cpp
PORT = {"n": 8090}


def wait_build():
    while "ok" not in BUILD:
        time.sleep(20)
    res["build"] = dict(BUILD)
    assert BUILD["ok"], BUILD


def serve(model, lora=None, ctx=4096, extra=""):
    PORT["n"] += 1
    port = PORT["n"]
    lo = f"--lora {lora}" if lora else ""
    log = open(f"{OUT}/server-{port}.log", "w")
    cmd = (f"exec {LC}/build/bin/llama-server -m {model} {lo} -ngl 999 --split-mode layer -c {ctx} -np 1 "
           f"--host 127.0.0.1 --port {port} {extra}")
    p = subprocess.Popen(cmd, shell=True, stdout=log, stderr=subprocess.STDOUT)
    for _ in range(360):
        time.sleep(5)
        if p.poll() is not None:
            break
        try:
            if json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=5)).get("status") == "ok":
                return p, port
        except Exception:                                          # noqa: BLE001
            pass
    p.kill()
    tail = open(f"{OUT}/server-{port}.log").read()[-3000:]
    raise RuntimeError(f"server did not start: {tail}")


def stop(p):
    p.terminate()
    try:
        p.wait(60)
    except subprocess.TimeoutExpired:
        p.kill()


def post(port, path, body, timeout=3600):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=timeout))


def llama_steps(port, ids, n=8):
    """greedy continuation with the top-20 log-probabilities at every step"""
    r = post(port, "/completion", dict(prompt=ids, n_predict=n, temperature=0, n_probs=20, cache_prompt=False,
                                        return_tokens=True))
    steps = []
    for c in r.get("completion_probabilities", []):
        tops = c.get("top_logprobs") or c.get("probs") or []
        d = {}
        for t in tops:
            if "logprob" in t:
                d[int(t["id"])] = float(t["logprob"])
            elif "prob" in t and "id" in t:
                import math
                d[int(t["id"])] = math.log(max(float(t["prob"]), 1e-30))
        steps.append(dict(id=int(c.get("id", -1)), top=d))
    return steps


def hf_steps(model, ids, n=8):
    import torch
    seq, steps = list(ids), []
    dev = next(model.parameters()).device
    with torch.no_grad():
        for _ in range(n):
            lo = model(input_ids=torch.tensor([seq], device=dev), logits_to_keep=1, use_cache=False).logits[0, -1]
            lp = torch.log_softmax(lo.float(), -1)
            v, i = lp.topk(20)
            steps.append(dict(id=int(i[0]), top={int(a): float(b) for a, b in zip(i, v)}))
            seq.append(int(i[0]))
    return steps


def compare(a, b):
    """per step: same greedy token, and the largest log-probability difference over the ids both report"""
    rows = []
    for x, y in zip(a, b):
        common = set(x["top"]) & set(y["top"])
        rows.append(dict(same_token=x["id"] == y["id"], common=len(common),
                         max_abs=round(max((abs(x["top"][i] - y["top"][i]) for i in common), default=-1), 5)))
    return dict(same_sequence=[s["id"] for s in a] == [s["id"] for s in b], steps=rows)


def delta_agreement(hb, hl, lb, ll):
    """the adapter's effect on step 0: HF's (lora - base) against llama.cpp's, over ids all four report"""
    common = set(hb[0]["top"]) & set(hl[0]["top"]) & set(lb[0]["top"]) & set(ll[0]["top"])
    dh = [hl[0]["top"][i] - hb[0]["top"][i] for i in common]
    dl = [ll[0]["top"][i] - lb[0]["top"][i] for i in common]
    if len(common) < 3:
        return dict(common=len(common))
    import statistics
    err = [abs(p - q) for p, q in zip(dh, dl)]
    try:
        corr = statistics.correlation(dh, dl)
    except statistics.StatisticsError:
        corr = None
    return dict(common=len(common), corr=corr, mean_abs_effect=statistics.mean(abs(x) for x in dh),
                mean_abs_error=statistics.mean(err), max_abs_error=max(err))


def merge_lora(src, dst, scale_merged=2.0):
    """join the converter's separate attn_qkv / attn_gate LoRA pairs into attn_qkv_gate, as the served GGUF stores
    the base weight (one matmul): A stacked on the rank, B block-diagonal. The rank doubles and llama.cpp scales by
    alpha / rank per tensor, so B is multiplied by 2 to keep the same update"""
    sys.path.insert(0, f"{LC}/gguf-py")
    import numpy as np
    import gguf
    rd = gguf.GGUFReader(src)
    alpha = float(rd.fields["adapter.lora.alpha"].parts[-1][0])
    t = {x.name: np.array(x.data) for x in rd.tensors}
    w = gguf.GGUFWriter(dst, rd.fields["general.architecture"].contents() if hasattr(
        rd.fields["general.architecture"], "contents") else "qwen4exp")
    w.add_type("adapter")
    w.add_string("adapter.type", "lora")
    w.add_float32("adapter.lora.alpha", alpha)
    merged, done = 0, set()
    for name in sorted(t):
        m = re.match(r"(blk\.\d+)\.attn_qkv\.weight\.lora_a$", name)
        if m and f"{m.group(1)}.attn_gate.weight.lora_a" in t:
            b = m.group(1)
            a1, a2 = t[f"{b}.attn_qkv.weight.lora_a"], t[f"{b}.attn_gate.weight.lora_a"]
            b1, b2 = t[f"{b}.attn_qkv.weight.lora_b"], t[f"{b}.attn_gate.weight.lora_b"]
            r1, r2 = a1.shape[0], a2.shape[0]
            bb = np.zeros((b1.shape[0] + b2.shape[0], r1 + r2), dtype=np.float32)
            bb[:b1.shape[0], :r1] = b1.astype(np.float32)
            bb[b1.shape[0]:, r1:] = b2.astype(np.float32)
            w.add_tensor(f"{b}.attn_qkv_gate.weight.lora_a", np.concatenate([a1, a2], 0).astype(a1.dtype))
            w.add_tensor(f"{b}.attn_qkv_gate.weight.lora_b", (bb * scale_merged).astype(b1.dtype))
            done |= {f"{b}.attn_qkv.weight.lora_a", f"{b}.attn_qkv.weight.lora_b",
                     f"{b}.attn_gate.weight.lora_a", f"{b}.attn_gate.weight.lora_b"}
            merged += 1
    for name in sorted(t):
        if name not in done:
            w.add_tensor(name, t[name])
    w.write_header_to_file()
    w.write_kv_data_to_file()
    w.write_tensors_to_file()
    w.close()
    return dict(alpha=alpha, merged_layers=merged, tensors_in=len(t))


def convert(args, timeout=7200):
    env = dict(os.environ, PYTHONPATH=f"{LC}/gguf-py")
    r = subprocess.run(f"cd {LC} && {sys.executable} {args}", shell=True, capture_output=True, text=True, env=env,
                       timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError(f"convert failed: {r.stdout[-1500:]} {r.stderr[-3000:]}")
    return r.stderr[-800:]


def lora_tensors(targets, r, b_std, seed):
    import torch
    g = torch.Generator().manual_seed(seed)
    out = {}
    for name, (i, o) in targets.items():
        out[f"base_model.model.{name}.lora_A.weight"] = torch.randn(r, i, generator=g) / i ** 0.5
        out[f"base_model.model.{name}.lora_B.weight"] = torch.randn(o, r, generator=g) * b_std
    return out


def write_adapter(d, tensors, base, r=16, alpha=32):
    from safetensors.torch import save_file
    os.makedirs(d, exist_ok=True)
    save_file({k: v.contiguous() for k, v in tensors.items()}, f"{d}/adapter_model.safetensors")
    mods = sorted({k.split(".lora_")[0].rsplit(".", 1)[-1] for k in tensors})
    json.dump(dict(peft_type="LORA", r=r, lora_alpha=alpha, target_modules=mods, base_model_name_or_path=base,
                   task_type="CAUSAL_LM", bias="none", fan_in_fan_out=False, lora_dropout=0.0), open(f"{d}/adapter_config.json", "w"))


def parity(examples_tok, targets_full):
    ids = examples_tok[0]["ids"][:512]
    # 1. the HF reference in fp32 across both cards, without and with the adapter, in a worker process
    targets = {n: v for n, v in targets_full.items() if re.search(r"layers\.[0-3]\.", n)}
    write_adapter(f"{TMP}/lora4", lora_tensors(targets, 16, 0.01, seed=11), CUT)
    json.dump(ids, open(f"{TMP}/parity_ids.json", "w"))
    ref = worker("hfref", "--ids", f"{TMP}/parity_ids.json", "--lora", f"{TMP}/lora4", "--out", f"{TMP}/hfref.json")
    res["hfref"] = ref
    assert ref.get("ok"), ref
    h = json.load(open(f"{TMP}/hfref.json"))
    # JSON turns the token-id keys into strings; llama_steps keys are ints (probe 2 compared nothing: common 0)
    hb, hl = ([dict(s, top={int(k): v for k, v in s["top"].items()}) for s in h[x]] for x in ("base", "lora"))
    res["parity_targets"] = len(targets)
    # 2. llama.cpp's own converters, f32 so the comparison is with HF's fp32
    wait_build()
    res["convert_base"] = convert(f"convert_hf_to_gguf.py {CUT} --outtype f32 --no-mtp --outfile {TMP}/cut4.gguf")
    res["convert_lora"] = convert(f"convert_lora_to_gguf.py {TMP}/lora4 --base {CUT} --outtype f32 "
                                  f"--outfile {TMP}/lora4-raw.gguf")
    res["merge_lora"] = merge_lora(f"{TMP}/lora4-raw.gguf", f"{TMP}/lora4.gguf")
    p, port = serve(f"{TMP}/cut4.gguf")
    lb = llama_steps(port, ids)
    stop(p)
    # the converter's output as it is (separate qkv and gate pairs): refused by the merged base, or not?
    try:
        p, port = serve(f"{TMP}/cut4.gguf", lora=f"{TMP}/lora4-raw.gguf")
        res["raw_lora_loads"] = True
        stop(p)
    except RuntimeError as e:
        res["raw_lora_loads"] = False
        res["raw_lora_error"] = str(e)[-600:]
    p, port = serve(f"{TMP}/cut4.gguf", lora=f"{TMP}/lora4.gguf")
    ll = llama_steps(port, ids)
    stop(p)
    res["parity"] = dict(base=compare(hb, lb), lora=compare(hl, ll), lora_effect=delta_agreement(hb, hl, lb, ll),
                         hf_lora_changes_greedy=[s["id"] for s in hb] != [s["id"] for s in hl])
    say(res["parity"])
    for f in ("cut4.gguf",):
        os.remove(f"{TMP}/{f}")


# ---------------------------------------------------------------- the full-size adapter on the served Q4_K_M
def prod(targets):
    from huggingface_hub import hf_hub_download
    paths = [hf_hub_download(GGUF_REPO, f, revision=GGUF_REV, local_dir=f"{TMP}/gguf") for f in GGUF_FILES]
    wait_build()
    variants = {}
    for name, std in (("zero", 0.0), ("small", 0.0005)):
        d = f"{TMP}/lora-{name}"
        write_adapter(d, lora_tensors(targets, 16, std, seed=13), REPO)
        convert(f"convert_lora_to_gguf.py {d} --base-model-id {REPO} --outtype f16 --outfile {d}-raw.gguf")
        variants[name] = dict(merge=merge_lora(f"{d}-raw.gguf", f"{d}.gguf"), bytes=os.path.getsize(f"{d}.gguf"))
    res["prod_adapters"] = variants
    q = json.load(open(f"{DATA}/prompt.json", encoding="utf-8"))
    body = dict(messages=q["messages"], max_tokens=400, temperature=0, seed=1,
                chat_template_kwargs={"enable_thinking": False})
    runs = {}
    for name, lora in (("base", None), ("zero", f"{TMP}/lora-zero.gguf"), ("small", f"{TMP}/lora-small.gguf")):
        try:
            p, port = serve(paths[0], lora=lora, ctx=32768, extra="--jinja -ot per_layer_token_embd=CPU")
            r = post(port, "/v1/chat/completions", body)
            tm = r.get("timings", {})
            runs[name] = dict(text=r["choices"][0]["message"]["content"], prompt_tokens=tm.get("prompt_n"),
                              prefill_tps=tm.get("prompt_per_second"), gen_tps=tm.get("predicted_per_second"),
                              gen_tokens=tm.get("predicted_n"))
            stop(p)
        except Exception as e:                                     # noqa: BLE001
            runs[name] = dict(error=repr(e)[-1500:])
        save()
    res["prod"] = runs
    if "text" in runs.get("base", {}) and "text" in runs.get("zero", {}):
        res["prod_zero_identical"] = runs["base"]["text"] == runs["zero"]["text"]
    if "text" in runs.get("base", {}) and "text" in runs.get("small", {}):
        res["prod_small_differs"] = runs["base"]["text"] != runs["small"]["text"]
    say({k: {kk: vv for kk, vv in v.items() if kk != "text"} for k, v in runs.items()})


# ---------------------------------------------------------------- run
stage("env", env)
threading.Thread(target=build_bg, daemon=True).start()
stage("install", install)
targets = stage("skeleton", skeleton)
toks = stage("encoding", encoding)
stage("cut", cut)
if res["stages"].get("cut", {}).get("ok") and toks:
    stage("qsacheck", qsacheck)
    stage("quant", quant)
    stage("train", train)
    stage("parity", lambda: parity(toks, targets or {}))
if targets:
    stage("prod", lambda: prod(targets))
res["env_end"] = dict(ram_mib=free_mib(), disk_free_gib=round(shutil.disk_usage(TMP).free / 2**30, 1))
save()
say("PROBE-DONE")
