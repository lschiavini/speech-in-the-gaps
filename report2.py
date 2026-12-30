"""Rebuild all panel summaries from count records, without models or audio."""

import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from checks import NAMES, PT, WHISPER
from stats2 import holm, paired

SOUNDS = ("typing", "clapping", "breathing")
EN = ("en", "cv", "ted")


def records(root, tag):
    return [json.loads(s) for s in (root / (tag + ".jsonl")).read_text().splitlines()]


def read(root, tag):
    with (root / (tag + ".csv")).open() as f:
        return list(csv.DictReader(f))


def percent(e, n):
    return round(100 * e / n, 4) if n else ""


def out(folder, tag, items):
    assert items, tag
    with (folder / (tag + ".csv")).open("w") as f:
        w = csv.DictWriter(f, fieldnames=items[0].keys(), lineterminator="\n")
        w.writeheader()
        w.writerows(items)


def validate_call(name, row):
    import hashlib, math

    a, b = row["kept"], row["returned"]
    empty = hashlib.sha256(b"").hexdigest()
    for x in (a, b):
        assert len(bytes.fromhex(x["digest"])) == 32
        if x["digest"] == empty:
            assert x["length"] == 0
        for field in ("n", "length", "edits", "ins", "delete", "ged", "gn"):
            assert x[field] >= 0
        if "wn" in x:
            assert 0 <= x["wd"] <= x["we"] - x["wi"] <= x["wn"]
            assert x["wi"] >= 0
            assert x["words"] == x["wn"] + x["wi"] - x["wd"]
    if a["digest"] == b["digest"]:
        assert a == b
    if name in WHISPER:
        assert row["attempts"] >= 1 and math.isfinite(row["final_cr"])
        decisions = []
        for ns, lp in row["confidence"]:
            assert (ns is None or 0 <= ns <= 1) and (lp is None or math.isfinite(lp))
            decisions.append(
                ns is not None and lp is not None and ns <= 0.6 and lp >= -1
            )
        assert (b["digest"] != empty) == bool(decisions)
        assert (a["digest"] != empty) == any(decisions)
        assert (a["digest"] == b["digest"]) == all(decisions)
    else:
        assert (
            row["confidence"] == []
            and row["final_cr"] is None
            and not row["library_diff"]
        )


def assess(root):
    manifest = json.loads((root / "pool-manifest.json").read_text())
    info = {r["file"]: r for r in manifest}
    a = {r["audio"] for r in manifest}
    old = json.loads((root / "languages-manifest.json").read_text())
    fixture = json.loads((root / "manifest.json").read_text())
    assert len(a) == len(info) == len(manifest) == 2011
    assert not a.intersection(x["audio"] for x in old) and not a.intersection(
        x["sha"] for x in fixture
    )
    refs = {x["ref"] for x in manifest if x["panel"] not in SOUNDS}
    assert len(refs) == 1981
    assert refs.isdisjoint({x["ref"] for x in old} | {x["ref_sha"] for x in fixture})
    assert all(1 <= x["seconds"] <= 29 for x in manifest)
    assert all(r["block"] is not None for r in manifest if r["panel"] in ("cv", "ted"))
    original = read(root, "languages")
    panels = {x["panel"] for x in original}
    eligible = {n: {x["panel"] for x in original if x[n]} for n in NAMES}
    counts = Counter((r["panel"], r["split"]) for r in manifest)
    for q in panels:
        for split in ("primary", "reserve"):
            assert counts[q, split] == (36 if q in ("en", "it", "pt") else 12)
    assert all(counts[q, "primary"] == 10 for q in SOUNDS)
    sources = {x["origin"].split("-")[1] for x in manifest if x["panel"] in SOUNDS}
    assert len(sources) == 30 and sources.isdisjoint({"104089", "137", "18631"})
    for q, n in [("ted", 13), ("cv", 24)]:
        assert (
            counts[q, "primary"]
            == n
            == len({r["block"] for r in manifest if r["panel"] == q})
        )
    tiny_codes = {
        r["panel"]: r["setting"]
        for r in read(root, "tiny-settings")
        if r["primary"] == "True"
    }
    data = defaultdict(dict)
    lengths = {}
    for name in NAMES:
        raw = records(root, "pool-" + name + "-out")
        assert [r["file"] for r in raw] == [
            r["file"]
            for r in manifest
            if r["panel"] not in panels or r["panel"] in eligible[name]
        ], name
        for row in raw:
            f = row["file"]
            assert info[f]["audio"] == row["audio"]
            q = info[f]["panel"]
            assert (row["kept"]["n"] == 0) == (q in SOUNDS)
            if q not in panels:
                q = "en"
            mode = (
                tiny_codes[q]
                if name == "tiny"
                else ("nn" if q == "nn-NO" else q)
                if name in WHISPER or name == "global"
                else "implicit"
            )
            assert row["mode"] == mode
            validate_call(name, row)
            if name not in WHISPER:
                assert row["kept"] == row["returned"] and not row["attempts"]
            for arm in ("kept", "returned"):
                t = row[arm]
                ref = (
                    t["n"],
                    t["gn"],
                    t.get("wn"),
                    t.get("compat_n"),
                    t["latin_n"],
                    t["reference_letters"],
                )
                assert lengths.setdefault(f, ref) == ref
                assert ("wn" in t) == (q in ("en", "pt"))
                assert ("compat_n" in t) == (q == "en")
                if "wn" in t:
                    assert (t["wn"] == 0) == (info[f]["panel"] in SOUNDS)
                assert t["mismatch"] == int(
                    bool(
                        t["reference_letters"]
                        and t["output_letters"]
                        and t["reference_letters"] != t["output_letters"]
                    )
                )
                assert (
                    abs(t["n"] - t["length"]) <= t["edits"] <= max(t["n"], t["length"])
                )
                assert (
                    t["edits"] >= t["ins"] + t["delete"]
                    and t["length"] == t["n"] + t["ins"] - t["delete"]
                )
            data[name][f] = row
    return info, data, panels


def old_scores(root):
    orig = defaultdict(dict)
    for n in NAMES:
        for x in records(root, "lang-" + n):
            if x["primary"]:
                orig[n, x["panel"]][x["file"]] = x
    return orig


def compare(info, data, panels, old):
    detail = []
    tests = []
    word = []
    filter_rows = []
    sound = []
    for scope in ("primary", "reserve", "expanded"):
        # Extra English and non-speech controls have no reserve. They appear once below.
        for q in sorted(panels):
            keys = [
                f
                for f, r in info.items()
                if r["panel"] == q and (scope == "expanded" or r["split"] == scope)
            ]
            block = [info[k]["block"] for k in keys]
            for n in NAMES:
                if keys[0] not in data[n]:
                    continue
                d = [data[n][k] for k in keys]
                for arm in ("kept", "returned"):
                    b = [x[arm] for x in d]

                    def total(k):
                        return sum(x[k] for x in b)

                    detail.append(
                        dict(
                            scope=scope,
                            panel=q,
                            model=n,
                            arm=arm,
                            clips=len(b),
                            chars=total("n"),
                            edits=total("edits"),
                            cer=percent(total("edits"), total("n")),
                            clip_mean=round(
                                sum(100 * x["edits"] / x["n"] for x in b) / len(b), 4
                            ),
                            ins=total("ins"),
                            delete=total("delete"),
                            sub=total("edits") - total("ins") - total("delete"),
                            grapheme_cer=percent(total("ged"), total("gn")),
                            empty=sum(not x["length"] for x in b),
                            letter_flags=total("mismatch"),
                            latin_edits=total("latin_edits"),
                            latin_n=total("latin_n"),
                            latin_cer=percent(total("latin_edits"), total("latin_n")),
                        )
                    )
                if n == "tiny":
                    continue
                t = [data["tiny"][k]["kept"] for k in keys]
                diffs = [x["kept"]["edits"] - y["edits"] for x, y in zip(d, t)]
                lens = [x["n"] for x in t]
                u, v = old[n, q], old["tiny", q]
                assert set(u) == set(v)
                prev = percent(
                    sum(u[k]["edits"] - v[k]["edits"] for k in u),
                    sum(x["n"] for x in v.values()),
                )
                stats = paired(diffs, lens)
                clustered = paired(diffs, lens, block) if all(block) else {}
                tests.append(
                    dict(
                        scope=scope,
                        panel=q,
                        rival=n,
                        clips=len(keys),
                        discovery=prev,
                        **stats,
                        returned_delta=percent(
                            sum(
                                x["returned"]["edits"] - y["edits"]
                                for x, y in zip(d, t)
                            ),
                            sum(lens),
                        ),
                        speaker_groups=clustered.get("units"),
                        speaker_lo=clustered.get("lo"),
                        speaker_hi=clustered.get("hi"),
                        speaker_p=clustered.get("p"),
                    )
                )
        family = [x for x in tests if x["scope"] == scope]
        assert len(family) == 252
        for r, p in zip(family, holm([x["p"] for x in family])):
            r["holm"] = p
    for n in NAMES:
        for q in ("English", *EN, "pt"):
            if q == "pt" and n not in PT:
                continue
            keys = [
                f
                for f, x in info.items()
                if x["panel"] in (EN if q == "English" else (q,))
            ]
            for arm in ("kept", "returned"):
                a = [data[n][f][arm] for f in keys]

                def tot(k):
                    return sum(x[k] for x in a)

                word.append(
                    dict(
                        panel=q,
                        model=n,
                        arm=arm,
                        clips=len(keys),
                        words=tot("wn"),
                        errors=tot("we"),
                        wer=percent(tot("we"), tot("wn")),
                        ins=tot("wi"),
                        delete=tot("wd"),
                        sub=tot("we") - tot("wi") - tot("wd"),
                        compatible_wer=percent(tot("compat_edits"), tot("compat_n"))
                        if q != "pt"
                        else "",
                        library_wer=percent(
                            sum(data[n][k]["library_wer"] for k in keys), tot("wn")
                        )
                        if arm == "returned"
                        else "",
                    )
                )
        for q in ("speech", "English", "pt", "sounds"):
            b = [
                r
                for f, r in data[n].items()
                if (
                    (info[f]["panel"] not in SOUNDS)
                    if q == "speech"
                    else info[f]["panel"]
                    in (SOUNDS if q == "sounds" else EN if q == "English" else ("pt",))
                )
            ]
            if not b:
                continue
            lost = [x for x in b if x["returned"]["length"] and not x["kept"]["length"]]
            flagged = [x for x in b if (x["final_cr"] or 0) > 2.4]
            filter_rows.append(
                dict(
                    model=n,
                    group=q,
                    clips=len(b),
                    changed=sum(
                        x["kept"]["digest"] != x["returned"]["digest"] for x in b
                    ),
                    lost_clips=len(lost),
                    lost_ref_chars=sum(x["kept"]["n"] for x in lost),
                    lost_ref_words=sum(x["kept"]["wn"] for x in lost)
                    if q in ("English", "pt")
                    else "",
                    before_edits=sum(x["returned"]["edits"] for x in b),
                    after_edits=sum(x["kept"]["edits"] for x in b),
                    cr_flags=len(flagged),
                    cr_flagged_speech_chars=sum(x["kept"]["n"] for x in flagged),
                    undefined_confidence=sum(
                        any(None in pair for pair in x["confidence"]) for x in b
                    ),
                    library_text_differences=sum(x["library_diff"] for x in b),
                )
            )
        for q in ("all", *SOUNDS):
            keys = [
                f
                for f, r in info.items()
                if r["panel"] in (SOUNDS if q == "all" else (q,))
            ]
            for arm in ("kept", "returned"):
                w = [data[n][k][arm]["words"] for k in keys]
                sound.append(
                    dict(
                        model=n,
                        group=q,
                        arm=arm,
                        clips=len(w),
                        positive=sum(x > 0 for x in w),
                        words=sum(w),
                        max_words=max(w),
                        words_per_min=round(
                            60 * sum(w) / sum(info[k]["seconds"] for k in keys), 3
                        ),
                    )
                )
    return {
        "replication": detail,
        "contrasts": tests,
        "new-speech": word,
        "filter-cost": filter_rows,
        "new-sounds": sound,
    }


def word_contrasts(info, data):
    results = []
    for q in ["English", "pt"]:
        keys = [
            k
            for k, x in info.items()
            if x["panel"] in (EN if q == "English" else ("pt",))
        ]
        names = [n for n in NAMES if keys[0] in data[n]]
        for i, n in enumerate(names):
            for other in names[i + 1 :]:
                a = [data[n][k]["kept"] for k in keys]
                b = [data[other][k]["kept"] for k in keys]
                results.append(
                    dict(
                        panel=q,
                        first=n,
                        second=other,
                        **paired(
                            [x["we"] - y["we"] for x, y in zip(a, b)],
                            [x["wn"] for x in a],
                        ),
                    )
                )
    for r, p in zip(results, holm([a["p"] for a in results])):
        r["holm"] = p
    return results


def summarize(tests):
    result = []
    for scope in ("primary", "reserve", "expanded"):
        for n in NAMES[1:]:
            b = [a for a in tests if a["scope"] == scope and a["rival"] == n]
            result.append(
                dict(
                    scope=scope,
                    rival=n,
                    panels=len(b),
                    tiny_lower=sum(a["delta"] > 0 for a in b),
                    tied=sum(a["delta"] == 0 for a in b),
                    rival_lower=sum(a["delta"] < 0 for a in b),
                    same_direction=sum(a["delta"] * a["discovery"] > 0 for a in b),
                    reversed=sum(a["delta"] * a["discovery"] < 0 for a in b),
                    holm_tiny=sum(a["holm"] <= 0.05 and a["delta"] > 0 for a in b),
                    holm_rival=sum(a["holm"] <= 0.05 and a["delta"] < 0 for a in b),
                    sensitive_to_one_clip=sum(
                        a["drop_min"] <= 0 <= a["drop_max"] for a in b
                    ),
                    filter_reversed=sum(
                        a["delta"] * a["returned_delta"] < 0 for a in b
                    ),
                )
            )
    return result


def gate_effects(root, info, data):
    mask = json.loads((root / "pool-gate.json").read_text())
    assert mask.keys() == info.keys() and all(type(x) == bool for x in mask.values())
    groups = []
    for n, b in data.items():
        for q in ("speech", "English", "pt", "noise"):
            ks = [
                k
                for k in b
                if (
                    info[k]["panel"] not in SOUNDS
                    if q == "speech"
                    else info[k]["panel"]
                    in (SOUNDS if q == "noise" else EN if q == "English" else ("pt",))
                )
            ]
            if not ks:
                continue
            for arm in ("kept", "returned"):

                def total(col):
                    return sum(b[k][arm][col] for k in ks)

                def masked(col, fallback):
                    return sum(b[k][arm][col if mask[k] else fallback] for k in ks)

                unit = (
                    "normalized words"
                    if q == "noise"
                    else "characters"
                    if q == "speech"
                    else "word edits"
                )
                numerator = (
                    "words" if q == "noise" else "edits" if q == "speech" else "we"
                )
                denominator = "n" if q == "speech" else "wn"
                groups.append(
                    dict(
                        model=n,
                        group=q,
                        output=arm,
                        unit=unit,
                        clips=len(ks),
                        rejected=sum(not mask[k] for k in ks),
                        reference=total(denominator),
                        rejected_reference=sum(
                            b[k][arm][denominator] for k in ks if not mask[k]
                        ),
                        before=total(numerator),
                        after=masked(numerator, denominator),
                    )
                )
    return groups


def run(root, output):
    info, data, panels = assess(root)
    tables = compare(info, data, panels, old_scores(root))
    tables["replication-summary"] = summarize(tables["contrasts"])
    tables["word-contrasts"] = word_contrasts(info, data)
    tables["gate-effects"] = gate_effects(root, info, data)
    import sensitivity

    tables.update(
        sensitivity.tables(
            read(root, "languages"),
            tables["replication"],
            tables["contrasts"],
            tables["new-speech"],
        )
    )
    for name, x in tables.items():
        out(output, name, x)
    print(
        "Checked",
        sum(len(x) for x in data.values()),
        "follow-up calls and",
        len(tables["contrasts"]),
        "paired panel contrasts",
    )


if __name__ == "__main__":
    base = Path(sys.argv[1] if len(sys.argv) > 1 else "results")
    run(base, base)
