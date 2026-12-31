# Validation after review

The [original follow-up](../PLAN.md) and [the new validation](../VALIDATION_PLAN.md) have distinct endpoints. The [supplement](SENSITIVITY.md) describes sensitivity checks designed during collection. The [conditional bounds](UNOBSERVED.md) explore missing speech labels and unobserved relationships among client IDs. The old results are preserved.

The Git history records when choices were made. The [plan](https://github.com/lschiavini/speech-in-the-gaps/commit/be0c1b463fd6a9abe82897948f4f7ec610f2856e) preceded inference on any new input. The [account and sound lists](https://github.com/lschiavini/speech-in-the-gaps/commit/3bafd129451c8b25970e930beecbdb71534ad0fb) and [panel list](https://github.com/lschiavini/speech-in-the-gaps/commit/1f3c01bbc400b25013e7b1bb4c6fbea293b2135d) were committed before their respective decoding runs. These are internal records. No external registry reviewed the design.

The [three account results](ACCOUNTS.md) include both interval widths, exact probabilities, sensitivity checks and a standard-library reproduction. A [post-results calculation](UNOBSERVED.md#results-and-reproduction) bounds the fraction of extreme sign assignments when several IDs can represent the same person.

The [panel results](CHOICES.md) identify 25 reversals in 252 comparisons against the original pooled follow-up. They distinguish switching samples from scoring the same recordings differently. The [pause check](../evidence/validation/anchor-summary.json) records a further 30 fresh processes on one fixed input.

The [common-reference proof](SHARED.md) distinguishes an adversarial choice per comparison from changing one file for every system. This post-review check uses the released counts.

## Offline audit

Run from the repository root. The first command uses only the Python standard library. It reconstructs the prespecified effects, the full distribution of signed totals, Holm decisions, the new panel directions from per-file edits in both waves and the control totals. The main verifier takes a separate path with integer subset sums. It verifies the historical release first, checks the validation inventory, then rebuilds the new summaries and intervals offline.

```sh
python3 validation/recheck.py
uv run --no-project --python 3.14 --with numpy==2.5.5 python -m unittest test_validation
uv run --no-project --python 3.14 --with numpy==2.5.5 python -m validation.verify
```

The first use of uv may fetch Python and NumPy. With Python 3.14 and NumPy 2.5.5 already installed, run the last two commands as `python -m unittest test_validation` and `python -m validation.verify` without network access. The verifier rebuilds in a temporary directory. It checks the validation files against [the checksum list](SHA256SUMS).

For a second reconstruction of all 12 interval endpoints, run `python validation/recheck.py --intervals` in that environment. It uses the same draw stream, counts each account’s multiplicity and interpolates ordered draws directly.

The [field inventory](FIELDS.md) checks 204 FLEURS metadata files. The [archive audit](ARCHIVE.md) checks a discrepancy between two Portuguese distributions. Its first check uses only the Python standard library. Its second also uses PyArrow and Requests.

Individual model-free scripts read [per-call evidence](../evidence/validation) and write summaries under `results/validation/`. They never invoke the recognizers. The local scoring code also checks each edit distance with a separate dynamic program. Both scorers share the normalization policy. The text alternatives test that policy separately.

## Recreate the new calls on Apple Silicon

Use a fresh checkout and a native ARM shell. Install the Xcode command line tools, Git, Homebrew, FFmpeg, Rust and uv as described in the [setup instructions](../README.md). The scripts download data and weights. Allow several hours and substantial free disk space. Read the data providers’ terms before use. Run from the repository root.

```sh
make setup
bash language_setup.sh
.venv/bin/python sample2.py
make validation-inputs
make validation-decode
make validation-scores
```

The first three steps restore the earlier recordings for exclusion. They can be skipped after a completed historical run in the same checkout. The input target first compares all 63 local weight, detector, configuration and token files with [the recorded sizes and digests](../evidence/validation/model-files.csv). It also downloads train and development metadata, checks a second Portuguese distribution and compares reference fields across the 68 FLEURS locales. Those tables are never passed to a model. The new sample uses the pinned [Common Voice metadata and audio](https://huggingface.co/datasets/fsicoli/common_voice_17_0/tree/8262c16bf297c87a9cd88c51997c4758ed7a8ba2), [FLEURS](https://huggingface.co/datasets/google/fleurs/tree/70bb2e84b976b7e960aa89f1c648e09c59f894dd), the same first Sinhala test shard as the original release and [ESC-50](https://github.com/karolpiczak/ESC-50/tree/33c8ce9eb2cf0b1c2f8bcf322eb349b6be34dbb6). The selector checks the generated manifests against the frozen lists. FLEURS archives are released from the local cache after each panel. Set `KEEP_FLEURS_ARCHIVES=1` before selection to retain them.

Run the two lines in the `validation-decode` target separately to overlap one CPU worker and one MLX worker, as in our run. Never overlap two MLX workers. The worker starts a new process for each 128-file batch and restarts an unfinished batch at its beginning. Run the same command to resume. Completed batches are checked for model, input order, run type and the fingerprint of core inference files. Use a fresh directory if changing dependencies, model files or hardware. All measures of speed in the original release came from separate runs.

Private input tables, WAVs, raw text and segment confidences live under `work/validation/`. The count exporter writes to `results/validation/`. It checks reference and output digests and the two branches of the filter before exporting counts. Do not publish the work directory, listener materials, or logs. Archive identifiers and digests in the release allow linkage to records on the original datasets. They are not a guarantee of anonymity.

## Read the records

- `accounts` contains one read per client ID in the three-locale study. `panels` contains a separate sample across 75 language panels. `sounds` contains nominal environmental recordings. The `-counts.json` files record availability and exclusions. Some counts concern files, others concern clients or prompts. After the English cap, the selector tests availability against previously selected recordings without adding extra reads to the sample.
- `source-audit.json` is an aggregate audit from private source metadata. The offline verifier can check file and prompt counts. Rechecking client exclusion, sentence IDs, language varieties, script labels and exact decoded PCM requires `make validation-inputs`. Equality of hashes catches exact duplicates. A re-recording or a different encoding can evade it.
- Each `calls/*.jsonl.gz` contains the main calls and any diagnostic replays. An edit vector is ordered as **reference length, output length, insertions, deletions, substitutions**. Sum the last three entries across recordings and divide by the sum of the first entry. Blank references on controls have no error rate. Output digests cover the actual strings before normalization. Neither counts nor digests establish semantic correctness.
- `returned` joins the nonempty MLX segments after library processing. `kept` applies both confidence requirements to those segments. Other pipelines have one observed output. `ablation` contains fixed-segment diagnostic variants. Each confidence pair gives no-speech probability then mean log probability. Null denotes undefined. `library` hashes the library string, whose spacing may differ from rejoined segments.
- `cer` counts case-folded NFC letters, marks and numbers, excluding spaces. `field` changes only the FLEURS target. `grapheme` segments the same normalized sequence into extended grapheme clusters. `latin` maps both Serbian strings. `money` expands each dollar sign to the Italian plural *dollari* on both sides. None of these alternatives adjudicates an audio recording.
- English `wer` retains the content of round parentheses and drops normalized tokens that contain no letter or digit. English `legacy` reproduces the historical rule. Portuguese `wer` uses the local Portuguese word policy. `lexical` in the earlier English recount denotes the same rule as validation English `wer`.
- The `-filter.csv` tables count changed strings and complete losses of normalized output separately. `hits_emptied` counts aligned matches on one minimum-edit path. `blank_worse` counts files where the original normalized text was strictly closer to the reference than a blank response. The latter does not depend on a tie-breaking alignment. Read blank comparisons only on speech.
- `-replays.csv` reports paired differences on a fixed diagnostic subset. Every MLX batch has its first four eligible recordings, or all if fewer, replayed in reverse order and again in that order with the uncompiled seeded sampler. Replays never replace an endpoint.
- The [measurement choices](CHOICES.md) compare signs using exact fractions on every applicable pair. `panels-choices.csv` holds the recordings fixed. Both `-replay-bounds.csv` tables give the range and number of reachable signed totals under the observed repeats. No diagnostics on a file means only its main call is available.
- `control-bounds.csv` gives sharp bounds on mean word counts, emission fractions and paired reductions for every possible upper limit on the number of controls containing speech. The paired columns use a common subset for both views. `account-groups.csv` reports the largest uncorrected residual scale compatible with different caps on IDs per person. `account-swap-bounds.csv` bounds the fraction of extreme signed totals under hypothetical grouping. See [the assumptions and proofs](UNOBSERVED.md).
- `separation-*.jsonl.gz` records the scope, panel, first system, second system, metric, file, both text digests and inter-output edit distance. Use [the proof](SENSITIVITY.md) to read the `robustness-*.csv` tables. Empty cells mean undefined or impossible. The bounds do not assign probabilities to reference errors.

## Historical sensitivity checks

The original release is frozen. The [digital controls](../evidence/validation/anchor-control.csv) compare original and revised word counts on silent arrays and one eight-second speech input. The additional pause audit repeats all original 30 seeds once each in a new process. It preserves any divergence from the historical trace or count. Neither check adds an independent recording to the validation sample. Rebuilding its private text alternatives with `make validation-history` requires the original private predictions and matching digests. A fresh `make reproduce` may yield different predictions on a different runtime. The recount deliberately stops on a digest mismatch, so a re-run cannot silently replace the published texts. Public count-only records support independent numerical reanalysis without those files.

`reference-choices.csv` gives all 512 assignments in the order of the nine file names in `retrospective.json`. The bit 0 uses the historical raw field, and 1 uses the dataset transcription field. The same choice applies to every system on a given file. `source-vertices.json` lists exact weights in FLEURS, Common Voice, TED order. A point or line may allow a tie without any strict win. `split-audit.csv` counts all labelled balanced partitions separately per contrast. The simulated total holds each panel split common across its rivals. These calculations do not require independent languages.

## Optional blinded listening

[The listening protocol](LISTENING.md) specifies the tasks, blinding, response checks, adjudication and limits. No independent human labels entered the paper. To prepare private materials after restoring the audio, run `.venv/bin/python -m validation.listening prepare`. Two randomly ordered sets cover 100 environmental controls, 22 English files and 12 Italian files. They include unflagged language trials. Keep `private-key.json` with a coordinator and give each qualified listener access only to their own local packet under the applicable source terms. There is no built-in sharing.

Use `second PACKET_ID` in place of `prepare` after both listeners complete the first pass for each topic. The program summarizes agreement and prepares randomized paired word choices for the nine English cases. After those judgments, `review PACKET_ID` compares them without silently breaking ties. Review uncertain cases and Italian verbatim forms separately. Preserve first-pass judgments. Human follow-up needs its own documented protocol, listener qualifications and disagreement handling.
