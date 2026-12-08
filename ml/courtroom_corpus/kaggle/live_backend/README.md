# Temporary Kaggle Live GPU Backend

> **Current path (8 Dec 2026, D-333, D-335):** the courtroom runs on the project's writer, **Qwen4-35B-A3B**, not
> Qwen3-14B. `launch_live_qwen4.py` pushes a private kernel that builds the pinned llama.cpp, loads the 4-bit GGUF
> across both T4s and puts `serve_qwen4.py` in front of it (this page's contract, plus the writer's OpenAI-compatible
> routes, one token for both); `tunnel_relay.py` runs locally because one Cloudflare edge is unreachable from some
> networks. Start and connect with `tools/kaggle/nq_live.sh push` and `tools/kaggle/nq_connect.sh`. The Qwen3-14B
> instructions below are the original path, kept.

This is the one workable live path using Kaggle: an active Kaggle notebook loads
the attached Qwen model once, runs `serve_qwen.py`, and opens an **outbound**
Cloudflare Quick Tunnel. The local courtroom FastAPI service remains the public
API used by Unity/Flutter. It retains packet checks, citations, monitoring, and
the real-case cloud block; only LLM inference crosses the tunnel.

It is a presentation experiment, not an always-on student service. Kaggle
interactive sessions expire, Quick Tunnel URLs change on restart, and neither
Kaggle nor Cloudflare Quick Tunnels gives an uptime guarantee.

## Kaggle notebook cells

1. Attach the versioned `Qwen/Qwen3-14B` Kaggle model. Turn Internet on.
2. Put a newly generated 32+ character value in a Kaggle Secret named
   `NQ_KAGGLE_TUNNEL_TOKEN`. Do not paste it into the notebook or Unity.
3. Run this cell once per session (replace the model directory with the attached
   input's actual directory):

```python
!pip -q install fastapi uvicorn "transformers>=4.51" "bitsandbytes>=0.43" accelerate
!wget -q https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64 -O /kaggle/working/cloudflared
!chmod +x /kaggle/working/cloudflared

import os
from kaggle_secrets import UserSecretsClient
os.environ["NQ_KAGGLE_TUNNEL_TOKEN"] = UserSecretsClient().get_secret("NQ_KAGGLE_TUNNEL_TOKEN")
os.environ["NQ_MODEL_PATH"] = "/kaggle/input/qwen3-14b"  # inspect /kaggle/input and set the actual attached-model path
```

4. Upload or paste `serve_qwen.py`, then start its service and tunnel in the
same active notebook session:

```python
import subprocess, time
server = subprocess.Popen(["python", "serve_qwen.py"])
time.sleep(5)
tunnel = subprocess.Popen(["/kaggle/working/cloudflared", "tunnel", "--url", "http://127.0.0.1:8000"])
```

Copy the printed `https://...trycloudflare.com` URL. Keep both processes alive.

## Laptop / presentation service

Set these only in ignored `simulation/service/.env`, never in source control:

```text
NQ_LLM_MODE=kaggle_tunnel
NQ_KAGGLE_TUNNEL_URL=https://replace-with-the-current-trycloudflare-url
NQ_KAGGLE_TUNNEL_TOKEN=the-same-Kaggle-Secret-value
NQ_KAGGLE_MODEL=Qwen/Qwen3-14B
```

Run the normal `start_backend.bat`, then open `http://127.0.0.1:8000/ready`.
It must say `provider: kaggle` and `ready: true` before Unity/Flutter is opened.

## Stop / rollback

Stop the `cloudflared` and Python processes in Kaggle. The public URL dies with
them. On the laptop, remove the three `NQ_KAGGLE_*` settings and set
`NQ_LLM_MODE=ollama` (or `scripted` for a visibly labelled demo).
