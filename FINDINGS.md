# What held up on new recordings?

> This document describes discovery and the original follow-up. For the later validation see the [revised paper](paper/README.md), [response to review](REVISION.md) and [new runbook](validation/README.md).

We fixed the [sampling rule](https://github.com/lschiavini/speech-in-the-gaps/commit/c9112cb) and [expanded analysis](https://github.com/lschiavini/speech-in-the-gaps/commit/f006bcd) before running the new clips. The 75 language panels have 972 recordings in the primary half and 972 in the reserve. The expanded result uses their union. Separately, 24 Common Voice and 13 TED recordings enter the English word analysis. Thirty clips from distinct ESC-50 sources test how much text appears in sounds labeled typing, clapping or breathing.

## The two primary findings

We compared each eligible system with TinyASR on the same files. Positive differences favor TinyASR. The intervals below are unadjusted 95% paired bootstrap intervals in percentage points. The exact paired tests have Holm adjustments within each family of 252 comparisons.

| Rival and panel | Sample | Rival edits | TinyASR edits | Reference characters | Difference | Interval | Adjusted p |
|---|---|---:|---:|---:|---:|---:|---:|
| Large v3, Italian | Primary | 41 | 82 | 4,436 | −0.92 | −1.27 to −0.60 | 0.00024 |
| | Reserve | 51 | 50 | 4,709 | +0.02 | −0.46 to +0.78 | 1 |
| | Both halves | 92 | 132 | 9,145 | −0.44 | −0.78 to 0.00 | 1 |
| Turbo, Brazilian Portuguese | Primary | 71 | 154 | 4,148 | −2.00 | −3.94 to −0.74 | 0.0273 |
| | Reserve | 47 | 89 | 4,472 | −0.94 | −1.52 to −0.39 | 0.433 |
| | Both halves | 118 | 243 | 8,620 | −1.45 | −2.41 to −0.76 | 0.000082 |

Only those two primary differences cleared the 5% threshold. Neither passed on the reserve. The Portuguese direction persisted. The Italian comparison was one edit apart on the reserve. Inspect the [absolute counts](evidence/replication.csv) and [paired contrasts](evidence/contrasts.csv) together.

For 233 primary comparisons, 12 recordings could never yield a sufficiently small two-sided probability under this correction. Even unanimous differences give at least 2/4,096, above 0.05/233. Non-rejection leaves the magnitude unsettled. The larger, overlapping exploratory analysis had 119 adjusted results below 0.05, including 114 favoring TinyASR. It offers more resolution under the clip-level assumptions. It gives no independent replication of the primary sample.

## How often does the order change?

Across the [252 pairs](evidence/stability.csv), the two halves agreed in direction 199 times, disagreed 52 times and gave one tie. Large v3 and TinyASR changed places in 17 of 71 shared panels between halves. Across both halves, they changed places on 12 panels relative to discovery. These answer different questions.

- Giving each clip equal weight instead of pooling all characters reversed seven expanded comparisons. Counting grapheme clusters produced no outright reversals.
- Removing our extra filter reversed three expanded comparisons, all Large v3 against TinyASR. They were Czech, Icelandic and Korean.
- In 32 expanded comparisons, the range obtained by dropping one recording at a time spanned zero or touched it. See the [breakdown by system](evidence/replication-summary.csv).
- Bashkir has 24 recordings from just two identified speakers. For Large v3 versus TinyASR, the clip-level exact p was about 0.00000012. Swapping the two speakers as whole blocks gave 0.5. Both numbers here are unadjusted. Other panels have no speaker IDs. Shared translations also link the 75 panels.

On the 24 new Serbian recordings, [common Latin spelling](evidence/replication.csv) brought Large v3 from 95.07% character error to 4.14% and TinyASR from 2.94% to 2.48%. The transliteration can merge distinctions. A separate dominant-letter check flagged 23 of 24 Lao outputs for Large v3. This calls for a reader of the language. The script check alone cannot tell which words were understood.

## The speech test that started the project

On the [Stanford address](evidence/summary.csv), Parakeet v3 had the lowest median word error at 0.91%. Whisper Turbo usually scored 1.04%, but a single 5.18-second gap raised seed 17 to 7.85%. TinyASR made 40 word edits in both the original and [common-chunk](evidence/common.jsonl) conditions. The transcripts differed. Scoring totals alone would miss that.

On [109 new English clips](evidence/new-speech.csv), TinyASR made 194 edits in 2,084 words. Turbo made 128, Large v3 made 129, Kirinki Global made 133 and Parakeet v3 made 136. TinyASR minus Turbo was +3.17 points, with a paired interval of +2.17 to +4.17. Turbo minus Large v3 was −0.05 points, with an interval of −0.71 to +0.65.

FLEURS supplied 1,496 of those 2,084 English words. With [equal weight for each source](evidence/source-weighting.csv), Parakeet v3 scored 7.45%, Large v3 7.67% and Turbo 7.71%. Removing FLEURS also put Parakeet v3 first. These additional checks were chosen after seeing the results.

On 72 Brazilian Portuguese clips the word scores were 77 edits for Turbo, 79 for Large v3 and 128 for TinyASR in 1,771 words. The Turbo–Large interval was −0.71 to +0.50 points. Both near ties had adjusted p = 1 in the [exploratory family of 60 word comparisons](evidence/word-contrasts.csv). These data cannot settle which Whisper variant is more accurate in either language.

## The cost of suppressing text

Of the 30 fresh-process replays of the original pause, 28 returned scoring words and one retained any after filtering. Seed 17 contained 141 whitespace-delimited words, or 157 after normalization. Seed 12 went from 100 scoring words to none. The [correction log](CORRECTIONS.md) explains the discrepancy with the earlier account. The [128 original Whisper control replays](evidence/control-filter.jsonl) also matched every earlier filtered digest and trace.

On [new sounds](evidence/new-sounds.csv), Turbo produced 242 scoring words on 30 clips. The filter kept 23 words on 15 clips. It also emptied two new English speech outputs, covering 16 reference words, and raised total English errors by one. Across all 1,885 eligible new speech clips, it emptied 55 Turbo outputs. Summed character edits fell for Turbo but rose for Large v3. The [filter costs](evidence/filter-cost.csv) mix writing systems and cannot rank models.

A [separate simulated speech gate](evidence/gate-effects.csv) rejected 29 of 30 new sounds and accepted all 1,981 new speech recordings. It missed one quiet speech recording in the earlier test. Skipping a clip can change a stateful decoder’s later behavior, which a retrospective mask cannot reproduce.

## Where the evidence ends

The [multi-clip profile](evidence/latency-summary.csv) uses the same 12 English files and separates initialization from three warm passes. Keeping TinyASR loaded changed its throughput from 41.28× to 97.97×. All 37 digests matched. These measurements belong to particular implementations on one Mac.

We used the frozen pool in full. The archives favor early files. Training overlap is unknown. We have no independent human transcripts, exhaustive coverage of regional varieties, deployment error rate, energy measurement or second hardware platform. Additional seeds on this pause would still describe one pause. An external test would need new speakers and recordings selected independently of these outcomes, blind human references and target-device measurements.

[Methods](METHODOLOGY.md) · [Reproduce the study](REPRODUCIBILITY.md) · [Reader edition](edition/Speech-in-the-Gaps.pdf)
