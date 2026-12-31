"""Archive checks for digital silence, a speech control and the selected pause.

All probes repeat the original scope. This module adds no new test of a model.
The public reconstruction path needs no access to recordings or model weights.
"""

import argparse
import hashlib
import json
from pathlib import Path

from checks import NAMES

from .tables import (
    BASE,
    EMPTY,
    OUT,
    decision,
    json_lines,
    keyed,
    require,
    save_json,
    write_csv,
)

PROBES = ("zero1", "zero3", "zero5", "zero10", "short")


def controls():
    """Private recount of the non-greedy control rows on disk, including positive speech."""
    from .scoring import old_words, words

    rows = []
    for m in NAMES:
        old = keyed(json_lines(BASE.parent / (m + "-controls.jsonl")), "test", "greedy")
        stored = keyed(
            json_lines(Path("work") / (m + "-controls.jsonl")), "test", "greedy"
        )
        for q in PROBES:
            r = old[q, False]
            text = stored[q, False]["text"]
            require(
                hashlib.sha256(text.encode()).hexdigest() == r["digest"]
                and len(old_words(text)) == r["words"],
                "Changed control",
            )
            rows.append(
                {
                    "model": m,
                    "signal": q,
                    "digest": r["digest"],
                    "legacy": r["words"],
                    "lexical": len(words(text)),
                }
            )
    write_csv(OUT / "anchor-control.csv", rows)


def play(seed):
    """Emit counts and digests only. One isolated process per original seed."""
    from engine import Whisper, joined, json_record, pause

    from .scoring import old_words, words
    from .sources import digest, dump

    m = Whisper("turbo")
    x = pause()
    require(len(x) == 82880, "The selected 5.18-second input changed")
    kept = joined(m.run(x, seed))
    returned = joined(m.returned)

    def info(text):
        return {
            "digest": digest(text.encode()),
            "legacy": len(old_words(text)),
            "lexical": len(words(text)),
        }

    print(
        dump(
            json_record(
                {
                    "seed": seed,
                    "samples": len(x),
                    "wave": digest(x.astype("<f4").tobytes()),
                    "returned": info(returned),
                    "kept": info(kept),
                    "trace": digest(dump(json_record(m.trace)).encode()),
                    "confidence": m.confidence,
                }
            )
        ),
        flush=True,
    )


def replays():
    import fcntl
    import os
    import subprocess
    import sys

    from .sources import ROOT, atomic

    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["HF_HUB_DISABLE_PROGRESS_BARS"] = "1"
    ROOT.mkdir(parents=True, exist_ok=True)
    with (ROOT / "mlx.lock").open("a") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        dest = OUT / "anchor-pause.jsonl"
        if dest.is_file():
            pause_summary(OUT)
            print("Checked and preserved the existing pause records.")
            return
        runs = []
        for seed in range(30):
            r = subprocess.run(
                [sys.executable, "-m", "validation.anchors", "play", str(seed)],
                stdout=subprocess.PIPE,
                text=True,
                check=True,
            )
            record = json.loads(r.stdout)
            require(record["seed"] == seed, "Missing seed")
            runs.append(r.stdout)
            print("Verified fresh process", seed + 1, "of 30", flush=True)
        atomic(dest, "".join(runs))


def control_summary(raw=BASE, old=BASE.parent):
    from .tables import read_csv

    records = keyed(read_csv(raw / "anchor-control.csv"), "model", "signal")
    require(len(records) == len(PROBES) * len(NAMES), "Control count")
    result = {}
    for m in NAMES:
        orig = keyed(json_lines(old / (m + "-controls.jsonl")), "test", "greedy")
        line = []
        for q in PROBES:
            x = records[m, q]
            require(
                set(x) == {"model", "signal", "digest", "legacy", "lexical"},
                "Unexpected control information",
            )
            r = orig[q, False]
            require(
                r["digest"] == x["digest"]
                and int(x["legacy"]) == r["words"]
                and int(x["lexical"]) >= 0,
                "Unmatched control",
            )
            line.append(int(x["lexical"]))
        result[m] = {"zero_words": line[:-1], "speech_words": line[-1]}
    return result


def pause_summary(raw=BASE, old=BASE.parent):
    import math
    import re

    prior = keyed(json_lines(old / "turbo-process-pause.jsonl"), "seed")
    earlier = keyed(json_lines(old / "filter-replay.jsonl"), "seed")
    rows = list(json_lines(raw / "anchor-pause.jsonl"))
    require(
        [x["seed"] for x in rows] == list(range(30))
        and len({x["wave"] for x in rows}) == 1,
        "New pause replay mismatch",
    )
    summary = {
        "runs": len(rows),
        "original_trace_matches": 0,
        "original_kept_digest_matches": 0,
        "original_word_matches": 0,
        "positive_returned": 0,
        "positive_kept": 0,
        "max_kept": 0,
    }
    for x in rows:
        require(
            set(x)
            == {"seed", "samples", "wave", "returned", "kept", "trace", "confidence"}
            and x["samples"] == 82880,
            "Unexpected pause fields",
        )
        a, b = x["returned"], x["kept"]
        for v in [x["wave"], x["trace"], a["digest"], b["digest"]]:
            require(re.fullmatch(r"[0-9a-f]{64}", v), "Invalid replay digest")
        for y in (a, b):
            require(
                set(y) == {"digest", "legacy", "lexical"}
                and all(type(y[k]) is int and y[k] >= 0 for k in ("legacy", "lexical")),
                "Unexpected word counts",
            )
            if y["digest"] == EMPTY:
                require(
                    not y["legacy"] and not y["lexical"], "Words from an empty result"
                )
        for ns, lp in x["confidence"]:
            require(
                (ns is None or 0 <= ns <= 1) and (lp is None or math.isfinite(lp)),
                "Corrupt confidence",
            )
        mask = [decision(pair) == "keep" for pair in x["confidence"]]
        require(
            bool(mask) == (a["digest"] != EMPTY)
            and any(mask) == (b["digest"] != EMPTY)
            and all(mask) == (a["digest"] == b["digest"]),
            "Gate mismatch",
        )
        first = prior[x["seed"]]
        trace = json.dumps(
            first["trace"],
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
        summary["original_trace_matches"] += int(
            hashlib.sha256(trace.encode()).hexdigest() == x["trace"]
        )
        summary["original_kept_digest_matches"] += int(first["digest"] == b["digest"])
        comparison = earlier[x["seed"]]
        summary["original_word_matches"] += int(
            comparison["raw"] == a["legacy"] and comparison["filtered"] == b["legacy"]
        )
        summary["positive_returned"] += int(a["lexical"] > 0)
        summary["positive_kept"] += int(b["lexical"] > 0)
        summary["max_kept"] = max(summary["max_kept"], b["lexical"])
    return summary


def build(raw=BASE, out=OUT):
    result = {"controls": control_summary(raw), "pause": pause_summary(raw)}
    save_json(out / "anchor-summary.json", result)
    print("Checked the silent, speech and selected-pause controls.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("step", choices=["controls", "replays", "play", "summary"])
    p.add_argument("seed", nargs="?", type=int)
    o = p.parse_args()
    if o.step == "controls":
        controls()
    elif o.step == "play":
        play(o.seed)
    elif o.step == "replays":
        replays()
    else:
        build(OUT, OUT)
