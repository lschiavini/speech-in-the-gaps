# Speech in the Gaps

What does a speech recognizer hear when the speaker stops? This study began with a [five-second pause in Steve Jobs’s Stanford address](https://github.com/lschiavini/tinyasr-vs-whisper). It now covers ten local speech recognition pipelines, 75 language panels and two rounds of evaluation on one M3 Max.

**Correction.** We previously described 29 of 30 Whisper Turbo replays as silent. MLX actually returned normalized words in 28. An extra confidence filter in our code removed every scoring word in 27 of those 28 returns. [All 30 paired replays](evidence/filter-replay.jsonl) matched the original filtered text digests and decoder traces. This was a deliberately selected pause. It cannot estimate a failure rate on other recordings.

**Scientific preprint** &nbsp; [LaTeX PDF](paper/Speech-in-the-Gaps.pdf) · [Source](paper/latex) · [Tablet PDF](paper/Speech-in-the-Gaps-tablet.pdf) · [Download HTML](https://github.com/lschiavini/speech-in-the-gaps/raw/refs/heads/main/paper/Speech-in-the-Gaps.html) · [References](paper/references.tsv) · [Build the manuscript](paper/README.md)

[32-page reader edition](edition/Speech-in-the-Gaps.pdf) · [Results and limitations](FINDINGS.md) · [Corrections](CORRECTIONS.md) · [Frozen plan](PLAN.md) · [Methods](METHODOLOGY.md) · [Reproduction](REPRODUCIBILITY.md)

## What changed on new recordings

We excluded the first round’s audio and normalized sentences. The follow-up contains 1,981 speech clips and 30 sound controls. We ran 9,574 model calls and 456 additional TinyASR setting checks locally. The same call supplied both sides of the filter comparison.

- **English.** Whisper Turbo made 128 word errors and Large v3 made 129 in 2,084 words. Parakeet v3 had the fewest errors on the original English tests. It also led on the new sample when we gave each source equal weight. [Word scores](evidence/new-speech.csv) · [Source weighting](evidence/source-weighting.csv)
- **Brazilian Portuguese and Italian.** Two of 252 primary character comparisons passed Holm correction. Turbo made fewer errors than TinyASR in Portuguese and Large v3 made fewer in Italian. Only the Portuguese difference kept its direction on the reserve. Neither reserve comparison passed correction. [Paired tests](evidence/contrasts.csv)
- **Across languages.** TinyASR had lower character error than Large v3 on 43 of 71 shared primary panels. Across both halves it led on 46, tied on two and trailed on 23. Twelve panels reversed direction from the original sample. Repeated speakers, shared translated prompts and script mismatches limit these counts. [All 75 panels](evidence/expanded-languages.csv) · [What changed](evidence/stability.csv)
- **Sound controls.** On 30 recordings of typing, clapping and breathing, Turbo returned 242 scoring words. The filter retained 23. It also emptied two real English transcripts. The category labels alone cannot exclude background voices. [Sound controls](evidence/new-sounds.csv) · [Speech cost](evidence/filter-cost.csv)
- **Speed.** Keeping TinyASR loaded raised throughput from 41× to 98× real time. All 37 output digests matched. Kirinki 110M v2 was fastest on this Mac at 146×. [Multi-clip timing](evidence/latency-summary.csv)

## What was tested

We ran all [94 TinyASR settings](evidence/tiny-settings.csv) from the pinned build. We scored 75 language panels and used the other 19 settings as [operational checks](evidence/secondary-settings.csv). The other models ran on supported overlapping panels. Empty cells mean untested. The first round used 12 files per panel. The new primary and reserve halves each have 12 files per panel, rising to 36 each for English, Italian and Brazilian Portuguese. The expanded analysis pools the halves.

Read character errors within each language. For example, Large v3 scored 95.07% on the new Serbian recordings. With both texts converted to Latin script the score was 4.14%. The original score measures script agreement too. [Before and after normalization](evidence/replication.csv)

The discovery tables remain available for [Stanford](evidence/summary.csv), [other speech](evidence/corpus.csv), [language panels](evidence/languages.csv), [the pause](evidence/pause.csv), [sound controls](evidence/controls.csv) and [eight-second timings](evidence/profile.csv). The first speech and language tables share 24 clips.

## Verify without running a model

From a checkout, run `python3 checks.py` for the original tables using only the standard library. With NumPy installed, run `python3 verify_release.py` for the full numerical audit. It rebuilds summaries, resampling intervals, exact tests and timing tables from the shared records offline. A clean environment can use `uv run --no-project --python 3.14 --with numpy==2.5.5 verify_release.py`. Verification of transcripts against audio requires the original media and local inference.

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

Setup downloads the audio and reference from their publishers. No speech recordings or complete transcripts are distributed.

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

Run `make reproduce` for the complete experiment in a fresh clone. Allow several hours. Use `make languages` for the discovery language comparison after setup. The new study runs with `make followup` after all discovery stages. See the [runbook](REPRODUCIBILITY.md) for stage ordering, environment, review findings and rerun limitations.

## Reader edition

With Typst 0.15.1, Baskerville, Big Caslon and Hoefler Text Ornaments installed, run `typst compile --root . edition/book.typ reader.pdf`. The two vector illustrations are included. After setup, `.venv/bin/python edition/plates.py` regenerates them from the recorded pause.

The study is exploratory. An independent AI reviewer checked the implementation and recomputed all 816 paired comparisons. There has been no human peer review. The alternate Stanford reference had one AI listener with access to predictions. See the [rights and third-party notices](LICENSE).
