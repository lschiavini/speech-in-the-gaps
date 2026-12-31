"""Prepare local blinded listening materials. No labels are assigned here.

Keep keys and the listening folders private. Preparation uses copies of source
audio and text. Nothing is uploaded or sent. See validation/README.md.
"""

import argparse
import hashlib
import json
import re
import secrets
import wave
from collections import Counter
from pathlib import Path

from .tables import BASE, OUT, json_lines, read_csv, require, save_json, write_csv

ROOT = Path("work/validation")
DEST = ROOT / "listening"
CHOICES = ("speech", "unclear", "no speech")
OPTIONS = ("A", "B", "either", "neither", "unclear")
FIELDS = ("code", "speech", "verbatim", "uncertainty")
PROMPT = """Listen independently in a quiet room. Replay as needed. Use only the recordings.
Enter one of "speech", "no speech" or "unclear" for speech. Mark unclear when
you hear a possible voice but cannot tell. Include distant or background speech.
Transcribe any intelligible words in the language heard. Spell out spoken numbers
and units. Retain repetitions. If you mark speech without intelligible words,
explain your uncertainty in the final field. Do not add
names or other information about yourself. Keep these recordings and responses
private. Return the CSV locally to the person coordinating the study.
"""


def selection():
    m = json.loads((BASE.parent / "pool-manifest.json").read_text())
    path = BASE / "retrospective.json"
    files = set(
        json.loads((path if path.is_file() else OUT / path.name).read_text())[
            "english"
        ]["files"]
    )

    def controls():
        for r in m:
            if r["panel"] in {"typing", "breathing", "clapping"}:
                yield r["file"], Path("work") / r["file"], r["audio"]
        for r in json_lines(BASE / "sounds.jsonl"):
            yield r["id"], ROOT / "audio" / (r["id"] + ".wav"), r["audio"]

    yield "controls", list(controls())
    for label, targets in [
        ("en", files | {"pool-cv-38.wav", "pool-cv-8.wav"}),
        ("it", {"pool-it-50.wav"}),
    ]:
        eligible = [r for r in m if r["panel"] == label and r["file"] not in targets]
        # Unflagged readings prevent a listener from assuming every trial is disputed.
        foils = sorted(
            eligible, key=lambda r: hashlib.sha256(r["file"].encode()).hexdigest()
        )[:11]
        chosen = [r for r in m if r["file"] in targets] + foils
        require(len(chosen) == len(targets) + 11, "Missing language trial")
        yield label, [(x["file"], Path("work") / x["file"], x["audio"]) for x in chosen]


def create():
    dest = DEST / secrets.token_hex(6)
    dest.mkdir(parents=True, mode=0o700)
    rng = secrets.SystemRandom()
    master = {}
    for topic, items in selection():
        for who in ("A", "B"):
            group = topic + "-" + who
            packet = dest / "packets" / group
            packet.mkdir(parents=True, mode=0o700)
            rng.shuffle(items)
            master[group] = {}
            replies = []
            for i, (key, source, expected) in enumerate(items, 1):
                code = f"{i:03d}-" + secrets.token_hex(4)
                master[group][code] = key
                require(
                    hashlib.sha256(source.read_bytes()).hexdigest() == expected,
                    "Source waveform changed",
                )
                # Copy PCM samples only. Remove the source filename and any extra metadata.
                with (
                    wave.open(str(source), "rb") as a,
                    wave.open(str(packet / (code + ".wav")), "wb") as b,
                ):
                    b.setparams(a.getparams())
                    b.writeframes(a.readframes(a.getnframes()))
                replies.append({k: code if k == "code" else "" for k in FIELDS})
            write_csv(packet / "responses.csv", replies)
            (packet / "instructions.txt").write_text(PROMPT)
    save_json(dest / "private-key.json", master)
    print("Prepared two unlabelled sets in", dest)
    print("Keep the private key separate. No human responses have been collected.")


def read_answers(folder, lookup, field="speech", allowed=CHOICES):
    rows = read_csv(folder / "responses.csv")
    require(
        len(rows) == len(lookup) == len(set(lookup.values()))
        and {x["code"] for x in rows} == set(lookup)
        and all(tuple(x) == FIELDS and None not in x.values() for x in rows),
        "Packet IDs or fields do not match",
    )
    require(
        all(x[field] in allowed for x in rows),
        "Missing or invalid decision in " + str(folder),
    )
    for x in rows:
        if x[field] == "speech":
            require(
                x["verbatim"].strip() or x["uncertainty"].strip(),
                "Speech requires words or an explanation of uncertainty",
            )
        if x[field] == "no speech":
            require(
                not x["verbatim"].strip(), "Unexpected words on a no-speech decision"
            )
    return {lookup[x["code"]]: x[field] for x in rows}


def fingerprint(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def first_pass(dest, mapping):
    """Local paired speech-presence decisions and an audit trail. No text exported."""
    result = {
        "key": fingerprint(dest / "private-key.json"),
        "files": {},
        "agreement": {},
        "decisions": {},
    }
    require(
        set(mapping)
        == {q + "-" + who for q in ("controls", "en", "it") for who in ("A", "B")},
        "Missing listener packet",
    )
    for topic in ("controls", "en", "it"):
        members = [topic + "-A", topic + "-B"]
        answers = []
        for name in members:
            packet = dest / "packets" / name
            answers.append(read_answers(packet, mapping[name]))
            result["files"][name] = fingerprint(packet / "responses.csv")
        a, b = answers
        require(a.keys() == b.keys() and a, "Unpaired listeners")
        cross = Counter((a[k], b[k]) for k in a)
        result["agreement"][topic] = {
            "files": len(a),
            "matched": sum(a[k] == b[k] for k in a),
            "cross": [[cross[x, y] for y in CHOICES] for x in CHOICES],
            "order": list(CHOICES),
        }
        result["decisions"][topic] = {
            k: a[k] if a[k] == b[k] and a[k] != "unclear" else "adjudication required"
            for k in a
        }
    return result


def require_original_pass(dest, key):
    locked = json.loads((dest / "private-first-pass.json").read_text())
    require(
        locked == first_pass(dest, key),
        "First-pass answers changed after the choices were disclosed",
    )
    return locked


def examine(dest):
    mapping = json.loads((dest / "private-key.json").read_text())
    results = first_pass(dest, mapping)
    for topic, x in results["agreement"].items():
        print(
            topic,
            x["files"],
            "paired files,",
            x["matched"],
            "matching speech decisions",
        )
    freeze = dest / "private-first-pass.json"
    require(
        not (dest / "reference-pass").exists(), "Second-pass choices already generated"
    )
    if freeze.is_file():
        require_original_pass(dest, mapping)
    else:
        save_json(freeze, results)
    prepare_choices(dest, mapping)


def option_hash(a, b):
    return hashlib.sha256(json.dumps([a, b], ensure_ascii=False).encode()).hexdigest()


def classify(row, lookup):
    code = row["code"]
    record = lookup[code]
    require(
        record["first"] in {"raw", "other"}
        and record["options"] == option_hash(row["A"], row["B"]),
        "Changed or reordered reference options",
    )
    x = row["closer"]
    require(x in OPTIONS, "Missing or invalid choice")
    if x == "A":
        return record["first"]
    if x == "B":
        return "raw" if record["first"] == "other" else "other"
    return x


def prepare_choices(dest, mapping):
    # This second pass is available only after both first-pass CSVs are complete.
    from sample2 import selected

    from .scoring import old_words, references, words

    source = references("en")
    disputed = set(
        json.loads((BASE / "retrospective.json").read_text())["english"]["files"]
    )
    d = {}
    for r in selected("en"):
        f = r["file"]
        if f in disputed:
            raw, other = source[r["origin"]]
            require(
                raw == r["ref"]
                and old_words(raw) != old_words(other)
                and words(raw) == words(other) == old_words(other),
                "Reference inputs changed",
            )
            d[f] = [" ".join(old_words(raw)), " ".join(old_words(other))]
    require(set(d) == disputed and len(d) == 9, "Missing English recording")
    target = dest / "reference-pass"
    target.mkdir(mode=0o700)
    correction = {}
    for who in ("en-A", "en-B"):
        trials = []
        correction[who] = {}
        for code, f in mapping[who].items():
            if f not in d:
                continue
            options = d[f]
            index = secrets.randbelow(2)
            correction[who][code] = {
                "first": ["raw", "other"][index],
                "options": option_hash(options[index], options[1 - index]),
            }
            trials.append(
                {
                    "code": code,
                    "A": options[index],
                    "B": options[1 - index],
                    "closer": "",
                }
            )
        require(len(trials) == 9, "Missing disputed target")
        write_csv(target / (who + ".csv"), trials)
    save_json(dest / "private-order.json", correction)
    (target / "instructions.txt").write_text(
        "Use your previous recordings. Choose the closer word sequence. Permitted labels are "
        + ", ".join(OPTIONS)
        + ". Ignore punctuation. Keep the first-pass responses fixed.\n"
    )
    print("Prepared paired reference choices for the English listeners.")


def decisions(dest):
    key = json.loads((dest / "private-key.json").read_text())
    order = json.loads((dest / "private-order.json").read_text())
    original = require_original_pass(dest, key)
    require(
        set(order) == {"en-A", "en-B"} and all(len(v) == 9 for v in order.values()),
        "Missing pair of nine trials",
    )
    answers = {}
    for who, lookup in order.items():
        rows = read_csv(dest / "reference-pass" / (who + ".csv"))
        require(
            len(rows) == len(lookup) and {x["code"] for x in rows} == set(lookup),
            "Missing reference-pass judgments",
        )
        for r in rows:
            file = key[who][r["code"]]
            answers.setdefault(file, {})[who] = classify(r, lookup)
    require(
        len(answers) == 9 and all(set(v) == set(order) for v in answers.values()),
        "Unpaired judgments",
    )
    results = []
    for f, row in sorted(answers.items()):
        a, b = row["en-A"], row["en-B"]
        results.append(
            {
                "file": f,
                "first": a,
                "second": b,
                "decision": a
                if a == b
                and a in ("raw", "other", "either")
                and original["decisions"]["en"][f] == "speech"
                else "adjudication required",
            }
        )
    write_csv(dest / "private-review.csv", results)
    print(
        len(results),
        "private comparisons. Disagreements and uncertainties need separate adjudication.",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=["prepare", "second", "review"])
    parser.add_argument("packet_id", nargs="?")
    opt = parser.parse_args()
    if opt.step == "prepare":
        create()
    else:
        require(
            bool(re.fullmatch("[a-f0-9]{12}", opt.packet_id or "")), "Invalid packet ID"
        )
        (examine if opt.step == "second" else decisions)(DEST / opt.packet_id)
