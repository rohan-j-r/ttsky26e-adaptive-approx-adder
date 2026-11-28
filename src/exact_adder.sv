/*
 * Copyright (c) 2026 Rohan J Reddy
 * SPDX-License-Identifier: Apache-2.0
 *
 * exact_adder -- baseline W-bit exact ripple-carry adder.
 *
 *   SUM[i] = P[i] ^ C[i],  COUT = C[W]
 *   {cout, sum} == {1'b0, a} + {1'b0, b}
 */

`default_nettype none

module exact_adder #(
    parameter integer W = 16
) (
    input  logic [W-1:0] a,
    input  logic [W-1:0] b,
    output logic [W-1:0] sum,
    output logic         cout
);

  logic [W-1:0] p;
  logic [W:0]   c;

  carry_chain #(.W(W)) u_cc (
      .a(a),
      .b(b),
      .p(p),
      .c(c)
  );

  assign sum  = p ^ c[W-1:0];
  assign cout = c[W];

endmodule
