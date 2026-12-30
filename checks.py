"""Check the complete release without requiring audio or model weights."""

from pathlib import Path
import csv, sys, json


def validate(root):
    def raw(tag):
        return [
            json.loads(line)
            for line in (root / (tag + ".jsonl")).read_text().splitlines()
        ]

    def table(tag):
        with (root / (tag + ".csv")).open() as f:
            return list(csv.DictReader(f))

    names = "tiny parakeet moonshine k110 global v3 small distil turbo large".split()
    for n in names:
        for tag, count in [("jobs", 30), ("pause", 100)]:
            rows = raw(n + "-" + tag)
            assert [x["seed"] for x in rows] == list(range(count)), (n, tag)
        assert len({x["file"] for x in raw(n + "-corpus")}) == (
            84 if n in ("tiny", "global", "v3", "large", "turbo", "small") else 72
        ), n
        assert len({(x["test"], x["greedy"]) for x in raw(n + "-controls")}) == (
            16 if n in names[:6] else 32
        )
        scores = [x for x in table("jobs") if x["model"] == n]
        assert len(scores) == 30
        selected = raw(n + ("-stock" if n not in names[:6] else "-jobs"))
        assert [x["seed"] for x in selected] == list(range(30))
        assert all(x["reused"] == 0 for x in selected)
        for a, b in zip(scores, selected):
            assert round(100 * (b["ins"] + b["sub"] + b["delete"]) / 2305, 3) == float(
                a["wer"]
            )
        c = [
            x for x in table("corpus") if x["model"] == n and x["dataset"] == "English"
        ]
        assert len(c) == 1 and int(c[0]["clips"]) == 72
    for tag, count in [("stream", 100), ("process", 30)]:
        assert [a["seed"] for a in raw("turbo-" + tag + "-pause")] == list(range(count))
    language_rows = table("languages")
    manifest = json.loads((root / "languages-manifest.json").read_text())
    assert len(language_rows) == 75 and len({x["audio"] for x in manifest}) == 900
    assert len(table("tiny-settings")) == 94
    count = 0
    for n in names:
        attempts = raw("lang-" + n)
        count += len(attempts)
        assert len({(a["mode"], a["file"]) for a in attempts}) == len(attempts)
        for row in language_rows:
            clips = [x for x in attempts if x["primary"] and x["panel"] == row["panel"]]
            if not clips:
                assert row[n] == ""
                continue
            assert len(clips) == 12
            assert round(
                100 * sum(x["edits"] for x in clips) / sum(x["n"] for x in clips), 3
            ) == float(row[n])
    assert count == 4152
    profiles = raw("timing")
    assert len(profiles) == 10 and {a["model"] for a in profiles} == set(names)
    assert all(len(a["warm"]) == 30 for a in profiles)
    assert len(json.loads((root / "manifest.json").read_text())) == 87
    print(
        "Checked ten models, 300 address scores, 1130 pause calls, 4,152 multilingual calls, controls, speech clips and speed trials."
    )


if __name__ == "__main__":
    validate(Path(sys.argv[1] if len(sys.argv) > 1 else "evidence"))
