# Speech in the Gaps

What can a speech recognizer hear in 5.18 seconds without speech? This is an Apple Silicon study of ten local pipelines. It follows [a first comparison](https://github.com/lschiavini/tinyasr-vs-whisper) on the 2005 Stanford commencement address.

**One fresh Turbo process wrote 157 words during the pause. The other 29 wrote none.** A second process with seed 17 reproduced the same text, as did a clean checkout. In contrast, all 100 calls inside one warm process returned empty text and identical decoding traces. The counts describe this recording and stack. The 179-word episode from the first study had no saved seed. These are separate events.

[**Read the 20-page monochrome edition**](edition/Speech-in-the-Gaps.pdf) · [Methods](METHODOLOGY.md) · [Reproduction notes](REPRODUCIBILITY.md) · [Pause evidence](evidence/pause.csv) · [Speech sample](evidence/corpus.csv)

## Language coverage

All 94 TinyASR settings ran on 12 clips each. The [settings inventory](evidence/tiny-settings.csv) separates 75 scored panels from 19 script and dialect checks. The [complete table](evidence/languages.csv) compares character error within each panel. [Counts and bootstrap intervals](evidence/language-scores.csv) accompany the scores.

Across 900 recordings, the suite made 4,152 model calls. TinyASR had lower character error than Whisper Large v3 on 47 of 71 shared panels, tied on one and had higher error on 23. Kirinki Global had lower error than TinyASR on eight of their twelve panels. Parakeet v3 split its 24 panels evenly with TinyASR.

The first twelve eligible recordings in archive order give a small sample. A setting that runs on formal Arabic audio tells us little about a regional dialect. Blank cells mean untested. Compare within rows because scripts and recording conditions differ.

## English, Portuguese and speed

Parakeet v3 had the lowest median [Stanford word error](evidence/summary.csv) at 0.91% over 30 runs and the lowest pooled error on 72 other English clips at 4.23%. Whisper Large v3 made ten edits in 314 words of Brazilian Portuguese. Kirinki Global and Turbo each made thirteen. The [speech sample](evidence/corpus.csv) uses a different metric and selection from the language table.

![Word counts on non-speech controls](evidence/noise.svg)

[Kirinki 110M v2 was fastest](evidence/profile.csv) on an M3 Max, taking 49 ms for eight seconds of speech after initialization. TinyASR had the smallest English package at 38.6 MiB including its speech detector. It reloads weights on each call here. These are pipeline measurements on a Mac.

![Speed of the ten pipelines](evidence/rtfx.svg)

[Weight sizes](evidence/mib.svg) · [Repeated address scores](evidence/spread.svg) · [Individual control results](evidence/controls.csv)

## Try the exact pause

On an Apple Silicon Mac with Git, uv and FFmpeg, use separate commands so each invocation starts a new process.

```sh
git clone https://github.com/lschiavini/speech-in-the-gaps.git
cd speech-in-the-gaps
uv run --frozen quick.py 17
uv run --frozen quick.py 18
```

This downloads the Stanford video and Turbo weights. Seed 17 gave 157 normalized words here. Seed 18 gave zero. Check [the digests](evidence/recheck.jsonl) if the texts differ. Hardware and runtime differences may change the outcome.

## Full suite

Run `python3 checks.py` to validate the published tables without downloading models. The setup downloads the audio and reference from their publishers. No speech recordings or complete transcripts are distributed.

### Installation

Install the Xcode command line tools and Homebrew, then run

```sh
brew install ffmpeg rust uv
git clone https://github.com/lschiavini/speech-in-the-gaps.git
cd speech-in-the-gaps
make setup
make test smoke
```

Allow at least 20 GB free for dependencies, model caches and datasets. Use a fresh checkout. The suite writes local transcripts to `work/` and metrics to `results/`. The published evidence lives separately in `evidence/`.

Run `make reproduce` for the complete experiment in a fresh clone. Allow several hours. To run only the language comparison after setup, use `make languages`. See the [runbook](REPRODUCIBILITY.md) for stage ordering, environment, review findings and rerun limitations.

## Reader edition

With Typst 0.15.1, Baskerville, Big Caslon and Hoefler Text Ornaments installed, run `typst compile --root . edition/book.typ reader.pdf`. The two vector illustrations are included. After setup, `.venv/bin/python edition/plates.py` regenerates them from the recorded pause.

The study is exploratory. A separate AI reviewer challenged the implementation and partial evidence. The alternate Stanford reference had one AI listener with access to predictions. See the [rights and third-party notices](LICENSE).
