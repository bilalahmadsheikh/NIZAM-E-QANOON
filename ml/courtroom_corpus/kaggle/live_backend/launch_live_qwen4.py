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
LORA_DATASET = "nizam-writer-lora"
LORA_FILE = "writer-lora-assembly6-step198.gguf"
LORA_SHA256 = "25e15a176a4a3a836480c2bd4682694fa11b776027e1f07bc8cb7b2dc61647f2"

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
print("NQ_STAGE=starting_qwen4", flush=True)
cmd = ("exec /kaggle/tmp/llama.cpp/build/bin/llama-server -m " + paths[0] + " --alias @ALIAS@ -ngl 999 --split-mode layer "
       "-c @CTX@ -np @SLOTS@ -kvu --host 127.0.0.1 --port 8080 --jinja -ot per_layer_token_embd=CPU "
       "--chat-template-kwargs '{\"enable_thinking\": false}'" + lora_arg)
llama = subprocess.Popen(cmd, shell=True, stdout=open("/kaggle/working/llama.log", "a"), stderr=subprocess.STDOUT, start_new_session=True)
deadline = time.time() + 25 * 60
while True:
    if llama.poll() is not None:
        print(open("/kaggle/working/llama.log").read()[-3000:], flush=True)
        raise RuntimeError("llama-server exited before becoming ready")
    try:
        if urllib.request.urlopen("http://127.0.0.1:8080/health", timeout=5).status == 200:
            break
    except Exception:
        pass
    if time.time() > deadline:
        raise TimeoutError("llama-server did not become ready within 25 minutes")
    time.sleep(5)
print("NQ_STAGE=qwen4_ready", flush=True)
os.environ.update({"NQ_KAGGLE_TUNNEL_TOKEN_SHA256": "@TOKEN_SHA256@", "NQ_KAGGLE_MODEL": "Qwen/Qwen4-35B-A3B", "NQ_SLOTS": "@SLOTS@",
                   "NQ_LLAMA_ALIAS": "@ALIAS@", "NQ_GGUF_REVISION": "@REV@"})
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


def job_source(token: str, lora: bool = True) -> str:
    """The kernel script: carries the shim's source and the token's digest, never the token."""
    shim = (HERE / "serve_qwen4.py").read_text(encoding="utf-8")
    values = {"@TOKEN_SHA256@": hashlib.sha256(token.encode()).hexdigest(), "@SERVER@": repr(shim),
              "@LLAMA_CPP@": LLAMA_CPP, "@REPO@": REPO, "@REV@": REV, "@FILES@": repr(FILES), "@ALIAS@": ALIAS,
              "@CTX@": str(CTX), "@SLOTS@": str(SLOTS), "@LORA_FILE@": LORA_FILE if lora else "", "@LORA_SHA256@": LORA_SHA256}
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
        "enable_internet": True, "dataset_sources": [] if args.no_lora else [f"{user}/{LORA_DATASET}"],
        "competition_sources": [], "kernel_sources": [],
        "model_sources": [],
    }, indent=2), encoding="utf-8")
    print(kaggle("kernels", "push", "-p", str(build), "-t", str(args.timeout_seconds), "--accelerator", "NvidiaTeslaT4").strip())
    print(f"Kernel launched. Follow logs with: kaggle kernels logs -f {args.kernel}")


if __name__ == "__main__":
    main()
