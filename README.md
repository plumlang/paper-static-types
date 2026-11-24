# Static Types, Fast Bytecode

**Compile-Time Specialisation in a Reference-Counted Virtual Machine**

Ayushman Bhattacharya (Pollinations.ai) and Anwesha Chakraborty (Researcher, Elixpo).
IEEE two-column conference format (`IEEEtran`). Venue to be decided once the draft is final.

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
