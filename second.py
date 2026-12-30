"""Decode the frozen follow-up. One worker per system. Keep text private."""

import json
import math
import subprocess
import sys

import regex
from rapidfuzz.distance import Levenshtein

from engine import R, W, joined, load, make, models, rows, save, score, sha, stats
from languages import chars, packs, panel, panels, plan, primary
from orthography import compat, edit, orthography
from sample2 import GROUPS, selected
from speech import pt_score

tiny_codes = {panel(c): c for c in packs if primary(c)}


def eligible(n):
    return set(panels) if n == "tiny" else set(plan(n))


def examples(n):
    for q in GROUPS:
        if q in panels and q not in eligible(n):
            continue
        yield from selected(q)


def call(m, n, x, q):
    if n == "tiny" and q != "en":
        code = tiny_codes[q]
        p = subprocess.run(
            ["work/run", "work/lang/" + packs[code], "work/vad.onnx", code],
            input=x.astype("<f4").tobytes(),
            stdout=subprocess.PIPE,
            check=True,
        )
        s = " ".join(
            w["text"] for line in p.stdout.splitlines() for w in json.loads(line)
        )
        return s, s, s
    s = joined(m.run(x, 0, lang="nn" if q == "nn-NO" else q))
    if n in models:
        return s, joined(m.returned), m.library_text
    return s, s, s


def counts(q, ref, s):
    a, b = chars(ref), chars(s)
    g, h = (regex.findall(r"\X", t) for t in (a, b))
    ops = Levenshtein.editops(a, b)
    out = dict(
        digest=sha(s.encode()),
        n=len(a),
        length=len(b),
        edits=len(ops),
        ins=sum(z.tag == "insert" for z in ops),
        delete=sum(z.tag == "delete" for z in ops),
        gn=len(g),
        ged=Levenshtein.distance(g, h),
    )
    out.update(orthography(q, ref, s))
    if q == "en":
        out["compat_n"], out["compat_edits"] = edit(ref, s, compat)
    if q in ("en", "pt"):
        r = (score if q == "en" else pt_score)(ref, s)
        out.update(
            words=stats(s)["words"] if q == "en" else len(regex.findall(r"\w+", s)),
            wn=r["n"],
            we=r["ins"] + r["delete"] + r["sub"],
            wi=r["ins"],
            wd=r["delete"],
        )
    return out


def decode(n):
    name = f"pool-{n}-out.jsonl"
    # Append only one private record per clip. Rebuild the shareable file atomically.
    manifest = {
        x["file"]: x for x in json.loads((R / "pool-manifest.json").read_text())
    }
    batch = list(examples(n))
    done = rows(W / name)
    if len(done) > len(batch):
        raise ValueError("stale outputs")
    if "--rescore" in sys.argv and len(done) != len(batch):
        raise ValueError("Cannot rescore incomplete model " + n)
    if n in models and 0 < len(done) < len(batch):
        raise RuntimeError(
            "Interrupted MLX run. Archive the incomplete private file and rerun from seed zero to preserve process state."
        )
    model = None
    for i, a in enumerate(batch):
        f = a["file"]
        d = manifest[f]
        if d["audio"] != sha((W / f).read_bytes()) or d["ref"] != sha(
            a["ref"].encode()
        ):
            raise ValueError(f)
        q = a["panel"] if a["panel"] in panels else "en"
        if i < len(done):
            if done[i]["file"] != f or done[i]["audio"] != d["audio"]:
                raise ValueError("changed input " + f)
            continue
        if model is None:
            model = make(n)
        s, b, full = call(model, n, load(W / f), q)
        x = dict(
            file=f,
            audio=a["sha"],
            kept=s,
            returned=b,
            library=full,
            trace=model.trace if n in models else [],
            confidence=model.confidence if n in models else [],
        )
        save(W / name, x)
        done.append(x)
        if i % 25 == 0:
            print(n, i + 1, len(batch), f, flush=True)
    tmp = (R / name).with_suffix(".tmp")
    with tmp.open("w") as w:
        for a, x in zip(batch, done, strict=True):
            q = a["panel"] if a["panel"] in panels else "en"
            result = dict(
                file=x["file"],
                audio=x["audio"],
                mode=tiny_codes[q]
                if n == "tiny"
                else ("nn" if q == "nn-NO" else q)
                if n in models or n == "global"
                else "implicit",
                attempts=len(x["trace"]),
                final_cr=x["trace"][-1]["cr"] if x["trace"] else None,
                confidence=[
                    [v if v is not None and math.isfinite(v) else None for v in pair]
                    for pair in x["confidence"]
                ],
                kept=counts(q, a["ref"], x["kept"]),
                returned=counts(q, a["ref"], x["returned"]),
                library_diff=chars(x["library"]) != chars(x["returned"]),
                library_wer=counts(q, a["ref"], x["library"])["we"]
                if q in ("en", "pt")
                else None,
            )
            print(json.dumps(result, allow_nan=False), file=w)
    tmp.replace(R / name)
    print(n, "complete", len(done), flush=True)


if __name__ == "__main__":
    decode(sys.argv[1])
