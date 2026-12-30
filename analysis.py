from engine import *
import csv, statistics as st, math, re
from collections import defaultdict
from rapidfuzz.distance import Levenshtein

order = [
    "tiny",
    "parakeet",
    "moonshine",
    "k110",
    "global",
    "v3",
    "small",
    "distil",
    "turbo",
    "large",
]


def table(tag, items):
    if not items:
        return
    with (R / (tag + ".csv")).open("w") as f:
        w = csv.DictWriter(f, fieldnames=list(items[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(items)


def pct(n, d):
    return round(100 * n / d, 3) if d else None


def errors(x):
    return x["sub"] + x["ins"] + x["delete"]


def wer(x):
    return pct(errors(x), x["n"])


def boot(batch):
    rng = np.random.default_rng(1729)
    a = np.array([[errors(x), x["n"]] for x in batch])
    m = a[rng.integers(0, len(a), size=(5000, len(a)))].sum(axis=1)
    return np.round(np.quantile(100 * m[:, 0] / m[:, 1], [0.025, 0.975]), 2)


def wilson(n, total):
    z = 1.959964
    p = n / total
    mid = (p + z * z / (2 * total)) / (1 + z * z / total)
    h = (
        z
        * math.sqrt(p * (1 - p) / total + z * z / (4 * total**2))
        / (1 + z * z / total)
    )
    return round(100 * max(0, mid - h), 2), round(100 * min(1, mid + h), 2)


def target():
    # One-based normalized word positions, frozen against the published edition.
    r = clean((W / "reference.txt").read_text()).split()
    assert len(r) == 2305
    before = {29: "and", 197: "got", 973: "and", 1400: "and"}
    replace = {
        260: "the",
        263: "my life",
        343: "",
        367: "okay",
        1292: "sometime life sometimes",
        1340: "",
        1724: "and",
        1757: "",
        1837: "doctor",
        2144: "60s",
    }
    proper = {
        73,
        285,
        440,
        471,
        472,
        503,
        625,
        640,
        662,
        675,
        679,
        844,
        848,
        864,
        892,
        919,
        1039,
        1040,
        1042,
        1043,
        1088,
        1126,
        1181,
        1185,
        1199,
        1230,
        1232,
        1237,
        1244,
        1254,
        1279,
        2120,
        2121,
        2127,
        2128,
        2160,
        2167,
        2174,
        2187,
    }
    out = []
    names = []
    nums = []
    for i, v in enumerate(r, 1):
        if i in before:
            out.append(before[i])
        if i in proper:
            names.append(len(out))
        if re.search(r"\d", v):
            nums.append(len(out))
        out.extend(replace.get(i, v).split())
    return out, names, nums


def delivery(s):
    r, names, nums = target()
    h = clean(s).split()
    edits = Levenshtein.editops(r, h)
    bad = {x.src_pos for x in edits if x.tag != "insert"}
    return dict(
        delivery_n=len(r),
        delivery_edits=len(edits),
        delivery_wer=pct(len(edits), len(r)),
        names_ok=len(set(names) - bad),
        names=len(names),
        numbers_ok=len(set(nums) - bad),
        numbers=len(nums),
    )


def gate_replay(pieces):
    # An ASR timestamp can exceed the duration of the waveform it decoded.
    # This recorded stream always has a unique first segment of the next chunk.
    boundary = [
        i
        for i, (t, s) in enumerate(pieces)
        if t == 337.64 and s.lower().startswith("my second story")
    ]
    if len(boundary) != 1:
        raise ValueError("Check next-chunk boundary before replaying the Stanford mask")
    end = boundary[0]
    start = next((i for i, (t, s) in enumerate(pieces[:end]) if t >= 332.46), end)
    return joined(
        [
            (t, s)
            for i, (t, s) in enumerate(pieces)
            if 23 <= t < 885 and not start <= i < end
        ]
    ), joined(pieces[start:end])


def summarize(stock=True):
    g = json.loads((R / "gate.json").read_text())
    meta = {a["file"]: a for a in json.loads((R / "manifest.json").read_text())}
    pauses = []
    controls = []
    corpus = []
    jobs = []
    summary = []
    for name in order + ["turbo-stream", "turbo-process"]:
        a = rows(R / (name + "-pause.jsonl"))
        if a:
            k = sum(x["words"] > 0 for x in a)
            pauses.append(
                dict(
                    model=name,
                    trials=len(a),
                    positive=k,
                    distinct_texts=len(set(x["digest"] for x in a)),
                    traces=len({str(x["trace"]) for x in a}),
                    max_words=max(x["words"] for x in a),
                    words_per_min=round(
                        sum(x["words"] for x in a) * 60 / (5.18 * len(a)), 2
                    ),
                    repeated_fourgrams=sum(x["repeats"] > 1 for x in a),
                    max_repeat=max(x["repeats"] for x in a),
                )
            )
        for x in rows(R / (name + "-controls.jsonl")):
            q = x["test"]
            controls.append(
                dict(
                    model=name,
                    test=q,
                    greedy=x["greedy"],
                    gate=g[q],
                    words=x["words"],
                    repeat=x["repeats"],
                )
            )
        groups = defaultdict(list)
        for x in rows(R / (name + "-corpus.jsonl")):
            ds = meta[x["file"]]["dataset"]
            groups[ds].append(x)
            if ds != "pt_br":
                groups["English"].append(x)
        for ds, batch in groups.items():
            total = sum(x["n"] for x in batch)
            err = sum(map(errors, batch))
            gated = sum(errors(x) if g["clips"][x["file"]] else x["n"] for x in batch)
            lo, hi = boot(batch)
            corpus.append(
                dict(
                    model=name,
                    dataset=ds,
                    clips=len(batch),
                    words=total,
                    errors=err,
                    wer=pct(err, total),
                    low=lo,
                    high=hi,
                    cer=pct(
                        sum(x["ced"] for x in batch), sum(x["chars"] for x in batch)
                    ),
                    gated_errors=gated,
                    gated_wer=pct(gated, total),
                )
            )
        suffix = "-stock.jsonl" if stock and name in models else "-jobs.jsonl"
        raw = rows(R / (name + suffix))
        local = rows(W / (name + suffix))
        if not raw:
            continue
        assert len(local) >= len(raw)
        batch = []
        for x, b in zip(raw, local):
            assert x["digest"] == sha(b["hyp"].encode())
            # Gate comparison only applies to pipelines with the common chunk boundaries.
            gated, burst = gate_replay(b["pieces"]) if name != "tiny" else ("", "")
            if stock and name == "turbo" and x["seed"] == 17:
                isolated = rows(R / "turbo-process-pause.jsonl")[17]
                if stats(burst)["digest"] != isolated["digest"]:
                    print("Seed 17 differs from isolated replay on this runtime.")
            batch.append(
                dict(
                    model=name,
                    seed=x["seed"],
                    reused=x["reused"],
                    pause_words=stats(burst)["words"] if name != "tiny" else "",
                    wer=wer(x),
                    cer=pct(x["ced"], x["chars"]),
                    sub=x["sub"],
                    delete=x["delete"],
                    ins=x["ins"],
                    gated_wer=wer(score((W / "reference.txt").read_text(), gated))
                    if name != "tiny"
                    else "",
                    **delivery(b["hyp"]),
                )
            )
        jobs.extend(batch)
        vals = [x["wer"] for x in batch]
        summary.append(
            dict(
                model=name,
                runs=len(batch),
                distinct=len(set(x["digest"] for x in raw)),
                minimum=min(vals),
                median=st.median(vals),
                maximum=max(vals),
                delivery=st.median(x["delivery_wer"] for x in batch),
                names=st.median(x["names_ok"] for x in batch),
                numbers=st.median(x["numbers_ok"] for x in batch),
            )
        )
    for tag, items in [
        ("pause", pauses),
        ("controls", controls),
        ("corpus", corpus),
        ("jobs", jobs),
        ("summary", summary),
    ]:
        if stock or tag in ("jobs", "summary"):
            table(tag if stock else "diagnostic-" + tag, items)


if __name__ == "__main__":
    summarize(False)
    summarize(True)
