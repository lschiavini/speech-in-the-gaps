"""Compare a second Portuguese CV17 distribution with the frozen test roster.

A metadata check only. Original cohorts, model calls and endpoints do not change.
"""

import argparse
import hashlib
import json
import re
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import sleep

import pyarrow as pa
import pyarrow.parquet as pq
import requests

from .archive_audit import CV, ROOT, digest, normalized, records, restore
from .tables import BASE, OUT, json_lines, require, save_json

REV = "34f78a43893414e7b6e271ba94c1d5e05f18b239"
URL = (
    "https://huggingface.co/datasets/fixie-ai/common_voice_17_0/resolve/" + REV + "/pt/"
)


def request(s, name, portion):
    for i in range(6):
        try:
            with s.get(
                URL + name,
                headers={"Range": "bytes=" + portion, "Accept-Encoding": "identity"},
                stream=True,
                timeout=(15, 50),
            ) as r:
                r.raise_for_status()
                match = re.fullmatch(
                    r"bytes (\d+)-(\d+)/(\d+)", r.headers.get("Content-Range", "")
                )
                if r.status_code != 206 or not match:
                    raise RuntimeError("Server did not provide the requested range")
                lo, hi, size = map(int, match.groups())
                if portion.startswith("-"):
                    require(
                        hi == size - 1 and hi + 1 - lo == int(portion[1:]),
                        "Incorrect footer",
                    )
                else:
                    require(f"{lo}-{hi}" == portion, "Incorrect range")
                chunk = r.content
                if len(chunk) != hi + 1 - lo:
                    raise OSError("Incomplete byte range")
                return lo, chunk, size
        except requests.RequestException, OSError:
            if i == 5:
                raise RuntimeError(
                    "Could not download metadata " + name + " " + portion
                ) from None
            sleep(2**i)


def sparse(name, cache):
    """Fetch only the footer and ranges needed for filenames, IDs and text.

    Unrequested portions of this temporary Parquet file are sparse holes.
    No audio column is decoded. Never use this cache as a source of audio.
    """
    where = cache / name
    if where.exists():
        return where
    with requests.Session() as s:
        path = where.with_suffix(".part")
        pos, tail, size = request(s, name, "-196608")
        md = pq.read_metadata(pa.BufferReader(tail))
        blocks = []
        for j in range(md.num_row_groups):
            row = md.row_group(j)
            cols = [row.column(k) for k in range(md.num_columns)]

            def span(c):
                off = c.dictionary_page_offset or c.data_page_offset
                return off, off + c.total_compressed_size

            require(
                [c.path_in_schema for c in cols[:5]]
                == ["client_id", "path", "audio.bytes", "audio.path", "sentence"],
                "Unexpected Parquet layout",
            )
            blocks.append((span(cols[0])[0], span(cols[1])[1]))
            blocks.append(span(cols[4]))
        ranges = []
        for a, b in sorted(blocks):
            if ranges and 0 <= a - ranges[-1][1] < 250000:
                ranges[-1] = (ranges[-1][0], b)
            else:
                ranges.append((a, b))
        with path.open("wb") as f:
            f.write(b"PAR1")
            f.seek(pos)
            f.write(tail)
            for a, b in ranges:
                if a >= pos:
                    continue
                lo, buf, total = request(s, name, f"{a}-{min(pos, b) - 1}")
                require(total == size, "File size changed")
                f.seek(lo)
                f.write(buf)
        table = pq.read_table(
            path, columns=["client_id", "path", "sentence"], use_threads=False
        )
        require(table.num_rows == md.num_rows, "Row count changed")
        path.replace(where)
        print(name, table.num_rows, flush=True)
    return where


def getall(cache):
    cache.mkdir(exist_ok=True, parents=True)
    names = [
        f"{p}-{i:05}-of-00008.parquet"
        for i in range(8)
        for p in ["test", "train", "validation"]
    ]
    with ThreadPoolExecutor(4) as ex:
        return list(ex.map(lambda name: sparse(name, cache), names))


def read_columns(paths):
    seen = {}
    checks = {}
    for path in sorted(paths):
        rows = pq.read_table(
            path, columns=["path", "client_id", "sentence"], use_threads=False
        ).to_pylist()
        digest = hashlib.sha256()
        for r in rows:
            k = Path(r["path"]).name.encode()
            require(
                k not in seen and k.startswith(b"common_voice_pt_"),
                "Bad or repeated Portuguese filename",
            )
            seen[k] = (r["client_id"].encode(), r["sentence"].encode())
            for field in (k, *seen[k]):
                digest.update(len(field).to_bytes(8, "big"))
                digest.update(field)
        checks[path.name] = {"rows": len(rows), "metadata": digest.hexdigest()}
    return seen, checks


def partition_identity(root):
    """Check identity of whole TSV data rows, including trailing columns."""
    validated = root / "overlap/pt-validated.tsv"
    if not validated.exists():
        with requests.get(
            CV + "pt/validated.tsv", stream=True, timeout=(30, 120)
        ) as resp:
            resp.raise_for_status()
            temp = validated.with_suffix(".part")
            with temp.open("wb") as out:
                for block in resp.iter_content(1048576):
                    out.write(block)
            temp.replace(validated)
    checksum = digest(validated)
    require(
        checksum == "8db2826c95992332a70754f7113bec54db35898102a237b8c76061039b52beba",
        "Portuguese validated source changed",
    )

    def raw(path):
        with path.open("rb") as f:
            header = next(f)
            rows = f.readlines()
        data = set(rows)
        require(len(data) == len(rows), "Repeated byte-identical metadata rows")
        return header, data

    h, v = raw(validated)
    a, t = raw(root / "overlap/accounts-pt-train.tsv")
    b, x = raw(root / "pt.tsv")
    require(
        h == a == b and not (t & x) and v == t | x,
        "Train and test do not partition validated",
    )
    return {
        "digest": checksum,
        "validated": len(v),
        "train": len(t),
        "test": len(x),
        "row_difference": len(v.symmetric_difference(t | x)),
    }


def compare(root, download):
    _, ref = restore("pt", root, download)
    files = getall(root / "other")
    selected = {
        x["origin"].encode(): x["id"]
        for x in json_lines(BASE / "accounts.jsonl")
        if x["panel"] == "pt"
    }
    result = {
        "revision": REV,
        "fsicoli_partition": partition_identity(root),
        "selected": len(selected),
        "partitions": {},
        "shards": {},
    }
    seen = set()
    for part, prefix in (("test", "test"), ("train", "train"), ("dev", "validation")):
        rows, sums = read_columns([p for p in files if p.name.startswith(prefix + "-")])
        result["shards"].update(sums)
        require(
            len(sums) == 8 and len(rows) == ref["official"][part],
            "Unconfirmed partition size",
        )
        require(
            not seen.intersection(rows), "Repeated filenames across second distribution"
        )
        seen.update(rows)
        p = root / ("pt.tsv" if part == "test" else f"overlap/accounts-pt-{part}.tsv")
        mirror = {k: (c, t, s) for c, k, s, t in records(p)}
        matched = {k for k, v in rows.items() if k in mirror and mirror[k][:2] == v}
        require(
            len(mirror) == ref["mirror"][part]["rows"] and len(matched) == len(rows),
            "The two distributions differ in name, client ID or sentence",
        )
        info = {
            "rows": len(rows),
            "same_three_fields": len(matched),
            "extra_in_first": len(mirror) - len(rows),
        }
        result["partitions"][part] = info
        if part == "test":
            require(
                selected.keys() <= rows.keys(),
                "Test filenames missing in second distribution",
            )
            keys = {selected[k]: mirror[k] for k in selected}
            continue
        # Sentence IDs are available only in the first distribution. Link via
        # the verified match of filename, exact sentence and client identifier.
        clients = {c for c, t in rows.values()}
        literal = {t for c, t in rows.values()}
        clean = {normalized(t) for t in literal}
        sentences = {mirror[k][2] for k in rows}
        info["matches"] = {
            "file": sorted(selected[k] for k in rows if k in selected),
            "client": sorted(i for i, (c, t, s) in keys.items() if c and c in clients),
            "literal": sorted(i for i, (c, t, s) in keys.items() if t in literal),
            "normalized": sorted(
                i for i, (c, t, s) in keys.items() if normalized(t) in clean
            ),
            "linked_sentence_id": sorted(
                i for i, (c, t, s) in keys.items() if s and s in sentences
            ),
        }
    return result


def run(cached, check):
    with tempfile.TemporaryDirectory() as folder:
        data = compare(ROOT if cached else Path(folder), not cached)
    if check:
        expected = json.loads((BASE / "pt-partitions.json").read_text())
        require(data == expected, "Portuguese cross-distribution metadata changed")
    else:
        save_json(OUT / "pt-partitions.json", data)
    print(
        "Compared the second Portuguese distribution with the first and checked split sizes."
    )
    print(json.dumps(data["partitions"], indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--cached", action="store_true", help="Reuse local metadata in work/validation."
    )
    p.add_argument("--check", action="store_true", help="Check the released evidence.")
    a = p.parse_args()
    run(a.cached, a.check)
