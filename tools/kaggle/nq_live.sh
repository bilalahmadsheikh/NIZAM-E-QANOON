#!/bin/bash
# nq_live.sh push|status|log|raw|url|delete : Nomosphere + writer on Qwen4 via Kaggle (D-333), on account KG_ACCOUNT (default 9).
# Tokens are read from C:/Users/bilaa/.kaggleN files only and never printed; the tunnel token lives in ~/.nq/ (Windows home).
set -euo pipefail
export KAGGLE_CONFIG_DIR=/mnt/c/Users/bilaa/.kaggle${KG_ACCOUNT:-9}
export KAGGLE_USERNAME=$(tr -d ' \r\n' < $KAGGLE_CONFIG_DIR/username)
export KAGGLE_API_TOKEN=$(cat $KAGGLE_CONFIG_DIR/access_token)
export KAGGLE_CLI=/mnt/e/nizam-data/kaggle-venv/bin/kaggle
K=$KAGGLE_USERNAME/nq-courtroom-qwen4
A=${KG_ACCOUNT:-9}
# one token file per account: two sessions can run at once (D-336: answers on one, the courtroom on another)
CONN=/mnt/c/Users/bilaa/.nq/kaggle_tunnel_connection$([ "$A" = 9 ] || echo "-acc$A").json
cd /mnt/e/Nizam_e_Qanoon/ml/courtroom_corpus/kaggle/live_backend
case "$1" in
  # NQ_NO_LORA=1: an account without nizam-writer-lora serves the base writer (the courtroom adapter may still be held)
  push) python3 launch_live_qwen4.py --kernel $K --connection-file $CONN --timeout-seconds ${NQ_TIMEOUT:-21600} ${NQ_NO_LORA:+--no-lora} --launch ;;
  status) $KAGGLE_CLI kernels status $K ;;
  log) $KAGGLE_CLI kernels logs $K 2>/dev/null | grep -oE "NQ_[A-Z_]+=[^ \"\\]*" | tail -${2:-5} ;;
  url) timeout 60 $KAGGLE_CLI kernels logs -f $K 2>/dev/null | grep -oE "NQ_LIVE_TUNNEL=https://[a-z0-9.-]+" | tail -1 | cut -d= -f2 ;;
  stages) timeout 60 $KAGGLE_CLI kernels logs -f $K 2>/dev/null | grep -oE "NQ_(STAGE|LIVE_TUNNEL)=[^ \"]*" ;;
  raw) timeout 60 $KAGGLE_CLI kernels logs -f $K 2>&1 | tail -c ${2:-2000} ;;
  delete) $KAGGLE_CLI kernels delete $K -y ;;
  # D-394: a bench-only session (NQ_BENCH_ONLY=1) ends by itself; its files (bench_out.jsonl, gpu_clocks.csv, the log)
  output) $KAGGLE_CLI kernels output $K -p $2 --force ;;
  # the GPU retrieval service (D-338): the 8B encoder + reranker, its own kernel and token file
  gpupush) python3 /mnt/e/Nizam_e_Qanoon/tools/kaggle/launch_gpu_retrieval.py --kernel $KAGGLE_USERNAME/nq-gpu-retrieval              --connection-file /mnt/c/Users/bilaa/.nq/gpu_retrieval-acc$A.json --timeout-seconds ${NQ_TIMEOUT:-21600} --launch ;;
  gpustatus) $KAGGLE_CLI kernels status $KAGGLE_USERNAME/nq-gpu-retrieval ;;
  gpustages) timeout 60 $KAGGLE_CLI kernels logs -f $KAGGLE_USERNAME/nq-gpu-retrieval 2>/dev/null | grep -oE "NQ_(STAGE|GPU_TUNNEL)=[^ \"]*" ;;
  gpuurl) timeout 60 $KAGGLE_CLI kernels logs -f $KAGGLE_USERNAME/nq-gpu-retrieval 2>/dev/null | grep -oE "NQ_GPU_TUNNEL=https://[a-z0-9.-]+" | tail -1 | cut -d= -f2 ;;
  gpuraw) timeout 60 $KAGGLE_CLI kernels logs -f $KAGGLE_USERNAME/nq-gpu-retrieval 2>&1 | tail -c ${2:-3000} ;;
  gpudelete) $KAGGLE_CLI kernels delete $KAGGLE_USERNAME/nq-gpu-retrieval -y ;;
  *) echo "usage: nq_live.sh push|status|log|raw|url|delete" ;;
esac
