# Colab A100 driver for the training rows of FINETUNE-QWEN4 §7 (D-272 §7c: a T4 cannot run fla's DeltaNet backward).
# Stages: env, install, encoding (one real example; longer rungs repeat its prompt: memory and time depend on length,
# not wording), cut (layers 0-3, real weights), qsacheck, train ladder to 57,726 tokens, slope, loss, resume.
# One measurement per worker process. Writes /content/work/out/probe.json; last log line PROBE-DONE.
import glob, json, os, re, shutil, subprocess, sys, time, traceback

OUT, TMP, DATA = "/content/work/out", "/content/tmp", "/content/data"
for d in (OUT, TMP):
    os.makedirs(d, exist_ok=True)
LOG = open(f"{OUT}/run.log", "a")
REPO, REV = "Qwen/Qwen4-35B-A3B", "849378c"
SRC, CUT = f"{TMP}/q4src", f"{TMP}/q4cut"
CUT_SHARDS = [f"model-000{i:02d}-of-00033.safetensors" for i in (11, 12, 13, 31, 32, 33)]
NGRAM_BASE = 4099
LADDER = (2048, 8192, 16384, 29273, 40960, 57726)
res = {"stages": {}, "note": "rungs above the real example's length repeat its prompt tokens (synthetic length)"}


def say(*a):
    m = time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a)
    print(m, flush=True)
    LOG.write(m + "\n")
    LOG.flush()


def sh(cmd):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True)


def save():
    json.dump(res, open(f"{OUT}/probe.json", "w"), ensure_ascii=False, indent=1, default=str)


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


def env():
    res["env"] = dict(gpus=sh("nvidia-smi --query-gpu=name,memory.total,compute_cap --format=csv,noheader").stdout.strip(),
                      ram_mib=free_mib(), cpus=os.cpu_count(), disk_free_gib=round(shutil.disk_usage(TMP).free / 2**30, 1),
                      python=sys.version.split()[0])
    say(res["env"])


def install():
    pins = ("transformers==5.26.0 peft==0.22.0 bitsandbytes==0.50.2 accelerate flash-linear-attention==0.6.1 "
            "tiktoken safetensors 'huggingface_hub>=0.25' sentencepiece")
    r = sh(f"pip install -q {pins} 2>&1 | tail -n 3")
    say(r.stdout[-800:])
    r = sh(f"{sys.executable} -c \"import importlib.metadata as m, torch; "
           f"print({{p: m.version(p) for p in ('torch','transformers','peft','bitsandbytes','flash-linear-attention','triton')}}, "
           f"torch.version.cuda, torch.cuda.is_bf16_supported())\"")
    res["versions"] = r.stdout.strip() or r.stderr[-1500:]
    say(res["versions"])


def _ids(x):
    if hasattr(x, "keys"):
        x = x["input_ids"]
    x = list(x)
    return list(x[0]) if x and isinstance(x[0], (list, tuple)) else x


def encoding():
    """the compat Jinja template (what llama.cpp serves), thinking off: example 0 is the real example; example 1 is the
    same at 57,726 tokens, its prompt tokens repeated (the answer real), for the ladder"""
    from huggingface_hub import snapshot_download
    snapshot_download(REPO, revision=REV, local_dir=SRC,
                      allow_patterns=["*.json", "*.py", "*.md", "tiktoken.model", "tokenizer-compat/*"])
    from transformers import PreTrainedTokenizerFast
    tc = json.load(open(f"{SRC}/tokenizer-compat/tokenizer_config.json"))
    compat = PreTrainedTokenizerFast(tokenizer_file=f"{SRC}/tokenizer-compat/tokenizer.json")
    tmpl = tc.get("chat_template") or open(glob.glob(f"{SRC}/tokenizer-compat/*.jinja")[0]).read()
    ex = json.load(open(f"{DATA}/ex.json", encoding="utf-8"))
    msgs = ex["messages"]
    p = _ids(compat.apply_chat_template(msgs[:2], chat_template=tmpl, tokenize=True, add_generation_prompt=True,
                                        enable_thinking=False))
    a = compat(msgs[2]["content"] + "<|im_end|>", add_special_tokens=False)["input_ids"]
    n_long = LADDER[-1] - len(a)
    body = p[:-8]
    longp = (body * (n_long // len(body) + 1))[:n_long - 8] + p[-8:]
    out = [dict(qid=ex["qid"], ids=p + a, n_prompt=len(p)), dict(qid=ex["qid"] + "-x", ids=longp + a, n_prompt=len(longp))]
    json.dump(out, open(f"{TMP}/examples_tok.json", "w"))
    res["encoding"] = dict(prompt_tokens=len(p), answer_tokens=len(a), long_tokens=len(longp) + len(a))
    say(res["encoding"])


def cut():
    import torch
    from huggingface_hub import hf_hub_download
    from safetensors import safe_open
    from safetensors.torch import save_file
    t = time.time()
    for f in CUT_SHARDS:
        hf_hub_download(REPO, f, revision=REV, local_dir=SRC)
    res["download_seconds"] = round(time.time() - t)
    say("shards downloaded", res["download_seconds"], "s")
    cfg = json.load(open(f"{SRC}/config.json"))
    tx = cfg["text_config"]
    tx["num_hidden_layers"], tx["layer_types"] = 4, tx["layer_types"][:4]
    tx["ngram_vocab_size_base"] = NGRAM_BASE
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
    res["cut"] = dict(tensors=len(tensors), bytes=os.path.getsize(f"{CUT}/model.safetensors"))
    say(res["cut"])


def worker(*args, timeout=5400):
    cmd = [sys.executable, f"{DATA}/w.py", *map(str, args)]
    t = time.time()
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return dict(ok=False, error=f"timeout after {timeout}s", args=list(map(str, args)))
    line = next((l for l in reversed(p.stdout.splitlines()) if l.startswith("RESULT ")), None)
    r = json.loads(line[7:]) if line else dict(ok=False, error="no result", rc=p.returncode,
                                                stderr=p.stderr[-3000:], stdout=p.stdout[-2000:])
    r["wall_seconds"] = round(time.time() - t, 1)
    r["args"] = list(map(str, args))
    steps = r.get("steps") or []
    say("worker", args, "->", r.get("ok"), r.get("error", "")[:300] if not r.get("ok") else "",
        [(s["seconds"], s["peak_alloc_gib"], round(s["loss"], 3)) for s in steps])
    return r


def qsacheck():
    res["qsacheck"] = worker("qsacheck", "--example", 0, "--tokens", 2048)


def train():
    runs = res.setdefault("train_runs", [])
    for mode in ("plain", "offload"):
        for n in LADDER:
            r = worker("train", "--layers", 4, "--example", 1, "--mode", mode, "--steps", 2, "--tokens", n)
            runs.append(r)
            save()
            if not r.get("ok"):
                break
    for layers in (1, 2):
        for n in (16384, 57726):
            runs.append(worker("train", "--layers", layers, "--example", 1, "--mode", "plain", "--steps", 2,
                               "--tokens", n))
            save()
    res["loss_run"] = worker("train", "--layers", 4, "--example", 0, "--mode", "plain", "--steps", 6, "--lr", "2e-4")
    save()
    ck = f"{TMP}/ck.pt"
    res["resume_a"] = worker("train", "--layers", 4, "--example", 0, "--mode", "plain", "--steps", 3, "--lr", "2e-4",
                             "--save", ck)
    res["resume_b"] = worker("train", "--layers", 4, "--example", 0, "--mode", "plain", "--steps", 3, "--lr", "2e-4",
                             "--resume", ck)


stage("env", env)
stage("install", install)
stage("encoding", encoding)
stage("cut", cut)
if res["stages"].get("cut", {}).get("ok") and res["stages"].get("encoding", {}).get("ok"):
    stage("qsacheck", qsacheck)
    stage("train", train)
res["env_end"] = dict(ram_mib=free_mib(), disk_free_gib=round(shutil.disk_usage(TMP).free / 2**30, 1))
save()
say("PROBE-DONE")
