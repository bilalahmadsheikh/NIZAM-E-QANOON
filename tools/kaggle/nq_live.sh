#!/bin/bash
# nq_live.sh push|status|log|raw|url|delete : Nomosphere + writer on Qwen4 via Kaggle (D-333), on account KG_ACCOUNT (default 9).
# Tokens are read from C:/Users/bilaa/.kaggleN files only and never printed; the tunnel token lives in ~/.nq/ (Windows home).
set -euo pipefail
export KAGGLE_CONFIG_DIR=/mnt/c/Users/bilaa/.kaggle${KG_ACCOUNT:-9}
export KAGGLE_USERNAME=$(tr -d ' \r\n' < $KAGGLE_CONFIG_DIR/username)
export KAGGLE_API_TOKEN=$(cat $KAGGLE_CONFIG_DIR/access_token)
export KAGGLE_CLI=/mnt/e/nizam-data/kaggle-venv/bin/kaggle
K=$KAGGLE_USERNAME/nq-courtroom-qwen4
CONN=/mnt/c/Users/bilaa/.nq/kaggle_tunnel_connection.json
cd /mnt/e/Nizam_e_Qanoon/ml/courtroom_corpus/kaggle/live_backend
case "$1" in
  push) python3 launch_live_qwen4.py --kernel $K --connection-file $CONN --timeout-seconds ${NQ_TIMEOUT:-21600} --launch ;;
  status) $KAGGLE_CLI kernels status $K ;;
  log) $KAGGLE_CLI kernels logs $K 2>/dev/null | grep -oE "NQ_[A-Z_]+=[^ \"\\]*" | tail -${2:-5} ;;
  url) timeout 60 $KAGGLE_CLI kernels logs -f $K 2>/dev/null | grep -oE "NQ_LIVE_TUNNEL=https://[a-z0-9.-]+" | tail -1 | cut -d= -f2 ;;
  stages) timeout 60 $KAGGLE_CLI kernels logs -f $K 2>/dev/null | grep -oE "NQ_(STAGE|LIVE_TUNNEL)=[^ \"]*" ;;
  raw) timeout 60 $KAGGLE_CLI kernels logs -f $K 2>&1 | tail -c ${2:-2000} ;;
  delete) $KAGGLE_CLI kernels delete $K -y ;;
  *) echo "usage: nq_live.sh push|status|log|raw|url|delete" ;;
esac
