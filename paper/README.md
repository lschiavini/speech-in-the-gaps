# Scientific manuscript

Lucas Schiavini. *Speech in the Gaps. What Speech Recognition Benchmarks Count.* Independent research preprint. The revision uses [the original evidence](https://github.com/lschiavini/speech-in-the-gaps/tree/6a916dd37eee89aa311cbaa4f16f0be9c0b31857) and [the validation record](https://github.com/lschiavini/speech-in-the-gaps/tree/974914e0b4cc7be209d8c639d2baaf3ab8084f8e). [Changes after review](../REVISION.md) distinguish the planned tests from the sensitivity analyses.

[LaTeX PDF](Speech-in-the-Gaps.pdf) · [Tablet PDF](Speech-in-the-Gaps-tablet.pdf) · [Standalone HTML](https://github.com/lschiavini/speech-in-the-gaps/raw/refs/heads/main/paper/Speech-in-the-Gaps.html) · [LaTeX source](latex) · [Bibliography](references.tsv)

The print edition follows the [2017 NIPS style](https://nips.cc/Conferences/2017/PaperInformation/StyleFiles) used for [*Attention Is All You Need*](https://proceedings.neurips.cc/paper_files/paper/2017/file/3f5ee243547dee91fbd053c1c4a845aa-Paper.pdf). The 3∶4 edition retains the same text width, type sizes, citations and diagrams with margins reduced for a monochrome e-ink display. The HTML is self-contained with inline SVG and MathML. Use a modern browser and open the downloaded file locally. External references need a connection.

All editions contain two figures, 22 tables, the full 75-panel appendix and 43 linked references. Click a citation to reach the bibliography. Click a reference title to open its source. The paper has received AI-assisted review. No external human peer review has occurred. The [previous manuscript](https://github.com/lschiavini/speech-in-the-gaps/tree/a2380e57e438accba63c76544460fb27a563b89d/paper) remains available.

## Edit or compile the PDFs

The [LaTeX directory](latex) is self-contained. It has the style file, body text, BibTeX database, tables and TikZ drawings for both PDFs. Run these commands from the repository root to build in that directory.

```sh
make -C paper/latex
make -C paper/latex tablet
```

The print and reader files are `paper/latex/main.pdf` and `paper/latex/tablet.pdf`. The [LaTeX instructions](latex/README.md) list packages, manual compilation steps and style credits. Compiling the stand-alone LaTeX files requires no Python, audio or model assets.

## Rebuild all three editions

First run the [numerical audit](../validation/README.md). Use Python 3.14, GNU Make, pdfLaTeX, BibTeX and Pandoc. We used TeX Live 2026 and Pandoc 3.15. Then run from the repository root.

```sh
python3 paper/build.py
python3 paper/build.py --check
```

[The asset builder](assets.py) reads the published counts and writes the table and figure sources. [The document builder](build.py) compiles the two PDFs in a temporary folder. It converts the same LaTeX prose to HTML, taking the citation order and section numbers from the printed manuscript. The two views of each drawing share coordinates. BibTeX supplies the linked [reference list](references.tsv) and all bibliography entries. Build the manuscript from the repository root so that the evidence paths resolve.

The first command updates the tracked editions. The second builds in a temporary directory, rejects compilation and reference errors, checks generated table and figure sources and compares the HTML and reference export byte for byte. It deliberately excludes raw PDF byte comparison because the engine can encode time and build paths.

## Check what readers see

To verify the released editions and compare a separate clean LaTeX build, use the following from the repository root.

```sh
uv run --no-project --python 3.14 --with pymupdf==2.3 --with beautifulsoup4==4.15.0 python paper/check.py --against paper/latex
```

Omit `--against paper/latex` to inspect the tracked documents without TeX. The [checks](check.py) cover the page boxes, embedded fonts, monochrome vector graphics, citation destinations and URLs, data rows in both PDFs, HTML anchors, all 327 eligible panel scores, continuous prose and equation numbering. The optional comparison renders every page of both builds at 144 dpi. It expects the same typesetting environment. These checks do not verify the source audio or the truth of a reference.
