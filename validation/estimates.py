"""Paired descriptive and account-level inference. Requires only NumPy."""

from collections import Counter
from decimal import Decimal, localcontext
from fractions import Fraction
from math import comb

import numpy as np

from stats2 import exact, holm

SEED = 31012027
DRAWS = 50_000


def effect(diffs, lengths):
    """Statistics for a paired gap in percentage points, first minus second."""
    if not diffs or len(diffs) != len(lengths) or min(lengths) <= 0:
        raise ValueError("Expected nonempty, matched, positive reference lengths")
    d = sum(diffs)
    n = sum(lengths)
    leave = [
        100 * (d - x) / (n - m) for x, m in zip(diffs, lengths, strict=True) if m < n
    ]
    return {
        "observations": len(diffs),
        "denominator": n,
        "edit_gap": d,
        "delta": 100 * d / n,
        "mean_delta": 100 * np.mean(np.array(diffs) / lengths).item(),
        "first_lower": sum(x < 0 for x in diffs),
        "tied": diffs.count(0),
        "second_lower": sum(x > 0 for x in diffs),
        "drop_min": min(leave, default=None),
        "drop_max": max(leave, default=None),
    }


def split_frequency(diffs):
    """Exact fraction of equal-size labelled partitions with opposite signs or a tie.

    The reference denominators are positive. Only the edit differences determine
    the sign. counts[j][s] counts the j-element subsets summing to s. Each
    different recording is a distinct unit, including when its edit gap is zero.
    """
    n = len(diffs)
    if not n or n % 2:
        raise ValueError("Splits must be balanced")
    half = n // 2
    counts = [Counter() for _ in range(half + 1)]
    counts[0][0] = 1
    for i, x in enumerate(diffs):
        for j in range(min(half, i + 1), max(0, half - n + i), -1):
            for s, choices in counts[j - 1].items():
                counts[j][s + x] += choices
    total, d = comb(n, half), sum(diffs)
    ways = counts[half]
    if sum(ways.values()) != total or any(k != ways[d - s] for s, k in ways.items()):
        raise ArithmeticError("Bad split distribution")
    opposite = sum(k for s, k in ways.items() if s * (d - s) < 0)
    ties = sum(k for s, k in ways.items() if s * (d - s) == 0)
    return opposite, ties, total


def gap_range(choices):
    """Sharp bounds for the paired percentage gap under alternative references.

    Each row contains possible (edit difference, shared reference length) tuples.
    The analyst chooses ONE reference per clip, common to both recognizers.
    For any candidate ratio r, maximizing the sum of d-r*n decomposes by row.
    Start from one feasible ratio. Each nonzero step strictly improves it.
    All denominators are positive and the feasible set is finite. Use integers
    and rational arithmetic so a tie at zero cannot be rounded into a reversal.
    """
    if not choices or any(
        not options or min(n for d, n in options) <= 0 for options in choices
    ):
        raise ValueError("Reference alternatives require positive lengths")

    def bound(fn):
        ratio = Fraction(sum(a[0][0] for a in choices), sum(a[0][1] for a in choices))
        while True:
            chosen = [
                fn(row, key=lambda x: x[0] * ratio.denominator - x[1] * ratio.numerator)
                for row in choices
            ]
            updated = Fraction(sum(d for d, _ in chosen), sum(n for _, n in chosen))
            if updated == ratio:
                return float(100 * ratio)
            ratio = updated

    return bound(min), bound(max)


def boot(d, n, draws=DRAWS, seed=SEED):
    """Draw whole paired accounts, preserving the pooled denominator."""
    if not d or len(d) != len(n) or min(n) <= 0:
        raise ValueError("Invalid bootstrap inputs")
    diff, units = np.asarray(d, dtype=np.int64), np.asarray(n, dtype=np.int64)
    rng = np.random.default_rng(seed)
    gaps = np.empty(draws)
    for start in range(0, draws, 256):
        stop = min(draws, start + 256)
        ids = rng.integers(0, len(d), size=(stop - start, len(d)))
        gaps[start:stop] = 100 * diff[ids].sum(axis=1) / units[ids].sum(axis=1)
    lo, hi, flo, fhi = np.quantile(gaps, [0.025, 0.975, 0.05 / 6, 1 - 0.05 / 6])
    return {
        "lo": float(lo),
        "hi": float(hi),
        "family_lo": float(flo),
        "family_hi": float(fhi),
    }


def flip(diffs):
    """Exact two-sided tail. Preserve integer counts even below float precision."""
    v = [abs(x) for x in diffs if x]
    if not v:
        return (1, 1)
    denom = 2 ** len(v)
    # Subset sums of magnitudes between 0 and this bound form one tail.
    limit = (sum(v) - abs(sum(diffs))) // 2
    a = [0] * (limit + 1)
    a[0] = 1
    upto = 0
    for x in sorted(v, reverse=True):
        if x <= limit:
            upto = min(limit, upto + x)
            for k in range(upto, x - 1, -1):
                a[k] += a[k - x]
    return min(denom, 2 * sum(a)), denom


def prob(x):
    with localcontext() as ctx:
        ctx.prec = 12
        return str(Decimal(x.numerator) / Decimal(x.denominator))


def tests(samples):
    """Form the three-test family before adjustment. Keep adjusted p as decimals."""
    if len(samples) != 3:
        raise ValueError("The validation family has three fixed contrasts")
    results, p = [], []
    for desc, d, n in samples:
        num, den = flip(d)
        raw = Fraction(num, den)
        p.append(raw)
        check, _, nz = exact(d)
        if check != float(raw) or nz != sum(bool(x) for x in d):
            raise ArithmeticError("Independent sign count mismatch")
        results.append(
            {
                **desc,
                **effect(d, n),
                **boot(d, n),
                "nonzero": nz,
                "tail": str(num),
                "assignments": str(den),
                "p": prob(raw),
                "floor": prob(Fraction(min(2, den), den)),
            }
        )
    high = Fraction(0, 1)
    verify = holm([float(x) for x in p])
    for rank, i in enumerate(sorted(range(3), key=p.__getitem__)):
        high = min(Fraction(1, 1), max(high, (3 - rank) * p[i]))
        if not np.isclose(float(high), verify[i], rtol=1e-12, atol=0):
            raise ArithmeticError("Holm mismatch")
        results[i]["holm"] = prob(high)
        results[i]["reject"] = int(high <= Fraction(1, 20))
    return results
