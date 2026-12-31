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
and units. Retain repetitions. Put uncertainties in the final field. Do not add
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


def read_answers(folder, lookup, field, allowed):
    rows = read_csv(folder / "responses.csv")
    require(
        len(rows) == len(lookup) and {x["code"] for x in rows} == set(lookup),
        "Packet IDs do not match",
    )
    require(
        all(x[field] in allowed for x in rows),
        "Missing or invalid decision in " + str(folder),
    )
    return {lookup[x["code"]]: x[field] for x in rows}


def examine(dest):
    mapping = json.loads((dest / "private-key.json").read_text())
    for topic in ("controls", "en", "it"):
        answers = [
            read_answers(dest / "packets" / key, mapping[key], "speech", CHOICES)
            for key in [topic + "-A", topic + "-B"]
        ]
        a, b = answers
        require(a.keys() == b.keys(), "Unpaired listeners")
        print(
            topic,
            len(a),
            "paired files,",
            sum(a[k] == b[k] for k in a),
            "matching speech decisions",
        )
    prepare_choices(dest, mapping)


def prepare_choices(dest, mapping):
    # This second pass is available only after both first-pass CSVs are complete.
    from sample2 import selected

    from .scoring import old_words, words

    d = {r["file"]: r["ref"] for r in selected("en")}
    target = dest / "reference-pass"
    target.mkdir(mode=0o700)
    correction = {}
    for who in ("en-A", "en-B"):
        trials = []
        correction[who] = {}
        for code, f in mapping[who].items():
            if f not in d:
                continue
            options = [" ".join(old_words(d[f])), " ".join(words(d[f]))]
            if options[0] == options[1]:
                continue
            index = secrets.randbelow(2)
            correction[who][code] = ["legacy", "lexical"][index]
            trials.append(
                {
                    "code": code,
                    "A": options[index],
                    "B": options[1 - index],
                    "closer": "",
                }
            )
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
    answers = {}
    for who, lookup in order.items():
        rows = read_csv(dest / "reference-pass" / (who + ".csv"))
        require(
            len(rows) == len(lookup) and {x["code"] for x in rows} == set(lookup),
            "Missing reference-pass judgments",
        )
        for r in rows:
            x = r["closer"]
            require(x in OPTIONS, "Missing or invalid choice")
            code = r["code"]
            f = key[who][code]
            if x == "A":
                x = lookup[code]
            elif x == "B":
                x = "legacy" if lookup[code] == "lexical" else "lexical"
            answers.setdefault(f, {})[who] = x
    results = []
    for f, row in sorted(answers.items()):
        a, b = row["en-A"], row["en-B"]
        results.append(
            {
                "file": f,
                "first": a,
                "second": b,
                "decision": a
                if a == b and a in ("legacy", "lexical", "either")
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
