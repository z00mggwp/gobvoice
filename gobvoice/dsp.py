"""The parts of a voice. Each one keeps its state, so sound can come in pieces of any size.

That is what makes the live microphone and a file sound the same.
"""

from __future__ import annotations

import numpy as np

Sound = np.ndarray


class Pitch:
    """Reads a short piece of the past faster or slower. Two readers take turns, so the jump back is not heard."""

    def __init__(self, rate: int, factor: float, window: float = 0.045):
        self.factor = factor
        self.size = int(rate * window)
        self.past = np.zeros(self.size + 3)
        self.phase = 0.0

    def __call__(self, x: Sound) -> Sound:
        if self.factor == 1 or not len(x):
            return x
        n = len(x)
        line = np.concatenate([self.past, x])
        phase = (self.phase + (1 - self.factor) / self.size * np.arange(1, n + 1)) % 1
        here = len(self.past) + np.arange(n)
        out = np.zeros(n)
        for shift in (0.0, 0.5):
            p = (phase + shift) % 1
            at = here - 1 - p * self.size
            low = at.astype(np.int64)
            part = at - low
            out += np.sin(np.pi * p) ** 2 * (line[low] * (1 - part) + line[low + 1] * part)
        self.phase = float(phase[-1])
        self.past = line[-len(self.past) :]
        return out


class Band:
    """Keeps the tones between two frequencies, like a small speaker."""

    def __init__(self, rate: int, low: float, high: float, taps: int = 255):
        t = np.arange(taps) - taps // 2
        high = min(high, rate * 0.49)
        kernel = 2 * high / rate * np.sinc(2 * high / rate * t) - 2 * low / rate * np.sinc(2 * low / rate * t)
        self.kernel = kernel * np.hamming(taps)
        self.past = np.zeros(taps - 1)

    def __call__(self, x: Sound) -> Sound:
        line = np.concatenate([self.past, x])
        self.past = line[len(line) - len(self.past) :]
        return np.convolve(line, self.kernel, "valid")


class Ring:
    """Multiplies the voice with a tone. Low tones growl, higher ones are the old robot."""

    def __init__(self, rate: int, tone: float, amount: float):
        self.step = 2 * np.pi * tone / rate
        self.amount = amount
        self.at = 0

    def __call__(self, x: Sound) -> Sound:
        wave = np.sin(self.step * (self.at + np.arange(len(x))))
        self.at += len(x)
        return x * (1 - self.amount + self.amount * wave)


class Drive:
    """Pushes the voice into a soft limit."""

    def __init__(self, gain: float):
        self.gain = gain

    def __call__(self, x: Sound) -> Sound:
        return np.tanh(x * self.gain) / np.tanh(self.gain)


class Echo:
    """A sound that comes back again and again. "damp" is how much of it is left each time."""

    def __init__(self, rate: int, seconds: float, damp: float, mix: float = 1.0):
        self.line = np.zeros(max(1, int(rate * seconds)))
        self.damp = damp
        self.mix = mix
        self.at = 0

    def wet(self, x: Sound) -> Sound:
        out = np.empty(len(x))
        size = len(self.line)
        done = 0
        while done < len(x):
            # Up to the end of the line nothing depends on what is written in this step
            n = min(len(x) - done, size - self.at)
            old = self.line[self.at : self.at + n].copy()
            self.line[self.at : self.at + n] = x[done : done + n] + old * self.damp
            out[done : done + n] = old
            done += n
            self.at = (self.at + n) % size
        return out

    def __call__(self, x: Sound) -> Sound:
        return x + self.mix * self.wet(x)


class Room:
    """Four echoes of different length together sound like a room."""

    def __init__(self, rate: int, size: float, mix: float):
        self.echoes = [Echo(rate, s * size, 0.78) for s in (0.0297, 0.0371, 0.0411, 0.0437)]
        self.mix = mix

    def __call__(self, x: Sound) -> Sound:
        return x * (1 - self.mix * 0.4) + self.mix * 0.35 * sum(e.wet(x) for e in self.echoes)


class Hiss:
    """Noise that is only there while somebody talks."""

    def __init__(self, rate: int, amount: float):
        self.random = np.random.default_rng(7)
        self.amount = amount
        self.level = Level(rate, 0.08)

    def __call__(self, x: Sound) -> Sound:
        return x + self.random.standard_normal(len(x)) * self.amount * np.minimum(1, self.level(x) * 12)


class Level:
    """How loud it is now: rises at once and falls slowly."""

    def __init__(self, rate: int, seconds: float):
        self.fall = np.exp(-1 / (rate * seconds))
        self.last = 0.0

    def __call__(self, x: Sound) -> Sound:
        # max(|x[i]|, last * fall) for every sample, without a loop: compare after taking out the fall
        out = np.empty(len(x))
        for at in range(0, len(x), 4096):
            part = np.abs(x[at : at + 4096])
            grow = self.fall ** -np.arange(1, len(part) + 1)
            out[at : at + 4096] = np.maximum.accumulate(np.concatenate([[self.last], part * grow]))[1:] / grow
            self.last = float(out[at + len(part) - 1])
        return out


class Gate:
    """Takes away the noise of the room between the words."""

    def __init__(self, rate: int, threshold: float):
        self.threshold = threshold
        self.level = Level(rate, 0.12)

    def __call__(self, x: Sound) -> Sound:
        if self.threshold <= 0:
            return x
        return x * np.clip(self.level(x) / self.threshold - 1, 0, 1)


def limit(x: Sound) -> Sound:
    """Quiet sounds stay as they are, loud ones bend instead of cracking."""
    size = np.abs(x)
    return np.where(size <= 0.7, x, np.sign(x) * (0.7 + 0.29 * np.tanh((size - 0.7) / 0.29)))
