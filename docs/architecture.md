# Stage 1 — Architecture: Data-Aware Adaptive Approximate 16-bit Adder (TTSKY26e, 1×1 tile)

Status: **proposal, awaiting approval before RTL (Stage 2).**

Every number in this document is tagged with where it came from:

| Tag | Meaning |
|---|---|
| **[VERIFIED]** | Read directly from the official template, the `tt-gds-action` / `tt-support-tools` repositories, or tinytapeout.com on 2026-11-28 |
| **[EXHAUSTIVE]** | Computed over all 2³² operand pairs by `analysis/exhaustive_error.c` + `analysis/analyze_policies.py` (a bit-exact C model of the arithmetic, not RTL simulation) |
| **[ESTIMATE]** | A theoretical expectation. It must be replaced by synthesis or routed results in Stage 5 |

No synthesis, timing, routing or power results exist yet. None are claimed here.

---

## 0. Verified Tiny Tapeout TTSKY26e constraints

| Item | Value | Source |
|---|---|---|
| Shuttle | **TTSKY26e**, open. Launched 2026-11-05, **closes 2026-11-30**, shuttle CI-2612, chips expected 2027-05 | [VERIFIED] tinytapeout.com/chips |
| PDK | `sky130A` (standard cells `sky130_fd_sc_hd`) | [VERIFIED] `gds.yaml` (`pdk: sky130A`), `test/Makefile` |
| Template | `TinyTapeout/ttsky-verilog-template` @ `a42e666` (main) | [VERIFIED] |
| GDS action | `TinyTapeout/tt-gds-action@ttsky26e`. The tag exists and points to the same commit (`df73a1e`) as `@ttsky26d`, which the template still references. This repo pins `@ttsky26e` explicitly | [VERIFIED] `git ls-remote` |
| Flow | LibreLane **3.0.14**, the default for sky130A in `tt-gds-action/action.yml`. Hardening runs through `tt-support-tools` (`tt_tool.py --harden`) | [VERIFIED] |
| 1×1 die area | **161.00 × 111.52 µm** = 17,955 µm². The `info.yaml` comment says "about 167x108 uM", but the authoritative value is in `tt-support-tools/tech/sky130A/tile_sizes.yaml` | [VERIFIED] |
| Usable standard-cell area | Not documented. After the template margins (left/right 6 sites, top/bottom 1 row) the core is about 155 × 106 µm ≈ 16,400 µm². At the default `PL_TARGET_DENSITY_PCT = 60`, that is roughly 9,800 µm² of cells | [ESTIMATE] |
| Valid `tiles` | `1x1, 1x2, 2x2, 3x2, 4x2, 6x2, 8x2` | [VERIFIED] `info.yaml` |
| Top module | Must start with `tt_um_` and include the GitHub username, so `tt_um_rohan_j_r_adaptive_adder` (`-` is illegal in identifiers) | [VERIFIED] rule |
| Ports | `ui_in[7:0]` in, `uo_out[7:0]` out, `uio_in[7:0]`, `uio_out[7:0]`, `uio_oe[7:0]` (1 = output), `ena`, `clk`, `rst_n` (active low). All outputs must be assigned | [VERIFIED] `src/project.v` |
| `ena` | Sources disagree. `project.v` says "always 1 when the design is powered"; the HDL guide says "goes high when the design is enabled". **This design gates command acceptance and bus drive with `ena`, which is safe under either reading** | [VERIFIED] wording conflict |
| Clock | Template `CLOCK_PERIOD = 20 ns` (50 MHz). The TT clock page estimates about 66 MHz maximum. GPIO maximum output frequency is 33 MHz | [VERIFIED] |
| `config.json` | `PL_TARGET_DENSITY_PCT 60`, `CLOCK_PERIOD 20`, `RUN_LINTER 1`, `FP_SIZING absolute`, … ("DO NOT EDIT … unless you know what you are doing"). **Kept unchanged** | [VERIFIED] |
| Tests | cocotb + Icarus (`test/Makefile`, `test/test.py`). The `gl_test` job reruns the same cocotb test on the gate-level netlist | [VERIFIED] |
| Language | `language:` field accepts SystemVerilog; sources must be in `src/` and listed individually in `info.yaml` and in `PROJECT_SOURCES` | [VERIFIED] |
| Shuttle-specific restrictions | None found beyond the above | [VERIFIED] (absence) |

> ⚠️ **The schedule is the biggest risk.** TTSKY26e closes on **2026-11-30**, two days after this document was written. The deadline time zone was not stated on the page. Submission also needs a GitHub repo with a passing GDS action, and a tile purchased and submitted at app.tinytapeout.com, which only you can do. If the deadline is missed, the same repo can target the next SKY shuttle by changing the action tag.

> ℹ️ **Correction to the brief.** "All 65,536 possible input pairs" is the number of values of *one* 16-bit operand. Pairs (A, B) number 2¹⁶ × 2¹⁶ = **2³² ≈ 4.29 × 10⁹**. The analysis below is exhaustive over all 2³² pairs, which took 21 s on 12 cores.

---

## 1. Exact ripple-carry adder (baseline)

```
P[i] = A[i] ^ B[i]      G[i] = A[i] & B[i]
C[0] = 0                C[i+1] = G[i] | (P[i] & C[i])
SUM[i] = P[i] ^ C[i]    COUT = C[16]
```

The critical path is the 16-stage carry chain `C[0] → C[16]`, ending at `COUT` and `SUM[15]`.

## 2. Fixed approximate adder (lower k sum bits, exact carries)

For bits `i < k`, `SUM[i] = P[i]`. For bits `i ≥ k`, `SUM[i] = P[i] ^ C[i]`. The carry chain is untouched, so `SUM[15:k]` and `COUT` are always exact.

**Error algebra.** Let E = approx − exact.

* An approximated bit is wrong exactly when C[i] = 1:
  * If P[i] = 1, the exact bit is 0 and the approximate bit is 1, so the error is +2ⁱ.
  * If P[i] = 0, the error is −2ⁱ.
* Therefore **E = Σ_{i<k, C[i]=1} (2·P[i] − 1)·2ⁱ**.
* **Bit 0 is always exact**, because C[0] = 0. So "approximating 2 bits" really approximates only bit 1, and synthesis drops bit 0's XOR in every design.
* **Tight bound: |E| ≤ 2ᵏ − 2.** It is reached at +254 for k = 8 with A = 0x0001, B = 0x00FF, and at −254 with A = B = 0x00FF.
* E depends only on A[k−1:0] and B[k−1:0]. **Absolute error is independent of operand magnitude.** Only *relative* error improves for larger operands.
* The approximation is **unbiased**: the mean signed error over uniform inputs is exactly 0.

**[EXHAUSTIVE] Fixed approximation applied to every pair**

| Level | k | Bound 2ᵏ−2 | Max \|E\| | Error rate | Mean \|E\| | Mean rel. err | **Max rel. err** |
|---|---|---|---|---|---|---|---|
| L1 | 2 | 2 | 2 | 25.00 % | 0.50 | 1.06e-5 | **100 %** |
| L2 | 4 | 14 | 14 | 57.81 % | 3.94 | 8.33e-5 | **100 %** |
| L3 | 6 | 62 | 62 | 76.27 % | 17.92 | 3.79e-4 | **100 %** |
| L4 | 8 | 254 | 254 | 86.65 % | 73.92 | 1.56e-3 | **100 %** |

A fixed approximation has a worst-case relative error of 100 %. For example, with A = B = 1 and k = 2, the result is 0 instead of 2. This worst case for small operands is the problem the adaptive adder solves.

## 3. Adaptive magnitude classifier

### 3.1 Policy: guaranteed relative-error bound

**Lemma.** A + B = (A|B) + (A&B) ≥ (A|B) ≥ max(A, B).

So any threshold on `A|B` or `max(A,B)` is a valid lower bound on the exact sum, and no second adder is needed. If the key value is at least T_k and |E| ≤ 2ᵏ − 2, then the relative error is at most (2ᵏ − 2)/T_k. Choose **T_k = (2ᵏ − 2)·2ʳ** to guarantee a relative error of at most **2⁻ʳ**. Select the largest level whose threshold is met.

### 3.2 Three classifier implementations compared [EXHAUSTIVE]

| Classifier | Hardware | r = 6 thresholds T1..T4 | Coverage L0/L1/L2/L3/L4 | Mean rel. err | Measured max rel. err (bound 1.5625 %) |
|---|---|---|---|---|---|
| **LOD**: leading-one / upper-bit test on A\|B, thresholds rounded up to 2ⁿ | 9 OR2 on bits [15:7] of A\|B, then one shared suffix-OR tree | 128, 1024, 4096, 16384 | 0.000/0.000/0.004/0.059/0.938 | 1.247e-3 | 1.538 % |
| **MAXCMP**: max(A,B) ≥ T, implemented as (A≥T)\|(B≥T) | 8 constant comparators | 128, 896, 3968, 16256 | 0.000/0.000/0.003/0.058/0.938 | 1.250e-3 | 1.550 % |
| **ORCMP**: (A\|B) ≥ T | 4 constant comparators on A\|B | 128, 896, 3968, 16256 | 0.000/0.000/0.003/0.051/0.946 | 1.273e-3 | 1.550 % |

The full sweep for r = 3…8 is in [`analysis/results/error_report.md`](../analysis/results/error_report.md). In short:

* Every policy met its bound.
* The exact-threshold comparators buy **less than 1 percentage point** of extra L4 coverage over the power-of-two LOD.
* That gain does not justify extra comparator logic. **LOD gives the best trade-off and is selected.**

### 3.3 Selected classifier: LOD, r = 6 (worst-case relative error < 1.5625 %)

With `o = A | B` and suffix-ORs `h7 = |o[15:7]`, `h10 = |o[15:10]`, `h12 = |o[15:12]`, `h14 = |o[15:14]` (one shared OR tree):

| Level | Condition (equivalently on max(A,B)) | k | Max \|E\| | Pairs [EXHAUSTIVE] | Coverage | Measured max rel. err | Mean rel. err |
|---|---|---|---|---|---|---|---|
| L0 | max < 128 | 0 | 0 | 16,384 | 0.0004 % | 0 | 0 |
| L1 | 128 ≤ max < 1024 | 2 | 2 | 1,032,192 | 0.024 % | 1.538 % | 6.0e-4 |
| L2 | 1024 ≤ max < 4096 | 4 | 14 | 15,728,640 | 0.366 % | 1.349 % | 1.07e-3 |
| L3 | 4096 ≤ max < 16384 | 6 | 62 | 251,658,240 | 5.86 % | 1.491 % | 1.21e-3 |
| L4 | max ≥ 16384 | 8 | 254 | 4,026,531,840 | 93.75 % | 1.527 % | 1.25e-3 |

Hardware form: the classifier emits a **thermometer code** `{h14, h12, h10, h7}` directly. Bit i is approximated when `i=1: h7`, `i∈{2,3}: h10`, `i∈{4,5}: h12`, `i∈{6,7}: h14`. A 3-bit binary `LEVEL` is encoded only for status readback. `R` is a compile-time parameter, so other error targets can be built without new RTL.

**Uniform inputs are not a realistic workload.** Under uniform 16-bit operands, 93.75 % of pairs land in L4, so the adaptive adder behaves almost like the fixed k = 8 adder. The difference is that it keeps a guaranteed error bound: 1.54 % worst case instead of 100 %. Its advantage grows for small-magnitude data such as audio, sensor deltas, or image residuals. Stage 3 will add non-uniform workload statistics, labelled as such.

## 4. Adaptive adder datapath

```
            A ─┬────────────── P,G ──► exact carry chain C[0..16] ──► COUT, C[i]
            B ─┤                                  │
               └─► classifier (A|B) ─► apx[7:1]   ▼
                                       SUM[i] = P[i] ^ (C[i] & ~apx[i])   (i = 1..7)
                                       SUM[i] = P[i] ^  C[i]              (i = 0, 8..15)
```

* The carry equations are shared, written once, and never read from any approximate signal. Approximation only gates the carry *into the sum XOR*. This separation is enforced structurally in the RTL and checked by assertion and formal proof in Stage 3.
* **Classifier timing:** the classifier depends only on A and B (OR tree, depth about 3). Its output reaches the sum gates long before `C[7]` ripples in, so it is not on the critical path [ESTIMATE].

## 5. Expected PPA trade-offs [ESTIMATE — to be measured, not claimed]

> **Measured in Stage 5:** see [`ppa/README.md`](../ppa/README.md). The adaptive adder is +16 % larger than the exact adder (AREA 0) and shows no architectural delay benefit. On small-magnitude data its adder-logic power is 9–15 % higher than exact. The fixed adder saves 16 % area and 25–49 % adder power. The switching-power hypothesis below was therefore **not confirmed**.

Because the brief requires the **carry chain to stay exact**, the approximation removes logic only from the *sum* path, never from the critical carry path. Expected effects:

| Metric | Fixed (k=8) vs exact | Adaptive vs exact | Reasoning |
|---|---|---|---|
| Critical-path delay / Fmax | **No change expected** | **No change expected** (or slightly worse from load on C[i]) | C[0]→C[16]→COUT is identical in all three |
| Area | Slightly smaller: 7 fewer XORs | **Slightly larger**: 7 AND/AOI gates + about 6–8 classifier cells | Sum-bit XORs are a small fraction of an adder |
| Switching / glitch power | Lower on SUM[7:1]: those outputs no longer glitch with the ripple | Lower when approximating, plus classifier overhead | Carry-chain glitching (the main dynamic cost) remains in all three |

**Working hypothesis, to be proven or disproven in Stage 5:** with exact carries, the adaptive adder gives **no delay benefit** and a **small area penalty**. Its contribution is **bounded relative error at almost no cost**, with only a modest switching-power saving. If the measurements confirm this, the defensible research result is a quantified negative/neutral PPA finding plus an error-quality result. The natural follow-up, outside this brief, is a carry-*truncating* variant (for example LOA-style), which is where real delay and area savings come from.

**Tile budget [ESTIMATE].** The adder cores are a few hundred µm² each. The interface needs about 65 flip-flops (A, B, result, level, config, sync, read-select). At about 20 µm² per `dfxtp_1`, that is roughly 1,300 µm², against about 9,800 µm² of usable cell area. **All three adders are proposed on-chip** (see §6), which should still fit comfortably in a 1×1 tile. Stage 5 confirms or refutes this with the real flow.

## 6. Tiny Tapeout command interface

All three architectures are instantiated. A config register selects which one `EXECUTE` uses, so the exact, fixed and adaptive adders can all be checked in silicon. A **force-level** override lets the adaptive datapath emulate the fixed adder for any k ∈ {0, 2, 4, 6, 8}.

### Pinout

| Pin | Dir | Function |
|---|---|---|
| `ui_in[3:0]` | in | `CMD[3:0]` opcode |
| `ui_in[6:4]` | in | reserved; tie to 0 |
| `ui_in[7]` | in | `STB`: command strobe. Synchronised with 2 flip-flops; the command executes once on its rising edge |
| `uio[7:0]` | bidir | `DATA[7:0]`. Input for LOAD and SET_CONFIG. **Driven only while `STB` is held high with a READ opcode** |
| `uo_out[2:0]` | out | `LEVEL` used by the last EXECUTE |
| `uo_out[3]` | out | `COUT` of the last EXECUTE |
| `uo_out[4]` | out | `VALID`: a result is available. Cleared by reset and by any LOAD |
| `uo_out[6:5]` | out | `ARCH` currently selected |
| `uo_out[7]` | out | `DRIVING`: mirrors `uio_oe`, so the host can see bus ownership |

### Commands

| Op | Name | Action |
|---|---|---|
| 0x0 | NOP | — |
| 0x1 | LOAD_A_LO | `A[7:0] ← DATA` |
| 0x2 | LOAD_A_HI | `A[15:8] ← DATA` |
| 0x3 | LOAD_B_LO | `B[7:0] ← DATA` |
| 0x4 | LOAD_B_HI | `B[15:8] ← DATA` |
| 0x5 | EXECUTE | `{COUT,SUM}`, `LEVEL ← adder[ARCH](A, B)`; `VALID ← 1` |
| 0x6 | READ_SUM_LO | drive `SUM[7:0]` |
| 0x7 | READ_SUM_HI | drive `SUM[15:8]` |
| 0x8 | READ_STATUS | drive `{VALID, DRIVING=1, ARCH[1:0], COUT, LEVEL[2:0]}` |
| 0x9 | SET_CONFIG | `DATA[1:0]` = ARCH (0 exact, 1 fixed k=8, 2 adaptive); `DATA[4]` = FORCE_EN; `DATA[7:5]` = FORCE_LEVEL |
| 0xA | READ_CONFIG | drive the config register |
| 0xB–0xF | reserved | treated as NOP |

### Handshake and bus rules

1. The host sets `CMD`, and `DATA` for writes, then raises `STB`.
2. The command is sampled about 2–3 clock cycles after the `STB` rise. The host must hold `CMD` and `DATA` until it lowers `STB`. This works with both a free-running and a hand-stepped clock.
3. For READ commands, `uio_oe = 0xFF` from about 3 cycles after the `STB` rise until about 3 cycles after the `STB` fall. At every other time, including all LOAD and SET_CONFIG operations, `uio_oe = 0x00`. **The host must not drive `uio` while it is reading.**
4. `rst_n = 0` is a synchronous reset. It clears A, B, the result, `VALID`, the config (ARCH = adaptive, no force), the synchroniser and `uio_oe`. `ena = 0` blocks command acceptance and forces `uio_oe = 0`.
5. The datapath is register → combinational adder → register, so the flow's STA at 50 MHz times the real adder path.

## 7. Verification plan (Stage 3)

> **Done.** All layers pass in CI. See [`verif/README.md`](../verif/README.md) for the results, including the formal proofs, the 0-mismatch 2³² RTL sweep, the SV testbench and cocotb at RTL and gate level.

| Layer | Tool | Coverage |
|---|---|---|
| Arithmetic cores vs. reference `{1'b0,A}+{1'b0,B}` and the mathematical approximate definition | SystemVerilog self-checking testbench (Icarus `-g2012`) | Directed tests (0+0, 65535+1, 65535+65535, long and no carry, alternating patterns, min/max of every class), random tests, and exhaustive low-byte × class-representative sweeps |
| **Full 2³² exhaustive** | Verilator C++ harness in CI | Every pair: exact, fixed, adaptive sums, level, \|E\|, relative error. Statistics compared with the C model |
| Formal equivalence | SymbiYosys | Proves adaptive == spec, fixed == spec, exact == `A+B`, and that the carry chain is independent of `apx`, for all inputs |
| TT top level | cocotb `test/test.py` (also the official `gl_test`) | Protocol, reset, `ena`, `uio_oe` for every command, config, readback |

## 8. Repository layout (planned)

```
info.yaml                      TT metadata (top_module tt_um_rohan_j_r_adaptive_adder, tiles 1x1)
src/  config.json              official config, unchanged
      project.sv               TT top: command interface
      exact_adder.sv  approx_adder.sv  adaptive_classifier.sv  adaptive_adder.sv
test/ (cocotb, official)       tb.v, test.py, Makefile
verif/                         SV testbench, Verilator exhaustive harness, SBY formal
ppa/                           standalone LibreLane runs of each core (same config), comparison scripts
analysis/                      exhaustive_error.c, analyze_policies.py, results/
docs/  info.md  architecture.md
```

## 9. Decisions needed before Stage 2

1. Approve **LOD, r = 6**: thresholds 128 / 1024 / 4096 / 16384 and a guaranteed relative error below 1.5625 %.
2. Approve **all three adders on-chip**, with `ARCH` select and force-level.
3. Approve the **command protocol** above. The STB-synchronised handshake uses the bidir bus for data and readback; status is mirrored on `uo_out`.
4. Approve **fixed approximate k = 8** as the fixed-adder baseline.
5. Accept the **schedule risk** of the 2026-11-30 close.
