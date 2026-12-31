"""Hash the actual local weights and tokenizer files without loading a model."""

import argparse
import hashlib
from pathlib import Path

from .tables import BASE, OUT, require, write_csv


def inventory():
    from engine import W, kirinki_files, models, onnx_dir, snapshot_download

    packs = [x.split()[0] for x in (W / "inventory.txt").read_text().splitlines()]
    for name in sorted(packs):
        yield "tiny", "pack", W / "lang" / name
    yield "tiny", "detector", W / "vad.onnx"
    for m, name in sorted(kirinki_files.items()):
        yield m, "native", W / name
    for m in ["parakeet", "moonshine", "v3"]:
        directory = onnx_dir(m)
        for path in sorted(directory.iterdir()):
            if path.suffix in {".onnx", ".weights"} or path.name == "tokens.txt":
                yield m, "ONNX", path
    for m, (repo, rev) in sorted(models.items()):
        root = Path(
            snapshot_download(
                "mlx-community/" + repo, revision=rev, local_files_only=True
            )
        )
        for path in sorted(root.iterdir()):
            if path.name == "config.json" or path.name.startswith("weights."):
                yield m, rev, path


def measure():
    for model, revision, path in inventory():
        with path.open("rb") as f:
            sha = hashlib.file_digest(f, "sha256").hexdigest()
        yield {
            "model": model,
            "source": revision,
            "file": path.name,
            "bytes": path.stat().st_size,
            "sha256": sha,
        }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    destination = OUT / "model-files.csv"
    rows = list(measure())
    write_csv(destination, rows)
    if args.check:
        require(
            destination.read_bytes() == (BASE / destination.name).read_bytes(),
            "Local weights or tokenizer differ",
        )
    print(len(rows), "files,", sum(x["bytes"] for x in rows), "bytes hashed.")
