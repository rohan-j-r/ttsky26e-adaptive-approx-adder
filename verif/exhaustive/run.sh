#!/usr/bin/env bash
# Exhaustive 2^32 verification of the arithmetic cores.
#   1. builds the Verilator model of verif/exhaustive/exh_top.sv
#   2. builds and runs the C analysis model (analysis/exhaustive_error.c)
#   3. sweeps all 2^32 (A, B) pairs through the RTL in NPROC parallel slices
#   4. merges, cross-checks and writes verif/exhaustive/results/report.md
#
# Copyright (c) 2026 Rohan J Reddy
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
SRC="$ROOT/src"
BUILD="$HERE/build"
OUT="$HERE/results"
NPROC="${NPROC:-$(nproc)}"
mkdir -p "$BUILD" "$OUT"

echo "== Verilator build"
verilator --cc --exe --build -j "$NPROC" -O3 --x-assign fast --x-initial fast \
  -Wall -Wno-DECLFILENAME \
  --top-module exh_top -Mdir "$BUILD/obj" -o exh_sim \
  -CFLAGS "-O3 -march=native" \
  "$SRC/carry_chain.sv" "$SRC/exact_adder.sv" "$SRC/approx_adder.sv" \
  "$SRC/adaptive_classifier.sv" "$SRC/adaptive_adder.sv" "$HERE/exh_top.sv" \
  "$HERE/exh_main.cpp"

echo "== C analysis model"
gcc -O3 -march=native -o "$BUILD/exh_model" "$ROOT/analysis/exhaustive_error.c"

slices() {  # prints "lo hi idx" for NPROC equal slices of A
  for i in $(seq 0 $((NPROC - 1))); do
    echo "$((i * 65536 / NPROC)) $(((i + 1) * 65536 / NPROC - 1)) $i"
  done
}

echo "== C model sweep ($NPROC slices)"
pids=()
while read -r lo hi i; do
  "$BUILD/exh_model" "$lo" "$hi" "$BUILD/model_$i.bin" 2>/dev/null & pids+=($!)
done < <(slices)
for p in "${pids[@]}"; do wait "$p"; done
python3 "$ROOT/analysis/analyze_policies.py" --json "$BUILD/expected.json" "$BUILD"/model_*.bin > "$BUILD/model_report.md"

echo "== RTL sweep ($NPROC slices)"
start=$(date +%s)
pids=()
while read -r lo hi i; do
  "$BUILD/obj/exh_sim" "$lo" "$hi" "$BUILD/rtl_$i.txt" & pids+=($!)
done < <(slices)
fail=0
for p in "${pids[@]}"; do wait "$p" || fail=1; done
echo "RTL sweep took $(( $(date +%s) - start )) s"

python3 "$HERE/merge_stats.py" "$BUILD/expected.json" "$BUILD"/rtl_*.txt > "$OUT/report.md" || fail=1
cat "$OUT/report.md"
exit $fail
