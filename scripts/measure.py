#!/usr/bin/env python3
"""Measure every configuration in bin/ on every benchmark in bench/.

Two passes, both pinned to one CPU (--cpu) and interleaved: in each round
the configurations run in a fresh random order for every benchmark, so
slow drift of the machine spreads over all of them.

  time pass:  plain runs; wall-clock time (perf_counter around the process)
              and peak resident memory (wait4's ru_maxrss).
  count pass: runs under `perf stat` for retired instructions and core
              cycles, for every configuration and twin. Cycles are the
              primary metric: unlike wall-clock time they don't change with
              the CPU's frequency, which a laptop can't hold fixed.

Before measuring, each program runs once per configuration and its output
must equal the first configuration's, so every speedup is for the same
result. The Python and Node twins are measured in the time pass too.

Writes data/raw-time.csv, data/raw-count.csv and data/env.txt.
Usage: scripts/measure.py [--rounds 15] [--count-rounds 3] [--cpu 10]
"""
import argparse, csv, os, platform, random, subprocess, sys, tempfile, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BENCH = ROOT / "bench"
BIN = ROOT / "bin"
DATA = ROOT / "data"
TIMEOUT = 300


def configs():
    return sorted(p.name for p in BIN.iterdir()
                  if p.is_file() and os.access(p, os.X_OK) and not p.suffix)


def benchmarks():
    return sorted(p.stem for p in BENCH.glob("*.plum"))


def cmd_for(config, bench):
    if config == "python3":
        return ["python3", "-I", str(BENCH / "python" / f"{bench}.py")]
    if config == "node":
        return ["node", str(BENCH / "node" / f"{bench}.mjs")]
    if config == "node-jitless":
        return ["node", "--jitless", str(BENCH / "node" / f"{bench}.mjs")]
    return [str(BIN / config), "run", str(BENCH / f"{bench}.plum")]


def timed(cmd, cpu):
    t0 = time.perf_counter()
    p = subprocess.Popen(["taskset", "-c", str(cpu)] + cmd,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    _, status, ru = os.wait4(p.pid, 0)
    t = time.perf_counter() - t0
    return t, ru.ru_maxrss, os.waitstatus_to_exitcode(status)


def counted(cmd, cpu):
    with tempfile.NamedTemporaryFile("r", suffix=".csv") as f:
        r = subprocess.run(["perf", "stat", "-x,", "-o", f.name,
                            "-e", "cpu_core/instructions/,cpu_core/cycles/",
                            "taskset", "-c", str(cpu)] + cmd,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=TIMEOUT)
        vals = {}
        for line in Path(f.name).read_text().splitlines():
            parts = line.split(",")
            if len(parts) > 2 and parts[0].strip().isdigit():
                vals[parts[2].split("/")[1]] = int(parts[0])
        return vals.get("instructions"), vals.get("cycles"), r.returncode


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rounds", type=int, default=15)
    ap.add_argument("--count-rounds", type=int, default=3)
    ap.add_argument("--cpu", type=int, default=10)
    ap.add_argument("--only", default="")
    a = ap.parse_args()

    cfgs = configs()
    benches = [b for b in benchmarks() if not a.only or b in a.only.split(",")]
    twins = ["python3", "node", "node-jitless"]
    DATA.mkdir(exist_ok=True)

    # Correctness: same output from every configuration and twin.
    valid = {}
    for b in benches:
        ref = None
        for c in cfgs + twins:
            cmd = cmd_for(c, b)
            if c in twins and not Path(cmd[-1]).exists():
                continue
            r = subprocess.run(cmd, capture_output=True, timeout=TIMEOUT)
            ok = r.returncode == 0
            if ok and ref is None:
                ref = r.stdout
            same = ok and r.stdout == ref
            valid[(c, b)] = same
            print(f"check {b:11} {c:12} {'ok' if same else 'DIFFERENT/FAILED'}", flush=True)

    env = [f"date {time.strftime('%Y-%m-%d %H:%M:%S')}", f"host {platform.node()}",
           f"kernel {platform.release()}", f"cpu pinned {a.cpu}",
           subprocess.run(["sh", "-c", "lscpu | grep 'Model name'"], capture_output=True, text=True).stdout.strip(),
           subprocess.run(["sh", "-c", "cc --version | head -1"], capture_output=True, text=True).stdout.strip(),
           subprocess.run(["python3", "--version"], capture_output=True, text=True).stdout.strip(),
           "node " + subprocess.run(["node", "--version"], capture_output=True, text=True).stdout.strip(),
           f"rounds {a.rounds} count-rounds {a.count_rounds}"]
    env += [f"{c} " + subprocess.run([str(BIN / c), "version"], capture_output=True, text=True).stdout.strip() for c in cfgs]
    (DATA / "env.txt").write_text("\n".join(env) + "\n")

    rng = random.Random(2026)
    with open(DATA / "raw-time.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["bench", "config", "round", "seconds", "maxrss_kb", "exit"])
        for rnd in range(a.rounds):
            for b in benches:
                order = [c for c in cfgs + twins if valid.get((c, b))]
                rng.shuffle(order)
                for c in order:
                    t, rss, code = timed(cmd_for(c, b), a.cpu)
                    w.writerow([b, c, rnd, f"{t:.6f}", rss, code])
            f.flush()
            print(f"time round {rnd + 1}/{a.rounds} done", flush=True)

    with open(DATA / "raw-count.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["bench", "config", "round", "instructions", "cycles", "exit"])
        for rnd in range(a.count_rounds):
            for b in benches:
                order = [c for c in cfgs + twins if valid.get((c, b))]
                rng.shuffle(order)
                for c in order:
                    ins, cyc, code = counted(cmd_for(c, b), a.cpu)
                    w.writerow([b, c, rnd, ins, cyc, code])
            f.flush()
            print(f"count round {rnd + 1}/{a.count_rounds} done", flush=True)


if __name__ == "__main__":
    sys.exit(main())
