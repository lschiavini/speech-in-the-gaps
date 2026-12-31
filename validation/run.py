"""Run from repo root. Each child gets a clean MLX process. Pick up completed batches."""

import argparse
import fcntl
import os
import subprocess
import sys
import time

from checks import NAMES, WHISPER

from .decode import ARMS, MODES, batches, cohort, output, signature, validate_batch
from .sources import ROOT


def run(kind, arms):
    version = signature()
    models = [m for m in NAMES if (m in WHISPER) == (kind == "mlx")]
    if kind == "mlx":
        models = ["turbo", "large", "small", "distil"]
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["HF_HUB_DISABLE_PROGRESS_BARS"] = "1"
    with (ROOT / f"{kind}.lock").open("a") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        for arm in arms:
            for model in models:
                tasks = batches(arm, model)
                start = time.monotonic()
                done = 0
                print(time.ctime(), "begin", arm, model, version[:12], flush=True)
                for i, batch in enumerate(tasks):
                    for mode in MODES if model in WHISPER else ("main",):
                        path = output(arm, model, i, mode)
                        args = path, cohort(batch, mode), version, model, mode
                        if not validate_batch(*args):
                            subprocess.run(
                                [
                                    sys.executable,
                                    "-m",
                                    "validation.decode",
                                    arm,
                                    model,
                                    str(i),
                                    mode,
                                    version,
                                ],
                                check=True,
                            )
                            if not validate_batch(*args):
                                raise RuntimeError("Incomplete batch " + str(path))
                    done += len(batch)
                    print(
                        time.ctime(),
                        arm,
                        model,
                        f"{i + 1}/{len(tasks)}",
                        done,
                        "main inputs",
                        round(time.monotonic() - start),
                        "s including diagnostics",
                        flush=True,
                    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=["cpu", "mlx"])
    parser.add_argument("arms", nargs="+", choices=ARMS)
    args = parser.parse_args()
    run(args.kind, args.arms)
