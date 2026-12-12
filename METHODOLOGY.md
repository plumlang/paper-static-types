# Measurement methodology

The CI benchmarks in `plumlang/bench` catch regressions; they are not good enough for a paper.
Every number in the paper comes from the process below, and every raw sample goes in `data/`.

## Machine
- One fixed, otherwise idle Linux machine (record CPU model, microcode, kernel, compiler versions).
- Frequency scaling off (`performance` governor), turbo off, SMT sibling idle, process pinned with `taskset`.
- No other load; record `uptime` before and after each session.

## Builds
- Pin the whole toolchain with Nix (a flake or a pinned nixpkgs revision): the C compilers, `perf`, and
  CPython, Lua 5.4, LuaJIT and Node for the comparisons. Plumlang's own Nix package
  (`packaging/nix/package.nix`, the same derivation as nixpkgs `plum`, NixOS/nixpkgs#592489) builds from
  a hash-pinned source, so the artifact can rebuild every measured binary exactly.
- One binary per configuration, all from tagged commits: the 2.1.4 baseline, then each specialisation
  added one at a time (ablation), plus the release build (LTO + PGO). Same compiler and flags otherwise.
- Record each binary's SHA-256 next to its results.
- Code placement: #121 measured up to 15% cycle differences between builds of identical VM code whose
  run loop started 32 bytes apart. Use the alignment fix from the #122 follow-up, and quantify the
  remaining placement noise (e.g. builds that only shift the run loop) so effects smaller than it are
  reported as such (cf. Mytkowicz et al., "Producing wrong data without doing anything obviously
  wrong", ASPLOS 2009).

## Runs
- **Primary metric: core cycles** (`perf stat`, `cpu_core/cycles/`), 11 interleaved runs per benchmark
  and configuration, CPython and Node.js included. On the development laptop the frequency governor can't
  be fixed, and a first run (2026-12-12, kept in data/2026-12-12-wallclock/) showed wall-clock times
  varying by up to a third between identical runs; cycles varied by 0.4% (median). Wall-clock time and
  peak memory come from a separate, shorter set of plain runs.
- Per benchmark and configuration: at least 30 process invocations, interleaved across configurations
  (A B C … then shuffled order), discarding nothing silently.
- Plumlang has no JIT, so no warm-up within a process; check this by timing iterations within one run.
- Report the median with a 95% bootstrap confidence interval of the ratio (Kalibera & Jones),
  not best-of-N.
- Also collect `perf stat`: cycles, instructions, branch misses, cache misses.

## Comparisons
- CPython 3.x (with and without its specialising interpreter where possible), Lua 5.4, LuaJIT with
  `-joff`, Node `--jitless`: interpreters against interpreters. JIT numbers only as context.
- Same algorithm in every language (`bench/python`, `bench/lua`, `bench/node`); note any difference.

## Reproducibility
- `scripts/` drives everything from a clean checkout; `data/` holds raw CSV; figures are generated,
  never edited by hand. Plan an artifact submission.
