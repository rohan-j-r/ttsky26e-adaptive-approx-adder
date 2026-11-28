/*
 * Copyright (c) 2026 Rohan J Reddy
 * SPDX-License-Identifier: Apache-2.0
 *
 * Self-checking SystemVerilog testbench for the arithmetic cores
 * (Icarus Verilog -g2012). Run with verif/tb/Makefile.
 *
 * Every vector is checked against the mathematical reference
 *   exact    : {COUT_REF, SUM_REF} = {1'b0,A} + {1'b0,B}
 *   approx k : (S & ~(2^k-1)) | ((A ^ B) & (2^k-1))
 *   level    : LOD classifier on A|B (thresholds 128/1024/4096/16384)
 * for the exact adder, the fixed k=8 adder, the data-aware adaptive adder
 * and the adaptive adder under every forced level.
 *
 * Vector sets:
 *   1. directed corner cases (incl. min/max of every magnitude class)
 *   2. structured sweep: ALL 65,536 low-byte pairs (A[7:0], B[7:0]) for
 *      8 high-byte combinations covering every class. The error depends only
 *      on the low 8 bits, so this hits every error pattern in every class.
 *   3. random vectors with log-uniform magnitudes
 *   4. forced levels 0..7 on a random subset
 * The full 2^32 sweep is in verif/exhaustive (Verilator) and the proof for all
 * inputs is in verif/formal (SymbiYosys).
 */

`timescale 1ns / 1ps
`default_nettype none

module tb_adders;

  logic [15:0] a, b;
  logic        force_en;
  logic [2:0]  force_level;

  logic [15:0] s_ex, s_fx, s_ad;
  logic        c_ex, c_fx, c_ad;
  logic [2:0]  l_ad;

  exact_adder #(.W(16)) u_ex (.a(a), .b(b), .sum(s_ex), .cout(c_ex));
  approx_adder #(.W(16), .K(8)) u_fx (.a(a), .b(b), .sum(s_fx), .cout(c_fx));
  adaptive_adder #(.W(16), .R(6)) u_ad (
      .a(a), .b(b), .force_en(force_en), .force_level(force_level),
      .sum(s_ad), .cout(c_ad), .level(l_ad)
  );

  // ----------------------------------------------------------- reference
  function automatic [2:0] ref_level(input [15:0] x, input [15:0] y);
    logic [15:0] o;
    o = x | y;
    if (o >= 16'd16384)     ref_level = 3'd4;
    else if (o >= 16'd4096) ref_level = 3'd3;
    else if (o >= 16'd1024) ref_level = 3'd2;
    else if (o >= 16'd128)  ref_level = 3'd1;
    else                    ref_level = 3'd0;
  endfunction

  function automatic [16:0] ref_approx(input [15:0] x, input [15:0] y, input integer k);
    logic [16:0] s;
    logic [15:0] m;
    s = {1'b0, x} + {1'b0, y};
    m = (k == 0) ? 16'h0000 : ((16'h0001 << k) - 16'h0001);
    ref_approx = {s[16], (s[15:0] & ~m) | ((x ^ y) & m)};
  endfunction

  // ------------------------------------------------------------ statistics
  // index 0 = fixed k=8, 1..5 = adaptive level 0..4 (data-aware vectors only)
  longint unsigned st_cnt[6], st_nz[6], st_abs[6];
  longint          st_err[6];
  int unsigned     st_maxabs[6];
  real             st_rel[6], st_maxrel[6];

  longint unsigned n_checks, n_fail;

  task automatic account(input integer idx, input [16:0] got, input [16:0] ref_s);
    integer e, ae;
    real r;
    e  = $signed({15'b0, got}) - $signed({15'b0, ref_s});
    ae = (e < 0) ? -e : e;
    st_cnt[idx]++;
    if (ae != 0) begin
      r = ae / $itor(ref_s);
      st_nz[idx]++;
      st_err[idx] += e;
      st_abs[idx] += ae;
      st_rel[idx] += r;
      if (r > st_maxrel[idx]) st_maxrel[idx] = r;
      if (ae > st_maxabs[idx]) st_maxabs[idx] = ae;
    end
  endtask

  task automatic fail(input string what, input [16:0] got, input [16:0] exp);
    n_fail++;
    if (n_fail <= 20)
      $display("FAIL %s: A=%h B=%h force=%0d/%0d got=%h exp=%h", what, a, b, force_en,
               force_level, got, exp);
  endtask

  // Check one operand pair. Data-aware checks plus the error bound.
  task automatic check(input [15:0] x, input [15:0] y);
    logic [16:0] s, e_fx, e_ad;
    logic [2:0]  rl;
    integer      ae;
    a = x; b = y; force_en = 1'b0; force_level = 3'd0;
    #1;
    n_checks++;
    s    = {1'b0, x} + {1'b0, y};
    rl   = ref_level(x, y);
    e_fx = ref_approx(x, y, 8);
    e_ad = ref_approx(x, y, 2 * rl);
    if ({c_ex, s_ex} !== s)    fail("exact sum", {c_ex, s_ex}, s);
    if ({c_fx, s_fx} !== e_fx) fail("fixed sum", {c_fx, s_fx}, e_fx);
    if (l_ad !== rl)           fail("adaptive level", {14'b0, l_ad}, {14'b0, rl});
    if ({c_ad, s_ad} !== e_ad) fail("adaptive sum", {c_ad, s_ad}, e_ad);
    // carry integrity: upper bits and COUT always exact
    if ({c_fx, s_fx[15:8]} !== s[16:8] || {c_ad, s_ad[15:8]} !== s[16:8])
      fail("upper bits / COUT", {c_ad, s_ad}, s);
    // bound |E| <= 2^k - 2 and |E|/S < 2^-6 for the adaptive adder
    ae = $signed({15'b0, c_ad, s_ad}) - $signed({15'b0, s});
    if (ae < 0) ae = -ae;
    if (ae > ((1 << (2 * rl)) - 2) && rl != 0) fail("error bound", {c_ad, s_ad}, s);
    if (rl == 0 && ae != 0) fail("exact level error", {c_ad, s_ad}, s);
    if (ae != 0 && (ae * 64) >= s) fail("relative error bound", {c_ad, s_ad}, s);
    account(0, {c_fx, s_fx}, s);
    account(1 + rl, {c_ad, s_ad}, s);
  endtask

  // Forced-level check.
  task automatic check_forced(input [15:0] x, input [15:0] y, input [2:0] fl);
    logic [2:0]  el;
    logic [16:0] e_ad;
    a = x; b = y; force_en = 1'b1; force_level = fl;
    #1;
    n_checks++;
    el   = (fl > 3'd4) ? 3'd4 : fl;
    e_ad = ref_approx(x, y, 2 * el);
    if (l_ad !== el)           fail("forced level", {14'b0, l_ad}, {14'b0, el});
    if ({c_ad, s_ad} !== e_ad) fail("forced sum", {c_ad, s_ad}, e_ad);
  endtask

  // ------------------------------------------------------------- stimulus
  logic [15:0] directed_a[$], directed_b[$];

  task automatic add_dir(input [15:0] x, input [15:0] y);
    directed_a.push_back(x); directed_b.push_back(y);
  endtask

  integer seed;

  function automatic [15:0] rand_operand();
    integer w, r;
    r = $random(seed);
    w = ((r & 32'h7FFF_FFFF) % 16) + 1;      // operand width 1..16 bits
    r = $random(seed);
    rand_operand = r[15:0] & ((32'h1 << w) - 1);
  endfunction

  // high-byte values covering every magnitude class
  function automatic [7:0] hi_of(input integer h);
    case (h)
      0: hi_of = 8'h00;  1: hi_of = 8'h01;  2: hi_of = 8'h03;  3: hi_of = 8'h0F;
      4: hi_of = 8'h10;  5: hi_of = 8'h3F;  6: hi_of = 8'h40;  default: hi_of = 8'hFF;
    endcase
  endfunction

  integer i, j, h, fl;
  real    mean_abs, mean_rel;
  string  name;

  initial begin
    for (i = 0; i < 6; i++) begin
      st_cnt[i] = 0; st_nz[i] = 0; st_abs[i] = 0; st_err[i] = 0;
      st_maxabs[i] = 0; st_rel[i] = 0.0; st_maxrel[i] = 0.0;
    end
    n_checks = 0; n_fail = 0;
    seed = 32'h0ADD_0ADD;

    // 1. directed corner cases
    add_dir(16'd0, 16'd0);          add_dir(16'd65535, 16'd1);      add_dir(16'd1, 16'd65535);
    add_dir(16'd65535, 16'd65535);  add_dir(16'h7FFF, 16'h0001);    add_dir(16'h8000, 16'h8000);
    add_dir(16'h00FF, 16'h0001);    add_dir(16'h0001, 16'h00FF);    add_dir(16'h00FF, 16'h00FF);
    add_dir(16'h5555, 16'hAAAA);    add_dir(16'hAAAA, 16'h5555);    add_dir(16'hAAAA, 16'hAAAA);
    add_dir(16'h5555, 16'h5555);    add_dir(16'hFFFF, 16'h0000);    add_dir(16'h0F0F, 16'hF0F0);
    add_dir(16'd1, 16'd1);
    // min / max of every magnitude class (class = range of max(A,B))
    add_dir(16'd0, 16'd127);    add_dir(16'd127, 16'd127);
    add_dir(16'd128, 16'd0);    add_dir(16'd1023, 16'd1023);  add_dir(16'd128, 16'd127);
    add_dir(16'd1024, 16'd0);   add_dir(16'd4095, 16'd4095);  add_dir(16'd1024, 16'd1023);
    add_dir(16'd4096, 16'd0);   add_dir(16'd16383, 16'd16383); add_dir(16'd4096, 16'd4095);
    add_dir(16'd16384, 16'd0);  add_dir(16'd65535, 16'd0);    add_dir(16'd16384, 16'd16383);
    for (i = 0; i < directed_a.size(); i++) check(directed_a[i], directed_b[i]);
    $display("directed vectors      : %0d", directed_a.size());

    // 2. structured sweep: every low-byte pair under 8 high-byte combinations
    for (h = 0; h < 8; h++)
      for (i = 0; i < 256; i++)
        for (j = 0; j < 256; j++)
          check({hi_of(h), i[7:0]}, {hi_of((h * 3) % 8), j[7:0]});
    $display("structured sweep      : %0d", 8 * 65536);

    // 3. random, log-uniform magnitudes
    for (i = 0; i < 200000; i++) check(rand_operand(), rand_operand());
    $display("random vectors        : 200000");

    // 4. forced levels (including clamping of 5..7)
    for (fl = 0; fl < 8; fl++)
      for (i = 0; i < 4000; i++) check_forced(rand_operand(), rand_operand(), fl[2:0]);
    $display("forced-level vectors  : %0d", 8 * 4000);

    // ----------------------------------------------------------- report
    $display("");
    $display("Error statistics over the data-aware vectors above (not uniform; see verif/exhaustive for 2^32)");
    $display("%-14s %10s %9s %12s %12s %8s %12s %12s", "set", "pairs", "err rate", "mean |E|",
             "mean E", "max |E|", "mean rel", "max rel");
    for (i = 0; i < 6; i++) begin
      if (st_cnt[i] != 0) begin
        if (i == 0) name = "fixed k=8";
        else        name = $sformatf("adaptive L%0d", i - 1);
        mean_abs = $itor(st_abs[i]) / $itor(st_cnt[i]);
        mean_rel = st_rel[i] / $itor(st_cnt[i]);
        $display("%-14s %10d %8.4f%% %12.4f %12.4f %8d %12.4e %12.4e", name, st_cnt[i],
                 100.0 * $itor(st_nz[i]) / $itor(st_cnt[i]), mean_abs,
                 $itor(st_err[i]) / $itor(st_cnt[i]), st_maxabs[i], mean_rel, st_maxrel[i]);
      end
    end
    $display("");
    $display("checks: %0d  failures: %0d", n_checks, n_fail);
    if (n_fail == 0) $display("TB_RESULT: PASS");
    else             $display("TB_RESULT: FAIL");
    $finish;
  end

endmodule
