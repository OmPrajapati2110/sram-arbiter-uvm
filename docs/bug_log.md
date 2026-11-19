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

Lesson from #4 and #5: the first full regression found one false failure and
coverage holes that no single test showed. That is why regressions run every
configuration and merge coverage.
