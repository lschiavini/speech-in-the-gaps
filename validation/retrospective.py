"""Rebuild all post-review checks on the original data from public counts."""

from collections import Counter, defaultdict
from fractions import Fraction
from itertools import product
from statistics import mean

import numpy as np

from checks import NAMES
from stats2 import holm

from .estimates import effect, flip, gap_range, split_frequency
from .mixture import mixtures
from .tables import (
    BASE,
    OUT,
    check_edits,
    errors,
    groups,
    json_lines,
    keyed,
    read_csv,
    reasons,
    require,
    save_json,
    suppressed,
    totals,
    write_csv,
)

EN = ("en", "cv", "ted")
NOISE = ("typing", "clapping", "breathing")


def first(v):
    return "+".join(k for k in NAMES if v[k] == min(v.values()))


def english_bounds(records, out):
    # Hold each model's hypothesis fixed. Within a file a reference choice
    # must be common to all systems. Counts of assignments are not probabilities.
    r = {m: {x["file"]: x for x in records if x["model"] == m} for m in NAMES}
    files = sorted(f for f, t in r["tiny"].items() if not t["same_tokens"])
    require(len(files) == 9 and len(r["tiny"]) == 109, "Changed FLEURS ambiguity set")
    require(
        all(t["same_preserved"] for t in records),
        "Parentheses do not explain all token changes",
    )
    for rows in r.values():
        require(set(rows) == set(r["tiny"]), "Unpaired English files")
        for f, x in rows.items():
            require(
                (x["same_tokens"] == (f not in files))
                and all(x[k][0] == r["tiny"][f][k][0] for k in ("field", "legacy")),
                "Reference choice depends on recognizer",
            )
    fixed = {}
    for m in NAMES:
        fixed[m] = {
            q: [
                sum(
                    x["legacy"][0]
                    for f, x in r[m].items()
                    if f not in files and x["source"] == q
                ),
                sum(
                    errors(x["legacy"])
                    for f, x in r[m].items()
                    if f not in files and x["source"] == q
                ),
            ]
            for q in EN
        }
    assignments = []
    for choice in product((0, 1), repeat=len(files)):
        score, eq = {}, {}
        for m in NAMES:
            selected = [
                r[m][f]["field" if bit else "legacy"]
                for f, bit in zip(files, choice, strict=True)
            ]
            units = fixed[m]["en"][0] + sum(x[0] for x in selected)
            edits = fixed[m]["en"][1] + sum(errors(x) for x in selected)
            calibrated = [Fraction(edits, units)] + [
                Fraction(fixed[m][q][1], fixed[m][q][0]) for q in EN[1:]
            ]
            total = units + sum(fixed[m][q][0] for q in EN[1:])
            score[m] = edits + sum(fixed[m][q][1] for q in EN[1:])
            eq[m] = sum(calibrated) / 3
        assignments.append(
            {
                "choice": "b" + "".join(map(str, choice)),
                "words": total,
                **score,
                "lowest_pooled": first(score),
                "lowest_equal": first(eq),
            }
        )
    write_csv(out / "reference-choices.csv", assignments)
    return {
        "files": files,
        "choices": len(assignments),
        "winners": Counter(a["lowest_pooled"] for a in assignments),
        "equal": Counter(a["lowest_equal"] for a in assignments),
        "gap": Counter(str(a["turbo"] - a["large"]) for a in assignments),
    }


def early_filter(data, out):
    """Apply the same English policy on both sides and on both samples."""
    rows = []
    subset = [x for x in data if x["phase"] == "followup"]
    by = keyed(subset, "model", "file", "arm")
    for m in NAMES:
        recorded = [x for x in subset if x["arm"] == "returned" and x["model"] == m]
        for label, sources in (
            ("all", NOISE),
            ("speech", EN),
            *((q, [q]) for q in NOISE),
        ):
            files = [x["file"] for x in recorded if x["source"] in sources]
            for metric in ("legacy", "lexical"):
                a, b = (
                    [by[m, f, stage][metric] for f in files]
                    for stage in ("returned", "kept")
                )
                rows.append(
                    {
                        "panel": label,
                        "model": m,
                        "policy": metric,
                        "returned_words": sum(x[1] for x in a),
                        "kept_words": sum(x[1] for x in b),
                        **suppressed(a, b),
                    }
                )
    write_csv(out / "early-filter.csv", rows)


def old_english(raw, old, out):
    data = list(json_lines(raw / "recount-english.jsonl.gz"))
    require(len(data) == 3500, "English audit size")
    key = keyed(data, "phase", "model", "arm", "file")
    scores = []
    for m in NAMES:
        orig = keyed(json_lines(old / (m + "-corpus.jsonl")), "file")
        second = keyed(json_lines(old / ("pool-" + m + "-out.jsonl")), "file")
        for (phase, model, view, f), x in key.items():
            if model != m:
                continue
            if phase == "discovery":
                prev = orig[f]
                n, e = prev["n"], prev["ins"] + prev["delete"] + prev["sub"]
            else:
                prev = second[f][view]
                n, e = prev["wn"], prev["we"]
            require(
                (x["digest"], x["legacy"][0], errors(x["legacy"]))
                == (prev["digest"], n, e),
                "Changed historical English score",
            )
            for field in ("legacy", "field", "parentheses", "lexical"):
                check_edits(x[field])
    for (phase, m, arm), group in groups(data, "phase", "model", "arm").items():
        speech = [x for x in group if x["source"] not in NOISE]
        require(
            len(speech) == (72 if phase == "discovery" else 109),
            "Missing English recordings",
        )
        for field in ("legacy", "field", "parentheses", "lexical"):
            by_group = groups(speech, "source")
            w = totals([x[field] for x in speech])
            scores.append(
                dict(
                    phase=phase,
                    model=m,
                    arm=arm,
                    policy=field,
                    **w,
                    equal_sources=round(
                        mean(
                            100
                            * sum(errors(t[field]) for t in by_group[q])
                            / sum(t[field][0] for t in by_group[q])
                            for q in EN
                        ),
                        6,
                    ),
                    fleurs_ins=sum(x[field][2] for x in by_group["en"]),
                )
            )
    early_filter(data, out)
    mixtures(data, out)
    write_csv(out / "english-policies.csv", scores)
    en = [
        x
        for x in data
        if x["source"] in EN and x["phase"] == "followup" and x["arm"] == "kept"
    ]
    return english_bounds(en, out)


def split_sensitivity(old, out):
    m = json_manifest(old)
    calls = {
        name: keyed(json_lines(old / f"pool-{name}-out.jsonl"), "file")
        for name in NAMES
    }
    contrasts = read_csv(old / "contrasts.csv")
    estimates = keyed(contrasts, "scope", "panel", "rival")
    arms = ("primary", "reserve", "expanded")
    keys = [(r["panel"], r["rival"]) for r in contrasts if r["scope"] == "primary"]
    require(len(keys) == 252 and len(estimates) == 756, "Changed contrast family")
    # Keep the old families and swap only where the grouping is known.
    summary = {}
    adj = {}
    for scope in arms:
        rows = [estimates[scope, *k] for k in keys]
        probabilities = []
        for r in rows:
            if r["speaker_p"]:
                differences = Counter()
                for f, meta in m.items():
                    if meta["panel"] == r["panel"] and (
                        scope == "expanded" or scope == meta["split"]
                    ):
                        require(meta["block"] is not None, "Missing speaker block")
                        differences[meta["block"]] += (
                            calls[r["rival"]][f]["kept"]["edits"]
                            - calls["tiny"][f]["kept"]["edits"]
                        )
                n, d = flip(list(differences.values()))
                require(n / d == float(r["speaker_p"]), "Speaker sign test mismatch")
                probabilities.append(n / d)
            else:
                probabilities.append(float(r["p"]))
        original = holm([float(r["p"]) for r in rows])
        hybrid = holm(probabilities)
        require(
            all(a == float(r["holm"]) for r, a in zip(rows, original, strict=True)),
            "Holm replay mismatch",
        )
        summary[scope] = {
            "blocked": sum(bool(r["speaker_p"]) for r in rows),
            "blocked_rejected": sum(
                a <= 0.05 and bool(r["speaker_p"])
                for a, r in zip(original, rows, strict=True)
            ),
            "blocked_still": sum(
                a <= 0.05 and bool(r["speaker_p"])
                for a, r in zip(hybrid, rows, strict=True)
            ),
            "original": sum(a <= 0.05 for a in original),
            "hybrid": sum(a <= 0.05 for a in hybrid),
        }
        adj[scope] = dict(zip(keys, hybrid, strict=True))
    report = []
    rng = np.random.default_rng(1729)
    sims = np.zeros(10000, dtype=np.int64)
    for q in sorted({p for p, n in keys}):
        files = [f for f, r in m.items() if r["panel"] == q]
        n = len(files)
        ids = np.argsort(rng.random((len(sims), n)), axis=1)[:, : n // 2]
        for panel, name in keys:
            if q != panel:
                continue
            v = [
                calls[name][f]["kept"]["edits"] - calls["tiny"][f]["kept"]["edits"]
                for f in files
            ]
            d = [calls["tiny"][f]["kept"]["n"] for f in files]
            halves = {}
            covers = 0
            for s in arms[:2]:
                pick = [i for i, f in enumerate(files) if m[f]["split"] == s]
                require(len(pick) == n // 2, "Unequal published halves")
                gap = effect([v[i] for i in pick], [d[i] for i in pick])
                r = estimates[s, q, name]
                for z in ("delta", "drop_min", "drop_max"):
                    require(
                        abs(gap[z] - float(r[z])) <= 0.000051,
                        "Split influence mismatch",
                    )
                covers += int(float(r["lo"]) <= 0 <= float(r["hi"]))
                halves[s] = gap
            a, b = halves.values()
            rev = a["edit_gap"] * b["edit_gap"] < 0
            fragile = rev and any(
                g["drop_min"] <= 0 <= g["drop_max"] for g in halves.values()
            )
            opposite, ties, total = split_frequency(v)
            subsums = np.asarray(v)[ids].sum(axis=1)
            sims += subsums * (sum(v) - subsums) < 0
            prev = float(estimates["primary", q, name]["discovery"])
            report.append(
                dict(
                    panel=q,
                    model=name,
                    discovery=prev,
                    primary=a["delta"],
                    reserve=b["delta"],
                    earlier_reversed=int(prev * a["delta"] < 0),
                    earlier_tie=int(prev * a["delta"] == 0),
                    reversed=int(rev),
                    tie=int(a["edit_gap"] * b["edit_gap"] == 0),
                    erased_by_one=int(fragile),
                    zero_intervals=covers,
                    reverse_partitions=opposite,
                    tied_partitions=ties,
                    partitions=total,
                    probability=opposite / total,
                    **{s + "_mixed_holm": adj[s][q, name] for s in arms},
                )
            )
    write_csv(out / "split-audit.csv", report)
    rev = [x for x in report if x["reversed"]]
    avg = sum(Fraction(r["reverse_partitions"], r["partitions"]) for r in report)
    return {
        "speaker": summary,
        "count": len(rev),
        "panels": len({x["panel"] for x in rev}),
        "one": sum(x["erased_by_one"] for x in rev),
        "both_zero": sum(x["zero_intervals"] == 2 for x in rev),
        "either_zero": sum(x["zero_intervals"] >= 1 for x in rev),
        "earlier": sum(x["earlier_reversed"] for x in report),
        "earlier_ties": sum(x["earlier_tie"] for x in report),
        "tie": sum(x["tie"] for x in report),
        "exact_mean": float(avg),
        "exact_expression": str(avg),
        "simulated_mean": float(sims.mean()),
        "simulated_quantiles": np.quantile(sims, [0.025, 0.5, 0.975]).tolist(),
    }


def json_manifest(old):
    import json

    return keyed(json.loads((old / "pool-manifest.json").read_text()), "file")


def char_options(a, b, policy):
    """Shared alternative chosen per recording. Return pooled rates and exact gap bounds."""
    files = sorted(a)
    require(a.keys() == b.keys(), "Incomparable characters")
    choices = []
    for f in files:
        row = []
        for k in ("cer", policy):
            x, y = a[f][k], b[f][k]
            check_edits(x)
            check_edits(y)
            require(x[0] == y[0] and x[0] > 0, "Mismatched panel reference")
            row.append((errors(x) - errors(y), x[0]))
        choices.append(row)
    low, high = gap_range(choices)

    def total(i):
        return 100 * sum(x[i][0] for x in choices) / sum(x[i][1] for x in choices)

    return {
        "standard": total(0),
        "alternate": total(1),
        "low": low,
        "high": high,
        "may_reverse": int((total(0) > 0 and low < 0) or (total(0) < 0 and high > 0)),
    }


def old_panels(raw, old, out):
    data = list(json_lines(raw / "recount-panels.jsonl.gz"))
    require(len(data) == 12828, "Incomplete retrospective panels")
    roster = defaultdict(dict)
    for m in NAMES:
        orig = keyed(
            (x for x in json_lines(old / f"lang-{m}.jsonl") if x["primary"]), "file"
        )
        follow = keyed(json_lines(old / f"pool-{m}-out.jsonl"), "file")
        for x in (x for x in data if x["model"] == m):
            f = x["file"]
            ref = orig[f] if x["phase"] == "discovery" else follow[f]["kept"]
            require(
                (x["digest"], x["cer"][0], errors(x["cer"]))
                == (ref["digest"], ref["n"], ref["edits"]),
                "Mismatch to historical character record",
            )
            group = roster[(x["phase"], x["panel"], m)]
            require(f not in group, "Duplicate reference")
            group[f] = x
            if x["phase"] != "discovery":
                roster[("expanded", x["panel"], m)][f] = x
    results = []
    italian = []
    for (phase, q, m), a in sorted(roster.items()):
        if m != "tiny":
            b = roster[phase, q, "tiny"]
            results.append(
                dict(
                    scope=phase,
                    panel=q,
                    rival=m,
                    changed=sum(not x["same_chars"] for x in a.values()),
                    **char_options(a, b, "field"),
                )
            )
        if q == "it":
            for policy in ("cer", "money"):
                t = totals([x[policy] for x in a.values()])
                italian.append(
                    dict(
                        scope=phase,
                        model=m,
                        policy=policy,
                        **t,
                        symbols=sum(x["ref_dollars"] for x in a.values()),
                        symbol_files=sum(x["ref_dollars"] > 0 for x in a.values()),
                    )
                )
    require(len(results) == 1008, "Panel coverage")
    write_csv(out / "original-fields.csv", results)
    write_csv(out / "italian.csv", italian)
    return {
        s: sum(x["may_reverse"] for x in results if x["scope"] == s)
        for s in ("discovery", "primary", "reserve", "expanded")
    }


def old_filter(old, out):
    meta = json_manifest(old)
    result = []
    for m in NAMES:
        records = list(json_lines(old / ("pool-" + m + "-out.jsonl")))
        for name, subset, metric in [
            (
                "speech",
                [x for x in records if meta[x["file"]]["panel"] not in NOISE],
                "characters",
            ),
            (
                "English",
                [x for x in records if meta[x["file"]]["panel"] in EN],
                "words",
            ),
            (
                "sounds",
                [x for x in records if meta[x["file"]]["panel"] in NOISE],
                "words",
            ),
        ]:

            def score(x, metric=metric):
                n, i, d, e = (
                    x[t]
                    for t in (
                        ("n", "ins", "delete", "edits")
                        if metric == "characters"
                        else ("wn", "wi", "wd", "we")
                    )
                )
                return [n, n + i - d, i, d, e - i - d]

            r, k = ([score(x[s]) for x in subset] for s in ["returned", "kept"])
            result.append(
                dict(
                    model=m,
                    group=name,
                    metric=metric,
                    **suppressed(r, k),
                    **reasons(subset),
                )
            )
    write_csv(out / "original-filter.csv", result)
    traces = [x["trace"][-1] for x in json_lines(old / "turbo-process-pause.jsonl")]
    return {
        "pause_final_attempts": len(traces),
        "no_speech": sum(t["ns"] > 0.6 for t in traces),
        "logprob": sum(t["lp"] < -1 for t in traces),
    }


def source_bootstrap(old):
    # Condition on the observed three source sizes. The same resampled indices
    # feed both systems, for both estimands.
    m = json_manifest(old)
    data = {
        n: keyed(json_lines(old / f"pool-{n}-out.jsonl"), "file")
        for n in ("v3", "turbo")
    }
    rng = np.random.default_rng(1729)
    counts = []
    for q in EN:
        per_clip = np.array(
            [
                [
                    data["v3"][f]["kept"]["wn"],
                    data["v3"][f]["kept"]["we"] - data["turbo"][f]["kept"]["we"],
                ]
                for f in m
                if m[f]["panel"] == q
            ]
        )
        ix = rng.integers(len(per_clip), size=(10000, len(per_clip)))
        counts.append(np.vstack([per_clip.sum(axis=0), per_clip[ix].sum(axis=1)]))
    a = np.stack(counts)
    pooled = a.sum(axis=0)

    def summarize(gap):
        return [float(gap[0]), *np.quantile(gap[1:], [0.025, 0.975]).tolist()]

    return {
        "pooled": summarize(100 * pooled[:, 1] / pooled[:, 0]),
        "equal": summarize((100 * a[:, :, 1] / a[:, :, 0]).mean(axis=0)),
    }


def build(raw=BASE, out=OUT, old=BASE.parent):
    result = {
        "english": old_english(raw, old, out),
        "split": split_sensitivity(old, out),
        "fields": old_panels(raw, old, out),
        "filters": old_filter(old, out),
        "source": source_bootstrap(old),
    }
    save_json(out / "retrospective.json", result)
    print(
        "Verified the historical scores, exact split sensitivity, speaker checks and text alternatives."
    )


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--local", action="store_true")
    args = p.parse_args()
    build(OUT if args.local else BASE)
