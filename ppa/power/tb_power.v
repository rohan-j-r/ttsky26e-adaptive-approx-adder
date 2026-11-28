// Copyright (c) 2026 Rohan J Reddy
// SPDX-License-Identifier: Apache-2.0
//
// Gate-level switching-activity testbench for the PPA wrappers.
// Applies one {A,B} vector per 20 ns clock cycle (50 MHz, the tapeout clock)
// to the routed netlist and dumps a VCD for OpenSTA's read_vcd.
//
// The sky130 cell models are simulated with -DFUNCTIONAL -DUNIT_DELAY=#0.1, so
// every cell has a 100 ps unit delay. This captures logic-depth glitches
// (for example carry ripple) to first order, but not real cell or wire delays.
//
// Defines: DUT (module name), NVEC.  Plusargs: +vec=<hex file> +vcd=<vcd file>
`timescale 1ns / 1ps
`default_nettype none

module tb;
  reg         clk = 1'b0;
  reg  [15:0] a = 16'd0, b = 16'd0;
  wire [15:0] sum;
  wire        cout;

  `DUT dut (.clk(clk), .a(a), .b(b), .sum(sum), .cout(cout));

  always #10 clk = ~clk;

  reg [31:0] vec [0:`NVEC-1];
  reg [8*256-1:0] vecfile, vcdfile;
  integer i;

  initial begin
    if (!$value$plusargs("vec=%s", vecfile)) $fatal(1, "missing +vec=");
    if (!$value$plusargs("vcd=%s", vcdfile)) $fatal(1, "missing +vcd=");
    $readmemh(vecfile, vec);
    repeat (4) @(posedge clk);          // flush X out of the registers
    @(negedge clk);
    $dumpfile(vcdfile);
    $dumpvars(0, tb.dut);
    for (i = 0; i < `NVEC; i = i + 1) begin
      a = vec[i][31:16];
      b = vec[i][15:0];
      @(negedge clk);
    end
    repeat (2) @(negedge clk);
    $finish;
  end
endmodule
