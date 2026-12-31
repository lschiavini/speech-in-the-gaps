"""Descriptive within-panel scoring and observed replay sensitivity. See CHOICES.md."""

from fractions import Fraction

from checks import WHISPER

from .tables import errors, groups, read_csv, require, write_csv


def classify(a, b):
    if a == 0 or b == 0:
        return "tie"
    return "reverse" if (a < 0) != (b < 0) else "same"


def gap(a, b, unit="pooled"):
    """Return an exact gap in points. Never take signs from rounded scores."""
    if not a or len(a) != len(b) or unit not in {"pooled", "equal"}:
        raise ValueError("Expected matched nonempty inputs and a known weighting")
    n = [x[0] for x in a]
    require(n == [x[0] for x in b] and min(n) > 0, "Incorrect reference lengths")
    d = [errors(x) - errors(y) for x, y in zip(a, b, strict=True)]
    if unit == "pooled":
        return Fraction(100 * sum(d), sum(n))
    return sum(Fraction(100 * e, k) for e, k in zip(d, n, strict=True)) / len(d)


def alternate(panel, first, second, files, data):
    def measure(metric="cer", stage="kept", unit="pooled"):
        return gap(
            *[[data[m][f][stage][metric] for f in files] for m in (first, second)],
            unit=unit,
        )

    base = measure()
    variants = {"equal": measure(unit="equal"), "grapheme": measure("grapheme")}
    if "field" in data[first][files[0]]["kept"]:
        variants["field"] = measure("field")
    if {first, second} & WHISPER:
        variants["returned"] = measure(stage="returned")
    if panel == "it":
        variants["money"] = measure("money")
    if panel == "sr":
        variants["latin"] = measure("latin")
    for key, value in variants.items():
        yield {
            "panel": panel,
            "first": first,
            "second": second,
            "clips": len(files),
            "choice": key,
            "original_fraction": str(base),
            "alternative_fraction": str(value),
            "original": float(base),
            "alternative": float(value),
            "direction": classify(base, value),
        }


def reachable(options):
    """All possible sums when each file uses one observed edit difference."""
    if not options or not all(options):
        raise ValueError("At least one choice required for each recording")
    fixed = sum(next(iter(x)) for x in options if len(x) == 1)
    values = {fixed}
    for x in options:
        if len(x) > 1:
            values = {a + b for a in x for b in values}
    require(
        min(values) == sum(map(min, options)) and max(values) == sum(map(max, options)),
        "Impossible replay range",
    )
    return values


def replay(panel, first, second, metric, files, data, diag):
    observed = units = repeated = 0
    options = []
    for f in files:
        n = data[first][f]["kept"][metric][0]
        require(n > 0, "Empty reference in replay")
        units += n
        calls = []
        repeated_here = False
        for m in (first, second):
            entries = [data[m][f]]
            for run in ("reverse", "stream"):
                if (run, f) in diag[m]:
                    entries.append(diag[m][run, f])
            require(len(entries) in (1, 3), "Incomplete replay set")
            require(
                all(x["kept"][metric][0] == n and x["id"] == f for x in entries),
                "Unmatched replay",
            )
            repeated_here |= len(entries) > 1
            calls.append([errors(x["kept"][metric]) for x in entries])
        repeated += repeated_here
        a, b = calls
        observed += a[0] - b[0]
        options.append({x - y for x in a for y in b})
    values = reachable(options)
    require(observed in values, "Missing primary result")
    return {
        "panel": panel,
        "first": first,
        "second": second,
        "metric": metric,
        "clips": len(files),
        "with_diagnostics": repeated,
        "distinct_choices": sum(len(x) > 1 for x in options),
        "units": units,
        "observed": observed,
        "min": min(values),
        "max": max(values),
        "reachable": len(values),
        "tie_possible": int(0 in values),
        "opposite_possible": int(any(v * observed < 0 for v in values)),
    }


def calculate(arm, data, diag, roster, out):
    if arm not in ("accounts", "panels"):
        raise ValueError("Expected speech inputs")
    by = groups(roster.values(), "panel")
    name = "panel-transfer" if arm == "panels" else "account-tests"
    replay_rows = []
    sensitivity = []
    for pair in read_csv(out / (name + ".csv")):
        q, a, b, metric = (pair[k] for k in ("panel", "first", "second", "metric"))
        files = [r["id"] for r in by[q]]
        row = replay(q, a, b, metric, files, data, diag)
        require(
            row["units"] == int(pair["denominator"])
            and row["observed"] == int(pair["edit_gap"]),
            "Replay baseline changed",
        )
        replay_rows.append(row)
        if arm == "panels":
            require(b == "tiny" and metric == "cer", "Unexpected panel pair")
            for x in alternate(q, a, b, files, data):
                require(
                    Fraction(x["original_fraction"])
                    == Fraction(100 * row["observed"], row["units"]),
                    "Mismatched panel gap",
                )
                expected = {
                    "field": "other_field",
                    "returned": "returned_delta",
                    "equal": "mean_delta",
                }.get(x["choice"])
                if expected:
                    require(
                        abs(float(pair[expected]) - x["alternative"]) < 1e-9,
                        "Inconsistent alternative",
                    )
                sensitivity.append(x)
    require(len(replay_rows) == (252 if arm == "panels" else 3), "Lost pairs")
    write_csv(out / (arm + "-replay-bounds.csv"), replay_rows)
    if sensitivity:
        write_csv(out / "panels-choices.csv", sensitivity)
