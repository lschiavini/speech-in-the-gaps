"""Private step. Compute distances between fixed hypotheses for label sensitivity."""

import argparse

from checks import NAMES
from languages import chars

from .decode import batches, output
from .rescore import W, by_file, check
from .robustness import pairs
from .scoring import edits, old_words, words, write_gz
from .sources import OUT, lines
from .tables import errors


def records(arm):
    if arm == "history":
        texts = {
            (m, f): x["kept"]
            for m in NAMES
            for f, x in by_file(W / ("pool-" + m + "-out.jsonl")).items()
        }
    else:
        texts = {
            (m, x["id"]): x["kept"]
            for m in NAMES
            for i in range(len(batches(arm, m)))
            for x in lines(output(arm, m, i, "main"))
        }
    for key, a, b, _ in pairs(arm, OUT):
        _, _, m, r, metric, f = key
        left, right = texts[m, f], texts[r, f]
        check(left, a["digest"])
        check(right, b["digest"])
        tokenize = {"cer": chars, "legacy": old_words, "lexical": words, "wer": words}[
            metric
        ]
        v = edits(tokenize(left), tokenize(right))
        if v[:2] != [a[metric][1], b[metric][1]]:
            raise ValueError("Output token count mismatch")
        yield [*key, a["digest"], b["digest"], errors(v)]


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("arm", choices=["accounts", "history", "panels"])
    arm = p.parse_args().arm
    print(
        arm,
        write_gz(OUT / ("separation-" + arm + ".jsonl.gz"), records(arm)),
        "hypothesis distances",
    )
