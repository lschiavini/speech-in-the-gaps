"""I/O and invariant checks shared by the model-free analyses."""

import csv
import gzip
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean

BASE = Path("evidence/validation")
OUT = Path("results/validation")
EMPTY = hashlib.sha256(b"").hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def json_lines(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as f:
        for line in f:
            yield json.loads(line)


def groups(rows, *keys):
    out = defaultdict(list)
    for r in rows:
        out[tuple(r[k] for k in keys) if len(keys) > 1 else r[keys[0]]].append(r)
    return dict(out)


def keyed(rows, *keys):
    by = groups(rows, *keys)
    if any(len(seq) != 1 for seq in by.values()):
        raise ValueError("Duplicate row in " + ",".join(keys))
    return {k: v[0] for k, v in by.items()}


def write_csv(path, rows):
    rows = list(rows)
    if not rows:
        raise ValueError("Empty table " + str(path))
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False)
        + "\n"
    )


def errors(x):
    return x[2] + x[3] + x[4]


def hits(x):
    return x[0] - x[3] - x[4]


def check_edits(x):
    if len(x) != 5 or any(type(v) is not int or v < 0 for v in x):
        raise ValueError("Invalid edit counts")
    ref, hyp, insert, delete, _sub = x
    require(
        ref + insert - delete == hyp and hits(x) >= 0 and errors(x) <= max(ref, hyp),
        "Reference and output lengths disagree with minimum-edit counts",
    )


def totals(scores):
    for x in scores:
        check_edits(x)
    n, m, i, d, s = map(sum, zip(*scores, strict=True))
    e = i + d + s
    return {
        "clips": len(scores),
        "units": n,
        "output": m,
        "edits": e,
        "ins": i,
        "delete": d,
        "sub": s,
        "rate": round(100 * e / n, 6) if n else "",
        "equal_clip": round(100 * mean(errors(x) / x[0] for x in scores), 6)
        if all(x[0] > 0 for x in scores)
        else "",
        "positive": sum(x[1] > 0 for x in scores),
        "max_output": max(x[1] for x in scores),
    }


def suppressed(before, after):
    """Emptying means normalized output length goes from positive to zero."""
    if len(before) != len(after):
        raise ValueError("Unpaired filtering views")
    lost = []
    for x, y in zip(before, after, strict=True):
        check_edits(x)
        check_edits(y)
        require(x[0] == y[0], "Reference changed across filter views")
        if x[1] and not y[1]:
            lost.append(x)
    return {
        "clips": len(before),
        "returned_positive": sum(x[1] > 0 for x in before),
        "kept_positive": sum(x[1] > 0 for x in after),
        "emptied": len(lost),
        "ref_emptied": sum(x[0] for x in lost),
        "hits_emptied": sum(hits(x) for x in lost),
        "edits_emptied_before": sum(errors(x) for x in lost),
        "blank_worse": sum(errors(x) < x[0] for x in lost),
        "blank_tie": sum(errors(x) == x[0] for x in lost),
        "blank_better": sum(errors(x) > x[0] for x in lost),
        "edits_before": sum(map(errors, before)),
        "edits_after": sum(map(errors, after)),
    }


def decision(pair):
    ns, lp = pair
    if ns is None or lp is None:
        return "undefined"
    if ns > 0.6 and lp < -1:
        return "both"
    if ns > 0.6:
        return "no_speech"
    return "logprob" if lp < -1 else "keep"


def reasons(records):
    counts = {
        "changed": 0,
        "logprob": 0,
        "no_speech": 0,
        "both": 0,
        "undefined": 0,
        "mixed": 0,
    }
    for r in records:
        if r["returned"]["digest"] == r["kept"]["digest"]:
            continue
        counts["changed"] += 1
        rules = set(map(decision, r["confidence"])) - {"keep"}
        require(bool(rules), "Changed call without a failed rule")
        counts[next(iter(rules)) if len(rules) == 1 else "mixed"] += 1
    return counts
