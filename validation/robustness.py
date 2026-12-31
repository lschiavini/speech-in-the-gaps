"""Deterministic sensitivity of fixed pooled orderings to reference changes.

The point estimates use shared denominators. All guarantees concern only their
signs, never a p-value or the truth of any particular alternative transcript.
"""

import argparse
from collections import defaultdict
from math import sqrt

from checks import NAMES

from .results import PRIMARY
from .tables import BASE, OUT, errors, json_lines, keyed, read_csv, require, write_csv


def minimum_changes(margin, amounts, *, strict=False, leave_one=False):
    """Min number needed for a nonpositive (or strictly negative) signed margin."""
    if margin < 0 or any(x < 0 for x in amounts):
        raise ValueError("Expected unsigned magnitudes")
    # For integers, making something negative means reaching at most -1.
    target = margin + int(strict)
    if not target:
        return 0
    for i, a in enumerate(sorted(amounts, reverse=True), 1):
        target -= a
        if target <= 0 and (not leave_one or i < len(amounts)):
            return i
    return None


def robustness(d, c):
    """Sharp loss in signed margin for up to k arbitrary shared replacements."""
    require(bool(d) and len(d) == len(c), "No paired distances")
    require(
        all(type(ci) is int and ci >= abs(di) for di, ci in zip(d, c, strict=True)),
        "Triangle inequality violated",
    )
    gap = sum(d)
    s = 1 if gap >= 0 else -1
    reductions = [ci + s * di for di, ci in zip(d, c, strict=True)]
    erase = minimum_changes(abs(gap), reductions)
    return {
        "n": len(d),
        "gap": gap,
        "between_outputs": sum(c),
        "max_single_impact": max(reductions) if gap else None,
        "margin_after_one": abs(gap) - max(reductions) if gap else None,
        "edits_needed_at_least": (abs(gap) + 1) // 2,
        "replace_erase": erase,
        "replace_reverse": minimum_changes(abs(gap), reductions, strict=True)
        if gap
        else None,
        "remove_erase": minimum_changes(
            abs(gap), [max(0, s * x) for x in d], leave_one=True
        ),
        "remove_reverse": minimum_changes(
            abs(gap), [max(0, s * x) for x in d], strict=True, leave_one=True
        )
        if gap
        else None,
    }


def linearization(d, lengths, batches):
    """Delta-method check for the ratio of account totals. No extra hypothesis tests."""
    total = sum(lengths)
    n = len(d)
    require(
        n > 1 and min(lengths) > 0 and len(set(batches)) > 1,
        "Need at least two batches",
    )
    dtotal = sum(d)
    # Integer arithmetic until final division to handle a constant zero residual.
    square = [
        (v * total - dtotal * length) ** 2 for v, length in zip(d, lengths, strict=True)
    ]
    energy = sum(square)
    batch = defaultdict(lambda: [0, 0])
    for i, x, y in zip(batches, d, lengths, strict=True):
        batch[i][0] += x
        batch[i][1] += y
    drop = [100 * (dtotal - x) / (total - y) for x, y in batch.values()]
    return {
        "se": 100 * sqrt(n * energy / (n - 1)) / total**2,
        "max_variance_share": max(square) / energy if energy else 0.0,
        "batches": len(drop),
        "drop_batch_lo": min(drop),
        "drop_batch_hi": max(drop),
    }


def pairs(arm, raw=BASE, old=BASE.parent):
    """Generate the complete expected set independently of private transcripts."""
    if arm == "history":
        panels = [
            x
            for x in json_lines(raw / "recount-panels.jsonl.gz")
            if x["phase"] in ("primary", "reserve")
        ]
        english = [
            x
            for x in json_lines(raw / "recount-english.jsonl.gz")
            if x["phase"] == "followup"
            and x["arm"] == "kept"
            and x["source"] in ("en", "cv", "ted")
        ]
        rows = panels
        en = keyed(english, "model", "file")
        files = sorted(f for m, f in en if m == "turbo")
        for metric in ("legacy", "lexical"):
            for m in ("large", "v3"):
                for f in files:
                    yield (
                        ("english", "en", "turbo", m, metric, f),
                        en["turbo", f],
                        en[m, f],
                        None,
                    )
        entries = {(x["model"], x["file"]): (x, x["phase"]) for x in rows}
        qs = {x["file"]: x["panel"] for x in rows}
    else:
        qs = {x["id"]: x["panel"] for x in json_lines(raw / (arm + ".jsonl"))}
        entries = {}
        for model in NAMES:
            for x in json_lines(raw / "calls" / (arm + "-" + model + ".jsonl.gz")):
                if x["run"] == "main":
                    entries[model, x["id"]] = x["kept"], x["batch"]
    tests = (
        PRIMARY
        if arm == "accounts"
        else [
            (x["panel"], x["rival"], "tiny", "cer")
            for x in read_csv(old / "contrasts.csv")
            if x["scope"] == "expanded"
        ]
    )
    for q, m, r, metric in tests:
        for f in sorted(f for f, p in qs.items() if p == q):
            left, block = entries[m, f]
            right, other = entries[r, f]
            if arm == "history":
                require(block == other, "Mismatched historical split")
            if arm == "accounts":
                require(block == other, "Unpaired account batches")
            # The account pairs have identical eligibility and batch boundaries.
            yield (arm, q, m, r, metric, f), left, right, block


def build(arm, raw=BASE, out=OUT):
    ds = defaultdict(list)
    stream = json_lines(raw / ("separation-" + arm + ".jsonl.gz"))
    for record, (key, a, b, block) in zip(stream, pairs(arm, raw), strict=True):
        *prefix, _f = key
        metric = prefix[-1]
        require(
            len(record) == 9
            and record[:6] == list(key)
            and record[6:8] == [a["digest"], b["digest"]],
            "Distance records not aligned",
        )
        x, y, c = a[metric], b[metric], record[-1]
        require(x[0] == y[0] and x[0] > 0, "Unpaired reference lengths")
        d = errors(x) - errors(y)
        require(
            type(c) is int
            and max(abs(x[1] - y[1]), abs(d))
            <= c
            <= min(max(x[1], y[1]), errors(x) + errors(y))
            and (a["digest"] != b["digest"] or c == 0),
            "Impossible inter-hypothesis distance",
        )
        ds[tuple(prefix)].append((d, c, x[0], block))
        if arm == "history" and key[0] == "history":
            ds[(block, *prefix[1:])].append((d, c, x[0], block))
    result = []
    for (s, q, a, b, metric), observations in ds.items():
        d, c, n, batches = map(list, zip(*observations, strict=True))
        row = dict(
            scope=s,
            panel=q,
            first=a,
            second=b,
            metric=metric,
            units=sum(n),
            **robustness(d, c),
        )
        if arm == "accounts":
            row.update(linearization(d, n, batches))
        result.append(row)
    require(
        len(result) == {"accounts": 3, "history": 760, "panels": 252}[arm],
        "Incomplete robustness table",
    )
    write_csv(out / ("robustness-" + arm + ".csv"), result)
    print("Verified", len(result), arm, "sensitivity calculations")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arm", choices=("history", "accounts", "panels"))
    parser.add_argument("--local", action="store_true")
    args = parser.parse_args()
    build(args.arm, OUT if args.local else BASE)
