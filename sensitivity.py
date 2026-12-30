"""Descriptive, post hoc checks. No new tests or filtering decisions."""

from statistics import mean

from checks import NAMES


def tables(languages, detail, contrasts, speech):
    labels = {row["panel"]: row for row in languages}
    scores = {
        (r["panel"], r["model"]): r
        for r in detail
        if r["arm"] == "kept" and r["scope"] == "expanded"
    }
    atlas = []
    for q, x in labels.items():
        atlas.append(
            dict(
                language=x["language"],
                panel=q,
                source=x["source"],
                clips=scores[q, "tiny"]["clips"],
                **{n: scores.get((q, n), {}).get("cer", "") for n in NAMES},
            )
        )
    pairs = {(r["scope"], r["panel"], r["rival"]): r for r in contrasts}
    stability = []
    for (scope, q, n), r in pairs.items():
        if scope != "expanded":
            continue
        a, b = scores[q, n], scores[q, "tiny"]
        assert a["chars"] == b["chars"] and a["clips"] == b["clips"]
        stability.append(
            dict(
                language=labels[q]["language"],
                panel=q,
                rival=n,
                discovery=r["discovery"],
                primary=pairs["primary", q, n]["delta"],
                reserve=pairs["reserve", q, n]["delta"],
                expanded=r["delta"],
                before_filter=r["returned_delta"],
                equal_clip=round(a["clip_mean"] - b["clip_mean"], 4),
                grapheme=round(a["grapheme_cer"] - b["grapheme_cer"], 4),
                latin=round(a["latin_cer"] - b["latin_cer"], 4) if q == "sr" else "",
                drop_min=r["drop_min"],
                drop_max=r["drop_max"],
                primary_holm=pairs["primary", q, n]["holm"],
                reserve_holm=pairs["reserve", q, n]["holm"],
                expanded_holm=r["holm"],
            )
        )
    sources = []
    for n in NAMES:
        for arm in ("kept", "returned"):
            d = {r["panel"]: r for r in speech if r["model"] == n and r["arm"] == arm}
            parts = ["en", "cv", "ted"]

            def rate(groups):
                return (
                    100
                    * sum(d[q]["errors"] for q in groups)
                    / sum(d[q]["words"] for q in groups)
                )

            assert round(rate(parts), 4) == d["English"]["wer"]
            sources.append(
                dict(
                    model=n,
                    arm=arm,
                    pooled=d["English"]["wer"],
                    equal_source=round(mean(rate([q]) for q in parts), 4),
                    **{
                        "omit_" + q: round(rate([k for k in parts if k != q]), 4)
                        for q in parts
                    },
                )
            )
    assert (len(atlas), len(stability), len(sources)) == (75, 252, 20)
    return {
        "expanded-languages": atlas,
        "stability": stability,
        "source-weighting": sources,
    }
