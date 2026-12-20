# Bug log

Every issue found while bringing up the design and testbench, with how it was
found. Testbench bugs are listed too: a DV engineer debugs both sides.

| # | Where | Symptom | Root cause | Fix | Found by |
|---|---|---|---|---|---|
| 1 | RTL (spec review) | Arbiter grant is combinational, so a request could be accepted (and SRAM written) while `rst_n` is low | eligibility did not include reset | gate eligibility with `rst_n`; new assertion `AST_NO_ACCEPT_IN_RESET` | writing the scoreboard's reset model |
| 2 | Testbench | T1 failed: "not every read was checked" although data matched | scoreboard counted write acknowledgements as checked reads | track op type in the expected queue | first simulation |
| 3 | Testbench | T12 measured 7 cycles for stride 2 (model: 2) | a response-stall burst started during the preload was still running when the warp batch began | `drain()` clears stall-burst state; T12 drains before measuring | self-checking performance test |
| 4 | Testbench | T5 fairness failed only in the 3x2 config: grants `[72, 71, 70]` | grant counts included preload writes, which are uneven when 64 words split over 3 clients | measure only the hammer window | full regression, non-power-of-2 config |
| 5 | Coverage | 32x32 stuck at 99.4% (11 client x bank x op bins, parallel_accepts 30/31) | random stimulus rarely produces these combinations at large N x M | new targeted test T13 | merged coverage report |
| 6 | Tooling | Verilator rejected `##1` and `[*6]` in cover properties | unsupported SVA sequence operators in Verilator 5.040 | rewrote with `$past` and counters | lint |
| 7 | Tooling | formal proof for N=16 did not finish in 10 min with k-induction (z3) | induction needs depth ~N plus large state | switched to ABC PDR (IC3): proves in about 2 min | formal run |
| 8 | Testbench | a stall-counter bug passed every test | the monitor never sampled `perf_resp_stall_cycles`, so `CHK_PERF` compared only two of the three counters (the plan said all of them) | the monitor samples it and the scoreboard models it: +1 for every cycle with any `resp_valid && !resp_ready`, cleared by reset | review of which checks no mutant exercised; new mutant `BUG_PERF_STALL` |
| 9 | Testbench | removing bug #1's reset gate passed the whole mutation test set | the mutation run used T3, T4, T5, T9 and T10; only T6 asserts reset during traffic, so `AST_NO_ACCEPT_IN_RESET` never had a chance to fire | T6 added to the mutation tests; new mutant `BUG_ACCEPT_IN_RESET` | same review |

Lesson from #4 and #5: the first full regression found one false failure and
coverage holes that no single test showed. That is why regressions run every
configuration and merge coverage.

Lesson from #8 and #9: a 7/7 mutation score only measures the bugs you thought
to inject. Asking "which checker has no mutant that needs it?" found a counter
nobody compared and a fixed bug that the mutation tests could no longer see.
