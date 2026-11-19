// -----------------------------------------------------------------------------
// sram_bank.sv
// Behavioral single-port SRAM: one read or one write per cycle, synchronous
// read (data appears on rdata the cycle after en && !we). rdata holds its value
// until the next read, like a real SRAM output latch. No reset of contents,
// because real SRAM is not reset.
// -----------------------------------------------------------------------------
module sram_bank #(
  parameter int ROWS   = 64,
  parameter int DATA_W = 32,
  localparam int ROW_W = (ROWS > 1) ? $clog2(ROWS) : 1
) (
  input  logic              clk,
  input  logic              en,
  input  logic              we,
  input  logic [ROW_W-1:0]  row,
  input  logic [DATA_W-1:0] wdata,
  output logic [DATA_W-1:0] rdata
);
  logic [DATA_W-1:0] mem [ROWS];

  always_ff @(posedge clk) begin
    if (en) begin
      if (we) mem[row] <= wdata;
      else    rdata    <= mem[row];
    end
  end
endmodule
