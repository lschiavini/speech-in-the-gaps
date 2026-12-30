"""Audit original local predictions independently. Publish only counts and hashes."""

import json

from analysis import order, table
from engine import R, W, clean, models, rows, sha, stats
from languages import items, panels
from orthography import compat, edit, orthography
from second import counts
from speech import local


def pairs(tag, field="hyp"):
    private = rows(W / (tag + ".jsonl"))
    public = rows(R / (tag + ".jsonl"))
    assert private and len(private) == len(public), tag
    for x, r in zip(private, public, strict=True):
        for key in ("mode", "seed", "file", "test", "greedy"):
            if key in x:
                assert x[key] == r[key], (key, tag)
        assert sha(x[field].encode()) == r["digest"], tag
        yield x, r


def audit():
    ref = (W / "reference.txt").read_text()
    std = {x["file"]: x for x in json.loads((W / "items.json").read_text()) if x["ref"]}
    lang = {a["file"]: a for q in panels for a in items(q)}
    for x in (*std.values(), *lang.values()):
        assert x["sha"] == sha((W / x["file"]).read_bytes())
    assert (
        len({x["sha"] for x in std.values()} & {x["sha"] for x in lang.values()}) == 24
    )
    d = []
    w = []
    a = []
    pause = []
    for name in order:
        tag = name + ("-stock" if name in models else "-jobs")
        for x, r in pairs(tag):
            n, e = edit(ref, x["hyp"], clean)
            assert (n, e) == (r["n"], r["sub"] + r["ins"] + r["delete"])
            v, u = edit(ref, x["hyp"], compat)
            a.append(
                dict(
                    model=name, seed=x["seed"], n=n, edits=e, compat_n=v, compat_edits=u
                )
            )
        for x, r in pairs(name + "-corpus"):
            k = x["file"]
            q = std[k]["dataset"]
            t = std[k]["ref"]
            n, e = edit(t, x["hyp"], local if q == "pt_br" else clean)
            assert (n, e) == (r["n"], r["sub"] + r["ins"] + r["delete"])
            v, u = edit(t, x["hyp"], compat) if q != "pt_br" else ("", "")
            w.append(dict(model=name, file=k, n=n, edits=e, compat_n=v, compat_edits=u))
        for x, r in pairs("lang-" + name):
            s = lang[x["file"]]["ref"]
            b = x["hyp"]
            q = r["panel"]
            c = counts(q, s, b)
            assert all(c[k] == r[k] for k in ("n", "length", "digest", "edits"))
            if r["primary"]:
                d.append(
                    dict(
                        model=name,
                        file=x["file"],
                        panel=q,
                        gn=c["gn"],
                        ged=c["ged"],
                        **orthography(q, s, b),
                    )
                )
        for suffix in ["", "-process", "-stream"] if name == "turbo" else [""]:
            for x, r in pairs(name + suffix + "-pause", "text"):
                assert stats(x["text"])["words"] == r["words"]
                pause.append(
                    dict(
                        model=name + suffix,
                        seed=r["seed"],
                        written=len(x["text"].split()),
                        normalized=r["words"],
                    )
                )
    assert len(d) == 3924 and len(a) == 300 and len(w) == 792 and len(pause) == 1130
    for tag, data in [
        ("audit-languages", d),
        ("audit-speech", w),
        ("audit-address", a),
        ("audit-pause", pause),
    ]:
        table(tag, data)
    print(
        "Rescored all original primary transcripts and checked extra modes and pauses."
    )


if __name__ == "__main__":
    audit()
