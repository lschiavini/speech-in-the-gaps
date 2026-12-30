# Reproduction notes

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
- `profile.csv` is based on `timing.jsonl`. Compare hosted pipelines, including their different startup behavior.
- Local `work/*-jobs.jsonl` contains the segment lists. Recomputing with `analysis.py` checks the corresponding hypothesis digests. A digest can identify a match but cannot reproduce a copyrighted text.

## Independent challenge

A separate AI reviewer checked the implementation and partial evidence. It flagged the repeated random stream, cache contamination of timing, the faint clip rejected by the gate, the small speaker sample, and the risk of a fresh clone skipping inference. The study separates those experimental arms, profiles uncached calls, records gate losses, documents sampling limits, and separates published evidence from working files. This was code review, not external peer review.

## Language expansion

Run `make setup` then `make languages` for the additional panel. The setup fetches the pinned TinyASR pack collection, asks its C API for an inventory and compares against the frozen list. It streams just enough of each speech archive to get 12 eligible clips. The audio and reference hashes are verified against `evidence/languages-manifest.json`. Language scores use character edits. See `names.json`, `locales.json` and `languages.py` for the mapping, mode selection and model eligibility. The comparison requires 4,152 model-clip calls. The CPU and GPU runs can be resumed by model with `bash language_suite.sh tiny` or another key from `analysis.order`. Rebuild the tables with `.venv/bin/python language_report.py`.
