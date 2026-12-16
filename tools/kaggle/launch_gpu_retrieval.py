"""Launch the GPU retrieval service on Kaggle (D-338): the 8B question encoder and the 8B reranker, both NF4.

    python launch_gpu_retrieval.py --kernel <user>/nq-gpu-retrieval --connection-file ~/.nq/gpu_retrieval.json --launch

One self-contained private kernel (no dataset): it installs the stack the numbers were measured with (D-178), writes
nizam/inference/gpu_service.py and the two host configs (models/encoder-gpu-nf4/encoder.json,
models/reranker-gpu-nf4/reranker.json) into its working folder, loads Qwen3-Embedding-8B and Qwen3-Reranker-8B from
Hugging Face at their pinned revisions in NF4 across both T4s, starts the service on 127.0.0.1:8090 with its bearer
check (NIZAM_GPU_SERVICE_TOKEN_SHA256: only the digest is in Kaggle's stored source), and opens a Cloudflare quick
tunnel, printing NQ_GPU_TUNNEL=<url>. The token is in the connection file outside the repository. The local clients
(nizam.inference.remote.RemoteEncoder, nizam.inference.reranker.RemoteReranker) check the host against their own
bundles (reference vectors and scores), so a wrong model is refused, never served.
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
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "ml" / "courtroom_corpus" / "kaggle"))
from kaggle_cli import kaggle  # noqa: E402

BUNDLES = Path("/mnt/e/nizam-data/models") if Path("/mnt/e/nizam-data/models").exists() else Path("E:/nizam-data/models")

JOB = r'''
import json, os, pathlib, re, subprocess, sys, threading, time, traceback, urllib.request, urllib.error
print("NQ_STAGE=installing", flush=True)
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "transformers==4.51.3", "accelerate==1.6.0", "bitsandbytes",
                "fastapi", "uvicorn"], check=True)
subprocess.run("wget -q https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64 "
               "-O /kaggle/working/cloudflared && chmod +x /kaggle/working/cloudflared", shell=True, check=True)
root = pathlib.Path("/kaggle/working/svc")
(root / "nizam" / "inference").mkdir(parents=True, exist_ok=True)
(root / "nizam" / "__init__.py").write_text("")
(root / "nizam" / "inference" / "__init__.py").write_text("")
(root / "nizam" / "inference" / "gpu_service.py").write_text(@SERVICE@, encoding="utf-8")
for name, cfg in @CONFIGS@.items():
    (root / "models" / name).mkdir(parents=True, exist_ok=True)
    (root / "models" / name / ("encoder.json" if "encoder" in name else "reranker.json")).write_text(json.dumps(cfg))
env = dict(os.environ, PYTHONPATH=str(root), NIZAM_GPU_SERVICE_TOKEN_SHA256="@TOKEN_SHA256@",
           NIZAM_GPU_SERVICE_ENCODER_DIR=str(root / "models" / "encoder-gpu-nf4"),
           NIZAM_GPU_SERVICE_RERANKER_DIR=str(root / "models" / "reranker-gpu-nf4"),
           # one model per card (D-338): the 4-bit reranker under "auto" landed on card 0 beside the encoder and a
           # 50-passage batch ran card 0 out of memory; each now has a T4 to itself
           NIZAM_GPU_SERVICE_ENCODER_DEVICE="0", NIZAM_GPU_SERVICE_RERANKER_DEVICE="1",
           # D-388: a second copy of the reranker on card 0 for the judgment search's chooser (lane "second"), so it
           # runs while the law's ranking holds card 1; each copy releases its unused output head (~1.2 GB) to fit
           NIZAM_GPU_SERVICE_RERANKER_SECOND_DEVICE="@SECOND@", NIZAM_GPU_SERVICE_SECOND_TOKENS="@SECOND_TOKENS@",
           PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True")
print("NQ_STAGE=loading_models", flush=True)
server = subprocess.Popen([sys.executable, "-m", "nizam.inference.gpu_service", "--host", "127.0.0.1", "--port", "8090"],
                          env=env, cwd=str(root))
try:
    deadline = time.time() + 40 * 60
    while True:
        if server.poll() is not None:
            raise RuntimeError("the GPU service exited before becoming ready")
        try:
            urllib.request.urlopen("http://127.0.0.1:8090/health", timeout=3)
        except urllib.error.HTTPError as e:
            if e.code == 401:                       # loaded, and its token check is on
                break
        except Exception:
            pass
        if time.time() > deadline:
            raise TimeoutError("the GPU service did not come up within 40 minutes")
        time.sleep(5)
    print("NQ_STAGE=models_ready", flush=True)
    def open_tunnel():
        p = subprocess.Popen(["/kaggle/working/cloudflared", "tunnel", "--url", "http://127.0.0.1:8090"], stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", bufsize=1)
        got = threading.Event()
        def follow():
            for line in p.stdout:
                m = re.search(r"https://[a-z0-9]+(?:-[a-z0-9]+)+\.trycloudflare\.com", line)
                if m:
                    print("NQ_GPU_TUNNEL=" + m.group(0), flush=True)
                    got.set()
        threading.Thread(target=follow, daemon=True).start()
        give_up = time.time() + 90
        while not got.wait(2):
            if p.poll() is not None or time.time() > give_up:
                p.kill()
                return None
        return p
    for attempt in range(1, 9):
        tunnel = open_tunnel()
        if tunnel:
            break
        time.sleep(min(60 * attempt, 300))
    else:
        raise RuntimeError("Cloudflare refused the quick tunnel 8 times")
    while server.poll() is None and tunnel.poll() is None:
        time.sleep(5)
    raise RuntimeError("the GPU service or the tunnel exited")
except Exception:
    traceback.print_exc()
    server.terminate()
    raise
'''


def job_source(token: str) -> str:
    configs = {"encoder-gpu-nf4": json.loads((BUNDLES / "encoder-gpu-nf4" / "encoder.json").read_text(encoding="utf-8")),
               "reranker-gpu-nf4": json.loads((BUNDLES / "reranker-gpu-nf4" / "reranker.json").read_text(encoding="utf-8"))}
    service = (ROOT / "nizam" / "inference" / "gpu_service.py").read_text(encoding="utf-8")
    # D-388: NQ_SECOND_RERANKER="" serves without the second copy (the old service); NQ_SECOND_TOKENS its batch
    return (JOB.replace("@SERVICE@", repr(service)).replace("@CONFIGS@", repr(configs))
               .replace("@TOKEN_SHA256@", hashlib.sha256(token.encode()).hexdigest())
               .replace("@SECOND@", os.environ.get("NQ_SECOND_RERANKER", "0"))
               .replace("@SECOND_TOKENS@", os.environ.get("NQ_SECOND_TOKENS", "")))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--kernel", required=True)
    ap.add_argument("--connection-file", type=Path, required=True)
    ap.add_argument("--timeout-seconds", type=int, default=6 * 3600)
    ap.add_argument("--launch", action="store_true")
    a = ap.parse_args()
    conn = a.connection_file.expanduser().resolve()
    try:
        conn.relative_to(ROOT.resolve())
        raise SystemExit("--connection-file must be outside the repository (it holds the token)")
    except ValueError:
        pass
    token = secrets.token_urlsafe(32)
    conn.parent.mkdir(parents=True, exist_ok=True)
    conn.write_text(json.dumps({"kernel": a.kernel, "token": token}), encoding="utf-8")
    if not a.launch:
        print(f"connection file written: {conn}")
        return
    build = HERE / "live_build_gpu_retrieval"
    shutil.rmtree(build, ignore_errors=True)
    build.mkdir()
    (build / "run_job.py").write_text(job_source(token), encoding="utf-8")
    (build / "kernel-metadata.json").write_text(json.dumps({
        "id": a.kernel, "title": a.kernel.rsplit("/", 1)[-1], "code_file": "run_job.py", "language": "python",
        "kernel_type": "script", "is_private": True, "enable_gpu": True, "enable_internet": True,
        "dataset_sources": [], "competition_sources": [], "kernel_sources": [], "model_sources": []}, indent=2),
        encoding="utf-8")
    print(kaggle("kernels", "push", "-p", str(build), "-t", str(a.timeout_seconds), "--accelerator", "NvidiaTeslaT4").strip())


if __name__ == "__main__":
    main()
