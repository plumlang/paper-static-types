#!/usr/bin/env python3
"""Turn data/raw-*.csv into the paper's tables, plot data and numbers.

Speedup of configuration c over the baseline on benchmark b:

    S_b(c) = median(T_b(base)) / median(T_b(c))                    (eq. speedup)

with a 95% bootstrap confidence interval: resample each configuration's
runs with replacement, recompute the ratio of medians, take the 2.5th and
97.5th percentiles (Kalibera and Jones). The overall speedup is the
geometric mean over benchmarks, its interval from the same resamples.

Writes tables/*.tex (included by the paper), data/*.dat (pgfplots) and
tables/numbers.tex (\\newcommand macros for every number quoted in text).
"""
import csv, math, random, statistics as st
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA, TAB = ROOT / "data", ROOT / "tables"
TAB.mkdir(exist_ok=True)
B = 2000
rng = random.Random(7)

STAGES = [("c0-base", "Baseline (2.1.4)"), ("c1-operands", "+ T1 operands, fusion, in-place vars"),
          ("c2-append", "+ T3 in-place append"), ("c3-fields", "+ T2 fields, direct methods"),
          ("c4-calls", "+ T4 cheaper calls"), ("c5-refcounts", "+ T3 moves, borrowed reads"),
          ("c6-final", "+ T1 superinstructions (2.3.0)")]
SHORT = {"c0-base": "base", "c1-operands": "T1", "c2-append": "+T3", "c3-fields": "+T2",
         "c4-calls": "+T4", "c5-refcounts": "+RC", "c6-final": "+SI"}
BASE, FINAL, NAN = "c0-base", "c6-final", "x-nanbox"

# The cost of a run is its core cycles (perf stat), in billions: unlike
# wall-clock time they don't change with the CPU's frequency, which a laptop
# can't hold fixed. `wall` keeps the wall-clock seconds for reference, and
# `rss` the peak memory.
wall, rss = defaultdict(list), defaultdict(list)
for r in csv.DictReader(open(DATA / "raw-time.csv")):
    if r["exit"] == "0":
        wall[(r["bench"], r["config"])].append(float(r["seconds"]))
        rss[(r["bench"], r["config"])].append(int(r["maxrss_kb"]))
counts = defaultdict(list)
times = defaultdict(list)
for r in csv.DictReader(open(DATA / "raw-count.csv")):
    if r["exit"] == "0" and r["instructions"] not in ("", "None") and r["cycles"] not in ("", "None"):
        counts[(r["bench"], r["config"])].append((int(r["instructions"]), int(r["cycles"])))
        times[(r["bench"], r["config"])].append(int(r["cycles"]) / 1e9)

benches = sorted({b for b, _ in times})
med = lambda xs: st.median(xs)
gmean = lambda xs: math.exp(sum(math.log(x) for x in xs) / len(xs))


def boot(bench, a, b):
    """Bootstrap samples of median(T(a)) / median(T(b))."""
    xa, xb = times[(bench, a)], times[(bench, b)]
    return [med(rng.choices(xa, k=len(xa))) / med(rng.choices(xb, k=len(xb))) for _ in range(B)]


def ci(samples):
    s = sorted(samples)
    return s[int(0.025 * len(s))], s[int(0.975 * len(s)) - 1]


def speedup(bench, a, b):
    return med(times[(bench, a)]) / med(times[(bench, b)])


def geo_ci(a, b, bs):
    per = {x: boot(x, a, b) for x in bs}
    g = [gmean([per[x][i] for x in bs]) for i in range(B)]
    return gmean([speedup(x, a, b) for x in bs]), ci(g)


nums = {}
def num(name, value):
    # A tiny negative rounds to "-0.0"; print it as 0.0.
    nums[name] = "0.0" if value in ("-0.0", "+0.0") else value

# Table: cumulative speedup per stage.
cfgs = [c for c, _ in STAGES]
rows = []
for x in benches:
    cells = [f"{med(times[(x, BASE)]):.2f}"]
    for c in cfgs[1:]:
        cells.append(f"{speedup(x, BASE, c):.2f}")
    lo, hi = ci(boot(x, BASE, FINAL))
    cells.append(f"[{lo:.2f}, {hi:.2f}]")
    rows.append(f"\\texttt{{{x}}} & " + " & ".join(cells) + r" \\")
geo = []
for c in cfgs[1:]:
    g, (lo, hi) = geo_ci(BASE, c, benches)
    geo.append((c, g, lo, hi))
gl, gh = geo[-1][2], geo[-1][3]
rows.append(r"\midrule")
rows.append(r"geo.\ mean & & " + " & ".join(f"\\textbf{{{g:.2f}}}" for _, g, _, _ in geo) +
            f" & [{gl:.2f}, {gh:.2f}]" + r" \\")
(TAB / "speedup.tex").write_text("\n".join([
    r"\begin{tabular}{@{}l r " + "r" * (len(cfgs) - 1) + r" c@{}}", r"\toprule",
    r"& base & \multicolumn{" + str(len(cfgs) - 1) + r"}{c}{speedup over base (cumulative)} & 95\% CI \\",
    r"\cmidrule(lr){3-" + str(len(cfgs) + 1) + "}",
    r"Benchmark & (Gcyc) & " + " & ".join(SHORT[c] for c in cfgs[1:]) + r" & (final) \\", r"\midrule",
    *rows, r"\bottomrule", r"\end{tabular}"]) + "\n")
NAME = {"c1-operands": "Operands", "c2-append": "Append", "c3-fields": "Fields",
        "c4-calls": "Calls", "c5-refcounts": "Refcounts", "c6-final": "Final"}
for c, g, lo, hi in geo:
    num("geo" + NAME[c], f"{g:.2f}")
num("geoFinalLo", f"{gl:.2f}"); num("geoFinalHi", f"{gh:.2f}")
fin = {x: speedup(x, BASE, FINAL) for x in benches}
best = max(fin, key=fin.get); worst = min(fin, key=fin.get)
num("maxFinal", f"{fin[best]:.2f}"); num("maxFinalBench", best)
num("minFinal", f"{fin[worst]:.2f}"); num("minFinalBench", worst)
for x in benches:
    num("final" + x.capitalize(), f"{fin[x]:.2f}")

# Plot data: per-stage geometric mean with CI; per-benchmark final speedup.
with open(DATA / "stages.dat", "w") as f:
    f.write("stage label speedup lo hi\n")
    f.write(f"0 base 1.00 1.00 1.00\n")
    for i, (c, g, lo, hi) in enumerate(geo, 1):
        f.write(f"{i} {SHORT[c]} {g:.4f} {lo:.4f} {hi:.4f}\n")
with open(DATA / "perbench.dat", "w") as f:
    f.write("bench " + " ".join(SHORT[c].replace("+", "p") for c in cfgs[1:]) + "\n")
    for x in benches:
        f.write(x + " " + " ".join(f"{speedup(x, BASE, c):.4f}" for c in cfgs[1:]) + "\n")

# Table: instructions, cycles, IPC, base vs final.
def mc(x, c, i):
    v = counts.get((x, c))
    return med([t[i] for t in v]) if v else float("nan")
rows = []
ired = []
for x in benches:
    i0, i1 = mc(x, BASE, 0), mc(x, FINAL, 0)
    c0, c1 = mc(x, BASE, 1), mc(x, FINAL, 1)
    ired.append(i0 / i1)
    rows.append(f"\\texttt{{{x}}} & {i0/1e9:.2f} & {i1/1e9:.2f} & {i0/i1:.2f} & {c0/1e9:.2f} & {c1/1e9:.2f} & "
                f"{i0/c0:.2f} & {i1/c1:.2f}" + r" \\")
(TAB / "counts.tex").write_text("\n".join([
    r"\begin{tabular}{@{}l rrr rr rr@{}}", r"\toprule",
    r"& \multicolumn{3}{c}{instructions ($10^9$)} & \multicolumn{2}{c}{cycles ($10^9$)} & \multicolumn{2}{c}{IPC} \\",
    r"\cmidrule(lr){2-4}\cmidrule(lr){5-6}\cmidrule(l){7-8}",
    r"Benchmark & base & final & ratio & base & final & base & final \\", r"\midrule",
    *rows, r"\bottomrule", r"\end{tabular}"]) + "\n")
num("geoInstrRatio", f"{gmean(ired):.2f}")
ipc0 = gmean([mc(x, BASE, 0) / mc(x, BASE, 1) for x in benches])
ipc1 = gmean([mc(x, FINAL, 0) / mc(x, FINAL, 1) for x in benches])
num("ipcBase", f"{ipc0:.2f}"); num("ipcFinal", f"{ipc1:.2f}")

# Table: against other implementations (final Plumlang time / theirs, as "x faster").
others = [("python3", "CPython"), ("node-jitless", "Node (no JIT)"), ("node", "Node (JIT)")]
rows = []
for x in benches:
    cells = [f"{med(times[(x, FINAL)]):.2f}"]
    for o, _ in others:
        cells.append(f"{speedup(x, o, FINAL):.2f}" if (x, o) in times else "--")
    rows.append(f"\\texttt{{{x}}} & " + " & ".join(cells) + r" \\")
rows.append(r"\midrule")
gm = []
for o, _ in others:
    bs = [x for x in benches if (x, o) in times]
    g, (lo, hi) = geo_ci(o, FINAL, bs)
    gm.append(f"\\textbf{{{g:.2f}}}")
    key = {"python3": "Py", "node-jitless": "NodeJitless", "node": "Node"}[o]
    num("geoVs" + key, f"{g:.2f}"); num("geoVs" + key + "Lo", f"{lo:.2f}"); num("geoVs" + key + "Hi", f"{hi:.2f}")
    b0 = {x: speedup(x, o, BASE) for x in bs}
    num("geoBaseVs" + key, f"{gmean(list(b0.values())):.2f}")
rows.append(r"geo.\ mean & & " + " & ".join(gm) + r" \\")
(TAB / "versus.tex").write_text("\n".join([
    r"\begin{tabular}{@{}l r rrr@{}}", r"\toprule",
    r"& \plum & \multicolumn{3}{c}{\plum speedup over} \\", r"\cmidrule(l){3-5}",
    r"Benchmark & (Gcyc) & " + " & ".join(n for _, n in others) + r" \\", r"\midrule",
    *rows, r"\bottomrule", r"\end{tabular}"]) + "\n")
vs_py = {x: speedup(x, "python3", FINAL) for x in benches}
num("maxVsPy", f"{max(vs_py.values()):.2f}"); num("maxVsPyBench", max(vs_py, key=vs_py.get))
num("minVsPy", f"{min(vs_py.values()):.2f}"); num("minVsPyBench", min(vs_py, key=vs_py.get))

# Table: NaN boxing vs 16-byte: cycles (with CI), instructions, peak memory.
rows = []
tr, ir, cr, mr = [], [], [], []
for x in benches:
    t = speedup(x, NAN, FINAL)  # cycles(nanbox) / cycles(16-byte): >1 means NaN boxing is slower
    lo, hi = ci(boot(x, NAN, FINAL))
    i16, i8 = mc(x, FINAL, 0), mc(x, NAN, 0)
    m16, m8 = med(rss[(x, FINAL)]), med(rss[(x, NAN)])
    tr.append(t); ir.append(i8 / i16); cr.append(t); mr.append(m8 / m16)
    rows.append(f"\\texttt{{{x}}} & {100*(t-1):+.1f} & [{100*(lo-1):+.1f}, {100*(hi-1):+.1f}] & "
                f"{100*(i8/i16-1):+.1f} & {m16/1024:.1f} & {100*(m8/m16-1):+.1f}" + r" \\")
rows.append(r"\midrule")
rows.append(f"geo.\\ mean & {100*(gmean(tr)-1):+.1f} & & {100*(gmean(ir)-1):+.1f} & & "
            f"{100*(gmean(mr)-1):+.1f}" + r" \\")
rows = [r.replace(" -0.0 ", " 0.0 ").replace(" +0.0 ", " 0.0 ") for r in rows]
(TAB / "nanbox.tex").write_text("\n".join([
    r"\begin{tabular}{@{}l r c r r r@{}}", r"\toprule",
    r"& \multicolumn{2}{c}{cycles (\%)} & instr. & \multicolumn{2}{c}{peak memory} \\",
    r"\cmidrule(lr){2-3}\cmidrule(l){5-6}",
    r"Benchmark & $\Delta$ & 95\% CI & $\Delta$\% & 16\,B (MB) & $\Delta$\% \\", r"\midrule",
    *rows, r"\bottomrule", r"\end{tabular}"]) + "\n")
num("nanTime", f"{100*(gmean(tr)-1):+.1f}"); num("nanTimeAbs", f"{abs(100*(gmean(tr)-1)):.1f}"); num("nanInstr", f"{100*(gmean(ir)-1):+.1f}")
num("nanCycles", f"{100*(gmean(cr)-1):+.1f}"); num("nanMem", f"{100*(gmean(mr)-1):+.1f}")
num("nanMemBest", f"{100*(min(mr)-1):+.1f}"); num("nanMemBestBench", benches[mr.index(min(mr))])

# Run-to-run spread (median absolute deviation / median), for the threats section.
spread = [st.median([abs(t - med(v)) for t in v]) / med(v) for v in times.values()]
num("medianSpread", f"{100*st.median(spread):.1f}"); num("maxSpread", f"{100*max(spread):.1f}")
num("rounds", str(max(len(v) for v in times.values())))
num("countRounds", str(max(len(v) for v in counts.values())))

with open(TAB / "numbers.tex", "w") as f:
    f.write("% Generated by scripts/analyse.py from data/raw-*.csv. Do not edit.\n")
    for k, v in sorted(nums.items()):
        f.write(f"\\newcommand{{\\n{k}}}{{{v}}}\n")
print("\n".join(f"{k} = {v}" for k, v in sorted(nums.items())))

# Scatter: instruction reduction vs. speedup, base -> final (tests the cost model).
# Which side of its point each label goes on in fig. 6, so that close points don't overlap.
LABEL_SIDE = {"cart": "north", "dispatch": "east", "mandelbrot": "east", "jsondoc": "east"}
with open(DATA / "scatter.dat", "w") as f:
    f.write("bench iratio speedup ipcratio side\n")
    for x in benches:
        i0, i1 = mc(x, BASE, 0), mc(x, FINAL, 0)
        c0, c1 = mc(x, BASE, 1), mc(x, FINAL, 1)
        side = LABEL_SIDE.get(x, "west")
        f.write(f"{x} {i0/i1:.4f} {speedup(x, BASE, FINAL):.4f} {(i1/c1)/(i0/c0):.4f} {side}\n")

# Every benchmark at every stage, for the text: \ns<Bench><Stage>, e.g. \nsDispatchFields.
for x in benches:
    for c in cfgs[1:]:
        num(f"s{x.capitalize()}{NAME[c]}", f"{speedup(x, BASE, c):.2f}")

# NaN boxing per benchmark: \nnanCyc<Bench> (cycles %), \nnanIns<Bench> (instructions %), \nnanMem<Bench>.
for x in benches:
    t = speedup(x, NAN, FINAL)
    num(f"nanCyc{x.capitalize()}", f"{100*(t-1):+.1f}")
    num(f"nanIns{x.capitalize()}", f"{100*(mc(x, NAN, 0)/mc(x, FINAL, 0)-1):+.1f}")
    num(f"nanMem{x.capitalize()}", f"{100*(med(rss[(x, NAN)])/med(rss[(x, FINAL)])-1):+.1f}")

# The conditional-move story (RQ2): `loop` before the branch fix (+RC) and after it (final).
PRE = "c5-refcounts"
for tag, c in (("Pre", PRE), ("Final", FINAL)):
    i0, i1 = mc("loop", BASE, 0), mc("loop", c, 0)
    c0, c1 = mc("loop", BASE, 1), mc("loop", c, 1)
    num(f"loopIratio{tag}", f"{i0/i1:.2f}")
    num(f"loopSpeedup{tag}", f"{speedup('loop', BASE, c):.2f}")
    num(f"loopIpc{tag}", f"{i1/c1:.2f}")
num("loopIpcBase", f"{mc('loop', BASE, 0)/mc('loop', BASE, 1):.2f}")
num("loopFixGain", f"{speedup('loop', PRE, FINAL):.2f}")
with open(TAB / "numbers.tex", "w") as f:
    f.write("% Generated by scripts/analyse.py from data/raw-*.csv. Do not edit.\n")
    for k, v in sorted(nums.items()):
        f.write(f"\\newcommand{{\\n{k}}}{{{v}}}\n")
