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
    if root.name == "evidence":
        assert len(set(map(tuple, controls["stock"]))) == 1
        assert controls["uncompiled"] == controls["explicit_state"]
        draws = controls["explicit_state"]
        assert len(set(map(tuple, draws[:4]))) == 4 and draws[-1] == draws[0]
        assert [
            (x["seed"], x["raw"], x["filtered"]) for x in replay if x["filtered"]
        ] == [(17, 157, 157)]
        assert [x["seed"] for x in replay if not x["raw"]] == [18, 23]
    common = records(root, "common")
    assert [(r["model"], r["condition"]) for r in common] == [
        (n, tag)
        for n in checks.NAMES
        for tag in (("common", "native") if n == "tiny" else ("common",))
    ]
    for r in common:
        assert r["seed"] == 0 and r["n"] == 2305
        assert len(bytes.fromhex(r["digest"])) == 32
        assert r["words"] == r["n"] + r["ins"] - r["delete"]
        if r["model"] == "tiny" and r["condition"] == "common":
            if root.name == "evidence":
                assert (r["sub"], r["ins"], r["delete"], r["ced"]) == (27, 6, 7, 101)
                assert r["digest"] != common[1]["digest"]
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


def validate_controls(root):
    old = {
        (n, r["test"], r["greedy"]): r
        for n in checks.WHISPER
        for r in records(root, n + "-controls")
    }
    for row in records(root, "control-filter"):
        k = (row["model"], row["test"], row["greedy"])
        orig = old.pop(k)
        assert row["digest_match"] == (row["kept"]["digest"] == orig["digest"])
        if root.name == "evidence":
            assert row["trace_match"] and row["digest_match"]
        if row["digest_match"]:
            assert all(row["kept"][key] == orig[key] for key in ("words", "repeats"))
        for arm in ("kept", "returned"):
            assert (
                row[arm]["words"] >= 0 and len(bytes.fromhex(row[arm]["digest"])) == 32
            )
    assert not old
    checks_by_mode = {
        x["setting"]: x["panel"]
        for x in read(root, "tiny-settings")
        if x["primary"] == "False"
    }
    expected = {
        (c, x["file"]): x["audio"]
        for c, q in checks_by_mode.items()
        for x in json.loads((root / "pool-manifest.json").read_text())
        if x["panel"] == q
    }
    for x in read(root, "secondary-settings"):
        assert checks_by_mode[x["setting"]] == x["panel"] and int(x["length"]) >= 0
        assert expected.pop((x["setting"], x["file"])) == x["audio"]
    assert not expected
    interventions = records(root, "interventions")
    assert [x["name"] for x in interventions] == [
        "greedy",
        "stream",
        "gate",
        "context2",
        "context5",
        "context10",
    ]
    assert interventions[2]["trace"] == [] and interventions[2]["words"] == 0
    assert all(x["words"] > 0 for x in interventions[3:])
    rechecks = records(root, "recheck")
    assert [x["seed"] for x in rechecks] == [17, 18]
    for x in rechecks:
        b = records(root, "turbo-process-pause")[x["seed"]]
        assert x["match"] == (x["digest"] == b["digest"])
        if x["match"]:
            assert x["words"] == b["words"]


def validate(root):
    checks.validate(root)
    bootstrap(root)
    validate_design(root)
    validate_controls(root)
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
