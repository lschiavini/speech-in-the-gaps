"""Cross-check Common Voice metadata with an independent byte parser and release counts."""

import argparse
import hashlib
import json
import shutil
import tempfile
import unicodedata
import urllib.request
from pathlib import Path

from .tables import BASE, OUT, json_lines, keyed, require, save_json

ROOT = Path("work/validation")
ACCOUNTS = ("en", "it", "pt")
CV_PANELS = ("ba", "kmr", "nn-NO", "sq", "tk", "tt")
CV = "https://huggingface.co/datasets/fsicoli/common_voice_17_0/resolve/8262c16bf297c87a9cd88c51997c4758ed7a8ba2/transcript/"
RELEASE = "https://raw.githubusercontent.com/common-voice/cv-dataset/815421ee66e21d5f7a7e304329316c116721b4e2/datasets/scripted-speech/cv-corpus-17.0-2024-03-15.json"


def records(name):
    # No csv.DictReader, no dependency on the selector's parsing or source indexes.
    with name.open("rb") as f:
        heading = next(f).split(b"\t")
        require(
            heading[:4] == [b"client_id", b"path", b"sentence_id", b"sentence"],
            "Unexpected Common Voice order",
        )
        for line in f:
            client, key, phrase, text, *_ = line.split(b"\t", 4)
            yield client, key, phrase, text


def normalized(b):
    s = unicodedata.normalize("NFC", b.decode().casefold())
    return "".join(c for c in s if unicodedata.category(c).startswith(("L", "M", "N")))


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def investigate(q, archive, official, root=ROOT):
    arm = "accounts" if q in ACCOUNTS else "panels"
    path = root / (q + ".tsv")
    dev = root / "overlap" / (arm + "-" + q + "-dev.tsv")
    train = root / "overlap" / (arm + "-" + q + "-train.tsv")
    tests = {r[1]: r for r in records(path)}
    development = {r[1]: r for r in records(dev)}
    train_names = set()
    selected = [x for x in json_lines(BASE / (arm + ".jsonl")) if x["panel"] == q]
    require(
        len(selected) > 0 and not (tests.keys() & development.keys()),
        "Unexpected split overlap",
    )
    named = {x["origin"].encode(): x["id"] for x in selected}
    keys = [(named[k], *tests[k]) for k in named]
    dev_overlap, same = 0, 0
    counts = {}
    for part, where in (("train", train), ("dev", dev)):
        expected = archive[arm, q, part]
        require(digest(where) == expected["digest"], "Archive digest changed")
        # This direction scans target keys against independently built source sets.
        clients, phrases, raw, canonical = set(), set(), set(), set()
        needed_clients = {x[1] for x in keys}
        needed_ids = {x[3] for x in keys}
        needed_words = {x[4] for x in keys}
        needed_strings = {normalized(x[4]) for x in keys}
        files = set()
        n = 0
        for client, k, p, text in records(where):
            n += 1
            if k in named:
                files.add(named[k])
            if part == "train":
                if k in development:
                    dev_overlap += 1
                    same += int((client, k, p, text) == development[k])
                train_names.add(k)
            if client in needed_clients:
                clients.add(client)
            if p in needed_ids:
                phrases.add(p)
            if text in needed_words:
                raw.add(text)
            s = normalized(text)
            if s in needed_strings:
                canonical.add(s)
        checks = {
            "client": {f for f, c, _, _, _ in keys if c in clients and c},
            "sentence_id": {f for f, _, _, p, _ in keys if p in phrases and p},
            "normalized": {f for f, _, _, _, t in keys if normalized(t) in canonical},
            "file": files,
        }
        require(
            all(val == set(expected["matches"][k]) for k, val in checks.items())
            and n == expected["rows"],
            "Independent metadata match failed",
        )
        counts[part] = {
            "rows": n,
            "literal_text_matches": sum(t in raw for _, _, _, _, t in keys),
        }
    require(
        counts["train"]["rows"] == len(train_names),
        "Duplicate filename within train file",
    )
    return {
        "locale": q,
        "test_digest": digest(path),
        "official": {k: official[k] for k in ["train", "dev", "test", "validated"]},
        "mirror": {**counts, "test": {"rows": len(tests)}},
        "train_dev_files": dev_overlap,
        "train_dev_shared_four_fields": same,
        "train_test_files": len(train_names & tests.keys()),
        "test_dev_files": len(tests.keys() & development.keys()),
        "distinct_names": len(train_names | development.keys() | tests.keys()),
    }


def audit():
    from .sources import fetch

    source = fetch("overlap/release.json", RELEASE)
    d = json.loads(source.read_text())
    archive = keyed(
        json.loads((OUT / "overlap-records.json").read_text()), "arm", "panel", "split"
    )
    result = {"source": RELEASE, "release_digest": digest(source), "locales": []}
    for q in (*ACCOUNTS, *CV_PANELS):
        row = investigate(q, archive, d["locales"][q]["buckets"])
        print(
            q,
            row["official"]["train"],
            row["mirror"]["train"],
            row["train_dev_files"],
            row["train_test_files"],
            flush=True,
        )
        result["locales"].append(row)
    save_json(OUT / "archive-audit.json", result)


def restore(q, root, download):
    """Restore and recheck the metadata needed for an independent audit."""
    source = json.loads((BASE / "archive-audit.json").read_text())
    ref = keyed(source["locales"], "locale")[q]
    arm = "accounts" if q in ACCOUNTS else "panels"
    archive = keyed(
        json.loads((BASE / "overlap-records.json").read_text()), "arm", "panel", "split"
    )
    tasks = [
        (RELEASE, "overlap/release.json", source["release_digest"]),
        (CV + q + "/test.tsv", q + ".tsv", ref["test_digest"]),
    ]
    for part in ("train", "dev"):
        tasks.append(
            (
                CV + q + "/" + part + ".tsv",
                "overlap/" + arm + "-" + q + "-" + part + ".tsv",
                archive[arm, q, part]["digest"],
            )
        )
    for url, name, expected in tasks:
        where = root / name
        if download:
            where.parent.mkdir(exist_ok=True, parents=True)
            with (
                urllib.request.urlopen(url, timeout=120) as f,
                where.open("wb") as dest,
            ):
                shutil.copyfileobj(f, dest)
        require(digest(where) == expected, "Changed metadata " + name)
    return archive, ref


def check_one(q, cache=None):
    """Repeat an archive audit without weights, audio or machine-learning libraries."""
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder) if cache is None else cache
        archive, ref = restore(q, root, cache is None)
        official = json.loads((root / "overlap/release.json").read_text())["locales"][
            q
        ]["buckets"]
        result = investigate(q, archive, official, root)
        require(result == ref, "Published archive summary changed")
        print("Verified", q, "archive memberships and all four file digests.")
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--check",
        choices=[*ACCOUNTS, *CV_PANELS],
        help="Recheck a locale using public metadata. Uses the standard library only.",
    )
    p.add_argument(
        "--cached",
        action="store_true",
        help="Use the local selector cache instead of downloading data.",
    )
    a = p.parse_args()
    if a.check:
        check_one(a.check, ROOT if a.cached else None)
    else:
        audit()
