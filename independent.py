"""Each trial gets a new Python interpreter and the stock compiled sampler."""

import sys, subprocess
from engine import *

path = R / "turbo-process-pause.jsonl"
if len(sys.argv) == 1:
    for i in range(len(rows(path)), 30):
        subprocess.run([sys.executable, __file__, str(i)], check=True)
else:
    seed = int(sys.argv[1])
    m = Whisper("turbo")
    t = time.perf_counter()
    text = joined(m.run(pause(), seed))
    save(
        path, dict(seed=seed, sec=time.perf_counter() - t, trace=m.trace, **stats(text))
    )
    save(W / path.name, dict(seed=seed, text=text))
