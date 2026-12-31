# Three paired tests on 9,834 Common Voice client IDs

We [specified the three pairs](../VALIDATION_PLAN.md) after reviewing the earlier results and before recognizing these recordings. We ran ten local pipelines on English and six on Italian and Portuguese. Each eligible system received the same input for a given client ID. All 75,388 main calls and 2,104 diagnostics are accounted for. The analysis uses the original kept text, including blank answers.

## Results

A gap is the first rate minus the second, in percentage points. Negative favors the first system. Rates and gaps are rounded independently from whole counts. Only the English row counts words. The Italian and Portuguese rows count normalized characters.

| Locale and metric | First system | Second system | Files | First rate | Second rate | Gap | 95% interval |
|---|---|---|---:|---:|---:|---:|---:|
| English WER | Turbo | Parakeet v3 | 4,096 | 10.33% | 8.32% | +2.01 | +1.63 to +2.39 |
| Italian CER | Large v3 | TinyASR | 3,770 | 2.23% | 3.10% | −0.88 | −1.03 to −0.72 |
| Portuguese CER | Turbo | TinyASR | 1,968 | 2.85% | 3.95% | −1.10 | −1.38 to −0.82 |

| Locale | First edits | Second edits | Units | Nonzero pairs | 98⅓% interval | Exact p | Holm p |
|---|---:|---:|---:|---:|---:|---:|---:|
| English | 4,033 | 3,248 | 39,027 | 1,254 | +1.54 to +2.48 | 1.37 × 10⁻²⁶ | 2.75 × 10⁻²⁶ |
| Italian | 4,538 | 6,320 | 203,555 | 1,518 | −1.07 to −0.69 | 9.77 × 10⁻³⁵ | 2.93 × 10⁻³⁴ |
| Portuguese | 2,047 | 2,837 | 71,897 | 645 | −1.45 to −0.76 | 6.85 × 10⁻¹⁶ | 6.85 × 10⁻¹⁶ |

All three exact two-sided tests reject after Holm adjustment at 0.05. The null requires invariance under independent swaps of the two systems within each pair. Equality of mean error alone is weaker. The [test table](../evidence/validation/account-tests.csv) preserves integer tail and assignment counts.

The 50,000 paired bootstrap draws per comparison use seed 31012027. Both interval widths are percentile intervals. The wider one on each row uses a Bonferroni allocation for approximate simultaneous coverage. This resampling describes hypothetical repetitions of the empirical account mix. The gaps on these particular files are observed. The intervals omit variation from changing archives or reference conventions. A client ID may be an imperfect proxy for a person.

The comparisons are pairwise. For example, Parakeet v3 had the lowest observed Italian CER among eligible systems. In Portuguese the lowest observed CER was Kirinki Global's, while Large v3 had the lowest WER. We chose those descriptive minima after seeing the scores. The [full score table](../evidence/validation/accounts-scores.csv) includes every eligible system.

## What could change those conclusions?

- All three signs persisted before the application filter and with equal recording weights. In English, Turbo's rule erased the words in 28 outputs. The change improved ten, left thirteen tied and worsened five in edit distance. The total fell by 163 edits. [Scoring variants](../evidence/validation/account-sensitivities.csv) · [Coverage loss](../evidence/validation/accounts-filter.csv)
- No single decoding batch determined a sign. In the worst case, at least 58 English, 64 Italian or 32 Portuguese reference replacements could erase the corresponding lead. These exact minima allow arbitrary shared normalized strings. They cannot estimate how many actual references are wrong. [Reference bounds](../evidence/validation/robustness-accounts.csv) · [Derivation](SENSITIVITY.md)
- Excluding matches to train or development under the two [Portuguese distributions](ARCHIVE.md) left 73 and 1,951 recordings. The corresponding gaps were −2.08 and −1.10 points. The subsets may differ systematically. The full Portuguese test concerns a mixed locale. [Exclusion results](../evidence/validation/account-overlap.csv)
- We observed no kept-string differences in 1,052 main versus reverse-order checks on the account recordings. Switching the sampler on those same reversed inputs changed four kept strings. The positions were fixed, so these are diagnostics on selected calls. [Replays](../evidence/validation/accounts-replays.csv) · [Grouping sensitivity](UNOBSERVED.md)

## Recompute

Run at the repository root with Python 3.11 or later. The first command uses only the standard library and imports no study code. It reconstructs the full signed-sum distribution separately for each pair and checks both tails, the Holm adjustment and the observed totals.

```sh
python3 validation/recheck.py --accounts-only
```

The second command also verifies all 12 interval endpoints, using the specified random stream with frequency-weighted totals and interpolation between sorted draws. The main implementation uses sampled row indexing and NumPy quantiles.

```sh
uv run --no-project --python 3.14 --with numpy==2.5.5 python validation/recheck.py --accounts-only --intervals
```

These checks operate on released per-file counts. They do not recover the audio or verify the words spoken. [Instructions for a fresh run](README.md) describe how to obtain the original inputs and repeat inference.
