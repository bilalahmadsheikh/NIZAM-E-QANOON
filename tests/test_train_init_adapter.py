"""The trainer's second phase (tools/kaggle/qwen4_train.py init_adapter, D-402): a run starts from a finished adapter's
LoRA weights. Read from the trainer's source, so it runs without the Qwen4 model; needs torch and peft."""
import ast
import json
import pathlib
import types

import pytest

torch = pytest.importorskip("torch")
peft = pytest.importorskip("peft")

_SRC = (pathlib.Path(__file__).resolve().parents[1] / "tools" / "kaggle" / "qwen4_train.py").read_text(encoding="utf-8")
_FNS = [n for n in ast.parse(_SRC).body if isinstance(n, ast.FunctionDef) and n.name == "init_adapter"]
T = types.SimpleNamespace(json=json)
exec(compile(ast.Module(body=_FNS, type_ignores=[]), "qwen4_train.py", "exec"), T.__dict__)


class Tiny(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.q_proj = torch.nn.Linear(8, 8)
        self.o_proj = torch.nn.Linear(8, 8)

    def forward(self, x):
        return self.o_proj(self.q_proj(x))


def _lora(seed, r=4, alpha=4):
    torch.manual_seed(seed)
    m = peft.get_peft_model(Tiny(), peft.LoraConfig(r=r, lora_alpha=alpha, target_modules=["q_proj", "o_proj"]))
    return m


def _lora_weights(m):
    return {k: v.clone() for k, v in m.state_dict().items() if "lora_" in k}


def test_phase_two_starts_from_the_finished_adapter(tmp_path):
    done = _lora(1)
    with torch.no_grad():                                   # a trained adapter: B is no longer zero
        for k, p in done.named_parameters():
            if "lora_B" in k:
                p.copy_(torch.randn_like(p))
    done.save_pretrained(tmp_path / "adapter")
    fresh = _lora(1)                                        # the same base weights, as on the A100; its own LoRA
    with torch.no_grad():
        for k, p in fresh.named_parameters():
            if "lora_" in k:
                p.copy_(torch.randn_like(p))
    before = _lora_weights(fresh)
    info = T.init_adapter(fresh, str(tmp_path / "adapter"), 4, 4)
    after, want = _lora_weights(fresh), _lora_weights(done)
    assert info["tensors"] == 4
    assert any(not torch.equal(before[k], after[k]) for k in after)
    assert all(torch.equal(after[k], want[k]) for k in want)
    x = torch.randn(3, 8)
    assert torch.allclose(fresh(x), done(x))


def test_a_different_rank_is_refused(tmp_path):
    _lora(1, r=8, alpha=8).save_pretrained(tmp_path / "adapter")
    with pytest.raises(SystemExit, match="r 8 alpha 8"):
        T.init_adapter(_lora(2), str(tmp_path / "adapter"), 4, 4)


def test_an_adapter_for_other_layers_is_refused(tmp_path):
    torch.manual_seed(1)
    other = peft.get_peft_model(Tiny(), peft.LoraConfig(r=4, lora_alpha=4, target_modules=["q_proj"]))
    other.save_pretrained(tmp_path / "adapter")
    with pytest.raises(SystemExit, match="LoRA weights missing"):
        T.init_adapter(_lora(2), str(tmp_path / "adapter"), 4, 4)
