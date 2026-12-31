"""Check the distributed PDF editions and standalone HTML from the repository root.

Uses PyMuPDF and BeautifulSoup. Optionally compare a separate LaTeX build at
the rendered page level, including embedded vector figures and all references.
"""

import argparse
import csv
import hashlib
import re
import unicodedata
from decimal import Decimal
from pathlib import Path

import pymupdf
from bs4 import BeautifulSoup

HERE = Path(__file__).resolve().parent
STEM = "Speech-in-the-Gaps"
STYLE = "939fc51ef18f06ef77fbe946c20a9e833d6ae1cf4c94aa7291cedf280b3263d9"
PENDING = re.compile(
    r"[A-Z]+(?:NARRATIVE|ABSTRACT|RESULTS?|SENSITIVITY|REVISION|SHORT)|ATLASENGLISH|"
    r"PLACEBLOCK|NUMBERLABEL|PAPERBIB|\?\?|[Tt][Oo][Dd][Oo]\b"
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def grid(s):
    """Check signs and punctuation in numeric rows as well as the digits."""
    s = unicodedata.normalize("NFKC", s)
    return "".join(s.split()).replace("−", "-")


def prose(s):
    # PDF font accents can be separate glyphs, and line breaks add discretionary hyphens.
    return "".join(
        c.casefold() for c in unicodedata.normalize("NFKD", s) if c.isalnum()
    )


def atlas_numbers(soup, atlas):
    """Match every printed panel score with its pooled counts, including prose."""
    with Path("evidence/expanded-languages.csv").open(
        encoding="utf-8", newline=""
    ) as f:
        mapping = {x["language"]: x["panel"] for x in csv.DictReader(f)}
    with Path("evidence/validation/panels-scores.csv").open(
        encoding="utf-8", newline=""
    ) as f:
        scores = {
            (x["panel"], x["model"]): (
                x["clips"],
                format(Decimal(100 * int(x["edits"])) / int(x["units"]), ".2f"),
            )
            for x in csv.DictReader(f)
            if x["metric"] == "cer" and x["stage"] == "kept"
        }
    require(len(scores) == 327 and len(mapping) == 75, "Missing panel source data")
    for tr in atlas:
        q = mapping[tr.th.get_text(strip=True)]
        n, *cells = [x.get_text(strip=True) for x in tr.select("td")]
        for code, cell in zip(
            ("tiny", "global", "v3", "small", "turbo", "large"), cells, strict=True
        ):
            expected = scores.pop((q, code), (n, "—"))
            require(
                (n, cell) == expected, "Panel count or rate mismatch " + q + " " + code
            )
    note = " ".join(soup.select_one("#tab-atlasone").find_next("p").stripped_strings)
    note = " ".join(note.split())
    for key, name in [
        ("parakeet", "Parakeet 110M"),
        ("moonshine", "Moonshine Base"),
        ("k110", "Kirinki 110M v2"),
        ("distil", "Distil Large v3"),
    ]:
        n, value = scores.pop(("en", key))
        require(
            n == "48" and (value + "% for " + name) in note,
            "Mismatched additional English rate " + name,
        )
    require(not scores, "Unprinted model scores")


def inspect_html():
    page = (HERE / (STEM + ".html")).read_text()
    require(not PENDING.search(page), "Unresolved field in reader edition")
    soup = BeautifulSoup(page, "html.parser")
    require(
        not soup.select("script,iframe,img,link[rel=stylesheet],object,embed"),
        "HTML includes external or active content",
    )
    ids = [x["id"] for x in soup.select("[id]")]
    require(len(ids) == len(set(ids)), "Duplicate anchor")
    local = {a["href"][1:] for a in soup.select('a[href^="#"]')}
    require(not local.difference(ids), "Broken anchor")
    with (HERE / "references.tsv").open(encoding="utf-8") as f:
        refs = list(csv.DictReader(f, delimiter="\t"))
    ordered = soup.select("ol.bibliography li")
    citation_ids = {"bib-" + r["key"] for r in refs}
    require(
        len(citation_ids) == len(refs) == len(ordered) and citation_ids <= local,
        "Missing or unused reference",
    )
    for number, (r, item) in enumerate(zip(refs, ordered, strict=True), 1):
        require(
            item["id"] == "bib-" + r["key"]
            and item.a["href"] == r["link"]
            and r["link"].startswith("https://"),
            "Bad reference " + r["key"],
        )
        require(
            all(
                a.get_text(strip=True) == str(number)
                for a in soup.find_all("a", href="#" + item["id"])
            ),
            "Wrong in-text citation number",
        )
    require(
        len(soup.select("figure svg[role=img]")) == 2
        and len(soup.select("figure figcaption")) == 2,
        "Missing or inaccessible vector figure",
    )
    equations = soup.select("div.equation")
    for number, eq in enumerate(equations, 1):
        require(
            eq.math and eq.select_one("span").text == f"({number})", "Lost equation"
        )
    require(len(equations) == 12, "Unexpected formula count")
    atlas = soup.select("#tab-atlasone tbody tr, #tab-atlastwo tbody tr")
    require(
        len(atlas) == 75 and len({r.th.text for r in atlas}) == 75, "Language coverage"
    )
    require(sum(int(r.td.text) for r in atlas) == 3561, "Missing panel recordings")
    require(
        sum(x.get_text(strip=True) != "—" for r in atlas for x in r.select("td")[1:])
        == 323,
        "Invalid number of published panel scores",
    )
    atlas_numbers(soup, atlas)
    rows = [grid(row.get_text()) for row in soup.select("tbody tr")]
    require(
        len(rows) == 189 and len(soup.select("table")) == 22,
        "Missing table or data row",
    )
    for el in soup.select("math"):
        el.replace_with("|")
    chunks = []
    for tag in soup.select(
        "article p,.abstract p,article li,article caption,article figcaption,article h2,article h3"
    ):
        chunks.extend(prose(a) for a in tag.get_text().split("|") if len(prose(a)) > 8)
    print(
        f"HTML contains {len(refs)} cited sources, {len(ids)} anchors, {len(rows)} data rows and 75 panels."
    )
    return refs, rows, chunks


def inspect_pdf(path, kind, refs, rows, chunks, reference=None):
    doc = pymupdf.open(path)
    expected = (
        (612, 792, 104, 509, 69, 755)
        if kind == "main"
        else (444.96, 593.28, 21, 425, 20, 582)
    )
    width, height, x0, x1, y0, y1 = expected
    plain = []
    fonts = set()
    links = []
    require(
        len(doc.get_toc()) >= 30 and all(0 < t[2] <= len(doc) for t in doc.get_toc()),
        "Outline",
    )
    for i, p in enumerate(doc, 1):
        require(
            abs(p.rect.width - width) < 0.1 and abs(p.rect.height - height) < 0.1,
            "Page size",
        )
        require(not p.get_images(), "Raster image in " + kind)
        words = p.get_text("words")
        require(len(words) > 50, f"Orphan page {i} in {kind}")
        require(
            all(x0 <= w[0] < w[2] <= x1 and y0 <= w[1] < w[3] <= y1 for w in words),
            f"Text outside the print area on {kind} {i}",
        )
        require(
            all(
                s["color"] == 0
                for b in p.get_text("dict")["blocks"]
                for l in b["lines"]
                for s in l["spans"]
            ),
            "Nonblack text",
        )
        for d in p.get_drawings():
            for k in ("fill", "color"):
                channels = {round(v * 255) for v in d[k] or []}
                require(
                    len(channels) <= 1 and channels <= {0, 255}, "Nonmonochrome graphic"
                )
        fonts.update(x[0] for x in p.get_fonts())
        links.extend(p.get_links())
        text = p.get_text().strip()
        if i == 1:
            text = re.sub(
                r"Research preprint\. Revised [^.]+\. No external peer review\.",
                "",
                text,
            )
        else:
            require(text.endswith(str(i)), "Missing page number")
            text = text.removesuffix(str(i))
        plain.append(text)
    require(all(doc.extract_font(k)[-1] for k in fonts), "Missing embedded font")
    require(all(0 <= a.get("page", 0) < len(doc) for a in links), "Dangling PDF link")
    urls = {a["uri"] for a in links if "uri" in a}
    dests = {a.get("nameddest") for a in links}
    require({x["link"] for x in refs} <= urls, "Missing bibliography URL")
    require({"cite." + x["key"] for x in refs} <= dests, "Missing printed citation")
    text = "\n".join(plain)
    require(not PENDING.search(text), "Unresolved field in PDF")
    digits = grid(text)
    for row in rows:
        require(row in digits, "HTML table entry missing from PDF at " + row[:85])
    body = prose(text)
    for fragment in chunks:
        require(fragment in body, "Prose interrupted or missing at " + fragment[:68])
    if reference:
        other = pymupdf.open(reference / (kind + ".pdf"))
        require(len(other) == len(doc), "Page count changed")
        for a, b in zip(doc, other, strict=True):
            require(
                a.get_pixmap(dpi=144).samples == b.get_pixmap(dpi=144).samples,
                f"Fresh build differs on {kind} page {a.number + 1}",
            )
        other.close()
    print(
        f"{kind} has {len(doc)} monochrome vector pages, {len(fonts)} embedded fonts and {len(links)} links."
    )
    doc.close()


def check(folder=None):
    require(
        hashlib.sha256((HERE / "latex/nips_2017.sty").read_bytes()).hexdigest()
        == STYLE,
        "Changed NIPS 2017 style",
    )
    html = inspect_html()
    for kind, suffix in (("main", ""), ("tablet", "-tablet")):
        inspect_pdf(HERE / (STEM + suffix + ".pdf"), kind, *html, reference=folder)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--against", type=Path, help="Directory holding rebuilt main.pdf and tablet.pdf"
    )
    check(parser.parse_args().against)
