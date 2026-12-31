# Does the reference field still matter?

The [FLEURS dataset](https://huggingface.co/datasets/google/fleurs) offers both `raw_transcription` and `transcription`. Discovery and the original follow-up used different fields for English words. We retained the historical scores and fixed a [revised word policy](../VALIDATION_PLAN.md) for the new validation. We then checked field agreement throughout all 68 FLEURS locales in this study. This is an exploratory check on the reference strings. It uses no ASR predictions and does not certify what was spoken.

## English words

The unit in the first four numeric columns is a recording. The last column counts prompt IDs with any disagreement under the revised rule. Readings of the same prompt can share a sentence.

| English sample | Recordings | Original disagreements | Preserve parentheses content | Revised disagreements | Affected prompts |
|---|---:|---:|---:|---:|---:|
| Training metadata | 2,602 | 190 | 4 | 4 | 3 |
| Development metadata | 394 | 26 | 0 | 0 | 0 |
| Test metadata | 647 | 74 | 2 | 2 | 1 |
| Validation panel within test | 48 | 4 | 0 | 0 | 0 |

The original English normalizer removes some text between round parentheses. The middle check replaces round parentheses with spaces before normalization. The last check also removes any resulting token with no Unicode letter or number. Both policies apply identically to references and hypotheses in the study. Here they are used for a comparison of the two references alone.

The two residual cases on test involve adjacent numerals. The existing policy treats a boundary between them differently across the two fields. We kept the policy fixed. Agreement indicates only that the two normalized strings coincide. The fields can share a mistake.

## Character units in 68 locales

The character rule retains case-folded NFC letters, marks and numbers. The two fields produce different normalized character sequences on 2,070 of 51,920 test rows across 17 locales. This includes 632 of 700 Serbian rows and 678 of 862 Uzbek rows. The new FLEURS panel sample includes 126 affected rows out of 3,225 across ten locales. Field disagreement need not change the relative error of two systems. The paired comparisons use the same choice for both systems on each recording.

The [full inventory](../evidence/validation/field-inventory.csv) records 204 source file digests, full-file counts, and counts on the selected validation subsets. A column ending in `_prompts` counts distinct affected prompt IDs within the same locale and split. Empty English word columns mean the rule was inapplicable. Never add the study subset to the full test count. Counts across languages also share translated material.

## Reproduce

From the repository root, use the following commands for English and Serbian. Each reads three small public metadata tables, checks the results against the released counts and removes the temporary files. No recordings or model weights are needed.

```sh
uv run --no-project --python 3.14 --with whisper-normalizer==1.1.1 python -m validation.fields --check en
python3 -m validation.fields --check sr
```

The second command works for any other FLEURS locale in the inventory, using the study's panel code. For exact Unicode behavior use Python 3.14. In a prepared inference environment, `.venv/bin/python -m validation.fields --cached --verify-scorer` reproduces all 68 panels from local metadata, compares both English rules to the scoring code, and writes to `results/validation/`. The offline numerical verifier checks coverage, digests against the train and development audit, recorded totals and consistency with the selected samples. Checking text requires access to the source files.
