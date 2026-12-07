"""colab_bundle.py ASSEMBLY OUT_DIR : the training run's one upload, and its notebook (D-313).

OUT_DIR/nizam-train-bundle.zip holds what the Colab run reads, each file's sha256 in manifest.json (the notebook checks
every one before use):
  data/train.jsonl, data/heldout.jsonl, data/report.json, data/audit.json   the assembled training set
  code/qwen4_probe_worker.py, code/qwen4_train.py                           the training code, LF line ends
The notebook (tools/kaggle/colab/qwen4_train.ipynb, also copied to OUT_DIR) runs, in order: Drive, hardware, install,
unpack + verify, tokenize (cached on Drive), the A100 80 GB training run (resumes by itself; refuses a second copy),
a monitor, and the result (D-319: the L4 tests ran on 7 Dec and left the notebook).
Upload the zip to Google Drive as MyDrive/nizam-ft/nizam-train-bundle.zip.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CODE = ["tools/kaggle/qwen4_probe_worker.py", "tools/kaggle/qwen4_train.py"]
DATA = ["train.jsonl", "heldout.jsonl", "report.json", "audit.json"]
PINS = ("transformers==5.26.0 peft==0.22.0 bitsandbytes==0.50.2 accelerate flash-linear-attention==0.6.1 tiktoken "
        "safetensors 'huggingface_hub>=0.25' sentencepiece 'jinja2>=3.1.6'")

CELLS = [
    ("markdown", """# Nizam-e-Qanoon: the writer's fine-tune (Qwen4-35B-A3B, LoRA)

**Bundle:** `MyDrive/nizam-ft/nizam-train-bundle.zip` (copied there from the laptop's Google Drive folder).

| Runtime | Run cells |
|---|---|
| **CPU now (optional, saves A100 time)** | 1 → 2 → 3 → 4 → 5 (tokenize; cached on Drive) |
| **A100 80 GB (the run)** | 1 → 2 → 3 → 4 → 6 (start or resume) → 7 (monitor, re-run any time) → 8 (result) |

If the session or quota ends, open a new A100 session and run 1 → 2 → 3 → 4 → 6 again. Training resumes from the newest
checkpoint on Drive (saved every 30 minutes, the last 2 kept). Keep this browser tab open while it trains.
The L4 tests (kernel fusion, resume through Drive) ran on 7 Dec (D-314); they are in git history before D-319."""),
    ("code", """# 1. Google Drive and paths
from google.colab import drive
drive.mount('/content/drive')
import os
DRIVE = '/content/drive/MyDrive/nizam-ft'
BUNDLE = f'{DRIVE}/nizam-train-bundle.zip'
RUN = f'{DRIVE}/run-1'            # checkpoints, logs, adapter
WORK = '/content/nizam'           # code and data, unpacked
SRC = '/content/q4src'            # model config, tokenizer, streamed shards
os.makedirs(RUN, exist_ok=True)
print('bundle on Drive:', os.path.exists(BUNDLE), '| run folder:', sorted(os.listdir(RUN))[:10])"""),
    ("code", """# 2. Hardware: GPU, shared memory per block (fla's DeltaNet backward needs > 69,640 bytes), RAM, disk
import shutil, subprocess, torch
print(subprocess.run('nvidia-smi --query-gpu=name,memory.total --format=csv,noheader', shell=True,
                     capture_output=True, text=True).stdout.strip() or 'no GPU')
RAM = os.sysconf('SC_PAGE_SIZE') * os.sysconf('SC_PHYS_PAGES') / 2**30
GPU_GIB, SMEM = 0, 0
if torch.cuda.is_available():
    p = torch.cuda.get_device_properties(0)
    GPU_GIB, SMEM = p.total_memory / 2**30, getattr(p, 'shared_memory_per_block_optin', 0)
    print(f'{p.name}: {GPU_GIB:.1f} GiB, sm {p.major}.{p.minor}, shared memory per block {SMEM}')
print(f'RAM {RAM:.1f} GiB, disk free {shutil.disk_usage("/content").free / 2**30:.0f} GiB, CPUs {os.cpu_count()}')
if GPU_GIB > 70 and SMEM > 69640:
    print('-> A100 80 GB class: run cell 6 (training).', '' if RAM >= 64 else
          f'WARNING: {RAM:.0f} GiB RAM; the run needs ~55 GiB of host memory (n-gram table 38 GiB). Ask before starting.')
elif GPU_GIB > 20:
    print('-> not an 80 GB GPU: the full model does not fit. CPU cells 1-5 only.')
else:
    print('-> no training GPU: CPU cells 1-5 only (tokenizing is fine here).')"""),
    ("code", f"""# 3. Install (pinned as the probes ran them)
!pip install -q {PINS} 2>&1 | tail -n 2"""),
    ("code", """# 4. Unpack the bundle and check every file against its sha256
import hashlib, json, sys, zipfile
shutil.rmtree(WORK, ignore_errors=True)
zipfile.ZipFile(BUNDLE).extractall(WORK)
man = json.load(open(f'{WORK}/manifest.json'))
bad = [f for f, h in man['files'].items() if hashlib.sha256(open(f'{WORK}/{f}', 'rb').read()).hexdigest() != h]
assert not bad, f'sha256 mismatch: {bad}'
print('bundle', man['assembly'], 'built', man['built'], '| files verified:', len(man['files']))
print(json.dumps(man['counts'], indent=1))
sys.path.insert(0, f'{WORK}/code')
TRAIN = f'python {WORK}/code/qwen4_train.py'
DATA = f'{WORK}/data'"""),
    ("code", """# 5. Tokenize train and held-out (CPU is enough; cached on Drive by the data file's sha256, so it runs once).
# Optional: cell 6 tokenizes by itself if the cache is missing, but on A100 time.
!{TRAIN} tokenize --data {DATA} --out {RUN} --src {SRC}
!ls -la {RUN} | grep tokens-"""),
    ("code", """# 6. A100 80 GB: START OR RESUME THE TRAINING (background process; the newest checkpoint on Drive is resumed)
assert GPU_GIB > 70, 'the full model needs an A100 80 GB class GPU'
running = subprocess.run("pgrep -f 'qwen4_train[.]py train'", shell=True, capture_output=True, text=True).stdout.split()
assert not running, f'training is already running (pids {running}): run cell 7 to watch it'
best = json.load(open(f'{RUN}/bench.json'))['best'] if os.path.exists(f'{RUN}/bench.json') else 'residual'   # D-314
cmd = (f'nohup {TRAIN} train --data {DATA} --out {RUN} --src {SRC} --compile {best} --ckpt-gpu-gib 24 '
       f'--ckpt-minutes 30 --keep 2 >> {RUN}/console.log 2>&1 &')
print(cmd)
subprocess.Popen(cmd, shell=True)
print('started. First ~20 min: model streams in (~10 min), kernels compile (~3 min), then the preflight runs the '
      'longest example once. Run cell 7 to watch.')"""),
    ("code", """# 7. MONITOR (re-run any time)
import json, statistics
print(open(f'{RUN}/console.log').read()[-1500:] if os.path.exists(f'{RUN}/console.log') else 'no console log yet')
log = [json.loads(x) for x in open(f'{RUN}/train_log.jsonl') if x.strip()] if os.path.exists(f'{RUN}/train_log.jsonl') else []
if log:
    n = json.load(open(f'{WORK}/manifest.json'))['counts']['train_rows']
    done = log[-1]['example'] + 1
    recent = log[-50:]
    spe = statistics.mean(r['seconds'] for r in recent)
    print(f"examples {done}/{n} ({100 * done / n:.1f}%), optimizer step {log[-1]['opt_step']}, "
          f"last 50: {spe:.1f} s an example, loss {statistics.mean(r['loss'] for r in recent):.4f}, "
          f"peak {max(r['peak_gib'] or 0 for r in recent):.1f} GiB; ~{(n - done) * spe / 3600:.1f} h left")
else:
    print('no training steps logged yet (loading, compiling or preflight)')
print('training process:', subprocess.run("pgrep -f 'qwen4_train[.]py train'", shell=True, capture_output=True, text=True).stdout.split() or 'NOT running')
!ls -la {RUN}/ckpt 2>/dev/null | tail -n 3
!nvidia-smi --query-gpu=utilization.gpu,memory.used --format=csv,noheader
!free -g | head -n 2"""),
    ("code", """# 8. RESULT: the run summary, held-out loss and the adapter (PEFT format, on Drive)
print(open(f'{RUN}/summary.json').read() if os.path.exists(f'{RUN}/summary.json') else 'not finished yet')
!ls -la {RUN}/adapter 2>/dev/null"""),
]


def lf(path: Path) -> bytes:
    return path.read_bytes().replace(b"\r\n", b"\n")


def notebook() -> dict:
    def cell(kind, src):
        lines = src.split("\n")
        body = [x + "\n" for x in lines[:-1]] + [lines[-1]]
        c = dict(cell_type=kind, metadata={}, source=body)
        if kind == "code":
            c.update(execution_count=None, outputs=[])
        return c
    return dict(nbformat=4, nbformat_minor=5, cells=[cell(k, s) for k, s in CELLS],
                metadata=dict(accelerator="GPU", colab=dict(provenance=[], gpuType="A100"),
                              kernelspec=dict(name="python3", display_name="Python 3"), language_info=dict(name="python")))


def main() -> int:
    asm, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    files, counts = {}, {}
    z = out / "nizam-train-bundle.zip"
    with zipfile.ZipFile(z, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for name in DATA:
            p = asm / name
            if not p.exists():
                continue
            b = p.read_bytes()
            zf.writestr(f"data/{name}", b)
            files[f"data/{name}"] = hashlib.sha256(b).hexdigest()
            if name.endswith(".jsonl"):
                counts[name.split(".")[0] + "_rows"] = b.count(b"\n")
        for c in CODE:
            b = lf(ROOT / c)
            zf.writestr(f"code/{Path(c).name}", b)
            files[f"code/{Path(c).name}"] = hashlib.sha256(b).hexdigest()
        man = dict(assembly=asm.name, built=time.strftime("%Y-%m-%d %H:%M"), files=files, counts=counts)
        zf.writestr("manifest.json", json.dumps(man, indent=1))
    nb = json.dumps(notebook(), indent=1, ensure_ascii=False)
    (ROOT / "tools/kaggle/colab").mkdir(parents=True, exist_ok=True)
    (ROOT / "tools/kaggle/colab/qwen4_train.ipynb").write_text(nb, encoding="utf-8")
    (out / "qwen4_train.ipynb").write_text(nb, encoding="utf-8")
    print(json.dumps(dict(zip=str(z), mb=round(z.stat().st_size / 2**20, 1), **man), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
