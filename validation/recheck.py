"""Independent checks of the headline numbers with the Python standard library.

Run as python3 validation/recheck.py. The optional --intervals recheck uses
NumPy. This implementation imports no project code. It reconstructs the entire signed null distribution, including its centre,
from repeated magnitudes. The main implementation counts just one tail.
"""

import argparse
import csv
import gzip
import json
import math
from collections import Counter, defaultdict
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path
from statistics import median

E = Path(__file__).resolve().parents[1] / "evidence"
V = E / "validation"
PAIRS = (
    ("en", "turbo", "v3", "wer"),
    ("it", "large", "tiny", "cer"),
    ("pt", "turbo", "tiny", "cer"),
)


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def read(path):
    with (gzip.open if path.suffix == ".gz" else open)(
        path, "rt", encoding="utf-8"
    ) as f:
        for row in f:
            yield json.loads(row)


def table(name):
    with (V / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def probability(diffs):
    """Count both tails by convolving signed, grouped binomial distributions."""
    counts = Counter(abs(d) for d in diffs if d)
    ways = {0: 1}
    # Sorting by the width of the support keeps intermediate convolutions small.
    for weight, m in sorted(counts.items(), key=lambda p: p[0] * p[1]):
        factor = [(weight * (2 * j - m), math.comb(m, j)) for j in range(m + 1)]
        merged = defaultdict(int)
        for t, n in ways.items():
            for offset, choices in factor:
                merged[t + offset] += n * choices
        ways = dict(merged)
    denom = sum(ways.values())
    check(
        denom == 1 << counts.total()
        and all(ways.get(-k) == v for k, v in ways.items()),
        "Invalid signed distribution",
    )
    cutoff = abs(sum(diffs))
    return sum(n for t, n in ways.items() if abs(t) >= cutoff), denom


def corrected(p):
    """Compute each Holm value from the set of no-larger p-values, including ties."""
    return [
        min(Fraction(1), max(q * sum(t >= q for t in p) for q in p if q <= x))
        for x in p
    ]


def same(value, text):
    with localcontext() as c:
        c.prec = 12
        return Decimal(value.numerator) / Decimal(value.denominator) == Decimal(text)


def interpolate(sorted_values, p):
    check(bool(sorted_values) and 0 <= p <= 1, "Invalid percentile")
    position = (len(sorted_values) - 1) * p
    i, j = math.floor(position), math.ceil(position)
    return sorted_values[i] + (sorted_values[j] - sorted_values[i]) * (position - i)


def resample(row, ids, left, right):
    """Recheck all interval endpoints with account frequencies and sorted draws."""
    import numpy as np

    source = np.array(
        [[left[i][0], left[i][1], right[i][1]] for i in ids], dtype=np.int64
    ).T
    generator = np.random.Generator(np.random.PCG64(31012027))
    draws = []
    for _ in range(50_000):
        indices = generator.integers(len(ids), size=len(ids))
        counts = np.bincount(indices, minlength=len(ids))
        units, first, second = source @ counts
        draws.append(100 * (int(first) - int(second)) / int(units))
    draws.sort()
    for key, p in (
        ("lo", 0.025),
        ("hi", 0.975),
        ("family_lo", 0.05 / 6),
        ("family_hi", 1 - 0.05 / 6),
    ):
        check(
            abs(interpolate(draws, p) - float(row[key])) < 1e-12,
            "Bootstrap mismatch " + key,
        )
    print(
        row["panel"], "50,000 reweighted draws reproduce the four interval endpoints."
    )


def accounts(intervals=False):
    roster = {r["id"]: r for r in read(V / "accounts.jsonl")}
    check(
        len(roster) == len({r["block"] for r in roster.values()}) == 9834,
        "Unexpected account cohort",
    )
    tests = table("account-tests.csv")
    p = []
    for (locale, a, b, metric), row in zip(PAIRS, tests, strict=True):
        check(
            [row[k] for k in ("panel", "first", "second", "metric", "stage")]
            == [locale, a, b, metric, "kept"],
            "Changed test specification",
        )
        expect = {i for i, x in roster.items() if x["panel"] == locale}
        records = []
        for model in (a, b):
            observed = {}
            for x in read(V / "calls" / f"accounts-{model}.jsonl.gz"):
                i = x["id"]
                if x["run"] != "main" or i not in expect:
                    continue
                check(
                    i not in observed
                    and x["pcm"] == roster[i]["pcm"]
                    and x["model"] == model,
                    "Bad account pairing",
                )
                n, h, ins, dele, sub = x["kept"][metric]
                check(
                    n > 0 and h == n + ins - dele and n >= dele + sub,
                    "Invalid account counts",
                )
                observed[i] = (n, ins + dele + sub)
            check(observed.keys() == expect, "Incomplete account coverage")
            records.append(observed)
        left, right = records
        check(
            all(left[i][0] == right[i][0] for i in expect),
            "Nonmatching reference lengths",
        )
        if intervals:
            resample(row, [i for i in roster if i in expect], left, right)
        diff = [left[i][1] - right[i][1] for i in sorted(expect)]
        units = sum(n for n, _ in left.values())
        num, den = probability(diff)
        exact = Fraction(num, den)
        p.append(exact)
        for k, value in (
            ("observations", len(expect)),
            ("denominator", units),
            ("edit_gap", sum(diff)),
            ("first_edits", sum(e for _, e in left.values())),
            ("second_edits", sum(e for _, e in right.values())),
            ("nonzero", sum(x != 0 for x in diff)),
            ("tail", num),
            ("assignments", den),
        ):
            check(
                int(row[k]) == value, "Account statistic disagrees " + locale + " " + k
            )
        check(
            float(row["delta"]) == 100 * sum(diff) / units and same(exact, row["p"]),
            "Account gap or raw probability",
        )
    for row, q in zip(tests, corrected(p), strict=True):
        check(
            same(q, row["holm"]) and int(row["reject"]) == int(q <= Fraction(1, 20)),
            "Holm disagreement",
        )
        print(
            row["panel"],
            row["first"],
            "minus",
            row["second"],
            row["metric"],
            "gap",
            format(float(row["delta"]), "+.4f"),
            "points, Holm p",
            row["holm"],
        )


def one_change(observations, distances):
    """For each old/new pool, examine both attainable endpoints on each file."""
    d = sum(observations.values())
    check(
        d and len(observations) > 1 and observations.keys() == distances.keys(),
        "Unmatched sensitivity data",
    )
    omitted = replaced = False
    for file, value in observations.items():
        c = distances[file]
        check(
            isinstance(c, int) and c >= abs(value),
            "Invalid distance between hypotheses",
        )
        rest = d - value
        omitted |= rest * d <= 0
        replaced |= min((rest - c) * d, (rest + c) * d) <= 0
    return omitted, replaced


def reversals(history, now):
    """Post-results description of the fragility of the observed direction switches."""
    checks = []
    for scope, data in [("history", history), ("panels", now)]:
        lookup = defaultdict(dict)
        for s, q, m, b, k, file, _, _, c in read(
            V / ("separation-" + scope + ".jsonl.gz")
        ):
            if s == scope:
                check(
                    b == "tiny" and k == "cer" and file not in lookup[q, m],
                    "Invalid pair distance",
                )
                lookup[q, m][file] = c
        check(
            lookup.keys() == {(q, m) for q, m in data if m != "tiny"},
            "Missing pairs for sensitivity",
        )
        by = {}
        for (q, m), dist in lookup.items():
            a, b = data[q, m], data[q, "tiny"]
            d = {file: a[file][1] - b[file][1] for file in a}
            margin = Fraction(100 * sum(d.values()), sum(n for n, _ in a.values()))
            by[q, m] = margin, one_change(d, dist) if margin else None
        checks.append(by)
    before, after = checks
    check(before.keys() == after.keys(), "Mismatched samples")
    both = [(before[k], after[k]) for k in before if before[k][0] * after[k][0] < 0]
    if not both:
        print("No reversals for sensitivity")
        return
    minimum = [min(abs(x[0]), abs(y[0])) for x, y in both]
    print(
        len(both),
        "reversals across",
        len({k[0] for k in before if before[k][0] * after[k][0] < 0}),
        "panels. Median smaller absolute gap",
        format(float(median(minimum)), ".4f"),
        "points.",
    )
    for i, label in enumerate(["omission", "arbitrary shared reference replacement"]):
        print(
            "Choosing separately for each comparison, one",
            label,
            "could erase",
            sum(x[1][i] or y[1][i] for x, y in both),
            "reversals.",
        )


def panels():
    old = json.loads((E / "pool-manifest.json").read_text())
    records = {x["id"]: x for x in read(V / "panels.jsonl")}
    labels = {x["panel"] for x in records.values()}
    older = {x["file"]: x for x in old if x["panel"] in labels}
    compared = table("panel-transfer.csv")
    check(len(labels) == 75 and len(records) == 3561, "Unexpected validation panels")
    models = {r["first"] for r in compared} | {"tiny"}
    check(
        len(models) == 10 and len(compared) == 252, "Missing pipelines or comparisons"
    )
    history, now = defaultdict(dict), defaultdict(dict)
    for m in sorted(models):
        for x in read(E / f"pool-{m}-out.jsonl"):
            f = x["file"]
            if f in older:
                s = x["kept"]
                check(x["audio"] == older[f]["audio"], "Earlier audio")
                history[older[f]["panel"], m][f] = s["n"], s["edits"]
        for x in read(V / "calls" / f"panels-{m}.jsonl.gz"):
            if x["run"] != "main":
                continue
            r = records[x["id"]]
            n, _, i, d, s = x["kept"]["cer"]
            check(x["pcm"] == r["pcm"], "New audio")
            now[r["panel"], m][r["id"]] = n, i + d + s
    seen = set()
    changes = Counter()
    for row in compared:
        q, m = row["panel"], row["first"]
        check(
            row["second"] == "tiny" and (q, m) not in seen and m != "tiny",
            "Panel contrast",
        )
        seen.add((q, m))
        totals = []
        for data in (history, now):
            a, b = data[q, m], data[q, "tiny"]
            check(
                a and a.keys() == b.keys() and all(a[i][0] == b[i][0] > 0 for i in a),
                "Panel pairing",
            )
            totals.append(sum(a[i][1] - b[i][1] for i in a))
        product = totals[0] * totals[1]
        check(
            int(row["edit_gap"]) == totals[-1]
            and int(row["reversed"]) == int(product < 0)
            and int(row["tie_either"]) == int(product == 0),
            "Panel classification",
        )
        changes["ties" if product == 0 else "reversed" if product < 0 else "same"] += 1
    check(
        seen == {(q, m) for q, m in now if m != "tiny"}
        and sum(map(len, now.values())) == 15540,
        "Missing panel entries",
    )
    print("Old pooled to new panels", dict(changes))
    reversals(history, now)


def sounds():
    roster = {r["id"]: r["pcm"] for r in read(V / "sounds.jsonl")}
    summaries = {
        (x["model"], x["stage"]): x
        for x in table("sounds-scores.csv")
        if x["panel"] == "all" and x["metric"] == "wer"
    }
    check(len(roster) == 70 and len(summaries) == 20, "Sound cohort or model count")
    for m in sorted({m for m, _ in summaries}):
        calls = [
            x for x in read(V / "calls" / f"sounds-{m}.jsonl.gz") if x["run"] == "main"
        ]
        check(
            len(calls) == 70 and {x["id"]: x["pcm"] for x in calls} == roster,
            "Sound pairing",
        )
        for stage in ("returned", "kept"):
            lengths = [x[stage]["wer"][1] for x in calls]
            row = summaries[m, stage]
            check(
                sum(lengths) == int(row["output"])
                and sum(k > 0 for k in lengths) == int(row["positive"]),
                "Sound totals",
            )
        if m in ("large", "turbo"):
            changed = [
                x for x in calls if x["returned"]["digest"] != x["kept"]["digest"]
            ]
            tests = [
                (ns > 0.6, lp < -1)
                for x in changed
                for ns, lp in x["confidence"]
                if ns > 0.6 or lp < -1
            ]
            check(
                len(changed) == (40 if m == "large" else 36)
                and len(tests) >= len(changed)
                and set(tests) == {(m == "large", m == "turbo")},
                "Unexpected filter mechanism",
            )
            print(
                m,
                len(changed),
                "changed strings from",
                "no-speech probability" if m == "large" else "mean log probability",
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--accounts-only",
        action="store_true",
        help="Check only the three prespecified pairs.",
    )
    parser.add_argument(
        "--intervals",
        action="store_true",
        help="Also validate all four endpoints per row. Requires NumPy.",
    )
    opt = parser.parse_args()
    accounts(opt.intervals)
    if not opt.accounts_only:
        sounds()
        panels()
    print(
        "Count-level checks passed. Audio, text and model training are outside this check."
    )
