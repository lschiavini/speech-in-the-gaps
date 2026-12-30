from analysis import order, table, boot, pct, rows, R, Path, json
from languages import plan, panels, packs, panel, primary
from collections import defaultdict
import numpy as np

names = json.loads(Path("names.json").read_text())


def run():
    assert set(names) == set(panels)
    main = defaultdict(dict)
    outputs = []
    detailed = []
    for n in order:
        groups = defaultdict(list)
        for a in rows(R / f"lang-{n}.jsonl"):
            groups[a["mode"]].append(a)
        assert set(groups) == set(plan(n)), n
        for key, b in groups.items():
            assert len(b) == len(set(a["file"] for a in b)) == 12
            q = b[0]["panel"]
            assert len(set(a["panel"] for a in b)) == 1
            d = sum(x["n"] for x in b)
            e = sum(x["edits"] for x in b)
            rng = np.random.default_rng(1729)
            resampled = np.array([[x["edits"], x["n"]] for x in b])[
                rng.integers(0, 12, (5000, 12))
            ].sum(axis=1)
            lo, hi = np.quantile(
                100 * resampled[:, 0] / resampled[:, 1], [0.025, 0.975]
            )
            if b[0]["primary"]:
                main[q][n] = pct(e, d)
                detailed.append(
                    dict(
                        model=n,
                        panel=q,
                        mode=key,
                        clips=12,
                        characters=d,
                        edits=e,
                        cer=pct(e, d),
                        low=round(lo, 2),
                        high=round(hi, 2),
                        empty=sum(x["length"] == 0 for x in b),
                    )
                )
            if n == "tiny":
                outputs.append(
                    dict(
                        setting=key,
                        panel=q,
                        pack=packs[key],
                        primary=primary(key),
                        calls=len(b),
                        empty=sum(x["length"] == 0 for x in b),
                        output_chars=sum(x["length"] for x in b),
                        cer=pct(e, d) if primary(key) else "",
                    )
                )
    assert len(main) == 75 and len(outputs) == 94
    matrix = []
    for q in sorted(main, key=names.get):
        r = dict(
            language=names[q],
            panel=q,
            source=panels[q] or ("SinhalaASR" if q == "si" else "CV17"),
        )
        for n in order:
            r[n] = main[q].get(n, "")
        matrix.append(r)
    table("languages", matrix)
    table("tiny-settings", outputs)
    table("language-scores", detailed)


if __name__ == "__main__":
    run()
