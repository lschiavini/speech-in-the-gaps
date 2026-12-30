"""Same twelve recordings per panel. Character scoring avoids a whitespace assumption."""

from engine import (
    W,
    R,
    load,
    make,
    models,
    joined,
    sha,
    rows,
    save,
    Path,
    np,
    sys,
    json,
    subprocess,
)
from rapidfuzz.distance import Levenshtein
import re, unicodedata, csv

panels = json.loads(Path("locales.json").read_text()) | {"kmr": None, "nn-NO": None}
packs = {
    code: path
    for path, codes in (
        line.split() for line in Path("evidence/inventory.txt").read_text().splitlines()
    )
    for code in codes.split(",")
}
packs.update(en="en-ru-uk.tzf", bn="bn.tzf", fa="fa.tzf")


def panel(code):
    if code == "ku-Kurmanji":
        return "kmr"
    if code == "no-Nynorsk":
        return "nn-NO"
    return re.split("[-_]", code)[0]


def primary(code):
    return code in panels or code in [
        "uz-Latn",
        "no-Bokmål",
        "no-Nynorsk",
        "zh-Hans",
        "ku-Sorani",
        "ku-Kurmanji",
    ]


def chars(s):
    return "".join(
        c
        for c in unicodedata.normalize("NFC", s.casefold())
        if unicodedata.category(c)[0] in "LMN"
    )


def items(q):
    return json.loads((W / f"lang-{q}.json").read_text())


def plan(name):
    if name == "tiny":
        return sorted(packs)
    if name == "global":
        return "en es fr de it pt pl zh ja ko ar vi".split()
    if name == "v3":
        return "bg hr cs da nl en et fi fr de el hu it lv lt pl pt ro sk sl es sv ru uk".split()
    if name in ["k110", "moonshine", "parakeet", "distil"]:
        return ["en"]
    if name not in models:
        raise KeyError(name)
    return sorted(
        set(panels)
        - {"ky", "ku", "kmr", "or"}
        - ({"yue"} if name == "small" else set())
    )


def run(name):
    path = R / f"lang-{name}.jsonl"
    done = {(a["mode"], a["file"]) for a in rows(path)}
    m = None if name == "tiny" else make(name)
    for code in plan(name):
        q = panel(code) if name == "tiny" else code
        for a in items(q):
            if (code, a["file"]) in done:
                continue
            x = load(W / a["file"])
            if name == "tiny":
                cmd = ["work/run", "work/lang/" + packs[code], "work/vad.onnx", code]
                r = subprocess.run(
                    cmd,
                    input=x.astype("<f4").tobytes(),
                    stdout=subprocess.PIPE,
                    check=True,
                )
                hyp = " ".join(
                    w["text"]
                    for line in r.stdout.splitlines()
                    for w in json.loads(line)
                )
            else:
                lang = "nn" if q == "nn-NO" else q
                hyp = joined(m.run(x, 0, lang=lang))
            ref, h = chars(a["ref"]), chars(hyp)
            assert ref
            save(W / path.name, dict(mode=code, file=a["file"], hyp=hyp))
            save(
                path,
                dict(
                    panel=q,
                    mode=code,
                    file=a["file"],
                    primary=name != "tiny" or primary(code),
                    n=len(ref),
                    edits=Levenshtein.distance(ref, h),
                    length=len(h),
                    digest=sha(hyp.encode()),
                ),
            )
        print(name, q, code, flush=True)


def verify():
    assert len(panels) == 75 and len(packs) == 94
    assert sorted(panel(c) for c in packs if primary(c)) == sorted(panels)
    manifest = []
    for q in panels:
        a = items(q)
        assert len(a) == 12
        for x in a:
            assert sha((W / x["file"]).read_bytes()) == x["sha"]
            manifest.append(
                dict(
                    file=x["file"],
                    audio=x["sha"],
                    ref=sha(x["ref"].encode()),
                    seconds=x["seconds"],
                )
            )
    path = R / "languages-manifest.json"
    path.write_text(json.dumps(manifest, indent=1))
    original = Path("evidence") / path.name
    if original.exists() and json.loads(original.read_text()) != manifest:
        raise ValueError("Language inputs changed")


if __name__ == "__main__":
    if sys.argv[1] == "verify":
        verify()
    else:
        run(sys.argv[1])
