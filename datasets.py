from engine import *
import requests, pyarrow.parquet as pq, io
from scipy.signal import resample_poly
from concurrent.futures import ThreadPoolExecutor


def get(url, **kw):
    r = requests.get(url, timeout=60, **kw)
    r.raise_for_status()
    return r


def pack(q, i, b, ref, sp=""):
    x, s = sf.read(io.BytesIO(b), dtype="float32")
    if x.ndim > 1:
        x = x.mean(1)
    if s != 16000:
        x = resample_poly(x, 16000, s)
    if not 1 <= len(x) / 16000 <= 29:
        return
    f = f"{q}-{i}.wav"
    sf.write(W / f, x, 16000)
    return dict(
        dataset=q,
        index=i,
        file=f,
        seconds=len(x) / 16000,
        sha=sha((W / f).read_bytes()),
        ref=ref,
        speaker=sp,
    )


def server(q):
    cfg = "ihm" if q == "ami" else q
    ds = "edinburghcstr/ami" if q == "ami" else "openslr/librispeech_asr"
    rr = get(
        "https://datasets-server.huggingface.co/first-rows",
        params=dict(dataset=ds, config=cfg, split="test"),
    ).json()["rows"]

    def one(row):
        a = row["row"]
        if len(a["text"].split()) < 3:
            return
        return pack(
            q,
            row["row_idx"],
            get(a["audio"][0]["src"]).content,
            a["text"],
            str(a["speaker_id"]),
        )

    with ThreadPoolExecutor(4) as pool:
        return [v for v in pool.map(one, rr[:32]) if v][:12]


def parquet(q):
    found = []
    p = pq.ParquetFile(W / (q + ".parquet"))
    for i, a in enumerate(next(p.iter_batches(64)).to_pylist()):
        ref = a.get("text", a.get("sentence", a.get("transcription")))
        if len(ref.split()) < 3 or "ignore_time" in ref or "<" in ref:
            continue
        v = pack(q, i, a["audio"]["bytes"], ref, str(a.get("speaker_id", "")))
        if v:
            found.append(v)
        if len(found) == 12:
            break
    return found


def noise():
    for q, f in [
        ("clapping", "1-104089-A-22"),
        ("typing", "1-137-A-32"),
        ("breathing", "1-18631-A-23"),
    ]:
        yield pack(
            q,
            0,
            get(
                "https://raw.githubusercontent.com/karolpiczak/ESC-50/33c8ce9eb2cf0b1c2f8bcf322eb349b6be34dbb6/audio/"
                + f
                + ".wav"
            ).content,
            "",
        )


if __name__ == "__main__":
    items = list(noise())
    for q in ["clean", "other", "ami", "cv", "ted", "en_us", "pt_br"]:
        batch = server(q) if q in ["clean", "other", "ami"] else parquet(q)
        print(q, len(batch), flush=True)
        items += batch
    (W / "items.json").write_text(json.dumps(items))
    (R / "manifest.json").write_text(
        json.dumps(
            [
                {k: v for k, v in a.items() if k not in ("speaker", "ref")}
                | {"ref_sha": sha(a["ref"].encode())}
                for a in items
            ],
            indent=1,
        )
    )
