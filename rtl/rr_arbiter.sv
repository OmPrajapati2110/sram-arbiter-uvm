// -----------------------------------------------------------------------------
// rr_arbiter.sv
// Parameterized round-robin arbiter (mask-based).
//
// * grant is one-hot or zero, and only ever grants a requesting client.
// * After client k wins, the search starts at client k+1 (wrapping), so with N
//   requesters no client waits more than N-1 grants (starvation freedom).
// * x & (~x + 1) isolates the lowest set bit of x.
//
// Bug-injection hooks (used by scripts/mutate.py to prove the testbench
// catches real bugs). Never define these in a normal build.
//   BUG_ARB_NO_ROTATE : pointer never moves -> fixed priority -> starvation
//   BUG_ARB_DOUBLE    : can grant two clients at once
//   BUG_ARB_SKIP      : pointer skips the winner's neighbour (subtle unfairness)
// -----------------------------------------------------------------------------
module rr_arbiter #(
  parameter int N = 4
) (
  input  logic         clk,
  input  logic         rst_n,
  input  logic [N-1:0] req,
  input  logic         advance,   // 1 when the granted request is consumed
  output logic [N-1:0] grant      // one-hot or zero
);

  logic [N-1:0] mask_q;           // 1s mark clients above the last winner
  logic [N-1:0] masked_req, masked_grant, raw_grant;

  assign masked_req   = req & mask_q;
  assign masked_grant = masked_req & (~masked_req + 1'b1);   // lowest set bit
  assign raw_grant    = req & (~req + 1'b1);

`ifdef BUG_ARB_DOUBLE
  assign grant = (|masked_req) ? (masked_grant | raw_grant) : raw_grant;
`else
  assign grant = (|masked_req) ? masked_grant : raw_grant;
`endif

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n)
      mask_q <= '1;
`ifdef BUG_ARB_NO_ROTATE
    // pointer never moves
`elsif BUG_ARB_SKIP
    else if (advance && |grant)
      mask_q <= ~((grant << 2) - 1'b1);
`else
    else if (advance && |grant)
      mask_q <= ~((grant << 1) - 1'b1);   // grant 0100 -> mask 1000
`endif
  end

  // ---------------------------------------------------------------------------
  // Formal properties (SymbiYosys). Immediate-assertion style so the
  // open-source Yosys flow can read them. See formal/rr_arbiter.sby.
  // ---------------------------------------------------------------------------
`ifdef FORMAL
  logic f_past_valid = 1'b0;
  always_ff @(posedge clk) f_past_valid <= 1'b1;

  // Start in reset.
  always_comb if (!f_past_valid) assume (!rst_n);

  // Environment: a requester keeps requesting until granted (valid/ready rule).
  always_ff @(posedge clk)
    if (f_past_valid && $past(rst_n) && rst_n)
      for (int i = 0; i < N; i++)
        if ($past(req[i]) && !$past(grant[i])) assume (req[i]);

  // The bank always consumes a grant.
  always_comb assume (advance == |grant);

  // F1: never two winners.
  always_comb if (rst_n) assert ($onehot0(grant));
  // F2: never grant a non-requester.
  always_comb if (rst_n) assert ((grant & ~req) == '0);
  // F3: work-conserving: if anyone requests, someone is granted.
  always_comb if (rst_n) assert ((|req) == (|grant));

  // F4: starvation freedom. A waiting client is granted within N-1 cycles.
  logic [7:0] f_wait [N];
  always_ff @(posedge clk)
    for (int i = 0; i < N; i++)
      if (!rst_n || !req[i] || grant[i]) f_wait[i] <= '0;
      else                               f_wait[i] <= f_wait[i] + 1'b1;

  always_comb
    if (rst_n)
      for (int i = 0; i < N; i++) assert (f_wait[i] < N);

  // Helps k-induction: the mask is always a "thermometer" (contiguous 1s at
  // the top), which is the only shape the update rule can produce.
  always_comb if (rst_n) assert (((~mask_q + 1'b1) & ~mask_q) == '0);
  always_comb
    if (rst_n)
      for (int i = 0; i < N; i++)
        if (f_wait[i] != 0) assert (req[i]);

  // Covers: every client can win, and a full rotation happens.
  always_comb
    for (int i = 0; i < N; i++) cover (rst_n && grant[i] && req == '1);
`endif

endmodule
