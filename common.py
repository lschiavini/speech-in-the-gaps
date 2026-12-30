"""One controlled Stanford pass. Identical chunk inputs for all ten recognizers."""

import json

from analysis import order
from engine import R, W, chunks, joined, load, make, models, rows, score, sha, stats


def run():
    x = load(W / "jobs.wav")
    ref = (W / "reference.txt").read_text()
    path = R / "common.jsonl"
    if path.exists():
        raise FileExistsError(path)
    output = []
    for n in order:
        tag = n + ("-stock" if n in models else "-jobs") + ".jsonl"
        if n == "tiny":
            m = make(n)
            parts = []
            gap = ""
            for off, a in chunks(x):
                z = m.run(a, 0)
                parts.extend((off / 16000 + t, s) for t, s in z)
                if off == 5319360:
                    gap = joined(z)
            text = joined([(t, s) for t, s in parts if 23 <= t < 885])
            (W / "tiny-common.json").write_text(
                json.dumps(dict(hyp=text, pieces=parts))
            )
        else:
            # These nine pipelines already consumed exactly these inputs.
            text = rows(W / tag)[0]["hyp"]
            assert sha(text.encode()) == rows(R / tag)[0]["digest"]
        output.append(
            dict(model=n, condition="common", seed=0, **stats(text), **score(ref, text))
        )
        if n == "tiny":
            default = rows(W / tag)[0]["hyp"]
            output.append(
                dict(
                    model=n,
                    condition="native",
                    seed=0,
                    **stats(default),
                    **score(ref, default),
                )
            )
    path.write_text("".join(json.dumps(a) + "\n" for a in output))


if __name__ == "__main__":
    run()
