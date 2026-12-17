# Static Types, Fast Bytecode

**Compile-Time Specialisation in a Reference-Counted Virtual Machine**

Ayushman Bhattacharya (Founder, Elixpo) and Anwesha Chakraborty (Researcher, Elixpo).
IEEE two-column conference format (`IEEEtran`). Preprint on arXiv (cs.PL, cross-listed to cs.PF).

This repository is the paper's artifact: its source, the benchmarks, the measurement scripts and the
raw data behind every number in it. The tag `arxiv-v1` is the version submitted to arXiv.
The compiler and virtual machine are in [plumlang/plumlang](https://github.com/plumlang/plumlang).

## Build the paper

    make            # latexmk -> main.pdf

## Reproduce every number

    scripts/build-configs.sh          # one plum binary per stage, into bin/ (GCC, -O2)
    scripts/measure.py --rounds 15    # pinned, interleaved runs -> data/raw-*.csv
    scripts/analyse.py                # -> tables/*.tex, data/*.dat, tables/numbers.tex
    make

Every number in the text comes from `tables/numbers.tex` (generated), never typed by hand.
`data/env.txt` records the machine, compilers and binary versions of the current data.
`METHODOLOGY.md` describes the method and what a publication run still needs (an idle, dedicated machine).

## Layout

- `sections/`: abstract, introduction (contributions, taxonomy), related work and survey table,
  Plumlang and the cost model, method, evaluation (RQ1-RQ5), conclusion and future scope.
- `listings/`: `plum dis` output used in the figures (generated).
- `bench/`: the benchmark programs and their Python/JavaScript twins, copied from plumlang (see `bench/SOURCE`).
- `scripts/`, `data/`, `tables/`: measurement, raw data, generated tables and plot data.

The work itself lives in [plumlang/plumlang](https://github.com/plumlang/plumlang).

## Licence

The scripts and benchmark programs are Apache-2.0, as Plumlang is. The raw data and generated tables
are CC BY 4.0. The paper's text and figures are © 2026 the authors, distributed on arXiv under its
non-exclusive licence.
