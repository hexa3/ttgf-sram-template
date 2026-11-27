/*
 * Copyright (c) 2026 Your Name
 * SPDX-License-Identifier: Apache-2.0
 *
 * Example Tiny Tapeout (GF180) project using the chip's shared SRAM.
 *
 * Shared SRAM interface (512 words x 32 bits, 4 byte write enables):
 *   - Drive a request on sram_cs/we/wmask/addr/wdata; it is sampled on the
 *     rising edge of clk.
 *   - Read data for a request sampled at edge N is on sram_rdata during the
 *     cycle after it, and is sampled by your logic at edge N+1.
 *   - Writes write only the bytes whose sram_wmask bit is set.
 *   - When your project is not selected, the SRAM ignores you; its contents
 *     stay. Other SRAM projects on the chip share the same memory.
 *
 * This example:
 *   ui_in[7:2]  word address (words 0..63)
 *   ui_in[0]    rising edge: write uio_in into the low byte of that word
 *   ui_in[1]    rising edge: run a full SRAM self-test (overwrites memory);
 *               while held high, uo_out shows the self-test status:
 *               uo_out[0] = done, uo_out[1] = pass, uo_out[2] = error seen
 *   uo_out      otherwise: low byte of the addressed word (read every cycle)
 *   uio         all inputs (write data)
 */

`default_nettype none

module tt_um_example_sram (
    input  wire [7:0] ui_in,    // Dedicated inputs
    output wire [7:0] uo_out,   // Dedicated outputs
    input  wire [7:0] uio_in,   // IOs: Input path
    output wire [7:0] uio_out,  // IOs: Output path
    output wire [7:0] uio_oe,   // IOs: Enable path (active high: 0=input, 1=output)
    input  wire       ena,      // always 1 when the design is powered, so you can ignore it
    input  wire       clk,      // clock
    input  wire       rst_n,    // reset_n - low to reset

    // Shared SRAM
    output reg         sram_cs,
    output reg         sram_we,
    output reg  [3:0]  sram_wmask,
    output reg  [8:0]  sram_addr,
    output reg  [31:0] sram_wdata,
    input  wire [31:0] sram_rdata
);

  assign uio_out = 8'h00;
  assign uio_oe  = 8'h00;

  // Synchronise the two strobes and detect rising edges.
  reg [1:0] wr_s, test_s;
  always @(posedge clk or negedge rst_n)
    if (!rst_n) begin
      wr_s   <= 2'b00;
      test_s <= 2'b00;
    end else begin
      wr_s   <= {wr_s[0], ui_in[0]};
      test_s <= {test_s[0], ui_in[1]};
    end
  wire wr_rise   = wr_s[0] & ~wr_s[1];
  wire test_rise = test_s[0] & ~test_s[1];

  // Self-test pattern: every bit toggles inside each 256-word bank, and the
  // two banks hold different data for the same low address.
  function [31:0] pattern(input [8:0] a);
    pattern = {a[7:0], a[7:0] ^ 8'h5a, ~a[7:0], a[7:0] ^ 8'ha5} ^ {32{a[8]}};
  endfunction

  localparam [1:0] IDLE = 2'd0, FILL = 2'd1, CHECK = 2'd2, DRAIN = 2'd3;
  reg  [1:0]  state;
  reg  [9:0]  idx;
  reg         rd_valid;
  reg         rd_check;   // 1: self-test read, 0: display read
  reg  [8:0]  rd_addr;
  reg         done, err;
  reg  [9:0]  checked;
  reg  [7:0]  shown;

  always @(posedge clk or negedge rst_n)
    if (!rst_n) begin
      state <= IDLE;
      idx <= 0;
      sram_cs <= 1'b0;
      sram_we <= 1'b0;
      sram_wmask <= 4'h0;
      sram_addr <= 9'd0;
      sram_wdata <= 32'd0;
      rd_valid <= 1'b0;
      rd_check <= 1'b0;
      rd_addr <= 9'd0;
      done <= 1'b0;
      err <= 1'b0;
      checked <= 0;
      shown <= 8'h00;
    end else begin
      // Read data for the read presented in the previous cycle.
      if (rd_valid && rd_check) begin
        if (sram_rdata != pattern(rd_addr))
          err <= 1'b1;
        checked <= checked + 1'b1;
      end else if (rd_valid)
        shown <= sram_rdata[7:0];

      case (state)
        IDLE: begin
          if (test_rise) begin
            state <= FILL;
            idx <= 0;
            done <= 1'b0;
            err <= 1'b0;
            checked <= 0;
            sram_cs <= 1'b0;
            rd_valid <= 1'b0;
          end else if (wr_rise) begin
            sram_cs <= 1'b1;
            sram_we <= 1'b1;
            sram_wmask <= 4'b0001;
            sram_addr <= {3'b000, ui_in[7:2]};
            sram_wdata <= {24'h000000, uio_in};
            rd_valid <= 1'b0;
          end else begin
            // Continuously read the addressed word.
            sram_cs <= 1'b1;
            sram_we <= 1'b0;
            sram_wmask <= 4'h0;
            sram_addr <= {3'b000, ui_in[7:2]};
            rd_valid <= sram_cs & ~sram_we;
            rd_check <= 1'b0;
            rd_addr <= sram_addr;
          end
        end
        FILL: begin
          sram_cs <= 1'b1;
          sram_we <= 1'b1;
          sram_wmask <= 4'hf;
          sram_addr <= idx[8:0];
          sram_wdata <= pattern(idx[8:0]);
          idx <= idx + 1'b1;
          if (idx == 10'd511) begin
            state <= CHECK;
            idx <= 0;
          end
        end
        CHECK: begin
          if (idx < 10'd512) begin
            sram_cs <= 1'b1;
            sram_we <= 1'b0;
            sram_wmask <= 4'h0;
            sram_addr <= idx[8:0];
            idx <= idx + 1'b1;
          end else begin
            sram_cs <= 1'b0;
            state <= DRAIN;
          end
          rd_valid <= sram_cs & ~sram_we;
          rd_check <= 1'b1;
          rd_addr <= sram_addr;
        end
        DRAIN: begin
          // the last read is being checked this cycle
          rd_valid <= 1'b0;
          state <= IDLE;
          done <= 1'b1;
        end
        default: state <= IDLE;
      endcase
    end

  wire pass = done & ~err & (checked == 10'd512);
  assign uo_out = ui_in[1] ? {5'b00000, err, pass, done} : shown;

  // List all unused inputs to prevent warnings
  wire _unused = &{ena, 1'b0};

endmodule
