# What changed after the methodological review

The [earlier manuscript](https://github.com/lschiavini/speech-in-the-gaps/tree/a2380e57e438accba63c76544460fb27a563b89d/paper) and [its data](https://github.com/lschiavini/speech-in-the-gaps/tree/6a916dd37eee89aa311cbaa4f16f0be9c0b31857) remain available. The revised paper asks two questions. Which words did the application remove? When can changing a reference, sample or weighting convention change an observed comparison?

A separate AI reviewer examined the scoring code, proofs and released counts. No human peer review has taken place. This page distinguishes the work completed in response from the evidence that would require listeners, additional training records or a different population.

## Chronology

1. We inspected the discovery and original follow-up results, the code and the recorded predictions. Recounts on these data are retrospective.
2. We [fixed a validation plan](https://github.com/lschiavini/speech-in-the-gaps/commit/be0c1b463fd6a9abe82897948f4f7ec610f2856e) before recognizing new recordings. We froze the [account and control rosters](https://github.com/lschiavini/speech-in-the-gaps/commit/3bafd129451c8b25970e930beecbdb71534ad0fb) and [75-panel roster](https://github.com/lschiavini/speech-in-the-gaps/commit/1f3c01bbc400b25013e7b1bb4c6fbea293b2135d) before decoding those arms. These dates record decisions within the project. The pair choices were informed by the earlier results. There was no external registration.
3. During collection we added [reference and weighting checks](validation/SENSITIVITY.md), a [cross-distribution comparison](validation/ARCHIVE.md), a [reference field inventory](validation/FIELDS.md) and [bounds for unobserved labels](validation/UNOBSERVED.md). We summarized [which scores change the order on the same recordings](validation/CHOICES.md) during the panel runs. All are exploratory. None changed the cases, hypotheses, endpoint choices or stopping rule.
4. The [validation evidence](https://github.com/lschiavini/speech-in-the-gaps/tree/974914e0b4cc7be209d8c639d2baaf3ab8084f8e/evidence/validation) contains released counts and digests. All speech recognition ran locally. The [reproduction guide](validation/README.md) distinguishes recomputing a published statistic from obtaining a new model prediction.

## Responses to the review

### 1. English references

**Issue.** The two FLEURS text fields can produce different word sequences after the English normalizer removes parenthetical material.

**Action.** We retained every frozen estimate. We rescored the same outputs with the other reference field, preserved the contents of round parentheses, then also removed punctuation-only tokens. We applied the new rule to both predictions and references. Nine of 72 follow-up FLEURS references changed under the historical rule. For Turbo the comparison across 109 English files gives 128 errors in 2,084 words originally, 96 in 2,119 with only the field changed, and 94 in 2,119 with the revised rule.

**Check.** [All ten systems](evidence/validation/english-policies.csv) and [all 512 assignments of the nine disputed targets](evidence/validation/reference-choices.csv) are available. The revised word rule yields identical word sequences from both fields for all 132 English FLEURS readings checked across the three waves. Character scores can still differ, as they do for the Moonshine comparison on the new English panel. On the full test partition, two of 647 readings of one prompt still disagree. [Reproduce the inventory](validation/FIELDS.md). Agreement between fields cannot validate the audio.

### 2. Italian dollars and Serbian script

**Issue.** Dropping punctuation removes currency symbols while preserving the spelling of a currency. Code-point error also penalizes a change of alphabet.

**Action.** We expanded dollar signs on both sides of every Italian comparison. On the earlier reserve, Large v3 went from 51 to 37 edits while TinyASR remained at 50. The primary counts stayed at 41 and 82. The separate Serbian analysis switches just the reference field, then considers transliterating both strings. On the 48 new Serbian recordings, the Large v3 minus TinyASR gap was +94.54 points on the raw field, −75.92 with only the reference field switched, and +0.41 after transliterating both sides of the raw comparison.

**Check.** [Currency results](evidence/validation/italian.csv) · [Reference alternatives](evidence/validation/original-fields.csv) · [New language scores](evidence/validation/panels-scores.csv) · [Regression cases](test_lexical.py). We make no inference about the speaker's intended written form.

### 3. Lost text and lost accuracy

**Issue.** The length of a rejected reference overstates the number of correct words lost. A blank answer may have fewer errors than the available one.

**Action.** We count both changes in normalized coverage and changes in edit distance. On the two earlier English files emptied by Turbo, only one word aligned on the chosen edit path. Their combined errors rose from 15 to 16. For a blank answer the edit count equals the reference length. Comparing this length with the original distance avoids dependence on alignment ties.

**Check.** [Earlier speech](evidence/validation/early-filter.csv) · [Account files](evidence/validation/accounts-filter.csv) · [Language panels](evidence/validation/panels-filter.csv). The tables distinguish strict worsening, ties and improvements. They cannot measure a listener's judgment of usefulness.

### 4. Concentrated bursts and possible background voices

**Issue.** A handful of recordings can determine a word total. ESC-50 categories cannot guarantee the absence of speech.

**Action.** We used one segment per unused source from typing, breathing and clapping. We report the number of clips with words, word counts by class, the two largest outputs, digests and per-record counts. Two typing recordings supplied 249 of Turbo's 319 retained words. We also computed sharp conditional bounds for every possible positive lower limit on the number of speech-free files.

**Check.** [Controls by class](evidence/validation/sounds-scores.csv) · [Per-file evidence](evidence/validation/calls) · [Unknown speech labels](evidence/validation/control-bounds.csv) · [Digital silence and positive speech](evidence/validation/anchor-control.csv). Emission frequency is observable. Hallucination prevalence away from these files is unknown.

### 5. Comparing phases

**Issue.** Discovery versus primary was the originally planned comparison. A primary versus reserve split check answers a different question.

**Action.** We report both and keep ties separate. The first comparison has 49 reversals and three ties. The second has 52 reversals in 22 panels and one tie. When each pair can use its own omission, 37 reversals are vulnerable to dropping one recording. The maximum with one common omission is four. We enumerated all balanced splits by integer dynamic programming for each contrast and used 10,000 shared panel splits to describe their joint spread. The observed 52 is within the central simulated range of 34 to 53. These checks hold the pool fixed. Against the pooled follow-up, 225 of 252 comparisons retained their direction on new files, 25 reversed across 19 panels and two had previously tied. The median smaller absolute gap was 0.24 points. Considering each pair separately, one omission could erase 16 of the 25 reversals and one worst-case reference replacement could erase 24. A common omission could erase at most two and a common replacement at most three. Changing weights, reference fields and filtering on the same new recordings provides a separate [check of measurement choices](evidence/validation/panels-choices.csv).

**Check.** [Exact fractions](evidence/validation/split-audit.csv) · [Shared splits](evidence/validation/retrospective.json) · [Fresh panel comparisons](evidence/validation/panel-transfer.csv). A reversal counts any strict sign change in a rival's comparison with TinyASR. It says nothing about ordering that rival against the others.

### 6. Power, repeated speakers and shared prompts

**Issue.** Of 252 primary tests, 233 could never satisfy Holm correction even with unanimous results. Only 15 pooled comparisons had known speaker groups. Many prompts recur as translations.

**Action.** We preserve the original family and show the attainable threshold. Grouped swaps for the 15 comparisons with usable speaker IDs, combined with clip swaps elsewhere, changed the exploratory pooled rejection count from 119 to 106. We report the other 237 as unresolved for speaker dependence. The new inference family contains three pairs. One recording per distinct client ID removes repeated IDs within that sample. We bound both a residual scale and the fraction of extreme sign assignments under caps on the number of IDs per person. We added the latter calculation [after the main results](https://github.com/lschiavini/speech-in-the-gaps/commit/37e77016a8add3f2d6c3598262670f7a0fa45c9f).

**Check.** [Speaker and prompt audit](evidence/validation/source-audit.json) · [Grouping sensitivity](evidence/validation/account-groups.csv) · [Signed totals](evidence/validation/account-swap-bounds.csv) · [Derivation](validation/UNOBSERVED.md). Client IDs are proxies. Unknown speakers, prompts shared across languages and sampling from public archives limit generalization.

### 7. Interpreting the reserve

**Issue.** Crossing a significance threshold in one sample and missing it in another does not establish that an effect changed.

**Action.** We show the Portuguese gap retained its sign in the original reserve and give its raw and adjusted probabilities. We make no claim of a difference between halves. The [new family](evidence/validation/account-tests.csv) reports effect sizes, exact signed-swap counts, Holm probabilities and two widths of paired bootstrap interval. The swap null is stronger than a zero mean gap. The bootstrap describes repetitions of the empirical account mix under independent sampling.

**Scope.** The Portuguese Common Voice locale includes multiple varieties. It differs from the earlier Brazilian Portuguese FLEURS panel. The [partition audit](validation/ARCHIVE.md) explains why the same overlap criterion yields 73 or 1,951 remaining files depending on the distribution. The planned test uses all 1,968. [Both subset estimates](evidence/validation/account-overlap.csv) are descriptive.

### 8. Weighting English sources

**Issue.** Comparisons based on different speech sources confound source composition with performance.

**Action.** We compare the three shared sources, report both pooled and equally weighted WER, and find all regions of the three-source weight triangle where each pipeline minimizes the observed rate. On the earlier follow-up under the revised rule, Turbo minimizes pooled WER and Parakeet v3 minimizes the equal-source average. These are comparisons among systems selected after observing their results.

**Check.** [Per-source numerators and denominators](evidence/validation/source-mixtures.csv) · [Exact region vertices](evidence/validation/source-vertices.json) · [Reference perturbation bounds](evidence/validation/robustness-history.csv). The model appropriate to an application depends on its own target population and costs.

### 9. Which filter changed the text?

**Issue.** MLX already suppresses some windows. Attributing the combined effect of two extra thresholds to one confidence score can be misleading.

**Action.** We reconstructed each condition alone on the same returned segments. On the new 70 controls, low mean token log probability accounts for all 36 changed Turbo strings. High no-speech probability accounts for all 40 changed Large v3 strings. String changes and complete disappearance of normalized words have different counts. These statements concern only the extra application filter on the returned segments.

**Check.** [Separate threshold decisions](evidence/validation/sounds-ablation.csv) · [Account costs](evidence/validation/accounts-ablation.csv) · [Pause replication](evidence/validation/anchor-summary.json) · [Execution-order and sampler checks](evidence/validation/accounts-replays.csv). We did not optimize thresholds or count replayed calls as independent inputs. Of 252 new panel pairs, 81 had diagnostics on at least one file. In 14 the [observed alternatives](evidence/validation/panels-replay-bounds.csv) allowed more than one edit gap. No combination of these choices could reverse a sign. Unrepeated positions remain untested.

### 10. A single file for all systems

**Issue.** A reviewer asked how many comparisons one erroneous file could change simultaneously. The initial bounds permit a different file and replacement for each pair.

**Action.** After publishing the panel data, we derived necessary intervals for a shared reference, counted the most that can overlap and constructed examples reaching that upper bound. A common replacement can erase at most three of 250 pooled leads, five of 52 primary–reserve reversals or three of 25 pooled–new reversals. These are extrema over arbitrary normalized targets. The attaining examples do not identify transcription errors.

**Check.** [Derivation](validation/SHARED.md) · [Exact counts and examples](evidence/validation/shared-reference.csv) · [Reproduction code](validation/shared.py). The independent reviewer reconstructed the bounds and examples separately. The manuscript now states the omission budget, addresses the zero-threshold case, distinguishes 71 comparable panels from 75 measured panels, and displays all 327 eligible scores to two decimals.

## Limits that remain

- Human listeners have yet to adjudicate the disputed speech or certify the controls. The [local listening procedure](validation/README.md#optional-blinded-listening) prepares separate randomized forms. None of those unfilled forms is evidence.
- Training membership and identity across corpora remain unknown. The comparison concerns the measured pipelines with their own weights, preprocessing, segmentation and language support.
- The new panels are descriptive. Four languages have only TinyASR observations. Icelandic has nine eligible new prompts. The 19 additional TinyASR settings received operational checks in the original study.
- The speed measurements come from the original separate runs on one Mac. The concurrent validation workers supply no latency estimates.
- Checksums and per-record counts support numerical verification. Reading the audio and exact text requires the upstream data. Repeating inference on another runtime may give different outputs.

## Verification

The complete offline audit regenerated 42 derived tables byte for byte from 91 validation files. A separate standard-library program rebuilt the signed distributions, adjusted probabilities and sample directions. A second bootstrap calculation recovered all 12 interval endpoints from the same draws using frequency weights. We checked all 13,465 new inputs against the source metadata, verified local digests for 63 model and configuration files and matched all 30 repeated pause traces and kept-text digests.
