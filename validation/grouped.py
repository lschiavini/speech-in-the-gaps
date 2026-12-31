"""Descriptive bounds on extreme signed totals for unobserved account groups.

See UNOBSERVED.md. No new model calls, significance decisions or label matching.
"""

import argparse
from collections import defaultdict
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal, localcontext
from fractions import Fraction

from .results import PRIMARY
from .tables import (
    BASE,
    OUT,
    errors,
    groups,
    json_lines,
    keyed,
    read_csv,
    require,
    write_csv,
)
from .unobserved import main_calls, max_energy


def blocks(d, cap):
    """Same-sign blocks, largest magnitudes first. Omit irrelevant zeros."""
    if not d or type(cap) is not int or cap < 1 or not all(type(x) is int for x in d):
        raise ValueError("Expected integer edit differences and a positive cap")
    a = []
    for sign in (-1, 1):
        side = sorted((x for x in d if x * sign > 0), key=abs, reverse=True)
        a.extend(sum(side[i : i + cap]) for i in range(0, len(side), cap))
    require(
        sum(a) == sum(d) and sum(x * x for x in a) == max_energy(d, cap), "Bad grouping"
    )
    return a


def magnitudes(totals):
    """One fair sign per nonzero block. Counts of absolute sums, folded at zero."""
    ways = {0: 1}
    for value in sorted(abs(x) for x in totals if x):
        new = defaultdict(int)
        for t, n in ways.items():
            new[t + value] += n
            new[abs(t - value)] += n
        ways = dict(new)
    count = 1 << sum(x != 0 for x in totals)
    require(sum(ways.values()) == count, "Lost assignments")
    require(
        sum(t * t * n for t, n in ways.items()) == count * sum(x * x for x in totals),
        "Signed second moment mismatch",
    )
    return ways


def hinge(ways, threshold):
    """Return a feasible tail fraction, uniform convex upper bound and minimizing q."""
    if type(threshold) is not int or threshold < 0 or threshold not in ways:
        raise ValueError("The observed total must be in the distribution")
    total = sum(ways.values())
    if threshold == 0:
        return Fraction(1), Fraction(1), None
    k = sum(n for t, n in ways.items() if t >= threshold)
    s = sum(t * n for t, n in ways.items() if t >= threshold)
    observed = Fraction(k, total)
    best, arg = Fraction(1), None
    # Suffices to inspect knots below threshold and zero. At each q, k counts
    # magnitudes strictly greater than q, s is their weighted sum.
    for q in sorted({0} | {t for t in ways if t < threshold}, reverse=True):
        value = Fraction(s - q * k, total * (threshold - q))
        if value < best:
            best, arg = value, q
        k += ways.get(q, 0)
        s += q * ways.get(q, 0)
    require(k == total and 0 <= observed <= best <= 1, "Bad positive-part bound")
    return observed, best, arg


def bounds(d):
    """Bounds on the maximum across partitions, not a range for each partition."""
    low, witness, prev_upper = Fraction(0), 0, Fraction(0)
    for cap in sorted({min(len(d), 1 << k) for k in range(7)} | {len(d)}):
        a = blocks(d, cap)
        feasible, convex, q = hinge(magnitudes(a), abs(sum(d)))
        if feasible > low:
            low, witness = feasible, cap
        # A cap of one permits only singletons. Use the exact upper endpoint.
        high = feasible if cap == 1 else convex
        require(low <= high and prev_upper <= high, "Nonmonotone grouping bound")
        if cap == len(d):
            require(
                low == high == 1, "Unrestricted grouping must allow all assignments"
            )
        prev_upper = high
        yield cap, len(a), feasible, q, convex, witness, low, high


def decimal(x, mode):
    with localcontext() as ctx:
        ctx.prec = 12
        ctx.rounding = mode
        return str(Decimal(x.numerator) / Decimal(x.denominator))


def build(raw=BASE, out=OUT, tests=None):
    reference = keyed(read_csv((tests or raw) / "account-tests.csv"), "panel")
    samples = groups(json_lines(raw / "accounts.jsonl"), "panel")
    rows = []
    for panel, m, r, metric in PRIMARY:
        baseline = reference[panel]
        require(
            (
                baseline["first"],
                baseline["second"],
                baseline["metric"],
                baseline["stage"],
            )
            == (m, r, metric, "kept"),
            "Changed pair",
        )
        a, b = (main_calls(raw, "accounts", model) for model in (m, r))
        d = []
        for rec in samples[panel]:
            x, y = (view[rec["id"]]["kept"][metric] for view in (a, b))
            require(x[0] == y[0], "Different reference lengths")
            d.append(errors(x) - errors(y))
        require(
            sum(d) == int(baseline["edit_gap"])
            and len(d) == int(baseline["observations"]),
            "Gap or number of accounts changed",
        )
        for cap, k, feasible, q, convex, witness, lo, hi in bounds(d):
            if cap == 1:
                require(
                    lo
                    == hi
                    == Fraction(int(baseline["tail"]), int(baseline["assignments"])),
                    "Singleton tail disagrees with original signed test",
                )
            rows.append(
                {
                    "panel": panel,
                    "first": m,
                    "second": r,
                    "metric": metric,
                    "max_ids": cap,
                    "abs_total": abs(sum(d)),
                    "nonzero_blocks": k,
                    "block_fraction": str(feasible),
                    "q": q,
                    "convex_bound": str(convex),
                    "witness_cap": witness,
                    "lower_fraction": str(lo),
                    "upper_fraction": str(hi),
                    "lower": decimal(lo, ROUND_FLOOR),
                    "upper": decimal(hi, ROUND_CEILING),
                }
            )
    write_csv(out / "account-swap-bounds.csv", rows)
    print("Verified", len(rows), "bounds on grouped sign assignments.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", action="store_true")
    args = parser.parse_args()
    build(OUT if args.local else BASE)
