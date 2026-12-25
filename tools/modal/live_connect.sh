#!/bin/bash
# live_connect.sh : connect the laptop's API, database and courtroom to the Modal L40S session (tools/modal/live_l40s.py)
# exactly as nq_connect.sh connects them to the Kaggle sessions: the writer -> relay :8899 -> the API and the courtroom;
# the GPU retrieval service -> relay :8897 -> the API. The laptop's own encoder and reranker are never used (D-338).
# Tokens from ~/.nq/modal_live.json (never printed); URLs from the Volume (/live/urls.json). Run in WSL.
set -euo pipefail
ROOT=/mnt/e/Nizam_e_Qanoon
MODAL=/mnt/e/nizam-data/modal-venv/bin/modal
CONN=$HOME/.nq/modal_live.json
mkdir -p $ROOT/logs
cd $ROOT
rm -f /tmp/nq_urls.json
$MODAL volume get nizam-live /live/urls.json /tmp/nq_urls.json --force > /dev/null
WURL=$(python3 -c "import json;print(json.load(open('/tmp/nq_urls.json'))['writer'])")
GURL=$(python3 -c "import json;print(json.load(open('/tmp/nq_urls.json'))['gpu'])")
WTOKEN=$(python3 -c "import json;print(json.load(open('$CONN'))['writer'])")
GTOKEN=$(python3 -c "import json;print(json.load(open('$CONN'))['gpu'])")

relay() {   # relay URL PORT
  pkill -f "tunnel_relay.py .* --port $2" 2>/dev/null || true
  (cd $ROOT/ml/courtroom_corpus/kaggle/live_backend && setsid nohup python3 tunnel_relay.py "$1" --port $2 \
     >> $ROOT/logs/tunnel_relay_$2.log 2>&1 < /dev/null &)
  sleep 2
}
relay "$WURL" 8899
relay "$GURL" 8897
echo "writer -> relay :8899 : /ready $(curl -s -o /dev/null -w %{http_code} -m 120 -H "Authorization: Bearer $WTOKEN" http://127.0.0.1:8899/ready || true)"
echo "gpu    -> relay :8897 : /health $(curl -s -o /dev/null -w %{http_code} -m 60 -H "Authorization: Bearer $GTOKEN" http://127.0.0.1:8897/health || true)"

NIZAM_WRITER_URL=http://127.0.0.1:8899 NIZAM_WRITER_TOKEN=$WTOKEN NIZAM_WRITER_MODEL=qwen4-35b-a3b-q4km \
NIZAM_CPU_MODELS=off NIZAM_DENSE_PROFILE=gpu NIZAM_RERANK_PROFILE=gpu \
NIZAM_GPU_ENCODER_URL=http://127.0.0.1:8897 NIZAM_GPU_RERANKER_URL=http://127.0.0.1:8897 NIZAM_GPU_TOKEN=$GTOKEN \
NIZAM_GPU_ENCODER_DIR=/mnt/e/nizam-data/models/encoder-gpu-nf4 NIZAM_GPU_RERANKER_DIR=/mnt/e/nizam-data/models/reranker-gpu-nf4 \
NIZAM_GPU_ENCODER_TIMEOUT=30 NIZAM_GPU_RERANKER_TIMEOUT=120 NIZAM_RERANK_COURT_NAMES=${NIZAM_RERANK_COURT_NAMES:-on} \
  ./nz api restart < /dev/null | tail -2

cd $ROOT/simulation
python3 - "$WTOKEN" <<'P'
import pathlib, sys
env = pathlib.Path("service/.env"); keys = {"NQ_LLM_MODE", "NQ_KAGGLE_TUNNEL_URL", "NQ_KAGGLE_TUNNEL_TOKEN", "NQ_KAGGLE_MODEL", "NQ_LAW_LIBRARY_URL", "NQ_TUNNEL_HOST"}
keep = [l for l in (env.read_text().splitlines() if env.exists() else []) if l.split("=")[0].strip() not in keys]
env.write_text("\n".join(keep + ["NQ_LLM_MODE=kaggle_tunnel", "NQ_KAGGLE_TUNNEL_URL=http://127.0.0.1:8899",
    f"NQ_KAGGLE_TUNNEL_TOKEN={sys.argv[1]}", "NQ_KAGGLE_MODEL=Qwen/Qwen4-35B-A3B", "NQ_LAW_LIBRARY_URL=http://127.0.0.1:8080", "NQ_TUNNEL_HOST=modal"]) + "\n")
P
pkill -f "service.app.main:app" 2>/dev/null || true; sleep 1
setsid nohup ~/simvenv/bin/python -m uvicorn service.app.main:app --host 0.0.0.0 --port 8100 >> $ROOT/logs/nomosphere.log 2>&1 < /dev/null &
for i in $(seq 1 40); do curl -s -m 5 http://127.0.0.1:8100/ready >/dev/null 2>&1 && break; sleep 2; done
echo "nomosphere: $(curl -s -m 60 http://127.0.0.1:8100/ready)"
echo "apps: API http://$(hostname -I | awk '{print $1}'):8080  courtroom http://$(hostname -I | awk '{print $1}'):8100"
