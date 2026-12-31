.PHONY: all
all: main.pdf

main.pdf: main.tex appendix.tex references.bib nips_2017.sty $(wildcard figures/*.tex tables/*.tex)
	pdflatex -interaction=nonstopmode -halt-on-error main.tex
	bibtex main
	pdflatex -interaction=nonstopmode -halt-on-error main.tex
	pdflatex -interaction=nonstopmode -halt-on-error main.tex
