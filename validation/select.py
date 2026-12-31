"""Draw files for the three validation arms. Never read predictions or scores."""

import io
import json
import sys
import tarfile
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import soundfile as sf
from scipy.signal import resample_poly

from languages import chars, items
from sample2 import GROUPS, selected

from .sources import (
    ACCOUNTS,
    BASE,
    CV_PANELS,
    OUT,
    ROOT,
    SOUNDS,
    atomic,
    cv_meta,
    cv_tar,
    digest,
    dump,
    key,
    lines,
    mapping,
    sound_file,
    sounds,
)

ARMS = ("accounts", "sounds", "panels")


def read_pcm(path):
    a, sr = sf.read(path, dtype="int16")
    if sr != 16000 or a.ndim != 1:
        raise ValueError(f"Incorrect wave format {path}")
    return a.astype("<i2", copy=False).tobytes()


def convert(b):
    a, rate = sf.read(io.BytesIO(b), dtype="float32")
    if a.ndim == 2:
        a = a.mean(axis=1)
    if rate != 16000:
        a = resample_poly(a, 16000, rate)
    if not 16000 <= len(a) <= 29 * 16000:
        return None
    if not np.isfinite(a).all():
        raise ValueError("Non-finite audio")
    out = io.BytesIO()
    sf.write(out, a, 16000, format="WAV", subtype="PCM_16")
    return out.getvalue()


def prior():
    discovery = json.loads(Path("work/items.json").read_text())
    all_rows = (
        discovery
        + [r for q in mapping for r in items(q)]
        + [r for q in GROUPS for r in selected(q)]
    )
    pcm = set()
    for r in all_rows:
        f = Path("work") / r["file"]
        if digest(f.read_bytes()) != r["sha"]:
            raise ValueError("Earlier audio changed " + str(f))
        pcm.add(digest(read_pcm(f)))
    return pcm, {chars(r["ref"]) for r in all_rows if r["ref"]}


def prior_cv_clients():
    actors = pq.read_table("work/cv.parquet", columns=["client_id", "path"]).to_pylist()
    discovery = json.loads(Path("work/items.json").read_text())
    ids = {actors[r["index"]]["client_id"] for r in discovery if r["dataset"] == "cv"}
    ids.update(r["speaker"] for r in selected("cv"))
    # Cross-check the English mirror identifiers against all original filenames.
    en = {r["path"]: r["client_id"] for r in cv_meta("en")}
    if not all(en.get(Path(r["path"]).name) == r["client_id"] for r in actors):
        raise ValueError("The Common Voice mirrors have incompatible client IDs")
    for q in CV_PANELS:
        lookup = {r["path"]: r["client_id"] for r in cv_meta(q)}
        ids.update(lookup[r["origin"]] for r in items(q) + selected(q))
    return ids


class Cohort:
    def __init__(self, arm):
        self.arm = arm
        self.wav = ROOT / "audio"
        self.wav.mkdir(parents=True, exist_ok=True)
        self.waves, self.refs = prior()
        self.rows = []
        self.counts = {}
        self.speakers = {}
        if arm == "panels":
            for x in lines(ROOT / "accounts.jsonl"):
                self.waves.add(x["pcm"])
                self.refs.add(chars(x["text"]))

    def add(self, q, origin, text, payload, speaker=None, prompt=None, source=None):
        group = self.counts[q]
        canonical = chars(text)
        if self.arm != "sounds" and (not canonical or canonical in self.refs):
            group["empty_or_seen_text"] += 1
            return False
        wav = convert(payload())
        if wav is None:
            group["duration"] += 1
            return False
        pcm = digest(read_pcm(io.BytesIO(wav)))
        if pcm in self.waves:
            group["seen_pcm"] += 1
            return False
        self.waves.add(pcm)
        self.refs.add(canonical)
        if speaker:
            block = self.speakers.setdefault(speaker, len(self.speakers) + 1)
        else:
            block = None
        ident = f"{self.arm}-{q}-{1 + group['selected']:04d}"
        record = {
            "id": ident,
            "panel": q,
            "origin": origin,
            "source": source,
            "pcm": pcm,
            "audio": digest(wav),
            "samples": len(read_pcm(io.BytesIO(wav))) // 2,
            "block": block,
            "prompt": prompt,
            "text": text,
            "ref": digest(text.encode()),
            "normalized": digest(canonical.encode()),
        }
        path = self.wav / (ident + ".wav")
        if path.exists() and digest(path.read_bytes()) != record["audio"]:
            raise ValueError("Different selection in existing work cache " + ident)
        if not path.exists():
            path.write_bytes(wav)
        self.rows.append(record)
        group["selected"] += 1
        return True

    def accounts(self):
        excluded = prior_cv_clients()
        inputs = {q: cv_meta(q) for q in ACCOUNTS}
        shared = Counter(
            i for data in inputs.values() for i in {r["client_id"] for r in data}
        )
        for q, meta in inputs.items():
            clients = defaultdict(list)
            for r in meta:
                clients[r["client_id"]].append(r)
            stats = self.counts[q] = Counter(rows=len(meta), ids=len(clients))
            with tarfile.open(cv_tar(q), "r:") as t:
                index = {Path(m.name).name: m for m in t if m.isfile()}
                if {a["path"] for a in meta} != set(index):
                    raise ValueError("Common Voice test shard changed " + q)
                for who in sorted(clients, key=lambda x: key("person", q, x)):
                    if not who or who in excluded or shared[who] > 1:
                        stats["excluded_ids"] += 1
                        continue
                    usable = False
                    for a in sorted(
                        clients[who], key=lambda x: key("read", q, x["path"])
                    ):
                        sentence = a["sentence"]
                        if "<" in sentence or len(sentence.split()) < 3:
                            stats["short_or_markup"] += 1
                            continue
                        path = a["path"]
                        # Process all candidate accounts even at the cap to audit the
                        # eligibility count. Do not let unselected reads alter other locales.
                        if stats["selected"] >= 4096:
                            if not chars(sentence) or chars(sentence) in self.refs:
                                continue
                            wave = convert(t.extractfile(index[path]).read())
                            if (
                                wave is not None
                                and digest(read_pcm(io.BytesIO(wave))) not in self.waves
                            ):
                                stats["eligible_beyond_cap"] += 1
                                usable = True
                                break
                        elif self.add(
                            q,
                            path,
                            sentence,
                            lambda member=index[path]: t.extractfile(member).read(),
                            speaker=who,
                            source="cv17",
                        ):
                            excluded.add(who)
                            usable = True
                            break
                    if not usable:
                        stats["no_eligible_read"] += 1
            print(q, dict(stats), flush=True)

    def sounds(self):
        old = {"104089", "137", "18631"} | {
            x["origin"].split("-")[1] for x in selected("sounds")
        }
        seen = old.copy()
        for q in SOUNDS:
            meta = [r for r in sounds() if r["category"] == q]
            self.counts[q] = Counter(
                rows=len(meta),
                sources=len({r["src_file"] for r in meta}),
                prior=len({r["src_file"] for r in meta} & old),
            )
            for a in sorted(meta, key=lambda a: key(q, a["filename"])):
                if a["src_file"] in seen:
                    continue
                f = a["filename"]
                if self.add(q, f, "", sound_file(f).read_bytes, source="esc50"):
                    seen.add(a["src_file"])
            print(q, dict(self.counts[q]), flush=True)

    def finish(self):
        public = "".join(
            dump({k: v for k, v in r.items() if k != "text"}) + "\n" for r in self.rows
        )
        name = self.arm + ".jsonl"
        for old in [BASE / name, OUT / name]:
            if old.exists() and old.read_text() != public:
                raise ValueError("Validation manifest changed " + old.name)
        atomic(ROOT / name, "".join(dump(r) + "\n" for r in self.rows))
        atomic(OUT / name, public)
        atomic(
            OUT / (self.arm + "-counts.json"),
            json.dumps(self.counts, indent=2, sort_keys=True) + "\n",
        )
        print(self.arm, len(self.rows), digest(public.encode()), flush=True)


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ARMS:
        raise SystemExit("python -m validation.select accounts|sounds|panels")
    data = Cohort(sys.argv[1])
    if data.arm == "panels":
        from .panel import select

        select(data)
    else:
        getattr(data, data.arm)()
    data.finish()


if __name__ == "__main__":
    main()
