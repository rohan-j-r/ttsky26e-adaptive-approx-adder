#!/usr/bin/env python3
"""
Collect the Stage 5 PPA results of the three builds into one Markdown report.

Copyright (c) 2026 Rohan J Reddy
SPDX-License-Identifier: Apache-2.0

Usage: python ppa/collect.py <area_dir> [<delay_dir>] > report.md
Each <dir>/<arch>/ holds the files written by ppa/run_arch.sh into ppa/build/<arch>/out.
<area_dir> is the tapeout setting (SYNTH_STRATEGY "AREA 0"); <delay_dir> is the optional
timing-driven control experiment (SYNTH_STRATEGY "DELAY 0").
"""
import json
import os
import re
import sys
from collections import defaultdict

ARCHS = ["exact", "fixed", "adaptive"]
NAMES = {"exact": "Exact RCA", "fixed": "Fixed approx (k=8)", "adaptive": "Adaptive (LOD, R=6)"}
WORKLOADS = ["uniform16", "pixels8", "small256", "audio2048"]
WL_NAMES = {"uniform16": "uniform 16-bit", "pixels8": "8-bit pixels",
            "small256": "abs N(0,256)", "audio2048": "abs N(0,2048)"}
PERIOD = 20.0


REPAIR_NAME = re.compile(r"^(hold|input|output|fanout|rebuffer|split|wire|max_cap|max_length|load_slew)\d+")


def classify(name, ref):
    r = ref.replace("sky130_fd_sc_hd__", "").replace("sky130_ef_sc_hd__", "")
    if re.match(r"(tapvpwrvgnd|decap|fill|diode|conb)", r):
        return "physical"
    if re.match(r"(df|dl[a-z]*p|sdf|edf)", r) and not r.startswith("dly"):
        return "flipflop"
    if name.startswith("clkbuf_") or name.startswith("clkload") or r.startswith("clkinv"):
        return "clock"
    if REPAIR_NAME.match(name) or r.startswith(("dlygate", "clkdlybuf", "dlymetal")):
        return "repair"
    if re.match(r"^_\d+_$", name):
        return "logic"
    return "repair" if r.startswith(("buf", "clkbuf")) else "logic"


def load_cells(path):
    cells = {}
    for line in read(path).splitlines():
        t = line.split()
        if len(t) == 2:
            cells[t[0]] = t[1]
    return cells


def inst_power(path, cells):
    """Sum per-instance total power (W) by class."""
    acc = defaultdict(float)
    for line in read(path).splitlines():
        m = re.match(r"^\s*([-+0-9.eE]+)\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)\s+(\S+)\s*$", line)
        if m and m.group(5) in cells:
            acc[classify(m.group(5), cells[m.group(5)])] += float(m.group(4))
    return acc


def path_breakdown(path, cells):
    """Split the critical reg->reg path delay into adder logic / repair buffers / other."""
    acc = defaultdict(float)
    txt = read(path)
    txt = txt[:txt.find("data arrival time")]
    for m in re.finditer(r"^\s*\d+\s+[\d.]+\s+[\d.]+\s+([\d.]+)\s+[\d.]+\s+[v^]\s+(\S+)/(\w+)\s+\((\S+)\)",
                         txt, re.M):
        inst = m.group(2)
        acc[classify(inst, cells.get(inst, m.group(4)))] += float(m.group(1))
    return acc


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
    cells = load_cells(os.path.join(d, "tt.cells.txt"))
    r["cells"] = cells
    r["ipw_default"] = inst_power(os.path.join(d, "tt.inst.rpt"), cells)
    r["ipw"] = {w: inst_power(os.path.join(d, f"vcd_{w}.inst.rpt"), cells) for w in WORKLOADS}
    r["path_tt"] = path_breakdown(os.path.join(d, "tt.reg2reg.rpt"), cells)
    r["path_ss"] = path_breakdown(os.path.join(d, "ss.reg2reg.rpt"), cells)
    r["n_logic"] = sum(1 for n, c in cells.items() if classify(n, c) == "logic")
    return r


def pct(x, ref):
    return f"{100.0 * (x - ref) / ref:+.1f} %" if ref else "n/a"


def main(base, delay_base=None):
    R = {a: load(base, a) for a in ARCHS}
    D = {a: load(delay_base, a) for a in ARCHS} if delay_base else None
    out = print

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

    out("## 5. Adder logic only (flow-inserted buffers removed)\n")
    out("The flow adds hold-fix delay cells, input/output buffers and a clock tree that differ from build to build")
    out("(see 'Timing-repair buffers' above). They do not belong to any architecture. The rows below count only")
    out("the cells Yosys/ABC mapped from the RTL (`_NNN_` instances that are not flip-flops). The path delay is the")
    out("sum of those cells' delays along the reported critical register-to-register path.\n")
    out(hdr)
    row("Adder logic cells (routed)", lambda r: r["n_logic"], "{:d}")
    for c, lab in (("tt", "tt"), ("ss", "ss, worst")):
        row(f"Critical path: adder-logic delay, {lab} (ns)", lambda r, c=c: r[f"path_{c}"]["logic"])
        row(f"Critical path: hold/repair-buffer delay, {lab} (ns)", lambda r, c=c: r[f"path_{c}"]["repair"], delta=False)
        row(f"Critical path: clock insertion + clk-to-Q, {lab} (ns)",
            lambda r, c=c: r[f"path_{c}"]["clock"] + r[f"path_{c}"]["flipflop"], delta=False)
    for name, g in [("vectorless", lambda r: r["ipw_default"])] + [(WL_NAMES[w], lambda r, w=w: r["ipw"][w]) for w in WORKLOADS]:
        row(f"Adder-logic power, {name} (µW)", lambda r, g=g: g(r)["logic"] * 1e6)
    row("Repair-buffer power, uniform 16-bit (µW)", lambda r: r["ipw"]["uniform16"]["repair"] * 1e6, delta=False)
    out("")

    if D:
        out("## 6. Control experiment: timing-driven synthesis (`SYNTH_STRATEGY DELAY 0`)\n")
        out("Same wrappers, same flow; only the ABC strategy changes. A difference caused by the architecture should")
        out("persist here. A difference caused by ABC's area-oriented restructuring should change.\n")
        out("| Metric | " + " | ".join(NAMES[a] for a in ARCHS) + " |\n|---|---|---|---|")

        def drow(label, f, fmt="{:.2f}", delta=True):
            vals = [f(D[a]) for a in ARCHS]
            cells = [fmt.format(v) for v in vals]
            if delta:
                cells = [cells[0]] + [f"{c} ({pct(v, vals[0])})" for c, v in zip(cells[1:], vals[1:])]
            out(f"| {label} | " + " | ".join(cells) + " |")
        drow("Synthesized combinational area (µm²)", lambda r: r["synth_area"] - r["synth_seq"])
        drow("Adder logic cells (routed)", lambda r: r["n_logic"], "{:d}")
        drow("Reg-to-reg data arrival, tt (ns)", lambda r: r["tt"]["arrival"])
        drow("Critical path: adder-logic delay, tt (ns)", lambda r: r["path_tt"]["logic"])
        drow("Critical path: adder-logic delay, ss (ns)", lambda r: r["path_ss"]["logic"])
        drow("Est. f_max, ss (MHz)", lambda r: 1000.0 / (PERIOD - r["ss"]["slack"]))
        drow("Adder-logic power, vectorless (µW)", lambda r: r["ipw_default"]["logic"] * 1e6)
        for w in WORKLOADS:
            drow(f"Adder-logic power, {WL_NAMES[w]} (µW)", lambda r, w=w: r["ipw"][w]["logic"] * 1e6)
        drow("Setup / hold violations", lambda r: r["m"]["timing__setup_vio__count"] + r["m"]["timing__hold_vio__count"], "{:d}", delta=False)
        drow("DRC + LVS errors", lambda r: r["m"]["route__drc_errors"] + r["m"].get("magic__drc_error__count", 0)
             + r["m"].get("design__lvs_error__count", 0), "{:d}", delta=False)
        out("")

    out("## 7. Synthesized cell mix of the combinational logic\n")
    types = sorted({t for a in ARCHS for t in R[a]["synth_types"] if not re.search(r"df|dl", t)})
    out("| Cell | " + " | ".join(NAMES[a] for a in ARCHS) + " |\n|---|---|---|---|")
    for t in types:
        out(f"| {t.replace('sky130_fd_sc_hd__', '')} | " + " | ".join(str(R[a]["synth_types"].get(t, 0)) for a in ARCHS) + " |")


if __name__ == "__main__":
    main(*sys.argv[1:3])
