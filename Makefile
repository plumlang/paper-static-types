.PHONY: all clean watch
all:
	latexmk -pdf -interaction=nonstopmode main.tex
watch:
	latexmk -pdf -pvc main.tex
clean:
	latexmk -C
