# Stage 5 — Physical implementation and PPA comparison

**Research question:** can a data-aware adaptive approximate adder give a useful area, delay or switching-power trade-off compared with an exact ripple-carry adder and a fixed approximate adder?

**Answer from the measurements below: no, not on PPA.** With exact carry propagation, which the project brief requires, the adaptive adder:
- is **larger** than both alternatives;
- is **not intrinsically faster**;
- uses **about the same or more** adder switching power than the exact adder on realistic small-magnitude data.

The fixed approximate adder is the one that saves area and power. The adaptive adder's contribution is **accuracy, not PPA**. It holds the worst-case relative error at 1.54 % for every input, where the fixed adder can reach 100 %. Its extra area cost over the exact adder is +115 µm² (+16 %).

| Tag | Meaning |
|---|---|
| **[SYNTH]** | Yosys/ABC statistics from LibreLane 3.0.14 |
| **[ROUTED]** | Post-place-and-route LibreLane/OpenROAD/Magic metrics |
| **[STA]** | OpenSTA on the routed database with extracted SPEF parasitics |
| **[POWER EST.]** | OpenSTA power estimate, either vectorless or annotated with activity from a gate-level simulation. **Not a silicon measurement** |

Every number comes from GitHub Actions `ppa` run 46179026148 (commit `fc66a48`) or `gds` run 46178371265. The full generated tables are in [`results/ppa_report.md`](results/ppa_report.md).

---

## 1. Method

* **Same flow for all three.** [`make_config.py`](make_config.py) builds each LibreLane configuration from the Tiny Tapeout template's `src/config.json`: density 60 %, 20 ns clock, hold margins, margin multipliers, PDN, CTS and linter. It adds the values `tt-support-tools` uses for a sky130A 1×1 tile: a 161.00 × 111.52 µm die, `RT_MAX_LAYER met4` and the power-pin names. The **only** differences between builds are the design name and the wrapper file.
* **Identical wrappers.** [`rtl/ppa_*.sv`](rtl): 32 input flip-flops → core → 17 output flip-flops, with no reset. The flip-flop area is identical in all builds (1042.25 µm²), so the **combinational** area is the adder. Register-to-register STA times the adder.
* **Two synthesis strategies:**
  * `AREA 0` is the tapeout setting used by the official TT flow.
  * `DELAY 0` is a control experiment. It shows which differences come from the architecture and which come from ABC's restructuring choices.
* **Power.** OpenSTA at the tt corner (25 °C, 1.80 V) and 50 MHz:
  * **Vectorless:** default activity.
  * **VCD-annotated:** 4,000 vectors per workload from a gate-level simulation of the *routed* netlist. Each cell is modelled with a 100 ps unit delay, which captures first-order glitching but not real cell and wire delays. Every pin was annotated from the VCD in every run (0 unannotated).
  * **Workloads:** uniform 16-bit operands, 8-bit pixels, abs N(0, 256) and abs N(0, 2048).
* **Flow buffers separated out.** The flow inserts hold-fix delay cells, I/O buffers and a clock tree, and these differ between builds: 65 / 66 / 57 repair buffers. They are not part of any architecture, so §3 separates the *adder logic* (the cells ABC mapped from the RTL) from those buffers.

## 2. Results at the tapeout setting (`SYNTH_STRATEGY AREA 0`)

### Area and cell count

| Metric | Exact RCA | Fixed approx (k=8) | Adaptive (LOD, R=6) |
|---|---|---|---|
| [SYNTH] Cells, whole wrapper | 126 | 113 (−10.3 %) | 143 (+13.5 %) |
| [SYNTH] **Combinational area = adder** | **701.9 µm²** | **591.8 µm² (−15.7 %)** | **817.0 µm² (+16.4 %)** |
| [ROUTED] Adder logic cells | 77 | 64 (−16.9 %) | 94 (+22.1 %) |
| [ROUTED] Std-cell area incl. flip-flops, buffers, CTS, taps | 2954.1 µm² | 2854.0 µm² (−3.4 %) | 2989.1 µm² (+1.2 %) |
| [ROUTED] Utilization of the 1×1 die | 17.9 % | 17.3 % | 18.1 % |

### Timing at 20 ns. All three: 0 setup and 0 hold violations at all 9 corners.

| Metric | Exact | Fixed | Adaptive |
|---|---|---|---|
| [STA] Reg→reg data arrival, tt | 5.38 ns | 5.17 ns | 4.16 ns |
| [STA] Reg→reg data arrival, ss 100 °C 1.60 V (worst) | 10.25 ns | 10.00 ns | 8.63 ns |
| [STA] Of which **adder logic**, ss | 6.50 ns | 6.20 ns (−4.5 %) | 6.06 ns (−6.8 %) |
| [STA] Of which **hold-fix delay cells**, ss | 2.38 ns | 2.43 ns | 1.23 ns |
| [STA] Est. f_max = 1/(20 ns − slack), ss | 99.2 MHz | 101.8 MHz | 118.2 MHz |

### Routing and congestion

| Metric | Exact | Fixed | Adaptive |
|---|---|---|---|
| [ROUTED] Detailed-route wirelength | 3738 µm | 3603 µm (−3.6 %) | 4051 µm (+8.4 %) |
| [ROUTED] Global-route resource usage (all layers) | 5.49 % | 5.10 % | 5.94 % |
| [ROUTED] Global-route overflow / DRC / LVS / antenna | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 |

### Adder-logic power, 50 MHz, tt corner. [POWER EST.] Excludes flip-flops, clock tree and flow buffers.

| Activity source | Exact | Fixed | Adaptive |
|---|---|---|---|
| Vectorless | 21.8 µW | 15.2 µW (−30 %) | 19.2 µW (−12 %) |
| VCD: uniform 16-bit | 50.5 µW | 37.9 µW (−25 %) | 50.3 µW (−0.4 %) |
| VCD: 8-bit pixels | 24.6 µW | 12.5 µW (−49 %) | 28.3 µW (+15 %) |
| VCD: abs N(0, 256) | 27.8 µW | 16.0 µW (−43 %) | 31.4 µW (+13 %) |
| VCD: abs N(0, 2048) | 37.9 µW | 25.6 µW (−33 %) | 41.4 µW (+9 %) |

The total wrapper power is about 285–405 µW, and flip-flops plus clock make up 75–87 % of it. The adder differences therefore change *total* power by only 0.2–4.6 %.

## 3. Control experiment (`SYNTH_STRATEGY DELAY 0`)

| Metric | Exact | Fixed | Adaptive |
|---|---|---|---|
| [SYNTH] Combinational area | 805.8 µm² | 908.4 µm² (+12.7 %) | 1184.9 µm² (+47.0 %) |
| [STA] Adder-logic delay on the critical path, ss | 5.14 ns | 2.57 ns (−50 %) | 3.74 ns (−27 %) |
| [STA] Est. f_max, ss | 100.3 MHz | 135.1 MHz | 135.0 MHz |
| [POWER EST.] Adder logic, VCD uniform 16-bit | 55.2 µW | 55.4 µW (+0.4 %) | 75.3 µW (+36 %) |
| [POWER EST.] Adder logic, VCD 8-bit pixels | 25.6 µW | 18.1 µW (−29.5 %) | 37.8 µW (+47 %) |

## 4. Interpretation

**Area.**
* **Fixed adder (−15.7 %):** it removes the seven sum XORs on bits 1–7, and their carry fan-out. Bit 0 is free in every design.
* **Adaptive adder (+16.4 %):** it keeps every XOR of the exact adder, adds one carry-gating gate per approximable bit (bits 1–7), and adds the classifier: an OR over bits 15:7 of A|B and a 5-level priority encode plus decode. Against the fixed adder, the data-aware feature costs **+225 µm² (+38 %)**.
* **Under `DELAY 0`** ABC trades area for speed, and the adaptive penalty grows to +47 %. The adaptive adder is larger than the exact adder under both strategies. This is an architectural effect.

**Delay.**
* **No architectural delay difference is expected.** The critical outputs SUM[15:8] and COUT are the *same Boolean function of A and B* in all three designs, because the carry chain is exact.
* **At the tapeout setting:** the visible 5–19 % differences come from two flow artifacts:
  1. The hold-fix delay cells the flow placed on each critical path: 2 cells (≈ 2.4 ns at ss) in the exact and fixed builds, 1 cell (1.2 ns) in the adaptive build.
  2. ABC's area-driven mapping of the low-bit carries (a21bo chains vs a221o vs a311o).

  With those removed, the adder-logic delay differs by only 4.5–6.8 % at ss.
* **Under `DELAY 0`, a real but indirect effect appears.** The exact adder must produce every intermediate carry C1–C7 as a sum input. The fixed adder only needs C8, so ABC can build a faster carry tree for the upper bits. The adaptive adder still needs C1–C7 (in its exact modes) and sits in between on logic delay.
* **For this project the delay difference is irrelevant.** All three builds close timing at the TT clock (20 ns) with ≥ 9.9 ns of slack at the slowest corner.

**Power.** Approximating a sum bit removes that bit's XOR, but **not** the carry-chain activity. The exact carries C1–C8 must still be computed and toggle exactly as before. As a result:
* **The fixed adder saves 25–49 %** of adder-logic power at the tapeout setting, because it always skips 7 XORs.
* **The adaptive adder spends little time approximating on small-magnitude data.** That is its purpose: on 8-bit pixels it uses L0/L1, so only bit 1 is approximated (see `analysis/results/workload_report.md`). It still pays for the classifier and gating logic, so on that data it uses **9–15 % more** adder power than the exact adder. On uniform data it mostly runs at L4 and only breaks even (−0.4 %). The vectorless estimate (−12 %) is optimistic, because default activity does not reflect data-dependent behaviour.

**Hypothesis check (Stage 1, §5)** — expected vs measured:

| Expectation | Measured result |
|---|---|
| "No delay benefit" | **Confirmed** at the architectural level. Measured differences are flow artifacts, and with `DELAY 0` the *fixed* adder benefits most |
| "Small area penalty" | **Confirmed, but larger than estimated**: +16 % (AREA 0) to +47 % (DELAY 0) |
| "Modest switching-power saving" | **Not confirmed** for realistic small-magnitude data, where it is a 9–15 % *penalty*. It roughly breaks even on uniform data |

**The defensible contribution** is a quantified error-quality result at a small, fully characterised PPA cost:

| Adder | Worst-case relative error | Mean relative error, 8-bit pixels | Adder area | Adder power, pixels |
|---|---|---|---|---|
| Exact | 0 | 0 | 701.9 µm² | 24.6 µW |
| Fixed k=8 | 100 % | 29.7 % | 591.8 µm² | 12.5 µW |
| Adaptive | **1.54 %** | **0.14 %** | 817.0 µm² | 28.3 µW |

An application that tolerates a bounded ~1.5 % error should choose the exact adder if it needs PPA; the adaptive design costs more than exact in every PPA metric here. If the goal is PPA savings with bounded error, the carry chain must be approximated too, which this brief forbids (see §5, item 4).

## 5. Optimizations for the adaptive adder

These are suggestions only; none has been implemented or measured.

1. **Fewer levels.** A two-level policy (exact, or k=8 when max(A,B) ≥ 2¹⁴) shrinks the classifier to a 4-input OR and a single gating signal. That should remove most of the area overhead, at the cost of approximating less often.
2. **Classify one cycle early.** Computing the level from the operand *inputs* and registering it next to A and B removes the classifier from the datapath. Delay is not the problem here, but it isolates the classifier's switching from the adder's.
3. **Merge gating into the XOR.** Use a `P ^ (C & ~apx)` mux-XOR cell, or let ABC see it as one function. That saves about one gate per bit.
4. **Approximate the carry into bit k** (a LOA-style `C[k] = A[k−1] & B[k−1]`). While approximated bits ignore their carries, those carries must still be computed exactly for C[k] and still toggle. Approximating the carry is the only way to remove that activity and the low-carry structure. It is outside this brief and is the natural next experiment.

## 6. The tapeout chip (official TT flow, `gds` run 46178371265)

The submitted design contains **all three adders**, the classifier and the command interface in one 1×1 tile. Results come from the official `tt-gds-action@ttsky26e` / LibreLane 3.0.14 flow:

| Metric | Value |
|---|---|
| [SYNTH] Cells / area | 357 cells, 3794.9 µm² (1403.8 µm² flip-flops) |
| [ROUTED] Std cells / area / utilization | 664 cells, 5012.3 µm², **30.4 %** of the 1×1 tile |
| [STA] Worst setup / hold slack, all 9 corners | 9.999 ns / 0.104 ns, **0 violations** |
| [ROUTED] DRC (route + Magic) / LVS / antenna | **0 / 0 / 0** |
| [ROUTED] Global-route usage / overflow | 14.49 % / 0 |
| Max-slew warnings | 23, only at the ss corner (0.80 ns vs a 0.75 ns limit), on 3 nets driven by flow-inserted delay buffers; the precheck passes |
| [POWER EST.] Total, vectorless | 343 µW |

## 7. How to reproduce and how to read the official flow outputs

```sh
# GitHub: Actions -> ppa -> Run workflow   (6 builds in parallel, about 4 min), or locally (Linux, Docker):
pip install librelane==3.0.14 numpy && sudo apt-get install iverilog
ARCH=adaptive STRATEGY="AREA 0" PDK_ROOT=$HOME/pdk bash ppa/run_arch.sh
python3 ppa/collect.py <dir with exact/ fixed/ adaptive/ (AREA 0)> [<same for DELAY 0>]
```

Reading the tapeout `gds` run (Actions → gds → run → **Artifacts → GDS_logs**, or `gh run download <id> -n GDS_logs`):

| What | Where in `runs/wokwi/` |
|---|---|
| All metrics: area, utilization, slack per corner, DRC, LVS, power | `final/metrics.json` |
| Synthesis statistics (cells by type, area, sequential area) | `06-yosys-synthesis/reports/stat.rpt` |
| Worst setup paths per corner, slew and cap checks | `*-openroad-stapostpnr/<corner>/max.rpt`, `checks.rpt` |
| Congestion table | `*-openroad-globalrouting/openroad-globalrouting.log`: "Final congestion report" |
| Layout | `final/gds/*.gds` (open in KLayout), or the 3D viewer at https://rohan-j-r.github.io/ttsky26e-adaptive-approx-adder/ |

**If a build fails:**
* **Placement fails** with `GPL-0302`: raise `PL_TARGET_DENSITY_PCT` (the template allows up to about 80), or move to a larger tile in `info.yaml`.
* **Routing overflow or DRC errors:** check the congestion table first.
* **Setup violations:** increase `CLOCK_PERIOD`, or shorten the logic.
* **Hold violations:** raise the hold slack margins.

None of these were needed for this design.

## 8. Limitations

* One run per configuration. ABC and placement are heuristic, so a few percent of run-to-run variation is expected.
* Power is an OpenSTA estimate at one corner. Glitches are modelled only with a 100 ps unit delay, not SDF timing.
* The f_max figures are STA estimates at a relaxed 20 ns constraint, not timing-closed frequencies.
* The adder-logic delay is taken along the flow's reported worst path, which includes hold buffers. A different, purely logical path could be marginally longer.
* No silicon measurements exist. The chips are expected in 2027.
