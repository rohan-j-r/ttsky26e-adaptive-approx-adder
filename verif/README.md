# Stage 3 — Verification

Five independent layers check the design. All of them run in GitHub Actions on every push: [`.github/workflows/verify.yaml`](../.github/workflows/verify.yaml) runs the first four, and the official [`test.yaml`](../.github/workflows/test.yaml) and `gds.yaml` (`gl_test` job) run the cocotb tests.

| Layer | What is checked | Inputs covered | Tool |
|---|---|---|---|
| **Formal proof** — [`formal/`](formal) | Exact, fixed (k=8) and adaptive cores equal their *arithmetic definitions*. Also proven: classifier level, forced levels, carry-chain integrity (SUM[15:8], COUT and bit 0 always exact), \|E\| ≤ 2ᵏ−2, and \|E\|/S < 2⁻⁶ | **All 2³² pairs × all force settings** (mathematical proof) | SymbiYosys + Yices |
| **Formal proof** — [`formal/`](formal) | TT bus interface: `uio_oe` ∈ {0x00, 0xFF}; never driven when `ena`=0 or during write operations; released ≤ 3 edges after STB falls; `uo_out[7]` mirrors `uio_oe`; reset value `uo_out`=0x40 | All pin behaviour from reset (k-induction) | SymbiYosys + Yices |
| **Exhaustive simulation** — [`exhaustive/`](exhaustive) | Verilated RTL vs independent C++ reference, bit-exact, for every pair. RTL error statistics are cross-checked against the C analysis model used in Stage 1 | **All 4,294,967,296 pairs** | Verilator 5 |
| **SystemVerilog testbench** — [`tb/`](tb) | Self-checking directed + structured + random + forced-level vectors, with error statistics | 756,318 vectors | Icarus Verilog 12 (`-g2012`) |
| **cocotb, RTL and gate level** — [`../test/`](../test) | Full command protocol: reset, all 16 opcodes' `uio_oe`, LOAD/EXECUTE/READ on all three architectures, force-level, `ena` gating, reserved opcodes, ARCH=3, long strobe executes once | 7 tests; the official `gl_test` reruns them on the routed netlist | cocotb 2.1 + Icarus |

Both formal setups also run a **sanity task**. It adds a deliberately false assertion ("adaptive == exact", "bus never driven") that the solver *must* refute. This shows the proofs are not vacuous.

## Results (GitHub Actions, commit `539cbc1`, verify run 46176109004)

These are **RTL simulation and formal results**, not silicon measurements.

| Job | Result |
|---|---|
| `lint`: Verilator `-Wall` on all RTL | PASS, 0 warnings |
| `formal` / `adders_prove` | PASS: successful proof by k-induction |
| `formal` / `adders_sanity` | Expected FAIL, reached: counterexample found for the false property |
| `formal` / `tt_top_prove` | PASS: successful proof by k-induction |
| `formal` / `tt_top_sanity` | Expected FAIL, reached |
| `exhaustive` | 4,294,967,296 / 4,294,967,296 pairs, **0 mismatches**; statistics match the C model for all 6 sets. RTL sweep took 83 s on 4 cores |
| `sv_tb` | 756,318 checks, **0 failures** (`TB_RESULT: PASS`) |
| `test` (cocotb RTL) | TESTS=7 PASS=7 FAIL=0 |
| `gds` / `gl_test` (cocotb on gate-level netlist) | PASS |

### Error statistics, all 2³² pairs (from the RTL sweep; full table in [`exhaustive/results/report.md`](exhaustive/results/report.md))

| Adder | Error rate | Mean \|E\| | Max \|E\| | Mean signed E | Mean relative error | **Max relative error** |
|---|---|---|---|---|---|---|
| Exact | 0 | 0 | 0 | 0 | 0 | 0 |
| Fixed k=8 | 86.65 % | 73.92 | 254 | 0 | 1.559e-3 | **100 %** |
| Adaptive (LOD, R=6) | 85.92 % | 70.36 | 254 | 0 | 1.247e-3 | **1.538 %** |

| Adaptive level | Pairs | Coverage | Max \|E\| | Max relative error |
|---|---|---|---|---|
| L0 (exact) | 16,384 | 0.0004 % | 0 | 0 |
| L1 (k=2) | 1,032,192 | 0.024 % | 2 | 1.538 % |
| L2 (k=4) | 15,728,640 | 0.366 % | 14 | 1.349 % |
| L3 (k=6) | 251,658,240 | 5.859 % | 62 | 1.491 % |
| L4 (k=8) | 4,026,531,840 | 93.75 % | 254 | 1.527 % |

**Relative error is not defined at A = B = 0.** The exact sum S is 0 there, and every adder returns exactly 0 for that pair, so it is excluded from relative-error statistics.

### Non-uniform workloads

[`../analysis/results/workload_report.md`](../analysis/results/workload_report.md) is a Monte-Carlo estimate (10⁶ pairs per workload) from the model, which the checks above show is bit-identical to the RTL. Under uniform 16-bit operands the adaptive adder is close to the fixed one. On realistic small-magnitude data the difference is large:

| Workload | Fixed k=8 mean rel. err | Adaptive mean rel. err | Adaptive mean \|E\| (fixed) |
|---|---|---|---|
| Uniform 16-bit | 1.56e-3 | 1.25e-3 | 70.4 (74.0) |
| 8-bit pixels | 2.97e-1 | 1.36e-3 | 0.38 (73.9) |
| abs N(0, 256), small signal | 2.02e-1 | 1.13e-3 | 0.43 (66.3) |
| abs N(0, 2048), audio-like | 3.38e-2 | 1.39e-3 | 4.65 (73.0) |
| 12-bit sensor | 2.43e-2 | 1.04e-3 | 3.72 (74.0) |

## Running locally (Linux or WSL)

```sh
# tools: iverilog >= 12, verilator >= 5, python3 + numpy, cocotb (test/requirements.txt),
#        OSS CAD Suite for sby/yices (https://github.com/YosysHQ/oss-cad-suite-build)
make -C verif/tb                                   # SV testbench        (28 s in CI)
(cd verif/formal && sby -f adders.sby && sby -f tt_top.sby)   # formal  (~1 s in CI)
bash verif/exhaustive/run.sh                       # 2^32 sweep         (111 s in CI, 4 cores)
(cd test && make -B)                               # cocotb RTL tests
python3 analysis/workload_stats.py                 # workload statistics
```

Expected output: `TB_RESULT: PASS`; `DONE (PASS, rc=0)` for the `*_prove` tasks and `DONE (FAIL, rc=0)` for the `*_sanity` tasks (rc=0 means the expected result occurred); `**Overall: PASS**` at the end of the exhaustive report; `TESTS=7 PASS=7 FAIL=0` from cocotb.
