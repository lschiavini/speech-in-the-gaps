# Listener study protocol for a future audit

**Status.** We prepared empty forms and tested the software. No independent human responses enter the manuscript. These instructions specify a separate follow-up and do not authorize sharing media. A coordinator would need appropriate access to the recordings, participant consent and any applicable review before collecting judgments.

## Scope

Two listeners per topic work independently. Use fluent speakers of the relevant language for English and Italian. For the controls the first task is speech presence in any language, including speech in the background. Use additional language expertise if a listener hears speech but cannot transcribe it. Record qualifications, listening conditions and protocol departures separately from the answers. Keep identities private.

| Topic | Recordings per listener | Purpose |
|---|---:|---|
| Environmental sounds | 100 | The original 30 controls and 70 new source recordings |
| English | 22 | Nine reference disputes, two emptied outputs and 11 other readings |
| Italian | 12 | One currency case and 11 other readings |

The language files are purposefully selected. They cannot estimate how often labels are wrong in the corpus. The English choice task measures which of two normalized targets fits better. Only the open transcription can show whether both missed the same word.

## First pass

Use the prepared local environment after restoring the source recordings.

```sh
.venv/bin/python -m validation.listening prepare
```

The program creates a new private folder with a random packet ID. It verifies the source files, removes ancillary WAV metadata, creates independently randomized codes and orders and stores a private mapping separately. Only the coordinator may see that mapping. Keep the study outputs, source text, disputed case list, category labels, model identities and this document away from the listeners. Each listener sees only their own recordings, instructions and response form.

Record **speech**, **no speech** or **unclear**. Nonlinguistic breathing alone does not count as speech. Include speech at any distance or level. If speech is possible but uncertain use unclear. Transcribe intelligible words independently. Retain repetitions and spell out numbers and units. For unintelligible speech, explain the uncertainty. Record verbatim words before showing candidate strings. Replaying a file is permitted.

Responses stay local. The coordinator uses the following command only after both sets are complete in each topic.

```sh
.venv/bin/python -m validation.listening second PACKET_ID
```

Blank speech decisions, mismatched identifiers, speech with neither words nor an explanation, and words recorded under no speech stop this step. The coordinator's file records the first-pass response digests and the three-by-three speech decision tables. Preserve the originals. Two unclear judgments count as agreement on uncertainty and remain unresolved.

## Second pass

Only the English listeners compare candidates. Each returns to their own recordings. The program presents the two historical normalized field choices in independent random order for the nine disputed files. It checks that one is also the revised reference on those nine files. Choose A, B, either, neither or unclear. Either means both are acceptable. Neither means both are inadequate. Keep the initial transcript unchanged.

```sh
.venv/bin/python -m validation.listening review PACKET_ID
```

The program checks the first-pass digests, candidate strings, order and completeness. It maps randomized labels back to the two fields. A common choice is accepted only with first-pass agreement on speech. Two choices of either leave both targets admissible. Disagreements, neither and uncertainty are flagged for adjudication.

## Adjudication and reporting

A third qualified listener first evaluates unresolved recordings independently and without predictions, then inspects the two first-pass answers and records the reason for a resolution. Preserve all original judgments. If the third listener cannot resolve the question, leave it unresolved. For Italian, report the spoken currency words separately from preferences about rendering a symbol. For the two emptied English files, distinguish transcription accuracy from the value of any retained fragment.

Report all nine cells of the speech judgment table per topic, the number of files, raw agreement and unresolved counts before and after adjudication. Report paired target choices, including either and neither. Present both original and adjudicated scores with denominators. Preserve uncertainty by scoring all shared admissible references or showing a range. On controls show the number of files still eligible under each speech definition. Do not substitute uncertain files or replace the prespecified tests. Keep individual transcripts, recordings, listener information, code maps and source labels private.
