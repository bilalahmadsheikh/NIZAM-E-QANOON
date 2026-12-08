"""Launch a short-lived Qwen3-14B Kaggle tunnel from the existing scratch kernel.

A new token is made for every launch and kept in a local connection file outside
the repository. Only its SHA-256 digest is written into the Kaggle source.
(Kaggle Secrets are not readable by kernels pushed through the API: HTTP 400.)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import secrets
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KAGGLE = HERE.parent
sys.path.insert(0, str(KAGGLE))
from kaggle_cli import kaggle  # noqa: E402

USER = "ammmaaarrrr"
MODEL_SOURCE = "qwen-lm/qwen-3/transformers/14b/1"

JOB = r'''
import os, pathlib, re, shutil, subprocess, sys, threading, time, traceback
os.environ["PYTHONIOENCODING"] = "utf-8"
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
# A cancelled editor run can leave the old server holding the port and the GPU memory.
subprocess.run(["pkill", "-f", "serve_qwen.py"], check=False)
subprocess.run(["pkill", "-f", "cloudflared tunnel"], check=False)
print("NQ_STAGE=installing", flush=True)
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "fastapi", "uvicorn", "transformers>=4.51", "bitsandbytes>=0.43", "accelerate", "kagglehub", "pydantic>=2", "requests"], check=True)
print("NQ_STAGE=downloading_tunnel", flush=True)
subprocess.run(["wget", "-q", "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64", "-O", "/kaggle/working/cloudflared"], check=True)
subprocess.run(["chmod", "+x", "/kaggle/working/cloudflared"], check=True)
import kagglehub
print("NQ_STAGE=attaching_model", flush=True)
model_path = kagglehub.model_download("qwen-lm/qwen-3/transformers/14b/1")
os.environ.update({"NQ_MODEL_PATH": model_path, "NQ_KAGGLE_TUNNEL_TOKEN_SHA256": "@TOKEN_SHA256@", "NQ_KAGGLE_MODEL": "Qwen/Qwen3-14B"})
pathlib.Path("/kaggle/working/serve_qwen.py").write_text(@SERVER@, encoding="utf-8")
print("NQ_STAGE=starting_qwen", flush=True)
server = subprocess.Popen([sys.executable, "/kaggle/working/serve_qwen.py"], env=os.environ.copy())
try:
    import requests
    deadline = time.time() + 25 * 60
    while time.time() < deadline:
        if server.poll() is not None:
            raise RuntimeError("Qwen server exited before becoming ready")
        try:
            # 401 is expected: it proves the model has loaded and the token check is active.
            if requests.get("http://127.0.0.1:8000/ready", timeout=2).status_code == 401:
                break
        except requests.RequestException:
            pass
        time.sleep(4)
    else:
        raise TimeoutError("Qwen server did not become ready within 25 minutes")
    print("NQ_STAGE=qwen_ready", flush=True)
    # Quick tunnels are sometimes refused (HTTP 429). Keep the loaded model and retry only the tunnel.
    def open_tunnel():
        process = subprocess.Popen(["/kaggle/working/cloudflared", "tunnel", "--url", "http://127.0.0.1:8000"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", bufsize=1)
        announced = threading.Event()
        def log_tunnel() -> None:
            for line in process.stdout:
                print("CLOUDFLARED " + line.rstrip(), flush=True)
                match = re.search(r"https://[a-z0-9]+(?:-[a-z0-9]+)+\.trycloudflare\.com", line)
                if match:
                    url = match.group(0)
                    pathlib.Path("/kaggle/working/nq_live_tunnel.txt").write_text(url, encoding="utf-8")
                    print("NQ_LIVE_TUNNEL=" + url, flush=True)
                    announced.set()
        threading.Thread(target=log_tunnel, daemon=True).start()
        # cloudflared can hang without a URL or an error, so give each attempt a time limit.
        give_up = time.time() + 90
        while not announced.wait(2):
            if process.poll() is not None or time.time() > give_up:
                process.kill()
                return None
        return process
    print("NQ_STAGE=starting_tunnel", flush=True)
    for attempt in range(1, 9):
        tunnel = open_tunnel()
        if tunnel:
            break
        pause = min(60 * attempt, 300)
        print(f"NQ_STAGE=tunnel_refused attempt={attempt} retry_in={pause}s", flush=True)
        time.sleep(pause)
    else:
        raise RuntimeError("Cloudflare refused the quick tunnel 8 times")
    while server.poll() is None and tunnel.poll() is None:
        time.sleep(5)
    if server.poll() == 0:
        tunnel.terminate()
        print("NQ_STAGE=stopped_by_request", flush=True)
    else:
        raise RuntimeError("Qwen or Cloudflare exited unexpectedly")
except Exception:
    traceback.print_exc()
    server.terminate()
    raise
'''


def job_source(token: str) -> str:
    """The kernel script: carries the server source and the token's digest, never the token."""
    server_source = (HERE / "serve_qwen.py").read_text(encoding="utf-8")
    digest = hashlib.sha256(token.encode()).hexdigest()
    return JOB.replace("@TOKEN_SHA256@", digest).replace("@SERVER@", repr(server_source))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--kernel", default=f"{USER}/nq-debug")
    parser.add_argument("--timeout-seconds", type=int, default=10800)
    parser.add_argument("--connection-file", type=Path, required=True)
    parser.add_argument("--launch", action="store_true", help="push the kernel; without it only the connection file is written")
    args = parser.parse_args()
    if args.timeout_seconds < 300 or args.timeout_seconds > 10800:
        raise SystemExit("timeout must be between 300 and 10800 seconds")

    repository_root = HERE.parents[3].resolve()
    connection_file = args.connection_file.resolve()
    try:
        connection_file.relative_to(repository_root)
    except ValueError:
        pass
    else:
        raise SystemExit("--connection-file must be outside the repository because it stores the tunnel token")

    token = secrets.token_urlsafe(32)
    connection_file.parent.mkdir(parents=True, exist_ok=True)
    connection_file.write_text(json.dumps({"kernel": args.kernel, "token": token, "model": "Qwen/Qwen3-14B"}), encoding="utf-8")

    if not args.launch:
        print(f"Connection file prepared at {connection_file}. Rerun with --launch.")
        return

    build = HERE / "live_build"
    shutil.rmtree(build, ignore_errors=True)
    build.mkdir()
    shutil.copy2(HERE / "serve_qwen.py", build / "serve_qwen.py")
    (build / "run_job.py").write_text(job_source(token), encoding="utf-8")
    (build / "kernel-metadata.json").write_text(json.dumps({
        "id": args.kernel, "title": args.kernel.rsplit("/", 1)[-1], "code_file": "run_job.py",
        "language": "python", "kernel_type": "script", "is_private": True, "enable_gpu": True,
        "enable_internet": True, "dataset_sources": [], "competition_sources": [], "kernel_sources": [],
        "model_sources": [MODEL_SOURCE],
    }, indent=2), encoding="utf-8")
    print(kaggle("kernels", "push", "-p", str(build), "-t", str(args.timeout_seconds), "--accelerator", "NvidiaTeslaT4").strip())
    print(f"Kernel launched. Follow logs with: kaggle kernels logs -f {args.kernel}")


if __name__ == "__main__":
    main()
