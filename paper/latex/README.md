# Speech in the Gaps

Lucas Schiavini, 31 December 2026. [Study and evidence](https://github.com/lschiavini/speech-in-the-gaps/tree/6a916dd37eee89aa311cbaa4f16f0be9c0b31857).

Open `main.tex` in a LaTeX editor and choose pdfLaTeX. To use Overleaf, upload this directory as a ZIP with `main.tex` at the top level. All figures and tables are editable. No external images, shell escape, downloads or model runs are required for compilation.

## Build

Run `make` in this directory, or run the following commands in order.

```sh
pdflatex -halt-on-error main.tex
bibtex main
pdflatex -halt-on-error main.tex
pdflatex -halt-on-error main.tex
```

The output is `main.pdf`. The published build used TeX Live 2026 with pdfTeX, BibTeX, the standard Times fonts (PSNFSS), CM-Super, AMS math and symbols, geometry, booktabs, microtype, PGF/TikZ and hyperref. The bibliography uses the standard `plain` style. Its linked titles require hyperref.

The body is in `main.tex`. The six results tables are in `tables/`. The two TikZ figures use values from `evidence/filter-replay.jsonl` and `evidence/contrasts.csv` in the study repository. The 75 language panels are in `appendix.tex`. Edit `references.bib` for bibliography changes.

## Typesetting credit

The layout follows [Vaswani et al., *Attention Is All You Need* (2017)](https://proceedings.neurips.cc/paper_files/paper/2017/file/3f5ee243547dee91fbd053c1c4a845aa-Paper.pdf). The [official 2017 style](https://nips.cc/Conferences/2017/PaperInformation/StyleFiles) by Roman Garnett and earlier contributors is included [unchanged](https://media.nips.cc/Conferences/NIPS2017/Styles/nips_2017.sty) with its original header. Its SHA-256 digest is `939fc51ef18f06ef77fbe946c20a9e833d6ae1cf4c94aa7291cedf280b3263d9`.

The manuscript sets a preprint notice, keeps links monochrome and adjusts float spacing. This is an independent preprint with no conference affiliation.
