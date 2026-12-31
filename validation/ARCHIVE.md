# Portuguese partition audit

The pinned [Common Voice 17 mirror](https://huggingface.co/datasets/fsicoli/common_voice_17_0/tree/8262c16bf297c87a9cd88c51997c4758ed7a8ba2/transcript/pt) lists **143,180** rows in its Portuguese train file. The [publisher’s release metadata](https://github.com/common-voice/cv-dataset/blob/815421ee66e21d5f7a7e304329316c116721b4e2/datasets/scripted-speech/cv-corpus-17.0-2024-03-15.json) lists **21,968**. The development and test sizes agree, at 9,464 and 9,467. Those counts alone cannot establish equal membership. We refer to these as the mirror's partitions throughout the analysis.

The mirror's train file includes every development filename. The first four fields match on each of the 9,464 records. None of the 9,467 test filenames occurs in train or development. Together the mirror's partitions contain 152,647 distinct filenames, the same count the publisher reports for validated recordings. We have no official file-by-file assignment against which to check the mirror.

Of 1,968 selected Portuguese readings, 1,883 have the same literal sentence in the mirror's train file. The normalized count is also 1,883. Client IDs recur for 631 and sentence IDs for 1,881. These groups overlap. Excluding the union over train and development leaves 73. We retain all 1,968 in the specified comparison. The reduced set answers a separate descriptive question and may differ systematically in content, difficulty or speakers.

This result concerns **metadata in a specified snapshot**. It cannot show that any evaluated model trained on a selected recording. The client comparisons are equality checks on opaque source identifiers.

## Reproduce the check

From the root of this checkout with Python 3.11 or later, run

```sh
python3 -m validation.archive_audit --check pt
```

The command downloads four public metadata files to a temporary directory, checks all four digests, reads the first four tab-separated fields independently of the original CSV parser and verifies the reported results. It uses the standard library and downloads no audio or models. The temporary directory is removed on exit. With a prepared local cache, add `--cached` for an offline check. Use another locale code from [the comparison table](../evidence/validation/archive-comparison.csv) to verify any of the nine Common Voice locales.

## Scope

The other eight Common Voice locales agree with the publisher's counts for all three splits. Among selected English and Italian recordings the train or development files share no filename, client ID or sentence ID. Applying the study's case-folded reference rule yields 65 English and 104 Italian string matches. A filename comparison cannot detect re-encoded audio under different names.

[Full metadata checks](../evidence/validation/archive-overlap.csv) cover two partitions per locale for all nine Common Voice sources and 68 FLEURS panels. No new FLEURS selection matches its own locale's training or development filenames, prompt IDs or normalized strings. Two selected Common Voice panel strings match training strings, one each in Bashkir and Tatar. The Sinhala test shard has no corresponding partition check. The checked names, client IDs, prompts and references describe only the specified releases. Other editions and proprietary training sets remain outside this audit.

The [planned endpoints](../VALIDATION_PLAN.md) precede this [descriptive diagnostic](SENSITIVITY.md). [Row flags](../evidence/validation/overlap-records.json) contain only study row IDs and checksums. Reproducing those flags from scratch requires access to the public source metadata.
