# SUPERSEDED (D-278, owner 6 Dec 2026): the writer is Qwen4-35B-A3B for everything. This tool trained, smoke-tested or served
# Qwen3.8-27B and is kept as the record of the runs that used it. The Qwen4 path: docs/FINETUNE-QWEN4.md, tools/kaggle/qwen4_probe_*.py,
# tools/kaggle/gen_smoke_kernel.py (its default writer is Qwen4).
# Kaggle kernel (D-252): how fast can the writer (Qwen3.8-27B Q4_K_M, llama.cpp) run on Kaggle's 2x T4 WITHOUT changing
# what it writes? Every configuration serves the SAME pinned GGUF, the SAME prompts (real training prompts, untrimmed),
# the SAME request (json_schema response_format, temperature 0, thinking off, max_tokens 2000), so its replies can be
# compared word for word with the baseline's. Only lossless levers are tried:
#   split mode (layer = today's; row / tensor = both cards on every layer), physical batch size (prefill),
#   parallel slots with continuous batching (several answers per weight read), and speculative decoding
#   (n-gram drafts from the prompt, the model's own MTP head) whose drafts the model itself verifies.
# Pushed by `tools/kaggle/kg.sh smokepush NAME DATASET speed_kernel.py`; DATASET holds prompts.jsonl
# (tools/kaggle/speed_export.py) and config.json {"configs": [{name, build, flags, parallel, ctx}], "budget_s"}.
# A configuration may carry k (tries per prompt: the first at temperature 0, the rest at `temperature` with seeds 1..k-1,
# as gen_smoke_kernel.py generates; one slot answers all tries of a prompt) and n (only the first n prompts).
# config.json "builds" {name: commit} pins a build.
# Output out/results.json: per configuration the server flags, the builds' commits, per reply the text, usage, timings
# and seconds, the configuration's wall time and throughput, GPU memory, the server log's speculative statistics.
import concurrent.futures as cf
import glob
import json
import os
import re
import signal
import subprocess
import time
import traceback
import urllib.request

OUT = "/kaggle/working/out"
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, "run.log"), "a")
REPO, FILE, REV = "ggml-org/Qwen3.8-27B-GGUF", "Qwen3.8-27B-Q4_K_M.gguf", "c1869413dece09109e55b7dcc2c77ef382b0d0bd"
ALIAS = "qwen3.8-27b-q4km"
BUILDS = {"pinned": "f6d944f6d5d3fd08e21414811d592a68d1f2c558",   # the build every pilot and smoke used (D-203)
          "master": None}                                       # today's master, its commit recorded
res = {"configs": {}, "builds": {}}


def say(*a):
    m = time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a)
    print(m, flush=True)
    LOG.write(m + "\n")
    LOG.flush()


def sh(cmd, **kw):
    say("$", cmd[:220])
    return subprocess.run(cmd, shell=True, capture_output=True, text=True, **kw)


def save():
    json.dump(res, open(os.path.join(OUT, "results.json"), "w"), ensure_ascii=False, indent=1)


def gpu_mem():
    return sh("nvidia-smi --query-gpu=index,memory.used,memory.total --format=csv,noheader").stdout.strip().splitlines()


def build(name, commit):
    d = f"/kaggle/tmp/llama-{name}"
    r = sh(f"git clone -q https://github.com/ggml-org/llama.cpp {d}" + (f" && git -C {d} checkout -q {commit}" if commit else ""))
    assert r.returncode == 0, r.stderr[-2000:]
    head = sh(f"git -C {d} rev-parse HEAD").stdout.strip()
    flags = ("-DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=75 -DGGML_CUDA_NO_VMM=ON -DLLAMA_CURL=OFF "
             "-DCMAKE_BUILD_TYPE=Release -DCMAKE_LIBRARY_PATH=/usr/local/cuda/lib64/stubs")
    sh(f"cd {d} && cmake -B build {flags} 2>&1 | tail -n 5")
    r = sh(f"cd {d} && cmake --build build -j 4 --target llama-server 2>&1 | tail -n 5")
    exe = f"{d}/build/bin/llama-server"
    assert os.path.exists(exe), r.stdout[-2000:]
    res["builds"][name] = dict(commit=head, exe=exe)
    save()
    return exe


def fetch():
    sh("pip install -q 'huggingface_hub>=0.25'")
    from huggingface_hub import hf_hub_download
    return hf_hub_download(REPO, FILE, revision=REV, local_dir="/kaggle/tmp/model")


def stop(proc):
    try:
        os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
    except ProcessLookupError:
        pass
    proc.wait(timeout=60)
    subprocess.run("pkill -9 -f '[l]lama-server -m' || true", shell=True)


PORT = {"n": 8100}


def serve(exe, path, cfg, logf):
    PORT["n"] += 1
    port = PORT["n"]
    np_ = int(cfg.get("parallel", 1))
    ctx = int(cfg.get("ctx", 32768 * np_))
    cmd = (f"exec {exe} -m {path} --alias {ALIAS} -ngl 999 -c {ctx} -np {np_} --host 127.0.0.1 --port {port} "
           f"--jinja --chat-template-kwargs '{{\"enable_thinking\": false}}' {cfg.get('flags', '')}")
    proc = subprocess.Popen(cmd, shell=True, stdout=open(logf, "w"), stderr=subprocess.STDOUT, start_new_session=True)
    for _ in range(240):
        time.sleep(5)
        if proc.poll() is not None:
            raise RuntimeError("server exited: " + open(logf).read()[-3000:])
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=5) as r:
                if r.status == 200:
                    return proc, port, cmd
        except Exception:                                   # noqa: BLE001
            pass
    stop(proc)
    raise RuntimeError("server never became healthy: " + open(logf).read()[-3000:])


def ask(port, p, j=0, temp=0.7):
    body = {"model": ALIAS, "messages": p["messages"], "max_tokens": 2000, "temperature": 0.0 if j == 0 else temp, "seed": j,
            "chat_template_kwargs": {"enable_thinking": False},
            "response_format": {"type": "json_schema",
                                "json_schema": {"name": "draft", "schema": p["json_schema"], "strict": True}}}
    req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    t = time.time()
    try:
        with urllib.request.urlopen(req, timeout=3600) as r:
            d = json.load(r)
        ch = d["choices"][0]
        return dict(request_id=p["request_id"], k=j, seconds=round(time.time() - t, 1), finish=ch.get("finish_reason"),
                    usage=d.get("usage"), timings=d.get("timings"), text=(ch.get("message") or {}).get("content") or "")
    except Exception as e:                                  # noqa: BLE001
        return dict(request_id=p["request_id"], k=j, seconds=round(time.time() - t, 1), error=repr(e), text="")


def run_config(cfg, exe, path, prompts, budget):
    name = cfg["name"]
    prompts = prompts[: cfg.get("n") or None]
    k, temp = int(cfg.get("k", 1)), float(cfg.get("temperature", 0.7))
    logf = f"{OUT}/server-{name}.log"
    out = dict(cfg=cfg, build=cfg.get("build", "master"))
    res["configs"][name] = out
    t0 = time.time()
    try:
        proc, port, cmd = serve(exe, path, cfg, logf)
    except Exception as e:                                  # noqa: BLE001
        out.update(error=repr(e)[:3000], load_s=round(time.time() - t0, 1))
        say("CONFIG FAILED TO SERVE", name, repr(e)[:300])
        save()
        return
    out.update(cmd=cmd, load_s=round(time.time() - t0, 1), gpu_loaded=gpu_mem())
    conc = int(cfg.get("parallel", 1))
    replies, start = [], time.time()
    try:
        with cf.ThreadPoolExecutor(max_workers=conc) as ex:
            futs, it = set(), iter(prompts)
            def feed():
                if time.time() - start > budget:
                    return False
                p = next(it, None)
                if p is None:
                    return False
                futs.add(ex.submit(lambda q=p: [ask(port, q, j, temp) for j in range(k)]))
                return True
            for _ in range(conc):
                if not feed():
                    break
            while futs:
                done, _ = cf.wait(futs, return_when=cf.FIRST_COMPLETED)
                for f in done:
                    futs.discard(f)
                    for r in f.result():
                        replies.append(r)
                        say(name, r["request_id"], r["k"], r["seconds"], "s",
                            (r.get("usage") or {}).get("completion_tokens"), r.get("error", "")[:200])
                    feed()
                out.update(replies=replies, wall_s=round(time.time() - start, 1))
                save()
    finally:
        out["gpu_after"] = gpu_mem()
        stop(proc)
    log = open(logf, errors="replace").read()
    out["spec_log"] = [l for l in log.splitlines() if re.search(r"draft|accept|spec|checkpoint", l, re.I)][-40:]
    out["log_tail"] = log[-4000:]
    ok = [r for r in replies if not r.get("error")]
    toks = sum((r.get("usage") or {}).get("completion_tokens", 0) for r in ok)
    out.update(n=len(replies), n_ok=len(ok), completion_tokens=toks, wall_s=round(time.time() - start, 1),
               answers_per_hour=round(3600 * len(ok) / max(out["wall_s"], 1), 1))
    say("CONFIG", name, "ok", len(ok), "of", len(replies), "wall", out["wall_s"], "s", out["answers_per_hour"], "answers/h")
    save()


res["gpus"] = gpu_mem()
CFG = json.load(open(glob.glob("/kaggle/input/**/config.json", recursive=True)[0]))
BUILDS.update(CFG.get("builds") or {})
PROMPTS = [json.loads(x) for x in open(glob.glob("/kaggle/input/**/prompts.jsonl", recursive=True)[0], encoding="utf-8")]
res["prompts"] = [p["request_id"] for p in PROMPTS]
say("prompts", len(PROMPTS), "configs", [c["name"] for c in CFG["configs"]])
exes = {}
try:
    for b in sorted({c.get("build", "master") for c in CFG["configs"]}):
        t = time.time()
        exes[b] = build(b, BUILDS[b])
        say("built", b, res["builds"][b]["commit"], round(time.time() - t), "s")
    MODEL = fetch()
    res["model"] = dict(repo=REPO, file=FILE, rev=REV, bytes=os.path.getsize(MODEL))
    for c in CFG["configs"]:
        run_config(c, exes[c.get("build", "master")], MODEL, PROMPTS, float(CFG.get("budget_s", 2400)))
except Exception as e:                                      # noqa: BLE001
    res["fatal"] = repr(e)
    res["trace"] = traceback.format_exc()[-3000:]
    say("FATAL", repr(e))
save()
say("done")
