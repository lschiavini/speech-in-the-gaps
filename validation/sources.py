"""Fetch only pinned test material. Audio and client identifiers stay under work/."""

import csv
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import sleep

import requests

from languages_data import CV, F, mapping
from sample2 import ESC

ROOT = Path("work/validation")
BASE = Path("evidence/validation")
OUT = Path("results/validation")
ACCOUNTS = ("en", "it", "pt")
SOUNDS = ("keyboard_typing", "clapping", "breathing")
CV_PANELS = sorted(q for q, cfg in mapping.items() if not cfg and q != "si")
SEED = 31012027


def digest(b):
    return hashlib.sha256(b).hexdigest()


def key(*parts):
    return digest(":".join(map(str, (SEED, *parts))).encode())


def lines(path):
    with path.open() as f:
        for line in f:
            yield json.loads(line)


def dump(x):
    return json.dumps(
        x, sort_keys=True, separators=(",", ":"), allow_nan=False, ensure_ascii=False
    )


def atomic(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text)
    tmp.replace(path)


def fetch(name, url):
    path = ROOT / name
    if path.is_file() and path.stat().st_size:
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".part")
    for attempt in range(5):
        try:
            with requests.get(url, stream=True, timeout=(30, 120)) as r:
                r.raise_for_status()
                length = r.headers.get("content-length")
                with tmp.open("wb") as f:
                    for block in r.iter_content(1024 * 1024):
                        f.write(block)
                if not tmp.stat().st_size or (
                    length
                    and not r.headers.get("content-encoding")
                    and tmp.stat().st_size != int(length)
                ):
                    raise OSError("incomplete file")
            tmp.replace(path)
            return path
        except (OSError, requests.RequestException) as error:
            if attempt == 4:
                raise RuntimeError(
                    f"could not retrieve {name}: {type(error).__name__}"
                ) from None
            delay = 2 ** (attempt + 2)
            response = getattr(error, "response", None)
            if response is not None and response.status_code == 429:
                retry = response.headers.get("retry-after", "")
                delay = max(delay, int(retry) if retry.isdigit() else 60)
            print("Retry", name, type(error).__name__, "in", delay, flush=True)
            sleep(delay)


def cv_meta(q):
    path = fetch(q + ".tsv", CV + f"transcript/{q}/test.tsv")
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))


def cv_tar(q):
    return fetch(q + ".tar", CV + f"audio/{q}/test/{q}_test_0.tar")


def fleurs_meta(q):
    cfg = mapping[q]
    path = fetch(cfg + ".tsv", F + cfg + "/test.tsv")
    return [
        a for line in path.read_text().splitlines() if len(a := line.split("\t")) >= 4
    ]


def fleurs_tar(q):
    cfg = mapping[q]
    return fetch(cfg + ".tar.gz", F + cfg + "/audio/test.tar.gz")


def sounds():
    path = fetch("esc50.csv", ESC + "meta/esc50.csv")
    with path.open() as f:
        meta = list(csv.DictReader(f))
    return [x for x in meta if x["category"] in SOUNDS]


def sound_file(origin):
    return fetch("esc/" + origin, ESC + "audio/" + origin)


def prefetch():
    """Optional prefetch. The selector also needs these sources individually."""
    for q in (*ACCOUNTS, *CV_PANELS):
        print(q, len(cv_meta(q)), flush=True)
    earlier = {"104089", "137", "18631"} | {
        x["origin"].split("-")[1]
        for x in json.loads(Path("work/pool-sounds.json").read_text())
    }
    with ThreadPoolExecutor(3) as pool:
        list(
            pool.map(
                sound_file,
                [a["filename"] for a in sounds() if a["src_file"] not in earlier],
            )
        )
    print("Nominal environmental controls ready", flush=True)
    for q in ACCOUNTS:
        print(q, cv_tar(q).stat().st_size, flush=True)
    for q in sorted(mapping):
        if mapping[q]:
            print(q, len(fleurs_meta(q)), flush=True)


if __name__ == "__main__":
    prefetch()
