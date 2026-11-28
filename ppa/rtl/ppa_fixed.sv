/*
 * Copyright (c) 2026 Rohan J Reddy
 * SPDX-License-Identifier: Apache-2.0
 *
 * PPA wrapper: Fixed approximate adder (low 8 sum bits approximated).
 *
 * All three wrappers are identical except for the one core instance:
 * 32 input flip-flops -> core -> 17 output flip-flops, no reset. STA therefore
 * times register -> adder -> register, and the flip-flop overhead is the same
 * in every build.
 */

`default_nettype none

module ppa_fixed (
    input  logic        clk,
    input  logic [15:0] a,
    input  logic [15:0] b,
    output logic [15:0] sum,
    output logic        cout
);

  logic [15:0] a_q, b_q, s;
  logic        c;
  logic [16:0] r_q;

  approx_adder #(.W(16), .K(8)) u_core (.a(a_q), .b(b_q), .sum(s), .cout(c));

  always_ff @(posedge clk) begin
    a_q <= a;
    b_q <= b;
    r_q <= {c, s};
  end

  assign {cout, sum} = r_q;

endmodule
