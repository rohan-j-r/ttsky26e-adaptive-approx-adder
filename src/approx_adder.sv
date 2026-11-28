/*
 * Copyright (c) 2026 Rohan J Reddy
 * SPDX-License-Identifier: Apache-2.0
 *
 * approx_adder -- fixed approximate adder: the lower K sum bits ignore their
 * carry-in, the carry chain stays exact.
 *
 *   i <  K : SUM[i] = P[i]          (approximate)
 *   i >= K : SUM[i] = P[i] ^ C[i]   (exact)
 *   COUT   = C[W]                   (exact)
 *
 * Error E = approx - exact satisfies |E| <= 2^K - 2 (bit 0 is always exact
 * because C[0] = 0). See docs/architecture.md section 2.
 */

`default_nettype none

module approx_adder #(
    parameter integer W = 16,
    parameter integer K = 8     // number of approximated low sum bits, 0 <= K <= W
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

  genvar i;
  generate
    for (i = 0; i < W; i = i + 1) begin : g_sum
      if (i < K) begin : g_apx
        assign sum[i] = p[i];
      end else begin : g_exact
        assign sum[i] = p[i] ^ c[i];
      end
    end
  endgenerate

  assign cout = c[W];

  // In the approximate region, carries c[0..K-1] feed only the chain itself
  // (inside carry_chain). They are deliberately not used for the sum here.
  generate
    if (K > 0) begin : g_unused
      logic _unused;
      assign _unused = &{1'b0, c[K-1:0]};
    end
  endgenerate

endmodule
