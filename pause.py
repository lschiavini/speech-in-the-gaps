from engine import *

name = sys.argv[1]
x = pause()
mode = sys.argv[2] if len(sys.argv) > 2 else "stock"
tag = name + ("-" + mode if mode != "stock" else "") + "-pause.jsonl"
out = R / tag
model = make(name)
for i in range(len(rows(out)), 100):
    if mode != "stock":
        reset_sampler(i, mode)
    t = time.perf_counter()
    text = joined(model.run(x, i))
    elapsed = time.perf_counter() - t
    save(out, dict(seed=i, sec=elapsed, trace=model.trace, **stats(text)))
    save(W / tag, dict(seed=i, text=text))
