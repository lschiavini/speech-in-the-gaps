# Supplementary checks, defined during data collection

These are exploratory diagnostics. The [validation plan](../VALIDATION_PLAN.md) determines the samples, endpoints, three tests and stopping rule. This supplement was written after the original follow-up, the new sound results and initial scoring checks on a partial English batch. It leaves the experiment unchanged. The extra calculations use the same calls and add no significance tests.

## How much could reference errors matter?

Keep the recognizers' outputs fixed. Write d_i for the first system's edit count minus the second's on recording i, and c_i for the edit distance between those two outputs. All distances use the same normalized units and unit costs. For any one shared reference, the triangle inequality gives −c_i ≤ d_i ≤ c_i. Both endpoints are attainable in token space by choosing one or the other output as the reference. If the total D is nonzero, write s = sign(D). Changing the reference on recording i can reduce the signed margin by at most c_i + s d_i. For a budget of k arbitrary reference replacements, the worst margin is |D| minus the sum of the k largest such reductions. This is exact over arbitrary normalized sequences, including the empty sequence. A rate ordering requires some reference units to remain. Changing only a proper subset of originally nonempty references guarantees that condition.

Also report the first k at which a strict reversal can occur and the first k that erases a strict lead. Count how many deletions of entire files would erase a lead by using s d_i alone, with at least one recording retained. Changing a reference by one unit edit changes the gap by at most two. Consequently, at least ceil(|D|/2) unit edits across references are needed to erase a lead. This latter bound need not be attainable.

Apply these checks to the three new account comparisons, old versus new multilingual contrasts and the two close English comparisons in the earlier follow-up. Compute bounds separately per contrast. Different pairs may need incompatible replacements. These are worst cases. They measure neither the number of actual mistakes nor which proposed alternatives are correct. They apply to the sign of the pooled estimate only, never to a confidence interval, significance decision or semantic quality.

## What does each filter condition do?

On main calls, use recorded nonempty segments in order. Compare the returned text, dropping only undefined scores, additionally requiring the no-speech condition, additionally requiring the log-probability condition instead, and requiring both. Hold library behavior fixed. Use English word counts on controls and English accounts, character counts on other accounts and each language panel. Retain both hypotheses and the same reference in each comparison. Count edits, positives and emptying per file before aggregation. Report the smallest number of the largest reductions whose exclusion would eliminate a net word-count reduction on the controls. This stress test does not infer whether a voice was present.

## What if the source weights change?

Use the earlier three English sources shared by discovery and follow-up. For each system intersect the simplex of possible source shares with every half-plane on which it has no greater weighted WER than a rival. Input WERs are ratios of summed edits to summed reference words per source. The construction uses exact rational arithmetic. Report the feasible minimizers and the polygon vertices for both the original and harmonized scoring policies. Regions may share a boundary. Their areas are geometric quantities and do not represent the prevalence of a deployment setting. There is no model selection on the new cohort.

## Which assumptions drive the intervals?

Alongside the planned paired bootstrap, report a descriptive account-level linearization for the pooled ratio. With r = sum(d_i)/sum(n_i) and N accounts, the estimated standard error in percentage points is 100 sqrt[N sum((d_i − r n_i)^2)/(N−1)] / sum(n_i). Report the largest contribution to this sum of squares, plus the same gap with each decoding batch omitted in turn. Keep the independent-account assumption visible. No procedure here accounts for training overlap, unidentified repeated people, systematic transcription bias or sampling a different corpus.

## What can be checked about training exposure?

This additional diagnostic was specified with the local account decodes under way, after checking model cards and the availability of public metadata. It does not alter the selection or tests. Compare the frozen account and language-panel files to the train and development metadata of the same pinned FLEURS and Common Voice 17 archives within the same locale. Look for matching archive filenames, normalized reference strings and available source identifiers (FLEURS prompt, Common Voice sentence or client). Do not infer membership in a model's training set. These archives are only a proxy. The first Sinhala test shard has no corresponding training split in this experiment. Missing archive partitions are to be reported, never counted as zero matches.

Keep original endpoints. For the three tested pairs also report the descriptive gap on files without any such match. If there are no matches the two results agree by construction. Public evidence will contain counts and study row IDs for any matches. Do not export the training texts or client IDs. No additional hypothesis tests, no use of the findings to select pipelines, languages, training sources or test files. A model card reporting a corpus or earlier version supplies evidence of possible exposure at corpus level only.
