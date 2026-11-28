#!/usr/bin/env bash
# Build and analyse one architecture for the Stage 5 PPA comparison.
#   ARCH=exact|fixed|adaptive  PDK_ROOT=<dir>  [STRATEGY="AREA 0"|"DELAY 0"]  bash ppa/run_arch.sh
# Produces ppa/build/$ARCH/out/ with metrics, synthesis stats, congestion,
# timing and power reports.
#
# Copyright (c) 2026 Rohan J Reddy
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail

ARCH="${ARCH:?set ARCH}"
PDK_ROOT="${PDK_ROOT:?set PDK_ROOT}"
LL_VERSION="${LL_VERSION:-3.0.14}"
IMAGE="ghcr.io/librelane/librelane:${LL_VERSION}"
NVEC="${NVEC:-4000}"
STRATEGY="${STRATEGY:-AREA 0}"
TOP="ppa_${ARCH}"
B="ppa/build/${ARCH}"
OUT="${B}/out"
mkdir -p "$OUT"

echo "== LibreLane config"
python3 ppa/make_config.py "$ARCH" "$B" "$STRATEGY" > /dev/null
echo "SYNTH_STRATEGY=$STRATEGY" > "${OUT}/strategy.txt"

echo "== LibreLane ${LL_VERSION} (dockerized)"
rm -rf "${B}/runs/ppa" && mkdir -p "${B}/runs/ppa"
python3 -m librelane --docker-no-tty --dockerized --pdk-root "$PDK_ROOT" \
  --run-tag ppa --force-run-dir "${B}/runs/ppa" --hide-progress-bar "${B}/config.json"

RUN="${B}/runs/ppa"
F="${RUN}/final"
cp "${F}/metrics.json" "${OUT}/metrics.json"
cp "$(ls -d "${RUN}"/*-yosys-synthesis)/reports/stat.json" "${OUT}/synth_stat.json"
cp "$(ls -d "${RUN}"/*-yosys-synthesis)/reports/stat.rpt" "${OUT}/synth_stat.rpt"
cp "$(ls -d "${RUN}"/*-openroad-globalrouting | head -1)/openroad-globalrouting.log" "${OUT}/grt.log"
cp "${F}/nl/${TOP}.nl.v" "${OUT}/${TOP}.nl.v"

# Library and cell-model paths exactly as LibreLane resolved them.
eval "$(python3 - "${RUN}/resolved.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
lib = d["LIB"]
pick = lambda c: [v for k, v in lib.items() if k.endswith(c)][0][0]
models = d["CELL_VERILOG_MODELS"]
print(f'LIB_TT="{pick("tt_025C_1v80")}"')
print(f'LIB_SS="{pick("ss_100C_1v60")}"')
print(f'VPRIM="{[m for m in models if m.endswith("primitives.v")][0]}"')
print(f'VCELLS="{[m for m in models if not m.endswith("primitives.v")][0]}"')
print(f'PDK_MNT="{d["PDK_ROOT"]}"')
PY
)"
echo "LIB_TT=$LIB_TT"

sta() {  # sta <out-prefix> <lib> <spef> [vcd]
  docker run --rm --user "$(id -u):$(id -g)" -v "$PWD:$PWD" -v "$PDK_MNT:$PDK_MNT" -w "$PWD" \
    -e LIB="$2" -e ODB="${F}/odb/${TOP}.odb" -e SPEF="$3" \
    -e SDC="${F}/sdc/${TOP}.sdc" -e OUT="$1" -e VCD="${4:-}" \
    "$IMAGE" openroad -no_init -exit ppa/power/power.tcl
}

echo "== STA: timing + vectorless power"
sta "${OUT}/tt" "$LIB_TT" "${F}/spef/nom/${TOP}.nom.spef"
sta "${OUT}/ss" "$LIB_SS" "${F}/spef/max/${TOP}.max.spef"

echo "== Gate-level activity simulation + VCD power"
mkdir -p ppa/build/vectors
python3 ppa/power/gen_vectors.py ppa/build/vectors "$NVEC" > ppa/build/vectors/names.txt
iverilog -g2012 -o "${B}/gl.vvp" -s tb   -DFUNCTIONAL -DUNIT_DELAY=#0.1 -DDUT="${TOP}" -DNVEC="${NVEC}"   "$VPRIM" "$VCELLS" "${F}/nl/${TOP}.nl.v" ppa/power/tb_power.v
for wl in $(cat ppa/build/vectors/names.txt); do
  vvp -n "${B}/gl.vvp" "+vec=ppa/build/vectors/${wl}.hex" "+vcd=${B}/gl_${wl}.vcd" > "${OUT}/gl_${wl}.log"
  sta "${OUT}/vcd_${wl}" "$LIB_TT" "${F}/spef/nom/${TOP}.nom.spef" "${B}/gl_${wl}.vcd"
  rm -f "${B}/gl_${wl}.vcd"
done
ls -l "$OUT"
