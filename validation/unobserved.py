"""Descriptive bounds for hidden speech labels and unknown account groupings."""

import argparse
from itertools import accumulate
from math import sqrt

from checks import NAMES

from .results import PRIMARY
from .tables import BASE, OUT, errors, groups, json_lines, keyed, require, write_csv


def extrema(values):
    """Tight mean bounds on a common subset of size at least n-k, for all k."""
    if not values:
        raise ValueError("Expected a nonempty group")
    order = sorted(values)
    lo = list(accumulate(order))
    hi = list(accumulate(reversed(order)))
    for i in range(len(values) - 1, -1, -1):
        yield len(values) - 1 - i, i + 1, lo[i], hi[i]


def max_energy(values, cap):
    """Maximize sum of squared cluster totals, with at most cap items per cluster."""
    if type(cap) is not int or cap < 1 or not values:
        raise ValueError("Expected positive cap and nonempty residuals")
    result = 0
    for sign in (-1, 1):
        seq = sorted([sign * x for x in values if sign * x > 0], reverse=True)
        result += sum(sum(seq[i : i + cap]) ** 2 for i in range(0, len(seq), cap))
    baseline = sum(x * x for x in values)
    require(baseline <= result <= cap * baseline, "Invalid clustering bound")
    return result


def scale_curve(d, n):
    if len(d) != len(n) or not n or min(n) < 1:
        raise ValueError("Need aligned pairs with positive lengths")
    total, delta = sum(n), sum(d)
    # Work in whole units multiplied by the reference denominator.
    u = [di * total - delta * ni for di, ni in zip(d, n, strict=True)]
    require(sum(u) == 0, "Residual sum changed")
    base = max_energy(u, 1)
    sizes = sorted({min(len(u), 2**i) for i in range(7)} | {len(u)})
    prior = base
    for cap in sizes:
        val = max_energy(u, cap)
        require(val >= prior, "Nonmonotone cluster sensitivity")
        prior = val
        yield {
            "accounts": len(n),
            "max_ids": cap,
            "units": total,
            "gap_edits": delta,
            "singleton_scale": 100 * sqrt(base) / total**2,
            "maximum_scale": 100 * sqrt(val) / total**2,
            "max_factor": sqrt(val / base) if base else "",
        }


def main_calls(root, arm, model):
    return keyed(
        (
            x
            for x in json_lines(root / "calls" / f"{arm}-{model}.jsonl.gz")
            if x["run"] == "main"
        ),
        "id",
    )


def sounds(raw=BASE, out=OUT):
    roster = list(json_lines(raw / "sounds.jsonl"))
    sets = groups(roster, "panel")
    sets["all"] = roster
    report = []
    for model in NAMES:
        calls = main_calls(raw, "sounds", model)
        require(
            calls.keys() == {x["id"] for x in roster}, "Control labels out of order"
        )
        for name, subset in sets.items():
            views = [
                [calls[r["id"]][stage]["wer"][1] for r in subset]
                for stage in ("returned", "kept")
            ]
            for measure in ("emission", "words"):
                a, b = views
                if measure == "emission":
                    a, b = ([int(x > 0) for x in v] for v in (a, b))
                for fn, values in (
                    ("returned", a),
                    ("kept", b),
                    ("reduction", [x - y for x, y in zip(a, b, strict=True)]),
                ):
                    for k, m, lo, hi in extrema(values):
                        report.append(
                            {
                                "model": model,
                                "panel": name,
                                "quantity": measure,
                                "view": fn,
                                "total": len(values),
                                "max_with_speech": k,
                                "at_least_without": m,
                                "low_numerator": lo,
                                "high_numerator": hi,
                                "min_mean": lo / m,
                                "max_mean": hi / m,
                            }
                        )
    write_csv(out / "control-bounds.csv", report)
    print("Verified", len(report), "conditional bounds on emission and word counts.")


def accounts(raw=BASE, out=OUT):
    samples = groups(json_lines(raw / "accounts.jsonl"), "panel")
    rows = []
    for q, m, r, metric in PRIMARY:
        a, b = (main_calls(raw, "accounts", model) for model in (m, r))
        d, n = [], []
        for record in samples[q]:
            x, y = (view[record["id"]]["kept"][metric] for view in (a, b))
            require(x[0] == y[0], "Different account denominators")
            d.append(errors(x) - errors(y))
            n.append(x[0])
        for row in scale_curve(d, n):
            rows.append({"panel": q, "first": m, "second": r, "metric": metric, **row})
    write_csv(out / "account-groups.csv", rows)
    print("Verified", len(rows), "upper bounds on grouped residual scales.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("study", choices=["sounds", "accounts"])
    p.add_argument("--local", action="store_true")
    opt = p.parse_args()
    (sounds if opt.study == "sounds" else accounts)(OUT if opt.local else BASE)
