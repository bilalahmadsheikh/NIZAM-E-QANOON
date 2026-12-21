"""D-403: one container that loads the model once and takes test after test, so debugging pays the 7-minute load once
(each one-shot job paid it again: ~$0.40 a load). It stays warm between calls for SCALEDOWN seconds, then stops; stop
it sooner with `modal app stop nizam-court-lab`.

  modal deploy tools/modal/court_lab.py                       # nothing runs until the first call
  python tools/modal/court_lab.py path/to/test.py             # run a test file's code in the loaded container

A test is plain Python run with these names already defined: model, T (qwen4_train), W (qwen4_probe_worker), a (the
trainer's arguments), rows (train.jsonl tokenized), params (the LoRA weights), torch, F, vol, out (a dict the call
returns as JSON). Its print() output comes back too. State (patches, saved gradients in `keep`) carries over between
calls in the same container. GPU: the A100 40 GB (tests at one or two examples peak ~25 GiB; $2.19/h against $2.69).
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import pathlib
import sys
import time
import traceback

import modal

KAGGLE = pathlib.Path(__file__).resolve().parents[1] / "kaggle"
CODE, SRC = "/root/code", "/root/q4src"
SCALEDOWN = 10 * 60                                          # idle seconds before the container stops itself

app = modal.App("nizam-court-lab")
vol = modal.Volume.from_name("nizam-court")
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("torch==2.15.0", "transformers==5.26.0", "peft==0.22.0", "bitsandbytes==0.50.2", "accelerate",
                 "flash-linear-attention==0.6.1", "tiktoken", "safetensors", "huggingface_hub>=0.25", "sentencepiece",
                 "jinja2>=3.1.6")
    .add_local_file(KAGGLE / "qwen4_train.py", "/root/code/qwen4_train.py")
    .add_local_file(KAGGLE / "qwen4_probe_worker.py", "/root/code/qwen4_probe_worker.py")
)


@app.cls(image=image, gpu="A100-40GB", cpu=4, memory=64 * 1024, volumes={"/vol": vol}, timeout=30 * 60,
         scaledown_window=SCALEDOWN, max_containers=1)
class Lab:
    @modal.enter()
    def load(self):
        import torch
        import torch.nn.functional as F
        sys.path.insert(0, CODE)
        import qwen4_probe_worker as W
        import qwen4_train as T
        t0 = time.time()
        a = T.args(["train", "--data", "/vol/data/p2", "--out", "/vol/runs/lab", "--src", SRC,
                    "--init-adapter", "/vol/adapter-court-1"])
        os.makedirs(a.out, exist_ok=True)                    # tokenized() keeps its cache there
        rows = T.tokenized(a.data, a.out, a.src, "train.jsonl")
        model, info = T.load_model(a.src, a.layers, a.device, nf4=a.nf4, shard_dir=a.shard_dir, dtype=a.torch_dtype)
        model, pinfo = T.prepare(model, a)
        T.init_adapter(model, a.init_adapter, a.rank, a.alpha)
        model.train()
        W.CKPT["gpu_budget"] = int(a.ckpt_gpu_gib * 2**30)
        self.ns = dict(model=model, T=T, W=W, a=a, rows=rows, torch=torch, F=F, vol=vol, json=json, time=time,
                       params=[p for p in model.parameters() if p.requires_grad], keep={},
                       loaded=dict(seconds=round(time.time() - t0, 1), gpu=torch.cuda.get_device_name(0), **pinfo))
        print("lab ready", self.ns["loaded"], flush=True)

    @modal.method()
    def run(self, code: str) -> dict:
        buf, t = io.StringIO(), time.time()
        self.ns["out"] = {}
        try:
            with contextlib.redirect_stdout(buf):
                exec(compile(code, "<test>", "exec"), self.ns)
            err = None
        except Exception:                                      # noqa: BLE001 - the container stays loaded
            err = traceback.format_exc()[-3000:]
        return dict(stdout=buf.getvalue()[-20000:], out=self.ns.get("out"), error=err,
                    seconds=round(time.time() - t, 1), loaded=self.ns["loaded"])


if __name__ == "__main__":
    fn = modal.Cls.from_name("nizam-court-lab", "Lab")()
    res = fn.run.remote(open(sys.argv[1], encoding="utf-8").read())
    print(json.dumps(res, indent=1, default=str))
