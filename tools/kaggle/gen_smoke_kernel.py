# Kaggle kernel (D-203): can the writer run on Kaggle's 2x T4 with our structured output, and how fast?
# Pushed by `tools/kaggle/kg.sh smokepush NAME DATASET gen_smoke_kernel.py`; DATASET holds prompts.json from
# tools/kaggle/gen_smoke_export.py (real packets, statute text, invented questions).
#
#   1. build llama.cpp's llama-server with CUDA for the T4 (sm_75), recording its commit;
#   2. fetch the pinned 4-bit build of the writer (D-278: ggml-org/Qwen4-35B-A3B-GGUF, Q4_K_M, three files; its n-gram
#      table kept in host RAM) and serve it across both GPUs, thinking off;
#   3. send every prompt exactly as nizam.generation.providers.openai_compat does: messages, the inlined json_schema
#      response_format, temperature 0, chat_template_kwargs {enable_thinking: false}; no tools;
#   4. write out/results.json: per prompt the raw reply, finish reason, token counts, seconds, tokens/s; the served
#      model id, peak GPU memory, the llama.cpp commit. Grading is done locally, through the real T0, renderer and T1.
import concurrent.futures as cf
import glob
import json
import os
import subprocess
import threading
import time
import traceback
import urllib.request

OUT = "/kaggle/working/out"
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, "run.log"), "a")
# the writer (owner, 6 Dec 2026, D-278: Qwen4-35B-A3B replaces Qwen3.8-27B for everything), as qwen4p8 served it
REPO, FILE, REV = ("ggml-org/Qwen4-35B-A3B-GGUF", "Qwen4-35B-A3B-Q4_K_M-00001-of-00003.gguf",
                   "06c1bf24df22f0045948928730f4ac8169a81f30")
EXTRA = ["Qwen4-35B-A3B-Q4_K_M-00002-of-00003.gguf", "Qwen4-35B-A3B-Q4_K_M-00003-of-00003.gguf"]
ALIAS = "qwen4-35b-a3b-q4km"
FLAGS = "-ot per_layer_token_embd=CPU"          # the n-gram table stays off the GPU (D-267, D-272)
CTX = 32768
res = {"stages": {}}


def say(*a):
    m = time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a)
    print(m, flush=True)
    LOG.write(m + "\n")
    LOG.flush()


def sh(cmd, **kw):
    say("$", cmd[:200])
    return subprocess.run(cmd, shell=True, capture_output=True, text=True, **kw)


def save():
    json.dump(res, open(os.path.join(OUT, "results.json"), "w"), ensure_ascii=False, indent=1)


def stage(name, fn):
    t = time.time()
    try:
        out = fn()
        res["stages"][name] = dict(ok=True, seconds=round(time.time() - t, 1))
        return out
    except Exception as e:                                         # noqa: BLE001
        res["stages"][name] = dict(ok=False, seconds=round(time.time() - t, 1), error=repr(e),
                                   trace=traceback.format_exc()[-3000:])
        say("FAILED", name, repr(e))
        save()
        raise


def gpu_mem():
    r = sh("nvidia-smi --query-gpu=index,name,memory.used,memory.total --format=csv,noheader")
    return r.stdout.strip().splitlines()


def _gpu_used_mib():
    r = subprocess.run("nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits", shell=True,
                       capture_output=True, text=True)
    return [int(x) for x in r.stdout.split() if x.strip().isdigit()]


def _meminfo():
    d = {}
    for line in open("/proc/meminfo"):
        k, v = line.split(":", 1)
        d[k] = int(v.split()[0])                           # kB
    return d


def _proc_mem(pid):
    """the server's own resident memory (VmRSS) and its peak (VmHWM), in MiB"""
    d = {}
    try:
        for line in open(f"/proc/{pid}/status"):
            if line.startswith(("VmRSS:", "VmHWM:")):
                k, v = line.split(":", 1)
                d[k] = round(int(v.split()[0]) / 1024)
    except FileNotFoundError:
        pass
    return d


class MemWatch:
    """D-269: what a model costs in memory, sampled every 5 s from serve to the last reply: per-GPU memory used (MiB),
    the host's RAM in use (MemTotal - MemAvailable, MiB) and the server process's resident RAM, each at its peak"""
    def __init__(self, pid):
        self.pid, self.stop_ = pid, threading.Event()
        self.gpu_peak, self.host_peak, self.proc = [], 0, {}
        self.host_total = round(_meminfo()["MemTotal"] / 1024)
        self.t = threading.Thread(target=self._run, daemon=True)
        self.t.start()

    def _run(self):
        while not self.stop_.is_set():
            self.sample()
            self.stop_.wait(5)

    def sample(self):
        g = _gpu_used_mib()
        self.gpu_peak = [max(a, b) for a, b in zip(self.gpu_peak, g)] if self.gpu_peak else g
        mi = _meminfo()
        self.host_peak = max(self.host_peak, round((mi["MemTotal"] - mi["MemAvailable"]) / 1024))
        p = _proc_mem(self.pid)
        if p:
            self.proc = dict(rss_mib=p.get("VmRSS:"), peak_rss_mib=max(p.get("VmHWM:", 0), self.proc.get("peak_rss_mib", 0)))

    def report(self):
        self.sample()
        mi = _meminfo()
        return dict(gpu_peak_mib=self.gpu_peak, host_total_mib=self.host_total, host_used_peak_mib=self.host_peak,
                    host_used_now_mib=round((mi["MemTotal"] - mi["MemAvailable"]) / 1024), server=self.proc)

    def close(self):
        self.stop_.set()
        self.t.join(timeout=10)
        return self.report()


LLAMA_CPP = "8b8de44c287ae2390adbb7a6d7e251f514602c43"   # the first build that reads qwen4exp (D-267); f6d944f served Qwen3.8 (D-203)


def build():
    r = sh("git clone https://github.com/ggml-org/llama.cpp /kaggle/tmp/llama.cpp && "
           f"git -C /kaggle/tmp/llama.cpp checkout -q {CFG.get('llama_cpp') or LLAMA_CPP}")
    assert r.returncode == 0, r.stderr[-2000:]
    res["llama_cpp_commit"] = sh("git -C /kaggle/tmp/llama.cpp rev-parse HEAD").stdout.strip()
    say(sh("which nvcc; nvcc --version | tail -n 2; ls /usr/local/cuda/lib64/stubs 2>&1 | head").stdout)
    # Kaggle's image has the CUDA toolkit but no linkable driver library: llama.cpp links it only for its virtual
    # memory management (VMM), so that is switched off, and the toolkit's link stubs are on the library path
    flags = ("-DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=75 -DGGML_CUDA_NO_VMM=ON -DLLAMA_CURL=OFF "
             "-DCMAKE_BUILD_TYPE=Release -DCMAKE_LIBRARY_PATH=/usr/local/cuda/lib64/stubs")
    r = sh(f"cd /kaggle/tmp/llama.cpp && cmake -B build {flags} 2>&1 | tail -n 25")
    say(r.stdout[-2500:])
    r = sh("cd /kaggle/tmp/llama.cpp && cmake --build build -j 4 --target llama-server 2>&1 | tail -n 15")
    say(r.stdout[-2500:])
    assert os.path.exists("/kaggle/tmp/llama.cpp/build/bin/llama-server"), "llama-server did not build"


DEFAULT = dict(repo=REPO, file=FILE, extra_files=EXTRA, rev=REV, alias=ALIAS, ctx=CTX, flags=FLAGS, merge_system=False)


def fetch(m):
    sh("pip install -q 'huggingface_hub>=0.25'")
    from huggingface_hub import hf_hub_download
    p = hf_hub_download(m["repo"], m["file"], revision=m["rev"], local_dir="/kaggle/tmp/model")
    # a split GGUF (Qwen4-35B-A3B, 5 Dec): "file" is shard 1, "extra_files" the others, all at the same revision;
    # llama-server is given shard 1 and opens the rest beside it
    extra = [hf_hub_download(m["repo"], f, revision=m["rev"], local_dir="/kaggle/tmp/model")
             for f in m.get("extra_files", [])]
    m["_paths"] = [p] + extra
    res.setdefault("model_files", {})[m["alias"]] = dict(repo=m["repo"], file=m["file"], revision=m["rev"],
                                                         extra_files=m.get("extra_files", []),
                                                         bytes=sum(os.path.getsize(x) for x in m["_paths"]))
    return p


PORT = {"n": 8080}


def stop(proc):
    """the server's whole process group, then wait: killing only a shell wrapper left the previous model's server on
    the port, and the next model's prompts were answered by it (legalcmp1, 30 Nov; D-213)"""
    import signal
    try:
        os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
    except ProcessLookupError:
        pass
    proc.wait(timeout=60)


def serve(path, m):
    """config "parallel" slots if the cards hold them, else half as many, down to one (D-273: Qwen4-35B-A3B was only
    ever served with one slot; a server that cannot allocate four whole contexts fails at start, so fewer slots are
    tried then, never a shorter context). The slots served are recorded and used by run_prompts."""
    want = int(m.get("parallel") or CFG.get("parallel", 1))     # E1: a model entry may set its own slots
    for n_par in sorted({max(1, want >> i) for i in range(4)}, reverse=True):
        try:
            proc = _serve(path, m, n_par)
            m["_np"] = n_par
            res.setdefault("parallel_served", {})[m["alias"]] = n_par
            return proc
        except RuntimeError as e:
            if "reports" in str(e):                        # another model on the port: never retried
                raise
            say(f"no server with {n_par} slots of {m['ctx']} tokens:", repr(e))
    raise RuntimeError("llama-server never became healthy with any slot count (see server.log)")


def _serve(path, m, n_par):
    PORT["n"] += 1                                         # a fresh port per model: nothing stale can answer
    port = PORT["n"]
    # D-261: each slot keeps the whole context, nothing is trimmed
    base = (f"exec /kaggle/tmp/llama.cpp/build/bin/llama-server -m {path} --alias {m['alias']} -ngl 999 "
            f"--split-mode layer -c {m['ctx'] * n_par} -np {n_par} --host 127.0.0.1 --port {port} --jinja {m.get('flags') or ''}")
    if CFG.get("lora"):                                    # D-344: loaded once, unapplied; each request sets its scale
        base += f" --lora {lora_file()} --lora-init-without-apply"
    for extra in (" --chat-template-kwargs '{\"enable_thinking\": false}'", ""):
        proc = subprocess.Popen(base + extra, shell=True, stdout=open(OUT + "/server.log", "a"),
                                stderr=subprocess.STDOUT, start_new_session=True)
        for _ in range(180):                                       # up to 15 minutes to load
            time.sleep(5)
            if proc.poll() is not None:
                break
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=5) as r:
                    if r.status != 200:
                        continue
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/v1/models", timeout=10) as r:
                    ids = [x.get("id") for x in json.load(r).get("data", [])]
                if m["alias"] not in ids:                  # the server must be THIS model, or nothing is sent
                    stop(proc)
                    raise RuntimeError(f"server on {port} reports {ids}, not {m['alias']}")
                res.setdefault("server_flags", {})[m["alias"]] = extra.strip() or "(none)"
                m["port"] = port
                return proc
            except RuntimeError:
                raise
            except Exception:                                      # noqa: BLE001
                pass
        if proc.poll() is None:
            stop(proc)
        say("server did not come up with flags:", extra or "(none)")
    raise RuntimeError("llama-server never became healthy (see server.log)")


def lora_file():
    """config "lora": the GGUF adapter's file name in the dataset (tools/kaggle/qwen4_lora_gguf_check.py proves the
    conversion); its sha256 is recorded with the results"""
    import hashlib
    path = glob.glob(f"/kaggle/input/**/{CFG['lora']}", recursive=True)[0]
    if "lora" not in res:
        res["lora"] = dict(file=CFG["lora"], bytes=os.path.getsize(path),
                           sha256=hashlib.sha256(open(path, "rb").read()).hexdigest())
    return path


def post(body, timeout=1800, port=None):
    req = urllib.request.Request(f"http://127.0.0.1:{port or PORT['n']}/v1/chat/completions",
                                 data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def load_prompts():
    """prompts.json (the smoke sets) or prompts.jsonl (the fine-tuning pilot, D-209: tools/kaggle/pilot_export.py)"""
    found = glob.glob("/kaggle/input/**/prompts.json", recursive=True)
    if found:
        return json.load(open(found[0], encoding="utf-8"))
    path = glob.glob("/kaggle/input/**/prompts.jsonl", recursive=True)[0]
    return [json.loads(x) for x in open(path, encoding="utf-8")]


def adapter_check(cfg, prompts):
    """D-382: config "lora" loads the adapter UNAPPLIED (--lora-init-without-apply), and a request that names no scale
    runs at scale 0, i.e. the base model. alxgen, almgen, almpgw and almpgp loaded the shipped adapter, recorded its
    sha256, and answered every prompt with the base. So a run that loads an adapter must say on every request what it
    applies: config "arms", every model's "lora_scale", or every prompt's own "arms". Anything else stops the run."""
    if not cfg.get("lora"):
        return
    if cfg.get("arms"):
        return
    models = cfg.get("models") or []
    if models and all(m.get("lora_scale") is not None for m in models):
        return
    if prompts and all(p.get("arms") for p in prompts):
        return
    raise SystemExit("config 'lora' loads the adapter unapplied, and not every request sets its scale (config 'arms', "
                     "each model's 'lora_scale', or each prompt's 'arms'): the replies would be the base model's (D-382)")


def as_messages(msgs, merge_system):
    """the same words for every model: a template with no system role (Mistral v0.1's, SaulLM-7B) gets the system
    text at the head of the first user turn, exactly as written"""
    if not merge_system or not msgs or msgs[0]["role"] != "system":
        return msgs
    return [{"role": "user", "content": msgs[0]["content"] + "\n\n" + msgs[1]["content"]}] + list(msgs[2:])


def run_prompts(m, cfg):
    # config.json (optional, the pilot): {"k": K, "temperature": T, "time_budget_s": S}. The first reply of each prompt
    # is at temperature 0, the rest at T with seeds 1..K-1 (FINETUNE-PLAN §3.4); no new prompt starts after S seconds,
    # so the session ends with its output saved. Without it: one reply at temperature 0, as the smoke runs.
    k, temp, budget = int(cfg.get("k", 1)), float(cfg.get("temperature", 0.0)), float(cfg.get("time_budget_s", 1e12))
    # D-292: a judgment summary may need more than an answer's 2,000 tokens; the reply is never cut short (owner rule)
    max_tokens = int(cfg.get("max_tokens", 2000))
    res["config"] = dict(k=k, temperature=temp, time_budget_s=budget)
    prompts = load_prompts()
    with urllib.request.urlopen(f"http://127.0.0.1:{m['port']}/v1/models", timeout=30) as r:
        res.setdefault("served_models", []).extend(x.get("id") for x in json.load(r).get("data", []))
    res.setdefault("replies", [])
    start = time.time()
    cands = open(os.path.join(OUT, "candidates.jsonl"), "a", encoding="utf-8")
    lock = threading.Lock()

    def ask(p, j, arm=None):
        # D-355: a prompt may carry its own "max_tokens" and "arms" (the situation judge's labels run on the base arm
        # beside the tuned writer's answers, in one session); prompts without them run exactly as before
        body = {"model": m["alias"], "messages": as_messages(p["messages"], m.get("merge_system")),
                "max_tokens": int(p.get("max_tokens") or max_tokens),
                "temperature": 0.0 if j == 0 else temp, "seed": j,
                "chat_template_kwargs": {"enable_thinking": False}}
        alias = m["alias"]
        if arm is not None:
            # D-344: config "arms" [{alias, lora_scale}]: the same server, the adapter's scale set per request; the prompt
            # cache is off, so no arm reads keys and values computed under another arm's weights
            body["lora"] = [{"id": 0, "scale": float(arm["lora_scale"])}]
            body["cache_prompt"] = False
            alias = arm["alias"]
        elif m.get("lora_scale") is not None:
            # E1 (D-364): a model entry's own adapter scale on every request, the prompt cache left ON as the live
            # server has it. One scale per server, and llama.cpp at the pinned commit clears a slot and skips a
            # host-RAM cache entry computed under another LoRA set (are_lora_equal compares scales), so no reply
            # reads keys from other weights
            body["lora"] = [{"id": 0, "scale": float(m["lora_scale"])}]
        # "grammar": false (legalcmp4: SaulLM-54B's GGUF could not build the schema's grammar, every request 400):
        # the schema stays in the system prompt, unenforced; the reply is graded by the same checks
        if m.get("grammar", True):
            body["response_format"] = {"type": "json_schema",
                                       "json_schema": {"name": "draft", "schema": p["json_schema"], "strict": True}}
        t = time.time()
        try:
            d = post(body, port=m.get("port"))
            if d.get("model") not in (None, m["alias"]):   # a reply from another model is never recorded as this one's
                raise RuntimeError(f"reply from {d.get('model')}, not {m['alias']}")
            ch = d["choices"][0]
            usage = d.get("usage") or {}
            secs = round(time.time() - t, 1)
            row = dict(request_id=p["request_id"], k=j, alias=alias, seconds=secs, finish=ch.get("finish_reason"),
                       model=d.get("model"), usage=usage, timings=d.get("timings"),
                       text=(ch.get("message") or {}).get("content") or "",
                       reasoning=(ch.get("message") or {}).get("reasoning_content"))
            say(alias, p["request_id"], j, secs, "s", usage, ch.get("finish_reason"))
        except Exception as e:                                 # noqa: BLE001
            row = dict(request_id=p["request_id"], k=j, alias=alias, error=repr(e), seconds=round(time.time() - t, 1),
                       text="", finish=None)
            say(p["request_id"], j, "ERROR", repr(e))
        with lock:
            res["replies"].append(row)
            # the format tools/finetune/select_examples.py reads (as generate_candidates.py writes it)
            cands.write(json.dumps(dict(qid=p.get("qid", p["request_id"]), k=j, alias=row["alias"], text=row["text"],
                                        finish=row["finish"], model=row.get("model"), usage=row.get("usage") or {},
                                        failure=row.get("error"), seconds=row["seconds"]), ensure_ascii=False) + "\n")
            cands.flush()

    late = []

    def one(p):
        """all replies of one prompt, in order, on one worker: the second reply reuses the first one's cached prompt"""
        if time.time() - start > budget:
            late.append(p["request_id"])
            return
        for j in range(int(p.get("k") or k)):          # D-233: a prompt may carry its own count (difficulty tier)
            for arm in p.get("arms") or cfg.get("arms") or [None]:   # D-344; D-355: a prompt's own arms first
                ask(p, j, arm)
        with lock:
            save()

    # config "parallel" (D-258, D-261): that many prompts at once, one per server slot; 1 = one at a time, as before
    with cf.ThreadPoolExecutor(max_workers=int(m.get("_np") or CFG.get("parallel", 1))) as ex:
        for f in [ex.submit(one, p) for p in prompts]:
            f.result()
    if late:
        res["stopped"], res["not_started"] = f"time budget reached: {len(late)} prompts not started", late
        say(res["stopped"])
    res["wall_s"] = round(time.time() - start, 1)
    res["gpu_after"] = gpu_mem()
    save()


res["gpus"] = gpu_mem()
say("GPUs", res["gpus"])
# config.json (optional): {"k", "temperature", "time_budget_s"} for the pilot (D-209), and "models": a list of
# {repo, file, rev, alias, ctx, flags, merge_system} to compare writers on the same prompts (D-212); default: the
# pinned writer, Qwen4-35B-A3B Q4_K_M (D-278; Qwen3.8-27B before 6 Dec)
_cfg = glob.glob("/kaggle/input/**/config.json", recursive=True)
CFG = json.load(open(_cfg[0])) if _cfg else {}
adapter_check(CFG, load_prompts() if CFG.get("lora") else [])   # D-382: before the build, not after it
stage("build", build)
res["host_before"] = dict(total_mib=round(_meminfo()["MemTotal"] / 1024),
                          used_mib=round((_meminfo()["MemTotal"] - _meminfo()["MemAvailable"]) / 1024))
for M in CFG.get("models") or [DEFAULT]:
    proc = path = watch = None
    try:
        path = stage(f"fetch:{M['alias']}", lambda: fetch(M))
        proc = stage(f"serve:{M['alias']}", lambda: serve(path, M))
        watch = MemWatch(proc.pid)                         # exec: the shell's pid is llama-server's
        res.setdefault("gpu_loaded", {})[M["alias"]] = gpu_mem()
        res.setdefault("mem_loaded", {})[M["alias"]] = watch.report()
        stage(f"prompts:{M['alias']}", lambda: run_prompts(M, CFG))
    except Exception as e:                                 # noqa: BLE001  -- one model failing never stops the next
        say("model failed:", M["alias"], repr(e))
    finally:
        if watch is not None:
            res.setdefault("mem_peak", {})[M["alias"]] = watch.close()
            say("memory", M["alias"], res["mem_peak"][M["alias"]])
        if proc is not None:
            stop(proc)
        subprocess.run("pkill -9 -f '[l]lama-server -m' || true", shell=True)   # nothing of this model survives it
        for x in M.get("_paths") or ([path] if path else []):
            if os.path.exists(x):
                os.remove(x)                               # disk for the next model
    save()
say("done")
