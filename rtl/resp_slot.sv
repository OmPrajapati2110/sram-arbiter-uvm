// -----------------------------------------------------------------------------
// resp_slot.sv
// Per-client response path. One outstanding request per client.
//
//   cycle t   : request accepted (accept=1); SRAM reads on this edge
//   cycle t+1 : inflight_q=1, resp_valid=1, rdata comes straight from the bank
//               (bypass) -> 1-cycle latency when the client is ready
//   if the client stalls (resp_ready=0) the data is captured into hold_data_q,
//   so it stays stable even if another client reuses the same bank.
//
// Invariant: inflight_q and hold_q are never both 1 (the top only accepts a
// new request when the slot is empty or draining this cycle).
//
// Bug hook: BUG_RESP_NOHOLD always returns the bypass data, so resp_rdata can
// change while the client is stalling (violates the valid/ready rule).
// -----------------------------------------------------------------------------
module resp_slot #(
  parameter int DATA_W  = 32,
  parameter int N_BANKS = 4,
  localparam int BANK_W = (N_BANKS > 1) ? $clog2(N_BANKS) : 1
) (
  input  logic                           clk,
  input  logic                           rst_n,
  input  logic                           accept,
  input  logic                           accept_we,
  input  logic [BANK_W-1:0]              accept_bank,
  input  logic [N_BANKS-1:0][DATA_W-1:0] bank_rdata,
  output logic                           resp_valid,
  input  logic                           resp_ready,
  output logic [DATA_W-1:0]              resp_rdata
);
  logic              inflight_q, we_q, hold_q;
  logic [BANK_W-1:0] bank_q;
  logic [DATA_W-1:0] hold_data_q, bypass_data;

  assign bypass_data = we_q ? '0 : bank_rdata[bank_q];
  assign resp_valid  = inflight_q | hold_q;
`ifdef BUG_RESP_NOHOLD
  assign resp_rdata  = bypass_data;
`else
  assign resp_rdata  = hold_q ? hold_data_q : bypass_data;
`endif

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      inflight_q <= 1'b0;
      hold_q     <= 1'b0;
      we_q       <= 1'b0;
      bank_q     <= '0;
    end else begin
      inflight_q <= accept;
      if (accept) begin
        we_q   <= accept_we;
        bank_q <= accept_bank;
      end
      if (inflight_q && !resp_ready) begin
        hold_q      <= 1'b1;
        hold_data_q <= bypass_data;
      end else if (hold_q && resp_ready) begin
        hold_q      <= 1'b0;
      end
    end
  end

`ifdef FORMAL
  always_comb if (rst_n) assert (!(inflight_q && hold_q));
`endif
endmodule
