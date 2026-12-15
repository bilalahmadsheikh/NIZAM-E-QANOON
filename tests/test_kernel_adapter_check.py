"""D-382: a Kaggle writer run that loads the adapter must apply it on every request, or it measures the base model.

gen_smoke_kernel.py runs at import (it is a Kaggle script), so its adapter_check is read out of the source and run alone.
"""
import ast
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "tools/kaggle/gen_smoke_kernel.py"


def _check():
    tree = ast.parse(SRC.read_text(encoding="utf-8"))
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "adapter_check")
    ns: dict = {}
    exec(compile(ast.Module(body=[fn], type_ignores=[]), str(SRC), "exec"), ns)
    return ns["adapter_check"]


LORA = "writer-lora-assembly6-step198.gguf"
M = {"alias": "qwen4-35b-a3b-q4km", "ctx": 65536}


def test_the_almp_config_is_refused():
    # almpgw / almpgp / almgen / alxgen: adapter loaded, no arms, no model scale, no prompt arms -> base replies
    with pytest.raises(SystemExit, match="D-382"):
        _check()({"lora": LORA, "parallel": 2, "models": [dict(M)]}, [{"request_id": "a"}, {"request_id": "b"}])


def test_some_prompts_without_arms_are_refused():
    with pytest.raises(SystemExit):
        _check()({"lora": LORA, "models": [dict(M)]}, [{"arms": [{"alias": "t", "lora_scale": 1.0}]}, {}])


def test_one_model_without_a_scale_is_refused():
    with pytest.raises(SystemExit):
        _check()({"lora": LORA, "models": [dict(M, lora_scale=1.0), dict(M, alias="b")]}, [{}])


@pytest.mark.parametrize("cfg,prompts", [
    ({"models": [dict(M)]}, []),                                                       # no adapter at all: the base
    ({"lora": LORA, "arms": [{"alias": "b", "lora_scale": 0.0}, {"alias": "t", "lora_scale": 1.0}]}, [{}]),
    ({"lora": LORA, "models": [dict(M, lora_scale=1.0)]}, [{}]),                         # E1: the live setting
    ({"lora": LORA, "models": [dict(M, lora_scale=0.0)]}, [{}]),                         # the base, said explicitly
    ({"lora": LORA, "models": [dict(M)]}, [{"arms": [{"alias": "t", "lora_scale": 1.0}]}]),   # b1run's per-prompt arms
])
def test_runs_that_say_their_scale_pass(cfg, prompts):
    _check()(cfg, prompts)


def test_the_check_runs_before_the_build():
    text = SRC.read_text(encoding="utf-8")
    assert text.index("adapter_check(CFG") < text.index('stage("build", build)')
