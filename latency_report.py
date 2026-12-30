"""Multiple lengths, fresh sessions and one first call per process."""

from pathlib import Path
from statistics import median

import numpy as np

from checks import NAMES
from report2 import out, records


def timing(root, folder):
    raw = records(root, "latency")
    runs = []
    names = NAMES + ["resident"]
    assert len(raw) == len(names) * 37
    baseline = {(x["file"], x["run"]): x for x in raw if x["model"] == "tiny"}
    assert len(baseline) == 37
    for n in names:
        b = [x for x in raw if x["model"] == n]
        assert [x["run"] for x in b] == [0] + [j for j in (1, 2, 3) for _ in range(12)]
        assert {(x["file"], x["run"]) for x in b} == set(baseline)
        first = b[0]
        steady = b[1:]
        assert all(
            x["elapsed"] > 0
            and x["seconds"] == baseline[x["file"], x["run"]]["seconds"]
            for x in b
        )
        same = sum(baseline[x["file"], x["run"]]["digest"] == x["digest"] for x in b)
        if n == "resident":
            assert same == 37, "Resident output differs"
        duration = sum(x["seconds"] for x in steady)
        wall = sum(x["elapsed"] for x in steady)
        values = [x["elapsed"] for x in steady]
        runs.append(
            dict(
                model=n,
                first_file=first["file"],
                first_ms=round(first["elapsed"] * 1000, 2),
                clips=12,
                calls=36,
                audio_s=round(duration, 4),
                wall_s=round(wall, 5),
                rtfx=round(duration / wall, 3),
                median_ms=round(median(values) * 1000, 2),
                p95_ms=round(np.quantile(values, 0.95) * 1000, 2),
                matches=same if n == "resident" else "",
            )
        )
    out(folder, "latency-summary", runs)


if __name__ == "__main__":
    timing(Path("results"), Path("results"))
