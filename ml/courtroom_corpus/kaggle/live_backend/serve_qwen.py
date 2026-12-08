"""Temporary live inference server for an *active* Kaggle GPU notebook.

Run this file from a Kaggle notebook after attaching the versioned Qwen model input.
It accepts only bearer-authenticated requests from the existing local courtroom
service; it does not expose a courtroom API or hold a copy of the legal corpus.
"""
from __future__ import annotations

import hashlib
import json
import os
import secrets
import threading
from typing import Any

import torch
import uvicorn
from fastapi import Depends, FastAPI, HTTPException, Request
from pydantic import BaseModel, Field
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig, DynamicCache


MODEL_PATH = os.environ.get("NQ_MODEL_PATH", "")
TOKEN = os.environ.get("NQ_KAGGLE_TUNNEL_TOKEN", "")
# The launcher sends only this digest, so the usable token never reaches Kaggle's stored source.
TOKEN_SHA256 = os.environ.get("NQ_KAGGLE_TUNNEL_TOKEN_SHA256", "") or (hashlib.sha256(TOKEN.encode()).hexdigest() if len(TOKEN) >= 32 else "")
MODEL_NAME = os.environ.get("NQ_KAGGLE_MODEL", "Qwen/Qwen3-14B")
MAX_REQUEST_BYTES = 200_000
PREFILL_CHUNK = 512  # reading a long prompt in one pass ran a T4 out of memory

if not MODEL_PATH:
    raise RuntimeError("Set NQ_MODEL_PATH to the attached Kaggle Qwen model directory; do not download it at request time.")
if len(TOKEN_SHA256) != 64:
    raise RuntimeError("Set NQ_KAGGLE_TUNNEL_TOKEN (32+ random characters) or NQ_KAGGLE_TUNNEL_TOKEN_SHA256.")

tokenizer = AutoTokenizer.from_pretrained(MODEL_PATH)
quant = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.float16)
model = AutoModelForCausalLM.from_pretrained(MODEL_PATH, quantization_config=quant, device_map="balanced", dtype=torch.float16)
model.eval()
print("NQ_DEVICES=" + str(sorted(set(map(str, model.hf_device_map.values())))), flush=True)
MODEL_DIGEST = hashlib.sha256(f"{MODEL_NAME}:{MODEL_PATH}".encode()).hexdigest()[:16]
generation_lock = threading.Lock()


class GenerateRequest(BaseModel):
    system: str = Field(min_length=1, max_length=30_000)
    payload: dict[str, Any]
    schema_: dict[str, Any] = Field(alias="schema")


def require_token(request: Request) -> None:
    value = request.headers.get("Authorization", "")
    presented = hashlib.sha256(value.removeprefix("Bearer ").encode()).hexdigest()
    if not value.startswith("Bearer ") or not secrets.compare_digest(presented, TOKEN_SHA256):
        raise HTTPException(401, "Unauthorized")


app = FastAPI(title="Nizam-e-Qanoon temporary Kaggle inference")


@app.middleware("http")
async def request_size_limit(request: Request, call_next):
    length = request.headers.get("content-length")
    if length and int(length) > MAX_REQUEST_BYTES:
        raise HTTPException(413, "Request is too large")
    return await call_next(request)


@app.get("/ready", dependencies=[Depends(require_token)])
def ready() -> dict[str, str | bool]:
    return {"ready": True, "model": MODEL_NAME, "digest": f"kaggle:{MODEL_DIGEST}", "detail": "Kaggle GPU model is ready"}


@app.post("/shutdown", dependencies=[Depends(require_token)])
def shutdown() -> dict[str, bool]:
    """Exit so the launcher job ends and stops using GPU quota."""
    threading.Timer(1.0, os._exit, args=(0,)).start()
    return {"stopping": True}


@app.post("/v1/generate", dependencies=[Depends(require_token)])
def generate(body: GenerateRequest) -> dict[str, str]:
    instruction = (
        f"{body.system}\n\nReturn JSON only. It must validate against this JSON Schema:\n"
        f"{json.dumps(body.schema_, ensure_ascii=False)}"
    )
    messages = [{"role": "system", "content": instruction}, {"role": "user", "content": json.dumps(body.payload, ensure_ascii=False)}]
    with generation_lock, torch.inference_mode():
        inputs = tokenizer(tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True, enable_thinking=False),
                           return_tensors="pt", add_special_tokens=False).to(model.device)
        prompt_tokens = inputs["input_ids"].shape[1]
        print(f"NQ_PROMPT_TOKENS={prompt_tokens}", flush=True)
        cache = output = None
        try:
            cache = DynamicCache()
            # All but the last token go in here; generate() continues from the cache.
            for start in range(0, prompt_tokens - 1, PREFILL_CHUNK):
                model(input_ids=inputs["input_ids"][:, start:min(start + PREFILL_CHUNK, prompt_tokens - 1)],
                      past_key_values=cache, use_cache=True, logits_to_keep=1)
            output = model.generate(**inputs, past_key_values=cache,
                                    max_new_tokens=int(body.payload.get("generation", {}).get("num_predict", 400)),
                                    do_sample=False, repetition_penalty=1.05)
            content = tokenizer.decode(output[0][prompt_tokens:], skip_special_tokens=True).strip()
        except torch.OutOfMemoryError:
            raise HTTPException(503, f"GPU out of memory for a prompt of {prompt_tokens} tokens")
        finally:
            del inputs, output, cache
            torch.cuda.empty_cache()
    return {"content": content, "model": MODEL_NAME, "digest": f"kaggle:{MODEL_DIGEST}"}


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
