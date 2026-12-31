"""How many comparisons can one common file change? See SHARED.md.

Compute a necessary interval for each rival, then compare the largest overlap
with a feasible common reference. No private text or third-party dependencies.
"""

import argparse
from collections import defaultdict
from fractions import Fraction
from statistics import median

from .tables import BASE, OUT, errors, json_lines, read_csv, require, write_csv

NAME = "shared-reference.csv"
CASES = ("pooled", "primary-reserve", "pooled-new")


def interval(total, error, tiny, separation):
    """Necessary integer interval for y on one common reference, or None."""
    require(
        all(type(x) is int for x in (total, error, tiny, separation)),
        "Integer counts required",
    )
    require(
        total and min(error, tiny, separation) >= 0,
        "Need a strict lead and valid distances",
    )
    require(
        abs(error - tiny) <= separation <= error + tiny, "Triangle inequality violated"
    )
    rest = total - (error - tiny)
    s = 1 if total > 0 else -1
    if s * rest > separation:
        return None
    lo, hi = -tiny, tiny
    if total > 0:
        hi = min(hi, error - rest)
    else:
        lo = max(lo, -error - rest)
    require(lo <= hi, "One affected pair must have a feasible endpoint")
    return lo, hi


def overlap(intervals):
    """Start coordinates suffice for maximum depth of finite, closed intervals."""
    return max(
        (sum(a <= x <= b for a, b in intervals) for x, _ in intervals), default=0
    )


def joint(rows):
    """Each item is total gap, original rival edits, Tiny edits and output distance."""
    require(
        bool(rows) and len({x[2] for x in rows.values()}) == 1,
        "Need one file shared by all rivals",
    )
    omissions = set()
    candidates = {}
    reached = set()
    for pair, (total, e, t, c) in rows.items():
        necessary = interval(total, e, t, c)
        rest = total - e + t
        if rest * total <= 0:
            omissions.add(pair)
        if necessary is not None:
            candidates[pair] = necessary
        # Taking the observed Tiny string as replacement sets every new gap to c.
        if (rest + c) * total <= 0:
            reached.add(pair)
            require(
                necessary is not None and necessary[0] <= t <= necessary[1],
                "Witness outside bound",
            )
    upper = overlap(list(candidates.values()))
    require(
        omissions.issubset(candidates) and len(reached) <= upper, "Invalid envelope"
    )
    return omissions, set(candidates), upper, reached


def observations(raw):
    """Populate both pools and the two original halves from the released counts."""
    records = defaultdict(dict)
    for r in json_lines(raw / "recount-panels.jsonl.gz"):
        if r["phase"] in ("primary", "reserve"):
            key = r["panel"], r["file"]
            records[key][r["model"]] = (r["phase"], r["cer"], r["digest"])
    roster = {v["id"]: v["panel"] for v in json_lines(raw / "panels.jsonl")}
    models = {v["first"] for v in read_csv(raw / "panel-transfer.csv")} | {"tiny"}
    for m in sorted(models):
        for r in json_lines(raw / "calls" / ("panels-" + m + ".jsonl.gz")):
            if r["run"] == "main":
                key = roster[r["id"]], r["id"]
                records[key][m] = ("panels", r["kept"]["cer"], r["kept"]["digest"])
    datasets = defaultdict(lambda: defaultdict(dict))
    for wave in ("history", "panels"):
        for scope, q, m, baseline, metric, f, h, k, c in json_lines(
            raw / ("separation-" + wave + ".jsonl.gz")
        ):
            if scope == "english":
                continue
            require(
                scope == wave and baseline == "tiny" and metric == "cer",
                "Unexpected contrast",
            )
            phase, x, digest = records[q, f][m]
            other, y, pivot = records[q, f]["tiny"]
            require(
                phase == other and (digest, pivot) == (h, k) and x[0] == y[0] > 0,
                "Misaligned calls",
            )
            require(
                phase == wave if wave == "panels" else phase in ("primary", "reserve"),
                "Bad split",
            )
            for target in {wave, phase}:
                items = datasets[target][q, m]
                require(f not in items, "Duplicated public ID")
                items[f] = (errors(x), errors(y), c, x[0])
    require(
        set(datasets) == {"history", "panels", "primary", "reserve"},
        "Missing comparison set",
    )
    require(
        all(
            len(v) == 252 and v.keys() == datasets["history"].keys()
            for v in datasets.values()
        ),
        "Expected the same 252 pairs in each pool",
    )
    return datasets


def summary(data, name, first, second=None):
    def effect(files):
        return sum(e - t for e, t, _, _ in files.values()), sum(
            n for *_, n in files.values()
        )

    by_file = defaultdict(dict)
    magnitudes = []
    included = set()
    for pair, rows in data[first].items():
        d, n = effect(rows)
        if not d:
            continue
        selected = [(rows, d)]
        if second:
            other = data[second][pair]
            a, b = effect(other)
            if a * d >= 0:
                continue
            selected.append((other, a))
            magnitudes.append(min(Fraction(abs(d) * 100, n), Fraction(abs(a) * 100, b)))
        included.add(pair)
        for files, total in selected:
            require(len(files) > 1, "A reference must remain")
            for file, (e, t, c, _) in files.items():
                require(pair not in by_file[file], "File occurs in both samples")
                by_file[file][pair] = (total, e, t, c)
    require(bool(included), "No strict comparisons to evaluate")
    report = {f: joint(rows) for f, rows in sorted(by_file.items())}

    def covered(index):
        return len(set().union(*(x[index] for x in report.values())))

    omit = max(report, key=lambda f: len(report[f][0]))
    replace = max(report, key=lambda f: len(report[f][3]))
    lo = len(report[replace][3])
    hi = max(x[2] for x in report.values())
    require(lo <= hi, "Impossible aggregate interval")
    mid = median(magnitudes) if magnitudes else None
    return {
        "scope": name,
        "pairs": len(included),
        "panels": len({q for q, _ in included}),
        "median_smaller_abs_points": str(mid) if mid is not None else "",
        "separate_omission": covered(0),
        "separate_replacement": covered(1),
        "common_omission": len(report[omit][0]),
        "omit_file": omit,
        "most_individually_possible_on_one_file": max(
            len(x[1]) for x in report.values()
        ),
        "common_lower": lo,
        "common_upper": hi,
        "replace_file": replace,
        "affected_at_witness": "|".join(sorted(m for _, m in report[replace][3])),
    }


def build(raw=BASE, out=OUT):
    data = observations(raw)
    result = [
        summary(data, CASES[0], "history"),
        summary(data, CASES[1], "primary", "reserve"),
        summary(data, CASES[2], "history", "panels"),
    ]
    write_csv(out / NAME, result)
    for row in result:
        print(
            row["scope"],
            row["pairs"],
            "pairs. One omission:",
            row["common_omission"],
            "One shared reference, bounds:",
            row["common_lower"],
            row["common_upper"],
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", action="store_true")
    options = parser.parse_args()
    build(OUT if options.local else BASE)
