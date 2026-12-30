from engine import *


def probes():
    p = pause()
    x = load(W / "jobs.wav")
    yield "pause", p
    for d in (1, 3, 5, 10):
        yield f"zero{d}", np.zeros(16000 * d, dtype=np.float32)
        yield f"room{d}", np.resize(p, 16000 * d)
    for q in ("typing", "clapping", "breathing"):
        yield q, load(W / f"{q}-0.wav")
    for sec in (2, 5, 10):
        yield f"context{sec}", x[5319360 - sec * 16000 : 5402240 + sec * 16000]
    yield "short", x[27 * 16000 : 35 * 16000]


def mask():
    import torch
    from silero_vad import load_silero_vad, get_speech_timestamps

    m = load_silero_vad(onnx=True)

    def gate(x):
        return bool(
            get_speech_timestamps(
                torch.tensor(x),
                m,
                sampling_rate=16000,
                threshold=0.5,
                min_speech_duration_ms=250,
            )
        )

    data = {q: gate(x) for q, x in probes()}
    data["chunks"] = [gate(x) for t, x in chunks(load(W / "jobs.wav"))]
    data["clips"] = {
        a["file"]: gate(load(W / a["file"]))
        for a in json.loads((W / "items.json").read_text())
    }
    (R / "gate.json").write_text(json.dumps(data, indent=1))


def run(name):
    m = make(name)
    path = R / (name + "-controls.jsonl")
    done = {(r["test"], r["greedy"]) for r in rows(path)}
    for q, x in probes():
        for g in [True, False] if name in models else [False]:
            if (q, g) in done:
                continue
            z = m.run(x, 0, g)
            text = joined(z)
            save(path, dict(test=q, greedy=g, trace=m.trace, **stats(text)))
            save(W / path.name, dict(test=q, greedy=g, text=text))


if __name__ == "__main__":
    if sys.argv[1] == "gate":
        mask()
    else:
        run(sys.argv[1])
