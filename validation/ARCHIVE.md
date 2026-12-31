# Portuguese partition audit

Two public distributions of Common Voice 17 contain the same Portuguese test metadata and different training partitions. A decision to exclude a test sentence that also occurs in training can therefore depend on where a researcher downloaded the dataset.

## Which rows differ?

We compared the [fsicoli snapshot used for recognition](https://huggingface.co/datasets/fsicoli/common_voice_17_0/tree/8262c16bf297c87a9cd88c51997c4758ed7a8ba2/transcript/pt) and [a second distribution by Fixie](https://huggingface.co/datasets/fixie-ai/common_voice_17_0/tree/34f78a43893414e7b6e271ba94c1d5e05f18b239/pt) with [the publisher's summary](https://github.com/common-voice/cv-dataset/blob/815421ee66e21d5f7a7e304329316c116721b4e2/datasets/scripted-speech/cv-corpus-17.0-2024-03-15.json). We call the first distribution A and the second B. The second check followed discovery of the size discrepancy. Neither check changes the selected test files.

| Partition | Publisher | A | B | Same filename, client ID and literal sentence in A and B |
|---|---:|---:|---:|---:|
| Train | 21,968 | 143,180 | 21,968 | 21,968 |
| Development | 9,464 | 9,464 | 9,464 | 9,464 |
| Test | 9,467 | 9,467 | 9,467 | 9,467 |

The train file in A consists of **all validated rows except test**. The set identity holds byte for byte on entire TSV data lines. The 143,180 train and 9,467 test rows partition the 152,647 validated records. Every development file also occurs in train, with matching client ID, filename, sentence ID and literal sentence. In B all three file lists are disjoint. There is no shared test filename with either of the other partitions in either distribution.

The public release summary supplies counts. It cannot certify the membership of an individual file. We compared metadata across the two distributions. We did not decode the second distribution's audio. The numeric match with B does not establish that it is the publisher's original file assignment.

## What happens to the 1,968 selected readings?

| Match with a training record | A | B |
|---|---:|---:|
| Filename | 0 | 0 |
| Client ID | 631 | 0 |
| Literal sentence | 1,883 | 0 |
| Normalized sentence | 1,883 | 15 |
| Sentence ID | 1,881 | 0 |

Sentence IDs are absent from B. We linked them from the corresponding records in A only after checking all three shared fields. Two further normalized sentences match development in both distributions. The match types overlap. Removing the union across train and development leaves 73 files using A and 1,951 using B. These are descriptive subsets with potentially different speakers and content. We retain all 1,968 in the specified comparison.

These checks cannot identify which version a model developer used or establish that any model trained on a particular recording. Matching text can be read by another person. A filename comparison cannot detect re-encoded sound under another name.

## Reproduce the checks

The first command uses Python 3.11 or later and the standard library. It checks the publisher's summary and all three split files from A, reads four tab-separated fields independently of the original CSV parser and verifies the recorded counts and matches.

```sh
python3 -m validation.archive_audit --check pt
```

The second command also checks the validated file in A and all 24 Portuguese Parquet shards in B. The reader requests byte ranges for metadata and never decodes the audio column. It checks the digest of each ordered sequence of base filename, opaque client ID and sentence. The digest covers the length in eight big-endian bytes followed by the UTF-8 bytes of each field. Verification needs HTTP range support.

```sh
uv run --no-project --python 3.14 --with pyarrow==27.0.0 --with requests==2.34.2 python -m validation.partitions --check
```

The commands use temporary directories by default. Add `--cached` to use the study's local cache after `make validation-inputs`. The [second check](../evidence/validation/pt-partitions.json) contains only study row flags, counts, revision and digests. The first command also works with any other [Common Voice locale used here](../evidence/validation/archive-comparison.csv).

## Other sources

The other eight Common Voice locales agree with the publisher's counts for all three splits. Among selected English and Italian recordings the train and development files share no filename, client ID or sentence ID with the sample. Applying the study's case-folded reference rule yields 65 English and 104 Italian string matches.

[Full metadata checks](../evidence/validation/archive-overlap.csv) cover two partitions per locale for all nine Common Voice sources and 68 FLEURS panels. No new FLEURS selection matches its own locale's training or development filenames, prompt IDs or normalized strings. Two selected Common Voice panel strings match training strings, one each in Bashkir and Tatar. The Sinhala test shard has no corresponding partition check. Other editions and proprietary training sets remain outside this audit.

The [planned endpoints](../VALIDATION_PLAN.md) precede these [descriptive diagnostics](SENSITIVITY.md). [Row flags for the first distribution](../evidence/validation/overlap-records.json) contain only study row IDs and checksums. Reproducing the flags from scratch requires the source metadata.
