"""Public validation analysis. No private data, model or network access."""

import argparse
import json
import math
import re
from collections import Counter

import numpy as np

from checks import NAMES, WHISPER

from . import ablation, choices
from .estimates import effect, tests
from .retrospective import char_options
from .tables import (
    BASE,
    EMPTY,
    OUT,
    check_edits,
    decision,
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

PRIMARY = [
    ("en", "turbo", "v3", "wer"),
    ("it", "large", "tiny", "cer"),
    ("pt", "turbo", "tiny", "cer"),
]
METRICS = ("cer", "wer", "legacy", "money", "latin", "field", "grapheme")
STAGES = ("returned", "kept")
FROZEN = "a136e430e7dfac03aee13642912fc5de033963b5e4cb928bc858ec961e63e58f"
HASH = re.compile("[a-f0-9]{64}")
SOUNDS = ("keyboard_typing", "clapping", "breathing")


def manifest(arm, root=BASE, old=BASE.parent):
    rows = keyed(json_lines(root / (arm + ".jsonl")), "id")
    count = json.loads((root / (arm + "-counts.json")).read_text())
    for field in ("audio", "pcm"):
        keyed(rows.values(), field)
    for r in rows.values():
        require(
            set(r)
            == {
                "id",
                "pcm",
                "audio",
                "samples",
                "ref",
                "normalized",
                "block",
                "origin",
                "panel",
                "prompt",
                "source",
            },
            "Unexpected metadata fields",
        )
        require(
            r["id"].startswith(arm + "-" + r["panel"] + "-")
            and 16_000 <= r["samples"] <= 464_000,
            "Bad identifier or duration",
        )
        require(
            all(HASH.fullmatch(r[k]) for k in ("ref", "normalized", "pcm", "audio")),
            "Bad manifest digest",
        )
        require(
            "/" not in r["origin"] and len(r["origin"]) < 100,
            "Unexpected archive identifier",
        )
        if arm == "sounds":
            require(
                r["normalized"] == r["ref"] == EMPTY and r["source"] == "esc50",
                "Control label mismatch",
            )
        else:
            require(
                r["normalized"] != EMPTY and r["ref"] != EMPTY,
                "Speech reference is empty",
            )
    by = groups(rows.values(), "panel")
    require(
        set(by) == set(count)
        and all(count[q]["selected"] == len(v) for q, v in by.items()),
        "Manifest count changed",
    )
    earlier = json.loads((old / "pool-manifest.json").read_text())
    if arm == "sounds":
        prior_sources = {"104089", "137", "18631"} | {
            x["origin"].split("-")[1]
            for x in earlier
            if x["panel"] in ("typing", "breathing", "clapping")
        }
        sources = [r["origin"].split("-")[1] for r in rows.values()]
        require(
            set(by) == set(SOUNDS)
            and len(set(sources)) == len(rows)
            and not prior_sources.intersection(sources),
            "Duplicate sound source",
        )
        require(
            all(
                len(v) == count[q]["sources"] - count[q]["prior"] for q, v in by.items()
            ),
            "Eligible sound sources omitted",
        )
    else:
        keyed(rows.values(), "normalized")
        prev = {x["audio"] for x in earlier}
        prev.update(
            r["audio"]
            for r in json.loads((old / "languages-manifest.json").read_text())
        )
        prev.update(r["sha"] for r in json.loads((old / "manifest.json").read_text()))
        require(
            not prev.intersection(r["audio"] for r in rows.values()),
            "Prior audio in validation",
        )
    if arm == "accounts":
        require(
            set(by) == {"en", "it", "pt"}
            and {x["block"] for x in rows.values()} == set(range(1, len(rows) + 1)),
            "Account re-use",
        )
        for q, g in by.items():
            stats = count[q]
            available = (
                stats["ids"] - stats["excluded_ids"] - stats.get("no_eligible_read", 0)
            )
            require(
                len(g) == min(4096, available)
                and available - len(g) == stats.get("eligible_beyond_cap", 0),
                "Incorrect stop rule for " + q,
            )
            require(
                all(
                    x["source"] == "cv17"
                    and x["origin"].startswith("common_voice_" + q + "_")
                    for x in g
                ),
                "Invalid account source",
            )
    if arm == "panels":
        require(
            set(by) == {r["panel"] for r in read_csv(old / "expanded-languages.csv")},
            "Panel selection changed",
        )
        accounts = list(json_lines(root / "accounts.jsonl"))
        for k in ("normalized", "pcm"):
            require(
                not {r[k] for r in accounts}.intersection(r[k] for r in rows.values()),
                "Repeated validation input",
            )
        old_prompts = {(x["panel"], x["prompt"]) for x in earlier if x["prompt"]}
        for q, g in by.items():
            require(
                0 < len(g) <= 48 and len({a["source"] for a in g}) == 1, "Bad panel"
            )
            if g[0]["source"] == "cv17":
                require(
                    len({x["block"] for x in g}) == count[q]["selected_ids"],
                    "Panel account IDs changed",
                )
            elif g[0]["source"] != "sinhala":
                keyed(g, "prompt")
                require(
                    all(x["prompt"] and (q, x["prompt"]) not in old_prompts for x in g),
                    "Reused prompt",
                )
                require(
                    len(g) == min(48, count[q]["available_prompts"]),
                    "Unexpected prompt shortfall",
                )
    return rows


def metrics(arm, r):
    q = "en" if arm == "sounds" else r["panel"]
    fields = {"cer"}
    if q == "en":
        fields.update(["wer", "legacy"])
    if q == "it":
        fields.add("money")
    if q == "pt":
        fields.add("wer")
    if q == "sr":
        fields.add("latin")
    if arm == "panels":
        fields.add("grapheme")
        if r["source"] not in ("sinhala", "cv17"):
            fields.add("field")
    return fields


def check_call(arm, r, x, model, run, batch, mode, denominators):
    require(
        (r["id"], r["pcm"], model, run, batch, mode)
        == (x["id"], x["pcm"], x["model"], x["run"], x["batch"], x["language"]),
        "Unpaired call, incorrect batch or language",
    )
    expected = {
        "id",
        "pcm",
        "model",
        "run",
        "batch",
        "language",
        "returned",
        "kept",
        "library",
    }
    if model in WHISPER:
        expected.update(("trace", "attempts", "confidence"))
        if run == "main":
            expected.add("ablation")
    require(
        set(x) == expected and HASH.fullmatch(x["library"]),
        "Invalid or non-public call fields",
    )
    units = metrics(arm, r)
    for stage in STAGES:
        view = x[stage]
        require(
            set(view) == units | {"digest"} and HASH.fullmatch(view["digest"]),
            "Bad view or metrics",
        )
        for m in units:
            score = view[m]
            check_edits(score)
            require((score[0] == 0) == (arm == "sounds"), "Bad denominator")
            require(
                score[0] == denominators.setdefault((r["id"], m), score[0]),
                "Unpaired references",
            )
            if view["digest"] == EMPTY:
                require(score[1] == 0, "Empty digest with output")
            if m == "field":
                require(
                    score[1] == view["cer"][1],
                    "Hypothesis changed with the reference field",
                )
    a, b = x["returned"], x["kept"]
    if a["digest"] == b["digest"]:
        require(a == b, "Equal strings with different scores")
    if model in WHISPER:
        require(
            HASH.fullmatch(x["trace"]) and x["attempts"] >= 1, "Missing decoder trace"
        )
        k = []
        for p, lp in x["confidence"]:
            require(
                (p is None or 0 <= p <= 1) and (lp is None or math.isfinite(lp)),
                "Invalid confidence",
            )
            k.append(decision((p, lp)) == "keep")
        require(
            (a["digest"] != EMPTY) == bool(k)
            and (b["digest"] != EMPTY) == any(k)
            and (a["digest"] == b["digest"]) == all(k),
            "Gate does not match confidence record",
        )
        if run == "main":
            ablation.audit(x, ablation.unit(arm, r["panel"]))
    else:
        require(a == b and b["digest"] == x["library"], "Unexpected extra processing")


def read_calls(arm, name, raw, roster, modes, denominators):
    rows = [
        (r, modes.get(("en" if arm == "sounds" else r["panel"], name)))
        for r in roster.values()
    ]
    rows = [(r, mode) for r, mode in rows if mode is not None]

    def expected():
        for i in range(0, len(rows), 128):
            main = rows[i : i + 128]
            for run in ("main", "reverse", "stream") if name in WHISPER else ("main",):
                for r, mode in main if run == "main" else main[:4][::-1]:
                    yield r, mode, i // 128, run

    calls = json_lines(raw / "calls" / (arm + "-" + name + ".jsonl.gz"))
    main, diagnostics = {}, {}
    for x, (r, mode, b, run) in zip(calls, expected(), strict=True):
        check_call(arm, r, x, name, run, b, mode, denominators)
        if run == "main":
            main[r["id"]] = x
        else:
            diagnostics[run, r["id"]] = x
    require(len(main) == len(rows) > 0, "Missing model calls")
    return main, diagnostics


def diagnostics(name, main, diag, roster):
    if not diag:
        return
    ids = [f for run, f in diag if run == "reverse"]
    for a, b in (("main", "reverse"), ("reverse", "stream"), ("main", "stream")):
        for q in ["all", *sorted({roster[f]["panel"] for f in ids})]:
            keys = [f for f in ids if q == "all" or roster[f]["panel"] == q]
            before = [main[f] if a == "main" else diag[a, f] for f in keys]
            after = [diag[b, f] for f in keys]

            def changes(fn, before=before, after=after):
                return sum(fn(x) != fn(y) for x, y in zip(before, after, strict=True))

            yield {
                "model": name,
                "first": a,
                "second": b,
                "panel": q,
                "calls": len(keys),
                "trace_changed": changes(lambda x: x["trace"]),
                "returned_changed": changes(lambda x: x["returned"]["digest"]),
                "kept_changed": changes(lambda x: x["kept"]["digest"]),
                "edits_changed": changes(lambda x: errors(x["kept"]["cer"])),
                "kept_char_edit_difference": sum(
                    errors(y["kept"]["cer"]) - errors(x["kept"]["cer"])
                    for x, y in zip(before, after, strict=True)
                ),
            }


def rank_summary(arm, model, main, roster, rate, cost):
    grouped = {}
    for f, x in main.items():
        grouped.setdefault(roster[f]["panel"], []).append(x)
    if arm == "sounds":
        grouped["all"] = list(main.values())
    for q, rows in grouped.items():
        for metric in METRICS:
            if metric not in rows[0]["kept"]:
                continue
            before, after = ([r[s][metric] for r in rows] for s in STAGES)
            desc = {"panel": q, "model": model, "metric": metric}
            for stage, scores in zip(STAGES, (before, after), strict=True):
                lengths = sorted((v[1] for v in scores), reverse=True)
                rate.append(
                    {
                        **desc,
                        "stage": stage,
                        **totals(scores),
                        "median_output": float(np.median(lengths)),
                        "two_largest": sum(lengths[:2]),
                        "longest_id": max(
                            rows,
                            key=lambda r, stage=stage, metric=metric: r[stage][metric][
                                1
                            ],
                        )["id"],
                    }
                )
            cost.append({**desc, **suppressed(before, after), **reasons(rows)})


def pair(data, q, first, second, stage, metric, roster):
    chosen = [f for f in roster if roster[f]["panel"] == q]
    a = [data[first][f][stage][metric] for f in chosen]
    b = [data[second][f][stage][metric] for f in chosen]
    require([x[0] for x in a] == [x[0] for x in b], "Paired reference inputs differ")
    d = [errors(x) - errors(y) for x, y in zip(a, b, strict=True)]
    n = [x[0] for x in a]
    sums = [sum(map(errors, z)) for z in (a, b)]
    return (
        {
            "panel": q,
            "first": first,
            "second": second,
            "metric": metric,
            "stage": stage,
            "first_edits": sums[0],
            "second_edits": sums[1],
            "first_rate": 100 * sums[0] / sum(n),
            "second_rate": 100 * sums[1] / sum(n),
        },
        d,
        n,
    )


def account_effects(data, roster, out):
    # No winner selection. The order and family are fixed in VALIDATION_PLAN.md.
    primary = [
        pair(data, q, a, b, "kept", metric, roster) for q, a, b, metric in PRIMARY
    ]
    write_csv(out / "account-tests.csv", tests(primary))
    checks = []
    for q, a, b, metric in PRIMARY:
        available = data[a][next(f for f in roster if roster[f]["panel"] == q)]["kept"]
        for stage in STAGES:
            for m in METRICS:
                if m in available:
                    desc, d, n = pair(data, q, a, b, stage, m, roster)
                    checks.append({**desc, **effect(d, n)})
    write_csv(out / "account-sensitivities.csv", checks)


def panel_effects(data, roster, old, out):
    earlier = keyed(
        (r for r in read_csv(old / "contrasts.csv") if r["scope"] == "expanded"),
        "panel",
        "rival",
    )
    comparisons = []
    for (q, m), r in earlier.items():
        desc, d, n = pair(data, q, m, "tiny", "kept", "cer", roster)
        a, b = (
            {f: data[model][f]["kept"] for f in roster if roster[f]["panel"] == q}
            for model in (m, "tiny")
        )
        previous = float(r["delta"])
        alt = char_options(
            a, b, "field" if "field" in next(iter(a.values())) else "cer"
        )
        comparison = effect(d, n)
        require(
            math.isclose(comparison["delta"], alt["standard"], abs_tol=1e-12),
            "Bad panel contrast",
        )
        before = pair(data, q, m, "tiny", "returned", "cer", roster)
        comparisons.append(
            {
                **desc,
                **comparison,
                "original_pooled": previous,
                "reversed": int(previous * sum(d) < 0),
                "tie_either": int(previous * sum(d) == 0),
                "returned_delta": effect(*before[1:])["delta"],
                "other_field": alt["alternate"],
                "min_gap": alt["low"],
                "max_gap": alt["high"],
                "may_reverse": alt["may_reverse"],
            }
        )
    require(len(comparisons) == 252, "Wrong number of comparable systems")
    write_csv(out / "panel-transfer.csv", comparisons)


def old_modes(old):
    modes = {}
    meta = keyed(json.loads((old / "pool-manifest.json").read_text()), "file")
    for name in NAMES:
        for x in json_lines(old / f"pool-{name}-out.jsonl"):
            q = meta[x["file"]]["panel"]
            if q in ("cv", "ted", "clapping", "breathing", "typing"):
                continue
            require(
                modes.setdefault((q, name), x["mode"]) == x["mode"],
                "Original model mode changed",
            )
    require(len(modes) == 327, "Unexpected eligibility matrix")
    return modes


def build(arm, raw=BASE, out=OUT, old=BASE.parent):
    roster = manifest(arm, BASE if raw == OUT else raw, old)
    denoms = {}
    data, rates, costs, checks = {}, [], [], []
    replays = {}
    modes = old_modes(old)
    partials = []
    main_count = diag_count = 0
    for name in NAMES:
        main, diag = read_calls(arm, name, raw, roster, modes, denoms)
        rank_summary(arm, name, main, roster, rates, costs)
        checks.extend(diagnostics(name, main, diag, roster))
        if name in WHISPER:
            partials.extend(ablation.compare(arm, name, main, roster))
        main_count += len(main)
        diag_count += len(diag)
        data[name] = main
        replays[name] = diag
    write_csv(out / (arm + "-ablation.csv"), partials)
    write_csv(out / (arm + "-scores.csv"), rates)
    write_csv(out / (arm + "-filter.csv"), costs)
    write_csv(out / (arm + "-replays.csv"), checks)
    if arm == "accounts":
        account_effects(data, roster, out)
    if arm == "panels":
        panel_effects(data, roster, old, out)
    if arm in ("accounts", "panels"):
        choices.calculate(arm, data, replays, roster, out)
    result = {
        "arm": arm,
        "files": len(roster),
        "samples": sum(x["samples"] for x in roster.values()),
        "calls": main_count,
        "diagnostic_calls": diag_count,
        "by_model": {n: len(d) for n, d in data.items()},
        "by_group": Counter(x["panel"] for x in roster.values()),
    }
    save_json(out / (arm + "-summary.json"), result)
    print(
        arm,
        len(roster),
        "files,",
        main_count,
        "main calls and",
        diag_count,
        "diagnostic calls verified.",
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("arm", choices=["accounts", "sounds", "panels"])
    p.add_argument("--local", action="store_true")
    args = p.parse_args()
    build(args.arm, OUT if args.local else BASE)
