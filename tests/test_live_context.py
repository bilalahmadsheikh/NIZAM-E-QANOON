"""D-364: the live writer serves the context the golden answer runs were measured at, so no measured prompt fails
live for want of room (nothing is trimmed to fit, owner rule)."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _int(path: str, pattern: str) -> int:
    m = re.search(pattern, (ROOT / path).read_text(encoding="utf-8"), re.M)
    assert m, f"{pattern} not found in {path}"
    return int(m.group(1))


def test_live_context_is_the_measured_one():
    live = _int("ml/courtroom_corpus/kaggle/live_backend/launch_live_qwen4.py", r"^CTX = (\d+)")
    measured = _int("tools/kaggle/answer_layer_run.py", r"ctx=(\d+)\)")
    assert live >= measured == 65536


def test_live_server_takes_the_context():
    text = (ROOT / "ml/courtroom_corpus/kaggle/live_backend/launch_live_qwen4.py").read_text(encoding="utf-8")
    assert "-c @CTX@" in text and '"@CTX@": str(CTX)' in text
