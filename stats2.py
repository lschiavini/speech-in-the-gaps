"""Small-sample paired inference. Differences are rival minus TinyASR."""

from collections import defaultdict
import numpy as np


def exact(diffs):
    """Two-sided sign randomization with ties in the tail, ignoring zero differences."""
    values = [int(x) for x in diffs if x]
    if not values:
        return 1.0, 1.0, 0
    # The paired total reference length is unchanged by any swap. Integer
    # subset sums characterize all 2**n signs without floating point ties.
    cutoff = (sum(map(abs, values)) - abs(sum(values))) // 2
    ways = [0] * (cutoff + 1)
    ways[0] = 1
    for x in map(abs, values):
        for j in range(cutoff, x - 1, -1):
            ways[j] += ways[j - x]
    n = len(values)
    return min(1.0, 2 * sum(ways) / 2**n), 2 / 2**n, n


def holm(p):
    """Holm step-down adjusted p-values, in original order."""
    a = np.array(p, dtype=float)
    if not np.all((a >= 0) & (a <= 1)):
        raise ValueError("invalid probability")
    idx = np.argsort(a)
    out = np.empty_like(a)
    out[idx] = np.minimum(1, np.maximum.accumulate(a[idx] * np.arange(len(a), 0, -1)))
    return out.tolist()


def paired(diffs, denom, blocks=None, draws=10000):
    if len(diffs) != len(denom) or not diffs or min(denom) <= 0:
        raise ValueError("invalid pair")
    cluster = defaultdict(lambda: [0, 0])
    for i, (d, n) in enumerate(zip(diffs, denom, strict=True)):
        b = i if blocks is None else blocks[i]
        cluster[b][0] += int(d)
        cluster[b][1] += int(n)
    data = np.array(list(cluster.values()), dtype=np.int64)
    p, floor, nz = exact(data[:, 0])
    rng = np.random.default_rng(1729)
    # Resample paired files or entire paired speaker blocks, then pool edits.
    sample = data[rng.integers(0, len(data), size=(draws, len(data)))].sum(axis=1)
    lo, hi = np.quantile(100 * sample[:, 0] / sample[:, 1], [0.025, 0.975])
    delete = [
        100 * (sum(diffs) - d) / (sum(denom) - n)
        for d, n in zip(diffs, denom)
        if n < sum(denom)
    ]
    return dict(
        delta=round(100 * sum(diffs) / sum(denom), 4),
        lo=round(float(lo), 4),
        hi=round(float(hi), 4),
        units=len(data),
        nonzero=nz,
        p=p,
        p_min=floor,
        drop_min=round(min(delete), 4) if delete else None,
        drop_max=round(max(delete), 4) if delete else None,
    )
