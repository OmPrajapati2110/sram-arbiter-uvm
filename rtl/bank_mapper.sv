// -----------------------------------------------------------------------------
// bank_mapper.sv
// Address -> (bank, row).
//   MAP_MODE 0 (linear): bank = addr[B-1:0]
//   MAP_MODE 1 (XOR)   : bank = addr[B-1:0] ^ addr[2B-1:B]
// row = addr[A-1:B] in both modes, so the mapping is a bijection: the row
// carries the upper bits and XOR can be undone.
//
// Bug hook: BUG_MAP_ALIAS drops row bit 0 in XOR mode, so two addresses alias
// to the same SRAM word (caught by the scoreboard's data check).
// -----------------------------------------------------------------------------
module bank_mapper #(
  parameter int WORDS     = 256,
  parameter int N_BANKS   = 4,
  parameter int MAP_MODE  = 0,
  localparam int ADDR_W   = $clog2(WORDS),
  localparam int BANK_W   = (N_BANKS > 1) ? $clog2(N_BANKS) : 1,
  localparam int ROW_W    = ADDR_W - $clog2(N_BANKS)
) (
  input  logic [ADDR_W-1:0] addr,
  output logic [BANK_W-1:0] bank,
  output logic [ROW_W-1:0]  row
);
  localparam int B = $clog2(N_BANKS);

  // Elaboration-time sanity checks.
  initial begin
    if ((1 << B) != N_BANKS) $fatal(1, "N_BANKS must be a power of 2");
    if ((1 << ADDR_W) != WORDS) $fatal(1, "WORDS must be a power of 2");
    if (MAP_MODE == 1 && ADDR_W < 2*B) $fatal(1, "XOR mode needs log2(WORDS) >= 2*log2(N_BANKS)");
  end

  generate
    if (N_BANKS == 1) begin : g_one
      assign bank = '0;
      assign row  = addr;
    end else if (MAP_MODE == 1) begin : g_xor
      assign bank = addr[B-1:0] ^ addr[2*B-1:B];
`ifdef BUG_MAP_ALIAS
      assign row  = {addr[ADDR_W-1:B+1], 1'b0};
`else
      assign row  = addr[ADDR_W-1:B];
`endif
    end else begin : g_lin
      assign bank = addr[B-1:0];
      assign row  = addr[ADDR_W-1:B];
    end
  endgenerate
endmodule
