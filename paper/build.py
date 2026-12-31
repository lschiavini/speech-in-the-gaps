"""Build the paper from its LaTeX source. Run from the repository root."""

import argparse
import csv
import html
import re
import shutil
import subprocess
import tempfile
from html.parser import HTMLParser
from pathlib import Path

from assets import HERE, generate

STEM = "Speech-in-the-Gaps"
TEX = HERE / "latex"
REPO = "https://github.com/lschiavini/speech-in-the-gaps"


def convert(s):
    cmd = [
        "pandoc",
        "--from=latex",
        "--to=html5",
        "--math-method=mathml",
        "--wrap=none",
        "--fail-if-warnings",
    ]
    return subprocess.run(
        cmd, input=s, text=True, stdout=subprocess.PIPE, check=True
    ).stdout.strip()


class Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.data = []

    def handle_data(self, s):
        self.data.append(s)


def plain(s):
    parser = Text()
    parser.feed(s)
    return " ".join("".join(parser.data).replace("\u00ad", "").split())


def bibliography(folder, indices):
    bbl = (folder / "main.bbl").read_text()
    entries = re.split(r"\\bibitem\{([^}]+)\}", bbl.split(r"\end{thebibliography}")[0])[
        1:
    ]
    raw = []
    for i, (k, entry) in enumerate(zip(entries[0::2], entries[1::2], strict=True), 1):
        if str(i) != indices[k]:
            raise ValueError("Wrong BibTeX numbering")
        raw.append("PAPERBIB" + k + "X\n\n" + entry.replace(r"\newblock", "").strip())
    rendered = convert("\n\n".join(raw))
    parts = re.split(r"<p>PAPERBIB([a-z0-9]+)X</p>", rendered)[1:]
    if len(parts) != len(entries):
        raise ValueError("Lost reference during conversion")
    out = ['<h2 id="references">References</h2>', '<ol class="bibliography">']
    export = []
    for k, r in zip(parts[0::2], parts[1::2], strict=True):
        row = r.strip().removeprefix("<p>").removesuffix("</p>")
        link = re.search(r'<a href="([^"]+)">(.+?)</a>', row)
        if not link:
            raise ValueError("No source link for " + k)
        authors = plain(row[: link.start()]).rstrip(".")
        venue = plain(row[link.end() :]).lstrip(". ")
        title = plain(link[2])
        export.append([k, authors, title, venue, html.unescape(link[1])])
        out.append(f'<li id="bib-{k}">{row}</li>')
    out.append("</ol>")
    return "\n".join(out), export


def web(folder, assets):
    """Use the printed numbering and BibTeX output in the standalone HTML."""
    src = (TEX / "main.tex").read_text()
    aux = (folder / "main.aux").read_text()
    labels = dict(re.findall(r"\\newlabel\{([^}]+)\}\{\{([^}]+)\}", aux))
    indices = dict(re.findall(r"\\bibcite\{([^}]+)\}\{([^}]+)\}", aux))
    bib, export = bibliography(folder, indices)
    title = re.search(r"pdftitle=\{([^}]+)\}", src)[1]
    date = re.search(r"Revised ([^.]+)\.", src)[1]
    abstract = src.split(r"\begin{abstract}")[1].split(r"\end{abstract}")[0]
    article = src.split(r"\end{abstract}")[1].split(r"\phantomsection")[0]
    appendix = (TEX / "appendix.tex").read_text()

    def expand(match):
        name = match[1]
        if name in assets.html:
            return match[0]
        return (TEX / (name + ".tex")).read_text()

    article = re.sub(r"\\input\{([^}]+)\}", expand, article)
    navigation = []

    def render(s, appendix=False):
        blocks = {}
        sections = {}
        counters = [0, 0]

        def add(block):
            key = "PLACEBLOCK" + str(len(blocks)) + "X"
            blocks[key] = block
            return "\n\n" + key + "\n\n"

        def obj(match):
            name = match[1]
            tag, k = name.split("/")
            label = ("tab:" if tag == "tables" else "fig:") + k
            return add(assets.html[name].replace("NUMBERLABEL", labels[label]))

        def heading(match):
            sub = match[1] == "subsection"
            if not sub:
                counters[0] += 1
                counters[1] = 0
            else:
                counters[1] += 1
            n = chr(64 + counters[0]) if appendix else str(counters[0])
            if sub:
                n += "." + str(counters[1])
            ident = (match[3] or "section-" + n).replace(":", "-")
            if match[3] and labels[match[3]] != n:
                raise ValueError("Section numbering differs at " + ident)
            name = html.escape(match[2])
            header = f'<span class="secno">{n}</span> {name}'
            if not sub:
                navigation.append((ident, n, name))
            if ident in sections:
                raise ValueError("Duplicate section ID")
            sections[ident] = header
            level = 3 if sub else 2
            return add(f'<h{level} id="{ident}">{header}</h{level}>')

        def cite(match):
            return (
                "["
                + ", ".join(
                    r"\href{\#bib-" + k + "}{" + indices[k] + "}"
                    for k in match[1].split(",")
                )
                + "]"
            )

        def ref(match):
            return (
                r"\href{\#" + match[1].replace(":", "-") + "}{" + labels[match[1]] + "}"
            )

        def equation(match):
            nonlocal eqnum
            eqnum += 1
            formula = match[1].strip()
            key = re.search(r"\\label\{([^}]+)\}", formula)
            ident = "eq-" + str(eqnum)
            if key:
                formula = formula.replace(key[0], "")
                ident = key[1].replace(":", "-")
                if labels[key[1]] != str(eqnum):
                    raise ValueError("Equation numbering mismatch")
            math = (
                convert(r"\[" + formula.strip() + r"\]")
                .removeprefix("<p>")
                .removesuffix("</p>")
            )
            return add(
                f'<div class="equation" id="{ident}">{math}<span>({eqnum})</span></div>'
            )

        s = re.sub(r"\\(?:printbreak|readerbreak|clearpage|newpage|pagebreak)\b", "", s)
        s = re.sub(
            r"\\(section|subsection)\{([^}]+)\}\s*(?:\\label\{([^}]+)\})?", heading, s
        )
        s = re.sub(r"\\input\{([^}]+)\}", obj, s)
        s = re.sub(
            r"\\begin\{equation\}(.+?)\\end\{equation\}", equation, s, flags=re.DOTALL
        )
        s = re.sub(r"\\cite\{([^}]+)\}", cite, s)
        s = re.sub(r"\\ref\{([^}]+)\}", ref, s)
        s = re.sub(r"\\paragraph\{([^}]+)\}\s*", lambda m: r"\textbf{" + m[1] + "} ", s)
        page = convert(s)
        for key, block in blocks.items():
            needle = "<p>" + key + "</p>"
            if page.count(needle) != 1:
                raise ValueError("Lost block " + needle)
            page = page.replace(needle, block)
        return page

    eqnum = 0
    intro = render(abstract)
    body = render(article)
    navigation.append(("references", "", "References"))
    end = render(appendix, True)
    nav = "".join(f'<li><a href="#{i}">{n} {t}</a></li>' for i, n, t in navigation)
    stylesheet = (HERE / "style.css").read_text()
    src_title, sub = map(html.escape, title.split(": ", 1))
    result = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="author" content="Lucas Schiavini">
<meta name="description" content="{html.escape(plain(intro))}">
<title>{html.escape(title)}</title>
<style>{stylesheet}</style>
</head>
<body>
<main id="top">
<header>
<h1>{src_title}<span>{sub}</span></h1>
<p class="author">Lucas Schiavini</p>
<p class="meta">Research preprint · Revised {date} · No external peer review</p>
<p class="meta"><a href="{REPO}">Code and evidence</a> &nbsp; · &nbsp; <a href="{REPO}/blob/main/paper/{STEM}.pdf">LaTeX PDF</a></p>
</header>
<section class="abstract"><h2>Abstract</h2>{intro}</section>
<details><summary>Contents</summary><nav aria-label="Contents"><ol>{nav}</ol></nav></details>
<article>
{body}
{bib}
{end}
</article>
<footer><a href="#top">Back to title</a> · <a href="{REPO}/tree/main/validation">Replication guide</a></footer>
</main>
</body>
</html>
"""
    return result, export


def write_html(folder, assets, dest):
    page, refs = web(folder, assets)
    (dest / (STEM + ".html")).write_text(page)
    with (dest / "references.tsv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["key", "authors", "title", "venue", "link"])
        w.writerows(refs)


def compile_pdf(tmp, kind):
    subprocess.run(["make", kind + ".pdf"], cwd=tmp, check=True)
    log = (tmp / (kind + ".log")).read_text(errors="replace")
    for s in (
        "Overfull",
        "undefined references",
        "undefined citations",
        "Missing character",
        "Label(s) may have changed",
    ):
        if s in log:
            raise ValueError("Unresolved LaTeX issue in " + kind + ": " + s)


def build(check=False):
    assets = generate()
    assets.save(TEX, check)
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        shutil.copytree(
            TEX,
            tmp / "latex",
            ignore=shutil.ignore_patterns(
                "*.pdf", "*.aux", "*.log", "*.bbl", "*.blg", "*.out"
            ),
        )
        for kind in ("main", "tablet"):
            compile_pdf(tmp / "latex", kind)
            suffix = "" if kind == "main" else "-tablet"
            shutil.copyfile(
                tmp / "latex" / (kind + ".pdf"), tmp / (STEM + suffix + ".pdf")
            )
        write_html(tmp / "latex", assets, tmp)
        for p in tmp.iterdir():
            if p.is_file():
                if check:
                    if (
                        p.suffix != ".pdf"
                        and p.read_bytes() != (HERE / p.name).read_bytes()
                    ):
                        raise ValueError("Manuscript output out of date " + p.name)
                else:
                    shutil.copyfile(p, HERE / p.name)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--check",
        action="store_true",
        help="Build in a temporary directory and check the saved sources, HTML and bibliography.",
    )
    build(p.parse_args().check)
