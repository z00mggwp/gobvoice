> **Note:** This project is no longer actively developed. The code and releases stay available.

# gobvoice

[![CI](https://github.com/z00mggwp/gobvoice/actions/workflows/ci.yml/badge.svg)](https://github.com/z00mggwp/gobvoice/actions/workflows/ci.yml)

Turns your voice into a goblin, an ogre, a robot or a far-away radio. For a recording, or live in Discord and OBS.

```sh
gobvoice file talk.wav                  # talk.goblin.wav
gobvoice file talk.mp3 --voice radio
gobvoice file talk.wav --all            # one file for each voice, to choose from
gobvoice live --voice robot             # talk, and hear yourself
```

| Voice | |
| --- | --- |
| `goblin` | small, green, up to something |
| `ogre` | large and not in a hurry |
| `robot` | the old kind, made of metal |
| `radio` | from a truck, far away |
| `helmet` | a suit with a speaker in it |
| `cave` | nobody else is here, or are they |
| `mouse` | ate the whole cheese |
| `ghost` | behind you |
| `megaphone` | everybody has to hear this |

`--pitch 0.9` makes any of them deeper, `--pitch 1.1` higher. `--gain` is for quiet microphones.

It is plain math on your computer. No AI, no model to download, no account, and your voice goes nowhere.

## Install

Python 3.10 or newer:

```sh
pip install "gobvoice[live] @ git+https://github.com/z00mggwp/gobvoice"
```

Without `[live]` you get only the part for files, which needs nothing but NumPy. For MP3, M4A, OGG and videos, install [ffmpeg](https://ffmpeg.org/) too.

## In Discord, OBS and games

They need a "microphone" that carries the changed voice. On Windows, [VB-CABLE](https://vb-audio.com/Cable/) makes one:

1. Install VB-CABLE and restart.
2. `gobvoice live --voice goblin --to "CABLE Input"`
3. Choose "CABLE Output" as the microphone in Discord or OBS.

On macOS, BlackHole does the same, and on Linux a null sink of PipeWire. `gobvoice devices` lists what there is. While it runs, type the name of another voice and press Enter to change it.

**Use headphones.** Otherwise the microphone hears the speaker, and it howls.

## Good to know

- The delay is about 50 to 100 milliseconds, most of it from the sound system. You will notice it in your own ears, others will not.
- The voices are for fun. They do not hide who you are: people and programs can undo a change like this.
- The live part is tested with a sound system made of paper, because the test computers have no microphone. Please [open an issue](https://github.com/z00mggwp/gobvoice/issues) if yours does not work.

## Contributing

A new voice is one line in [gobvoice/voices.py](gobvoice/voices.py). See [CONTRIBUTING.md](CONTRIBUTING.md). MIT license.
