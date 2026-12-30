"""Sensitivity to scorer, sources, grouping and scripts in the discovery data."""

import json
from pathlib import Path
from statistics import median

from checks import NAMES, PT
from report2 import old_scores, out, percent, read, records
from stats2 import paired


def run(root, folder):
    addresses = read(root, "audit-address")
    speech = read(root, "audit-speech")
    meta = {
        r["file"]: r["dataset"]
        for r in json.loads((root / "manifest.json").read_text())
    }
    sensitivity = []
    groups = []
    contrasts = []
    lang = []
    risk = []
    old = old_scores(root)
    aux = {(x["model"], x["file"]): x for x in read(root, "audit-languages")}
    for (n, q), rows in old.items():
        details = [aux[n, k] for k in rows]

        def total(key):
            return sum(int(x[key]) for x in details)

        lang.append(
            dict(
                panel=q,
                model=n,
                files=len(rows),
                letter_flags=total("mismatch"),
                raw=percent(
                    sum(a["edits"] for a in rows.values()),
                    sum(a["n"] for a in rows.values()),
                ),
                grapheme=percent(total("ged"), total("gn")),
                latin_edits=total("latin_edits"),
                latin_n=total("latin_n"),
                latin=percent(total("latin_edits"), total("latin_n")),
            )
        )
    pools = {}
    for n in NAMES:
        a = [x for x in addresses if x["model"] == n]
        b = {
            x["file"]: x
            for x in speech
            if x["model"] == n and meta[x["file"]] != "pt_br"
        }
        pools[n] = b
        assert len(a) == 30 and len(b) == 72
        for scope, items in [("Stanford", a), ("English", list(b.values()))]:
            func = median if scope == "Stanford" else sum

            def agg(key):
                return func(int(x[key]) for x in items)

            sensitivity.append(
                dict(
                    model=n,
                    sample=scope,
                    n=agg("n"),
                    edits=agg("edits"),
                    wer=percent(agg("edits"), agg("n")),
                    compat_n=agg("compat_n"),
                    compat_edits=agg("compat_edits"),
                    compat_wer=percent(agg("compat_edits"), agg("compat_n")),
                )
            )
        for q in sorted({meta[k] for k in b}):
            left = [r for f, r in b.items() if meta[f] != q]
            groups.append(
                dict(
                    model=n,
                    dropped=q,
                    clips=len(left),
                    wer=percent(
                        sum(int(x["edits"]) for x in left),
                        sum(int(x["n"]) for x in left),
                    ),
                )
            )
        errors = {x["file"]: x for x in records(root, n + "-corpus")}
        largest = max(b, key=lambda f: int(b[f]["edits"]))
        risk.append(
            dict(
                model=n,
                largest=largest,
                edits=b[largest]["edits"],
                pct_total=percent(
                    int(b[largest]["edits"]), sum(int(x["edits"]) for x in b.values())
                ),
                compression_flags=sum(
                    bool(errors[k]["trace"]) and errors[k]["trace"][-1]["cr"] > 2.4
                    for k in b
                ),
            )
        )
    for scope in ["English", "pt_br"]:
        for i, n in enumerate(NAMES):
            if scope == "pt_br" and n not in PT:
                continue
            for m in NAMES[i + 1 :]:
                if scope == "pt_br" and m not in PT:
                    continue

                def group(name):
                    return {
                        x["file"]: x
                        for x in speech
                        if x["model"] == name
                        and (meta[x["file"]] == "pt_br") == (scope == "pt_br")
                    }

                x, y = group(n), group(m)
                assert set(x) == set(y)
                d = [int(x[k]["edits"]) - int(y[k]["edits"]) for k in x]
                contrasts.append(
                    dict(
                        sample=scope,
                        first=n,
                        second=m,
                        **paired(d, [int(x[k]["n"]) for k in x], draws=20000),
                    )
                )
    for name, data in [
        ("normalizers", sensitivity),
        ("source-influence", groups),
        ("discovery-pairs", contrasts),
        ("discovery-scripts", lang),
        ("error-concentration", risk),
    ]:
        out(folder, name, data)


if __name__ == "__main__":
    run(Path("results"), Path("results"))
