"""Render the SRS diagrams: docs/srs/diagrams/*.puml -> docs/srs/figures/*.png (D-342).

    python tools/srs/render_diagrams.py            render every diagram
    python tools/srs/render_diagrams.py 01 05      render the diagrams whose file names start with these

PlantUML is pinned by version and sha256. The jar lives outside the repository (NIZAM_PLANTUML_JAR, default
E:/nizam-data/tools/) and is downloaded once if missing. It needs Java 11 or later. Layout uses PlantUML's built-in
Smetana engine (style.iuml), so Graphviz is not needed and every machine draws the same picture.
"""
from __future__ import annotations

import hashlib
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

VERSION = "1.2026.10"
SHA256 = "e9bc9e6b2eb715e8c0c929f3dcb5fc1923be13f37599b09c293c66d354e88686"
URL = f"https://github.com/plantuml/plantuml/releases/download/v{VERSION}/plantuml-{VERSION}.jar"

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "docs" / "srs" / "diagrams"
OUT = ROOT / "docs" / "srs" / "figures"


def jar() -> Path:
    base = Path(os.environ.get("NIZAM_PLANTUML_JAR", "E:/nizam-data/tools"))
    path = base if base.suffix == ".jar" else base / f"plantuml-{VERSION}.jar"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        print(f"downloading PlantUML {VERSION} -> {path}")
        urllib.request.urlretrieve(URL, path)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != SHA256:
        raise SystemExit(f"{path}: sha256 {digest} is not the pinned {SHA256}; delete it and run again")
    return path


def main(prefixes: list[str]) -> int:
    files = sorted(p for p in SRC.glob("*.puml") if not prefixes or p.name.startswith(tuple(prefixes)))
    if not files:
        raise SystemExit("no diagram matched")
    OUT.mkdir(parents=True, exist_ok=True)
    cmd = ["java", "-jar", str(jar()), "-tpng", "-failfast2", "-charset", "UTF-8", "-o", str(OUT), *map(str, files)]
    result = subprocess.run(cmd)
    if result.returncode == 0:
        for f in files:
            print(f"{f.name} -> figures/{f.stem}.png")
    return result.returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
