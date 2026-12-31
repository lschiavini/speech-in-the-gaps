"""Read pinned train/dev metadata locally. Never infer model training membership."""

import csv
import hashlib
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

from languages import chars

from .scoring import verify_inputs
from .sources import CV, CV_PANELS, ROOT, F, cv_meta, fetch, mapping
from .tables import OUT, groups, require, save_json

PARTS = ("train", "dev")


def download(args):
    arm, q, part = args
    label = arm + "-" + q + "-" + part + ".tsv"
    url = (
        CV + "transcript/" + q + "/" + part + ".tsv"
        if arm == "accounts" or q in CV_PANELS
        else F + mapping[q] + "/" + part + ".tsv"
    )
    return fetch("overlap/" + label, url)


def find_matches(targets, path, cv):
    index = defaultdict(lambda: defaultdict(list))
    results = {}
    metadata = {x["path"]: x for x in cv_meta(targets[0]["panel"])} if cv else {}

    def register(field, key, ident):
        if key:
            index[field][key].append(ident)

    for t in targets:
        key = t["id"]
        register("file", t["origin"], key)
        register("normalized", chars(t["text"]), key)
        if cv:
            row = metadata[t["origin"]]
            register("sentence_id", row["sentence_id"], key)
            register("client", row["client_id"], key)
        else:
            register("prompt", t["prompt"], key)
    for field in index:
        results[field] = set()

    def hit(field, value):
        if value and value in index[field]:
            results[field].update(index[field][value])

    n = 0
    with path.open("r", encoding="utf-8", newline="") as f:
        if cv:
            for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
                hit("file", r["path"])
                hit("normalized", chars(r["sentence"]))
                hit("sentence_id", r["sentence_id"])
                hit("client", r["client_id"])
                n += 1
        else:
            for row in f:
                parts = row.rstrip("\r\n").split("\t")
                require(len(parts) >= 4, "Malformed FLEURS metadata")
                hit("file", parts[1])
                hit("normalized", chars(parts[2]))
                hit("prompt", parts[0])
                n += 1
    require(n > 0, "Empty metadata")
    with path.open("rb") as f:
        sha = hashlib.file_digest(f, "sha256").hexdigest()
    return {
        "rows": n,
        "digest": sha,
        "selected": len(targets),
        "matches": {k: sorted(v) for k, v in results.items()},
    }


def scan():
    (ROOT / "overlap").mkdir(exist_ok=True)
    selected = {
        (a, q): group
        for a in ("accounts", "panels")
        for q, group in groups(verify_inputs(a).values(), "panel").items()
    }
    tasks = [(a, q, part) for (a, q) in selected if q != "si" for part in PARTS]
    out = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = {k: pool.submit(download, k) for k in tasks}
        for i, key in enumerate(tasks, 1):
            arm, q, part = key
            group = selected[arm, q]
            entry = find_matches(
                group, futures[key].result(), group[0]["source"] == "cv17"
            )
            print(
                i,
                arm,
                q,
                part,
                entry["rows"],
                {k: len(x) for k, x in entry["matches"].items()},
                flush=True,
            )
            out.append({"arm": arm, "panel": q, "split": part, **entry})
    save_json(OUT / "overlap-records.json", out)


if __name__ == "__main__":
    scan()
