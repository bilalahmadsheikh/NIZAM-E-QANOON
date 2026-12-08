"""protosec.py DUMP.json : the sections a prototype tree builds, and a count of provisions whose text still holds a
footnote's words (a footnote that leaked into the law). Used by readproto.sh (D-242)."""
import json
import re
import sys

d = json.load(open(sys.argv[1], encoding="utf-8"))
F = d["fields"]
ix = {f: i for i, f in enumerate(F)}
secs = [r[ix["label"]] for r in d["built"] if r[ix["kind"]] in ("section", "article", "rule")]
print("sections built:", secs)
pat = re.compile(r"rep\. (by|ibid)|Subs\. ibid|Statement of Objects|S\. G\. G\.|w\. e\. f\.", re.I)
# These repeal stubs are printed as numbered sections above the footnote rule.
repeal_citation = (
    "Rep. by the Sind Laws (Adaptation, Revision, Repeal and Declaration) "
    "Ordinance, 1955 (Sind 5 of 1955), s. 6, Sch. II."
)
reviewed_stubs = {
    (5764, "12"): repeal_citation,
    (5565, "2"): "[Amendment of Explanation to section 9 of Act III of 1909.] " + repeal_citation,
}
leaks = []
for row in d["built"]:
    text = row[ix["text"]] or ""
    label = row[ix["label"]]
    if row[ix["kind"]] == "section" and text == reviewed_stubs.get((d["document_id"], label)):
        print(f"reviewed printed repeal stub: section {label}")
    elif pat.search(text):
        leaks.append(row[ix["path"]][-25:])
print("footnote words in text:", len(leaks), leaks[:5])
