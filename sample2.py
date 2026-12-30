"""Select disjoint follow-up recordings before scoring. Never export reference text."""

from languages_data import F, CV, request
from languages import W, R, items, panels, chars, sha
from datasets import pack
import csv, io, json, tarfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pyarrow.parquet as pq

ESC = "https://raw.githubusercontent.com/karolpiczak/ESC-50/33c8ce9eb2cf0b1c2f8bcf322eb349b6be34dbb6/"
OTHER = ("cv", "ted")
GROUPS = sorted(panels) + list(OTHER) + ["sounds"]


def rank(q, s):
    return sha(f"1729:{q}:{s}".encode())


def selected(q):
    return json.loads((W / f"pool-{q}.json").read_text())


def archive(q):
    cfg = panels[q]
    if cfg:
        txt = request(F + cfg + "/test.tsv").content.decode()
        refs = {
            r[1]: (r[2], "", r[0])
            for r in (x.split("\t") for x in txt.splitlines())
            if len(r) > 3
        }
        url = F + cfg + "/audio/test.tar.gz"
    else:
        txt = request(CV + "transcript/" + q + "/test.tsv").content.decode()
        refs = {
            r["path"]: (r["sentence"], r.get("client_id", ""), "")
            for r in csv.DictReader(
                io.StringIO(txt), delimiter="\t", quoting=csv.QUOTE_NONE
            )
        }
        url = CV + f"audio/{q}/test/{q}_test_0.tar"
    with request(url, stream=True) as r, tarfile.open(fileobj=r.raw, mode="r|*") as tar:
        for m in tar:
            key = Path(m.name).name
            if key in refs and m.isfile():
                ref, speaker, prompt = refs[key]
                yield key, ref, tar.extractfile(m).read(), speaker, prompt


def parquet(q, old):
    f = pq.ParquetFile(W / ("sinhala.parquet" if q == "si" else q + ".parquet"))
    col = {"ted": "speaker_id", "cv": "client_id"}.get(q)
    if col:
        actors = f.read(columns=[col]).column(0).to_pylist()
        banned = {actors[a["index"]] for a in old if a["dataset"] == q}
    i = -1
    for batch in f.iter_batches(32):
        for row in batch.to_pylist():
            i += 1
            if col and actors[i] in banned:
                continue
            ref = row["text" if q == "ted" else "sentence"]
            if not ref or "<" in ref or "ignore_time" in ref:
                continue
            if col and len(ref.split()) < 3:
                continue
            yield str(i), ref, row["audio"]["bytes"], str(actors[i]) if col else "", ""


def more(q, old, known, refs):
    limit = 36 if q in ("en", "pt", "it") else 24 if q in OTHER else 12
    src = parquet(q, old) if q in (*OTHER, "si") else archive(q)
    pool = []
    seen = set()
    speakers = set()
    for key, ref, b, speaker, prompt in src:
        norm = chars(ref)
        if (
            not norm
            or norm in refs
            or norm in seen
            or (q in OTHER and speaker in speakers)
        ):
            continue
        a = pack("pool-" + q, len(pool), b, ref, speaker)
        if not a or a["sha"] in known:
            continue
        pool.append(a | dict(origin=key, panel=q, prompt=prompt))
        seen.add(norm)
        speakers.add(speaker)
        if len(pool) == 2 * limit:
            break
    if len(pool) < limit and q != "ted":
        raise ValueError((q, len(pool)))
    if not pool:
        raise ValueError("empty group " + q)
    picked = sorted(pool, key=lambda x: rank(q, x["origin"]))[
        : limit if q in OTHER else len(pool)
    ]
    return [
        a | dict(split="primary" if i < limit else "reserve")
        for i, a in enumerate(picked)
    ]


def sounds():
    meta = csv.DictReader(io.StringIO(request(ESC + "meta/esc50.csv").text))
    sources = {"104089", "137", "18631"}
    batch = []
    rows = list(meta)
    for label in ("typing", "clapping", "breathing"):
        k = 0
        for a in sorted(rows, key=lambda a: rank(label, a["filename"])):
            if (
                a["category"] != ("keyboard_typing" if label == "typing" else label)
                or a["src_file"] in sources
            ):
                continue
            b = request(ESC + "audio/" + a["filename"]).content
            x = pack("pool-" + label, k, b, "")
            if not x:
                continue
            batch.append(x | dict(panel=label, origin=a["filename"]))
            sources.add(a["src_file"])
            k += 1
            if k == 10:
                break
    return batch


def prepare():
    old = json.loads((W / "items.json").read_text()) + [
        a for q in panels for a in items(q)
    ]
    known = {x["sha"] for x in old}
    refs = {chars(x["ref"]) for x in old}

    def sample(q):
        path = W / f"pool-{q}.json"
        if path.exists() and (q != "sounds" or len(selected(q)) == 30):
            return
        for retry in range(4):
            try:
                data = sounds() if q == "sounds" else more(q, old, known, refs)
                path.with_suffix(".tmp").write_text(
                    json.dumps(data, ensure_ascii=False)
                )
                path.with_suffix(".tmp").replace(path)
                print(q, len(data), flush=True)
                return
            except Exception as err:
                print(q, type(err).__name__, str(err).split("?")[0][:120], flush=True)
                if retry == 3:
                    raise
                time.sleep(3 * (1 + retry))

    with ThreadPoolExecutor(5) as ex:
        list(ex.map(sample, GROUPS))
    out = []
    for q in GROUPS:
        batch = selected(q)
        if q in OTHER:
            assert len(set(x["speaker"] for x in batch)) == len(batch)
        blocks = {}
        for x in batch:
            assert (
                sha((W / x["file"]).read_bytes()) == x["sha"] and x["sha"] not in known
            )
            known.add(x["sha"])
            if q != "sounds":
                assert chars(x["ref"]) not in refs
                refs.add(chars(x["ref"]))
            block = (
                blocks.setdefault(x["speaker"], len(blocks) + 1)
                if x["speaker"]
                else None
            )
            out.append(
                dict(
                    split=x.get("split", "primary"),
                    block=block,
                    prompt=x.get("prompt", ""),
                    file=x["file"],
                    panel=x["panel"],
                    audio=x["sha"],
                    ref=sha(x["ref"].encode()),
                    seconds=x["seconds"],
                    origin=x["origin"],
                )
            )
    name = "pool-manifest.json"
    orig = Path("evidence") / name
    if orig.exists() and json.loads(orig.read_text()) != out:
        raise ValueError("Follow-up inputs changed")
    (R / name).write_text(json.dumps(out, indent=1))
    print("verified", len(out))


if __name__ == "__main__":
    prepare()
