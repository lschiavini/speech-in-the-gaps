"""Recheck the observed positive and a negative in separate fresh processes."""

from engine import W, R, Whisper, joined, pause, stats, rows, save
import sys

seed = int(sys.argv[1])
reference = rows(R / "turbo-process-pause.jsonl")[seed]
m = Whisper("turbo")
s = joined(m.run(pause(), seed))
row = stats(s)
save(
    R / "recheck.jsonl",
    dict(seed=seed, match=row["digest"] == reference["digest"], trace=m.trace, **row),
)
print(seed, row["words"], row["digest"] == reference["digest"])
