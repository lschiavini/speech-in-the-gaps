"""Exact preference regions over mixtures of three English speech sources."""

from fractions import Fraction as F
from itertools import pairwise

from checks import NAMES

from .tables import errors, groups, require, save_json, write_csv

SOURCES = ("en", "cv", "ted")
SIMPLEX = [tuple(F(i == j) for i in range(3)) for j in range(3)]


def inner(a, b):
    return sum(x * y for x, y in zip(a, b, strict=True))


def intersect(poly, normal):
    """Clip an ordered polygon to inner(weights, normal) <= 0, retaining ties."""
    pts = []
    for a, b in pairwise(poly + poly[:1]):
        f, g = inner(a, normal), inner(b, normal)
        if f <= 0:
            pts.append(a)
        if f * g < 0:
            t = f / (f - g)
            pts.append(tuple(x + t * (y - x) for x, y in zip(a, b, strict=True)))
    return list(dict.fromkeys(pts))


def region(rates, model):
    poly = SIMPLEX.copy()
    for other in rates.values():
        normal = tuple(a - b for a, b in zip(rates[model], other, strict=True))
        poly = intersect(poly, normal)
    # Twice the planar area in the first two weights, hence fraction of the simplex.
    fraction = abs(
        sum((p[0] * q[1] - p[1] * q[0] for p, q in pairwise(poly + poly[:1])), F())
    )
    for p in poly:
        require(
            min(p) >= 0
            and sum(p) == 1
            and all(inner(p, rates[model]) <= inner(p, v) for v in rates.values()),
            "Infeasible minimizing mixture",
        )
    return poly, fraction


def mixtures(data, out):
    records = [x for x in data if x["source"] in SOURCES and x["arm"] == "kept"]
    by = groups(records, "phase", "model", "source")
    tables, vertices = [], {}
    for phase in ("discovery", "followup"):
        for field in ("legacy", "lexical"):

            def score(m, q, phase=phase, field=field):
                rows = by[phase, m, q]
                return (
                    sum(errors(x[field]) for x in rows),
                    sum(x[field][0] for x in rows),
                )

            counts = {m: [score(m, q) for q in SOURCES] for m in NAMES}
            ns = [n for e, n in counts[NAMES[0]]]
            require(
                all([n for _, n in z] == ns for z in counts.values()),
                "Unpaired source denominators",
            )
            rates = {m: [F(e, n) for e, n in vec] for m, vec in counts.items()}
            weights = [F(n, sum(ns)) for n in ns]
            area = {}
            for m in NAMES:
                poly, area[m] = region(rates, m)
                vertices[phase + "-" + field + "-" + m] = [
                    list(map(str, p)) for p in poly
                ]
                row = {
                    "phase": phase,
                    "policy": field,
                    "model": m,
                    "can_minimize": int(bool(poly)),
                    "area": float(area[m]),
                    "equal": float(100 * sum(rates[m]) / 3),
                    "pooled_shared": float(100 * inner(weights, rates[m])),
                }
                for q, (e, n) in zip(SOURCES, counts[m], strict=True):
                    row[q + "_edits"], row[q + "_words"] = e, n
                tables.append(row)
            # Distinct rate vectors can tie only on sets of zero area.
            distinct = {tuple(v): area[m] for m, v in rates.items()}
            require(
                sum(distinct.values()) == 1,
                "The regions do not cover the entire simplex",
            )
    write_csv(out / "source-mixtures.csv", tables)
    save_json(out / "source-vertices.json", vertices)
