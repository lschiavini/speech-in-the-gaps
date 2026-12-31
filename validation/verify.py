"""Rebuild released analyses from per-call counts, offline. Requires NumPy only."""

import hashlib
import json
import tempfile
from pathlib import Path

from checks import NAMES

from . import (
    anchors,
    exposure,
    fields,
    grouped,
    results,
    retrospective,
    robustness,
    shared,
    unobserved,
)
from .tables import BASE, groups, json_lines, read_csv, require

ARMS = ("sounds", "accounts", "panels")
CHECKSUMS = Path("validation/SHA256SUMS")
ENGINE = (
    "engine.py",
    "languages.py",
    "second.py",
    "tiny.c",
    "kirinki.cpp",
    "uv.lock",
    "validation/decode.py",
)


def fingerprint():
    return hashlib.sha256(b"".join(Path(f).read_bytes() for f in ENGINE)).hexdigest()


def checksums(root=BASE):
    return "".join(
        hashlib.sha256(p.read_bytes()).hexdigest() + "  " + str(p) + "\n"
        for p in sorted(root.rglob("*"))
        if p.is_file()
    )


def source_files(arms=ARMS):
    yield "source-audit.json"
    yield "model-files.csv"
    yield "archive-audit.json"
    yield "pt-partitions.json"
    yield "field-inventory.csv"
    yield "overlap-records.json"
    yield "anchor-control.csv"
    yield "anchor-pause.jsonl"
    yield "recount-english.jsonl.gz"
    yield "recount-panels.jsonl.gz"
    yield "separation-history.jsonl.gz"
    for arm in arms:
        yield arm + ".jsonl"
        yield arm + "-counts.json"
        if arm != "sounds":
            yield "separation-" + arm + ".jsonl.gz"
        for model in NAMES:
            yield "calls/" + arm + "-" + model + ".jsonl.gz"


def dependencies(raw, arms=ARMS):
    """Check the public part of the source audit. Client matches require the archive."""
    info = json.loads((raw / "source-audit.json").read_text())
    inventory = read_csv(raw / "model-files.csv")
    require(
        len(inventory) == 63
        and set(groups(inventory, "model")) == set(NAMES)
        and len({(r["model"], r["file"]) for r in inventory}) == len(inventory)
        and all(
            int(r["bytes"]) > 0
            and results.HASH.fullmatch(r["sha256"])
            and "/" not in r["file"]
            for r in inventory
        ),
        "Changed model inventory",
    )
    data = {arm: list(json_lines(raw / (arm + ".jsonl"))) for arm in ARMS}
    all_rows = [r for arm in data.values() for r in arm]
    speech = data["accounts"] + data["panels"]
    require(
        info["all"]["files"] == len(all_rows) == len({x["pcm"] for x in all_rows})
        and info["all"]["unique_speech_strings"]
        == len(speech)
        == len({x["normalized"] for x in speech}),
        "File counts or overlap mismatch",
    )
    require(
        not info["all"]["matched_strings"] and not info["all"]["matched_waveforms"],
        "Nonzero overlap with prior data",
    )
    require(
        info["account_total"]
        == len(data["accounts"])
        == len({x["block"] for x in data["accounts"]}),
        "Account count",
    )
    for q, rows in groups(data["accounts"], "panel").items():
        s = info["accounts"][q]
        require(
            len(rows)
            == s["clients"]
            == s["sentence_ids"]
            == sum(s["variant_labels"].values())
            and not s["found_in_prior"]
            and not s["other_test_locale"],
            "Common Voice metadata mismatch",
        )
    for q, rows in groups(data["panels"], "panel").items():
        if rows[0]["source"] == "cv17":
            require(
                info["cv_panels"][q]["clients"] == len({x["block"] for x in rows}),
                "Panel clients mismatch",
            )
    prior = json.loads((BASE.parent / "pool-manifest.json").read_text())
    old = [
        {x["prompt"] for x in prior if x.get("prompt") and x["split"] == s}
        for s in ("primary", "reserve")
    ]
    past = old[0] | old[1]
    now = groups([x for x in data["panels"] if x["prompt"]], "prompt")
    a = info["fleurs"]
    require(
        a["old_prompts"] == len(past)
        and a["both_halves"] == len(old[0] & old[1])
        and a["validation_prompts"] == len(now)
        and a["shared_across_waves"] == len(past & now.keys())
        and a["multi_panel_prompts"] == sum(len(v) > 1 for v in now.values())
        and a["most_panels_per_prompt"] == max(map(len, now.values())),
        "Prompt coverage mismatch",
    )
    require(
        info["sounds"]["held_sources"] == len(data["sounds"]), "Control source count"
    )
    if "panels" in arms:
        # Affirm reported field differences wherever the counts themselves differ.
        changed = set()
        for m in NAMES:
            for r in json_lines(raw / "calls" / ("panels-" + m + ".jsonl.gz")):
                x = r["kept"]
                if "field" in x and x["field"] != x["cer"]:
                    changed.add(r["id"])
        observed = groups([x for x in data["panels"] if x["id"] in changed], "panel")
        require(
            all(
                len(v) <= a["changed_character_targets"].get(q, 0)
                for q, v in observed.items()
            ),
            "Underreported field changes",
        )


def rebuild(raw, temp, arms=ARMS):
    require(__debug__, "Run without -O")
    require(
        fingerprint() == results.FROZEN,
        "Decoder fingerprint differs from the validation run",
    )
    dependencies(raw, arms)
    fields.validate(raw)
    retrospective.build(raw, temp)
    unobserved.sounds(raw, temp)
    anchors.build(raw, temp)
    if "accounts" in arms:
        exposure.build(raw, temp)
        unobserved.accounts(raw, temp)
    else:
        exposure.audit(raw, temp)
    robustness.build("history", raw, temp)
    for arm in arms:
        results.build(arm, raw, temp)
        if arm != "sounds":
            robustness.build(arm, raw, temp)
    if "accounts" in arms:
        grouped.build(raw, temp, tests=temp)
        tests = read_csv(temp / "account-tests.csv")
        budget = read_csv(temp / "robustness-accounts.csv")
        scales = groups(read_csv(temp / "account-groups.csv"), "panel")
        for a, b in zip(tests, budget, strict=True):
            curve = scales[a["panel"]]
            r = curve[0]
            count = int(a["observations"])
            require(
                r["gap_edits"] == a["edit_gap"]
                and r["units"] == a["denominator"]
                and r["max_ids"] == "1"
                and int(curve[-1]["max_ids"]) == count
                and abs(
                    float(r["singleton_scale"]) * (count / (count - 1)) ** 0.5
                    - float(b["se"])
                )
                < 1e-10,
                "Account sensitivity baseline disagrees",
            )
            require(
                all(a[k] == b[k] for k in ("first", "second", "panel", "metric"))
                and a["edit_gap"] == b["gap"]
                and a["denominator"] == b["units"],
                "Account robustness mismatch",
            )
    if "panels" in arms:
        shared.build(raw, temp)
        contrasts = read_csv(temp / "panel-transfer.csv")
        budget = read_csv(temp / "robustness-panels.csv")
        for a, b in zip(contrasts, budget, strict=True):
            require(
                all(a[k] == b[k] for k in ("first", "second", "panel", "metric"))
                and a["edit_gap"] == b["gap"]
                and a["denominator"] == b["units"],
                "Panel robustness mismatch",
            )


def compare(raw, temp):
    files = sorted(p.name for p in temp.iterdir())
    for name in files:
        require(
            (temp / name).read_bytes() == (raw / name).read_bytes(),
            "Changed table " + name,
        )
    print("Exactly reproduced", len(files), "validation and sensitivity tables.")
    return files


def verify():
    import verify_release

    require(__debug__, "Run without -O")
    require(
        checksums() == CHECKSUMS.read_text(),
        "Validation file inventory or contents changed",
    )
    verify_release.validate(BASE.parent)
    with tempfile.TemporaryDirectory() as folder:
        dest = Path(folder)
        rebuild(BASE, dest)
        derived = compare(BASE, dest)
        actual = {str(x.relative_to(BASE)) for x in BASE.rglob("*") if x.is_file()}
        require(
            actual == set(source_files()) | set(derived),
            "Unexpected files in the public evidence",
        )
    print(
        "The offline reconstruction agrees. Checking actual words, client IDs and waveforms requires the private data."
    )


if __name__ == "__main__":
    verify()
