# Reproduction notes

> This document describes discovery and the original follow-up. For the later validation see the [revised paper](paper/README.md), [response to review](REVISION.md) and [new runbook](validation/README.md).

Use a fresh checkout with a native Apple Silicon shell. The run used macOS 26.6.2, M3 Max, 64 GiB, Python 3.14.9, uv, MLX 0.33.0, FFmpeg 9.0.2, Rust 1.89.0 and Apple Clang 21.0.0. Typst 0.15.1 builds the reader edition. External versions and macOS fonts may change layout or scores.

## Before a long run

```sh
make setup
make test smoke
```

The smoke check verifies the decoded source, archive text and all 87 fixture hashes. It then invokes the native recognizer on one speech segment. Expect the opening line of the address. The first run downloads several GB. The public URLs and dataset viewer can change. If a checksum fails, identify the change before comparing results. Only score matching inputs. A video file with the exact original hash can be placed in work/Jobs.mp4 if the host is temporarily unavailable.

## Complete run

```sh
make reproduce
```

This runs setup, checks, warm replays, the extra Turbo controls, the speech panel, the address, the isolated profile and the tables in sequence. Allow hours. Avoid concurrent heavy work when measuring speed. For separate stages use `make hallucinations`, `make benchmark`, `make languages`, `make profile`, then `make report`. Set `NO_REUSE=1` to disable reuse in the address sweep. The profile never uses memoized chunks. The original analysis used simultaneous workers outside the timed profile.

`results/` and `work/` are local. Resume by stage only when code, inputs and environment are unchanged. The JSONL writers append per trial and skip existing rows. A restart resets the sampler and in-memory cache. Do not mix two studies in a directory. For a clean rerun use another checkout. Keep work files private. They contain source audio, references and model text. Published `evidence/` files contain metrics, hashes and trace statistics. The public snapshots never serve as a completion marker.

## Reading the evidence

- `pause.csv` counts nonempty retained transcripts and distinct digests. A trace counts temperature, token length, no-speech probability, mean log probability and compression ratio at each decoding attempt. Non-MLX traces are empty. Their trace count is not an entropy estimate.
- `controls.csv` gives each sound condition. Context and the positive speech control have words by design.
- `jobs.csv` reports the three edit counts, WER, CER, gated WER where defined, alternate reference sensitivity, names and numbers. Each primary score uses a complete pass. The separate diagnostic-jobs.csv uses a modified MLX sampler for the four Whisper models and repeats the primary rows for the other six. The value 0 for reused chunks marks a full decode.
- `corpus.csv` gives pooled English and per-group scores, a descriptive 95% bootstrap interval and simulated gate outcome. Do not sum the English pooled row with its components.
- `profile.csv` is based on `timing.jsonl`. Compare local pipelines, including their different startup behavior.
- Local `work/*-jobs.jsonl` contains the segment lists. Recomputing with `analysis.py` checks the corresponding hypothesis digests. A digest can identify a match but cannot reproduce a copyrighted text.

## Independent challenge

An independent AI reviewer checked the implementation and the completed follow-up. It flagged the repeated random stream, cache contamination of timing, the faint clip rejected by the gate, the small speaker sample, and the risk of a fresh clone skipping inference. The study separates those experimental arms, profiles uncached calls, records gate losses, documents sampling limits, and separates published evidence from working files. The reviewer independently reconstructed the exact signed-sum probabilities, effect sizes and Holm adjustments for 756 character comparisons and 60 word comparisons. All agreed. Three separate read-only AI agents examined production practice, public benchmarks and statistical methods. No human peer review or independent human transcription took place.

## Language expansion

Run `make setup` then `make languages` for the additional panel. The setup fetches the pinned TinyASR pack collection, asks its C API for an inventory and compares against the frozen list. It streams just enough of each speech archive to get 12 eligible clips. The audio and reference hashes are verified against `evidence/languages-manifest.json`. Language scores use character edits. See `names.json`, `locales.json` and `languages.py` for the mapping, mode selection and model eligibility. The comparison requires 4,152 model-clip calls. The CPU and GPU runs can be resumed by model with `bash language_suite.sh tiny` or another key from `analysis.order`. Rebuild the tables with `.venv/bin/python language_report.py`.

## Rebuild the corrected study

Use a clean shell from the repository root. The revised `make reproduce` includes the original experiments and then `make followup`. For an existing completed discovery run, keep all private transcripts and audio in place and run just `make followup`. Do not point the experiment at the checked-in tables. The following targets expose each stage.

- `make new-audio` downloads the matching discovery sources again where necessary, selects the follow-up files, verifies their waveform and reference hashes and runs the external gate.
- `make new-decode` runs the ten pipelines, the 19 operational checks, the common-chunk Stanford comparison, the state probe and the fresh-process filter controls. It uses one worker per model in series. For the published run, CPU and GPU accuracy workers could overlap. The three initial simultaneous GPU pilot outputs were excluded and the official GPU runs began at clip zero one at a time. Time measurements come from separate workers.
- `make new-profile` builds a shared library from the pinned TinyASR static archive and measures 11 software configurations in sequence. Allow the accuracy runs to finish first.
- `make new-report` compares saved text with digests, reconstructs the original counts, computes follow-up tables and tests their consistency. The private outputs are required at this step.

An interrupted MLX pool file must be archived outside the run directory before restarting that model. Replaying only the remaining rows could change the compiled random state. A completed model file can be rescored with `.venv/bin/python second.py large` or another model key without running inference. Keep the same environment, model weights and inputs. If any changed, start a new checkout. The working tree requires enough room for the original sources plus the follow-up WAVs, model caches and build artifacts. Budget several hours of GPU time. The slowest clips can require six full decoding attempts.

For arithmetic checks without inference, use `python3 checks.py` on the discovery evidence. For the full release, `uv run --frozen verify_release.py` reads public per-clip records and rebuilds the numerical summaries in a temporary folder. It needs NumPy, no audio or weights. Never pass Python's optimization flag. Checks against public evidence do not verify the correspondence of transcripts to audio. Rebuild from the pinned sources to make that comparison.

### Evidence dictionary

- `filter-replay.jsonl` has one row per fresh Turbo process. `raw_space` counts whitespace-delimited strings, `raw` counts normalized words before the extra filter, and `filtered` counts normalized words after it. `text` counts normalized words in the library's assembled transcript. `trace` and `matches` compare decoder statistics and retained-text digest with the original process.
- `audit-*.csv`, `normalizers.csv`, `discovery-scripts.csv`, `source-influence.csv`, `error-concentration.csv` and `discovery-pairs.csv` reconstruct the discovery sensitivity checks. The alternate scorer uses the package's compatibility switch. It does not replace the frozen primary reference.
- `pool-manifest.json` defines audio, reference, selection group and block. For FLEURS and Common Voice the origin is the original audio filename. For local parquet sources it is a zero-based row. No speaker names or client IDs are released.
- `pool-*-out.jsonl` records one call per eligible waveform. Both score objects refer to the same invocation. The confidence array contains no-speech probabilities and average log probabilities for nonempty returned segments. Character edits include insertion and deletion counts, with substitutions recoverable by subtraction. The library word-error field in each record is a count. The aggregate in `new-speech.csv` is a percentage.
- `replication.csv` has one row per sample, panel, system and filter view. `contrasts.csv` has 252 comparisons for each of three sample definitions. `delta` is rival minus TinyASR in percentage points. Positive favors TinyASR. `drop_min` and `drop_max` remove one clip. `speaker_*` fields appear only with known blocks. `p_min` is the smallest attainable two-sided sign-flip probability given nonzero differences.
- `word-contrasts.csv` uses first minus second. `filter-cost.csv` reports text changes and reference units lost from complete suppression. `gate-effects.csv` simulates a separate speech mask. `new-sounds.csv` reports nominal sound controls. `latency.jsonl` includes each call and `latency-summary.csv` summarizes the warm passes.

Undefined MLX confidence statistics are JSON `null`. The additional confidence rule rejects segments with undefined average log probability. Their returned text still contributes to the before-filter endpoint. Seven non-standard NaN literals in discovery decoder statistics were converted to null. No transcript, score, or seed changed. In the follow-up, the Large v3 worker finished all 1,915 inferences but its first export encountered a non-finite value. The corrected exporter used the saved predictions for every clip. Re-exporting after inference uses `.venv/bin/python second.py large --rescore`, which refuses to decode missing calls.

`secondary-settings.csv` reports the 19 extra options on the expanded set. A length of zero means there were no letters, marks or numbers after normalization. There is no accuracy column. `control-filter.jsonl` repeats the original Whisper sound probes and tracks both views. The options are kept out of the family of 252 accuracy comparisons.

### Final checks

- `make test` includes corruptions of copied evidence, an enumerated check of the paired test, fraction and script cases, plus a test that a changed output digest invalidates the resident speed comparison. The audio integration test skips in an empty checkout.
- `make new-report` runs `audit_followup.py` on the private outputs. It compares decoded PCM across the two rounds, checks normalized reference separation, and uses a separate Wagner–Fischer implementation for both output views. The character and word normalization functions are shared. This catches alignment and export discrepancies. A shared normalization mistake could still survive.
- `expanded-languages.csv` is the wide view of the 75 expanded rows with the filter applied. `stability.csv` follows the same 252 pairs across samples and scorers. `source-weighting.csv` reports English word error rates after changing the mixture. The column `omit_en` removes English FLEURS. The other two omit Common Voice or TED.
- `filter-cost.csv` gives character edits, even for English and Portuguese. Use `new-speech.csv` for word edits. `lost_clips` counts a nonempty normalized character string becoming empty. `undefined_confidence` counts calls with at least one null confidence field.

The file `SHA256SUMS` covers the checked-in evidence and reader PDF. Run `shasum -a 256 -c SHA256SUMS` at the repository root to check a download. The separate numerical audit recomputes results from counts.
