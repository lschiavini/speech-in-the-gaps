# Scientific manuscript

[11-page LaTeX PDF](Speech-in-the-Gaps.pdf) · [LaTeX source](latex) · [20-page tablet PDF](Speech-in-the-Gaps-tablet.pdf) · [Download the standalone HTML](https://github.com/lschiavini/speech-in-the-gaps/raw/refs/heads/main/paper/Speech-in-the-Gaps.html) · [Bibliography](references.tsv)

Lucas Schiavini. *Speech in the Gaps: How filtering and sample selection affect local speech recognition benchmarks.* Research preprint 1.0, 31 December 2026. The manuscript reports [experiment 2.0.0](https://github.com/lschiavini/speech-in-the-gaps/tree/6a916dd37eee89aa311cbaa4f16f0be9c0b31857). Its review was AI-assisted. It has had no external human peer review.

All three editions include two vector figures, six main tables, all 75 language panels and 27 linked references. Select a citation to jump to the bibliography. Select a reference title to open its source. The LaTeX bibliography is alphabetical. The tablet PDF and HTML number references by first appearance.

## Rebuild the LaTeX paper

The primary PDF uses the [official NIPS 2017 LaTeX style](https://nips.cc/Conferences/2017/PaperInformation/StyleFiles) used for [*Attention Is All You Need*](https://proceedings.neurips.cc/paper_files/paper/2017/file/3f5ee243547dee91fbd053c1c4a845aa-Paper.pdf). The first page identifies this work as an independent research preprint. See [LaTeX setup and source credits](latex/README.md) for dependencies and manual compilation.

```sh
make -C paper/latex
cp paper/latex/main.pdf paper/Speech-in-the-Gaps.pdf
```

The LaTeX and HTML sources are maintained separately. After a revision, check the numbers and references in both editions against the evidence.

## Rebuild the HTML and tablet PDF

The standalone HTML works offline. Its reference numbers link back to the first citation. The Chromium builder writes `Speech-in-the-Gaps-tablet.pdf` and leaves the LaTeX PDF in place.

From the repository root, use Python 3.11 or later. The HTML build and consistency check use the standard library.

```sh
python3 paper/build.py --check
python3 paper/build.py --html-only
```

To build the tablet PDF as well, use a separate environment with PyMuPDF. The published build used Python 3.14, PyMuPDF 2.3, Chrome 159 and macOS fonts including STIX Two Text, Big Caslon, Arial and Georgia.

```sh
uv run --no-project --python 3.14 --with pymupdf==2.3 paper/build.py
```

Set the `CHROME` environment variable to a Chrome or Chromium executable if needed. Printing uses a temporary headless profile. A change in font metrics or print engine can alter pagination. The builder expects the published 20-page layout and checks citation destinations before adding bookmarks. Inspect any new rendering before distributing it. Browser-generated metadata may change the PDF checksum.

The HTML prose lives in [manuscript.html](manuscript.html). The [builder](build.py) resolves citation keys against the [bibliography](references.tsv), fills the result tables and plots from the checked-in evidence and embeds [the stylesheet](style.css). The numerical audit is separate. See [reproduction notes](../REPRODUCIBILITY.md).
