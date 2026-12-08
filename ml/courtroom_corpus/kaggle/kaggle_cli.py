"""Shared, portable Kaggle CLI invocation for the local launch scripts."""
import os
import shutil
import subprocess
import time
from pathlib import Path

_LEGACY_WINDOWS_CLI = Path(r"D:\tools\kaggle-venv\Scripts\kaggle.exe")


def kaggle_path() -> str:
    """Use an explicit CLI, then the existing local install, then PATH."""
    if configured := os.environ.get("KAGGLE_CLI"):
        return configured
    if _LEGACY_WINDOWS_CLI.is_file():
        return str(_LEGACY_WINDOWS_CLI)
    if found := shutil.which("kaggle"):
        return found
    raise RuntimeError("Kaggle CLI not found. Install it or set KAGGLE_CLI.")


def kaggle(*args: str, check: bool = True, attempts: int = 6, timeout: int = 6 * 3600) -> str:
    """Run the Kaggle CLI using the launchers' increasing retry delay."""
    for attempt in range(attempts):
        result = subprocess.run([kaggle_path(), *args], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        if result.returncode == 0 or not check:
            break
        if attempt + 1 < attempts:
            time.sleep(60 * (attempt + 1))
    if check and result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip())
    return result.stdout
