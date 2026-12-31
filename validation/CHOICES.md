# Which pipeline comparisons depend on a measurement choice?

The [validation plan](../VALIDATION_PLAN.md) fixed the new panel sample, the comparison against the old pooled direction, the alternative scoring and the replay positions. This page defines **exploratory** summaries for understanding any differences. We added them after the account results and during multilingual decoding. These choices do not change an input, main call, endpoint, hypothesis family or stopping rule.

## Change one thing at a time

The baseline on each new panel is a rival's pooled character error minus TinyASR's, using the text kept by each application. Each direction comes from the signed difference in edits. We count a reversal only when the two signs are opposite and both nonzero. We show a tie in either view separately. A switch between samples and a switch between scoring policies answer different questions. The same comparison can change under several choices. The counts cannot be added as if the categories were disjoint.

1. Replace pooling with the arithmetic mean of per-recording rates. Use rational arithmetic for the classification. Short recordings receive the same weight as long recordings.
2. Replace Unicode code points with extended grapheme clusters after the same character normalization. This alternative still removes spaces before segmentation and cannot make errors equally meaningful across scripts.
3. On FLEURS change only the reference field for all files in a panel. Both pipelines face the same target. A separate sensitivity considers choosing fields file by file.
4. On a pipeline with an extra filter, use returned text throughout. TinyASR has only one view, so that side stays fixed. Include the eligible pairs even if the filter changed nothing.
5. For Italian expand every dollar sign on both sides to the same word. For Serbian use the transliteration of both sides. Count these within their respective panels only.

Report every applicable pair. Do not interpret systems without an applicable alternative as negative evidence. A switch is a descriptive fact about point estimates. It gives no evidence by itself that a population effect changed.

## Could the diagnostic replays change an ordering?

We also ask a narrower question about computational variability on the observed inputs. For each system and file take the set of edit counts in the main call and any available diagnostics. If a file has no replays the only option is its main call. Take the differences between all choices for the two systems. Sum those sets across recordings, retaining distinct reachable integer totals. The shared reference length never changes.

For the three planned account comparisons and all 252 multilingual pairs, report how many files have diagnostics, how many offer a distinct edit difference, the observed total, the minimum and maximum possible totals, the number of distinct reachable totals and whether a tie or opposite sign is reachable. Retain pairs with no diagnostics and make the absence explicit. Use English word errors for the English account pair and character errors for all others.

This construction allows different replays on different files. Some combinations may never occur in one decoder process. The range is exact for the specified set of choices. It cannot bound other seeds, untested positions, different hardware or unrestricted reruns. No replay replaces a main call. We do not put a probability distribution over the alternatives or recompute a significance test on a selected endpoint.

## What the account replays show

[Account replay bounds](../evidence/validation/accounts-replay-bounds.csv) cover 128 English, 120 Italian and 60 Portuguese files for the three planned pairs, respectively. Every repeat on those files produced the original number of edits in the tested unit. Four kept strings changed among the [1,052 reverse-versus-uncompiled comparisons](../evidence/validation/accounts-replays.csv) across all systems and locales. These came from Small on Italian and Portuguese, and Distil and Large v3 on English. None belonged to a planned pair for that locale.

## What the new panel recordings show

The [transfer comparison](../evidence/validation/panel-transfer.csv) gives 225 unchanged directions, 25 reversals across 19 panels and two earlier ties. The [within-sample calculations](../evidence/validation/panels-choices.csv) instead use the same new audio throughout. All 252 baseline gaps on those new files were nonzero.

| One change to the baseline | Applicable pairs | Same | Reversed | Tied in either view |
|---|---:|---:|---:|---:|
| Equal weight per file | 252 | 246 | 6 | 0 |
| Extended grapheme clusters | 252 | 252 | 0 | 0 |
| Other FLEURS field | 234 | 230 | 4 | 0 |
| Before application filtering | 213 | 212 | 1 | 0 |
| Expand Italian dollar signs | 5 | 5 | 0 | 0 |
| Transliterate Serbian | 3 | 3 | 0 | 0 |

Equal weights reversed the Parakeet v3 comparison in Spanish, Hungarian, Russian and Ukrainian, and the Large v3 comparison in Indonesian and Thai. The reference switch reversed Moonshine in English and all three eligible Whisper comparisons in Serbian. Even a different field on each recording admitted no further reversals. Transliteration preserved all three Serbian directions while changing the error rates substantially.

The filter and weighting counts overlap. In Indonesian, Large v3 made 134 edits before filtering and 112 afterwards. TinyASR made 116 edits against the same 6,079 reference characters. Equal file weights put TinyASR ahead again with the filtered outputs. None of the affected answers became empty.

Only 81 pairs had at least one file with an MLX replay. The [replay ranges](../evidence/validation/panels-replay-bounds.csv) include multiple attainable totals for 14 pairs. None allowed a tie or opposite sign. The other 171 pairs had no replayed files and provide no evidence of repeatability.

Running the account and panel analyses in [the reproduction guide](README.md) generates these tables. The independent count checker additionally reconstructs the two audio samples’ directions from the underlying per-call edits.
