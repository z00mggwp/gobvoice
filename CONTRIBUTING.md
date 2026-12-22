# Contributing

```sh
pip install -e ".[live]" ruff
python -m unittest discover -s tests
```

- **A new voice:** one line in `VOICES`, made of the parts in `dsp.py`. The tests try it by themselves. Say in the pull request what it is good for.
- **A new part:** it gets sound in pieces of any size and must give the same result as for the whole. `test_pieces_of_any_size_sound_the_same` checks that. No loops over samples, or the microphone is too slow.
- No voices of real people.
