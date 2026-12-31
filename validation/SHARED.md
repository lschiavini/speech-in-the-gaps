# Can one reference change several comparisons?

The independent AI reviewer asked whether one **common** reference change could explain many reversals at once. We added this descriptive check after the [validation results](https://github.com/lschiavini/speech-in-the-gaps/tree/24c8dd3c0777ceefb1c1d44b890ec7009f76251d/evidence/validation) were public. It uses exactly the same recorded predictions. No new model was run and no planned endpoint changed.

## Two distinct questions

First, how many comparisons are vulnerable if we can choose a different recording for each? Second, what is the largest number that **the same recording and the same action** can affect at once? The first count can be much larger. Each comparison is one rival against TinyASR within one language panel. Erasing a lead includes reaching a tie. Erasing a reversal means breaking the strict sign change by modifying just one of the two disjoint samples.

| Comparison set | Pairs | Separate omissions | Separate replacements | One common omission | One common replacement |
|---|---:|---:|---:|---:|---:|
| Strict pooled leads | 250 | 30 | 71 | 2 | 3 |
| Primary–reserve reversals | 52 | 37 | 52 | 4 | 5 |
| Pooled–new reversals | 25 | 16 | 24 | 2 | 3 |

Each of the two rightmost columns is a maximum. A common action applies to one recording, never to every translation of a prompt. The replacement can be any normalized reference sequence. These are worst cases for the signs of pooled comparisons. We do not propose correcting a transcription to match a model or assume a particular probability of error.

## Why coincident vulnerable files can overstate the maximum

Fix one file, its original reference R, the TinyASR output T and rival outputs A_j. Write E for unit-cost edit distance in the normalized sequence space. For this file define

    t = E(T,R),   e_j = E(A_j,R),   c_j = E(A_j,T).

Let D_j be the original total gap in edits for the affected sample, rival minus TinyASR, and B_j = D_j − e_j + t the total excluding this file. We consider only D_j different from zero. Omitting the file erases this lead if D_j B_j ≤ 0. The count for a common omission follows by checking every file.

For a common replacement X put

    y = E(X,R) − E(X,T),   u_j = E(A_j,X) − E(T,X).

Triangle inequalities give −t ≤ y ≤ t, −c_j ≤ u_j ≤ c_j and |u_j − y| ≤ e_j. The last inequality uses the *same y* for every rival. A positive original gap can be erased only if B_j + u_j ≤ 0. It requires B_j ≤ c_j and y ≤ e_j − B_j. A negative gap requires B_j ≥ −c_j and y ≥ −e_j − B_j.

These necessary conditions give a closed interval for each individually feasible rival on this file. Simultaneously affected pairs must have intervals with a common point. Count the largest number of overlapping intervals at their left endpoints, then maximize this number over files. This is an upper bound. Overlap alone cannot construct a common reference.

For example, on the earlier Polish recording *pool-pl-20.wav*, Kirinki Global requires y ≤ −5 while Large v3 requires y ≥ 15. Each is individually possible. A single target cannot erase both leads. Four pooled comparisons were individually vulnerable on each of three files. No file could change four at once.

## Showing the bounds are attained here

Choosing the existing normalized TinyASR output as X gives u_j = c_j for every rival simultaneously. We check this choice for each file and retain the largest count. This gives a lower bound. For the three collections in the table this count equals the upper bound, proving the reported maxima. There is no claim that this equality holds for other data.

The [machine-readable record](../evidence/validation/shared-reference.csv) lists a file attaining each omission maximum and a file and the affected systems attaining each replacement maximum. For the pooled–new comparison the replacement on *panels-es-0038* erases three reversals. For that collection, taking the smaller of the two absolute gaps in each reversing pair and then the median gives 25/103 of a percentage point. This is a descriptive margin, without a significance or equivalence threshold.

## Recompute from counts

Run the first two commands at the repository root with Python 3.11 or later. They use only the standard library. The first reads released per-file edit counts and distances between outputs. The second compares the new table with its archived copy. The last command exercises short binary sequences, impossible simultaneous choices and boundary ties.

~~~sh
python3 -m validation.shared
cmp results/validation/shared-reference.csv evidence/validation/shared-reference.csv
uv run --no-project --python 3.14 --with numpy==2.5.5 python -m unittest test_validation.SharedReference
~~~

The [full verifier](README.md) cross-checks each edit vector and links each output distance to the corresponding two digests. To recompute a distance between actual strings, recover the original predictions. After both historical and validation scoring runs in a fresh full reproduction, use `make validation-shared` for that local copy.
