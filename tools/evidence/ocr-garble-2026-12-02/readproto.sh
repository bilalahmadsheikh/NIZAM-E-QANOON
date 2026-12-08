#!/bin/bash
# readproto.sh DOC : a whole-law page reading -> pin to blocks -> spec -> patch records -> PROTOTYPE tree (a dry run of the
# worker with the readings in memory; nothing is written to the database) (D-242, HANDOFF.md).
#   input : .artifacts/recrawl-queue/specs/read-DOC.unpinned.txt (copied from ./readings/ when absent)
#           ./readings/read-DOC.pinned.txt when a reviewed partition is needed to preserve the printed preamble
#           ./edits-DOC-structure.json (optional: reviewed structural overrides, e.g. a printed rule opener)
#   output: /tmp/protoDOC/DOC_0.json (the rebuilt tree), a summary line "dry #DOC N prov S7=a->b sec=a->b", the built
#           sections. Read-only on the database. The prototype must build every printed section with S7 0 before a
#           reading is queued for recording.
set -o pipefail
cd /mnt/e/Nizam_e_Qanoon || exit 1
export PYTHONPATH=.
D=$1; Q=.artifacts/recrawl-queue; PY=.venv/bin/python
T=tools/evidence/ocr-garble-2026-12-02
R=.artifacts/release-work-2026-09-24/claude/renders
mkdir -p $Q/specs $Q/patches $R .artifacts/ocr-garble-2026-12-02/renders
[ -f $T/edits-$D-structure.json ] && cp $T/edits-$D-structure.json $Q/specs/edits-$D.json
[ -f .artifacts/ocr-garble-2026-12-02/renders/doc$D-p1.png ] || $PY $T/render.py $D 150 >/dev/null
for f in .artifacts/ocr-garble-2026-12-02/renders/doc$D-p*.png; do
  b=$(basename $f); case $b in *crop*|*mirror*|*edge*) continue;; esac; cp --update=none $f $R/$b; done
if [ -f "$T/readings/read-$D.pinned.txt" ]; then
  cp "$T/readings/read-$D.pinned.txt" "$Q/specs/read-$D.txt" || exit 1
else
  [ -f "$Q/specs/read-$D.unpinned.txt" ] || cp "$T/readings/read-$D.unpinned.txt" "$Q/specs/" || exit 1
  $PY tools/recrawl/pinread.py "$D" "$Q/specs/read-$D.unpinned.txt" 2>&1 | tail -4 || exit 1
fi
cp $Q/specs/read-$D.txt $Q/specs/transcribe-$D.txt
$PY tools/recrawl/pagewrite.py $Q/specs/transcribe-$D.txt $Q/specs/spec-$D.json || exit 1
[ -f $Q/specs/edits-$D.json ] && $PY tools/recrawl/specover.py $Q/specs/spec-$D.json $Q/specs/edits-$D.json
$PY tools/recrawl/blockfix.py $Q/specs/spec-$D.json $Q/patches/patch-${D}g.json 2>&1 | tail -3 || exit 1
rm -rf /tmp/proto$D && mkdir -p /tmp/proto$D
$PY -u $T/proto.py $D $Q/patches/patch-${D}g.json /tmp/proto$D > /tmp/proto$D.log 2>&1
grep -E "dry|ERROR|analysed" /tmp/proto$D.log
[ -f /tmp/proto$D/${D}_0.json ] && $PY $T/protosec.py /tmp/proto$D/${D}_0.json
