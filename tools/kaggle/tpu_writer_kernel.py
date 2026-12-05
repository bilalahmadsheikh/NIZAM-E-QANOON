# SUPERSEDED (D-278, owner 6 Dec 2026): the writer is Qwen4-35B-A3B for everything. This tool trained, smoke-tested or served
# Qwen3.8-27B and is kept as the record of the runs that used it. The Qwen4 path: docs/FINETUNE-QWEN4.md, tools/kaggle/qwen4_probe_*.py,
# tools/kaggle/gen_smoke_kernel.py (its default writer is Qwen4).
# Kaggle TPU v5e-8 kernel (D-260): can vLLM TorchTPU serve the writer (Qwen/Qwen3.8-27B, bf16) on the free TPU, how fast,
# and are its replies as good? Pushed by `tools/kaggle/kg.sh tpupush NAME DATASET tpu_writer_kernel.py`; DATASET is the np4
# check's (prompts.jsonl: 100 untrimmed prompts). Rule: evals/results/tpu-writer-rule-2026-12-03.json, written first.
#   1. vllm-torchtpu in its own Python 3.12 environment (Kaggle's own torch_xla is left alone);
#   2. the pinned model downloaded once;
#   3. SERVE: each setting in turn until one answers the LONGEST prompt whole. They differ only in how much work shares
#      the chips' memory at once; the context is always 32,768 tokens, as on the GPUs. Nothing is trimmed or cut to fp8;
#   4. the 100 prompts, the same request as on the GPUs, `seqs` at a time.
# Output out/results.json (the speed kernel's shape, configs.tpu), server logs, run.log. Everything that fails is kept.
import concurrent.futures as cf
import glob
import json
import os
import shutil
import signal
import subprocess
import time
import traceback
import urllib.error
import urllib.request

OUT = "/kaggle/working/out"
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, "run.log"), "a")
MODEL, REV = "Qwen/Qwen3.8-27B", "37561816e66b5b9153b1b64c10968c18c1e6f4a0"
VERSION = "0.33.0"                                   # the newest stable vllm-torchtpu on PyPI on 3 Dec 2026
T0, LIMIT_S = time.time(), 7.5 * 3600                # leave room under Kaggle's session cap
VENV, CACHE = "/root/tpuenv", "/root/hf"
SERVE = [dict(name="b4096s8", batched=4096, seqs=8, mem=0.90), dict(name="b2048s4", batched=2048, seqs=4, mem=0.90),
         dict(name="b1024s2", batched=1024, seqs=2, mem=0.85)]
res = {"configs": {}, "builds": {"tpu": {"vllm-torchtpu": VERSION, "model": MODEL, "rev": REV}}, "serve_tries": []}


def say(*a):
    m = time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a)
    print(m, flush=True)
    LOG.write(m + "\n")
    LOG.flush()


def save():
    json.dump(res, open(os.path.join(OUT, "results.json"), "w"), ensure_ascii=False, indent=1)


def sh(cmd, timeout=3600):
    say("$", cmd[:240])
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
    if r.returncode:
        say("exit", r.returncode, (r.stdout + r.stderr)[-1800:])
    return r


def env():
    res["env"] = dict(tpu_env={k: v for k, v in os.environ.items() if k.startswith(("TPU", "PJRT", "XLA"))},
                      dev=sh("ls /dev/vfio /dev/accel* 2>&1").stdout.split(), disk=shutil.disk_usage("/").free // 2**30,
                      shm=sh("df -h /dev/shm | tail -1").stdout.strip())
    say("env", res["env"])


def install():
    sh("apt-get install -y -q libibverbs1 2>&1 | tail -n 2")
    sh("pip install -q uv 'huggingface_hub>=0.25' 2>&1 | tail -n 2")
    assert sh(f"uv venv --python 3.12 {VENV}").returncode == 0
    r = sh(f"UV_TORCH_BACKEND=cpu VIRTUAL_ENV={VENV} uv pip install vllm-torchtpu=={VERSION}")
    assert r.returncode == 0, r.stderr[-1500:]
    v = sh(f"VIRTUAL_ENV={VENV} uv pip list 2>/dev/null | grep -i -E '^(vllm|torch|libtpu|jax|transformers|xgrammar)'").stdout
    res["builds"]["tpu"]["packages"] = v.split("\n")
    say(v)


def fetch():
    t = time.time()
    code = f"from huggingface_hub import snapshot_download as s; print(s('{MODEL}', revision='{REV}', cache_dir='{CACHE}'))"
    r = sh(f'python -c "{code}"', timeout=3 * 3600)
    assert r.returncode == 0, r.stderr[-1500:]
    res["download_s"] = round(time.time() - t)
    return r.stdout.strip().splitlines()[-1]


def stop(p):
    try:
        os.killpg(os.getpgid(p.pid), signal.SIGKILL)
    except ProcessLookupError:
        pass
    p.wait(timeout=120)
    subprocess.run("pkill -9 -f '[v]llm' || true", shell=True)
    time.sleep(20)


def serve(path, c, port):
    logf = f"{OUT}/server-{c['name']}.log"
    cmd = (f"exec {VENV}/bin/vllm serve {path} --served-model-name writer --tensor-parallel-size 8 --dtype bfloat16 "
           f"--language-model-only --max-model-len 32768 --max-num-batched-tokens {c['batched']} --max-num-seqs {c['seqs']} "
           f"--gpu-memory-utilization {c['mem']} --enable-prefix-caching --port {port} --host 127.0.0.1 "
           "--structured-outputs-config '{\"backend\": \"xgrammar\"}'")
    e = dict(os.environ, VLLM_XLA_CACHE_PATH="/root/xla", HF_HUB_OFFLINE="1", PATH=f"{VENV}/bin:" + os.environ["PATH"])
    for k in ("PYTHONPATH", "PJRT_DEVICE", "LD_PRELOAD"):      # Kaggle's own torch_xla settings must not reach the venv
        e.pop(k, None)
    t = time.time()
    p = subprocess.Popen(cmd, shell=True, stdout=open(logf, "w"), stderr=subprocess.STDOUT, start_new_session=True, env=e)
    while time.time() - t < 3600:
        time.sleep(10)
        if p.poll() is not None:
            return None, cmd, "server exited: " + open(logf, errors="replace").read()[-2500:], round(time.time() - t)
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=5) as r:
                if r.status == 200:
                    return p, cmd, "", round(time.time() - t)
        except Exception:                                      # noqa: BLE001
            pass
    stop(p)
    return None, cmd, "not healthy in an hour: " + open(logf, errors="replace").read()[-2500:], round(time.time() - t)


def ask(port, p):
    body = {"model": "writer", "messages": p["messages"], "max_tokens": 2000, "temperature": 0.0, "seed": 0,
            "chat_template_kwargs": {"enable_thinking": False},
            "response_format": {"type": "json_schema", "json_schema": {"name": "draft", "schema": p["json_schema"], "strict": True}}}
    req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    t = time.time()
    try:
        with urllib.request.urlopen(req, timeout=3600) as r:
            d = json.load(r)
        ch = d["choices"][0]
        return dict(request_id=p["request_id"], k=0, seconds=round(time.time() - t, 1), finish=ch.get("finish_reason"),
                    usage=d.get("usage"), text=(ch.get("message") or {}).get("content") or "")
    except urllib.error.HTTPError as e:
        return dict(request_id=p["request_id"], k=0, seconds=round(time.time() - t, 1),
                    error=f"{e.code} {e.read()[:1500].decode(errors='replace')}", text="")
    except Exception as e:                                     # noqa: BLE001
        return dict(request_id=p["request_id"], k=0, seconds=round(time.time() - t, 1), error=repr(e)[:500], text="")


def run(port, c, prompts):
    out = res["configs"]["tpu"] = dict(cfg=c, replies=[])
    t = time.time()
    with cf.ThreadPoolExecutor(max_workers=c["seqs"]) as ex:
        futs, it = set(), iter(prompts)

        def feed():
            p = next(it, None) if time.time() - T0 < LIMIT_S else None
            if p is not None:
                futs.add(ex.submit(ask, port, p))
        for _ in range(c["seqs"]):
            feed()
        while futs:
            done, _ = cf.wait(futs, return_when=cf.FIRST_COMPLETED)
            for f in done:
                futs.discard(f)
                r = f.result()
                out["replies"].append(r)
                say(r["request_id"], r["seconds"], "s", (r.get("usage") or {}).get("completion_tokens"), r.get("error", "")[:200])
                feed()
            out["wall_s"] = round(time.time() - t, 1)
            save()
    ok = [r for r in out["replies"] if not r.get("error")]
    out.update(n=len(out["replies"]), n_ok=len(ok), answers_per_hour=round(3600 * len(ok) / max(out["wall_s"], 1), 1),
               completion_tokens=sum((r.get("usage") or {}).get("completion_tokens", 0) for r in ok))
    say("TPU", out["n_ok"], "of", out["n"], out["answers_per_hour"], "answers/h")


try:
    PROMPTS = [json.loads(x) for x in open(glob.glob("/kaggle/input/**/prompts.jsonl", recursive=True)[0], encoding="utf-8")]
    res["prompts"] = [p["request_id"] for p in PROMPTS]
    longest = max(PROMPTS, key=lambda p: sum(len(m["content"]) for m in p["messages"]))
    env()
    install()
    path = fetch()
    say("model at", path, res["download_s"], "s")
    save()
    for i, c in enumerate(SERVE):
        p, cmd, err, secs = serve(path, c, 8100 + i)
        row = dict(c, cmd=cmd, start_s=secs, error=err)
        res["serve_tries"].append(row)
        say("serve", c["name"], "started" if p else "FAILED", secs, "s", err[-600:])
        save()
        if not p:
            continue
        first = ask(8100 + i, longest)
        row["longest_prompt"] = first
        say("longest prompt", first.get("usage"), first["seconds"], "s", first.get("error", "")[:300], first["text"][:200])
        save()
        if first.get("error") or first.get("finish") != "stop":
            stop(p)
            continue
        run(8100 + i, c, PROMPTS)
        stop(p)
        break
except Exception as e:                                         # noqa: BLE001
    res["fatal"], res["trace"] = repr(e)[:1500], traceback.format_exc()[-3000:]
    say("FATAL", repr(e)[:800])
save()
shutil.rmtree("/kaggle/working/hf", ignore_errors=True)
say("done")
