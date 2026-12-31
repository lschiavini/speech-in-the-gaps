"""Exploratory field agreement census. Requires text metadata, never audio or models."""

import argparse
import hashlib
import json
import re
import tempfile
import urllib.request
from collections import Counter
from functools import lru_cache
from pathlib import Path

from .archive_audit import ROOT, normalized
from .tables import BASE, OUT, groups, json_lines, keyed, read_csv, require, write_csv

SOURCE = "https://huggingface.co/datasets/google/fleurs/resolve/70bb2e84b976b7e960aa89f1c648e09c59f894dd/data/"
SPLITS = ("test", "dev", "train")


@lru_cache(maxsize=1)
def normalizer():
    from whisper_normalizer.english import EnglishTextNormalizer

    return EnglishTextNormalizer()


@lru_cache(maxsize=12000)
def word_views(text):
    s = text.replace("’", "'").replace("—", " ").replace("–", " ")
    clean = normalizer()
    old = tuple(clean(s).strip().split())
    held = tuple(clean(s.replace("(", " ").replace(")", " ")).strip().split())
    kept = tuple(x for x in held if any(c.isalnum() for c in x))
    return old, held, kept


def census(rows, english, verify=False):
    seen = set()
    issues = Counter()
    affected = {}

    def record(name, prompt, diff):
        empty = affected.setdefault(name, set())
        if diff:
            issues[name] += 1
            empty.add(prompt)

    for prompt, path, raw, other in rows:
        seen.add(prompt)
        a, b = normalized(raw.encode()), normalized(other.encode())
        record("character", prompt, a != b)
        record("empty_character", prompt, not a or not b)
        if english:
            v, w = word_views(raw), word_views(other)
            if verify:
                from .scoring import old_words, words

                for t, z in [(raw, v), (other, w)]:
                    require(
                        old_words(t) == z[0] and words(t) == z[2],
                        "Different English scoring implementations",
                    )
            for name, x, y in zip(
                ("legacy", "parentheses", "lexical"), v, w, strict=True
            ):
                record(name, prompt, x != y)
    result = {"readings": len(rows), "prompts": len(seen)}
    for name in ("character", "empty_character", "legacy", "parentheses", "lexical"):
        result[name] = issues[name] if name in affected else ""
        result[name + "_prompts"] = len(affected[name]) if name in affected else ""
    return result


def report(root, download, only=None, verify=False):
    panels = groups(json_lines(BASE / "panels.jsonl"), "panel")
    audit = keyed(
        json.loads((BASE / "overlap-records.json").read_text()), "arm", "panel", "split"
    )
    for q, cohort in sorted(panels.items()):
        source = cohort[0]["source"]
        if source in ("sinhala", "cv17") or (only and q != only):
            continue
        for split in SPLITS:
            path = root / (
                source + ".tsv"
                if split == "test"
                else f"overlap/panels-{q}-{split}.tsv"
            )
            if download:
                path.parent.mkdir(exist_ok=True, parents=True)
                with urllib.request.urlopen(
                    f"{SOURCE}{source}/{split}.tsv", timeout=120
                ) as r:
                    path.write_bytes(r.read())
            content = path.read_bytes()
            digest = hashlib.sha256(content).hexdigest()
            rows = [s.split("\t")[:4] for s in content.decode().splitlines()]
            require(all(len(x) == 4 for x in rows), "Unparsed FLEURS metadata")
            desc = {"panel": q, "source": source, "split": split, "digest": digest}
            if split != "test":
                prior = audit["panels", q, split]
                require(
                    digest == prior["digest"] and len(rows) == prior["rows"],
                    "Partition mismatch",
                )
            yield {**desc, "subset": "all", **census(rows, q == "en", verify)}
            if split == "test":
                chosen = {x["origin"]: x for x in cohort}
                batch = [x for x in rows if x[1] in chosen]
                require(
                    len(batch) == len(chosen) == len({x[1] for x in batch})
                    and all(
                        hashlib.sha256(x[2].encode()).hexdigest() == chosen[x[1]]["ref"]
                        and x[0] == chosen[x[1]]["prompt"]
                        for x in batch
                    ),
                    "Mismatched validation rows",
                )
                yield {**desc, "subset": "study", **census(batch, q == "en", verify)}


def validate(raw=BASE):
    """Check counts, split identity and agreement with the earlier metadata audit."""
    records = read_csv(raw / "field-inventory.csv")
    rows = keyed(records, "panel", "split", "subset")
    panels = groups(json_lines(raw / "panels.jsonl"), "panel")
    earlier = keyed(
        json.loads((raw / "overlap-records.json").read_text()), "arm", "panel", "split"
    )
    changed = json.loads((raw / "source-audit.json").read_text())["fleurs"][
        "changed_character_targets"
    ]
    expected = set()
    for q, cohort in panels.items():
        cfg = cohort[0]["source"]
        if cfg in ("sinhala", "cv17"):
            continue
        for split, subset in [
            ("test", "all"),
            ("dev", "all"),
            ("train", "all"),
            ("test", "study"),
        ]:
            key = q, split, subset
            expected.add(key)
            r = rows[key]
            require(
                cfg == r["source"] and re.fullmatch("[0-9a-f]{64}", r["digest"]),
                "Changed source",
            )
            if split != "test":
                ref = earlier["panels", q, split]
                require(
                    ref["digest"] == r["digest"] and ref["rows"] == int(r["readings"]),
                    "Different FLEURS release",
                )
            if subset == "study":
                require(
                    len(cohort) == int(r["readings"]) == int(r["prompts"])
                    and changed.get(q, 0) == int(r["character"])
                    and rows[q, "test", "all"]["digest"] == r["digest"],
                    "Selection mismatch",
                )
            require(0 < int(r["prompts"]) <= int(r["readings"]), "Bad prompt count")
            for k in (
                "legacy",
                "parentheses",
                "lexical",
                "character",
                "empty_character",
            ):
                if q != "en" and k in ("legacy", "parentheses", "lexical"):
                    require(
                        r[k] == r[k + "_prompts"] == "",
                        "English normalization outside English",
                    )
                    continue
                require(
                    0 <= int(r[k + "_prompts"]) <= min(int(r["prompts"]), int(r[k]))
                    and int(r[k]) <= int(r["readings"])
                    and (int(r[k]) == 0) == (int(r[k + "_prompts"]) == 0)
                    and (
                        subset != "study" or int(r[k]) <= int(rows[q, "test", "all"][k])
                    ),
                    "Invalid reference field counts",
                )
    require(
        set(rows) == expected and len(rows) == 272,
        "Missing or extra reference field checks",
    )
    return rows


def run(cached, only, verify):
    with tempfile.TemporaryDirectory() as d:
        entries = list(report(ROOT if cached else Path(d), not cached, only, verify))
    if only:
        expected = [
            r for r in read_csv(BASE / "field-inventory.csv") if r["panel"] == only
        ]
        require(
            len(entries) == 4
            and expected == [{k: str(v) for k, v in r.items()} for r in entries],
            "Reference census changed",
        )
        print("Verified", only, "all three metadata files and reference counts")
        for r in entries:
            print(
                r["split"],
                r["subset"],
                r["readings"],
                "readings,",
                r["character"],
                "character disagreements",
                str(r["lexical"]) + " revised word disagreements"
                if only == "en"
                else "",
            )
    else:
        require(len(entries) == 68 * 4, "Expected 68 FLEURS panels")
        write_csv(OUT / "field-inventory.csv", entries)
        print("Verified all 204 FLEURS metadata files.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--cached",
        action="store_true",
        help="Use local metadata from validation-inputs.",
    )
    p.add_argument(
        "--check",
        help="Check a published FLEURS panel using only its three metadata files.",
    )
    p.add_argument(
        "--verify-scorer",
        action="store_true",
        help="Cross-check the study's installed scorer on English.",
    )
    opt = p.parse_args()
    run(opt.cached, opt.check, opt.verify_scorer)
