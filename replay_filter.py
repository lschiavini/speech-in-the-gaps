"""One fresh process per seed. Compare MLX returns to the project confidence rule."""

import json, subprocess, sys
from pathlib import Path
from engine import R, W, Whisper, joined, pause, rows, save, stats


def trial(seed):
    model = Whisper("turbo")
    retained = joined(model.run(pause(), seed))
    returned = joined(model.returned)
    original = rows(R / "turbo-process-pause.jsonl")[seed]
    return dict(
        seed=seed,
        raw_space=len(returned.split()),
        raw=stats(returned)["words"],
        filtered=stats(retained)["words"],
        matches=stats(retained)["digest"] == original["digest"],
        trace=model.trace == original["trace"],
        text=stats(model.library_text)["words"],
    )


def run():
    tmp = R / "filter-replay.tmp"
    with tmp.open("w") as out:
        for i in range(30):
            subprocess.run([sys.executable, __file__, str(i)], check=True, stdout=out)
    tmp.replace(R / "filter-replay.jsonl")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        print(json.dumps(trial(int(sys.argv[1]))))
    else:
        run()
