# Verification plan

Owner: Om Prajapati. DUT: `scratchpad_top` (see `docs/spec.md`).
Methodology: layered UVM-style testbench (pyuvm on cocotb, Verilator), SVA
bound to the DUT, a cycle-accurate reference model, functional coverage with
per-configuration closure, mutation testing, and formal proof of the arbiter.

## 1. Strategy

| Layer | Technique | Why |
|---|---|---|
| Block, exhaustive | SymbiYosys formal on `rr_arbiter` (N=4, 8, 16) | fairness is a "for all input sequences" property; simulation can only sample it |
| Top, every cycle | 11 SVA assertions + 6 cover properties bound to the top (`sva/`) | protocol rules checked in every simulation, any test, any config |
| Top, end to end | scoreboard + reference model, cycle-accurate | data integrity, exact arbitration order, latency, perf counters |
| Stimulus | 9 directed + 5 constrained-random tests + 1 closure test | directed for known corners, random for unknown ones |
| Configurations | 9 parameter sets incl. a non-power-of-2 client count (3x2) | parameter bugs hide in configs nobody runs |
| Checker quality | 7 injected bugs (mutation testing) | proves the checkers fail when the design is wrong |

## 2. Features, checks and coverage (traceability)

| ID | Feature / requirement (spec rule) | Checkers | Coverage | Tests |
|---|---|---|---|---|
| F1 | Request handshake, payload stable (1, 6) | `ASM_REQ_STABLE` | `b2b_accept` | all |
| F2 | One outstanding per client (2) | `AST_ONE_OUTSTANDING`, `CHK_SPUR` | `drain_and_issue` | T4, T10, T11 |
| F3 | One grant per bank, only to requesters (3) | `AST_GNT_ONEHOT`, `AST_GNT_HAS_REQ`, formal F1/F2 | `conflict_degree`, `COV_FULL_CONFLICT` | T3, T5, T11 |
| F4 | Round-robin order, work conserving (3) | `CHK_ARB` (exact prediction every cycle), `AST_WORK_CONSERVING`, formal F3 | `arb_wait` | T3, T5, T10 |
| F5 | No starvation: wait <= N-1 cycles (3) | `AST_NO_STARVATION`, formal F4 (unbounded proof), T5 grant counts differ <= 1 | `arb_wait` bin N-1, `COV_MAX_WAIT` | T5, T11 |
| F6 | Exactly one response, 1-cycle latency (4) | `AST_RESP_LATENCY`, `AST_NO_SPURIOUS_RESP`, `CHK_LAT`, `CHK_SPUR`, `CHK_DRAIN` | `parallel_accepts` | all |
| F7 | Response stable under backpressure (5) | `AST_RESP_STABLE`, `CHK_STABLE` | `resp_stall` 0/1/2-5/6+, `COV_LONG_STALL` | T4, T6, T10 |
| F8 | Reset behavior (7) | `AST_NO_ACCEPT_IN_RESET`, scoreboard flush + memory retained | `reset` idle / with pending response | T6 |
| F9 | Data integrity, RAW/WAW/WAR (8) | `CHK_DATA` against the memory model | `hazard`, `access_cxbxop` | T7, T9, T10 |
| F10 | Address mapping is a bijection (linear and XOR) | `CHK_DATA` in T9 (unique value per word) | `addr_corner`, `access_cxbxop` | T8, T9 |
| F11 | Bank-conflict timing matches the analytical model | T12 self-check: measured cycles == model, every workload | 16 workloads x 2 mappings | T12 |
| F12 | Performance counters | `CHK_PERF` every cycle (all three counters) | - | all |

## 3. Tests

| ID | Name | Kind | Purpose |
|---|---|---|---|
| T1 | Smoke | directed | write then read, one client |
| T2 | ParallelBanks | directed | different banks accepted in the same cycle |
| T3 | SameBankConflict | directed | all clients to one bank: serialized in client order |
| T4 | RespStall | random | heavy backpressure, long stall bursts |
| T5 | Fairness | directed-random | everyone hammers one bank; grant counts differ <= 1 |
| T6 | ResetMidTraffic | random | three resets with responses pending |
| T7 | Hazard | random | tiny address window: RAW/WAW/WAR back to back |
| T8 | AddrCorners | random | address extremes |
| T9 | MappingAlias | directed | unique value per word, read all back |
| T10 | Random | random | per-client random profile, write mix, backpressure |
| T11 | Stress | random | hot bank + no idles + backpressure |
| T12 | WarpConflictStudy | performance | GPU-warp batches, cycles checked against the model |
| T13 | CoverageClosure | directed | added to close holes found by regression at 32x32 |

Every random test is reproducible from `(config, test, seed)`; the regression
prints a one-line repro command for each failure.

## 4. Coverage model

Functional coverage (`tb/env/cov_collector.py`), sized per configuration:
`access_cxbxop` (client x bank x op cross), `conflict_degree`, `arb_wait`,
`resp_stall`, `parallel_accepts`, `b2b_accept`, `drain_and_issue`, `hazard`,
`addr_corner`, `reset`. SVA `cover property` points complement it.
Code coverage: Verilator line, branch, toggle and user (cover) points.

## 5. Closure criteria (sign-off)

1. 100% functional coverage in **every** configuration (merged across seeds).
2. Zero failures in the full regression (all configs, >= 100 seeds of T10 on small configs).
3. Every RTL line and branch hit, except the waivers below; every uncovered toggle explained there too.
4. Every mutant killed; formal proofs pass and every formal mutant fails.

## 6. Waivers

| Item | Reason |
|---|---|
| `perf_accepts` saturation branch | needs 2^32 accepts; logic is a 2-line compare, reviewed |
| Upper toggle bits of 32-bit perf counters | same reason |
| SVA `$error` action lines unhit | they only execute on a failure, so unhit is the goal |
| Top-level formal | Yosys 0.33 cannot parse packed 2-D ports; would need Verific or a commercial tool (VC Formal / JasperGold) |

## 7. Results

See the README "Results" section, `results/regression/full/summary.md`,
`results/mutation/summary.md`, `results/code_coverage/4x4/summary.md`, and
`docs/bug_log.md`.
