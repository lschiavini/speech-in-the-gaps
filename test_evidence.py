"""These corruptions used to pass the public validator. Never touch real evidence."""

import csv
import json
from pathlib import Path
import shutil
import tempfile
import unittest
import checks


class NegativeControls(unittest.TestCase):
    def test_corruptions(self):
        src = Path("evidence")
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "copy"
            shutil.copytree(src, dest)
            checks.validate(dest)
            for tag, key in [
                ("summary", "median"),
                ("corpus", "wer"),
                ("profile", "rtfx"),
                ("pause", "max_words"),
                ("languages", "tiny"),
                ("tiny-settings", "calls"),
                ("language-scores", "edits"),
            ]:
                with self.subTest(tag=tag):
                    path = dest / (tag + ".csv")
                    with path.open() as stream:
                        rows = list(csv.DictReader(stream))
                    rows[0][key] = "999"
                    with path.open("w") as stream:
                        w = csv.DictWriter(stream, fieldnames=rows[0].keys())
                        w.writeheader()
                        w.writerows(rows)
                    with self.assertRaises((AssertionError, ValueError)):
                        checks.validate(dest)
                    shutil.copy(src / path.name, path)
            wrong = dest / "lang-tiny.jsonl"
            records = wrong.read_text().splitlines()
            records[0] = json.dumps(
                dict(json.loads(records[0]), file="wrong-audio.wav")
            )
            wrong.write_text("\n".join(records) + "\n")
            with self.assertRaises((AssertionError, ValueError)):
                checks.validate(dest)
