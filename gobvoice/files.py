from __future__ import annotations

import shutil
import subprocess
import wave
from pathlib import Path

import numpy as np

from .dsp import Sound


class SoundError(Exception):
    pass


def read(path: Path) -> tuple[Sound, int]:
    """Returns the sound as samples x channels from -1 to 1, and the rate. Other formats go through ffmpeg."""
    if not path.is_file():
        raise SoundError(f"there is no file {path}")
    try:
        with wave.open(str(path)) as f:
            data, width, channels, rate = f.readframes(f.getnframes()), f.getsampwidth(), f.getnchannels(), f.getframerate()
    except (wave.Error, EOFError):
        return _ffmpeg(path)
    data = data[: len(data) // (width * channels) * width * channels]
    if width == 1:
        x = (np.frombuffer(data, np.uint8).astype(np.float64) - 128) / 128
    elif width == 3:
        raw = np.frombuffer(data, np.uint8).reshape(-1, 3)
        x = (np.pad(raw, ((0, 0), (1, 0))).copy().view("<i4")[:, 0] >> 8) / 8388608
    else:
        x = np.frombuffer(data, {2: "<i2", 4: "<i4"}[width]) / float(1 << (8 * width - 1))
    return x.reshape(-1, channels), rate


def _ffmpeg(path: Path) -> tuple[Sound, int]:
    program = shutil.which("ffmpeg")
    if not program:
        raise SoundError(f"{path.name} is not a plain WAV file. With ffmpeg installed, MP3, M4A, OGG and videos work too")
    rate = 48000
    command = [program, "-v", "error", "-nostdin", "-i", str(path.resolve()), "-vn", "-f", "s16le", "-ac", "2", "-ar", str(rate), "-"]
    done = subprocess.run(command, capture_output=True, check=False)
    if done.returncode or not done.stdout:
        reason = done.stderr.decode(errors="replace").strip().splitlines()
        raise SoundError(f"ffmpeg cannot read {path.name}: {reason[-1] if reason else 'no sound in it'}")
    return np.frombuffer(done.stdout, "<i2").reshape(-1, 2) / 32768.0, rate


def write(path: Path, x: Sound, rate: int) -> None:
    with wave.open(str(path), "wb") as f:
        f.setnchannels(x.shape[1])
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(np.round(np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
