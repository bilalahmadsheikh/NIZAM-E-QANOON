#!/bin/bash
# repair_doc.sh DOC SUFFIX "REASON" : record a page reading of a RELEASED law and release it again in one go (D-240/D-241).
# Prerequisite: .artifacts/recrawl-queue/specs/spec-DOC.json and patches/patch-DOC<SUFFIX>.json from the dry run
# (merge_edits -> txedit -> pagewrite -> specover -> blockfix) and a prototype (proto.py) read and accepted.
#   1. hold: a truthful verify_text_quality review row takes the law out of the release for the replay (the release
#      gate refuses a text change on a released tree otherwise; memory: released-doc-repair-needs-hold);
#   2. retire older text patches whose locator lies in a re-read block (retire_overlap.py, as txgo);
#   3. record the readings (record_curation_patch.py --apply);
#   4. replay the one document with an approved release change naming the owner ruling;
#   5. adjudicate structural candidates; re-run the verifier chain, which appends passing rows and lifts the hold;
#   6. report: release state, section census, leak scan.
# The owner rule (D-241): no law is left held -- the script stops loudly if the law is not released at the end.
set -u -o pipefail
cd /mnt/e/Nizam_e_Qanoon; export PYTHONPATH=.
D=$1; S=$2; WHY=$3
Q=.artifacts/recrawl-queue
PY=.venv/bin/python
echo "== hold $D"
./nz psql -v ON_ERROR_STOP=1 -v doc="$D" -v reason="$WHY" -tA <<'SQL' || exit 1
INSERT INTO extraction_verification (document_id, verifier, reference_extractor, outcome, problems, hints, detail)
SELECT :doc, 'nizam.verify_text_quality/2', 'assistant-page-review-hold', 'review',
       jsonb_build_array('misread text layer repaired from a page reading (D-240)'), '[]'::jsonb,
       jsonb_build_object('reason', 'taken out of the release for the replay of its page reading; the verifier chain is re-run at once', 'owner', :'reason')
 WHERE EXISTS (SELECT 1 FROM v_release_instrument r WHERE r.document_id = :doc);
SQL
echo "== retire older patches (the whole-law reading re-states every page and its set-asides)"
$PY tools/evidence/ocr-garble-2026-12-02/retire_before.py $D $(date +%F) \
   "superseded by the whole-law page reading of $(date +%F) (D-240), which re-states every page and its set-asides" --apply | tail -1 || exit 2
# A whole-block patch with different text also supersedes a prior whole-block
# patch when the new text still includes its old replacement as a substring.
$PY tools/recrawl/retire_overlap.py "$Q/specs/spec-$D.json" --apply | tail -1 || exit 2
echo "== record"
if ! records=$($PY tools/record_curation_patch.py --readings "$Q/patches/patch-$D$S.json" --apply 2>&1); then
  printf '%s\n' "$records"
  echo "!! $D recording failed; resolve the hold before running another repair" >&2
  exit 2
fi
grep -E 'recorded[[:space:]]+[0-9]+|refused[[:space:]]+:|REFUSED' <<< "$records"
echo "== replay"
if ! replay=$($PY -m nizam.workers.segment --document "$D" --redo --include-review --approve-release-change "$WHY" 2>&1) ||
   ! grep -Eq '^segmented 1, failed 0,' <<< "$replay"; then
  printf '%s\n' "$replay"
  echo "!! $D replay did not verify; resolve the hold before running another repair" >&2
  exit 2
fi
grep -oE 'segmented [0-9]+, failed [0-9]+|S7=[0-9]+->[0-9]+|sec=[0-9]+->[0-9]+' <<< "$replay" | cut -c1-240
$PY tools/adjudicate_structural_candidates.py --apply >/dev/null 2>&1
echo "== verifiers"
LANE=$(./nz psql -tAc "SELECT lane FROM document WHERE id=$D")
$PY -m nizam.workers.verify_extraction --document-id $D 2>&1 | tail -1
$PY -m nizam.workers.verify_order --document-id $D 2>&1 | tail -1
$PY -m nizam.workers.verify_text_quality --document-id $D 2>&1 | tail -1
[ "$LANE" = "E4" ] && $PY -m nizam.workers.verify_ocr --document-id $D 2>&1 | tail -1
# the text-quality verifier does not read every document (lane E4 or a scan it does not compare); where the hold is still
# its latest row after the chain ran, a lift row supersedes it, as tools/evidence/hold-6548-7585-2026-11-12.sql (12 Nov),
# guarded: only while the hold is the latest, and only after the replay rebuilt the tree
./nz psql -v ON_ERROR_STOP=1 -v doc="$D" -v lane="$LANE" -v reason="$WHY" -tA >/dev/null <<'SQL' || exit 2
INSERT INTO extraction_verification (document_id, verifier, reference_extractor, outcome, problems, hints, detail)
SELECT :doc, 'nizam.verify_text_quality/2', 'assistant-page-review-hold-lifted', 'passed', '[]'::jsonb, '[]'::jsonb,
       jsonb_build_object('reason', 'hold lifted: the page reading (D-240) was recorded and the tree replayed; the '
              'text-quality verifier did not re-read this document (lane ' || :'lane' || '), so the hold was its latest row; the '
              'extraction and OCR verifier rows are the document evidence', 'owner', :'reason')
 WHERE (SELECT reference_extractor FROM extraction_verification
         WHERE document_id = :doc AND verifier = 'nizam.verify_text_quality/2'
         ORDER BY verified_at DESC, id DESC LIMIT 1) = 'assistant-page-review-hold';
SQL
echo "== state"
bash tools/recrawl/rel.sh $D
REL=$(./nz psql -tAc "SELECT count(*) FROM v_release_instrument WHERE document_id=$D")
$PY tools/evidence/ocr-garble-2026-12-02/census.py $D 2>&1 | grep -v DataFusion
$PY tools/recrawl/leakscan.py $D 2>&1 | head -5 | cut -c1-200
[ "$REL" -ge 1 ] || { echo "!! $D IS NOT RELEASED -- fix before anything else (owner rule D-241)"; exit 2; }
echo "== $D released"
