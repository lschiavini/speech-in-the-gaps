"""Rebuild the numerical evidence from shareable per-call records offline."""

import json
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

import numpy as np

import checks
import crosscheck
import report2
from report2 import read, records


def bootstrap(root):
    datasets = {
        x["file"]: x["dataset"]
        for x in json.loads((root / "manifest.json").read_text())
    }
    ci = {}
    for name in checks.NAMES:

        def bounds(data):
            a = np.array(data)
            rng = np.random.default_rng(1729)
            sums = a[rng.integers(0, len(a), size=(5000, len(a)))].sum(axis=1)
            return tuple(
                np.round(np.quantile(100 * sums[:, 0] / sums[:, 1], [0.025, 0.975]), 2)
            )

        groups = defaultdict(list)
        for x in records(root, name + "-corpus"):
            q = datasets[x["file"]]
            pair = (x["sub"] + x["ins"] + x["delete"], x["n"])
            groups[q].append(pair)
            if q != "pt_br":
                groups["English"].append(pair)
        for q, b in groups.items():
            ci["corpus", name, q] = bounds(b)
        groups = defaultdict(list)
        for x in records(root, "lang-" + name):
            if x["primary"]:
                groups[x["panel"]].append((x["edits"], x["n"]))
        for q, b in groups.items():
            ci["language-scores", name, q] = bounds(b)
    for tag, key in [("corpus", "dataset"), ("language-scores", "panel")]:
        for a in read(root, tag):
            assert ci.pop((tag, a["model"], a[key])) == (
                float(a["low"]),
                float(a["high"]),
            )
    assert not ci


def validate_design(root):
    import hashlib

    replay = records(root, "filter-replay")
    raw = records(root, "turbo-process-pause")
    assert len(replay) == len(raw) == 30
    controls = json.loads((root / "state-probe.json").read_text())
    assert controls["seeds"] == [11, 12, 13, 14, 11]
    for k in ("stock", "uncompiled", "explicit_state"):
        assert len(controls[k]) == 5 and all(len(v) == 16 for v in controls[k])
    common = records(root, "common")
    assert [(r["model"], r["condition"]) for r in common] == [
        (n, tag)
        for n in checks.NAMES
        for tag in (("common", "native") if n == "tiny" else ("common",))
    ]
    for r in common:
        if r["model"] == "tiny" and r["condition"] == "common":
            continue
        n = r["model"]
        x = records(root, n + ("-stock" if n in checks.WHISPER else "-jobs"))[0]
        assert all(
            r[k] == x[k]
            for k in ("seed", "digest", "n", "sub", "ins", "delete", "chars", "ced")
        )
    address = {(r["model"], int(r["seed"])): r for r in read(root, "audit-address")}
    for x in read(root, "jobs"):
        b = address.pop((x["model"], int(x["seed"])))
        assert int(b["edits"]) == sum(int(x[k]) for k in ("ins", "sub", "delete"))
    assert not address
    aud = {(x["model"], x["file"]): x for x in read(root, "audit-speech")}
    for n in checks.NAMES:
        for x in records(root, n + "-corpus"):
            b = aud.pop((n, x["file"]))
            assert int(b["n"]) == x["n"] and int(b["edits"]) == sum(
                x[k] for k in ("ins", "sub", "delete")
            )
    assert not aud
    aud = {(x["model"], int(x["seed"])): x for x in read(root, "audit-pause")}
    for n in checks.NAMES + ["turbo-process", "turbo-stream"]:
        for x in records(root, n + "-pause"):
            b = aud.pop((n, x["seed"]))
            assert int(b["normalized"]) == x["words"]
            if n == "turbo-process" and x["words"]:
                assert int(b["written"]) == replay[x["seed"]]["raw_space"]
    assert not aud
    manifest = json.loads((root / "pool-manifest.json").read_text())
    for q in {r["panel"] for r in manifest}:
        batch = [r for r in manifest if r["panel"] == q]
        if q in report2.SOUNDS:
            continue
        assert len({r["ref"] for r in batch}) == len(batch)
        assert batch == sorted(
            batch,
            key=lambda r: hashlib.sha256(
                f"1729:{q}:{r['origin']}".encode()
            ).hexdigest(),
        )
        assert [r["split"] for r in batch] == sorted(r["split"] for r in batch)


def validate(root):
    checks.validate(root)
    bootstrap(root)
    validate_design(root)
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        crosscheck.run(root, folder)
        report2.run(root, folder)
        from latency_report import timing

        timing(root, folder)
        for generated in folder.glob("*.csv"):
            original = root / generated.name
            assert original.read_bytes() == generated.read_bytes(), (
                f"Changed results in {original}"
            )
    print(
        "Rebuilt public summaries, interval estimates and follow-up tables from per-call measurements."
    )


if __name__ == "__main__":
    validate(Path(sys.argv[1] if len(sys.argv) > 1 else "evidence"))
