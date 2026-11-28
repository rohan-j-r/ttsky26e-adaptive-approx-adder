/*
 * Copyright (c) 2026 Rohan J Reddy
 * SPDX-License-Identifier: Apache-2.0
 *
 * Formal properties for the arithmetic cores (SymbiYosys, verif/formal/adders.sby).
 *
 * a, b, force_en and force_level are unconstrained, so every assertion below
 * is proven for ALL 2^32 operand pairs (and every force setting). That is a
 * mathematical proof, not a sampled simulation.
 *
 * The specification side is written independently of the RTL structure, as
 * arithmetic on whole words:
 *   exact    : {1'b0,A} + {1'b0,B}
 *   approx k : (S & ~mask_k) | ((A ^ B) & mask_k),  mask_k = 2^k - 1
 *   level    : threshold comparisons of (A | B) against 128/1024/4096/16384
 */

`default_nettype none

module adders_props (
    input logic [15:0] a,
    input logic [15:0] b,
    input logic        force_en,
    input logic [2:0]  force_level
);

  // ------------------------------------------------------------ DUTs
  logic [15:0] s_ex, s_fx, s_ad, s_au;
  logic        c_ex, c_fx, c_ad, c_au;
  logic [2:0]  l_ad, l_au, l_cls;

  exact_adder #(.W(16)) u_ex (.a(a), .b(b), .sum(s_ex), .cout(c_ex));

  approx_adder #(.W(16), .K(8)) u_fx (.a(a), .b(b), .sum(s_fx), .cout(c_fx));

  // adaptive adder with the override wired to free inputs
  adaptive_adder #(.W(16), .R(6)) u_ad (
      .a(a), .b(b), .force_en(force_en), .force_level(force_level),
      .sum(s_ad), .cout(c_ad), .level(l_ad)
  );

  // adaptive adder exactly as in the PPA build: override tied off
  adaptive_adder #(.W(16), .R(6)) u_au (
      .a(a), .b(b), .force_en(1'b0), .force_level(3'd0),
      .sum(s_au), .cout(c_au), .level(l_au)
  );

  adaptive_classifier #(.W(16), .R(6)) u_cls (.a(a), .b(b), .level(l_cls));

  // ------------------------------------------------------- specification
  wire [16:0] ref_sum = {1'b0, a} + {1'b0, b};
  wire [15:0] p       = a ^ b;
  wire [15:0] o       = a | b;

  wire [2:0] spec_level = (o >= 16'd16384) ? 3'd4 :
                          (o >= 16'd4096)  ? 3'd3 :
                          (o >= 16'd1024)  ? 3'd2 :
                          (o >= 16'd128)   ? 3'd1 : 3'd0;

  function automatic [15:0] mask_of(input [2:0] lvl);
    case (lvl)
      3'd0:    mask_of = 16'h0000;
      3'd1:    mask_of = 16'h0003;
      3'd2:    mask_of = 16'h000F;
      3'd3:    mask_of = 16'h003F;
      default: mask_of = 16'h00FF;
    endcase
  endfunction

  function automatic [16:0] spec_approx(input [16:0] s, input [15:0] pp, input [2:0] lvl);
    spec_approx = {s[16], (s[15:0] & ~mask_of(lvl)) | (pp & mask_of(lvl))};
  endfunction

  function automatic [8:0] err_bound(input [2:0] lvl);  // 2^(2*lvl) - 2
    case (lvl)
      3'd0:    err_bound = 9'd0;
      3'd1:    err_bound = 9'd2;
      3'd2:    err_bound = 9'd14;
      3'd3:    err_bound = 9'd62;
      default: err_bound = 9'd254;
    endcase
  endfunction

  wire [2:0]  force_cl     = (force_level > 3'd4) ? 3'd4 : force_level;
  wire [2:0]  exp_ad_level = force_en ? force_cl : spec_level;

  // error of the data-aware (non-forced) adaptive adder
  wire signed [17:0] err     = $signed({1'b0, c_au, s_au}) - $signed({1'b0, ref_sum});
  wire        [17:0] abs_err = err[17] ? (~err + 18'd1) : err;
  wire        [23:0] abs_x64 = {abs_err, 6'b000000};
  wire        [23:0] sum_w   = {7'b0, ref_sum};

  // ----------------------------------------------------------- properties
  always @(*) begin
    // A. exact adder
    assert ({c_ex, s_ex} == ref_sum);

    // B. fixed approximate adder (k = 8) matches its mathematical definition
    assert ({c_fx, s_fx} == spec_approx(ref_sum, p, 3'd4));

    // C. classifier and data-aware adaptive adder
    assert (l_cls == spec_level);
    assert (l_au == spec_level);
    assert ({c_au, s_au} == spec_approx(ref_sum, p, spec_level));

    // D. adaptive adder with override: level and sum for every force setting
    assert (l_ad == exp_ad_level);
    assert ({c_ad, s_ad} == spec_approx(ref_sum, p, exp_ad_level));

    // E. carry-chain integrity: whatever the approximation, the upper sum
    //    bits, COUT and bit 0 are exact (no corrupted carries)
    assert ({c_fx, s_fx[15:8]} == ref_sum[16:8]);
    assert ({c_ad, s_ad[15:8]} == ref_sum[16:8]);
    assert ({c_au, s_au[15:8]} == ref_sum[16:8]);
    assert (s_fx[0] == ref_sum[0] && s_ad[0] == ref_sum[0] && s_au[0] == ref_sum[0]);

    // F. error bounds of the data-aware adder
    assert (abs_err <= {9'd0, err_bound(l_au)});        // |E| <= 2^k - 2
    assert (abs_err == 18'd0 || abs_x64 < sum_w);       // |E| / S < 2^-6 = 1.5625 %

`ifdef SANITY
    // Deliberately false: the adaptive adder is NOT exact. The sanity task
    // expects the solver to find a counterexample.
    assert ({c_au, s_au} == ref_sum);
`endif
  end

endmodule
