"""Recount private predictions. Public records contain digests and edit counts only."""

import argparse
import gzip
from functools import lru_cache

import regex
from rapidfuzz.distance import Levenshtein

from audit_followup import distance
from checks import NAMES, WHISPER
from engine import clean
from languages import chars
from orthography import LATIN
from speech import local

from .ablation import RULES, unit
from .decode import (
    ARMS,
    MODES,
    batches,
    cohort,
    language,
    output,
    signature,
    validate_batch,
)
from .sources import BASE, OUT, ROOT, digest, dump, fleurs_meta, lines, mapping


@lru_cache(maxsize=32768)
def words(s):
    """English word policy fixed for accounts. Keep parentheticals, drop punctuation alone."""
    normalized = clean(s.replace("(", " ").replace(")", " "))
    return tuple(t for t in normalized.split() if any(c.isalnum() for c in t))


@lru_cache(maxsize=32768)
def old_words(s):
    return tuple(clean(s).split())


def money(s):
    return chars(s.replace("$", " dollari "))


@lru_cache(maxsize=75)
def references(q):
    return {r[1]: (r[2], r[3]) for r in fleurs_meta(q)}


def second_field(meta):
    q = meta["panel"]
    if q in mapping and mapping[q] and meta["source"] == mapping[q]:
        original, alt = references(q)[meta["origin"]]
        if original != meta["text"]:
            raise ValueError("FLEURS raw reference mismatch " + meta["id"])
        return alt
    return meta["text"]


def units(q, s, alt=None):
    a = chars(s)
    out = {"cer": a}
    if q == "en":
        out.update(wer=words(s), legacy=old_words(s))
    if q == "pt":
        out["wer"] = local(s).split()
    if q == "it":
        out["money"] = money(s)
    if q == "sr":
        out["latin"] = a.translate(LATIN)
    if alt is not None:
        out["field"] = chars(alt)
    return out


def edits(a, b, *, crosscheck=True):
    """[reference units, hypothesis units, insertions, deletions, substitutions]."""
    ops = Levenshtein.editops(a, b)
    ins = sum(o.tag == "insert" for o in ops)
    dele = sum(o.tag == "delete" for o in ops)
    if len(a) - dele + ins != len(b):
        raise ValueError("Invalid edit path")
    if crosscheck and distance(a, b) != len(ops):
        raise ValueError("Independent edit distance disagrees")
    return [len(a), len(b), ins, dele, len(ops) - ins - dele]


def view(q, ref, text, *, graph=False):
    hyp = units(q, text)
    out = {"digest": digest(text.encode())}
    for k, a in ref.items():
        b = hyp["cer" if k == "field" else k]
        out[k] = out["cer"] if k == "field" and a == ref["cer"] else edits(a, b)
    if graph:
        g, h = (regex.findall(r"\X", s) for s in (ref["cer"], hyp["cer"]))
        out["grapheme"] = (
            edits(g, h)
            if (len(g), len(h)) != (len(ref["cer"]), len(hyp["cer"]))
            else out["cer"]
        )
    return out


def filtered(row):
    """Independently reconstruct both output strings from the stored segment data."""
    scores, segments = row["confidence"], row["segments"]
    raw, kept = [], []
    for (_, text), (p, lp) in zip(segments, scores, strict=True):
        raw.append(text)
        if p is not None and lp is not None and p <= 0.6 and lp >= -1:
            kept.append(text)
    if (" ".join(raw), " ".join(kept)) != (row["returned"], row["kept"]):
        raise ValueError("Segment filtering mismatch " + row["id"])


def partial_rules(x, metric, ref, q, raw, kept):
    """Rejoin the same segments after applying just one test to defined pairs."""
    branches = {k: [] for k in RULES}
    for (_, text), (ns, lp) in zip(x["segments"], x["confidence"], strict=True):
        if ns is None or lp is None:
            continue
        branches["defined"].append(text)
        if ns <= 0.6:
            branches["no_speech"].append(text)
        if lp >= -1:
            branches["logprob"].append(text)
    results = {x["returned"]: raw, x["kept"]: kept}
    out = {}
    for k, tokens in branches.items():
        text = " ".join(tokens)
        if text not in results:
            results[text] = view(q, {metric: ref[metric]}, text)
        out[k] = {a: results[text][a] for a in (metric, "digest")}
    return out


def score_one(arm, batch_id, x, meta):
    q = language(meta)
    field = second_field(meta) if arm == "panels" and mapping[q] else None
    ref = units(q, meta["text"], field)
    raw = view(q, ref, x["returned"], graph=arm == "panels")
    kept = (
        raw
        if x["returned"] == x["kept"]
        else view(q, ref, x["kept"], graph=arm == "panels")
    )
    rec = {
        "id": x["id"],
        "pcm": x["pcm"],
        "model": x["model"],
        "run": x["run"],
        "batch": batch_id,
        "language": x["language"],
        "returned": raw,
        "kept": kept,
        "library": digest(x["library"].encode()),
    }
    if x["model"] in WHISPER:
        filtered(x)
        if x["run"] == "main":
            rec["ablation"] = partial_rules(x, unit(arm, q), ref, q, raw, kept)
        rec.update(
            confidence=x["confidence"],
            attempts=len(x["trace"]),
            trace=digest(dump(x["trace"]).encode()),
        )
    elif x["kept"] != x["returned"] or x["kept"] != x["library"]:
        raise ValueError("Non-MLX text changed")
    return rec


def records(arm, name, private):
    version = signature()
    for i, batch in enumerate(batches(arm, name)):
        for mode in MODES if name in WHISPER else ("main",):
            path = output(arm, name, i, mode)
            if not validate_batch(path, cohort(batch, mode), version, name, mode):
                raise ValueError("Missing " + str(path))
            for x in lines(path):
                meta = private[x["id"]]
                yield score_one(arm, i, x, meta)


def write_gz(path, iterator):
    path.parent.mkdir(exist_ok=True, parents=True)
    tmp = path.with_suffix(".tmp")
    n = 0
    with (
        tmp.open("wb") as f,
        gzip.GzipFile(
            fileobj=f, filename="", mode="wb", mtime=0, compresslevel=6
        ) as out,
    ):
        for r in iterator:
            out.write((dump(r) + "\n").encode())
            n += 1
    if not n:
        raise ValueError("Empty score export")
    tmp.replace(path)
    return n


def verify_inputs(arm):
    private = {}
    for r, public in zip(
        lines(ROOT / (arm + ".jsonl")), lines(BASE / (arm + ".jsonl")), strict=True
    ):
        if {k: v for k, v in r.items() if k != "text"} != public:
            raise ValueError("Manifest changed")
        if (
            digest(r["text"].encode()) != r["ref"]
            or digest(chars(r["text"]).encode()) != r["normalized"]
        ):
            raise ValueError("Reference changed " + r["id"])
        if r["id"] in private:
            raise ValueError("Duplicate ID " + r["id"])
        private[r["id"]] = r
    return private


def export(arm, names):
    private = verify_inputs(arm)
    for name in names:
        path = OUT / "calls" / f"{arm}-{name}.jsonl.gz"
        n = write_gz(path, records(arm, name, private))
        print(path, n, "main and diagnostic calls checked", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arm", choices=ARMS)
    parser.add_argument("names", nargs="*")
    args = parser.parse_args()
    export(args.arm, args.names or NAMES)
