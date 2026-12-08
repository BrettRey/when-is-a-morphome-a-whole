SHELL := /bin/bash
MAIN := reynolds-when-is-a-morphome-a-whole

.PHONY: pdf clean

pdf:
	latexmk -xelatex -interaction=nonstopmode -halt-on-error $(MAIN).tex

clean:
	latexmk -c $(MAIN).tex
