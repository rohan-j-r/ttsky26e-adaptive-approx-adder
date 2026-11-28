#!/usr/bin/env python3
"""
Collect the Stage 5 PPA results of the three builds into one Markdown report.

Copyright (c) 2026 Rohan J Reddy
SPDX-License-Identifier: Apache-2.0

Usage: python ppa/collect.py <dir containing exact/ fixed/ adaptive/ out dirs> > report.md
Each <dir>/<arch>/ holds the files written by ppa/run_arch.sh into ppa/build/<arch>/out.
"""
import json
import os
import re
import sys

ARCHS = ["exact", "fixed", "adaptive"]
NAMES = {"exact": "Exact RCA", "fixed": "Fixed approx (k=8)", "adaptive": "Adaptive (LOD, R=6)"}
WORKLOADS = ["uniform16", "pixels8", "small256", "audio2048"]
WL_NAMES = {"uniform16": "uniform 16-bit", "pixels8": "8-bit pixels",
            "small256": "abs N(0,256)", "audio2048": "abs N(0,2048)"}
PERIOD = 20.0


def read(path):
    with open(path) as fh:
        return fh.read()


def parse_power(path):
    """OpenSTA report_power -> {group: (internal, switching, leakage, total)} in W."""
    rows = {}
    for line in read(path).splitlines():
        m = re.match(r"^\s*(Sequential|Combinational|Clock|Macro|Pad|Total)\s+"
                     r"([-+0-9.eE]+)\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)", line)
        if m:
            rows[m.group(1)] = tuple(float(m.group(i)) for i in range(2, 6))
    return rows


def parse_path(path):
    txt = read(path)
    arr = re.search(r"([-0-9.]+)\s+data arrival time", txt)
    slk = re.search(r"([-0-9.]+)\s+slack \((MET|VIOLATED)\)", txt)
    sp = re.search(r"Startpoint: (\S+)", txt)
    ep = re.search(r"Endpoint: (\S+)", txt)
    return {"arrival": float(arr.group(1)) if arr else None, "slack": float(slk.group(1)) if slk else None,
            "start": sp.group(1) if sp else "?", "end": ep.group(1) if ep else "?"}


def parse_grt(path):
    txt = read(path)
    i = txt.rfind("Final congestion report")
    tot = re.search(r"^Total\s+(\d+)\s+(\d+)\s+([0-9.]+)%\s+(\d+)\s*/\s*(\d+)\s*/\s*(\d+)", txt[i:], re.M)
    layers = re.findall(r"^(met\d|li1)\s+\d+\s+\d+\s+([0-9.]+)%", txt[i:], re.M)
    return {"usage": float(tot.group(3)), "overflow": int(tot.group(6)), "layers": dict(layers)}


def load(base, arch):
    d = os.path.join(base, arch)
    m = json.load(open(os.path.join(d, "metrics.json")))
    st = json.load(open(os.path.join(d, "synth_stat.json")))["design"]
    r = {"m": m, "synth_cells": st["num_cells"], "synth_area": st["area"],
         "synth_seq": st.get("sequential_area", 0.0),
         "synth_types": st.get("num_cells_by_type", {}),
         "grt": parse_grt(os.path.join(d, "grt.log")),
         "tt": parse_path(os.path.join(d, "tt.reg2reg.rpt")),
         "ss": parse_path(os.path.join(d, "ss.reg2reg.rpt")),
         "pw_default": parse_power(os.path.join(d, "tt.power.rpt")),
         "pw": {w: parse_power(os.path.join(d, f"vcd_{w}.power.rpt")) for w in WORKLOADS}}
    return r


def pct(x, ref):
    return f"{100.0 * (x - ref) / ref:+.1f} %" if ref else "n/a"


def main(base):
    R = {a: load(base, a) for a in ARCHS}
    out = print
    ex = R["exact"]

    out("# Stage 5 — PPA comparison of the three 16-bit adders\n")
    out("All three builds use **identical** LibreLane 3.0.14 settings: the Tiny Tapeout template `src/config.json`")
    out("on a 161.00 × 111.52 µm sky130A die (the TT 1×1 tile size), 20 ns clock, density 60 %, `SYNTH_STRATEGY AREA 0`.")
    out("Each wrapper is 32 input flip-flops → adder → 17 output flip-flops, so the flip-flop overhead is identical and")
    out("register-to-register STA times the adder itself. Δ is relative to the exact adder.\n")
    out("Result classes: **synthesis** (Yosys/ABC stat), **routed** (post-PnR OpenROAD/Magic metrics), **STA** (OpenSTA on")
    out("the routed netlist with extracted SPEF), **power estimate** (OpenSTA, not a measurement; see the notes).\n")

    def row(label, f, fmt="{:.2f}", delta=True):
        vals = [f(R[a]) for a in ARCHS]
        cells = [fmt.format(v) for v in vals]
        if delta:
            cells = [cells[0]] + [f"{c} ({pct(v, vals[0])})" for c, v in zip(cells[1:], vals[1:])]
        out(f"| {label} | " + " | ".join(cells) + " |")

    hdr = "| Metric | " + " | ".join(NAMES[a] for a in ARCHS) + " |\n|---|---|---|---|"

    out("## 1. Area and cell count\n")
    out(hdr)
    row("Synthesized cells (total)", lambda r: r["synth_cells"], "{:d}")
    row("Synthesized area, total (µm²)", lambda r: r["synth_area"])
    row("Synthesized area, flip-flops (µm²)", lambda r: r["synth_seq"], delta=False)
    row("**Synthesized combinational area = adder (µm²)**", lambda r: r["synth_area"] - r["synth_seq"])
    row("Routed std-cell area incl. buffers/CTS/taps (µm²)", lambda r: r["m"]["design__instance__area__stdcell"])
    row("Routed std-cell count", lambda r: r["m"]["design__instance__count__stdcell"], "{:d}")
    row("Routed combinational cells", lambda r: r["m"].get("design__instance__count__class:multi_input_combinational_cell", 0), "{:d}")
    row("Timing-repair buffers", lambda r: r["m"].get("design__instance__count__class:timing_repair_buffer", 0), "{:d}", delta=False)
    row("Utilization (%)", lambda r: 100 * r["m"]["design__instance__utilization"])
    out("")

    out("## 2. Timing (register → adder → register, OpenSTA on routed netlist)\n")
    out(hdr)
    for c, lab in (("tt", "nom_tt_025C_1v80"), ("ss", "max_ss_100C_1v60 (slow, worst)")):
        row(f"Data arrival time, {lab} (ns)", lambda r, c=c: r[c]["arrival"])
        row(f"Setup slack @ 20 ns, {lab} (ns)", lambda r, c=c: r[c]["slack"], delta=False)
        row(f"Est. f_max = 1/(20 ns − slack), {lab} (MHz)", lambda r, c=c: 1000.0 / (PERIOD - r[c]["slack"]))
    row("Flow worst setup slack, all paths, all corners (ns)", lambda r: r["m"]["timing__setup__ws"], delta=False)
    row("Flow worst hold slack (ns)", lambda r: r["m"]["timing__hold__ws"], delta=False)
    row("Setup / hold violations", lambda r: r["m"]["timing__setup_vio__count"] + r["m"]["timing__hold_vio__count"], "{:d}", delta=False)
    out("\nCritical reg→reg path endpoints (tt): " +
        "; ".join(f"{a}: {R[a]['tt']['start']} → {R[a]['tt']['end']}" for a in ARCHS) + "\n")

    out("## 3. Routing and congestion\n")
    out(hdr)
    row("Detailed-route wirelength (µm)", lambda r: r["m"]["route__wirelength"], "{:.0f}")
    row("Global-route wirelength (µm)", lambda r: r["m"]["global_route__wirelength"], "{:.0f}")
    row("Vias (global route)", lambda r: r["m"]["global_route__vias"], "{:d}")
    row("Global-route resource usage, all layers (%)", lambda r: r["grt"]["usage"], delta=False)
    out("| met1 / met2 usage (%) | " + " | ".join(
        f"{R[a]['grt']['layers'].get('met1', '?')} / {R[a]['grt']['layers'].get('met2', '?')}" for a in ARCHS) + " |")
    row("Global-route overflow", lambda r: r["grt"]["overflow"], "{:d}", delta=False)
    row("Detailed-route DRC errors", lambda r: r["m"]["route__drc_errors"], "{:d}", delta=False)
    row("Magic DRC / LVS errors", lambda r: r["m"].get("magic__drc_error__count", 0) + r["m"].get("design__lvs_error__count", 0), "{:d}", delta=False)
    out("")

    out("## 4. Power estimates (OpenSTA, tt corner, 50 MHz)\n")
    out("**Vectorless** uses OpenSTA's default activity. **Activity-annotated** reads a VCD from a gate-level simulation of")
    out("the routed netlist (4,000 vectors per workload, 100 ps unit delay per cell, so first-order glitches are")
    out("included but real cell/wire delays are not). The flip-flop + clock power is identical by construction, so")
    out("the **combinational** row is the adder.\n")
    out("| Workload | Group | " + " | ".join(NAMES[a] for a in ARCHS) + " |\n|---|---|---|---|---|")
    sets = [("vectorless", lambda r: r["pw_default"])] + [(WL_NAMES[w], lambda r, w=w: r["pw"][w]) for w in WORKLOADS]
    for name, g in sets:
        for grp in ("Combinational", "Total"):
            vals = [g(R[a]).get(grp, (0, 0, 0, 0))[3] * 1e6 for a in ARCHS]
            cells = [f"{vals[0]:.2f} µW"] + [f"{v:.2f} µW ({pct(v, vals[0])})" for v in vals[1:]]
            out(f"| {name} | {grp} | " + " | ".join(cells) + " |")
    out("")

    out("## 5. Synthesized cell mix of the combinational logic\n")
    types = sorted({t for a in ARCHS for t in R[a]["synth_types"] if not re.search(r"df|dl", t)})
    out("| Cell | " + " | ".join(NAMES[a] for a in ARCHS) + " |\n|---|---|---|---|")
    for t in types:
        out(f"| {t.replace('sky130_fd_sc_hd__', '')} | " + " | ".join(str(R[a]["synth_types"].get(t, 0)) for a in ARCHS) + " |")


if __name__ == "__main__":
    main(sys.argv[1])
