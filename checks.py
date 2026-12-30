"""Check public evidence from per-call counts. No model or third-party package required."""

import csv
import json
from pathlib import Path
from statistics import median
import sys
from collections import defaultdict

NAMES = "tiny parakeet moonshine k110 global v3 small distil turbo large".split()
WHISPER = set(NAMES[-4:])
PT = set("tiny global v3 small turbo large".split())


def pct(e, n):
    return round(100 * e / n, 3)


def check(row, **fields):
    for k, v in fields.items():
        assert row[k] == str(v), (row.get("model"), row.get("panel"), k, row[k], v)


def validate(root):
    if not __debug__:
        raise RuntimeError("Validation requires normal Python. Remove -O.")

    def raw(tag):
        return [
            json.loads(line)
            for line in (root / (tag + ".jsonl")).read_text().splitlines()
        ]

    def table(tag):
        with (root / (tag + ".csv")).open() as f:
            return list(csv.DictReader(f))

    def keyed(tag, *keys):
        data = table(tag)
        out = {tuple(a[k] for k in keys): a for a in data}
        assert len(out) == len(data), tag
        return out

    meta = json.loads((root / "manifest.json").read_text())
    clips = {
        x["file"]: x["dataset"]
        for x in meta
        if x["dataset"] not in ("typing", "clapping", "breathing")
    }
    assert len(meta) == len({x["sha"] for x in meta}) == 87 and len(clips) == 84
    gate = json.loads((root / "gate.json").read_text())
    assert set(gate["clips"]) == {x["file"] for x in meta}
    corpus = keyed("corpus", "model", "dataset")
    controls = keyed("controls", "model", "test", "greedy")
    tests = set(
        "pause zero1 zero3 zero5 zero10 room1 room3 room5 room10 typing clapping breathing context2 context5 context10 short".split()
    )
    for n in NAMES:
        samples = raw(n + "-corpus")
        assert {a["file"] for a in samples} == {
            f for f, q in clips.items() if n in PT or q != "pt_br"
        }
        assert len(samples) == (84 if n in PT else 72)
        groups = defaultdict(list)
        for x in samples:
            group = clips[x["file"]]
            groups[group].append(x)
            if group != "pt_br":
                groups["English"].append(x)
        for group, b in groups.items():

            def err(a):
                return a["sub"] + a["ins"] + a["delete"]

            w = sum(x["n"] for x in b)
            e = sum(map(err, b))
            g = sum(err(x) if gate["clips"][x["file"]] else x["n"] for x in b)
            check(
                corpus.pop((n, group)),
                clips=len(b),
                words=w,
                errors=e,
                wer=pct(e, w),
                cer=pct(sum(x["ced"] for x in b), sum(x["chars"] for x in b)),
                gated_errors=g,
                gated_wer=pct(g, w),
            )
        c = raw(n + "-controls")
        assert {(x["test"], x["greedy"]) for x in c} == {
            (q, g) for q in tests for g in ([False, True] if n in WHISPER else [False])
        }
        for x in c:
            check(
                controls.pop((n, x["test"], str(x["greedy"]))),
                words=x["words"],
                repeat=x["repeats"],
                gate=gate[x["test"]],
            )
    assert not corpus and not controls
    for prefix in ("", "diagnostic-"):
        jobs = keyed(prefix + "jobs", "model", "seed")
        agg = keyed(prefix + "summary", "model")
        for n in NAMES:
            data = raw(n + ("-stock" if not prefix and n in WHISPER else "-jobs"))
            assert [a["seed"] for a in data] == list(range(30))
            a = []
            for b in data:
                assert b["n"] == 2305 and (prefix or not b["reused"])
                row = jobs.pop((n, str(b["seed"])))
                check(
                    row,
                    sub=b["sub"],
                    ins=b["ins"],
                    delete=b["delete"],
                    reused=b["reused"],
                    wer=pct(b["sub"] + b["ins"] + b["delete"], 2305),
                    cer=pct(b["ced"], b["chars"]),
                    delivery_n=2309,
                    delivery_wer=pct(int(row["delivery_edits"]), 2309),
                    names=39,
                    numbers=35,
                )
                a.append(row)
            v = [float(x["wer"]) for x in a]
            check(
                agg.pop((n,)),
                runs=30,
                distinct=len({x["digest"] for x in data}),
                minimum=min(v),
                maximum=max(v),
                median=median(v),
                delivery=median(float(x["delivery_wer"]) for x in a),
                names=median(int(x["names_ok"]) for x in a),
                numbers=median(int(x["numbers_ok"]) for x in a),
            )
        assert not jobs and not agg
    pause = keyed("pause", "model")
    for n in NAMES + ["turbo-stream", "turbo-process"]:
        data = raw(n + "-pause")
        assert [x["seed"] for x in data] == list(
            range(30 if n == "turbo-process" else 100)
        )
        check(
            pause.pop((n,)),
            trials=len(data),
            positive=sum(x["words"] > 0 for x in data),
            traces=len({str(x["trace"]) for x in data}),
            distinct_texts=len({x["digest"] for x in data}),
            max_words=max(x["words"] for x in data),
            max_repeat=max(x["repeats"] for x in data),
            words_per_min=round(
                sum(x["words"] for x in data) * 60 / (5.18 * len(data)), 2
            ),
            repeated_fourgrams=sum(x["repeats"] > 1 for x in data),
        )
    assert not pause
    replay = raw("filter-replay")
    assert [x["seed"] for x in replay] == list(range(30))
    for a, b in zip(replay, data):
        assert (
            a["matches"]
            and a["trace"]
            and a["filtered"] == b["words"]
            and a["text"] == a["raw"]
        )
    if root.name == "evidence":
        assert sum(a["raw"] > 0 for a in replay) == 28 and (
            replay[17]["raw_space"],
            replay[17]["filtered"],
        ) == (141, 157)
    profiles = keyed("profile", "model")
    times = raw("timing")
    assert {x["model"] for x in times} == set(NAMES)
    for a in times:
        assert len(a["warm"]) == 30 and a["seconds"] == 8 and min(a["warm"]) > 0
        t = median(a["warm"])
        check(
            profiles.pop((a["model"],)),
            mib=round(a["bytes"] / 2**20, 1),
            peak_mib=round(a["peak_rss"] / 2**20, 1),
            cold_s=round(a["cold"], 4),
            warm_s=round(t, 4),
            rtfx=round(8 / t, 2),
        )
    assert not profiles
    langs = keyed("languages", "panel")
    details = keyed("language-scores", "model", "panel")
    modes = keyed("tiny-settings", "setting")
    files = json.loads((root / "languages-manifest.json").read_text())
    assert len(files) == len({x["audio"] for x in files}) == 900
    assert len({a["sha"] for a in meta} & {a["audio"] for a in files}) == 24
    assert len(langs) == 75 and len(modes) == 94 and len(details) == 327
    assert {x["file"] for x in files} == {
        f"lang-{q}-{i}.wav" for (q,) in langs for i in range(12)
    }
    lengths = {}
    count = 0
    for n in NAMES:
        groups = defaultdict(list)
        for x in raw("lang-" + n):
            groups[x["mode"]].append(x)
            assert lengths.setdefault(x["file"], x["n"]) == x["n"] > 0
            assert abs(x["n"] - x["length"]) <= x["edits"] <= max(x["n"], x["length"])
            count += 1
        active = set()
        for mode, b in groups.items():
            q = b[0]["panel"]
            assert {(x["panel"], x["primary"]) for x in b} == {(q, b[0]["primary"])}
            assert len(b) == 12 and {x["file"] for x in b} == {
                f"lang-{q}-{i}.wav" for i in range(12)
            }
            e = sum(x["edits"] for x in b)
            d = sum(x["n"] for x in b)
            empty = sum(x["length"] == 0 for x in b)
            if n == "tiny":
                check(
                    modes.pop((mode,)),
                    panel=q,
                    primary=b[0]["primary"],
                    calls=12,
                    empty=empty,
                    output_chars=sum(x["length"] for x in b),
                    cer=pct(e, d) if b[0]["primary"] else "",
                )
            if b[0]["primary"]:
                active.add(q)
                check(
                    details.pop((n, q)),
                    mode=mode,
                    characters=d,
                    edits=e,
                    clips=12,
                    cer=pct(e, d),
                    empty=empty,
                )
                check(langs[q,], **{n: pct(e, d)})
        assert active == {q for (q,) in langs if langs[q,][n]}
    assert not modes and not details and count == 4152
    print(
        "Checked address, corpus, controls, paired pause replay, language results and timing."
    )


if __name__ == "__main__":
    validate(Path(sys.argv[1] if len(sys.argv) > 1 else "evidence"))
