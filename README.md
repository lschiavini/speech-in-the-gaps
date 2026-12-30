# Speech in the Gaps

What can a speech recognizer hear in 5.18 seconds without speech? This is an Apple Silicon study of ten local pipelines. It follows [a first comparison](https://github.com/lschiavini/tinyasr-vs-whisper) on the 2005 Stanford commencement address.

**One fresh Turbo process wrote 157 words during the pause. The other 29 wrote none.** A second process with seed 17 reproduced the same text, as did a clean checkout. In contrast, all 100 calls inside one warm process returned empty text and identical decoding traces. The counts describe this recording and stack. The 179-word episode from the first study had no saved seed. These are separate events.

[Methods](METHODOLOGY.md) · [Reproduction notes](REPRODUCIBILITY.md) · [Pause evidence](evidence/pause.csv) · [Speech sample](evidence/corpus.csv)

## Language coverage

All 94 TinyASR settings ran on 12 clips each. The [settings inventory](evidence/tiny-settings.csv) separates 75 scored panels from 19 script and dialect checks. The [first seven completed pipelines](evidence/languages-first-seven.csv) have character error percentages on overlapping language sets. Results for the other three are running.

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

Full-address repetitions and speed trials are running. The setup downloads the audio and reference from their publishers. No speech recordings or complete transcripts are distributed.

### Installation

Install the Xcode command line tools and Homebrew, then run

```sh
brew install ffmpeg rust uv
git clone https://github.com/lschiavini/speech-in-the-gaps.git
cd speech-in-the-gaps
make setup
make test smoke
```

Allow about 20 GB free for dependencies, model caches and datasets. Use a fresh checkout. The suite writes local transcripts to `work/` and metrics to `results/`. The published evidence lives separately in `evidence/`.
