![](../../workflows/gds/badge.svg) ![](../../workflows/docs/badge.svg) ![](../../workflows/test/badge.svg) ![](../../workflows/verify/badge.svg) ![](../../workflows/ppa/badge.svg)

# Data-Aware Adaptive Approximate 16-bit Adder

A Tiny Tapeout **TTSKY26e** project (SkyWater sky130A, one 1×1 tile). It holds three 16-bit unsigned adders behind a small command interface, so they can be compared in silicon:

| ARCH | Adder | Sum bits |
|---|---|---|
| 0 | Exact ripple-carry | `{COUT, SUM} = A + B` |
| 1 | Fixed approximate | low 8 sum bits = `A ^ B`, the rest exact |
| 2 | **Data-aware adaptive** (reset default) | 0, 2, 4, 6 or 8 low sum bits approximated, chosen from the operand magnitude |

All three share **one exact carry chain**. Approximation only decides whether a low sum bit uses `P ^ C` (exact) or `P` (approximate), so `SUM[15:8]` and `COUT` are always exact.

The adaptive adder's classifier uses the bound `A + B ≥ (A | B)`. A leading-one test on `A | B`, with thresholds 128 / 1024 / 4096 / 16384, picks the level, so no second adder is needed. This guarantees a relative error below 2⁻⁶ (1.5625 %) for every input.

**Research question:** does data-aware approximation buy area, delay or switching power compared with an exact and a fixed approximate adder?

**Measured answer:** **no**, not with exact carries. Its contribution is bounded error at a small, fully characterised cost.

## Key results

Each value is tagged with its source:
- **[EXHAUSTIVE]**: computed for all 2³² operand pairs.
- **[ROUTED]**: from routed LibreLane builds with identical settings.
- **[POWER EST.]**: an OpenSTA estimate, not a silicon measurement.

There are no silicon measurements yet; the chips are expected in 2027.

| | Exact | Fixed (k=8) | Adaptive |
|---|---|---|---|
| Worst-case relative error [EXHAUSTIVE] | 0 | 100 % | **1.538 %** |
| Mean relative error, uniform 16-bit [EXHAUSTIVE] | 0 | 1.56e-3 | 1.25e-3 |
| Mean relative error, 8-bit pixels (Monte-Carlo) | 0 | 29.7 % | **0.14 %** |
| Adder area [ROUTED, synthesis] | 701.9 µm² | 591.8 µm² (−15.7 %) | 817.0 µm² (+16.4 %) |
| Adder-logic delay, slowest corner [ROUTED, STA] | 6.50 ns | 6.20 ns | 6.06 ns (no architectural difference, see [ppa/README.md](ppa/README.md)) |
| Adder power, uniform / 8-bit pixels [POWER EST.] | 50.5 / 24.6 µW | 37.9 / 12.5 µW | 50.3 / 28.3 µW |

**Tapeout chip** (all three adders plus the interface), from the official `tt-gds-action@ttsky26e` flow:
- **Size:** 664 standard cells, 30.4 % utilization of the 1×1 tile.
- **Timing:** 0 setup and 0 hold violations at all 9 corners at 50 MHz; worst setup slack 9.999 ns.
- **Physical checks:** 0 DRC, 0 LVS and 0 antenna violations; the precheck passes.

## Repository guide

| Path | Contents |
|---|---|
| [`docs/architecture.md`](docs/architecture.md) | **Stage 1**: verified TTSKY26e constraints, error algebra (\|E\| ≤ 2ᵏ−2, bit 0 always exact), classifier selection, interface design |
| [`src/`](src) | **Stage 2**: synthesizable SystemVerilog (`carry_chain`, `exact_adder`, `approx_adder`, `adaptive_classifier`, `adaptive_adder`, and `project.sv`, the TT top module `tt_um_rohan_j_r_adaptive_adder`) |
| [`verif/`](verif/README.md) | **Stage 3**: formal proofs for all inputs (SymbiYosys), a Verilator sweep of all 2³² pairs (0 mismatches), a self-checking SV testbench, and results |
| [`test/`](test) | cocotb tests of the full command protocol. They run on RTL and, in the official `gl_test`, on the routed netlist |
| [`docs/info.md`](docs/info.md), [`info.yaml`](info.yaml) | **Stage 4**: datasheet, pinout, command set, how to test |
| [`ppa/`](ppa/README.md) | **Stage 5**: PPA comparison flow (LibreLane, OpenSTA, gate-level VCD power), report and interpretation |
| [`analysis/`](analysis) | Exhaustive C error model, classifier comparison and non-uniform workload statistics ([results](analysis/results)) |

## Interface summary

| Pins | Function |
|---|---|
| `ui_in[3:0]` | command opcode |
| `ui_in[7]` | strobe `STB`; each command runs once on its synchronised rising edge |
| `uio[7:0]` | data: operand bytes in, result bytes out (driven **only** while STB is held with a READ opcode) |
| `uo_out` | `{DRIVING, ARCH[1:0], VALID, COUT, LEVEL[2:0]}` |

Commands are `LOAD_A_LO/HI`, `LOAD_B_LO/HI`, `EXECUTE`, `READ_SUM_LO/HI`, `READ_STATUS`, `SET_CONFIG` (architecture select, forced level) and `READ_CONFIG`. See [docs/info.md](docs/info.md) for the opcodes, timing and a worked example.

## Verification at a glance

Every layer below runs in GitHub Actions on every push.

| Check | Result |
|---|---|
| Formal: cores equal their arithmetic definitions; carry integrity; \|E\| ≤ 2ᵏ−2; \|E\|/S < 2⁻⁶ | proven for all 2³² inputs (sanity task refutes a false property) |
| Formal: bus is never driven during writes or with `ena`=0, and is released after STB | proven by k-induction |
| Verilator exhaustive sweep | 4,294,967,296 pairs, 0 mismatches, statistics match the C model |
| SystemVerilog testbench | 756,318 checks, 0 failures |
| cocotb, RTL and gate level | 7 / 7 tests pass |

## Running it yourself

```sh
# RTL tests (cocotb + Icarus)
cd test && pip install -r requirements.txt && make -B

# Stage 3 verification: needs iverilog, verilator, OSS CAD Suite
make -C verif/tb
(cd verif/formal && sby -f adders.sby && sby -f tt_top.sby)
bash verif/exhaustive/run.sh

# Stage 5 PPA (Linux + Docker), or trigger the "ppa" workflow on GitHub
pip install librelane==3.0.14 numpy
ARCH=adaptive PDK_ROOT=$HOME/pdk bash ppa/run_arch.sh
```

The GDS is built by the official Tiny Tapeout action on every push. The 3D layout viewer is at **https://rohan-j-r.github.io/ttsky26e-adaptive-approx-adder/**.

## About Tiny Tapeout

[Tiny Tapeout](https://tinytapeout.com) is an educational project that makes it easier and cheaper than ever to get digital and analog designs manufactured on a real chip. This repository started from the official [ttsky-verilog-template](https://github.com/TinyTapeout/ttsky-verilog-template) (Apache-2.0).

## License

[Apache-2.0](LICENSE)
