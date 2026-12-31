# Scientific manuscript

[Read the 20-page PDF](Speech-in-the-Gaps.pdf) · [Download the standalone HTML](https://github.com/lschiavini/speech-in-the-gaps/raw/refs/heads/main/paper/Speech-in-the-Gaps.html) · [Bibliography](references.tsv)

Lucas Schiavini. *Speech in the Gaps: How filtering and sample selection affect local speech recognition benchmarks.* Research preprint 1.0, 31 December 2026. The manuscript reports [experiment 2.0.0](https://github.com/lschiavini/speech-in-the-gaps/tree/6a916dd37eee89aa311cbaa4f16f0be9c0b31857). Its review was AI-assisted. It has had no external human peer review.

Open the HTML locally in a browser. The text, vector figures, tables and bibliography work offline. In either format, select a citation to jump to its reference. Select the number in the bibliography to return to the first citation. Titles link to the publications and resources online.

## Rebuild

From the repository root, use Python 3.11 or later. The HTML build and consistency check use the standard library.

```sh
python3 paper/build.py --check
python3 paper/build.py --html-only
```

For both formats, use a separate environment with PyMuPDF. The published build used Python 3.14, PyMuPDF 2.3, Chrome 159 and macOS fonts including STIX Two Text, Big Caslon, Arial and Georgia.

```sh
uv run --no-project --python 3.14 --with pymupdf==2.3 paper/build.py
```

Set the `CHROME` environment variable to a Chrome or Chromium executable if needed. Printing uses a temporary headless profile. A change in font metrics or print engine can alter pagination. The builder expects the published 20-page layout and checks citation destinations before adding bookmarks. Inspect any new rendering before distributing it. Browser-generated metadata may change the PDF checksum.

The prose lives in [manuscript.html](manuscript.html). The [builder](build.py) resolves citation keys against the [bibliography](references.tsv), fills the result tables and plots from the checked-in evidence and embeds [the stylesheet](style.css). The numerical audit is separate. See [reproduction notes](../REPRODUCIBILITY.md).
