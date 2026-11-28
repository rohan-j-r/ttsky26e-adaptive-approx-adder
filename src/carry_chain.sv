/*
 * Copyright (c) 2026 Rohan J Reddy
 * SPDX-License-Identifier: Apache-2.0
 *
 * carry_chain -- exact ripple carry chain shared by all three adders.
 *
 *   P[i]   = A[i] ^ B[i]
 *   G[i]   = A[i] & B[i]
 *   C[0]   = 0
 *   C[i+1] = G[i] | (P[i] & C[i])
 *
 * This module is the ONLY place carries are computed. None of its inputs is
 * an approximation-control signal, so approximation can never corrupt the
 * carry chain: SUM[W-1:k] and COUT are exact in every architecture.
 */

`default_nettype none

module carry_chain #(
    parameter integer W = 16
) (
    input  logic [W-1:0] a,
    input  logic [W-1:0] b,
    output logic [W-1:0] p,   // propagate  (A ^ B)
    output logic [W:0]   c    // c[i] = carry INTO bit i, c[W] = carry out
);

  logic [W-1:0] g;
  // Each bit of cc depends on the previous bit. split_var tells Verilator to
  // treat the bits separately, so it does not report a false combinational
  // loop (UNOPTFLAT). Other tools ignore the comment.
  logic [W:0]   cc  /*verilator split_var*/;

  assign p     = a ^ b;
  assign g     = a & b;
  assign cc[0] = 1'b0;

  genvar i;
  generate
    for (i = 0; i < W; i = i + 1) begin : g_carry
      assign cc[i+1] = g[i] | (p[i] & cc[i]);
    end
  endgenerate

  assign c = cc;

endmodule
