/*
 * Copyright (c) 2026 Rohan J Reddy
 * SPDX-License-Identifier: Apache-2.0
 *
 * Formal properties of the Tiny Tapeout top-level bus interface
 * (SymbiYosys, verif/formal/tt_top.sby). All pins are unconstrained except
 * that the run starts in reset. The proofs therefore hold for any host
 * behaviour, including glitches and protocol violations.
 */

`default_nettype none

module tt_props (
    input wire [7:0] ui_in,
    input wire [7:0] uio_in,
    input wire       ena,
    input wire       clk,
    input wire       rst_n
);

  wire [7:0] uo_out, uio_out, uio_oe;

  tt_um_rohan_j_r_adaptive_adder dut (
      .ui_in  (ui_in),
      .uo_out (uo_out),
      .uio_in (uio_in),
      .uio_out(uio_out),
      .uio_oe (uio_oe),
      .ena    (ena),
      .clk    (clk),
      .rst_n  (rst_n)
  );

  // Start in reset.
  reg [2:0] cycles = 3'd0;
  always @(posedge clk) if (cycles != 3'd7) cycles <= cycles + 3'd1;
  always @(*) if (cycles == 3'd0) assume (!rst_n);

  always @(*) begin
    // P1. The bidirectional bus is either fully input or fully output.
    assert (uio_oe == 8'h00 || uio_oe == 8'hFF);
    // P2. Never drive the bus while the design is not enabled.
    if (!ena) assert (uio_oe == 8'h00);
    // P3. uo_out[7] (DRIVING) always reflects bus ownership.
    assert (uo_out[7] == uio_oe[0]);
  end

  always @(posedge clk) begin
    if (cycles != 3'd0) begin
      // P4. One cycle after reset the bus is released and uo_out is the
      //     documented reset value (ARCH = adaptive, nothing valid).
      if (!$past(rst_n)) begin
        assert (uio_oe == 8'h00);
        assert (uo_out == 8'h40);
      end
    end
    if (cycles >= 3'd4) begin
      // P5. The chip drives uio only if STB (qualified by ena) was high three
      //     clock edges earlier: it never drives during a write operation.
      if (uio_oe != 8'h00) assert ($past(ui_in[7] & ena, 3));
      // P6. Once STB has been low for three edges the bus is released.
      if (!$past(ui_in[7] & ena, 3) && !$past(ui_in[7] & ena, 2) && !$past(ui_in[7] & ena, 1))
        assert (uio_oe == 8'h00);
    end
`ifdef SANITY
    // Deliberately false: the chip does drive the bus during READs. The
    // sanity task expects the solver to reach such a state.
    assert (uio_oe == 8'h00);
`endif
  end

endmodule
