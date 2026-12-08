"""Merge per-page reviewed overrides into a pagewrite spec in place.

An edits file may include overrides, overrides_fix, and keep_blocks by page.
The last field keeps reviewed raw blocks that pagewrite would otherwise set aside.
"""
import json, sys
spec = json.load(open(sys.argv[1], encoding="utf-8"))
ed = json.load(open(sys.argv[2], encoding="utf-8"))
for p, block_ids in (ed.get("keep_blocks") or {}).items():
    page = spec["pages"][p]
    keep = set(block_ids)
    aside = page.get("set_aside", [])
    if keep - set(aside):
        raise SystemExit(f"page {p}: keep_blocks must identify blocks set aside on that page")
    page["set_aside"] = [block_id for block_id in aside if block_id not in keep]
for p, ov in (ed.get("overrides") or {}).items():
    spec["pages"][p].setdefault("overrides", {}).update(ov)
    if (ed.get("overrides_fix") or {}).get(p):
        spec["pages"][p]["overrides_fix"] = ed["overrides_fix"][p]
json.dump(spec, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
