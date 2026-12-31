.PHONY: all tablet
all: main.pdf
tablet: tablet.pdf

SOURCES := $(wildcard *.tex figures/*.tex tables/*.tex) nips_2017.sty references.bib
main.pdf tablet.pdf: %.pdf: $(SOURCES)
	pdflatex -halt-on-error -interaction=nonstopmode $*.tex
	bibtex $*
	pdflatex -halt-on-error -interaction=nonstopmode $*.tex
	pdflatex -halt-on-error -interaction=nonstopmode $*.tex
	pdflatex -halt-on-error -interaction=nonstopmode $*.tex
