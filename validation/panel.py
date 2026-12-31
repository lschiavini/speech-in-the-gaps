"""Select a new cross-archive sample. No model outputs are used."""

import json
import os
import tarfile
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pyarrow.parquet as pq

from languages import items
from sample2 import selected

from .sources import (
    CV_PANELS,
    ROOT,
    atomic,
    cv_meta,
    cv_tar,
    digest,
    dump,
    fleurs_meta,
    fleurs_tar,
    key,
    mapping,
)


def archive(q):
    if mapping[q]:
        return fleurs_tar(q)
    if q in CV_PANELS:
        return cv_tar(q)
    if q == "si":
        return Path("work/sinhala.parquet")
    raise ValueError(q)


def fleur_sample(cohort, q, path):
    by_prompt = defaultdict(list)
    prev = {r["origin"] for r in items(q) + selected(q)}
    meta = fleurs_meta(q)
    if not prev.issubset({r[1] for r in meta}):
        raise ValueError("FLEURS name not found " + q)
    old_ids = {r[0] for r in meta if r[1] in prev}
    for prompt, name, raw, alternate, *_ in meta:
        if prompt not in old_ids:
            by_prompt[prompt].append((name, raw))
    stats = cohort.counts[q] = Counter(
        rows=len(meta), prior_prompts=len(old_ids), available_prompts=len(by_prompt)
    )
    ordered = sorted(by_prompt, key=lambda x: key("prompt", q, x))
    # Index the archive independently of tar order. Keep the audio of eligible
    # readings only in memory until the panel is complete.
    names = {a[0] for group in by_prompt.values() for a in group}
    data = {}
    with tarfile.open(path, mode="r|gz") as t:
        for m in t:
            k = Path(m.name).name
            if k in names and m.isfile():
                if k in data:
                    raise ValueError("Duplicate FLEURS archive name " + q)
                data[k] = t.extractfile(m).read()
    if names != set(data):
        raise ValueError("Missing FLEURS readings " + q)
    for prompt in ordered:
        for origin, text in sorted(
            by_prompt[prompt], key=lambda a: key("read", q, a[0])
        ):
            if cohort.add(
                q,
                origin,
                text,
                lambda origin=origin: data[origin],
                prompt=prompt,
                source=mapping[q],
            ):
                break
        if stats["selected"] == 48:
            break


def cv_sample(cohort, q, path):
    meta = cv_meta(q)
    speakers = defaultdict(list)
    with tarfile.open(path, mode="r:") as t:
        idx = {Path(a.name).name: a for a in t if a.isfile()}
        for a in meta:
            if a["path"] in idx and a["client_id"]:
                speakers[a["client_id"]].append(a)
        stats = cohort.counts[q] = Counter(
            rows=len(meta), archive_files=len(idx), ids=len(speakers)
        )
        for group in speakers.values():
            group.sort(key=lambda x: key("read", q, x["path"]), reverse=True)
        clients = sorted(speakers, key=lambda x: key("person", q, x))
        while clients:
            for who in clients:
                while speakers[who]:
                    a = speakers[who].pop()
                    name = a["path"]
                    if cohort.add(
                        q,
                        name,
                        a["sentence"],
                        lambda member=idx[name]: t.extractfile(member).read(),
                        speaker=who,
                        source="cv17",
                    ):
                        break
                if stats["selected"] >= 48:
                    return
            clients = [who for who in clients if speakers[who]]


def sinhala(cohort, q, path):
    t = pq.read_table(path, columns=["sentence", "audio"]).to_pylist()
    stats = cohort.counts[q] = Counter(rows=len(t))
    for i in sorted(range(len(t)), key=lambda i: key("read", q, i)):
        row = t[i]
        if row["sentence"]:
            cohort.add(
                q,
                str(i),
                row["sentence"],
                lambda row=row: row["audio"]["bytes"],
                source="sinhala",
            )
        if stats["selected"] >= 48:
            break


def select(cohort):
    # A checkpoint binds each archive decision to all prior normalized
    # strings and waveforms, allowing a failed download to resume safely.
    def checkpoint(q):
        return ROOT / "selected" / (q + ".json")

    def get(q):
        return None if checkpoint(q).exists() else archive(q)

    panels = sorted(mapping)
    # At most two archives in flight and one decompressed at a time.
    with ThreadPoolExecutor(max_workers=2) as pool:
        todo = {q: pool.submit(get, q) for q in panels[:2]}
        for i, q in enumerate(panels):
            path = todo.pop(q).result()
            if i + 2 < len(panels):
                todo[panels[i + 2]] = pool.submit(get, panels[i + 2])
            checkpoint_file = checkpoint(q)
            state = digest(
                dump(
                    [sorted(cohort.refs), sorted(cohort.waves), cohort.speakers]
                ).encode()
            )
            if path is None:
                saved = json.loads(checkpoint_file.read_text())
                if saved["state"] != state:
                    raise ValueError("Stale panel inputs " + q)
                cohort.counts[q] = saved["counts"]
                for row in saved["records"]:
                    audio = cohort.wav / (row["id"] + ".wav")
                    if digest(audio.read_bytes()) != row["audio"]:
                        raise ValueError("Changed audio after selection")
                    from languages import chars

                    cohort.refs.add(chars(row["text"]))
                    cohort.waves.add(row["pcm"])
                    cohort.rows.append(row)
                cohort.speakers = saved["speakers"]
            else:
                n = len(cohort.rows)
                fn = fleur_sample if mapping[q] else sinhala if q == "si" else cv_sample
                fn(cohort, q, path)
                stats = cohort.counts[q]
                if not stats["selected"]:
                    raise ValueError("Empty test panel " + q)
                if q in CV_PANELS:
                    stats["selected_ids"] = len({r["block"] for r in cohort.rows[n:]})
                atomic(
                    checkpoint_file,
                    dump(
                        {
                            "state": state,
                            "records": cohort.rows[n:],
                            "speakers": cohort.speakers,
                            "counts": stats,
                        }
                    ),
                )
                if mapping[q] and os.environ.get("KEEP_FLEURS_ARCHIVES") != "1":
                    path.unlink()  # only the pinned cache file under work/validation
            print(i + 1, q, cohort.counts[q], flush=True)
