"""Retrospective checks of frozen text choices. No ASR is run in this module."""

import json
from pathlib import Path

import pyarrow.parquet as pq

from checks import NAMES
from languages import chars, items, primary
from sample2 import selected

from .scoring import edits, money, old_words, references, words, write_gz
from .sources import OUT, digest, lines, mapping

E = Path("evidence")
W = Path("work")


def by_file(p):
    return {r["file"]: r for r in lines(p)}


def check(s, expected):
    if digest(s.encode()) != expected:
        raise ValueError("A text digest differs from the frozen evidence")


def word_case(phase, name, f, group, arm, text, hyp, alt, original):
    old, new = old_words(text), old_words(hyp)
    legacy = edits(old, new)
    if legacy[0] != original[0] or sum(legacy[2:]) != original[1]:
        raise ValueError("Legacy edit count changed " + f)
    # Isolate substitution of the reference field from changes to the scorer.
    return {
        "phase": phase,
        "model": name,
        "file": f,
        "source": group,
        "arm": arm,
        "digest": digest(hyp.encode()),
        "legacy": legacy,
        "field": edits(old_words(alt), new),
        "parentheses": edits(
            old_words(text.replace("(", " ").replace(")", " ")),
            old_words(hyp.replace("(", " ").replace(")", " ")),
        ),
        "lexical": edits(words(text), words(hyp)),
        "same_tokens": old == old_words(alt),
        "same_preserved": old_words(text.replace("(", " ").replace(")", " "))
        == old_words(alt),
        "contains_parens": "(" in text and ")" in text,
    }


def discovery_words():
    d = json.loads((W / "items.json").read_text())
    meta = {a["file"]: a for a in json.loads((E / "manifest.json").read_text())}
    lookup = pq.read_table(
        W / "en_us.parquet", columns=["path", "transcription", "raw_transcription"]
    ).to_pylist()
    for name in NAMES:
        y = by_file(W / f"{name}-corpus.jsonl")
        archive = by_file(E / f"{name}-corpus.jsonl")
        for r in d:
            if not r["ref"] or r["dataset"] == "pt_br":
                continue
            f = r["file"]
            s = y[f]["hyp"]
            check(s, archive[f]["digest"])
            check(r["ref"], meta[f]["ref_sha"])
            alt = r["ref"]
            if r["dataset"] == "en_us":
                file = lookup[r["index"]]
                raw, pre = references("en")[Path(file["path"]).name]
                if (r["ref"], file["raw_transcription"]) != (pre, raw):
                    raise ValueError("Discovery FLEURS columns changed " + f)
                alt = raw
            b = archive[f]
            yield word_case(
                "discovery",
                name,
                f,
                "en" if r["dataset"] == "en_us" else r["dataset"],
                "kept",
                r["ref"],
                s,
                alt,
                (b["n"], b["ins"] + b["delete"] + b["sub"]),
            )


def repeated_words():
    meta = {r["file"]: r for r in json.loads((E / "pool-manifest.json").read_text())}
    for name in NAMES:
        y = by_file(W / f"pool-{name}-out.jsonl")
        archive = by_file(E / f"pool-{name}-out.jsonl")
        for source in ("en", "cv", "ted", "sounds"):
            for r in selected(source):
                f = r["file"]
                check(r["ref"], meta[f]["ref"])
                alt = r["ref"]
                if source == "en":
                    raw, alt = references("en")[r["origin"]]
                    if raw != r["ref"]:
                        raise ValueError("Follow-up field changed")
                for arm in ("returned", "kept"):
                    s = y[f][arm]
                    b = archive[f][arm]
                    check(s, b["digest"])
                    yield word_case(
                        "followup",
                        name,
                        f,
                        r["panel"],
                        arm,
                        r["ref"],
                        s,
                        alt,
                        (b["wn"], b["we"]),
                    )


def english():
    yield from discovery_words()
    yield from repeated_words()


def panel_case(phase, model, q, r, hyp, b):
    text = r["ref"]
    alt = text
    if mapping[q]:
        raw, alt = references(q)[r["origin"]]
        if raw != text:
            raise ValueError("FLEURS column mismatch")
    check(hyp, b["digest"])
    orig = edits(chars(text), chars(hyp))
    if (orig[0], sum(orig[2:])) != (b["n"], b["edits"]):
        raise ValueError("Original panel edits changed")
    data = {
        "phase": phase,
        "model": model,
        "panel": q,
        "file": r["file"],
        "digest": b["digest"],
        "cer": orig,
        "field": edits(chars(alt), chars(hyp)) if chars(text) != chars(alt) else orig,
        "same_chars": chars(text) == chars(alt),
    }
    if q == "it":
        data.update(
            money=edits(money(text), money(hyp)),
            ref_dollars=text.count("$"),
            hyp_dollars=hyp.count("$"),
            spelled=hyp.casefold().count("dollari"),
        )
    return data


def panels():
    meta = {
        a["file"]: a["ref"]
        for a in json.loads((E / "languages-manifest.json").read_text())
    }
    follow = {
        a["file"]: a["ref"] for a in json.loads((E / "pool-manifest.json").read_text())
    }
    for name in NAMES:
        discovery = {
            a["file"]: a["hyp"]
            for a in lines(W / f"lang-{name}.jsonl")
            if name != "tiny" or primary(a["mode"])
        }
        archive = {
            a["file"]: a for a in lines(E / f"lang-{name}.jsonl") if a["primary"]
        }
        private = by_file(W / f"pool-{name}-out.jsonl")
        frozen = by_file(E / f"pool-{name}-out.jsonl")
        for q in sorted(mapping):
            for r in items(q):
                f = r["file"]
                if f in archive:
                    check(r["ref"], meta[f])
                    yield panel_case("discovery", name, q, r, discovery[f], archive[f])
            for r in selected(q):
                f = r["file"]
                if f in frozen:
                    check(r["ref"], follow[f])
                    yield panel_case(
                        r["split"], name, q, r, private[f]["kept"], frozen[f]["kept"]
                    )


if __name__ == "__main__":
    for name, func in (("english", english), ("panels", panels)):
        path = OUT / ("recount-" + name + ".jsonl.gz")
        print(name, write_gz(path, func()), flush=True)
