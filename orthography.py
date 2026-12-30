"""Frozen normalizer and supplementary script checks."""

import unicodedata as ud
from collections import Counter

from rapidfuzz.distance import Levenshtein as lev
from whisper_normalizer.english import EnglishTextNormalizer

from languages import chars

official = EnglishTextNormalizer(compat="whisper")


def compat(s):
    return official(s.replace("’", "'").replace("—", " ").replace("–", " ")).strip()


def edit(a, b, normalizer):
    s = normalizer(a).split()
    h = normalizer(b).split()
    return len(s), lev.distance(s, h)


LATIN = str.maketrans(
    dict(
        zip(
            "абвгдђежзијклљмнњопрстћуфхцчџш",
            [
                "a",
                "b",
                "v",
                "g",
                "d",
                "đ",
                "e",
                "ž",
                "z",
                "i",
                "j",
                "k",
                "l",
                "lj",
                "m",
                "n",
                "nj",
                "o",
                "p",
                "r",
                "s",
                "t",
                "ć",
                "u",
                "f",
                "h",
                "c",
                "č",
                "dž",
                "š",
            ],
            strict=True,
        )
    )
)


def dominant(s):
    # Triage only. Unicode names have exceptions and are not language labels.
    labels = Counter(ud.name(c, "UNKNOWN").split()[0] for c in s if c.isalpha())
    return labels.most_common(1)[0][0] if labels else ""


def orthography(q, ref, hyp):
    a, b = map(chars, (ref, hyp))
    x, y = dominant(a), dominant(b)
    latin = a.translate(LATIN) if q == "sr" else ""
    return dict(
        reference_letters=x,
        output_letters=y,
        mismatch=int(bool(x and y and x != y)),
        latin_n=len(latin),
        latin_edits=lev.distance(latin, b.translate(LATIN)) if latin else 0,
    )
