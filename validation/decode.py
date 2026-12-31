"""One local process per deterministic batch. Only write completed private batches."""

import os
import sys
from pathlib import Path

from checks import NAMES, WHISPER
from engine import json_record, load, make, reset_sampler
from second import call, eligible, tiny_codes

from .sources import BASE, ROOT, atomic, digest, dump, lines

BATCH = 128
MODES = ("main", "reverse", "stream")
ARMS = ("accounts", "sounds", "panels")


def signature():
    names = (
        "engine.py",
        "languages.py",
        "second.py",
        "tiny.c",
        "kirinki.cpp",
        "uv.lock",
        "validation/decode.py",
    )
    return digest(b"".join(Path(f).read_bytes() for f in names))


def language(r):
    return "en" if r["source"] == "esc50" else r["panel"]


def batches(arm, name):
    if arm not in ARMS or name not in NAMES:
        raise ValueError("Incorrect arm or model")
    path = BASE / (arm + ".jsonl")
    if not path.is_file():
        raise ValueError("Freeze the manifest for " + arm + " before decoding")
    ok = eligible(name)
    active = [x for x in lines(path) if language(x) in ok]
    if not active or len({r["id"] for r in active}) != len(active):
        raise ValueError("Invalid inputs " + name)
    return [active[i : i + BATCH] for i in range(0, len(active), BATCH)]


def cohort(rows, mode):
    if mode not in MODES:
        raise ValueError(mode)
    return rows if mode == "main" else rows[:4][::-1]


def output(arm, name, i, mode):
    return ROOT / "decoded" / arm / name / f"{i:04}-{mode}.jsonl"


def validate_batch(path, rows, version, name, mode):
    if not path.is_file():
        return False
    for x, r in zip(lines(path), rows, strict=True):
        if (x["id"], x["pcm"], x["engine"], x["model"], x["run"]) != (
            r["id"],
            r["pcm"],
            version,
            name,
            mode,
        ):
            raise ValueError("Stale cached batch " + str(path))
    return True


def decode(arm, name, number, mode, version):
    if version != signature() or not __debug__:
        raise RuntimeError("Decoder changed or checks are disabled")
    if mode != "main" and name not in WHISPER:
        raise ValueError("Secondary batches apply to MLX only")
    rows = cohort(batches(arm, name)[number], mode)
    path = output(arm, name, number, mode)
    if validate_batch(path, rows, version, name, mode):
        return
    model = make(name)
    if mode == "stream":
        reset_sampler(0, "stream")
    result = []
    for r in rows:
        q = language(r)
        wav = ROOT / "audio" / (r["id"] + ".wav")
        if digest(wav.read_bytes()) != r["audio"]:
            raise ValueError("Waveform changed " + r["id"])
        x = load(wav)
        if len(x) != r["samples"]:
            raise ValueError("Duration changed " + r["id"])
        kept, raw, full = call(model, name, x, q)
        res = {
            "id": r["id"],
            "model": name,
            "engine": version,
            "run": mode,
            "pcm": r["pcm"],
            "language": tiny_codes[q]
            if name == "tiny"
            else ("nn" if q == "nn-NO" else q)
            if name in WHISPER or name == "global"
            else "implicit",
            "kept": kept,
            "returned": raw,
            "library": full,
        }
        if name in WHISPER:
            res.update(
                trace=model.trace, confidence=model.confidence, segments=model.returned
            )
        result.append(dump(json_record(res)) + "\n")
    atomic(path, "".join(result))
    validate_batch(path, rows, version, name, mode)


if __name__ == "__main__":
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    decode(sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4], sys.argv[5])
