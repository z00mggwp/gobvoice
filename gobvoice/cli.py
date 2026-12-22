from __future__ import annotations

import argparse
import contextlib
import sys
from pathlib import Path

import numpy as np

from . import __version__, live
from .files import SoundError, read, write
from .voices import VOICES, Voice


def convert(source: Path, target: Path, name: str, **options: float) -> float:
    """Gives every channel the voice. Returns the length in seconds."""
    x, rate = read(source)
    if not len(x):
        raise SoundError(f"{source.name} is empty")
    # A second of silence lets the echo end
    tail = np.zeros((rate if name in ("cave", "ghost", "megaphone") else rate // 5, x.shape[1]))
    x = np.concatenate([x, tail])
    channels = []
    for c in range(x.shape[1]):
        voice = Voice(name, rate, **options)
        channels.append(np.concatenate([voice(x[i : i + 65536, c]) for i in range(0, len(x), 65536)]))
    write(target, np.stack(channels, 1), rate)
    return len(x) / rate


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="gobvoice", description="Funny voices for videos and calls.")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("voices", help="list the voices")
    sub.add_parser("devices", help="list microphones and speakers")
    f = sub.add_parser("file", help="change a recording")
    f.add_argument("input", type=Path)
    f.add_argument("-o", "--output", type=Path, help="default: NAME.VOICE.wav next to it")
    f.add_argument("--all", action="store_true", help="make one file for each voice, to choose from")
    m = sub.add_parser("live", help="change the microphone while you talk")
    m.add_argument("--from", dest="source", help="microphone: a number or a part of its name")
    m.add_argument("--to", help='speaker, or "CABLE Input" for Discord and OBS')
    for s in (f, m):
        s.add_argument("-v", "--voice", default="goblin", choices=list(VOICES), metavar="VOICE", help="default: goblin. See: gobvoice voices")
        s.add_argument("--pitch", type=float, default=1.0, help="more or less than the voice does by itself, 0.5 to 2")
        s.add_argument("--gain", type=float, default=1.0, help="louder or quieter")
        s.add_argument("--gate", type=float, default=0.0 if s is f else 0.01, help="silence below this level, 0 to 1")
    a = p.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            with contextlib.suppress(ValueError):
                stream.reconfigure(errors="replace")
    try:
        if a.command == "voices":
            for name, (text, _) in VOICES.items():
                print(f"{name:10} {text}")
            return 0
        if a.command == "devices":
            print(live.devices())
            return 0
        if not 0.5 <= a.pitch <= 2:
            raise SoundError("--pitch must be between 0.5 and 2")
        options = {"pitch": a.pitch, "gain": a.gain, "gate": a.gate}
        if a.command == "live":
            with contextlib.suppress(KeyboardInterrupt):
                live.run(a.voice, a.source, a.to, **options)
            return 0
        if a.all and a.output:
            raise SoundError("--all makes several files, so it does not go with -o")
        for name in VOICES if a.all else [a.voice]:
            target = a.output or a.input.with_name(f"{a.input.stem}.{name}.wav")
            if target.exists() and a.input.exists() and target.samefile(a.input):
                raise SoundError("the output is the input file, choose another name")
            seconds = convert(a.input, target, name, **options)
            print(f"{target} ({seconds:.1f} s)")
    except (SoundError, OSError) as e:
        print(f"gobvoice: {e}", file=sys.stderr)
        return 2
    return 0
