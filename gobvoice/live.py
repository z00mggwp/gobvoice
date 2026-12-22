from __future__ import annotations

import sys

from .files import SoundError
from .voices import VOICES, Voice


def _sounddevice():  # type: ignore[no-untyped-def]
    try:
        import sounddevice
    except ImportError:
        raise SoundError('the microphone needs one more package: pip install "gobvoice[live] @ git+https://github.com/z00mggwp/gobvoice"') from None
    except OSError as e:
        raise SoundError(f"the sound system does not work: {e}. On Linux: sudo apt install libportaudio2") from None
    except Exception as e:  # noqa: BLE001 # its own kind of error, which cannot be named before the import works
        raise SoundError(f"the sound system does not start: {e}") from None
    return sounddevice


def find(devices: list[dict], name: str | None, kind: str) -> int | None:
    """The number of a device, by number or by a part of its name. None is the usual one."""
    if name is None:
        return None
    if name.isdigit() and int(name) < len(devices):
        return int(name)
    for i, d in enumerate(devices):
        if name.lower() in d["name"].lower() and d[f"max_{kind}_channels"] > 0:
            return i
    raise SoundError(f'there is no {kind} device with "{name}" in its name. See: gobvoice devices')


def _query(sd) -> list[dict]:  # type: ignore[no-untyped-def]
    try:
        return list(sd.query_devices())
    except sd.PortAudioError as e:
        raise SoundError(f"the sound system does not answer: {e}") from None


def devices() -> str:
    lines = []
    for i, d in enumerate(_query(_sounddevice())):
        kinds = " and ".join(k for k in ("input", "output") if d[f"max_{k}_channels"] > 0)
        lines.append(f"{i:3}  {d['name']}  ({kinds})")
    return "\n".join(lines) or "No sound devices were found."


def run(name: str, source: str | None, target: str | None, **options: float) -> None:
    sd = _sounddevice()
    known = _query(sd)
    ends = (find(known, source, "input"), find(known, target, "output"))
    try:
        rate = int(sd.query_devices(ends[1], "output")["default_samplerate"])
        state = {"voice": Voice(name, rate, **options), "late": 0}

        def callback(data, out, _frames, _time, status):  # type: ignore[no-untyped-def]
            state["late"] += bool(status)
            out[:] = state["voice"](data[:, 0])[:, None]

        with sd.Stream(samplerate=rate, blocksize=512, channels=1, dtype="float32", device=ends, latency="low", callback=callback):
            print(f"You are a {name} now. Use headphones, or it hears itself.")
            print("Type another name and Enter to change: " + ", ".join(VOICES) + ". Empty to stop.")
            for line in sys.stdin:
                word = line.strip().lower()
                if not word:
                    break
                if word in VOICES:
                    state["voice"] = Voice(word, rate, **options)
                    print(f"{word}: {VOICES[word][0]}")
                else:
                    print("I do not know that one.")
        if state["late"]:
            print(f"The computer was too slow {state['late']} times.")
    except sd.PortAudioError as e:
        raise SoundError(f"the microphone or speaker does not start: {e}") from None
