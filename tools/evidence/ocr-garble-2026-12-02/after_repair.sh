#!/bin/bash
# after_repair.sh [--no-judgments] [--no-gpu] : everything downstream of a batch of replayed laws (D-240/D-241), in the
# order the last repairs proved (memory: limitation-schedule-repair; D-185, D-143):
#   1. post_replay_sequence --apply (a venv copy made from the CURRENT script: duplicates, materialised splits, statuses,
#      dates, serving refresh, chunks re-cut and embedded in the CPU generation -- A20, A21);
#   2. law link tables (nizam.workers.links --apply);
#   3. judgment -> provision links, whole relink (~1h45m; A26 wants one linker), then privacy, then the courts' names
#      for provisions (nizam.workers.court_names, D-420: read from those links, so rebuilt after them);
#   4. facets (old ids fail A37) and the heading census (--record, A11);
#   5. golden sets 1-10 rebuilt (ids change on replay; 0 problems is the gate);
#   6. the GPU generation top-up on Kaggle (A22): export -> private dataset -> 8B shard kernel -> load;
#   7. ./nz audit.
# Stops at the first failing step; every step prints what it changed.
set -u -o pipefail
cd /mnt/e/Nizam_e_Qanoon; export PYTHONPATH=.
PY=.venv/bin/python
NOJ=0; NOGPU=0
for a in "$@"; do case $a in --no-judgments) NOJ=1;; --no-gpu) NOGPU=1;; esac; done
log() { echo "$(date +%H:%M) == $*"; }
SP=/tmp/prs_venv.sh
sed -e 's#uv run python#.venv/bin/python#g' -e 's#cd "$(dirname "$0")/.."#cd /mnt/e/Nizam_e_Qanoon#' tools/post_replay_sequence.sh > $SP
log "1 post_replay_sequence"
bash $SP --apply 2>&1 | grep -v DataFusion | tail -25 || exit 1
log "2 law links"
$PY -m nizam.workers.links --apply 2>&1 | grep -v DataFusion | tail -3 || exit 1
if [ $NOJ = 0 ]; then
  log "3 judgment links (whole relink) + privacy"
  $PY -m nizam.workers.judgment_links --rebuild --apply 2>&1 | grep -v DataFusion | tail -3 || exit 1
  $PY -m nizam.workers.judgment_privacy --apply 2>&1 | grep -v DataFusion | tail -3 || exit 1
  $PY -m nizam.workers.court_names --apply 2>&1 | tail -2 || exit 1
fi
log "4 facets + heading census"
$PY -m nizam.workers.facets --apply 2>&1 | grep -v DataFusion | tail -2 || exit 1
$PY tools/census_heading_mislabel.py --record 2>&1 | grep -v DataFusion | tail -2 || exit 1
log "5 golden sets"
for i in 1 2 3 4 5 6 7 8 9 10; do $PY evals/golden/build_set$i.py 2>&1 | grep -v DataFusion | tail -1; done
if [ $NOGPU = 0 ]; then
  log "6 GPU generation top-up"
  ST=$(date +%m%d%H%M); OUT=/mnt/e/nizam-data/embed/topup-$ST
  $PY tools/embed_topup.py $OUT 2>&1 | tail -2
  if [ -s $OUT/chunks.jsonl.gz ]; then
    bash tools/kaggle/kg.sh dsup topup-$ST $OUT 2>&1 | tail -1
    KG_DS=nizam-topup-$ST KG_NSHARD=1 KG_REV=1d8ad4ca9b3dd8059ad90a75d4983776a23d44af \
      bash tools/kaggle/kg.sh e8push topup$ST 0 2>&1 | tail -1
    st() { bash tools/kaggle/kg.sh embedstatus topup$ST 2>&1 | tail -1 | grep -o 'KernelWorkerStatus\.[A-Z]*' | cut -d. -f2; }
    # Kaggle queue rule (since 9 Dec 2026, D-419): push once and watch; a QUEUED kernel is never deleted and re-pushed.
    for i in $(seq 1 40); do sleep 60; s=$(st); case "$s" in RUNNING|COMPLETE) break;; ERROR|CANCEL*) log "top-up FAILED"; exit 1;; esac; done
    while true; do s=$(st); case "$s" in COMPLETE) break;; ERROR|CANCEL*) log "top-up FAILED $s"; exit 1;; esac; sleep 120; done
    RUN=/mnt/e/nizam-data/embed/out-topup$ST
    for attempt in 1 2 3; do
      log "fetching completed GPU output (attempt $attempt)"
      bash tools/kaggle/kg.sh embedfetch topup$ST >/dev/null 2>&1
      if report=$($PY tools/load_embeddings_gpu.py --topup "$OUT" "$RUN" 2>&1); then
        printf '%s\n' "$report"
        break
      fi
      printf '%s\n' "$report" >&2
      [ "$attempt" -lt 3 ] || exit 1
      sleep 30
    done
    $PY tools/load_embeddings_gpu.py --topup "$OUT" "$RUN" --apply 2>&1 | tail -3 || exit 1
  else
    log "no chunk lacks a GPU vector"
  fi
fi
log "7 audit"
./nz audit 2>&1 | tail -6 || exit 1
log AFTER-REPAIR-DONE
