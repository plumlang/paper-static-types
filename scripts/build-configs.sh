#!/bin/sh
# Build one plum binary per stage of the work, all with the same compiler and
# the default `make` flags (-O2 -DNDEBUG), into bin/<name>.
# Usage: scripts/build-configs.sh [path to plumlang clone]
set -eu
REPO=${1:-$HOME/plumlang-org/plumlang}
OUT=$(cd "$(dirname "$0")/.." && pwd)/bin
WT=$HOME/plumlang-org/forks/paper-builds
mkdir -p "$OUT" "$WT"
# name rev [make args]
while read -r name rev extra; do
  [ -z "$name" ] && continue
  [ -x "$OUT/$name" ] && { echo "have $name"; continue; }
  dir=$WT/$name
  [ -d "$dir" ] || git -C "$REPO" worktree add --detach "$dir" "$rev" >/dev/null 2>&1
  echo "building $name ($rev $extra)"
  make -C "$dir" -j2 $extra >"$OUT/$name.build.log" 2>&1
  # The binary is ./plum, or build/<mode>-nanbox1/plum for a layout build.
  bin=$dir/plum
  [ -n "$extra" ] && bin=$(ls -t "$dir"/build/*nanbox*/plum | head -1)
  cp "$bin" "$OUT/$name"
  "$OUT/$name" version
done <<CONFIGS
c0-base       v2.1.4
c1-operands   v2.2.0
c2-append     f115439
c3-fields     a3a9b7e
c4-calls      b9f232c
c5-refcounts  bccb246
c6-final      v2.3.0
x-nanbox      v2.3.0    NANBOX=1
CONFIGS
