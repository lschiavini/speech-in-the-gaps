"""One process per implementation. Single-worker benchmark after accuracy jobs."""

import json
import random
import subprocess
import sys
import time

from checks import NAMES
from engine import R, W, joined, load, make, models, save, score, stats
from resident import Resident
from sample2 import rank


def one(name, path):
    # Two controls per English discovery source. Order drawn deterministically.
    items = json.loads((W / "items.json").read_text())
    order = []
    for q in sorted(
        {a["dataset"] for a in items if a["ref"] and a["dataset"] != "pt_br"}
    ):
        order.extend(
            sorted(
                [a for a in items if a["dataset"] == q],
                key=lambda a: rank(q, a["file"]),
            )[:2]
        )
    random.Random(1729).shuffle(order)
    assert len(order) == 12
    audio = {a["file"]: load(W / a["file"]) for a in order}
    start = time.perf_counter()
    model = Resident() if name == "resident" else make(name)
    for repeat in range(4):
        for i, a in enumerate(order):
            if repeat == 0 and i > 0:
                continue
            x = audio[a["file"]]
            if repeat:
                start = time.perf_counter()
            y = joined(model.run(x, 0))
            if name in models:
                model.mx.synchronize()
            elapsed = time.perf_counter() - start
            metric = score(a["ref"], y)
            save(
                path,
                dict(
                    model=name,
                    file=a["file"],
                    run=repeat,
                    seconds=len(x) / 16000,
                    elapsed=elapsed,
                    n=metric["n"],
                    edits=sum(metric[k] for k in ("ins", "sub", "delete")),
                    attempts=len(model.trace),
                    **stats(y),
                ),
            )
    if name == "resident":
        model.close()


def run():
    path = R / "latency.tmp"
    path.write_text("")
    models = NAMES + ["resident"]
    random.Random(1729).shuffle(models)
    for n in models:
        print(n, flush=True)
        subprocess.run([sys.executable, __file__, n, str(path)], check=True)
    path.replace(R / "latency.jsonl")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        one(sys.argv[1], sys.argv[2])
    else:
        run()
