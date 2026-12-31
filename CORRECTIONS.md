# Corrections to the first release

> This document describes discovery and the original follow-up. For the later validation see the [revised paper](paper/README.md), [response to review](REVISION.md) and [new runbook](validation/README.md).

The [original report](https://github.com/lschiavini/speech-in-the-gaps/tree/79b3639) described 29 silent runs. That wording was wrong. Two library returns had zero scoring words after normalization, even though each had a nonempty string. The project’s additional filter removed all scoring words from another 27. Only one retained words.

## Where the words went

The 5.18-second Stanford pause is a deliberately selected example. On the same Mac, I replayed each of the 30 seeds in its own process. For every seed the filtered text digest and the sequence of recorded decoder statistics matched the first run. The new measurement captures the text on both sides of [the extra filter](engine.py). Returned segments have already passed through MLX Whisper’s own suppression logic.

- [Before our filter](evidence/filter-replay.jsonl), 28 runs had one or more normalized words. One survived. For example, seed 12 went from 100 to zero.
- Seed 17 had 141 whitespace-separated words. Expanding 16 instances of “I’m” yielded the published 157 scoring words. The normalizer changes how we count words. It did not create the repeated phrase.
- The project keeps nonempty segments only when the no-speech probability is at most 0.6 **and** average log probability is at least −1. These thresholds are stricter together than the library's internal decision. They can discard correct speech.
- In the [randomness probe](evidence/state-probe.json), changing the seed in the stock compiled function gave one sequence. The uncompiled function and compilation with explicit random state each gave four distinct sequences for four seeds. Reseeding with the first seed restored the first sequence. This is an implementation diagnostic on this version of MLX. It cannot establish why the original unseeded pilot produced 179 words.

## How the metric changes the answer

The multilingual table measures character agreement with the reference script. In Serbian, Whisper Large v3 made 1,076 edits in 1,184 characters. With both strings transliterated to Latin script the count fell to 80 in 1,203. TinyASR moved from 42 in 1,184 to 41 in 1,203. The ordering survived but the magnitude changed sharply. [Script and grapheme analysis](evidence/discovery-scripts.csv) preserves both views. Transliteration can merge distinctions, and no native speaker adjudicated these examples. A different dominant Unicode letter group flags a case for inspection. It cannot identify a spoken language.

The English study used the defaults of [whisper-normalizer 1.1.1](https://pypi.org/project/whisper-normalizer/1.1.1/). I incorrectly implied exact equivalence with OpenAI's normalizer. With the package's Whisper compatibility option, Stanford has 2,313 reference words instead of 2,305. Parakeet v3 has the lowest median word error with either option. [See all ten systems](evidence/normalizers.csv).

## Which findings survive

- Giving TinyASR [the same 104 Stanford chunks](evidence/common.jsonl) as its peers changed its output digest and character edits. Its word errors held at 27 substitutions, six insertions and seven deletions. Internal voice detection and segmentation still differ.
- Parakeet v3 had the lowest English word error after removing [each source group in turn](evidence/source-influence.csv). A single quiet Common Voice clip produced [127 of Large v3’s 185 edits](evidence/error-concentration.csv). That outlier is part of the test.
- The first Portuguese sample had only 12 clips. Kirinki Global minus Large v3 was +0.96 percentage points, with a [paired 95% resampling interval](evidence/discovery-pairs.csv) from −1.37 to +2.89. The data leave room for either ordering.
- The 84-clip speech sample and 900-clip language sample share 24 FLEURS files. Their union has 960 distinct recordings. Each English or Portuguese FLEURS recording appears in both analyses, with different metrics. They cannot provide independent confirmation.

## Portuguese word counts

During the follow-up we found two inconsistent length fields for the same Large v3 output on one Portuguese clip. A separate counter skipped the fraction symbols ½ and ¾. Both views now report 35 words using the scoring tokenizer. The original aligner already counted the symbols, so the four word edits on this clip and every aggregate error rate stayed the same. The new validator checks that output word count equals reference count plus insertions minus deletions on every word-scored call.

## Verification failure

An earlier public checker accepted deliberate edits to summary scores and a swapped clip ID. [Regression tests](test_evidence.py) first require a clean copy to pass and then mutate one field at a time. The revised checker rejects the tested corruptions. A separate local audit recomputed all 300 primary address scores, 792 speech outputs and 4,152 multilingual edit counts from the private predictions and references. It also checked pause counts. The stored scores matched. Public metric records allow arithmetic checks. Verifying text against audio still requires access to the source recordings and a new decode.

The reviewers here were AI agents. No independent human listener or external peer reviewer has certified the transcripts.
