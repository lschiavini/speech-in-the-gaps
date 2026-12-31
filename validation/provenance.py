"""Private verification of source metadata. Export aggregate counts only."""

import json
import wave
from collections import Counter, defaultdict
from pathlib import Path

import pyarrow.parquet as pq

from languages import chars, items
from orthography import dominant
from sample2 import selected

from .scoring import verify_inputs, words
from .select import prior, prior_cv_clients
from .sources import (
    ACCOUNTS,
    CV_PANELS,
    OUT,
    ROOT,
    cv_meta,
    digest,
    fleurs_meta,
    mapping,
    sounds,
)
from .tables import groups, require, save_json


def check_audio(rows):
    used = set()
    for r in rows:
        path = ROOT / "audio" / (r["id"] + ".wav")
        require(digest(path.read_bytes()) == r["audio"], "Audio file changed")
        with wave.open(str(path), "rb") as w:
            require(
                (w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes())
                == (16000, 1, 2, r["samples"]),
                "Audio format changed",
            )
            pcm = digest(w.readframes(w.getnframes()))
            require(pcm == r["pcm"] and pcm not in used, "Duplicate or modified PCM")
            used.add(pcm)
    return used


def audit(out=OUT):
    earlier, strings = prior()
    accounts, panels, controls = (
        list(verify_inputs(arm).values()) for arm in ("accounts", "panels", "sounds")
    )
    hashed = check_audio(accounts + panels + controls)
    require(not hashed & earlier, "Earlier waveform reused")
    normalized = [chars(r["text"]) for r in accounts + panels]
    require(
        not strings.intersection(normalized)
        and len(set(normalized)) == len(normalized),
        "Earlier or duplicate reference",
    )
    info = {
        "all": {
            "files": len(hashed),
            "unique_speech_strings": len(set(normalized)),
            "earlier_distinct_pcm": len(earlier),
            "earlier_distinct_strings": len(strings),
            "matched_waveforms": len(hashed & earlier),
            "matched_strings": len(strings.intersection(normalized)),
        }
    }
    by = groups(accounts, "panel")
    sources = {q: {r["path"]: r for r in cv_meta(q)} for q in (*ACCOUNTS, *CV_PANELS)}
    ids = {q: {r["client_id"] for r in sources[q].values()} for q in ACCOUNTS}
    old = prior_cv_clients()
    people = set()
    info["accounts"] = {}
    for q, batch in by.items():
        rows = [sources[q][r["origin"]] for r in batch]
        require(
            all(
                x["sentence"] == r["text"] and r["source"] == "cv17"
                for r, x in zip(batch, rows, strict=True)
            ),
            "Common Voice sentence mismatch",
        )
        who = {x["client_id"] for x in rows}
        banned = old | set.union(*(s for k, s in ids.items() if k != q))
        require(
            len(who) == len(rows)
            and "" not in who
            and not who.intersection(banned)
            and not who.intersection(people),
            "Account leak",
        )
        people.update(who)
        info["accounts"][q] = {
            "clients": len(who),
            "found_in_prior": len(who & old),
            "other_test_locale": sum(bool(who & s) for k, s in ids.items() if k != q),
            "sentence_ids": len({x["sentence_id"] for x in rows}),
            "variant_labels": Counter(x["variant"] or "unspecified" for x in rows),
        }
    info["account_total"] = len(people)
    info["cv_panels"] = {}
    cv_people = {}
    old_prompts, now_prompts = defaultdict(set), defaultdict(set)
    script = Counter()
    alt = Counter()
    old_sr = Counter()
    disc = pq.read_table(
        "work/en_us.parquet", columns=["path", "raw_transcription", "transcription"]
    ).to_pylist()
    disc = [
        disc[x["index"]]
        for x in json.loads(Path("work/items.json").read_text())
        if x["dataset"] == "en_us"
    ]
    for x in disc:
        require(
            words(x["raw_transcription"]) == words(x["transcription"]),
            "Discovery English fields diverge with the lexical rule",
        )
    for q, batch in groups(panels, "panel").items():
        if q in CV_PANELS:
            for x in batch:
                row = sources[q][x["origin"]]
                require(
                    row["sentence"] == x["text"]
                    and row["client_id"]
                    and cv_people.setdefault(row["client_id"], x["block"])
                    == x["block"],
                    "Wrong panel client label",
                )
            group = {sources[q][x["origin"]]["client_id"] for x in batch}
            info["cv_panels"][q] = {
                "clients": len(group),
                "prior_clients": len(group & old),
                "also_in_accounts": len(group & people),
            }
        elif mapping[q]:
            t = {a[1]: a for a in fleurs_meta(q)}
            used = {r["origin"] for r in items(q) + selected(q)}
            if q == "en":
                used.update(Path(x["path"]).name for x in disc)
            banned = {t[x][0] for x in used}
            fresh = {x["prompt"] for x in batch}
            require(
                not banned & fresh and len(fresh) == len(batch),
                "Prior FLEURS prompt in the same panel",
            )
            for r in selected(q):
                old_prompts[r["split"]].add(t[r["origin"]][0])
                if q == "sr":
                    a = t[r["origin"]]
                    old_sr[dominant(a[2]) + "-" + dominant(a[3])] += 1
                if q == "en":
                    a = t[r["origin"]]
                    require(
                        words(a[2]) == words(a[3]),
                        "Follow-up lexical English disagreement",
                    )
            for r in batch:
                a = t[r["origin"]]
                require(
                    a[0] == r["prompt"] and a[2] == r["text"],
                    "FLEURS prompt metadata mismatch",
                )
                now_prompts[r["prompt"]].add(q)
                if chars(a[2]) != chars(a[3]):
                    alt[q] += 1
                if q == "sr":
                    script[dominant(a[2]) + "-" + dominant(a[3])] += 1
        else:
            require(q == "si", "Unexpected source")
            text = (
                pq.read_table("work/sinhala.parquet", columns=["sentence"])
                .column("sentence")
                .to_pylist()
            )
            require(
                all(x["text"] == text[int(x["origin"])] for x in batch),
                "Sinhala reference mismatch",
            )
    require(
        len(set(cv_people.values())) == len(cv_people),
        "Distinct CV clients given the same label",
    )
    p, r = old_prompts["primary"], old_prompts["reserve"]
    info["fleurs"] = {
        "english_discovery_fields_agree": len(disc),
        "english_followup_fields_agree": len(selected("en")),
        "serbian_followup_scripts": old_sr,
        "serbian_validation_scripts": script,
        "old_within_panel_reuse": sum(
            len({x["prompt"] for x in selected(q)}) != len(selected(q))
            for q in mapping
            if mapping[q]
        ),
        "old_prompts": len(p | r),
        "both_halves": len(p & r),
        "validation_prompts": len(now_prompts),
        "shared_across_waves": len((p | r) & set(now_prompts)),
        "multi_panel_prompts": sum(len(v) > 1 for v in now_prompts.values()),
        "most_panels_per_prompt": max(map(len, now_prompts.values())),
        "changed_character_targets": alt,
    }
    index = {row["filename"]: row for row in sounds()}
    used = {index[x["origin"]]["src_file"] for x in controls}
    require(
        len(used) == len(controls)
        and all(index[x["origin"]]["category"] == x["panel"] for x in controls),
        "Invalid sound class or duplicate source",
    )
    prior_sound = {"104089", "137", "18631"} | {
        index[x["origin"]]["src_file"] for x in selected("sounds")
    }
    require(
        used.isdisjoint(prior_sound)
        and used | prior_sound == {x["src_file"] for x in index.values()},
        "Sound sources omitted",
    )
    info["sounds"] = {
        "archived_clips": len(index),
        "earlier_sources": len(prior_sound),
        "held_sources": len(used),
    }
    save_json(out / "source-audit.json", info)
    print(
        "Verified labels, PCM, account IDs and prompts for", len(hashed), "new inputs"
    )


if __name__ == "__main__":
    audit()
