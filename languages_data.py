"""Read only the test recordings needed, in archive order."""

import io, tarfile, csv, time, json, requests, hashlib, subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from datasets import pack

F = "https://huggingface.co/datasets/google/fleurs/resolve/70bb2e84b976b7e960aa89f1c648e09c59f894dd/data/"
CV = "https://huggingface.co/datasets/fsicoli/common_voice_17_0/resolve/8262c16bf297c87a9cd88c51997c4758ed7a8ba2/"
mapping = json.loads(Path("locales.json").read_text()) | {"kmr": None, "nn-NO": None}


def request(url, **kw):
    r = requests.get(url, timeout=90, **kw)
    r.raise_for_status()
    return r


def get(q):
    dest = Path("work") / ("lang-" + q + ".json")
    if dest.exists():
        return
    cfg = mapping[q]
    if cfg:
        text = request(F + cfg + "/test.tsv").content.decode("utf8")
        refs = {
            r[1]: r[2]
            for r in (ln.split("\t") for ln in text.splitlines())
            if len(r) > 3
        }
        url = F + cfg + "/audio/test.tar.gz"
    else:
        text = request(CV + "transcript/" + q + "/test.tsv").content.decode("utf8")
        refs = {
            r["path"]: r["sentence"]
            for r in csv.DictReader(
                io.StringIO(text), delimiter="\t", quoting=csv.QUOTE_NONE
            )
        }
        url = CV + f"audio/{q}/test/{q}_test_0.tar"
    items = []
    with request(url, stream=True) as r, tarfile.open(fileobj=r.raw, mode="r|*") as t:
        for member in t:
            key = Path(member.name).name
            if key not in refs or not refs[key].strip() or not member.isfile():
                continue
            b = t.extractfile(member).read()
            a = pack("lang-" + q, len(items), b, refs[key])
            if a:
                items.append(a | dict(origin=key))
            if len(items) >= 12:
                break
    if len(items) != 12:
        raise ValueError((q, len(items)))
    dest.write_text(json.dumps(items, ensure_ascii=False))
    print(q, len(items), flush=True)


def safe(q):
    for i in range(3):
        try:
            return get(q)
        except Exception as e:
            print(q, str(e)[:140], flush=True)
            time.sleep(3 + i)


if __name__ == "__main__":
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(safe, [q for q in mapping if q != "si"]))


def sinhala():
    import pyarrow.parquet as pq

    path = Path("work/sinhala.parquet")
    if not path.exists():
        subprocess.run(
            [
                "curl",
                "-fsSL",
                "--retry",
                "3",
                "https://huggingface.co/datasets/Ransaka/SinhalaASR-test/resolve/59ba8f8c451fc20f83ce1d06f2c6c49e075def02/data/test-00000-of-00005.parquet",
                "-o",
                str(path),
            ],
            check=True,
        )
    out = []
    for i, a in enumerate(next(pq.ParquetFile(path).iter_batches(100)).to_pylist()):
        x = pack("lang-si", len(out), a["audio"]["bytes"], a["sentence"])
        if x and a["sentence"].strip():
            out.append(x | dict(origin=str(i)))
        if len(out) == 12:
            break
    assert len(out) == 12
    Path("work/lang-si.json").write_text(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    sinhala()
