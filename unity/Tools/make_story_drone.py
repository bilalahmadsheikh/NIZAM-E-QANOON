"""Synthesises the prologue's music bed (D-414): a tanpura-style drone, our own sound, no recording or licence involved.

Four plucked strings (Pa, Sa, Sa, low Sa) in the tanpura's cycle, each a Karplus-Strong string with a long decay and a
soft nonlinearity for the jawari bridge's buzz, under a low room tone. The loop is seamless: every pluck that rings past
the end is folded back onto the start. Run:  python unity/Tools/make_story_drone.py
"""
import wave
from pathlib import Path

import numpy as np

RATE = 32000
SA = 130.81  # C3: the drone's tonic, low under a narrator
CYCLE = 4.8  # seconds for the four plucks
CYCLES = 10
OUT = Path(__file__).resolve().parents[1] / "Assets" / "Resources" / "Audio" / "story_drone.wav"


def pluck(freq: float, seconds: float, rng: np.random.Generator, brightness: float = .5) -> np.ndarray:
    n = int(seconds * RATE)
    period = RATE / freq
    delay = int(period)
    frac = period - delay
    line = rng.uniform(-1, 1, delay)
    line = np.convolve(line, np.ones(3) / 3, mode="same")  # a felt-soft attack, not a pick
    out = np.empty(n)
    decay = .9993  # a tanpura string rings for many seconds
    previous = 0.0
    for i in range(n):
        index = i % delay
        sample = line[index]
        following = line[(index + 1) % delay]
        value = decay * ((1 - frac) * sample + frac * following)
        value = brightness * value + (1 - brightness) * previous  # the string's loss: a one-pole low-pass
        previous = value
        line[index] = value
        out[i] = sample
    buzz = np.tanh(out * 2.2) / np.tanh(2.2)  # the jawari's buzz: soft clipping brightens the sustain
    return .55 * out + .45 * buzz


def main() -> None:
    rng = np.random.default_rng(1414)
    total = int(CYCLE * CYCLES * RATE)
    mix = np.zeros(total)
    strings = [SA * 1.5 / 2, SA, SA, SA / 2]  # Pa (below Sa), Sa, Sa, low Sa
    ring = 9.0
    for cycle in range(CYCLES):
        for k, freq in enumerate(strings):
            start = int((cycle * CYCLE + k * CYCLE / 4 + rng.uniform(-.02, .02)) * RATE) % total
            note = pluck(freq * (1 + rng.uniform(-.0015, .0015)), ring, rng, brightness=.52 if k < 3 else .6)
            note *= (.8 if k == 0 else .7 if k < 3 else 1.0) * np.linspace(1, 0, len(note)) ** .5
            end = start + len(note)
            if end <= total:
                mix[start:end] += note
            else:  # fold the ringing tail onto the loop's start
                mix[start:] += note[: total - start]
                mix[: end - total] += note[total - start:]
    room = np.convolve(rng.normal(0, 1, total), np.ones(400) / 400, mode="same")  # a low, dark room tone
    mix += .25 * room / (np.abs(room).max() + 1e-9) * np.abs(mix).max() * .15
    mix /= np.abs(mix).max()
    mix *= .6  # headroom: the narrator rides on top
    pcm = (mix * 32767).astype(np.int16)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(OUT), "wb") as handle:
        handle.setnchannels(1); handle.setsampwidth(2); handle.setframerate(RATE); handle.writeframes(pcm.tobytes())
    print(f"wrote {OUT} ({total / RATE:.0f} s, {OUT.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
