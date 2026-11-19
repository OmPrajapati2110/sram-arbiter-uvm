# Regression summary (full)

* Simulations: **769**, passed **768**, failed **1**
* Wall time: 5.8 min with 4 workers
* Simulator: Verilator 5.040 + cocotb + pyuvm, SVA enabled (`--assert`)

| Config | Runs | Pass | Fail | Functional coverage |
|---|---|---|---|---|
| 2x2 | 105 | 105 | 0 | 100.0% |
| 2x2_xor | 105 | 105 | 0 | 100.0% |
| 32x32 | 17 | 17 | 0 | 99.4% |
| 32x32_xor | 17 | 17 | 0 | 99.7% |
| 3x2 | 105 | 104 | 1 | 100.0% |
| 4x4 | 105 | 105 | 0 | 100.0% |
| 4x4_xor | 105 | 105 | 0 | 100.0% |
| 8x4 | 105 | 105 | 0 | 100.0% |
| 8x8_xor | 105 | 105 | 0 | 100.0% |

## Failures

* `python3 scripts/sim.py --cfg 3x2 --test T5_FairnessTest --seed 1`  (log: /home/user/banked-scratchpad/results/regression/full/runs/3x2__T5_FairnessTest__1/sim.log)

## Functional coverage by configuration

### 2x2: 100.0% (105 runs)

| Coverpoint | Bins hit | Holes | What it measures |
|---|---|---|---|
| access_cxbxop | 8/8 | - | every client reads and writes every bank |
| conflict_degree | 2/2 | - | number of clients fighting for one bank in a cycle |
| arb_wait | 2/2 | - | cycles a client waited for its grant (N-1 = worst case) |
| resp_stall | 4/4 | - | response backpressure length |
| parallel_accepts | 2/2 | - | requests accepted in the same cycle |
| b2b_accept | 2/2 | - | client accepted two cycles in a row |
| drain_and_issue | 2/2 | - | response drained and new request accepted same cycle |
| hazard | 3/3 | - | same address touched in consecutive cycles |
| addr_corner | 2/2 | - | address extremes |
| reset | 2/2 | - | reset scenarios |

### 2x2_xor: 100.0% (105 runs)

| Coverpoint | Bins hit | Holes | What it measures |
|---|---|---|---|
| access_cxbxop | 8/8 | - | every client reads and writes every bank |
| conflict_degree | 2/2 | - | number of clients fighting for one bank in a cycle |
| arb_wait | 2/2 | - | cycles a client waited for its grant (N-1 = worst case) |
| resp_stall | 4/4 | - | response backpressure length |
| parallel_accepts | 2/2 | - | requests accepted in the same cycle |
| b2b_accept | 2/2 | - | client accepted two cycles in a row |
| drain_and_issue | 2/2 | - | response drained and new request accepted same cycle |
| hazard | 3/3 | - | same address touched in consecutive cycles |
| addr_corner | 2/2 | - | address extremes |
| reset | 2/2 | - | reset scenarios |

### 32x32: 99.4% (17 runs)

| Coverpoint | Bins hit | Holes | What it measures |
|---|---|---|---|
| access_cxbxop | 2037/2048 | (1, 26, 'RD'), (3, 22, 'RD'), (12, 28, 'RD'), (17, 5, 'WR'), (17, 19, 'WR') ... | every client reads and writes every bank |
| conflict_degree | 6/6 | - | number of clients fighting for one bank in a cycle |
| arb_wait | 4/4 | - | cycles a client waited for its grant (N-1 = worst case) |
| resp_stall | 4/4 | - | response backpressure length |
| parallel_accepts | 30/32 | 30, 31 | requests accepted in the same cycle |
| b2b_accept | 32/32 | - | client accepted two cycles in a row |
| drain_and_issue | 32/32 | - | response drained and new request accepted same cycle |
| hazard | 3/3 | - | same address touched in consecutive cycles |
| addr_corner | 2/2 | - | address extremes |
| reset | 2/2 | - | reset scenarios |

### 32x32_xor: 99.7% (17 runs)

| Coverpoint | Bins hit | Holes | What it measures |
|---|---|---|---|
| access_cxbxop | 2048/2048 | - | every client reads and writes every bank |
| conflict_degree | 6/6 | - | number of clients fighting for one bank in a cycle |
| arb_wait | 4/4 | - | cycles a client waited for its grant (N-1 = worst case) |
| resp_stall | 4/4 | - | response backpressure length |
| parallel_accepts | 25/32 | 25, 26, 27, 28, 29 ... | requests accepted in the same cycle |
| b2b_accept | 32/32 | - | client accepted two cycles in a row |
| drain_and_issue | 32/32 | - | response drained and new request accepted same cycle |
| hazard | 3/3 | - | same address touched in consecutive cycles |
| addr_corner | 2/2 | - | address extremes |
| reset | 2/2 | - | reset scenarios |

### 3x2: 100.0% (105 runs)

| Coverpoint | Bins hit | Holes | What it measures |
|---|---|---|---|
| access_cxbxop | 12/12 | - | every client reads and writes every bank |
| conflict_degree | 3/3 | - | number of clients fighting for one bank in a cycle |
| arb_wait | 3/3 | - | cycles a client waited for its grant (N-1 = worst case) |
| resp_stall | 4/4 | - | response backpressure length |
| parallel_accepts | 2/2 | - | requests accepted in the same cycle |
| b2b_accept | 3/3 | - | client accepted two cycles in a row |
| drain_and_issue | 3/3 | - | response drained and new request accepted same cycle |
| hazard | 3/3 | - | same address touched in consecutive cycles |
| addr_corner | 2/2 | - | address extremes |
| reset | 2/2 | - | reset scenarios |

### 4x4: 100.0% (105 runs)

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

### 4x4_xor: 100.0% (105 runs)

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

### 8x4: 100.0% (105 runs)

| Coverpoint | Bins hit | Holes | What it measures |
|---|---|---|---|
| access_cxbxop | 64/64 | - | every client reads and writes every bank |
| conflict_degree | 4/4 | - | number of clients fighting for one bank in a cycle |
| arb_wait | 4/4 | - | cycles a client waited for its grant (N-1 = worst case) |
| resp_stall | 4/4 | - | response backpressure length |
| parallel_accepts | 4/4 | - | requests accepted in the same cycle |
| b2b_accept | 8/8 | - | client accepted two cycles in a row |
| drain_and_issue | 8/8 | - | response drained and new request accepted same cycle |
| hazard | 3/3 | - | same address touched in consecutive cycles |
| addr_corner | 2/2 | - | address extremes |
| reset | 2/2 | - | reset scenarios |

### 8x8_xor: 100.0% (105 runs)

| Coverpoint | Bins hit | Holes | What it measures |
|---|---|---|---|
| access_cxbxop | 128/128 | - | every client reads and writes every bank |
| conflict_degree | 4/4 | - | number of clients fighting for one bank in a cycle |
| arb_wait | 4/4 | - | cycles a client waited for its grant (N-1 = worst case) |
| resp_stall | 4/4 | - | response backpressure length |
| parallel_accepts | 8/8 | - | requests accepted in the same cycle |
| b2b_accept | 8/8 | - | client accepted two cycles in a row |
| drain_and_issue | 8/8 | - | response drained and new request accepted same cycle |
| hazard | 3/3 | - | same address touched in consecutive cycles |
| addr_corner | 2/2 | - | address extremes |
| reset | 2/2 | - | reset scenarios |

