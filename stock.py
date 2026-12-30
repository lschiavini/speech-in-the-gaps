"""Unmodified MLX sampler. A new interpreter and complete audio decode per seed."""

from engine import (
    R,
    W,
    models,
    Whisper,
    load,
    chunks,
    time,
    joined,
    stats,
    score,
    save,
    sys,
    rows,
    subprocess,
)


def one(name, seed):
    x = load(W / "jobs.wav")
    ref = (W / "reference.txt").read_text()
    m = Whisper(name)
    calls = []
    pieces = []
    t = time.perf_counter()
    for start, a in chunks(x):
        z = m.run(a, seed)
        calls.append(dict(offset=start, trace=m.trace))
        pieces.extend((start / 16000 + t0, s) for t0, s in z)
    elapsed = time.perf_counter() - t
    hyp = joined([(t, s) for t, s in pieces if 23 <= t < 885])
    tag = name + "-stock.jsonl"
    save(W / tag, dict(seed=seed, pieces=pieces, hyp=hyp))
    save(
        R / tag,
        dict(
            seed=seed,
            sec=elapsed,
            reused=0,
            calls=calls,
            **stats(hyp),
            **score(ref, hyp),
        ),
    )
    print(name, seed, round(elapsed, 2), flush=True)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        one(sys.argv[1], int(sys.argv[2]))
    else:
        for seed in range(30):
            for name in ["turbo", "large", "small", "distil"]:
                if len(rows(R / (name + "-stock.jsonl"))) <= seed:
                    subprocess.run(
                        [sys.executable, __file__, name, str(seed)], check=True
                    )
