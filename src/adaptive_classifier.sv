/*
 * Copyright (c) 2026 Rohan J Reddy
 * SPDX-License-Identifier: Apache-2.0
 *
 * adaptive_classifier -- data-aware approximation-level selector (LOD type).
 *
 * Policy (docs/architecture.md section 3): guarantee a worst-case relative
 * error below 2^-R. Because A + B >= (A | B), a leading-one test on o = A | B
 * is a valid lower bound on the exact sum, with no second adder needed.
 * Level l approximates the low k = 2l sum bits, whose error is at most
 * 2^k - 2. Rounding each threshold (2^k - 2) * 2^R up to a power of two gives:
 *
 *   level >= 1 (k=2)  when  o >= 2^(R+1)
 *   level >= 2 (k=4)  when  o >= 2^(R+4)
 *   level >= 3 (k=6)  when  o >= 2^(R+6)
 *   level >= 4 (k=8)  when  o >= 2^(R+8)
 *
 * Default R = 6 gives thresholds 128 / 1024 / 4096 / 16384. The exhaustive
 * worst-case relative error over all 2^32 pairs is 1.538 % (bound 1.5625 %).
 *
 * Hardware: W-input OR (only bits >= R+1 matter) plus a suffix-OR tree.
 */

`default_nettype none

module adaptive_classifier #(
    parameter integer W = 16,
    parameter integer R = 6     // guaranteed max relative error < 2^-R
) (
    input  logic [W-1:0] a,
    input  logic [W-1:0] b,
    output logic [2:0]   level  // 0 (exact) .. 4 (8 approximated bits)
);

  // Threshold bit positions; a position >= W means "never selected".
  localparam integer T1 = (R + 1 > W) ? W : R + 1;
  localparam integer T2 = (R + 4 > W) ? W : R + 4;
  localparam integer T3 = (R + 6 > W) ? W : R + 6;
  localparam integer T4 = (R + 8 > W) ? W : R + 8;

  logic [W-1:0] o;
  logic [W:0]   sfx  /*verilator split_var*/;  // sfx[t] = |o[W-1:t], sfx[W] = 0

  assign o      = a | b;
  assign sfx[W] = 1'b0;

  genvar i;
  generate
    for (i = 0; i < W; i = i + 1) begin : g_sfx
      assign sfx[i] = sfx[i+1] | o[i];
    end
  endgenerate

  // Operand bits below the lowest threshold cannot change the level;
  // synthesis removes them.
  logic _unused;
  assign _unused = &{1'b0, sfx[T1-1:0]};

  logic h1, h2, h3, h4;
  assign h1 = sfx[T1];
  assign h2 = sfx[T2];
  assign h3 = sfx[T3];
  assign h4 = sfx[T4];

  // The thresholds are nested (h4 -> h3 -> h2 -> h1), so this is a priority
  // encode of a thermometer code.
  always_comb begin
    if (h4)      level = 3'd4;
    else if (h3) level = 3'd3;
    else if (h2) level = 3'd2;
    else if (h1) level = 3'd1;
    else         level = 3'd0;
  end

endmodule
