"""assemble_court.py HEARINGS_DIR JUDGMENTS_DIR OUT_DIR : the courtroom adapter's training set (FINETUNE-HEARINGS-PLAN
§8f, D-401).

  HEARINGS_DIR   convert_hearings.py's output after punctuate.py (train, dev_full, heldout, test; labels.json from
                 label_bench.py beside them)
  JUDGMENTS_DIR  judgment_turns.py's output (train, heldout, test)

The order of train.jsonl is the order the time box cuts from the end:
  1. bench turns: the hearings' (the lawyer's set, primary) with the judgment turns spread evenly among them, so every
     part of the run sees both and a cut keeps both;
  2. counsel turns from the hearings (round 1 serves the adapter on bench turns only).
Bench turns labelled ASIDE are left out everywhere (train, held-out, test). Every bench reply is checked again as the
live courtroom checks it (packet.normalize_reply): each bracketed id is one of the turn's allowed authorities, and no
bare PLD/SCMR/section/Article citation is left; a reply that fails is left out and counted.
"""
from __future__ import annotations

import collections
import hashlib
import json
import re
import sys
from pathlib import Path

LIVE_BARE = re.compile(r"\b(?:PLD\s+\d{4}|\d{4}\s+SCMR|section\s+\d+[A-Za-z]?|Article\s+\d+[A-Za-z]?)\b", re.I)
MARKER = re.compile(r"\[([A-Z][A-Z0-9-]+)\]")


def read(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()] if path.exists() else []


def bench_ok(ex: dict) -> bool:
    """the live validator's refusals, read from the example itself"""
    payload = json.loads(ex["messages"][1]["content"])
    reply = json.loads(ex["messages"][2]["content"])
    if reply.get("speaker") != "judge" or not reply.get("text"):
        return False
    allowed = {a["id"] for a in payload["allowed_authorities"]}
    text = reply["text"]
    return set(MARKER.findall(text)) <= allowed and not LIVE_BARE.search(MARKER.sub("", text))


def label_key(ex: dict) -> str:
    target = json.loads(ex["messages"][2]["content"])["text"]
    return ex["qid"] + ":" + hashlib.sha256(target.encode()).hexdigest()[:16]


def interleave(primary: list[dict], extra: list[dict]) -> list[dict]:
    """extra spread evenly through primary, both in their own order"""
    out, n, m = [], len(primary), len(extra)
    j = 0
    for i, e in enumerate(primary):
        out.append(e)
        while j < m and (j + 1) * n <= (i + 1) * m:
            out.append(extra[j])
            j += 1
    return out + extra[j:]


def assemble(hearings: Path, judgments: Path, out: Path) -> dict:
    labels = json.loads((hearings / "labels.json").read_text(encoding="utf-8")) if (hearings / "labels.json").exists() else {}
    why = collections.Counter(labels_read=len(labels))

    def keep(rows: list[dict], split: str) -> list[dict]:
        kept = []
        for e in rows:
            if e["task"].startswith("court_judge"):
                # the labels were made on the text before punctuation; the qid alone finds them after it
                label = labels.get(label_key(e)) or next((v for k, v in labels.items() if k.startswith(e["qid"] + ":")), None)
                if label == "ASIDE":
                    why[f"{split}_aside_dropped"] += 1
                    continue
                if not bench_ok(e):
                    why[f"{split}_fails_live_validator"] += 1
                    continue
            kept.append(e)
        return kept

    h_train, j_train = keep(read(hearings / "train.jsonl"), "train"), keep(read(judgments / "train.jsonl"), "train_j")
    bench = [e for e in h_train if e["task"].startswith("court_judge")]
    counsel = [e for e in h_train if not e["task"].startswith("court_judge")]
    train = interleave(bench, j_train) + counsel
    heldout = keep(read(hearings / "heldout.jsonl"), "heldout") + keep(read(judgments / "heldout.jsonl"), "heldout_j")
    test = keep(read(hearings / "test.jsonl"), "test") + keep(read(judgments / "test.jsonl"), "test_j")
    dev = keep(read(hearings / "dev_full.jsonl"), "dev")
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in (("train", train), ("heldout", heldout), ("test", test), ("dev_full", dev)):
        (out / f"{name}.jsonl").write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in rows), encoding="utf-8")
    tasks = collections.Counter(e["task"] for e in train)
    stats = dict(why, train=len(train), bench_hearing=len(bench), bench_judgment=len(j_train), counsel=len(counsel),
                 heldout=dict(collections.Counter(e["task"] for e in heldout)), test=len(test), dev=len(dev),
                 tasks=dict(tasks), chars_train=sum(len(m["content"]) for e in train for m in e["messages"]))
    (out / "assemble_stats.json").write_text(json.dumps(stats, indent=1), encoding="utf-8")
    return stats


if __name__ == "__main__":
    print(json.dumps(assemble(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])), indent=1))
