# Speech in the Gaps

## Outright wins across 71 language panels

A system wins a panel if it alone has the lowest character error rate on the same recordings.

<picture>
  <source media="(max-width: 600px)" srcset="assets/panel-wins-compact.svg">
  <img src="assets/panel-wins.svg" width="100%" alt="Outright wins out of panels tested with a rival. TinyASR won 44 of 71, Whisper Large v3 won 16 of 71, Whisper Turbo won 7 of 71, Parakeet v3 won 2 of 24, and Kirinki Global won 1 of 12.">
</picture>

Whisper Large v3 and Turbo tied for first in Brazilian Portuguese. We excluded four panels where only TinyASR ran. Five other systems had no outright wins.

**TinyASR led our multilingual benchmark with 44 outright wins in 71 panels.** Each panel counts equally. Three systems ran on [all 71 panels with a rival](evidence/validation/panels-scores.csv).

| System | Median character error rate ↓ |
| --- | ---: |
| **TinyASR** | **4.13%** |
| Whisper Large v3 | 7.13% |
| Whisper Turbo | 7.39% |

TinyASR also produced **zero words** on all [70 environmental sound controls](evidence/validation/sounds-scores.csv).

## The Stanford pause

Whisper Turbo returned words in 28 of 30 fresh decodes of [one pause in Steve Jobs’s Stanford address](https://github.com/lschiavini/tinyasr-vs-whisper). A filter in the application left words in just one. We followed that observation through ten local speech recognition pipelines, 75 language panels and three rounds of evaluation on one Apple M3 Max.

**Correction.** We previously described 29 of 30 Whisper Turbo replays as silent. MLX actually returned normalized words in 28. An extra confidence filter in our code removed every scoring word in 27 of those 28 returns. [All 30 paired replays](evidence/filter-replay.jsonl) matched the original filtered text digests and decoder traces. This was a deliberately selected pause. It cannot estimate a failure rate on other recordings.

**Scientific preprint** &nbsp; [LaTeX PDF](paper/Speech-in-the-Gaps.pdf) · [Source](paper/latex) · [Tablet PDF](paper/Speech-in-the-Gaps-tablet.pdf) · [Download HTML](https://github.com/lschiavini/speech-in-the-gaps/raw/refs/heads/main/paper/Speech-in-the-Gaps.html) · [References](paper/references.tsv) · [Build the manuscript](paper/README.md)

[Response to review](REVISION.md) · [Validation plan](VALIDATION_PLAN.md) · [Reproduction guide](validation/README.md) · [New evidence](evidence/validation) · [Corrections](CORRECTIONS.md)

## What changed after review

The validation adds 13,465 recordings, 91,628 primary pipeline calls and 2,784 diagnostic replays. All decoding ran locally. No recording was submitted to a hosted speech recognition service. The plans, result tables and analyses are separate for each stage.

- **Filtering.** On 70 new environmental recordings, the log-probability condition accounted for all 36 changes to Turbo's returned strings. The no-speech condition accounted for all 40 changes to Large v3. Two typing clips supplied 249 of the 319 words Turbo kept. We also count when removing text on speech made the edit score worse. [One threshold at a time](evidence/validation/sounds-ablation.csv) · [Cost on speech](evidence/validation/accounts-filter.csv)
- **Reference choice.** In the earlier English follow-up, Turbo made 128 errors in 2,084 reference words. Changing only the FLEURS field gave 96 in 2,119. With the revised scorer it made 94. Expanding two Italian dollar signs reversed one comparison. Changing the Serbian script reversed three. [Word policies](evidence/validation/english-policies.csv) · [Field checks](validation/FIELDS.md) · [Italian counts](evidence/validation/italian.csv)
- **New speech.** We kept one recording per distinct Common Voice client ID and tested three specified pairs on 9,834 recordings. Parakeet v3 had 2.01 percentage points lower English word error than Turbo. Large v3 had 0.88 points lower Italian character error than TinyASR. Turbo had 1.10 points lower Portuguese character error than TinyASR. All three passed Holm correction under the account-swap assumptions. [Paired comparisons](evidence/validation/account-tests.csv) · [All eligible scores](evidence/validation/accounts-scores.csv)
- **Portuguese.** Two public distributions agree on test filenames, client IDs and sentences. Their training lists differ. The same exclusion rule retained 73 or 1,951 of our 1,968 readings. Both checks are descriptive. [Reproduce the metadata audit](validation/ARCHIVE.md) · [Subset scores](evidence/validation/account-overlap.csv)
- **Across languages.** On 3,561 new files, 225 of 252 comparisons with TinyASR retained their pooled follow-up direction, 25 reversed and two had been ties. Allowing a different omission for each pair could erase 16 of those 25 reversals. [One common omission could erase at most two.](validation/SHARED.md) With those new files held fixed, equal recording weights reversed six results, the other FLEURS reference field reversed four and the extra filter changed one ordering. These groups overlap. [All recordings and metrics](evidence/validation/panels-scores.csv) · [252 paired comparisons](evidence/validation/panel-transfer.csv)

These measurements concern the recorded inputs and configured pipelines. Counts of words emitted on environmental sounds cannot establish that the words were invented. We have no independent human adjudication, verified training-set membership or universal ordering of the systems.

The [common-reference calculation](validation/SHARED.md) makes a similar distinction for changes to the text. Using a different worst-case reference for each pair could erase 24 of 25 reversals. One reference correction applied to all systems could erase at most three. The published example shows the bound can be attained. It makes no claim that the original label was wrong.

## Check the results without a model

To rebuild the [opening chart](assets/panel_wins.py) and print the three medians, run `python3 assets/panel_wins.py`. It compares the unrounded character error rates of the text each application kept.

From a checkout, run the following commands. The first requires only Python 3.11 or later. It recomputes the main gaps and all three exact probabilities from a complete distribution of signed sums. The second also reconstructs bootstrap intervals, sensitivity checks, release tables and digests. With Python 3.14 and NumPy 2.5.5 installed, the second command can run as `python -m validation.verify` offline.

```sh
python3 validation/recheck.py
uv run --no-project --python 3.14 --with numpy==2.5.5 python -m validation.verify
```

The release provides counts, source identifiers and checksums. To investigate the underlying words or waveforms you need the source data. [The validation guide](validation/README.md) gives separate instructions for scoring the published counts and repeating inference.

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

Use a fresh checkout. The suite writes waveform and transcript files to `work/` and local results to `results/`. Both paths are ignored by Git. Allow several hours and extra disk space for archives and caches. The 63 checked local model and configuration files alone total about 9.6 GB.

- For the new recordings, follow the [validation instructions](validation/README.md#recreate-the-new-calls-on-apple-silicon). They include preparation of the original inputs for deduplication, regeneration of the frozen rosters and per-batch resumption.
- For discovery and the original follow-up, `make reproduce` runs the historical suite in a fresh checkout. The [historical runbook](REPRODUCIBILITY.md) gives stage order and version information. Modern hardware or a different software environment may change sampled outputs.

## Earlier results and editions

The pinned TinyASR build exposes [94 settings](evidence/tiny-settings.csv). We scored 75 primary language panels and exercised the [remaining 19 settings](evidence/secondary-settings.csv) in the historical release. A successful call alone cannot establish dialect accuracy. Rival systems ran on supported overlapping panels only. The validation paper reports the complete language table.

The [first follow-up plan](PLAN.md), [findings](FINDINGS.md) and [methods](METHODOLOGY.md) document the earlier experiment. See the [address comparison](evidence/summary.csv), [speech sources](evidence/corpus.csv), [language results](evidence/expanded-languages.csv), [sound controls](evidence/new-sounds.csv), and [timing experiment](evidence/latency-summary.csv). The timing data come from separate runs on this Mac.

The [previous preprint](https://github.com/lschiavini/speech-in-the-gaps/tree/a2380e57e438accba63c76544460fb27a563b89d/paper) and [32-page illustrated edition](edition/Speech-in-the-Gaps.pdf) predate validation. With Typst 0.15.1, Baskerville, Big Caslon and Hoefler Text Ornaments installed, run `typst compile --root . edition/book.typ reader.pdf` for the illustrated edition.

The work is an independent preprint. It received AI-assisted review. No external human peer review has taken place. See the [rights and third-party notices](LICENSE).
