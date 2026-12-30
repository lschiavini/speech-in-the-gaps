"""A post hoc paired test for the seed that failed in an independent process."""

from engine import R, W, Whisper, reset_sampler, save, stats, joined, json, sys
from control import probes

name = sys.argv[1]
m = Whisper("turbo")
stimuli = dict(probes())
x = stimuli.get(name, stimuli["pause"])
if name == "stream":
    reset_sampler(17, "stream")
if name == "gate" and not json.loads((R / "gate.json").read_text())["pause"]:
    text = ""
    trace = []
else:
    text = joined(m.run(x, 17, greedy=name == "greedy"))
    trace = m.trace
save(R / "interventions.jsonl", dict(name=name, trace=trace, **stats(text)))
save(W / "interventions.jsonl", dict(name=name, text=text))
