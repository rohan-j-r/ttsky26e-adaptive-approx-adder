/*
 * Copyright (c) 2026 Rohan J Reddy
 * SPDX-License-Identifier: Apache-2.0
 *
 * adaptive_adder -- data-aware adaptive approximate adder.
 *
 *   level = force_en ? min(force_level, 4) : classifier(A, B)
 *   apx[i] = 1  for i < 2*level   (bit i is approximated)
 *
 *   SUM[i] = P[i] ^ (C[i] & ~apx[i])
 *          = P[i]           if apx[i]   (approximate)
 *          = P[i] ^ C[i]    otherwise   (exact)
 *   COUT   = C[W]                       (always exact)
 *
 * apx only gates the carry INTO the sum XOR. The carries come from
 * carry_chain, whose inputs are A and B only, so approximation cannot affect
 * any carry.
 *
 * With force_en tied to 0, synthesis removes the override completely. The
 * PPA wrappers do this, so they measure the pure data-aware adder.
 *
 * Requires W >= 8.
 */

`default_nettype none

module adaptive_adder #(
    parameter integer W = 16,
    parameter integer R = 6
) (
    input  logic [W-1:0] a,
    input  logic [W-1:0] b,
    input  logic         force_en,     // 1: use force_level instead of the classifier
    input  logic [2:0]   force_level,  // values > 4 are treated as 4
    output logic [W-1:0] sum,
    output logic         cout,
    output logic [2:0]   level         // level actually applied (0..4)
);

  // ---------------------------------------------------------------- carries
  logic [W-1:0] p;
  logic [W:0]   c;

  carry_chain #(.W(W)) u_cc (
      .a(a),
      .b(b),
      .p(p),
      .c(c)
  );

  // ------------------------------------------------------------- classifier
  logic [2:0] class_level;

  adaptive_classifier #(.W(W), .R(R)) u_cls (
      .a    (a),
      .b    (b),
      .level(class_level)
  );

  logic [2:0] force_clamped;
  assign force_clamped = (force_level > 3'd4) ? 3'd4 : force_level;
  assign level         = force_en ? force_clamped : class_level;

  // ------------------------------------------------------ approximation mask
  logic [W-1:0] apx;

  always_comb begin
    apx = '0;
    case (level)
      3'd1:    apx[1:0] = 2'b11;
      3'd2:    apx[3:0] = 4'hF;
      3'd3:    apx[5:0] = 6'h3F;
      3'd4:    apx[7:0] = 8'hFF;
      default: apx = '0;
    endcase
  end

  // ------------------------------------------------------------------- sum
  assign sum  = p ^ (c[W-1:0] & ~apx);
  assign cout = c[W];

endmodule
