"""Download the local Piper voices: the default, and the courtroom cast with its Urdu voices (app/voice_cast.py, D-411)."""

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
    print(f"Local Piper voice ready in {destination}")


if __name__ == "__main__":
    main()
