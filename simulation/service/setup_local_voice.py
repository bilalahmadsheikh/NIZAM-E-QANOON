"""Download the single local Piper voice required by the active service."""

from pathlib import Path
from urllib.request import urlretrieve

from app.config import Settings


VOICES = {
    "en_US-lessac-medium": "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium",
    "en_US-amy-medium": "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/amy/medium",
    "en_US-ryan-medium": "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/ryan/medium",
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
