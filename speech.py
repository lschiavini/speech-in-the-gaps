from engine import *
import re, unicodedata


def local(s):
    return " ".join(re.findall(r"\w+", unicodedata.normalize("NFC", s.lower())))


def pt_score(ref, hyp):
    a, b = local(ref), local(hyp)
    w = jiwer.process_words(a, b)
    c = jiwer.process_characters(a, b)
    return dict(
        n=len(a.split()),
        sub=w.substitutions,
        ins=w.insertions,
        delete=w.deletions,
        chars=len(a),
        ced=c.substitutions + c.insertions + c.deletions,
    )


def corpus(name, m):
    path = R / (name + "-corpus.jsonl")
    done = {a["file"] for a in rows(path)}
    for a in json.loads((W / "items.json").read_text()):
        f = a["file"]
        pt = a["dataset"] == "pt_br"
        if pt and name not in ["tiny", "global", "v3", "small", "large", "turbo"]:
            continue
        if f in done or not a["ref"]:
            continue
        x = load(W / f)
        t = time.perf_counter()
        hyp = joined(m.run(x, 0, lang="pt" if pt else "en"))
        elapsed = time.perf_counter() - t
        save(W / path.name, dict(file=f, hyp=hyp))
        save(
            path,
            dict(
                file=f,
                sec=elapsed,
                trace=m.trace,
                **stats(hyp),
                **(pt_score if pt else score)(a["ref"], hyp),
            ),
        )


def full(name, m, count):
    x = load(W / "jobs.wav")
    ref = (W / "reference.txt").read_text()
    cache = {}
    path = R / (name + "-jobs.jsonl")
    for seed in range(len(rows(path)), count):
        pieces = []
        calls = []
        reused = 0
        if name in models:
            reset_sampler(seed, "stream")
        t = time.perf_counter()
        if name == "tiny":
            pieces = m.run(x, seed)
        else:
            for start, a in chunks(x):
                if start in cache:
                    z = cache[start]
                    reused += 1
                else:
                    z = m.run(a, seed)
                    if (
                        name in models
                        and all(d["t"] == 0 for d in m.trace)
                        and not os.getenv("NO_REUSE")
                    ):
                        cache[start] = z
                    calls.append(dict(offset=start, trace=m.trace))
                pieces.extend((start / 16000 + t0, s) for t0, s in z)
        elapsed = time.perf_counter() - t
        hyp = joined([(t, s) for t, s in pieces if 23 <= t < 885])
        save(W / path.name, dict(seed=seed, pieces=pieces, hyp=hyp))
        save(
            path,
            dict(
                seed=seed,
                sec=elapsed,
                reused=reused,
                calls=calls,
                **stats(hyp),
                **score(ref, hyp),
            ),
        )
        print(name, seed, elapsed, reused, flush=True)


if __name__ == "__main__":
    name = sys.argv[1]
    m = make(name)
    if sys.argv[2] == "corpus":
        corpus(name, m)
    else:
        full(name, m, int(sys.argv[2]))
