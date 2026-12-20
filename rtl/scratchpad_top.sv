// -----------------------------------------------------------------------------
// scratchpad_top.sv
// Banked scratchpad: N_CLIENTS request ports share N_BANKS single-port SRAM
// banks. One round-robin arbiter per bank. Ready/valid on both channels.
//
// Behavior contract (see docs/spec.md):
//  1. A request transfers on a rising edge where req_valid && req_ready.
//  2. One outstanding request per client. A client may issue a new request in
//     the same cycle its previous response is being accepted
//     (resp_valid && resp_ready), giving 1 request/cycle/client when there is
//     no contention or backpressure.
//  3. Each bank grants at most one request per cycle (round-robin).
//  4. Every accepted request returns exactly one response, one cycle later
//     unless stalled. Writes return rdata = 0.
//  5. resp_rdata holds stable while resp_valid && !resp_ready.
//  6. Reset clears pending responses and arbiter pointers, not memory.
//
// Bug hooks: BUG_READY_NO_STALL lets a client issue while its response is still
// stalled, which overwrites the in-flight response (lost response).
// BUG_PERF_CONFLICT makes the conflict counter watch only bank 0.
// -----------------------------------------------------------------------------
module scratchpad_top #(
  parameter int N_CLIENTS = 4,
  parameter int N_BANKS   = 4,
  parameter int WORDS     = 256,
  parameter int DATA_W    = 32,
  parameter int MAP_MODE  = 0,      // 0 = linear, 1 = XOR swizzle
  localparam int ADDR_W   = $clog2(WORDS),
  localparam int BANK_W   = (N_BANKS > 1) ? $clog2(N_BANKS) : 1,
  localparam int ROW_W    = ADDR_W - $clog2(N_BANKS),
  localparam int ROWS     = WORDS / N_BANKS
) (
  input  logic                             clk,
  input  logic                             rst_n,
  // Request channel (packed per client)
  input  logic [N_CLIENTS-1:0]             req_valid,
  output logic [N_CLIENTS-1:0]             req_ready,
  input  logic [N_CLIENTS-1:0]             req_we,
  input  logic [N_CLIENTS-1:0][ADDR_W-1:0] req_addr,
  input  logic [N_CLIENTS-1:0][DATA_W-1:0] req_wdata,
  // Response channel
  output logic [N_CLIENTS-1:0]             resp_valid,
  input  logic [N_CLIENTS-1:0]             resp_ready,
  output logic [N_CLIENTS-1:0][DATA_W-1:0] resp_rdata,
  // Performance counters (saturate at all-ones)
  output logic [31:0]                      perf_accepts,
  output logic [31:0]                      perf_conflict_cycles,
  output logic [31:0]                      perf_resp_stall_cycles
);

  // ---------------------------------------------------------------------------
  // Address mapping
  // ---------------------------------------------------------------------------
  logic [N_CLIENTS-1:0][BANK_W-1:0] bank_sel;
  logic [N_CLIENTS-1:0][ROW_W-1:0]  row_sel;

  for (genvar i = 0; i < N_CLIENTS; i++) begin : g_map
    bank_mapper #(.WORDS(WORDS), .N_BANKS(N_BANKS), .MAP_MODE(MAP_MODE)) u_map (
      .addr(req_addr[i]), .bank(bank_sel[i]), .row(row_sel[i]));
  end

  // ---------------------------------------------------------------------------
  // Eligibility: a client can issue when its response slot is empty or is
  // being drained this cycle.
  // ---------------------------------------------------------------------------
  logic [N_CLIENTS-1:0] can_accept, eligible;
`ifdef BUG_READY_NO_STALL
  assign can_accept = '1;
`else
  assign can_accept = ~resp_valid | resp_ready;
`endif
  // Nothing is accepted while reset is asserted (protects SRAM contents).
`ifdef BUG_ACCEPT_IN_RESET
  assign eligible   = req_valid & can_accept;                       // forgets the reset gate
`else
  assign eligible   = req_valid & can_accept & {N_CLIENTS{rst_n}};
`endif

  // ---------------------------------------------------------------------------
  // Per-bank arbitration
  // ---------------------------------------------------------------------------
  logic [N_BANKS-1:0][N_CLIENTS-1:0] arb_req, arb_gnt;

  always_comb begin
    for (int b = 0; b < N_BANKS; b++)
      for (int i = 0; i < N_CLIENTS; i++)
        arb_req[b][i] = eligible[i] && (N_BANKS == 1 || bank_sel[i] == BANK_W'(b));
  end

  for (genvar b = 0; b < N_BANKS; b++) begin : g_arb
    rr_arbiter #(.N(N_CLIENTS)) u_arb (
      .clk(clk), .rst_n(rst_n), .req(arb_req[b]),
      .advance(1'b1),               // SRAM always consumes a grant
      .grant(arb_gnt[b]));
  end

  // A client is ready when its bank granted it.
  always_comb begin
    req_ready = '0;
    for (int b = 0; b < N_BANKS; b++) req_ready |= arb_gnt[b];
  end

  // ---------------------------------------------------------------------------
  // Banks: one-hot mux of the granted client's command into each bank
  // ---------------------------------------------------------------------------
  logic [N_BANKS-1:0]             bank_en, bank_we;
  logic [N_BANKS-1:0][ROW_W-1:0]  bank_row;
  logic [N_BANKS-1:0][DATA_W-1:0] bank_wdata, bank_rdata;

  always_comb begin
    for (int b = 0; b < N_BANKS; b++) begin
      bank_en[b]    = |arb_gnt[b];
      bank_we[b]    = 1'b0;
      bank_row[b]   = '0;
      bank_wdata[b] = '0;
      for (int i = 0; i < N_CLIENTS; i++) begin
        if (arb_gnt[b][i]) begin
          bank_we[b]    |= req_we[i];
          bank_row[b]   |= row_sel[i];
          bank_wdata[b] |= req_wdata[i];
        end
      end
    end
  end

  for (genvar b = 0; b < N_BANKS; b++) begin : g_bank
    sram_bank #(.ROWS(ROWS), .DATA_W(DATA_W)) u_sram (
      .clk(clk), .en(bank_en[b]), .we(bank_we[b]), .row(bank_row[b]),
      .wdata(bank_wdata[b]), .rdata(bank_rdata[b]));
  end

  // ---------------------------------------------------------------------------
  // Response slots
  // ---------------------------------------------------------------------------
  logic [N_CLIENTS-1:0] accept;
  assign accept = req_valid & req_ready;

  for (genvar i = 0; i < N_CLIENTS; i++) begin : g_resp
    resp_slot #(.DATA_W(DATA_W), .N_BANKS(N_BANKS)) u_slot (
      .clk(clk), .rst_n(rst_n),
      .accept(accept[i]), .accept_we(req_we[i]), .accept_bank(bank_sel[i]),
      .bank_rdata(bank_rdata),
      .resp_valid(resp_valid[i]), .resp_ready(resp_ready[i]),
      .resp_rdata(resp_rdata[i]));
  end

  // ---------------------------------------------------------------------------
  // Performance counters
  // ---------------------------------------------------------------------------
  logic any_conflict;
  always_comb begin
    any_conflict = 1'b0;
    for (int b = 0; b < N_BANKS; b++)
`ifdef BUG_PERF_CONFLICT
      if (b == 0 && !$onehot0(arb_req[b])) any_conflict = 1'b1;   // only watches bank 0
`else
      if (!$onehot0(arb_req[b])) any_conflict = 1'b1;
`endif
  end

  logic [31:0] n_accepts;
  always_comb begin
    n_accepts = '0;
    for (int i = 0; i < N_CLIENTS; i++) n_accepts += 32'(accept[i]);
  end

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      perf_accepts           <= '0;
      perf_conflict_cycles   <= '0;
      perf_resp_stall_cycles <= '0;
    end else begin
      if (perf_accepts <= 32'hFFFF_FFFF - n_accepts) perf_accepts <= perf_accepts + n_accepts;
      else                                           perf_accepts <= '1;
      if (any_conflict && perf_conflict_cycles != '1)
        perf_conflict_cycles <= perf_conflict_cycles + 1;
`ifdef BUG_PERF_STALL
      if (|resp_valid && perf_resp_stall_cycles != '1)                // also counts responses taken this cycle
`else
      if (|(resp_valid & ~resp_ready) && perf_resp_stall_cycles != '1)
`endif
        perf_resp_stall_cycles <= perf_resp_stall_cycles + 1;
    end
  end

endmodule
