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


class PairedEvidence(unittest.TestCase):
    def test_filter_flags(self):
        from report2 import validate_call
        from hashlib import sha256

        def output(text):
            return dict(
                length=len(text),
                n=0,
                edits=len(text),
                ins=len(text),
                delete=0,
                ged=len(text),
                gn=0,
                digest=sha256(text.encode()).hexdigest(),
            )

        one = dict(
            returned=output("after"),
            kept=output(""),
            confidence=[[0.01, -1.1]],
            attempts=6,
            final_cr=1.2,
        )
        validate_call("turbo", one)
        from engine import json_record

        undefined = json_record(dict(one, confidence=[[0.01, float("nan")]]))
        self.assertIsNone(undefined["confidence"][0][1])
        json.dumps(undefined, allow_nan=False)
        validate_call("turbo", undefined)
        with self.assertRaises(AssertionError):
            validate_call("turbo", dict(one, confidence=[[0.1, -0.7]]))
        with self.assertRaises(AssertionError):
            validate_call("turbo", dict(one, kept=one["returned"]))
        with self.assertRaises(AssertionError):
            validate_call("turbo", dict(one, confidence=[]))
        validate_call("turbo", dict(one, confidence=[[0.6, -1]], kept=one["returned"]))

    def test_published_design(self):
        import verify_release

        root = Path("evidence")
        verify_release.validate_design(root)
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "evidence"
            shutil.copytree(root, dest)
            file = dest / "common.jsonl"
            data = list(map(json.loads, file.read_text().splitlines()))
            data[1]["digest"] = "0" * 64
            file.write_text("".join(json.dumps(x) + "\n" for x in data))
            with self.assertRaises(AssertionError):
                verify_release.validate_design(dest)

    def test_followup_tamper(self):
        import report2
        import verify_release
        from latency_report import timing

        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "evidence"
            shutil.copytree("evidence", dest)
            report2.assess(dest)
            timing(dest, Path(folder))
            verify_release.validate_design(dest)
            for tag, key, value, check in [
                ("pool-turbo-out", "audio", "0" * 64, report2.assess),
                ("pool-tiny-out", "mode", "wrong", report2.assess),
                ("common", "sub", 0, verify_release.validate_design),
                ("latency", "run", 2, lambda p: timing(p, Path(folder))),
            ]:
                with self.subTest(tag=tag):
                    file = dest / (tag + ".jsonl")
                    rows = report2.records(dest, tag)
                    rows[0][key] = value
                    file.write_text("".join(json.dumps(x) + "\n" for x in rows))
                    with self.assertRaises(AssertionError):
                        check(dest)
                    shutil.copy(Path("evidence") / file.name, file)
            file = dest / "state-probe.json"
            data = json.loads(file.read_text())
            data["stock"][1][0] += 1
            file.write_text(json.dumps(data))
            with self.assertRaises(AssertionError):
                verify_release.validate_design(dest)

    def test_resident_matches(self):
        import report2
        from latency_report import timing

        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder)
            shutil.copy("evidence/manifest.json", dest)
            rows = report2.records(Path("evidence"), "latency")
            first = next(x for x in rows if x["model"] == "resident")
            first["digest"] = "0" * 64
            (dest / "latency.jsonl").write_text(
                "".join(json.dumps(x) + "\n" for x in rows)
            )
            with self.assertRaisesRegex(AssertionError, "Resident output differs"):
                timing(dest, dest)

    def test_pt_fraction_count(self):
        from second import counts
        from report2 import validate_call

        row = counts("pt", "uma meia", "½ e ¾")
        self.assertEqual(row["words"], 3)
        call = dict(
            kept=row, returned=row, confidence=[], final_cr=None, library_diff=False
        )
        validate_call("tiny", call)
        row["words"] = 1
        with self.assertRaises(AssertionError):
            validate_call("tiny", call)
