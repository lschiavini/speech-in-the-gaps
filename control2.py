"""Repeat the original controls with pre- and post-filter counts on the same calls."""

import subprocess
import sys

from control import probes
from engine import json_record, R, joined, make, models, rows, save, stats


def one(n, p):
    m = make(n)
    old = {(r["test"], r["greedy"]): r for r in rows(R / (n + "-controls.jsonl"))}
    for q, x in probes():
        for g in (True, False):
            kept = joined(m.run(x, 0, g))
            returned = joined(m.returned)
            original = old[q, g]
            save(
                p,
                dict(
                    model=n,
                    test=q,
                    greedy=g,
                    trace_match=json_record(m.trace) == original["trace"],
                    digest_match=stats(kept)["digest"] == original["digest"],
                    returned=stats(returned),
                    kept=stats(kept),
                ),
            )


def run():
    p = R / "control-filter.tmp"
    p.write_text("")
    for n in models:
        subprocess.run([sys.executable, __file__, n, str(p)], check=True)
    p.replace(R / "control-filter.jsonl")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        run()
    else:
        one(sys.argv[1], sys.argv[2])
