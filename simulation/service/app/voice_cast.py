"""Who speaks in which voice (D-411): each courtroom part has its own Piper voice, pace and pitch, and Urdu
lines are read by Piper's Urdu voices, offline. Before this every part fell back to one American voice.

English parts use the L2-ARCTIC model's speakers whose first language is Hindi (ASI, RRBI male; SVBI, TNI
female; psi.engr.tamu.edu/l2-arctic-corpus), the nearest South Asian English Piper has; the corpus is
CC BY-NC 4.0, fine for this non-commercial project and recorded in D-411. Urdu parts use ur_PK-fasih (male)
and ur_PK-aegis_female (MIT). No voice imitates a real person.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np

L2ARCTIC = "en_US-l2arctic-medium"
URDU_MALE = "ur_PK-fasih-medium"
URDU_FEMALE = "ur_PK-aegis_female-medium"


@dataclass(frozen=True)
class Casting:
    model: str
    speaker: str | None = None      # a speaker name in the model's speaker_id_map
    length_scale: float = 1.0       # above 1 is slower
    semitones: float = 0.0          # pitch offset, kept within about two semitones so the voice stays natural
    noise_scale: float = 0.6        # Piper's prosody variation
    noise_w: float = 0.7            # Piper's rhythm variation; higher reads less flat


# The bench speaks slowest and lowest; State counsel brisk; the witness a little hesitant.
CAST: dict[str, dict[str, Casting]] = {
    "judge_01": {"en": Casting(L2ARCTIC, "ASI", 1.12, -1.5, .55, .6), "ur": Casting(URDU_MALE, None, 1.1, -1.5, .55, .6)},
    "prosecutor_01": {"en": Casting(L2ARCTIC, "RRBI", .94, 0.0, .65, .8), "ur": Casting(URDU_MALE, None, .95, 1.0, .65, .8)},
    "defence_01": {"en": Casting(L2ARCTIC, "SVBI", .98, 0.0, .65, .8), "ur": Casting(URDU_FEMALE, None, .98, 0.0, .65, .8)},
    "witness_01": {"en": Casting(L2ARCTIC, "TNI", 1.06, .5, .7, .85), "ur": Casting(URDU_FEMALE, None, 1.06, 1.0, .7, .85)},
}
DEFAULT_CAST = {"en": Casting(L2ARCTIC, "ASI", 1.0, 0.0), "ur": Casting(URDU_MALE)}

_ARABIC_SCRIPT = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")


def is_urdu(text: str, language: str = "") -> bool:
    """Urdu by the request's language, or by the text itself: most of its letters in Arabic script."""
    if language.strip().lower().startswith("ur"):
        return True
    letters = sum(character.isalpha() for character in text)
    return letters > 0 and len(_ARABIC_SCRIPT.findall(text)) >= .5 * letters


def casting_for(character_id: str, urdu: bool) -> Casting:
    return CAST.get(character_id, DEFAULT_CAST)["ur" if urdu else "en"]


def shift_pitch(samples: np.ndarray, semitones: float) -> np.ndarray:
    """Raises or lowers pitch by resampling. The caller synthesises at length_scale * ratio so that, once
    resampled, the line keeps the pace the casting asked for."""
    if abs(semitones) < 1e-3 or samples.size < 2:
        return samples
    ratio = 2.0 ** (semitones / 12.0)
    positions = np.arange(0, samples.size - 1, ratio)
    return np.interp(positions, np.arange(samples.size), samples.astype(np.float64)).astype(np.float32)


def room_impulse(sample_rate: int, seconds: float = .32, seed: int = 7) -> np.ndarray:
    """A small panelled room: a fixed, decaying burst of reflections (the same every time)."""
    length = max(1, int(sample_rate * seconds))
    rng = np.random.default_rng(seed)
    decay = np.exp(-np.linspace(0.0, 7.0, length))
    impulse = rng.standard_normal(length) * decay
    impulse[: int(sample_rate * .012)] = 0.0          # the first reflection arrives after ~12 ms
    return (impulse / np.sqrt(np.sum(impulse ** 2))).astype(np.float32)


def add_room(samples: np.ndarray, sample_rate: int, wet: float = .12) -> np.ndarray:
    """Mixes a little of the room into the dry voice, then restores the dry line's peak level (no clipping).
    The tail is kept so no word is cut short."""
    if samples.size == 0 or wet <= 0:
        return samples
    dry = samples.astype(np.float32)
    impulse = room_impulse(sample_rate)
    size = dry.size + impulse.size - 1
    fft = 1 << (size - 1).bit_length()
    reverb = np.fft.irfft(np.fft.rfft(dry, fft) * np.fft.rfft(impulse, fft), fft)[:size].astype(np.float32)
    mixed = np.concatenate([dry, np.zeros(impulse.size - 1, np.float32)]) * (1.0 - wet) + reverb * wet
    peak, target = float(np.max(np.abs(mixed))), float(np.max(np.abs(dry)))
    return mixed * (target / peak) if peak > 0 else mixed
