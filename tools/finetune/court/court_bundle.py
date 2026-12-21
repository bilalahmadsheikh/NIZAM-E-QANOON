"""court_bundle.py DATA_DIR OUT_DIR : the courtroom adapter's one upload and notebook (FINETUNE-HEARINGS-PLAN §8, D-401).

The writer's proven bundle and notebook (tools/kaggle/colab_bundle.py), pointed at the courtroom data and its budget:
  bundle   MyDrive/nizam-court-ft/nizam-court-bundle.zip   (data/train.jsonl, data/heldout.jsonl, the training code)
  run      MyDrive/nizam-court-ft/court-1                   (checkpoints, logs, the adapter)
  (its own folder: the Colab account's Drive already has a nizam-ft folder from the writer's runs, owner 21 Dec)
  train    --accum 8 --deadline-minutes 100 --deadline-reserve-minutes 10   (1 h 45 min on the 80 GB, 2 h 25 min on the 40 GB)
  resume   checkpoints every 10 min (last 3), adapter-latest beside each, the time box kept over sessions
The writer's notebook (tools/kaggle/colab/qwen4_train.ipynb) is never touched.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools" / "kaggle"))
import colab_bundle as CB  # noqa: E402

BUNDLE = "nizam-court-bundle.zip"
FOLDER = "nizam-court-ft"
RUN = "court-1"
# D-401: the owner's budget is 1 h 45 min on an A100 80 GB or 2 h 25 min on an A100 40 GB (the same speed per step,
# D-310/D-311); ~5 min is kept for Colab's start, so the box from the trainer's start is 100 or 140 minutes
TRAIN_FLAGS = "--accum 8 --deadline-minutes {100 if GPU_GIB > 70 else 140} --deadline-reserve-minutes 10"
SWAPS = [
    ("nizam-train-bundle.zip", BUNDLE),
    # owner, 21 Dec: the Colab account's Drive already has nizam-ft (the writer's runs), so the court run has its own
    ("MyDrive/nizam-ft", f"MyDrive/{FOLDER}"),
    ("f'{DRIVE}/run-1'", f"f'{{DRIVE}}/{RUN}'"),
    # D-401: checkpoints every 10 min, the last 3 kept (a disconnect loses at most ~10 of the ~65 training minutes)
    ("--ckpt-gpu-gib 24 '", "--ckpt-gpu-gib {24 if GPU_GIB > 70 else 6} '"),
    ("--ckpt-minutes 30 --keep 2", f"--ckpt-minutes 10 --keep 3 {TRAIN_FLAGS}"),
    ("the writer's fine-tune", "the courtroom adapter's fine-tune (D-401: 1 h 45 min on an A100 80 GB, or 2 h 25 min on a 40 GB)"),
    ("saved every 30 minutes, the last 2 kept",
     "saved every 10 minutes, the last 3 kept; a usable adapter is written beside each one in court-1/adapter-latest. "
     "The time box (100 min on the 80 GB, 140 on the 40 GB) counts every session (court-1/budget.json), so a resume spends only what is left"),
    # D-401: the court set's longest example is ~6.8k characters (a few thousand tokens): an A100 40 GB holds it
    # (D-310: ~18 GiB of working memory beside the weights, about 25k tokens). The preflight runs it first.
    ("| **A100 80 GB (the run)** |", "| **A100 40 or 80 GB (the run)** |"),
    ("if GPU_GIB > 70 and SMEM > 69640:", "if GPU_GIB > 35 and SMEM > 69640:"),
    ("-> A100 80 GB class: run cell 6 (training).",
     "-> A100 (40 or 80 GB): run cell 6 (training; the court set is short, its longest example a few thousand tokens)."),
    ("-> not an 80 GB GPU: the full model does not fit. CPU cells 1-5 only.",
     "-> not an A100: the full model does not fit (the L4 would need block swap, not built). CPU cells 1-5 only."),
    ("# 6. A100 80 GB: START", "# 6. A100 (40 or 80 GB): START"),
    ("assert GPU_GIB > 70, 'the full model needs an A100 80 GB class GPU'",
     "assert GPU_GIB > 35, 'the court run needs an A100 (40 or 80 GB)'"),
]


def notebook() -> dict:
    nb = CB.notebook()
    text = json.dumps(nb, ensure_ascii=False)
    for old, new in SWAPS:
        old_j, new_j = json.dumps(old, ensure_ascii=False)[1:-1], json.dumps(new, ensure_ascii=False)[1:-1]
        if old_j not in text:
            raise SystemExit(f"the writer's notebook changed: {old!r} not found")
        text = text.replace(old_j, new_j)
    return json.loads(text)


def main(argv=None) -> int:
    data, out = (Path(x) for x in (argv or sys.argv[1:3]))
    out.mkdir(parents=True, exist_ok=True)
    files, counts = {}, {}
    z = out / BUNDLE
    with zipfile.ZipFile(z, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for name in ("train.jsonl", "heldout.jsonl"):
            b = (data / name).read_bytes()
            zf.writestr(f"data/{name}", b)
            files[f"data/{name}"] = hashlib.sha256(b).hexdigest()
            counts[name.split(".")[0] + "_rows"] = b.count(b"\n")
        for c in CB.CODE:
            b = CB.lf(ROOT / c)
            zf.writestr(f"code/{Path(c).name}", b)
            files[f"code/{Path(c).name}"] = hashlib.sha256(b).hexdigest()
        man = dict(assembly=data.name, built=time.strftime("%Y-%m-%d %H:%M"), files=files, counts=counts)
        zf.writestr("manifest.json", json.dumps(man, indent=1))
    nb = json.dumps(notebook(), indent=1, ensure_ascii=False)
    (ROOT / "tools/kaggle/colab/qwen4_court_train.ipynb").write_text(nb, encoding="utf-8")
    (out / "qwen4_court_train.ipynb").write_text(nb, encoding="utf-8")
    print(json.dumps(dict(zip=str(z), mb=round(z.stat().st_size / 2**20, 1), **man), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
