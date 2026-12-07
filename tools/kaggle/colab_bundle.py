"""colab_bundle.py ASSEMBLY OUT_DIR : the training run's one upload, and its notebook (D-313).

OUT_DIR/nizam-train-bundle.zip holds what the Colab run reads, each file's sha256 in manifest.json (the notebook checks
every one before use):
  data/train.jsonl, data/heldout.jsonl, data/report.json, data/audit.json   the assembled training set
  code/qwen4_probe_worker.py, code/qwen4_train.py                           the training code, LF line ends
The notebook (tools/kaggle/colab/qwen4_train.ipynb, also copied to OUT_DIR) runs, in order: Drive, hardware, install,
unpack + verify, tokenize (cached on Drive), the L4 tests (kernel fusion benchmark; checkpoint and resume through
Drive), the A100 80 GB training run (resumes by itself), a monitor, and the result.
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
    ("markdown", """# Nizam-e-Qanoon: the writer's fine-tune (Qwen4-35B-A3B, LoRA), D-313

**Before the first run:** upload `nizam-train-bundle.zip` to Google Drive as `MyDrive/nizam-ft/nizam-train-bundle.zip`.

| Runtime | Run cells |
|---|---|
| any (CPU is enough) | 1 Drive · 2 hardware · 3 install · 4 unpack · 5 tokenize (cached on Drive) |
| **L4** (tests) | 1–4 · 6 kernel-fusion benchmark · 7 checkpoint + resume through Drive |
| **A100 80 GB** (the run) | 1–4 · 8 start or resume the training · 9 monitor (re-run any time) · 10 result |

If a session ends, start a new one and run 1–4 and 8 again: training resumes from the newest checkpoint on Drive
(saved every 30 minutes). Nothing is trimmed; the Supreme Court is in no example; tokens stay in files."""),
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
print('bundle on Drive:', os.path.exists(BUNDLE))"""),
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
    print('-> A100 80 GB class: run cell 8 (training). Host RAM needed: ~41 GB n-gram table + layer inputs beyond the GPU budget.')
elif GPU_GIB > 20 and SMEM > 69640:
    print('-> L4 class: run the tests, cells 6 and 7.')
else:
    print('-> this GPU cannot train Qwen4 (memory or shared memory): CPU cells 1-5 only.')"""),
    ("code", f"""# 3. Install (pinned as the probes ran them)
!pip install -q {PINS} 2>&1 | tail -n 2"""),
    ("code", """# 4. Unpack the bundle and check every file against its sha256
import hashlib, json, zipfile
shutil.rmtree(WORK, ignore_errors=True)
zipfile.ZipFile(BUNDLE).extractall(WORK)
man = json.load(open(f'{WORK}/manifest.json'))
bad = [f for f, h in man['files'].items() if hashlib.sha256(open(f'{WORK}/{f}', 'rb').read()).hexdigest() != h]
assert not bad, f'sha256 mismatch: {bad}'
print('bundle', man['assembly'], 'built', man['built'], '| files verified:', len(man['files']))
print(json.dumps(man['counts'], indent=1))
import sys
sys.path.insert(0, f'{WORK}/code')
TRAIN = f'python {WORK}/code/qwen4_train.py'
DATA = f'{WORK}/data'"""),
    ("code", """# 5. Tokenize train and held-out (CPU; cached on Drive by the data file's sha256, so it runs once)
!{TRAIN} tokenize --data {DATA} --out {RUN} --src {SRC}"""),
    ("code", """# 6. L4 TEST: kernel fusion (torch.compile) on the first 4 real layers, real examples at 16k and 29k tokens.
# Each mode in its own process; equality against eager by the first example's loss and LoRA gradients.
import json, statistics, subprocess, torch
BENCH = '/content/bench'
os.makedirs(BENCH, exist_ok=True)
res = {}
for mode in ('none', 'residual', 'layer'):
    out = f'{BENCH}/{mode}'
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    for f in os.listdir(RUN):                     # the token cache, so the bench does not tokenize again
        if f.startswith('tokens-'):
            os.symlink(f'{RUN}/{f}', f'{out}/{f}')
    cmd = (f'{TRAIN} train --data {DATA} --out {out} --src {SRC} --keep-shards --layers 4 --small-ngram '
           f'--pick-tokens 16384,29273 --pick-repeat 3 --accum 1 --ckpt-minutes 100000 --ckpt-gpu-gib 0 --no-eval '
           f'--fresh --compile {mode} --grads-out {out}/g.pt')
    p = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    log = [json.loads(x) for x in open(f'{out}/train_log.jsonl')] if os.path.exists(f'{out}/train_log.jsonl') else []
    by = {}
    for r in log:
        by.setdefault(r['tokens'], []).append(r['seconds'])
    res[mode] = dict(ok=p.returncode == 0, steady={t: statistics.median(s[1:]) for t, s in by.items() if len(s) > 1},
                     first={t: s[0] for t, s in by.items()}, peak=max((r['peak_gib'] or 0) for r in log) if log else None,
                     tail=p.stdout[-600:] + p.stderr[-1500:] if p.returncode else '')
    print(mode, json.dumps({k: v for k, v in res[mode].items() if k != 'tail'}), res[mode]['tail'])
ref = torch.load(f'{BENCH}/none/g.pt')
for mode in ('residual', 'layer'):
    if os.path.exists(f'{BENCH}/{mode}/g.pt'):
        g = torch.load(f'{BENCH}/{mode}/g.pt')
        rel = sorted(float((g['grads'][k] - ref['grads'][k]).norm() / (ref['grads'][k].norm() + 1e-12)) for k in ref['grads'])
        res[mode]['equal'] = dict(loss_diff=abs(g['loss'] - ref['loss']), median_rel=rel[len(rel) // 2], max_rel=rel[-1])
        print(mode, 'vs none:', res[mode]['equal'])
# the fastest mode whose loss matches eager to 1e-3 and whose gradients stay within 1e-2 (run-to-run noise was ~1e-3)
ok = [m for m in ('residual', 'layer') if res[m]['ok'] and res[m].get('equal', {}).get('loss_diff', 1) < 1e-3
      and res[m]['equal']['max_rel'] < 1e-2]
speed = lambda m: sum(res[m]['steady'].values())
best = min(['none'] + ok, key=speed) if res['none']['ok'] else 'none'
json.dump(dict(results=res, best=best), open(f'{RUN}/bench.json', 'w'), indent=1, default=str)
print('best mode:', best, '(saved to', f'{RUN}/bench.json)')"""),
    ("code", """# 7. L4 TEST: checkpoint and resume through Drive on the GPU (4 layers, NF4 experts, 8 examples, 4 optimizer steps):
# 2 steps and a checkpoint, then a new process resumes and finishes; the log must show steps 3 and 4 after the resume.
T7 = f'{DRIVE}/test-resume'
shutil.rmtree(T7, ignore_errors=True)
os.makedirs(T7)
for f in os.listdir(RUN):                         # the token cache, linked, not copied
    if f.startswith('tokens-'):
        os.symlink(f'{RUN}/{f}', f'{T7}/{f}')
base = (f'{TRAIN} train --data {DATA} --out {T7} --src {SRC} --keep-shards --layers 4 --small-ngram --max-examples 8 '
        f'--accum 2 --ckpt-minutes 0 --ckpt-gpu-gib 0 --no-eval')
a = subprocess.run(base + ' --fresh --stop-after-steps 2', shell=True, capture_output=True, text=True)
b = subprocess.run(base, shell=True, capture_output=True, text=True)
print(a.stdout[-800:], a.stderr[-800:] if a.returncode else '')
print(b.stdout[-1500:], b.stderr[-800:] if b.returncode else '')
print('checkpoints:', sorted(os.listdir(f'{T7}/ckpt')), '| adapter:', os.path.exists(f'{T7}/adapter/adapter_model.safetensors'))"""),
    ("code", """# 8. A100 80 GB: START OR RESUME THE TRAINING (runs in the background; the newest checkpoint on Drive is resumed)
assert GPU_GIB > 70, 'the full model needs an A100 80 GB class GPU (21 GiB weights + up to ~30 GiB working memory at 57.7k tokens)'
best = json.load(open(f'{RUN}/bench.json'))['best'] if os.path.exists(f'{RUN}/bench.json') else 'none'
cmd = (f'nohup {TRAIN} train --data {DATA} --out {RUN} --src {SRC} --compile {best} --ckpt-gpu-gib 24 '
       f'--ckpt-minutes 30 --keep 2 >> {RUN}/console.log 2>&1 &')
print(cmd)
subprocess.Popen(cmd, shell=True)
print('started: run cell 9 to watch it')"""),
    ("code", """# 9. MONITOR (re-run any time)
import json, statistics, time
print(open(f'{RUN}/console.log').read()[-1500:] if os.path.exists(f'{RUN}/console.log') else 'no console log yet')
if os.path.exists(f'{RUN}/train_log.jsonl'):
    log = [json.loads(x) for x in open(f'{RUN}/train_log.jsonl')]
    man = json.load(open(f'{WORK}/manifest.json'))
    n = man['counts']['train_rows']
    done = log[-1]['example'] + 1
    recent = log[-50:]
    spe = statistics.mean(r['seconds'] for r in recent)
    print(f"examples {done}/{n} ({100 * done / n:.1f}%), optimizer step {log[-1]['opt_step']}, "
          f"last 50: {spe:.1f} s an example, loss {statistics.mean(r['loss'] for r in recent):.4f}, "
          f"peak {max(r['peak_gib'] or 0 for r in recent):.1f} GiB; ~{(n - done) * spe / 3600:.1f} h left")
!ls -la {RUN}/ckpt 2>/dev/null | tail -n 3
!nvidia-smi --query-gpu=utilization.gpu,memory.used --format=csv,noheader"""),
    ("code", """# 10. RESULT: the run summary, held-out loss and the adapter (PEFT format, on Drive)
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
