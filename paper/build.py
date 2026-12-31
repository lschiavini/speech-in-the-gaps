"""Render the self-contained article and typeset the same source with Chromium."""

import csv
import json
import os
import re
import shutil
import subprocess
import sys
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
E = HERE.parent / "evidence"
REPO = "https://github.com/lschiavini/speech-in-the-gaps"
REV = "6a916dd37eee89aa311cbaa4f16f0be9c0b31857"
STEM = "Speech-in-the-Gaps"
NAMES = {
    "tiny": "TinyASR",
    "parakeet": "Parakeet 110M",
    "moonshine": "Moonshine Base",
    "k110": "Kirinki 110M v2",
    "global": "Kirinki Global",
    "v3": "Parakeet v3",
    "small": "Whisper Small",
    "distil": "Distil Large v3",
    "turbo": "Whisper Turbo",
    "large": "Whisper Large v3",
}


def read(path, delimiter=","):
    with path.open(encoding="utf-8") as stream:
        return list(csv.DictReader(stream, delimiter=delimiter))


def data(tag):
    return read(E / (tag + ".csv"))


def index(tag, *cols):
    rows = data(tag)
    d = {tuple(r[k] for k in cols): r for r in rows}
    assert len(d) == len(rows)
    return d


def fmt(n, d=2):
    return f"{float(n):.{d}f}" if n != "" else "—"


def evidence_link(key):
    files = {
        "t1": "pool-manifest.json",
        "t2": "expanded-languages.csv",
        "t3": "new-sounds.csv",
        "t4": "replication-summary.csv",
        "t5": "new-speech.csv",
        "t6": "latency-summary.csv",
        "f1": "filter-replay.jsonl",
        "f2": "contrasts.csv",
    }
    name = "expanded-languages.csv" if key.startswith("tA") else files[key]
    assert (E / name).is_file()
    return (
        f'<a class="data-link" href="{REPO}/blob/{REV}/evidence/{name}">Source data</a>'
    )


def table(key, head, body, caption, kind=""):
    assert all(len(row) == len(head) for row in body)
    h = "".join(f'<th scope="col">{s}</th>' for s in head)
    b = "".join(
        '<tr><th scope="row">'
        + str(r[0])
        + "</th>"
        + "".join(f"<td>{s}</td>" for s in r[1:])
        + "</tr>\n"
        for r in body
    )
    return f'''<figure id="t{key}" class="{kind}"><div class="scroll" role="region" aria-label="Table {key}" tabindex="0">
<table aria-describedby="c{key}"><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>
<figcaption id="c{key}"><b>Table {key}.</b> {caption} {evidence_link(f"t{key}")}</figcaption></figure>'''


def tables():
    d = {}
    d["samples"] = table(
        1,
        ["Collection", "Discovery", "Follow-up", "Unit"],
        [
            ["Multilingual sample", "900", "1,944", "Recordings"],
            ["Other English speech", "60", "37", "Recordings"],
            ["Unique short speech", "960", "1,981", "Recordings"],
            ["ESC-50 controls", "3", "30", "Sounds"],
        ],
        "Distinct inputs by phase. The discovery word test included 60 additional clips and 24 FLEURS clips already in the multilingual sample. The address and all replays are separate.",
        "design",
    )
    d["pipelines"] = table(
        2,
        ["System family", "Execution and decoding", "Panels"],
        [
            ["TinyASR [[tiny]]", "Native, beam width 4, internal VAD", "75"],
            ["Kirinki [[kirinki]]", "Portable C++, verbatim output", "1 / 12"],
            ["Parakeet [[sherpa parakeet]]", "ONNX INT8, greedy", "1 / 24"],
            ["Moonshine Base [[moonshine]]", "ONNX INT8, greedy", "1"],
            ["Whisper [[mlx]]", "MLX FP16, language supplied", "70 / 71 / 71"],
            ["Distil-Whisper [[distil]]", "MLX FP16, English", "1"],
        ],
        "Language coverage. Counts follow the order 110M v2 and Global for Kirinki, 110M and 0.6B v3 for Parakeet, and Small, Turbo and Large v3 for Whisper. Parakeet v3 selected its own language. VAD denotes voice activity detection.",
        "systems",
    )
    sounds = index("new-sounds", "model", "group", "arm")
    cost = index("filter-cost", "model", "group")
    d["sounds"] = table(
        3,
        [
            "Pipeline",
            "Positive<br>before",
            "Positive<br>kept",
            "Words<br>before",
            "Words<br>kept",
            "Speech<br>emptied",
        ],
        [
            [label]
            + [
                sounds[n, "all", a][k]
                for k in ("positive", "words")
                for a in ("returned", "kept")
            ]
            + [cost[n, "English"]["lost_clips"]]
            for n, label in NAMES.items()
        ],
        "Outputs on 30 ESC-50 clips before and after the project filter. The last column counts new English speech clips whose nonempty normalized character output became empty (out of 109). Only the last four pipelines use the filter.",
    )
    summary = index("replication-summary", "scope", "rival")
    r = []
    for n in ("global", "v3", "small", "turbo", "large"):
        a = summary["expanded", n]
        r.append(
            [NAMES[n], a["panels"]]
            + [summary[g, n]["tiny_lower"] for g in ("primary", "reserve", "expanded")]
            + [a["tied"], a["rival_lower"]]
        )
    d["stability"] = table(
        4,
        ["System", "Shared", "Primary", "Reserve", "Both", "Ties", "Rival"],
        r,
        'Panels with lower CER for TinyASR in the primary half, reserve and both halves pooled. The final two columns count pooled ties and panels favoring the rival. The five multilingual rivals have different coverage. See <a href="#appendix">Appendix A</a> for individual rates.',
    )
    speech = index("new-speech", "model", "panel", "arm")
    addr = index("normalizers", "model", "sample")

    def wer(row):
        if not row:
            return "—"
        return fmt(100 * float(row["errors"]) / float(row["words"]))

    def median_wer(n):
        row = addr[n, "Stanford"]
        return fmt(100 * float(row["edits"]) / float(row["n"]))

    discovery = index("corpus", "model", "dataset")
    eq = index("source-weighting", "model", "arm")
    d["words"] = table(
        5,
        [
            "Pipeline",
            "Stanford",
            "First<br>English",
            "New<br>English",
            "Equal<br>weight",
            "Brazilian<br>Portuguese",
        ],
        [
            [
                label,
                median_wer(n),
                wer(discovery[n, "English"]),
                wer(speech[n, "English", "kept"]),
                fmt(eq[n, "kept"]["equal_source"]),
                wer(speech.get((n, "pt", "kept"))),
            ]
            for n, label in NAMES.items()
        ],
        "WER (%) after filtering where applicable. Stanford gives the median of 30 passes. The first English set has 1,349 words. New English and Brazilian Portuguese have 2,084 and 1,771 words. The equal-weight column averages the three new English source rates. A dash denotes an untested pair.",
    )
    d["timing"] = table(
        6,
        ["Pipeline", "First, ms", "Median, ms", "P95, ms", "Speed"],
        [
            [
                NAMES.get(x["model"], "TinyASR resident"),
                fmt(x["first_ms"], 0),
                fmt(x["median_ms"], 1),
                fmt(x["p95_ms"], 1),
                fmt(x["rtfx"], 1) + "×",
            ]
            for x in data("latency-summary")
        ],
        "Single-worker timing on one Mac. The first call includes construction and excludes Python startup, downloads and audio loading. Warm median and 95th percentile summarize 36 calls. Larger multiples of real time indicate faster throughput.",
    )
    return d


def plot(key, title, desc, height, marks, caption):
    return f'''<figure class="plot" id="f{key}"><div class="scroll" tabindex="0" role="region" aria-label="{title}">
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 620 {height}" role="img" aria-labelledby="ft{key} fd{key}">
<title id="ft{key}">{title}</title><desc id="fd{key}">{desc}</desc>
<g fill="currentColor" font-family="Arial, sans-serif" font-size="14">{"".join(marks)}</g></svg></div>
<figcaption><b>Figure {key}.</b> {caption} {evidence_link(f"f{key}")}</figcaption></figure>'''


def text(x, y, s, anchor="middle", bold=False):
    return f'<text x="{x:g}" y="{y:g}" text-anchor="{anchor}" font-weight="{700 if bold else 400}">{s}</text>'


def line(x, y, u, v, w=1, grid=False):
    style = ' stroke-dasharray="3 4" opacity=".35"' if grid else ""
    return f'<path d="M{x:g},{y:g} L{u:g},{v:g}" stroke="currentColor" stroke-width="{w}"{style}/>'


def pauseplot():
    rows = [json.loads(r) for r in (E / "filter-replay.jsonl").read_text().splitlines()]
    assert [r["seed"] for r in rows] == list(range(30))
    assert (
        sum(r["raw"] for r in rows) == 468 and sum(bool(r["raw"]) for r in rows) == 28
    )
    assert all(r["filtered"] == (157 if r["seed"] == 17 else 0) for r in rows)
    a = [text(40, 17, "Normalized words", "start", True)]
    for t in range(0, 161, 40):
        y = 194 - t
        a.extend([text(30, y + 4, t, "end"), line(40, y, 605, y, 1, bool(t))])
    for r in rows:
        i = r["seed"]
        x = 50 + i * 18.8
        for k, width in (("raw", 11), ("filtered", 10)):
            h = r[k]
            if h:
                fill = "currentColor" if k == "filtered" else "none"
                a.append(
                    f'<rect x="{x - width / 2:g}" y="{194 - h}" width="{width}" height="{h}" fill="{fill}" stroke="currentColor" stroke-width="1.2"/>'
                )
        if i in (0, 5, 10, 12, 15, 17, 21, 25, 29):
            a.append(text(x, 213, i, bold=i in (12, 17, 21)))
        if r["raw"] >= 60:
            a.append(text(x, 187 - r["raw"], r["raw"], bold=True))
    a.extend(
        [
            text(322, 235, "Process seed"),
            '<rect x="410" y="36" width="12" height="12" fill="none" stroke="currentColor"/>',
            text(430, 47, "Library return", "start"),
            '<rect x="410" y="59" width="12" height="12"/>',
            text(430, 70, "Kept by filter", "start"),
        ]
    )
    return plot(
        1,
        "Word counts by process seed",
        "A single 157-word output survived. Two other large returns, 100 and 65 words, were removed.",
        240,
        a,
        "Thirty fresh process starts on one 5.18-second pause. Open bars show normalized word counts from MLX Whisper Turbo. Black fill marks words retained by the additional filter. Only seed 17 produced retained words. The seeds index repeated decodes of the same input.",
    )


def forest():
    contrasts = index("contrasts", "scope", "panel", "rival")

    def xpos(z):
        return 137 + (z + 4) * 49

    a = [text(467, 16, "Δ CER [95% interval]"), text(608, 16, "Holm p", "end")]
    for z in range(-4, 2):
        x = xpos(z)
        a.extend(
            [
                line(x, 42, x, 117, 1.15, z != 0),
                line(x, 142, x, 221, 1.15, z != 0),
                text(x, 244, str(z).replace("-", "−")),
            ]
        )
    for i, (q, m, title) in enumerate(
        [
            ("it", "large", "Italian · Large v3"),
            ("pt", "turbo", "Brazilian Portuguese · Turbo"),
        ]
    ):
        a.append(text(2, 35 + 100 * i, title, "start", True))
        for j, (scope, label) in enumerate(
            [("primary", "Primary"), ("reserve", "Reserve"), ("expanded", "Pooled")]
        ):
            r = contrasts[scope, q, m]
            lo, hi, delta, p = [float(r[k]) for k in ("lo", "hi", "delta", "holm")]
            f = lambda v: f"{v:.2f}".replace("-", "−")
            y = 55 + 100 * i + 26 * j
            a.extend(
                [
                    text(2, y + 5, label, "start"),
                    line(xpos(lo), y, xpos(hi), y, 2),
                    line(xpos(lo), y - 4, xpos(lo), y + 4, 1.3),
                    line(xpos(hi), y - 4, xpos(hi), y + 4, 1.3),
                    f'<circle cx="{xpos(delta):.3f}" cy="{y}" r="4.5"/>',
                    text(467, y + 5, f"{f(delta)} [{f(lo)}, {f(hi)}]"),
                    text(
                        608,
                        y + 5,
                        f"{p:.6f}".rstrip("0") if p < 0.001 else format(p, ".3g"),
                        "end",
                    ),
                ]
            )
    a.append(text(260, 266, "Difference in percentage points"))
    return plot(
        2,
        "Paired differences relative to TinyASR",
        "The Italian gap reversed on the reserve. The Portuguese difference stayed negative. Only the pooled Portuguese contrast remained significant in the expanded sample.",
        273,
        a,
        "The two comparisons selected by the primary Holm procedure. Left of zero favors the named Whisper model. Lines show unadjusted 95% paired bootstrap intervals. The exact tests adjust within each sample definition. Each half has 36 clips per language. The pooled row uses all 72.",
    )


def appendix():
    rows = data("expanded-languages")
    assert len(rows) == 75 and sum(int(r["clips"]) for r in rows) == 1944
    assert sum(bool(r[n]) for r in rows for n in NAMES) == 327
    figures = []
    for i in range(3):
        group = rows[25 * i : 25 * i + 25]
        columns = ("tiny", "global", "v3", "small", "turbo", "large")
        body = [
            [r["language"], r["clips"]] + [fmt(r[n], 1) for n in columns] for r in group
        ]
        caption = "Pooled CER (%). Columns give TinyASR, Kirinki Global, Parakeet v3, Whisper Small, Turbo and Large v3. A dash denotes an untested pair."
        if i == 0:
            en = next(r for r in rows if r["panel"] == "en")
            caption += (
                " Four systems ran only in English. Their rates were "
                + ", ".join(
                    NAMES[n] + " " + fmt(en[n], 1) + "%"
                    for n in ("parakeet", "moonshine", "k110", "distil")
                )
                + "."
            )
        elif i == 1:
            caption += " Insertions can produce rates above 100%. The units are Unicode code points after normalization, including combining marks."
        else:
            caption += " Portuguese denotes Brazilian Portuguese. The Serbian row uses the reference alphabet, before transliteration."
        t = table(
            f"A{i + 1}",
            ["Language", "n", "Tiny", "Global", "P. v3", "Small", "Turbo", "Large"],
            body,
            caption,
            "atlas",
        )
        anchor = "appendix" if i == 0 else f"appendix-{i + 1}"
        figures.append(f'''<section class="leaf supplement" id="{anchor}">
<h2><span>A{i + 1}</span> {group[0]["language"]} to {group[-1]["language"]}</h2>
<p class="guide">Expanded language panels &nbsp; / &nbsp; Kept text &nbsp; / &nbsp; <i>n</i> recordings per row</p>{t}</section>''')
    return "\n".join(figures)


def cite_article(s):
    refs = {r["key"]: r for r in read(HERE / "references.tsv", "\t")}
    used = []

    def cite(match):
        links = []
        for k in match[1].split():
            if k not in used:
                used.append(k)
                anchor = f' id="cited-{k}"'
            else:
                anchor = ""
            links.append(
                f'<a{anchor} href="#ref-{k}" aria-label="Reference {used.index(k) + 1}">{used.index(k) + 1}</a>'
            )
        return '<span class="cite">[' + ", ".join(links) + "]</span>"

    s = re.sub(r"\[\[([a-z ]+)\]\]", cite, s)
    assert len(used) == len(refs) == 27
    assert set(used) == set(refs), set(used) ^ set(refs)
    entries = []
    for i, k in enumerate(used, 1):
        r = refs[k]
        url = escape(r["link"])
        doi = (
            "doi:" + url.removeprefix("https://doi.org/")
            if url.startswith("https://doi.org/")
            else ""
        )
        if doi:
            doi = ' <span class="doi">' + doi + "</span>"
        entries.append(
            f'''<li id="ref-{k}"><a class="num" href="#cited-{k}" aria-label="Back to citation {i}">[{i}]</a>{escape(r["authors"])}. <a class="pub" href="{url}">{escape(r["title"])}.</a> <em>{escape(r["venue"])}.</em>{doi}</li>'''
        )
    pages = []
    for i, (first, last) in enumerate(((0, 8), (8, 18), (18, 27))):
        heading = "References" if not i else "References <small>continued</small>"
        anchor = "refs" if not i else "refs-" + str(i + 1)
        pages.append(
            f'<section id="{anchor}" class="leaf refs"><h2>{heading}</h2><ol start="{first + 1}">'
            + "\n".join(entries[first:last])
            + "</ol></section>"
        )
    return s.replace("{{references}}", "\n".join(pages))


def build():
    title = "Speech in the Gaps: How filtering and sample selection affect local speech recognition benchmarks"
    fragments = tables() | {
        "pauseplot": pauseplot(),
        "forest": forest(),
        "repo": REPO,
        "rev": REV,
        "snapshot": f"{REPO}/blob/{REV}",
        "appendix": appendix(),
    }
    s = (HERE / "manuscript.html").read_text()
    for k, fragment in fragments.items():
        token = "{{" + k + "}}"
        assert token in s, k
        s = s.replace(token, fragment)
    s = cite_article(s).replace(f'/blob/{REV}/evidence"', f'/tree/{REV}/evidence"')
    assert "{{" not in s and "[[" not in s
    css = (HERE / "style.css").read_text()
    html = f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title><meta name="author" content="Lucas Schiavini">
<meta name="citation_title" content="{title}"><meta name="citation_author" content="Schiavini, Lucas">
<meta name="citation_publication_date" content="2026/12/31">
<meta name="citation_pdf_url" content="https://raw.githubusercontent.com/lschiavini/speech-in-the-gaps/main/paper/{STEM}.pdf">
<style>{css}</style></head>
<body><main><article>{s}</article><footer><a href="#top">Back to title</a> &nbsp; / &nbsp; <a href="{REPO}">Data and code</a></footer></main></body></html>'''
    ids = re.findall(r' id="([^"]+)"', html)
    assert len(set(ids)) == len(ids)
    assert set(re.findall(r'href="#([^"]+)"', html)) <= set(ids)
    return html


BOOKMARKS = [
    (1, "Title and abstract"),
    (1, "1  Introduction"),
    (1, "2  Materials and methods"),
    (2, "2.2  Recognition pipelines"),
    (2, "2.4  Scoring and inference"),
    (1, "3  Results"),
    (2, "3.2  Suppression on sounds and speech"),
    (2, "3.3  The two primary differences"),
    (2, "3.5  Stability across language panels"),
    (2, "3.6  Word accuracy and source mix"),
    (2, "3.7  Runtime and process state"),
    (1, "4  Discussion"),
    (1, "5  Limitations and 6  Conclusion"),
    (1, "7  Research transparency"),
    (1, "References"),
    (2, "References 9–18"),
    (2, "References 19–27"),
    (1, "Appendix A · Language panels"),
    (2, "A2  Gujarati to Norwegian Bokmål"),
    (2, "A3  Norwegian Nynorsk to Vietnamese"),
]


def check_pdf(doc):
    assert len(doc) == len(BOOKMARKS), (
        "Pagination changed. Check print fonts and Chromium version."
    )
    links = [link for page in doc for link in page.get_links()]
    targets = {
        link["nameddest"]
        for link in links
        if link.get("page", -1) >= 0 and "nameddest" in link
    }
    urls = {link["uri"] for link in links if "uri" in link}
    assert all(url.startswith("https://") for url in urls)
    for r in read(HERE / "references.tsv", "\t"):
        assert (
            r["link"] in urls and {"ref-" + r["key"], "cited-" + r["key"]} <= targets
        ), r["key"]
    for page in doc:
        assert len(page.get_text().strip()) > 400
        assert all(
            -1 <= w[0] and w[2] <= page.rect.width + 1 for w in page.get_text("words")
        )


def finalize_pdf(path, output):
    import pymupdf

    with pymupdf.open(path) as doc:
        check_pdf(doc)
        doc.set_metadata(
            {
                **doc.metadata,
                "author": "Lucas Schiavini",
                "subject": "Research preprint, 31 December 2026",
                "keywords": "ASR, multilingual speech recognition, filtering, paired evaluation",
            }
        )
        doc.set_toc(
            [[level, title, i] for i, (level, title) in enumerate(BOOKMARKS, 1)]
        )
        doc.save(output, garbage=3, deflate=True)
    with pymupdf.open(output) as doc:
        check_pdf(doc)
        assert len(doc.get_toc()) == len(BOOKMARKS)


def print_pdf(src):
    exe = (
        os.getenv("CHROME")
        or shutil.which("chromium")
        or shutil.which("google-chrome")
        or "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    )
    with TemporaryDirectory() as d:
        pdf = Path(d) / "paper.pdf"
        proc = subprocess.run(
            [
                exe,
                "--headless",
                "--disable-background-networking",
                "--disable-extensions",
                "--no-first-run",
                "--disable-gpu",
                "--no-pdf-header-footer",
                f"--user-data-dir={d}/profile",
                f"--print-to-pdf={pdf}",
                src.as_uri(),
            ],
            check=False,
            timeout=75,
            capture_output=True,
            text=True,
        )
        if proc.returncode or not pdf.is_file():
            raise RuntimeError(proc.stderr[-800:])
        finalize_pdf(pdf, src.with_suffix(".pdf"))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Remove -O to keep manuscript checks enabled")
    src = HERE / (STEM + ".html")
    document = build()
    if "--check" in sys.argv:
        assert src.read_text() == document, (
            "Stale article. Rebuild with python3 paper/build.py."
        )
    else:
        src.write_text(document, encoding="utf-8")
        if "--html-only" not in sys.argv:
            print_pdf(src)
    print("Verified manuscript, 27 references, 75 language panels and internal links.")
