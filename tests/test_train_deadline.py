"""The trainer's time box (tools/kaggle/qwen4_train.py fit_steps, budget_used, D-401): the courtroom adapter's A100
budget, kept across Colab sessions."""
import ast
import pathlib
import types

# pure arithmetic: read the two functions from the trainer's source so this runs where torch is not installed
_SRC = (pathlib.Path(__file__).resolve().parents[1] / "tools" / "kaggle" / "qwen4_train.py").read_text(encoding="utf-8")
_FNS = [n for n in ast.parse(_SRC).body if isinstance(n, ast.FunctionDef) and n.name in ("fit_steps", "budget_used")]
T = types.SimpleNamespace()
exec(compile(ast.Module(body=_FNS, type_ignores=[]), "qwen4_train.py", "exec"), T.__dict__)


def test_no_estimate_before_a_steady_step_keeps_the_whole_pass():
    assert T.fit_steps(1, 50, [], 100.0, 6000.0, 600.0) == 50


def test_the_reserve_is_kept():
    # steady 60 s steps; 1,500 s gone of 6,000; 600 s kept: 3,900 s left -> 65 steps more
    assert T.fit_steps(3, 500, [60.0, 60.0], 1500.0, 6000.0, 600.0) == 3 + 65


def test_the_median_not_the_mean():
    assert T.fit_steps(0, 500, [60.0, 60.0, 900.0], 0.0, 600.0, 0.0) == 10


def test_never_fewer_than_done_nor_more_than_the_pass():
    assert T.fit_steps(10, 12, [60.0, 60.0], 100.0, 6000.0, 600.0) == 12
    assert T.fit_steps(10, 50, [60.0, 60.0], 7000.0, 6000.0, 600.0) == 10


def test_the_budget_counts_every_session_to_its_last_record():
    sessions = [dict(start=0.0, last=3000.0), dict(start=5000.0, last=5000.0)]   # a disconnect, then a new session
    assert T.budget_used(sessions, now=5600.0, t_start=5000.0) == 3000.0 + 600.0


def test_a_first_session_counts_from_its_own_start():
    assert T.budget_used([dict(start=10.0, last=10.0)], now=70.0, t_start=10.0) == 60.0
