"""Exercise non-primary TinyASR settings. No comparisons against mismatched labels."""

import json, subprocess
from engine import W, R, load, sha
from languages import panel, packs, primary, chars
from sample2 import selected
from analysis import table


def options():
    output = []
    for c in sorted(packs):
        if primary(c):
            continue
        for x in selected(panel(c)):
            y = load(W / x["file"])
            result = subprocess.run(
                ["work/run", "work/lang/" + packs[c], "work/vad.onnx", c],
                input=y.astype("<f4").tobytes(),
                check=True,
                stdout=subprocess.PIPE,
            )
            s = " ".join(
                w["text"] for l in result.stdout.splitlines() for w in json.loads(l)
            )
            output.append(
                dict(
                    setting=c,
                    panel=panel(c),
                    file=x["file"],
                    audio=x["sha"],
                    length=len(chars(s)),
                    digest=sha(s.encode()),
                )
            )
        print(c, len(output), flush=True)
    table("secondary-settings", output)


if __name__ == "__main__":
    options()
