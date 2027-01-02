"""Makes the voice pack the courtroom serves (D-434) from a render's output: python build_pack.py --lines lines.json
--render DIR [DIR ...] --refs DIR --speaker mio-speaker.onnx --out simulation/voice_pack

For each line the best take that said the right words is kept, as Ogg Opus; a line with no such take is left out and listed, so
the court says it with the live voice rather than wrongly. Each part's loudness is evened towards one level by three parts in
five, so a warning is still louder than an aside. A silence too long for its moment is shortened. The manifest names each part's description and holds its 128-number voice for
the live model, so the reference recordings themselves need not be shipped.
"""
from __future__ import annotations

import argparse
import json
import shutil
from collections import Counter, defaultdict
from pathlib import Path

import av
import numpy as np

from heard import changed, said

LEVEL, EVEN = -21.0, .6   # dBFS of the spoken part, and how much of the way each line is brought to it
# How long a silence inside a line may last, in seconds, before it is shortened. An objection is made on one's feet: a voice that
# stops for a second and a half after "my Lord!" is not objecting. A pause is left longest where it says something.
PAUSE = {"objection": .35, "withdraw": .5, "rephrase": .5, "overruled": .6, "sustained": .6, "call": .6, "chief": .6, "repair": .6,
         "strike": 1.0, "closing": .9, "costly": 1.0, "denial": 1.0, "plea": 1.0, "tale": .9}


def read(path: Path, rate: int) -> np.ndarray:
    with av.open(str(path)) as container:
        resampler = av.AudioResampler(format="flt", layout="mono", rate=rate)
        frames = [out.to_ndarray().ravel() for frame in container.decode(audio=0) for out in resampler.resample(frame)]
        frames += [out.to_ndarray().ravel() for out in resampler.resample(None)]
    return np.concatenate(frames).astype(np.float32)


def loudness(samples: np.ndarray, rate: int) -> float:
    """The level of the words, in dBFS: the pauses between them are not counted."""
    size = int(rate * .03)
    rows = samples[: samples.size // size * size].reshape(-1, size)
    power = (rows ** 2).mean(axis=1)
    return float(10 * np.log10(power[power > power.max() * 1e-3].mean() + 1e-12))


def tighten(samples: np.ndarray, rate: int, longest: float) -> np.ndarray:
    """Shortens each silence inside the line that lasts longer than `longest`, to that and a seventh of what was over, so no two
    end up the same. It is cut from its middle: the end of one word and the breath before the next stay as they were."""
    size, fade = int(rate * .02), int(rate * .02)
    power = (samples[: samples.size // size * size].reshape(-1, size) ** 2).mean(axis=1)
    quiet = np.concatenate([[False], power < power.max() * 10 ** -3.5, [False]])
    edges = np.flatnonzero(quiet[1:] != quiet[:-1])
    kept, at = [], 0
    for start, end in zip(edges[::2] * size, edges[1::2] * size):
        if start == 0 or end >= power.size * size or end - start <= longest * rate:
            continue
        half = int(longest * rate + (end - start - longest * rate) / 7) // 2
        left = samples[at:start + half].copy()
        ramp = np.linspace(0, 1, fade, dtype=np.float32)
        left[-fade:] = left[-fade:] * (1 - ramp) + samples[end - half - fade:end - half] * ramp
        kept.append(left)
        at = end - half
    return np.concatenate([*kept, samples[at:]])


def write(path: Path, samples: np.ndarray, rate: int) -> None:
    pcm = (np.clip(samples, -1, 1) * 32767).astype(np.int16)[None]
    with av.open(str(path), "w", format="ogg") as container:
        stream = container.add_stream("libopus", rate=rate, layout="mono", options={"b": "56000", "application": "voip"})
        for start in range(0, pcm.shape[1], 960):
            block = pcm[:, start:start + 960]
            if block.shape[1] < 960:
                block = np.pad(block, ((0, 0), (0, 960 - block.shape[1])))
            frame = av.AudioFrame.from_ndarray(block.copy(), format="s16", layout="mono")
            frame.rate, frame.pts = rate, start
            for packet in stream.encode(frame):
                container.mux(packet)
        for packet in stream.encode(None):
            container.mux(packet)


def right(take: dict, line: dict) -> bool:
    """A take is used when it said the line, by its sounds (heard.py), at a speaking pace and in the part's own voice. The voice is
    compared with a reference that speaks Hindi, and the measure falls when the language changes: defence counsel's English is .43
    by it, though a second encoder puts it as near her own Urdu (.75) as the Judge's is to his (.73), and another woman at .28."""
    if changed(line, take["heard"]) or take["same"] is not None and take["same"] < .30 or not 1.1 <= take["rate"] <= 5.6:
        return False
    return said(line, take["heard"]) or take["ok"] and any(letter.isdigit() for letter in take["heard"])


def takes(folder: Path) -> dict[str, tuple[dict, Path]]:
    """The take a render kept of each line, and its recording."""
    kept: dict[str, dict] = {}
    for rows in folder.rglob("takes-*.jsonl"):
        for take in map(json.loads, rows.read_text(encoding="utf-8").splitlines()):
            old = kept.get(take["key"])
            if old is None or (take["ok"], take["worth"]) > (old["ok"], old["worth"]):
                kept[take["key"]] = take
    audio = {path.stem: path for path in folder.rglob("*.flac")}
    return {key: (take, audio[key]) for key, take in kept.items() if key in audio}


def choose(folders: list[Path], wanted: dict[str, dict], accepted: set[str] = frozenset()) -> dict[str, tuple[dict, Path]]:
    best: dict[str, tuple[dict, Path]] = {}
    for folder in folders:
        for key, (take, audio) in takes(folder).items():
            if key in wanted and (key in accepted or right(take, wanted[key])) and (key not in best or take["worth"] > best[key][0]["worth"]):
                best[key] = (take, audio)
    return best


def refused(folders: list[Path], wanted: dict[str, dict]) -> dict[str, tuple[dict, Path]]:
    best = choose(folders, wanted)
    return {key: found for folder in folders for key, found in takes(folder).items() if key in wanted and key not in best}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lines", type=Path, required=True)
    parser.add_argument("--render", type=Path, nargs="+", required=True)
    parser.add_argument("--refs", type=Path, required=True)
    parser.add_argument("--voices", type=Path, required=True, help="voices.json: {part: {described, chosen}}")
    parser.add_argument("--speaker", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--add", action="store_true", help="keep every line the pack already has and add only the new ones (another trial's)")
    parser.add_argument("--accept", type=Path, help="keys passed by a second listening (listen_again.py), one a line")
    args = parser.parse_args()
    wanted = {line["key"]: line for line in json.loads(args.lines.read_text(encoding="utf-8"))}
    accepted = {row.split()[0] for row in args.accept.read_text(encoding="utf-8").splitlines() if row.strip()} if args.accept else set()
    best = choose(args.render, wanted, accepted)
    lines, total, levels = {}, 0.0, defaultdict(list)
    held = json.loads((args.out / "manifest.json").read_text(encoding="utf-8"))["lines"] if args.add else {}
    if not args.add and (args.out / "lines").exists():
        shutil.rmtree(args.out / "lines")
    (args.out / "lines").mkdir(parents=True, exist_ok=args.add)
    for key, (take, audio) in sorted(best.items()):
        if key in held:
            continue
        samples = tighten(read(audio, 48000), 48000, PAUSE.get(wanted[key]["moment"], .8))
        level = loudness(samples, 48000)
        samples = samples * 10 ** ((LEVEL - level) * EVEN / 20)
        peak = float(np.max(np.abs(samples)))
        samples = samples * min(1.0, .89 / peak)
        write(args.out / "lines" / f"{key}.ogg", samples, 48000)
        line, seconds = wanted[key], samples.size / 48000
        total += seconds
        levels[line["part"]].append(level)
        lines[key] = {"part": line["part"], "text": line["text"], "moment": line["moment"], "seconds": round(seconds, 2), "file": f"lines/{key}.ogg"}
    import onnxruntime

    encoder = onnxruntime.InferenceSession(str(args.speaker), providers=["CPUExecutionProvider"])
    voices = json.loads(args.voices.read_text(encoding="utf-8"))
    for part, voice in voices.items():
        vector = encoder.run(None, {"audio16k": read(args.refs / f"{part}.wav", 16000)[None]})[0][0]
        voice["speaker"] = [round(float(value), 5) for value in vector]
    manifest = {"made_with": "openbmb/VoxCPM2 (Apache-2.0); voices designed from the descriptions below, none a real person's", "voices": voices, "lines": {**held, **lines}}
    (args.out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    missing = [line for key, line in wanted.items() if key not in best and key not in held]
    size = sum(path.stat().st_size for path in (args.out / "lines").iterdir()) / 1e6
    print(f"{len(held)} kept; {len(lines)} of {len(wanted)} lines, {total / 60:.1f} minutes, {size:.1f} MB; left out", Counter(line["part"] for line in missing))
    for line in missing[:40]:
        print("  not recorded:", line["part"], "|", line["text"][:110])


if __name__ == "__main__":
    main()
