/*
 * Copyright (c) 2026 Rohan J Reddy
 * SPDX-License-Identifier: Apache-2.0
 *
 * Wrapper exposing the three arithmetic cores to the Verilator exhaustive
 * harness (exh_main.cpp). The adaptive adder runs data-aware (no override).
 */

`default_nettype none

module exh_top (
    input  logic [15:0] a,
    input  logic [15:0] b,
    output logic [15:0] s_ex,
    output logic        c_ex,
    output logic [15:0] s_fx,
    output logic        c_fx,
    output logic [15:0] s_ad,
    output logic        c_ad,
    output logic [2:0]  l_ad
);

  exact_adder #(.W(16)) u_ex (.a(a), .b(b), .sum(s_ex), .cout(c_ex));

  approx_adder #(.W(16), .K(8)) u_fx (.a(a), .b(b), .sum(s_fx), .cout(c_fx));

  adaptive_adder #(.W(16), .R(6)) u_ad (
      .a(a), .b(b), .force_en(1'b0), .force_level(3'd0),
      .sum(s_ad), .cout(c_ad), .level(l_ad)
  );

endmodule
