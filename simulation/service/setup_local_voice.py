"""Download the local voices: Piper's default and Urdu cast (app/voice_cast.py, D-411), and the English cast, Kokoro-82M
as ONNX with its voice table (D-415). Kokoro's files are checked against the SHA-256 they were measured with."""

import hashlib
from pathlib import Path
from urllib.request import urlretrieve

from app.config import Settings


VOICES = {
    "en_US-lessac-medium": "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium",
    "en_US-amy-medium": "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/amy/medium",
    "en_US-ryan-medium": "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/ryan/medium",
    "en_US-l2arctic-medium": "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/l2arctic/medium",
    "ur_PK-fasih-medium": "https://huggingface.co/rhasspy/piper-voices/resolve/main/ur/ur_PK/fasih/medium",
    "ur_PK-aegis_female-medium": "https://huggingface.co/rhasspy/piper-voices/resolve/main/ur/ur_PK/aegis_female/medium",
}


# Kokoro-82M (Apache-2.0): the ONNX export from onnx-community, and kokoro-onnx's voice table (MIT), as benchmarked
KOKORO_FILES = {
    "kokoro-v1.0.onnx": ("https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX/resolve/main/onnx/model.onnx",
                         "8fbea51ea711f2af382e88c833d9e288c6dc82ce5e98421ea61c058ce21a34cb"),
    "voices-v1.0.bin": ("https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/voices-v1.0.bin",
                        "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d"),
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> None:
    destination = Settings().voice_dir
    destination.mkdir(parents=True, exist_ok=True)
    for voice, base in VOICES.items():
        for name in (f"{voice}.onnx", f"{voice}.onnx.json"):
            target = destination / name
            if target.is_file() and target.stat().st_size > 0:
                print(f"Already present: {target}")
                continue
            print(f"Downloading {name}…")
            urlretrieve(f"{base}/{name}", target)
            if not target.is_file() or target.stat().st_size == 0:
                raise RuntimeError(f"Download failed: {target}")
    for name, (url, expected) in KOKORO_FILES.items():
        target = destination / name
        if not (target.is_file() and sha256(target) == expected):
            print(f"Downloading {name}…")
            urlretrieve(url, target)
            if sha256(target) != expected:
                raise RuntimeError(f"{name} does not match the file the voices were measured with")
        print(f"Present and checked: {target}")
    print(f"Local voices ready in {destination}")


if __name__ == "__main__":
    main()
