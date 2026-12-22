import contextlib
import io
import sys
import tempfile
import time
import types
import unittest
import wave
from pathlib import Path
from unittest import mock

import numpy as np

from gobvoice import cli, live
from gobvoice.dsp import Band, Gate, Level, Pitch, limit
from gobvoice.files import SoundError, read, write
from gobvoice.voices import VOICES, Voice

RATE = 48000


def tone(hz: float, seconds: float = 1.0, level: float = 0.5) -> np.ndarray:
    return level * np.sin(2 * np.pi * hz * np.arange(int(RATE * seconds)) / RATE)


def talk(seconds: float = 2.0) -> np.ndarray:
    """Something like a voice: many tones at once that come and go."""
    t = np.arange(int(RATE * seconds)) / RATE
    x = sum(np.sin(2 * np.pi * 140 * k * t) / k for k in range(1, 20))
    return 0.25 * x * (np.sin(2 * np.pi * 1.5 * t) > 0)


def loudest(x: np.ndarray) -> float:
    s = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    return float(np.argmax(s) * RATE / len(x))


class Parts(unittest.TestCase):
    def test_pitch(self):
        for factor in (0.5, 0.66, 0.9, 1.42, 1.85):
            with self.subTest(factor):
                out = Pitch(RATE, factor)(tone(300, 2))[RATE // 2 :]
                self.assertAlmostEqual(loudest(out) / (300 * factor), 1, delta=0.06)
                self.assertGreater(np.sqrt(np.mean(out**2)), 0.12)

    def test_band(self):
        b = lambda hz: np.std(Band(RATE, 400, 3000)(tone(hz))[2000:])
        self.assertAlmostEqual(b(1000), 0.5 / np.sqrt(2), delta=0.03)
        self.assertLess(b(60), 0.03)
        self.assertLess(b(8000), 0.01)

    def test_level(self):
        x = np.random.default_rng(1).standard_normal(9000) * np.linspace(1, 0, 9000)
        level = Level(RATE, 0.01)
        got = np.concatenate([level(x[:5000]), level(x[5000:])])
        want, last = [], 0.0
        for v in np.abs(x):
            last = max(v, last * level.fall)
            want.append(last)
        np.testing.assert_allclose(got, want, rtol=1e-9)

    def test_gate(self):
        g = Gate(RATE, 0.05)
        self.assertEqual(np.abs(g(tone(200, 0.2, 0.01))).max(), 0)
        self.assertGreater(np.abs(g(tone(200, 0.2, 0.5))).max(), 0.45)

    def test_limit(self):
        x = np.linspace(-50, 50, 9999)
        self.assertLess(np.abs(limit(x)).max(), 1)
        self.assertTrue(np.all(np.diff(limit(x)) >= 0))
        self.assertEqual(limit(np.array([0.3]))[0], 0.3)


class Voices(unittest.TestCase):
    def test_pieces_of_any_size_sound_the_same(self):
        x = talk(0.6)
        cuts = np.random.default_rng(3).integers(1, len(x), 40)
        for name in VOICES:
            with self.subTest(name):
                whole = Voice(name, RATE, pitch=1.1)(x)
                voice = Voice(name, RATE, pitch=1.1)
                pieces = np.concatenate([voice(p) for p in np.split(x, np.sort(cuts))])
                np.testing.assert_allclose(pieces, whole, atol=1e-7)

    def test_every_voice_is_heard_and_different(self):
        x = talk()
        plain = Voice("plain", RATE)(x)
        for name in VOICES:
            with self.subTest(name):
                y = Voice(name, RATE)(x)
                self.assertEqual(len(y), len(x))
                self.assertTrue(np.isfinite(y).all() and np.abs(y).max() < 1)
                self.assertGreater(np.std(y), 0.03)
                if name != "plain":
                    self.assertGreater(np.std(y - plain), 0.03)

    def test_silence_stays_silent(self):
        for name in VOICES:
            self.assertEqual(np.abs(Voice(name, RATE)(np.zeros(5000))).max(), 0, name)

    def test_bad_input_does_no_harm(self):
        x = np.array([np.nan, np.inf, -np.inf, 1e9, 0] * 500)
        for name in VOICES:
            y = Voice(name, RATE)(np.clip(x, -10, 10))
            self.assertTrue(np.isfinite(y).all(), name)

    def test_fast_enough_for_a_microphone(self):
        x = talk(1)
        for name in VOICES:
            voice = Voice(name, RATE, gate=0.01)
            start = time.perf_counter()
            for i in range(0, len(x), 512):
                voice(x[i : i + 512])
            self.assertLess(time.perf_counter() - start, 0.5, name)

    def test_unknown(self):
        with self.assertRaises(ValueError):
            Voice("king", RATE)


class Files(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = Path(d.name)

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main([str(a) for a in args])
        return code, out.getvalue(), err.getvalue()

    def test_widths(self):
        x = np.array([0, 0.5, -0.5, 0.25])
        for width, data in {
            1: (x * 128 + 128).astype(np.uint8).tobytes(),
            2: (x * 32768).astype("<i2").tobytes(),
            3: b"".join(int(v * 8388608).to_bytes(3, "little", signed=True) for v in x),
            4: (x * 2147483648).astype("<i4").tobytes(),
        }.items():
            with wave.open(str(self.dir / "w.wav"), "wb") as f:
                f.setparams((2, width, 8000, 0, "NONE", ""))
                f.writeframes(data)
            got, rate = read(self.dir / "w.wav")
            self.assertEqual((got.shape, rate), ((2, 2), 8000))
            np.testing.assert_allclose(got.ravel(), x, atol=0.01)

    def test_file(self):
        write(self.dir / "me.wav", np.stack([talk(0.5), talk(0.5) * 0.5], 1), RATE)
        self.assertEqual(self.run_cli("file", self.dir / "me.wav")[0], 0)
        got, rate = read(self.dir / "me.goblin.wav")
        self.assertEqual((got.shape[1], rate), (2, RATE))
        self.assertGreater(np.std(got), 0.02)
        code, out, _ = self.run_cli("file", self.dir / "me.wav", "--all")
        self.assertEqual((code, len(out.splitlines())), (0, len(VOICES)))

    def test_mistakes(self):
        good = self.dir / "a.wav"
        write(good, talk(0.1)[:, None], RATE)
        before = good.read_bytes()
        (self.dir / "x.mp3").write_bytes(b"not a sound")
        for args in (["file", self.dir / "no.wav"], ["file", self.dir / "x.mp3"], ["file", good, "-o", good], ["file", good, "--pitch", "9"], ["file", good, "--all", "-o", "b"]):
            code, _, err = self.run_cli(*args)
            self.assertEqual(code, 2, args)
            self.assertTrue(err.startswith("gobvoice: "), err)
        self.assertEqual(good.read_bytes(), before)

    def test_live(self):
        """With a sound system made of paper: what comes in has to come out with another voice."""
        heard = []

        class Stream:
            def __init__(self, callback, **options):
                self.callback, self.options = callback, options

            def __enter__(self):
                for i in range(0, 48000, 512):
                    data = talk(1.1)[i : i + 512].astype(np.float32)[:, None]
                    out = np.zeros((512, 1), np.float32)
                    self.callback(data, out, 512, None, None)
                    heard.append(out[:, 0])

            def __exit__(self, *_):
                return False

        known = [{"name": "Mic", "max_input_channels": 1, "max_output_channels": 0}, {"name": "CABLE Input", "max_input_channels": 0, "max_output_channels": 2}]
        fake = types.SimpleNamespace(Stream=Stream, PortAudioError=RuntimeError, query_devices=lambda *a: known if not a else {"default_samplerate": 48000.0})
        with mock.patch.dict(sys.modules, sounddevice=fake), mock.patch("sys.stdin", io.StringIO("robot\nking\n\n")):
            code, out, err = self.run_cli("live", "--to", "cable")
            self.assertEqual((code, err), (0, ""))
            self.assertIn("CABLE Input", self.run_cli("devices")[1])
        def broken(*_):
            raise RuntimeError("no host")

        with mock.patch.dict(sys.modules, sounddevice=types.SimpleNamespace(PortAudioError=RuntimeError, query_devices=broken)):
            self.assertEqual(self.run_cli("devices")[0], 2)
            self.assertIn("no host", self.run_cli("live")[2])
        self.assertIn("robot: ", out)
        self.assertIn("I do not know", out)
        self.assertGreater(np.std(np.concatenate(heard)), 0.03)
        self.assertEqual(live.find(known, "cable", "output"), 1)
        self.assertEqual(live.find(known, "0", "input"), 0)
        self.assertIsNone(live.find(known, None, "input"))
        with self.assertRaises(SoundError):
            live.find(known, "Mic", "output")


if __name__ == "__main__":
    unittest.main()
