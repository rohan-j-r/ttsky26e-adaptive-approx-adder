/*
 * Copyright (c) 2026 Rohan J Reddy
 * SPDX-License-Identifier: Apache-2.0
 *
 * tt_um_rohan_j_r_adaptive_adder -- Tiny Tapeout top level.
 *
 * Holds the three 16-bit adders (exact RCA, fixed approximate k=8, and
 * data-aware adaptive) behind a strobe-synchronised command interface. The
 * protocol is documented in docs/info.md and docs/architecture.md section 6.
 *
 *   ui_in[3:0]  CMD opcode        ui_in[6:4] reserved (tie 0)   ui_in[7] STB
 *   uio[7:0]    DATA: input for LOAD/SET_CONFIG; output only while STB is
 *               held high with a READ opcode
 *   uo_out      {DRIVING, ARCH[1:0], VALID, COUT, LEVEL[2:0]}
 *
 * The datapath is register (A, B) -> combinational adder -> register
 * (result), so the flow's STA times the real adder path.
 */

`default_nettype none

module tt_um_rohan_j_r_adaptive_adder (
    input  wire [7:0] ui_in,    // Dedicated inputs
    output wire [7:0] uo_out,   // Dedicated outputs
    input  wire [7:0] uio_in,   // IOs: Input path
    output wire [7:0] uio_out,  // IOs: Output path
    output wire [7:0] uio_oe,   // IOs: Enable path (active high: 0=input, 1=output)
    input  wire       ena,      // always 1 when the design is powered, so you can ignore it
    input  wire       clk,      // clock
    input  wire       rst_n     // reset_n - low to reset
);

  // ----------------------------------------------------------------- opcodes
  localparam logic [3:0] CMD_NOP         = 4'h0;
  localparam logic [3:0] CMD_LOAD_A_LO   = 4'h1;
  localparam logic [3:0] CMD_LOAD_A_HI   = 4'h2;
  localparam logic [3:0] CMD_LOAD_B_LO   = 4'h3;
  localparam logic [3:0] CMD_LOAD_B_HI   = 4'h4;
  localparam logic [3:0] CMD_EXECUTE     = 4'h5;
  localparam logic [3:0] CMD_READ_SUM_LO = 4'h6;
  localparam logic [3:0] CMD_READ_SUM_HI = 4'h7;
  localparam logic [3:0] CMD_READ_STATUS = 4'h8;
  localparam logic [3:0] CMD_SET_CONFIG  = 4'h9;
  localparam logic [3:0] CMD_READ_CONFIG = 4'hA;

  localparam logic [1:0] ARCH_EXACT    = 2'd0;
  localparam logic [1:0] ARCH_FIXED    = 2'd1;
  localparam logic [1:0] ARCH_ADAPTIVE = 2'd2;  // 2'd3 is reserved and behaves as adaptive

  localparam logic [1:0] RD_SUM_LO = 2'd0;
  localparam logic [1:0] RD_SUM_HI = 2'd1;
  localparam logic [1:0] RD_STATUS = 2'd2;
  localparam logic [1:0] RD_CONFIG = 2'd3;

  localparam integer FIXED_K      = 8;
  localparam logic [2:0] FIXED_LEVEL = 3'd4;  // FIXED_K / 2
  localparam integer CLASSIFIER_R = 6;

  wire [3:0] cmd    = ui_in[3:0];
  wire       stb_in = ui_in[7];
  wire [7:0] data   = uio_in;

  // ---------------------------------------------- strobe synchroniser + edge
  // stb_q[0], stb_q[1]: two-flop synchroniser. stb_q[2]: previous value.
  logic [2:0] stb_q;
  always_ff @(posedge clk) begin
    if (!rst_n) stb_q <= 3'b000;
    else        stb_q <= {stb_q[1:0], stb_in & ena};
  end

  wire stb_s    = stb_q[1];
  wire stb_rise = stb_q[1] & ~stb_q[2];

  // ------------------------------------------------------------- registers
  logic [15:0] a_q, b_q;
  logic [15:0] sum_q;
  logic        cout_q;
  logic [2:0]  level_q;
  logic        valid_q;
  logic [1:0]  arch_q;
  logic        force_en_q;
  logic [2:0]  force_level_q;
  logic        rd_active_q;
  logic [1:0]  rd_sel_q;

  // -------------------------------------------------------------- datapath
  logic [15:0] sum_exact, sum_fixed, sum_adapt;
  logic        cout_exact, cout_fixed, cout_adapt;
  logic [2:0]  level_adapt;

  exact_adder #(.W(16)) u_exact (
      .a   (a_q),
      .b   (b_q),
      .sum (sum_exact),
      .cout(cout_exact)
  );

  approx_adder #(.W(16), .K(FIXED_K)) u_fixed (
      .a   (a_q),
      .b   (b_q),
      .sum (sum_fixed),
      .cout(cout_fixed)
  );

  adaptive_adder #(.W(16), .R(CLASSIFIER_R)) u_adapt (
      .a          (a_q),
      .b          (b_q),
      .force_en   (force_en_q),
      .force_level(force_level_q),
      .sum        (sum_adapt),
      .cout       (cout_adapt),
      .level      (level_adapt)
  );

  logic [15:0] sum_sel;
  logic        cout_sel;
  logic [2:0]  level_sel;

  always_comb begin
    case (arch_q)
      ARCH_EXACT: begin
        sum_sel   = sum_exact;
        cout_sel  = cout_exact;
        level_sel = 3'd0;
      end
      ARCH_FIXED: begin
        sum_sel   = sum_fixed;
        cout_sel  = cout_fixed;
        level_sel = FIXED_LEVEL;
      end
      default: begin
        sum_sel   = sum_adapt;
        cout_sel  = cout_adapt;
        level_sel = level_adapt;
      end
    endcase
  end

  // --------------------------------------------------------- command decode
  wire [2:0] data_force_level = (data[7:5] > 3'd4) ? 3'd4 : data[7:5];

  always_ff @(posedge clk) begin
    if (!rst_n) begin
      a_q           <= 16'h0000;
      b_q           <= 16'h0000;
      sum_q         <= 16'h0000;
      cout_q        <= 1'b0;
      level_q       <= 3'd0;
      valid_q       <= 1'b0;
      arch_q        <= ARCH_ADAPTIVE;
      force_en_q    <= 1'b0;
      force_level_q <= 3'd0;
      rd_active_q   <= 1'b0;
      rd_sel_q      <= RD_SUM_LO;
    end else begin
      // Release the bus once the (synchronised) strobe is low.
      if (!stb_s) rd_active_q <= 1'b0;

      if (stb_rise) begin
        case (cmd)
          CMD_LOAD_A_LO: begin
            a_q[7:0] <= data;
            valid_q  <= 1'b0;
          end
          CMD_LOAD_A_HI: begin
            a_q[15:8] <= data;
            valid_q   <= 1'b0;
          end
          CMD_LOAD_B_LO: begin
            b_q[7:0] <= data;
            valid_q  <= 1'b0;
          end
          CMD_LOAD_B_HI: begin
            b_q[15:8] <= data;
            valid_q   <= 1'b0;
          end
          CMD_EXECUTE: begin
            sum_q   <= sum_sel;
            cout_q  <= cout_sel;
            level_q <= level_sel;
            valid_q <= 1'b1;
          end
          CMD_READ_SUM_LO: begin
            rd_active_q <= 1'b1;
            rd_sel_q    <= RD_SUM_LO;
          end
          CMD_READ_SUM_HI: begin
            rd_active_q <= 1'b1;
            rd_sel_q    <= RD_SUM_HI;
          end
          CMD_READ_STATUS: begin
            rd_active_q <= 1'b1;
            rd_sel_q    <= RD_STATUS;
          end
          CMD_SET_CONFIG: begin
            arch_q        <= data[1:0];
            force_en_q    <= data[4];
            force_level_q <= data_force_level;
          end
          CMD_READ_CONFIG: begin
            rd_active_q <= 1'b1;
            rd_sel_q    <= RD_CONFIG;
          end
          CMD_NOP: ;
          default: ;  // reserved opcodes 0xB-0xF behave as NOP
        endcase
      end
    end
  end

  // ---------------------------------------------------------------- outputs
  wire       driving = rd_active_q & ena;
  wire [7:0] status  = {valid_q, driving, arch_q, cout_q, level_q};
  wire [7:0] config_byte = {force_level_q, force_en_q, 2'b00, arch_q};

  logic [7:0] rd_data;
  always_comb begin
    case (rd_sel_q)
      RD_SUM_LO: rd_data = sum_q[7:0];
      RD_SUM_HI: rd_data = sum_q[15:8];
      RD_STATUS: rd_data = status;
      default:   rd_data = config_byte;
    endcase
  end

  assign uio_out = rd_data;
  assign uio_oe  = {8{driving}};
  assign uo_out  = {driving, arch_q, valid_q, cout_q, level_q};

  // List all unused inputs to prevent warnings
  wire _unused = &{ui_in[6:4], 1'b0};

endmodule
