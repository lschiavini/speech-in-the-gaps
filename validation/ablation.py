"""Compare fixed decisions on recorded MLX segments without re-decoding."""

from .tables import EMPTY, check_edits, decision, require, suppressed, totals

RULES = ("defined", "no_speech", "logprob")
ALL_RULES = ("returned", *RULES, "kept")


def unit(arm, panel):
    if arm == "sounds" or (arm == "accounts" and panel == "en"):
        return "wer"
    return "cer"


def masks(confidence):
    labels = [decision(pair) for pair in confidence]
    return {
        "returned": (True,) * len(labels),
        "defined": tuple(x != "undefined" for x in labels),
        "no_speech": tuple(x in ("keep", "logprob") for x in labels),
        "logprob": tuple(x in ("keep", "no_speech") for x in labels),
        "kept": tuple(x == "keep" for x in labels),
    }


def audit(x, metric):
    partial = x["ablation"]
    require(set(partial) == set(RULES), "Missing confidence rule")
    selections, scores = {}, {}
    for rule, mask in masks(x["confidence"]).items():
        if rule in partial:
            ref = partial[rule]
            require(set(ref) == {"digest", metric}, "Unexpected ablation field")
        else:
            ref = x[rule]
        result = ref["digest"], ref[metric]
        digest, counts = result
        require(
            isinstance(digest, str)
            and len(digest) == 64
            and all(c in "0123456789abcdef" for c in digest),
            "Bad ablation digest",
        )
        check_edits(counts)
        require(
            counts[0] == x["kept"][metric][0]
            and any(mask) == (digest != EMPTY)
            and (digest != EMPTY or not counts[1])
            and selections.setdefault(mask, result) == result
            and scores.setdefault(digest, counts) == counts,
            "Ablation inconsistent with the confidence mask",
        )


def erase_net(reductions):
    """Fewest positive reductions whose removal leaves no positive sum.

    If every observation has a positive reduction, the mechanical answer is the
    full cohort size, indicating no nonempty subset can remove the reduction.
    """
    net = sum(reductions)
    if net <= 0:
        return 0
    for i, x in enumerate(sorted(reductions, reverse=True), 1):
        net -= x
        if net <= 0:
            return i
    raise ValueError("Invalid reduction vector")


def compare(arm, name, main, roster):
    by = {}
    for f, x in main.items():
        by.setdefault(roster[f]["panel"], []).append(x)
    if arm == "sounds":
        by["all"] = list(main.values())
    for q, records in by.items():
        m = unit(arm, q)
        before = [r["returned"][m] for r in records]
        for rule in ALL_RULES:

            def view(x, rule=rule):
                return x[rule] if rule in x else x["ablation"][rule]

            after = [view(x)[m] for x in records]
            stats = totals(after)
            changes = suppressed(before, after)
            diffs = [a[1] - b[1] for a, b in zip(before, after, strict=True)]
            yield {
                "model": name,
                "panel": q,
                "metric": m,
                "rule": rule,
                "changed": sum(
                    view(x)["digest"] != x["returned"]["digest"] for x in records
                ),
                "output": stats["output"],
                "rate": stats["rate"],
                "removed": sum(diffs),
                "largest_reduction": max(diffs),
                "erase_net": erase_net(diffs) if arm == "sounds" else "",
                **changes,
            }
