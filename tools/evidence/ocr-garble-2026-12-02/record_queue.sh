#!/bin/bash
# record_queue.sh [--preflight] : record every law listed in queue/ready-to-record.txt, one after another, then run ONE downstream
# refresh (after_repair.sh) for the whole batch (D-242, HANDOFF.md).
#   queue line: "DOC g REASON ..."  (g = the patch suffix readproto.sh writes; REASON goes into the release-change note)
# For each law: readproto.sh (rebuild spec and patches from the committed reading) -> repair_doc.sh (hold, retire older
# patches, record, replay with an approved release change, adjudicate, verifiers, lift the hold, census, leakscan). It
# stops loudly if a law is not released at the end (owner rule D-241: no law is left held).
# REFUSES while a retrieval measurement is open or a replay is running: a replay changes passages under a test (D-242).
# After the loop, the queue file is moved to queue/recorded-<time>.txt.
set -o pipefail
cd /mnt/e/Nizam_e_Qanoon || exit 1
export PYTHONPATH=.
T=tools/evidence/ocr-garble-2026-12-02
case "${1:-}" in
  ''|--preflight) ;;
  *) echo "usage: $0 [--preflight]" >&2; exit 1 ;;
esac
test_running() { pgrep -f 'wl_test(2|_d238)?\.sh|gate_features\.py --split test' >/dev/null; }
if [ "${1:-}" != --preflight ] && [ "${FORCE:-}" != 1 ] && test_running; then
  echo "REFUSING: the D-238 test is running. Wait for it, or FORCE=1 if the owner agrees."; exit 1; fi
if pgrep -f "nizam.workers.segment|prs_venv|post_replay_sequence|nizam.workers.chunk|[a]fter_repair\.sh|nizam.workers.judgment_links" >/dev/null; then
  echo "REFUSING: a replay or post-replay step is running"; exit 1; fi
while read -r D SUF WHY; do
  [ -z "$D" ] && continue
  echo "######## prototype $D"
  if ! report=$(bash "$T/readproto.sh" "$D" </dev/null 2>&1); then
    printf '%s\n' "$report"
    echo "STOP: prototype failed for $D"; exit 1
  fi
  printf '%s\n' "$report"
  if ! grep -Eq "dry[[:space:]]+#$D[[:space:]].*S7=[0-9]+->0[[:space:]]" <<< "$report" ||
     ! grep -Eq '^analysed 1, failed 0,' <<< "$report" ||
     ! grep -Eq '^sections built: \[.+' <<< "$report" ||
     grep -Fxq 'sections built: []' <<< "$report" ||
     ! grep -Eq '^footnote words in text: 0([[:space:]]|$)' <<< "$report"; then
    echo "STOP: prototype checks failed for $D"; exit 1
  fi
  patch=".artifacts/recrawl-queue/patches/patch-$D$SUF.json"
  if ! report=$(.venv/bin/python tools/record_curation_patch.py --readings "$patch" </dev/null 2>&1); then
    printf '%s\n' "$report"
    echo "STOP: the patch recorder rejected $D in preflight"; exit 1
  fi
  grep -E 'readings[[:space:]]+:|will record[[:space:]]+:|refused[[:space:]]+:' <<< "$report"
done < "$T/queue/ready-to-record.txt"
[ "${1:-}" != --preflight ] || exit 0
while read -r D SUF WHY; do
  [ -z "$D" ] && continue
  if [ "${FORCE:-}" != 1 ] && test_running; then
    echo "STOP: the D-238 test started before recording $D"; exit 1
  fi
  echo "######## record $D"
  bash $T/repair_doc.sh $D $SUF "$WHY; owner 2 Dec 2026: fix the garbled laws, keep them released" < /dev/null 2>&1 | grep -v DataFusion | tail -9
  rc=${PIPESTATUS[0]}
  [ "$rc" = 0 ] || { echo "STOP: recording $D exited $rc"; exit "$rc"; }
done < $T/queue/ready-to-record.txt
mv $T/queue/ready-to-record.txt $T/queue/recorded-$(date +%H%M).txt
bash $T/after_repair.sh 2>&1 | grep -v DataFusion
