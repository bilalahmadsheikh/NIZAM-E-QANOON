"""Listen to the courtroom (D-412): what each line sounds like, measured, so a voice can be checked without ears.

For every WAV it reports the length, the speaking pace (words a second), the median pitch, the loudness and any clipping,
and what Whisper hears, scored against the words the line was meant to say (word error rate). Two ways in:

  nq_listen.py say <part> "<text>" [<text> ...]   synthesise each line in the part's cast voice, then listen to it
  nq_listen.py hear <wav or folder> [...]        listen to WAVs already made; a line's intended words are read from a
                                                 .txt beside it with the same name, when there is one
Options: --out <folder> keeps the synthesised WAVs (default E:/nizam-data/unity409/voices/listen), --model base|small
(Whisper size; default base), --lang en|ur.

Run in WSL with the courtroom service's environment, from the repository root:
    ~/simvenv/bin/python unity/Tools/nq_listen.py say narrator_01 "Lahore. A winter evening."
"""
from __future__ import annotations

import argparse
import io
import re
import sys
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "simulation" / "service"))


def read_wav(data: bytes) -> tuple[np.ndarray, int]:
    with wave.open(io.BytesIO(data)) as handle:
        rate, width, channels = handle.getframerate(), handle.getsampwidth(), handle.getnchannels()
        frames = handle.readframes(handle.getnframes())
    if width != 2:
        raise ValueError("only 16-bit PCM WAV is read")
    samples = np.frombuffer(frames, "<i2").astype(np.float32) / 32768.0
    if channels > 1:
        samples = samples.reshape(-1, channels).mean(axis=1)
    return samples, rate


def median_pitch(samples: np.ndarray, rate: int) -> float:
    """Median fundamental frequency of the voiced frames, by autocorrelation (70-400 Hz)."""
    found = []
    size, hop = 2048, 1024
    for start in range(0, samples.size - size, hop):
        frame = samples[start:start + size] - samples[start:start + size].mean()
        if np.sqrt(np.mean(frame ** 2)) < .025:
            continue
        corr = np.correlate(frame, frame, "full")[size - 1:]
        low, high = rate // 400, rate // 70
        lag = low + int(np.argmax(corr[low:high]))
        if corr[lag] > .3 * corr[0]:
            found.append(rate / lag)
    return float(np.median(found)) if found else 0.0


_UNITS = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
_TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()
_ORDINAL = {"one": "first", "two": "second", "three": "third", "five": "fifth", "eight": "eighth", "nine": "ninth", "twelve": "twelfth"}


def _spoken(number: int) -> str:
    if number < 20:
        return _UNITS[number]
    if number < 100:
        return _TENS[number // 10] + ("" if number % 10 == 0 else " " + _UNITS[number % 10])
    if number < 1000:
        return _UNITS[number // 100] + " hundred" + ("" if number % 100 == 0 else " " + _spoken(number % 100))
    return str(number)


def _ordinal(number: int) -> str:
    spoken = _spoken(number).split()
    last = spoken[-1]
    spoken[-1] = _ORDINAL.get(last, (last[:-1] + "ieth") if last.endswith("y") else last + "th")
    return " ".join(spoken)


def words(text: str) -> list[str]:
    """Words to compare, with numerals spoken out ("14th" -> "fourteenth", "25" -> "twenty five") so that a digit Whisper
    writes for a number the line spells out is not counted as an error."""
    text = re.sub(r"\b(\d{1,3})(st|nd|rd|th)\b", lambda match: _ordinal(int(match.group(1))), text.casefold())
    text = re.sub(r"\b\d{1,3}\b", lambda match: _spoken(int(match.group(0))), text)
    return re.findall(r"[\w']+", text)


def word_error_rate(expected: str, heard: str) -> float:
    ref, hyp = words(expected), words(heard)
    if not ref:
        return 0.0
    row = list(range(len(hyp) + 1))
    for i, r in enumerate(ref, start=1):
        previous, row[0] = row[0], i
        for j, h in enumerate(hyp, start=1):
            previous, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, previous + (r != h))
    return row[-1] / len(ref)


class Ear:
    def __init__(self, model: str) -> None:
        from faster_whisper import WhisperModel
        self.model = WhisperModel(model, device="cpu", compute_type="int8", cpu_threads=4)

    def hear(self, samples: np.ndarray, rate: int, language: str) -> str:
        if rate != 16000:  # Whisper listens at 16 kHz
            positions = np.arange(0, samples.size, rate / 16000)
            samples = np.interp(positions, np.arange(samples.size), samples).astype(np.float32)
        segments, _info = self.model.transcribe(samples, language=language, beam_size=5, vad_filter=False)
        return " ".join(segment.text.strip() for segment in segments).strip()


def report(name: str, data: bytes, expected: str, ear: Ear, language: str) -> dict:
    samples, rate = read_wav(data)
    seconds = samples.size / rate
    heard = ear.hear(samples, rate, language)
    peak = float(np.max(np.abs(samples))) if samples.size else 0.0
    loud = 20 * np.log10(max(float(np.sqrt(np.mean(samples ** 2))), 1e-9))
    row = {"line": name, "seconds": round(seconds, 2), "words_per_second": round(len(words(expected or heard)) / seconds, 2) if seconds else 0,
           "pitch_hz": round(median_pitch(samples, rate), 1), "rms_dbfs": round(loud, 1), "clipped_pct": round(100 * float(np.mean(np.abs(samples) > .995)), 2),
           "peak": round(peak, 3), "heard": heard}
    if expected:
        row["wer"] = round(word_error_rate(expected, heard), 3)
    return row


def print_rows(rows: list[dict]) -> None:
    for row in rows:
        wer = f" WER {row['wer']:.0%}" if "wer" in row else ""
        print(f"{row['line']}: {row['seconds']} s, {row['words_per_second']} words/s, pitch {row['pitch_hz']} Hz, {row['rms_dbfs']} dBFS, "
              f"clipped {row['clipped_pct']}%{wer}\n    heard: {row['heard']}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mode", choices=("say", "hear"))
    parser.add_argument("target")
    parser.add_argument("items", nargs="*")
    parser.add_argument("--out", default="/mnt/e/nizam-data/unity409/voices/listen")
    parser.add_argument("--model", default="base")
    parser.add_argument("--lang", default="")
    args = parser.parse_args()
    ear = Ear(args.model)
    rows = []
    if args.mode == "say":
        from app.config import Settings
        from app.voice import LocalVoiceService, TtsRequest
        from app.voice_cast import is_urdu
        service = LocalVoiceService(Settings(voice_enabled=True))
        out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
        for index, text in enumerate(args.items, start=1):
            urdu = is_urdu(text, args.lang)
            data = service.synthesize(TtsRequest(characterId=args.target, voice=args.target, text=text), urdu=urdu)
            name = f"{args.target}-{index:02d}"
            (out / f"{name}.wav").write_bytes(data); (out / f"{name}.txt").write_text(text, encoding="utf-8")
            rows.append(report(name, data, text, ear, "ur" if urdu else "en"))
    else:
        paths = []
        for item in [args.target, *args.items]:
            path = Path(item)
            paths += sorted(path.glob("*.wav")) if path.is_dir() else [path]
        for path in paths:
            sidecar = path.with_suffix(".txt")
            expected = sidecar.read_text(encoding="utf-8").strip() if sidecar.is_file() else ""
            language = args.lang or ("ur" if expected and re.search(r"[\u0600-\u06FF]", expected) else "en")
            rows.append(report(path.stem, path.read_bytes(), expected, ear, language))
    print_rows(rows)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
