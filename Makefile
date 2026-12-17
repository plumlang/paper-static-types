.PHONY: all clean watch
all:
	latexmk -pdf -interaction=nonstopmode main.tex
watch:
	latexmk -pdf -pvc main.tex
clean:
	latexmk -C

# arXiv: the sources it needs, with the generated bibliography (arXiv does
# not run BibTeX), checked by compiling the bundle in an empty directory.
ARXIV_FILES = main.tex main.bbl macros.tex sections/*.tex tables/*.tex listings/*.plum listings/*.dis \
              data/stages.dat data/scatter.dat data/perbench.dat
.PHONY: arxiv
arxiv: all
	rm -rf arxiv/src arxiv/plumlang-static-types-arxiv.tar.gz && mkdir -p arxiv/src
	tar cf - $(ARXIV_FILES) | (cd arxiv/src && tar xf -)
	cd arxiv/src && pdflatex -interaction=nonstopmode main.tex >/dev/null && pdflatex -interaction=nonstopmode main.tex >/dev/null
	@grep -q 'undefined' arxiv/src/main.log && { echo "arxiv: undefined references"; exit 1; } || true
	rm -f arxiv/src/main.aux arxiv/src/main.log arxiv/src/main.out arxiv/src/main.pdf
	cd arxiv/src && tar czf ../plumlang-static-types-arxiv.tar.gz .
	@echo "arxiv/plumlang-static-types-arxiv.tar.gz: upload this to arxiv.org"
