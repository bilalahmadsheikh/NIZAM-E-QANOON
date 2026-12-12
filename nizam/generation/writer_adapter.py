"""The writer's shipped fine-tune (D-346): Qwen4-35B-A3B plus the assembly-6 LoRA, served by llama.cpp.

The adapter was trained on assembly-6 (D-319, D-344), converted for llama.cpp with tools/kaggle/convert_qwen4_lora.py
and proven equal to the merged-weight model (D-345). Base 4-bit against tuned 4-bit on one server (FINETUNE-PLAN §0.5)
then shipped it: golden dev verified answers 195 -> 209 of 268 (D-346).

NIZAM_WRITER_LORA chooses what the writer answers with:
  unset   the shipped adapter below;
  off     the base model alone (the comparison's other arm; the courtroom always uses the base);
  FILE@SHA256   another converted adapter, pinned by its file name and full sha256.
This module is in nizam/generation, so the API's pipeline version (and with it the answer cache's key) changes when the
shipped adapter does.
"""
from __future__ import annotations

import os

SHIPPED = dict(file="writer-lora-assembly6-step198.gguf",
               sha256="25e15a176a4a3a836480c2bd4682694fa11b776027e1f07bc8cb7b2dc61647f2", scale=1.0)


def adapter_from_env(value: str | None = None) -> dict | None:
    """the adapter the writer must use, or None for the base model"""
    v = (os.environ.get("NIZAM_WRITER_LORA") if value is None else value)
    if v is None or not v.strip():
        return dict(SHIPPED)
    v = v.strip()
    if v.lower() == "off":
        return None
    file, sep, sha = v.rpartition("@")
    if not sep or not file or len(sha) != 64:
        raise ValueError("NIZAM_WRITER_LORA is 'off' or FILE@SHA256 (D-346)")
    return dict(file=file, sha256=sha.lower(), scale=1.0)
