# Regression summary (smoke)

* Simulations: **15**, passed **15**, failed **0**
* Wall time: 0.0 min with 4 workers
* Simulator: Verilator 5.054 + cocotb + pyuvm, SVA enabled (`--assert`)

| Config | Runs | Pass | Fail | Functional coverage |
|---|---|---|---|---|
| 2x2_xor | 2 | 2 | 0 | 93.1% |
| 4x4 | 13 | 13 | 0 | 100.0% |

## Failures

None.

## Functional coverage by configuration

### 2x2_xor: 93.1% (2 runs)

| Coverpoint | Bins hit | Holes | What it measures |
|---|---|---|---|
| access_cxbxop | 8/8 | - | every client reads and writes every bank |
| conflict_degree | 2/2 | - | number of clients fighting for one bank in a cycle |
| arb_wait | 2/2 | - | cycles a client waited for its grant (N-1 = worst case) |
| resp_stall | 4/4 | - | response backpressure length |
| parallel_accepts | 2/2 | - | requests accepted in the same cycle |
| b2b_accept | 2/2 | - | client accepted two cycles in a row |
| drain_and_issue | 2/2 | - | response drained and new request accepted same cycle |
| hazard | 2/3 | WAR_next_cycle | same address touched in consecutive cycles |
| addr_corner | 2/2 | - | address extremes |
| reset | 1/2 | reset_with_pending_resp | reset scenarios |

### 4x4: 100.0% (13 runs)

| Coverpoint | Bins hit | Holes | What it measures |
|---|---|---|---|
| access_cxbxop | 32/32 | - | every client reads and writes every bank |
| conflict_degree | 3/3 | - | number of clients fighting for one bank in a cycle |
| arb_wait | 4/4 | - | cycles a client waited for its grant (N-1 = worst case) |
| resp_stall | 4/4 | - | response backpressure length |
| parallel_accepts | 4/4 | - | requests accepted in the same cycle |
| b2b_accept | 4/4 | - | client accepted two cycles in a row |
| drain_and_issue | 4/4 | - | response drained and new request accepted same cycle |
| hazard | 3/3 | - | same address touched in consecutive cycles |
| addr_corner | 2/2 | - | address extremes |
| reset | 2/2 | - | reset scenarios |

