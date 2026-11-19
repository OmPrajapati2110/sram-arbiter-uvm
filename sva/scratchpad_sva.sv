// -----------------------------------------------------------------------------
// scratchpad_sva.sv
// Concurrent SystemVerilog assertions for scratchpad_top, attached with `bind`
// so the RTL stays free of verification code. Checked every cycle in every
// simulation (Verilator --assert). IDs match docs/verification_plan.md.
//
//   ASM_*  : protocol rules the *testbench* must obey (input-side checks)
//   AST_*  : rules the *design* must obey
//   COV_*  : interesting scenarios that must be hit at least once
// -----------------------------------------------------------------------------
// verilator lint_off SYNCASYNCNET
module scratchpad_sva #(
  parameter int N_CLIENTS = 4,
  parameter int N_BANKS   = 4,
  parameter int ADDR_W    = 8,
  parameter int DATA_W    = 32
) (
  input logic                             clk,
  input logic                             rst_n,
  input logic [N_CLIENTS-1:0]             req_valid,
  input logic [N_CLIENTS-1:0]             req_ready,
  input logic [N_CLIENTS-1:0]             req_we,
  input logic [N_CLIENTS-1:0][ADDR_W-1:0] req_addr,
  input logic [N_CLIENTS-1:0][DATA_W-1:0] req_wdata,
  input logic [N_CLIENTS-1:0]             resp_valid,
  input logic [N_CLIENTS-1:0]             resp_ready,
  input logic [N_CLIENTS-1:0][DATA_W-1:0] resp_rdata,
  input logic [N_BANKS-1:0][N_CLIENTS-1:0] arb_req,
  input logic [N_BANKS-1:0][N_CLIENTS-1:0] arb_gnt,
  input logic [N_CLIENTS-1:0]             eligible
);

  default clocking cb @(posedge clk); endclocking
  default disable iff (!rst_n);

  // ---------------------------------------------------------------- per bank
  for (genvar b = 0; b < N_BANKS; b++) begin : g_bank
    // AST_GNT_ONEHOT: never two winners on one bank (single-port SRAM).
    AST_GNT_ONEHOT: assert property ($onehot0(arb_gnt[b]))
      else $error("[SVA] AST_GNT_ONEHOT bank %0d gnt=%b", b, arb_gnt[b]);
    // AST_GNT_HAS_REQ: never grant a client that is not requesting this bank.
    AST_GNT_HAS_REQ: assert property ((arb_gnt[b] & ~arb_req[b]) == '0)
      else $error("[SVA] AST_GNT_HAS_REQ bank %0d", b);
    // AST_WORK_CONSERVING: a bank with a requester is never idle.
    AST_WORK_CONSERVING: assert property ((|arb_req[b]) |-> (|arb_gnt[b]))
      else $error("[SVA] AST_WORK_CONSERVING bank %0d", b);
    // COV_FULL_CONFLICT: every client fights for this bank in one cycle.
    COV_FULL_CONFLICT: cover property (arb_req[b] == '1);
  end

  // -------------------------------------------------------------- per client
  for (genvar i = 0; i < N_CLIENTS; i++) begin : g_cli
    // ASM_REQ_STABLE: testbench holds valid and payload until accepted.
    ASM_REQ_STABLE: assert property (
      req_valid[i] && !req_ready[i] |=>
        req_valid[i] && $stable(req_we[i]) && $stable(req_addr[i]) && $stable(req_wdata[i]))
      else $error("[SVA] ASM_REQ_STABLE client %0d (testbench protocol bug)", i);

    // AST_RESP_STABLE: response holds valid and data while stalled.
    AST_RESP_STABLE: assert property (
      resp_valid[i] && !resp_ready[i] |=> resp_valid[i] && $stable(resp_rdata[i]))
      else $error("[SVA] AST_RESP_STABLE client %0d", i);

    // AST_RESP_LATENCY: an accepted request responds in the very next cycle.
    AST_RESP_LATENCY: assert property (req_valid[i] && req_ready[i] |=> resp_valid[i])
      else $error("[SVA] AST_RESP_LATENCY client %0d", i);

    // AST_NO_SPURIOUS_RESP: a new response only follows an acceptance.
    AST_NO_SPURIOUS_RESP: assert property (
      resp_valid[i] && !$past(resp_valid[i] && !resp_ready[i]) |-> $past(req_valid[i] && req_ready[i]))
      else $error("[SVA] AST_NO_SPURIOUS_RESP client %0d", i);

    // AST_ONE_OUTSTANDING: never accept while a response is stalled.
    AST_ONE_OUTSTANDING: assert property (resp_valid[i] && !resp_ready[i] |-> !req_ready[i])
      else $error("[SVA] AST_ONE_OUTSTANDING client %0d", i);

    // AST_READY_NEEDS_VALID: ready is only raised for a real request
    // (design choice that keeps the arbiter work-conserving).
    AST_READY_NEEDS_VALID: assert property (req_ready[i] |-> req_valid[i])
      else $error("[SVA] AST_READY_NEEDS_VALID client %0d", i);

    // AST_NO_STARVATION: an eligible client is accepted within N_CLIENTS-1
    // cycles of waiting. Counter-based so the same check works in formal.
    logic [7:0] wait_q;
    always_ff @(posedge clk or negedge rst_n)
      if (!rst_n)                          wait_q <= '0;
      else if (eligible[i] && !req_ready[i]) wait_q <= wait_q + 1'b1;
      else                                 wait_q <= '0;
    AST_NO_STARVATION: assert property (32'(wait_q) < N_CLIENTS)
      else $error("[SVA] AST_NO_STARVATION client %0d waited %0d cycles", i, wait_q);

    // Coverage of interesting per-client scenarios.
    COV_MAX_WAIT:     cover property (wait_q == 8'(N_CLIENTS - 1));
    logic [7:0] stall_q;
    always_ff @(posedge clk or negedge rst_n)
      if (!rst_n)                             stall_q <= '0;
      else if (resp_valid[i] && !resp_ready[i]) stall_q <= stall_q + 1'b1;
      else                                    stall_q <= '0;
    COV_B2B_ACCEPT:   cover property (req_valid[i] && req_ready[i] && $past(req_valid[i] && req_ready[i]));
    COV_LONG_STALL:   cover property (stall_q == 8'd6);
    COV_DRAIN_ISSUE:  cover property (resp_valid[i] && resp_ready[i] && req_valid[i] && req_ready[i]);
  end

  // ---------------------------------------------------------------- global
  // AST_NO_ACCEPT_IN_RESET: nothing is accepted while reset is asserted.
  AST_NO_ACCEPT_IN_RESET: assert property (@(posedge clk) disable iff (1'b0)
                                           !rst_n |-> req_ready == '0)
    else $error("[SVA] AST_NO_ACCEPT_IN_RESET");

  // COV_RESET_PENDING: reset arrives while a response is pending.
  // (No disable iff here, on purpose.)
  COV_RESET_PENDING: cover property (@(posedge clk) disable iff (1'b0)
                                     !rst_n && $past(|resp_valid));

endmodule

bind scratchpad_top scratchpad_sva #(
  .N_CLIENTS(N_CLIENTS), .N_BANKS(N_BANKS), .ADDR_W(ADDR_W), .DATA_W(DATA_W)
) u_sva (
  .clk, .rst_n, .req_valid, .req_ready, .req_we, .req_addr, .req_wdata,
  .resp_valid, .resp_ready, .resp_rdata, .arb_req, .arb_gnt, .eligible
);
