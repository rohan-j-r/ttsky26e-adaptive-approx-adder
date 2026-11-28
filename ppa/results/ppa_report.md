# Stage 5 — PPA comparison of the three 16-bit adders

All three builds use **identical** LibreLane 3.0.14 settings: the Tiny Tapeout template `src/config.json`
on a 161.00 × 111.52 µm sky130A die (the TT 1×1 tile size), 20 ns clock, density 60 %, `SYNTH_STRATEGY AREA 0`.
Each wrapper is 32 input flip-flops → adder → 17 output flip-flops, so the flip-flop overhead is identical and
register-to-register STA times the adder itself. Δ is relative to the exact adder.

Result classes: **synthesis** (Yosys/ABC stat), **routed** (post-PnR OpenROAD/Magic metrics), **STA** (OpenSTA on
the routed netlist with extracted SPEF), **power estimate** (OpenSTA, not a measurement; see the notes).

## 1. Area and cell count

| Metric | Exact RCA | Fixed approx (k=8) | Adaptive (LOD, R=6) |
|---|---|---|---|
| Synthesized cells (total) | 126 | 113 (-10.3 %) | 143 (+13.5 %) |
| Synthesized area, total (µm²) | 1744.17 | 1634.07 (-6.3 %) | 1859.28 (+6.6 %) |
| Synthesized area, flip-flops (µm²) | 1042.25 | 1042.25 | 1042.25 |
| **Synthesized combinational area = adder (µm²)** | 701.92 | 591.82 (-15.7 %) | 817.03 (+16.4 %) |
| Routed std-cell area incl. buffers/CTS/taps (µm²) | 2954.08 | 2853.99 (-3.4 %) | 2989.12 (+1.2 %) |
| Routed std-cell count | 432 | 420 (-2.8 %) | 441 (+2.1 %) |
| Routed combinational cells | 77 | 64 (-16.9 %) | 94 (+22.1 %) |
| Timing-repair buffers | 65 | 66 | 57 |
| Utilization (%) | 17.91 | 17.30 (-3.4 %) | 18.12 (+1.2 %) |

## 2. Timing (register → adder → register, OpenSTA on routed netlist)

| Metric | Exact RCA | Fixed approx (k=8) | Adaptive (LOD, R=6) |
|---|---|---|---|
| Data arrival time, nom_tt_025C_1v80 (ns) | 5.38 | 5.17 (-4.0 %) | 4.16 (-22.8 %) |
| Setup slack @ 20 ns, nom_tt_025C_1v80 (ns) | 14.66 | 14.87 | 15.88 |
| Est. f_max = 1/(20 ns − slack), nom_tt_025C_1v80 (MHz) | 187.09 | 195.02 (+4.2 %) | 242.86 (+29.8 %) |
| Data arrival time, max_ss_100C_1v60 (slow, worst) (ns) | 10.25 | 10.00 (-2.5 %) | 8.63 (-15.9 %) |
| Setup slack @ 20 ns, max_ss_100C_1v60 (slow, worst) (ns) | 9.92 | 10.17 | 11.54 |
| Est. f_max = 1/(20 ns − slack), max_ss_100C_1v60 (slow, worst) (MHz) | 99.18 | 101.76 (+2.6 %) | 118.18 (+19.2 %) |
| Flow worst setup slack, all paths, all corners (ns) | 9.92 | 10.17 | 11.54 |
| Flow worst hold slack (ns) | 0.10 | 0.12 | 0.10 |
| Setup / hold violations | 0 | 0 | 0 |

Critical reg→reg path endpoints (tt): exact: _155_ → _185_; fixed: _113_ → _159_; adaptive: _189_ → _219_

## 3. Routing and congestion

| Metric | Exact RCA | Fixed approx (k=8) | Adaptive (LOD, R=6) |
|---|---|---|---|
| Detailed-route wirelength (µm) | 3738 | 3603 (-3.6 %) | 4051 (+8.4 %) |
| Global-route wirelength (µm) | 6354 | 5837 (-8.1 %) | 6872 (+8.2 %) |
| Vias (global route) | 1170 | 1078 (-7.9 %) | 1301 (+11.2 %) |
| Global-route resource usage, all layers (%) | 5.49 | 5.10 | 5.94 |
| met1 / met2 usage (%) | 8.89 / 8.35 | 7.57 / 8.51 | 8.61 / 9.94 |
| Global-route overflow | 0 | 0 | 0 |
| Detailed-route DRC errors | 0 | 0 | 0 |
| Magic DRC / LVS errors | 0 | 0 | 0 |

## 4. Power estimates (OpenSTA, tt corner, 50 MHz)

**Vectorless** uses OpenSTA's default activity. **Activity-annotated** reads a VCD from a gate-level simulation of
the routed netlist (4,000 vectors per workload, 100 ps unit delay per cell, so first-order glitches are
included but real cell/wire delays are not). The flip-flop + clock power is identical by construction, so
the **combinational** row is the adder.

| Workload | Group | Exact RCA | Fixed approx (k=8) | Adaptive (LOD, R=6) |
|---|---|---|---|---|
| vectorless | Combinational | 33.20 µW | 27.60 µW (-16.9 %) | 29.07 µW (-12.5 %) |
| vectorless | Total | 299.16 µW | 285.31 µW (-4.6 %) | 287.35 µW (-3.9 %) |
| uniform 16-bit | Combinational | 101.82 µW | 92.47 µW (-9.2 %) | 96.69 µW (-5.0 %) |
| uniform 16-bit | Total | 403.52 µW | 393.10 µW (-2.6 %) | 399.29 µW (-1.0 %) |
| 8-bit pixels | Combinational | 50.50 µW | 42.00 µW (-16.8 %) | 48.32 µW (-4.3 %) |
| 8-bit pixels | Total | 320.20 µW | 311.31 µW (-2.8 %) | 318.85 µW (-0.4 %) |
| abs N(0,256) | Combinational | 55.71 µW | 46.93 µW (-15.8 %) | 53.98 µW (-3.1 %) |
| abs N(0,256) | Total | 328.88 µW | 319.23 µW (-2.9 %) | 328.06 µW (-0.2 %) |
| abs N(0,2048) | Combinational | 74.84 µW | 65.40 µW (-12.6 %) | 73.18 µW (-2.2 %) |
| abs N(0,2048) | Total | 360.27 µW | 349.50 µW (-3.0 %) | 359.37 µW (-0.2 %) |

## 5. Adder logic only (flow-inserted buffers removed)

The flow adds hold-fix delay cells, input/output buffers and a clock tree that differ from build to build
(see 'Timing-repair buffers' above). They do not belong to any architecture. The rows below count only
the cells Yosys/ABC mapped from the RTL (`_NNN_` instances that are not flip-flops). The path delay is the
sum of those cells' delays along the reported critical register-to-register path.

| Metric | Exact RCA | Fixed approx (k=8) | Adaptive (LOD, R=6) |
|---|---|---|---|
| Adder logic cells (routed) | 77 | 64 (-16.9 %) | 94 (+22.1 %) |
| Critical path: adder-logic delay, tt (ns) | 3.48 | 3.25 (-6.6 %) | 2.82 (-18.9 %) |
| Critical path: hold/repair-buffer delay, tt (ns) | 1.15 | 1.18 | 0.59 |
| Critical path: clock insertion + clk-to-Q, tt (ns) | 0.68 | 0.68 | 0.69 |
| Critical path: adder-logic delay, ss, worst (ns) | 6.50 | 6.20 (-4.5 %) | 6.06 (-6.8 %) |
| Critical path: hold/repair-buffer delay, ss, worst (ns) | 2.38 | 2.43 | 1.23 |
| Critical path: clock insertion + clk-to-Q, ss, worst (ns) | 1.27 | 1.27 | 1.24 |
| Adder-logic power, vectorless (µW) | 21.78 | 15.20 (-30.2 %) | 19.17 (-12.0 %) |
| Adder-logic power, uniform 16-bit (µW) | 50.46 | 37.86 (-25.0 %) | 50.28 (-0.4 %) |
| Adder-logic power, 8-bit pixels (µW) | 24.64 | 12.54 (-49.1 %) | 28.28 (+14.7 %) |
| Adder-logic power, abs N(0,256) (µW) | 27.78 | 15.95 (-42.6 %) | 31.41 (+13.1 %) |
| Adder-logic power, abs N(0,2048) (µW) | 37.89 | 25.55 (-32.6 %) | 41.41 (+9.3 %) |
| Repair-buffer power, uniform 16-bit (µW) | 51.36 | 54.61 | 46.41 |

## 6. Control experiment: timing-driven synthesis (`SYNTH_STRATEGY DELAY 0`)

Same wrappers, same flow; only the ABC strategy changes. A difference caused by the architecture should
persist here. A difference caused by ABC's area-oriented restructuring should change.

| Metric | Exact RCA | Fixed approx (k=8) | Adaptive (LOD, R=6) |
|---|---|---|---|
| Synthesized combinational area (µm²) | 805.77 | 908.37 (+12.7 %) | 1184.89 (+47.0 %) |
| Adder logic cells (routed) | 91 | 91 (+0.0 %) | 134 (+47.3 %) |
| Reg-to-reg data arrival, tt (ns) | 5.17 | 3.84 (-25.8 %) | 3.78 (-26.9 %) |
| Critical path: adder-logic delay, tt (ns) | 2.62 | 1.30 (-50.5 %) | 1.82 (-30.6 %) |
| Critical path: adder-logic delay, ss (ns) | 5.14 | 2.57 (-49.9 %) | 3.74 (-27.3 %) |
| Est. f_max, ss (MHz) | 100.29 | 135.11 (+34.7 %) | 135.02 (+34.6 %) |
| Adder-logic power, vectorless (µW) | 20.68 | 20.83 (+0.7 %) | 26.54 (+28.3 %) |
| Adder-logic power, uniform 16-bit (µW) | 55.19 | 55.39 (+0.4 %) | 75.31 (+36.4 %) |
| Adder-logic power, 8-bit pixels (µW) | 25.64 | 18.08 (-29.5 %) | 37.77 (+47.3 %) |
| Adder-logic power, abs N(0,256) (µW) | 28.13 | 23.45 (-16.6 %) | 42.99 (+52.8 %) |
| Adder-logic power, abs N(0,2048) (µW) | 37.81 | 36.62 (-3.1 %) | 57.03 (+50.8 %) |
| Setup / hold violations | 0 | 0 | 0 |
| DRC + LVS errors | 0 | 0 | 0 |

## 7. Synthesized cell mix of the combinational logic

| Cell | Exact RCA | Fixed approx (k=8) | Adaptive (LOD, R=6) |
|---|---|---|---|
| a211o_2 | 0 | 0 | 2 |
| a211oi_2 | 0 | 0 | 1 |
| a21bo_2 | 12 | 5 | 8 |
| a21boi_2 | 1 | 1 | 0 |
| a21o_2 | 0 | 0 | 1 |
| a21oi_2 | 0 | 0 | 1 |
| a221o_2 | 0 | 3 | 0 |
| a22o_2 | 0 | 1 | 0 |
| a311o_2 | 0 | 0 | 2 |
| a31o_2 | 1 | 1 | 1 |
| and2_2 | 2 | 6 | 6 |
| and2b_2 | 1 | 0 | 2 |
| nand2_2 | 28 | 14 | 27 |
| nand2b_2 | 0 | 1 | 0 |
| nor2_2 | 1 | 8 | 8 |
| o211ai_2 | 0 | 0 | 2 |
| o21ai_2 | 1 | 0 | 0 |
| o21bai_2 | 0 | 1 | 0 |
| o22a_2 | 0 | 3 | 1 |
| or2_2 | 14 | 8 | 14 |
| or3_2 | 0 | 0 | 3 |
| or4_2 | 0 | 0 | 2 |
| xnor2_2 | 15 | 7 | 12 |
| xor2_2 | 1 | 5 | 1 |
