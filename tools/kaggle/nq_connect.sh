#!/bin/bash
# nq_connect.sh [URL] : connect the local services to the running Kaggle Qwen4 session (D-333, D-334).
#   1. the tunnel URL (given, or read from the job's log via nq_live.sh url)
#   2. the local relay http://127.0.0.1:8899 -> the tunnel (tunnel_relay.py: skips an unreachable Cloudflare edge)
#   3. the library API restarted with the writer (NIZAM_WRITER_URL = the relay; the token from ~/.nq, never printed)
#   4. Nomosphere's service (simulation/service/.env: kaggle_tunnel via the relay) restarted on 0.0.0.0:8100
# Run in WSL from the repository root. The app is built with API_BASE_URL=http://<WSL-IP>:8080 and
# NOMOSPHERE_BASE_URL=http://<WSL-IP>:8100.
set -euo pipefail
ROOT=/mnt/e/Nizam_e_Qanoon
CONN=/mnt/c/Users/bilaa/.nq/kaggle_tunnel_connection.json
URL=${1:-$(bash $ROOT/tools/kaggle/nq_live.sh url)}
[ -n "$URL" ] || { echo "no tunnel URL yet: is the Kaggle job running? (nq_live.sh status / stages)"; exit 1; }
mkdir -p $ROOT/logs
pkill -f tunnel_relay.py 2>/dev/null || true
(cd $ROOT/ml/courtroom_corpus/kaggle/live_backend && setsid nohup python3 tunnel_relay.py "$URL" --port 8899 \
   >> $ROOT/logs/tunnel_relay.log 2>&1 < /dev/null &)
sleep 2
TOKEN=$(python3 -c "import json;print(json.load(open('$CONN'))['token'])")
code=$(curl -s -o /dev/null -w %{http_code} -m 120 -H "Authorization: Bearer $TOKEN" http://127.0.0.1:8899/ready || true)
echo "relay -> $URL : /ready $code"
cd $ROOT
NIZAM_WRITER_URL=http://127.0.0.1:8899 NIZAM_WRITER_TOKEN=$TOKEN NIZAM_WRITER_MODEL=qwen4-35b-a3b-q4km ./nz api restart | tail -2
cd $ROOT/simulation
python3 - "$TOKEN" <<'P'
import pathlib, sys
env = pathlib.Path("service/.env"); keys = {"NQ_LLM_MODE", "NQ_KAGGLE_TUNNEL_URL", "NQ_KAGGLE_TUNNEL_TOKEN", "NQ_KAGGLE_MODEL", "NQ_LAW_LIBRARY_URL"}
keep = [l for l in (env.read_text().splitlines() if env.exists() else []) if l.split("=")[0].strip() not in keys]
env.write_text("\n".join(keep + ["NQ_LLM_MODE=kaggle_tunnel", "NQ_KAGGLE_TUNNEL_URL=http://127.0.0.1:8899",
    f"NQ_KAGGLE_TUNNEL_TOKEN={sys.argv[1]}", "NQ_KAGGLE_MODEL=Qwen/Qwen4-35B-A3B", "NQ_LAW_LIBRARY_URL=http://127.0.0.1:8080"]) + "\n")
P
[ -x ~/simvenv/bin/python ] || { uv venv -q -p 3.12 ~/simvenv && uv pip install -q --python ~/simvenv/bin/python -r service/requirements.txt; }
pkill -f "service.app.main:app" 2>/dev/null || true; sleep 1
setsid nohup ~/simvenv/bin/python -m uvicorn service.app.main:app --host 0.0.0.0 --port 8100 >> $ROOT/logs/nomosphere.log 2>&1 < /dev/null &
for i in $(seq 1 40); do curl -s -m 5 http://127.0.0.1:8100/ready >/dev/null 2>&1 && break; sleep 2; done
echo "nomosphere: $(curl -s -m 60 http://127.0.0.1:8100/ready)"
echo "apps: API http://$(hostname -I | awk '{print $1}'):8080  courtroom http://$(hostname -I | awk '{print $1}'):8100"
