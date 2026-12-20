# Interview guide (Design Verification)

Read this after you can explain every file in `rtl/`, `sva/` and `tb/env/`.
If you cannot re-derive something below on a whiteboard, the project does not
count yet.

## The 60-second pitch

"I built and verified a parameterized banked scratchpad, the same structure as
GPU shared memory: N clients, M single-port SRAM banks, round-robin arbitration
per bank, valid/ready on both channels. The verification is the point. I wrote a
UVM-style testbench in pyuvm with a cycle-accurate reference model that predicts
which client wins each bank every cycle, 11 SVA assertions bound to the design,
and a functional coverage model I closed to 100% in all 9 configurations over
1,520 seeded runs. I proved the arbiter's starvation freedom formally with
SymbiYosys, and I showed the testbench works by injecting 9 bugs: all were
caught. The first full regression also found a false failure that only showed
up with 3 clients, and coverage holes at 32x32, which I closed with a targeted
test."

## Questions you should expect, with the answer from this project

1. **How do you know your testbench would catch a bug?** Mutation testing: 9
   injected bugs, all killed, and the table shows which checker caught each one.
   `BUG_ARB_SKIP` never corrupts data, so only the exact arbitration predictor
   (`CHK_ARB`) and the starvation assertion catch it. The last two mutants came
   from asking which checker no mutant needed: the stall counter was never
   compared, and the reset-gate bug escaped because the mutation tests skipped
   the reset test (bug log #8 and #9).
2. **What does your scoreboard check?** Data (reads against the memory model,
   writes return 0), exact `req_ready` every cycle, 1-cycle latency, no spurious or
   lost responses, stability under stall, perf counters, empty at end of test.
3. **Why have both SVA and a scoreboard?** SVA is local, cycle-level, and fires at
   the exact cycle and signal: it pinpoints the bug. The scoreboard is end-to-end
   and catches what no local rule describes (aliasing, wrong data). Mutation
   results show both are needed.
4. **What is the difference between functional and code coverage?** Code coverage
   says which lines ran. Functional coverage says which *scenarios* happened
   (for example, all 32 clients fighting for one bank). 100% line coverage with no
   conflict-degree coverage would prove almost nothing.
5. **How did you close coverage?** Merged per-config reports after the first
   regression showed holes only at 32x32. Random stimulus rarely hits
   "exactly 30 accepts in one cycle", so I wrote a directed closure test (T13)
   instead of throwing more seeds at it.
6. **What does your formal proof guarantee?** For N = 4, 8 (k-induction) and 16
   (PDR), under the assumption that a requester holds its request until granted
   and the bank always consumes a grant: one-hot grants, grant only to requesters,
   work conservation, and no client waits N or more cycles. It does not cover
   the top level or the SRAM. A cover run proves the assumptions are not vacuous,
   and three mutants (one per arbiter bug hook) prove the properties can fail.
7. **Why is a constraint-random test reproducible?** Every run is
   `(config, test, seed)`; the regression prints a repro command per failure.
8. **Walk me through a bug you found.** Use bug #4 in `bug_log.md`: symptom,
   why it only showed up with 3 clients, root cause in the testbench, fix, and why
   you now always include a non-power-of-2 configuration.
9. **Valid/ready: what must the sender never do?** Wait for ready before raising
   valid, or change payload while valid is high and ready is low (`ASM_REQ_STABLE`).
10. **How would you port this to SystemVerilog UVM?** Same classes:
    `uvm_sequence_item` with `rand` fields and `constraint` blocks, a sequencer and
    driver per agent with a virtual interface, the monitor writes an analysis port,
    the scoreboard and coverage subscribe, `covergroup` replaces `coverage.py`.
11. **What is a bank conflict and what does XOR swizzling fix?** Stride 32 on 32
    banks puts all threads in bank 0 (32 cycles). XOR folds upper address bits
    into the bank index, so the column read becomes 1 cycle, but the classic
    padded layout (stride 33) becomes 32 cycles. The RTL measured exactly the
    model's numbers for all 16 workloads.
12. **Why is arbiter logic depth linear in N, and how would you fix it?** The
    `x & (~x + 1)` trick is a carry chain (see `synth/results.md`: 4 gates at N=2,
    49 at N=32). Use a parallel-prefix or tree arbiter, or pipeline the grant.

## Practice outside the project

Live-code a FIFO, a round-robin arbiter and an SVA for a handshake in 20 minutes
each. Know FIFO depth math, CDC basics, and the UVM phase order.
