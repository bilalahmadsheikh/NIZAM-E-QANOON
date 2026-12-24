#!/bin/bash
# nq_connect.sh : connect the local services to the running Kaggle Qwen4 sessions (D-333..D-336).
#   KG_WRITER_ACCOUNT (default 9)  the session that writes the grounded answers   -> relay :8899 -> the API
#   KG_COURT_ACCOUNT  (default = the writer's) the session for Nomosphere          -> relay :8898 -> the courtroom
#   KG_GPU_ACCOUNT    (default 8) the GPU retrieval service, 8B encoder + reranker -> relay :8897 -> the API (D-338)
# The laptop's own encoder and reranker are never used (owner, D-338: NIZAM_CPU_MODELS=off).
# Two accounts let an answer and a hearing run at the same time without waiting for each other. For each session:
# its tunnel URL from the job log, a local relay (tunnel_relay.py: skips an unreachable Cloudflare edge), then the
# API restarted with the writer (token from ~/.nq, never printed) and Nomosphere's service on 0.0.0.0:8100.
# Run in WSL from the repository root. The app is built with API_BASE_URL=http://<WSL-IP>:8080 and
# NOMOSPHERE_BASE_URL=http://<WSL-IP>:8100.
set -euo pipefail
ROOT=/mnt/e/Nizam_e_Qanoon
W=${KG_WRITER_ACCOUNT:-9}
C=${KG_COURT_ACCOUNT:-$W}
conn() { echo /mnt/c/Users/bilaa/.nq/kaggle_tunnel_connection$([ "$1" = 9 ] || echo "-acc$1").json; }
token() { python3 -c "import json;print(json.load(open('$(conn $1)'))['token'])"; }
mkdir -p $ROOT/logs

relay() {   # relay ACCOUNT PORT
  local url
  # the Kaggle CLI must not inherit this script's stdin (it took the rest of the script with it); read via a file
  KG_ACCOUNT=$1 bash $ROOT/tools/kaggle/nq_live.sh url < /dev/null > $ROOT/logs/.nq_url_$1 2>/dev/null || true
  url=$(head -1 $ROOT/logs/.nq_url_$1)
  [ -n "$url" ] || { echo "account $1: no tunnel URL yet (nq_live.sh stages)"; return 1; }
  pkill -f "tunnel_relay.py .* --port $2" 2>/dev/null || true
  (cd $ROOT/ml/courtroom_corpus/kaggle/live_backend && setsid nohup python3 tunnel_relay.py "$url" --port $2 \
     >> $ROOT/logs/tunnel_relay_$2.log 2>&1 < /dev/null &)
  sleep 2
  echo "account $1 -> relay :$2 -> $url : /ready $(curl -s -o /dev/null -w %{http_code} -m 120 \
       -H "Authorization: Bearer $(token $1)" http://127.0.0.1:$2/ready || true)"
}

relay $W 8899
CPORT=8899
if [ "$C" != "$W" ]; then relay $C 8898 && CPORT=8898; fi

# the GPU retrieval service (D-338): its own kernel, token file and log marker (nq_live.sh gpuurl)
G=${KG_GPU_ACCOUNT:-8}
GCONN=/mnt/c/Users/bilaa/.nq/gpu_retrieval-acc$G.json
KG_ACCOUNT=$G bash $ROOT/tools/kaggle/nq_live.sh gpuurl < /dev/null > $ROOT/logs/.nq_gpu_url 2>/dev/null || true
GURL=$(head -1 $ROOT/logs/.nq_gpu_url)
GTOKEN=$(python3 -c "import json;print(json.load(open('$GCONN'))['token'])" 2>/dev/null || true)
if [ -n "$GURL" ] && [ -n "$GTOKEN" ]; then
  pkill -f "tunnel_relay.py .* --port 8897" 2>/dev/null || true
  (cd $ROOT/ml/courtroom_corpus/kaggle/live_backend && setsid nohup python3 tunnel_relay.py "$GURL" --port 8897 \
     >> $ROOT/logs/tunnel_relay_8897.log 2>&1 < /dev/null &)
  sleep 2
  echo "account $G -> relay :8897 -> $GURL : /health $(curl -s -o /dev/null -w %{http_code} -m 60 \
       -H "Authorization: Bearer $GTOKEN" http://127.0.0.1:8897/health || true)"
else
  echo "account $G: the GPU retrieval service is not up yet (nq_live.sh gpustages): search, judgment search and answers say the models are down until it is (D-364, D-416)"
fi

cd $ROOT
# the laptop's own encoder and reranker are never used (owner, D-338)
NIZAM_WRITER_URL=http://127.0.0.1:8899 NIZAM_WRITER_TOKEN=$(token $W) NIZAM_WRITER_MODEL=qwen4-35b-a3b-q4km \
NIZAM_CPU_MODELS=off NIZAM_DENSE_PROFILE=gpu NIZAM_RERANK_PROFILE=gpu \
NIZAM_GPU_ENCODER_URL=http://127.0.0.1:8897 NIZAM_GPU_RERANKER_URL=http://127.0.0.1:8897 NIZAM_GPU_TOKEN=$GTOKEN \
NIZAM_GPU_ENCODER_DIR=/mnt/e/nizam-data/models/encoder-gpu-nf4 NIZAM_GPU_RERANKER_DIR=/mnt/e/nizam-data/models/reranker-gpu-nf4 \
NIZAM_GPU_ENCODER_TIMEOUT=30 NIZAM_GPU_RERANKER_TIMEOUT=120 \
  ./nz api restart < /dev/null | tail -2

CTOKEN=$(token $([ "$CPORT" = 8898 ] && echo $C || echo $W))
cd $ROOT/simulation
python3 - "$CTOKEN" "$CPORT" <<'P'
import pathlib, sys
env = pathlib.Path("service/.env"); keys = {"NQ_LLM_MODE", "NQ_KAGGLE_TUNNEL_URL", "NQ_KAGGLE_TUNNEL_TOKEN", "NQ_KAGGLE_MODEL", "NQ_LAW_LIBRARY_URL", "NQ_TUNNEL_HOST"}
keep = [l for l in (env.read_text().splitlines() if env.exists() else []) if l.split("=")[0].strip() not in keys]
env.write_text("\n".join(keep + ["NQ_LLM_MODE=kaggle_tunnel", f"NQ_KAGGLE_TUNNEL_URL=http://127.0.0.1:{sys.argv[2]}",
    f"NQ_KAGGLE_TUNNEL_TOKEN={sys.argv[1]}", "NQ_KAGGLE_MODEL=Qwen/Qwen4-35B-A3B", "NQ_LAW_LIBRARY_URL=http://127.0.0.1:8080", "NQ_TUNNEL_HOST=kaggle"]) + "\n")
P
[ -x ~/simvenv/bin/python ] || { uv venv -q -p 3.12 ~/simvenv && uv pip install -q --python ~/simvenv/bin/python -r service/requirements.txt; }
pkill -f "service.app.main:app" 2>/dev/null || true; sleep 1
setsid nohup ~/simvenv/bin/python -m uvicorn service.app.main:app --host 0.0.0.0 --port 8100 >> $ROOT/logs/nomosphere.log 2>&1 < /dev/null &
for i in $(seq 1 40); do curl -s -m 5 http://127.0.0.1:8100/ready >/dev/null 2>&1 && break; sleep 2; done
echo "nomosphere (relay :$CPORT): $(curl -s -m 60 http://127.0.0.1:8100/ready)"
echo "apps: API http://$(hostname -I | awk '{print $1}'):8080  courtroom http://$(hostname -I | awk '{print $1}'):8100"
