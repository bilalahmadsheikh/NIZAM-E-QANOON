"""convert_qwen4_lora.py LLAMA_CPP_DIR [convert_lora_to_gguf.py's arguments] : the writer's PEFT adapter as a GGUF LoRA
that llama.cpp loads on the served Qwen4 build (D-344).

llama.cpp's converter writes Qwen4's base model with each linear-attention layer's in_proj_qkv and in_proj_z as ONE
tensor, attn_qkv_gate = [qkv ; gate] (rows concatenated: `_merge_shared_input`), and the served 4-bit build
(ggml-org/Qwen4-35B-A3B-GGUF @ 06c1bf2) has exactly that tensor, blk.N.attn_qkv_gate.weight [2048, 12288]. For a LoRA
the converter skips the merge and writes attn_qkv and attn_gate apart, which llama.cpp refuses ("LoRA tensor
'blk.0.attn_gate.weight' does not exist in base model"). This runs llama.cpp's own convert_lora_to_gguf.py with that one
step added for LoRA tensors:

    [B1 A1 ; B2 A2]  =  [[B1, 0], [0, B2]] @ [A1 ; A2]          (rank r -> 2r)

and llama.cpp scales a LoRA by alpha / rank with the rank read from each tensor (lora_b's first dimension), so the
merged B is doubled to keep alpha / r. Everything else (names, the V-head reorder, metadata) is the converter's.
tools/kaggle/qwen4_lora_gguf_check.py proves the result against transformers. Run with --no-lazy (the adapter is small).
"""
from __future__ import annotations

import os
import runpy
import sys


def main() -> None:
    llama = os.path.abspath(sys.argv[1])
    sys.path[:0] = [llama, os.path.join(llama, "gguf-py")]
    import torch
    from conversion import qwen

    base = qwen._LinearAttentionVReorderBase
    plain = base._merge_shared_input

    def merge(self, new_name, data, bid):
        if not hasattr(data, "get_lora_A_B") or not self._SHARED_INPUT_MERGES or bid is None:
            yield from plain(self, new_name, data, bid)
            return
        layer_types = self.hparams.get("layer_types")
        if layer_types is None:
            is_linear = bid < self.hparams["num_hidden_layers"] and (bid + 1) % self.hparams.get("full_attention_interval", 4) != 0
        else:
            is_linear = bid < len(layer_types) and layer_types[bid] == "linear_attention"
        match = next(((merged, parts.index(part)) for merged, parts, linear_only in self._SHARED_INPUT_MERGES
                      if merged in qwen.gguf.MODEL_TENSORS[self.model_arch]
                      for part in parts
                      if (is_linear or not linear_only) and self.match_model_tensor_name(new_name, part, bid)), None)
        if match is None:
            yield (new_name, data)
            return
        merged, idx = match
        halves = self._merge_parts.setdefault((bid, merged), {})
        halves[idx] = data
        if len(halves) < 2:
            return
        del self._merge_parts[(bid, merged)]
        (a1, b1), (a2, b2) = halves[0].get_lora_A_B(), halves[1].get_lora_A_B()
        a = torch.cat([a1, a2], dim=0)                                      # [2r, in]
        b = torch.zeros(b1.shape[0] + b2.shape[0], b1.shape[1] + b2.shape[1], dtype=b1.dtype)
        b[:b1.shape[0], :b1.shape[1]] = b1
        b[b1.shape[0]:, b1.shape[1]:] = b2
        yield (self.format_tensor_name(merged, bid), type(halves[0])(a, b * 2))   # alpha / 2r * 2 = alpha / r

    base._merge_shared_input = merge
    sys.argv = [os.path.join(llama, "convert_lora_to_gguf.py")] + sys.argv[2:]
    runpy.run_path(sys.argv[0], run_name="__main__")


if __name__ == "__main__":
    main()
