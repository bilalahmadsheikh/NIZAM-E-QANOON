"""One command: bring up the Kaggle Qwen server and connect the courtroom service to it.

    python start_live.py                 push a Kaggle job, wait for its URL, connect, serve
    python start_live.py --url URL       connect to a session started in the Kaggle editor, serve

The URL and token are written together into the git-ignored simulation/service/.env.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from kaggle_cli import kaggle, kaggle_path  # noqa: E402

KERNEL = "ammmaaarrrr/nq-temporary-qwen-live-backend"
SIMULATION = HERE.parents[3] / "simulation"
CONNECTION = Path.home() / ".nq" / "kaggle_tunnel_connection.json"
URL_PATTERN = re.compile(r"https://[a-z0-9]+(?:-[a-z0-9]+)+\.trycloudflare\.com")


def write_env(env_file: Path, url: str, token: str) -> None:
    """Replace the four tunnel settings together, keeping every other line."""
    settings = {"NQ_LLM_MODE": "kaggle_tunnel", "NQ_KAGGLE_TUNNEL_URL": url,
                "NQ_KAGGLE_TUNNEL_TOKEN": token, "NQ_KAGGLE_MODEL": "Qwen/Qwen3-14B"}
    old = env_file.read_text(encoding="utf-8").splitlines() if env_file.is_file() else []
    kept = [line for line in old if line.split("=")[0].strip() not in settings]
    env_file.write_text("\n".join(kept + [f"{k}={v}" for k, v in settings.items()]) + "\n", encoding="utf-8")


def wait_for_url(log_file: Path, minutes: int) -> str:
    """Wait for the job to run, then follow its live log until the tunnel URL is printed."""
    deadline = time.time() + minutes * 60
    time.sleep(30)  # the previous run's status can linger briefly after a push
    while time.time() < deadline:
        status = kaggle("kernels", "status", KERNEL, check=False)
        if any(word in status for word in ("ERROR", "COMPLETE", "CANCEL")):
            raise SystemExit(f"Kaggle job ended before giving a URL: {status.strip()}")
        if "RUNNING" not in status:
            print("Waiting in the Kaggle queue...", flush=True)
            time.sleep(30)
            continue
        with log_file.open("w", encoding="utf-8") as sink:
            follower = subprocess.Popen([kaggle_path(), "kernels", "logs", "-f", KERNEL], stdout=sink,
                                        stderr=subprocess.STDOUT, env={**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONUTF8": "1"})
            try:
                while time.time() < deadline:
                    ended = follower.poll() is not None
                    found = re.search("NQ_LIVE_TUNNEL=(" + URL_PATTERN.pattern + ")",
                                      log_file.read_text(encoding="utf-8", errors="replace"))
                    if found:
                        return found.group(1)
                    if ended:
                        break
                    time.sleep(5)
            finally:
                follower.kill()
        time.sleep(15)
    raise SystemExit("No tunnel URL before the wait limit; check the job on Kaggle.")


def service_ready(port: int) -> bool:
    """True only if a local courtroom service already has a working Kaggle model behind it."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/ready", timeout=15) as response:
            body = json.load(response)
    except (OSError, ValueError):
        return False
    return body.get("ready") is True and body.get("provider") == "kaggle"


def port_in_use(port: int) -> bool:
    with socket.socket() as probe:
        return probe.connect_ex(("127.0.0.1", port)) == 0


def stop_old_service(port: int) -> None:
    """Stop a courtroom service still holding the port (Unity starts one on Play); leave anything else alone."""
    script = (f"Get-NetTCPConnection -LocalPort {port} -State Listen -ErrorAction SilentlyContinue | ForEach-Object {{ "
              "$p = Get-CimInstance Win32_Process -Filter \"ProcessId=$($_.OwningProcess)\"; "
              "if ($p.CommandLine -like '*service.app.main:app*') { Stop-Process -Id $p.ProcessId -Force } }")
    subprocess.run(["powershell", "-NoProfile", "-Command", script], check=False)
    for _ in range(20):
        if not port_in_use(port):
            return
        time.sleep(0.5)


def job_is_active() -> bool:
    status = kaggle("kernels", "status", KERNEL, check=False)
    return "QUEUED" in status or "RUNNING" in status


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", help="URL printed by an editor session; skips pushing a job")
    parser.add_argument("--port", type=int, default=8100)
    parser.add_argument("--wait-minutes", type=int, default=120)
    parser.add_argument("--ensure", action="store_true", help="do nothing if already connected; reuse a queued or running job")
    parser.add_argument("--connect-only", action="store_true", help="write the settings without starting the service")
    args = parser.parse_args()
    if args.url and not URL_PATTERN.fullmatch(args.url.rstrip("/")):
        raise SystemExit("--url must be the https://...trycloudflare.com address")

    CONNECTION.parent.mkdir(parents=True, exist_ok=True)
    if args.ensure:
        if service_ready(args.port):
            print("Already connected to Kaggle; nothing to do.")
            return
        # Held until exit, so a second Play cannot push a second job and change the token.
        lock = socket.socket()
        try:
            lock.bind(("127.0.0.1", 8199))
        except OSError:
            print("Another launcher is already waiting for Kaggle.")
            return
    if not args.url:
        if args.ensure and CONNECTION.is_file() and job_is_active():
            print("A Kaggle job is already queued or running; waiting for it.", flush=True)
        else:
            subprocess.run([sys.executable, str(HERE / "launch_live_qwen.py"), "--kernel", KERNEL,
                            "--connection-file", str(CONNECTION), "--launch"], check=True)
        url = wait_for_url(CONNECTION.parent / "live_stream.log", args.wait_minutes)
    else:
        url = args.url.rstrip("/")
    token = json.loads(CONNECTION.read_text(encoding="utf-8"))["token"]
    write_env(SIMULATION / "service" / ".env", url, token)
    print(f"Connected settings written for {url}", flush=True)
    if args.connect_only:
        return
    if port_in_use(args.port):
        print("Restarting the courtroom service so it reads the new settings.", flush=True)
        stop_old_service(args.port)
    if port_in_use(args.port):
        raise SystemExit(f"Port {args.port} is used by another program. Free it, then run this again with --url {url}")
    print(f"Starting the courtroom service on http://127.0.0.1:{args.port} (check /ready)", flush=True)
    # Real environment variables override .env, so drop any stale tunnel settings from this shell.
    clean = {k: v for k, v in os.environ.items() if not k.startswith(("NQ_KAGGLE_", "NQ_LLM_MODE"))}
    sys.exit(subprocess.call([sys.executable, "-m", "uvicorn", "service.app.main:app", "--host", "127.0.0.1",
                              "--port", str(args.port)], cwd=SIMULATION, env=clean))


if __name__ == "__main__":
    main()
