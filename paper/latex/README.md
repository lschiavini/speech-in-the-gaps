# Speech in the Gaps

Lucas Schiavini. *What Speech Recognition Benchmarks Count.* [Study and evidence](https://github.com/lschiavini/speech-in-the-gaps/tree/974914e0b4cc7be209d8c639d2baaf3ab8084f8e).

Open `main.tex` in a LaTeX editor and choose pdfLaTeX. For the monochrome 3∶4 reader edition choose `tablet.tex`. To use Overleaf, upload this folder as a ZIP with the two entry points at the top level. The typesetting uses local LaTeX sources throughout. All tables and both vector drawings are editable.

## Build

Run `make` for the print PDF and `make tablet` for the reader PDF. For a manual build run the following commands in order. Substitute `tablet` for `main` to build the reader version.

```sh
pdflatex -halt-on-error main.tex
bibtex main
pdflatex -halt-on-error main.tex
pdflatex -halt-on-error main.tex
pdflatex -halt-on-error main.tex
```

The published build used TeX Live 2026 with pdfTeX, BibTeX, standard Times fonts from PSNFSS, CM-Super, AMS math and symbols, geometry, booktabs, microtype, PGF/TikZ and hyperref. The bibliography uses the standard plain style. Its linked titles require hyperref. No external images, shell escape, downloads or model runs are needed once TeX has the listed packages.

## Source

`main.tex` sets the title, abstract and introduction and includes one file for each part of the study. The appendix includes the 75-panel tables. The source files in `tables/` and `figures/` were generated from the published evidence. When working in the repository edit `paper/assets.py` to make lasting changes to those files. Edit `references.bib` for citations and source links.

## Typesetting credit

The layout follows [Vaswani et al., *Attention Is All You Need* (2017)](https://proceedings.neurips.cc/paper_files/paper/2017/file/3f5ee243547dee91fbd053c1c4a845aa-Paper.pdf). The [2017 conference style](https://nips.cc/Conferences/2017/PaperInformation/StyleFiles) by Roman Garnett and earlier contributors is included [unchanged](https://media.nips.cc/Conferences/NIPS2017/Styles/nips_2017.sty) with its original header. Its SHA-256 digest is `939fc51ef18f06ef77fbe946c20a9e833d6ae1cf4c94aa7291cedf280b3263d9`.

The manuscript supplies a preprint notice and uses monochrome links. The tablet edition changes page dimensions, margins and breaks. The paper is independent of the conference.
