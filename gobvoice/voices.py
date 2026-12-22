from __future__ import annotations

from collections.abc import Callable

import numpy as np

from .dsp import Band, Drive, Echo, Gate, Hiss, Pitch, Ring, Room, Sound, limit

Part = Callable[[Sound], Sound]

# A name, what it is, and its parts for a sample rate
VOICES: dict[str, tuple[str, Callable[[int], list[Part]]]] = {
    "goblin": ("small, green, up to something", lambda r: [Pitch(r, 1.42), Ring(r, 38, 0.22), Drive(2.2), Band(r, 160, 7000)]),
    "ogre": ("large and not in a hurry", lambda r: [Pitch(r, 0.66), Drive(2.6), Band(r, 50, 5000)]),
    "robot": ("the old kind, made of metal", lambda r: [Band(r, 120, 5500), Ring(r, 55, 0.85), Echo(r, 0.0095, 0.55, 0.7), Drive(1.6)]),
    "radio": ("from a truck, far away", lambda r: [Band(r, 420, 2900), Drive(5), Hiss(r, 0.012), Band(r, 350, 3300)]),
    "helmet": ("a suit with a speaker in it", lambda r: [Band(r, 200, 4800), Echo(r, 0.0062, 0.45, 0.55), Drive(1.8)]),
    "cave": ("nobody else is here, or are they", lambda r: [Room(r, 2.4, 0.75)]),
    "mouse": ("ate the whole cheese", lambda r: [Pitch(r, 1.85), Band(r, 250, 9000)]),
    "ghost": ("behind you", lambda r: [Pitch(r, 0.86), Ring(r, 4.5, 0.35), Room(r, 3.2, 0.95)]),
    "megaphone": ("everybody has to hear this", lambda r: [Band(r, 500, 3600), Drive(9), Echo(r, 0.19, 0.25, 0.3)]),
    "plain": ("no change, to compare", lambda r: []),
}


class Voice:
    """One voice for one stream of sound. Call it with each piece."""

    def __init__(self, name: str, rate: int, *, pitch: float = 1.0, gain: float = 1.0, gate: float = 0.0):
        if name not in VOICES:
            raise ValueError(f'there is no voice "{name}". There are: {", ".join(VOICES)}')
        self.parts: list[Part] = [Gate(rate, gate), Pitch(rate, pitch), *VOICES[name][1](rate)]
        self.gain = gain

    def __call__(self, x: Sound) -> Sound:
        if not len(x):  # np.convolve makes sound out of nothing
            return np.zeros(0)
        x = np.nan_to_num(np.asarray(x, dtype=np.float64)) * self.gain
        for part in self.parts:
            x = part(x)
        return limit(x)
