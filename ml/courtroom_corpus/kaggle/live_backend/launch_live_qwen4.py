"""Launch Nomosphere's live backend on Kaggle with the project's writer, Qwen4-35B-A3B (D-333).

    python launch_live_qwen4.py --kernel <user>/nq-courtroom-qwen4 --connection-file ~/.nq/kaggle_tunnel_connection.json --launch

The job builds the pinned llama.cpp server for the T4 (sm_75), fetches the writer's pinned 4-bit build
(ggml-org/Qwen4-35B-A3B-GGUF Q4_K_M, D-278; its n-gram table kept in host RAM), serves it across both T4s with
thinking off, puts serve_qwen4.py (the courtroom's /ready and /v1/generate contract) in front of it, and opens a
Cloudflare quick tunnel, printing NQ_LIVE_TUNNEL=<url> as launch_live_qwen.py does. The kernel is private. A new token
is made for every launch and kept only in the connection file outside the repository; Kaggle's stored source holds
its SHA-256 digest only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import secrets
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from kaggle_cli import kaggle  # noqa: E402

# pinned as the writer is served elsewhere (tools/kaggle/gen_smoke_kernel.py, D-267, D-278)
LLAMA_CPP = "8b8de44c287ae2390adbb7a6d7e251f514602c43"
REPO, REV = "ggml-org/Qwen4-35B-A3B-GGUF", "06c1bf24df22f0045948928730f4ac8169a81f30"
FILES = [f"Qwen4-35B-A3B-Q4_K_M-0000{i}-of-00003.gguf" for i in (1, 2, 3)]
ALIAS = "qwen4-35b-a3b-q4km"
# D-364: 65,536, the context every golden-dev answer run was measured at (answer_layer_run.py, precedent_e2e.py). At
# 32,768 a law + judgment prompt could not fit: 3 of the 82 golden-dev B1 prompts are longer. One slot of 65,536 fits
# the T4 pair (the A1 run held two: 12.3 and 11.8 GB peak of 15 GB); nothing is trimmed to fit (owner rule).
CTX = 65536
# D-388: four slots share the one 65,536-token KV pool (-kvu), so the situation judge's calls are answered together and
# two readers' writers overlap; a single long writer prompt still has the whole pool. NQ_SLOTS=1 is the old server.
SLOTS = int(os.environ.get("NQ_SLOTS", "4"))
# D-346: the writer's shipped fine-tune (nizam/generation/writer_adapter.py), read from the account's private dataset
# <user>/nizam-writer-lora, its sha256 checked before the server starts, loaded unapplied: only the writer's requests turn
# it on, so the courtroom answers from the base model as before. --no-lora serves the base alone.
# D-392: the writer's batch sizes. NQ_BATCH: "default" (llama.cpp's own), "B/UB" (-b B -ub UB), or "auto" (the fastest
# configuration of the in-session benchmark whose text is identical to the first's). NQ_BENCH_PROMPTS: a JSON file of
# writer prompts (.scratch/export_bench392.py) to measure NQ_BENCH_CONFIGS on, in order, before the server opens.
SERVE_BATCH = os.environ.get("NQ_BATCH", "default")
BENCH_PROMPTS = os.environ.get("NQ_BENCH_PROMPTS", "")
BENCH_CONFIGS = os.environ.get("NQ_BENCH_CONFIGS", "default,2048/1024,2048/2048,4096/4096,default")
LORA_DATASET = "nizam-writer-lora"
LORA_FILE = "writer-lora-assembly6-step198.gguf"
LORA_SHA256 = "25e15a176a4a3a836480c2bd4682694fa11b776027e1f07bc8cb7b2dc61647f2"
# D-401: the courtroom adapter, beside the writer's on the same model (one copy serves both). NQ_COURT_LORA=FILE@SHA256
# attaches <user>/nizam-court-lora, checks the file's sha256 before the server starts and loads it unapplied; only a
# courtroom request naming it ("adapter": "court") turns it on. Unset: the session is exactly as before.
COURT_LORA_DATASET = "nizam-court-lora"


def court_lora(value: str | None = None) -> tuple[str, str]:
    """(file, sha256) of the courtroom adapter, or ("", "") when none is asked for"""
    v = (os.environ.get("NQ_COURT_LORA", "") if value is None else value).strip()
    if not v:
        return "", ""
    file, sep, sha = v.rpartition("@")
    if not sep or not re.fullmatch(r"[A-Za-z0-9._-]+\.gguf", file) or not re.fullmatch(r"[0-9a-f]{64}", sha.lower()):
        raise SystemExit("NQ_COURT_LORA must be FILE.gguf@SHA256 (D-401)")
    return file, sha.lower()

JOB = r'''
import os, pathlib, re, subprocess, sys, threading, time, traceback, urllib.request
os.environ["PYTHONIOENCODING"] = "utf-8"
def sh(cmd):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if r.returncode:
        print(r.stdout[-2000:], r.stderr[-2000:], flush=True)
        raise RuntimeError("failed: " + cmd[:120])
    return r.stdout
print("NQ_STAGE=installing", flush=True)
sh(sys.executable + " -m pip install -q fastapi uvicorn 'pydantic>=2' 'huggingface_hub>=0.25'")
sh("wget -q https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64 -O /kaggle/working/cloudflared && chmod +x /kaggle/working/cloudflared")
print("NQ_STAGE=building_llama_cpp", flush=True)
sh("git clone -q https://github.com/ggml-org/llama.cpp /kaggle/tmp/llama.cpp && git -C /kaggle/tmp/llama.cpp checkout -q @LLAMA_CPP@")
# Kaggle's image has the CUDA toolkit but no linkable driver library: VMM off, the toolkit's link stubs on the path
sh("cd /kaggle/tmp/llama.cpp && cmake -B build -DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=75 -DGGML_CUDA_NO_VMM=ON "
   "-DLLAMA_CURL=OFF -DCMAKE_BUILD_TYPE=Release -DCMAKE_LIBRARY_PATH=/usr/local/cuda/lib64/stubs > /dev/null "
   "&& cmake --build build -j 4 --target llama-server > /dev/null")
# D-396: a second build with llama.cpp's CUDA VMM memory pool, only when the benchmark asks for "vmm". The legacy pool
# (GGML_CUDA_NO_VMM) cudaMallocs whenever a step needs a larger scratch buffer than it holds; VMM grows one reserved
# range instead. VMM links the driver library. The image's CUDA toolkit has none CMake can find (D-396's first session:
# "CUDA::cuda_driver ... target was not found"), so the driver's own libcuda, which the GPUs run on, is found on the
# machine and named to CMake; a stub only when no real one is found
import json
VMM_OK = False
if any(c.split(":")[-1].split("*")[0] == "vmm" for c in "@BENCH_CONFIGS@".split(",") if c):
    try:
        found = sh("ldconfig -p 2>/dev/null | grep -oE '/[^ ]*libcuda\\.so(\\.1)?$' || true").split()
        found += sh("find / \\( -path /proc -o -path /sys -o -path /kaggle \\) -prune -o -name 'libcuda.so*' -print "
                    "2>/dev/null | head -30 || true").split()
        found = list(dict.fromkeys(found))
        # the driver the GPUs run on first (D-396's session found it under /usr/local/nvidia beside Julia's copies)
        real = sorted((f for f in found if "stub" not in f), key=lambda f: not f.startswith("/usr/local/nvidia/"))
        lib = (real or found or [""])[0]
        print("NQ_VMM_LIBCUDA=" + json.dumps({"found": found, "using": lib}), flush=True)
        if not lib:
            raise RuntimeError("no libcuda on this machine")
        sh("cd /kaggle/tmp/llama.cpp && cmake -B build-vmm -DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=75 -DGGML_CUDA_NO_VMM=OFF "
           "-DCUDA_cuda_driver_LIBRARY=" + lib + " -DLLAMA_CURL=OFF -DCMAKE_BUILD_TYPE=Release "
           "-DCMAKE_LIBRARY_PATH=/usr/local/cuda/lib64/stubs > /tmp/vmm-cmake.log 2>&1 "
           "|| (tail -40 /tmp/vmm-cmake.log; exit 1)")
        sh("cd /kaggle/tmp/llama.cpp && cmake --build build-vmm -j 4 --target llama-server > /tmp/vmm-build.log 2>&1 "
           "|| (tail -40 /tmp/vmm-build.log; exit 1)")
        for b in ("build", "build-vmm"):
            # which pool each binary has: ggml's own device line ("VMM: yes/no") and the linked driver library
            print("NQ_VMM_CHECK=" + json.dumps({"build": b, "devices": sh(
                "/kaggle/tmp/llama.cpp/" + b + "/bin/llama-server --list-devices 2>&1 | grep -iE 'vmm|device' | head -6 || true"),
                "libcuda": sh("ldd /kaggle/tmp/llama.cpp/" + b + "/bin/*.so 2>/dev/null | grep -i 'libcuda\\.' | sort -u || true")}), flush=True)
        VMM_OK = True
    except Exception as exc:
        print("NQ_VMM_BUILD_FAILED=" + repr(exc)[:300], flush=True)
print("NQ_STAGE=fetching_qwen4", flush=True)
from huggingface_hub import hf_hub_download
paths = [hf_hub_download("@REPO@", f, revision="@REV@", local_dir="/kaggle/tmp/model") for f in @FILES@]
lora_arg = ""
if "@LORA_FILE@":
    import glob, hashlib
    found = sorted(glob.glob("/kaggle/input/**/@LORA_FILE@", recursive=True))
    if not found:
        raise RuntimeError("the writer's adapter @LORA_FILE@ is not in the attached dataset")
    h = hashlib.sha256()
    with open(found[0], "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    if h.hexdigest() != "@LORA_SHA256@":
        raise RuntimeError("the writer's adapter has sha256 " + h.hexdigest() + ", not the shipped one")
    lora_arg = " --lora " + found[0] + " --lora-init-without-apply"
    print("NQ_STAGE=writer_adapter_checked", flush=True)
if "@COURT_LORA_FILE@":
    import glob, hashlib
    found = sorted(glob.glob("/kaggle/input/**/@COURT_LORA_FILE@", recursive=True))
    if not found:
        raise RuntimeError("the courtroom adapter @COURT_LORA_FILE@ is not in the attached dataset")
    h = hashlib.sha256()
    with open(found[0], "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    if h.hexdigest() != "@COURT_LORA_SHA256@":
        raise RuntimeError("the courtroom adapter has sha256 " + h.hexdigest() + ", not the pinned one")
    lora_arg = lora_arg.replace(" --lora-init-without-apply", "") + " --lora " + found[0] + " --lora-init-without-apply"
    print("NQ_STAGE=court_adapter_checked", flush=True)
BASE_CMD = ("exec /kaggle/tmp/llama.cpp/build/bin/llama-server -m " + paths[0] + " --alias @ALIAS@ -ngl 999 --split-mode layer "
            "-c @CTX@ -np @SLOTS@ -kvu --host 127.0.0.1 --port 8080 --jinja -ot per_layer_token_embd=CPU "
            "--lazy-mode off --load-mode none "
            "--chat-template-kwargs '{\"enable_thinking\": false}'" + lora_arg)
# D-394: the writer-speed techniques measured in the session's benchmark, by name; each is only flags on the same
# model, the same LoRA, the same context and slots. "ple-gpu" keeps the per-layer token embeddings on the GPUs
TECH = {"default": "", "lm-none": " --load-mode none", "lm-mlock": " --load-mode mmap+mlock", "ple-gpu": "",
        "ngram-mod": " --spec-type ngram-mod --spec-ngram-mod-n-match 24 --spec-ngram-mod-n-min 48 --spec-ngram-mod-n-max 64",
        "ngram-simple": " --spec-type ngram-simple --spec-draft-n-max 64",
        "ngram-map-k": " --spec-type ngram-map-k --spec-draft-n-max 64",
        "mtp": " --spec-type draft-mtp", "vmm": "",
        # D-397: the per-layer token embeddings (11.6 GB, kept in host RAM) are read from disk row by row on demand
        # under llama.cpp's default --lazy-mode auto (any such tensor over 4 GiB), so a token's first read in a
        # server's life waited on the disk. Serving now reads the whole table into RAM at start (BASE_CMD:
        # --lazy-mode off --load-mode none; first reads 461 -> 872 tok/s median, text byte-identical);
        # "lazyoff" is that serving setting by its benchmark name, "lazy-auto" the old default, for re-measuring
        "lazyoff": "", "lazy-auto": "",
        # D-400: the experts of the first N layers kept in host RAM (llama.cpp --n-cpu-moe), to learn how much GPU
        # memory that frees and what it costs in reading and writing speed, for a smaller serving GPU
        "ncmoe4": " --n-cpu-moe 4", "ncmoe8": " --n-cpu-moe 8", "ncmoe16": " --n-cpu-moe 16",
        "ncmoe24": " --n-cpu-moe 24"}
def parse_cfg(cfg):
    """[cold:]NAME[*PASSES]: NAME a TECH key or 'B/UB'; cold: the model's files evicted from the page cache first"""
    cold = cfg.startswith("cold:")
    name = cfg[5:] if cold else cfg
    passes = 1
    if "*" in name:
        name, n = name.split("*")
        passes = int(n)
    return cold, name, passes
def batch_flags(cfg):
    """the flags a configuration adds: a TECH name, or 'B/UB' (-b B -ub UB)"""
    name = parse_cfg(cfg)[1]
    if name in TECH:
        return TECH[name]
    b, ub = name.split("/")
    return " -b " + str(int(b)) + " -ub " + str(int(ub))
def evict(paths_):
    """drop the model files' pages from the page cache (posix_fadvise DONTNEED; no privilege needed), so the next
    server starts as cold as a fresh session"""
    for f in paths_:
        fd = os.open(f, os.O_RDONLY)
        try:
            os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
        finally:
            os.close(fd)
def resident():
    """the share of the model files in the page cache (fincore), or None"""
    try:
        out = sh("fincore -b -n -o RES,SIZE " + " ".join(paths))
        res = sum(int(l.split()[0]) for l in out.split("\n") if l.strip())
        size = sum(int(l.split()[1]) for l in out.split("\n") if l.strip())
        return round(res / size, 3) if size else None
    except Exception:
        return None
def start_llama(cfg, log="/kaggle/working/llama.log"):
    cmd = BASE_CMD + batch_flags(cfg)
    if parse_cfg(cfg)[1] == "ple-gpu":
        cmd = cmd.replace(" -ot per_layer_token_embd=CPU", "")
    if parse_cfg(cfg)[1] == "lazy-auto":
        cmd = cmd.replace(" --lazy-mode off --load-mode none", "")
    if parse_cfg(cfg)[1] == "vmm":
        if not VMM_OK:
            return None
        cmd = cmd.replace("/llama.cpp/build/bin/", "/llama.cpp/build-vmm/bin/")
    proc = subprocess.Popen(cmd, shell=True, stdout=open(log, "a"), stderr=subprocess.STDOUT,
                            start_new_session=True)
    deadline = time.time() + 25 * 60
    while True:
        if proc.poll() is not None:
            print(open(log).read()[-3000:], flush=True)
            return None
        try:
            if urllib.request.urlopen("http://127.0.0.1:8080/health", timeout=5).status == 200:
                return proc
        except Exception:
            pass
        if time.time() > deadline:
            raise TimeoutError("llama-server did not become ready within 25 minutes")
        time.sleep(5)
def stop_llama(proc):
    import signal
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except Exception:
        pass
    try:
        proc.wait(timeout=120)
    except Exception:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.wait()
    time.sleep(5)
def gpu_used():
    try:
        return [int(x) for x in sh("nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits").split()]
    except Exception:
        return []
serve_cfg = "@SERVE_BATCH@"
BENCH = "@BENCH@"
if BENCH:
    # D-392: the writer's batch sizes measured on this session's own GPUs, before it serves: the same six golden-dev
    # writer prompts (D-391's INV-3 record, sent exactly as the writer sent them) under each configuration in turn,
    # llama.cpp's own timings, the text compared with the first configuration's, the peak memory per card
    import base64, hashlib, json, statistics, zlib
    prompts = json.loads(zlib.decompress(base64.b64decode(BENCH)).decode("utf-8"))
    results = {}
    print("NQ_STAGE=bench", flush=True)
    # D-394: the GPUs' clocks, power, temperature and throttle reasons, one sample a second for the whole benchmark
    clock_log = open("/kaggle/working/gpu_clocks.csv", "w")
    clocks = subprocess.Popen("nvidia-smi --query-gpu=timestamp,index,clocks.sm,clocks.mem,power.draw,temperature.gpu,"
                              "pstate,clocks_event_reasons.active --format=csv,noheader,nounits -lms 1000",
                              shell=True, stdout=clock_log, stderr=subprocess.STDOUT)
    import datetime
    def clock_summary(t0_, t1_):
        """median SM clock, power and max temperature per GPU between two moments (nvidia-smi's own local timestamps)"""
        try:
            rows_ = [l.split(", ") for l in open("/kaggle/working/gpu_clocks.csv").read().splitlines() if l.count(", ") >= 7]
        except Exception:
            return None
        a_, b_ = datetime.datetime.fromtimestamp(t0_), datetime.datetime.fromtimestamp(t1_)
        per = {}
        for r in rows_:
            try:
                at = datetime.datetime.strptime(r[0].strip(), "%Y/%m/%d %H:%M:%S.%f")
            except ValueError:
                continue
            if a_ <= at <= b_:
                g = per.setdefault(r[1], {"sm": [], "temp": [], "power": [], "reasons": set()})
                try:
                    g["sm"].append(float(r[2])); g["temp"].append(float(r[5])); g["power"].append(float(r[4]))
                except ValueError:
                    pass
                g["reasons"].add(r[7].strip())
        return {k: {"sm_median": statistics.median(v["sm"]) if v["sm"] else None, "temp_max": max(v["temp"]) if v["temp"] else None,
                    "power_median": statistics.median(v["power"]) if v["power"] else None, "reasons": sorted(v["reasons"])[:4]}
                for k, v in per.items()}
    out_file = open("/kaggle/working/bench_out.jsonl", "w", encoding="utf-8")
    for n, cfg in enumerate("@BENCH_CONFIGS@".split(",")):
        cold, name, passes = parse_cfg(cfg)
        if cold:
            evict(paths)
        res_before = resident()
        t_load = time.time()
        proc = start_llama(cfg, "/kaggle/working/llama-bench.log")
        load_s = round(time.time() - t_load, 1)
        if proc is None:
            print("NQ_BENCH=" + json.dumps({"run": n, "cfg": cfg, "started": False}), flush=True)
            continue
        flags = sh("grep -E 'n_batch|n_ubatch' /kaggle/working/llama-bench.log | tail -2 || true").strip().replace("\n", " | ")
        notes = sh("grep -iE 'buffer size|spec|draft|mtp|nextn|recurrent|not supported|warn|error' /kaggle/working/llama-bench.log "
                   "| tail -25 || true").strip().split("\n")
        print("NQ_BENCH_LOG=" + json.dumps({"run": n, "cfg": cfg, "lines": [l[:240] for l in notes]}), flush=True)
        # D-397: the server's start log kept whole (tensor placement, lazy reads), and the host's memory once started
        sh("cp /kaggle/working/llama-bench.log /kaggle/working/llama-start-" + str(n) + ".log || true")
        print("NQ_BENCH_MEM=" + json.dumps({"run": n, "cfg": cfg, "free_m": sh("free -m | sed -n 2p || true").strip(),
                                            "lazy": sh("grep -iE 'lazy|prefetch|load.mode|buffer size|n_layer|n_expert|offload' "
                 "/kaggle/working/llama-bench.log | head -30 || true")}), flush=True)
        sh(": > /kaggle/working/llama-bench.log")
        lora = json.load(urllib.request.urlopen("http://127.0.0.1:8080/lora-adapters", timeout=30))
        lid = [a["id"] for a in lora if str(a.get("path", "")).endswith("@LORA_FILE@")]
        peak = gpu_used()
        stop_poll = threading.Event()
        def poll_mem():
            global peak
            while not stop_poll.wait(1):
                peak = [max(a, b) for a, b in zip(peak, gpu_used())] or peak
        threading.Thread(target=poll_mem, daemon=True).start()
        for p_pass, p in [(k, q) for k in range(passes) for q in prompts]:
            body = {"model": "@ALIAS@", "messages": p["messages"], "max_tokens": 2000, "temperature": 0.0,
                    "response_format": {"type": "json_schema", "json_schema": {"name": "draft", "schema": p["schema"], "strict": True}},
                    "chat_template_kwargs": {"enable_thinking": False}, "cache_prompt": False}
            if lid:
                body["lora"] = [{"id": lid[0], "scale": 1.0}]
            t = time.time()
            req = urllib.request.Request("http://127.0.0.1:8080/v1/chat/completions", data=json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json"})
            try:
                d = json.load(urllib.request.urlopen(req, timeout=1200))
            except Exception as exc:
                print("NQ_BENCH=" + json.dumps({"run": n, "cfg": cfg, "prompt": p["run"][:8], "error": repr(exc)[:200]}), flush=True)
                continue
            text = d["choices"][0]["message"].get("content") or ""
            tm = d.get("timings") or {}
            row = {"run": n, "cfg": cfg, "pass": p_pass, "prompt": p["run"][:8], "wall_s": round(time.time() - t, 2),
                   "prompt_n": tm.get("prompt_n"), "prompt_ms": tm.get("prompt_ms"), "prompt_tps": tm.get("prompt_per_second"),
                   "gen_n": tm.get("predicted_n"), "gen_ms": tm.get("predicted_ms"), "gen_tps": tm.get("predicted_per_second"),
                   "draft_n": tm.get("draft_n"), "draft_accepted": tm.get("draft_n_accepted"),
                   "sha": hashlib.sha256(text.encode()).hexdigest()[:16], "recorded_same": text == p["recorded"],
                   "finish": d["choices"][0].get("finish_reason"), "clocks": clock_summary(t, time.time())}
            if p_pass == 0:
                results.setdefault(str(n) + ":" + cfg, []).append(row)
            print("NQ_BENCH=" + json.dumps(row), flush=True)
            out_file.write(json.dumps(dict(row, run_id=p["run"], text=text, timings=tm), ensure_ascii=False) + "\n")
            out_file.flush()
        stop_poll.set()
        print("NQ_BENCH=" + json.dumps({"run": n, "cfg": cfg, "flags": flags, "peak_mib": peak, "load_s": load_s,
                                         "resident_before": res_before, "resident_after": resident()}), flush=True)
        stop_llama(proc)
    clocks.terminate()
    out_file.close()
    if "@BENCH_ONLY@":
        print("NQ_STAGE=bench_done", flush=True)
        sys.exit(0)
    if serve_cfg == "auto":
        # the fastest configuration whose six texts are the first configuration's, byte for byte; else the first
        # (results are keyed "run:cfg": a configuration measured twice, first and last, shows the session's drift)
        first = "0:" + "@BENCH_CONFIGS@".split(",")[0]
        ref = [r["sha"] for r in results.get(first, [])]
        def speed(key):
            rows = results.get(key, [])
            return sum(r["prompt_ms"] + r["gen_ms"] for r in rows) if len(rows) == len(prompts) else float("inf")
        same = [k for k in results if len(ref) == len(prompts) and [r["sha"] for r in results[k]] == ref]
        serve_cfg = (min(same, key=speed) if same else first).split(":", 1)[1]
    print("NQ_BENCH_CHOSEN=" + serve_cfg, flush=True)
elif serve_cfg == "auto":
    serve_cfg = "default"
print("NQ_STAGE=starting_qwen4", flush=True)
llama = start_llama(serve_cfg)
if llama is None and BENCH:                  # the port may still be held by the benchmark's last server: once more
    time.sleep(30)
    llama = start_llama(serve_cfg)
if llama is None:
    raise RuntimeError("llama-server exited before becoming ready")
print("NQ_SERVING_BATCH=" + serve_cfg, flush=True)
print("NQ_STAGE=qwen4_ready", flush=True)
os.environ.update({"NQ_KAGGLE_TUNNEL_TOKEN_SHA256": "@TOKEN_SHA256@", "NQ_KAGGLE_MODEL": "Qwen/Qwen4-35B-A3B", "NQ_SLOTS": "@SLOTS@",
                   "NQ_LLAMA_ALIAS": "@ALIAS@", "NQ_GGUF_REVISION": "@REV@",
                   "NQ_COURT_LORA_FILE": "@COURT_LORA_FILE@", "NQ_COURT_LORA_SHA256": "@COURT_LORA_SHA256@"})
pathlib.Path("/kaggle/working/serve_qwen4.py").write_text(@SERVER@, encoding="utf-8")
server = subprocess.Popen([sys.executable, "/kaggle/working/serve_qwen4.py"], env=os.environ.copy())
try:
    for _ in range(60):
        try:
            urllib.request.urlopen("http://127.0.0.1:8000/ready", timeout=2)
        except urllib.error.HTTPError as e:
            if e.code == 401:          # the shim is up and its token check is active
                break
        except Exception:
            pass
        time.sleep(2)
    print("NQ_STAGE=starting_tunnel", flush=True)
    def open_tunnel():
        process = subprocess.Popen(["/kaggle/working/cloudflared", "tunnel", "--url", "http://127.0.0.1:8000"], stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", bufsize=1)
        announced = threading.Event()
        def log_tunnel():
            for line in process.stdout:
                print("CLOUDFLARED " + line.rstrip(), flush=True)
                match = re.search(r"https://[a-z0-9]+(?:-[a-z0-9]+)+\.trycloudflare\.com", line)
                if match:
                    print("NQ_LIVE_TUNNEL=" + match.group(0), flush=True)
                    announced.set()
        threading.Thread(target=log_tunnel, daemon=True).start()
        give_up = time.time() + 90
        while not announced.wait(2):
            if process.poll() is not None or time.time() > give_up:
                process.kill()
                return None
        return process
    for attempt in range(1, 9):
        tunnel = open_tunnel()
        if tunnel:
            break
        pause = min(60 * attempt, 300)
        print(f"NQ_STAGE=tunnel_refused attempt={attempt} retry_in={pause}s", flush=True)
        time.sleep(pause)
    else:
        raise RuntimeError("Cloudflare refused the quick tunnel 8 times")
    while server.poll() is None and tunnel.poll() is None and llama.poll() is None:
        time.sleep(5)
    if server.poll() == 0:
        tunnel.terminate()
        print("NQ_STAGE=stopped_by_request", flush=True)
    else:
        raise RuntimeError("the shim, llama-server or Cloudflare exited unexpectedly")
except Exception:
    traceback.print_exc()
    server.terminate()
    raise
'''


TECH_NAMES = ("default", "lm-none", "lm-mlock", "ple-gpu", "ngram-mod", "ngram-simple", "ngram-map-k", "mtp", "vmm", "lazyoff", "lazy-auto",
              "ncmoe4", "ncmoe8", "ncmoe16", "ncmoe24")   # JOB's TECH
BENCH_ONLY = os.environ.get("NQ_BENCH_ONLY", "") == "1"


def check_cfg(cfg: str) -> str:
    """a benchmark configuration: [cold:]NAME[*PASSES], NAME a technique (TECH_NAMES) or a batch 'B/UB'"""
    cfg = cfg.strip()
    cold = cfg.startswith("cold:")
    name = cfg[5:] if cold else cfg
    passes = ""
    if "*" in name:
        name, n = name.split("*", 1)
        if not n.isdigit() or not 1 <= int(n) <= 4:
            raise ValueError(f"configuration {cfg!r}: passes are 1-4")
        passes = "*" + n
    if name in TECH_NAMES:
        body = name
    else:
        body = check_batch(name)
        if body == "auto":
            raise ValueError("auto is a serving choice, not a benchmark configuration")
    return ("cold:" if cold else "") + body + passes


def check_batch(cfg: str) -> str:
    """'default', 'auto' or 'B/UB' with UB <= B, both powers of two from 64 to 8192; anything else is refused"""
    cfg = cfg.strip()
    if cfg in ("default", "auto"):
        return cfg
    try:
        b, ub = (int(x) for x in cfg.split("/"))
    except ValueError:
        raise ValueError(f"batch configuration {cfg!r} is not 'default', 'auto' or 'B/UB'") from None
    ok = lambda v: 64 <= v <= 8192 and v & (v - 1) == 0
    if not (ok(b) and ok(ub) and ub <= b):
        raise ValueError(f"batch configuration {cfg!r}: B and UB are powers of two, 64-8192, UB <= B")
    return f"{b}/{ub}"


def bench_blob(path: str) -> str:
    """the benchmark prompts, compressed into the job (the kernel is private; they are golden-dev law prompts)"""
    if not path:
        return ""
    import base64
    import zlib
    raw = Path(path).read_bytes()
    json.loads(raw)
    return base64.b64encode(zlib.compress(raw, 9)).decode()


def job_source(token: str, lora: bool = True) -> str:
    """The kernel script: carries the shim's source and the token's digest, never the token."""
    shim = (HERE / "serve_qwen4.py").read_text(encoding="utf-8")
    values = {"@TOKEN_SHA256@": hashlib.sha256(token.encode()).hexdigest(), "@SERVER@": repr(shim),
              "@LLAMA_CPP@": LLAMA_CPP, "@REPO@": REPO, "@REV@": REV, "@FILES@": repr(FILES), "@ALIAS@": ALIAS,
              "@CTX@": str(CTX), "@SLOTS@": str(SLOTS), "@LORA_FILE@": LORA_FILE if lora else "", "@LORA_SHA256@": LORA_SHA256,
              "@COURT_LORA_FILE@": court_lora()[0], "@COURT_LORA_SHA256@": court_lora()[1],
              "@SERVE_BATCH@": check_batch(SERVE_BATCH), "@BENCH@": bench_blob(BENCH_PROMPTS),
              "@BENCH_CONFIGS@": ",".join(check_cfg(c) for c in BENCH_CONFIGS.split(",")),
              "@BENCH_ONLY@": "1" if BENCH_ONLY and BENCH_PROMPTS else ""}
    out = JOB
    for k, v in values.items():
        out = out.replace(k, v)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--kernel", required=True, help="<kaggle-user>/<slug>, on the account whose GPU quota is used")
    parser.add_argument("--timeout-seconds", type=int, default=4 * 3600)
    parser.add_argument("--connection-file", type=Path, required=True)
    parser.add_argument("--launch", action="store_true", help="push the kernel; without it only the connection file is written")
    parser.add_argument("--no-lora", action="store_true",
                        help="serve the base model alone (the writer then needs NIZAM_WRITER_LORA=off), D-346")
    args = parser.parse_args()
    if not 300 <= args.timeout_seconds <= 12 * 3600:
        raise SystemExit("timeout must be between 300 seconds and 12 hours (Kaggle's session limit)")
    connection_file = args.connection_file.expanduser().resolve()
    try:
        connection_file.relative_to(HERE.parents[3].resolve())
    except ValueError:
        pass
    else:
        raise SystemExit("--connection-file must be outside the repository because it stores the tunnel token")

    token = secrets.token_urlsafe(32)
    connection_file.parent.mkdir(parents=True, exist_ok=True)
    connection_file.write_text(json.dumps({"kernel": args.kernel, "token": token, "model": "Qwen/Qwen4-35B-A3B"}),
                               encoding="utf-8")
    if not args.launch:
        print(f"Connection file prepared at {connection_file}. Rerun with --launch.")
        return
    build = HERE / "live_build_qwen4"
    shutil.rmtree(build, ignore_errors=True)
    build.mkdir()
    (build / "run_job.py").write_text(job_source(token, lora=not args.no_lora), encoding="utf-8")
    user = args.kernel.split("/", 1)[0]
    (build / "kernel-metadata.json").write_text(json.dumps({
        "id": args.kernel, "title": args.kernel.rsplit("/", 1)[-1], "code_file": "run_job.py",
        "language": "python", "kernel_type": "script", "is_private": True, "enable_gpu": True,
        "enable_internet": True, "dataset_sources": ([] if args.no_lora else [f"{user}/{LORA_DATASET}"])
                                                    + ([f"{user}/{COURT_LORA_DATASET}"] if court_lora()[0] else []),
        "competition_sources": [], "kernel_sources": [],
        "model_sources": [],
    }, indent=2), encoding="utf-8")
    print(kaggle("kernels", "push", "-p", str(build), "-t", str(args.timeout_seconds), "--accelerator", "NvidiaTeslaT4").strip())
    print(f"Kernel launched. Follow logs with: kaggle kernels logs -f {args.kernel}")


if __name__ == "__main__":
    main()
