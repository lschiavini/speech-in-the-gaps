"""Verify aggregate archive comparisons. Training membership is not observed."""

import argparse
import json
import re
from collections import defaultdict

from .estimates import effect
from .results import PRIMARY
from .tables import BASE, OUT, errors, groups, json_lines, keyed, require, write_csv


def audit(raw=BASE, out=OUT):
    data = json.loads((raw / "overlap-records.json").read_text())
    archives = keyed(data, "arm", "panel", "split")
    seen = defaultdict(set)
    report = []
    expected = set()
    for arm in ("accounts", "panels"):
        targets = groups(json_lines(raw / (arm + ".jsonl")), "panel")
        for q, g in targets.items():
            ids = {r["id"] for r in g}
            source = g[0]["source"]
            if source == "sinhala":
                report.append(
                    {
                        "arm": arm,
                        "panel": q,
                        "archive": source,
                        "split": "unavailable",
                        "selected": len(ids),
                        "metadata_rows": "",
                        "file": "",
                        "normalized": "",
                        "prompt": "",
                        "sentence_id": "",
                        "client": "",
                        "any": "",
                    }
                )
                continue
            types = {"file", "normalized"} | (
                {"client", "sentence_id"} if source == "cv17" else {"prompt"}
            )
            for part in ("train", "dev"):
                key = arm, q, part
                expected.add(key)
                x = archives[key]
                require(
                    set(x)
                    == {
                        "arm",
                        "panel",
                        "split",
                        "selected",
                        "rows",
                        "matches",
                        "digest",
                    }
                    and re.fullmatch("[0-9a-f]{64}", x["digest"]),
                    "Unexpected overlap fields",
                )
                require(
                    x["selected"] == len(g)
                    and x["rows"] > 0
                    and set(x["matches"]) == types,
                    "Wrong archive match keys",
                )
                union = set()
                for passed in x["matches"].values():
                    require(
                        len(passed) == len(set(passed)) and set(passed) <= ids,
                        "ID outside sample",
                    )
                    union.update(passed)
                record = {
                    "arm": arm,
                    "panel": q,
                    "archive": source,
                    "split": part,
                    "selected": len(ids),
                    "metadata_rows": x["rows"],
                }
                for kind in ("file", "normalized", "prompt", "sentence_id", "client"):
                    record[kind] = len(x["matches"][kind]) if kind in types else ""
                report.append({**record, "any": len(union)})
                seen[arm, q].update(union)
    require(archives.keys() == expected, "Missing or extra partition")
    metadata = json.loads((raw / "archive-audit.json").read_text())
    release = keyed(metadata["locales"], "locale")
    require(
        set(release) == {x["panel"] for x in report if x["archive"] == "cv17"},
        "Missing CV17 release check",
    )
    detail = []
    for q, source in release.items():
        arm = "accounts" if q in ("en", "it", "pt") else "panels"
        source_counts = json.loads((raw / (arm + "-counts.json")).read_text())[q]
        mirror = source["mirror"]
        official = source["official"]
        require(
            source_counts["rows"] == mirror["test"]["rows"],
            "Incorrect mirror test size",
        )
        for part in ("train", "dev"):
            entry = archives[arm, q, part]
            require(
                mirror[part]["rows"] == entry["rows"]
                and mirror[part]["literal_text_matches"]
                <= len(entry["matches"]["normalized"]),
                "Metadata counts differ",
            )
        require(
            source["train_dev_shared_four_fields"]
            <= source["train_dev_files"]
            <= min(mirror["train"]["rows"], mirror["dev"]["rows"]),
            "Incorrect duplicate count",
        )
        require(
            source["test_dev_files"] == 0
            and source["distinct_names"]
            == sum(t["rows"] for t in mirror.values())
            - source["train_dev_files"]
            - source["train_test_files"],
            "Failed set identity",
        )
        literal = mirror["train"]["literal_text_matches"]
        detail.append(
            {
                "arm": arm,
                "locale": q,
                **{
                    prefix + "_" + part: (
                        official[part]
                        if prefix == "published"
                        else mirror[part]["rows"]
                    )
                    for part in ("train", "dev", "test")
                    for prefix in ("published", "mirror")
                },
                "shared_train_dev": source["train_dev_files"],
                "shared_train_test": source["train_test_files"],
                "literal_train_matches": literal,
                "selected": entry["selected"],
                "distinct_flagged": len(seen[arm, q]),
                "retained": entry["selected"] - len(seen[arm, q]),
            }
        )
    write_csv(out / "archive-comparison.csv", detail)
    write_csv(out / "archive-overlap.csv", report)
    return seen


def build(raw=BASE, out=OUT):
    seen = audit(raw, out)
    accounts = groups(json_lines(raw / "accounts.jsonl"), "panel")
    fields = []
    for q, a, b, metric in PRIMARY:
        calls = {}
        for model in (a, b):
            calls[model] = keyed(
                (
                    r
                    for r in json_lines(
                        raw / "calls" / ("accounts-" + model + ".jsonl.gz")
                    )
                    if r["run"] == "main"
                ),
                "id",
            )
        chosen = [x["id"] for x in accounts[q] if x["id"] not in seen["accounts", q]]
        scores = []
        for f in chosen:
            x, y = (calls[m][f]["kept"][metric] for m in (a, b))
            require(x[0] == y[0], "Account overlap pairing")
            scores.append((errors(x) - errors(y), x[0]))
        # Keep an empty result explicit in the event of complete overlap.
        row = {
            "panel": q,
            "first": a,
            "second": b,
            "metric": metric,
            "excluded": len(seen["accounts", q]),
            "retained": len(chosen),
            "units": "",
            "edit_gap": "",
            "delta": "",
        }
        if scores:
            gap = effect(*map(list, zip(*scores, strict=True)))
            row.update(
                units=gap["denominator"], edit_gap=gap["edit_gap"], delta=gap["delta"]
            )
        fields.append(row)
    write_csv(out / "account-overlap.csv", fields)
    print("Checked prior archive memberships and descriptive exclusions.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--local", action="store_true")
    p.add_argument("--metadata-only", action="store_true")
    args = p.parse_args()
    (audit if args.metadata_only else build)(OUT if args.local else BASE)
