"""Validate follow-up texts locally with plain Wagner-Fischer edit distance.

Use the original token definitions but no aligner or public score generator.
No model, downloads, or output files. A checkout with private texts is required.
"""

import json
from hashlib import sha256

from checks import NAMES
from engine import W, R, clean, load
from languages import chars, panels, items
from report2 import records, SOUNDS, EN
from sample2 import GROUPS, selected
from speech import local


def distance(a, b):
    if a == b:
        return 0
    # Strip exact prefix and suffix to keep the independent check inexpensive.
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:
        i += 1
    a, b = a[i:], b[i:]
    end = 0
    while end < min(len(a), len(b)) and a[-end - 1] == b[-end - 1]:
        end += 1
    if end:
        a, b = a[:-end], b[:-end]
    last = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        row = [i]
        for j, y in enumerate(b, 1):
            row.append(min(last[j] + 1, row[-1] + 1, last[j - 1] + (x != y)))
        last = row
    return last[-1]


def pcm(file):
    return sha256(load(W / file).tobytes()).digest()


def run():
    if not __debug__:
        raise RuntimeError("Run without -O")
    old = json.loads((W / "items.json").read_text()) + [
        r for q in panels for r in items(q)
    ]
    waves = {pcm(r["file"]) for r in old}
    texts = {chars(r["ref"]) for r in old}
    manifest = json.loads((R / "pool-manifest.json").read_text())
    batch = [a for q in GROUPS for a in selected(q)]
    refs = {}
    for a, m in zip(batch, manifest, strict=True):
        f = a["file"]
        ref = a["ref"]
        assert (f, a["panel"]) == (m["file"], m["panel"])
        assert sha256(ref.encode()).hexdigest() == m["ref"]
        assert sha256((W / f).read_bytes()).hexdigest() == m["audio"]
        audio = pcm(f)
        assert audio not in waves, f
        waves.add(audio)
        if m["panel"] not in SOUNDS:
            assert chars(ref) not in texts, f
            texts.add(chars(ref))
        refs[f] = (m["panel"], ref)
    assert len(refs) == 2011
    total = 0
    for name in NAMES:
        tag = "pool-" + name + "-out"
        for x, y in zip(records(W, tag), records(R, tag), strict=True):
            f = x["file"]
            assert f == y["file"] and x["audio"] == y["audio"]
            q, ref = refs[f]
            tokens = local if q == "pt" else clean
            words = q in (*EN, *SOUNDS, "pt")
            if words:
                reference = tokens(ref).split()
                assert (
                    distance(reference, tokens(x["library"]).split())
                    == y["library_wer"]
                ), (name, f)
            for arm in ("kept", "returned"):
                text = x[arm]
                r = y[arm]
                assert sha256(text.encode()).hexdigest() == r["digest"]
                assert distance(chars(ref), chars(text)) == r["edits"], (name, f, arm)
                if words:
                    h = tokens(text).split()
                    assert (len(reference), len(h), distance(reference, h)) == (
                        r["wn"],
                        r["words"],
                        r["we"],
                    ), (name, f, arm)
                total += 1
    assert total == 19148
    print(
        "Verified decoded PCM separation, reference exclusion and",
        total,
        "output views with a separate edit-distance implementation.",
    )


if __name__ == "__main__":
    run()
